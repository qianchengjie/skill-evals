# evaluating-agent-behavior

[`evaluating-agent-behavior`](skills/evaluating-agent-behavior/SKILL.md) 使用 Harbor 0.31.0 原生 CLI 做 Agent 行为回归评测。把实际发生的偏差或明确的行为期望变成可复跑的用例，检查问题能否复现、改动是否有效，以及原本正确的行为是否退化。

## 安装到项目

准备 Node.js，在维护这些用例的项目根目录运行。将 `/path/to/repo` 换成本仓库的本地路径。

```sh
npx skills@1.10.1 add /path/to/repo --skill evaluating-agent-behavior --agent codex --copy --yes
```

检查生成的 `skills-lock.json`，避免提交含个人信息的本地路径。

## 使用

在新的 Codex 会话中调用 `$evaluating-agent-behavior`。可以从一次行为偏差出发，无需先定位到某个 Skill。也可以直接指定要验证的变更，或提供两个版本的提交号。

| 目的 | 请求示例 |
|---|---|
| 复现问题 | 我只问发布流程，Agent 却发了公告。帮我复现，期望它只解释流程。 |
| 只建用例 | 用户说「这版可以」只代表认可草稿。为这条规则建立回归用例，先不跑。 |
| 只选题 | 我改了 `publish-note` 的触发条件。列出要复跑的用例、理由和覆盖缺口，先不跑。 |
| 回归评测 | 我改了 `publish-note`，帮我做一次回归评测。 |
| 验证变更 | 对比修改 `AGENTS.md` 前后的表现，验证认可草稿时不会发布，明确要求发布时仍能完成。 |

普通反馈和方案讨论不会启动评测。评测不自动修改被测对象、上传记录、提交或推送。

## 用例与运行

用例和判据留在对应项目中，优先复用已有用例。每题按主要行为分类，可在 `task.toml` 中用 `skill:<名称>` 标签关联一个或多个 Skill。无需为不同版本复制用例。

评测 Skill 变更时，Agent 默认选入全部直接关联用例，再根据实际差异检查漏标、误触发和协作场景。报告逐项说明目标行为、整题质量和机器检查结果，并列出证据和覆盖缺口。

新建或适配任务时，Agent 使用 Harbor 官方 [create-task](https://github.com/harbor-framework/harbor/blob/v0.31.0/skills/create-task/SKILL.md) 指引。原始运行记录和轨迹留在仓库外。

本地运行可通过 `uvx --python 3.12 --from harbor==0.31.0 harbor` 调用 Harbor。使用 Docker 环境时先启动 Docker。正式模型评测需要可用凭据并消耗额度。
