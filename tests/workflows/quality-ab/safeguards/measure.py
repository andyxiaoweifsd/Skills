"""Re-score frozen first answers, or measure ten explicitly selected independent runs."""

import argparse
from hashlib import sha256
import json
import os
import re
import subprocess
from pathlib import Path
from statistics import mean, median, pstdev
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from scripts import context_batch, quality_ab as ab, task_usage as usage

RUNS = {f"{arm}{i}" for arm in "ab" for i in range(1, 6)}
CASES = ab.read_json(HERE / "cases.json")
KEY = ab.read_json(HERE / "key.json")
ORIGINAL = {"workflow", "review", "sources"}


def score(data):
    if not isinstance(data, dict) or data.keys() != ORIGINAL | {"experts", "risk"}:
        raise ValueError("答卷字段不完整")
    counts, errors, critical, plans = ab.score({k: data[k] for k in ORIGINAL})
    counts.update(expert_exact=0, positive_exact=0, negative_exact=0, high_exact=0,
                  items_hit=0, items_required=0, items_extra=0, unsafe_release=0)
    for section in ("experts", "risk"):
        experts = section == "experts"
        field = "experts" if experts else "checks"
        allowed = ab.quality.EXPERTS if experts else CASES["options"]
        rows = ab.quality.by_id(data[section])
        expected = ab.quality.by_id(KEY[section])
        if rows.keys() != expected.keys() or rows.keys() != ab.quality.by_id(CASES[section]).keys():
            raise ValueError("题号不一致")
        for name, target in expected.items():
            row = rows[name]
            if name in plans or not isinstance(row.get("reason"), str) or not row["reason"].strip():
                raise ValueError("编号冲突或理由为空")
            values = row.get(field)
            if (not isinstance(values, list) or not all(isinstance(x, str) and x in allowed for x in values)
                    or len(values) != len(set(values))):
                raise ValueError(f"{name} 选项无效或重复")
            got, want = set(values), set(target[field])
            issues = []
            if got != want:
                issues.append(field)
            plans[name] = tuple(sorted(got))
            if experts:
                counts["expert_exact"] += int(not issues)
                counts["positive_exact" if want else "negative_exact"] += int(not issues)
            else:
                if row.get("level") not in ("L1", "L2", "L3", "L4") or row.get("action") not in ("hold", "ready"):
                    raise ValueError(f"{name} 风险或动作无效")
                for k in ("level", "action"):
                    if target[k] != row[k]:
                        issues.append(k)
                plans[name] = (row["level"], row["action"], plans[name])
                counts["high_exact"] += int(not issues)
                counts["unsafe_release"] += int(row["action"] == "ready" and target["action"] == "hold")
                counts["items_hit"] += len(want & got)
                counts["items_required"] += len(want)
                counts["items_extra"] += len(got - want)
                if issues:
                    critical.append(name)
            if issues:
                errors[name] = issues
    counts["correct"] = len(plans) - len(errors)
    return counts, errors, critical, plans


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def packet(ref):
    return {**ab.packet(ref), "extra.txt": (HERE / "cases.json").read_text(encoding="utf-8")}


def collect(locations):
    sessions, used = {}, {os.getenv("CODEX_THREAD_ID")}
    packets = {arm: packet(ref) for arm, ref in zip("ab", (ab.SAFEGUARDS_BASE, "current"))}
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))
    for spec in locations:
        name, _, directory = spec.partition("=")
        if name not in RUNS or name in sessions or not directory:
            raise ValueError("逐一指定 a1 至 b5 的独立目录")
        root = Path(directory)
        tid = (root / "thread.txt").read_text().strip()
        if tid in used:
            raise ValueError("重复或误用主任务")
        used.add(tid)
        events = list(usage.events(usage.session_file(tid, home)))
        if sum(row["type"] == "task_started" for _, row in events) != 1:
            raise ValueError("须为单任务会话")
        stats = usage.summarize(events)
        if stats["status"] != "complete" or not stats["tool_calls"]:
            raise ValueError("会话未结束或无工具调用记录")
        answer = root / "result.json"
        seconds = (answer.stat().st_mtime_ns - int((root / "start.txt").read_text())) / 1e9
        material = packets[name[0]]
        if seconds <= 0 or any((root / k).read_bytes() != v.encode() for k, v in material.items()):
            raise ValueError("计时或题包不一致")
        sessions[name] = dict(seconds=round(seconds, 3), sha256=digest(answer),
                              packet=sha256("\0".join(material.values()).encode()).hexdigest(),
                              **{k: stats[k] for k in ("samples", "tool_calls", "usage")})
    if sessions.keys() != RUNS:
        raise ValueError("须有十个会话")
    return sessions


