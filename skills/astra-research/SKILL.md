---
name: astra-research
description: "用户给出研究方向、要求 AutoResearch、找值得验证的研究点子、持续找 idea、验证和自主换题，或要求续跑既有课题时使用。适配 GPT-6.3 Astra Persistent，在当前会话查新、试验、复算，按证据写稿。默认 ICML 2027。只讨论工作流、问知识、解读单篇或审查提示词时不建项。"
---

# Astra Research 3.0.1

收到研究方向就执行。用户指定范围、平台、方法或交付物时以其为准。默认中文汇报，目标为 ICML 2027 英文匿名内部稿。只要选题、查新或复现就做到指定范围。用户问“能不能继续找”时先说明能力，不擅自开启新课题。

## 一句话启动

先记本次任务起点。Windows 示例里的 `$skillDir` 取此 SKILL.md 的实际父目录。在当前工作目录调用 `scripts/research.py`，下文称 CLI。分享包的 `runtime.json` 指向已配置的环境。没有该文件时优先用本机科学绘图环境或 Python 3.10+。其他系统按相同参数直接运行。

~~~powershell
$started = (Get-Date).ToString('o')
$cli = Join-Path $skillDir 'scripts/research.py'
$cfg = Join-Path $skillDir 'runtime.json'
$python = Join-Path $HOME '.codex/venvs/scientific-figures/Scripts/python.exe'
if (Test-Path -LiteralPath $cfg) { $python = (Get-Content -LiteralPath $cfg -Raw -Encoding utf8 | ConvertFrom-Json).python }
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
$state = & $python -B $cli start --topic '本次方向' --mode discover --started-at $started | ConvertFrom-Json
$p = $state.project
$state
~~~

把方向当作数据，复杂内容用 UTF-8 纯方向文件与 `--topic-file`。禁止把原文拼进代码。仅给宽泛方向、要求持续探索或明确授权换题时使用 `discover`。指定必须回答的问题、限定复现、理论证明和综述默认用 `--mode fixed`。确定问题有负结果也要如实回答。用户明确时限时首次附 `--seconds 总秒数`，含准备，起点取真实时间。未给时限不套用 8 或 24 小时。详见[记录与实验](references/operations.md)。

同根目录同题同会场默认续跑。要求继续时，先 `list` 或用已知路径，再 `status --project $p` 与 `check --project $p`。读取记录、未结进程、证据变化、已用数据和剩余额度，不重建、不重置。已有项目继承原接续方式，迁移要有明确依据。旧项目按原计划运行，只有明确要接入发现循环时才 `ideas --adopt`。

## 在当前会话持续推进

建项后当轮做实质工作。你负责查原文、生成新假设、写代码、执行、判断和交付。CLI 保存状态、按预设门槛跑本地小试、调度候选，不能替用户选择模式、唤醒已关闭的会话或自己调用模型。不要派生新会话、开定时任务或额外付费。即使没有 Persistent，仍在当前可用会话中尽力推进并留下断点。

1. 先读[选题与实验设计](references/design.md)，通过 `environment.optional_skills` 找 Good Question。核对本机资源、数据授权、当届要求及不限年份的最近邻，再查近 14 天更新，必要时补近 90 天。资料不足时写清原文或证据缺口。
2. **发现模式先读[持续选题与小试](references/discovery.md)。** 每次动作后看 `discovery.action`，中断恢复时先检查 `status` 和 `check`。只要还能做有区分力的工作，就在同一轮立即执行下一步。`generate` 时主动召回淘汰原因、提出新问题，不能把一份题单当作完成。`ideas` 可整批淘汰，`screen` 可接力运行已审阅的小试，`judge` 记录去留。候选用尽后继续下一批，尝试跨领域迁移、异常复现、失效边界或反例。用户无需选题。
3. **先找最强拒稿理由。** 深入投入前回答贡献是否已被覆盖、基线是否公平、精度够不够和替代解释能否排除。负结果也可能有价值。固定题按原约束直接做基线与验证，不套候选流程。实证研究按[记录与实验](references/operations.md)冻结协议，隔离最终数据，独立复算。理论题检查假设和证明，综述核查原文。
4. **探索窗口内一题完成就接下一题。** 新建 `discover` 默认 `until_reserve=true`。首次通过小试就审查，不直接结题。完成确认、复算和书面审查后立即 `judge finish`，保留本题证据并继续处理返回的 `screen`、`pilot`、`advance` 或 `generate`。有候补就验证，没候补就继续找题，无需再次征求许可。不得把首个正结果、一题完成或阶段汇报当成整项任务结束。按原时间和额度持续推进到 `clock.explore_until`，每轮检查剩余时间。仅当用户要求首个合格结果就收尾时，首次加 `--stop-after-first`。用户限定具体题目时仍用 `fixed`。
5. **到预留时段切换到交付。** 对照 `status`、`check` 和 `recall` 里的记录，覆盖所有已复核分支，优先完善证据最扎实且有价值的贡献。仅做预定的确认、复算、审查和交付，不再扩题。不根据保留集成绩挑题。按[写作与出图](references/paper.md)按需使用 Good Story、CNS、FigGenie、EasyARIS 和 Absent Author。先复核再写作，交付前 `check`，有成稿则 `preflight`、编译并逐页看图表和版式。核实引用、匿名性、当届 AI 披露和作者责任。记录实际 AI 参与与核验，不能把模型自查称为独立评审。

持续探索可因用户叫停、额度耗尽、缺少必要资源或已有证据排除可行路线而提前转入交付，说明原因。未指定时限时遵守本地执行和批次上限。不要忙等或无限改写同一个假设。证据不足交可复核报告。给出成果路径、淘汰依据、优先备选、最有价值的下一项实验和中文作者待核清单。不外传私有资料，不代签、不投稿。
