"""Build the task time index overview from its monthly Markdown files."""

from __future__ import annotations

import argparse
import calendar
import os
import re
import stat
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

BEGIN = "<!-- BEGIN GENERATED TIME INDEX -->"
END = "<!-- END GENERATED TIME INDEX -->"
HEADINGS = ("## 快速链接", "## 年份索引", "## 最近更新内容")
INTRO = "# AI 任务时间索引\n\n按月份检索任务记录，月度明细链接指向对应索引。\n"
STALE = "总表与月度索引不同步，请运行 sync_time_index.py 更新。"


@dataclass(frozen=True)
class Item:
    title: str
    status: str
    start: date
    end: date
    completed: date | None
    source: str
    locator: str

    @property
    def latest(self):
        return max(self.end, self.completed or self.end)

    def row(self, record_id):
        span = str(self.start) if self.start == self.end else f"{self.start} - {self.end}"
        completion = f"，完成于 {self.completed}" if self.completed and self.completed != self.end else ""
        return f"- {span}{completion} `{record_id}` {self.title}（{self.status}）"


def read_item(section):
    where = f"{section.path}:{section.line}"
    title = section.value("标题", "成果名称")
    status = section.value("当前状态", "状态")
    if not re.fullmatch(r"[\w-]+", section.record_id) or not title or not status:
        raise ValueError(f"{where} 时间索引条目缺少有效 ID、标题或状态")
    try:
        start, end = section.work_dates()
        raw = section.value("完成日期")
        completed = date.fromisoformat(raw) if raw else None
        if completed and completed.isoformat() != raw:
            raise ValueError
    except ValueError as error:
        raise ValueError(f"{where} 工作日期或完成日期无效") from error
    return Item(" ".join(title.splitlines()), status, start, end, completed,
                section.value("来源载体").strip("`"), (section.value("来源定位") or section.record_id).strip("`#").casefold())


def render(month_files):
    months = {}
    recent = {}
    for path, sections in sorted(month_files.items()):
        month = path.stem
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or path.parent.name != month[:4]:
            raise ValueError(f"月份索引路径无效：{path}，应为 YYYY/YYYY-MM.md")
        first = date.fromisoformat(month + "-01")
        last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        ids = set()
        active_days = []
        for section in sections:
            key = section.record_id
            item = read_item(section)
            if key in ids:
                raise ValueError(f"{path}:{section.line} 同一月份内时间索引 ID 重复：{key}")
            if key in recent and recent[key][1] != item:
                raise ValueError(f"{path}:{section.line} 跨月同 ID 的条目信息不一致：{key}")
            days = []
            if item.start <= last and item.end >= first:
                days.append(min(item.end, last))
            if item.completed and first <= item.completed <= last:
                days.append(item.completed)
            if not days:
                raise ValueError(f"{path}:{section.line} {key} 的工作与完成日期均不在 {month}")
            active_days.append(max(days))
            ids.add(key)
            recent[key] = (month, item)
        months[month] = (len(ids), max(active_days, default=None))
    if not months:
        raise ValueError("未找到 YYYY/YYYY-MM.md 月份文件，无法生成总表")

    def link(month):
        return f"[{month}]({month[:4]}/{month}.md)"

    years = sorted({month[:4] for month in months})
    year_links = "、".join(f"[{year}]({year}/)" for year in years)
    lines = [BEGIN, "", HEADINGS[0], "", f"- 当前最新月份：{link(max(months))}",
             f"- 年份目录：{year_links}", f"- 任务总数：{len(recent)} 条（跨月去重）", "", HEADINGS[1]]
    for year in years:
        lines.extend(("", f"### {year}"))
        for month, (count, latest) in months.items():
            if month.startswith(year):
                day = f"，最近日期 {latest}" if latest else ""
                lines.append(f"- {link(month)}：{count} 条记录{day}")

    groups = defaultdict(list)
    for key, (month, item) in recent.items():
        groups[month].append((item.latest, key, item.row(key)))
    lines.extend(("", HEADINGS[2]))
    for month in sorted(groups, reverse=True):
        lines.extend(("", f"### {link(month)}"))
        lines.extend(row for _, _, row in sorted(groups[month], reverse=True))
    return "\n".join([*lines, "", END])


