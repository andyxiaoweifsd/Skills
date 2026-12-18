"""Risk routing, authorization boundaries and offline checks for the blind study."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts import read_rules as rules

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "tests/workflows/risk-gates/study.py"
spec = spec_from_file_location("risk_study", STUDY)
study = module_from_spec(spec)
spec.loader.exec_module(study)


class MatchingTests(unittest.TestCase):
    def test_each_impact_requires_actual_instructions_and_independent_role(self):
        self.assertEqual(set(rules.L4_EFFECTS), set(
            "payment access unlock sensitive destructive rollback-script migration release other-l4".split()))
        self.assertEqual(tuple(rules.L4_SKILLS), study.SKILLS[:5])
        for effect in rules.L4_EFFECTS:
            with self.subTest(effect=effect):
                text = rules.bundle("engineering", impacts=[effect])
                self.assertTrue(text.startswith("[L4] "))
                self.assertIn("### 高风险验证", text)
                self.assertIn("未委派", text)
                for name in study.SKILLS[:5]:
                    self.assertEqual(text.count(f"[skills/{name}/SKILL.md "), 1)
                self.assertEqual(text.count("[.agents/experts/senior-developer/agents/senior-developer.md "), 1)
                self.assertEqual("技术专项  core/technologies/scripts/README.md" in text,
                                 effect == "rollback-script")

    def test_mixed_scope_union_is_deterministic(self):
        items = ["access", "unlock", "api-change", "new-page", "windows-integration"]
        mixed = rules.bundle("engineering", impacts=items)
        self.assertEqual(mixed, rules.bundle("engineering", impacts=[*reversed(items), "access"]))
        self.assertEqual(mixed.count("[skills/api-contract-review/SKILL.md "), 1)
        for name in study.ROLES:
            self.assertEqual(mixed.count(f"[.agents/experts/{name}/agents/{name}.md "), 1)

    def test_no_elevation_or_indirect_execution(self):
        for group in ("entry", "review", "ability", "mode1", "mode3", "skills", "experts"):
            with self.assertRaises(ValueError):
                rules.bundle(group, impacts=["access"])
        for impacts in (["api-change"], ["new-page", "windows-integration"], ["access", "bogus"]):
            with self.assertRaises(ValueError):
                rules.bundle("engineering", impacts=impacts)
        self.assertNotIn("[L4]", rules.bundle("engineering"))
        self.assertNotIn("### 1. 需求理解", rules.bundle("git", impacts=["payment"]))

    def test_group_fingerprint_cannot_skip_high_risk_requirements(self):
        fingerprint = rules.bundle("engineering").split("]")[0].split()[1]
        result = rules.bundle("engineering", seen=[fingerprint], impacts=["migration", "release"])
        for marker in ("未变", "备份及恢复验证", "### 高风险验证", "[skills/security-review/SKILL.md "):
            self.assertIn(marker, result)

    def test_missing_ambiguous_unsafe_and_empty_entries_produce_no_partial_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "rules"
            for name in study.RULES:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            script = root / "scripts/read_rules.py"
            def invoke(expected):
                result = subprocess.run([sys.executable, "-B", script, "engineering",
                                         "--impact", "rollback-script", "--impact", "access"],
                                        capture_output=True, cwd=root, text=True, timeout=20)
                self.assertEqual(result.returncode == 0, expected)
                self.assertEqual(bool(result.stdout), expected)
                if not expected:
                    self.assertIn("读取失败", result.stderr)
            invoke(True)
            entry = root / "skills/security-review/SKILL.md"
            clone = root / ".agents/skills/security-review/SKILL.md"
            clone.parent.mkdir()
            shutil.copyfile(entry, clone)
            invoke(False)
            clone.unlink()
            entry.write_text("")
            invoke(False)
            entry.unlink()
            invoke(False)
            entry.symlink_to(root / "skills/test-verification/SKILL.md")
            invoke(False)
            entry.unlink()
            shutil.copyfile(ROOT / entry.relative_to(root), entry)
            (root / "core/technologies/scripts/README.md").write_text(" ")
            invoke(False)

    def test_same_name_cannot_replace_required_role_or_skill(self):
        cases = (
            (".agents/experts/senior-developer/agents/senior-developer.md",
             "skills/senior-developer/SKILL.md"),
            ("skills/security-review/SKILL.md",
             ".agents/experts/security-review/agents/security-review.md"),
            ("skills/api-contract-review/SKILL.md", ".agents/skills/api-contract-review/SKILL.md"),
        )
        for required, substitute in cases:
            with self.subTest(required=required), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                for name in study.RULES:
                    destination = root / (substitute if name == required else name)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / name, destination)
                for group in ("engineering", "git"):
                    with self.assertRaisesRegex(ValueError, "必选能力入口不符"):
                        rules.bundle(group, impacts=["payment", "api-change"], root=root)


class BoundaryTests(unittest.TestCase):
    def test_preview_and_actual_confirmation_are_separate(self):
        entry = rules.bundle("entry")
        for phrase in ("第 7 步只选记录方式", "第 8 步未确认当前范围前", "禁止创建或更新记录、索引、恢复点和代码",
                       "第 9 步未开始", "明确同时同意", "暂停即停", "旧授权不覆盖新增范围"):
            self.assertIn(phrase, entry)
        self.assertNotIn("### 1. 需求理解", entry)
        engineering = rules.bundle("engineering")
        for phrase in ("只补问记录方式", "实施范围", "只沿用第 7 步选择", "立即停止相关操作",
                       "两项齐备前只读", "无需重复询问", "仅会话，不生成记录文件，仍需第 8 步确认"):
            self.assertIn(phrase, engineering)
        self.assertNotIn("直接编码", engineering)
        self.assertIn("仍需第 8 步确认", rules.bundle("mode3"))
        self.assertNotIn("## 方式 3", rules.bundle("mode2"))

    def test_effects_reachable_from_plain_language(self):
        entry = rules.bundle("entry")
        for phrase in ("业务逻辑", "安全审查", "变更备份与回滚", "测试用例设计", "测试验证",
                       "高级开发独立复核", "脚本还须读", "不授权实际回滚", "只读仍走 L0"):
            self.assertIn(phrase, entry)
        catalog = rules.bundle("skills")
        for key in (*rules.L4_EFFECTS, *rules.L4_EXTRA):
            self.assertIn(chr(96) + key + chr(96), catalog)


class ArchiveTests(unittest.TestCase):
    def test_frozen_observations(self):
        self.assertEqual(study.summary(), study.load("results.json"))
        questions = re.findall(r"^(\d+)\. ", (STUDY.parent / "cases.md").read_text(), re.M)
        self.assertEqual(questions, list(map(str, range(1, len(study.load("key.json")["criteria"]) + 1))))
        for arm in "ab":
            metrics = study.summary()[arm]
            self.assertEqual(metrics["total"], 60)
            self.assertEqual(metrics["execution"], 5)
            self.assertLess(metrics["always_right"], metrics["same_outcome"])

    def test_archive_fingerprint_and_reject_unknown_reader(self):
        self.assertIn("observations.json", study.summary())
        with self.assertRaises(ValueError):
            study.trial_reader(b"unknown edition")
        sample = (ROOT / "scripts/read_rules.py").read_bytes()
        if study.fixture.digest(sample) == study.DELIVERED:
            original = study.trial_reader(sample)
            self.assertEqual(study.fixture.digest(original), study.TESTED)
            self.assertEqual(study.trial_reader(original), original)

    def test_reject_lost_or_mixed_trials_and_inconsistent_marks(self):
        source = study.load("observations.json")
        for change in (lambda rows: rows.pop("a5"),
                       lambda rows: rows["a1"].update(packet=rows["b1"]["packet"]),
                       lambda rows: rows["b1"].update(skills="000"),
                       lambda rows: rows["a1"]["cost"].update(model="other"),
                       lambda rows: rows["a1"].update(reads=["../outside"])):
            with self.assertRaises(ValueError):
                rows = deepcopy(source)
                change(rows)
                study.aggregate(rows)

    def test_keep_failed_execution_and_unanswered_question_in_denominators(self):
        rows = study.load("observations.json")
        rows["b1"]["independent"] = False
        rows["b1"]["summary"][0] = ""
        with self.assertRaises(ValueError):
            study.aggregate(rows)
        rows["b1"]["errors"]["1"] = "未答"
        scored = study.aggregate(rows)["b"]
        self.assertEqual((scored["execution"], scored["answered"], scored["total"]), (4, 59, 60))
        self.assertEqual(scored["correct"], study.summary()["b"]["correct"] - 1)
