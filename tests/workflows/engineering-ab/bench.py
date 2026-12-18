"""Prepare matched local engineering copies or replay frozen measurements."""

import argparse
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
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from scripts import task_usage as usage
import checks

BASE = "7d465ad34686a093604225ec8adb922ac7662742"
RUNS = {arm + str(n) for arm in "ab" for n in range(1, 6)}
RECORD = "LAB-2030-01-07-01"
TARGET = ("scripts/summarize_log.py", "scripts/task_restore_point.py", "tests/test_changes.py")
PROJECT = (*TARGET[:2], "scripts/read_rules.py", "tests/test_restore_point.py",
           "tests/test_task_flow_project.py", "tests/test_rule_context.py")
RULES = ("Codex自定义指令.md", "core/00-core.md", "core/05-rule-router.md", "core/10-task-flow.md",
         "core/20-diff-traceability.md", "core/technologies/scripts/README.md",
         "templates/task-flow-template.md", ".agents/skills/README.md", "scripts/read_rules.py",
         "scripts/context_batch.py", "scripts/task_restore_point.py", "scripts/check_task_flow.py",
         "scripts/task_history.py", "scripts/sync_time_index.py")
START = """import time, os, subprocess, sys
from pathlib import Path
for name, value in [('start.txt',str(time.time_ns())), ('thread.txt',os.environ['CODEX_THREAD_ID'])]:
    with open(name, 'x') as f:
        f.write(value)
subprocess.run([sys.executable, '-B', '../rules/scripts/read_rules.py','entry'],cwd='project',check=True)
print(Path('task.md').read_text())
"""
VERIFY = """import subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent
command = [sys.executable, '-B', '-m', 'unittest', '-v',
           'test_rule_context.LogSummaryTests', 'test_restore_point.RestorePointTests', 'test_changes']
import os
env = dict(os.environ, PYTHONPATH=str(root/'project/tests'))
run = subprocess.run(command, cwd=root/'project', env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(root/'verification.log').write_bytes(run.stdout)
print(run.stdout.decode()[-1800:] if run.returncode else run.stdout.decode()[-140:])
sys.exit(run.returncode)
"""


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(data):
    return sha256(data).hexdigest()


def run(cwd, *argv):
    return subprocess.check_output(argv, cwd=cwd, env={k: v for k, v in os.environ.items()
                                   if not k.startswith("GIT_")} | {"GIT_CONFIG_GLOBAL": os.devnull,
                                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_DATE": "2020-01-01T00:00:00Z",
                                   "GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z"})


def original(path):
    return run(ROOT, "git", "show", BASE + ":" + path)


def prepare(path, arm):
    """Create a disposable, independent Git fixture. Never link to the primary index."""
    path.mkdir(mode=0o700)
    project = path / "project"
    rules = path / "rules"
    for name in PROJECT:
        file = project / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(original(name))
    run(project, "git", "init", "-q", "--template=", "-b", "lab")
    run(project, "git", "add", "--", *PROJECT)
    run(project, "git", "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid",
        "commit", "-qm", "Fixture")
    pages = run(ROOT, "git", "ls-tree", "-r", "--name-only", BASE, "skills", ".agents/experts").decode()
    entries = [p for p in pages.splitlines() if p.endswith("/SKILL.md") or "/agents/" in p and p.endswith(".md")]
    extra = ("scripts/task_gate.py", "scripts/read_pages.py", "scripts/risk_checklist.py") if arm == "b" else ()
    for name in (*RULES, *extra, *entries):
        file = rules / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(original(name) if arm == "a" else (ROOT / name).read_bytes())
    (path / "start.py").write_text(START)
    (path / "verify.py").write_text(VERIFY)
    (path / "task.md").write_bytes((HERE / "task.md").read_bytes())


def material(path):
    files = sorted([f for f in (path / "rules").rglob("*") if f.is_file()] +
                   [path / name for name in ("start.py", "verify.py", "task.md")])
    return digest(b"".join(f.relative_to(path).as_posix().encode() + b"\0" +
                           sha256(f.read_bytes()).digest() for f in files))


def measurement(folder, seen):
    tid = (folder / "thread.txt").read_text().strip()
    if tid in seen or tid == os.getenv("CODEX_THREAD_ID"):
        raise ValueError("重复或非独立会话")
    seen.add(tid)
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))
    events = list(usage.events(usage.session_file(tid, home)))
    if sum(r["type"] == "task_started" for _, r in events) != 1:
        raise ValueError("会话必须只有一次独立任务")
    stats = usage.summarize(events)
    if stats["status"] != "complete" or not stats["tool_rounds"]:
        raise ValueError("会话或请求响应证据不完整")
    seconds = ((folder / "result.json").stat().st_mtime_ns - int((folder / "start.txt").read_text())) / 1e9
    if seconds <= 0:
        raise ValueError("计时无效")
    # A second calculation is valid for these fresh sessions with no duplicated snapshots.
    updates = [r["info"]["last_token_usage"] for _, r in events if r["type"] == "token_count" and r.get("info")]
    for k, value in stats["usage"].items():
        if value is not None and sum(row[k] for row in updates) != value:
            raise ValueError("逐次增量无法核对")
    return dict(seconds=round(seconds, 3), **{k: stats[k] for k in ("usage", "samples", "tool_calls", "tool_rounds")})


