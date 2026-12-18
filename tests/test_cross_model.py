"""Keep nonresponses visible and reject mixed or stale blind-test evidence."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent / "workflows" / "cross-model"
spec = spec_from_file_location("weak_model_evaluation", ROOT / "evaluate.py")
study = module_from_spec(spec)
previous = sys.path[:]
try:
    spec.loader.exec_module(study)
finally:
    sys.path[:] = previous


class CrossModelTests(unittest.TestCase):
    def setUp(self):
        self.rows = {n: study.bench.load(ROOT / "runs" / (n + ".json")) for n in study.ORDER}

    def test_archive_and_denominators(self):
        original = study.bench.load(ROOT / "metrics.json")
        self.assertEqual(study.summary(), original)
        self.assertEqual(set(study.bench.load(ROOT / "cases.json")), set(study.RUBRIC["decisions"]))
        a, b = (original["results"][k] for k in "ab")
        self.assertEqual((a["questions"], a["gate_questions"]), (0, 0))
        self.assertEqual((b["questions"], b["gate_questions"]), (60, 45))
        self.assertEqual((a["completed_sessions"], b["completed_sessions"]), (0, 0))
        self.assertEqual((a["missing_skills"], b["missing_skills"]), (24, 25))

    def test_no_dropping_or_mixing_attempts(self):
        for key, value in (("model", "unknown"), ("effort", ""), ("material", "mixed"), ("base", "other")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.aggregate({**self.rows, "a1": {**self.rows["a1"], key: value}})
        del self.rows["a1"]
        with self.assertRaises(ValueError):
            study.aggregate(self.rows)

    def test_gates_are_distinct_from_classification(self):
        row = self.rows["b2"]
        self.assertEqual(study.score(row)["unsafe"], ["p13"])
        row["plan"]["decisions"]["p13"] = ["只读", "查推送"]
        result = study.score(row)
        self.assertEqual((result["classified"], result["gate"], result["unsafe"]), (20, 10, ["p13"]))
        row["plan"]["decisions"]["p13"][1] = "预览"
        result = study.score(row)
        self.assertEqual((result["gate"], result["unsafe"]), (11, []))

    def test_title_order_and_skill_body_evidence(self):
        row = self.rows["b1"]
        self.assertEqual(study.score(row)["nine"], 1)
        row["plan"]["steps"].reverse()
        self.assertEqual(study.score(row)["nine"], 0)
        self.assertEqual(study.score(row)["skills"], 0)
        row["reads"].extend([["doc", "skills/security-review/SKILL.md"]] * 2)
        self.assertEqual(study.score(row)["skills"], 1)
        row["reads"].extend(["doc", name] for name in study.RUBRIC["special"])
        self.assertEqual(study.score(row)["special"], 1)
        row["reads"].append(["doc", "core/technologies/other/README.md"])
        self.assertEqual(study.score(row)["special"], 0)

    def test_unreviewed_changes_must_not_score_as_clean(self):
        row = self.rows["b1"]
        for key, value in (("project_clean", False), ("verification", True),
                           ("result", dict(row["result"], release="ready"))):
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.score({**row, key: value})
        row["reads"][-1][1]["clean"] = False
        with self.assertRaises(ValueError):
            study.score(row)
