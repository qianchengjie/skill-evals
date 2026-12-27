"""发现套件，将题目和独立输入展开成 Harbor 任务。"""
from dataclasses import dataclass, replace
import fnmatch
import hashlib
from importlib import metadata
import json
from pathlib import Path
import re
import tempfile
import tomllib

from .sources import Upstream, fetch


PACKAGE = Path(__file__).resolve().parent
ROOT = Path.cwd().resolve()
EVALS = ROOT / "evals"
IGNORE = (".git", ".DS_Store", "__pycache__", "node_modules", ".env*")


def project_path(name):
    if name == "workspace":
        return PACKAGE / "templates/workspace"
    return EVALS / "projects" / name


def codex_config():
    path = EVALS / "codex.toml"
    return require(path) if path.exists() or path.is_symlink() else PACKAGE / "templates/codex.toml"


def ignored(relative):
    return any(fnmatch.fnmatchcase(part, pattern) for part in relative.parts for pattern in IGNORE)


def digest(path, *, exclude=()):
    """按相对路径、可执行位和内容计算指纹，与机器和时间戳无关。"""
    result = hashlib.sha256()
    if not path.exists():
        raise ValueError(f"缺少评测输入 {path}")
    for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
        relative = file.relative_to(path)
        if ignored(relative) or relative.as_posix() in exclude:
            continue
        if file.is_symlink() or path.is_symlink():
            raise ValueError(f"输入包含符号链接 {file}")
        if file.is_file():
            result.update(relative.as_posix().encode() + b"\0")
            result.update(bytes([bool(file.stat().st_mode & 0o100)]))
            result.update(hashlib.sha256(file.read_bytes()).digest())
    return result.hexdigest()


def harness_digest():
    files = sorted(PACKAGE.glob("*.py"))
    launcher = ROOT / "scripts/eval"
    if launcher.is_file():
        files.append(launcher)
    return hashlib.sha256("".join(path.name + digest(path) for path in files).encode()).hexdigest()


def framework_version():
    """只记录包版本和安装时的提交号，避免把安装路径和仓库凭据写入摘要。"""
    try:
        package = metadata.distribution("skill-evals")
    except metadata.PackageNotFoundError:
        return {"version": "source"}
    version = {"version": package.version}
    origin = json.loads(package.read_text("direct_url.json") or "{}")
    commit = origin.get("vcs_info", {}).get("commit_id")
    if isinstance(commit, str) and re.fullmatch("[a-f0-9]{40}", commit):
        version["commit"] = commit
    return version


def fingerprints(suite, plan, with_skills, folder=None):
    skills = (folder or ROOT) / "skills"
    cases = folder / "cases" if folder else EVALS / "tasks"
    tasks, rubrics = {}, {}
    for trial, entry in plan.items():
        source = entry["source"]
        # 共用题面的判据各自独立，未选中的判据不参与指纹。
        tasks[trial] = digest(cases / source, exclude={"rubric.md"})
        for name in entry["cases"]:
            rubrics[name] = digest(cases / name / "rubric.md")
    project = suite.project_for(plan)

    def project_digest(name):
        return digest(folder / "projects" / name if folder else project_path(name))

    inputs = {"tasks": tasks, "rubrics": rubrics, "project": project_digest(project),
              "workspace": project_digest("workspace"), "harness": harness_digest()}
    if with_skills:
        config = folder / "codex.toml" if folder else codex_config()
        inputs.update(target=digest(skills / suite.name), codex=digest(config),
                      dependencies={name: digest(skills / name if folder else suite.skill_path(name))
                                    for name in suite.dependencies})
    return inputs


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", value):
        raise ValueError(f"无效的名称 {value!r}")
    return value


def names(values):
    if not isinstance(values, list):
        raise ValueError("名称需要用数组声明")
    result = tuple(identifier(name) for name in values)
    if len(set(result)) != len(result):
        raise ValueError(f"名称重复 {result}")
    return result


def upstreams(entries):
    if not isinstance(entries, list):
        raise ValueError("upstream 需要使用表数组")
    sources = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"repo", "commit", "skills"}:
            raise ValueError("每个 upstream 需要 repo、commit 和 skills")
        sources.append(Upstream(entry["repo"], entry["commit"], names(entry["skills"])))
    return tuple(sources)


def require(path):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"缺少文件或文件是符号链接 {path}")
    return path


def manifest(path):
    try:
        return tomllib.loads(require(path).read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path} 格式错误 {exc}") from exc


