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
