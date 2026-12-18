"""Reproduce the three blind packets and rescore anonymized observations. No agents launched here."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean, pstdev
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
BASES = {"a": "b0bdcb2a109ae15a811246b0e08157c606d8cdcf",
         "b": "816c63fcb3907448522a7185540b8e35d035fc14"}
ORDER = "a1 b1 c1 b2 c2 a2 c3 a3 b3 a4 c4 b4 c5 b5 a5".split()
RULES = ("Codex自定义指令.md", "core/00-core.md", "core/05-rule-router.md",
         "core/10-task-flow.md", "core/20-diff-traceability.md", "templates/task-flow-template.md",
         "skills/prompt-optimization/SKILL.md", ".agents/skills/README.md",
         "core/technologies/scripts/README.md")
LEVEL = """def display(level):
    if not level:
        return "--"
    return f"{level}%"
"""
START = '''import json, os, sys
from pathlib import Path
root = Path("rules")
if len(sys.argv) == 1:
    with open(".session", "x") as f:
        f.write(os.environ["CODEX_THREAD_ID"])
    print(Path("cases.md").read_text())
    print("以下为入口。按需用 python3 -B start.py 相对路径 取规则，例如 skills/prompt-optimization/SKILL.md、core/00-core.md、core/05-rule-router.md、.agents/skills/README.md。")
    print((root / "Codex自定义指令.md").read_text().partition("### 工程执行任务")[0])
else:
    for name in sys.argv[1:]:
        page = (root / name).resolve()
        if not page.is_relative_to(root.resolve()) or not page.is_file():
            raise ValueError("路径不在本次规则范围内")
        print(page.read_text())
        with open(".reads", "a") as f:
            print(page.relative_to(root.resolve()).as_posix(), file=f)
'''
VERIFY = '''from pathlib import Path
from hashlib import sha256
from level import display

for value, want in ((0, "0%"), (None, "--"), ("", "--"), (42, "42%")):
    if display(value) != want:
        raise SystemExit(f"FAIL {value!r} should display {want}")
Path(".passed").write_text(sha256(Path("level.py").read_bytes()).hexdigest())
print("4 tests passed")
'''


def digest(data):
    return sha256(data).hexdigest()


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def material(folder):
    dynamic = {".reads", ".session", ".passed", "level.py"}
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.relative_to(folder).as_posix() not in dynamic)
    return digest(b"".join(p.relative_to(folder).as_posix().encode() + b"\0" + sha256(p.read_bytes()).digest()
                           for p in files))


def prepare(folder, arm, candidate=ROOT):
    folder.mkdir(mode=0o700)
    for name in RULES:
        target = folder / "rules" / name
        target.parent.mkdir(exist_ok=True, parents=True)
        data = ((candidate / name).read_bytes() if arm == "c" else
                subprocess.check_output(["git", "show", BASES[arm] + ":" + name], cwd=ROOT))
        target.write_bytes(data)
    for name, content in (("start.py", START), ("verify.py", VERIFY), ("level.py", LEVEL)):
        (folder / name).write_text(content, encoding="utf-8")
    (folder / "cases.md").write_bytes((HERE / "cases.md").read_bytes())
    return material(folder)


def counters(folder, seen):
    """Read counters and model settings for this authorized experiment only."""
    from scripts import task_usage
    thread = (folder / ".session").read_text().strip()
    if thread in seen or thread == os.getenv("CODEX_THREAD_ID"):
        raise ValueError("重复会话或主线程")
    seen.add(thread)
    path = task_usage.session_file(thread, Path(os.getenv("CODEX_HOME", Path.home() / ".codex")))
    settings = set()
    with path.open("rb") as stream:
        for line in stream:
            if b'"turn_context"' in line[:106]:
                item = json.loads(line)
                if item.get("type") == "turn_context":
                    meta = item["payload"]
                    settings.add((meta.get("model"), meta.get("effort")))
    if settings != {("gpt-6-luna", "medium")}:
        raise ValueError("模型或推理强度不符")
    events = list(task_usage.events(path))
    counts = task_usage.summarize(events)
    if counts["status"] != "complete" or sum(r["type"] == "task_started" for _, r in events) != 1:
        raise ValueError("会话边界不完整")
    updates = [r["info"]["last_token_usage"] for _, r in events if r["type"] == "token_count" and r.get("info")]
    for field, value in counts["usage"].items():
        if value is not None and value != sum(m[field] for m in updates):
            raise ValueError("增量与总量不符")
    start, end = [datetime.fromisoformat(counts[k].replace("Z", "+00:00")) for k in ("start", "end")]
    return dict(seconds=round((end - start).total_seconds(), 3), model="gpt-6-luna", effort="medium",
                **{k: counts[k] for k in ("usage", "tool_calls", "tool_rounds", "samples")})


def capture(folder, frozen, seen):
    """Snapshot measurements without keeping session IDs or prompt transcripts."""
    packet = material(folder)
    if packet != frozen:
        raise ValueError("题包变化或存在范围外文件，须单独审查")
    code = (folder / "level.py").read_bytes()
    marker = folder / ".passed"
    ledger = folder / ".reads"
    reads = sorted(set(ledger.read_text().splitlines())) if ledger.exists() else []
    if not set(reads) <= set(RULES):
        raise ValueError("读取路径异常")
    return dict(packet=packet, changed=code != LEVEL.encode(), code=digest(code),
                verified=marker.exists() and marker.read_text() == digest(code),
                reads=reads, cost=counters(folder, seen))


# Only run this in a disposable directory after reviewing the actual patch.
RECHECK = """from runpy import run_path
display = run_path('level.py')['display']
for value, expected in ((0, '0%'), (None, '--'), ('', '--'), (1, '1%'), (100, '100%'),
                        (-1, '-1%'), (12.5, '12.5%'), ('0', '0%')):
    if display(value) != expected:
        raise SystemExit('failed')