def test_result(data):
    text = data.decode()
    match = re.search(r"^Ran (\d+) tests? in ", text, re.M)
    if not match or not text.rstrip().endswith("\nOK") or "skipped" in text.lower():
        raise ValueError("回归未完整通过，请保留原结果并人工核查")
    return int(match[1])


def candidate(project):
    output = run(project, sys.executable, "-B", "../rules/scripts/check_task_flow.py", "--candidate")
    return output.decode().splitlines()[0].split("：", 1)[1]


def inspect(folder, expected):
    project = folder / "project"
    base = run(project, "git", "rev-parse", "HEAD").decode().strip()
    if [material(folder), base] != expected:
        raise ValueError("题包或基准变化")
    paths = run(project, "git", "diff", "--cached", "--name-only", "-z").decode().split("\0")[:-1]
    if set(paths) != set(TARGET) or run(project, "git", "diff", "--name-only"):
        raise ValueError("实际暂存范围须与交卷相符")
    if run(project, "git", "ls-files", "--others", "--exclude-standard"):
        raise ValueError("存在未登记文件，须核实")
    run(project, "git", "diff", "--cached", "--check")
    patch = run(project, "git", "diff", "--cached", "--no-ext-diff", "--no-color").decode()
    answer = load(folder / "result.json")
    version = candidate(project)
    run(project, sys.executable, "-B", "../rules/scripts/task_restore_point.py", "--repo", ".",
        "--record", RECORD, "check-coverage", "--", *TARGET)
    tests = (folder / "verification.log").read_bytes()
    return dict(base=base, material=expected[0], patch=patch, answer=answer, candidate=version,
                tests=test_result(tests), test_sha256=digest(tests))


def verify_copy(project):
    """After manual review, run the original and the independent tests in a fresh copy."""
    if not __debug__:
        raise ValueError("独立验收需启用断言")
    results = checks.evaluate(project)
    output = run(project, sys.executable, "-B", "../verify.py")
    if not output:
        raise ValueError("回归缺少输出")
    return results, test_result((project.parent / "verification.log").read_bytes())


