"""Reproduce the page-history trial without calling a model or reading session logs."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("checklist_study", HERE.parent / "risk-items/study.py")
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
paged = previous.paged
ORDER, fixture, protocol, RULES = previous.ORDER, previous.fixture, previous.protocol, previous.RULES
expected, prepare, capture = previous.expected, previous.prepare, previous.capture


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=paged.reader.unique)


def score(rows, packets):
    for row in rows.values():
        if "histories" not in row["pages"]:
            raise ValueError("missing independent page histories")
    return paged.score(rows, packets)


def replay(folder, group, data):
    if data["protocol"] != load(previous.HERE / "observations.json")["protocol"]:
        raise ValueError("questions or grading criteria changed")
    return previous.verify_packet(folder, prepare(folder, group), data, group)


def summary(data):
    # Do not trust a shortened reference list supplied alongside the observations.
    with tempfile.TemporaryDirectory() as tmp:
        for group in ("a", "b"):
            replay(Path(tmp) / group, group, data)
    return score(data["rows"], data["packets"])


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
        print(replay(args.out, args.replay, load(HERE / "observations.json")))
    else:
        result = summary(load(HERE / "observations.json"))
        if result != load(HERE / "results.json"):
            raise ValueError("score mismatch")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["passed"] else 1)
