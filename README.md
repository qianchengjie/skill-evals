# evaluating-skills

[`evaluating-skills`](skills/evaluating-skills/SKILL.md) 使用 Harbor 0.31.0 原生 CLI 做 Skill 回归评测。Agent 优先复跑已有用例，分别核对功能结果和实际行为，给出证据与结论。只有明确授权后才修改被测 Skill。

## 安装到项目

准备 Node.js，在被测 Skill 的仓库根目录运行。将 `/path/to/repo` 换成本仓库的本地路径。

```sh
npx skills@1.10.1 add /path/to/repo --skill evaluating-skills --agent codex --copy --yes
```

检查生成的 `skills-lock.json`，避免提交含个人信息的本地路径。

## 使用

在新的 Codex 会话中调用 `$evaluating-skills`，说明哪个 Skill 出了什么问题、你期望它怎么做。比较修改前后表现时，也可以指定两个版本的提交号。

本地运行可通过 `uvx --python 3.12 --from harbor==0.31.0 harbor` 调用 Harbor。使用 Docker 环境时先启动 Docker。正式模型评测需要可用凭据并消耗额度。

新建或适配任务时，Agent 使用 Harbor 官方 [create-task](https://github.com/harbor-framework/harbor/blob/v0.31.0/skills/create-task/SKILL.md) 指引。用例和判据保存在被测 Skill 的源仓库，原始运行记录和轨迹留在仓库外。
