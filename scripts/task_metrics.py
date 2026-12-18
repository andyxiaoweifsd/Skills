"""Local stability measurements for Skills and explicitly authorized checkouts."""

import argparse
from contextlib import contextmanager
from datetime import date, timedelta
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile

if __package__:
    from . import check_task_flow as flow, task_gate
else:
    import check_task_flow as flow
    import task_gate


ROOT = Path(__file__).resolve().parents[1]
DEFS = ROOT / "tests/workflows/stability"
HOME = Path.home() / ".codex"
STORE = HOME / "task-metrics"
CONFIG = STORE / "settings.json"
DATA = STORE / "samples.json"
RULES = ("Codex自定义指令.md", "core/00-core.md", "core/05-rule-router.md", "core/10-task-flow.md",
         "templates/task-flow-template.md", "scripts/task_gate.py", "scripts/risk_checklist.py")
RECORD = re.compile(r"(?:[A-Za-z][\w-]*-)?(\d{4}-\d{2}-\d{2})-\d+")


def require(ok):
    if not ok:
        raise ValueError("invalid measurement boundary")


def digest(key, text):
    return hmac.new(bytes.fromhex(key), text.encode(), sha256).hexdigest()


def binding(key, root=None):
    root = ROOT if root is None else root
    git = root / ".git"
    require(root.resolve(strict=True) == root and not STORE.is_relative_to(root))
    meta = git.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.getuid())
    return digest(key, f"{root}:{meta.st_dev}:{meta.st_ino}")


def regular(meta):
    require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_uid == os.getuid()
            and stat.S_IMODE(meta.st_mode) == 0o600)


def read(path):
    regular(path.lstat())
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        regular(os.fstat(f.fileno()))
        return json.load(f)


def replace(path, obj):
    if os.path.lexists(path):
        regular(path.lstat())
    with tempfile.NamedTemporaryFile(mode="w", dir=STORE, delete=False) as tmp:
        name = Path(tmp.name)
        try:
            regular(os.fstat(tmp.fileno()))
            json.dump(obj, tmp, sort_keys=True, separators=(",", ":"), allow_nan=False)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(name, path)
        finally:
            name.unlink(missing_ok=True)


@contextmanager
def locked(enable=False):
    import fcntl

    require(HOME.resolve() == HOME and HOME.stat().st_uid == os.getuid()
            and not HOME.stat().st_mode & 0o022 and not STORE.is_relative_to(ROOT))
    if enable:
        STORE.mkdir(mode=0o700, exist_ok=True)
    meta = STORE.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.getuid()
            and stat.S_IMODE(meta.st_mode) == 0o700)
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(STORE / "lock", flags | (os.O_CREAT if enable else 0), 0o600), "rb+") as f:
        regular(os.fstat(f.fileno()))
        import time
        for attempt in range(21):
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if attempt == 20:
                    raise
                time.sleep(0.025)
        if enable and not os.path.lexists(CONFIG):
            require(not os.path.lexists(DATA))
            key = secrets.token_hex(32)
            cfg = dict(schema=1, enabled=False, key=key, checkout=binding(key))
        else:
            cfg = read(CONFIG)
            require(cfg["schema"] == 1 and type(cfg["enabled"]) is bool
                    and re.fullmatch("[0-9a-f]{64}", cfg["key"])
                    and hmac.compare_digest(cfg["checkout"], binding(cfg["key"])))
        yield cfg


def canonical(rows):
    return json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False)


def projects(key):
    """A missing registry means only the original Skills checkout is authorized."""
    path = STORE / "projects.json"
    if not os.path.lexists(path):
        return {}
    doc = read(path)
    entries = doc["projects"]
    require(isinstance(entries, dict) and hmac.compare_digest(
        doc["mac"], digest(key, "projects:" + canonical(entries))))
    require(all(re.fullmatch("[0-9a-f]{64}", value)
                for pair in entries.items() for value in pair))
    return entries


