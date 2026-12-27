"""用本地裸仓库验证 Git 实际调用的 pre-push 钩子。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HOOKS = Path(__file__).resolve().parents[1] / ".githooks"
NOREPLY = "42+example@users.noreply.github.com"
PRIVATE = "person@example.invalid"


class PrePushTest(unittest.TestCase):
    def setUp(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_ALLOW_PROTOCOL="file", GIT_AUTHOR_NAME="example",
                        GIT_COMMITTER_NAME="example", GIT_AUTHOR_EMAIL=NOREPLY,
                        GIT_COMMITTER_EMAIL=NOREPLY)
        self.git("init", "-b", "main")
        self.git("init", "--bare", "-b", "main", "remote.git")
        self.git("config", "core.hooksPath", str(HOOKS))

    def git(self, *args, blocked=False, **env):
        result = subprocess.run(["git", *args], cwd=self.repo, env=self.env | env,
                                capture_output=True, text=True)
        if blocked:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("GitHub noreply", result.stderr)
            self.assertNotIn(PRIVATE, result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, author=NOREPLY, committer=NOREPLY):
        self.git("commit", "--allow-empty", "-m", "test: 验证提交身份",
                 GIT_AUTHOR_EMAIL=author, GIT_COMMITTER_EMAIL=committer)
        return self.git("rev-parse", "HEAD")

    def test_accepts_github_addresses_and_branch_deletion(self):
        self.commit("example@users.noreply.github.com", "noreply@github.com")
        self.commit("42+example[bot]@users.noreply.github.com")
        self.git("push", "remote.git", "main", "HEAD:refs/heads/topic")
        self.git("push", "remote.git", ":refs/heads/topic")
        self.assertEqual(self.git("ls-remote", "--heads", "remote.git"),
                         self.git("rev-parse", "HEAD") + "\trefs/heads/main")

    def test_new_branch_checks_author_below_tip(self):
        bad = self.commit(author=PRIVATE)
        self.commit()
        error = self.git("push", "remote.git", "main", blocked=True)
        self.assertIn(bad[:7], error)
        self.assertIn("作者", error)
        self.assertEqual(self.git("ls-remote", "remote.git"), "")

    def test_update_checks_committer_and_preserves_remote_tip(self):
        base = self.commit()
        self.git("push", "remote.git", "main")
        bad = self.commit(committer=PRIVATE)
        self.commit()
        error = self.git("push", "remote.git", "main", blocked=True)
        self.assertIn(bad[:7], error)
        self.assertIn("提交者", error)
        self.assertEqual(self.git("-C", "remote.git", "rev-parse", "main"), base)

    def test_update_skips_history_already_on_remote_branch(self):
        self.commit(author=PRIVATE)
        self.git("-C", "remote.git", "fetch", "..", "main:refs/heads/main")
        tip = self.commit()
        self.git("push", "remote.git", "main")
        self.assertEqual(self.git("-C", "remote.git", "rev-parse", "main"), tip)

    def test_force_push_checks_history_when_remote_tip_is_missing_locally(self):
        self.commit()
        self.git("push", "remote.git", "main")
        other = self.git("-C", "remote.git", "commit-tree", "main^{tree}", "-p", "main",
                         "-m", "test: 模拟另一份克隆的提交")
        self.git("-C", "remote.git", "update-ref", "refs/heads/main", other)
        self.commit(author=PRIVATE)
        self.commit()
        self.git("push", f"--force-with-lease=refs/heads/main:{other}", "remote.git", "main",
                 blocked=True)
        self.assertEqual(self.git("-C", "remote.git", "rev-parse", "main"), other)

    def test_one_invalid_tag_target_blocks_the_whole_push(self):
        self.commit()
        self.git("branch", "clean")
        self.commit(author="example@users.noreply.github.com.invalid")
        self.git("tag", "-a", "release", "-m", "测试标签")
        self.git("push", "remote.git", "clean", "refs/tags/release", blocked=True)
        self.assertEqual(self.git("ls-remote", "remote.git"), "")
