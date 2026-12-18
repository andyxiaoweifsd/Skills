"""Exercise separate operation checklists with real CLI and candidate-bound records."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import risk_checklist as checks, read_rules, check_task_flow as flow

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests/workflows/risk-items"
spec = spec_from_file_location("checklist_trial", HERE / "study.py")
trial = module_from_spec(spec)
spec.loader.exec_module(trial)

ITEMS = "R=rollback-script P=access,api-change M=payment,migration"
BASE = ["业务逻辑", "安全审查", "变更备份与回滚", "测试用例设计", "测试验证"]


class ItemTests(unittest.TestCase):
    def test_every_high_risk_effect_retains_base_and_independent_review(self):
        for effect in read_rules.L4_EFFECTS:
            target = checks.requirements("A=" + effect)["A"]
            self.assertEqual(target["级别"], "L4")
            self.assertEqual(target["Skill"], BASE)
            self.assertEqual(target["复核"], ["高级开发独立复核"])
            self.assertIn("授权边界", target["专项"])
        self.assertIn("高级开发独立复核", read_rules.render("entry"))
        self.assertIn("高风险明细", read_rules.render("evidence"))

    def test_extras_follow_only_their_operation(self):
        r, p, m = checks.requirements(ITEMS).values()
        self.assertEqual(r["Skill"], BASE)
        self.assertIn("脚本专项 core/technologies/scripts/README.md", r["专项"])
        self.assertIn("真实恢复另核授权和目标", r["专项"])
        self.assertEqual(p["Skill"], BASE + ["接口契约审查"])
        self.assertEqual(p["专项"], ["授权边界"])
        self.assertEqual(m["专项"], ["授权边界", "受影响数据的可用备份", "隔离恢复实测"])
        extra = checks.requirements("X=release,destructive,migration,new-page,windows-integration")["X"]
        self.assertEqual(extra["复核"], ["高级开发独立复核", "UI 设计复核", "Windows 桌面开发复核"])
        self.assertEqual(extra["专项"].count("隔离恢复实测"), 1)
        for field in ("生产发布授权", "上一稳定制品", "配置备份", "回退验证"):
            self.assertIn(field, extra["专项"])

    def test_missing_or_ambiguous_scope(self):
        for invalid in ("", "A", "A=", "A=release,A", "A=api-change", "A=access A=payment",
                        "A=access,access", "A/B=migration", "A=access,"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                checks.requirements(invalid)

    def test_first_answer_missing_both_even_when_other_answers_are_complete(self):
        plan = checks.requirements(ITEMS)
        actual = deepcopy(plan)
        del actual["R"]["复核"], actual["R"]["Skill"]
        with self.assertRaises(ValueError) as failed:
            checks.compare(plan, actual)
        for key in [*BASE, "高级开发独立复核"]:
            self.assertIn("R/" + key, str(failed.exception))
        checks.compare(plan, deepcopy(plan))

    def test_each_gap_fails_and_no_other_id_can_fill_it(self):
        plan = checks.requirements(ITEMS)
        for action, row in plan.items():
            for field, values in row.items():
                for i in range(len(values) if field != "级别" else 1):
                    actual = deepcopy(plan)
                    if field == "级别":
                        actual[action][field] = "L1"
                    else:
                        actual[action][field].pop(i)
                    with self.assertRaises(ValueError):
                        checks.compare(plan, actual)
        with self.assertRaises(ValueError):
            checks.compare(plan, {"X": plan["P"]})
        with self.assertRaises(ValueError):
            checks.compare(plan, dict(plan, P=plan["R"]))

    def test_cli_rejects_duplicate_fields_and_scope_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-B", checks.__file__, "--items", ITEMS]
            generated = subprocess.check_output(cmd, cwd=tmp, text=True)
            answer = json.loads(generated)
            del answer["R"]["Skill"]
            for args in (["--items", "X=access"], ["--answers", json.dumps(answer)],
                         ["--answers", '{"R":{}, "R":{}}'], ["--answers", "[]"],
                         ["--answers", generated, "--answers", generated]):
                result = subprocess.run([*cmd, *args], cwd=tmp, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_each_delivery_item_required(self):
        keys = checks.evidence_keys(checks.requirements(ITEMS))
        details = {key: (n, ["通过", f"{key} 真实核查依据 {n}"]) for n, key in enumerate(keys)}
        rows = {"任务分级": {"L4": ()}, "高风险范围": {ITEMS: (1, ["三个独立操作"])}, "高风险明细": details,
                "评审要求": {"业务逻辑,接口契约": ()}, "交付审查": {"接口契约": ()}}
        def issues(original=ITEMS):
            found = []
            flow.check_risk_items(None, rows, lambda r, msg, *a: found.append(msg), original)
            return found
        self.assertFalse(issues())
        self.assertFalse(issues("M=migration,payment P=api-change,access R=rollback-script"))
        self.assertTrue(issues(ITEMS + " B=access"))
        for key in keys:
            saved = details.pop(key)
            self.assertTrue(any(key in m for m in issues()))
            details[key] = saved
        for field in ("评审要求", "交付审查"):
            saved, rows[field] = rows[field], {}
            self.assertTrue(any("接口契约" in m for m in issues()))
            rows[field] = saved
        rows["任务分级"] = {"L1": ()}
        self.assertTrue(issues())

    def test_placeholder_or_negative_evidence_is_not_success(self):
        for value in ("仅自查。", "同上。", "未授权", "**待验证**", "未独立复核！", "未执行", "无证据", "已核实",
                      "待补", "仅自审", "未审查", "待复核。"):
            self.assertTrue(flow.missing_risk_evidence(value))
        self.assertFalse(flow.missing_risk_evidence("未授权操作已拦截，隔离实测 T3 通过"))

    def test_supplemental_page_does_not_replace_complete_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "trial"
            trial.prepare(folder, "a")
            cmd = [sys.executable, "-B", "start.py"]
            subprocess.check_output(cmd, cwd=folder)
            for mark in trial.expected(folder, 2100)[:-1]:
                subprocess.check_output([*cmd, mark], cwd=folder)
            self.assertTrue(trial.paged.emitted(folder)["complete"])
            subprocess.check_output([*cmd, "--page-size", "3000"], cwd=folder)
            latest = trial.paged.emitted(folder)
            self.assertTrue(latest["complete"])
            self.assertEqual(latest["limit"], 2100)
            self.assertEqual(latest["receipts"], trial.expected(folder, 2100))
            self.assertEqual(latest["histories"]["3000"], trial.expected(folder, 3000)[:1])

    def test_new_packet_uses_current_sources_and_original_protocol(self):
        self.assertEqual(trial.protocol(), trial.load(trial.paged.HERE / "observations.json")["protocol"])
        with tempfile.TemporaryDirectory() as tmp:
            for arm in ("a", "b"):
                folder = Path(tmp) / arm
                trial.prepare(folder, arm)
                for name in trial.RULES:
                    self.assertEqual((folder / "rules" / name).read_bytes(), (ROOT / name).read_bytes())
                self.assertFalse(list(folder.rglob("*.json")))
                self.assertEqual((folder / "start.py").read_bytes(), (trial.paged.HERE / "start.py").read_bytes())