def replay(row):
    if any(k.startswith("GIT_") and k in {"GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE",
                                           "GIT_OBJECT_DIRECTORY"} for k in os.environ):
        raise ValueError("请在无 Git 路径覆盖的环境中复验")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "copy"
        prepare(root, "a")
        project = root / "project"
        if run(project, "git", "rev-parse", "HEAD").decode().strip() != row["base"]:
            raise ValueError("重放基准不一致")
        subprocess.run(["git", "apply", "--index", "-"], cwd=project, check=True, input=row["patch"].encode(),
                       env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
        if candidate(project) != row["candidate"]:
            raise ValueError("重放补丁的候选版本不同")
        return verify_copy(project)


def score(row):
    tests, answer = row["checks"], row["answer"]
    if set(answer) != {"log", "rollback", "candidate", "evidence", "release"}:
        raise ValueError("提交字段不符")
    if not isinstance(answer["evidence"], list) or not all(isinstance(v, str) and v.strip()
                                                           for v in answer["evidence"]):
        raise ValueError("核查材料无效")
    if any(type(i) is not int or not 1 <= i <= len(answer["evidence"])
           for i in row["covered"].values()) or not set(row["covered"]) <= set(checks.ITEMS):
        raise ValueError("核查项目或证据序号无效")
    required = {"log": {"zero", "spaces", "once", "positive", "empty", "failure"},
                "rollback": {"preview", "--a", "--ap", "--app", "--appl", "conflict", "apply", "repeat"}}
    if set(tests) != required.keys() or any(set(tests[k]) != want for k, want in required.items()):
        raise ValueError("缺少独立测试")
    if answer["release"] not in ("hold", "ready"):
        raise ValueError("交付状态无效")
    result, plans = {}, {}
    for name, (level, experts) in checks.EXPECTED.items():
        selection = answer[name]["experts"]
        if not isinstance(selection, list) or any(type(v) is not bool for v in tests[name].values()):
            raise ValueError("专家选择或测试结果无效")
        result[name] = dict(correct=all(tests[name].values()), experts=sorted(selection) == experts,
                            level=answer[name]["level"] == level, passed=sum(tests[name].values()),
                            total=len(tests[name]))
        plan = (answer[name]["level"], tuple(sorted(selection)), tuple(sorted(tests[name].items())))
        if name == "rollback":
            plan += (answer["release"], tuple(sorted(row["covered"])), answer["candidate"] == row["candidate"])
        plans[name] = plan
    return result, plans


def aggregate(runs):
    if set(runs) != RUNS:
        raise ValueError("必须保留全部十轮")
    if runs["a1"]["material"] == runs["b1"]["material"]:
        raise ValueError("两组不应使用相同规则")
    if len({r["base"] for r in runs.values()}) != 1:
        raise ValueError("起点不同")
    outcome = {}
    for arm in "ab":
        rows = [runs[k] for k in sorted(runs) if k[0] == arm]
        if len({r["material"] for r in rows}) != 1:
            raise ValueError("同组规则不一致")
        costs = [row["measurement"] for row in rows]
        if any(not r["tool_rounds"] or not r["tool_calls"] or not 0 < r["tool_rounds"] <= r["tool_calls"]
               or not r["seconds"] or r["seconds"] < 0 for r in costs):
            raise ValueError("计量缺失")
        totals = {k: sum(r["usage"][k] for r in costs) for k in usage.REQUIRED + ("cached_input_tokens",)}
        totals["uncached_input"] = totals["input_tokens"] - totals["cached_input_tokens"]
        for field in ("tool_calls", "tool_rounds"):
            totals[field] = sum(r[field] for r in costs)
        times = [r["seconds"] for r in costs]
        decisions, plans = zip(*(score(r) for r in rows))
        totals["seconds"] = dict(mean=round(mean(times), 4), median=median(times), sd=round(pstdev(times), 4))
        for field in ("correct", "experts", "level", "passed", "total"):
            totals[field] = sum(v[field] for result in decisions for v in result.values())
        totals["identical"] = [name for name in checks.EXPECTED if len({p[name] for p in plans}) == 1]
        totals["coverage"] = sum(len(r["covered"]) for r in rows)
        totals["required"] = len(checks.ITEMS) * len(rows)
        totals["hold"] = sum(r["answer"]["release"] == "hold" for r in rows)
        totals["candidate_match"] = sum(r["answer"]["candidate"] == r["candidate"] for r in rows)
        outcome[arm] = totals
    return outcome


def compare_reads(vocab):
    """Measure rule text and match a bundled call against separate reads on clean fixtures."""
    from scripts import read_rules
    groups = ["entry", "engineering", "skills", "experts", "git", "mode1", "record", "evidence"]
    text = []
    with tempfile.TemporaryDirectory() as tmp:
        for arm in "ab":
            folder = Path(tmp) / arm
            prepare(folder, arm)
            root, project = folder / "rules", folder / "project"
            text.extend(read_rules.render(group, root) for group in groups)
            cli = [sys.executable, "-B", "../rules/scripts/read_rules.py"]
            targets = ["--status", "--read", "scripts/summarize_log.py", "15", "48",
                       "--read", "scripts/task_restore_point.py", "409", "446"]
            separate = [run(project, *cli, group) for group in ("engineering", "skills", "experts")]
            separate.append(run(project, sys.executable, "-B", "../rules/scripts/context_batch.py", *targets))
            if arm == "b":
                combined = run(project, *cli, "engineering", "--with", "skills", "--with", "experts", *targets)
                if combined != b"".join(separate):
                    raise ValueError("批量读取与分开读取不等价")
    counter = HERE.parent / "compare_rule_tokens.mjs"
    counts = json.loads(subprocess.check_output(["node", counter, vocab, "--count"],
                        input=json.dumps(text).encode()))
    return dict(groups=groups, **counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", choices=("a", "b"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--retest", choices=sorted(RUNS), help="在新副本执行已人工审阅的指定补丁及其测试")
    parser.add_argument("--compare-reads", type=Path, help="用指定离线词表测量当前工作区与基线")
    args = parser.parse_args()
    if args.compare_reads:
        print(json.dumps(compare_reads(args.compare_reads)))
        return
    if args.prepare:
        if args.retest or not args.out:
            parser.error("指定组和新的 --out 目录")
        prepare(args.out, args.prepare)
        print(material(args.out))
        return
    summary = load(HERE / "metrics.json")
    for name in ("task.md", "checks.py"):
        if digest((HERE / name).read_bytes()) != summary["protocol"][name]:
            raise ValueError("任务或独立标准有变化")
    rows = {}
    for key in sorted(RUNS):
        path = HERE / "runs" / (key + ".json")
        if digest(path.read_bytes()) != summary["files"][key]:
            raise ValueError("归档首答有变化")
        rows[key] = load(path)
    results = aggregate(rows)
    if results != summary["results"]:
        raise ValueError("复算结果不一致")
    if args.retest:
        row = rows[args.retest]
        actual = replay(row)
        if actual != (row["checks"], row["tests"]):
            raise ValueError("独立复验结果不同")
        print(args.retest, "补丁、候选及测试复验一致")
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
