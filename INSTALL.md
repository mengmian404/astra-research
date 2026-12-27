# Astra Research 3.0.1 · 持续选题与验证

## 安装后直接开题

Windows 先完整解压到一个普通目录，例如 `D:\Astra`，双击 `Install-Windows.cmd`。安装程序优先用本机 Codex 附带的 Python，其次找 Python 3.12 或其他 3.10+。你不需要提前装 npm、TeX 或图形库。请只运行来自可信来源、检查过的安装程序。

首次安装需要联网并预留约 3 GB 空间。推荐的 Windows x64 和 Python 3.12 环境需要下载约 460 MB，另装浏览器时会更多。下载和校验上万个图库文件可能花几分钟，看到 READY 再关闭窗口。安装器会访问 GitHub、PyPI、npm 官方仓库和 ICML，按需从 Playwright 获取 Chromium。它只使用这个账户的技能和独立运行目录，不改系统 Python、全局 npm 或 Codex 账号设置，不读取你的研究项目。主程序完成本地出图、图库、公式和稿件检查，最后显示 READY 才表示成功。网络失败可重试。不要只复制 skills 文件夹，图库和依赖由安装器下载。

安装后新开 Codex 本地对话。列表没刷新时重启 Codex。解压目录内的 `Start.html` 是可选启动页，首次安装请先双击 `Install-Windows.cmd`。完整的 2.1 或 3.0 原版升级时直接复用已有图库、浏览器和环境，不重新下载。原主控和安装记录会备份，失败会尝试回滚。

## 持续选题

新开本地 Codex 对话，选择 GPT-6.3 Astra 和 ∞ Persistent。可以用启动页生成指令，也可以直接发送这一句。

~~~text
$astra-research 目标 ICML 2027，本科生独作。请按本机算力自选最值得研究的方向，用发现模式跑 24 小时，只用获准的免费资源，交付可复核的英文匿名内部稿或研究报告。
~~~

给宽泛方向就会按发现模式执行。起点包含准备和检索时间。上例前 16 小时探索，后 8 小时用于确认、复算、审查和交付。小试通过先找反例。完成一题后，保留原始证据，接着验证下一题。队列空了就回到查新和找题。到复核时段停止扩题，按贡献、证据和可重复性整理各题，不能按最终测试成绩挑题。

新建发现项目默认启用接续，不需要手动输入 `advance` 或设置审查次数。只想完成首个合格题时说“第一题完成复核就停”。若方向不能改，说“固定课题，不换题”。跨领域迁移须说明假设，保留失败记录和备选。用户叫停、额度耗尽或确实没有可行路线时提前收尾，说明依据。

|首次建项|候选批数|本地执行|其中探索|书面审查记录|
|---|---:|---:|---:|---:|
|不指定时长|8|30|24|27|
|24 小时|96|294|288|291|

表中数字都是上限。书面审查条数按每批最多三个候选各一条，再给最终稿加三条估算。未指定时长时没有日历截止时间，直接进程总上限为 7200 秒。固定题和明确要求首个成果即停时默认仍有三条审查额度。

`研究记录.md` 展示当前题、已完成题、候补和下一步。中断后在同一工作区说“用 $astra-research 继续原课题，先查 status、check 和 recall”。会话负责提出新问题、审阅脚本和判断价值。CLI 保存台账与预算，接续时不会自行执行候选代码。关闭会话不会在后台常驻。模型和模式需要用户在 Codex 里选择。

原版 3.0 或更早的项目保留已有时限、额度和停止方式。若要把旧发现项目改为持续探索，明确说“将这个课题切到持续探索，保留起点和已用次数，按剩余任务调整书面审查上限”。详见下方选题规则。旧项目若已经到期，升级本身不延长时限。作者须核验真实研究结果、如实披露 AI 使用并自行决定是否投稿。

[选题规则](skills/astra-research/references/discovery.md) · [研究记录与预算](skills/astra-research/references/operations.md)

## 绘图与工具

- `$good-question` 用于开题和反例，`$good-story` 用于组织已有证据。写作、查新、基准及审稿方法保留在主控中。
- `$cns-figure-skill` 从真实 CSV 等原始资料生成定量图。保留绘图脚本、原始数据、误差口径和 PDF/SVG/PNG。CNS 的在线排版图库需要网络。
- `$figgenie-paper-diagram` 按内容检索本地 AI 和系统方向的论文图，再画原创方法图。支持公式、SVG、PNG、矢量 PDF 和可编辑 PPTX。原图仅供参考学习，不能直接复制为论文素材。遵守每篇论文和字体的许可，保留出处。可编辑原生 Office 公式还取决于本机的 Office 转换组件。
- EasyARIS 与 Absent Author 是主控按需使用的工具。已配 ICML 2027 样式和匿名模板。真正编译论文还需要本机 LaTeX 与 BibTeX。检索权限、模型、硬件和外部工具由自己的机器提供。

## 复查、升级和其他系统

- Windows 用户通常安装在 `%USERPROFILE%\.codex\skills`，配置了 `CODEX_HOME` 则遵循它。独立环境在技能目录旁边的 `astra-research-kit`。macOS/Linux 在解压目录运行 `python3 -I -B install.py`，使用 `~/.agents/skills`。Linux 还需系统图形库。优先使用 64 位 Windows 与 Python 3.12。本版本在 Windows x64 环境测试，其他系统和 Python 版本仅提供兼容入口。
- 让 Codex 代操作时，可以说“请检查当前目录的 install.py，先执行 --check。未发现同名冲突后运行安装器，看到 READY 后在新工作区验证 $astra-research 的 doctor、定量图和参考图检索。不要覆盖自定义技能。”
- 在本目录以 Python 3.10+ 运行 `install.py --check` 只查文件和冲突。`install.py --verify` 会对安装结果做完整的离线自测。正常执行 `install.py` 会安装，重复安装同版本会重新验收。旧 2.0 分享版识别成功时会备份主控，复用未变的两个技能并补齐绘图环境。2.1 或 3.0 原版离线升级不会重写其他四个技能。旧项目不强制迁移，明确接入时使用 `ideas --adopt`。自定义内容、有冲突的同名版本和重复安装都应先手动核对。
- 首次下载失败时请检查是否能访问上述来源。可按 `resources/sources.json` 的固定链接取得原仓库或官方样式的完整 ZIP，按清单中的文件名放入本目录的 `downloads` 子目录后重试。有文件哈希异常时先停止，重新获取可信原件。不要删除自己的技能来强行解决冲突。安装成功后可移走解压目录，保留安装包供复检。
- 来源与原始许可保留在各自目录中。[CNS](https://github.com/daydayup-xq/cns-skills/tree/57571e39dceb30406b45a828400663949811b37e) · [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill/tree/c136a6aeefc6f6fe11fc615a5199cca57be3322a) · [Good Question](https://github.com/Rimagination/good-question) · [Good Story](https://github.com/Rimagination/good-story) · [ICML](https://icml.cc/Conferences/2027/AuthorInstructions)。本包将上游技能连接到私有虚拟环境、浏览器与公式运行时，未打包论文原图、个人账号、模型、实验项目或你的环境配置。
