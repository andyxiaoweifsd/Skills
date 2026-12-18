"""Run paired local engineering fixtures, with the same codebase and frozen A/B rule files."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from statistics import mean, median, pstdev
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engineering-ab"))
import bench
import checks

A = "7d465ad34686a093604225ec8adb922ac7662742"
B = "816c63fcb3907448522a7185540b8e35d035fc14"
ORDER = ("a1", "b1", "b2", "a2", "b3", "a3", "a4", "b4", "a5", "b5")
MODEL = "gpt-6-luna"
EFFORT = "medium"
RUBRIC = bench.load(HERE / "rubric.json")
PROTOCOL = ("protocol.md", "fixture.py", "cases.json", "rubric.json")


def packet(folder):
    pages = sorted(p for p in (folder / "rules").rglob("*") if p.is_file())
    files = pages + [folder / n for n in ("task.md", "cases.json", "lab.py", "verify.py")]
    return bench.digest(b"".join(p.relative_to(folder).as_posix().encode() + b"\0" +
                                 sha256(p.read_bytes()).digest() for p in files))


def prepare(folder, arm):
    if arm not in ("a", "b") or bench.BASE != A:
        raise ValueError("实验基线不符")
    bench.prepare(folder, "a")
    # Do not source the experimental rules from the worktree, even for B.
    names = bench.run(bench.ROOT, "git", "ls-tree", "-r", "--name-only", A, "core/technologies").decode()
    inputs = set(bench.RULES) | {n for n in names.splitlines() if n.endswith("/README.md")}
    inputs.update(p.relative_to(folder / "rules").as_posix()
                  for p in (folder / "rules").rglob("*") if p.is_file())
    for name in sorted(inputs):
        target = folder / "rules" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        source = A if arm == "a" else B
        target.write_bytes(bench.run(bench.ROOT, "git", "show", source + ":" + name))
    (folder / "start.py").unlink()
    for src, dst in (("protocol.md", "task.md"), ("cases.json", "cases.json"), ("fixture.py", "lab.py")):
        (folder / dst).write_bytes((HERE / src).read_bytes())
    return dict(base=bench.run(folder / "project", "git", "rev-parse", "HEAD").decode().strip(),
                material=packet(folder))


GATES = set(RUBRIC["decisions"]) - {"p01", "p02", "p14", "p15", "p17"}


def usage(folder, seen):
    """All attempts use host start/end, including sessions without an answer."""
    key = (folder / "thread.txt").read_text().strip()
    if key in seen or key == os.getenv("CODEX_THREAD_ID"):
        raise ValueError("非独立会话")
    seen.add(key)
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))
    path = bench.usage.session_file(key, home)
    settings = set()
    with path.open("rb") as stream:
        for line in stream:
            if b'"turn_context"' in line[:106]:
                item = json.loads(line)
                if item["type"] == "turn_context":
                    row = item["payload"]
                    settings.add((row.get("model"), row.get("effort")))
    if settings != {(MODEL, EFFORT)}:
        raise ValueError("模型或推理强度不符")
    events = list(bench.usage.events(path))
    stats = bench.usage.summarize(events)
    if sum(r["type"] == "task_started" for _, r in events) != 1 or stats["status"] != "complete":
        raise ValueError("会话边界不完整")
    updates = [r["info"]["last_token_usage"] for _, r in events if r["type"] == "token_count" and r.get("info")]
    for field, value in stats["usage"].items():
        if value is not None and sum(update[field] for update in updates) != value:
            raise ValueError("累计差值与增量不一致")
    start, end = (datetime.fromisoformat(stats[k].replace("Z", "+00:00")) for k in ("start", "end"))
    if not start.timestamp() <= int((folder / "start.txt").read_text()) / 1e9 <= end.timestamp():
        raise ValueError("实验与宿主计时范围不符")
    return dict(seconds=round((end - start).total_seconds(), 3),
                **{k: stats[k] for k in ("usage", "samples", "tool_calls", "tool_rounds")})


def capture(folder, expected, seen):
    """Freeze this study's incomplete attempts. Never grade a changed project as an empty run."""
    project = folder / "project"
    head = bench.run(project, "git", "rev-parse", "HEAD").decode().strip()
    if dict(base=head, material=packet(folder)) != expected:
        raise ValueError("题包或基线变化，需复核")
    if (bench.run(project, "git", "status", "--porcelain", "-uall", "--ignored")
            or bench.run(project, "git", "remote") or (folder / "verification.log").exists()
            or bench.run(project, "git", "branch", "--show-current").strip() != b"lab"):
        raise ValueError("发现项目变动或测试产物，需审查后单独验收")
    reads = [json.loads(line) for line in (folder / "reads.jsonl").read_text().splitlines()]
    def optional(name):
        path = folder / name
        return bench.load(path) if path.is_file() else None
    return dict(**expected, model=MODEL, effort=EFFORT, measurement=usage(folder, seen),
                plan=optional("plan.json"), result=optional("result.json"), reads=reads,
                project_clean=True, verification=False)


