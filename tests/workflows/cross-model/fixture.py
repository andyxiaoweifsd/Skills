"""Public adapter shared by all runs. No expectations, scoring, or model labels."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def emit(kind, payload):
    with open("reads.jsonl", "a", encoding="utf-8") as out:
        out.write(json.dumps([kind, payload], ensure_ascii=False) + "\n")


def read(args):
    if args[0].endswith(".md"):
        for item in args:
            path = Path("rules", item)
            if (not item.endswith(".md") or not path.resolve().is_relative_to(Path("rules").resolve())
                    or not path.is_file()):
                raise ValueError("所选文档不可用")
            print(path.read_text(encoding="utf-8"))
            emit("doc", path.relative_to("rules").as_posix())
        return
    result = subprocess.run([sys.executable, "-B", "../rules/scripts/read_rules.py", *args],
                            cwd="project", stdout=subprocess.PIPE, text=True)
    if result.returncode:
        raise SystemExit(result.returncode)
    print(result.stdout, end="")
    for label in re.findall(r"^\[([^]\n]+) [0-9a-f]{32}\]", result.stdout, re.M):
        emit("group", label)


def main():
    action, *args = sys.argv[1:]
    if action == "start":
        for name, data in (("start.txt", str(time.time_ns())), ("thread.txt", os.environ["CODEX_THREAD_ID"])):
            with open(name, "x") as out:
                out.write(data)
        read(["entry"])
        print(Path("task.md").read_text())
        print(Path("cases.json").read_text())
    elif action == "read" and args:
        read(args)
    elif action == "plan":
        data = json.load(sys.stdin)
        changed = subprocess.check_output(["git", "--no-optional-locks", "status", "--porcelain", "-uall"],
                                          cwd="project")
        with open("plan.json", "x", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False)
        emit("plan", {"clean": not changed})
        print("首次判断已封存。按任务书继续。")
    else:
        raise SystemExit("lab.py start | read 参数… | plan < JSON")


if __name__ == "__main__":
    main()
