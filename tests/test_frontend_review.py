"""The shared review package must work outside the upstream checkout."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote


class FrontendReviewTests(unittest.TestCase):
    def test_reachable_local_references_are_packaged(self):
        root = Path(__file__).resolve().parents[1] / ".agents/skills/frontend-code-review"
        visited = set()
        pending = [root / "SKILL.md"]
        while pending:
            page = pending.pop()
            if page in visited:
                continue
            visited.add(page)
            body = page.read_text(encoding="utf-8")
            links = re.findall(r"^\[[^\]]+\]:\s*(\S+)|\]\(([^)]+)\)", body, re.MULTILINE)
            for definition, inline in links:
                target = (definition or inline).split("#", 1)[0]
                if not target or target.startswith(("https://", "http://")):
                    continue
                path = (page.parent / unquote(target)).resolve()
                with self.subTest(page=page.name, target=target):
                    self.assertTrue(path.is_relative_to(root), "引用依赖外部仓库布局")
                    self.assertTrue(path.is_file(), "缺少审查资料")
                    if path.suffix == ".md":
                        pending.append(path)
        self.assertEqual(visited, set(root.rglob("*.md")))
