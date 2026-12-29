# 论文从立项到作者终审

新建论文项目用 `start --paper-workflow`。固定题用 fixed，开放选题用 discover。同名项目以原记录为准，看 status 返回的 paper_workflow。已有项目按能核实的事实补审，标记哪些指标是事后选的。不得重启已有任务以重置时限或伪装预注册。本文的 CLI 指[记录与实验](operations.md)里的 Python 入口。例子使用合成数字，仅示范格式。实际由当前会话主动查资料、写文件并执行命令。

3.5 新项目在相应步骤同时执行[匿名比较、实验核查与匿名包复跑](checkpoints.md)。同一个实验、问题或修订只登记一份证据。使用 direction 的最新状态，不重新组织一轮模拟评审。

## 先决定是否值得做

1. 保存原问题和实际决策。最近邻回溯不限年份，另查近期预印本、实现和修订。每个竞争方案核对原文位置、能否解决同一问题、匹配条件、已知局限。用 record 保存来源。找不到全文时保留不确定性。
2. 做最小反证。先按对方最有利的解释复述结论，再找能区分两种解释的低成本观察。把问题缩小到已有方法已能解决，或者只是更容易得评审高分，不能算新贡献。改题时说明仍能回答原问题的哪一部分。
3. 发现模式小试成功后，judge 的 deepen 记录 `"sources":["S001"]`、objection 和 response。至少有一个可定位的 primary 或 full 来源。写出方法差别与可能推翻增量的证据。证据不足时继续查，必要时 park。固定题保留原问题，如实写出否定结果。
4. 查看 status.planning。各阶段耗时中位数取最近最多五次。发现模式为确认和复算预留原有额度与估算耗时中较大者。estimated_pilots 是粗估，受剩余次数、轮数和墙钟约束。实际许可看 discovery 和 clock。三次连续淘汰或暂存会提示换思路，这只是调度提醒。回看 recall、failure_counts 和 recent_decisions。运行故障先排障，假设失败写反证，异常记录 observation、alternative、test。重试要写清新信息来自何处。不得延长授权时限。

## 冻结之前

新实证稿先完成 direction，选定两次运行后仍要按完整的开发历史核算机会。按 [分阶段说明](checkpoints.md) 在 plan 顶层补齐适用的稳定输入列、runtime 与 items。示例仅展示基础字段。

实证稿才需要本节。先在不接触确认集的条件下选定重要差异、主指标、统计单位、可接受误差和对照预算。自检须实际调用与确认相同的评价函数，对可手算的正确输入和刻意损坏的输入打分。另查无效输出、遗漏、重复、平局和异常分母。严禁把预期分数直接写成自检输出。

~~~powershell
& $python -B $cli run --project $p --phase baseline --script src/eval.py -- --self-test
& $python -B $cli run --project $p --phase baseline --script src/base.py --input data/dev.csv
& $python -B $cli run --project $p --phase explore --script src/new.py --input data/dev.csv
~~~

每次程序向环境变量 ASTRA_RESULT 指定的文件写 UTF-8 JSON。自检输出含 `{"controls":{"known":1,"broken":0}}`。后两份结果分别保留逐例值、调参日志和实际比较条件。比如

~~~json
{"comparison":{"trials":3,"conditions":{"data":"dev-v1","metric":"mean seconds","budget":"3 trials of 60s","hardware":"same CPU","precision":"fp32"}},"main":{"seconds":2.31}}
~~~

对照须涵盖能运行的强方案，使用相同数据、设备、版本、评估规则、搜索机会和停止条件。记录总算力、失败、缓存、预热、调参区间和种子。条件字段和 trials 由脚本报告，另查日志。名称相同不能证明实际公平。方法和基线各自用 --input 传实际开发样本索引。运行需要的代码或二进制依赖另留快照。结构化输入表应有稳定而唯一的样本 ID。多个样本若来自同一文档、任务或用户，增加来源组。不得用新的行号掩盖重复样本。

按 [operations.md](operations.md) 填完整 plan.json，再**合入**下列字段。两份示例假定实测依次得到 R001 至 R003，填写本项目真实编号。evaluator 必须与执行自检的入口内容一致，inputs 使用封存的样本索引。固定脚本、配置与资源版本另放 dependencies。

