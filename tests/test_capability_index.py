"""Exercise the actual catalog from the rule repository, not the caller's cwd."""

import json
import unittest

from scripts.check_skills import INDEX, LOCK, ROOT, links, verify


class CapabilityIndexTests(unittest.TestCase):
    def test_prompt_preview_is_reachable_before_loading_engineering_rules(self):
        entry = ROOT / "Codex自定义指令.md"
        preview = ROOT / "skills/prompt-optimization/SKILL.md"
        destinations = [target for _, target, _ in links(entry)]
        self.assertTrue(preview.is_file())
        self.assertIn(preview, destinations)
        for later in ("core/00-core.md", "core/10-task-flow.md", "templates/task-flow-template.md", INDEX):
            with self.subTest(later=later):
                self.assertLess(destinations.index(preview), destinations.index(ROOT / later))
        anchor = "提示词预览与方向确认"
        self.assertIn(f"### {anchor}", entry.read_text(encoding="utf-8").splitlines())
        for source in (ROOT / "core/00-core.md", ROOT / "templates/task-flow-template.md"):
            self.assertIn((entry, anchor), {(target, fragment) for _, target, fragment in links(source)})

    def test_prompt_dialog_leaves_the_third_slot_for_native_text_input(self):
        skill = (ROOT / "skills/prompt-optimization/SKILL.md").read_text(encoding="utf-8")
        # The host appends the editable answer to the choices in the tool payload.
        payload = skill.partition("```json\n")[2].partition("\n```")[0]
        self.assertTrue(payload, "缺少方向确认弹窗参数")
        questions = json.loads(payload)["questions"]
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["options"], ["确认", "使用原文"])
        self.assertIn("调整", questions[0]["title"])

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
