"""Validate per-scope facts supplied by the caller. No chat access or side effects."""
import argparse
from dataclasses import dataclass
import json
import re
import sys


@dataclass
class State:
    scope: str
    route: str = ""
    steps: bool = False
    mode: str = ""
    explained: bool = False
    approved: bool = False
    paused: bool = False
    ready: bool = False
    recovery: bool = False
    git: str = ""
    checked: str = ""

    def permissions(self):
        active = self.approved and bool(self.mode) and not self.paused
        write = active and self.ready
        delivery = not self.paused and (self.route == "git" or write)
        single = not self.scope.startswith("@") and "," not in self.scope
        return {"protect": single and active, "record": write and self.mode in ("1", "2"),
                "code": single and write, "rollback": single and write and self.recovery,
                "commit": single and delivery and self.checked == "commit",
                "push": single and delivery and self.checked == "push"}

    def advance(self, event):
        if event == "pause":
            self.paused = True
            self.checked, self.ready, self.recovery = "", False, False
        elif event == "resume" and self.paused:
            self.paused = False
        elif self.paused:
            raise ValueError("已暂停，须先明确恢复")
        elif event in ("preview", "adopt", "read", "git") and not self.route:
            self.route = event
        elif event == "direction" and self.route in ("preview", "read"):
            self.route = "engineering" if self.route == "preview" else "readonly"
        elif event == "steps" and self.route in ("adopt", "engineering") and not self.steps:
            self.steps = True
        elif event == "explain" and self.steps and not self.approved:
            self.explained = True
        elif self.steps and re.fullmatch(r"(mode|carry|joint)[123]", event):
            selected = event[-1]
            if event.startswith("joint"):
                if not self.explained or self.approved:
                    raise ValueError("合并确认须已说明方式和本次实施范围")
                self.approved = True
            if event.startswith("carry") and self.mode and selected != self.mode:
                raise ValueError("沿用方式与本线程已选方式冲突")
            if selected != self.mode:
                self.checked, self.ready, self.recovery = "", False, False
            self.mode = selected
        elif event == "confirm" and self.steps and not self.approved:
            self.approved = True
        elif event == "ready" and self.approved and self.mode and not self.ready:
            self.ready = True
        elif event == "recover" and self.approved and self.mode:
            self.recovery = True
        elif event in ("commit", "push", "both") and not self.git and (
                self.route == "git" or self.approved):
            self.git = event
        elif event == "check-commit" and (self.route == "git" or self.ready) and self.git in ("commit", "both") and not self.checked:
            self.checked = "commit"
        elif event == "committed" and self.permissions()["commit"]:
            self.git = "push" if self.git == "both" else ""
            self.checked = ""
        elif event == "check-push" and (self.route == "git" or self.ready) and self.git == "push" and not self.checked:
            self.checked = "push"
        else:
            raise ValueError(f"未识别或前置条件不足的事件 {event}")


def evaluate(facts):
    events = (facts or "").split()
    if not events:
        raise ValueError("写入前缺少 --flow 授权事实")
    state = State(events[0])
    seen = set()
    for event in [None, *events[1:]]:
        if event is None or event.startswith("new="):
            if event:
                state = State(event[4:], mode=state.mode, paused=state.paused)
            ids = state.scope.split(",")
            if (len(ids) != len(set(ids)) or seen.intersection(ids)
                    or state.scope not in ("@all", "@overview")
                    and not all(re.fullmatch(r"[\w-]+", i) for i in ids)):
                raise ValueError("范围标识为空、无效或重复")
            seen.update(ids)
        elif event == "revoke":
            state = State(state.scope, mode=state.mode, paused=True)
        else:
            state.advance(event)
    return state


def require(facts, scope, action, mode=None):
    state = evaluate(facts)
    if state.scope != scope or mode is not None and state.mode != mode:
        raise ValueError("授权范围或记录方式不匹配")
    if not state.permissions().get(action):
        raise ValueError(f"当前未授权或未通过检查 {action}")
    return state


class UniqueValue(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"不能重复指定 {option_string}")
        setattr(namespace, self.dest, values)


def add_flow(parser):
    parser.allow_abbrev = False
    parser.add_argument("--flow", action=UniqueValue, help="范围 ID 及已发生的授权事件，写操作必填，见 core/10-task-flow.md")


def complete(expected, results):
    """Compare the original item list to individual answers and verified operations."""
    def index(rows, result):
        items = {}
        if not isinstance(rows, list) or not rows:
            raise ValueError("缺少逐项清单")
        for row in rows:
            if (not isinstance(row, list) or len(row) != (3 if result else 2)
                    or any(not isinstance(s, str) or not s.strip() for s in row)
                    or row[0] in items):
                raise ValueError("条目重复或缺少结论、实测证据")
            items[row[0]] = row[1]
        return items

    tasks, actual = index(expected, False), index(results, True)
    if set(tasks) != set(actual):
        raise ValueError("漏项或超出范围：" + ", ".join(sorted(set(tasks) ^ set(actual))))
    for key, kind in tasks.items():
        if {"ask": "answered", "do": "verified"}.get(kind) != actual[key]:
            raise ValueError(f"{key} 未答复或未执行验证")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_flow(parser)
    parser.add_argument("--scope", action=UniqueValue)
    parser.add_argument("--require", action=UniqueValue, choices=State("").permissions())
    parser.add_argument("--expected", action=UniqueValue)
    parser.add_argument("--results", action=UniqueValue)
    args = parser.parse_args()
    try:
        if args.expected is not None or args.results is not None:
            if any(x is not None for x in (args.flow, args.scope, args.require)):
                parser.error("完整性与授权分开检查")
            complete(json.loads(args.expected or "null"), json.loads(args.results or "null"))
            print("已逐项核对结论和执行证据字段")
        else:
            if not args.scope or not args.require:
                parser.error("请指定 --scope 和 --require")
            state = require(args.flow, args.scope, args.require)
            print(json.dumps(state.permissions()))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
