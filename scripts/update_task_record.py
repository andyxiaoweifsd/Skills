"""Preview a bounded update to one current-format record and its generated indexes."""

import argparse
from hashlib import sha256
import json
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from . import check_task_flow as flow, sync_task_indexes as indexes, sync_time_index as files
else:
    import check_task_flow as flow
    import sync_task_indexes as indexes
    import sync_time_index as files

FIELDS = ("当前状态", "产出摘要", "验证")


def edit(record, source, updates, decision=None):
    """Only the first line of 验证 is mutable. Nested evidence is never regenerated."""
    if set(updates) - set(FIELDS) or not (updates or decision is not None):
        raise ValueError("指定状态、摘要、验证或决策")
    if "验证" not in record.fields:
        raise ValueError("缺少现行验证字段")
    if "验证" in updates and any(flow.FIELD.fullmatch(s) for s in (updates["验证"], record.fields["验证"][0][1])):
        raise ValueError("不得用验证摘要改写结构化证据")
    lines = source.splitlines(keepends=True)
    sections = flow.parse_sections(record.path, source)
    matched = [item for item in sections if item.record_id == record.record_id]
    if matched != [record] or record.duplicate_fields:
        raise ValueError("源记录有变化或 ID、字段不唯一")
    stop = next((item.line - 1 for item in sections if item.line > record.line), len(lines))
    names = [m[1].strip() for line in lines[record.line:stop] if (m := flow.FIELD.match(line.rstrip("\r\n")))]
    history = []
    for key in (*FIELDS, "更新历史"):
        if names.count(key) > 1 or any(alias in names for alias in flow.FIELDS.get(key, ())):
            raise ValueError(f"{key} 字段重复或含旧格式")
    for key, new in updates.items():
        values = record.fields.get(key, [])
        if not values or (len(values) > 1 and key != "验证"):
            raise ValueError(f"{key} 缺失或存在多行正文")
        pos, old = values[0]
        if new != old:
            history.append(f"原{key}：{old}")
            line = lines[pos - 1]
            lines[pos - 1] = f"- {key}：{new}" + line[len(line.rstrip("\r\n")):]
    if decision is not None:
        value = "决策：" + decision
        previous = [v for _, v in record.fields.get("更新历史", []) if v.startswith("- 决策：")]
        if not previous or previous[-1] != "- " + value:
            history.append(value)
    for value in [*updates.values(), *([decision] if decision is not None else [])]:
        if not value.strip() or value.splitlines() != [value] or value != value.strip():
            raise ValueError("增量字段须为非空单行，首尾不留空白")
    if not history:
        return source
    newline = "\r\n" if "\r\n" in source else "\n"
    ledger = record.fields.get("更新历史")
    pos = ledger[-1][0] if ledger else record.fields["验证"][0][0] - 1
    rows = ([] if ledger else ["- 更新历史："]) + ["  - " + value for value in history]
    if pos and not lines[pos - 1].endswith(("\r", "\n")):
        lines[pos - 1] += newline
    lines.insert(pos, newline.join(rows) + newline)
    return "".join(lines)


def plan(root, key, changes, decision=None):
    record = indexes.select_records(root, [key])[key]
    path = root / record.path
    if path.resolve() != path:
        raise ValueError("拒绝符号链接")
    source = files.read_existing(path)
    desired = edit(record, source, changes, decision)
    if desired == source:
        return {}
    updated, = (s for s in flow.parse_sections(record.path, desired) if s.record_id == key)
    if not all(flow.record_values(updated).values()):
        raise ValueError("任务记录必填字段不完整")
    issues = []

    def report(section, message, line=None):
        issues.append(message)

    flow.check_plan(updated, updated.value("当前状态"), report)
    if issues or updated.value("当前状态") not in flow.STATUSES:
        raise ValueError("、".join(issues) or "无效状态")
    if [v for _, v in updated.fields["验证"][1:]] != [
            v for _, v in record.fields["验证"][1:]]:
        raise ValueError("不得更改嵌套证据")
    if record.value("当前状态") in {"已完成", "已闭环"} and updated.value("当前状态") not in {"已完成", "已闭环"}:
        raise ValueError("已完成事项重开须另建任务单元")
    return {record.path: (source, desired), **indexes.plan_records(root, {key: updated})}


def fingerprint(root, key, pending):
    items = [(p.as_posix(), before, after) for p, (before, after) in sorted(pending.items())]
    return sha256(json.dumps([str(root), key, items], ensure_ascii=False).encode()).hexdigest()


def apply(root, key, pending, expected, *, facts=None):
    indexes.require_record(facts, key, [indexes.select_records(root, [key])[key]])
    if not pending or fingerprint(root, key, pending) != expected:
        raise ValueError("增量计划已变化，请重新核对")
    written = []
    try:
        for name, (before, after) in pending.items():
            path = root / name
            if path.resolve() != path:
                raise ValueError("写入路径发生变化")
            path.parent.mkdir(parents=True, exist_ok=True)
            files.write_atomic(path, before, after)
            written.append(name)
        if any(files.read_existing(root / f) != after for f, (_, after) in pending.items()):
            raise ValueError("核对期间文件发生变化")
        if indexes.plan(root, [key]) or flow.inspect(root, key):
            raise ValueError("更新后源记录或索引校验失败")
    except (ValueError, OSError) as error:
        conflicts = []
        for name in reversed(written):
            path = root / name
            before, after = pending[name]
            try:
                if path.resolve() != path or files.read_existing(path) != after:
                    conflicts.append(name)
                elif before is None:
                    path.unlink()
                else:
                    files.write_atomic(path, after, before)
            except (OSError, ValueError):
                conflicts.append(name)
        if conflicts:
            raise ValueError(f"发现并发写入，保留冲突文件：{conflicts}") from error
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flow.add_project_arguments(parser)
    indexes.task_gate.add_flow(parser)
    parser.add_argument("--record", action=indexes.task_gate.UniqueValue, required=True)
    parser.add_argument("--status", choices=sorted(flow.STATUSES))
    parser.add_argument("--summary")
    parser.add_argument("--verification")
    parser.add_argument("--decision")
    parser.add_argument("--apply", action=indexes.task_gate.UniqueValue, metavar="指纹", help="缺省只预览，写入时重复相同参数并指定预览指纹")
    args = parser.parse_args()
    try:
        root = flow.records_path(flow.project_path(args.repo), args.records_root)
        fields = dict(zip(FIELDS, (args.status, args.summary, args.verification)))
        updates = {k: v for k, v in fields.items() if v is not None}
        pending = plan(root, args.record, updates, args.decision)
        if args.apply is not None:
            apply(root, args.record, pending, args.apply, facts=args.flow)
            print(f"已更新 {args.record}，共 {len(pending)} 个文件")
            indexes.observe(args.repo, root, args.record, args.flow, pending)
        elif pending:
            print(*pending, sep="\n")
            print(f"{args.record} {'、'.join([*updates, *(['决策'] if args.decision else [])])}")
            print(fingerprint(root, args.record, pending))
        else:
            print("记录未变")
        return 0
    except (ValueError, OSError) as error:
        print(f"增量更新失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
