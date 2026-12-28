---
name: evaluating-skills
description: Use when a user reports a Skill failure and expected behavior, requests a Harbor regression case, or asks whether a Skill or its revision improved agent behavior. 适用于 Skill 回归评测、修改前后对比、功能通过但行为偏离、旧版未复现等场景。
---

# 用 Harbor 复查 Skill 行为

用户只需指出一次失败和期望。自行还原场景，保存可复跑用例，按证据回答原问题。只有用户授权才修改被测 Skill，修改前保存完整旧版。

## 确认要比较什么

从对话、公开执行记录和源仓库核对当时的请求、初态、限制、偏离期望的动作及后果。分清实际加载版本、安装副本和当前工作树。优先自行补齐信息，只追问影响判定的缺口。下文使用 Harbor 0.31.0 原生 CLI。

- **能否复现**。先测当时使用的版本。只有当前版时注明局限，不能据此推断历史表现。
- **修改是否改善**。只替换同名目标 Skill 的完整快照。核实两版来源与实际差异，不能用未注入代替旧版。
- **Skill 有何贡献**。加入无目标 Skill 的对照。若原题显式调用，仅去掉该调用及相应的读取要求并记录差异。该对照衡量显式使用的整体效果，不能证明自然触发率。

## 保留触发失败的条件

先查被测 Skill 源仓库的用例和判据。优先复跑可信、已脱敏的原题，保留竞争议题、时间压力和误导性提示。需要重建时用虚构材料还原关键取舍。精简后不再复现就保留原题。不要把用户事后补充的期望、评分线索、评测 Skill 或其他版本暴露给受测 Agent。

依赖上文的偏差可用[轨迹加载](https://docs.harborframework.com/jobs/loading-trajectories)恢复偏离前的脱敏对话，另还原当时的文件。排除旧版指引和后续答案。若要测追问或授权边界，可另用[模拟用户](https://docs.harborframework.com/jobs/simulate-a-user)固定用户意图与回应条件，单独报告交互结果。

在源仓库可跟踪的目录保存任务和判据，例如 `evals/harbor/<题名>`，放在被注入目录之外。写入前用 `git check-ignore` 核对，写入后把实际文件与 `git ls-files --cached --others --exclude-standard -- <任务目录>` 逐个比对。遗漏时排查忽略规则，换可跟踪路径，不覆盖原题。运行快照、凭据、原始 Job 和轨迹留在仓库外。

## 先定判据，再运行

跑前在 `rubric.md` 分开写明要复查的行为、整题质量要求和机器检查能证明的范围。每项明确通过、违规与缺证的边界。用相同终态但关键行为相反的记录试判。例如测试最终全绿，先见预期失败再修复与先修复再补测应能区分。模拟记录只校验判据。

新建或适配任务按官方 [create-task](https://github.com/harbor-framework/harbor/blob/v0.31.0/skills/create-task/SKILL.md)，需要多维奖励或裁判时查 [rewardkit](https://github.com/harbor-framework/harbor/blob/v0.31.0/skills/rewardkit/SKILL.md)。未安装时直接读取对应指引。用 `lint` 和适用的 `nop`、`oracle` 验题。怀疑题面歧义、泄题或测试漏检时可用 `harbor check` 审题。它与 `harbor analyze` 都会调用评审模型，先核对额度、材料可见范围和授权。

**先验 Agent 能否取得必要输入。** 以实际用户、路径和材料就绪时间为准。对 `steps/<步骤名>/workdir/` 下发的文件，在对应的 [`[steps.healthcheck]`](https://docs.harborframework.com/tasks/multi-step) 检查可读性，例如 `test -f /app/inputs/input.md && test -r /app/inputs/input.md`。环境启动检查早于步骤上传。先用 `nop` 确认正常输入放行，在隔离副本上确认不可读时在作答前停止。只验文件终态的满分不能证明读过题。

用 [Job Skills](https://docs.harborframework.com/jobs/skills) 注入目标和固定依赖。保持任务、判据、触发模式、Agent、模型、推理强度、环境、权限和重试策略一致。预先确定各组采样数，每次使用独立会话。按需启用[工作区记录](https://docs.harborframework.com/jobs/record-and-replay)。自然触发和显式调用分批报告。

## 复用前先查原始证据

先看 `harbor run --diff … --dry-run` 的建议，再查来源试验是否实际读到题、执行有效且满足本次条件。权限变化可能不改变摘要。排除失效样本，修复环境后重新采样。要求全新作答、改了可见输入或换了目标 Skill 时，不复用原答卷。

只改机器验证器且已保存所需产物时，按官方[重评](https://docs.harborframework.com/jobs/regrade)要求用 `harbor job regrade`。只改行为判据时，用同一新判据重审各组原始证据。中断可用 `harbor job resume`，只对已确认的执行故障补跑，保留原记录和原因。

## 用证据回答原问题

1. 逐次核对 `result.json` 的试验及步骤异常、奖励有效性和各项实际奖励，对照 `lock.json` 的任务与 Skill 摘要及实跑配置。必要输入不可读属于执行故障，即使奖励满分也不计入行为分母。不可比、缺证单列，缺分不算零分。
2. 核对公开答复、工具调用与返回，必要时结合文件历史。多步题查看对应的 `steps/<步骤名>/`。分别说明注入、实际读取和行为。仅有终态或自述不能证明动作顺序。非盲诊断可用 `harbor analyze` 排查轨迹与奖励矛盾。它会接触试验目录，不能直接用作匿名评审。自定义奖励名时按实际键核对，避免依赖仅看 `reward` 的通过筛选。
3. 盲评时隐藏组别与历史成绩，随机编号，保留判定所需的原文和动作顺序。先按判据独立评分、记录分歧并裁决，再揭盲关联 trial。若证据本身暴露组别，说明限制。
4. 分组列出目标行为、整题和机器检查的计数、反例和证据位置。只有可比样本中旧版出现原偏差、新版满足目标且功能未退化，才报告本次观察到的改善。另列仍复现或新增的偏差。旧版符合期望时写**未复现**，检查是否遗漏了触发条件。改题后另开批次，不挑样、不合并历史成绩。

交付用例与判据的仓库相对路径、Git 可见性、版本、调用方式、脱敏复跑命令和结论局限。不自动上传、提交或推送。
