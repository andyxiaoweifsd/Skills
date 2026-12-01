#!/usr/bin/env python3
"""Find WorkBuddy skills and inspect public expert packages."""

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile
import unicodedata
from urllib.request import urlopen


PUBLIC_ROOT = (
    "https://acc-1258344699.cos.accelerate.myqcloud.com/workbuddy/expert-marketplace"
)
BUILTIN_EXPERTS = Path(
    "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/"
    "resources/plugins/workbuddy-builtin/builtin-plugins/workbuddy-docx/experts"
)
MAX_INDEX_BYTES = 10_000_000
MAX_PACKAGE_BYTES = 256 * 1024**2
MAX_PACKAGE_MEMBERS = 10_000


def read_json(path):
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return result if isinstance(result, dict) else {}


def normalized(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(text.replace("-", " ").replace("_", " ").split())


def localized(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        translations = (localized(value.get(lang)) for lang in ("zh", "en"))
        return " / ".join(dict.fromkeys(filter(None, translations)))
    if isinstance(value, list):
        return " ".join(filter(None, map(localized, value)))
    return ""


def skill_files(root):
    plugins = root / "plugins"
    for directory in (
        root / "skills",
        plugins / "marketplaces/my-experts/plugins",
        plugins / "marketplaces/experts/plugins",
        plugins / "cache/experts",
        BUILTIN_EXPERTS,
    ):
        yield from sorted(directory.rglob("SKILL.md"))
    cache = read_json(root / ".skill-list-cache.json")
    entries = cache.get("results")
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("filePath"), str):
                yield Path(entry["filePath"]).expanduser()


def skill_metadata(path):
    try:
        with path.open(encoding="utf-8") as skill:
            header = skill.read(16_384).lstrip("\ufeff")
    except (OSError, UnicodeError):
        return {}
    lines = header.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        return {}
    fields = {}
    key = None
    for line in lines[1:lines.index("---", 1)]:
        if match := re.match(r"^(name|description):\s*(.*)", line):
            key, value = match.groups()
            fields[key] = "" if re.fullmatch(r"[>|][+-]?", value) else value
        elif key and line.startswith((" ", "\t")) and line.strip():
            fields[key] = (fields[key] + " " + line.strip()).strip()
        else:
            key = None
    return {key: value.strip().strip("\"'") for key, value in fields.items()}


def local_skills(root):
    seen = set()
    for path in skill_files(root):
        path = path.resolve()
        if path in seen or path.name != "SKILL.md" or not path.is_file():
            continue
        if not (path.is_relative_to(root) or path.is_relative_to(BUILTIN_EXPERTS)):
            continue
        seen.add(path)
        fields = skill_metadata(path)
        if fields.get("name") and fields.get("description"):
            yield {**fields, "path": str(path)}


def expert_entries(index):
    entries = index.get("experts")
    if isinstance(entries, list):
        yield from (entry for entry in entries if isinstance(entry, dict))


def fetch_public_index():
    with urlopen(f"{PUBLIC_ROOT}/expert_center.json", timeout=15) as response:
        data = response.read(MAX_INDEX_BYTES + 1)
    if len(data) > MAX_INDEX_BYTES:
        raise ValueError("Public expert index exceeds the size limit")
    result = json.loads(data)
    if not isinstance(result, dict) or not isinstance(result.get("experts"), list):
        raise ValueError("Unexpected public expert index structure")
    return result


def expert_candidates(root, indexes):
    by_plugin = {}
    plugins = root / "plugins"
    for source, index in indexes:
        for entry in expert_entries(index):
            plugin = entry.get("plugin")
            if not isinstance(plugin, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,127}", plugin):
                continue
            if plugin in by_plugin:
                if source not in by_plugin[plugin]["sources"]:
                    by_plugin[plugin]["sources"].append(source)
                continue
            local = sorted((plugins / "cache/experts" / plugin).glob("*/.codebuddy-plugin/plugin.json"))
            for market in ("experts", "my-experts"):
                path = plugins / "marketplaces" / market / "plugins" / plugin / ".codebuddy-plugin/plugin.json"
                if path.is_file():
                    local.append(path)
            by_plugin[plugin] = {
                "name": localized(entry.get("displayName")) or plugin,
                "description": localized(entry.get("description")) or localized(entry.get("displayDescription")),
                "profession": localized(entry.get("profession")),
                "tags": localized(entry.get("tags")),
                "plugin": plugin,
                "sources": [source],
                "local_manifests": [str(path) for path in local],
                "bundle": f"{PUBLIC_ROOT}/bundles/{plugin}.tar.gz",
            }
    return by_plugin.values()


def ranked(entries, terms, limit):
    matches = []
    for entry in entries:
        title = normalized(" ".join(entry.get(field, "") for field in ("name", "profession", "plugin")))
        content = normalized(" ".join(entry.get(field, "") for field in ("description", "tags")))
        score = sum(3 if term in title else int(term in content) for term in terms)
        if score:
            matches.append((score, entry))
    matches.sort(key=lambda match: (-match[0], match[1]["name"].casefold()))
    return [
        {**entry, "description": entry["description"][:320], "score": score}
        for score, entry in matches[:limit]
    ]


def search(args):
    terms = set(filter(None, map(normalized, args.keywords)))
    if not terms:
        raise ValueError("Provide at least one non-empty search term")
    root = args.root.expanduser().resolve()
    indexes = [("local-index", read_json(root / "app/cache/experts/manifest.json"))]
    result = {}
    if args.public:
        try:
            indexes.append(("public-index", fetch_public_index()))
        except (OSError, ValueError) as error:
            result["public_index_error"] = str(error)
    result["local_skills"] = ranked(local_skills(root), terms, args.limit)
    result["expert_packages"] = ranked(expert_candidates(root, indexes), terms, args.limit)
    return result


def checked_members(archive):
    contents = {}
    total_bytes = 0
    for count, member in enumerate(archive, start=1):
        path = PurePosixPath(member.name)
        if count > MAX_PACKAGE_MEMBERS:
            raise ValueError("Package contains too many members")
        if path == PurePosixPath(".") and member.isdir():
            continue
        if (
            not path.parts or path.is_absolute() or ".." in path.parts
            or "\\" in member.name or not (member.isreg() or member.isdir())
        ):
            raise ValueError(f"Unsupported archive member: {member.name!r}")
        # Keep archive paths relative and unambiguous on Windows.
        if any(":" in part or part.endswith((".", " ")) for part in path.parts):
            raise ValueError(f"Unsupported archive member: {member.name!r}")
        if path in contents:
            raise ValueError(f"Duplicate archive path: {member.name!r}")
        total_bytes += member.size
        if total_bytes > MAX_PACKAGE_BYTES:
            raise ValueError("Package exceeds the expanded size limit")
        contents[path] = member
    for path in contents:
        if any(parent in contents and not contents[parent].isdir() for parent in path.parents):
            raise ValueError(f"Archive member is nested under a file: {str(path)!r}")
    return contents


def stage_files(archive, contents):
    directory = Path(tempfile.mkdtemp(prefix="workbuddy-expert-"))
    try:
        for path, member in contents.items():
            target = directory / path
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
                if member.mode & 0o111:
                    target.chmod(0o700)
    except BaseException:
        shutil.rmtree(directory)
        raise
    return str(directory)


def package(args):
    if args.archive.stat().st_size > MAX_PACKAGE_BYTES:
        raise ValueError("Package exceeds the archive size limit")
    with tarfile.open(args.archive, "r:gz") as archive:
        contents = checked_members(archive)
        files = [path for path, member in contents.items() if member.isreg()]
        manifests = [path for path in files if path.parts[-2:] == (".codebuddy-plugin", "plugin.json")]
        result = {
            "archive": str(args.archive.resolve()),
            "skill_files": sorted(str(path) for path in files if path.name == "SKILL.md"),
            "agent_files": sorted(str(path) for path in files if path.parent.name == "agents" and path.suffix == ".md"),
            "manifests": [],
        }
        for path in manifests:
            with archive.extractfile(contents[path]) as source:
                raw = source.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError(f"Plugin manifest is too large: {path}")
            metadata = json.loads(raw)
            if not isinstance(metadata, dict):
                raise ValueError(f"Expected an object in plugin manifest: {path}")
            result["manifests"].append({
                "path": str(path),
                "name": metadata.get("name"),
                "declared_skills": metadata.get("skills", []),
                "declared_agents": metadata.get("agents", []),
            })
        if args.stage:
            result["directory"] = stage_files(archive, contents)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    search_parser = subparsers.add_parser("search", help="Search skill metadata and expert catalogs")
    search_parser.add_argument("keywords", nargs="+")
    search_parser.add_argument("--root", type=Path, default=Path.home() / ".workbuddy")
    search_parser.add_argument("--limit", type=int, choices=range(1, 21), default=8)
    search_parser.add_argument("--public", action="store_true")
    search_parser.set_defaults(run=search)
    package_parser = subparsers.add_parser("package", help="Inspect an expert package and optionally stage its files")
    package_parser.add_argument("archive", type=Path)
    package_parser.add_argument("--stage", action="store_true")
    package_parser.set_defaults(run=package)
    args = parser.parse_args()
    try:
        result = args.run(args)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