def check_checkout(root):
    require(not any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")))
    top = subprocess.check_output(["git", "--no-optional-locks", "rev-parse", "--show-toplevel"],
                                  cwd=root, timeout=3, stderr=subprocess.DEVNULL)
    require(Path(os.fsdecode(top).rstrip("\n")) == root)


def edit_projects(key, paths, add):
    """Change a batch under the store lock. Persist neither repository names nor paths."""
    entries = projects(key)
    for path in paths:
        root = path.absolute()
        require(root != ROOT and root.resolve() == root)
        location = digest(key, "path:" + str(root))
        if add:
            tag = binding(key, root)
            check_checkout(root)
            require(location not in entries or entries[location] == tag)
            entries[location] = tag
        else:
            entries.pop(location)
    replace(STORE / "projects.json", {
        "projects": entries, "mac": digest(key, "projects:" + canonical(entries))})
    return {"additional_projects": len(entries)}


class UnregisteredProject(ValueError):
    """Expected when shared scripts operate outside the local allowlist."""


def project_tag(key, root):
    """Keep the existing storage and keys for Skills, verify each external checkout."""
    if root == ROOT:
        return None
    tag = projects(key).get(digest(key, "path:" + str(root)))
    if not tag:
        raise UnregisteredProject
    require(hmac.compare_digest(tag, binding(key, root)))
    check_checkout(root)
    return tag


def record_key(key, tag, scope):
    return digest(key, ("project:" + tag + ":" if tag else "") + "record:" + scope)


def samples(key):
    if not os.path.lexists(DATA):
        return {}
    doc = read(DATA)
    require(hmac.compare_digest(doc["mac"], digest(key, canonical(doc["tasks"]))))
    return doc["tasks"]


def save(key, rows):
    replace(DATA, {"tasks": rows, "mac": digest(key, canonical(rows))})


def baseline():
    base = json.loads((DEFS / "baseline.json").read_bytes())
    require(base["schema"] == 1 and re.fullmatch("[0-9a-f]{40}", base["commit"]))
    return base


def version():
    require(not any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")))
    head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], timeout=3,
                                   stderr=subprocess.DEVNULL, cwd=ROOT).decode().strip()
    require(re.fullmatch("[0-9a-f]{40}", head))
    rules = sha256()
    for name in RULES:
        path = ROOT / name
        require(path.resolve() == path and path.is_file())
        rules.update(sha256(path.read_bytes()).digest())
    return head, rules.hexdigest()


def evidence(record):
    """Read only structured declarations for this record. Never store the source."""
    if __package__:
        from . import risk_checklist as risk
    else:
        import risk_checklist as risk
    done = record.value("当前状态") in {"已完成", "已闭环"}
    out = dict(done=done, level=None, tests=None, checklist=None)
    versions = set()
    for _, line in record.fields.get("验证", ()):
        field = flow.FIELD.fullmatch(line)
        if field and field[1] in flow.VERSIONED_ROWS | {flow.CANDIDATE_FIELD}:
            value = field[2].partition("|")[0].strip()
            if re.fullmatch(r"sha256:[a-f0-9]{64}", value):
                versions.add(value)
    if len(versions) != 1:
        return out
    errors = []
    rows = flow.delivery_rows(record, flow.Candidate(ROOT, versions.pop(), (), False),
                              lambda *args: errors.append(True))
    if errors:
        return out
    out["level"] = next(iter(rows["任务分级"]), None)
    required = next(iter(rows["交付测试要求"]), "无")
    if required != "无":
        ids = re.split(r"\s*[,，]\s*", required)
        if len(set(ids)) == len(ids) and all(re.fullmatch(r"[\w.-]+", k) and k != "无" for k in ids):
            passed = {k for k, (_, (state, code, _)) in rows["交付测试"].items()
                      if state == "通过" and code in ("0", "人工")}
            out["tests"] = [len(passed.intersection(ids)), len(ids)]
    if out["level"] == "L4" and rows["高风险范围"]:
        items = next(iter(rows["高风险范围"]))
        try:
            expected = risk.evidence_keys(risk.requirements(items))
        except ValueError:
            return out
        seen = set()
        for key in expected:
            if key in rows["高风险明细"]:
                _, (state, proof) = rows["高风险明细"][key]
                if state == "通过" and not flow.missing_risk_evidence(proof):
                    seen.add(flow.risk_text(proof))
        out["checklist"] = [len(seen), len(expected)]
    return out


