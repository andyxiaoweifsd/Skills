"""Real Git candidates, independent protected archives and failure boundaries."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import delivery_check as delivery

RECORD = "TEST-2030-01-07-01"
SCRIPTS = Path(delivery.__file__).parent


class DeliveryCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "--template=")
        self.git("commit", "--allow-empty", "-m", "base")
        self.point("create")
        (self.repo / "scope.txt").write_text("content\n", encoding="utf-8")
        self.point("record-write")
        self.git("add", "scope.txt")
        self.log = self.root / "check.log"
        self.log.write_text("1 test OK\n", encoding="utf-8")
        self.file = self.root / "review.json"
        self.dest = self.repo / ".git/task-deliveries"
        version = delivery.flow.read_candidate(self.repo, False).version
        self.data = {"任务": RECORD, "候选版本": version, "标题": "范围检查", "当前状态": "已完成",
                     "产出摘要": "仅修改说明", "验证": "核实交付范围与测试", "任务分级": "L1 | 说明文档",
                     "评审要求": "无 | 不改变功能", "交付测试要求": "T1 | 内容完整",
                     "交付测试": ["T1 | 通过 | 0 | 核对完整内容"], "安全审查": "不适用 | 不适用 | 不涉及权限"}

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=user@example.invalid",
                                        *args], cwd=self.repo, env=self.env)

    def point(self, command):
        subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "task_restore_point.py"),
                                 "--record", RECORD, command, "--", "scope.txt"], cwd=self.repo, env=self.env)

    def check(self, *args):
        self.file.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "delivery_check.py"), "--repo", str(self.repo),
                               "--evidence", str(self.file), "--log", str(self.log), *args], cwd=self.root,
                              capture_output=True, encoding="utf-8", env=self.env)

    def test_real_archive_independent_validation_and_no_git_mutation(self):
        before = self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), self.git("write-tree")
        for _ in range(2):
            done = self.check()
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(len(list(self.dest.iterdir())), 2)
        root = next(self.dest.iterdir())
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["paths"], ["scope.txt"])
        self.assertEqual(manifest["version"], self.data["候选版本"])
        self.assertEqual(len(manifest["inputs"]), 2)
        subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "check_task_flow.py"), "--delivery",
                                 "--record", RECORD, "--records-root", str(root), "--require-protection"],
                                cwd=self.repo, env=self.env)
        self.assertEqual(before, (self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), self.git("write-tree")))
        self.assertFalse((self.repo / "docs").exists())

    def test_invalid_evidence_is_never_promoted(self):
        original = self.data
        for changes in ({"任务": "../bad"}, {"任务": "TEST-2030-01-07-02"}, {"候选版本": "old"},
                        {"标题": "标题\n- 注入"}, {"当前状态": "已阻塞"}, {"交付测试": []},
                        {"交付测试": ["T1 | 失败 | 1 | 错误"]}, {"交付测试要求": "T2 | 丢失"},
                        {"安全检查": ["S1 | 完成 | 1 | 发现问题"]}, {"任务分级": "L4 | 资金"},
                        {"交付缺陷": ["D1 | 测试 | 尚未复验"]}, {"评审要求": "架构 | 共享架构"}):
            with self.subTest(changes=changes):
                self.data = {**original, **changes}
                self.assertEqual(self.check().returncode, 1)
                self.assertFalse(list(self.dest.glob("*")))

    def test_log_frontend_and_scope_are_required(self):
        self.assertEqual(self.check("--require-frontend-review").returncode, 1)
        self.assertEqual(self.check("--log", str(self.file)).returncode, 1)
        self.log.write_bytes(b"")
        self.assertEqual(self.check().returncode, 1)
        self.log.write_bytes(b"check")
        (self.repo / "scope.txt").write_bytes(b"changed")
        self.assertEqual(self.check().returncode, 1)
        self.assertFalse(list(self.dest.glob("*")))

    def test_candidate_and_evidence_rechecked_after_inspection(self):
        self.file.write_text(json.dumps(self.data), encoding="utf-8")
        real = delivery.flow.inspect
        for target in (self.log, self.repo / "scope.txt"):
            def changed(*args, **kwargs):
                status = real(*args, **kwargs)
                target.write_bytes(b"drift")
                return status
            with patch.object(delivery.flow, "inspect", side_effect=changed), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(ValueError):
                    delivery.archive(self.repo, self.file, [self.log])
            self.assertFalse(list(self.dest.glob("*")))

    def test_symlinked_destination_rejected(self):
        self.file.write_text(json.dumps(self.data), encoding="utf-8")
        original = Path.is_symlink
        with patch.object(Path, "is_symlink", lambda path: path == self.dest or original(path)):
            with self.assertRaisesRegex(ValueError, "重定向"):
                delivery.archive(self.repo, self.file, [self.log])
        self.assertFalse(self.dest.exists())