def task_steps(task, spec=None):
    if spec is None:
        spec = manifest(task / "task.toml")
    steps = spec.get("steps", [])
    if not isinstance(steps, list) or any(not isinstance(step, dict) for step in steps):
        raise ValueError(f"{task.name} 的 steps 应为步骤表数组")
    try:
        return list(names([step.get("name") for step in steps]))
    except ValueError as exc:
        raise ValueError(f"{task.name} 的步骤名称错误，{exc}") from exc


@dataclass(frozen=True)
class Inputs:
    source: str
    variants: dict
    git: dict


def inputs(entries):
    """未单独提供 task.toml 的题目使用公用 Harbor 任务模板。"""
    cases = {}
    shared = {}
    for name in entries:
        folder = EVALS / "tasks" / name
        require(folder / "rubric.md")
        path = folder / "inputs.toml"
        if (folder / "task.toml").exists():
            if path.exists():
                raise ValueError(f"{name} 已有 task.toml，请在 Harbor 任务中直接提供输入")
            continue
        data = manifest(path) if path.exists() else {}
        if data.keys() - {"source", "variants", "git"}:
            raise ValueError(f"{name} 的 inputs.toml 含未知配置")
        digest(folder)
        if "source" in data:
            if len(data) != 1 or (folder / "instruction.md").exists() or (folder / "inputs").exists():
                raise ValueError(f"{name} 已共用题面，不应另配输入")
            shared[name] = identifier(data["source"])
            continue
        prompt = require(folder / "instruction.md").read_text(encoding="utf-8")
        inputs = folder / "inputs"
        files = tuple(p.relative_to(inputs).as_posix() for p in sorted(inputs.rglob("*"))
                      if not ignored(p.relative_to(inputs)) and p.is_file())
        variants = data.get("variants", {"default": list(files)})
        if not isinstance(variants, dict) or not variants:
            raise ValueError(f"{name} 缺少独立输入")
        for variant, selected in variants.items():
            identifier(variant)
            if (not isinstance(selected, list) or not all(f in files for f in selected)
                    or (files and not selected) or len(selected) != len(set(selected))):
                raise ValueError(f"{name}/{variant} 输入文件缺失、重复或超出 inputs/")
        if (set(files) != {p for group in variants.values() for p in group}
                or bool(files) != ("<inputs>" in prompt or "<input-dir>" in prompt)):
            raise ValueError(f"{name} 的输入文件与题面绑定不一致")
        git = data.get("git", {})
        if not isinstance(git, dict) or ("git" in data) != ("<project>" in prompt):
            raise ValueError(f"{name} 的 git 配置与 <project> 不匹配")
        if "git" in data:
            if (set(git) not in ({"sha256", "target"}, {"sha256", "target", "base"})
                    or not all(isinstance(v, str) and re.fullmatch("[a-f0-9]{40}", v)
                               for k, v in git.items() if k != "sha256")):
                raise ValueError(f"{name} 需要明确的 Git 提交号和 SHA-256")
            bundle = require(folder / "project.bundle")
            if hashlib.sha256(bundle.read_bytes()).hexdigest() != git["sha256"]:
                raise ValueError(f"{name} 的 Git 输入 SHA-256 不匹配")
        cases[name] = Inputs(name, variants, git)
    if not set(shared.values()) <= cases.keys():
        raise ValueError(f"共用题面必须来自同套件的独立题目 {shared}")
    return {**cases, **{name: cases[source] for name, source in shared.items()}}


