"""Capture and restore only the working-tree paths owned by a task."""

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import NamedTemporaryFile


if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from . import task_gate
else:
    import task_gate

WINDOWS = os.name == "nt"
if WINDOWS:
    import ctypes
    import msvcrt
    from ctypes import wintypes
else:
    import fcntl

MISSING = {"type": "missing"}
DIGEST = re.compile(r"[a-f0-9]{64}")
WINDOWS_INVALID_CHARS = re.compile(r'[\\<>:"|?*\x00-\x1f]')
WINDOWS_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³])", re.IGNORECASE)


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
    if WINDOWS and any(WINDOWS_INVALID_CHARS.search(part) or part.endswith((".", " "))
                       or WINDOWS_DEVICE.fullmatch(part.partition(".")[0].rstrip()) for part in parts):
        raise ValueError(f"Windows 路径包含保留名称或无效字符：{name}")
    parent = repository
    for part in parts[:-1]:
        parent /= part
        try:
            info = parent.lstat()
        except FileNotFoundError:
            break
        if not stat.S_ISDIR(info.st_mode) or is_reparse_point(info):
            raise ValueError(f"父路径不是普通目录，无法安全处理：{name}")
    target = repository.joinpath(*parts)
    if WINDOWS:
        resolved = target.resolve()
        if not resolved.is_relative_to(repository) or resolved.relative_to(repository).as_posix() != name:
            raise ValueError(f"请使用文件在 Git 工作区中的实际路径和大小写：{name}")
    return target


def is_reparse_point(info):
    return bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def open_windows_handle(path, access, sharing=0x7):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create_file.restype = wintypes.HANDLE

    open_existing = 3
    open_reparse_point = 0x00200000
    handle = create_file(str(path), access, sharing, None,
                         open_existing, open_reparse_point, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def close_windows_handle(handle):
    close_handle = ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL
    close_handle(handle)


def open_readonly(path):
    if not WINDOWS:
        return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)

    generic_read = 0x80000000
    handle = open_windows_handle(path, generic_read)
    try:
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
    except OSError:
        close_windows_handle(handle)
        raise


def set_windows_file_info(handle, info_class, info):
    set_info = ctypes.WinDLL("kernel32", use_last_error=True).SetFileInformationByHandle
    set_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    set_info.restype = wintypes.BOOL
    if not set_info(handle, info_class, ctypes.byref(info), ctypes.sizeof(info)):
        raise ctypes.WinError(ctypes.get_last_error())


def replace_windows_readonly(source, target):
    class FileRenameInfo(ctypes.Structure):
        _fields_ = [("flags", ctypes.c_uint32), ("root_directory", wintypes.HANDLE),
                    ("name_length", ctypes.c_uint32), ("name", ctypes.c_uint16 * 1)]

    file_rename_info_ex = 22
    replace_if_exists = 0x01
    ignore_readonly = 0x40
    name_bytes = str(target).encode("utf-16-le", errors="surrogatepass")
    buffer = ctypes.create_string_buffer(ctypes.sizeof(FileRenameInfo) + len(name_bytes))
    info = FileRenameInfo.from_buffer(buffer)
    info.flags = replace_if_exists | ignore_readonly
    info.name_length = len(name_bytes)
    ctypes.memmove(ctypes.addressof(info) + FileRenameInfo.name.offset, name_bytes, len(name_bytes))

    delete_access = 0x00010000
    handle = open_windows_handle(source, delete_access)
    try:
        set_windows_file_info(handle, file_rename_info_ex, buffer)
    finally:
        close_windows_handle(handle)


def unlink_windows_readonly(path, recheck):
    file_disposition_info_ex = 21
    delete_file = 0x01
    ignore_readonly = 0x10
    delete_access = 0x00010000
    write_attributes = 0x0100
    share_read = 0x01
    handle = open_windows_handle(path, delete_access | write_attributes, sharing=share_read)
    try:
        # Keep the verified file open without sharing write or delete access.
        recheck()
        set_windows_file_info(handle, file_disposition_info_ex, ctypes.c_uint32(delete_file | ignore_readonly))
    finally:
        close_windows_handle(handle)


def file_identity(info):
    return info.st_dev, info.st_ino


