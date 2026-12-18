"""Bounded, current-turn-only cost samples for the opted-in Skills checkout."""

import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path

if __package__:
    from . import task_usage as usage
else:
    import task_usage as usage


LIMIT = 16 * 1024 * 1024
MODELS = {"gpt-6-luna", "gpt-6", "gpt-6.3-astra", "gpt-5.5", "gpt-5.4", "gpt-5.4-mini"}
EFFORTS = {"minimal", "low", "medium", "high", "xhigh"}


def reverse_lines(source):
    """Stop on the newest start marker. Do not traverse older turns for a baseline."""
    end = source.seek(0, 2)
    floor = max(0, end - LIMIT)
    carry = []
    while end > floor:
        size = min(32768, end - floor)
        end -= size
        source.seek(end)
        data = source.read(size)
        if len(data) != size:
            raise ValueError
        parts = data.split(b"\n")
        if len(parts) > 1:
            yield parts.pop() + b"".join(reversed(carry))
            carry.clear()
            yield from reversed(parts[1:])
        carry.append(parts[0])
    if not floor:
        yield b"".join(reversed(carry))


def current_turn(source, root):
    context = None
    events = []
    for line in reverse_lines(source):
        prefix = line[:512]
        if b'"turn_context"' not in prefix and not any(t in prefix for t in usage.EVENT_TAGS):
            continue
        item = json.loads(line)
        row = item.get("payload", {})
        kind = row.get("type")
        stamp = item.get("timestamp")
        if item.get("type") == "turn_context":
            turn = row.get("turn_id")
            if (not turn or row.get("root_turn_id", turn) != turn or row.get("cwd") != str(root)
                    or context and context[0] != turn):
                raise ValueError
            if not context:
                model, effort = row.get("model"), row.get("effort")
                context = turn, model if model in MODELS else None, effort if effort in EFFORTS else None
        elif item.get("type") == "response_item" and kind in usage.CALLS | usage.OUTPUTS:
            events.append((stamp, {"type": kind, "call_id": row.get("call_id")}))
        elif item.get("type") == "event_msg":
            if kind in ("turn_aborted", "task_complete"):
                raise ValueError
            if kind == "task_started":
                if not context or row.get("turn_id") != context[0]:
                    raise ValueError
                return context, stamp, list(reversed(events))
            if kind == "token_count" and row.get("info") is not None:
                info = row["info"]
                events.append((stamp, {"type": kind, "info": {
                    "total_token_usage": info.get("total_token_usage")}}))
    raise ValueError


def measure(start, rows):
    """First snapshot may repeat a prior turn. Measure only subsequent deltas."""
    first = next(row["info"] for _, row in rows if row["type"] == "token_count")
    base = usage.counters(first["total_token_usage"])
    result = usage.summarize([(None, {"type": "token_count", "info": {"total_token_usage": base}}),
                              (start, {"type": "task_started"}), *rows])
    elapsed = datetime.fromisoformat(rows[-1][0].replace("Z", "+00:00")) - datetime.fromisoformat(
        start.replace("Z", "+00:00"))
    if elapsed.total_seconds() < 0:
        raise ValueError
    return {**result["usage"], "tool_calls": result["tool_calls"], "tool_rounds": result["tool_rounds"],
            "elapsed_ms": int(elapsed.total_seconds() * 1000)}


def snapshot(root, thread, home):
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", thread):
        raise ValueError
    path = usage.session_file(thread, home)
    if path.resolve() != path or not path.is_file():
        raise ValueError
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        meta = os.fstat(source.fileno())
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_nlink != 1:
            raise ValueError
        (turn, model, effort), start, rows = current_turn(source, root)
    try:
        costs = measure(start, rows)
    except (StopIteration, KeyError, TypeError, ValueError, OverflowError):
        costs = None
    return turn, model, effort, costs
