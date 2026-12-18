"""Only host counters are measured. Explicit text samples remain estimates."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import task_usage as usage


def count(n, *, first=True, details=True):
    current = {"input_tokens": n * 10, "output_tokens": n * 2, "total_tokens": n * 12}
    if details:
        current.update(cached_input_tokens=n * 7, reasoning_output_tokens=n)
    return {"type": "token_count", "info": {"total_token_usage": current,
            "last_token_usage": current if first else None}}


START = {"type": "task_started", "turn_id": "x"}
END = {"type": "task_complete", "turn_id": "x"}


class UsageTests(unittest.TestCase):
    def test_only_selected_task_no_double_counting(self):
        stream = [("a", START), ("b", count(3)), ("c", END), ("d", START),
                  ("e", count(3)), ("f", count(6, first=False)), ("g", count(6)),
                  ("h", {"type": "token_count", "info": None}), ("i", count(8)), ("j", END)]
        result = usage.summarize(stream)
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["usage"]["total_tokens"], 60)
        self.assertEqual(result["usage"]["input_tokens"], 50)
        self.assertEqual(result["usage"]["cached_input_tokens"], 35)
        self.assertEqual(result["usage"]["reasoning_output_tokens"], 5)
        self.assertIsNone(result["usage"]["cache_write_input_tokens"])
        self.assertEqual(result["cache_fraction"], .7)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(usage.summarize(stream, "a")["usage"]["total_tokens"], 36)
        with self.assertRaises(ValueError):
            usage.summarize(stream, "unknown")

    def test_gaps_resets_invalid_or_incomplete_counters(self):
        bad = count(3)
        bad["info"]["total_token_usage"]["input_tokens"] = True
        high = count(1)
        high["info"]["total_token_usage"]["cached_input_tokens"] = 11
        for rows in ([], [count(2, first=False)], [count(2), count(1)], [bad], [high],
                     [count(1), {"type": "token_count", "info": {}}],
                     [count(1), dict(END, turn_id="other")]):
            with self.assertRaises(ValueError):
                usage.summarize([("a", START), *[(str(i), row) for i, row in enumerate(rows)]])
        with self.assertRaises(ValueError):
            usage.summarize([("a", count(1))])
        partial = usage.summarize([("a", START), ("b", count(1, details=False))])
        self.assertEqual(partial["status"], "partial")
        self.assertIsNone(partial["cache_fraction"])
        self.assertIsNone(partial["usage"]["reasoning_output_tokens"])
        aborted = usage.summarize([("a", START), ("b", count(1)), ("c", {"type": "turn_aborted"})])
        self.assertEqual(aborted["status"], "aborted")

    def test_file_selection_and_no_raw_content_or_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ident = "12345678-1234-1234-1234-123456789abc"
            directory = root / "sessions/2030/01/02"
            directory.mkdir(parents=True)
            file = directory / f"rollout-date-{ident}.jsonl"
            items = [START, {"type": "user_message", "message": "SECRET"}, count(2), END]
            data = [json.dumps({"timestamp": str(i), "type": "event_msg", "payload": item})
                    for i, item in enumerate(items)]
            file.write_text("\n".join(data), encoding="utf-8")
            self.assertEqual(usage.session_file(ident, root), file)
            result = subprocess.check_output([sys.executable, "-B", usage.__file__, "--session", file], text=True)
            self.assertEqual(json.loads(result)["usage"]["total_tokens"], 24)
            for private in ("SECRET", "turn_id", ident, str(root)):
                self.assertNotIn(private, result)
            (directory / f"rollout-duplicate-{ident}.jsonl").touch()
            with self.assertRaises(ValueError):
                usage.session_file(ident, root)
            file.write_text(data[2][:-2], encoding="utf-8")
            with self.assertRaises(ValueError):
                list(usage.events(file))

    def test_calls_deduplicate_by_id_and_exclude_outputs_and_other_turns(self):
        first = dict(type="function_call", call_id="a", arguments="PRIVATE")
        second = dict(type="custom_tool_call", call_id="b", input="PRIVATE")
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "events"
            rows = [START, first, count(1), END, START, second, second, first,
                    dict(type="function_call_output", call_id="extra"), count(2), END, second]
            file.write_text("\n".join(json.dumps(dict(timestamp=str(i), payload=row,
                            type="response_item" if "call_id" in row else "event_msg"))
                            for i, row in enumerate(rows)))
            events = list(usage.events(file))
            self.assertNotIn("PRIVATE", str(events))
            self.assertEqual(usage.summarize(events, "0")["tool_calls"], 1)
            self.assertEqual(usage.summarize(events)["tool_calls"], 2)
            self.assertEqual(usage.summarize(events)["samples"], 1)
            self.assertIsNone(usage.summarize([("0", START), ("1", count(2)),
                              ("2", {"type": "custom_tool_call"})])["tool_calls"])

    def test_rounds_group_parallel_requests_and_require_matching_results(self):
        a = dict(type="function_call", call_id="a")
        b = dict(type="custom_tool_call", call_id="b")
        out_a = dict(type="function_call_output", call_id="a")
        out_b = dict(type="custom_tool_call_output", call_id="b")

        def measure(*items):
            rows = (START, *items, count(1), END)
            return usage.summarize(enumerate(rows))["tool_rounds"]

        self.assertEqual(measure(a, b, out_b, out_a), 1)
        self.assertEqual(measure(a, out_a, b, out_b), 2)
        self.assertEqual(measure(a, a, out_a, out_a), 1)
        self.assertEqual(measure(), 0)
        self.assertIsNone(measure(a, b, out_b))
        self.assertIsNone(measure(a, out_a, out_b))
        self.assertIsNone(measure({"type": "function_call"}))

    def test_estimated_repeats_stay_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample"
            p.write_text("same", encoding="utf-8")
            result = json.dumps({"tokens": [4, 4, 4], "digest": "vocab"}).encode()
            with patch.object(usage.subprocess, "check_output", return_value=result):
                d = usage.estimate([f"rules={p}", f"rules={p}", f"tool_output={p}"], p)
            self.assertEqual(d["tokens"], {"rules": 8, "tool_output": 4})
            self.assertEqual(d["repeated_text_tokens"], 8)
            with self.assertRaises(ValueError):
                usage.estimate([f"unknown={p}"], p)

    def test_no_baseline_inherited_from_invalid_previous_task(self):
        rows = [("a", START), ("b", count(2)), ("c", END), ("d", START),
                ("e", {"type": "token_count", "info": {}}), ("f", END),
                ("g", START), ("h", count(6, first=False))]
        with self.assertRaises(ValueError):
            usage.summarize(rows)

    def test_missing_cache_detail_is_unknown_even_when_final_snapshot_has_it(self):
        rows = [("a", START), ("b", count(2, details=False)), ("c", END),
                ("d", START), ("e", count(5)), ("f", END)]
        result = usage.summarize(rows)
        self.assertEqual(result["usage"]["total_tokens"], 36)
        self.assertIsNone(result["usage"]["cached_input_tokens"])
        self.assertIsNone(result["cache_fraction"])
