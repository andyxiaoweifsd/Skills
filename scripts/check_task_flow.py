"""Inspect the task records and indexes used by this repository."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from graphlib import CycleError, TopologicalSorter
from pathlib import Path, PurePosixPath
from urllib.parse import unquote


PRIVATE = Path("docs/ai-task-flows")
PUBLIC = Path("docs/public-ai-task-flows")
TIME = Path("docs/ai-task-time-index")
FEATURE = Path("docs/ai-task-feature-index")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
FIELD = re.compile(r"^- ([^：:]+)[：:]\s*(.*)$")
FENCE = re.compile(r"^ {0,3}(?:\s*[-*+] )?(\x60{3,}|~{3,})(.*)$")
HEADING_ID = re.compile(r"^(?:[A-Za-z][\w-]*-)?\d{4}-\d{2}-\d{2}-\d+(?=$|[\s：:])")
DATE_RANGE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:\s+-\s+(\d{4}-\d{2}-\d{2}))?")
WEEK = re.compile(r"\d{4}-W\d{2}")
FEATURE_KEY = re.compile(r"[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"\[[^\]\n]+\]\(\s*(?:<([^>\n]+)>|([^)\n]+))\)")
STATUSES = {"未开始", "进行中", "已完成", "已阻塞", "已闭环"}
TYPES = {"新需求", "延续优化", "修复", "重开", "补录"}
FIELDS = {
    "标题": ("成果名称",),
    "记录类型": (),
    "工作日期": ("日期",),
    "当前状态": ("状态",),
    "版本号": ("项目当前版本号",),
    "产出摘要": ("当前结果", "内容"),
    "验证": ("验证方式", "验证范围"),
}
PLAN_WIDTHS = {"验收条件": 3, "子任务": 5, "阻塞问题": 3}
PROTECTION_WIDTHS = {"恢复点": 2, "安全审查": 4, "安全检查要求": 3, "安全检查": 5}
DELIVERY_WIDTHS = {
    "任务分级": 2, "评审要求": 2, "高风险核查": 4, "高风险范围": 3, "高风险明细": 4,
    "交付测试要求": 2, "交付审查": 4, "交付测试": 5, "交付缺陷": 3, "交付复验": 5, **PROTECTION_WIDTHS,
}
HIGH_RISK_ITEMS = {"授权", "覆盖", "并发", "实测", "恢复", "独立复核"}
VERSIONED_ROWS = {"高风险核查", "高风险范围", "高风险明细", "交付审查", "交付测试", "交付复验", "安全审查", "安全检查要求", "安全检查"}
CANDIDATE_FIELD = "候选版本"
SINGLE_ROWS = {"高风险范围", "任务分级", "评审要求", "交付测试要求", "恢复点", "安全审查", "安全检查要求"}
REVIEW_DIRECTIONS = ("设计", "业务逻辑", "接口契约", "数据一致性", "架构")
PLACEHOLDERS = {
    "", "-", "无", "暂无", "待补充", "待确认", "待验证", "尚未验证",
    "未验证", "未执行", "未通过", "失败", "不适用", "待测试", "未测试",
}
DEFECT_ORIGINS = {"审查", "测试", "安全审查"}
FRONTEND_SKILL = "frontend-code-review"
FRONTEND_DIRECTORIES = {"frontend", "web", "client"}
FRONTEND_SRC = {"components", "pages", "views", "screens", "routes", "hooks", "styles"}
NON_FRONTEND_DIRECTORIES = {"backend", "server", "api", "database", "scripts", "ci", ".github", "docs", "ios", "android"}
FRONTEND_EXTENSIONS = {".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".less", ".html"}
FRONTEND_CONFIG = re.compile(r"(?:vite|webpack|next|nuxt|angular|svelte|metro)\.config\.")


@dataclass(frozen=True)
class Candidate:
    repository: Path
    version: str
    paths: tuple[str, ...]
    requires_frontend: bool


@dataclass
class Section:
    path: Path
    line: int
    heading: str
    week: str
    fields: dict = field(default_factory=dict)
    duplicate_fields: list = field(default_factory=list)

    def value(self, *names):
        for name in names:
            value = "\n".join(text for _, text in self.fields.get(name, ())).strip()
            if value:
                return value
        return ""

    def work_dates(self):
        return dates(self.value("工作日期", *FIELDS["工作日期"]))

    @property
    def record_id(self):
        heading = self.heading.strip("\x60")
        match = HEADING_ID.match(heading)
        return self.value("记录 ID").strip("\x60") or (match[0] if match else heading if heading.isdecimal() else "")

    @property
    def location(self):
        return self.path, self.line


def read_sections(root, path):
    return parse_sections(path, (root / path).read_text(encoding="utf-8-sig"))


def parse_sections(path, content):
    sections = []
    current = None
    active_field = None
    fence = ""
    week = ""
    for line, text in enumerate(content.removeprefix("\ufeff").splitlines(), 1):
        marker = FENCE.match(text)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            continue
        if marker:
            fence = marker[1]
            continue

        heading = HEADING.match(text)
        if heading:
            level, title = heading.groups()
            if len(level) <= 2:
                week = title if WEEK.fullmatch(title) else ""
            current = Section(path, line, title, week)
            sections.append(current)
            active_field = None
            continue
        if current is None:
            continue
        item = FIELD.match(text)
        if item:
            name, value = item.groups()
            name = name.strip()
            if name in current.fields and name in {
                "记录 ID", "当前状态", "状态", "验证", "验证方式", "验证范围", "工作日期", "功能追踪键",
            }:
                current.duplicate_fields.append((line, name))
                active_field = None
                continue
            active_field = [(line, value.strip())]
            current.fields[name] = active_field
        elif active_field is not None and text.strip():
            if text[0].isspace():
                active_field.append((line, text.strip()))
            else:
                active_field = None
    return sections


def record_values(record):
    values = {name: record.value(name, *aliases) for name, aliases in FIELDS.items()}
    # A structured plan can sit under 验证, alongside the actual result or 待验证.
    verification = [
        text for _, text in record.fields.get("验证", ())
        if not ((marker := FIELD.fullmatch(text)) and
                (marker[1] in PLAN_WIDTHS or marker[1] in DELIVERY_WIDTHS or marker[1] == CANDIDATE_FIELD))
    ]
    values["验证"] = "\n".join(verification).strip() or record.value(*FIELDS["验证"])
    return values


def dates(value):
    match = DATE_RANGE.fullmatch(value)
    if not match:
        raise ValueError
    start = date.fromisoformat(match[1])
    end = date.fromisoformat(match[2]) if match[2] else start
    if end < start:
        raise ValueError
    return start, end


def expected_months(start, end):
    for offset in range(start.year * 12 + start.month - 1, end.year * 12 + end.month):
        year, month = divmod(offset, 12)
        yield f"{year:04d}-{month + 1:02d}"


def completion_month(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError
    return date.fromisoformat(value).isoformat()[:7]


def locate(records, label):
    label = label.strip("\x60").lstrip("#").casefold()
    if not label:
        return records
    return [
        record for record in records
        if label in (record.record_id.casefold(), re.sub(r"[^\w -]", "", record.heading).replace(" ", "-").casefold())
    ]


def check_plan(record, status, report):
    items = {kind: {} for kind in PLAN_WIDTHS}
    for line, text in record.fields.get("验证", ()):
        marker = FIELD.fullmatch(text)
        if not marker or marker[1] not in PLAN_WIDTHS:
            continue
        kind, value = marker.groups()
        parts = [part.strip() for part in value.split("|")]
        if len(parts) != PLAN_WIDTHS[kind] or not all(parts) or not re.fullmatch(r"[\w-]+", parts[0]):
            report(record, f"{kind}格式错误，应填写 {PLAN_WIDTHS[kind]} 个非空字段及有效编号", line)
            continue
        item_id, *details = parts
        if item_id in items[kind]:
            report(record, f"{kind}编号重复：{item_id}", line)
            continue
        items[kind][item_id] = (line, details)

    covered = set()
    dependencies = {}
    acceptance = items["验收条件"]
    tasks = items["子任务"]
    for task_id, (line, (_, _, checks, parents)) in tasks.items():
        check_ids = set(re.split(r"\s*[,，]\s*", checks))
        parent_ids = set() if parents == "无" else set(re.split(r"\s*[,，]\s*", parents))
        covered.update(check_ids)
        dependencies[task_id] = sorted(parent_ids & tasks.keys())
        for missing in sorted(check_ids - acceptance.keys()):
            report(record, f"子任务 {task_id} 引用了不存在的验收条件：{missing or '空引用'}", line)
        for missing in sorted(parent_ids - tasks.keys()):
            report(record, f"子任务 {task_id} 引用了不存在的前置任务：{missing or '空引用'}", line)

    if tasks:
        for missing in sorted(acceptance.keys() - covered):
            report(record, f"验收条件 {missing} 未关联子任务", acceptance[missing][0])
    try:
        TopologicalSorter(dependencies).prepare()
    except CycleError as error:
        cycle = error.args[1]
        report(record, f"子任务依赖成环：{' → '.join(cycle)}", tasks[cycle[0]][0])

    for blocker_id, (line, (state, note)) in items["阻塞问题"].items():
        if state not in {"未决", "已确认"}:
            report(record, f"阻塞问题 {blocker_id} 状态应为「未决」或「已确认」", line)
        elif state == "已确认" and note in {"无", "待确认", "待补充", "-"}:
            report(record, f"阻塞问题 {blocker_id} 缺少确认结论或引用", line)
        elif state == "未决" and status in {"已完成", "已闭环"}:
            report(record, f"阻塞问题 {blocker_id} 未决，当前状态为「{status}」", line)


def check_unique_fields(section, report):
    for line, name in section.duplicate_fields:
        report(section, f"关键字段重复：{name}，请合并到同一字段", line)
    status = section.value("当前状态")
    alias = section.value("状态")
    if status and alias and status != alias:
        report(section, "当前状态与状态字段冲突")


def check_record(record, values, indexed_months, feature_keys, report):
    check_unique_fields(record, report)
    if not re.fullmatch(r"[\w-]+", record.record_id):
        report(record, "缺少记录 ID 或格式无效")
    missing = [name for name, value in values.items() if not value]
    if missing:
        report(record, f"缺少记录字段：{'、'.join(missing)}")
    if values["记录类型"] and values["记录类型"] not in TYPES:
        report(record, f"记录类型无效：{values['记录类型']}")
    status = values["当前状态"]
    if status and status not in STATUSES:
        report(record, f"当前状态无效：{status}")
    check_plan(record, status, report)

    months = set()
    if values["工作日期"]:
        try:
            months.update(expected_months(*dates(values["工作日期"])))
        except ValueError:
            report(record, f"工作日期无效：{values['工作日期']}")
    completion = record.value("完成日期")
    if completion:
        try:
            months.add(completion_month(completion))
        except ValueError:
            report(record, f"完成日期无效：{completion}")
    for month in sorted(months - indexed_months):
        report(record, f"缺少 {month} 的时间索引")
    feature_key = record.value("功能追踪键")
    if feature_key and feature_key not in feature_keys:
        report(record, f"功能追踪键在功能索引中不存在：{feature_key}")


def check_time_entry(entry, record, month, report):
    check_unique_fields(entry, report)
    for name in ("工作日期", "标题", "当前状态"):
        aliases = FIELDS[name]
        actual = entry.value(name, *aliases)
        expected = record.value(name, *aliases)
        if not actual:
            report(entry, f"时间索引缺少字段：{name}")
        elif expected:
            try:
                differs = dates(actual) != dates(expected) if name == "工作日期" else actual != expected
            except ValueError:
                differs = True
            if differs:
                report(entry, f"时间索引的{name}与源记录不一致")
    if not entry.value("产出摘要"):
        report(entry, "时间索引缺少字段：产出摘要")

    months = set()
    try:
        start, end = record.work_dates()
        months.update(expected_months(start, end))
        year, week, _ = start.isocalendar()
        expected_week = f"{year:04d}-W{week:02d}"
        explicit_week = entry.value("周标签")
        if (entry.week or explicit_week) != expected_week or (explicit_week and explicit_week != expected_week):
            report(entry, f"时间索引的 ISO 周应为 {expected_week}")
    except ValueError:
        pass  # The invalid source date is reported on its own record.
    completion = record.value("完成日期")
    if completion:
        if entry.value("完成日期") != completion:
            report(entry, "时间索引的完成日期与源记录不一致")
        try:
            months.add(completion_month(completion))
        except ValueError:
            pass  # The invalid source date is reported on its own record.
    if months and month not in months:
        report(entry, f"时间索引的月份 {month} 不在源记录的工作日期或完成日期内")

    feature_key = record.value("功能追踪键")
    if feature_key and entry.value("功能追踪键") != feature_key:
        report(entry, "时间索引的功能追踪键与源记录不一致")


def path_in_repo(root, base, value):
    path = Path(unquote(value.strip().strip("\x60")))
    if path.is_absolute():
        return None
    if path.parts[:1] == ("docs",):
        base = root
    result = (base / path).resolve()
    return result.relative_to(root) if result.is_relative_to(root) else None


def check_links(root, sections, sources, report):
    for section, fields in sections:
        for name in fields:
            for line, text in section.fields.get(name, ()):
                for match in LINK.finditer(text):
                    target = (match[1] or match[2]).strip()
                    if re.match(r"^(?:[a-zA-Z][\w+.-]*:|//|#)", target):
                        continue
                    file_name, _, anchor = target.partition("#")
                    path = path_in_repo(root, root / section.path.parent, file_name)
                    if path is None:
                        report(section, f"本地记录链接不在仓库内：{target}", line)
                    elif path.is_relative_to(PRIVATE) or path.is_relative_to(PUBLIC):
                        if len(locate(sources.get(path, []), unquote(anchor))) != 1:
                            report(section, f"本地记录链接无法唯一定位：{target}", line)


def git(repository, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(repository), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        raise ValueError(os.fsdecode(result.stderr).strip() or f"Git 命令失败：{args[0]}")
    return result.stdout


def has_explicit_frontend_marker(path):
    directories = path.parts[:-1]
    return (
        not FRONTEND_DIRECTORIES.isdisjoint(directories)
        or path.suffix in FRONTEND_EXTENSIONS
        or any(parent == "src" and child in FRONTEND_SRC for parent, child in zip(directories, directories[1:]))
        or FRONTEND_CONFIG.match(path.name) is not None
    )


def is_frontend_path(name):
    path = PurePosixPath(name.lower())
    directories = path.parts[:-1]
    if has_explicit_frontend_marker(path):
        return True
    # Shared JS/TS is conservatively reviewed until the project gives it a clear scope.
    return path.suffix in {".js", ".ts", ".mjs", ".cjs", ".mts", ".cts"} and not (
        NON_FRONTEND_DIRECTORIES.intersection(directories)
    )


def read_candidate(repository, require_frontend, non_frontend_paths=()):
    repository = Path(os.fsdecode(git(repository, "rev-parse", "--show-toplevel")).rstrip("\n")).resolve()
    base = git(repository, "rev-parse", "--verify", "HEAD")
    if git(repository, "ls-files", "--unmerged", "-z"):
        raise ValueError("暂存区存在未合并文件")
    diff_args = ("diff", "--cached", "--ita-invisible-in-index", "--raw", "--no-abbrev",
                 "--no-renames", "--no-ext-diff", "--ignore-submodules=none", "-z", os.fsdecode(base).strip(), "--")
    staged = git(repository, *diff_args)
    if not staged:
        raise ValueError("暂存区没有待交付改动")
    # With rename detection disabled raw -z output alternates metadata and path.
    staged_fields = staged.split(b"\0")[:-1]
    entries = sorted(zip(staged_fields[1::2], staged_fields[::2]))
    paths = tuple(os.fsdecode(path) for path, _ in entries)
    excluded = set(non_frontend_paths)
    outside = sorted(excluded.difference(paths))
    if outside:
        raise ValueError(f"非前端声明必须匹配本候选中的仓库相对路径：{', '.join(outside)}")
    explicit = sorted(path for path in excluded if has_explicit_frontend_marker(PurePosixPath(path.lower())))
    if explicit:
        raise ValueError(f"明确的前端改动仍需审查：{', '.join(explicit)}")
    unstaged = {os.fsdecode(path) for path in git(
        repository, "diff", "--name-only", "--no-renames", "--no-ext-diff",
        "--ignore-submodules=none", "-z", "--",
    ).split(b"\0")}
    unstaged.update(os.fsdecode(path) for path in git(
        repository, "ls-files", "--others", "--exclude-standard", "-z",
    ).split(b"\0"))
    overlap = sorted(unstaged.intersection(paths))
    if overlap:
        raise ValueError(f"待交付路径还有未暂存改动：{', '.join(overlap)}")
    if base != git(repository, "rev-parse", "--verify", "HEAD") or staged != git(repository, *diff_args):
        raise ValueError("核对期间基准或暂存区已变化，请重新读取候选")
    manifest = b"\0".join(part for entry in entries for part in entry)
    fingerprint = hashlib.sha256(base.strip() + b"\0" + manifest).hexdigest()
    return Candidate(repository, f"sha256:{fingerprint}", paths,
                     require_frontend or any(is_frontend_path(path) for path in paths if path not in excluded))


def is_placeholder(text):
    return text.strip(" \t。.!！…`") in PLACEHOLDERS


def delivery_rows(record, candidate, report):
    rows = {name: {} for name in DELIVERY_WIDTHS}
    # Only a preceding declaration inside this record can bind an explicit @.
    declared = None
    for name in sorted(record.fields.keys() & (DELIVERY_WIDTHS.keys() | {"阻塞问题", CANDIDATE_FIELD})):
        report(record, f"{name}应缩进写在验证字段下", record.fields[name][0][0])
    for line, text in record.fields.get("验证", ()):
        marker = FIELD.fullmatch(text)
        if not marker:
            continue
        name, value = marker.groups()
        if name == CANDIDATE_FIELD:
            if declared is not None:
                report(record, "候选版本只能声明一次", line)
                continue
            if any(rows[field] for field in VERSIONED_ROWS):
                report(record, "候选版本须在全部版本证据前声明，不可混用两种格式", line)
            declared = value.strip()
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", declared):
                report(record, "候选版本须为完整的 sha256 标识", line)
            elif declared != candidate.version:
                report(record, "候选版本已过期，需针对当前候选重新验证", line)
            continue
        if name == "阻塞问题":
            parts = [part.strip() for part in value.split("|", 2)]
            if len(parts) == 3 and parts[1] == "未决":
                report(record, f"交付前仍有未决阻塞：{parts[0]}", line)
        if name not in DELIVERY_WIDTHS:
            continue
        parts = [part.strip() for part in value.split("|", DELIVERY_WIDTHS[name] - 1)]
        if len(parts) != DELIVERY_WIDTHS[name] or not all(parts):
            report(record, f"{name}格式错误，需 {DELIVERY_WIDTHS[name]} 个非空字段", line)
            continue
        if name in VERSIONED_ROWS:
            version, key, *evidence = parts
            if version == "@":
                if declared is None:
                    report(record, f"{name} {key} 引用前未在本记录声明候选版本", line)
                    continue
                version = declared
            elif declared is not None:
                report(record, f"{name} {key} 应使用 @ 引用候选版本，不可混用两种格式", line)
                continue
            if version != candidate.version:
                report(record, f"{name} {key} 证据版本已过期，需针对当前候选重新验证", line)
                continue
        else:
            key, *evidence = parts
        if name == "任务分级" and key not in {"L1", "L2", "L3", "L4"}:
            report(record, "工程交付的任务分级应为 L1 至 L4", line)
        if name in {"任务分级", "评审要求", "交付测试要求"} and is_placeholder(evidence[0]):
            report(record, f"{name}缺少具体依据", line)
        if name in {"交付审查", "交付测试", "交付复验"} and is_placeholder(evidence[-1]):
            report(record, f"{name} {key} 缺少实际验证证据", line)
        if name in SINGLE_ROWS and rows[name]:
            report(record, f"{name}只能声明一次", line)
            continue
        if key in rows[name]:
            report(record, f"{name}重复：{key}", line)
            continue
        rows[name][key] = (line, evidence)
    return rows


def check_protection(record, candidate, rows, report, required):
    high_risk = "L4" in rows["任务分级"]
    points = rows["恢复点"]
    if required or high_risk or points:
        if record.record_id not in points:
            report(record, "缺少与当前任务记录同 ID 的恢复点引用")
        else:
            worker = Path(__file__).with_name("task_restore_point.py")
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(worker), "--repo", str(candidate.repository), "--record",
                 record.record_id, "check-coverage", "--", *candidate.paths],
                capture_output=True, encoding="utf-8",
            )
            if result.returncode:
                detail = result.stdout.strip() or result.stderr.strip()
                report(record, f"恢复点未通过交付核对：{detail}", points[record.record_id][0])

    reviews = rows["安全审查"]
    checks = rows["安全检查"]
    requirements = rows["安全检查要求"]
    has_security_defects = any(origin == "安全审查" for _, (origin, _) in rows["交付缺陷"].values())
    if not any((required, high_risk, reviews, checks, requirements, has_security_defects)):
        return
    if not reviews:
        report(record, "缺少当前候选的安全审查适用依据和结论")
    for applicability, (line, (state, reason)) in reviews.items():
        if high_risk and (applicability != "必审" or missing_risk_evidence(reason)):
            report(record, "L4 安全审查必须提供必审结论与具体依据", line)
        if applicability == "必审":
            if state != "通过":
                report(record, f"安全审查未通过（{state}）", line)
            if not requirements:
                report(record, "缺少当前候选的安全检查要求和选用依据", line)
        elif not (applicability == "不适用" and state == "不适用" and not has_security_defects):
            report(record, "安全审查适用状态无效，或存在安全缺陷却标记为不适用", line)

    for check_id, (line, (state, exit_code, detail)) in checks.items():
        if high_risk and missing_risk_evidence(detail):
            report(record, f"L4 安全检查 {check_id} 缺少实际检查结论", line)
        if state not in {"完成", "执行失败", "待验证"}:
            report(record, f"安全检查 {check_id} 的执行状态无效：{state}", line)
        elif state == "完成" and not re.fullmatch(r"\d+", exit_code):
            report(record, f"安全检查 {check_id} 缺少实际退出码", line)
    for check_ids, (line, (reason,)) in requirements.items():
        if high_risk and missing_risk_evidence(reason):
            report(record, "L4 安全检查要求缺少选用依据", line)
        if check_ids == "无":
            if high_risk:
                report(record, "L4 安全检查要求必须列出实际检查", line)
            continue
        ids = re.split(r"\s*[,，]\s*", check_ids)
        if any(not re.fullmatch(r"[\w.-]+", name) or name == "无" for name in ids) or len(set(ids)) != len(ids):
            report(record, "必跑安全检查编号无效或重复", line)
            continue
        for check_id in ids:
            if check_id not in checks or checks[check_id][1][0] != "完成":
                report(record, f"必跑安全检查 {check_id} 在当前候选缺证或执行失败", line)


def risk_text(value):
    return " ".join(value.split()).strip(" 。.!！…`，,、；;：:？?*'\"“”")


def missing_risk_evidence(value):
    cleaned = risk_text(value)
    return is_placeholder(cleaned) or cleaned in {
        "通过", "同上", "已完成", "已检查", "已核实", "未复核", "未独立复核",
        "待补", "待审查", "待复核", "仅自审", "自审", "仅自查", "自查", "无证据", "未授权", "未获授权", "未批准", "未确认",
        "待测", "待执行", "待核实", "未核实", "尚未复核", "尚未审查", "未做", "跳过",
        "未检查", "未完成", "未实测", "未恢复", "未备份", "不通过", "未审查",
    }


def check_risk_items(record, rows, report, risk_items=None):
    """Every declared operation needs its own candidate-bound responsibilities."""
    scopes, details = rows["高风险范围"], rows["高风险明细"]
    if "L4" not in rows["任务分级"]:
        if scopes or details or risk_items is not None:
            report(record, "高风险逐项证据与非 L4 分级冲突")
        return
    if not risk_items:
        report(record, 'L4 交付需从第 4 步独立传入原始清单，如 --risk-items "A=access,api-change B=migration"')
    if not scopes:
        report(record, "L4 缺少高风险范围，不能按汇总结果交付")
        return
    items, (line, (description,)) = next(iter(scopes.items()))
    if missing_risk_evidence(description):
        report(record, "高风险范围缺少操作说明", line)
    try:
        if __package__:
            from . import risk_checklist
        else:
            import risk_checklist
        plan = risk_checklist.requirements(items)
        if risk_items:
            risk_checklist.requirements(risk_items)

            def canonical(raw):
                # Both lists have been validated. Compare even effects with identical duties.
                return {name: set(impacts.split(",")) for name, impacts in
                        (token.split("=", 1) for token in raw.split())}

            if canonical(risk_items) != canonical(items):
                report(record, "高风险范围与原始清单不一致，核对操作编号和全部影响", line)
        expected = risk_checklist.evidence_keys(plan)
    except (ImportError, ValueError, KeyError) as exc:
        report(record, f"高风险范围无法校验 {exc}", line)
        return
    if any("接口契约审查" in fields["Skill"] for fields in plan.values()):
        directions = {name for group in rows["评审要求"] for name in re.split(r"\s*[,，]\s*", group)}
        if "接口契约" not in directions or "接口契约" not in rows["交付审查"]:
            report(record, "接口变更必须列入接口契约评审要求并提供同候选的交付审查", line)
    for key in expected:
        if key not in details:
            report(record, f"L4 缺少高风险明细 {key}", line)
    used = {}
    for key, (position, (state, evidence)) in details.items():
        if key not in expected:
            report(record, f"未声明的高风险明细 {key}", position)
            continue
        if state != "通过" or missing_risk_evidence(evidence):
            report(record, f"高风险明细 {key} 未通过或缺少具体依据", position)
        prior = used.setdefault(risk_text(evidence), key)
        if prior != key:
            report(record, f"高风险明细 {key} 与 {prior} 重复使用同一说明，须逐项说明依据", position)


def check_high_risk(record, rows, report):
    """Reuse candidate, protection, review and test gates. Require the remaining L4 evidence."""
    items = rows["高风险核查"]
    if "L4" not in rows["任务分级"]:
        if items:
            report(record, "高风险核查与非 L4 分级冲突，请复核实际影响")
        return
    # Check the underlying proof too. A complete per-operation row cannot
    # compensate for a review or test that was never performed.
    for field in ("恢复点", "交付审查", "交付测试", "交付复验", "交付测试要求", "评审要求"):
        for key, (line, evidence) in rows[field].items():
            if missing_risk_evidence(evidence[-1]):
                report(record, f"L4 {field} {key} 缺少具体依据", line)
    if "业务逻辑" not in rows["交付审查"]:
        report(record, "L4 缺少当前候选的业务逻辑审查")
    for name in sorted(HIGH_RISK_ITEMS - items.keys()):
        report(record, f"L4 缺少高风险核查：{name}")
    for name, (line, (state, detail)) in items.items():
        if name not in HIGH_RISK_ITEMS:
            report(record, f"L4 高风险核查项目无效：{name}", line)
        if missing_risk_evidence(detail):
            report(record, f"L4 高风险核查 {name} 缺少具体依据", line)
        if name == "实测":
            if not re.fullmatch(r"[1-9][0-9]*", state):
                report(record, "L4 实测通过数必须是正整数", line)
        elif state != "通过" and not (name == "并发" and state == "不适用"):
            report(record, f"L4 高风险核查 {name} 未通过", line)
    for name, (line, (state, _, _)) in rows["交付测试"].items():
        if state != "通过":
            report(record, f"L4 交付测试 {name} 缺少通过结果", line)
    for name, (line, (state, code, _)) in rows["安全检查"].items():
        if state != "完成" or code != "0":
            report(record, f"L4 安全检查 {name} 未成功退出", line)


def check_reviews(record, candidate, rows, report):
    reviews = rows["交付审查"]
    required = {FRONTEND_SKILL} if candidate.requires_frontend else set()
    choices = "、".join(REVIEW_DIRECTIONS) + "或单独的无"
    if not rows["评审要求"]:
        report(record, f"缺少评审要求，请列出{choices}及依据")
    for scope, (line, _) in rows["评审要求"].items():
        if scope == "无":
            if any(direction in reviews for direction in REVIEW_DIRECTIONS):
                report(record, "评审要求为无，与已登记的评审方向冲突", line)
            continue
        directions = re.split(r"\s*[,，]\s*", scope)
        unique = set(directions)
        if not unique.issubset(REVIEW_DIRECTIONS) or len(unique) != len(directions):
            report(record, f"评审要求方向无效或重复，应为{choices}", line)
            continue
        required.update(unique)
    for reviewer in sorted(required - reviews.keys()):
        report(record, f"缺少当前候选的 {reviewer} 审查证据")
    for reviewer, (line, (state, _)) in reviews.items():
        can_skip = reviewer == FRONTEND_SKILL and not candidate.requires_frontend
        if state != "通过" and not (state == "不适用" and can_skip):
            report(record, f"交付审查未通过：{reviewer}（{state}）", line)


def check_delivery(root, record, candidate, report, require_protection=False, *, risk_items=None):
    archive_path = (root / record.path).resolve()
    if archive_path.is_relative_to(candidate.repository):
        if archive_path.relative_to(candidate.repository).as_posix() in candidate.paths:
            report(record, "本次任务记录已纳入候选，请将证据归档和候选内容分开")
    values = record_values(record)
    if values["当前状态"] not in {"已完成", "已闭环"}:
        report(record, f"当前状态为「{values['当前状态']}」，交付要求已完成或已闭环")
    summary = values["验证"].partition("\n")[0]
    if is_placeholder(summary):
        report(record, "缺少实际验证结论，待验证不能交付")
    rows = delivery_rows(record, candidate, report)
    if not rows["任务分级"]:
        report(record, "缺少任务分级，请按实际影响填写 L1 至 L4 和依据")
    check_reviews(record, candidate, rows, report)

    tests = rows["交付测试"]
    for test_id, (line, (state, exit_code, _)) in tests.items():
        if state not in {"通过", "失败", "待验证", "不适用"}:
            report(record, f"交付测试 {test_id} 的结果无效：{state}", line)
        elif state == "通过" and exit_code not in {"0", "人工"}:
            report(record, f"交付测试 {test_id} 无有效成功退出码或人工结果", line)
    required = rows["交付测试要求"]
    if not required:
        report(record, "缺少交付测试要求，请记录必测项或不适用依据")
    for test_ids, (line, _) in required.items():
        if test_ids == "无":
            if "L4" in rows["任务分级"]:
                report(record, "L4 必须列出必测项并提供当前候选的通过结果", line)
            continue
        ids = re.split(r"\s*[,，]\s*", test_ids)
        if any(not re.fullmatch(r"[\w.-]+", test_id) or test_id == "无" for test_id in ids) or len(set(ids)) != len(ids):
            report(record, "必测项编号无效或重复", line)
            continue
        for test_id in ids:
            if test_id not in tests or tests[test_id][1][0] != "通过":
                report(record, f"必测项 {test_id} 缺少当前候选上的通过结果", line)

    defects = rows["交付缺陷"]
    rechecks = rows["交付复验"]
    for defect_id, (line, (origin, _)) in defects.items():
        if origin not in DEFECT_ORIGINS:
            report(record, f"交付缺陷 {defect_id} 的来源应为「审查」「测试」或「安全审查」", line)
        if defect_id not in rechecks:
            report(record, f"交付缺陷 {defect_id} 缺少当前候选上的复验", line)
    for defect_id, (line, (origin, state, _)) in rechecks.items():
        if defect_id not in defects:
            report(record, f"交付复验引用了未登记的缺陷：{defect_id}", line)
        elif origin != defects[defect_id][1][0] or state != "通过":
            report(record, f"交付缺陷 {defect_id} 须由原发现环节复验通过", line)

    check_protection(record, candidate, rows, report, require_protection)
    check_high_risk(record, rows, report)
    check_risk_items(record, rows, report, risk_items)
    if not candidate.requires_frontend and FRONTEND_SKILL not in rows["交付审查"]:
        print(f"前端审查不适用：待交付范围未触发 {FRONTEND_SKILL}。")
    return rows


def evidence_inputs(files):
    """Hash explicit, local inputs without printing their paths or contents."""
    hashes = []
    for path in sorted(set(files)):
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError("证据输入须为非空普通文件")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(65536), b""):
                digest.update(block)
        hashes.append((str(path.resolve()), digest.hexdigest()))
    return hashes


def evidence_reference(root, candidate, record, rows, context, inputs, protection, seen=None):
    """Summarize already checked evidence. Never supplies or upgrades a result."""
    if "L4" in rows["任务分级"] and seen is not None:
        raise ValueError("L4 禁止通过 --seen 复用结论，须核对本次原始证据")
    if not context.strip() or is_placeholder(context.strip()):
        raise ValueError("缺少已核对的范围与环境信息")
    refs = []
    for field in ("交付测试", "交付审查", "交付复验"):
        for key, (line, details) in rows[field].items():
            state = details[1] if field == "交付复验" else details[0]
            if state == "不适用":
                continue
            if state != "通过":
                raise ValueError(f"{field} {key} 未通过，停止复用")
            refs.append(f"{field[2:]}{key}@{line}")
    for key, (_, (state, code, _)) in rows["安全检查"].items():
        if state != "完成" or code != "0":
            raise ValueError(f"安全检查 {key} 需核对原始结果，停止复用")
    if not refs:
        raise ValueError("未找到可引用的测试或审查证据")
    if "L4" in rows["任务分级"]:
        return f"L4 仅定位本次原始证据 {record.record_id} {record.path} " + " ".join(refs)
    identity = [str(candidate.repository), candidate.version, candidate.paths, candidate.requires_frontend,
                str(root.resolve()), str(record.path), record.record_id, record.fields, protection, context, inputs]
    key = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]
    if seen is not None and seen != key:
        raise ValueError("证据或输入已变化，停止复用，按影响范围重新核验")
    action = "未变" if seen else "核对原文"
    return f"[证据 {key}] {action} {record.record_id} {record.path} " + " ".join(refs)


def time_entries(path, content):
    return [
        section for section in parse_sections(path, content)
        if section.record_id or section.fields.keys() & {"来源载体", "记录 ID", "工作日期", "日期"}
    ]


def read_time_indexes(root):
    months = {}
    for file in sorted((root / TIME).glob("*/*.md")):
        if not re.fullmatch(r"[0-9]{4}[-_]?[0-9]{1,2}", file.stem):
            continue
        path = file.relative_to(root)
        months[path] = time_entries(path, file.read_text(encoding="utf-8-sig"))
    return months


def read_sources(root):
    sources = {}
    for directory, pattern in ((PRIVATE, "**/*.md"), (PUBLIC, "*/*.md")):
        for file in sorted((root / directory).glob(pattern)):
            path = file.relative_to(root)
            sources[path] = [
                section for section in read_sections(root, path)
                if section.record_id or section.fields.keys() & {"记录 ID", "记录类型"}
            ]
    return sources


def inspect(root, requested, candidate=None, require_protection=False, *, evidence=None, risk_items=None):
    root = root.resolve()
    print(f"记录根目录：{root}")
    if not root.is_dir():
        raise ValueError(f"记录根目录不存在或不是目录：{root}")
    if not any((root / directory).is_dir() for directory in (PRIVATE, PUBLIC)):
        raise ValueError(f"在 {root} 下找不到任务记录目录 {PRIVATE} 或 {PUBLIC}")
    sources = read_sources(root)
    records = [record for group in sources.values() for record in group]
    months = read_time_indexes(root)
    entries = [(path.stem, section) for path, sections in months.items() for section in sections]
    features = [
        section
        for file in sorted((root / FEATURE).glob("*.md"))
        for section in read_sections(root, file.relative_to(root))
        if FEATURE_KEY.fullmatch(section.heading)
    ]
    feature_keys = {section.heading for section in features}

    resolutions = []
    for month, entry in entries:
        path = path_in_repo(root, root, entry.value("来源载体"))
        label = entry.value("来源定位") or entry.record_id
        matches = locate(sources.get(path, []), label)
        resolutions.append((month, entry, matches))

    if requested:
        matches = {record.location: record for record in records if record.record_id == requested}
        for _, entry, resolved in resolutions:
            if entry.record_id == requested and len(resolved) == 1 and resolved[0].record_id.isdecimal():
                matches[resolved[0].location] = resolved[0]
        if not matches:
            print(f"错误 [记录 {requested}] 源记录不存在")
            return 1
        if len(matches) > 1:
            for path, line in sorted(matches):
                print(f"错误 {path}:{line} [{requested}] 源记录有多处匹配")
            return 1
        records = list(matches.values())
        resolutions = [row for row in resolutions if row[1].record_id == requested]

    issues = 0

    def report(section, message, line=None):
        nonlocal issues
        issues += 1
        id_label = section.record_id or section.heading
        print(f"{'错误' if requested else '提示'} {section.path}:{line or section.line} [{id_label}] {message}")

    indexed_months = defaultdict(set)
    seen_entries = set()
    for month, entry, matches in resolutions:
        if not re.fullmatch(r"[\w-]+", entry.record_id):
            report(entry, "时间索引缺少记录 ID 或格式无效")
            continue
        key = month, entry.record_id
        if key in seen_entries:
            report(entry, f"同一月份内时间索引 ID 重复：{entry.record_id}")
        seen_entries.add(key)
        if len(matches) != 1:
            report(entry, "时间索引的来源载体或来源定位无法唯一解析")
            continue
        record = matches[0]
        if entry.record_id != record.record_id and not record.record_id.isdecimal():
            report(entry, f"时间索引 ID 与源记录 {record.record_id} 不一致")
            continue
        if requested and record.location != records[0].location:
            report(entry, "时间索引指向同 ID 的其他源记录")
            continue
        indexed_months[record.location].add(month)
        check_time_entry(entry, record, month, report)

    source_counts = Counter((record.path, record.record_id) for record in records)
    for record in records:
        if record.record_id and source_counts[record.path, record.record_id] > 1:
            report(record, "同一源文件内记录 ID 重复")
        check_record(record, record_values(record), indexed_months[record.location], feature_keys, report)
        if candidate is not None:
            rows = check_delivery(root, record, candidate, report, require_protection, risk_items=risk_items)
            if evidence is not None:
                evidence.append((record, rows))

    feature_fields = ("初始功能任务", "后续延续任务", "后续缺陷", "自动关联")
    checked_features = features if not requested else [
        section for section in features if section.heading == records[0].value("功能追踪键")
    ]
    relationships = ("关联", "关联历史任务", "关联缺陷")
    check_links(root, [(record, relationships) for record in records], sources, report)
    check_links(root, [(section, feature_fields) for section in checked_features], sources, report)

    if __package__:
        from .sync_time_index import check_managed_readme
    else:
        from sync_time_index import check_managed_readme
    try:
        check_managed_readme(root / TIME / "README.md", months)
    except ValueError as error:
        issues += 1
        print(f"{'错误' if requested else '提示'} {TIME}/README.md：{error}")

    print(f"已检查 {len(records)} 条源记录、{len(resolutions)} 条时间索引、"
          f"{len(checked_features)} 个功能索引条目。{'错误' if requested else '提示'} {issues} 项。")
    return int(bool(requested and issues))


def add_project_arguments(parser):
    parser.add_argument("--repo", type=Path, help="目标项目路径，默认当前目录；Git 子目录按工作树根目录定位")
    parser.add_argument("--records-root", type=Path, help="记录与索引所在的根目录（包含 docs），默认目标项目根目录")


def project_path(path):
    project = (path or Path.cwd()).resolve()
    if not project.is_dir():
        raise ValueError(f"项目路径不存在或不是目录：{project}")
    return project


def records_path(project, explicit):
    if explicit is not None:
        return explicit.resolve()
    return next((path for path in (project, *project.parents) if (path / ".git").exists()), project)


def main():
    parser = argparse.ArgumentParser(description="只读校验 AI 任务记录与索引。")
    parser.add_argument("--record", metavar="记录ID", help="严格检查指定记录及关联索引")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--candidate", action="store_true", help="只读取待交付候选的版本与范围")
    mode.add_argument("--delivery", action="store_true", help="校验当前候选的交付证据（需要 --record）")
    add_project_arguments(parser)
    parser.add_argument("--require-frontend-review", action="store_true", help="按项目上下文补充触发前端审查")
    parser.add_argument("--non-frontend-path", action="append", default=[], metavar="路径",
                        help="声明已确认的非前端候选路径，须精确匹配，可重复指定")
    parser.add_argument("--require-protection", action="store_true", help="交付时要求恢复点和安全审查证据")
    parser.add_argument("--evidence-context", help="交付时比对已核范围、命令、环境与依赖等非敏感标识")
    parser.add_argument("--evidence-file", action="append", type=Path, default=[], help="额外核对的日志或配置，可重复")
    parser.add_argument("--seen", help="同会话已核实的证据指纹，仅用于比对")
    parser.add_argument("--risk-items", action="append", help="第 4 步核实的原始 L4 清单，交付时独立传入")
    options = parser.parse_args()
    if options.risk_items and (len(options.risk_items) != 1 or not options.delivery):
        parser.error("--risk-items 仅用于交付且不可重复")
    if options.delivery and not options.record:
        parser.error("--delivery 需要 --record")
    if options.candidate and options.record:
        parser.error("--candidate 单独计算待交付版本，请省略 --record")
    if options.candidate and options.records_root:
        parser.error("--candidate 只读取候选，请省略 --records-root")
    if options.require_protection and not options.delivery:
        parser.error("--require-protection 只用于 --delivery")
    if options.evidence_context is not None and not options.delivery:
        parser.error("--evidence-context 只用于 --delivery")
    if (options.evidence_file or options.seen is not None) and not options.evidence_context:
        parser.error("--evidence-file 和 --seen 需要 --evidence-context")
    if (options.require_frontend_review or options.non_frontend_path) and not (options.candidate or options.delivery):
        parser.error("--require-frontend-review 和 --non-frontend-path 只用于候选或交付检查")
    scope = (options.require_frontend_review, options.non_frontend_path)
    try:
        candidate = None
        project = project_path(options.repo)
        if options.candidate or options.delivery:
            candidate = read_candidate(project, *scope)
            project = candidate.repository
            if options.delivery:
                print(f"候选仓库：{project}")
            print(f"候选版本：{candidate.version}")
        if options.candidate:
            print(f"前端审查：{'必过' if candidate.requires_frontend else '不适用'}")
            for path in candidate.paths:
                print(f"- {path}")
            return 0
        records_root = records_path(project, options.records_root)
        evidence = [] if options.evidence_context is not None else None
        status = inspect(records_root, options.record, candidate, options.require_protection, evidence=evidence,
                         risk_items=options.risk_items[0] if options.risk_items else None)
        if status == 0 and options.delivery:
            if evidence is not None:
                (record, rows), = evidence
                reference = evidence_reference(records_root, candidate, record, rows, options.evidence_context,
                                               evidence_inputs(options.evidence_file), options.require_protection,
                                               options.seen)
            final = read_candidate(candidate.repository, *scope)
            if final.version != candidate.version:
                raise ValueError("交付核对期间候选版本已变化，请重新验证")
            if evidence is not None:
                print(reference)
        return status
    except (OSError, UnicodeError) as error:
        print(f"读取失败：{error}")
        return 2
    except ValueError as error:
        label = "交付检查失败" if options.candidate or options.delivery else "记录检查失败"
        print(f"{label}：{error}")
        return 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
