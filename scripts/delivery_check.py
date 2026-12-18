"""Validate explicit reviews against the staged candidate. Never stage, commit or push."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import tempfile

if __package__:
    from . import check_task_flow as flow, sync_task_indexes as indexes
else:
    import check_task_flow as flow
    import sync_task_indexes as indexes


def unique(items):
    data = {}
    for key, value in items:
        if key in data:
            raise ValueError(f"重复字段 {key}")
        data[key] = value
    return data


def text(value):
    if not isinstance(value, str) or value.splitlines() != [value] or flow.is_placeholder(value):
        raise ValueError("请提供实际的单行证据")
    return value.strip()


def render(data, candidate):
    """Only mechanical fields (date, location, version references) are derived."""
    header = ("任务", "候选版本", "标题", "当前状态", "产出摘要", "验证")
    allowed = set(flow.DELIVERY_WIDTHS) - {"恢复点"}
    if not isinstance(data, dict) or not set(header) <= data.keys() <= allowed.union(header):
        raise ValueError("交付字段缺失或未知")
    for key in header:
        text(data[key])
    record = data["任务"]
    if not flow.HEADING_ID.fullmatch(record):
        raise ValueError("任务 ID 格式错误")
    if data["候选版本"] != candidate.version:
        raise ValueError("候选版本已变化，禁止重绑旧证据")
    if data["当前状态"] not in ("已完成", "已闭环"):
        raise ValueError("尚未完成或存在阻塞")
    lines = [f"### {record}", "", f"- 标题：{data['标题']}", "- 记录类型：延续优化",
             f"- 工作日期：{date.today().isoformat()}", f"- 当前状态：{data['当前状态']}",
             "- 版本号：未提供", f"- 产出摘要：{data['产出摘要']}", f"- 验证：{data['验证']}",
             f"  - 候选版本：{candidate.version}", f"  - 恢复点：{record} | manifest.json 全部候选路径"]
    for name in flow.DELIVERY_WIDTHS:
        if name not in data:
            continue
        values = [data[name]] if name in flow.SINGLE_ROWS else data[name]
        if not isinstance(values, list) or not values:
            raise ValueError(f"{name} 应为非空数组")
        prefix = "@ | " if name in flow.VERSIONED_ROWS else ""
        for value in values:
            row = prefix + text(value)
            parts = [part.strip() for part in row.split("|", flow.DELIVERY_WIDTHS[name] - 1)]
            if len(parts) != flow.DELIVERY_WIDTHS[name] or not all(parts):
                raise ValueError(f"{name} 字段不全")
            if name in flow.VERSIONED_ROWS and flow.is_placeholder(parts[-1]):
                raise ValueError(f"{name} 缺少实际依据")
            if name == "交付测试" and parts[2] != "通过":
                raise ValueError("存在未通过的交付测试")
            if name == "安全检查" and parts[2:4] != ["完成", "0"]:
                raise ValueError("安全检查未成功退出")
            lines.append(f"  - {name}：{row}")
    return record, "\n".join(lines) + "\n"


def archive(repo, evidence, logs, frontend=False, excluded=(), *, risk_items=None):
    if not logs or any(log.samefile(evidence) for log in logs):
        raise ValueError("须另附本次原始日志")
    inputs = flow.evidence_inputs([evidence, *logs])
    data = json.loads(evidence.read_text(encoding="utf-8"), object_pairs_hook=unique)
    candidate = flow.read_candidate(repo, frontend, excluded)
    record, body = render(data, candidate)
    repo = candidate.repository
    branch = flow.git(repo, "rev-parse", "--symbolic-full-name", "HEAD")
    try:
        flow.git(repo, "diff", "--cached", "--check", "--no-ext-diff", "--")
    except ValueError as exc:
        raise ValueError("请复核 git diff --cached --check 的原始输出") from exc
    gitdir = Path(os.fsdecode(flow.git(repo, "rev-parse", "--absolute-git-dir")).rstrip("\n")).resolve()
    parent = gitdir / "task-deliveries"
    if parent.is_symlink() or parent.resolve() != parent:
        raise ValueError("归档目录不能重定向")
    parent.mkdir(mode=0o700, exist_ok=True)
    # Invalid archives must never be published under the record name.
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        root = Path(tmp) / "archive"
        source = root / flow.PRIVATE / "交付校验.md"
        source.parent.mkdir(parents=True)
        source.write_text(body, encoding="utf-8")
        manifest = dict(record=record, version=candidate.version, paths=candidate.paths,
                        branch=os.fsdecode(branch).strip(), frontend=candidate.requires_frontend,
                        excluded=excluded, inputs=inputs)
        (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        for path, (_, desired) in indexes.plan(root, [record]).items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(desired, encoding="utf-8")
        if flow.inspect(root, record, candidate, require_protection=True, risk_items=risk_items):
            raise ValueError("交付门禁未通过")
        if inputs != flow.evidence_inputs([evidence, *logs]):
            raise ValueError("核对期间证据或日志变化")
        if (flow.read_candidate(repo, frontend, excluded) != candidate
                or flow.git(repo, "rev-parse", "--symbolic-full-name", "HEAD") != branch):
            raise ValueError("核对期间候选或分支变化")
        dest = parent / f"{record}-{Path(tmp).name}"
        if dest.exists() or dest.is_symlink():
            raise ValueError("目标归档已存在")
        root.chmod(0o700)
        root.rename(dest)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--evidence", type=Path, required=True, help="本次已复核的交付字段 JSON")
    parser.add_argument("--log", type=Path, action="append", required=True, help="非空原始日志，可多次指定")
    parser.add_argument("--require-frontend-review", action="store_true")
    parser.add_argument("--non-frontend-path", action="append", default=[])
    parser.add_argument("--risk-items", action="append", help="第 4 步的原始 L4 清单")
    args = parser.parse_args()
    if args.risk_items and len(args.risk_items) != 1:
        parser.error("--risk-items 不可重复")
    try:
        result = archive(args.repo, args.evidence, args.log, args.require_frontend_review, args.non_frontend_path,
                         risk_items=args.risk_items[0] if args.risk_items else None)
        print(f"交付校验归档 {result}")
        return 0
    except (OSError, ValueError) as error:
        print(f"交付检查失败：{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