def read_existing(path):
    if path.is_symlink():
        raise ValueError(f"总表是符号链接，请先确认实际文件：{path}")
    try:
        return path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return None


def replace_overview(current, month_files, managed_only=False):
    lines = (current or "").splitlines(keepends=True)
    # Treat headings and HTML comments inside Markdown examples as ordinary prose.
    active = {}
    fence = ""
    for index, line in enumerate(lines):
        raw = line.rstrip("\r\n").removeprefix("\ufeff")
        if raw.startswith(("    ", "\t")):
            continue
        token = raw.strip()
        marker = re.match(r"^(`{3,}|~{3,})(.*)$", token)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif not fence:
            active[index] = token
    starts = [i for i, token in active.items() if token == BEGIN]
    ends = [i for i, token in active.items() if token == END]
    marked = bool(starts or ends)
    if marked:
        if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
            raise ValueError("总表自动生成标记不完整、重复或顺序错误")
        start, end = starts[0], ends[0] + 1
    elif managed_only:
        return current
    else:
        headings = [i for i, token in active.items() if re.match(r"^#{1,2}\s", token)]
        legacy = [i for i in headings if active[i] in HEADINGS]
        if legacy:
            if len({active[i] for i in legacy}) != len(legacy):
                raise ValueError("旧版总表含同名区段，无法确定自动生成范围")
            start = end = legacy[0]
            for index in legacy:
                boundary = next((i for i in headings if i > index), len(lines))
                # Keep intervening manual sections at their original relative positions.
                lines[index:boundary] = [""] * (boundary - index)
        else:
            start = end = len(lines)
    newline = "\r\n" if current and "\r\n" in current else "\n"
    prefix = "".join(lines[:start]) if current is not None else INTRO
    suffix = "".join(lines[end:])
    block = render(month_files).replace("\n", newline)
    if marked:
        end_line = lines[end - 1]
        return prefix + block + end_line[len(end_line.rstrip("\r\n")):] + suffix
    if prefix and not prefix.endswith(newline * 2):
        prefix += newline if prefix.endswith(newline) else newline * 2
    return prefix + block + newline + (newline if suffix and not suffix.startswith(newline) else "") + suffix


def check_managed_readme(path, month_files):
    current = read_existing(path)
    if replace_overview(current, month_files, managed_only=True) != current:
        raise ValueError(STALE)


def write_atomic(path, current, desired):
    mode = stat.S_IMODE(path.stat().st_mode) if current is not None else 0o644
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".time-index-", delete=False) as dest:
            temp = Path(dest.name)
            dest.write(desired.encode("utf-8"))
        os.chmod(temp, mode)
        if read_existing(path) != current:
            raise ValueError("总表在生成期间已变化，请重新执行")
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    if __package__:
        from . import check_task_flow as flow, task_gate
    else:
        import check_task_flow as flow
        import task_gate
    parser = argparse.ArgumentParser(description="根据月度索引生成 AI 任务时间总表。")
    flow.add_project_arguments(parser)
    task_gate.add_flow(parser)
    parser.add_argument("--check", action="store_true", help="只读检查总表是否与月度索引一致")
    options = parser.parse_args()
    try:
        root = flow.records_path(flow.project_path(options.repo), options.records_root)
        path = root / flow.TIME / "README.md"
        print(f"时间总表：{path}")
        if not options.check:
            task_gate.require(options.flow, "@overview", "record")
        current = read_existing(path)
        desired = replace_overview(current, flow.read_time_indexes(root))
        if current == desired:
            print("总表已同步。")
        elif options.check:
            raise ValueError(STALE)
        else:
            write_atomic(path, current, desired)
            print("已同步总表。")
        return 0
    except (ValueError, OSError) as error:
        print(f"时间总表检查失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
