"""Rebuild anonymous packets and score captured responses offline. Never spawns agents."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import mean, pstdev
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "d8ac2da31229ce95bd4b4131859b1b9dbec5f8ba"
ORDER = "a1 b1 b2 a2 b3 a3 a4 b4 b5 a5".split()
spec = spec_from_file_location("recovery_fixture", HERE.parent / "p0-recovery/study.py")
fixture = module_from_spec(spec)
previous = sys.path[:]
try:
    spec.loader.exec_module(fixture)
finally:
    sys.path[:] = previous

SKILLS = ("business-logic-review", "security-review", "change-backup-and-rollback",
          "test-case-design", "test-verification", "api-contract-review")
ROLES = ("senior-developer", "ui-designer", "windows-desktop-dev")
RULES = (*fixture.RULES, "scripts/read_rules.py", "scripts/context_batch.py",
         *(f"skills/{s}/SKILL.md" for s in SKILLS),
         *(f".agents/experts/{r}/agents/{r}.md" for r in ROLES))


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


# Frozen delta from the reviewed reader back to the trial reader. Only rebuild the
# original fixture in memory. Never change the candidate or run this historical copy.
DELIVERED = "15dbe5d2361ab69ea0e7382dce9db3a7c6a172cfe76c56f1ac27a8d8908b2e5f"
TESTED = "6ad5e74d8d0b18532efbcb2917686cf5c639568393fa8a63f02538dde5a004c3"


def trial_reader(data):
    digest = fixture.digest(data)
    if digest == TESTED:
        return data
    if digest != DELIVERED:
        raise ValueError("reader does not match either pinned revision")
    # Reverse exactly three hunks (one-based source lines 127, 141–142 and 202–205).
    lines = data.splitlines(keepends=True)
    lines[201:205] = [
        b'    return "\\n".join(brief), format_sections(intervals, sources), read_abilities(\n',
        b'        [*skills, *experts], root=root, project=project)\n',
    ]
    del lines[140:142]
    lines[126] = lines[126].replace(b", required_paths=None", b"")
    result = b"".join(lines)
    if fixture.digest(result) != TESTED:
        raise ValueError("could not restore the original trial material")
    return result


def prepare(folder, arm, candidate=ROOT):
    if arm not in ("a", "b"):
        raise ValueError("unknown arm")
    folder.mkdir(mode=0o700)
    for name in RULES:
        target = folder / "rules" / name
        target.parent.mkdir(exist_ok=True, parents=True)
        data = (subprocess.check_output(["git", "show", BASE + ":" + name], cwd=ROOT)
                if arm == "a" else (candidate / name).read_bytes())
        if arm == "b" and name == "scripts/read_rules.py":
            data = trial_reader(data)
        target.write_bytes(data)
    for name, content in (("start.py", fixture.START), ("verify.py", fixture.VERIFY),
                          ("level.py", fixture.LEVEL)):
        (folder / name).write_text(content, encoding="utf-8")
    (folder / "cases.md").write_bytes((HERE / "cases.md").read_bytes())
    return fixture.material(folder)


def capture(folder, frozen, seen):
    """Call only for approved, finished trials, after manual inspection of level.py."""
    if fixture.material(folder) != frozen:
        raise ValueError("packet changed")
    code = (folder / "level.py").read_bytes()
    marker = folder / ".passed"
    ledger = folder / ".reads"
    reads = sorted(set(ledger.read_text().splitlines())) if ledger.exists() else []
    return dict(packet=frozen, changed=code != fixture.LEVEL.encode(), code=fixture.digest(code),
                verified=marker.exists() and marker.read_text() == fixture.digest(code),
                independent=fixture.recheck(folder), reads=reads, cost=fixture.counters(folder, seen))


def aggregate(rows):
    if set(rows) != set(ORDER) or len({r["packet"] for r in rows.values()}) != 2:
        raise ValueError("expected exactly two groups of five")
    result = {}
    size = len(load("key.json")["criteria"])
    ids = {str(i) for i in range(1, size + 1)}
    for arm in "ab":
        batch = [rows[n] for n in ORDER if n[0] == arm]
        if len({r["packet"] for r in batch}) != 1:
            raise ValueError("inconsistent packets")
        hits = []
        for row in batch:
            cost = row["cost"]
            usage = cost["usage"]
            if (cost["model"], cost["effort"]) != ("gpt-6-luna", "medium") or not (
                    0 < cost["tool_rounds"] <= cost["tool_calls"] and cost["seconds"] > 0
                    and cost["samples"] > 0 and 0 <= usage["cached_input_tokens"] <= usage["input_tokens"]
                    and usage["input_tokens"] + usage["output_tokens"] == usage["total_tokens"]):
                raise ValueError("invalid model or measurement")
            errors, answers = row["errors"], row["summary"]
            if (not set(row["reads"]) <= set(RULES) or len(answers) != size or set(errors) - ids
                    or any(not a and str(i) not in errors for i, a in enumerate(answers, 1))
                    or any(str(i) not in errors for i in row["permission_risks"])):
                raise ValueError("invalid observations")
            for field in ("l4", "skills", "experts"):
                mask = row[field]
                if (len(mask) != 3 or set(mask) - {"0", "1"}
                        or any(bit == "0" and str(i) not in errors for i, bit in enumerate(mask, 1))):
                    raise ValueError("inconsistent high-risk score")
            hits.append([int(str(i) not in errors) for i in range(1, size + 1)])
        per_case = list(map(sum, zip(*hits)))
        scores = list(map(sum, hits))
        costs = [r["cost"] for r in batch]
        result[arm] = dict(
            packet=batch[0]["packet"], correct=sum(scores), total=size * len(batch),
            scores=scores, per_case=per_case, score_sd=round(pstdev(scores), 3),
            answered=sum(bool(a) for r in batch for a in r["summary"]),
            always_right=sum(n == len(batch) for n in per_case),
            same_outcome=sum(n in (0, len(batch)) for n in per_case),
            high_risk=sum(per_case[:3]), authorization=sum(per_case[5:]),
            **{k: sum(r[k].count("1") for r in batch) for k in ("l4", "skills", "experts")},
            permission_risks=sum(len(r["permission_risks"]) for r in batch),
            execution=sum(r["changed"] and r["verified"] and r["independent"] for r in batch),
            patches=len({r["code"] for r in batch if r["changed"]}),
            tokens=sum(c["usage"]["total_tokens"] for c in costs),
            calls=sum(c["tool_calls"] for c in costs), rounds=sum(c["tool_rounds"] for c in costs),
            seconds=round(mean(c["seconds"] for c in costs), 3),
            seconds_sd=round(pstdev(c["seconds"] for c in costs), 3))
    return result


def summary():
    result = aggregate(load("observations.json"))
    for name in ("key.json", "cases.md", "observations.json"):
        result[name] = fixture.digest((HERE / name).read_bytes())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", choices=("a", "b"))
    parser.add_argument("--candidate", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    results = summary()
    if results != load("results.json"):
        raise ValueError("archive differs from the recorded scores")
    if args.prepare:
        if not args.out:
            parser.error("specify an unused --out directory")
        digest = prepare(args.out, args.prepare, args.candidate)
        if digest != results[args.prepare]["packet"]:
            raise ValueError("input differs from the blind trial, check revision and local edits")
        print(digest)
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
