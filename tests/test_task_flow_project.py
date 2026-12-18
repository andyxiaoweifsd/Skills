"""CLI regression tests for selecting a project's task records."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


CHECKER = Path(__file__).resolve().parents[1] / "scripts/check_task_flow.py"
RECORD = "TEST-2030-01-07-01"
SOURCE = Path("docs/ai-task-flows/work.md")
INDEX = Path("docs/ai-task-time-index/2030/2030-01.md")
INVALID_STATUS = "错误项目专用状态"


def write_archive(root, status, version=None):
    for relative in (SOURCE, INDEX):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
    common = f"- 标题：项目记录\n- 工作日期：2030-01-07\n- 当前状态：{status}\n- 产出摘要：校验范围\n"
    record = f"## {RECORD}\n{common}- 记录类型：新需求\n- 版本号：1.0\n- 验证：已执行验收\n"
    if version:
        record += "  - 任务分级：L1 | 局部说明文案\n"
        record += "  - 评审要求：无 | 仅修改说明文本，未影响界面或业务规则\n"
        record += "  - 交付测试要求：T1 | 核对项目内容\n"
        record += f"  - 交付测试：{version} | T1 | 通过 | 0 | 临时项目验收通过\n"
    (root / SOURCE).write_text(record, encoding="utf-8")
    (root / INDEX).write_text(
        f"## 2030-W02\n### {RECORD}\n{common}- 来源载体：{SOURCE.as_posix()}\n",
        encoding="utf-8",
    )


class ProjectFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(self, project, *args):
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
            cwd=project, env=self.env, check=True, capture_output=True,
        ).stdout

    def create_project(self, name, *, stage_scope=True):
        project = self.root / name
        (project / "src").mkdir(parents=True)

        self.git(project, "init", "--template=")
        self.git(project, "commit", "--allow-empty", "-m", "initial")
        if stage_scope:
            (project / "scope.txt").write_text(name + "\n", encoding="utf-8")
            self.git(project, "add", "--", "scope.txt")
        return project

    def files_to_protect(self):
        paths = [*self.root.rglob("docs/**/*.md"), *self.root.glob("*/.git/index")]
        return {path: path.read_bytes() for path in paths}

    def cli(self, cwd, *args):
        before = self.files_to_protect()
        result = subprocess.run(
            [sys.executable, "-B", str(CHECKER), *args], cwd=cwd, env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
        )
        self.assertEqual(self.files_to_protect(), before, "校验修改了归档或 Git 暂存区")
        return result

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout)


class TaskFlowProjectTests(ProjectFixture):
    def setUp(self):
        super().setUp()
        self.business = self.create_project("business")
        self.other = self.create_project("other")
        write_archive(self.business, "已完成")
        write_archive(self.other, INVALID_STATUS)

    def candidate(self, cwd, *args):
        result = self.cli(cwd, "--candidate", *args)
        self.assert_success(result)
        self.assertIn("- scope.txt", result.stdout)
        self.assertIn("前端审查：不适用", result.stdout)
        self.assertNotIn("条源记录", result.stdout)
        match = re.search(r"候选版本：(sha256:[0-9a-f]{64})", result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return match[1]

    def test_default_record_from_nested_directory(self):
        self.assert_success(self.cli(self.business / "src", "--record", RECORD))
        invalid = self.cli(self.other / "src", "--record", RECORD)
        self.assertNotEqual(invalid.returncode, 0, invalid.stdout)
        self.assertIn(INVALID_STATUS, invalid.stdout)

    def test_repo_redirects_both_strict_check_and_inspection(self):
        target = self.other / "src"
        invalid = self.cli(self.business / "src", "--repo", target, "--record", RECORD)
        self.assertNotEqual(invalid.returncode, 0, invalid.stdout)
        self.assertIn(INVALID_STATUS, invalid.stdout)
        scan = self.cli(self.business / "src", "--repo", target)
        self.assert_success(scan)  # Whole-archive inspection reports historical issues as notices.
        self.assertIn(INVALID_STATUS, scan.stdout)
        self.assertIn("1 条源记录、1 条时间索引", scan.stdout)

    def test_delivery_uses_candidate_projects_archive(self):
        version = self.candidate(self.business / "src")
        write_archive(self.business, "已完成", version)
        args = ("--delivery", "--record", RECORD)
        self.assert_success(self.cli(self.business / "src", *args))
        self.assert_success(self.cli(self.other / "src", *args, "--repo", self.business))
        invalid = self.cli(self.business, *args, "--repo", self.other)
        self.assertNotEqual(invalid.returncode, 0, invalid.stdout)
        self.assertIn(INVALID_STATUS, invalid.stdout)

    def test_explicit_archive_and_candidate_can_live_in_different_locations(self):
        archive = self.business / "central-archive"
        version = self.candidate(self.business, "--repo", self.other / "src")
        write_archive(archive, "已完成", version)
        args = ("--repo", self.other, "--records-root", archive, "--record", RECORD)
        self.assert_success(self.cli(self.root, *args))
        self.assert_success(self.cli(self.root, *args, "--delivery"))

    def test_candidate_only_works_without_task_records(self):
        unarchived = self.create_project("candidate-only")
        self.assertEqual(self.candidate(unarchived / "src"), self.candidate(self.other, "--repo", unarchived))

    def test_missing_archive_fails_without_using_working_directory_records(self):
        empty = self.root / "empty"
        empty.mkdir()
        scan = self.cli(empty)
        self.assertNotEqual(scan.returncode, 0, scan.stdout)
        for args in (("--repo", empty), ("--records-root", empty), ("--records-root", empty, "--record", RECORD)):
            with self.subTest(args=args):
                result = self.cli(self.business / "src", *args)
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def delivery(self, status="已完成", summary="已核对说明内容", evidence="", risk_items=None):
        write_archive(self.business, status)
        source = self.business / SOURCE
        record = source.read_text().replace("已执行验收", summary)
        source.write_text(record + evidence, encoding="utf-8")
        extra = ["--risk-items", risk_items] if risk_items is not None else []
        return self.cli(self.business, "--delivery", "--record", RECORD, *extra)

    def test_delivery_readiness_is_stricter_than_record_inspection(self):
        evidence = "  - 任务分级：L1 | 文案\n  - 评审要求：无 | 仅说明文本\n  - 交付测试要求：无 | 仅人工核对文案\n"
        for state in ("未开始", "已阻塞", "进行中"):
            with self.subTest(state=state):
                failed = self.delivery(status=state, evidence=evidence)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn("当前状态", failed.stdout)
                self.assert_success(self.cli(self.business, "--record", RECORD))
        for summary in ("待验证", "待验证。", "未验证", "待确认", "待验证\n  - 环境：本机"):
            with self.subTest(summary=summary):
                failed = self.delivery(summary=summary, evidence=evidence)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn("验证结论", failed.stdout)
        self.assert_success(self.delivery(status="已闭环", evidence=evidence))

    def test_repeated_fields_cannot_erase_blockers_or_required_tests(self):
        evidence = "  - 任务分级：L1 | 文案\n  - 评审要求：无 | 仅说明文本\n  - 交付测试要求：无 | 仅核对文案\n"
        for prior in ("  - 阻塞问题：B1 | 未决 | 用户待确认", "  - 交付测试要求：T1 | 回归"):
            with self.subTest(prior=prior):
                failed = self.delivery(evidence=prior + "\n- 验证：已处理\n" + evidence)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn("验证", failed.stdout)
                self.assertIn("重复", failed.stdout)
        failed = self.delivery(evidence=evidence + "- 当前状态：已完成\n")
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("重复", failed.stdout)
        failed = self.delivery(evidence=evidence + "- 阻塞问题：B1 | 未决 | 需求冲突\n")
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("应缩进", failed.stdout)

    def test_delivery_requires_declared_reviews_on_same_candidate(self):
        version = self.candidate(self.business)
        scope = "  - 任务分级：L2 | 单页功能\n  - 评审要求：设计，业务逻辑 | 原型与半径限制\n"
        tests = "  - 交付测试要求：T1 | 边界\n" + f"  - 交付测试：{version} | T1 | 通过 | 0 | 边界回归\n"
        design = f"  - 交付审查：{version} | 设计 | 通过 | 核对原型控件\n"
        logic = f"  - 交付审查：{version} | 业务逻辑 | 通过 | 半径上下限\n"
        self.assert_success(self.delivery(evidence=scope + design + logic + tests))
        for missing, evidence in (
            ("评审要求", tests),
            ("设计", scope + logic + tests),
            ("业务逻辑", scope + design + tests),
            ("过期", scope + design + logic.replace(version, "old") + tests),
            ("未通过", scope + design + logic.replace("通过", "待验证") + tests),
            ("验证证据", scope + design + logic.replace("半径上下限", "待验证") + tests),
            ("只能声明一次", scope + scope + design + logic + tests),
            ("评审要求", scope.replace("设计", "无") + tests),
            ("评审要求", scope.replace("设计", "业务逻辑") + logic + tests),
            ("依据", "  - 评审要求：无 | 待补充\n" + tests),
            ("依据", "  - 评审要求：无 | 说明文本\n  - 交付测试要求：无 | 无\n"),
        ):
            with self.subTest(expected=missing, evidence=evidence):
                failed = self.delivery(evidence=evidence)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn(missing, failed.stdout)

    def test_cross_module_reviews_are_independent_and_candidate_bound(self):
        version = self.candidate(self.business)
        directions = ("架构", "接口契约", "数据一致性", "业务逻辑")
        scope = "  - 任务分级：L3 | App 与服务协作\n  - 评审要求：" + ",".join(directions) + " | 同步重试\n"
        tests = "  - 交付测试要求：T1 | 双端回归\n" + f"  - 交付测试：{version} | T1 | 通过 | 0 | 重试回归\n"
        reviews = [f"  - 交付审查：{version} | {name} | 通过 | 核对双端重试与状态\n" for name in directions]
        evidence = scope + tests + "".join(reviews)
        self.assert_success(self.delivery(evidence=evidence))
        for name, row in zip(directions, reviews):
            with self.subTest(direction=name):
                missing = self.delivery(evidence=evidence.replace(row, ""))
                self.assertNotEqual(missing.returncode, 0, missing.stdout)
                self.assertIn(f"缺少当前候选的 {name}", missing.stdout)
                stale = self.delivery(evidence=evidence.replace(row, row.replace(version, "old")))
                self.assertNotEqual(stale.returncode, 0, stale.stdout)
                self.assertIn("过期", stale.stdout)

    def test_delivery_grade_cannot_be_duplicated_or_misplaced(self):
        base = "  - 评审要求：无 | 仅改错字\n  - 交付测试要求：无 | 已人工核对文本\n"
        self.assert_success(self.delivery(evidence=base + "  - 任务分级：L1 | 修正文案\n"))
        for grade in ("", "  - 任务分级：L0 | 只读\n", "  - 任务分级：L2 | 待确认\n",
                      "  - 任务分级：L1 | 文案\n  - 任务分级：L4 | 资金\n", "- 任务分级：L4 | 权限\n"):
            with self.subTest(grade=grade):
                result = self.delivery(evidence=base + grade)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("任务分级", result.stdout)

    def test_high_risk_requires_recovery_security_and_actual_tests(self):
        path = self.business / "scope.txt"
        restore = [sys.executable, "-B", str(CHECKER.with_name("task_restore_point.py")),
                   "--repo", str(self.business), "--record", RECORD,
                   "--flow", f"{RECORD} adopt steps mode1 confirm ready"]
        for action in ("create", "verify", "record-write"):
            if action == "record-write":
                path.write_text("authorization change\n", encoding="utf-8")
            subprocess.run([*restore, action, "--", "scope.txt"], env=self.env, check=True, capture_output=True)
        subprocess.run(["git", "add", "--", "scope.txt"], cwd=self.business, env=self.env, check=True)
        version = self.candidate(self.business)
        scope = ("  - 任务分级：L4 | 权限边界变化\n  - 评审要求：业务逻辑 | 授权规则\n"
                 f"  - 交付审查：{version} | 业务逻辑 | 通过 | 核对授权范围\n")
        point = f"  - 恢复点：{RECORD} | 已核对文件\n"
        tests = f"  - 交付测试要求：T1 | 权限回归\n  - 交付测试：{version} | T1 | 通过 | 0 | 越权拒绝\n"
        security = (f"  - 安全审查：{version} | 必审 | 通过 | 复核权限校验\n"
                    f"  - 安全检查要求：{version} | SEC1 | 权限检查\n"
                    f"  - 安全检查：{version} | SEC1 | 完成 | 0 | 通过访问控制检查\n")
        checklist = "".join(f"  - 高风险核查：{version} | {item}\n" for item in (
            "授权 | 通过 | 已获本次权限变更授权", "覆盖 | 通过 | T1 允许、拒绝和边界用例",
            "并发 | 不适用 | 本地同步纯函数", "实测 | 3 | 隔离测试 T1 日志三例通过",
            "恢复 | 通过 | 权限错误即停并按恢复点回退", "独立复核 | 通过 | 独立审查记录 R1"))
        manifest = f"  - 高风险范围：{version} | A=access | A 权限变更\n"
        details = "".join(f"  - 高风险明细：{version} | A/{name} | 通过 | A 的{name}核查记录 R{i}\n"
                          for i, name in enumerate(("业务逻辑", "安全审查", "变更备份与回滚", "测试用例设计",
                                                    "测试验证", "高级开发独立复核", "授权边界")))
        evidence = scope + point + tests + security + checklist + manifest + details
        for original in (None, "", "A=access B=migration", "A=payment"):
            with self.subTest(original=original):
                mismatch = self.delivery(evidence=evidence, risk_items=original)
                self.assertNotEqual(mismatch.returncode, 0)
                self.assertIn("原始清单", mismatch.stdout)

        def checked(body):
            return self.delivery(evidence=body, risk_items="A=access")

        self.assert_success(checked(evidence))
        api = (evidence.replace("A=access", "A=access,api-change")
               .replace("评审要求：业务逻辑", "评审要求：业务逻辑,接口契约")
               + f"  - 高风险明细：{version} | A/接口契约审查 | 通过 | 两端兼容性用例 R8\n"
               + f"  - 交付审查：{version} | 接口契约 | 通过 | 错误码映射比对\n")
        self.assert_success(self.delivery(evidence=api, risk_items="A=access,api-change"))
        for invalid in ("未审查", "同上。"):
            failed = self.delivery(evidence=api.replace("错误码映射比对", invalid), risk_items="A=access,api-change")
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("交付审查 接口契约", failed.stdout)
        compact = f"  - 候选版本：{version}\n" + evidence.replace(version, "@")
        self.assert_success(checked(compact))
        args = ("--record", RECORD, "--delivery", "--risk-items", "A=access", "--evidence-context", "T1 local")
        original = self.cli(self.business, *args)
        self.assert_success(original)
        self.assertIn("仅定位本次原始证据", original.stdout)
        self.assertNotIn("[证据 ", original.stdout)
        rejected = self.cli(self.business, *args, "--seen", "0" * 32)
        self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
        self.assertIn("L4 禁止", rejected.stdout)
        nonzero = checked(compact.replace("完成 | 0", "完成 | 2"))
        self.assertNotEqual(nonzero.returncode, 0, nonzero.stdout)
        self.assertIn("未成功退出", nonzero.stdout)
        blocked = checked(compact.replace("完成 | 0", "执行失败 | 1"))
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout)
        self.assertIn("SEC1", blocked.stdout)
        for original, replacement, reason in (
            (point, "", "恢复点"), (security, "", "安全审查"),
            (checklist, "", "高风险核查"),
            (manifest, "", "缺少高风险范围"),
            (details, "", "A/业务逻辑"),
            (details, details + details, "高风险明细重复"),
            ("A=access", "A=access,api-change", "A/接口契约审查"),
            ("A=access", "A=access B=migration", "B/隔离恢复实测"),
            ("A/高级开发独立复核", "B/高级开发独立复核", "A/高级开发独立复核"),
            ("A/测试验证 | 通过", "A/测试验证 | 未通过", "未通过或缺少"),
            ("A 的测试验证核查记录 R4", "A 的测试用例设计核查记录 R3", "重复使用"),
            (details, details.replace(version, "sha256:" + "0" * 64), "证据版本已过期"),
            ("已核对文件", "待确认", "恢复点"),
            ("已核对文件", "待补", "恢复点"),
            ("核对授权范围", "未审查", "交付审查 业务逻辑"),
            ("复核权限校验", "仅自审", "安全审查"),
            ("通过访问控制检查", "同上。", "安全检查"),
            ("越权拒绝", "待测", "交付测试 T1"),
            ("A 的高级开发独立复核核查记录 R5", "仅自审", "A/高级开发独立复核"),
            ("独立审查记录 R1", "未独立复核", "独立复核"),
            (tests, tests + f"  - 交付测试：{version} | T2 | 失败 | 1 | 发现越权\n", "T2"),
            (security, security + f"  - 安全检查：{version} | SEC2 | 完成 | 1 | 检查失败\n", "SEC2"),
            (scope, "  - 任务分级：L4 | 授权变化\n  - 评审要求：无 | 仅工具\n", "业务逻辑"),
            ("实测 | 3", "实测 | 0", "正整数"),
            ("授权 | 通过", "授权 | 不适用", "授权"),
            ("覆盖 | 通过", "覆盖 | 失败", "覆盖"),
            ("本地同步纯函数", "待确认", "并发"),
            ("独立复核 | 通过", "独立复核 | 待验证", "独立复核"),
            ("SEC1 | 权限检查", "无 | 无可用工具", "安全检查要求"),
            (checklist, checklist + checklist, "高风险核查重复"),
            (checklist, checklist.replace(version, "old"), "证据版本已过期"),
            (security, f"  - 安全审查：{version} | 不适用 | 不适用 | 无影响\n", "安全审查"),
            ("通过 | 复核权限校验", "通过 | 待确认", "安全审查"),
            ("SEC1 | 权限检查", "无 | 待确认", "安全检查要求"),
            ("完成 | 0 | 通过访问控制检查", "完成 | 0 | 待验证", "安全检查"),
            (tests, "  - 交付测试要求：无 | 只改一行\n", "必测项"),
        ):
            with self.subTest(reason=reason):
                failed = checked(evidence.replace(original, replacement))
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn(reason, failed.stdout)

    def test_frontend_review_cannot_substitute_for_a_required_direction(self):
        path = self.business / "src/Screen.tsx"
        path.write_text("export const title = 'Radius'\n", encoding="utf-8")
        subprocess.run(["git", "add", "src/Screen.tsx"], cwd=self.business, env=self.env, check=True)
        result = self.cli(self.business, "--candidate")
        self.assert_success(result)
        self.assertIn("前端审查：必过", result.stdout)
        version = re.search(r"sha256:[0-9a-f]{64}", result.stdout)[0]
        requirements = ("  - 任务分级：L1 | 仅文案\n  - 评审要求：设计 | 半径标签\n"
                        "  - 交付测试要求：无 | 仅文案，已人工比对\n")
        review = f"  - 交付审查：{version} | frontend-code-review | 通过 | 核对差异\n"
        design = f"  - 交付审查：{version} | 设计 | 通过 | 核对实际标签\n"
        for missing, row in (("设计", review), ("frontend-code-review", design)):
            failed = self.delivery(evidence=requirements + row)
            self.assertNotEqual(failed.returncode, 0, failed.stdout)
            self.assertIn(f"缺少当前候选的 {missing}", failed.stdout)
        self.assert_success(self.delivery(evidence=requirements + review + design))

    def passing_test(self):
        version = self.candidate(self.business)
        evidence = ("  - 任务分级：L2 | 单模块回归\n  - 评审要求：无 | 仅调整校验脚本输出\n"
                    "  - 交付测试要求：T1 | 比对输出\n"
                    f"  - 交付测试：{version} | T1 | 通过 | 0 | 输出符合预期\n")
        return version, evidence

    def test_incomplete_failed_and_nonzero_tests_block_delivery(self):
        _, evidence = self.passing_test()
        self.assert_success(self.delivery(evidence=evidence))
        for state in ("失败 | 1", "待验证 | 0", "不适用 | 0", "通过 | 2"):
            with self.subTest(state=state):
                failed = self.delivery(evidence=evidence.replace("通过 | 0", state))
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn("T1", failed.stdout)
        failed = self.delivery(evidence=evidence.partition("  - 交付测试：")[0])
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("必测项 T1", failed.stdout)

    def test_compact_delivery_preserves_reviews_defects_and_evidence_reuse(self):
        version, legacy = self.passing_test()
        compact = f"  - 候选版本：{version}\n" + legacy.replace(version, "@").replace("评审要求：无", "评审要求：架构")
        compact += ("  - 交付审查：@ | 架构 | 通过 | 入口与调用方一致\n"
                    "  - 交付缺陷：D1 | 测试 | 顺序错误\n"
                    "  - 交付复验：@ | D1 | 测试 | 通过 | 顺序已恢复\n")
        self.assert_success(self.delivery(evidence=compact))
        args = ("--record", RECORD, "--delivery", "--evidence-context", "T1 CLI linux v1")
        first = self.cli(self.business, *args)
        self.assert_success(first)
        for label in ("测试T1@", "审查架构@", "复验D1@"):
            self.assertIn(label, first.stdout)
        key = re.search(r"\[证据 ([0-9a-f]{32})\]", first.stdout)[1]
        self.assert_success(self.cli(self.business, *args, "--seen", key))
        for old, new, reason in (
            ("通过 | 0", "通过 | 1", "退出码"),
            ("架构 | 通过", "架构 | 阻断", "审查未通过"),
            ("D1 | 测试 | 通过", "D1 | 审查 | 通过", "原发现环节"),
        ):
            with self.subTest(reason=reason):
                failed = self.delivery(evidence=compact.replace(old, new))
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn(reason, failed.stdout)

    def test_compact_declaration_must_be_local_unique_complete_and_first(self):
        version, legacy = self.passing_test()
        header = f"  - 候选版本：{version}\n"
        compact = legacy.replace(version, "@")
        for invalid, reason in (
            (compact, "未在本记录声明"),
            (compact + header, "未在本记录声明"),
            (header.lstrip() + compact, "应缩进"),
            (header + header + compact, "只能声明一次"),
            (header.replace(version, version[:-1]) + compact, "完整"),
            (header.replace(version, "sha256:" + "z" * 64) + compact, "完整"),
            (header + legacy, "混用"),
            (legacy + header, "混用"),
            (header + compact.replace("@ |", " |"), "格式错误"),
            (header + compact.replace("@ |", "@other |"), "不可混用"),
        ):
            with self.subTest(invalid=invalid):
                failed = self.delivery(evidence=invalid)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn(reason, failed.stdout)

    def test_reference_cannot_inherit_another_records_declaration(self):
        version, legacy = self.passing_test()
        self.delivery(evidence=legacy.replace(version, "@"))
        source = self.business / SOURCE
        source.write_text(f"### OTHER-2030-01-07-02\n- 验证：已核实\n  - 候选版本：{version}\n"
                          + source.read_text(encoding="utf-8"), encoding="utf-8")
        failed = self.cli(self.business, "--record", RECORD, "--delivery")
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("未在本记录声明", failed.stdout)

    def test_compact_header_does_not_supply_a_result_or_follow_a_new_candidate(self):
        version, legacy = self.passing_test()
        compact = f"  - 候选版本：{version}\n" + legacy.replace(version, "@")
        failed = self.delivery(summary="", evidence=compact)
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("缺少实际验证结论", failed.stdout)
        self.assert_success(self.delivery(evidence=compact))
        (self.business / "scope.txt").write_text("different\n", encoding="utf-8")
        self.git(self.business, "add", "--", "scope.txt")
        failed = self.delivery(evidence=compact)
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("候选版本已过期", failed.stdout)

    def test_open_blocker_overrides_passing_results(self):
        _, evidence = self.passing_test()
        blocker = "  - 阻塞问题：B1 | 未决 | 需求版本未确认\n"
        failed = self.delivery(evidence=evidence + blocker)
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("未决阻塞：B1", failed.stdout)
        resolved = "  - 阻塞问题：B1 | 已确认 | 已核对最新确认版\n"
        self.assert_success(self.delivery(evidence=evidence + resolved))

    def test_empty_candidate_blocks_inspection_and_delivery(self):
        empty = self.create_project("empty", stage_scope=False)
        write_archive(empty, "已完成")
        for args in (("--candidate",), ("--delivery", "--record", RECORD)):
            with self.subTest(args=args):
                result = self.cli(empty, *args)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("暂存区没有待交付改动", result.stdout)

    def test_candidate_change_requires_fresh_results(self):
        old, evidence = self.passing_test()
        self.assert_success(self.delivery(evidence=evidence))
        (self.business / "scope.txt").write_text("修正后\n", encoding="utf-8")
        mixed = self.cli(self.business, "--candidate")
        self.assertNotEqual(mixed.returncode, 0, mixed.stdout)
        self.assertIn("未暂存改动", mixed.stdout)
        self.git(self.business, "add", "--", "scope.txt")
        new = self.candidate(self.business)
        self.assertNotEqual(old, new)
        failed = self.delivery(evidence=evidence)
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn("过期", failed.stdout)
        self.assert_success(self.delivery(evidence=evidence.replace(old, new)))

    def test_defects_need_same_candidate_and_original_recheck(self):
        version, evidence = self.passing_test()
        defect = "  - 交付缺陷：D1 | 测试 | 输出顺序错误\n"
        proof = f"  - 交付复验：{version} | D1 | 测试 | 通过 | 已核对顺序\n"
        self.assert_success(self.delivery(evidence=evidence + defect + proof))
        for change, error in (
            (defect, "缺少当前候选上的复验"),
            (proof, "未登记"),
            (defect + proof.replace("测试", "审查"), "原发现环节"),
            (defect + proof.replace("通过", "失败"), "原发现环节"),
            (defect + proof.replace(version, "old"), "过期"),
        ):
            with self.subTest(change=change):
                failed = self.delivery(evidence=evidence + change)
                self.assertNotEqual(failed.returncode, 0, failed.stdout)
                self.assertIn(error, failed.stdout)

    def test_explicit_frontend_hook_cannot_be_excluded(self):
        hook = self.business / "src/hooks/useBoundary.ts"
        hook.parent.mkdir()
        hook.write_text("export const radius = 100\n", encoding="utf-8")
        path = hook.relative_to(self.business).as_posix()
        subprocess.run(["git", "add", path], cwd=self.business, env=self.env, check=True)
        result = self.cli(self.business, "--candidate", "--non-frontend-path", path)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("明确的前端改动仍需审查", result.stdout)


if __name__ == "__main__":
    unittest.main()
