"""Read rule sections, optionally with authorized project queries, without a session cache."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "Codex自定义指令.md"
CORE = "core/00-core.md"
FLOW = "core/10-task-flow.md"
TEMPLATE = "templates/task-flow-template.md"
INDEX = ".agents/skills/README.md"

# Intervals are inclusive at the first heading, exclusive at the last.
# Keep the default entry independent of all engineering files.
GROUPS = {
    "entry": [(ENTRY, None, "### 工程执行任务")],
    "review": [(ENTRY, "## 专项规则路由", None)],
    "engineering": [
        (ENTRY, "### 工程执行任务", None),
        (CORE, None, "## 提交与推送检查"),
        (CORE, "## 禁止行为", None),
        (FLOW, "## 任务流程草案", "## 方式 1：任务流程文件"),
        (FLOW, "## 历史关联预检", "## 时间索引"),
        (TEMPLATE, "## 工程九步", "## 草案和验证的补充写法"),
    ],
    "git": [
        (CORE, "## 复杂度与风险分级", "## 工程模式"),
        (CORE, "## 提交与推送检查", None),
        (FLOW, "### 改前恢复点", "## 任务流程落盘选项"),
        (FLOW, "## 交付证据只读检查", None),
        (TEMPLATE, None, "## 工程九步"),
    ],
    "mode1": [(FLOW, "## 方式 1：任务流程文件", "## 方式 2：公共任务总结文件")],
    "mode2": [(FLOW, "## 方式 2：公共任务总结文件", "## 方式 3：仅会话")],
    "mode3": [(FLOW, "## 方式 3：仅会话", "## 任务记录单元")],
    "record": [
        (FLOW, "## 任务记录单元", "## 历史关联预检"),
        (FLOW, "## 时间索引", "## 交付证据只读检查"),
    ],
    "evidence": [
        (TEMPLATE, "## 草案和验证的补充写法", None),
        (FLOW, "## 交付证据只读检查", None),
    ],
    "skills": [
        (INDEX, None, "## 共享专项技能"),
        (INDEX, "## 协作与复核", "## 评审能力选择示例"),
        (INDEX, "## 调用与维护", None),
    ],
    "shared": [(INDEX, "## 共享专项技能", "## 专家及包内能力")],
    "experts": [(INDEX, "## 专家及包内能力", "## 协作与复核")],
}


def boundary(lines, heading):
    if lines.count(heading) != 1:
        raise ValueError(f"章节标题缺失或不唯一：{heading}")
    return lines.index(heading)


# Only forward transitions can consult a previous group. L0 never opens engineering files.
REUSE = {"engineering": {"review"}, "git": {"engineering", "evidence"}}


def sections(group, root, sources):
    for name, first, last in GROUPS[group]:
        if name not in sources:
            sources[name] = (root / name).read_text(encoding="utf-8").splitlines()
        lines = sources[name]
        start = boundary(lines, first) if first else 0
        end = boundary(lines, last) if last else len(lines)
        if not any(line.strip() for line in lines[start:end]):
            raise ValueError(f"{name} 的章节为空或顺序有误")
        yield name, start, end


def format_sections(parts, sources, covered=()):
    blocks, named = [], set()
    for name, start, end in parts:
        lines = sources[name]
        section = "\n".join(lines[i] for i in range(start, end) if (name, i) not in covered).strip()
        if section:
            if name not in named:
                blocks.append(f"[{name}]")
                named.add(name)
            blocks.append(section)
    return "\n\n".join(blocks)


def render(group, root=ROOT):
    sources = {}
    return format_sections(sections(group, root, sources), sources)


def fingerprint(group, body, root, project):
    identity = "\0".join((str(root.resolve()), str((project or Path.cwd()).resolve()), group, body))
    return sha256(identity.encode()).hexdigest()[:32]


def read_group(group, seen=None, *, root=ROOT, project=None, reuse=()):
    # Re-check previous fingerprints against the same snapshot used for this output.
    sources, covered, matched = {}, set(), []
    parts = list(sections(group, root, sources))
    body = format_sections(parts, sources)
    key = fingerprint(group, body, root, project)
    for item in reuse:
        previous, _, digest = item.partition("=")
        if previous not in REUSE.get(group, ()):
            raise ValueError(f"不支持从 {previous} 复用到 {group}")
        earlier = list(sections(previous, root, sources))
        if digest == fingerprint(previous, format_sections(earlier, sources), root, project):
            matched.append(previous)
            for name, start, end in earlier:
                covered.update((name, i) for i in range(start, end))
    header = f"[{group} {key}]"
    if seen == key:
        return header + " 未变"
    if covered:
        body = format_sections(parts, sources, covered)
        header += " 重叠章节沿用 " + ",".join(matched)
    return header + "\n" + body


def read_abilities(names, seen=(), *, root=ROOT, project=None, required_paths=None):
    """Read each requested instruction once. This never runs or delegates a review."""
    catalog = {}
    for pattern in ("skills/*/SKILL.md", ".agents/skills/*/SKILL.md",
                    ".agents/experts/*/skills/*/SKILL.md", ".agents/experts/*/agents/*.md"):
        for page in root.glob(pattern):
            name = page.parent.name if page.name == "SKILL.md" else page.stem
            catalog.setdefault(name, []).append(page)
    result = []
    for name in dict.fromkeys(names):
        pages = catalog.get(name, [])
        if len(pages) != 1:
            raise ValueError(f"能力名称不存在或有歧义：{name}")
        page = pages[0]
        if required_paths is not None and page != root / required_paths[name]:
            raise ValueError(f"必选能力入口不符：{name}")
        if page.resolve() != root.resolve() / page.relative_to(root) or not page.is_file():
            raise ValueError(f"能力入口路径异常：{name}")
        body = page.read_text(encoding="utf-8")
        if not body.strip():
            raise ValueError(f"能力入口为空：{name}")
        path = page.relative_to(root).as_posix()
        key = fingerprint(path, body, root, project)
        result.append(f"[{name} {key}] 未变" if key in seen else f"[{path} {key}]\n{body.rstrip()}")
    return "\n".join(result)


# The operator identifies effects from verified scope, never from words in a user quote.
# Loading instructions neither authorizes any operation nor delegates a review.
L4_EFFECTS = {
    "payment": "资金控制", "access": "鉴权或权限边界", "unlock": "开锁控制",
    "sensitive": "敏感数据安全", "destructive": "不可逆写入或破坏性回滚",
    "rollback-script": "破坏性回滚脚本", "migration": "数据迁移",
    "release": "生产发布", "other-l4": "其他已确认的 L4 影响",
}
L4_SKILLS = ("business-logic-review", "security-review", "change-backup-and-rollback",
             "test-case-design", "test-verification")
# These additional responsibilities alone don't imply a high-risk task.
L4_EXTRA = {"api-change": "api-contract-review", "new-page": "ui-designer",
            "windows-integration": "windows-desktop-dev"}


def risk_materials(impacts, root, project):
    """Resolve the union of required capabilities, or fail before returning any instructions."""
    effects = set(impacts)
    if effects.difference(L4_EFFECTS, L4_EXTRA) or effects.isdisjoint(L4_EFFECTS):
        raise ValueError("需指定已核实的 L4 影响，附加职责不能单独触发 L4")
    skills = list(L4_SKILLS)
    experts = ["senior-developer"]
    for effect, ability in L4_EXTRA.items():
        if effect in effects:
            (skills if effect == "api-change" else experts).append(ability)
    brief = [
        "[L4] " + "、".join(label for key, label in L4_EFFECTS.items() if key in effects),
        "必选 Skill  " + "、".join(skills),
        "独立复核专家  " + "、".join(experts),
        "只读匹配。未委派、未授权写入或执行。缺独立复核证据不得放行。",
    ]
    pages = [("core/20-diff-traceability.md", "### 高风险验证", "### 测试与审查证据复用")]
    if "rollback-script" in effects:
        pages.append(("core/technologies/scripts/README.md", None, None))
        brief.append("技术专项  " + pages[-1][0])
    if effects & {"migration", "release", "destructive"}:
        brief.append("另核对受影响数据或发布制品的备份及恢复验证。")
    sources, intervals = {}, []
    for name, start, end in pages:
        page = root / name
        if not page.is_file() or page.resolve() != root.resolve() / name:
            raise ValueError(f"高风险规则入口异常：{name}")
        lines = sources[name] = page.read_text(encoding="utf-8").splitlines()
        first = boundary(lines, start) if start else 0
        last = boundary(lines, end) if end else len(lines)
        if not any(line.strip() for line in lines[first + int(bool(start)):last]):
            raise ValueError(f"高风险规则缺失：{name}")
        intervals.append((name, first, last))
    required = {name: f"skills/{name}/SKILL.md" for name in skills}
    required.update({name: f".agents/experts/{name}/agents/{name}.md" for name in experts})
    abilities = read_abilities(required, root=root, project=project, required_paths=required)
    return "\n".join(brief), format_sections(intervals, sources), abilities


# Explicit same-phase combinations only. Entry and prompt preview stand alone.
CATALOG = {"skills", "experts", "shared"}
COMPANIONS = {group: CATALOG for group in ("engineering", "git", "review", "skills")}
COMPANIONS.update(mode1={"record"}, mode2={"record"})


def bundle(group, *, extra=(), names=(), seen=(), reuse=(), reads=(), status=False, impacts=(),
           root=ROOT, project=None, session=None):
    """Return complete output or fail without exposing a partial batch."""
    if impacts and group not in ("engineering", "git"):
        raise ValueError("仅获准的工程或交付核查阶段可匹配 L4 能力")
    if set(extra) - COMPANIONS.get(group, set()):
        raise ValueError("仅合并同阶段的规则组，入口与归档按需分开读取")
    if reads or status:
        if group not in {"engineering", "review", "git", "ability"} or "prompt-optimization" in names:
            raise ValueError("项目查询仅限获准后的核实阶段")
    project = project or Path.cwd()
    if group == "ability":
        if not names or reuse:
            raise ValueError("ability 需要能力名称，不接受 --reuse")
        blocks = [read_abilities(names, seen, root=root, project=project)]
    else:
        if names or len(seen) > 1 or (reuse and seen):
            raise ValueError("常规规则组只接受单个 --seen，不与 --reuse 混用")
        blocks = [read_group(group, next(iter(seen), None), root=root, project=project, reuse=reuse)]
    if impacts:
        brief, rules, abilities = risk_materials(impacts, root, project)
        blocks = [brief, *blocks, rules, abilities]
    for companion in dict.fromkeys(extra):
        if companion != group:
            blocks.append(read_group(companion, root=root, project=project))
    if reads or status:
        if __package__:
            from . import context_batch
        else:
            import context_batch
        blocks.append(context_batch.render(project, reads, session, status=status))
    return "\n".join(blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("group", choices=[*GROUPS, "ability"])
    parser.add_argument("names", nargs="*", help="ability 后接 Skill 或专家目录名")
    parser.add_argument("--seen", action="append", default=[], help="同会话仍可见原文时传入上次的指纹")
    parser.add_argument("--reuse", action="append", default=[], metavar="前组=指纹",
                        help="只引用当前项目、同一会话仍可核对的前组正文")
    parser.add_argument("--with", dest="extra", action="append", default=[], choices=sorted(CATALOG | {"record"}),
                        help="仅合并当前阶段已确定需要的规则组，可重复")
    parser.add_argument("--read", nargs=3, action="append", default=[], metavar=("路径", "起行", "止行"))
    parser.add_argument("--impact", action="append", choices=[*L4_EFFECTS, *L4_EXTRA], default=[],
                        help="已核实的高风险影响，可重复指定。匹配必选能力和独立复核角色，仅返回说明")
    parser.add_argument("--status", action="store_true", help="同时核对实时 Git 状态")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--page", metavar="first或上页标识", help="按页读完整正文，保留其余参数续读")
    mode.add_argument("--check-pages", nargs="+", metavar="页尾标识", help="按顺序核对所有页尾标识")
    parser.add_argument("--page-size", type=int, help="每页正文字数，默认 2100")
    args = parser.parse_args()
    paging = args.page is not None or args.check_pages is not None
    if args.page_size is not None and not paging:
        parser.error("--page-size 仅用于分页或核对")
    if paging and (args.seen or args.reuse):
        parser.error("分页时请用完整原文，不与 --seen 或 --reuse 混用")
    if args.reuse and (args.group not in REUSE or args.seen):
        parser.error("--reuse 仅用于跨阶段读取，不能与 --seen 混用")
    try:
        output = bundle(args.group, extra=args.extra, names=args.names, seen=args.seen, reuse=args.reuse,
                        reads=args.read, status=args.status, impacts=args.impact, session=os.getenv("CODEX_THREAD_ID"))
        if paging:
            if __package__:
                from . import read_pages
            else:
                import read_pages
            limit = read_pages.DEFAULT_LIMIT if args.page_size is None else args.page_size
            pages = read_pages.Pages([(args.group, output)], limit)
            output = pages.check(args.check_pages) if args.check_pages else pages.render(args.page)
        print(output)
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError) as exc:
        print(f"读取失败，请直接核对原文：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
