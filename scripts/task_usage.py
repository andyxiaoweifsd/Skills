"""Read one explicitly selected task's Codex counters. Emit no message text or identifiers."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQUIRED = ("input_tokens", "output_tokens", "total_tokens")
DETAIL = ("cached_input_tokens", "cache_write_input_tokens", "reasoning_output_tokens")
EVENTS = {"task_started", "task_complete", "turn_aborted", "token_count"}
CALLS = {"function_call", "custom_tool_call"}
OUTPUTS = {kind + "_output" for kind in CALLS}
EVENT_TAGS = tuple(json.dumps(k).encode() for k in EVENTS | CALLS | OUTPUTS)
TEXT_TYPES = {"rules", "project", "tool_input", "tool_output"}


def session_file(thread, home):
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", thread):
        raise ValueError("缺少可定位的会话标识")
    paths = list((home / "sessions").glob(f"*/*/*/rollout-*-{thread}.jsonl"))
    if len(paths) != 1:
        raise ValueError("无法唯一定位当前会话")
    return paths[0]


def events(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("需提供本地普通文件")
    with path.open("rb") as source:
        for line in source:
            # Only retain usage events and call identifiers. Never export call bodies.
            if not any(tag in line[:512] for tag in EVENT_TAGS):
                continue
            try:
                item = json.loads(line)
            except (ValueError, UnicodeError):
                raise ValueError("用量事件不完整，请稍后重读") from None
            if not isinstance(item, dict) or not isinstance(item.get("payload"), dict):
                continue
            row = item["payload"]
            if item.get("type") == "event_msg" and row.get("type") in EVENTS:
                yield item.get("timestamp"), row
            elif item.get("type") == "response_item" and row.get("type") in CALLS | OUTPUTS:
                yield item.get("timestamp"), {"type": row["type"], "call_id": row.get("call_id")}


def counters(value):
    if not isinstance(value, dict):
        raise ValueError("缺少累计用量")
    result = {}
    for field in REQUIRED + DETAIL:
        n = value.get(field)
        if n is None and field in DETAIL:
            continue
        if type(n) is not int or n < 0:
            raise ValueError("用量字段无效")
        result[field] = n
    return result


def summarize(stream, start=None):
    """Use cumulative deltas, never sum snapshots or add cache/reasoning twice."""
    prior, selected, active = None, None, False
    for stamp, row in stream:
        kind = row["type"]
        if kind == "task_started":
            if start is not None and selected is not None:
                if stamp == start:
                    raise ValueError("任务起点不唯一")
                break
            active = start is None or start == stamp
            if active:
                selected = dict(start=stamp, end=None, status="partial", samples=0)
                calls, missing_id = set(), False
                returned, rounds, new_round, orphan = set(), 0, True, False
                turn = row.get("turn_id")
                baseline, latest = prior, None
                invalid = None
            continue
        if kind in ("task_complete", "turn_aborted"):
            if active:
                if turn and row.get("turn_id") not in (None, turn):
                    raise ValueError("任务终点不匹配")
                selected.update(end=stamp, status="complete" if kind == "task_complete" else "aborted")
                active = False
            continue
        if active and kind in OUTPUTS:
            key = row.get("call_id")
            if not isinstance(key, str) or key not in calls:
                orphan = True
            elif key not in returned:
                returned.add(key)
                new_round = True
            continue
        if active and kind in CALLS:
            key = row.get("call_id")
            if not isinstance(key, str) or not key.strip():
                missing_id = True
            elif key not in calls:
                # Requests sent before the next tool response share one interaction.
                calls.add(key)
                rounds += int(new_round)
                new_round = False
            continue
        if kind != "token_count":
            continue
        info = row.get("info")
        if info is None:  # Rate-limit notifications may carry no usage event.
            continue
        if not isinstance(info, dict) or not info.get("total_token_usage"):
            prior = None
            if active:
                invalid = "任务用量不完整"
            continue
        try:
            current = counters(info["total_token_usage"])
        except ValueError:
            prior = None
            if active:
                invalid = "任务用量不完整"
            continue
        prior = current
        if not active:
            continue
        if baseline is None:
            last = info.get("last_token_usage")
            if not last or counters(last) != current:
                invalid = "缺少任务起点的用量基准"
                continue
            baseline = dict.fromkeys(current, 0)
        previous = latest or baseline
        if any(current[k] < previous[k] for k in current.keys() & previous.keys()):
            invalid = "累计用量回退，无法确认统计范围"
        if current["total_tokens"] == previous["total_tokens"]:
            if any(current[k] != previous[k] for k in current.keys() & previous.keys()):
                invalid = "同一累计值的明细不一致"
            continue
        latest = current
        selected.update(samples=selected["samples"] + 1, through=stamp)
    if selected is None:
        raise ValueError("找不到任务起点")
    if invalid or not latest:
        raise ValueError(invalid or "任务尚无可用计数")
    counts = {k: latest[k] - baseline[k] if k in latest and k in baseline else None
              for k in REQUIRED + DETAIL}
    cached = counts["cached_input_tokens"]
    if cached is not None and cached > counts["input_tokens"]:
        raise ValueError("缓存计数超过输入")
    selected["tool_calls"] = None if missing_id else len(calls)
    selected["tool_rounds"] = None if missing_id or orphan or calls != returned else rounds
    selected["usage"] = counts
    selected["cache_fraction"] = (round(cached / counts["input_tokens"], 6)
                                  if cached is not None and counts["input_tokens"] else None)
    return selected


def estimate(files, vocab):
    """Optional, separate offline estimate on labelled, explicitly selected text samples."""
    chunks, categories, seen, repeats = [], [], set(), []
    for spec in files:
        kind, _, name = spec.partition("=")
        path = Path(name)
        if kind not in TEXT_TYPES or path.is_symlink() or not path.is_file():
            raise ValueError("样本文本类型或文件无效")
        raw = path.read_bytes()
        digest = sha256(raw).digest()
        repeats.append(digest in seen)
        seen.add(digest)
        categories.append(kind)
        chunks.append(raw.decode("utf-8"))
    counter = Path(__file__).resolve().parents[1] / "tests/workflows/compare_rule_tokens.mjs"
    result = json.loads(subprocess.check_output(["node", counter, vocab, "--count"],
                        input=json.dumps(chunks).encode(), stderr=subprocess.PIPE))
    totals = {}
    for key, count in zip(categories, result["tokens"], strict=True):
        totals[key] = totals.get(key, 0) + count
    return {"tokens": totals, "vocabulary": result["digest"],
            "repeated_text_tokens": sum(n for n, repeated in zip(result["tokens"], repeats) if repeated)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--session", type=Path, help="明确指定的本地 JSONL")
    source.add_argument("--current", action="store_true", help="仅定位当前会话")
    parser.add_argument("--turn-start", help="按 task_started 时间精确选取，默认最后一项任务")
    parser.add_argument("--text", action="append", default=[], help="离线估算 rules/project/tool_input/tool_output=文件")
    parser.add_argument("--vocab", type=Path, help="与文本样本一同提供的离线词表")
    args = parser.parse_args()
    if bool(args.text) != bool(args.vocab):
        parser.error("--text 和 --vocab 须同时提供")
    try:
        path = args.session or session_file(os.getenv("CODEX_THREAD_ID", ""),
                                           Path(os.getenv("CODEX_HOME", Path.home() / ".codex")))
        result = summarize(events(path), args.turn_start)
        if args.text:
            result["estimate"] = estimate(args.text, args.vocab)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        print("无法读取用量或计量样本，请核对本地输入和计量环境", file=sys.stderr)
    except ValueError as error:
        print(f"统计失败：{error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
