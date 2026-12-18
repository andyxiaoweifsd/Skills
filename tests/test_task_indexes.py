"""End-to-end index maintenance in isolated projects."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYNC = ROOT / "scripts/sync_task_indexes.py"
CHECK = ROOT / "scripts/check_task_flow.py"
ID = "REC-2030-12-31-01"


def record(key=ID, dates="2030-12-31 - 2031-01-02", feature="app.order.retry", title="重试"):
    return f"""### {key}

- 标题：{title}
- 记录类型：延续优化
- 工作日期：{dates}
- 当前状态：已完成
- 版本号：1
- 产出摘要：核对重复请求
- 功能追踪键：{feature}
- 验证：临时项目验证完成
"""


class IndexSyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.src = self.root / "docs/ai-task-flows/任务 (A).md"
        self.src.parent.mkdir(parents=True)
        self.src.write_text(record() + "- 完成日期：2031-02-03\n")
        self.time = self.root / "docs/ai-task-time-index"
        self.feature = self.root / "docs/ai-task-feature-index/orders.md"
        self.feature.parent.mkdir(parents=True)
        self.feature.write_text("# 订单\n\n## app.order.retry\n\n- 业务场景：不可覆盖\n")
        self.first = self.time / "2030/2030-12.md"

    def cli(self, *args, script=SYNC, ok=True, bulk=False):
        scope = ["--all"] if bulk else ["--record", ID]
        if script == SYNC and not {"--check", "--plan"}.intersection(args):
            mode = 2 if (self.root / "docs/public-ai-task-flows").exists() else 1
            scope.extend(["--flow", f"{'@all' if bulk else ID} adopt steps mode{mode} confirm ready"])
        p = subprocess.run([sys.executable, "-B", str(script), *scope, *map(str, args)], cwd=self.root,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def snapshot(self):
        return {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob("*.md")}

    def test_plan_check_write_and_repeat(self):
        before = self.snapshot()
        plan = self.cli("--plan")
        self.assertIn("2031-02.md", plan)
        self.cli("--check", ok=False)
        self.assertEqual(before, self.snapshot())
        self.cli()
        self.cli(script=CHECK)
        self.assertIn("## 2031-W01", self.first.read_text())
        self.assertIn("不可覆盖", self.feature.read_text())
        self.assertIn("最近更新日期：2031-02-03", self.feature.read_text())
        self.assertEqual(self.feature.read_text().count(f"[{ID}]"), 1)
        self.assertIn("任务总数：1", (self.time / "README.md").read_text())
        done = self.snapshot()
        self.cli("--check")
        self.cli()
        self.assertEqual(done, self.snapshot())

    def test_month_links_follow_source_across_months_and_repair_stale_pages(self):
        files = [self.root / f"docs/报告-{n}.md" for n in range(5)]
        for target in files:
            target.write_text("# 结果\n")
        summary = "，".join(f"[结果 {i}](../{p.name}#结果)" for i, p in enumerate(files))
        source = self.src.read_text().replace("核对重复请求", summary)
        self.src.write_text(source)
        self.cli()
        pages = [self.first, self.time / "2031/2031-01.md", self.time / "2031/2031-02.md"]
        corrected = summary.replace("](../", "](../../")
        for page in pages:
            self.assertIn(corrected, page.read_text())
            for target in files:
                self.assertTrue((page.parent / "../../" / target.name).samefile(target))
        # Simulate a pre-fix page. A check must flag it without writing to disk.
        self.first.write_text(self.first.read_text().replace(corrected, summary) + "\n人工说明\n")
        stale = self.snapshot()
        self.assertIn("2030-12.md", self.cli("--check", ok=False))
        self.assertEqual(self.snapshot(), stale)
        self.cli(bulk=True)
        self.assertIn(corrected, self.first.read_text())
        self.assertIn("人工说明", self.first.read_text())
        self.assertEqual(self.src.read_text(), source)
        done = self.snapshot()
        self.cli()
        self.cli("--check", bulk=True)
        self.assertEqual(self.snapshot(), done)

    def test_public_month_links_keep_markdown_syntax_and_external_references(self):
        public = self.root / "docs/public-ai-task-flows/2030/2030-12.md"
        public.parent.mkdir(parents=True)
        self.src.rename(public)
        unchanged = (
            r"[站点](https://example.org/a) [邮件](mailto:qa@example.org) [网络](//example.org/a) "
            r"[根](/docs/x.md) [锚点](#结果) [参数](?lang=zh) [空]() "
            r"`[示例](../code.md)` ``[示例](../code2.md)`` \[字面](../escaped.md)"
        )
        local = ('[计划](./plan.md?x=1#结论 "说明") ![图](../../图.png) '
                 '[带空格](<../文 档.md#标题>) [括号](../../版本(2).md) [编码](../../a%20b.md)')
        expected = ('[计划](../../public-ai-task-flows/2030/plan.md?x=1#结论 "说明") ![图](../../图.png) '
                    '[带空格](<../../public-ai-task-flows/文 档.md#标题>) '
                    '[括号](../../版本(2).md) [编码](../../a%20b.md)')
        public.write_text(record().replace("核对重复请求", local + " " + unchanged))
        self.cli()
        self.assertIn(expected + " " + unchanged, self.first.read_text())
        self.cli("--check")

    def test_nested_source_directory_is_encoded_without_reencoding_the_link(self):
        nested = self.src.parent / "材料 A (#1)" / self.src.name
        nested.parent.mkdir()
        self.src.rename(nested)
        nested.write_text(record().replace("核对重复请求", "[附录](files/a%20b.md#附录)"))
        before = self.snapshot()
        for params in ([], ["--flow", f"{ID} adopt steps mode1"],
                       ["--flow", f"{ID} adopt steps mode2 confirm ready"],
                       ["--flow", f"{ID} adopt steps mode1 confirm ready pause"]):
            result = subprocess.run([sys.executable, "-B", str(SYNC), "--record", ID, *params],
                                    cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(self.snapshot(), before)
        self.cli()
        self.assertIn("[附录](../../ai-task-flows/材料%20A%20%28%231%29/files/a%20b.md#附录)",
                      self.first.read_text())
        self.cli("--check")

    def test_reschedule_rekey_and_refresh(self):
        self.cli()
        self.src.write_text(record(dates="2031-03-04", feature="app.order.cancel", title="取消"))
        self.cli()
        self.cli(script=CHECK)
        self.assertNotIn(ID, self.first.read_text())
        self.assertNotIn("2031-W01", self.first.read_text())
        self.assertNotIn(ID, self.feature.read_text())
        self.assertIn("不可覆盖", self.feature.read_text())
        self.assertIn(ID, (self.feature.parent / "generated.md").read_text())
        self.assertIn("取消", (self.time / "2031/2031-03.md").read_text())
        self.cli("--check")

    def test_public_sources_and_manual_links(self):
        public = self.root / "docs/public-ai-task-flows/2030/2030-12.md"
        public.parent.mkdir(parents=True)
        self.src.rename(public)
        self.feature.write_text(self.feature.read_text() + f"- 后续延续任务：[{ID}：已有说明](../public-ai-task-flows/2030/2030-12.md#{ID.lower()})\n")
        self.cli("--records-root", self.root, "--repo", self.root.parent)
        self.cli(script=CHECK)
        self.assertEqual(self.feature.read_text().count(ID), 1)
        self.assertIn("已有说明", self.feature.read_text())
        self.assertIn(public.name, self.first.read_text())

    def test_duplicate_invalid_and_missing_source_never_write(self):
        for text in (record() + record(), record(dates="2030-02-30"), record(feature="../escape"), "# empty"):
            with self.subTest(text=text[:40]):
                self.src.write_text(text)
                before = self.snapshot()
                self.cli(ok=False)
                self.assertEqual(before, self.snapshot())

    def test_bulk_keeps_manual_content_and_unselected_sources(self):
        second = "REC-2030-12-31-02"
        self.src.write_text(record() + record(key=second) + "### 1\n- 标题：历史\n")
        self.cli()
        self.assertNotIn(second, self.first.read_text())
        self.cli(bulk=True)
        self.assertIn(second, self.first.read_text())
        self.first.write_text(self.first.read_text() + "\n人工备注\n")
        self.src.write_text(self.src.read_text().replace("标题：重试", "标题：重试验证"))
        self.cli(bulk=True)
        self.assertIn("人工备注", self.first.read_text())
        self.cli("--check", bulk=True)
        self.src.write_text(record() + record(key=second, dates="2032-01-01"))
        before = self.snapshot()
        self.cli(bulk=True, ok=False)
        self.assertEqual(before, self.snapshot())

    def test_output_symlink_is_rejected(self):
        outside = self.root / "elsewhere"
        outside.mkdir()
        self.time.symlink_to(outside, target_is_directory=True)
        self.cli(ok=False)
        self.assertEqual(list(outside.iterdir()), [])