def in_scope(project, records_root, scope):
    return (os.name == "posix" and os.getenv("SKILLS_TASK_METRICS") != "0"
            and project == records_root and Path.cwd() in (ROOT, project) and RECORD.fullmatch(scope)
            and os.getenv("CODEX_THREAD_ID") and os.path.lexists(CONFIG))


def capture(project, records_root, scope, facts, record=None, *, new=False):
    """Only called by write CLIs after their own successful authorization and I/O."""
    if not in_scope(project, records_root, scope):
        return
    state = task_gate.require(facts, scope, "record" if record else "protect")
    if state.route not in ("adopt", "engineering") or state.mode not in ("1", "2"):
        return
    if record:
        carrier = flow.PRIVATE if state.mode == "1" else flow.PUBLIC
        require(record.record_id == scope and carrier in record.path.parents)
    thread = os.getenv("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", thread):
        return
    with locked() as cfg:
        if not cfg["enabled"]:
            return
        key = cfg["key"]
        try:
            tag = project_tag(key, project)
        except UnregisteredProject:
            return
        task_id = record_key(key, tag, scope)
        tasks = samples(key)
        old = tasks.get(task_id)
        today = date.today().isoformat()
        if not old and ((record and not new) or RECORD.fullmatch(scope)[1] != today):
            return
        if old and not record:
            return
        if record:
            # A protection-only placeholder never exempts a backfill from eligibility.
            if record.value("记录类型") not in flow.TYPES - {"补录"}:
                return
            if record.work_dates()[0].isoformat() != (old["day"] if old else today):
                return
        if __package__:
            from . import task_metrics_usage as usage
        else:
            import task_metrics_usage as usage
        turn, model, effort, costs = usage.snapshot(project, thread, HOME)
        token = digest(key, "turn:" + thread + ":" + turn)
        head, rules = version()
        row = old or dict(schema=1, day=today, turn=token, baseline=baseline()["commit"],
                          head=head, rules_hash=rules, model=model, effort=effort, mode=state.mode,
                          recorded=False, done=False, level=None, tests=None, checklist=None, audit={})
        if tag:
            require(not old or row.get("project") == tag)
            row["project"] = tag
        if record:
            row.update(evidence(record), recorded=True)
        # Keep progress across turns, but never attribute a shared or multi-turn bill.
        if row["turn"] != token:
            row["multi_turn"] = True
        if (row["head"], row["rules_hash"], row["model"], row["effort"]) != (head, rules, model, effort):
            row["mixed_version"] = True
        for other, prior in tasks.items():
            if other != task_id and token in (prior["turn"], prior.get("latest_turn")):
                prior["partial"] = None
                prior["shared"] = row["shared"] = True
        row["latest_turn"] = token
        row["partial"] = None if any(row.get(k) for k in ("multi_turn", "mixed_version", "shared")) else costs
        tasks[task_id] = row
        save(key, tasks)


def definitions():
    spec = json.loads((DEFS / "metrics-schema.json").read_bytes())
    require(spec["schema"] == 1)
    return spec


def audit(key, rows, scope, pairs, tag=None):
    row = rows[record_key(key, tag, scope)]
    require(row.get("project") == tag)
    names = set()
    for pair in pairs:
        match = re.fullmatch(r"([a-z_]+)=(\d{1,7})/([1-9]\d{0,6})", pair)
        require(match and match[1] in definitions()["audit"] and match[1] not in names)
        name, correct, total = match[1], int(match[2]), int(match[3])
        require(correct <= total and (total == 1 or name not in {"first_pass", "rework", "deviation", "defect"}))
        names.add(name)
        row["audit"][name] = [correct, total]
    save(key, rows)


