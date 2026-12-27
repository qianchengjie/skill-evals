"""只把指定提交中的依赖 Skill 导入本次评测。"""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Upstream:
    repo: str
    commit: str
    skills: tuple[str, ...]

    def __post_init__(self):
        if not self.skills or not isinstance(self.repo, str):
            raise ValueError("upstream 需要 repo 和非空 skills")
        url = urlsplit(self.repo)
        if (url.scheme not in ("https", "ssh") or not url.hostname or not url.path.strip("/")
                or url.password is not None or url.query or url.fragment
                or url.username not in ((None, "git") if url.scheme == "ssh" else (None,))
                or any(c.isspace() for c in self.repo)):
            raise ValueError("upstream.repo 需要不含凭据的 https:// 或 ssh://git@ 仓库地址")
        if not isinstance(self.commit, str) or not re.fullmatch("[a-f0-9]{40}", self.commit):
            raise ValueError("upstream.commit 需要完整的 40 位 Git 提交号")


def archive(repo, commit, names, destination, *, env=None):
    """用同一种方式导出基线和外部依赖，拒绝链接和非普通文件。"""
    paths = [f"skills/{name}" for name in names]
    with tempfile.TemporaryFile() as stream:
        subprocess.run(["git", "archive", commit, "--", *paths], cwd=repo, env=env, stdout=stream, check=True)
        stream.seek(0)
        with tarfile.open(fileobj=stream) as files:
            for entry in files:
                if not (entry.isfile() or entry.isdir()):
                    raise ValueError(f"Git 输入包含链接或特殊文件 {entry.name}")
                files.extract(entry, destination, filter="data")
    for name in names:
        if not (destination / "skills" / name / "SKILL.md").is_file():
            raise ValueError(f"提交 {commit} 缺少 skills/{name}/SKILL.md")


def fetch(source, destination):
    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp).resolve()
        env = {k: v for k, v in os.environ.items() if k not in (
            "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR")}
        subprocess.run(["git", "init", "--quiet", "--bare", "--template="], cwd=repo, env=env, check=True)
        subprocess.run(["git", "fetch", "--quiet", "--depth=1", "--no-tags", "--no-recurse-submodules",
                        source.repo, source.commit], cwd=repo, env=env, check=True)
        archive(repo, source.commit, source.skills, destination, env=env)
