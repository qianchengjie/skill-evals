"""被测仓库、独立安装的框架和上游提交彼此隔离。"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

from support import SampleProject, put
from skill_evals import checks, records, runner, suites, workspace


class ConsumerTest(SampleProject):
    def cli(self, *args, status=0):
        env = dict(os.environ, PYTHONPATH=str(runner.PACKAGE.parent))
        process = subprocess.run([sys.executable, "-B", "-m", "skill_evals", *args],
                                 cwd=self.repo, env=env, text=True, capture_output=True)
        self.assertEqual(process.returncode, status, process.stdout + process.stderr)
        return process.stdout + process.stderr

    def test_help_and_errors_use_public_command(self):
        self.assertIn("skill-evals ", self.cli("--help").splitlines()[0])
        self.assertIn("skill-evals run ", self.cli("run", "--help").splitlines()[0])
        self.assertIn("skill-evals run ", self.cli("run", status=2))
        self.assertIn("skill-evals list", self.cli("run", "unknown", "--dry-run", status=2))

    def test_package_has_guide_and_default_templates(self):
        guide = self.cli("guide")
        self.assertIn("name: evaluating-skills", guide)
        self.assertIn("skill-evals list", guide)
        self.assertIn("read-only", self.cli("list"))
        self.assertIn("跳过仓库", self.cli("check"))
        self.assertFalse((self.evals / "projects/workspace").exists())
        self.assertFalse((self.repo / ".eval-results").exists())
        suite = suites.discover()["demo"]
        plan = suite.plan(["read-only"])
        folder = self.temp / "staging"
        workspace.copy_inputs(folder, plan, True, suite)
        self.assertEqual(suites.fingerprints(suite, plan, True), suites.fingerprints(suite, plan, True, folder))
        workspace.materialize(folder, plan, suite)
        self.assertTrue((folder / "tasks/read-only/tests/test.sh").is_file())
        put(self.evals / "codex.toml", 'web_search = "cached"\n')
        self.assertNotEqual(suites.fingerprints(suite, plan, True)["codex"],
                            suites.fingerprints(suite, plan, True, folder)["codex"])

    def test_launcher_changes_invalidate_comparison_and_select_cases(self):
        self.commit(self.repo)
        flags = ["run", "demo", "--changed-since", "HEAD", "--dry-run"]
        self.assertIn("没有命中", self.cli(*flags))
        first = suites.harness_digest()
        put(self.repo / "scripts/eval", "skill-evals --help\n")
        self.assertNotEqual(first, suites.harness_digest())
        self.assertIn("新运行 4 次", self.cli(*flags))

    def test_version_records_only_commit_and_package_version(self):
        data = {"url": "file:///private/checkout", "vcs_info": {"commit_id": "a" * 40}}
        with patch("skill_evals.suites.metadata.distribution") as package:
            package.return_value.version = "1.0"
            package.return_value.read_text.return_value = json.dumps(data)
            self.assertEqual(suites.framework_version(), {"version": "1.0", "commit": "a" * 40})

    def install_upstream(self):
        upstream = self.temp / "other repository"
        self.url = "https://example.invalid/other.git"
        # 用 Git 的地址重写将测试请求限制在本地，保留真实的 fetch 和 archive。
        os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_COUNT="1",
                          GIT_CONFIG_KEY_0=f"url.{upstream.as_uri()}.insteadOf", GIT_CONFIG_VALUE_0=self.url,
                          GIT_ALLOW_PROTOCOL="file")
        self.suite_path = self.evals / "suites/demo.toml"
        put(upstream / "skills/component/SKILL.md", "旧版\n")
        put(upstream / "skills/unrelated/SKILL.md", "无关\n")
        self.first = self.commit(upstream)
        put(upstream / "skills/component/SKILL.md", "新版\n")
        self.second = self.commit(upstream)
        self.declare(self.first)
        put(self.repo / "skills/demo/SKILL.md", "[上游](../component/SKILL.md)\n")
        self.consumer = self.commit(self.repo)
        return upstream

    def declare(self, commit):
        local = self.suite_path.read_text().split("[[upstream]]")[0]
        put(self.suite_path, local + '[[upstream]]\nrepo = "' + self.url + '"\ncommit = "' + commit +
            '"\nskills = ["component"]\n')

    def snapshot(self):
        with ExitStack() as stack:
            suite = suites.discover()["demo"].prepare(stack)
            checks.installed(suite)
            args = SimpleNamespace(command="run", agent="codex", concurrency=1, model="local", effort="low",
                                   dry_run=False, harbor_keep_jobs=False)
            config = runner.configuration(args, "trial", {"read-only": 1}, None, suite)
            folder = self.temp / config["dependency_commits"]["component"]
            workspace.copy_inputs(folder, config["plan"], True, suite)
            self.assertEqual(config["inputs"], suites.fingerprints(suite, config["plan"], True, folder))
            self.assertEqual(sorted(p.name for p in (folder / "skills").iterdir()), ["component", "demo", "helper"])
            self.assertNotIn(self.url, json.dumps(config))
            self.assertNotIn(str(self.temp), json.dumps(config))
        self.assertFalse(suite.external.exists())
        return config, (folder / "skills/component/SKILL.md").read_text()

    def test_uses_pinned_upstream_and_target_repo_for_git_and_diffs(self):
        self.install_upstream()
        self.cli("check", "demo")
        self.assertIn(self.consumer, self.cli("compare", "read-only", "--base", "HEAD", "--dry-run"))
        old, text = self.snapshot()
        self.assertEqual(text, "旧版\n")
        self.assertEqual(old["git_commit"], self.consumer)
        self.assertEqual(old["dependency_commits"], {"component": self.first})
        self.assertFalse(old["modified_inputs"])
        self.assertFalse((self.repo / "skills/component").exists())
        self.declare(self.second)
        new, text = self.snapshot()
        self.assertEqual(text, "新版\n")
        self.assertTrue(new["modified_inputs"])
        self.assertEqual(old["inputs"]["target"], new["inputs"]["target"])
        with self.assertRaisesRegex(ValueError, "dependencies"):
            records.compatible(old, new, ["read-only"])
        self.assertIn("新运行 4 次", self.cli("run", "demo", "--changed-since", "HEAD", "--dry-run"))

    def test_no_fetch_for_discovery_or_unselected_dependencies(self):
        self.install_upstream()
        os.environ["GIT_ALLOW_PROTOCOL"] = ""
        self.cli("list")
        self.cli("run", "read-only", "--agent", "nop", "--dry-run")
        self.cli("run", "read-only", "--dry-run", status=2)
        self.assertFalse((self.repo / ".eval-results").exists())

    def test_rejects_unpinned_duplicate_and_unsafe_sources_before_fetching(self):
        base = '[[upstream]]\nrepo = "https://example.invalid/upstream.git"\ncommit = "' + "1" * 40
        base += '"\nskills = ["component"]\n'
        path = self.evals / "suites/demo.toml"
        local = path.read_text()
        for bad in (base.replace("1" * 40, "main"), base.replace("component", "demo"),
                    base.replace("component", "helper"), base.replace("component", "../escape"),
                    base + base, base.replace("https://", "https://user:secret@"),
                    base.replace("https://", "file:///"), base.replace("https://", "ext::"),
                    base.replace("repo =", "url =")):
            with self.subTest(source=bad):
                put(path, local + bad)
                with self.assertRaises(ValueError):
                    suites.discover()

    def test_link_in_external_skill_is_not_imported(self):
        upstream = self.install_upstream()
        (upstream / "skills/component/link").symlink_to("../unrelated/SKILL.md")
        self.declare(self.commit(upstream))
        self.assertIn("链接", self.cli("run", "read-only", "--dry-run", status=2))
