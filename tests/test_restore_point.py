"""Exercise rollback only against disposable Git repositories."""

import hashlib
import os
import stat
import subprocess
import sys

if __package__:
    from .test_task_flow_project import CHECKER, ProjectFixture, RECORD
else:
    from test_task_flow_project import CHECKER, ProjectFixture, RECORD


RESTORE = CHECKER.with_name("task_restore_point.py")


class RestorePointTests(ProjectFixture):
    def setUp(self):
        super().setUp()
        self.repo = self.create_project("已有 改动")
        self.edited = self.repo / "scope.txt"
        self.added = self.repo / "新增 文件.txt"
        self.removed = self.repo / "old.bin"
        self.paths = [self.edited.name, self.added.name, self.removed.name]
        self.edited.write_bytes(b"prior unstaged content\n")
        self.edited.chmod(0o755)
        self.removed.write_bytes(b"\x00\xfforiginal")
        self.original = self.snapshot()

    def snapshot(self):
        def state(path):
            return (path.read_bytes(), stat.S_IMODE(path.stat().st_mode)) if path.exists() else None
        return [state(self.repo / path) for path in [*self.paths, ".git/index"]]

    def restore(self, *args, error=None):
        if args[0] in ("create", "record-write") or "--apply" in args:
            facts = f"{RECORD} adopt steps mode1 confirm ready" + (" recover" if "--apply" in args else "")
            args = ("--flow", facts, *args)
        result = subprocess.run(
            [sys.executable, "-B", str(RESTORE), "--repo", self.repo, "--record", RECORD, *args],
            cwd=self.root, env=self.env, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 1 if error else 0, result.stdout + result.stderr)
        if error:
            self.assertIn(error, result.stdout)
        return result.stdout

    def change(self):
        self.restore("create", "--", *self.paths)
        self.restore("verify", "--", *self.paths)
        self.edited.write_bytes(b"task edit\n")
        self.edited.chmod(0o644)
        self.added.write_bytes(b"new")
        self.removed.unlink()
        self.restore("record-write", "--", *self.paths)

    def assert_rollback_blocked(self, error):
        current = self.snapshot()
        self.restore("rollback", "--apply", error=error)
        self.assertEqual(self.snapshot(), current)

    def test_unapproved_create_and_apply_leave_state_untouched(self):
        base = [sys.executable, "-B", str(RESTORE), "--repo", self.repo, "--record", RECORD]
        facts = f"{RECORD} adopt steps carry1"
        for flags in ([], ["--flow", facts]):
            p = subprocess.run([*base, *flags, "create", "--", *self.paths], capture_output=True)
            self.assertEqual(p.returncode, 1)
            self.assertFalse((self.repo / ".git/task-restore-points" / RECORD).exists())
        self.change()
        before = self.snapshot()
        p = subprocess.run([*base, "--flow", facts + " confirm ready", "rollback", "--apply"],
                           capture_output=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn(b"rollback", p.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_only_exact_apply_can_execute_rollback(self):
        self.change()
        changed = self.snapshot()
        for option in ("--a", "--ap", "--app", "--appl", "--apply=1", "--applyx"):
            with self.subTest(option=option):
                result = subprocess.run(
                    [sys.executable, "-B", str(RESTORE), "--repo", self.repo, "--record", RECORD,
                     "rollback", option], cwd=self.root, env=self.env, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(self.snapshot(), changed)
        self.restore("rollback")
        self.assertEqual(self.snapshot(), changed)
        self.restore("rollback", "--apply")
        self.assertEqual(self.snapshot(), self.original)

    def test_preview_restore_and_repeat_keep_preexisting_edits_and_index(self):
        self.change()
        current = self.snapshot()
        self.restore("create", "--", *self.paths)  # Extending a point must not replace its baseline.
        self.restore("check-coverage", "--", *self.paths)
        self.assertIn("预演完成，涉及 3 条路径", self.restore("rollback"))
        self.assertEqual(self.snapshot(), current)
        self.restore("rollback", "--apply")
        self.assertEqual(self.snapshot(), self.original)
        self.assertIn("涉及 0 条路径", self.restore("rollback", "--apply"))
        self.assertEqual(self.snapshot(), self.original)
        self.restore("verify")
        self.restore("check-coverage", "--", *self.paths, error="预期不一致")

    def test_coverage_requires_every_path_and_registered_write(self):
        self.restore("create", "--", self.edited.name)
        self.restore("check-coverage", "--", self.edited.name, error="缺少本轮写入")
        self.restore("verify", "--", self.added.name, error="未覆盖路径")
        self.edited.write_bytes(b"unregistered")
        self.restore("verify", error="预期不一致")
        self.assert_rollback_blocked("已登记的写入结果不同")

    def test_conflicting_edit_keeps_all_paths(self):
        self.change()
        self.added.write_bytes(b"other task")
        self.restore("check-coverage", "--", *self.paths, error="预期不一致")
        self.assert_rollback_blocked("已登记的写入结果不同")

    def test_staged_task_passes_coverage_but_cannot_be_rolled_back(self):
        self.change()
        self.git(self.repo, "add", "--", self.edited.name)
        self.restore("verify")
        self.restore("check-coverage", "--", *self.paths)
        self.assert_rollback_blocked("暂存条目已变化")

    def test_branch_or_commit_change_invalidates_point(self):
        self.change()
        self.git(self.repo, "checkout", "-q", "-b", "other-branch")
        self.assert_rollback_blocked("基准不一致")
        self.git(self.repo, "checkout", "-q", "-")
        self.git(self.repo, "commit", "--allow-empty", "-m", "changed base")
        self.assert_rollback_blocked("基准不一致")

    def test_damaged_backup_blocks_every_restore(self):
        self.change()
        digest = hashlib.sha256(self.original[2][0]).hexdigest()
        backup = self.repo / ".git/task-restore-points" / RECORD / f"{digest}.blob"
        self.assertTrue(backup.is_file())
        backup.write_bytes(b"invalid")
        self.restore("verify", error="备份内容已损坏")
        self.assert_rollback_blocked("备份内容已损坏")

    def test_outside_paths_git_metadata_and_links_are_rejected(self):
        for path in ("../outside", ".git/config", "src/../scope.txt"):
            with self.subTest(path=path):
                self.restore("create", "--", path, error="仓库内的普通文件")
        if os.name != "nt":
            link = self.repo / "link"
            link.symlink_to(self.edited)
            self.restore("create", "--", link.name, error="普通文件")
        self.assertEqual(self.snapshot(), self.original)
