"""Exercise rule selection, same-session reuse and the evidence returned to the model."""

from pathlib import Path
import json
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

    def dialog_question(self, number):
        body = rules.render("engineering")
        step = body.partition(f"### {number}. ")[2].partition("\n### ")[0]
        self.assertIn("functions.request_user_input_async", step)
        # The client appends an editable alternative to the fixed choices.
        payload, = re.findall(r"```json\n(.*?)\n```", step, re.S)
        question, = json.loads(payload)["questions"]
        self.assertIn(f"第 {number} 步", question["title"])
        self.assertIn("输入框", question["title"])
        return question

    def test_step_seven_offers_three_record_modes_and_native_feedback(self):
        question = self.dialog_question(7)
        self.assertEqual(question["options"], ["独立文件", "公共条目", "仅会话"])
        self.assertIn("重新调整流程", question["title"])
        self.assertIn("第四项", question["title"])

    def test_step_seven_adjustment_keeps_approval_pending(self):
        body = rules.render("engineering")
        modes = body.partition("## 任务流程落盘选项")[2].partition("\n## ")[0]
        self.assertIn("沿用同线程方式时不再询问", modes)
        adjustment, = (row for row in modes.splitlines() if row.startswith("| 输入流程调整意见"))
        for phrase in ("修订草案", "不把意见当作记录方式或实施授权", "方式仍未定时对新版再弹第 7 步"):
            self.assertIn(phrase, adjustment)
        self.assertIn("第 7 步保持待选择，不重复弹窗，不进入第 8 步", modes)

    def test_step_eight_offers_one_approval_and_native_feedback(self):
        question = self.dialog_question(8)
        self.assertEqual(question["options"], ["确认实施"])
        for phrase in ("本次范围", "修改意见"):
            self.assertIn(phrase, question["title"])

    def test_step_eight_is_separate_from_direction_and_git_only_routes(self):
        entry = rules.render("entry")
        adoption = entry.partition("### 采纳当前方案")[2].partition("\n### ")[0]
        self.assertIn("方向确认弹窗", adoption)
        self.assertIn("第 8 步实施确认弹窗", adoption)
        engineering = rules.render("engineering")
        flow = engineering.partition("## 第 8 步实施确认")[2].partition("\n## ")[0]
        for phrase in ("方式未定先只问第 7 步", "有效合并确认", "默认选中", "旧版答复",
                       "不登记 `confirm`", "确认新版"):
            self.assertIn(phrase, flow)
        for group in ("entry", "review", "git"):
            self.assertNotRegex(rules.render(group), r'"options"\s*:\s*\[\s*"(?:独立文件|确认实施)"')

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

    def test_forward_reuse_matches_only_covered_lines_and_keeps_steps(self):
        review = rules.read_group("review")
        key = review.split("]")[0].split()[-1]
        compact = rules.read_group("engineering", reuse=["review=" + key])
        self.assertNotIn("## 专项规则路由", compact)
        self.assertIn("## 工程门禁流程", compact)
        self.assertEqual(len(re.findall(r"^### [1-9]\. ", compact, re.M)), 9)
        self.assertEqual(compact.split("]")[0], rules.read_group("engineering").split("]")[0])
        self.assertIn("## 专项规则路由", rules.read_group("engineering", reuse=["review=stale"]))
        self.assertIn("## 专项规则路由", rules.read_group("engineering", project=Path("other"), reuse=["review=" + key]))
        with self.assertRaises(ValueError):
            rules.read_group("review", reuse=["engineering=" + key])

    def test_git_cross_stage_reuse_never_removes_new_gates(self):
        keys = [g + "=" + rules.read_group(g).split("]")[0].split()[-1] for g in ("engineering", "evidence")]
        git = rules.read_group("git", reuse=keys)
        self.assertIn("提交请求触发协议", git)
        self.assertIn("推送到远程分支", git)
        self.assertNotIn("### 改前恢复点", git)
        self.assertNotIn("## 交付证据只读检查", git)
        self.assertIn("## 交付证据只读检查", rules.read_group("git", reuse=[keys[0]]))
        self.assertIn("### 改前恢复点", rules.read_group("git", reuse=["engineering=stale"]))
        run = subprocess.run([sys.executable, "-B", rules.__file__, "git", "--reuse", keys[0], "--reuse", keys[1]],
                             check=True, capture_output=True, encoding="utf-8")
        self.assertEqual(run.stdout.strip(), git)

    def test_source_change_forces_reread_without_cross_project_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (rules.ENTRY, rules.CORE, rules.FLOW, rules.TEMPLATE):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes((rules.ROOT / name).read_bytes())
            key = rules.read_group("review", root=root).split("]")[0].split()[-1]
            with (root / rules.ENTRY).open("a", encoding="utf-8") as fp:
                fp.write("\n新限制")
            self.assertIn("新限制", rules.read_group("engineering", root=root, reuse=["review=" + key]))

    def test_missing_and_duplicate_boundaries_fail_instead_of_reusing_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            for count in (0, 2):
                (Path(tmp) / rules.ENTRY).write_text("正文\n" + "### 工程执行任务\n" * count, encoding="utf-8")
                with self.assertRaises(ValueError):
                    rules.read_group("entry", "old", root=Path(tmp))


    def test_bundled_rules_keep_each_group_exactly_once(self):
        groups = ("skills", "experts", "skills")
        output = rules.bundle("engineering", extra=groups)
        self.assertEqual(output, "\n".join(rules.read_group(group)
                                          for group in ("engineering", "skills", "experts")))
        self.assertEqual(rules.bundle("mode1", extra=["record"]),
                         rules.read_group("mode1") + "\n" + rules.read_group("record"))
        key = rules.read_group("review").split("]")[0].split()[-1]
        partial = rules.bundle("engineering", extra=["skills"], reuse=["review=" + key])
        self.assertNotIn("## 专项规则路由", partial)
        self.assertIn("## 工程门禁流程", partial)
        self.assertIn("## 协作与复核", partial)

    def test_one_call_matches_current_rules_status_and_selected_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", "--template="], cwd=tmp, check=True)
            (Path(tmp) / "probe").write_text("keep\nomit\n", encoding="utf-8")
            tool = [sys.executable, "-B", rules.__file__]
            staff = ["--status", "--read", "probe", "1", "1"]

            def call(*cmd):
                return subprocess.check_output(cmd, cwd=tmp)

            expected = b"".join(call(*tool, name) for name in ("engineering", "skills", "experts"))
            expected += call(*tool[:2], Path(rules.__file__).with_name("context_batch.py"), *staff)
            actual = call(*tool, "engineering", "--with", "skills", "--with", "experts", *staff)
            self.assertEqual(actual, expected)
            self.assertIn(b"?? probe", actual)
            self.assertNotIn(b"omit", actual)

    def test_sizing_does_not_remove_mandatory_gates(self):
        body = rules.render("engineering")
        for item in ("第 8 步", "新增范围重新确认", "禁止写入", "不得代选", "任务流程落盘确认",
                     "L4 高风险", "禁止凭缓存或旧结论放行", "fallback", "Skill"):
            self.assertIn(item, body)
        self.assertIn("独立复核", rules.render("experts"))
        evidence = rules.render("evidence")
        for item in ("授权", "覆盖", "并发", "实测", "恢复", "独立复核"):
            self.assertIn(f"高风险核查：@ | {item} |", evidence)

    def test_batch_never_crosses_entry_or_authorization(self):
        for group, extra in (("entry", ["skills"]), ("review", ["engineering"]),
                             ("engineering", ["evidence"]), ("mode3", ["record"])):
            with self.assertRaises(ValueError):
                rules.bundle(group, extra=extra)
        for group, names in (("entry", []), ("ability", ["prompt-optimization"])):
            with self.assertRaises(ValueError):
                rules.bundle(group, names=names, status=True)

    def test_group_reuse_does_not_hide_project_changes_or_partial_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "code"
            file.write_text("first\nsecond\n")
            key = rules.read_group("engineering", project=Path(tmp)).split("]")[0].split()[-1]
            cmd = [sys.executable, "-B", rules.__file__, "engineering", "--seen", key,
                   "--with", "skills", "--read", "code", "1", "2", "--read", "code", "1", "1"]
            for word in ("first", "changed"):
                file.write_text(word + "\nsecond\n")
                result = subprocess.run(cmd, cwd=tmp, check=True, capture_output=True, text=True)
                self.assertIn("未变", result.stdout)
                self.assertEqual(result.stdout.count("\n" + word + "\n"), 1)
                self.assertIn("## 协作与复核", result.stdout)
            bad = subprocess.run(cmd + ["--read", "code", "1", "9"], cwd=tmp, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(bad.stdout)


class LogSummaryTests(unittest.TestCase):
    def test_zero_summary_is_detected_once_even_after_eviction(self):
        warning = "零用例，不能确认通过"
        for case in ("Ran 0 tests", " Ran 0 test  ", "\tRan 0 tests in 0.001s\n", "Ran 0 test in 1s"):
            with self.subTest(case=case):
                output = list(logs.summarize([case] * 2 + ["OK"] * 8, 0))
                self.assertEqual(output.count(warning), 1)
                self.assertIn("10 | OK", output)
        text = ["trace", "ERROR: broken", "Ran 0 tests", "end"]
        output = list(logs.summarize(text, 37))
        self.assertIn(warning, output)
        self.assertTrue(output[0].startswith("退出码 37"))
        self.assertIn("3 | Ran 0 tests", output)
        for case in ("example: Ran 0 tests", "Ran 0 tests reported", "Ran 0 tests in .s",
                     "Ran 1 test", "Ran 10 tests in 0.12s", "Ran 00 tests"):
            with self.subTest(case=case):
                self.assertNotIn(warning, list(logs.summarize([case], 0)))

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
