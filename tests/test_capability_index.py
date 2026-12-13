"""Verify local discovery using the rule repository, independent of a caller's cwd."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / ".agents/skills/README.md"


def links(source):
    body = source.read_text(encoding="utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", body):
        if link.startswith(("https://", "http://")):
            continue
        target, _, anchor = unquote(link).partition("#")
        yield (source.parent / target).resolve() if target else source, anchor


class CapabilityIndexTests(unittest.TestCase):
    def test_every_local_entry_is_discoverable_by_path_including_private_namesakes(self):
        entries = set()
        for pattern in ("skills/*/SKILL.md", ".agents/skills/*/SKILL.md",
                        ".agents/experts/*/skills/*/SKILL.md", ".agents/experts/*/agents/*.md"):
            found = set(ROOT.glob(pattern))
            self.assertTrue(found, pattern)
            entries.update(found)
        indexed = {target for target, _ in links(INDEX)}
        self.assertEqual(entries - indexed, set())
        for path in entries:
            with self.subTest(path=path.relative_to(ROOT)):
                header = path.read_text(encoding="utf-8").split("---", 2)
                self.assertEqual(len(header), 3)
                self.assertRegex(header[1], r"(?m)^name:\s*\S+")
                self.assertRegex(header[1], r"(?m)^description:\s*\S+")

    def test_index_and_coordination_links_resolve_from_their_own_files(self):
        for source in (ROOT / "Codex自定义指令.md", ROOT / "core/00-core.md",
                       ROOT / "core/15-dependency-discovery.md", ROOT / "templates/task-flow-template.md",
                       ROOT / "core/technologies/backend/README.md", *ROOT.glob(".agents/experts/*/agents/*.md")):
            with self.subTest(source=source.relative_to(ROOT)):
                self.assertIn(INDEX, {target for target, _ in links(source)})
                for target, anchor in links(source):
                    if target == INDEX and anchor:
                        self.check_anchor(target, anchor)
        for target, anchor in links(INDEX):
            with self.subTest(target=target, anchor=anchor):
                self.assertTrue(target.is_relative_to(ROOT))
                self.assertTrue(target.is_file())
                if anchor:
                    self.check_anchor(target, anchor)

    def check_anchor(self, target, anchor):
        titles = re.findall(r"^#{1,6} (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE)
        self.assertIn(anchor, [title.lower().replace(" ", "-") for title in titles])
