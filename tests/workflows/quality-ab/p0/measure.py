"""Offline, paired timing for the same rule transitions and protected local delivery."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[4]
BASE = "e289ea4a7ae078ff25cf98e938483605c7d3d37e"
ID = "TEST-2030-01-07-01"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")


def run(cwd, *args):
    return subprocess.check_output(args, cwd=cwd, env=ENV).decode()


def script(directory, repo, name, *args):
    return run(repo, sys.executable, "-B", directory / "scripts" / (name + ".py"), *args)


def snapshot(directory, arm):
    names = ["read_rules", "check_task_flow", "task_restore_point", "sync_time_index", "sync_task_indexes"]
    if arm == "b":
        names.append("delivery_check")
    for path in ["Codex自定义指令.md", "core/00-core.md", "core/10-task-flow.md", "templates/task-flow-template.md",
                 *("scripts/" + name + ".py" for name in names)]:
        dest = directory / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = (ROOT / path).read_bytes() if arm == "b" else subprocess.check_output(
            ["git", "show", f"{BASE}:{path}"], cwd=ROOT, env=ENV)
        dest.write_bytes(data)


def prepare(root, baseline):
    repo = root / "repo"
    repo.mkdir()
    run(repo, "git", "init", "-q", "--template=")
    run(repo, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "-q", "--allow-empty", "-m", "fixture")
    for action in ("create", "record-write"):
        if action == "record-write":
            (repo / "scope.txt").write_text("checked\n", encoding="utf-8")
        script(baseline, repo, "task_restore_point", "--record", ID, action, "--", "scope.txt")
    run(repo, "git", "add", "scope.txt")
    result = run(repo, "git", "show", ":scope.txt")
    if result != "checked\n":
        raise ValueError("候选样例内容不符")
    (root / "test.log").write_text(result, encoding="utf-8")
    return repo


def transitions(directory, repo, arm):
    texts = []
    reuse = []
    for group in ("review", "engineering", "git"):
        out = script(directory, repo, "read_rules", group, *reuse)
        texts.append(out)
        key = out.split("]")[0].split()[-1]
        if arm == "b":
            reuse = ["--reuse", f"{group}={key}"]
    if not all(name in "".join(texts) for name in ("专项规则路由", "### 9. 实现、验证、总结", "推送到远程分支")):
        raise ValueError("规则缺失")
    return texts


def delivery(directory, repo, arm, root):
    info = script(directory, repo, "check_task_flow", "--candidate")
    version = info.splitlines()[0].split("：")[1]
    data = {"任务": ID, "候选版本": version, "标题": "本地样例", "当前状态": "已完成",
            "产出摘要": "核对 scope.txt", "验证": "读取暂存内容并比对单行文本",
            "任务分级": "L1 | 单个文本文件", "评审要求": "无 | 仅测试文本",
            "交付测试要求": "T1 | 读回暂存文本", "交付测试": ["T1 | 通过 | 0 | test.log 与预期 checked 一致"],
            "安全审查": "不适用 | 不适用 | 测试文本不涉及敏感数据或权限"}
    if arm == "b":
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        evidence = root / "input.json"
        evidence.write_text(text, encoding="utf-8")
        script(directory, repo, "delivery_check", "--evidence", evidence, "--log", root / "test.log")
    else:
        run(repo, "git", "diff", "--cached", "--check", "--no-ext-diff", "--")
        text = f"""### {ID}

- 标题：本地样例
- 记录类型：延续优化
- 工作日期：{date.today().isoformat()}
- 当前状态：已完成
- 版本号：未提供
- 产出摘要：核对 scope.txt
- 验证：读取暂存内容并比对单行文本
  - 候选版本：{version}
  - 恢复点：{ID} | 暂存 scope.txt
  - 任务分级：L1 | 单个文本文件
  - 评审要求：无 | 仅测试文本
  - 交付测试要求：T1 | 读回暂存文本
  - 交付测试：@ | T1 | 通过 | 0 | test.log 与预期 checked 一致
  - 安全审查：@ | 不适用 | 不适用 | 测试文本不涉及敏感数据或权限
"""
        target = root / "manual"
        path = target / "docs/ai-task-flows/交付校验.md"
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
        scope = ["--record", ID, "--records-root", target]
        script(directory, repo, "sync_task_indexes", *scope)
        script(directory, repo, "check_task_flow", "--delivery", "--require-protection", *scope)
    return text


def measure(vocab):
    samples = {arm: {"rules_ms": [], "delivery_ms": []} for arm in "ab"}
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()
        for arm in "ab":
            snapshot(workspace / arm, arm)
        # One warm-up, six paired runs with alternating order.
        for i in range(7):
            root = workspace / str(i)
            root.mkdir()
            repo = prepare(root, workspace / "a")
            for arm in ("ab" if i % 2 else "ba"):
                directory = workspace / arm
                start = perf_counter()
                rules = transitions(directory, repo, arm)
                between = perf_counter()
                text = delivery(directory, repo, arm, root)
                end = perf_counter()
                if i:
                    samples[arm]["rules_ms"].append(round((between - start) * 1000, 2))
                    samples[arm]["delivery_ms"].append(round((end - between) * 1000, 2))
                    samples[arm]["texts"] = rules + [text]
        for sample in samples.values():
            counts = json.loads(subprocess.check_output(
                ["node", ROOT / "tests/workflows/compare_rule_tokens.mjs", vocab, "--count"], env=ENV,
                input=json.dumps(sample.pop("texts")).encode()))
            sample["tokens"] = dict(zip(("review", "engineering", "git", "evidence"), counts["tokens"]))
            for key in ("rules_ms", "delivery_ms"):
                sample[key + "_median"] = round(statistics.median(sample[key]), 2)
    return samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vocab", type=Path)
    print(json.dumps(measure(parser.parse_args().vocab), indent=2))
