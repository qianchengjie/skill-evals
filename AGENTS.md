# 复用已有能力

- 优先复用 Harbor 官方 Skill、原生 CLI 和已有能力，不重复建设。
- 提出新增功能、流程或指引前，必须先核查当前采用版本的官方能力，明确已有能力能解决什么、实际缺口是什么。
- 已有能力能够满足需求时，直接使用或引用，不自行实现、封装或重复编写操作指引。
- 已有能力仅能部分满足需求时，只补充缺失的部分，不重新定义完整流程。
- 无法确认能力是否存在时，先调查，不将未知视为缺失。
- 自研 Skill 聚焦 Skill 回归评测特有的决策与约束，通用评测能力交由 Harbor 提供。

# 公开仓库隐私保护

- 本仓库公开可读。提交时使用自己的 GitHub 用户名和 GitHub 提供的 `noreply` 邮箱。仅在本仓库配置身份，不修改全局 Git 配置。
- 提交前用 `git var GIT_AUTHOR_IDENT` 和 `git var GIT_COMMITTER_IDENT` 核对实际身份。检查暂存区内容、文件名和提交说明，包括共同作者署名。
- 不提交未公开的个人信息、公司内部资料、私有仓库地址、凭据或含个人身份的本机路径。文档、示例和测试使用虚构或脱敏的数据。不要直接提交原始评测记录、日志或会话轨迹。
- 发现敏感信息时暂停提交或推送，说明所在文件或提交及信息类型，避免复述敏感值。修正并复查后再继续，不跳过隐私检查。

## 首次克隆后

每次重新克隆都需要在本地启用钩子。将占位符替换为自己的 GitHub 用户名和 [GitHub 邮箱设置](https://github.com/settings/emails) 中的 `noreply` 地址，再在仓库根目录执行以下命令。

```sh
git config --local user.name '<GitHub 用户名>'
git config --local user.email '<GitHub noreply 邮箱>'
git config --local core.hooksPath .githooks
```

`pre-push` 使用 Python 3 检查待推送提交的作者和提交者邮箱。两者都应以 `@users.noreply.github.com` 结尾。提交者邮箱也允许 GitHub 网页操作使用的 `noreply@github.com`。钩子不检查姓名、文件内容或提交说明。

推送被拦截时，按提示的提交号修正对应提交。仅修改 Git 配置不会改变已有提交。
