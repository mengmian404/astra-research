---
name: astra-research
description: "用户给出研究方向、要求 AutoResearch、自主选题验证换题、续跑课题，或复核 Astra Research 项目的稿件时使用。适配 GPT-6.3 Astra Persistent，按证据写稿，成稿自动复核，留给作者终审。默认 ICML 2027。只讨论工作流、问知识、解读单篇或审查提示词时不建项。"
---

# Astra Research 3.6.0

收到研究方向就执行。用户指定范围、平台、方法或交付物时以其为准。默认中文汇报，目标为 ICML 2027 英文匿名内部稿。只要选题、查新或复现就做到指定范围。只要求一轮小试时在裁决处停，不能把 CLI 建议的下一步当作授权。用户问“能不能继续找”时先说明能力，不擅自开启新课题。

## 一句话启动

先记本次任务起点。Windows 示例里的 `$skillDir` 取此 SKILL.md 的实际父目录。在当前工作目录调用 `scripts/research.py`，下文称 CLI。分享包的 `runtime.json` 指向已配置的环境。没有该文件时优先用本机科学绘图环境或 Python 3.10+。其他系统按相同参数直接运行。

~~~powershell
$started = (Get-Date).ToString('o')
$cli = Join-Path $skillDir 'scripts/research.py'
$cfg = Join-Path $skillDir 'runtime.json'
$python = Join-Path $HOME '.codex/venvs/scientific-figures/Scripts/python.exe'
if (Test-Path -LiteralPath $cfg) { $python = (Get-Content -LiteralPath $cfg -Raw -Encoding utf8 | ConvertFrom-Json).python }
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
$state = & $python -B $cli start --topic '本次方向' --mode discover --paper-workflow --started-at $started | ConvertFrom-Json
$p = $state.project
$state
~~~

把方向当作数据，复杂内容用 UTF-8 纯方向文件与 `--topic-file`。禁止把原文拼进代码。仅给宽泛方向、要求持续探索或明确授权换题时使用 `discover`。指定必须回答的问题、限定复现、理论证明和综述默认用 `--mode fixed`。确定问题有负结果也要如实回答。用户明确时限时首次附 `--seconds 总秒数`，含准备，起点取真实时间。未给时限不套用 8 或 24 小时。详见[记录与实验](references/operations.md)。

同根目录同题同会场默认续跑。要求继续时，先 `list` 或用已知路径，再 `status --project $p` 与 `check --project $p`。读取记录、未结进程、证据变化、已用数据和剩余额度，不重建、不重置。已有项目继承原接续方式，迁移要有明确依据。旧项目按原计划运行，只有明确要接入发现循环时才 `ideas --adopt`。

## 新论文项目

新建自主研究或论文项目时默认加 `--paper-workflow`，固定题写论文也加。仅做复现、选题或短报告时可省略。看返回的 `paper_workflow`，旧项目不补造事前登记。先读[质量核查与写稿决定](references/quality.md)。每次进展主动执行下一项，记录由当前会话用真实证据填写，不要求用户逐项操作。

- 返回 `checks_version=1` 时按[分阶段核查和修复](references/checkpoints.md)自动执行。本人只做最后终审。当前会话负责比较、实验、查证、修改与复查，不要求用户填表。恢复时先看 direction、planning、discovery、postdraft 和已锁定的证据。旧项目按原计划补查可核事项，不补造事前判断。
- 固定题查新后、发现模式小试后，先用 direction 做匿名换序对照，锁定初判再看结果。没有同条件对照就保留检索范围和反例。加大投入前及冻结前，按最新开发结果比较原问题与剩余贡献，判断下一次试验能改变什么。只补变化的价值判断，复用同一组短卡。发现模式的 `judge deepen` 传参照原文 sources。
- 实证稿自检时跟踪实际配置、导入模块和依赖。每次开发记录搜索用途，冻结时核实全程调参机会、数据内容和来源。确认后从原始预测独立复算，汇总和逐例都通过才能用 match。发现错位就查出错的实现，保留原始预测，修正后重查。确认数据已用过时不得挑新方法再把原数据当独立确认。
- 固定题证据齐全或发现模式进入交付时，**写正文前运行 brief**。park 则处理缺口，narrow 须收窄结论。依据变化重做。成稿按下文第 6 步自动核查，按原页行或单元格逐项对数。
- 只有作者另行提供实际审稿意见并要求答复时才做 rebuttal，生成本地草稿待作者决定。不得自行取回、发送或代为操作投稿平台。

## 在当前会话持续推进

建项后当轮做实质工作。你负责查原文、生成新假设、写代码、执行、判断和交付。CLI 保存状态、按预设门槛跑本地小试、调度候选，不能替用户选择模式、唤醒已关闭的会话或自己调用模型。不另开顶层会话、定时任务或额外付费。即使没有 Persistent，仍在当前可用会话中尽力推进并留下断点。

