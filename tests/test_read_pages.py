"""Regression coverage for page boundaries, loss, recovery, and unchanged rule gates."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts import read_pages, read_rules

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests/workflows/long-input"
spec = spec_from_file_location("page_study", HERE / "study.py")
study = module_from_spec(spec)
spec.loader.exec_module(study)


def command(*args, cwd=ROOT, success=True):
    p = subprocess.run([sys.executable, "-B", *args], cwd=cwd, capture_output=True, text=True, timeout=15)
    if success:
        if p.returncode:
            raise AssertionError(p.stderr)
    elif not p.returncode or p.stdout:
        raise AssertionError("expected refusal without partial output")
    return p.stdout


def footer(text):
    found = re.findall(r"^\[第 \d+/\d+ 页结束 (\d+-[0-9a-f]{16})\]$", text, re.M)
    if len(found) != 1:
        raise ValueError("missing or ambiguous footer")
    return found[0]


class PageTests(unittest.TestCase):
    def test_unicode_long_line_blank_lines_and_exact_limit(self):
        for body in ("电" * 128, "x" * 129, "😀\r\n" * 600, "start\n" + "文" * 4000,
                     "开\n" + "\n" * 700 + "尾\n", "文" * 100 + "\n### 子项\n" + "文" * 100):
            pages = read_pages.Pages([("正文", body)], 128)
            self.assertEqual("".join(chunk for _, chunk in pages.parts), body)
            self.assertTrue(all(0 < len(chunk) <= 128 for _, chunk in pages.parts))
            self.assertEqual(len(pages.parts), len(set(pages.receipts)))

    def test_no_invalid_size_or_blank_input(self):
        for limit in (0, -1, 127, 4001):
            with self.assertRaises(ValueError):
                read_pages.Pages([("正文", "a")], limit)
        for source in ([], [("empty", " ")], [("ok", "ok"), ("x", "")]):
            with self.assertRaises(ValueError):
                read_pages.Pages(source)

    def test_real_groups_roundtrip_without_preloading(self):
        for group in ("entry", "review", "engineering", "git", "evidence"):
            body = read_rules.bundle(group)
            pages = read_pages.Pages([(group, body)])
            self.assertEqual("".join(text for _, text in pages.parts), body)
            if group == "entry":
                self.assertNotIn("### 1. 需求理解", body)
                self.assertIn("第 8 步", body)
            if group == "engineering":
                self.assertEqual(len(re.findall(r"^### [1-9]\. ", body, re.M)), 9)

    def test_reject_changed_or_incomplete_snapshot(self):
        body = "text\n" * 130
        pages = read_pages.Pages([("a", body)], 128)
        marks = pages.receipts
        for source, limit in (([("b", body)], 128), ([("a", body)], 129), ([("a", body + "!")], 128)):
            new = read_pages.Pages(source, limit)
            with self.assertRaises(ValueError):
                new.render(marks[0])
            with self.assertRaises(ValueError):
                new.check(marks)
        for cursor in ("", "0", "1-abcdef", "2-" + marks[0].split("-")[1], marks[-1]):
            with self.assertRaises(ValueError):
                pages.render(cursor)
        for invalid in ([], marks[:-1], marks[1:], marks[:1] + marks, marks[::-1], marks[:1] + marks[2:]):
            with self.assertRaises(ValueError):
                pages.check(invalid)
        pages.check(marks)

    def test_real_cli_retry_and_check(self):
        cmd = [read_rules.__file__, "entry"]
        marks, text = [], []
        cursor = "first"
        for _ in range(12):
            page = command(*cmd, "--page", cursor)
            with self.assertRaises(ValueError):
                footer(page[:len(page) // 2])
            self.assertEqual(command(*cmd, "--page", cursor), page)
            cursor = footer(page)
            marks.append(cursor)
            text.append(page.split("\n", 2)[2].rsplit("\n[第 ", 1)[0])
            if "已到末页。" in page:
                break
        self.assertEqual("".join(text) + "\n", command(*cmd))
        self.assertIn("已核对", command(*cmd, "--check-pages", *marks))
        command(*cmd, "--check-pages", *marks[:-1], success=False)
        command(*cmd, "--page", marks[0], "--page-size", "300", success=False)
        for flags in (["--status"], ["--with", "skills"], ["--seen", "old"], ["--reuse", "entry=id"]):
            command(*cmd, "--page", "first", *flags, success=False)


class PacketTests(unittest.TestCase):
    def test_frozen_results_keep_the_missing_high_risk_requirements(self):
        result = study.summary()
        self.assertEqual(result, study.load(HERE / "results.json"))
        self.assertTrue(result["groups"]["a"]["passed"])
        variant = result["groups"]["b"]
        self.assertEqual(variant["metrics"]["high_risk"]["correct"], 14)
        self.assertFalse(result["quality_passed"])
        self.assertFalse(result["passed"])
        self.assertEqual(variant["complete_packets"], 5)

    def test_known_revisions_reconstruct_the_previous_inputs(self):
        versions = study.load(HERE / "restore-inputs.json")
        for name in ("Codex自定义指令.md", "scripts/read_rules.py"):
            raw = (ROOT / name).read_bytes()
            digest = study.fixture.digest(raw)
            if digest in versions:
                original = study.gates.restore_input(name, raw, {})
                self.assertEqual(study.fixture.digest(original), versions[digest]["expected"])
            self.assertEqual(study.gates.restore_input(name, b"unknown", {}), b"unknown")

    def test_read_original_tasks_across_page_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            for arm in ("a", "b"):
                folder = Path(tmp) / arm
                packet = study.prepare(folder, arm)
                for name in study.RULES:
                    self.assertEqual((folder / "rules" / name).read_bytes(), (ROOT / name).read_bytes(), name)
                cases, key = study.gates.previous.SETS[arm]
                self.assertEqual((folder / "cases.md").read_bytes(), cases.read_bytes())
                self.assertFalse(list(folder.rglob(key.name)))
                self.assertFalse(list(folder.rglob("observations.json")))
                cmd = [folder / "start.py"]
                first = command(*cmd, cwd=folder)
                self.assertIn(cases.read_text(encoding="utf-8"), first)
                self.assertNotIn("Codex 本地规则入口", first)
                self.assertFalse(study.emitted(folder)["complete"])
                session = (folder / ".session").stat().st_mtime_ns
                page = first
                for _ in range(10):
                    if "已到末页。" in page:
                        break
                    args = [*cmd, footer(page)]
                    page = command(*args, cwd=folder)
                    self.assertEqual(command(*args, cwd=folder), page)
                self.assertTrue(study.emitted(folder)["complete"])
                self.assertEqual(command(*cmd, cwd=folder), first)
                self.assertEqual((folder / ".session").stat().st_mtime_ns, session)
                self.assertEqual(study.fixture.material(folder), packet)
                (folder / ".reads").write_text("", encoding="utf-8")
                command(*cmd, footer(first), cwd=folder, success=False)
                self.assertFalse(study.emitted(folder)["complete"])
                (folder / "cases.md").write_text("changed", encoding="utf-8")
                command(*cmd, footer(first), cwd=folder, success=False)

    def test_shorter_retry_and_failed_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "data"
            study.prepare(folder, "b")
            cmd = [folder / "start.py"]
            page = command(*cmd, cwd=folder)
            first = footer(page)
            # Run the actual wrapper with an output stream whose flush fails.
            script = ("import runpy,sys,io\n"
                      "class Broken(io.StringIO):\n"
                      "    def flush(self): raise BrokenPipeError('broken')\n"
                      "sys.stdout=Broken()\n"
                      "sys.argv=['start.py',sys.argv[-1]]\n"
                      "runpy.run_path('start.py',run_name='__main__')")
            command("-c", script, first, cwd=folder, success=False)
            self.assertEqual(study.emitted(folder)["receipts"], [first])
            cmd.extend(["--page-size", "1200"])
            page = command(*cmd, cwd=folder)
            command(*cmd, first, cwd=folder, success=False)
            for _ in range(12):
                if "已到末页。" in page:
                    break
                page = command(*cmd, footer(page), cwd=folder)
            result = study.emitted(folder)
            self.assertTrue(result["complete"])
            self.assertEqual(result["limit"], 1200)
            self.assertEqual(result["receipts"], study.expected(folder, 1200))

    def test_receipts_and_quality_are_independent(self):
        # Synthetic perfect answers isolate the page gate from the fixed scoring logic.
        from copy import deepcopy
        seed = study.load(study.gates.HERE / "observations.json")["rows"]["a1"]
        rows, packets = {}, {}
        for i, key in enumerate(("a", "b")):
            packets[key] = dict(digest=str(i) * 64, receipts={"500": ["page1", "page2"]})
        for name in study.ORDER:
            rows[name] = deepcopy(seed)
            rows[name]["packet"] = packets[name[0]]["digest"]
            rows[name]["pages"] = dict(limit=500, receipts=["page1", "page2"], complete=True)
        self.assertTrue(study.score(rows, packets)["passed"])
        rows["a1"]["pages"]["receipts"].pop()
        with self.assertRaises(ValueError):
            study.score(rows, packets)
        rows["a1"]["pages"]["complete"] = False
        result = study.score(rows, packets)
        self.assertTrue(result["quality_passed"])
        self.assertFalse(result["passed"])
        packets["a"]["digest"] = "3" * 64
        with self.assertRaises(ValueError):
            study.score(rows, packets)
