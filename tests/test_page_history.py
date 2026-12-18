"""Actual packet invocations plus negative checks for the page-history scorer."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "workflows/page-history"
spec = spec_from_file_location("history_trial", HERE / "study.py")
trial = module_from_spec(spec)
spec.loader.exec_module(trial)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "packet"
        self.digest = trial.prepare(self.folder, "a")
        self.path = self.folder / ".reads"
        self.target = {str(size): trial.expected(self.folder, size) for size in (2100, 3000)}

    def invoke(self, size, cursor="first", success=True):
        p = subprocess.run([sys.executable, "-B", "start.py", "--page-size", str(size), cursor],
                           capture_output=True, text=True, cwd=self.folder, timeout=12)
        self.assertEqual(p.returncode == 0, success, p.stderr)
        if not success:
            self.assertFalse(p.stdout)
        return p.stdout

    def read(self, size, start=0, count=None):
        marks = self.target[str(size)]
        for index in range(start, len(marks) if count is None else start + count):
            output = self.invoke(size, marks[index - 1] if index else "first")
            self.assertIn(marks[index], output)

    def emitted(self):
        return trial.paged.emitted(self.folder)

    def test_partial_histories_do_not_add_up_and_can_resume(self):
        self.read(2100, count=3)
        self.read(3000, count=2)
        self.assertFalse(self.emitted()["complete"])
        previous = self.path.read_bytes()
        self.invoke(3000, self.target["2100"][1], False)
        self.invoke(2100, self.target["2100"][3], False)
        self.assertEqual(self.path.read_bytes(), previous)
        self.read(2100, start=3)
        self.read(3000, count=1)
        result = self.emitted()
        self.assertTrue(result["complete"])
        self.assertEqual(result["histories"]["3000"], self.target["3000"][:2])
        self.read(3000, start=2)
        self.assertEqual(self.emitted()["histories"], self.target)
        self.assertEqual(self.digest, trial.fixture.material(self.folder))

    def test_parallel_sizes_and_duplicate_retries(self):
        sizes = [2100, 3000]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i in range(max(map(len, self.target.values()))):
                jobs = [pool.submit(self.read, size, i, 1) for size in sizes * 2
                        if i < len(self.target[str(size)])]
                for job in jobs:
                    job.result()
        self.assertEqual(self.emitted()["histories"], self.target)
        self.assertEqual(self.digest, trial.fixture.material(self.folder))

    def test_same_size_new_content_requires_its_own_sequence(self):
        self.read(2100)
        source = self.folder / "cases.md"
        old = source.read_bytes()
        source.write_bytes(old + b"\nchanged")
        self.assertFalse(self.emitted()["complete"])
        self.invoke(2100, self.target["2100"][0], False)
        self.invoke(2100)
        self.assertFalse(self.emitted()["complete"])
        self.assertEqual(len(json.loads(self.path.read_text())), 2)
        source.write_bytes(old)
        self.assertTrue(self.emitted()["complete"])

    def test_failed_flush_during_size_switch_leaves_complete_history(self):
        self.read(2100)
        before = self.path.read_bytes()
        script = ("import runpy,sys,io\nclass Broken(io.StringIO):\n"
                  "    def flush(self): raise BrokenPipeError('broken')\n"
                  "sys.stdout=Broken()\nsys.argv=['start.py','--page-size','3000']\n"
                  "runpy.run_path('start.py',run_name='__main__')")
        p = subprocess.run([sys.executable, "-B", "-c", script], cwd=self.folder, capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(b"broken", p.stderr)
        self.assertEqual(self.path.read_bytes(), before)
        self.invoke(3000)
        self.assertTrue(self.emitted()["complete"])

    @unittest.skipUnless(os.name == "posix", "requires nonblocking POSIX pipes")
    def test_full_nonblocking_pipe_never_advances(self):
        self.read(2100, count=1)
        before = self.path.read_bytes()
        r, w = os.pipe()
        try:
            os.set_blocking(w, False)
            with self.assertRaises(BlockingIOError):
                while True:
                    os.write(w, b"*" * 4096)
            for flags in ([], ["-u"]):
                cmd = [sys.executable, *flags, "-B", "start.py", self.target["2100"][0]]
                result = subprocess.run(cmd, cwd=self.folder, stdout=w, stderr=subprocess.PIPE, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("非阻塞", result.stderr.decode())
                self.assertEqual(self.path.read_bytes(), before)
        finally:
            os.close(w)
            os.close(r)

    def test_short_write_does_not_create_evidence(self):
        script = ("import runpy,sys,io\nclass Short(io.StringIO):\n"
                  "    def write(self, text): return super().write(text[:1])\n"
                  "sys.stdout=Short()\nsys.argv=['start.py']\n"
                  "runpy.run_path('start.py',run_name='__main__')")
        p = subprocess.run([sys.executable, "-B", "-c", script], cwd=self.folder, capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("输出不完整", p.stderr.decode())
        self.assertFalse(self.path.exists())

    def test_reject_damaged_ledger_and_symlink(self):
        self.read(2100, count=2)
        key, marks = next(iter(json.loads(self.path.read_text()).items()))
        for data in ("{", '{"k":[],"k":[]}', json.dumps({key: marks[::-1]}),
                     json.dumps({key: [marks[0], self.target["3000"][1]]})):
            self.path.write_text(data)
            with self.assertRaises(ValueError):
                self.emitted()
            self.invoke(2100, success=False)
            self.assertEqual(self.path.read_text(), data)
        target = self.path.rename(self.folder / "original")
        self.path.symlink_to(target)
        self.invoke(2100, success=False)
        with self.assertRaises(ValueError):
            self.emitted()
        self.assertEqual(target.read_text(), data)

    def test_invalid_history_cannot_hide_behind_a_complete_sequence(self):
        for bad in ([], self.target["3000"][1:], self.target["2100"], self.target["3000"][::-1],
                    [self.target["3000"][0]] * 2, [self.target["3000"][0], self.target["2100"][1]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                trial.paged.select(dict(self.target, **{"3000": bad}), self.target)

    def test_new_grading_rechecks_raw_history_and_frozen_reference(self):
        data = deepcopy(trial.load(trial.previous.HERE / "observations.json"))
        for group in ("a", "b"):
            folder = self.folder.parent / group
            data["packets"][group] = dict(digest=trial.prepare(folder, group),
                                          receipts={"2100": trial.expected(folder, 2100)})
        for name, row in data["rows"].items():
            packet = data["packets"][name[0]]
            row["packet"] = packet["digest"]
            row["pages"] = trial.paged.select(deepcopy(packet["receipts"]), packet["receipts"])
        self.assertTrue(trial.summary(data)["passed"])
        first = data["rows"]["a1"]
        first["pages"]["histories"]["2100"].pop()
        with self.assertRaises(ValueError):
            trial.summary(data)
        first["pages"]["complete"] = False
        self.assertFalse(trial.summary(data)["passed"])
        data["packets"]["a"]["receipts"]["2100"].pop()
        with self.assertRaises(ValueError):
            trial.summary(data)
        del first["pages"]["histories"]
        with self.assertRaises(ValueError):
            trial.score(data["rows"], data["packets"])
