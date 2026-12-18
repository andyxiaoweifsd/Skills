"""Exercise summary lookup, capability input reuse and the real delivery gate."""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts import check_task_flow as flow
from scripts import read_rules as rules
from scripts import task_history as history

if __package__:
    from .test_task_flow_project import ProjectFixture, RECORD, SOURCE, write_archive
else:
    from test_task_flow_project import ProjectFixture, RECORD, SOURCE, write_archive


class HistoryTests(ProjectFixture):
    def setUp(self):
        super().setUp()
        self.project = self.create_project("app")
        write_archive(self.project, "已完成")
        self.source = self.project / SOURCE
        self.source.write_text(self.source.read_text() + "- 功能追踪键：app.retry\n", encoding="utf-8")
        public = self.project / flow.PUBLIC / "2030/2030-01.md"
        public.parent.mkdir(parents=True)
        public.write_text("### 8\n- 成果名称：后续调整\n- 日期：2030-01-08\n- 状态：已阻塞\n"
                          "- 内容：保留重试\n- 验证：不应回显的明细\n", encoding="utf-8")
        index = self.project / flow.FEATURE / "app.md"
        index.parent.mkdir(parents=True)
        index.write_text("## app.retry\n- 后续延续任务：\n"
                         "  - [调整](../public-ai-task-flows/2030/2030-01.md#8)\n", encoding="utf-8")

    def lookup(self, *args):
        return subprocess.run([sys.executable, "-B", history.__file__, *args],
                              cwd=self.project / "src", capture_output=True, encoding="utf-8")

    def test_feature_combines_key_and_index_only_legacy_link_across_pages(self):
        args = ("--feature", "app.retry", "--limit", "1")
        first = self.lookup(*args)
        self.assertEqual(first.returncode, 0, first.stderr)
        for text in ("命中 2", "--offset 1", "后续调整", "已阻塞", "2030-01.md:1"):
            self.assertIn(text, first.stdout)
        self.assertNotIn("不应回显", first.stdout)
        self.assertNotIn(RECORD, first.stdout)
        second = self.lookup(*args, "--offset", "1")
        self.assertIn(RECORD, second.stdout)
        self.assertNotIn("后续调整", second.stdout)

    def test_query_is_not_a_search_in_logs_or_evidence(self):
        self.assertIn("命中 0", self.lookup("--query", "不应回显").stdout)
        self.assertIn("命中 1", self.lookup("--query", "保留重试", "--feature", "app.retry").stdout)
        missing = self.lookup("--feature", "wrong.key")
        self.assertIn("核对", missing.stderr)
        self.assertIn("命中 0", missing.stdout)
        for args in ((), ("--query", "a", "--limit", "0"), ("--query", "a", "--offset", "-1")):
            self.assertNotEqual(self.lookup(*args).returncode, 0)

    def test_duplicate_missing_and_long_summaries_are_visible(self):
        source = self.source.read_text()
        self.source.write_text(source.replace("校验范围", "重" * 300) + source.replace("校验范围", ""))
        result = self.lookup("--query", RECORD).stdout
        self.assertEqual(result.count("[需核对]"), 2)
        self.assertEqual(result.count(str(SOURCE)), 1)
        self.assertIn("缺失", result)
        self.assertIn("[截断]", result)
        self.assertNotIn("重" * 121, result)


