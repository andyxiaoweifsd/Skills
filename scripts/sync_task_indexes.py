"""Synchronize selected source records, month pages, feature links and overview."""

import argparse
import os
import posixpath
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from . import check_task_flow as flow, sync_time_index as overview, task_gate
else:
    import check_task_flow as flow
    import sync_time_index as overview
    import task_gate


def select_records(root, requested):
    records = {}
    for group in flow.read_sources(root).values():
        for record in group:
            key = record.record_id
            if requested and key not in requested:
                continue
            if not requested and (not key or key.isdecimal() or
                                  not all(record.value(k) for k in ("标题", "工作日期", "当前状态", "产出摘要"))):
                print(f"跳过非现行格式：{record.path}:{record.line} {key}", file=sys.stderr)
                continue
            if not re.fullmatch(r"[\w-]+", key) or key in records:
                raise ValueError(f"{record.path}:{record.line} 记录 ID 无效或重复：{key}")
            if record.duplicate_fields or any(len(record.fields.get(k, [])) != 1
                                              for k in ("工作日期", "标题", "当前状态")):
                raise ValueError(f"{key} 检查重复字段、标题、工作日期与当前状态")
            if record.value("当前状态") not in flow.STATUSES or not record.value("产出摘要"):
                raise ValueError(f"{key} 当前状态或产出摘要无效")
            feature = record.value("功能追踪键")
            if feature and not flow.FEATURE_KEY.fullmatch(feature):
                raise ValueError(f"{key} 功能追踪键无效：{feature}")
            records[key] = record
    missing = set(requested) - records.keys()
    if missing or not records:
        raise ValueError("找不到可同步的源记录：" + ", ".join(sorted(missing)))
    return records


def markdown_path(target, directory):
    # Encode only filesystem names we introduce, never an existing URL or its escapes.
    relative = os.path.relpath(target, directory).replace(os.sep, "/")
    return "".join(c if c.isalnum() else quote(c, safe="/") for c in relative)


# Only the destination moves. Keep inline code, escapes, labels and titles intact.
SUMMARY_LINK = re.compile(
    r"\\.|(?<!`)(?P<ticks>`+)(?!`).*?(?<!`)(?P=ticks)(?!`)"
    r"|\[(?:\\.|[^\[\]\\])*\]\(\s*"
    r"(?:<(?P<angle>[^>\n]+)>|(?P<bare>(?:\\.|[^\\\s()<>]|\((?:\\.|[^\\()])*\))+))"
    r"""(?:\s+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\([^()]*\)))?\s*\)"""
)


