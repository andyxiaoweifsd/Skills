"""Packet-local reader. The question and rule texts have separate page boundaries."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "rules/scripts"))
from read_pages import DEFAULT_LIMIT, Pages
from read_rules import render


def main():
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
    marks = HERE / ".reads"
    if session.is_symlink() or marks.is_symlink():
        raise ValueError("标记路径异常")
    if not session.exists():
        if index:
            raise ValueError("请先从 first 开始")
        with session.open("x", encoding="utf-8") as f:
            f.write("started")
    elif session.read_text(encoding="utf-8") != "started":
        raise ValueError("启动标记异常")

    # Re-reading a page never reruns initialization or advances past a missing page.
    rows = marks.read_text(encoding="utf-8").splitlines() if marks.exists() else []
    history = rows[1:] if rows[:1] == [str(args.page_size)] else []
    if history[:index] != reader.receipts[:index]:
        raise ValueError("前页没有连续输出，请从 first 重读")
    issued = reader.receipts[:index + 1]
    if index + 1 == len(reader.parts):
        reader.check(issued)
    output = reader.render(args.cursor, cmd)
    if index + 1 == len(reader.parts):
        output += "\n请按任务原文完成各部分。需要补读时可原样重读某页，或按需查看 rules 下的文件。"
    print(output, flush=True)
    if history[:index + 1] != issued:
        marks.write_text("\n".join([str(args.page_size), *issued]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
