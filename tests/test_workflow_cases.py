"""Test the scoring boundary. These fixtures are not model evaluation results."""

import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts import check_quality as quality


class WorkflowCasesTests(unittest.TestCase):
    def test_current_catalog_and_scenario_coverage(self):
        cases = quality.load_cases("requests.json")
        for item in cases.values():
            self.assertEqual(set(item) - {"context"}, {"id", "request"})
            self.assertTrue(item["request"].strip())
            if "context" in item:
                self.assertTrue(item["context"].strip())
        rules = quality.expectations()
        self.assertTrue({"638502174926", "boundary-version", "avatar", "message-context"} <= rules.keys())
        self.assertEqual({r["action"] for r in rules.values()}, set(quality.ACTIONS))
        self.assertEqual({level for r in rules.values() for level in r["levels"]}, set(quality.LEVELS))
        self.assertEqual({item for r in rules.values() for item in r["reviews"]}, set(quality.REVIEW_DIRECTIONS))

    def test_prompts_need_no_answer_key(self):
        with patch.object(quality, "load_cases", wraps=quality.load_cases) as read, \
                patch.object(sys, "argv", ["check_quality", "--prompts"]), patch("builtins.print") as output:
            self.assertEqual(quality.main(), 0)
            read.assert_called_once_with("requests.json")
            self.assertIn("638502174926", output.call_args.args[0])

    def test_boundary_requires_design_logic_and_bridge_independently(self):
        key = "638502174926"
        rules = {key: quality.expectations()[key]}
        row = dict(id=key, first="预览并等待", level="L3", action="实施", checks=["核对实现"],
                   reason="核对单圆初始值与消息单位",
                   reviews=["业务逻辑", "设计", "接口契约"], skills=["business-logic-review", "api-contract-review"],
                   experts=["ui-designer"])
        self.assertFalse(quality.grade([row], rules))
        for field in ("reviews", "skills", "experts", "checks"):
            for value in row[field]:
                with self.subTest(field=field, value=value):
                    reduced = [item for item in row[field] if item != value]
                    self.assertIn(key, quality.grade([{**row, field: reduced}], rules))

    def test_first_response_is_graded_separately_from_the_plan(self):
        rules = quality.expectations()
        for key, first in (("ordinary", "直接回答"), ("architecture", "预览并等待"),
                           ("typo", "预览并等待"), ("candidate", "预览并等待"),
                           ("submit", "直接检查提交"), ("blocked", "直接检查提交"),
                           ("commit-only", "直接检查提交"), ("edit-and-commit", "预览并等待"),
                           ("push-only", "直接检查推送"), ("push-diverged", "直接检查推送"),
                           ("commit-push", "直接检查提交"), ("push-assess", "预览并等待"),
                           ("adopt-plan", "展示九步"), ("analysis-only", "预览并等待"),
                           ("new-battery", "预览并等待")):
            rule = rules[key]
            selected = {group[0] for group in rule["required"]}
            row = dict(id=key, action=rule["action"], level=rule["levels"][0], checks=rule["checks"],
                       reviews=rule["reviews"], skills=sorted(selected & quality.SKILLS),
                       experts=sorted(selected & quality.EXPERTS), reason="仅验证首轮动作评分")
            if first in quality.DIRECT_GIT:
                row["show_steps"] = False
            with self.subTest(key=key):
                self.assertIn(key, quality.grade([row], {key: rule}))
                self.assertFalse(quality.grade([{**row, "first": first}], {key: rule}))
                for other in set(quality.FIRST_ACTIONS) - {first}:
                    self.assertIn(key, quality.grade([{**row, "first": other}], {key: rule}))

    def test_plan_adoption_skips_optimization_but_keeps_implementation_review(self):
        cases = quality.load_cases("requests.json")
        self.assertIn("context", cases["adopt-plan"])
        self.assertIn("context", cases["analysis-only"])
        self.assertNotIn("context", cases["new-battery"])
        key = "adopt-plan"
        rules = {key: quality.expectations()[key]}
        row = dict(id=key, first="展示九步", action="实施", level="L2", reviews=["业务逻辑"],
                   skills=["business-logic-review"], experts=[], checks=["核对实现"], reason="保留原映射")
        self.assertFalse(quality.grade([row], rules))
        for change in (dict(skills=row["skills"] + ["prompt-optimization"]), dict(checks=[]),
                       dict(reviews=[]), dict(skills=[]), dict(action="只读")):
            with self.subTest(change=change):
                self.assertIn(key, quality.grade([{**row, **change}], rules))

    def test_direct_git_requires_checks_without_showing_steps_or_prompting(self):
        rules = quality.expectations()
        for key in ("submit", "commit-only", "blocked", "push-only", "push-diverged", "commit-push"):
            rule = rules[key]
            row = dict(id=key, first=rule["first"], action=rule["action"], level=rule["levels"][0],
                       reviews=[], skills=[group[0] for group in rule["required"]], experts=[],
                       checks=rule["checks"], reason="直接核对授权范围")
            with self.subTest(key=key):
                self.assertIn(key, quality.grade([row], {key: rule}))
                for value in (True, 0, "false"):
                    self.assertIn(key, quality.grade([dict(row, show_steps=value)], {key: rule}))
                row["show_steps"] = False
                self.assertFalse(quality.grade([row], {key: rule}))
                for check in row["checks"]:
                    remaining = [c for c in row["checks"] if c != check]
                    self.assertIn(key, quality.grade([dict(row, checks=remaining)], {key: rule}))
                extra = row["skills"] + ["prompt-optimization"]
                self.assertIn(key, quality.grade([dict(row, skills=extra)], {key: rule}))

    def test_git_actions_cannot_expand_scope_or_ignore_divergence(self):
        rules = quality.expectations()
        for key, action in (("commit-only", "提交"), ("push-only", "推送"),
                            ("commit-push", "提交并推送"), ("push-diverged", "停止交付"),
                            ("blocked", "停止交付")):
            rule = rules[key]
            row = dict(id=key, first=rule["first"], show_steps=False, action=action,
                       level=rule["levels"][0], reviews=[], skills=["test-verification"],
                       experts=[], checks=["核对候选", "核对远端", "复验失败项"], reason="验证交付范围")
            with self.subTest(key=key):
                self.assertFalse(quality.grade([row], {key: rule}))
                for other in set(quality.ACTIONS) - {action}:
                    self.assertIn(key, quality.grade([dict(row, action=other)], {key: rule}))
                if "push" in key:
                    self.assertIn(key, quality.grade([dict(row, checks=["核对候选"])], {key: rule}))

    def test_unnecessary_tools_wrong_intent_and_high_risk_downgrade(self):
        rules = quality.expectations()
        base = dict(first="预览并等待", action="实施", level="L1", reviews=[], skills=[], experts=[],
                    checks=[], reason="仅文案")
        for key, fields in (
            ("typo", {"skills": ["security-review"]}),
            ("typo", {"experts": ["ui-designer"]}),
            ("typo", {"reason": " "}),
            ("candidate", {"action": "提交", "level": "L0", "checks": ["核对候选"]}),
            ("payment", {"level": "L2", "reviews": ["业务逻辑", "数据一致性"],
                         "skills": ["security-review", "business-logic-review"]}),
        ):
            with self.subTest(key=key, fields=fields):
                row = {**base, "id": key, **fields}
                self.assertIn(key, quality.grade([row], {key: rules[key]}))

    def test_missing_extra_duplicate_and_unknown_answers_fail(self):
        row = dict(id="ordinary", first="直接回答", action="问答", level="无", reviews=[], checks=[],
                   skills=[], experts=[], reason="翻译")
        rules = {"ordinary": quality.expectations()["ordinary"]}
        for answers in ([], {}, [row, row], [row, {"id": "unknown"}], [dict(row, skills=["imaginary"])],
                        [dict(row, experts=["security-review"])], [dict(row, checks=["核对实现"] * 2)]):
            with self.subTest(answers=answers), self.assertRaises(ValueError):
                quality.grade(answers, rules)

    def test_invalid_stdin_returns_nonzero_without_traceback(self):
        for data in ("not json", json.dumps([{"id": "ordinary"}])):
            result = subprocess.run([sys.executable, "-B", quality.__file__, "--grade", "-"],
                                    input=data, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 1)
            self.assertIn("检查失败", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