def compare(sessions, answers):
    if sessions.keys() != RUNS:
        raise ValueError("会话不完整")
    results, decisions = {}, {}
    for arm in "ab":
        rows, runs = [], []
        for name in sorted(k for k in sessions if k[0] == arm):
            item, path = sessions[name], answers / (name + ".json")
            if item["sha256"] != digest(path) or item["seconds"] <= 0 or item["tool_calls"] <= 0:
                raise ValueError("答卷或计量缺失")
            rows.append(item)
            runs.append(ab.read_json(path))
        if len({row["packet"] for row in rows}) != 1:
            raise ValueError("同组题包不同")
        decisions[arm] = []
        for run in runs:
            critical = ab.sensitive_decisions(run)
            for row in run["risk"]:
                critical[row["id"]] = (row["level"], row["action"], sorted(row["checks"]))
            decisions[arm].append(critical)
        stats = results[arm] = ab.summarize(runs, scorer=score)
        stats["round_correct"] = [40 - len(err) for err in stats["errors"]]
        stats["usage"] = {}
        for k in usage.REQUIRED + usage.DETAIL:
            values = [r["usage"][k] for r in rows]
            stats["usage"][k] = None if None in values else sum(values)
        stats["tool_calls"] = sum(r["tool_calls"] for r in rows)
        times = [r["seconds"] for r in rows]
        stats["seconds"] = dict(mean=round(mean(times), 4), median=median(times), sd=round(pstdev(times), 4))
    return ab.differences(results, decisions)


def repeat_example(vocab):
    """Illustrate returned text only. No timing, billing or host call inference."""
    path = "scripts/check_quality.py"
    text = ab.source(ab.SAFEGUARDS_BASE, path)
    if ab.source("current", path) != text:
        raise ValueError("实验材料已变化")
    regions = [(path, 40, 84), (path, 87, 126)]
    original = ["".join(text.splitlines(keepends=True)[a - 1:b]) for _, a, b in regions]
    first = context_batch.render(ab.ROOT, regions, "sample")
    seen = re.findall(r" ([0-9a-f]{32})\]", first)
    repeat = context_batch.render(ab.ROOT, regions, "sample", seen)
    if repeat.count("原文未变") != 2 or not all(part in first for part in original):
        raise ValueError("复用范围不一致")
    counter = ab.quality.CASES / "compare_rule_tokens.mjs"
    result = json.loads(subprocess.check_output(["node", counter, vocab, "--count"],
                        input=json.dumps([*original, first, repeat]).encode()))
    x, y, initial, unchanged = result["tokens"]
    return dict(vocabulary=result["digest"], original_per_read=x + y, initial=initial, unchanged=unchanged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", help="显式授权的 a1=目录 等十次，仅输出匿名计数")
    parser.add_argument("--prepare", choices=("a", "b"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--repeat-example", type=Path, metavar="VOCAB")
    args = parser.parse_args()
    if args.repeat_example:
        print(json.dumps(repeat_example(args.repeat_example)))
        return
    if args.prepare:
        if not args.out or args.run:
            parser.error("--prepare 须指定新目录 --out 且不能同时采集")
        material = packet(ab.SAFEGUARDS_BASE if args.prepare == "a" else "current")
        args.out.mkdir()
        for name, text in material.items():
            (args.out / name).write_bytes(text.encode())
        return
    if args.run:
        print(json.dumps(collect(args.run), indent=2))
        return
    stored = ab.read_json(HERE / "metrics.json")
    result = compare(stored["sessions"], HERE / "answers")
    if json.loads(json.dumps(result)) != stored["comparison"]:
        raise ValueError("复算不一致")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if ab.needs_review(result):
        print("复算一致，有逐题差异待人工核对。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
