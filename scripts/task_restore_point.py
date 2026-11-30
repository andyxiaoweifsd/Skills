"""Capture and restore only the working-tree paths owned by a task."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


MISSING = {"type": "missing"}
DIGEST = re.compile(r"[a-f0-9]{64}")


def git(repository, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-C", str(repository), *args],
        capture_output=True,
    )
    if result.returncode:
        raise ValueError(os.fsdecode(result.stderr).strip() or f"Git 命令失败：{args[0]}")
    return result.stdout


def git_text(repository, *args):
    return os.fsdecode(git(repository, *args)).rstrip("\n")


def context(repository):
    return {
        "repository": str(repository),
        "base": git_text(repository, "rev-parse", "--verify", "HEAD"),
        "branch": git_text(repository, "rev-parse", "--symbolic-full-name", "HEAD"),
    }


def target_path(repository, name):
    parts = name.split("/")
    if any(part in {"", ".", ".."} or part.casefold() == ".git" for part in parts):
        raise ValueError(f"必须提供仓库内的普通文件路径：{name}")
    target = repository / name
    parent = target.parent
    while parent != repository:
        try:
            mode = parent.lstat().st_mode
        except FileNotFoundError:
            mode = None
        if mode is not None and not stat.S_ISDIR(mode):
            raise ValueError(f"父路径不是普通目录，无法安全处理：{name}")
        parent = parent.parent
    return target


def read_state(path):
    try:
        initial = path.lstat()
    except FileNotFoundError:
        return MISSING, None
    if not stat.S_ISREG(initial.st_mode) or initial.st_nlink != 1:
        raise ValueError(f"首期恢复点仅处理普通文件：{path}")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        opened = os.fstat(handle.fileno())
        if (initial.st_dev, initial.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError(f"读取时文件已变化：{path}")
        data = handle.read()
        final = os.fstat(handle.fileno())
    if (opened.st_ctime_ns, opened.st_size) != (final.st_ctime_ns, final.st_size) or path.lstat() != final:
        raise ValueError(f"读取时文件已变化：{path}")
    state = {"type": "file", "sha256": hashlib.sha256(data).hexdigest(),
             "mode": stat.S_IMODE(final.st_mode)}
    return state, data


def index_entry(repository, name):
    raw = git(repository, "ls-files", "--stage", "-z", "--", name)
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, _, stage = metadata.split()
        if os.fsdecode(path) != name or stage != b"0" or mode not in {b"100644", b"100755"}:
            raise ValueError(f"路径存在非普通或未合并的暂存条目：{name}")
    return raw.hex()


def index_allows_task_write(repository, name, entry):
    staged = index_entry(repository, name)
    if staged == entry["index"]:
        return True
    previous = entry["after"]
    if previous is None:
        return False
    if previous == MISSING:
        return not staged
    if not staged:
        return False
    metadata = bytes.fromhex(staged).split(b"\t", 1)[0]
    mode, object_id, _ = metadata.split()
    expected_mode = b"100755" if previous["mode"] & stat.S_IXUSR else b"100644"
    if mode != expected_mode:
        return False
    data = git(repository, "cat-file", "blob", object_id.decode("ascii"))
    return hashlib.sha256(data).hexdigest() == previous["sha256"]


def atomic_write(path, data, mode=0o600, before_replace=None):
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".task-restore-", delete=False) as handle:
            temporary = Path(handle.name)
            os.fchmod(handle.fileno(), mode)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if before_replace is not None:
            before_replace()
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def point_lock(point):
    with (point / "lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def save(point, manifest):
    data = json.dumps(manifest, indent=2, ensure_ascii=True).encode() + b"\n"
    atomic_write(point / "manifest.json", data)


def load(point, repository, record):
    manifest = json.loads((point / "manifest.json").read_bytes())
    if (manifest.get("format") != 1 or manifest.get("record") != record
            or manifest.get("context") != context(repository)):
        raise ValueError("恢复点与当前记录、工作树或 Git 基准不一致")
    return manifest


def check_context(repository, manifest):
    if manifest["context"] != context(repository):
        raise ValueError("Git 基准或分支已变化，已停止操作")


def read_backup(point, state):
    if state == MISSING:
        return None
    digest = state["sha256"]
    if not DIGEST.fullmatch(digest):
        raise ValueError("恢复点的内容校验值无效")
    data = (point / f"{digest}.blob").read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("恢复点的备份内容已损坏")
    return data


def require_path(entries, name):
    if name not in entries:
        raise ValueError(f"恢复点未覆盖路径：{name}")
    return entries[name]


def create(point, repository, record, names):
    if (point / "manifest.json").is_file():
        manifest = load(point, repository, record)
    else:
        manifest = {"format": 1, "record": record, "context": context(repository), "paths": {}}
    entries = manifest["paths"]
    for name in names:
        target = target_path(repository, name)
        if name in entries:
            read_backup(point, entries[name]["before"])
            continue
        staged = index_entry(repository, name)
        state, data = read_state(target)
        if staged != index_entry(repository, name):
            raise ValueError(f"备份期间暂存条目已变化：{name}")
        if data is not None:
            atomic_write(point / f"{state['sha256']}.blob", data)
        entries[name] = {"before": state, "after": None, "index": staged}
    check_context(repository, manifest)
    save(point, manifest)
    print(f"恢复点 {record} 已建立，覆盖 {len(entries)} 条路径。")


def verify(point, repository, manifest, names, coverage=False):
    entries = manifest["paths"]
    for name in names or entries:
        entry = require_path(entries, name)
        read_backup(point, entry["before"])
        current, _ = read_state(target_path(repository, name))
        if coverage:
            # Final staging may legitimately differ from the saved index.
            expected = entry["after"]
            if expected is None:
                raise ValueError(f"缺少本轮写入后的状态：{name}")
        else:
            expected = entry["after"] if entry["after"] is not None else entry["before"]
            if not index_allows_task_write(repository, name, entry):
                raise ValueError(f"暂存条目已变化：{name}")
        if current != expected and (coverage or current != entry["before"]):
            raise ValueError(f"路径内容与恢复点预期不一致：{name}")
    check_context(repository, manifest)
    print("恢复点及路径校验通过。")


def record_write(point, repository, manifest, names):
    for name in names:
        entry = require_path(manifest["paths"], name)
        read_backup(point, entry["before"])
        if not index_allows_task_write(repository, name, entry):
            raise ValueError(f"暂存条目已变化，未登记写入：{name}")
        entry["after"], _ = read_state(target_path(repository, name))
    check_context(repository, manifest)
    save(point, manifest)
    print(f"已登记 {len(names)} 条路径的本轮写入结果。")


def rollback(point, repository, manifest, apply):
    plan = []
    conflicts = []
    for name, entry in manifest["paths"].items():
        try:
            target = target_path(repository, name)
            data = read_backup(point, entry["before"])
            current, _ = read_state(target)
            if index_entry(repository, name) != entry["index"]:
                raise ValueError("暂存条目已变化")
            if current == entry["before"]:
                continue
            if current != entry["after"]:
                raise ValueError("当前内容与本轮已登记的写入结果不同")
            if data is not None and not target.parent.is_dir():
                raise ValueError("原文件的父目录已不存在")
            plan.append((name, entry, data))
        except (OSError, ValueError) as error:
            conflicts.append(f"{name}：{error}")
    if conflicts:
        raise ValueError("回滚已停止，保留当前内容\n" + "\n".join(conflicts))

    check_context(repository, manifest)
    for name, entry, data in plan:
        print(f"{'移除本轮新文件' if data is None else '恢复改前内容'}：{name}")
        if not apply:
            continue
        target = target_path(repository, name)

        def recheck():
            check_context(repository, manifest)
            if (index_entry(repository, name) != entry["index"]
                    or read_state(target_path(repository, name))[0] != entry["after"]):
                raise ValueError(f"回滚期间路径已变化，已停止：{name}")

        if data is None:
            recheck()
            target.unlink()
        else:
            atomic_write(target, data, entry["before"]["mode"], before_replace=recheck)
    print(f"{'回滚' if apply else '预演'}完成，涉及 {len(plan)} 条路径。")


def main():
    parser = argparse.ArgumentParser(description="建立任务恢复点或按路径回滚工作区")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="项目 Git 仓库")
    parser.add_argument("--record", required=True, help="任务记录 ID")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "record-write", "check-coverage", "verify"):
        command = commands.add_parser(name)
        command.add_argument("paths", nargs="*" if name == "verify" else "+")
    commands.add_parser("rollback").add_argument("--apply", action="store_true", help="执行已授权的回滚")
    options = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", options.record):
        parser.error("记录 ID 格式无效")

    try:
        repository = Path(git_text(options.repo, "rev-parse", "--show-toplevel")).resolve()
        git_dir = Path(git_text(repository, "rev-parse", "--absolute-git-dir")).resolve()
        point = git_dir / "task-restore-points" / options.record
        if options.command == "create":
            point.mkdir(mode=0o700, parents=True, exist_ok=True)
            with point_lock(point):
                create(point, repository, options.record, options.paths)
        elif not (point / "manifest.json").is_file():
            raise ValueError(f"找不到恢复点：{options.record}")
        elif options.command == "record-write":
            with point_lock(point):
                record_write(point, repository, load(point, repository, options.record), options.paths)
        elif options.command == "rollback" and options.apply:
            with point_lock(point):
                rollback(point, repository, load(point, repository, options.record), apply=True)
        else:
            manifest = load(point, repository, options.record)
            if options.command == "rollback":
                rollback(point, repository, manifest, apply=False)
            else:
                verify(point, repository, manifest, options.paths, coverage=options.command == "check-coverage")
    except (OSError, ValueError) as error:
        print(f"恢复点检查失败：{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
