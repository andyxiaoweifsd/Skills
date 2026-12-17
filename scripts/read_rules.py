"""Read selected rule sections without creating a session cache or inspecting a project."""

import argparse
from hashlib import sha256
from pathlib import Path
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
    "mode2": [(FLOW, "## 方式 2：公共任务总结文件", "## 方式 3：不生成文件直接编码")],
    "mode3": [(FLOW, "## 方式 3：不生成文件直接编码", "## 任务记录单元")],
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


def render(group, root=ROOT):
    sources = {}
    blocks = []
    for name, first, last in GROUPS[group]:
        if name not in sources:
            sources[name] = (root / name).read_text(encoding="utf-8").splitlines()
            blocks.append(f"[{name}]")
        lines = sources[name]
        start = boundary(lines, first) if first else 0
        end = boundary(lines, last) if last else len(lines)
        section = "\n".join(lines[start:end]).strip()
        if not section:
            raise ValueError(f"{name} 的章节为空或顺序有误")
        blocks.append(section)
    return "\n\n".join(blocks)


def read_group(group, seen=None, *, root=ROOT, project=None):
    # A caller may supply a fingerprint only while the previous output is in context.
    body = render(group, root)
    identity = "\0".join((str(root.resolve()), str((project or Path.cwd()).resolve()), group, body))
    key = sha256(identity.encode()).hexdigest()[:32]
    header = f"[{group} {key}]"
    return header + (" 未变" if seen == key else "\n" + body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--seen", help="仅在同一会话仍可见完整原文时传入该组上次的指纹")
    args = parser.parse_args()
    try:
        print(read_group(args.group, args.seen))
    except (OSError, ValueError) as exc:
        print(f"读取失败，请直接核对原文：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
