# Astra Research 3.1.0

给 Codex 一个研究方向，让它查文献、提出问题、做小实验，再根据证据决定是否继续。已有明确课题时也可以固定问题。**3.1.0 会在论文成稿后自动核查、修订和复查，最后交给作者终审。**

**[下载 Windows 一键安装包 · v3.1.0](https://github.com/mengmian404/astra-research/releases/download/v3.1.0/Astra-Research-3.1.0-Figures.zip)**　·　[版本说明](https://github.com/mengmian404/astra-research/releases/tag/v3.1.0)　·　[安装与升级指南](INSTALL.md)　·　[SHA-256 校验文件](https://github.com/mengmian404/astra-research/releases/download/v3.1.0/Astra-Research-3.1.0-Figures.zip.sha256)

## 在 Windows 上安装

1. 下载上方的 `Astra-Research-3.1.0-Figures.zip`，**完整解压**到普通目录，例如 `D:\Astra`。确认来源后双击 `Install-Windows.cmd`。
2. 等窗口显示 `READY`。首次安装需要联网，预计下载约 460 MB 的图库和依赖，建议预留 3 GB 磁盘空间。需要另装浏览器时，下载量会增加。
3. 在 Codex 桌面端新开本地对话，选择可用的模型和 Persistent 模式。输入下方指令，或打开解压目录里的 `Start.html` 生成指令。若技能列表没有刷新，重启 Codex。

**从 3.0.1 升级**也用同一个安装包。安装器会检查原文件，备份旧主控和安装记录，复用完整的绘图环境与另外四个技能。检测到自定义同名技能时会停止并保留文件。旧课题的起点、已用次数和停止方式保持不变。

安装器优先使用 Codex 附带的 Python，也支持 Python 3.10 及以上版本，推荐 3.12。账号、模型和计算资源由使用者提供。编译论文需要本机 LaTeX 和 BibTeX。其他系统及旧版本升级方法见[安装指南](INSTALL.md)。

## 试跑一个小课题

想先检查环境，可以把这条指令发给 Codex。

~~~text
$astra-research 用本机 CPU 和自造小数据研究缓存策略何时失效。发现模式，限时 30 分钟，只做实验和复核，给我中文短报告。
~~~

想让它从选题做到论文终审，可以这样写。方向、目标会议和时长都可以替换。

~~~text
$astra-research 目标 ICML 2027。请按本机算力选择值得验证的推理效率问题。用发现模式研究 24 小时，只使用获准的免费资源。证据充分再写英文匿名稿，成稿后自动核查和修订，最后交我人工终审，不投稿。
~~~

| 你的目标 | 可以加上的指令 |
| --- | --- |
| 持续选题、验证、换题 | 用发现模式，完成一题后继续探索 |
| 找到第一个合格结果就收尾 | 第一题复核后停止，进入交付 |
| 研究指定问题 | 固定课题，不换题 |
| 接着做已有项目 | 在原工作区继续上一个课题，先核对状态、证据和剩余额度 |

## 写完论文之后

固定课题在完成可读稿后开始核查。发现模式会保留各题结果，进入交付阶段后再核查选入论文的部分。只要求查新、小试或报告时，不会额外写论文。

| 核查步骤 | 具体做什么 |
| --- | --- |
| 复跑和复算 | 从摘要与主表追到代码、数据划分和逐例输出。核对基线预算、失败记录、确认结果和独立复算值 |
| 反证和补实验 | 检验最可能推翻核心结论的替代解释，按需要补消融、稳健性或泛化实验。证据不足时收窄或撤回结论 |
| 查新和核对引用 | 按最终贡献重新查找最接近的工作，逐条标出结论与引文的依据 |
| 分开读稿和查证 | 一路只读匿名稿与可见附件，另一路复核原始记录。没有条件隔离时，报告会明确标注为自查 |
| 修订和复查 | 处理意见，重编稿件，检查版式、匿名、AI 披露和补充材料。换稿或补证后，旧版核查结果失效 |

理论稿侧重独立重推、边界条件和反例。综述侧重检索、证据抽取与相反研究。详见[投稿前核查规则](skills/astra-research/references/postdraft.md)。

在工作区的 `research/ar-…/研究记录.md` 中查看进度和最新报告。

- **等待人工终审**时，打开 `review/round-…/人工终审.md`，对照最终 PDF 查看贡献、证据、复核意见和待确认事项。
- **需要修订**时，查看同目录的 `修订清单.md`。时间、材料或权限不足时，会保留未核实的部分和原因。

作者负责通读最终稿，核实研究结论、署名、利益冲突、数据权限和 AI 使用说明。Astra 保持 `HOLD`，不会代签、上传或投稿。

## 运行时间与工具

以 24 小时的发现任务为例，默认前 16 小时探索，后 8 小时用于确认、复算、审查和交付。准备时间计入总时限。运行还受计算资源、数据权限、次数和会话额度限制，可能提前收尾。**研究由当前 Codex 会话执行，关闭会话后不会在后台继续。**

| 随包安装的技能 | 用途 |
| --- | --- |
| [Astra Research](skills/astra-research/SKILL.md) | 管理课题、调度实验、追踪证据，成稿后组织核查和终审交接 |
| [Good Question](skills/good-question/SKILL.md) | 构造可检验的问题、竞争解释与反例 |
| [Good Story](skills/good-story/SKILL.md) | 用已有证据组织论证 |
| [CNS](skills/cns-figure-skill/SKILL.md) | 用实验数据绘制定量图 |
| [FigGenie](skills/figgenie-paper-diagram/SKILL.md) | 检索方法图参考，制作原创图示 |

## 校验下载和测试范围

下载后可在 ZIP 所在目录用 PowerShell 计算校验值。

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Astra-Research-3.1.0-Figures.zip
~~~

一键安装包的 SHA-256 为 `65ed98a803884ce8efb77bba0882596fa847599e839382e47acbb7baffc33157`。GitHub 自动生成的 Source code 压缩包有单独的校验值。

3.1.0 在 Windows x64 上通过全新安装、从 3.0.1 升级、46 项成稿核查测试和 150 项原流程回归测试。[查看安装验证记录](https://github.com/mengmian404/astra-research/releases/download/v3.1.0/installation-checks.json)。研究流程测试使用模拟数据，验证了短时任务和 24 小时配置的次数限制，未运行完整的 24 小时在线会话。测试结果不能证明论文的科学结论或录用前景。

[选题与换题](skills/astra-research/references/discovery.md)　·　[记录与实验](skills/astra-research/references/operations.md)　·　[写作与出图](skills/astra-research/references/paper.md)　·　[第三方来源及许可](THIRD_PARTY.md)
