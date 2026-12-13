"""Use the same record ID across unrelated project layouts and isolated Git indexes."""

import os
from pathlib import Path
import re

if __package__:
    from .test_task_flow_project import ProjectFixture, RECORD, SOURCE, write_archive
else:
    from test_task_flow_project import ProjectFixture, RECORD, SOURCE, write_archive


SAMPLES = {
    "ebike": (True, ["www/mapboxPolygon/src/page/SetBoundaryScreen.tsx",
                     "src/modules/DeviceDetail/component/GeofenceWebEditor.tsx"]),
    "AgentTown": (True, ["src/components/CachedImage.tsx"]),
    "agenttown-api": (False, ["internal/agenttown/schema/v2thread.go"]),
}


class CrossProjectTests(ProjectFixture):
    def exercise(self, name, frontend, files):
        repo = self.create_project(name, stage_scope=False)
        for relative, content in files.items():
            target = repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        self.git(repo, "add", "--", *files)
        # Use a nested directory for discovery, and a different caller for delivery.
        nested = (repo / next(iter(files))).parent
        candidate = self.cli(nested, "--candidate")
        self.assert_success(candidate)
        self.assertIn("前端审查：" + ("必过" if frontend else "不适用"), candidate.stdout)
        self.assertEqual(set(re.findall(r"^- (.+)$", candidate.stdout, re.M)), set(files))
        version = re.search(r"sha256:[0-9a-f]{64}", candidate.stdout)[0]
        write_archive(repo, "已完成", version)
        args = ("--repo", nested, "--record", RECORD, "--delivery")
        if frontend:
            missing = self.cli(self.root, *args)
            self.assertNotEqual(missing.returncode, 0, missing.stdout)
            self.assertIn("缺少当前候选的 frontend-code-review", missing.stdout)
            with (repo / SOURCE).open("a", encoding="utf-8") as output:
                output.write(f"  - 交付审查：{version} | frontend-code-review | 通过 | 临时样本已核对\n")
        self.assert_success(self.cli(self.root, *args))
        return repo, version

    def test_business_samples_and_wrong_project_evidence(self):
        parent = os.environ.get("SKILLS_QA_PROJECTS_ROOT")
        projects = []
        for name, (frontend, paths) in SAMPLES.items():
            with self.subTest(project=name):
                if parent:
                    source = Path(parent) / name
                    for path in paths:
                        sample = source / path
                        self.assertTrue(sample.is_file() and sample.resolve().is_relative_to(source.resolve()), sample)
                    files = {path: (source / path).read_bytes() for path in paths}
                    self.assertTrue(all(files.values()), name)
                    scan = self.cli(self.root, "--repo", (source / paths[0]).parent)
                    self.assert_success(scan)
                    self.assertIn(f"记录根目录：{source.resolve()}\n", scan.stdout)
                    self.assertRegex(scan.stdout, r"已检查 [1-9]\d* 条源记录")
                else:
                    files = {path: b"test content\n" for path in paths}
                projects.append(self.exercise(name, frontend, files))
                if parent:
                    print(f"{name} 已核对记录根目录和 {len(paths)} 个文件的隔离候选", flush=True)
        if len(projects) == len(SAMPLES):
            for (repo, _), (other, _) in zip(projects, projects[1:] + projects[:1]):
                with self.subTest(repo=repo.name, archive=other.name):
                    wrong = self.cli(self.root, "--repo", repo, "--records-root", other,
                                     "--record", RECORD, "--delivery")
                    self.assertNotEqual(wrong.returncode, 0, wrong.stdout)
                    self.assertIn("过期", wrong.stdout)

    def test_desktop_cli_and_mixed_candidates(self):
        for name, frontend, paths in (
            ("Electron 渲染层", True, ["renderer/设置 页面.html"]),
            ("WinUI", False, ["Views/Settings.xaml"]),
            ("命令行", False, ["scripts/report.ts"]),
            ("混合项目", True, ["server/api.go", "client/Settings.vue"]),
        ):
            with self.subTest(name=name):
                self.exercise(name, frontend, {path: b"sample\n" for path in paths})
