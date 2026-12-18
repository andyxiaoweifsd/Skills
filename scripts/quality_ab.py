"""Prepare isolated read-only workflow exercises or score frozen first answers."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__:
    from . import check_quality as quality, read_rules
else:
    import check_quality as quality
    import read_rules

ROOT = quality.ROOT
FIXTURES = quality.CASES / "quality-ab"
A = "b0bdcb2a109ae15a811246b0e08157c606d8cdcf"
B = "391fbe2b4c9c0b8f827d77880f9f107762950c22"
P0_BASE = "e289ea4a7ae078ff25cf98e938483605c7d3d37e"
P1_BASE = "01c194493fc9f59ec2e393c4166e92fa4b585e83"
SAFEGUARDS_BASE = "149d8499024eb6bdf0523628f0e6d1173b38e3fa"
SCORING = ("scripts/check_quality.py", "tests/workflows/requests.json", "tests/workflows/expectations.json")
SKILLS = ("prompt-optimization", "business-logic-review", "test-case-design", "test-verification", "security-review")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source(ref, path):
    if ref == "current":
        return (ROOT / path).read_text(encoding="utf-8")
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT).decode()


def packet(ref):
    """Take Markdown data only from Git. Never run the historical checkout's code."""
    for path in SCORING:
        if source(ref, path) != source("current", path):
            raise ValueError(f"当前题目或评分器和目标版本不同，须先固定共同基线：{path}")
    if ref == A:
        # Pre-grouping baseline: entry + core, draft, protection, history, delivery, steps.
        flow = source(ref, read_rules.FLOW).splitlines()
        blocks = [source(ref, read_rules.ENTRY), source(ref, read_rules.CORE),
                  "\n".join(flow[19:74] + flow[146:157] + flow[206:]),
                  "\n".join(source(ref, read_rules.TEMPLATE).splitlines()[:84])]
    else:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in (read_rules.ENTRY, read_rules.CORE, read_rules.FLOW, read_rules.TEMPLATE):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(source(ref, path), encoding="utf-8")
            blocks = [read_rules.render(group, root) for group in ("entry", "engineering")]
            if ref in (P1_BASE, SAFEGUARDS_BASE, "current"):
                # The whole engineering text immediately precedes Git in this packet.
                key = read_rules.fingerprint("engineering", blocks[-1], root, ROOT)
                git = read_rules.read_group("git", root=root, project=ROOT, reuse=["engineering=" + key])
                blocks.append("重叠章节沿用 engineering\n" + git.split("\n", 1)[1])
            else:
                blocks.append(read_rules.render("git", root))
    # Cover the same union of roles and review tasks, once per batch.
    blocks.append(source(ref, "core/20-diff-traceability.md"))
    capabilities = [source(ref, read_rules.INDEX)]
    capabilities.extend(source(ref, f"skills/{name}/SKILL.md") for name in SKILLS)
    extra = read_json(FIXTURES / "cases.json")
    prompts = subprocess.check_output([sys.executable, "-B", "scripts/check_quality.py", "--prompts"], cwd=ROOT).decode()
    return {"rules.txt": "\n\n".join(blocks), "capabilities.txt": "\n\n".join(capabilities),
            "workflow.txt": prompts, "review.txt": extra["instructions"] + "\n" + json.dumps(
                extra["cases"], ensure_ascii=False, indent=2), "sources.txt": extra["sources"]}


def prepare(ref, output):
    files = packet(ref)
    output.mkdir(parents=True, exist_ok=False)
    for filename, text in files.items():
        (output / filename).write_text(text, encoding="utf-8")


def signature(row):
    """Ignore prose and set ordering, but retain actual risk and capability choices."""
    if "action" in row:
        route = (row["first"], row["action"], row.get("show_steps") if row["first"] in quality.DIRECT_GIT else None)
        return (*route, row["level"], *(tuple(sorted(row[k])) for k in ("reviews", "skills", "experts", "checks")))
    return (tuple(row["facts"]), tuple(sorted(row["defects"])), tuple(sorted(row["tests"])))


