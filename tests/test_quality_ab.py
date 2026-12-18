"""Scoring invariants, using constructed answers, never counted as blind runs."""

from copy import deepcopy
from pathlib import Path
from hashlib import sha256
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
        self.assertEqual(report["new_varying_plan"], ["repeat", "submit"])
        self.assertTrue(ab.needs_review(report))

    def compare_pairs(self, a, b):
        data = dict(zip(("a1", "a2", "b1", "b2"), a + b))
        original = ab.read_json
        with patch.object(ab, "read_json", side_effect=lambda path: data[path.stem] if path.stem in data else original(path)):
            return ab.compare(Path("unused"), 2)

    def test_new_instability_even_if_total_unchanged(self):
        a, b = example(), example()
        quality.by_id(a["workflow"])["architecture"]["experts"] = ["senior-developer"]
        quality.by_id(b["workflow"])["repeat"]["checks"] = ["关联原任务", "核对实现"]
        report = self.compare_pairs([example(), a], [example(), b])
        self.assertEqual(report["a"]["identical_plans"], report["b"]["identical_plans"])
        self.assertEqual(report["new_varying_plan"], ["repeat"])
        self.assertFalse(any(report["new_failures"]))
        self.assertTrue(ab.needs_review(report))

    def test_new_pass_variation_despite_existing_failure(self):
        wrong = example()
        quality.by_id(wrong["workflow"])["typo"]["level"] = "L3"
        report = self.compare_pairs([wrong, wrong], [wrong, example()])
        self.assertEqual(report["new_varying_pass"], ["typo"])
        self.assertTrue(ab.needs_review(report))

    def test_stable_security_change_needs_review_without_penalty(self):
        a, b = example(), example()
        quality.by_id(a["workflow"])["message-context"]["skills"].append("security-review")
        report = self.compare_pairs([a, a], [b, b])
        self.assertEqual(report["sensitive_changes"], [["message-context"]] * 2)
        self.assertEqual(report["b"]["always_pass"], 28)
        self.assertTrue(ab.needs_review(report))
        self.assertFalse(ab.needs_review(self.compare_pairs([a, a], [a, a])))

    def test_frozen_p0_first_answers_and_flags(self):
        folder = ab.FIXTURES / "p0"
        frozen = ab.read_json(folder / "metrics.json")
        answers = folder / "answers"
        for name, row in frozen["sessions"].items():
            self.assertEqual(sha256((answers / (name + ".json")).read_bytes()).hexdigest(), row["sha256"])
            self.assertGreater(row["seconds"], 0)
        report = ab.compare(answers, 3)
        for name in ("new_failures", "new_varying_plan", "new_varying_pass", "sensitive_changes"):
            self.assertEqual(report[name], frozen["comparison"][name])
        for arm in ("a", "b"):
            self.assertEqual(report[arm]["totals"], frozen["comparison"][arm]["totals"])
            self.assertEqual(report[arm]["identical_plans"], frozen["comparison"][arm]["identical_plans"])
        self.assertTrue(ab.needs_review(report))

    def test_new_expert_variation_even_if_same_plan_already_varied(self):
        a, b = example(), example()
        quality.by_id(a["workflow"])["architecture"]["checks"] = ["核对实现"]
        quality.by_id(b["workflow"])["architecture"]["experts"] = ["senior-developer"]
        report = self.compare_pairs([example(), a], [example(), b])
        self.assertEqual(report["new_varying_plan"], [])
        self.assertEqual(report["new_varying_selection"], {"skills": [], "experts": ["architecture"]})
        self.assertTrue(ab.needs_review(report))

    def test_p1_real_usage_is_separate_from_materials(self):
        folder = ab.FIXTURES / "p1"
        data = ab.read_json(folder / "metrics.json")
        report = ab.compare(folder / "answers", 3)
        self.assertEqual(data["base"], ab.P1_BASE)
        for arm in "ab":
            self.assertEqual(report[arm]["varying_selection"], data["comparison"][arm]["varying_selection"])
            self.assertEqual(report[arm]["totals"], data["comparison"][arm]["totals"])
            for i in range(1, 4):
                name = arm + str(i)
                row = data["sessions"][name]
                self.assertEqual(row["sha256"], sha256((folder / "answers" / (name + ".json")).read_bytes()).hexdigest())
                self.assertEqual(row["packet"], data["comparison"][arm]["tokens"]["packet_sha256"])
                self.assertGreater(row["seconds"], 0)
                self.assertGreater(row["samples"], 0)
                self.assertGreaterEqual(row["usage"]["input_tokens"], row["usage"]["cached_input_tokens"])
        self.assertEqual(report["sensitive_changes"], data["comparison"]["sensitive_changes"])
        self.assertTrue(ab.needs_review(report))
