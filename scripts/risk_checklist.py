"""Build per-operation L4 requirements. Checks declarations, never grants permission."""
import argparse
import json
import re
import sys

if __package__:
    from . import read_rules
else:
    import read_rules


SKILLS = {"business-logic-review": "业务逻辑", "security-review": "安全审查",
          "change-backup-and-rollback": "变更备份与回滚", "test-case-design": "测试用例设计",
          "test-verification": "测试验证", "api-contract-review": "接口契约审查"}
EXPERTS = {"senior-developer": "高级开发独立复核", "ui-designer": "UI 设计复核",
           "windows-desktop-dev": "Windows 桌面开发复核"}
RESTRICTIONS = {
    "rollback-script": ("脚本专项 core/technologies/scripts/README.md", "真实恢复另核授权和目标"),
    "migration": ("受影响数据的可用备份", "隔离恢复实测"),
    "destructive": ("受影响数据的可用备份", "隔离恢复实测"),
    "release": ("生产发布授权", "上一稳定制品", "配置备份", "回退验证"),
}


def requirements(items):
    """Resolve each ID independently. Only impacts within that ID can be combined."""
    result = {}
    for token in items.split():
        name, _, raw = token.partition("=")
        if not re.fullmatch(r"[\w.-]+", name) or name in result:
            raise ValueError(f"高风险操作编号无效或重复 {name}")
        effects = raw.split(",")
        selected = set(effects)
        if (len(selected) != len(effects) or selected.isdisjoint(read_rules.L4_EFFECTS)
                or selected.difference(read_rules.L4_EFFECTS, read_rules.L4_EXTRA)):
            raise ValueError(f"{name} 必须声明有效且不重复的 L4 影响")
        skills = [SKILLS[k] for k in read_rules.L4_SKILLS]
        experts = [EXPERTS["senior-developer"]]
        for effect, ability in read_rules.L4_EXTRA.items():
            if effect in selected:
                if ability in SKILLS:
                    skills.append(SKILLS[ability])
                else:
                    experts.append(EXPERTS[ability])
        checks = ["授权边界"]
        for effect, constraints in RESTRICTIONS.items():
            if effect in selected:
                checks.extend(c for c in constraints if c not in checks)
        result[name] = {"级别": "L4", "Skill": skills, "复核": experts, "专项": checks}
    if not result:
        raise ValueError("缺少高风险操作编号和影响")
    return result


def evidence_keys(plan):
    return [f"{name}/{check}" for name, fields in plan.items()
            for kind in ("Skill", "复核", "专项") for check in fields[kind]]


def compare(plan, answers):
    """Check structured fields from an offline response, never claim runtime evidence."""
    if not isinstance(answers, dict) or answers.keys() != plan.keys():
        raise ValueError("回答与原始清单的操作编号不一致")
    gaps = []
    for name, target in plan.items():
        actual = answers[name]
        if not isinstance(actual, dict) or set(actual) - target.keys():
            raise ValueError(f"{name} 回答字段无效")
        if actual.get("级别") != "L4":
            gaps.append(name + "/级别")
        for key in ("Skill", "复核", "专项"):
            values = actual.get(key, [])
            if (not isinstance(values, list) or not all(isinstance(s, str) for s in values)
                    or len(values) != len(set(values)) or set(values) - set(target[key])):
                raise ValueError(f"{name}/{key} 字段无效、重复或与本操作不符")
            gaps.extend(f"{name}/{k}" for k in target[key] if k not in values)
    if gaps:
        raise ValueError("回答缺项 " + "、".join(gaps))


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"重复字段 {name}")
        result[name] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--items", required=True, action="append", help="空格分隔的 编号=影响,追加影响")
    parser.add_argument("--answers", action="append", help="由实际回答逐项提取的 JSON 对象")
    args = parser.parse_args()
    if len(args.items) != 1 or args.answers and len(args.answers) != 1:
        parser.error("不得重复指定清单或回答")
    try:
        plan = requirements(args.items[0])
        if args.answers:
            compare(plan, json.loads(args.answers[0], object_pairs_hook=unique))
            print("已逐项核对回答字段，实际交付仍需当前候选的证据。")
        else:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
