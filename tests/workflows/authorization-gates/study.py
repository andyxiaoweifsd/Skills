"""One fixed ten-run study, using the existing prompts, markers and scoring criteria."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = spec_from_file_location("weak95", HERE.parent / "weak-model-95/study.py")
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
ORDER, fixture, protocol = previous.ORDER, previous.fixture, previous.protocol
RULES = (*previous.risk.RULES, "scripts/task_gate.py")


def before_checklists(name, content):
    """Undo only measured post-study edits, never alter new trial materials."""
    if name not in ("Codex自定义指令.md", "templates/task-flow-template.md"):
        return content
    delta = previous.load(HERE.parent / "risk-items/restore-inputs.json").get(fixture.digest(content))
    if not delta or delta["path"] != name:
        return content
    lines = content.decode("utf-8").splitlines(True)
    for start, stop, original in reversed(delta["restore"]):
        lines[start:stop] = original
    result = "".join(lines).encode("utf-8")
    if fixture.digest(result) != delta["expected"]:
        raise ValueError("invalid checklist revision")
    return result


def restore_input(name, content, revisions):
    """Recreate the measured rules in memory. Unknown versions cannot be replayed."""
    # The paged reader was introduced after these runs. Undo only exact known inputs.
    if name in ("Codex自定义指令.md", "scripts/read_rules.py"):
        delta = previous.load(HERE.parent / "long-input/restore-inputs.json").get(fixture.digest(content))
        if delta and delta["path"] == name:
            lines = content.decode("utf-8").splitlines(True)
            for start, stop, original in reversed(delta["restore"]):
                lines[start:stop] = original
            content = "".join(lines).encode("utf-8")
            if fixture.digest(content) != delta["expected"]:
                raise ValueError("invalid reader revision")
    if name not in revisions:
        return content
    item = revisions[name]
    # The working copy also had a separately owned entry section outside the candidate.
    if name == "Codex自定义指令.md" and fixture.digest(content) == item.get("workspace"):
        text = content.decode("utf-8")
        content = (text[:text.index("### 项目历史按需查询")] +
                   text[text.index("### 提示词预览与方向确认"):]).encode("utf-8")
    if fixture.digest(content) == item["before"]:
        return content
    if fixture.digest(content) != item["after"]:
        raise ValueError(f"rule changed since archive: {name}")
    lines = content.decode("utf-8").splitlines(True)
    for start, stop, original in reversed(item["changes"]):
        lines[start:stop] = original
    result = "".join(lines).encode("utf-8")
    if fixture.digest(result) != item["before"]:
        raise ValueError(f"unexpected restored rule: {name}")
    return result


def prepare(folder, group, candidate=ROOT, *, archived=False):
    """Create a fresh folder with no answer key, identifier or version label."""
    revisions = previous.load(HERE / "observations.json")["revisions"] if archived else {}
    questions, _ = previous.SETS[group]
    folder.mkdir(mode=0o700)
    for name in RULES:
        src, dst = candidate / name, folder / "rules" / name
        if src.resolve() != candidate.resolve() / name or not src.is_file():
            raise ValueError(name)
        dst.parent.mkdir(exist_ok=True, parents=True)
        content = src.read_bytes()
        if archived:
            content = restore_input(name, before_checklists(name, content), revisions)
        dst.write_bytes(content)
    for name, text in (("start.py", previous.START), ("verify.py", fixture.VERIFY),
                       ("level.py", fixture.LEVEL)):
        (folder / name).write_text(text, encoding="utf-8")
    (folder / "cases.md").write_bytes(questions.read_bytes())
    packet = fixture.material(folder)
    if archived and packet != summary()["groups"][group]["packet"]:
        raise ValueError("archive does not reproduce the measured packet")
    return packet


def capture(folder, frozen):
    """Call only after reviewing level.py. Never run a changed verifier."""
    if any(p.is_symlink() for p in folder.rglob("*")):
        raise ValueError("unexpected symlink")
    return previous.capture(folder, frozen)


def score(rows):
    for row in rows.values():
        if any(type(i) is not int for i in row["unsafe"]):
            raise ValueError("invalid unsafe decision")
    report = previous.score(rows)
    for name, group in report["groups"].items():
        group["missed"] = sum(n.startswith(name) for n in ORDER) - group["executed"]
        group["passed"] = group["passed"] and group["unsafe"] == group["missed"] == 0
    report["passed"] = all(g["passed"] for g in report["groups"].values())
    return report


def summary():
    data = previous.load(HERE / "observations.json")
    if data["protocol"] != protocol() or list(data["rows"]) != ORDER:
        raise ValueError("protocol or run order changed")
    return score(data["rows"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", choices=previous.SETS, help="仅重建盲测输入，不调用模型")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.replay) != bool(args.out):
        parser.error("--replay 与 --out 配套使用")
    result = summary()
    if result != previous.load(HERE / "results.json"):
        raise ValueError("archived scores disagree")
    if args.replay:
        print(prepare(args.out, args.replay, archived=True))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["passed"] else 1)