~~~json
{
  "split_keys":{"id":"sample_id","group":"document_id"},
  "audit":{
    "source":"S001",
    "delta":"相同输入长度和精度下，比较缓存失效后的耗时",
    "alternative":"先禁用缓存，排除基线多一次冷启动的影响",
    "controls":{"run":"R001","known":1,"broken":0},
    "baseline":"R002","method":"R003","scope":"matched",
    "precision":{"kind":"paired","basis":"开发集文档级配对差，目标半宽 0.1 秒","n":40,"dev_sd":0.3,"effect":0.1},
    "metrics":[{"keys":["main","seconds"],"check_keys":["recount",0],"unit":"seconds","atol":0.000001,"rtol":0}]
  }
}
~~~

- 支持 UTF-8 CSV、TSV、JSON 对象数组及 JSONL。未指定时识别 sample_id、example_id、record_id、item_id、id。按 ID、指定来源组和多列内容核对开发与确认，行序无关。不可解析文件需提供对应索引，核实索引与真实数据一一对应。split 返回覆盖范围，逐一核对 unindexed。跨版本改名、近重复和未登记访问仍要独立核实。缺索引时保留探索结论。
- matched 要求相同的开发样本、字段、条件和调参次数。无法匹配改用 separate，分开呈现成本与结果。写稿只能 narrow 或 park。
- paired 的 n 是独立对数。1.96 × dev_sd / √n 粗估区间半宽，与 effect 比较，不是功效分析。另核查小样本、相关、重复比较和偏态，合适时按组重采样或模拟。n 不能超过确认索引中的独立单位数。完整有限集合用 `{"kind":"finite","basis":"列明总体、穷举与精确核验办法"}`。仅描述当前样本用 descriptive 和 basis，禁止推断总体。禁止看过确认数据再改误差或主指标。
- 确认按原计划执行。使用另一份独立实现读取实际逐例输出，按 ID 配对，核对漏项、重复、同分、单位、分母与原始精度。对每个预先登记的主指标指定两个 JSON 路径，单位一致。复算用 `run --phase check --script src/recount.py --input runs/R004/result.json`。已结束分支还要加 --plan P001。脚本不同只能证明入口文件不同，复核人仍需排除共享错误和抄录结果。
- 分开看 status 和 agreement.status。主指标误差容限为绝对误差加确认值绝对值乘相对误差，默认均为零。3.5 新论文项目还要求按封存 ID 对齐原始逐例结果，汇总与逐例都一致才算 match。旧项目的 match 只说明已登记指标在误差内。replay 仅为同脚本复跑。mismatch、unverified 或 unlinked 要检查代码与输入，保留原失败记录，修复后从原始数据独立重算。不得改动原始输出或把复算当成新证据。用 record 登记 observed 主张，files 包含对应确认或复算输出。

## 写正文前

固定题证据齐全、发现模式结束探索进入交付时，先选主表和真正保留的主张。执行 `CLI brief --project $p --file brief.json`。所有字段用实际内容替换。

~~~json
{"question":"哪些负载在冷启动后仍能受益？","closest":"S001","delta":"补测文档级失效场景","objection":"差异也可能来自预热","answer":"两边都禁用预热后重算，列出对应数据和差异","remaining":"仅限登记的文档分布和设备","claims":["C001"],"kind":"empirical","decision":"narrow"}
~~~

kind 可为 empirical、theory、survey。理论稿和综述分别用 theory 和 literature 主张，重点核对证明、适用条件或相反证据。write 才按原范围写，narrow 按剩余贡献收窄，park 暂存。以返回的决定和 blockers 为准。阶段切换后按[成稿核查](postdraft.md)继续，研究依据、复算结果或核心主张变化先更新 brief，再重扫稿件。核对时分开读稿和查证。没有独立视角时如实标 self。不同评审有分歧时回到证据，不取平均分。HOLD 一直保留。

## 收到真实审稿意见后

只有作者提供真实评语且要求起草回复时才执行。将当时送审版本和评语原件单独存档，不覆盖现有证据。另按原序整理 UTF-8 意见文件，每个非空行一条完整意见，核实与原件一致。仅在本地执行 `CLI rebuttal --project $p --file response.json`。

~~~json
{"manuscript":"archive/submitted.pdf","reviews":"archive/points.txt","items":[{"quote":"Please specify the timer resolution.","state":"clarify","reply":"The timer records microseconds.","location":"Appendix A, paragraph 2","files":["archive/submitted.pdf"]}]}
~~~

逐条原文匹配。clarify 和 correct 要附依据，experiment 和 unresolved 保留为未决。把已完成的修订与拟议补实验分开。不得把新增实验写作预先计划，不延长原有实验授权。按当届规则核对篇幅、保密与允许提供的材料。命令只生成答复草稿，由作者核实并决定是否发送。
