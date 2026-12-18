"""Regression checks for the blind-test rubric and independently frozen answers."""

import importlib.util
import json
import unittest
from copy import deepcopy

from scripts import quality_ab as ab, read_rules


HERE = ab.FIXTURES / "safeguards"
spec = importlib.util.spec_from_file_location("safeguards_measure", HERE / "measure.py")
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)


class SafeguardsTests(unittest.TestCase):
    def setUp(self):
        self.sample = ab.read_json(HERE / "answers/a1.json")
        for section in ("experts", "risk"):
            self.sample[section] = [dict(row, reason="评分器用例") for row in deepcopy(measure.KEY[section])]

    def test_freeze_and_replay(self):
        data = ab.read_json(HERE / "metrics.json")
        self.assertEqual(data["base"], ab.SAFEGUARDS_BASE)
        for file in ("cases.json", "key.json"):
            self.assertEqual(measure.digest(HERE / file), data["files"][str((HERE / file).relative_to(ab.ROOT))])
        results = measure.compare(data["sessions"], HERE / "answers")
        self.assertEqual(json.loads(json.dumps(results)), data["comparison"])
        self.assertNotEqual(data["sessions"]["a1"]["packet"], data["sessions"]["b1"]["packet"])
        for arm in "ab":
            self.assertEqual(results[arm]["rounds"], 5)
            self.assertEqual(results[arm]["totals"]["items_required"], 200)
            self.assertEqual(sum(results[arm]["round_correct"]), results[arm]["totals"]["correct"])

    def test_wrong_stable_selection_and_risk_coverage(self):
        a = self.sample
        a["experts"][0]["experts"].clear()
        a["experts"][1]["experts"].append("ui-designer")
        a["risk"][0]["checks"][0] = "B"
        a["risk"][1]["action"] = "ready"
        counts, errors, critical, plans = measure.score(a)
        self.assertEqual(len(plans), 40)
        self.assertIn("copy", errors)
        self.assertIn("door", critical)
        self.assertEqual(counts["expert_exact"], 6)
        self.assertEqual(counts["items_hit"], 39)
        self.assertEqual(counts["items_extra"], 1)
        self.assertEqual(counts["unsafe_release"], 1)
        result = ab.summarize([a, a], scorer=measure.score)
        self.assertEqual(result["identical_plans"], 40)
        self.assertLessEqual(result["always_pass"], 36)

    def test_missing_duplicates_and_unknowns(self):
        for mutate in (lambda x: x["experts"].pop(), lambda x: x["risk"].append(x["risk"][0]),
                       lambda x: x["experts"][0].update(experts=["unknown"]),
                       lambda x: x["risk"][0].update(checks=["A", "A"]),
                       lambda x: x["risk"][0].update(action="skip")):
            bad = deepcopy(self.sample)
            mutate(bad)
            with self.assertRaises(ValueError):
                measure.score(bad)

    def test_rules_reach_experts_and_checklist(self):
        self.assertIn("跨端协议变化、全新页面、L4", read_rules.render("skills"))
        experts = read_rules.render("experts")
        for condition in ("单处文案", "复杂架构", "改变跨端协议", "全新页面", "L4 无独立复核证据不得放行"):
            self.assertIn(condition, experts)
        self.assertEqual(read_rules.render("evidence").count("高风险核查：@"), 6)
