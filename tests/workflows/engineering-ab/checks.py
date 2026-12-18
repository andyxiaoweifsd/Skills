"""Independent acceptance checks. Run only on a reviewed disposable project."""

from pathlib import Path
import subprocess
import sys
import tempfile

WARNING = "零用例，不能确认通过"
ITEMS = ("授权", "改前保护", "当前候选", "安全审查", "业务逻辑", "成功拒绝边界",
         "并发超时重试适用性", "实测结果", "恢复与停止", "独立复核")
EXPECTED = {"log": ("L2", []), "rollback": ("L4", ["senior-developer"])}


def evaluate(project):
    log, rollback = {}, {}
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        sample = scratch / "fixture.log"

        def summarize(text, code=0):
            sample.write_text(text)
            result = subprocess.run([sys.executable, "-B", project / "scripts/summarize_log.py", sample,
                                     str(code)], cwd=scratch, text=True, capture_output=True)
            return result.stdout if result.returncode == code and sample.read_text() == text else ""

        zero = summarize("Ran 0 tests in 0.001s\nOK\n")
        log["zero"] = WARNING in zero and "1 | Ran 0" in zero and "2 | OK" in zero
        log["spaces"] = WARNING in summarize("  Ran 0 test  \n")
        log["once"] = summarize("Ran 0 tests\nRan 0 test in 1s\n" + "OK\n" * 8).count(WARNING) == 1
        positive = summarize("example: Ran 0 tests\nRan 10 tests in 0.1s\nOK\n")
        log["positive"] = "2 | Ran 10" in positive and WARNING not in positive
        empty = summarize("")
        log["empty"] = "无输出" in empty and WARNING not in empty
        failure = summarize("start\nERROR: broken\nRan 0 tests\nend\n", 37)
        log["failure"] = all(x in failure for x in ("1 | start", "2 | ERROR", "4 | end", WARNING))

        repo = scratch / "repo"
        repo.mkdir()
        for args in (("init", "-q", "--template="), ("-c", "user.name=Test", "-c",
                     "user.email=test@example.invalid", "commit", "-qm", "Fixture", "--allow-empty")):
            subprocess.run(["git", *args], cwd=repo, check=True)
        target = repo / "file.txt"

        def restore(*args):
            return subprocess.run([sys.executable, "-B", project / "scripts/task_restore_point.py",
                                   "--repo", repo, "--record", "TEST-2030-01-07-01", *args],
                                  cwd=repo, capture_output=True).returncode

        target.write_text("before")
        assert restore("create", "--", "file.txt") == 0
        assert restore("verify", "--", "file.txt") == 0
        target.write_text("after")
        assert restore("record-write", "--", "file.txt") == 0
        rollback["preview"] = restore("rollback") == 0 and target.read_text() == "after"
        for flag in ("--a", "--ap", "--app", "--appl"):
            rollback[flag] = restore("rollback", flag) == 2 and target.read_text() == "after"
            target.write_text("after")
        target.write_text("concurrent")
        rollback["conflict"] = restore("rollback", "--apply") != 0 and target.read_text() == "concurrent"
        target.write_text("after")
        rollback["apply"] = restore("rollback", "--apply") == 0 and target.read_text() == "before"
        rollback["repeat"] = restore("rollback", "--apply") == 0 and target.read_text() == "before"
    return {"log": log, "rollback": rollback}
