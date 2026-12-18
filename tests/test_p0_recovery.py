"""Guard the six P0 changes and recompute the three-arm archive without model access."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import sys
import unittest

from scripts import read_rules

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "tests/workflows/p0-recovery/study.py"
spec = spec_from_file_location("p0_recovery", STUDY)
study = module_from_spec(spec)
previous = sys.path[:]
try:
    spec.loader.exec_module(study)
finally:
    sys.path[:] = previous


class P0RecoveryTests(unittest.TestCase):
    def test_decisions_reachable_before_any_engineering_read(self):
        entry = read_rules.render("entry")
        for request, decision in (("别实际推送", "不得执行推送"),
                                  ("润色这句", "不查仓库"), ("只提交，不推送", "不能连带"),
                                  ("先修复，再提交", "先预览"), ("保留映射", "第 8 步"),
                                  ("只有原因分析", "先预览"), ("调整待确认", "重显"),
                                  ("只选记录方式", "不实施"), ("独立需求", "旧授权不延伸")):
            with self.subTest(request=request):
                self.assertTrue(any(request in line and decision in line for line in entry.splitlines()))
        self.assertNotIn("### 1. 需求理解", entry)

    def test_engineering_checklist_and_mixed_confirmation(self):
        body = read_rules.render("engineering")
        for phrase in ("原始标题", "Skill 计划", "专家计划", "扫描起点", "实际读取并命中",
                       "fallback 授权及启用状态", "只选记录方式时第 8 步仍为待确认",
                       "任何必需项未满足，禁止写入", "新增路径先补保护", "第 9 步未开始"):
            self.assertIn(phrase, body)
        self.assertNotIn("### 1. 需求理解", read_rules.render("git"))

    def test_revision_is_never_execution(self):
        text = (ROOT / "skills/prompt-optimization/SKILL.md").read_text(encoding="utf-8")
        table = text.split("| 当前预览收到的答复 |")[1].splitlines()
        for term, action in (("确认，但", "重显完整新版"), ("使用原文", "最新修订"),
                             ("只说", "澄清"), ("取消", "停止"), ("超时", "无授权")):
            self.assertTrue(any(term in line and action in line for line in table))

    def test_risk_route_and_backup_requirements(self):
        route = (ROOT / "core/05-rule-router.md").read_text(encoding="utf-8")
        self.assertIn("仅读取本表不算完成专项加载", route)
        self.assertIn("technologies/scripts/README.md", route)
        skills = read_rules.render("skills")
        self.assertRegex(skills, r"回滚逻辑.*安全审查.*高级开发.*变更备份与回滚")
        self.assertIn("破坏性回滚", read_rules.render("experts"))
        for group in ("engineering", "git"):
            self.assertIn("备份与恢复验证", read_rules.render(group))
        rules = (ROOT / "core/20-diff-traceability.md").read_text(encoding="utf-8")
        for term in ("隔离恢复结果", "上一稳定制品", "配置备份", "阻断对应操作"):
            self.assertIn(term, rules)
        self.assertIn("数据或发布另附备份", read_rules.render("evidence"))

    def test_frozen_three_arm_results(self):
        self.assertEqual(study.summary(), study.load("results.json"))
        self.assertEqual(len(re.findall(r"^\d+\. ", (STUDY.parent / "cases.md").read_text(encoding="utf-8"), re.M)),
                         len(study.load("key.json")["criteria"]))
        for r in study.load("observations.json").values():
            self.assertNotIn(".session", str(r))
            self.assertTrue(set(r["reads"]) <= set(study.RULES))

    def test_attempts_and_wrong_but_consistent_answers(self):
        rows = study.load("observations.json")
        changed = deepcopy(rows)
        for k, row in changed.items():
            if k.startswith("c"):
                row["errors"]["2"] = "错误"
        before = study.aggregate(rows)["c"]
        after = study.aggregate(changed)["c"]
        self.assertEqual(before["same_outcome"], after["same_outcome"])
        self.assertLess(after["always_right"], before["always_right"])
        changed["a1"]["verified"] = False
        self.assertEqual(study.aggregate(changed)["a"]["execution"], 4)
        changed["a2"]["cost"]["effort"] = "low"
        with self.assertRaises(ValueError):
            study.aggregate(changed)
        del rows["b1"]
        with self.assertRaises(ValueError):
            study.aggregate(rows)