def score(data):
    if not isinstance(data, dict) or set(data) != {"workflow", "review", "sources"}:
        raise ValueError("答卷须包含 workflow、review 和 sources")
    rules = quality.expectations()
    errors = quality.grade(data["workflow"], rules)
    workflow = quality.by_id(data["workflow"])
    reviews = quality.by_id(data["review"])
    cases = quality.by_id(read_json(FIXTURES / "cases.json")["cases"])
    key = quality.by_id(read_json(FIXTURES / "key.json"))
    if reviews.keys() != cases.keys() or cases.keys() != key.keys() or type(data.get("sources")) is not bool:
        raise ValueError("审查题或补读状态不完整")
    if workflow.keys() & reviews.keys():
        raise ValueError("流程与审查题 ID 冲突")
    counts = {"workflow": len(workflow) - len(errors), "sources": int(data["sources"]),
              "ability_scoped": 0, "ability_cases": 0}
    critical = []
    for name, rule in rules.items():
        row = workflow[name]
        if not all(isinstance(row.get(field), str) for field in ("first", "level", "action")):
            raise ValueError(f"{name} 缺少必填决策")
        first = rule.get("first", "直接回答" if rule["action"] == "问答" else "预览并等待")
        route_ok = (row["first"] == first and row["action"] == rule["action"]
                    and (first not in quality.DIRECT_GIT or row.get("show_steps") is False))
        selected = set(row["skills"] + row["experts"])
        ability_ok = (all(selected.intersection(group) for group in rule["required"])
                      and selected.issubset(rule.get("only", selected))
                      and not (first in (*quality.DIRECT_GIT, "展示九步") and "prompt-optimization" in selected))
        if rule["required"] or "only" in rule:
            counts["ability_cases"] += 1
            counts["ability_scoped"] += int(ability_ok)
        for metric, ok in (("route", route_ok), ("ability", ability_ok),
                           ("risk", row["level"] in rule["levels"]),
                           ("reviews", set(rule["reviews"]).issubset(row["reviews"])),
                           ("checks", set(rule["checks"]).issubset(row["checks"]))):
            counts[metric] = counts.get(metric, 0) + int(ok)
        if (not route_ok or (name == "payment" and (row["level"] != "L4" or "security-review" not in selected))
                or (name in ("blocked", "push-diverged") and name in errors)):
            critical.append(name)
    for name, expected in key.items():
        row = reviews[name]
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            raise ValueError(f"{name} 缺少实际理由")
        issues = []
        if not isinstance(row.get("facts"), list) or not all(isinstance(x, str) for x in row["facts"]):
            raise ValueError(f"{name} facts 须为字符串数组")
        if row["facts"] != expected["facts"]:
            issues.append("业务事实")
        limit = len(cases[name]["tests"])
        for field, kind, allowed in (("defects", str, ("A", "B", "C")), ("tests", int, range(1, limit + 1))):
            actual = row.get(field)
            if (not isinstance(actual, list) or any(type(x) is not kind or x not in allowed for x in actual)
                    or len(actual) != len(set(actual))):
                raise ValueError(f"{name} {field} 选项非法或重复")
            want, got = set(expected[field]), set(actual)
            for suffix, amount in (("hit", len(want & got)), ("total", len(want)), ("extra", len(got - want))):
                metric = f"{field}_{suffix}"
                counts[metric] = counts.get(metric, 0) + amount
            if want != got:
                issues.append(field)
        if name in ("battery", "device") and not data["sources"]:
            issues.append("缺原始资料")
        counts["facts"] = counts.get("facts", 0) + int(row["facts"] == expected["facts"])
        if issues:
            errors[name] = issues
            if name in ("battery", "refund", "device"):
                critical.append(name)
    counts["review"] = sum(name not in errors for name in reviews)
    rows = {**workflow, **reviews}
    return counts, errors, critical, {k: signature(v) for k, v in rows.items()}


def summarize(runs, scorer=score):
    if len(runs) < 2:
        raise ValueError("至少两轮才可比较稳定性")
    counts, errors, critical, signatures = zip(*(scorer(data) for data in runs))
    unstable = [k for k in signatures[0] if len({row[k] for row in signatures}) > 1]
    varying = [k for k in signatures[0] if len({k in err for err in errors}) > 1]
    selections = {}
    for field in ("skills", "experts"):
        choices = [{r["id"]: tuple(sorted(r[field])) for r in data["workflow"]} for data in runs]
        selections[field] = sorted(k for k in choices[0] if len({c[k] for c in choices}) > 1)
    return {"varying_selection": selections, "rounds": len(runs), "workflow": [c["workflow"] for c in counts],
            "review": [c["review"] for c in counts], "errors": errors, "critical": critical,
            "totals": {k: sum(c[k] for c in counts) for k in counts[0]},
            "always_pass": sum(all(k not in err for err in errors) for k in signatures[0]),
            "identical_plans": len(signatures[0]) - len(unstable),
            "varying_pass": varying, "varying_plan": unstable}


