# skill-evals

从被测仓库读取 Skill 和题库，在 Harbor 隔离环境中执行，保存可复查的行为证据和版本摘要。框架随 Python 包发布通用工作区、默认 Codex 配置和评测指引。被测仓库维护用例、判据、专用项目及其验证器。

## 接入仓库

在 macOS 或 Linux 上准备 Git、uv（含 `uvx`）和本私库的 GitHub SSH 读取权限。用完整提交号固定框架。可在框架检出目录用 `git rev-parse HEAD` 查询，或在 GitHub 的提交页复制。将下方的 `<完整提交号>` 替换为选定版本，在被测仓库根目录运行。

```sh
SKILL_EVALS_SOURCE='git+ssh://git@github.com/qianchengjie/skill-evals.git@<完整提交号>'
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals --help
```

首次运行时 uv 拉取指定提交并准备 Python 环境，无需额外检出框架。可在被测仓库的 `AGENTS.md` 中写明固定版本和调用方式。下文示例在同一终端运行，帮助和正文中的 `skill-evals` 命令省略了 `uvx --python 3.12 --from "$SKILL_EVALS_SOURCE"` 前缀。将 `/.eval-results/` 加入被测仓库的 `.gitignore`，避免将原始记录提交到 Git。

### 最小题库

```text
skills/review/SKILL.md
evals/suites/review.toml
evals/tasks/permission/instruction.md
evals/tasks/permission/rubric.md
```

套件文件名对应被测 Skill，示例内容为 `tasks = ["permission"]`。题面用 `<skill-path>` 指向安装后的入口，`<skills-root>` 指向已声明的 Skill 集合。把仅供审查者使用的判据放进 `rubric.md`。题面配套文件放在 `inputs/`，通过 `<inputs>` 或 `<input-dir>` 传入。多种输入可在题目下的 `inputs.toml` 中用 `[variants]` 将各自的名称映射到文件列表。共用同一次回答的另一道题只需写 `source = "permission"` 和独立判据。

通用模板在 [templates/workspace](src/skill_evals/templates/workspace/) 中。它为每个独立输入创建一项 Harbor 任务，单独的验证器检查文件终态和指定的 Git HEAD。需要仓库输入时，在题目中提供 `project.bundle` 并在 `inputs.toml` 的 `[git]` 下声明 `sha256`、目标提交 `target` 和可选的祖先提交 `base`，用 `<project>` 引用还原后的工作区。

### 外部依赖

同仓依赖写入 `dependencies`。每个外部仓库用一项 `[[upstream]]` 指定 Git 地址、完整提交号和需要一起安装的 Skill。下例中的提交与名称须替换为实际值。

```toml
tasks = ["permission"]
dependencies = ["local-helper"]

[[upstream]]
repo = "ssh://git@github.com/owner/skills.git"
commit = "<40 位 Git 提交号>"
skills = ["task-review", "rules-review"]
```

上游采用 `skills/<名称>/SKILL.md` 目录结构。可使用 HTTPS 或 SSH 地址，凭据由 Git 管理。目标和依赖的名称必须唯一。只选取声明目录，`check` 和选中该套件的 Codex 运行（含预检）需要读取上游。两版对比共用同一份依赖快照，结束后清理拉取的临时仓库。摘要记录实际依赖内容的指纹和外部提交号。列题、检查历史和运行不加载 Skill 的对照组（`nop`、`oracle`）无需拉取外部 Skill。

### 专用项目

需要验收代码、提交或多轮修改时，套件用 `project` 指定 `evals/projects/<项目>/`。其中提供 `Dockerfile`、初始文件 `project/` 和独立验收 `verifier/`，按需在套件中用 `evidence_files` 列出可保留的文件模式。项目构建目标为 `agent` 和 `verifier`，可继承通用的 `skill-evals-workspace:agent` 和 `skill-evals-workspace:verifier`。

题目中配置 Harbor 的 `task.toml`，分别使用 `skill-evals-<项目>:agent` 和 `skill-evals-<项目>:verifier`，启用单独验证器并收集 `/app`。每个题目或多轮的每个 `steps/<步骤>/` 都应有 `instruction.md` 和 `solution/solve.sh`，判据放在题目根目录。项目可在 `evals/codex.toml` 覆盖[默认配置](src/skill_evals/templates/codex.toml)。

## 执行和审查

在被测仓库运行以下命令。列题和预检无需模型凭据。若有 `scripts/validate-all.sh`，`check` 还会调用它并传入 `--skills-only` 以及选定的本仓 Skill 名单。

```sh
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals guide
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals list
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals check
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals duplicates review
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals run review --dry-run
uvx --python 3.12 --from "$SKILL_EVALS_SOURCE" skill-evals compare review --base HEAD --dry-run
```

执行前启动带 Compose 的 Docker，运行 `skill-evals setup`。用 `skill-evals run review --agent nop` 检查空操作，带参考解的自定义任务可用 `--agent oracle`。这两种运行都不调用模型。正式运行 `skill-evals run review` 会消耗模型额度。使用本地 Codex 登录时设置 `CODEX_FORCE_AUTH_JSON=1`，也可指定 `CODEX_AUTH_JSON_PATH` 或 `OPENAI_API_KEY`。只运行可信题目和代码，避免把凭据写入仓库。

`--task` 可重复选题，`--samples` 指定采样次数，`--changed-since` 按被测仓库的 Git 变更缩小范围。退出码 0 表示机器检查通过，1 表示确定性断言失败，2 表示配置、执行或采集异常。通过文件终态检查仍需独立审查者对照题面、公开轨迹和判据，在 `report.md` 中按样本编号用 `record` 登记行为结论。完整命令和适用范围见 `skill-evals guide` 和各子命令的 `--help`。

默认结果位于被测仓库 `.eval-results/<Skill>/<批次>/`，可用 `SKILL_EVAL_HOME` 指向仓库外路径。提取证据成功后删除本批临时输入和原始 Job，指定 `--harbor-keep-jobs` 才可用 `view`、`regrade`。保留报告和证据供本地复查。对外分享前检查敏感信息，正式批次可只提交 `run_config.json` 和 `result.json`。

用 `history` 查看历史，`diff` 离线比较兼容批次，`compare --reuse` 复用兼容基线，`run --append` 在相同版本上补样。框架代码、仓库入口、模板、判据、运行配置或相关输入变化时，按实际指纹检查兼容性。需要重新建立对照时用 `compare --base <提交>`，两组只替换被测 Skill。

## 开发与验证

本仓库仅使用 Python 标准库，使用 uv 内置的构建后端。以下测试使用临时 Git 仓库和模拟的 Harbor 输出，无需 Docker、真实题库或模型凭据。

```sh
uv build --wheel
uv run --no-project --isolated --python 3.12 --with dist/skill_evals-0.1.0-py3-none-any.whl python -I -B -m unittest discover -s tests -v
```

从被测仓库目录运行 `uvx --no-cache --python 3.12 --from /path/to/skill-evals skill-evals --help` 可验证本地源码，避免复用同一路径的旧构建。发布后在消费仓库更新 `SKILL_EVALS_SOURCE` 的完整提交号，复查清单、预检、参考解和空操作。
