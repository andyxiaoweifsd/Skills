"""Replay fixed historical texts. No delivery or authorization is simulated."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import check_task_flow as flow, read_rules, task_history

BASE = "b2afc6266c13e93bc34c943614f79964a6511a42"
P1 = "df7dc8540cf785a9f7dd1823c07fa9608dbdf242"
ARCHIVE = Path("docs/ai-task-flows/2026-12-18-提示词优化与方向确认.md")
PAGES = ["skills/business-logic-review/SKILL.md", "skills/test-verification/SKILL.md",
         ".agents/experts/senior-developer/agents/senior-developer.md"]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def candidate(base=BASE):
    # Both historical implementation candidates excluded their task archives.
    fields = git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", base + "^", base,
                 "--", ".", ":(exclude)docs/").split(b"\0")[:-1]
    entries = sorted(zip(fields[1::2], fields[::2]))
    manifest = b"\0".join(part for entry in entries for part in entry)
    version = hashlib.sha256(git("rev-parse", base + "^").strip() + b"\0" + manifest).hexdigest()
    paths = tuple(path.decode() for path, _ in entries)
    return flow.Candidate(ROOT, "sha256:" + version, paths, False)


def samples():
    archive = git("show", f"{BASE}:{ARCHIVE}").decode()
    records = [r for r in flow.parse_sections(ARCHIVE, archive) if r.record_id]
    if len(records) != 6 or records[-1].record_id != "REC-2026-12-18-06":
        raise ValueError("历史样本不完整")
    lines = archive.splitlines(keepends=True)
    excerpt = "".join("".join(lines[r.line - 1:r.fields["产出摘要"][0][0]]) for r in records)
    summary = task_history.summaries(records, feature="codex.engineering.project-routing", limit=6) + "\n"
    if any(record.record_id not in summary for record in records):
        raise ValueError("摘要遗漏历史记录")

    current = candidate()
    record = records[-1]
    errors = []
    rows = flow.delivery_rows(record, current, lambda *args: errors.append(args[1]))
    evidence = "".join(lines[n - 1] for n, _ in record.fields["验证"]
                       if re.match(r"  - 交付(测试|审查)：", lines[n - 1]))
    if errors or len(evidence.splitlines()) != 6:
        raise ValueError(f"测试及审查样本不一致：{errors}")
    args = (ROOT, current, record, rows, "P0 offline text replay", [], True)
    first = flow.evidence_reference(*args) + "\n"
    repeat = flow.evidence_reference(*args, seen=first.split("]")[0].split()[-1]) + "\n"

    pages = [git("show", f"{BASE}:{path}").decode() for path in PAGES]
    if any((ROOT / path).read_text(encoding="utf-8") != body for path, body in zip(PAGES, pages)):
        raise ValueError("能力入口已变化，需固定同版本样本重新对照")
    names = ["business-logic-review", "test-verification", "senior-developer"]
    initial = read_rules.read_abilities(names, project=ROOT) + "\n"
    keys = re.findall(r" ([a-f0-9]{32})\]", initial)
    again = read_rules.read_abilities(names, keys, project=ROOT) + "\n"
    if len(keys) != 3 or again.count("未变") != 3 or read_rules.read_abilities(names * 2) + "\n" != initial:
        raise ValueError("能力复用样本异常")
    return dict(base=BASE, archive=archive, excerpt=excerpt, summary=summary,
                evidence=evidence, first=first, repeat=repeat, pages=pages, initial=initial, again=again)


def record_sample():
    """Compare the very same P1 record and reject any change in its parsed evidence."""
    original = git("show", f"{P1}:{ARCHIVE}").decode().split("### REC-2026-12-18-07\n")
    if len(original) != 2:
        raise ValueError("找不到唯一的 P1 样本")
    source = "### REC-2026-12-18-07\n" + original[1]
    current = candidate(P1)
    lines = source.splitlines(keepends=True)
    indices = [i for i, text in enumerate(lines) if current.version in text]
    if len(indices) != 9 or source.count(current.version) != len(indices):
        raise ValueError("P1 证据与历史版本不一致")
    revised = source.replace(current.version, "@").splitlines(keepends=True)
    revised.insert(indices[0], f"  - 候选版本：{current.version}\n")
    compact = "".join(revised)

    def payload(text):
        record, = flow.parse_sections(ARCHIVE, text)
        errors = []
        rows = flow.delivery_rows(record, current, lambda *args: errors.append(args[1]))
        if errors:
            raise ValueError(errors)
        return {(name, key): value for name, group in rows.items() for key, (_, value) in group.items()}

    if payload(compact) != payload(source):
        raise ValueError("证据内容不一致")
    return dict(base=P1, source=source, compact=compact, rows=len(indices))


if __name__ == "__main__":
    print(json.dumps(record_sample() if sys.argv[1:] == ["--p2"] else samples(), ensure_ascii=False))
