"""Offline integrity check for the local capability catalog and shared packages."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

if __package__:
    from .sync_time_index import write_atomic
else:
    from sync_time_index import write_atomic


ROOT = Path(__file__).resolve().parents[1]
SHARED = Path(".agents/skills")
INDEX = SHARED / "README.md"
LOCK = SHARED / "sources.lock.json"
LINK = re.compile(r"\]\(([^)\n]+)\)|^\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def links(page):
    fence = ""
    for number, line in enumerate(page.read_text(encoding="utf-8-sig").splitlines(), 1):
        marker = FENCE.match(line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = ""
        if fence:
            continue
        for match in LINK.finditer(re.sub(r"`+[^`]*`+", "", line)):
            url = (match[1] or match[2]).strip().strip("<>")
            if not url or re.match(r"^([a-zA-Z]+:|//|#)", url):
                continue
            path, _, anchor = unquote(url).partition("#")
            yield number, (page.parent / path).resolve(), anchor


def fingerprint(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory)
        if "__pycache__" in relative.parts or path.name == ".DS_Store" or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError(f"共享资源含符号链接：{path}")
        if path.is_file():
            digest.update(relative.as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def metadata(page):
    parts = page.read_text(encoding="utf-8-sig").split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"入口缺少元数据：{page}")
    header = parts[1]
    if not re.search(r"^description:[ \t]*(?:[|>]?-?\n[ \t]+)?[^\s|>]", header, re.M):
        raise ValueError(f"入口缺少描述：{page}")
    def field(name):
        value = re.search(rf"^ *{name}:[ \t]*([^ \t\n]+)", header, re.M)
        return value[1].strip("'\"") if value else ""
    return field("name"), field("version")


def verify(root, lock, refresh=()):
    if lock.get("schema_version") != 1:
        raise ValueError("无法识别的来源清单版本")
    entries = lock["skills"]
    shared = root / SHARED
    packages = {path.parent.name: path.parent for path in shared.glob("*/SKILL.md")}
    if set(entries) != packages.keys():
        raise ValueError(f"来源记录与共享包不一致：{sorted(set(entries) ^ packages.keys())}")
    if set(refresh) - packages.keys():
        raise ValueError(f"待更新包不存在：{sorted(set(refresh) - packages.keys())}")

    catalog = root / INDEX
    experts = root / ".agents/experts"
    skill_pages = set(root.glob("skills/*/SKILL.md")) | set(shared.glob("*/SKILL.md"))
    skill_pages.update(experts.glob("*/skills/*/SKILL.md"))
    roles = set(experts.glob("*/agents/*.md"))
    names = {}
    for page in sorted(skill_pages | roles):
        name, _ = metadata(page)
        expected = page.stem if page in roles else page.parent.name
        if name != expected or name in names:
            raise ValueError(f"名称不匹配或重复：{page} ({name})")
        names[name] = page
    linked = {path for _, path, _ in links(catalog)}
    missing = (skill_pages | roles) - linked
    if missing:
        raise ValueError(f"索引未收录：{sorted(str(p.relative_to(root)) for p in missing)}")

    for folder in sorted({role.parent.parent for role in roles}):
        manifest = folder / ".codebuddy-plugin/plugin.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for field, pattern in (("agents", "agents/*.md"), ("skills", "skills/*/SKILL.md")):
            listed = {(folder / name).resolve() for name in data.get(field, [])}
            actual = {p if field == "agents" else p.parent for p in folder.glob(pattern)}
            if listed != actual:
                raise ValueError(f"插件清单与目录不一致：{manifest} {field}")

    pages = skill_pages | roles | {catalog, root / "Codex自定义指令.md"}
    pages.update(root.glob("core/**/*.md"))
    pages.update(root.glob("templates/*.md"))
    pages.update(experts.glob("*/README.md"))
    for entry in skill_pages:
        for pattern in ("references/**/*.md", "rules/**/*.md", "README.md", "AGENTS.md"):
            pages.update(entry.parent.glob(pattern))
    for page in sorted(pages):
        for line, target, anchor in links(page):
            if not target.is_relative_to(root) or not target.exists():
                raise ValueError(f"{page.relative_to(root)}:{line} 本地引用失效：{target}")
            if anchor and target == catalog:
                headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                if anchor not in headings:
                    raise ValueError(f"{page}:{line} 能力索引锚点不存在：{anchor}")

    for name, folder in sorted(packages.items()):
        info = entries[name]
        commit = info.get("commit") or info.get("local_import_commit", "")
        if not re.fullmatch(r"[a-f0-9]{40}", commit) or not (
                info.get("repository") or info.get("original_paths")):
            raise ValueError(f"{name} 缺少固定来源或提交")
        _, declared = metadata(folder / "SKILL.md")
        version = info.get("version") or info.get("tag", "").removeprefix("v")
        if (version or declared) and not (declared and (version == declared or version.startswith(declared + "."))):
            raise ValueError(f"{name} 声明版本 {declared} 与来源 {version} 不一致")
        for resource in info.get("required_files", []):
            file = (folder / resource).resolve()
            if not file.is_relative_to(folder) or not file.is_file():
                raise ValueError(f"{name} 缺少必要资源：{resource}")
        digest = fingerprint(folder)
        if name in refresh:
            info["content_sha256"] = digest
        if info.get("content_sha256") != digest:
            raise ValueError(f"{name} 内容指纹不符，请核对入口、脚本和资源后再刷新")
    return len(skill_pages), len(roles), len(packages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="append", default=[], metavar="NAME",
                        help="经人工核实后，仅更新指定共享包的内容指纹，可重复")
    args = parser.parse_args()
    try:
        file = ROOT / LOCK
        original = file.read_bytes().decode()
        lock = json.loads(original)
        skills, roles, packages = verify(ROOT, lock, args.refresh)
        if args.refresh:
            desired = json.dumps(lock, ensure_ascii=False, indent=2) + "\n"
            if desired != original:
                write_atomic(file, original, desired)
        print(f"完整性检查通过：{skills} 个技能、{roles} 位专家、{packages} 个共享包。")
        return 0
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as error:
        print(f"完整性检查失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
