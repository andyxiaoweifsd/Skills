"""Exercise incremental record updates against the actual parser and index generator."""

import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import update_task_record as update

ID = "TEST-2030-01-07-01"
SOURCE = Path("docs/ai-task-flows/thread.md")
SAMPLE = f"""# 多事项

### {ID}

- 标题：当前事项
- 工作日期：2030-01-07
- 记录类型：新需求
- 版本号：未提供
- 当前状态：进行中
- 产出摘要：核实场景
- 功能追踪键：sample.app
- 验证：待补充
  - 验收条件：AC1 | 保留已有值 | 检查原文
  - 候选版本：sha256:{'a'*64}
  - 交付测试：@ | T1 | 通过 | 0 | 原始核对结果

### TEST-2030-01-07-02

- 产出摘要：其他事项完整保留
"""


class RecordUpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / SOURCE
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(SAMPLE.replace("\n", "\r\n").encode("utf-8-sig"))
        for name, (before, after) in update.indexes.plan(self.root, [ID]).items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            update.files.write_atomic(self.root / name, before, after)

    def snapshot(self):
        return {f: f.read_bytes() for f in self.root.rglob("*.md")}

    def commit_plan(self, pending, key=None, mode=1):
        with contextlib.redirect_stdout(io.StringIO()):
            update.apply(self.root, ID, pending, key or update.fingerprint(self.root, ID, pending),
                         facts=f"{ID} adopt steps mode{mode} confirm ready")

    def test_preview_targeted_write_history_indexes_and_repeat(self):
        changes = {"当前状态": "已完成", "产出摘要": "复验通过", "验证": "检查原始证据"}
        before = self.snapshot()
        pending = update.plan(self.root, ID, changes, "沿用旧约束")
        self.assertEqual(self.snapshot(), before)
        self.assertIn(SOURCE, pending)
        self.assertTrue(any(f.name == "2030-01.md" for f in pending))
        self.commit_plan(pending)
        raw = self.source.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertEqual(raw.split("  - 验收条件".encode())[1], before[self.source].split("  - 验收条件".encode())[1])
        self.assertIn("原当前状态：进行中", raw.decode())
        self.assertIn("原验证：待补充", raw.decode())
        self.assertEqual(update.indexes.plan(self.root, [ID]), {})
        self.assertEqual(update.plan(self.root, ID, changes, "沿用旧约束"), {})
        more = update.plan(self.root, ID, {}, "仅追加新决策")
        self.assertEqual(list(more), [SOURCE])
        self.commit_plan(more)
        self.assertIn("  - 决策：沿用旧约束\n  - 决策：仅追加新决策", self.source.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            update.plan(self.root, ID, {"当前状态": "进行中"})

    def test_reject_ambiguous_or_unsafe_updates(self):
        for change in ({"当前状态": "成功"}, {"产出摘要": "新摘要\n- 当前状态：已完成"},
                       {"验证": "- 交付审查：@ | 架构 | 通过 | 注入"}, {"记录 ID": "new"}, {"验证": ""}):
            with self.assertRaises(ValueError):
                update.plan(self.root, ID, change)
        for content in (SAMPLE + SAMPLE, SAMPLE.replace("- 产出摘要：核实场景", "- 产出摘要：甲\n- 产出摘要：乙"),
                        SAMPLE.replace("- 当前状态：", "- 状态："), SAMPLE.replace("  - 验收条件：",
                        "  - 阻塞问题：B1 | 未决 | 等待决定\n  - 验收条件：")):
            self.source.write_text(content, encoding="utf-8")
            with self.assertRaises(ValueError):
                update.plan(self.root, ID, {"当前状态": "已完成"})

    def test_preview_binds_input_and_content(self):
        first = update.plan(self.root, ID, {"产出摘要": "变更一"})
        key = update.fingerprint(self.root, ID, first)
        with self.assertRaises(ValueError):
            self.commit_plan(update.plan(self.root, ID, {"产出摘要": "变更二"}), key)
        self.source.write_text(SAMPLE + "另有改动", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.commit_plan(update.plan(self.root, ID, {"产出摘要": "变更一"}), key)
        self.assertTrue(self.source.read_text(encoding="utf-8").endswith("另有改动"))

    def test_index_failure_restores_own_write_but_preserves_concurrent_edit(self):
        for concurrent in (False, True):
            pending = update.plan(self.root, ID, {"产出摘要": "新进展"})
            before = self.snapshot()
            write = update.files.write_atomic

            def fail(path, old, new):
                if path != self.source:
                    if concurrent:
                        self.source.write_text("他人编辑", encoding="utf-8")
                    raise OSError("index failed")
                write(path, old, new)

            with patch.object(update.files, "write_atomic", side_effect=fail):
                with self.assertRaises(ValueError if concurrent else OSError):
                    self.commit_plan(pending)
            if concurrent:
                self.assertEqual(self.source.read_text(encoding="utf-8"), "他人编辑")
            else:
                self.assertEqual(self.snapshot(), before)

    def test_public_month_uses_same_id_and_preserves_neighbors(self):
        dest = self.root / "docs/public-ai-task-flows/2030/2030-01.md"
        dest.parent.mkdir(parents=True)
        self.source.rename(dest)
        pending = update.plan(self.root, ID, {"产出摘要": "公共记录摘要"})
        before = self.snapshot()
        for mode in (1, 3):
            with self.assertRaisesRegex(ValueError, "记录方式不匹配"):
                self.commit_plan(pending, mode=mode)
            self.assertEqual(self.snapshot(), before)
        self.commit_plan(pending, mode=2)
        after = dest.read_text(encoding="utf-8-sig")
        self.assertIn("- 产出摘要：公共记录摘要", after)
        self.assertIn("- 产出摘要：其他事项完整保留", after)
        self.assertFalse(self.source.exists())
        self.assertEqual(update.indexes.plan(self.root, [ID]), {})

    def test_unchanged_field_preserves_bytes_and_duplicate_ids_stop(self):
        original = self.snapshot()
        self.assertEqual(update.plan(self.root, ID, {"验证": "待补充"}), {})
        self.assertEqual(original, self.snapshot())
        other = self.source.with_name("other.md")
        other.write_bytes(self.source.read_bytes())
        with self.assertRaises(ValueError):
            update.plan(self.root, ID, {"验证": "人工核实"})
