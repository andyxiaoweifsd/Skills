"""Exercise the actual catalog from the rule repository, not the caller's cwd."""

import json
import unittest

from scripts.check_skills import INDEX, LOCK, ROOT, links, verify


class CapabilityIndexTests(unittest.TestCase):
    def test_catalog_and_package_integrity(self):
        lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
        skills, roles, shared = verify(ROOT, lock)
        self.assertGreater(skills, shared)
        self.assertGreater(roles, 0)
        self.assertGreater(shared, 0)

    def test_index_and_coordination_links_resolve_from_their_own_files(self):
        for source in (ROOT / "Codex自定义指令.md", ROOT / "core/00-core.md",
                       ROOT / "core/15-dependency-discovery.md", ROOT / "templates/task-flow-template.md",
                       ROOT / "core/technologies/backend/README.md", *ROOT.glob(".agents/experts/*/agents/*.md")):
            with self.subTest(source=source.relative_to(ROOT)):
                self.assertIn(ROOT / INDEX, {target for _, target, _ in links(source)})
