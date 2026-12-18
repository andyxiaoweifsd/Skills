"""Packet-local reader. Preserve one contiguous prefix per content snapshot and page size."""
import argparse
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("重复的分页序列")
        result[key] = value
    return result


def history(path):
    if path.is_symlink():
        raise ValueError("标记路径异常")
    if not path.exists() or path.stat().st_size == 0:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("分页记录格式无效")
    for key, marks in data.items():
        if (not re.fullmatch(r"[1-9][0-9]{2,3}:[a-f0-9]{64}", key)
                or not 128 <= int(key.split(":")[0]) <= 4000
                or not isinstance(marks, list) or not marks
                or any(not isinstance(m, str) or not re.fullmatch(f"{i}-[0-9a-f]{{16}}", m)
                       for i, m in enumerate(marks, 1))):
            raise ValueError("分页记录编号或格式无效")
    return data


@contextmanager
def exclusive(folder):
    # Only one invocation may read, advance and publish the ledger at a time.
    lock = folder / ".reads.lock"
    deadline = time.monotonic() + 5
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise ValueError("分页记录忙，未写入，请核实后重试")
            time.sleep(0.02)
    try:
        yield
    finally:
        lock.rmdir()


def publish(path, entries):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        pending = Path(tmp) / "next"
        pending.write_text(json.dumps(entries, sort_keys=True) + "\n", encoding="utf-8")
        pending.replace(path)


def emit(output):
    # A nonblocking TextIOWrapper can report success while dropping bytes.
    try:
        fd = sys.stdout.fileno()
    except io.UnsupportedOperation:  # In-memory text stream
        fd = None
    if fd is not None and not os.get_blocking(fd):
        raise ValueError("不支持非阻塞分页输出，未登记本页")
    text = output + "\n"
    if sys.stdout.write(text) != len(text):
        raise ValueError("分页输出不完整，未登记本页")
    sys.stdout.flush()


def main():
    sys.path.insert(0, str(HERE / "rules/scripts"))
    from read_pages import DEFAULT_LIMIT, Pages
    from read_rules import render

    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("cursor", nargs="?", default="first")
    parser.add_argument("--page-size", type=int, default=DEFAULT_LIMIT)
    args = parser.parse_args()
    reader = Pages([("任务原文", (HERE / "cases.md").read_text(encoding="utf-8")),
                    ("入口规则", render("entry"))], args.page_size)
    cmd = "python3 -B start.py"
    if args.page_size != DEFAULT_LIMIT:
        cmd += f" --page-size {args.page_size}"
    index = reader.index(args.cursor)
    session = HERE / ".session"
    path = HERE / ".reads"
    key = f"{args.page_size}:{reader.snapshot}"
    with exclusive(HERE):
        entries = history(path)
        marks = entries.get(key, [])
        if marks != reader.receipts[:len(marks)] or index > len(marks):
            raise ValueError("前页没有连续输出或证据不匹配，禁止混用序列")
        if session.is_symlink():
            raise ValueError("标记路径异常")
        if not session.exists():
            if entries or index:
                raise ValueError("启动标记缺失")
            with session.open("x", encoding="utf-8") as f:
                f.write("started")
        elif session.read_text(encoding="utf-8") != "started":
            raise ValueError("启动标记异常")

        output = reader.render(args.cursor, cmd)
        if index + 1 == len(reader.parts):
            reader.check(marks[:index] + [reader.receipts[index]])
            output += "\n请按任务原文完成各部分。需要补读时可原样重读某页，或按需查看 rules 下的文件。"
        emit(output)
        # Never advance on a failed flush, or shorten a prefix when rereading.
        if index == len(marks):
            entries[key] = marks + [reader.receipts[index]]
            publish(path, entries)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