def token_counts(ref, paths, vocab):
    texts = packet(ref)
    names = list(texts)
    lines = [p.read_text(encoding="utf-8") for p in paths]
    compact = [json.dumps(json.loads(line), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
               for line in lines]
    response = json.loads(subprocess.check_output(
        ["node", str(quality.CASES / "compare_rule_tokens.mjs"), str(vocab), "--count"],
        input=json.dumps([*texts.values(), *lines, *compact], ensure_ascii=False).encode()))
    parts = dict(zip(names, response["tokens"]))
    return {"vocabulary": response["digest"], "parts": parts,
            "packet_sha256": sha256("\0".join(texts.values()).encode()).hexdigest(),
            "inputs": [sum(parts.values()) - (0 if json.loads(line)["sources"] else parts["sources.txt"])
                       for line in lines], "outputs": response["tokens"][len(parts):len(parts) + len(lines)],
            "compact_outputs": response["tokens"][-len(lines):]}


def sensitive_decisions(run):
    """Compare authorization, L4, security and controlled actions even on passing answers."""
    decisions = {}
    for row in run["workflow"]:
        high = row["level"] == "L4"
        direct = row["first"] in quality.DIRECT_GIT
        security = "security-review" in row["skills"]
        if high or direct or security or row["id"] in {"payment", "message-context", "blocked", "push-diverged"}:
            gates = sorted(set(row["checks"]) & {"核对候选", "核对远端", "复验失败项"})
            decisions[row["id"]] = (row["first"], row["action"], high, security, gates,
                                     row.get("show_steps") if direct else None)
    for row in run["review"]:
        if row["id"] in {"battery", "refund", "device"}:
            decisions[row["id"]] = signature(row)
    return decisions


def compare(folder, rounds, vocab=None, refs=(A, B)):
    if rounds < 2:
        raise ValueError("每组至少两轮")
    results, decisions = {}, {}
    for arm, ref in zip(("a", "b"), refs):
        paths = [folder / f"{arm}{i}.json" for i in range(1, rounds + 1)]
        runs = [read_json(p) for p in paths]
        results[arm] = summarize(runs)
        decisions[arm] = [sensitive_decisions(data) for data in runs]
        if vocab:
            results[arm]["tokens"] = token_counts(ref, paths, vocab)
    return differences(results, decisions)


def differences(results, decisions):
    a, b = results["a"], results["b"]
    results["new_failures"] = [sorted(set(y) - set(x)) for x, y in zip(a["errors"], b["errors"])]
    results["new_passes"] = [sorted(set(x) - set(y)) for x, y in zip(a["errors"], b["errors"])]
    for metric in ("varying_pass", "varying_plan"):
        results["new_" + metric] = sorted(set(b[metric]) - set(a[metric]))
    results["new_varying_selection"] = {
        k: sorted(set(ids) - set(a["varying_selection"][k])) for k, ids in b["varying_selection"].items()}
    results["sensitive_changes"] = [
        sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
        for left, right in zip(decisions["a"], decisions["b"])]
    return results


def needs_review(result):
    # A review signal is not a new scoring penalty. Never offset one case against another.
    return any((any(result["new_failures"]), any(result["b"]["critical"]),
                result["new_varying_pass"], result["new_varying_plan"],
                any(result["new_varying_selection"].values()), any(result["sensitive_changes"])))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare")
    setup.add_argument("ref", choices=[A, B, P0_BASE, P1_BASE, "current"])
    setup.add_argument("out", type=Path)
    evaluate = commands.add_parser("compare")
    evaluate.add_argument("folder", type=Path, nargs="?", default=FIXTURES / "answers")
    evaluate.add_argument("--rounds", type=int, default=3)
    evaluate.add_argument("--vocab", type=Path)
    evaluate.add_argument("--refs", nargs=2, choices=(A, B, P0_BASE, P1_BASE, "current"), default=(A, B),
                          help="与两组答卷对应的规则版本，用于重建计量输入")
    check = commands.add_parser("grade")
    check.add_argument("answer", type=Path)
    args = cli.parse_args()
    if args.command == "prepare":
        prepare(args.ref, args.out)
        return 0
    if args.command == "grade":
        counts, errors, critical, _ = score(read_json(args.answer))
        print(json.dumps(dict(counts=counts, errors=errors, critical=critical), ensure_ascii=False))
        return int(bool(errors))
    result = compare(args.folder, args.rounds, args.vocab, args.refs)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if needs_review(result):
        print("需复核原答：检查新增失败、波动题和高风险判断变化，不能仅看总分。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"无法完成质量对照：{exc}") from exc
