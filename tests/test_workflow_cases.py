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
            self.assertEqual(set(item), {"id", "request"})
            self.assertTrue(item["request"].strip())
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
                           ("typo", "预览并等待"), ("submit", "预览并等待")):
            rule = rules[key]
            selected = {group[0] for group in rule["required"]}
            row = dict(id=key, action=rule["action"], level=rule["levels"][0], checks=rule["checks"],
                       reviews=rule["reviews"], skills=sorted(selected & quality.SKILLS),
                       experts=sorted(selected & quality.EXPERTS), reason="仅验证首轮动作评分")
            with self.subTest(key=key):
                self.assertIn(key, quality.grade([row], {key: rule}))
                self.assertFalse(quality.grade([{**row, "first": first}], {key: rule}))
                for other in set(quality.FIRST_ACTIONS) - {first}:
                    self.assertIn(key, quality.grade([{**row, "first": other}], {key: rule}))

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
