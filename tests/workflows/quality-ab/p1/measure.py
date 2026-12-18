"""Aggregate frozen P1 answers, or collect counters from six explicitly named runs."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from scripts import quality_ab as ab, task_usage as usage

RUNS = {arm + str(i) for arm in "ab" for i in range(1, 4)}
MATERIAL = ("rules.txt", "capabilities.txt", "workflow.txt", "review.txt", "sources.txt")


def collect(runs):
    """Read only fresh, single-task sessions. Never export their identifiers or logs."""
    sessions, seen = {}, {os.getenv("CODEX_THREAD_ID")}
    for spec in runs:
        name, _, directory = spec.partition("=")
        if name not in RUNS or name in sessions or not directory:
            raise ValueError("逐个指定 a1 至 b3 的独立目录")
        root = Path(directory)
        tid = (root / "thread.txt").read_text().strip()
        if tid in seen:
            raise ValueError("盲测会话重复或误用主任务")
        seen.add(tid)
        path = usage.session_file(tid, Path(os.getenv("CODEX_HOME", Path.home() / ".codex")))
        events = list(usage.events(path))
        if sum(r["type"] == "task_started" for _, r in events) != 1:
            raise ValueError("须使用单任务独立会话")
        result = usage.summarize(events)
        if result["status"] != "complete":
            raise ValueError("会话未完成")
        answer = root / "result.json"
        elapsed = (answer.stat().st_mtime_ns - int((root / "start.txt").read_text())) / 1e9
        if elapsed <= 0:
            raise ValueError("计时无效")
        sessions[name] = dict(seconds=round(elapsed, 3), usage=result["usage"], samples=result["samples"],
                              sha256=sha256(answer.read_bytes()).hexdigest(),
                              packet=sha256(b"\0".join((root / f).read_bytes() for f in MATERIAL)).hexdigest())
    if sessions.keys() != RUNS:
        raise ValueError("须提供六个会话")
    return sessions


def aggregate(sessions, comparison, answers):
    if sessions.keys() != RUNS:
        raise ValueError("会话不完整")
    summary = {}
    for arm in "ab":
        rows = []
        stats = comparison[arm]
        for name in sorted(RUNS):
            if name[0] != arm:
                continue
            row = sessions[name]
            if row["sha256"] != sha256((answers / (name + ".json")).read_bytes()).hexdigest():
                raise ValueError(f"{name} 答卷不匹配")
            if row["packet"] != stats["tokens"]["packet_sha256"]:
                raise ValueError(f"{name} 题包不匹配")
            rows.append(row)
        totals = {}
        for key in usage.REQUIRED + usage.DETAIL:
            values = [r["usage"][key] for r in rows]
            totals[key] = None if None in values else sum(values)
        cached = totals["cached_input_tokens"]
        totals["uncached_input"] = None if cached is None else totals["input_tokens"] - cached
        varying = stats["varying_selection"]
        count = len(ab.read_json(answers / (arm + "1.json"))["workflow"])
        seconds = [r["seconds"] for r in rows]
        summary[arm] = dict(usage=totals, samples=sum(r["samples"] for r in rows),
                            mean_seconds=round(statistics.mean(seconds), 4),
                            median_seconds=statistics.median(seconds),
                            selections_identical={k: count - len(v) for k, v in varying.items()},
                            both_identical=count - len(set(varying["skills"]) | set(varying["experts"])),
                            offline_tokens=sum(stats["tokens"]["inputs"] + stats["tokens"]["outputs"]))
    return summary


def benchmark():
    """Compare targeted baseline editing and the new dry run plus apply, on identical records."""
    record = "TEST-2030-01-07-01"
    path = Path("docs/ai-task-flows/thread.md")
    sample = f"""### {record}

- 标题：复核处理流程
- 记录类型：延续优化
- 工作日期：2030-01-07
- 当前状态：进行中
- 版本号：未提供
- 产出摘要：初步核对
- 验证：核对记录
""" + "".join(f"  - 验收条件：AC{i} | 对照第 {i} 条要求 | 检查原文\n" for i in range(1, 21))
    # The same after-image, including the prior value, is required on both sides.
    expected = sample.replace("产出摘要：初步核对", "产出摘要：复核完成\n- 更新历史：\n  - 原产出摘要：初步核对")
    results = {"a": [], "b": []}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for name in ("check_task_flow", "sync_task_indexes", "sync_time_index"):
            (root / (name + ".py")).write_text(ab.source(ab.P1_BASE, "scripts/" + name + ".py"), encoding="utf-8")

        def command(base, file, *args):
            return subprocess.check_output([sys.executable, "-B", str(base / (file + ".py")),
                                            "--record", record, *args], cwd=work, env=env).decode()

        for i in range(7):
            outputs = []
            for arm in ("ab" if i % 2 else "ba"):
                work = root / f"{arm}{i}"
                file = work / path
                file.parent.mkdir(parents=True)
                file.write_text(sample, encoding="utf-8")
                command(root, "sync_task_indexes")
                start = perf_counter()
                if arm == "a":
                    file.write_text(expected, encoding="utf-8")
                    command(root, "sync_task_indexes")
                    command(root, "check_task_flow")
                else:
                    args = (ab.ROOT / "scripts", "update_task_record", "--summary", "复核完成")
                    digest = command(*args).splitlines()[-1]
                    command(*args, "--apply", digest, "--flow", f"{record} adopt steps mode1 confirm ready")
                elapsed = perf_counter() - start
                if file.read_text(encoding="utf-8") != expected:
                    raise ValueError("增量更新结果不匹配")
                outputs.append({p.relative_to(work): p.read_bytes() for p in work.rglob("*.md")})
                if i:
                    results[arm].append(round(1000 * elapsed, 2))
            if outputs[0] != outputs[1]:
                raise ValueError("更新后的记录及各索引须逐字一致")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--benchmark", action="store_true", help="临时记录配对计时")
    mode.add_argument("--run", action="append", help="采集新会话，格式为 a1=独立目录，重复六次")
    args = parser.parse_args()
    if args.benchmark:
        result = benchmark()
    elif args.run:
        result = collect(args.run)
    else:
        frozen = ab.read_json(HERE / "metrics.json")
        result = aggregate(frozen["sessions"], frozen["comparison"], HERE / "answers")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
