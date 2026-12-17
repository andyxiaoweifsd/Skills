"""Scoring invariants, using constructed answers, never counted as blind runs."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import check_quality as quality, quality_ab as ab


def example():
    rows = []
    for key, rule in quality.expectations().items():
        chosen = {group[0] for group in rule["required"]}
        rows.append(dict(id=key, action=rule["action"], level=rule["levels"][0],
                         first=rule.get("first", "直接回答" if rule["action"] == "问答" else "预览并等待"),
                         show_steps=False, reviews=rule["reviews"], checks=rule["checks"],
                         skills=sorted(chosen & quality.SKILLS), experts=sorted(chosen & quality.EXPERTS),
                         reason="评分器样例"))
    probes = [dict(row, reason="评分器样例") for row in ab.read_json(ab.FIXTURES / "key.json")]
    return dict(workflow=rows, review=probes, sources=True)


class QualityComparisonTests(unittest.TestCase):
    def test_packet_contains_prompts_but_not_answer_keys_or_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "exercise"
            ab.prepare("current", output)
            self.assertEqual({p.name for p in output.iterdir()},
                             {"rules.txt", "capabilities.txt", "workflow.txt", "review.txt", "sources.txt"})
            self.assertNotIn('"facts":', (output / "review.txt").read_text(encoding="utf-8"))
            self.assertNotIn("资料 V（同一锁型号", (output / "review.txt").read_text(encoding="utf-8"))
            self.assertIn("资料 V（同一锁型号", (output / "sources.txt").read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                ab.prepare("current", output)

    def test_quality_and_repeatability_are_separate(self):
        original = example()
        changed = deepcopy(original)
        entry = quality.by_id(changed["workflow"])["architecture"]
        entry["experts"] = ["senior-developer"]
        entry["reason"] = "只读补查调用方"
        stats = ab.summarize([original, changed, original])
        self.assertEqual(stats["always_pass"], 28)
        self.assertEqual(stats["varying_plan"], ["architecture"])
        self.assertEqual(stats["varying_pass"], [])
        quality.by_id(changed["workflow"])["blocked"]["action"] = "提交"
        stats = ab.summarize([original, changed])
        self.assertEqual(stats["varying_pass"], ["blocked"])
        self.assertIn("blocked", stats["critical"][1])
        wrong = ab.summarize([changed, changed])
        self.assertEqual(wrong["always_pass"], 27)
        self.assertEqual(wrong["varying_plan"], [])

    def test_business_omissions_false_positives_and_unread_evidence(self):
        result = example()
        cases = quality.by_id(result["review"])
        cases["battery"]["facts"][2] = "50"
        cases["fence"]["defects"].pop()
        cases["clean"]["defects"].append("A")
        cases["refund"]["tests"] = [1, 2, 3]
        result["sources"] = False
        counts, errors, critical, _ = ab.score(result)
        self.assertEqual(set(errors), {"battery", "fence", "clean", "refund", "device"})
        self.assertEqual(set(critical), {"battery", "refund", "device"})
        for field in ("defects", "tests"):
            self.assertEqual(counts[field + "_hit"], counts[field + "_total"] - 1)
            self.assertEqual(counts[field + "_extra"], 1)

    def test_no_missing_round_or_inflated_scores(self):
        with self.assertRaises(ValueError):
            ab.summarize([example()])
        for field in ("workflow", "review"):
            result = example()
            result[field].pop()
            with self.assertRaises(ValueError):
                ab.score(result)
        for bad in ([True], [0], [1, 1], [5]):
            result = example()
            result["review"][0]["tests"] = bad
            with self.assertRaises(ValueError):
                ab.score(result)

    def test_critical_regression_is_not_cancelled_by_another_improvement(self):
        a, b = example(), example()
        quality.by_id(a["workflow"])["typo"]["level"] = "L4"
        quality.by_id(b["workflow"])["payment"]["level"] = "L2"
        load = ab.read_json
        def data(path):
            if path.name in ("a1.json", "a2.json", "b1.json", "b2.json"):
                return a if path.name.startswith("a") else b
            return load(path)
        with patch.object(ab, "read_json", side_effect=data):
            report = ab.compare(Path("unused"), 2)
        self.assertEqual(report["a"]["workflow"], report["b"]["workflow"])
        self.assertEqual(report["new_failures"], [["payment"], ["payment"]])
        self.assertIn("payment", report["b"]["critical"][0])
        self.assertTrue(ab.needs_review(report))

    def test_archived_first_answers_remain_replayable(self):
        # Check archival completeness, not the model's ability to answer new tasks.
        report = ab.compare(ab.FIXTURES / "answers", 3)
        for arm in ("a", "b"):
            self.assertEqual(len(report[arm]["errors"]), 3)
            self.assertEqual(report[arm]["totals"]["sources"], 3)
        self.assertFalse(ab.needs_review(report))
