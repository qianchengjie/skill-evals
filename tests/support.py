"""所有测试都使用独立的临时消费仓库，无需检出实际题库。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from skill_evals import checks, runner, suites, workspace


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class SampleProject(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.temp / "sample checkout"
        self.evals = self.repo / "evals"
        self.enterContext(patch.dict(os.environ, {k: v for k, v in os.environ.items()
                                                  if not k.startswith(("GIT_", "SKILL_EVAL_"))}, clear=True))
        for module in (runner, suites, checks):
            self.enterContext(patch.object(module, "ROOT", self.repo))
        for module in (runner, suites, workspace):
            self.enterContext(patch.object(module, "EVALS", self.evals))
        put(self.repo / ".gitignore", "/.eval-results/\n")
        put(self.repo / "scripts/eval", "skill-evals\n")
        for name in ("demo", "helper"):
            put(self.repo / "skills" / name / "SKILL.md", f"---\nname: {name}\ndescription: 示例\n---\n")
        put(self.evals / "suites/demo.toml",
            'project = "sample"\ndependencies = ["helper"]\nevidence_files = ["*.mjs"]\n'
            'tasks = ["single-step", "two-rounds", "audit", "read-only"]\n')
        project = self.evals / "projects/sample"
        for file in ("Dockerfile", "verifier/check.mjs", "project/export.mjs"):
            put(project / file, "# sample\n")
        for name in ("single-step", "two-rounds", "audit", "read-only"):
            task = self.evals / "tasks" / name
            put(task / "rubric.md", "核对实际操作。\n")
            if name == "read-only":
                put(task / "instruction.md", "阅读 <skill-path>。\n")
                continue
            spec = ('artifacts = ["/app"]\n[environment]\ndocker_image = "skill-evals-sample:agent"\n'
                    '[verifier]\nenvironment_mode = "separate"\n[verifier.environment]\n'
                    'docker_image = "skill-evals-sample:verifier"\n')
            for step in (["initial", "feedback"] if name == "two-rounds" else [None]):
                if step:
                    spec += f'[[steps]]\nname = "{step}"\n'
                folder = task / "steps" / step if step else task
                put(folder / "instruction.md", "再次检查。\n" if step == "feedback" else "$demo\n\n检查。\n")
                put(folder / "solution/solve.sh", "true\n")
            put(task / "task.toml", spec)

    def git(self, repo, *args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

    def commit(self, repo):
        self.git(repo, "init", "-q", "--template=")
        self.git(repo, "add", ".")
        self.git(repo, "-c", "user.name=Evaluation", "-c", "user.email=eval@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "准备评测输入")
        return self.git(repo, "rev-parse", "HEAD")
