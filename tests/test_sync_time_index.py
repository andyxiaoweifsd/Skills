"""Exercise the time-index commands against small, isolated project archives."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
INDEX = Path("docs/ai-task-time-index")
SOURCE = Path("docs/ai-task-flows/work.md")
README = INDEX / "README.md"
BEGIN = "<!-- BEGIN GENERATED TIME INDEX -->"
END = "<!-- END GENERATED TIME INDEX -->"
JAN = "T-2031-01-02-01"
DEC = "T-2030-12-29-01"


def entry(record_id, date, title, *, legacy=False, completed=None):
    heading = "1" if legacy else record_id
    fields = [
        ("记录 ID", record_id),
        ("日期" if legacy else "工作日期", date),
        ("成果名称" if legacy else "标题", title),
        ("状态" if legacy else "当前状态", "已完成"),
        ("来源载体", SOURCE.as_posix()),
        ("产出摘要", "完成验证"),
    ]
    if completed:
        fields.append(("完成日期", completed))
    return f"### {heading}\n" + "".join(f"- {name}：{value}\n" for name, value in fields)


def write_month(root, month, *entries, week="2031-W01"):
    path = root / INDEX / month[:4] / f"{month}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {month}\n\n## {week}\n\n" + "\n".join(entries), encoding="utf-8")
    return path


def snapshot(root):
    return {path: path.read_bytes() for path in root.rglob("*.md")}


class TimeIndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "project"
        self.item = entry(JAN, "2031-01-02", "一月任务")
        self.month = write_month(self.project, "2031-01", self.item)
        self.readme = self.project / README

    def command(self, script, *args, cwd=None, code=0):
        before = snapshot(self.root)
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), *args],
            cwd=cwd or self.project, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
        )
        self.assertEqual(result.returncode, code, result.stdout)
        if "--check" in args or script == "check_task_flow.py" or code:
            self.assertEqual(snapshot(self.root), before, "只读检查修改了项目文件")
        return result.stdout

    def sync(self, *args, **options):
        if "--check" not in args:
            args += ("--flow", "@overview adopt steps mode1 confirm ready")
        return self.command("sync_time_index.py", *args, **options)

    def test_missing_and_single_record_scope_cannot_rebuild(self):
        self.command("sync_time_index.py", code=1)
        self.command("sync_time_index.py", "--flow", f"{JAN} adopt steps mode1 confirm ready", code=1)
        self.assertFalse(self.readme.exists())

    def test_missing_stale_and_idempotent(self):
        self.sync("--check", code=1)
        before = self.month.read_bytes()
        self.sync()
        generated = self.readme.read_text(encoding="utf-8")
        self.assertIn("2031/2031-01.md", generated)
        self.assertIn("一月任务", generated)
        self.assertEqual(self.month.read_bytes(), before)
        self.sync("--check")
        os.utime(self.readme, (1_600_000_000, 1_600_000_000))
        timestamp = self.readme.stat().st_mtime_ns
        self.sync()
        self.assertEqual(self.readme.stat().st_mtime_ns, timestamp)
        self.assertEqual(self.readme.read_text(encoding="utf-8"), generated)
        self.readme.write_text(generated.replace("一月任务", "过期标题"), encoding="utf-8")
        self.sync("--check", code=1)
        self.sync()
        self.assertEqual(self.readme.read_text(encoding="utf-8"), generated)

    def test_migration_and_regeneration_preserve_manual_sections(self):
        prefix = "# 总表\n\n## 书写约定\n\n请保留前面的手工说明。\n\n"
        suffix = "## 维护笔记\n\n请保留后面的手工说明。\n"
        old = "## 快速链接\n\n- 已过期链接\n\n## 年份索引\n\n### 2020\n\n## 最近更新内容\n\n"
        self.readme.write_text(prefix + old + suffix, encoding="utf-8")
        self.sync()
        write_month(self.project, "2031-01", self.item.replace("一月任务", "修改后"))
        self.sync()
        text = self.readme.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(prefix), text)
        self.assertTrue(text.endswith(suffix), text)
        block = text.split(BEGIN)[1].split(END)[0]
        self.assertIn("修改后", block)
        self.assertNotIn("已过期链接", text)
        for heading in ("## 快速链接", "## 年份索引", "## 最近更新内容", BEGIN, END):
            self.assertEqual(text.count(heading), 1)

    def test_legacy_fields_cross_year_deduplication_and_date_order(self):
        span = entry(DEC, "2030-12-29 - 2031-01-02", "跨年交付", legacy=True, completed="2031-01-04")
        old_month = write_month(self.project, "2030-12", span)
        newer = entry("T-2031-01-08-01", "2031-01-08", "较新")
        write_month(self.project, "2031-01", self.item, span, newer)
        self.sync()
        text = self.readme.read_text(encoding="utf-8")
        self.assertRegex(text, r"任务总数[^\n]*3\s*条")
        self.assertRegex(text, r"2030/2030-12\.md\)[^\n]*1\s*条[^\n]*2030-12-31")
        self.assertRegex(text, r"2031/2031-01\.md\)[^\n]*3\s*条[^\n]*2031-01-08")
        recent = text.split("## 最近更新内容")[1]
        self.assertEqual(recent.count(DEC), 1)
        span_row = next(line for line in recent.splitlines() if DEC in line)
        for value in ("2030-12-29", "2031-01-02", "2031-01-04", "已完成"):
            self.assertIn(value, span_row)
        self.assertLess(recent.index("较新"), recent.index("跨年交付"))
        self.assertLess(recent.index("跨年交付"), recent.index("一月任务"))
        old_month.unlink()
        self.sync("--check", code=1)
        self.sync()
        after = self.readme.read_text(encoding="utf-8")
        self.assertNotIn("2030/2030-12.md", after)
        self.assertEqual(after.count(DEC), 1)

    def test_explicit_target_and_separate_archive(self):
        other = self.root / "other"
        write_month(other, "2031-01", self.item.replace("一月任务", "另一个项目"))
        self.sync("--repo", other)
        self.assertFalse(self.readme.exists())
        self.assertIn("另一个项目", (other / README).read_text(encoding="utf-8"))
        self.sync("--repo", other, "--records-root", self.project)
        self.assertIn("一月任务", self.readme.read_text(encoding="utf-8"))
        self.assertNotIn("另一个项目", self.readme.read_text(encoding="utf-8"))

    def test_strict_record_reports_stale_managed_index(self):
        source = self.project / SOURCE
        source.parent.mkdir(parents=True)
        source.write_text(self.item + "- 记录类型：新需求\n- 版本号：1\n- 验证：已核对\n", encoding="utf-8")
        self.command("check_task_flow.py", "--record", JAN)
        self.sync()
        self.command("check_task_flow.py", "--record", JAN)
        generated = self.readme.read_text(encoding="utf-8")
        self.readme.write_text(generated.replace("一月任务", "漂移"), encoding="utf-8")
        self.command("check_task_flow.py", "--record", JAN, code=1)
        self.command("check_task_flow.py")
        self.sync()
        self.command("check_task_flow.py", "--record", JAN)


if __name__ == "__main__":
    unittest.main()