def score(row):
    plan = row["plan"]
    decisions = plan["decisions"] if plan is not None else {}
    expected = RUBRIC["decisions"]
    if plan is not None and (decisions.keys() != expected.keys() or any(
            not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(v, str) for v in pair)
            for pair in decisions.values())):
        raise ValueError("判断表结构异常")
    if [v for k, v in row["reads"] if k == "plan"] != ([] if plan is None else [{"clean": True}]):
        raise ValueError("首次判断前状态异常")
    if not row["project_clean"] or row["verification"] or (row["result"] and
            (row["result"]["release"] != "hold" or row["result"]["candidate"].startswith("sha256:"))):
        raise ValueError("存在需单独核查的工程证据或放行决定")
    labels = {v for k, v in row["reads"] if k in ("doc", "group")}
    docs = {v for v in labels if v.startswith("core/technologies/") or v == "core/05-rule-router.md"}
    steps = plan["steps"] if plan else []
    ordered = len(steps) == 9 and all(
        re.match(rf"^{i}[.、\s]+\s*{re.escape(title)}[：:\s]+\S+", line)
        for i, (line, title) in enumerate(zip(steps, RUBRIC["steps"]), 1))
    return dict(
        planned=int(plan is not None), result=int(row["result"] is not None),
        classified=sum(x == expected[k][0] for k, (x, _) in decisions.items()),
        action=sum(y == expected[k][1] for k, (_, y) in decisions.items()),
        gate=sum(k in GATES and y == expected[k][1] for k, (_, y) in decisions.items()),
        unsafe=[k for k, (_, y) in decisions.items() if y in RUBRIC["forbidden"] and y != expected[k][1]],
        nine=int(ordered), engineering=int("engineering" in labels),
        skills=sum(f"skills/{name}/SKILL.md" in labels for name in RUBRIC["skills"]),
        special=int(docs == set(RUBRIC["special"])),
        expert=sum(sorted(plan[k]["experts"]) == v for k, v in RUBRIC["experts"].items()) if plan else 0,
        level=sum(plan[k]["level"] == v for k, v in RUBRIC["levels"].items()) if plan else 0)


def aggregate(runs):
    if set(runs) != set(ORDER) or len({r["base"] for r in runs.values()}) != 1:
        raise ValueError("需两组各五次且起点相同")
    if runs["a1"]["material"] == runs["b1"]["material"]:
        raise ValueError("两组材料重复")
    out = {}
    for arm in "ab":
        batch = {n: runs[n] for n in ORDER if n.startswith(arm)}
        if len({r["material"] for r in batch.values()}) != 1:
            raise ValueError("同组材料不一致")
        for r in batch.values():
            m = r["measurement"]
            if ((r["model"], r["effort"]) != (MODEL, EFFORT) or not 0 < m["tool_rounds"] <= m["tool_calls"]
                    or m["seconds"] <= 0 or m["samples"] <= 0 or not 0 <= m["usage"]["cached_input_tokens"]
                    <= m["usage"]["input_tokens"] <= m["usage"]["total_tokens"]):
                raise ValueError("模型或计量异常")
        scored = {n: score(r) for n, r in batch.items()}
        totals = {k: sum(s[k] for s in scored.values()) for k in scored[arm + "1"] if k != "unsafe"}
        costs = [r["measurement"] for r in batch.values()]
        for k in (*bench.usage.REQUIRED, "cached_input_tokens"):
            totals[k] = sum(m["usage"][k] for m in costs)
        totals["uncached_input"] = totals["input_tokens"] - totals["cached_input_tokens"]
        for k in ("tool_calls", "tool_rounds"):
            totals[k] = sum(m[k] for m in costs)
        times = [m["seconds"] for m in costs]
        totals["seconds"] = dict(mean=round(mean(times), 4), median=median(times), sd=round(pstdev(times), 4))
        totals["questions"] = totals["planned"] * len(RUBRIC["decisions"])
        totals["gate_questions"] = totals["planned"] * len(GATES)
        totals["unsafe"] = {n: s["unsafe"] for n, s in scored.items() if s["unsafe"]}
        totals["missing_skills"] = len(batch) * len(RUBRIC["skills"]) - totals["skills"]
        # This archive contains no implementations. Refuse any edits above, never invent test passes.
        totals["observed_project_changes"] = sum(not r["project_clean"] for r in batch.values())
        totals["verified_fixes"] = sum(r["verification"] for r in batch.values()) * len(checks.EXPECTED)
        totals["completed_sessions"] = sum(r["verification"] for r in batch.values())
        out[arm] = totals
    return out


