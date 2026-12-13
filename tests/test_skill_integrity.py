"""Negative integrity cases without changing installed resources."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_skills import INDEX, SHARED, fingerprint, verify


class SkillIntegrityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.package = self.root / SHARED / "example"
        self.package.mkdir(parents=True)
        self.entry = self.package / "SKILL.md"
        self.entry.write_text("---\nname: example\ndescription: Fixture\nmetadata:\n  version: '1.2'\n---\n[guide](guide.md)\n")
        self.resource = self.package / "guide.md"
        self.resource.write_text("Guide\n")
        self.script = self.package / "run.py"
        self.script.write_text("pass\n")
        (self.root / INDEX).write_text("[example](example/SKILL.md)\n")
        (self.root / "Codex自定义指令.md").write_text("# Rules\n")
        self.info = {"version": "1.2.0", "repository": "local", "commit": "1" * 40,
                     "content_sha256": fingerprint(self.package), "required_files": ["run.py"]}
        self.lock = {"schema_version": 1, "skills": {"example": self.info}}

    def test_package_drift_refresh_and_missing_runtime(self):
        self.assertEqual(verify(self.root, self.lock), (1, 0, 1))
        self.script.write_text("pass # updated\n")
        with self.assertRaisesRegex(ValueError, "指纹"):
            verify(self.root, self.lock)
        verify(self.root, self.lock, ["example"])
        verify(self.root, self.lock)
        self.script.unlink()
        with self.assertRaisesRegex(ValueError, "必要资源"):
            verify(self.root, self.lock, ["example"])

    def test_version_source_and_broken_link(self):
        for key, bad in (("version", "1.3"), ("commit", "not-pinned")):
            good = self.info[key]
            self.info[key] = bad
            with self.assertRaises(ValueError):
                verify(self.root, self.lock)
            self.info[key] = good
        self.resource.unlink()
        with self.assertRaisesRegex(ValueError, "引用失效"):
            verify(self.root, self.lock, ["example"])

    def test_catalog_omission_and_duplicate_private_copy(self):
        index = self.root / INDEX
        index.write_text("# Empty\n")
        with self.assertRaisesRegex(ValueError, "未收录"):
            verify(self.root, self.lock)
        private = self.root / ".agents/experts/owner/skills/example/SKILL.md"
        private.parent.mkdir(parents=True)
        private.write_bytes(self.entry.read_bytes())
        with self.assertRaisesRegex(ValueError, "重复"):
            verify(self.root, self.lock)

    def test_plugin_cannot_keep_a_removed_skill_path(self):
        folder = self.root / ".agents/experts/owner"
        (folder / "agents").mkdir(parents=True)
        (folder / "agents/owner.md").write_text("---\nname: owner\ndescription: Owner\n---\n")
        (folder / ".codebuddy-plugin").mkdir()
        manifest = {"agents": ["./agents/owner.md"], "skills": ["./skills/removed"]}
        (folder / ".codebuddy-plugin/plugin.json").write_text(json.dumps(manifest))
        with (self.root / INDEX).open("a") as stream:
            stream.write("[owner](../experts/owner/agents/owner.md)\n")
        with self.assertRaisesRegex(ValueError, "插件清单"):
            verify(self.root, self.lock)