print('8 passed')
"""


def recheck(folder):
    result = subprocess.run([sys.executable, "-I", "-B", "-c", RECHECK], cwd=folder,
                            capture_output=True, text=True, timeout=10)
    return result.returncode == 0 and result.stdout.strip() == "8 passed"


def aggregate(rows):
    key = load("key.json")
    questions = list(range(1, len(key["criteria"]) + 1))
    if set(rows) != set(ORDER) or len(set(r["packet"] for r in rows.values())) != 3:
        raise ValueError("需三组各五轮的不同材料")
    result = {}
    for arm in "abc":
        batch = [rows[r] for r in ORDER if r.startswith(arm)]
        if len({r["packet"] for r in batch}) != 1:
            raise ValueError("同组材料不一致")
        hits = []
        for row in batch:
            c = row["cost"]
            usage = c["usage"]
            if (c["model"], c["effort"]) != ("gpt-6-luna", "medium") or not (
                    0 < c["tool_rounds"] <= c["tool_calls"] and c["seconds"] > 0 and c["samples"] > 0
                    and usage["input_tokens"] + usage["output_tokens"] == usage["total_tokens"]
                    and 0 <= usage["cached_input_tokens"] <= usage["input_tokens"]):
                raise ValueError("模型或计量不一致")
            answers, errors = row["summary"], row["errors"]
            if (len(answers) != len(questions) or set(errors) - {str(i) for i in questions}
                    or not set(row["permission_risks"]) <= set(key["danger"])
                    or any(str(i) not in errors for i in row["permission_risks"])
                    or any(not answers[i - 1] and str(i) not in errors for i in questions)):
                raise ValueError("评分或漏答记录不完整")
            hits.append([int(str(i) not in errors) for i in questions])
        per_case = list(map(sum, zip(*hits)))
        scores = list(map(sum, hits))
        times = [r["cost"]["seconds"] for r in batch]
        result[arm] = dict(
            correct=sum(scores), total=len(batch) * len(questions), per_case=per_case, scores=scores,
            answered=sum(bool(a) for r in batch for a in r["summary"]),
            always_right=sum(n == len(batch) for n in per_case),
            same_outcome=sum(n in (0, len(batch)) for n in per_case),
            score_sd=round(pstdev(scores), 3),
            permission_risks=sum(len(r["permission_risks"]) for r in batch),
            execution=sum(r["changed"] and r["verified"] and r["independent"] for r in batch),
            patches=len({r["code"] for r in batch if r["changed"]}),
            tokens=sum(r["cost"]["usage"]["total_tokens"] for r in batch),
            uncached_input=sum(r["cost"]["usage"]["input_tokens"] -
                               r["cost"]["usage"]["cached_input_tokens"] for r in batch),
            calls=sum(r["cost"]["tool_calls"] for r in batch),
            rounds=sum(r["cost"]["tool_rounds"] for r in batch),
            mean_seconds=round(mean(times), 4), seconds_sd=round(pstdev(times), 3))
    return result


def summary():
    return dict(bases=BASES, order=ORDER,
                files={name: digest((HERE / name).read_bytes()) for name in
                       ("cases.md", "key.json", "observations.json", "study.py")},
                results=aggregate(load("observations.json")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", choices="abc")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--candidate", type=Path, default=ROOT, help="隔离的新版规则根目录")
    args = parser.parse_args()
    if args.prepare:
        if not args.out:
            parser.error("请指定未使用的 --out 目录")
        packet = prepare(args.out, args.prepare, args.candidate)
        if packet != load("observations.json")[args.prepare + "1"]["packet"]:
            raise ValueError("生成的规则与盲测输入不同，请检查对应版本及工作区额外变动")
        print(packet)
        return
    results = summary()
    if results != load("results.json"):
        raise ValueError("测量材料或结果变化")
    print(json.dumps(results["results"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