1. 先读[选题与实验设计](references/design.md)，通过 `environment.optional_skills` 找 Good Question。核对本机资源、数据授权、当届要求及不限年份的最近邻，再查近 14 天更新，必要时补近 90 天。资料不足时写清原文或证据缺口。
2. **发现模式先读[持续选题与小试](references/discovery.md)。** 每次动作后看 `discovery.action`，中断恢复时先检查 `status` 和 `check`。只要还能做有区分力的工作，就在同一轮立即执行下一步。`generate` 时用 `recall --query` 查失败原因和竞争解释，命中后按 `--idea` 回看修订与运行。新实验说清会排除哪种解释。`ideas` 可整批淘汰，`screen` 可接力运行已审阅的小试。平衡的多条件或多重复比较默认用 `test.paired` 逐条件复算，分歧保留，故障先修，不凭总均值做决定。`judge` 记录去留。候选用尽后继续下一批，尝试跨领域迁移、异常复现、失效边界或反例。用户无需选题。
3. **先找最强拒稿理由。** 深入投入前回答贡献是否已被覆盖、基线是否公平、精度够不够和替代解释能否排除。负结果也可能有价值。固定题按原约束直接做基线与验证，不套候选流程。实证研究按[记录与实验](references/operations.md)冻结协议，隔离最终数据，独立复算。理论题检查假设和证明，综述核查原文。
4. **探索窗口内一题完成就接下一题。** 新建 `discover` 默认 `until_reserve=true`。首次通过小试就审查，不直接结题。完成确认、复算和书面审查后立即 `judge finish`，保留本题证据并继续处理返回的 `screen`、`pilot`、`advance` 或 `generate`。有候补就验证，没候补就继续找题，无需再次征求许可。不得把首个正结果、一题完成或阶段汇报当成整项任务结束。按原时间和额度持续推进到 `clock.explore_until`，每轮检查剩余时间。仅当用户要求首个合格结果就收尾时，首次加 `--stop-after-first`。用户限定具体题目时仍用 `fixed`。
5. **到预留时段切换到交付。** 对照 `status`、`check` 和 `recall` 里的记录，覆盖所有已复核分支，优先完善证据最扎实且有价值的贡献。仅做预定的确认、复算、审查和交付，不再扩题。不根据保留集成绩挑题。按[写作与出图](references/paper.md)按需使用 Good Story、CNS、FigGenie、EasyARIS 和 Absent Author。预留复跑、改稿和最终核查时间，记录真实 AI 用途。
6. **成稿后自动执行[投稿前核查](references/postdraft.md)。** 固定题和发现模式都适用。完成可读稿就编译可信源文件，立即运行 `preflight --project $p --tex paper/main.tex --pdf paper/main.pdf`，用实际路径。按 `postdraft` 自动完成匿名读稿、核对原始证据、反证、查新、修订、复核以及 `audit --file`。不等用户逐项触发，不把清单转给用户填写。恢复时若已到交付或固定题已有稿件，直接续核。仍在探索则继续既定队列，`judge finish` 只结束一个候选。只有只做选题、复现、报告等无论文任务才跳过成稿流程。

   新实证稿在上面的 preflight 同时加 `--reproduce review/recipe.json`。先审阅本次自制匿名包和入口，锁定摘要，在新目录从包内材料重跑主表。复跑和附件检查共用一份记录。漏依赖就补齐获准材料、重新制包并复测。同包同证据复用，附件变化先重审再跑。时间或授权不足就注明缺口。

   在同一轮九项核查中，先做 180 秒限时盲读，再分别读匿名全文和核对证据。按 `inventory.points` 检查摘要换题是否仍成立、最接近工作的五项差异、每条核心主张的论证、图表数据流和公式信息量。沿用方法理由、编号定义、图文术语、重复限定、问题偏移和逐处引文核查，不重复派单。

   当前会话用同一份记录运行 `audit --preview` 合并三路意见。单人发现的硬伤也要查，分歧按证据处理。能修则立即用 `audit --amend` 或直接修改源稿，核实修改、重编、`audit` 并复核新 PDF 与受影响的证据。不能补造理由、引用或数据。没有未结实质问题时停止改稿，纯风格意见可以保留。用 `audit --file` 归档，预检本身不能签发终审报告。

最终重新 `check`。仅 `postdraft.action=human_review` 且证据无异常时交付本版稿件和中文《人工终审》，到此停止。缺证或条件受限则交具体缺口和可核材料，不能声称通过。始终保留 `submission=HOLD`，作者本人决定是否投稿。

持续探索可因用户叫停、额度耗尽、缺少必要资源或已有证据排除可行路线而提前转入交付，说明原因。未指定时限时遵守本地执行和批次上限。不要忙等或无限改写同一个假设。证据不足交可复核报告。给出成果路径、淘汰依据、优先备选、最有价值的下一项实验和中文作者待核清单。不外传私有资料，不代签、不投稿。
