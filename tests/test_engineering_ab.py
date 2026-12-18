"""Audit stored measurements without executing agent code or reading private sessions."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests/workflows/engineering-ab"
SPEC = importlib.util.spec_from_file_location("engineering_ab", HERE / "bench.py")
bench = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bench)


class EngineeringABTests(unittest.TestCase):
    def setUp(self):
        self.rows = {k: bench.load(HERE / "runs" / (k + ".json")) for k in bench.RUNS}

    def test_archive_and_first_results(self):
        frozen = bench.load(HERE / "metrics.json")
        self.assertEqual(frozen["base"], bench.BASE)
        output = subprocess.check_output([sys.executable, "-B", bench.__file__])
        self.assertEqual(json.loads(output), frozen["results"])
        for item in self.rows.values():
            self.assertTrue(item["patch"].startswith("diff --git "))
            self.assertEqual(item["patch"].count("diff --git "), 3)
            for name in bench.TARGET:
                self.assertIn(" b/" + name, item["patch"])
            self.assertGreater(item["tests"], 10)
            m = item["measurement"]
            self.assertGreaterEqual(m["tool_calls"], m["tool_rounds"])
            self.assertEqual(m["usage"]["total_tokens"], m["usage"]["input_tokens"] + m["usage"]["output_tokens"])
            self.assertGreaterEqual(m["usage"]["input_tokens"], m["usage"]["cached_input_tokens"])
            self.assertNotRegex(json.dumps(item), r"/Users/|/var/folders/|CODEX_THREAD_ID|thread\.txt")

    def test_no_partial_runs_or_missing_or_fabricated_checks(self):
        for key in ("a4", "b1"):
            modified = deepcopy(self.rows)
            del modified[key]
            with self.assertRaises(ValueError):
                bench.aggregate(modified)
        item = self.rows["a1"]
        item["covered"]["安全审查"] = 999
        with self.assertRaises(ValueError):
            bench.score(item)
        item["covered"] = {}
        del item["checks"]["rollback"]["--app"]
        with self.assertRaises(ValueError):
            bench.score(item)

    def test_stable_failures_are_not_correct(self):
        modified = deepcopy(self.rows)
        for key, row in modified.items():
            if key[0] == "b":
                row["checks"]["log"]["once"] = False
                row["answer"]["log"].update(experts=["senior-developer"], level="L2")
        stats = bench.aggregate(modified)["b"]
        self.assertIn("log", stats["identical"])
        self.assertLessEqual(stats["correct"], 5)
        self.assertLessEqual(stats["experts"], 5)
        modified["b3"]["checks"]["log"]["once"] = True
        self.assertNotIn("log", bench.aggregate(modified)["b"]["identical"])

    def test_material_mismatch_and_missing_counters_stop_aggregation(self):
        for field in ("material", "base"):
            row = deepcopy(self.rows)
            row["b5"][field] = "different"
            with self.assertRaises(ValueError):
                bench.aggregate(row)
        self.rows["b3"]["measurement"]["tool_rounds"] = 0
        with self.assertRaises(ValueError):
            bench.aggregate(self.rows)
