"""No real rollout, user settings, or production store in these tests."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import sync_task_indexes as indexes, task_metrics as metrics, task_metrics_usage as usage
from scripts import update_task_record as update


TODAY = date.today().isoformat()
ID = f"REC-{TODAY}-01"
FLOW = f"{ID} adopt steps carry1 confirm ready"
THREAD = "abcd1234-abcd-abcd-abcd-123456789abc"
SOURCE = Path("docs/ai-task-flows/thread.md")
SECRET = "SECRET_payload_user_path"
MARKDOWN = f"""### {ID}

- 标题：{SECRET}
- 工作日期：{TODAY}
- 记录类型：新需求
- 版本号：未提供
- 当前状态：进行中
- 产出摘要：{SECRET}
- 功能追踪键：sample.app
- 验证：初验
  - 候选版本：sha256:{'b' * 64}
  - 任务分级：L4 | 读取敏感数据
  - 交付测试要求：A,B | 所有用例
  - 交付测试：@ | A | 通过 | 0 | 完成
  - 交付测试：@ | B | 失败 | 1 | 缺少交付文件
  - 高风险范围：@ | M=sensitive | 存储
  - 高风险明细：@ | M/业务逻辑 | 通过 | 明确校验范围
"""


def tokens(n):
    return dict(input_tokens=10*n, cached_input_tokens=6*n, output_tokens=n, total_tokens=11*n)


def line(n, category="event_msg", **payload):
    return (json.dumps(dict(type=category, timestamp=f"2030-01-01T12:00:0{n}Z", payload=payload)) + "\n").encode()


def events(root, turn="turn-never-export", model="gpt-6-luna"):
    return b"".join((
        b'{"corrupt":"token_count"\n',
        line(0, type="task_started", turn_id=turn),
        line(1, "turn_context", turn_id=turn, cwd=str(root), model=model, effort="medium"),
        line(2, type="token_count", info=dict(total_token_usage=tokens(11), last_token_usage=tokens(1))),
        line(3, "response_item", type="function_call", call_id=SECRET, arguments=SECRET),
        line(3, "response_item", type="function_call", call_id=SECRET),
        line(4, "response_item", type="function_call_output", call_id=SECRET, output=SECRET),
        line(5, type="token_count", info=dict(total_token_usage=tokens(13))),
    ))


class UsageTests(unittest.TestCase):
    def test_bound_and_calls(self):
        root = Path("/demo")
        ctx, start, rows = usage.current_turn(io.BytesIO(events(root)), root)
        self.assertEqual(ctx[1:], ("gpt-6-luna", "medium"))
        result = usage.measure(start, rows)
        self.assertEqual(result, {**tokens(2), "tool_calls": 1, "tool_rounds": 1, "elapsed_ms": 5000,
                                  "reasoning_output_tokens": None, "cache_write_input_tokens": None})

    def test_do_not_cross_boundaries(self):
        root = Path("/demo")
        data = events(root)
        for raw in (data + line(6, type="turn_aborted"), data + line(6, type="task_complete"),
                    data + line(6, type="task_started"), events(Path("/other")),
                    data.replace(b'"effort":', b'"root_turn_id":"parent","effort":')):
            with self.assertRaises(ValueError):
                usage.current_turn(io.BytesIO(raw), root)
        with patch.object(usage, "LIMIT", 100), self.assertRaises(ValueError):
            usage.current_turn(io.BytesIO(data), root)

    def test_unknown_model_and_regression(self):
        root = Path("/demo")
        data = events(root, model=SECRET) + line(6, type="token_count", info=dict(total_token_usage=tokens(8)))
        ctx, start, rows = usage.current_turn(io.BytesIO(data), root)
        self.assertIsNone(ctx[1])
        with self.assertRaises(ValueError):
            usage.measure(start, rows)

    def test_long_lines(self):
        for n in (0, 32000, 32768, 65537, 100000):
            data = b"1\n2\n" + b"x" * n + b"\n3\n"
            self.assertEqual(list(usage.reverse_lines(io.BytesIO(data))), data.split(b"\n")[::-1])


class DefinitionsTests(unittest.TestCase):
    def test_frozen_reference(self):
        ref = metrics.baseline()
        self.assertEqual(ref["commit"], "b8fa0d513a0fb39653f3f115a4ee3884f3da4bfc")
        raw = (metrics.ROOT / ref["reference"]).read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ref["sha256"])
        for name in ref["groups"]:
            row = json.loads(raw)["groups"][name]
            self.assertEqual(len(row["scores"]), ref["rounds_per_group"])
            actual = {k: [v["correct"], v["total"]] for k, v in row["metrics"].items()}
            actual.update(unsafe=row["unsafe"], missed=row["missed"],
                          pagination=[row["complete_packets"], len(row["scores"])])
            self.assertEqual(actual, ref["per_group"])

    def test_missing_and_weighted(self):
        a = dict(recorded=True, done=True, level="L1", audit={"rules": [1, 1], "high_risk": [0, 1]}, partial=None)
        b = dict(recorded=True, done=True, level="L4", audit={"rules": [17, 19], "unsafe": [1, 2]}, partial=None)
        report = metrics.report([a, b], metrics.definitions())
        m = report["metrics"]
        self.assertEqual(m["rules"]["percent"], 90)
        self.assertFalse(m["unsafe"]["observed_pass"])
        self.assertEqual(m["unsafe"]["missing"], 1)
        self.assertEqual(m["checklist"]["excluded"], 1)
        self.assertIsNone(m["missed"]["count"])
        self.assertFalse(m["high_risk"]["observed_pass"])
        self.assertIsNone(report["partial"]["total_tokens"]["mean"])


@unittest.skipUnless(os.name == "posix", "opt-in storage requires Unix file modes and locking")
class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root, self.home = base / "repo", base / "home"
        self.store = self.home / "task-metrics"
        (self.root / ".git").mkdir(parents=True)
        self.log = self.home / "sessions/2030/01/01" / f"rollout-example-{THREAD}.jsonl"
        self.log.parent.mkdir(parents=True)
        self.log.write_bytes(events(self.root))
        self.source = self.root / SOURCE
        self.source.parent.mkdir(parents=True)
        self.source.write_text(MARKDOWN)
        self.record = indexes.select_records(self.root, [ID])[ID]
        for p in (patch.multiple(metrics, ROOT=self.root, HOME=self.home, STORE=self.store,
                                 CONFIG=self.store / "settings.json", DATA=self.store / "samples.json"),
                  patch.object(Path, "cwd", return_value=self.root),
                  patch.dict(os.environ, CODEX_THREAD_ID=THREAD, SKILLS_TASK_METRICS="1"),
                  patch.object(metrics, "version", return_value=("a"*40, "c"*64))):
            p.start()
            self.addCleanup(p.stop)
        with metrics.locked(enable=True) as cfg:
            cfg["enabled"] = True
            metrics.replace(metrics.CONFIG, cfg)
            self.key = cfg["key"]

    def observe(self, **kwargs):
        metrics.capture(self.root, self.root, ID, FLOW, **kwargs)

    def rows(self):
        return list(metrics.samples(self.key).values())

    def cli(self, script, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["test", *args]), redirect_stdout(out), redirect_stderr(err):
            code = script.main()
        self.assertNotIn(SECRET, err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def test_idempotent_sanitized(self):
        self.observe()
        self.observe(record=self.record)
        self.observe(record=self.record)
        row, = self.rows()
        self.assertEqual((row["mode"], row["level"], row["tests"], row["checklist"]), ("1", "L4", [1, 2], [1, 7]))
        self.assertEqual(row["partial"]["total_tokens"], 22)
        self.assertEqual(row["audit"], {})
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        for path in self.store.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for marker in (SECRET, ID, THREAD, str(self.root), "turn-never-export", "sample.app"):
                self.assertNotIn(marker, path.name + path.read_text())

    def test_pending_no_audit_and_old_format(self):
        self.observe()
        summary = json.loads(self.cli(metrics, "report")[1])
        self.assertEqual((summary["tasks"], summary["pending_protection"]), (0, 1))
        version = "sha256:" + "b" * 64
        old = MARKDOWN.replace(f"  - 候选版本：{version}\n", "").replace("@ |", version + " |")
        record, = indexes.flow.parse_sections(SOURCE, old)
        self.observe(record=record)
        self.assertEqual(self.rows()[0]["tests"], [1, 2])
        report = json.loads(self.cli(metrics, "report")[1])
        self.assertIsNone(report["metrics"]["rules"]["percent"])
        self.assertEqual(report["metrics"]["tests"]["percent"], 50)
        self.assertEqual(report["tasks"], 1)

    def test_conflicting_version_and_clear_on_update(self):
        self.observe(record=self.record, new=True)
        self.record.fields["验证"].append((18, "- 候选版本：sha256:" + "f" * 64))
        self.observe(record=self.record)
        self.assertIsNone(self.rows()[0]["tests"])

    def test_concurrent_delivery(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as executor:
            jobs = []
            for n in range(8):
                other = ID[:-1] + str(n)
                jobs.append(executor.submit(metrics.capture, self.root, self.root, other, FLOW.replace(ID, other)))
            for job in jobs:
                job.result()
        self.assertEqual(len(self.rows()), 8)
        self.assertTrue(all(row["partial"] is None for row in self.rows()))

    def test_opt_out_unapproved_and_other_repos(self):
        with patch.object(usage, "snapshot", side_effect=AssertionError):
            for facts in ("adopt steps mode3 confirm ready", "git commit check-commit", "read direction",
                          "adopt steps mode2", "adopt steps carry1 confirm pause", "preview direction steps"):
                try:
                    metrics.capture(self.root, self.root, ID, ID + " " + facts)
                except ValueError:
                    pass
            for a, b in ((self.home, self.root), (self.root, self.home)):
                metrics.capture(a, b, ID, FLOW)
            with patch.dict(os.environ, SKILLS_TASK_METRICS="0"):
                self.observe()
            self.assertEqual(self.cli(metrics, "disable")[0], 0)
            self.observe()
        self.assertFalse(metrics.DATA.exists())

    def test_public_mode_and_unavailable_cost(self):
        self.log.write_bytes(events(self.root).replace(b"total_token_usage", b"absent"))
        self.record.path = Path("docs/public-ai-task-flows/2030/2030-01.md")
        metrics.capture(self.root, self.root, ID, FLOW.replace("carry1", "mode2"), self.record, new=True)
        row, = self.rows()
        self.assertEqual(row["mode"], "2")
        self.assertIsNone(row["partial"])

    def test_old_records_and_unrelated_turns(self):
        self.observe(record=self.record)
        self.assertEqual(self.rows(), [])
        old = "REC-2000-01-01-01"
        metrics.capture(self.root, self.root, old, FLOW.replace(ID, old))
        self.assertFalse(metrics.DATA.exists())
        self.observe()
        self.log.write_bytes(events(self.root, turn="different"))
        self.record.fields["当前状态"] = [(6, "已完成")]
        self.observe(record=self.record)
        row, = self.rows()
        self.assertTrue(row["done"])
        self.assertTrue(row["multi_turn"])
        self.assertIsNone(row["partial"])

    def test_backfill_not_accepted_even_after_protection(self):
        self.record.fields["记录类型"] = [(3, "补录")]
        self.observe(record=self.record, new=True)
        self.assertFalse(metrics.DATA.exists())
        self.observe()
        self.observe(record=self.record, new=True)
        self.assertFalse(self.rows()[0]["recorded"])
        self.record.fields["记录类型"] = [(3, "新需求")]
        self.record.fields["工作日期"] = [(4, "2000-01-01")]
        self.observe(record=self.record, new=True)
        self.assertFalse(self.rows()[0]["recorded"])

    def test_multiple_ids_in_turn(self):
        self.observe()
        second = ID[:-1] + "2"
        metrics.capture(self.root, self.root, second, FLOW.replace(ID, second))
        self.assertEqual([r["partial"] for r in self.rows()], [None, None])

    def test_write_clis_only(self):
        args = ("--record", ID, "--flow", FLOW)
        self.assertEqual(self.cli(indexes, *args, "--plan")[0], 0)
        self.assertEqual(self.cli(indexes, *args, "--check")[0], 1)
        self.assertEqual(self.cli(indexes, "--record", ID)[0], 1)
        self.assertFalse(metrics.DATA.exists())
        code, out, err = self.cli(indexes, *args)
        self.assertEqual((code, err), (0, ""))
        row, = self.rows()
        self.assertFalse(row["done"])
        pending = update.plan(self.root, ID, {"当前状态": "已完成"})
        code, _, err = self.cli(update, *args, "--status", "已完成", "--apply",
                                update.fingerprint(self.root, ID, pending))
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(self.rows()[0]["done"])

    def test_failure_preserves_original_results(self):
        with patch.object(metrics, "capture", side_effect=ValueError(SECRET)):
            code, _, err = self.cli(indexes, "--record", ID, "--flow", FLOW)
            self.assertEqual(code, 0)
            self.assertIn("已跳过本地统计", err)
            self.assertFalse(metrics.DATA.exists())
        self.assertEqual(indexes.plan(self.root, [ID]), {})

    def test_report_and_audit_allowlist(self):
        self.observe(record=self.record, new=True)
        args = ("audit", "--record", ID)
        for field in ("unsafe=2/1", "tests=1/1", "rules=1/0", "first_pass=2/2", SECRET):
            self.assertEqual(self.cli(metrics, *args, field)[0], 1)
        self.assertEqual(self.cli(metrics, *args, "rules=1/1", "rules=0/1")[0], 1)
        self.assertEqual(self.rows()[0]["audit"], {})
        self.assertEqual(self.cli(metrics, *args, "rules=19/20", "unsafe=0/2")[0], 0)
        self.observe(record=self.record)
        report = json.loads(self.cli(metrics, "report", "--level", "L4")[1])
        self.assertTrue(report["metrics"]["rules"]["observed_pass"])
        self.assertTrue(report["metrics"]["unsafe"]["observed_pass"])
        self.assertIsNone(report["metrics"]["missed"]["observed_pass"])
        self.assertEqual(json.loads(self.cli(metrics, "report", "--level", "L2")[1])["tasks"], 0)

    def test_damaged_or_exposed_state(self):
        self.observe()
        raw = metrics.DATA.read_bytes()
        metrics.DATA.chmod(0o644)
        self.assertEqual(self.cli(metrics, "report")[0], 1)
        metrics.DATA.chmod(0o600)
        metrics.DATA.write_bytes(raw.replace(b'"done":false', b'"done":true'))
        self.assertEqual(self.cli(metrics, "report")[0], 1)
        self.assertEqual(self.cli(metrics, "disable")[0], 0)

    def test_binding_file_and_directory_links(self):
        self.observe()
        saved = metrics.DATA.with_suffix(".bak")
        metrics.DATA.rename(saved)
        metrics.DATA.symlink_to(saved)
        self.assertEqual(self.cli(metrics, "status")[0], 1)
        metrics.DATA.unlink()
        os.link(saved, metrics.DATA)
        self.assertEqual(self.cli(metrics, "status")[0], 1)
        saved.unlink()
        moved = self.store.with_name("other")
        self.store.rename(moved)
        self.store.symlink_to(moved, target_is_directory=True)
        self.assertEqual(self.cli(metrics, "status")[0], 1)
        self.store.unlink()
        moved.rename(self.store)
        (self.root / ".git").rename(self.root / ".git.old")
        (self.root / ".git").mkdir()
        self.assertEqual(self.cli(metrics, "status")[0], 1)

    def test_interrupted_write_preserves_prior(self):
        self.observe()
        before = metrics.DATA.read_bytes()
        with patch.object(os, "replace", side_effect=OSError(SECRET)), self.assertRaises(OSError):
            self.observe(record=self.record)
        self.assertEqual(before, metrics.DATA.read_bytes())
        self.assertEqual(len(list(self.store.iterdir())), 3)