def file_revision(info):
    return file_identity(info), info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def read_state(path):
    try:
        initial = path.lstat()
    except FileNotFoundError:
        return MISSING, None
    if not stat.S_ISREG(initial.st_mode) or initial.st_nlink != 1 or is_reparse_point(initial):
        raise ValueError(f"首期恢复点仅处理普通文件：{path}")
    with os.fdopen(open_readonly(path), "rb") as handle:
        opened = os.fstat(handle.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or is_reparse_point(opened)
                or (WINDOWS and not opened.st_ino) or file_identity(initial) != file_identity(opened)):
            raise ValueError(f"读取时文件已变化：{path}")
        data = handle.read()
        final = os.fstat(handle.fileno())
        current = path.lstat()
    # Windows may report different mode bits and ctime for a path and an open descriptor.
    if (file_revision(initial) != file_revision(current) or is_reparse_point(current)
            or file_revision(opened) != file_revision(final)
            or (current.st_size, current.st_mtime_ns) != (final.st_size, final.st_mtime_ns)):
        raise ValueError(f"读取时文件已变化：{path}")
    state = {"type": "file", "sha256": hashlib.sha256(data).hexdigest(),
             "mode": stat.S_IMODE(current.st_mode)}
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
    if WINDOWS:
        # Windows file attributes do not represent the executable bit in Git's index.
        expected_mode = bytes.fromhex(entry["index"])[:6] or b"100644"
    if mode != expected_mode:
        return False
    data = git(repository, "cat-file", "blob", object_id.decode("ascii"))
    return hashlib.sha256(data).hexdigest() == previous["sha256"]


def atomic_write(path, data, mode=0o600, before_replace=None, replace=os.replace):
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".task-restore-", delete=False) as handle:
            temporary = Path(handle.name)
            if not WINDOWS:
                os.fchmod(handle.fileno(), mode)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if WINDOWS:
            temporary.chmod(mode)
        if before_replace is not None:
            before_replace()
        replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            if WINDOWS and not mode & stat.S_IWRITE:
                with suppress(FileNotFoundError):
                    temporary.chmod(stat.S_IWRITE)
            temporary.unlink(missing_ok=True)


@contextmanager
def point_lock(point):
    with (point / "lock").open("a+b") as handle:
        if WINDOWS:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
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

        after = entry["after"]
        readonly = WINDOWS and after != MISSING and not after["mode"] & stat.S_IWRITE
        if data is None and readonly:
            unlink_windows_readonly(target, recheck)
        elif data is None:
            recheck()
            target.unlink()
        else:
            replace = replace_windows_readonly if readonly else os.replace
            atomic_write(target, data, entry["before"]["mode"], before_replace=recheck, replace=replace)
    print(f"{'回滚' if apply else '预演'}完成，涉及 {len(plan)} 条路径。")


def main():
    parser = argparse.ArgumentParser(description="建立任务恢复点或按路径回滚工作区")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="项目 Git 仓库")
    parser.add_argument("--record", action=task_gate.UniqueValue, required=True, help="任务记录 ID")
    task_gate.add_flow(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "record-write", "check-coverage", "verify"):
        command = commands.add_parser(name)
        command.add_argument("paths", nargs="*" if name == "verify" else "+")
    rollback_parser = commands.add_parser("rollback", allow_abbrev=False)
    rollback_parser.add_argument("--apply", action="store_true", help="执行已授权的回滚")
    options = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", options.record):
        parser.error("记录 ID 格式无效")
    if WINDOWS and hasattr(options, "paths"):
        options.paths = [name.replace("\\", "/") for name in options.paths]

    try:
        repository = Path(git_text(options.repo, "rev-parse", "--show-toplevel")).resolve()
        git_dir = Path(git_text(repository, "rev-parse", "--absolute-git-dir")).resolve()
        point = git_dir / "task-restore-points" / options.record
        if options.command in ("create", "record-write"):
            task_gate.require(options.flow, options.record, "protect" if options.command == "create" else "code")
        elif options.command == "rollback" and options.apply:
            task_gate.require(options.flow, options.record, "rollback")
        if options.command == "create":
            point.mkdir(mode=0o700, parents=True, exist_ok=True)
            with point_lock(point):
                fresh = not (point / "manifest.json").is_file()
                create(point, repository, options.record, options.paths)
            if fresh:
                try:
                    if __package__:
                        from . import task_metrics
                    else:
                        import task_metrics
                    task_metrics.capture(repository, repository, options.record, options.flow)
                except Exception:
                    print("已跳过本地统计，恢复点结果不变。", file=sys.stderr)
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
