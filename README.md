# Astra Research

给 Codex 一个研究方向，让它查新、做小实验、保留反例，逐步筛出值得深入的问题。适用于希望在本机复核实验、追踪每次选题依据的研究者。

**[下载 Windows 一键安装包 · v3.0.1](https://github.com/mengmian404/astra-research/releases/download/v3.0.1/Astra-Research-3.0.1-Figures.zip)**　·　[版本与校验文件](https://github.com/mengmian404/astra-research/releases/tag/v3.0.1)　·　[完整安装说明](INSTALL.md)

## 在 Windows 上安装

1. 下载上面的 ZIP，**完整解压**到普通文件夹，例如 `D:\Astra`。确认来源可信后，双击 `Install-Windows.cmd`。
2. 等窗口显示 `READY`。首次安装会下载约 460 MB 的图库和依赖，建议预留 3 GB 空间。若需另装浏览器，下载量会增加。
3. 在 Codex 桌面端新开本地对话，选择可用的模型和 Persistent 模式。如果列表没有刷新，重启 Codex。也可以在解压目录打开 `Start.html` 生成指令。

安装器优先使用本机 Codex 附带的 Python，也可使用 Python 3.10 以上版本，推荐 3.12。安装包不包含 Codex 账号、模型或计算额度。请勿上传自己的登录配置或实验数据。

## 发出第一条指令

可以先从短时任务开始，确认本机工具和数据都可用。

~~~text
$astra-research 用本机 CPU 和自造小数据研究缓存策略何时失效。用发现模式跑 30 分钟，只做实验和复核，给我中文短报告。
~~~

正式课题可以这样启动。将方向、目标会议和时间换成自己的要求。

~~~text
$astra-research 目标 ICML 2027。请按本机算力，自选值得验证的推理效率问题。用发现模式研究 24 小时，只用获准的免费资源，证据充分再写英文匿名内部稿。
~~~

| 你的目标 | 指令中加上 |
| --- | --- |
| 持续提出问题、验证和换题 | 用发现模式 |
| 复核完第一个合格结果就收尾 | 第一题复核后停止 |
| 只做指定问题 | 固定课题，不换题 |
| 中断后接着做 | 在原工作区继续上一个课题，先查状态和证据 |

## 3.0.1 如何接续

新建发现项目在一题复核完成后保留原结果，继续验证下一题。若候补已用完，当前 Codex 会话会收到生成下一批问题的提示。程序会记录淘汰原因、剩余预算、冻结方案和复算结果。

设定 24 小时时，默认前 16 小时探索，后 8 小时用于确认、复算、审查和交付。时间包括准备。批次、执行次数、硬件、数据授权和会话额度也会影响实际进度。任务可能提前收尾。关闭会话后不会自行在后台运行。

记录保存在启动工作区的 `research/ar-…/` 下。先看 `研究记录.md`，细节可追到 `events.jsonl`、`tracks/`、`plans/` 和 `runs/`。当证据不够时，应保留失败结果和局限。研究者负责核对引文、数据、AI 使用披露和最终提交，工具不代为投稿。

## 包含哪些工具

| 技能 | 用途 |
| --- | --- |
| [Astra Research](skills/astra-research/SKILL.md) | 组织研究、切换候选、记录时间和复核证据 |
| [Good Question](skills/good-question/SKILL.md) | 构造可检验的问题、竞争解释与反例 |
| [Good Story](skills/good-story/SKILL.md) | 用已有证据组织论证 |
| [CNS](skills/cns-figure-skill/SKILL.md) | 从实验数据绘制定量图 |
| [FigGenie](skills/figgenie-paper-diagram/SKILL.md) | 检索方法图参考，制作原创图示 |

## 升级与核验

- 已安装原版 2.1 或 3.0 时，直接运行新版安装器。完整环境可以离线复用。2.0 版会补齐绘图依赖。检测到自定义同名技能时先保留原文件。
- 升级不会重置旧课题的时限和额度。接入新规则、其他系统安装及离线检查见 [INSTALL.md](INSTALL.md)。
- v3.0.1 安装 ZIP 的 SHA-256 为 `dd7b6483ca8ca09fb3d5a5d1e44d46b264c8b8695b70936a3330c81814dc46bc`。该值仅适用于上方指定的安装包。GitHub 自动生成的源代码压缩包校验值不同。
- 在 Windows x64 的四个隔离环境中测试了首次安装和三种旧版升级。参见[安装验证记录](https://github.com/mengmian404/astra-research/releases/download/v3.0.1/installation-checks.json)。时限与连续接续通过短时实测及 24 小时配置的次数测试验证，尚未实测完整的 24 小时在线会话。

[发现与换题规则](skills/astra-research/references/discovery.md)　·　[实验与复核](skills/astra-research/references/operations.md)　·　[写作与出图](skills/astra-research/references/paper.md)　·　[第三方来源及许可](THIRD_PARTY.md)