def month_summary(record, month):
    """Rebase source-relative Markdown paths for this page, without opening the targets."""
    text = " ".join(record.value("产出摘要").splitlines())
    if "](" not in text:
        return text
    base = markdown_path(record.path.parent, month.parent)

    def rebase(match):
        target = match["angle"] or match["bare"]
        if not target or re.match(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*:|[/\\?#])", target):
            return match[0]
        path = re.split(r"[?#]", target, 1)[0]
        relative = posixpath.normpath(posixpath.join(base, path))
        if path.endswith("/"):
            relative += "/"
        start = match.start("angle" if match["angle"] else "bare") - match.start()
        return match[0][:start] + relative + match[0][start + len(path):]

    return SUMMARY_LINK.sub(rebase, text)


def month_fields(record, month):
    fields = {"工作日期": record.value("工作日期"), "完成日期": record.value("完成日期"),
              "来源载体": record.path.as_posix(), "标题": record.value("标题"),
              "当前状态": record.value("当前状态"), "功能追踪键": record.value("功能追踪键"),
              "产出摘要": month_summary(record, month)}
    if not all(fields[name] for name in ("工作日期", "标题", "当前状态")):
        raise ValueError(f"{record.record_id} 必填字段为空")
    return fields


def sections(path, lines):
    pages = flow.parse_sections(path, "\n".join(lines))
    for index, page in enumerate(pages):
        yield page, page.line - 1, pages[index + 1].line - 1 if index + 1 < len(pages) else len(lines)


def update_month(path, text, records, wanted):
    lines = text.splitlines()
    seen = set()
    moved = set()
    pending = dict(wanted)
    for entry, start, end in reversed(list(sections(path, lines))):
        key = entry.record_id
        if key not in records:
            continue
        if key in seen or entry.duplicate_fields:
            raise ValueError(f"{path} 重复的索引或字段：{key}")
        seen.add(key)
        fields = month_fields(records[key], path)
        keep = wanted.get(key) == entry.week
        # Only replace known fields. Never drop notes while relocating an entry.
        if not keep:
            if any(line.strip() and not ((item := flow.FIELD.match(line)) and item[1] in fields)
                   for line in lines[start + 1:end]):
                raise ValueError(f"{path} {key} 含人工内容，移动条目前请核对")
            del lines[start:end]
            moved.add(entry.week)
            continue
        pending.pop(key)
        addition = []
        for name, value in fields.items():
            if name in entry.fields:
                values = entry.fields[name]
                if len(values) != 1:
                    raise ValueError(f"{path} {key} 的{name}含多行内容，请核对")
                at = values[0][0] - 1
                lines[at] = f"- {name}：{value}" if value else ""
            elif value:
                addition.append(f"- {name}：{value}")
        if addition:
            last = max((n for name in fields for n, _ in entry.fields.get(name, [])), default=start + 1)
            lines[last:last] = addition

    for section, start, end in reversed(list(sections(path, lines))):
        if section.heading in moved and flow.WEEK.fullmatch(section.heading) and not any(
                line.strip() for line in lines[start + 1:end]):
            del lines[start:end]
    groups = defaultdict(list)
    for key, week in sorted(pending.items()):
        rows = [f"- {k}：{v}" for k, v in month_fields(records[key], path).items() if v]
        groups[week].extend([f"### {key}", "", *rows, ""])
    for week, rows in sorted(groups.items()):
        headings = [(s.heading, i) for s, i, _ in sections(path, lines) if lines[i].startswith("## ")]
        mark = next((i for title, i in headings if title == week), None)
        if mark is None:
            rows = [f"## {week}", "", *rows]
            at = next((i for title, i in headings if flow.WEEK.fullmatch(title) and title > week), len(lines))
        else:
            at = next((i for _, i in headings if i > mark), len(lines))
        lines[at:at] = ([""] if at and lines[at - 1] else []) + rows
    return join_lines(lines, text)


def join_lines(lines, original):
    if lines == original.splitlines():
        return original
    newline = "\r\n" if "\r\n" in original else "\n"
    return newline.join(lines) + (newline if lines and lines[-1] else "")


def feature_row(record, path):
    anchor = re.sub(r"[^\w -]", "", record.heading).replace(" ", "-").casefold()
    link = markdown_path(record.path, path.parent)
    return f"  - [{record.record_id}]({link}#{anchor}) {record.value('记录类型')} · {record.value('标题')}"


def update_features(files, records):
    owners = {}
    by_key = defaultdict(list)
    for record in records.values():
        key = record.value("功能追踪键")
        if key:
            by_key[key].append(record)
    for path, text in files.items():
        for section in flow.parse_sections(path, text):
            if flow.FEATURE_KEY.fullmatch(section.heading):
                if section.heading in owners:
                    raise ValueError(f"功能追踪键重复：{section.heading}")
                owners[section.heading] = path
    for key in sorted(by_key.keys() - owners.keys()):
        path = flow.FEATURE / "generated.md"
        text = files.get(path, "# 任务功能索引\n")
        files[path] = text.rstrip() + f"\n\n## {key}\n"
    for path, text in files.items():
        lines = text.splitlines()
        for section, start, end in reversed(list(sections(path, lines))):
            key = section.heading
            if not flow.FEATURE_KEY.fullmatch(key):
                continue
            managed = section.fields.get("自动关联", [])
            manual = "\n".join(t for field in ("初始功能任务", "后续延续任务", "后续缺陷")
                               for _, t in section.fields.get(field, []))
            rows = {}
            for _, line in managed[1:]:
                match = re.match(r"- \[([\w-]+)\]\(", line)
                if not match or match[1] in rows:
                    raise ValueError(f"{path} {key} 自动关联行无法识别或重复")
                if match[1] not in records:
                    rows[match[1]] = "  " + line
            for record in by_key[key]:
                if not re.search(rf"(?<![\w-]){re.escape(record.record_id)}(?![\w-])", manual, re.I):
                    rows[record.record_id] = feature_row(record, path)
            if by_key[key]:
                latest = max(overview.read_item(record).latest.isoformat() for record in by_key[key])
                previous = section.value("最近更新日期")
                if not previous:
                    while end > start and not lines[end - 1]:
                        end -= 1
                    lines.insert(end, f"- 最近更新日期：{latest}")
                elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", previous) and previous < latest:
                    at = section.fields["最近更新日期"][0][0] - 1
                    lines[at] = f"- 最近更新日期：{latest}"
            block = ["- 自动关联：", *(rows[k] for k in sorted(rows))] if rows else []
            if managed:
                if managed[0][1] or managed[-1][0] - managed[0][0] + 1 != len(managed):
                    raise ValueError(f"{path} {key} 自动关联区含额外内容")
                lines[managed[0][0] - 1:managed[-1][0]] = block
            elif block:
                while end > start and not lines[end - 1]:
                    end -= 1
                lines[end:end] = block
        files[path] = join_lines(lines, text)


def plan(root, requested):
    return plan_records(root, select_records(root, requested))


def plan_records(root, records):
    """Plan from parsed records, including proposed changes not yet on disk."""
    targets = defaultdict(dict)
    for key, record in records.items():
        try:
            start, end = record.work_dates()
            months = set(flow.expected_months(start, end))
            if record.value("完成日期"):
                months.add(flow.completion_month(record.value("完成日期")))
        except ValueError as error:
            raise ValueError(f"{key} 日期无效") from error
        year, week, _ = start.isocalendar()
        for month in months:
            targets[flow.TIME / month[:4] / f"{month}.md"][key] = f"{year:04}-W{week:02}"

    current = {}

    def load(path):
        file = root / path
        if file.resolve() != file:
            raise ValueError(f"索引路径包含符号链接：{path}")
        current[path] = overview.read_existing(file)
        return current[path]

    desired = {}
    pages = flow.read_time_indexes(root)
    for path in sorted(pages.keys() | targets.keys()):
        if path not in targets and not any(s.record_id in records for s in pages[path]):
            continue
        text = load(path)
        if text is None:
            text = f"# AI 任务时间索引 - {path.stem}\n\n[总入口](../README.md)\n"
        desired[path] = update_month(path, text, records, targets[path])
        pages[path] = flow.time_entries(path, desired[path])
    features = {p.relative_to(root): load(p.relative_to(root)) for p in sorted((root / flow.FEATURE).glob("*.md"))}
    update_features(features, records)
    for path, text in features.items():
        if path not in current:
            load(path)
        desired[path] = text
    table = flow.TIME / "README.md"
    desired[table] = overview.replace_overview(load(table), pages)
    return {path: (current[path], text) for path, text in desired.items() if text != current[path]}


def require_record(facts, scope, records):
    for record in records:
        if flow.PRIVATE in record.path.parents:
            mode = "1"
        elif flow.PUBLIC in record.path.parents:
            mode = "2"
        else:
            raise ValueError("无法核对记录载体")
        task_gate.require(facts, scope, "record", mode)


def observe(project, root, scope, facts, changes, record=None):
    """Best-effort after successful writes only. Never rescan source files."""
    try:
        if __package__:
            from . import task_metrics
        else:
            import task_metrics
        if not task_metrics.in_scope(flow.project_path(project), root, scope):
            return
        new = False
        for path, (before, after) in changes.items():
            if record is None and (flow.PRIVATE in path.parents or flow.PUBLIC in path.parents):
                record, = (s for s in flow.parse_sections(path, after) if s.record_id == scope)
            if flow.TIME in path.parents and path.name != "README.md":
                prior = {s.record_id for s in flow.time_entries(path, before or "")}
                new |= scope not in prior and any(s.record_id == scope for s in flow.time_entries(path, after))
        if record is not None:
            task_metrics.capture(flow.project_path(project), root, scope, facts, record, new=new)
    except Exception:
        print("已跳过本地统计，记录和索引结果不变。", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flow.add_project_arguments(parser)
    task_gate.add_flow(parser)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--record", action="append", default=[], help="同步指定记录，可重复")
    scope.add_argument("--all", action="store_true", help="同步使用当前字段的所有记录")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="只读，未同步时退出码为 1")
    mode.add_argument("--plan", action="store_true", help="仅列出将变更的相对路径")
    args = parser.parse_args()
    try:
        root = flow.records_path(flow.project_path(args.repo), args.records_root)
        records = select_records(root, args.record)
        if not (args.check or args.plan):
            if args.all:
                task_gate.require(args.flow, "@all", "record")
            else:
                require_record(args.flow, ",".join(args.record), records.values())
        changes = plan_records(root, records)
        for path in changes:
            print(path.as_posix())
        if args.check or args.plan:
            return int(args.check and bool(changes))
        for path, (current, desired) in changes.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            overview.write_atomic(root / path, current, desired)
        print(f"已同步 {len(changes)} 个索引文件。")
        if len(args.record) == 1:
            observe(args.repo, root, args.record[0], args.flow, changes, records[args.record[0]])
        return 0
    except (ValueError, OSError) as error:
        print(f"索引同步失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
