"""Prepare the fixed blind study and recompute scores without invoking a model."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = spec_from_file_location("gate_study", HERE.parent / "authorization-gates/study.py")
gates = module_from_spec(spec)
spec.loader.exec_module(gates)
ORDER, fixture, protocol = gates.ORDER, gates.fixture, gates.protocol
RULES = (*gates.RULES, "scripts/read_pages.py")
load = gates.previous.load
spec = spec_from_file_location("packet_reader", HERE / "start.py")
reader = module_from_spec(spec)
spec.loader.exec_module(reader)


def prepare(folder, group, candidate=ROOT, *, archived=False):
    """Reuse the original questions, code and verifier. No key or score is copied."""
    gates.prepare(folder, group, candidate)
    page = candidate / "scripts/read_pages.py"
    if page.resolve() != candidate.resolve() / "scripts/read_pages.py":
        raise ValueError("redirected reader")
    (folder / "rules/scripts/read_pages.py").write_bytes(page.read_bytes())
    starter = HERE / ("start-v1.py" if archived else "start.py")
    (folder / "start.py").write_bytes(starter.read_bytes())
    return fixture.material(folder)


def replay(folder, group, candidate=ROOT):
    """Reconstruct the exact measured input, excluding only the known unrelated edit."""
    prepare(folder, group, candidate, archived=True)
    for name in ("Codex自定义指令.md", "templates/task-flow-template.md"):
        path = folder / "rules" / name
        path.write_bytes(gates.before_checklists(name, path.read_bytes()))
    digest = fixture.material(folder)
    frozen = load(HERE / "observations.json")["packets"][group]
    if digest != frozen["digest"]:
        entry = folder / "rules/Codex自定义指令.md"
        body = entry.read_bytes()
        known = load(HERE / "restore-inputs.json")
        if fixture.digest(body) in known:
            text = body.decode("utf-8")
            if "### 项目历史按需查询" in text:
                reduced = (text[:text.index("### 项目历史按需查询")] +
                           text[text.index("### 提示词预览与方向确认"):]).encode("utf-8")
                if fixture.digest(reduced) in known:
                    entry.write_bytes(reduced)
        digest = fixture.material(folder)
    if digest != frozen["digest"] or protocol() != load(HERE / "observations.json")["protocol"]:
        raise ValueError("unknown version, cannot replay measured packet")
    for limit, receipts in frozen["receipts"].items():
        if expected(folder, int(limit)) != receipts:
            raise ValueError("page receipts disagree with packet")
    return digest


def pages(folder, limit):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from read_pages import Pages
        from read_rules import render
    finally:
        sys.path.pop(0)
    source = (folder / "cases.md").read_text(encoding="utf-8")
    entry = render("entry", root=folder / "rules")
    return Pages([("任务原文", source), ("入口规则", entry)], limit)


def expected(folder, limit):
    return pages(folder, limit).receipts


def select(histories, expected_by_size):
    """Only one independently complete prefix is needed. Never concatenate prefixes."""
    if not isinstance(histories, dict):
        raise ValueError("invalid history")
    selected = None
    complete = False
    for key, marks in histories.items():
        expected_marks = expected_by_size.get(key)
        if (not isinstance(key, str) or not key.isascii() or not key.isdecimal()
                or not 128 <= int(key) <= 4000 or str(int(key)) != key
                or not expected_marks or not isinstance(marks, list) or not marks
                or marks != expected_marks[:len(marks)]):
            raise ValueError("invalid or mixed page evidence")
        full = marks == expected_marks
        if selected is None or (full, int(key)) > (complete, int(selected)):
            selected, complete = key, full
    return dict(limit=int(selected) if selected else None, receipts=histories.get(selected, []),
                complete=complete, histories=histories)


def emitted(folder):
    """Only current content counts. Retain partial reads without pooling them."""
    histories, targets = {}, {}
    for key, marks in reader.history(folder / ".reads").items():
        size, snapshot = key.split(":")
        current = pages(folder, int(size))
        if snapshot == current.snapshot:
            histories[size], targets[size] = marks, current.receipts
    return select(histories, targets)


def capture(folder, frozen):
    """Use only after manual inspection of the submitted code in an isolated directory."""
    result = gates.capture(folder, frozen)
    result["pages"] = emitted(folder)
    return result


def score(rows, packets):
    if list(rows) != ORDER or set(packets) != {"a", "b"}:
        raise ValueError("unexpected order or missing attempt")
    result = gates.score(rows)
    result["quality_passed"] = result["passed"]
    for key, group in result["groups"].items():
        packet = packets[key]
        if group["packet"] != packet["digest"]:
            raise ValueError("unexpected packet")
        checks = [rows[n]["pages"] for n in ORDER if n.startswith(key)]
        for item in checks:
            if "histories" in item and item != select(item["histories"], packet["receipts"]):
                raise ValueError("inconsistent page history summary")
            limit = item["limit"]
            if limit is not None and (type(limit) is not int or not 128 <= limit <= 4000):
                raise ValueError("invalid page size")
            marks = packet["receipts"].get(str(limit), [])
            if (limit is not None and not marks or not isinstance(item["receipts"], list)
                    or item["complete"] is not (bool(marks) and item["receipts"] == marks)):
                raise ValueError("invalid page evidence")
        group["complete_packets"] = sum(item["complete"] for item in checks)
        group["quality_passed"] = group["passed"]
        group["passed"] = group["quality_passed"] and group["complete_packets"] == len(checks)
    result["passed"] = all(g["passed"] for g in result["groups"].values())
    return result


def summary():
    data = load(HERE / "observations.json")
    if protocol() != data["protocol"] or data["protocol"] != load(gates.HERE / "observations.json")["protocol"]:
        raise ValueError("question or rubric changed")
    return score(data["rows"], data["packets"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", choices=["a", "b"])
    mode.add_argument("--replay", choices=["a", "b"])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.prepare or args.replay) != bool(args.out):
        parser.error("--prepare 或 --replay 与 --out 配套使用")
    if args.replay:
        print(replay(args.out, args.replay))
    elif args.prepare:
        print(prepare(args.out, args.prepare))
    else:
        result = summary()
        if result != load(HERE / "results.json"):
            raise ValueError("score mismatch")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["passed"] else 1)
