"""Summarize an existing trusted, non-sensitive log. Preserve the producer's exit code."""

import argparse
from collections import deque
from pathlib import Path
import re
import sys

ERROR = re.compile(r"\b(?:error|fatal|failed|failure|fail|panic)\b|错误|失败", re.I)
NOTICE = re.compile(r"\b(?:warn(?:ing)?s?|skipped|skip)\b|警告|跳过|提示", re.I)
RESULT = re.compile(r"^Ran \d+ tests?\b|^\d+ (?:passed|tests?)\b|^Tests:|^OK\b|检查通过")
ZERO_TESTS = re.compile(r"Ran 0 tests?(?: in [0-9]+(?:\.[0-9]+)?s)?")
WIDTH = 240


def summarize(lines, status):
    tail = deque(maxlen=3)
    excerpt = {}
    notices = errors = count = 0
    results = deque(maxlen=3)
    end = 0
    zero_tests = False
    for count, raw in enumerate(lines, 1):
        line = raw.rstrip()
        shown = line if len(line) <= WIDTH else line[:WIDTH] + "…[截断]"
        if ERROR.search(line):
            errors += 1
            if errors == 1:
                excerpt.update(tail)
                end = count + 3
        if NOTICE.search(line):
            notices += 1
            if notices == 1:
                excerpt[count] = shown
        if not zero_tests and ZERO_TESTS.fullmatch(line.strip()):
            zero_tests = True
        if RESULT.search(line):
            results.append((count, shown))
        if count <= end:
            excerpt[count] = shown
        tail.append((count, shown))
    excerpt.update(results)
    if status or not results:
        excerpt.update(tail)
    yield f"退出码 {status}，共 {count} 行，错误关键词 {errors} 行，警告或跳过等提示 {notices} 行"
    if zero_tests:
        yield "零用例，不能确认通过"
    if not count:
        yield "无输出，不能确认执行结果"
    for number in sorted(excerpt):
        yield f"{number} | {excerpt[number]}"
    if len(excerpt) < count:
        yield f"省略 {count - len(excerpt)} 行，需要时按行号查看原日志"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("status", type=int)
    args = parser.parse_args()
    if not 0 <= args.status <= 255:
        parser.error("原退出码应为 0 到 255")
    try:
        with args.log.open(encoding="utf-8", errors="replace") as stream:
            print(f"原日志 {args.log}")
            for line in summarize(stream, args.status):
                print(line)
    except OSError as exc:
        print(f"日志读取失败：{exc}", file=sys.stderr)
        return args.status or 1
    return args.status


if __name__ == "__main__":
    sys.exit(main())
