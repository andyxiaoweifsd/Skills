"""Exercise rule selection, same-session reuse and the evidence returned to the model."""

from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts import read_rules as rules
from scripts import summarize_log as logs


class RuleContextTests(unittest.TestCase):
    def test_entry_and_read_only_review_need_no_engineering_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / rules.ENTRY).write_bytes((rules.ROOT / rules.ENTRY).read_bytes())
            entry = rules.render("entry", root)
            self.assertIn("方向确认弹窗", entry)
            self.assertIn("禁止行为", entry)
            self.assertNotIn("1. 需求理解", entry)
            self.assertIn("核对本次需求版本", rules.render("review", root))
            with self.assertRaises(FileNotFoundError):
                rules.render("engineering", root)

    def test_engineering_preserves_all_steps_and_defers_archive(self):
        body = rules.render("engineering")
        titles = re.findall(r"^### (\d\. .+)$", body, re.M)
        self.assertEqual([int(t[0]) for t in titles], list(range(1, 10)))
        self.assertEqual(titles, re.findall(r"^(\d\. .+)$", body.split("## 专项规则路由")[0], re.M))
        for section in ("改前恢复点", "历史关联预检", "任务流程落盘选项", "编码门禁", "L4 高风险"):
            self.assertIn(section, body)
        self.assertNotIn("## 同步索引", body)
        self.assertIn("## 同步索引", rules.render("record"))
        self.assertIn("安全检查要求", rules.render("evidence"))
        for n in (1, 2, 3):
            self.assertEqual(re.findall(r"^## 方式 (\d)", rules.render(f"mode{n}"), re.M), [str(n)])

    def test_git_does_not_load_the_step_template_or_skip_protection(self):
        git = rules.render("git")
        self.assertNotIn("### 1. 需求理解", git)
        for section in ("提交请求触发协议", "推送到远程分支", "改前恢复点", "--require-protection"):
            self.assertIn(section, git)
        index = rules.render("skills")
        self.assertNotIn("## 共享专项技能", index)
        self.assertIn("## 共享专项技能", rules.render("shared"))
        self.assertIn("## 专家及包内能力", rules.render("experts"))
        self.assertIn("## 协作与复核", index)

    def test_only_an_exact_group_project_and_content_match_can_be_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / rules.ENTRY
            source.write_bytes((rules.ROOT / rules.ENTRY).read_bytes())
            first = rules.read_group("entry", root=root, project=root)
            key = first.split("]")[0].split()[-1]
            self.assertEqual(rules.read_group("entry", key, root=root, project=root), f"[entry {key}] 未变")
            self.assertIn("禁止行为", rules.read_group("entry", key, root=root, project=root / "other"))
            self.assertIn("专项规则路由", rules.read_group("review", key, root=root, project=root))
            source.write_text("新增限制\n" + source.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertIn("新增限制", rules.read_group("entry", key, root=root, project=root))
            self.assertEqual(list(root.iterdir()), [source])

    def test_missing_and_duplicate_boundaries_fail_instead_of_reusing_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            for count in (0, 2):
                (Path(tmp) / rules.ENTRY).write_text("正文\n" + "### 工程执行任务\n" * count, encoding="utf-8")
                with self.assertRaises(ValueError):
                    rules.read_group("entry", "old", root=Path(tmp))


class LogSummaryTests(unittest.TestCase):
    def test_success_has_result_counts_and_warning_without_verbose_lines(self):
        raw = ["routine output"] * 1000 + ["WARNING: skipped 2", "Ran 27 tests in 1.2s", "OK"]
        result = "\n".join(logs.summarize(raw, 0))
        self.assertIn("skipped 2", result)
        self.assertIn("Ran 27 tests", result)
        self.assertNotIn("routine output", result)
        self.assertIn("不能确认", "\n".join(logs.summarize([], 0)))

    def test_failure_preserves_status_context_and_tail_and_bounds_long_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "run.log"
            text = "setup\nERROR: first\nlocation\n" + ("x" * 5000 + "\n") * 100 + "FAILED\n"
            log.write_text(text, encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", logs.__file__, str(log), "37"],
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 37)
            self.assertLess(len(run.stdout), 3000)
            for item in ("setup", "ERROR: first", "location", "截断", "FAILED"):
                self.assertIn(item, run.stdout)
            self.assertEqual(log.read_text(encoding="utf-8"), text)

    def test_missing_log_is_not_a_pass_and_does_not_mask_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            for status, expected in ((0, 1), (7, 7)):
                result = subprocess.run([sys.executable, "-B", logs.__file__, str(Path(tmp) / "missing"),
                                         str(status)], capture_output=True)
                self.assertEqual(result.returncode, expected)
