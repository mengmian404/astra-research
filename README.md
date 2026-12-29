# Astra Research 3.2.0

**[下载 Windows 一键安装包](https://github.com/mengmian404/astra-research/releases/download/v3.2.0/Astra-Research-3.2.0-Figures.zip)**　·　[版本说明](https://github.com/mengmian404/astra-research/releases/tag/v3.2.0)　·　[安装与升级指南](INSTALL.md)　·　[SHA-256 校验文件](https://github.com/mengmian404/astra-research/releases/download/v3.2.0/Astra-Research-3.2.0-Figures.zip.sha256)

给 Codex 一个研究方向，Astra Research 会查文献、提出问题、运行实验，并根据证据决定是否继续。你也可以指定一道固定题。证据足够时，它会整理匿名稿和复现材料，核查后交给作者终审。**不会自动投稿。**

3.2.0 把核查提前到了实验阶段。举个例子，如果确认结果是 6，另一份实现却算出 7，即使两个程序都正常退出，课题也不能标为完成。等两份结果一致，稿件中的数字还要按 PDF 页码和具体位置核对。

## 在 Windows 上安装或升级

1. 下载 [`Astra-Research-3.2.0-Figures.zip`](https://github.com/mengmian404/astra-research/releases/download/v3.2.0/Astra-Research-3.2.0-Figures.zip)，完整解压到普通目录，例如 `D:\Astra`。确认来源后双击 `Install-Windows.cmd`。
2. 等窗口显示 `READY`。首次安装需要联网，预计下载约 460 MB 的图库和依赖，建议预留 3 GB 磁盘空间。若需另装浏览器，下载量会增加。
3. 在 Codex 桌面端新开本地对话。长任务可选择 Persistent 模式。使用下方指令，或打开解压目录里的 `Start.html` 生成指令。若技能列表没有刷新，重启 Codex。

**从 3.1.0 升级**也用这个安装包。安装器会核对原版文件，备份旧主控和安装记录，复用运行环境及另外四个技能。遇到自定义同名技能时会停止并保留文件。已有课题沿用原计划，时间和次数不会重置。

安装器优先使用 Codex 附带的 Python，也支持 Python 3.10 及以上版本，推荐 3.12。账号、模型和计算资源由使用者提供。编译论文需要本机 LaTeX 和 BibTeX。其他系统与早期版本的升级方法见[安装指南](INSTALL.md)。

## 试跑一个小课题

先用本地数据确认实验流程能跑通。

~~~text
$astra-research 用本机 CPU 和自造小数据研究缓存策略何时失效。发现模式，限时 30 分钟，只做实验和复核，给我中文短报告。
~~~

想从选题做到论文终审，可以这样写。方向、目标会议和时长都可以替换。

~~~text
$astra-research 目标 ICML 2027。请按本机算力选择值得验证的推理效率问题。用发现模式研究 24 小时，只使用获准的免费资源。启用完整论文流程，写稿前核实贡献，证据充分再写英文匿名稿。成稿后自动核查和修订，最后交我人工终审，不投稿。
~~~

| 你的目标 | 可以加上的指令 |
| --- | --- |
| 持续选题、验证、换题 | 用发现模式，完成一题后继续探索 |
| 找到第一个合格结果就收尾 | 第一题复核后停止，进入交付 |
| 研究指定问题 | 固定课题，不换题 |
| 接着做已有项目 | 在原工作区继续上一个课题，先核对状态、证据和剩余额度 |

## 论文流程

通过技能新建论文项目时，当前 Codex 会话会启用完整核查。直接调用命令行时，在 `start` 后加 `--paper-workflow`。只做选题、复现或短报告时可省略。旧项目不会自动补写事前登记。

| 阶段 | Astra 会检查什么 |
| --- | --- |
| 选题 | 对照最接近的工作，明确原问题还缺什么证据。加大投入前先检验有竞争力的替代解释。 |
| 实验设计 | 用已知答案和失效对照测试评测器。对齐基线与新方法的样本、调参次数和预算。条件不同则分开报告。 |
| 确认与复算 | 按样本 ID 和指定来源组查重，登记独立单位、主指标、单位和误差范围。用另一份实现核对原始结果，区分重放和独立复算。 |
| 时间分配 | 根据实际耗时为确认和复算留出预算，回看失败和异常记录，再决定下一轮小试。 |
| 写稿前 | 生成《写稿前审查》，列出核心主张、最强反例和主表依据，决定继续写、收窄结论或暂缓。 |
| 成稿后 | 按 PDF 原页的整行或单元格核对主指标，检查引用、匿名、AI 披露和复现材料。改稿或证据变化后重新核查。 |

理论稿侧重假设、独立重推和反例。综述侧重检索覆盖、证据抽取与相反研究。匿名读稿和证据复核分别记录。实际只有同一会话时，会标明自查。[实验核查与写稿决定](skills/astra-research/references/quality.md) · [投稿前核查](skills/astra-research/references/postdraft.md)

## 在哪里查看结果

从工作区的 `research/ar-…/研究记录.md` 打开对应版本的报告。

- **写稿前**，查看 `review/brief-…/写稿前审查.md`，核对贡献、反例和适用范围。
- **需要修订**时，查看 `review/round-…/修订清单.md`。时间、权限或材料不足时会保留具体缺口。
- **等待人工终审**时，查看 `review/round-…/人工终审.md`，对照最终 PDF 核实结论、署名、利益冲突、数据权限和 AI 使用说明。

作者提供真实审稿意见并要求协助时，Astra 可按送审版本逐条起草答复，并单列未解决的问题。投稿和答复始终保持 `HOLD`，由作者决定是否发送。

## 运行时间与工具

以 24 小时的发现任务为例，默认前 16 小时探索，后 8 小时用于确认、复算、审查和交付。准备时间计入总时限。运行还受计算资源、数据权限、次数和会话额度限制，可能提前收尾。**研究由当前 Codex 会话执行，关闭会话后不会在后台继续。**

| 随包安装的技能 | 用途 |
| --- | --- |
| [Astra Research](skills/astra-research/SKILL.md) | 管理课题、调度实验、追踪证据和组织核查 |
| [Good Question](skills/good-question/SKILL.md) | 构造可检验的问题、竞争解释与反例 |
| [Good Story](skills/good-story/SKILL.md) | 用已有证据组织论证 |
| [CNS](skills/cns-figure-skill/SKILL.md) | 用实验数据绘制定量图 |
| [FigGenie](skills/figgenie-paper-diagram/SKILL.md) | 检索方法图参考，制作原创图示 |

## 校验下载和测试范围

下载后在 ZIP 所在目录用 PowerShell 计算校验值。

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Astra-Research-3.2.0-Figures.zip
~~~

一键安装包的 SHA-256 为 `21bee06a6c5b3d6eff59b96fc0ddfa93e3c0027d60d3dc7aa02e61fd120008ac`。GitHub 自动生成的 Source code 压缩包有单独的校验值。

Windows x64 上通过了全新安装、从 3.1.0 升级以及 23 项安装自检。安装测试使用已校验的本地依赖缓存。流程测试通过 249 项检查，其中新增 53 项。另完成 96 批共 288 次合成小试，验证了 24 小时配置下的次数限制。未运行完整的 24 小时在线研究。合成测试不能证明研究结论或录用前景。[查看验证记录](https://github.com/mengmian404/astra-research/releases/download/v3.2.0/installation-checks.json)

[选题与换题](skills/astra-research/references/discovery.md)　·　[记录与实验](skills/astra-research/references/operations.md)　·　[写作与出图](skills/astra-research/references/paper.md)　·　[第三方来源及许可](THIRD_PARTY.md)