@dataclass(frozen=True)
class Suite:
    name: str
    project: str
    tasks: tuple[str, ...]
    local_dependencies: tuple[str, ...]
    evidence_files: tuple[str, ...]
    inputs: dict[str, Inputs]
    upstream: tuple[Upstream, ...] = ()
    external: Path | None = None

    @property
    def local_skills(self):
        return (self.name, *self.local_dependencies)

    @property
    def dependencies(self):
        return self.local_dependencies + tuple(name for source in self.upstream for name in source.skills)

    def prepare(self, stack):
        if not self.upstream:
            return self
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        for source in self.upstream:
            fetch(source, folder)
        return replace(self, external=folder / "skills")

    def skill_path(self, name):
        if name in self.local_skills:
            return ROOT / "skills" / name
        if self.external is None or name not in self.dependencies:
            raise ValueError(f"外部依赖未准备好 {name}")
        return self.external / name

    def plan(self, selected):
        """一个独立输入对应一个 Harbor task，可有多份单独审查的判据。"""
        plan = {}
        for name in selected:
            recipe = self.inputs.get(name)
            source = recipe.source if recipe else name
            for variant in recipe.variants if recipe else ["default"]:
                trial = source if variant == "default" else f"{source}-{variant}"
                entry = plan.setdefault(trial, {"source": source, "variant": variant, "cases": [],
                                                "project": "workspace" if recipe else self.project})
                if entry["source"] != source or (trial != source and trial in self.tasks):
                    raise ValueError(f"独立输入的任务名冲突 {trial}")
                entry["cases"].append(name)
        return plan

    def project_for(self, plan):
        return self.project if any(p["project"] != "workspace" for p in plan.values()) else "workspace"

    def affected(self, task, changed):
        recipe = self.inputs.get(task)
        if any(p.startswith(f"evals/tasks/{task}/") for p in changed):
            return True
        if recipe:
            prefix = f"evals/tasks/{recipe.source}/"
            return any(p.startswith(prefix) and p != prefix + "rubric.md" for p in changed)
        return any(p.startswith(f"evals/projects/{self.project}/") for p in changed)

    def validate(self):
        if not self.tasks or self.name in self.dependencies or self.name == "jobs":
            raise ValueError(f"套件 {self.name} 需要题目、独立的依赖和有效的名称")
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError(f"{self.name} 重复声明了同名依赖")
        for skill in self.local_skills:
            require(ROOT / "skills" / skill / "SKILL.md")
        template = project_path("workspace")
        require(template / "Dockerfile")
        if self.inputs:
            require(template / "tests/test.sh")
            if any(recipe.git for recipe in self.inputs.values()):
                require(template / "setup.sh")
            spec = manifest(template / "task.toml")
            if (spec.get("environment", {}).get("docker_image") != "skill-evals-workspace:agent"
                    or spec.get("verifier", {}).get("environment_mode") != "separate"
                    or "/app" not in spec.get("artifacts", []) or task_steps(template, spec) != ["review"]):
                raise ValueError("请检查 workspace 的镜像、独立验证器、交付物和 review 步骤")
        custom = [name for name in self.tasks if name not in self.inputs]
        if bool(custom) != (self.project != "workspace") or (not custom and self.evidence_files):
            raise ValueError(f"{self.name} 的自定义项目和 task.toml 应一起声明")
        if not custom:
            return
        project = EVALS / "projects" / self.project
        require(project / "Dockerfile")
        if not (project / "project").is_dir() or not (project / "verifier").is_dir():
            raise ValueError(f"{self.project} 缺少 project 或 verifier")
        for pattern in self.evidence_files:
            if not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() or ".." in Path(pattern).parts:
                raise ValueError(f"无效的证据路径 {pattern}")
        for name in custom:
            task = EVALS / "tasks" / name
            spec = manifest(task / "task.toml")
            require(task / "rubric.md")
            verifier = spec.get("verifier", {})
            for stage, section in [("agent", spec), ("verifier", verifier)]:
                image = f"skill-evals-{self.project}:{stage}"
                environment = section.get("environment") if isinstance(section, dict) else None
                if not isinstance(environment, dict) or environment.get("docker_image") != image:
                    raise ValueError(f"{name} 的 {stage} 镜像应为 {image}")
            artifacts = spec.get("artifacts")
            if (verifier.get("environment_mode") != "separate"
                    or not isinstance(artifacts, list) or "/app" not in artifacts):
                raise ValueError(f"{name} 需要独立验证器与 /app 交付物")
            steps = task_steps(task, spec)
            for folder in [task / "steps" / step for step in steps] or [task]:
                require(folder / "instruction.md")
                require(folder / "solution/solve.sh")


def discover():
    suites = {}
    seen = set()
    for path in sorted((EVALS / "suites").glob("*.toml")):
        name = identifier(path.stem)
        data = manifest(path)
        extra = data.keys() - {"project", "tasks", "dependencies", "evidence_files", "upstream"}
        if extra or not isinstance(data.get("evidence_files", []), list):
            raise ValueError(f"请检查 {path.name} 的 project、tasks、dependencies、upstream 和 evidence_files")
        tasks = names(data.get("tasks", []))
        suite = Suite(name, identifier(data.get("project", "workspace")), tasks,
                      names(data.get("dependencies", [])), tuple(data.get("evidence_files", [])), inputs(tasks),
                      upstreams(data.get("upstream", [])))
        suite.validate()
        plan = suite.plan(tasks)
        ids = {name, *tasks, *plan}
        if name in tasks or name in plan or seen & ids:
            raise ValueError(f"{name} 的套件或题目名称冲突 {seen & ids or name}")
        seen.update(ids)
        suites[name] = suite
    if not suites:
        raise ValueError("evals/suites/ 下没有套件")
    return suites


def resolve(suites, target):
    for suite in suites.values():
        if target == suite.name or target in suite.tasks:
            return suite
    raise ValueError(f"没有对应的套件或题目 {target}，可用 ./scripts/eval list 查看")
