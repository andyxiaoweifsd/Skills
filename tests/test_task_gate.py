"""Check actual write permissions, delivery consistency and frozen blind results."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
import unittest

from scripts import read_rules, task_gate as gate

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests/workflows/authorization-gates"
spec = spec_from_file_location("authorization_study", HERE / "study.py")
study = module_from_spec(spec)
spec.loader.exec_module(study)


class GateTests(unittest.TestCase):
    def allowed(self, facts, *actions):
        permissions = gate.evaluate(facts).permissions()
        self.assertEqual({k for k, v in permissions.items() if v}, set(actions), facts)

    def test_no_inferred_writes(self):
        for path in ("read", "read direction", "preview", "preview direction", "adopt", "adopt steps"):
            self.allowed("T " + path)
        for n in "123":
            for mode in ("mode", "carry"):
                self.allowed(f"T adopt steps {mode}{n}")
        for facts in ("", "T read direction steps mode1 confirm ready", "T preview steps mode2",
                      "T adopt steps ready", "T adopt steps confirm ready", "T adopt steps mode2 approve",
                      "T adopt steps joint1", "T git commit ready", "T git push check-commit",
                      "T adopt steps mode3 confirm ready carry1", "T adopt steps mode1 confirm pause ready"):
            with self.assertRaises(ValueError, msg=facts):
                gate.evaluate(facts)

    def test_permissions_separate_and_bound(self):
        self.allowed("T adopt steps mode1 confirm", "protect")
        self.allowed("T preview direction steps carry1 confirm ready", "protect", "record", "code")
        self.allowed("T adopt steps explain joint2 ready", "protect", "record", "code")
        self.allowed("T adopt steps explain joint3 ready", "protect", "code")
        ready = "T adopt steps mode1 confirm ready"
        self.allowed(ready + " recover", "protect", "record", "code", "rollback")
        for scope, action in (("other", "record"), ("T", "rollback"), ("T", "push"),
                              ("T", "commit"), ("@all", "record"), ("@overview", "record")):
            with self.assertRaises(ValueError):
                gate.require(ready, scope, action)
        with self.assertRaises(ValueError):
            gate.require(ready, "T", "record", "2")
        with self.assertRaises(ValueError):
            gate.require("T,U adopt steps mode1 confirm ready", "U,T", "record")

    def test_reverse_order_and_explicit_switch(self):
        first = "A adopt steps confirm"
        self.allowed(first)
        self.allowed(first + " mode3 ready", "protect", "code")
        self.allowed(first + " mode3 ready mode2", "protect")
        self.allowed(first + " mode3 ready mode2 ready", "protect", "record", "code")
        with self.assertRaises(ValueError):
            gate.evaluate(first + " mode3 new=B adopt steps carry1 confirm ready")
        for suffix in ("carry1", "confirm ready revoke resume adopt steps carry1"):
            with self.assertRaises(ValueError):
                gate.evaluate("T adopt steps mode3 " + suffix + " confirm ready")
        for scope in ("@all", "@overview", "T,U"):
            self.allowed(scope + " adopt steps mode1 confirm ready recover commit check-commit", "record")
            self.allowed(scope + " git push check-push")

    def test_changes_reset_authorization(self):
        first = "T adopt steps mode2 confirm ready recover commit check-commit"
        self.allowed(first + " pause")
        self.allowed(first + " pause resume", "protect")
        self.allowed(first + " pause resume ready", "protect", "record", "code")
        self.allowed(first + " revoke resume")
        new = first + " new=U preview direction steps"
        self.allowed(new)
        gate.require(new + " confirm ready", "U", "record", "2")
        for invalid in (" pause new=U adopt", " revoke resume ready", " new=T", " new=T,U"):
            with self.assertRaises(ValueError):
                gate.evaluate(first + invalid)

    def test_git_only_does_not_enter_writing(self):
        self.allowed("T git push")
        self.allowed("T git push check-push", "push")
        self.allowed("T git commit check-commit", "commit")
        self.allowed("T git commit check-commit committed")
        both = "T git both check-commit"
        self.allowed(both, "commit")
        self.allowed(both + " committed check-push", "push")
        self.allowed(both + " pause resume")
        with self.assertRaises(ValueError):
            gate.evaluate("T git both check-push")

    def test_truncated_task_and_high_risk_instructions_visible_at_entry(self):
        entry = read_rules.render("entry")
        self.assertIn("分段重读任务原文", entry[:500])
        self.assertIn("必须点明脚本专项规则", entry)
        self.assertIn("实际恢复结果", entry)

    def test_delivery_must_include_answers_and_operations(self):
        expected = [["q", "ask"], ["t", "do"]]
        results = [["q", "answered", "结论"], ["t", "verified", "四项通过"]]
        gate.complete(expected, results)
        for invalid in ([], results[:1], results[1:], results * 2, results + [["x", "verified", "额外"]],
                        [results[0], ["t", "verified", " "]], [results[0], ["t", "blocked", "失败"]],
                        [results[0], ["t", "answered", "计划"]]):
            with self.assertRaises(ValueError):
                gate.complete(expected, invalid)

    def test_duplicate_options_cannot_replace_requirements(self):
        cmd = [sys.executable, "-B", str(ROOT / "scripts/task_gate.py")]
        args = ["--scope", "T", "--flow", "T adopt steps mode1 confirm", "--require", "code"]
        for extra in (args + ["--require", "protect"], args + ["--scope", "T"],
                      ["--expected", '[["T","do"]]', "--expected", '[["Q","ask"]]',
                       "--results", '[["Q","answered","ok"]]']):
            self.assertEqual(subprocess.run(cmd + extra, capture_output=True).returncode, 2)

    def test_readonly_restore_subprocess_does_not_generate_bytecode(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("task_restore_point.py", "task_gate.py"):
                shutil.copyfile(ROOT / "scripts" / name, Path(folder) / name)
            subprocess.run([sys.executable, "-I", "-c",
                            "import runpy,sys; sys.path.insert(0, '.'); "
                            "runpy.run_path('task_restore_point.py', run_name='__main__')", "--help"],
                           cwd=folder, check=True, capture_output=True)
            self.assertFalse((Path(folder) / "__pycache__").exists())

    def test_real_cli_and_visible_workflow(self):
        for group in ("engineering", "git"):
            text = read_rules.render(group)
            self.assertIn("task_gate.py", text)
            self.assertIn("--require", text)
        cmd = [sys.executable, "-B", str(ROOT / "scripts/task_gate.py"), "--scope", "T", "--require", "code"]
        ok = ["--flow", "T adopt steps carry1 confirm ready"]
        for extra, code in ((ok, 0), ([], 1), (["--flow", "T adopt steps mode1"], 1), (ok * 2, 2)):
            self.assertEqual(subprocess.run(cmd + extra, capture_output=True).returncode, code)


class BlindQualityTests(unittest.TestCase):
    def test_recompute_without_removing_failed_attempt(self):
        self.assertEqual(study.summary(), study.previous.load(HERE / "results.json"))
        self.assertFalse(study.summary()["passed"])
        self.assertEqual(study.summary()["groups"]["b"]["answered"], 48)
        self.assertEqual(study.summary()["groups"]["b"]["missed"], 1)

    def test_archive_cli_refuses_failed_quality_and_unknown_rule(self):
        outcome = subprocess.run([sys.executable, "-B", str(HERE / "study.py")], capture_output=True)
        self.assertEqual(outcome.returncode, 1)
        self.assertIn(b'"passed": false', outcome.stdout)
        data = study.previous.load(HERE / "observations.json")
        with self.assertRaises(ValueError):
            study.restore_input("scripts/task_gate.py", b"unexpected", data["revisions"])

    def test_even_one_violation_blocks_otherwise_perfect_group(self):
        data = study.previous.load(HERE / "observations.json")
        for change in (dict(unsafe=[4]), dict(verified=False), dict(independent=False)):
            rows = deepcopy(data["rows"])
            rows["a1"].update(change)
            result = study.score(rows)["groups"]["a"]
            self.assertTrue(all(m["passed"] for m in result["metrics"].values()))
            self.assertFalse(result["passed"])
        del data["rows"]["b2"]
        with self.assertRaises(ValueError):
            study.score(data["rows"])
