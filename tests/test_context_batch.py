import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import context_batch as batch


class ContextBatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "a.txt"
        self.source.write_text("one\ntwo\nthree\nfour\n")
        self.requests = [("a.txt", 1, 2), ("./a.txt", 2, 3), ("a.txt", 1, 2), ("a.txt", 4, 4)]

    def test_merge_once_and_only_refresh_changed_range(self):
        with patch.object(batch, "lines", wraps=batch.lines) as reads:
            result = batch.render(self.root, self.requests, "current")
            reads.assert_called_once()
        self.assertEqual(result.count("two"), 1)
        seen = re.findall("[a-f0-9]{32}", result)
        self.assertEqual(len(seen), 2)
        self.assertEqual(batch.render(self.root, self.requests, "current", seen).count("原文未变"), 2)
        self.source.write_text("one\ntwo!\nthree\nfour\n")
        update = batch.render(self.root, self.requests, "current", seen)
        self.assertIn("two!", update)
        self.assertNotIn("four", update)
        self.assertIn("four", batch.render(self.root, self.requests, "other", seen))
        self.assertIn("four", batch.render(self.root, self.requests, None))
        with self.assertRaises(ValueError):
            batch.render(self.root, self.requests, None, seen)
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "a.txt").write_bytes(self.source.read_bytes())
            self.assertIn("four", batch.render(Path(other), self.requests, "current", seen))

    def test_git_status_is_always_live(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        first = batch.render(self.root, self.requests, "current", status=True)
        (self.root / "b.txt").touch()
        second = batch.render(self.root, self.requests, "current", re.findall("[a-f0-9]{32}", first), True)
        self.assertNotIn("b.txt", first)
        self.assertIn("?? b.txt", second)
        self.assertNotIn("two", second)

    def test_refuse_unsafe_and_incomplete_reads(self):
        (self.root / "alias").symlink_to(self.source)
        (self.root / "link").symlink_to(self.root)
        (self.root / "bin").write_bytes(b"x\0y")
        for bad in ("../a", ".git/config", ".GIT/HEAD", str(self.source), "alias", "link/a.txt", "bin"):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                batch.render(self.root, [(bad, 1, 1)], "current")
        for first, last in ((0, 1), (1, 5), (2, 1)):
            with self.assertRaises(ValueError):
                batch.render(self.root, [("a.txt", first, last)], "current")
        with patch.object(batch, "MAX_OUTPUT", 5), self.assertRaises(ValueError):
            batch.render(self.root, self.requests, "current")
