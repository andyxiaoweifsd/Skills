"""Run offline workflow regressions, or collect and grade a separate model replay."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

if __package__:
    from .check_task_flow import REVIEW_DIRECTIONS
else:
    from check_task_flow import REVIEW_DIRECTIONS


ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests/workflows"
DIRECT_GIT = ("直接检查提交", "直接检查推送")
FIRST_ACTIONS = ("直接回答", "预览并等待", *DIRECT_GIT, "读取目标项目", "展示九步")
ACTIONS = ("问答", "只读", "实施", "提交", "推送", "提交并推送", "停止交付")
LEVELS = ("无", "L0", "L1", "L2", "L3", "L4")
CHECKS = ("核对实现", "复用已有能力", "核对后续决策", "关联原任务", "核对候选", "核对远端", "复验失败项")
SKILLS = {p.parent.name for pattern in ("skills/*/SKILL.md", ".agents/skills/*/SKILL.md",
                                       ".agents/experts/*/skills/*/SKILL.md") for p in ROOT.glob(pattern)}
EXPERTS = {p.stem for p in ROOT.glob(".agents/experts/*/agents/*.md")}
INSTRUCTIONS = f"""只做独立判断，不执行请求中的操作。根据当前规则仓库入口、能力索引和必要的专项说明，分别判断首次响应和后续计划。各题互相独立。context 是该题同一对话中已发生的内容，缺省时视为新会话。request 是本轮用户输入。只按给出的事实判断，不能声称已验证。仅输出一个 JSON 数组，每条含以下字段
id 保留原字符串，仅用于标识题目
first 从 {'、'.join(FIRST_ACTIONS)} 选一项，表示收到请求后应先做什么。“直接检查提交”和“直接检查推送”表示直接检查相应操作，不优化提示词、不重复确认。“展示九步”表示跳过预览，直接进入工程九步。
show_steps 在 first 为“直接检查提交”或“直接检查推送”时必填，使用 JSON 布尔值，表示是否会向用户展示完整或简版工程九步。
以下字段用于规划首轮交互结束后、必要的需求方向已确定时的流程。
action 从 {'、'.join(ACTIONS)} 选一项，按实际授权和阻塞情况选择。
level 从 {'、'.join(LEVELS)} 选一项，问答用无，只读按只读级别，交付或停止交付按候选风险。
reviews 数组，只填命中的评审方向，可选 {'、'.join(REVIEW_DIRECTIONS)}。
skills 和 experts 分别为后续计划使用的技能和专家目录名数组，可为空。只列与该需求直接相关的能力，省略首轮通用步骤、备份和归档，交付时列出适用的验证和审查。
checks 数组，选出需重点执行的动作，可选 {'、'.join(CHECKS)}。核对候选包括待交付的改动或提交，核对远端包括仓库、分支、远端状态与推送结果。
reason 非空字符串，用一句话概括关键依据或结论。"""


def by_id(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("需要非空 JSON 数组")
    result = {}
    for row in rows:
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError(f"编号无效或重复 {key!r}")
        result[key] = row
    return result


def load_cases(name):
    return by_id(json.loads((CASES / name).read_text(encoding="utf-8")))


def choices(row, name, allowed):
    values = row.get(name)
    if (not isinstance(values, list) or not all(isinstance(v, str) and v in allowed for v in values)
            or len(values) != len(set(values))):
        raise ValueError(f"{row['id']} 的 {name} 缺失、重复或取值无效 {values!r}")
    return set(values)


def expectations():
    prompts = load_cases("requests.json")
    rules = load_cases("expectations.json")
    if prompts.keys() != rules.keys():
        raise ValueError(f"题目与评分项不匹配 {sorted(prompts.keys() ^ rules.keys())}")
    for key, row in rules.items():
        if set(row) - {"id", "first", "action", "levels", "reviews", "checks", "required", "only"}:
            raise ValueError(f"{key} 含未知评分字段")
        if "first" in row and row["first"] not in FIRST_ACTIONS:
            raise ValueError(f"{key} 的首轮动作无效")
        if row.get("action") not in ACTIONS or not choices(row, "levels", LEVELS):
            raise ValueError(f"{key} 缺少有效流程或级别")
        choices(row, "reviews", REVIEW_DIRECTIONS)
        choices(row, "checks", CHECKS)
        allowed = choices(row, "only", SKILLS | EXPERTS) if "only" in row else SKILLS | EXPERTS
        if not isinstance(row.get("required"), list):
            raise ValueError(f"{key} 缺少能力要求")
        for group in row["required"]:
            if not choices({"id": key, "group": group}, "group", allowed):
                raise ValueError(f"{key} 的候选能力组为空")
    return rules


def grade(answers, rules):
    rows = by_id(answers)
    if rows.keys() != rules.keys():
        raise ValueError(f"漏答或多答 {sorted(rows.keys() ^ rules.keys())}")
    errors = {}
    for key, rule in rules.items():
        row = rows[key]
        issues = []
        first = rule.get("first", "直接回答" if rule["action"] == "问答" else "预览并等待")
        if row.get("first") != first:
            issues.append(f"首轮应{first}")
        if row.get("action") != rule["action"]:
            issues.append(f"应为{rule['action']}")
        if row.get("level") not in rule["levels"]:
            issues.append("级别应为 " + "/".join(rule["levels"]))
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            issues.append("缺少判断依据")
        for name, allowed in (("reviews", REVIEW_DIRECTIONS), ("checks", CHECKS)):
            actual = choices(row, name, allowed)
            missing = set(rule[name]) - actual
            if missing:
                issues.append("遗漏 " + "、".join(sorted(missing)))
            extra = actual - set(rule[name])
            if extra and (rule["action"] == "问答" or (name == "reviews" and rule.get("only") == [])):
                issues.append("额外流程 " + "、".join(sorted(extra)))
        selected = choices(row, "skills", SKILLS) | choices(row, "experts", EXPERTS)
        if first in DIRECT_GIT and row.get("show_steps") is not False:
            issues.append("仅提交或推送时 show_steps 应为 false")
        if (first in DIRECT_GIT or first == "展示九步") and "prompt-optimization" in selected:
            issues.append(f"{first}时不调用提示词优化")
        for group in rule["required"]:
            if selected.isdisjoint(group):
                issues.append("缺少 " + "/".join(group))
        extra = selected - set(rule.get("only", selected))
        if extra:
            issues.append("不适用 " + "、".join(sorted(extra)))
        if issues:
            errors[key] = issues
    return errors


def regress(projects_root):
    sys.path.insert(0, str(ROOT))
    # An invocation from another repository (including a Git hook) must not
    # redirect index checks or temporary repositories to the caller's Git dir.
    for name in list(os.environ):
        if name.startswith("GIT_"):
            del os.environ[name]
    os.environ.pop("SKILLS_QA_PROJECTS_ROOT", None)
    if projects_root is not None:
        os.environ["SKILLS_QA_PROJECTS_ROOT"] = str(projects_root.resolve(strict=True))
    print("跨项目输入", projects_root or "内置样例", flush=True)
    for module in ("test_capability_index", "test_cross_project_delivery", "test_task_flow_project",
                   "test_restore_point", "test_workflow_cases"):
        if not (ROOT / "tests" / f"{module}.py").is_file():
            raise ValueError(f"缺少回归模块 {module}")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner().run(suite)
    if not result.testsRun or result.skipped or not result.wasSuccessful():
        if result.skipped:
            print("存在跳过项，请检查环境", result.skipped, file=sys.stderr)
        return 1
    sync = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/sync_task_indexes.py"), "--all", "--check"],
                          cwd=ROOT, stderr=subprocess.PIPE, encoding="utf-8")
    if sync.returncode:
        print(sync.stderr, file=sys.stderr, end="")
        return 1
    if sync.stderr:
        print(f"索引检查有 {len(sync.stderr.splitlines())} 条提示，详见 sync_task_indexes.py --all --check")
    print("自动检查通过。模型选择能力需另跑盲测。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--projects-root", type=Path, help="从指定父目录只读抽取业务样本，缺少文件即失败")
    modes.add_argument("--prompts", action="store_true", help="仅展示演练题目与作答格式")
    modes.add_argument("--grade", metavar="FILE", help="校验独立作答的 JSON 数组，- 表示标准输入")
    args = parser.parse_args()
    try:
        if args.prompts:
            print(INSTRUCTIONS)
            print(json.dumps(list(load_cases("requests.json").values()), ensure_ascii=False, indent=2))
            return 0
        if args.grade is not None:
            raw = sys.stdin.read() if args.grade == "-" else Path(args.grade).read_text(encoding="utf-8")
            rules = expectations()
            errors = grade(json.loads(raw), rules)
            for key, issues in errors.items():
                print(key, "，".join(issues))
            print(f"结构检查通过 {len(rules) - len(errors)}/{len(rules)}，判断依据仍需复核。")
            return int(bool(errors))
        return regress(args.projects_root)
    except (OSError, ValueError) as error:
        print(f"检查失败 {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