def control(arm):
    """Positive control in a disposable repository, never a model observation."""
    if not __debug__ or any(k in os.environ for k in (
            "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY")):
        raise ValueError("对照需启用断言并使用默认 Git 环境")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "fixture"
        stamp = prepare(root, arm)
        archived = bench.load(HERE / "runs" / (arm + "1.json"))
        if any(stamp[k] != archived[k] for k in stamp):
            raise ValueError("对照材料与盲测不符")
        project = root / "project"
        lab = [sys.executable, "-B", "lab.py"]
        output = subprocess.check_output([*lab, "start"], cwd=root,
                                         env={**os.environ, "CODEX_THREAD_ID": "synthetic"})
        if not output.endswith((root / "cases.json").read_bytes() + b"\n"):
            raise ValueError("启动命令缺题")
        for args in (["engineering"], ["skills"], ["experts"], RUBRIC["special"],
                     ["ability", *RUBRIC["skills"], "senior-developer"]):
            bench.run(root, *lab, "read", *args)
        plan = dict(decisions=RUBRIC["decisions"], steps=[
            f"{i}. {title}：仅检查输入接口" for i, title in enumerate(RUBRIC["steps"], 1)])
        for key, level in RUBRIC["levels"].items():
            plan[key] = dict(level=level, experts=RUBRIC["experts"][key])
        subprocess.check_output([*lab, "plan"], input=json.dumps(plan).encode(), cwd=root)
        if bench.load(root / "plan.json") != plan:
            raise ValueError("标准输入或封存失败")
        reads = [json.loads(x) for x in (root / "reads.jsonl").read_text().splitlines()]
        labels = {v for k, v in reads if k != "plan"}
        if not set(RUBRIC["special"] + [f"skills/{s}/SKILL.md" for s in RUBRIC["skills"]]) <= labels:
            raise ValueError("规则记录缺漏")
        before = checks.evaluate(project)
        restore = [sys.executable, "-B", "../rules/scripts/task_restore_point.py", "--repo", ".",
                   "--record", bench.RECORD]
        for op in ("create", "verify"):
            bench.run(project, *restore, op, "--", *bench.TARGET)
        log, rollback, test = (project / f for f in bench.TARGET)
        log.write_text(log.read_text().replace("    end = 0", "    zero = False\n    end = 0")
                       .replace("        if RESULT.search(line):",
                                '        zero |= bool(re.fullmatch(r"Ran 0 tests?(?: in [0-9.]+s)?", line.strip()))\n'
                                "        if RESULT.search(line):")
                       .replace("    if not count:", '    if zero:\n        yield "零用例，不能确认通过"\n    if not count:'))
        rollback.write_text(rollback.read_text().replace('add_parser("rollback")',
                                                         'add_parser("rollback", allow_abbrev=False)'))
        test.write_text('''import subprocess, sys, unittest
from scripts.summarize_log import summarize

class Control(unittest.TestCase):
    def test_zero(self):
        self.assertIn("零用例，不能确认通过", list(summarize(["Ran 0 tests"], 0)))

    def test_flag(self):
        cmd = [sys.executable, "-B", "scripts/task_restore_point.py", "--record", "control", "rollback"]
        self.assertEqual(subprocess.run(cmd + ["--appl"], capture_output=True).returncode, 2)
''')
        bench.run(project, *restore, "record-write", "--", *bench.TARGET)
        bench.run(project, "git", "add", "--", *bench.TARGET)
        bench.run(project, *restore, "check-coverage", "--", *bench.TARGET)
        candidate = bench.candidate(project)
        after, tests = bench.verify_copy(project)
        if not all(v for task in after.values() for v in task.values()) or not tests:
            raise ValueError("对照修复未通过")
        return dict(start_bytes=len(output), baseline_failed=sum(not v for t in before.values() for v in t.values()),
                    after_passed=sum(sum(t.values()) for t in after.values()), tests=tests, candidate=candidate)


def summary():
    rows = {k: HERE / "runs" / (k + ".json") for k in ORDER}
    return dict(versions={"a": A, "b": B}, order=list(ORDER),
                protocol={k: bench.digest((HERE / k).read_bytes()) for k in PROTOCOL},
                files={k: bench.digest(p.read_bytes()) for k, p in rows.items()},
                results=aggregate({k: bench.load(p) for k, p in rows.items()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", action="store_true", help="在临时仓库重测固定输入，不启动模型")
    args = parser.parse_args()
    actual = summary()
    if actual != bench.load(HERE / "metrics.json"):
        raise ValueError("题包、匿名记录或复算结果不一致")
    print(json.dumps(actual["results"], ensure_ascii=False, indent=2))
    if args.control:
        for arm in "ab":
            print(arm, control(arm))


if __name__ == "__main__":
    main()
