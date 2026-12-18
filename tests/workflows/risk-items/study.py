"""Per-operation checklist trial. Reuse the paged tasks, grader and isolated verifier."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = spec_from_file_location("paged_trial", HERE.parent / "long-input/study.py")
paged = module_from_spec(spec)
spec.loader.exec_module(paged)
ORDER, fixture, protocol, gates = paged.ORDER, paged.fixture, paged.protocol, paged.gates
RULES = (*paged.RULES, "scripts/risk_checklist.py")
expected, capture, score, load = paged.expected, paged.capture, paged.score, paged.load


def prepare(folder, group, candidate=ROOT, *, archived=False):
    paged.prepare(folder, group, candidate, archived=archived)
    for name in RULES:
        src, dst = candidate / name, folder / "rules" / name
        if src.resolve() != candidate.resolve() / name or not src.is_file():
            raise ValueError(f"unexpected source: {name}")
        if name == "scripts/risk_checklist.py":
            dst.write_bytes(src.read_bytes())
        if dst.read_bytes() != src.read_bytes():
            raise ValueError(f"packet does not match candidate: {name}")
    return fixture.material(folder)


def summary():
    data = load(HERE / "observations.json")
    if data["protocol"] != protocol() or data["protocol"] != load(paged.HERE / "observations.json")["protocol"]:
        raise ValueError("question or rubric changed")
    return score(data["rows"], data["packets"])


def replay(folder, group):
    digest = prepare(folder, group, archived=True)
    return verify_packet(folder, digest, load(HERE / "observations.json"), group)


def verify_packet(folder, digest, data, group):
    packet = data["packets"][group]
    if digest != packet["digest"]:
        # The working tree also contained an unrelated project-history section.
        entry = folder / "rules/Codex自定义指令.md"
        raw = entry.read_bytes()
        known = load(HERE / "restore-inputs.json")
        if fixture.digest(raw) in known:
            text = raw.decode("utf-8")
            if "### 项目历史按需查询" in text:
                reduced = (text[:text.index("### 项目历史按需查询")] +
                           text[text.index("### 提示词预览与方向确认"):]).encode("utf-8")
                if fixture.digest(reduced) in known:
                    entry.write_bytes(reduced)
        digest = fixture.material(folder)
    if digest != packet["digest"] or protocol() != data["protocol"]:
        raise ValueError("packet differs from measured input")
    for limit, marks in packet["receipts"].items():
        if expected(folder, int(limit)) != marks:
            raise ValueError("page receipts do not match")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--prepare", choices=["a", "b"])
    option.add_argument("--replay", choices=["a", "b"])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.prepare or args.replay) != bool(args.out):
        parser.error("准备或还原材料须指定 --out")
    if args.prepare:
        print(prepare(args.out, args.prepare))
    elif args.replay:
        print(replay(args.out, args.replay))
    else:
        result = summary()
        if result != load(HERE / "results.json"):
            raise ValueError("score mismatch")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["passed"] else 1)