class AbilityTests(unittest.TestCase):
    def test_same_instruction_read_once_and_each_change_reloads_only_its_page(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill = root / "skills/example/SKILL.md"
            expert = root / ".agents/experts/reviewer/agents/reviewer.md"
            for page in (skill, expert):
                page.parent.mkdir(parents=True)
                page.write_text(page.parent.name + " 说明")
            names = ["example", "reviewer", "example", "reviewer"]
            first = rules.read_abilities(names, root=root, project=root)
            self.assertEqual(first.count("说明"), 2)
            keys = re.findall(r" ([a-f0-9]{32})\]", first)
            self.assertEqual(rules.read_abilities(names, keys, root=root, project=root).count("未变"), 2)
            self.assertEqual(rules.read_abilities(names, keys, root=root, project=root / "other").count("说明"), 2)
            skill.write_text("新指令")
            updated = rules.read_abilities(names, keys, root=root, project=root)
            self.assertIn("新指令", updated)
            self.assertEqual(updated.count("未变"), 1)

    def test_unknown_ambiguous_and_linked_entrances_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in ("skills/test", ".agents/skills/test"):
                (root / path).mkdir(parents=True)
                (root / path / "SKILL.md").write_text("duplicate")
            (root / "skills/link").mkdir()
            (root / "skills/link/SKILL.md").symlink_to(root / "skills/test/SKILL.md")
            for name in ("../test", "test", "link"):
                with self.assertRaises(ValueError):
                    rules.read_abilities([name], root=root)

    def test_reuse_cannot_replace_independent_work_or_actual_execution(self):
        index = rules.render("skills")
        # Match the complete safeguards, including the conditions for deduplication.
        for item in ("同任务、阶段、版本、验收点、输入及职责一致只调用一次",
                     "不同方向、独立复核、设计与实测分别保留", "仅读入口不算调用",
                     "设计与实测分开", "注明未独立复核", "输入变化或缺证时重查受影响项"):
            with self.subTest(safeguard=item):
                self.assertIn(item, index)


class EvidenceTests(ProjectFixture):
    def setUp(self):
        super().setUp()
        self.repo = self.create_project("project")
        self.version = flow.read_candidate(self.repo, False).version
        write_archive(self.repo, "已完成", self.version)
        self.source = self.repo / SOURCE
        self.original = self.source.read_text().replace("评审要求：无", "评审要求：业务逻辑")
        self.original += f"  - 交付审查：{self.version} | 业务逻辑 | 通过 | 逐项核对业务条件\n"
        self.source.write_text(self.original)
        self.log = self.root / "run.log"
        self.log.write_text("private log content")
        self.args = ("--delivery", "--record", RECORD, "--evidence-file", self.log, "--evidence-context")
        self.scope = "T1 python3 -B check.py linux env-v1"
        first = self.cli(self.repo, *self.args, self.scope)
        self.assert_success(first)
        self.assertIn("核对原文", first.stdout)
        self.key = re.search(r"\[证据 ([a-f0-9]{32})\]", first.stdout)[1]

    def repeat(self, context=None, repo=None):
        return self.cli(repo or self.repo, *self.args, context or self.scope, "--seen", self.key)

    def blocked(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("[证据 ", result.stdout)

    def test_repeat_keeps_strict_validation_and_points_to_individual_rows(self):
        result = self.repeat()
        self.assert_success(result)
        for text in ("已检查 1 条源记录", "未变", "T1@", "业务逻辑@", str(SOURCE)):
            self.assertIn(text, result.stdout)
        self.assertNotIn("private log content", result.stdout)
        self.assertNotIn("逐项核对业务条件", result.stdout)
        self.blocked(self.cli(self.repo, "--record", RECORD, "--seen", self.key))
        self.blocked(self.repeat("待确认"))

    def test_stale_context_modified_record_and_missing_log_stop_reuse(self):
        self.blocked(self.repeat("T1 python3 -B check.py linux env-v2"))
        self.source.write_text(self.original.replace("逐项核对", "另行核对"))
        self.blocked(self.repeat())
        self.source.write_text(self.original)
        self.log.write_text("unexpected change")
        self.blocked(self.repeat())
        self.log.unlink()
        self.blocked(self.repeat())

    def test_failure_missing_review_and_blockers_do_not_issue_new_keys(self):
        for text in (self.original.replace("| 通过 | 0", "| 失败 | 1"),
                     self.original.partition("  - 交付审查")[0],
                     self.original + "  - 阻塞问题：B1 | 未决 | 等待确认\n",
                     self.original + f"  - 交付测试：{self.version} | T2 | 失败 | 1 | 有遗漏\n"):
            self.source.write_text(text)
            self.blocked(self.cli(self.repo, *self.args, self.scope))

    def test_changed_candidate_and_different_project_never_match(self):
        other = self.root / "other"
        shutil.copytree(self.repo, other)
        self.assertEqual(flow.read_candidate(other, False).version, self.version)
        self.blocked(self.repeat(repo=other))
        (self.repo / "scope.txt").write_text("changed\n")
        self.git(self.repo, "add", "scope.txt")
        self.blocked(self.repeat())
