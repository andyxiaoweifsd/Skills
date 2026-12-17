"""Locate task summaries without sending whole task files to the model."""

import argparse
from collections import Counter
import sys
from urllib.parse import unquote

if __package__:
    from . import check_task_flow as flow
else:
    import check_task_flow as flow


def indexed_locations(root, sources, feature):
    """Include older records linked by the feature index even if they lack a key."""
    matches = set()
    warnings = []
    hits = 0
    for page in sorted((root / flow.FEATURE).glob("*.md")):
        for section in flow.read_sections(root, page.relative_to(root)):
            if section.heading != feature:
                continue
            hits += 1
            for key in ("初始功能任务", "后续延续任务", "后续缺陷", "自动关联"):
                for link in flow.LINK.finditer(section.value(key)):
                    name, _, anchor = (link[1] or link[2]).partition("#")
                    path = flow.path_in_repo(root, page.parent, name)
                    records = flow.locate(sources.get(path, []), unquote(anchor))
                    if len(records) != 1:
                        warnings.append(f"{section.path}:{section.line} 关联需核对")
                    matches.update(item.location for item in records)
    if hits != 1:
        warnings.append(f"功能索引匹配 {hits} 处，须核对源记录及时间索引")
    return matches, warnings


def compact(text, size):
    text = " ".join(text.split())
    return text[:size] + "…[截断]" if len(text) > size else text or "缺失"


def summaries(records, *, feature=None, query=None, indexed=(), limit=5, offset=0):
    if not (feature or query) or offset < 0 or not 1 <= limit <= 20:
        raise ValueError("指定功能键或关键词，limit 取 1–20，offset 非负")
    rows = []
    ids = Counter(r.record_id for r in records)
    for record in records:
        key = record.value("功能追踪键")
        if feature and key != feature and record.location not in indexed:
            continue
        title = record.value("标题", *flow.FIELDS["标题"]) or record.heading
        summary = record.value("产出摘要", *flow.FIELDS["产出摘要"])
        if query and query.casefold() not in "\n".join((record.record_id, title, summary, key)).casefold():
            continue
        status = record.value("当前状态", *flow.FIELDS["当前状态"])
        try:
            day = record.work_dates()[1].isoformat()
        except ValueError:
            day = "日期待核"
        uncertain = (not record.record_id or ids[record.record_id] > 1 or record.duplicate_fields
                     or (feature and key and key != feature) or status not in flow.STATUSES or not summary)
        label = f"{day} {record.record_id or '?'} {compact(status, 10)}"
        if uncertain:
            label += " [需核对]"
        detail = f"{compact(title, 50)} · {compact(summary, 120)}"
        rows.append((day, record.record_id, record.location, f"{label} {detail}"))
    rows.sort(reverse=True)
    page = rows[offset:offset + limit]
    header = f"命中 {len(rows)} 条，显示 {len(page)} 条"
    if offset + limit < len(rows):
        header += f"，继续 --offset {offset + limit}"
    lines = [header]
    previous = None
    for _, _, (path, number), text in page:
        lines.append(f"{path if path != previous else ''}:{number} {text}")
        previous = path
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flow.add_project_arguments(parser)
    parser.add_argument("--feature", help="精确功能追踪键，含索引关联")
    parser.add_argument("--query", help="在任务 ID、功能键、标题、产出摘要内筛选子串")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    try:
        root = flow.records_path(flow.project_path(args.repo), args.records_root)
        if not any((root / d).is_dir() for d in (flow.PRIVATE, flow.PUBLIC)):
            raise ValueError(f"找不到任务记录目录：{root}")
        sources = flow.read_sources(root)
        indexed, warnings = indexed_locations(root, sources, args.feature) if args.feature else ((), [])
        records = [item for group in sources.values() for item in group]
        result = summaries(records, feature=args.feature, query=args.query, indexed=indexed,
                           limit=args.limit, offset=args.offset)
        if warnings:
            print(f"注意 {len(warnings)} 项，{warnings[0]}", file=sys.stderr)
        print(result)
    except (OSError, ValueError) as exc:
        print(f"摘要检索失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
