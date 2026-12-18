"""Batch explicitly authorized, independent reads. No persistent content or state cache."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

MAX_FILE = 8 * 1024 * 1024
MAX_OUTPUT = 128 * 1024


def ranges(requests):
    grouped = {}
    for name, first, last in requests:
        path = Path(name)
        if (not path.parts or path.anchor or ".." in path.parts or
                any(p.casefold() == ".git" for p in path.parts) or not name.isprintable()):
            raise ValueError("仅允许项目内普通相对路径")
        first, last = int(first), int(last)
        if not 1 <= first <= last:
            raise ValueError("请提供从 1 开始的闭区间")
        grouped.setdefault(path, set()).add((first, last))
    for path, spans in grouped.items():
        merged = []
        for first, last in sorted(spans):
            if merged and first <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(last, merged[-1][1]))
            else:
                merged.append((first, last))
        yield path, merged


def lines(root, relative):
    path = root
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            raise ValueError("禁止通过符号链接读取")
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError("需要根目录内的普通文件")
    with path.open("rb") as source:
        raw = source.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE or b"\0" in raw:
        raise ValueError("文件过大或非文本，请单独核实")
    return raw.decode("utf-8").splitlines(keepends=True)


def render(root, requests, session, seen=(), status=False):
    root = root.resolve()
    if not requests and not status:
        raise ValueError("请明确指定查询")
    if seen and (not session or any(not re.fullmatch("[a-f0-9]{32}", k) for k in seen)):
        raise ValueError("复用需当前会话和有效片段指纹")
    chunks = []
    if status:
        # No optional index refresh. Never replace live state with a digest.
        result = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                                 "status", "--short", "--branch"], cwd=root, check=True,
                                stdout=subprocess.PIPE, encoding="utf-8")
        chunks.append(result.stdout)
    size = 0
    for path, spans in ranges(requests):
        content = lines(root, path)
        for first, last in spans:
            if last > len(content):
                raise ValueError(f"{path} 超出当前行数，请重新定位")
            text = "".join(content[first - 1:last])
            label = f"{path}:{first}-{last}"
            if session:
                key = sha256("\0".join((session, str(root), str(path), str(first),
                                        str(last), text)).encode()).hexdigest()[:32]
                label += f" {key}"
                if key in seen:
                    text = "原文未变"
            block = f"[{label}]\n{text}"
            size += len(block.encode())
            if size > MAX_OUTPUT:
                raise ValueError("片段超出单批预算，请拆分范围")
            chunks.append(block)
    return "\n".join(chunks)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--read", nargs=3, metavar=("路径", "起行", "止行"), action="append", default=[])
    cli.add_argument("--seen", action="append", default=[])
    cli.add_argument("--status", action="store_true")
    args = cli.parse_args()
    try:
        print(render(Path.cwd(), args.read, os.getenv("CODEX_THREAD_ID"), args.seen, args.status))
    except UnicodeError:
        cli.error("输入不是有效的 UTF-8 文本")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