def report(rows, spec):
    pending = sum(not r["recorded"] for r in rows)
    rows = [r for r in rows if r["recorded"]]
    result = {"tasks": len(rows), "pending_protection": pending,
              "recorded_done": sum(r["done"] for r in rows), "metrics": {}, "partial": {}}
    for name, (_, target) in {**spec["automatic"], **spec["audit"]}.items():
        eligible = [r for r in rows if name not in ("high_risk", "checklist")
                    or r["level"] in (None, "L4") or name in r["audit"]]
        pairs = [v for r in eligible if (v := (r if name in spec["automatic"] else r["audit"]).get(name))]
        n, d = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
        passed = None if not d or target is None else (n == 0 if target == 0 else n * 100 >= target * d)
        result["metrics"][name] = dict(count=n if d else None, denominator=d,
                                      missing=len(eligible) - len(pairs), excluded=len(rows) - len(eligible),
                                      percent=round(n * 100 / d, 2) if d else None, observed_pass=passed)
    for field in spec["cost"]:
        values = [r["partial"][field] for r in rows if r["partial"] and r["partial"][field] is not None]
        result["partial"][field] = dict(n=len(values), mean=round(sum(values) / len(values), 2) if values else None)
    return result


def run(args):
    # Administrative commands and reports belong to the bound Skills checkout.
    require(Path.cwd() == ROOT)
    if args.command == "status" and not os.path.lexists(CONFIG):
        return {"enabled": False}
    if args.command == "enable":
        base = baseline()
        binding("00" * 32)
        version()
        require(sha256((ROOT / base["reference"]).read_bytes()).hexdigest() == base["sha256"])
        subprocess.run(["git", "merge-base", "--is-ancestor", base["commit"], "HEAD"],
                       check=True, timeout=5, capture_output=True)
    with locked(args.command == "enable") as cfg:
        if args.command in ("enable", "disable"):
            cfg["enabled"] = args.command == "enable"
            replace(CONFIG, cfg)
            return {"enabled": cfg["enabled"]}
        if args.command in ("add-project", "remove-project"):
            if args.command == "add-project":
                require(cfg["enabled"] and os.getenv("SKILLS_TASK_METRICS") != "0")
            return edit_projects(cfg["key"], args.paths, args.command == "add-project")
        tag = project_tag(cfg["key"], args.project.absolute()) if args.project else None
        rows = samples(cfg["key"])
        if args.command == "audit":
            require(cfg["enabled"] and os.getenv("SKILLS_TASK_METRICS") != "0")
            # Never persist a filtered view of the store.
            audit(cfg["key"], rows, args.record, args.values, tag)
            return {"updated": len(args.values)}
        if args.project:
            rows = {k: r for k, r in rows.items() if r.get("project") == tag}
        if args.command == "report":
            require(1 <= args.days <= 36500)
            require(args.head is None or re.fullmatch("[0-9a-f]{40}", args.head))
            require(args.rules_hash is None or re.fullmatch("[0-9a-f]{64}", args.rules_hash))
            start = date.today() - timedelta(days=args.days - 1)
            selected = [r for r in rows.values() if start <= date.fromisoformat(r["day"]) <= date.today()
                        and (not args.level or args.level == r["level"])
                        and (not args.model or args.model == r["model"])
                        and (not args.head or args.head == r["head"])
                        and (not args.rules_hash or args.rules_hash == r["rules_hash"])]
            return report(selected, definitions())
        return {"enabled": cfg["enabled"], "paused": os.getenv("SKILLS_TASK_METRICS") == "0",
                "baseline": baseline()["commit"], "tasks": sum(r["recorded"] for r in rows.values()),
                "pending_protection": sum(not r["recorded"] for r in rows.values()),
                "partial": sum(r["recorded"] and r["partial"] is not None for r in rows.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("enable", "disable"):
        commands.add_parser(name)
    for name in ("add-project", "remove-project"):
        commands.add_parser(name).add_argument("paths", type=Path, nargs="+")
    status = commands.add_parser("status")
    summary = commands.add_parser("report")
    summary.add_argument("--days", type=int, default=30)
    summary.add_argument("--level", choices=("L1", "L2", "L3", "L4"))
    summary.add_argument("--model")
    summary.add_argument("--head")
    summary.add_argument("--rules-hash")
    review = commands.add_parser("audit")
    for action in (status, summary, review):
        action.allow_abbrev = False
        action.add_argument("--project", type=Path, action=task_gate.UniqueValue,
                            help="已授权的仓库根目录。统计默认合计，审计默认 Skills")
    review.add_argument("--record", required=True, action=task_gate.UniqueValue)
    review.add_argument("values", nargs="+")
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
    except Exception:
        print("本地统计不可用，请检查范围、权限、版本、输入和文件完整性。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
