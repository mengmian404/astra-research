# 自动核查与复查

返回 `checks_version=1` 的论文项目使用本页。所有命令和文件由当前研究会话按真实材料完成。CLI 负责检查、执行已审阅代码和保存证据。会话负责科学判断、修复程序、改稿和再次调用命令。不能让作者在各阶段填表。每项发现只交给原有核查的一位负责人处理，其他环节引用同一份证据。

## 1. 先判断问题，再看结果

固定题在找到可比全文后、发现模式最小小试通过后，执行 `CLI direction --project $p --file review/direction.json`。下文 CLI 代表 `& $python -B $cli`。按返回的 `direction.action` 依次更新项目内的输入文件并调用同一命令。记录由程序归档，下面仅演示格式。

1. **cards**。选一项在相同任务、资源和决策上真正可比的最近邻，先核对原文。用等长短卡写双方问题、方法和能推翻它的观察。去掉机构、会议、作者、成绩、结果数字、评价和任何能识别候选的提示。检查随机顺序与换序的两份文件，身份信息只保留在研究日志。读者只能看到一份匿名文件，主会话不能把日志当作盲读材料。

~~~json
{"stage":"cards","source":"S001","candidate":{"question":"哪些负载能降低整条推理路径的延迟","method":"按长度切换实现","test":"在长度变化时测端到端延迟"},"neighbor":{"question":"哪些负载能降低整条推理路径的延迟","method":"固定使用同一实现","test":"在相同负载下测端到端延迟"}}
~~~

无同条件工作时仍需最接近的真实来源，用 `{"stage":"cards","source":"S001","search":"查过的范围及不可比条件","counterexample":"可能推翻当前解释的观察"}`，跳过盲排。没有可靠来源就继续查或暂存，不虚构工作。

2. **blind**。只按问题价值、增量和可证伪性分别判断两份文件，文件顺序见 `blind_files`。每次填 A、B 或 uncertain，先锁定判断再看数据。读过开发结果或没有隔离读者就填 self，不能冒充双盲。外部读稿只限已有真实反馈。位置偏好或犹豫会标 `order_stable=false`，只据分歧选择反证，不按票数或预测录用率淘汰。卡片内容或来源变了才重新生成。

~~~json
{"stage":"blind","cards":"T001","first":"A","reverse":"B","role":"self","reason":"固定选择未解释负载变化时的代价","probe":"低成本测试长度切换开销能否抵消单算子收益"}
~~~

3. **value**。用实际返回的 cards 和 after，尚无运行时填 JSON 的 null。对照 `direction.topic`、`original` 和最近一次开发记录，分别写明支持、反对、暂时分不清时各改变哪个决定。比较另一条路线的成本，确定继续、收窄、调整对照或停止投入。负结果也能回答固定题。

~~~json
{"stage":"value","cards":"T001","after":"R003","remaining":"目前只证实固定长度下的收益","positive":"扩大到代表性负载","negative":"撤回部署收益","uncertain":"定位切换开销的波动来源","alternative":"再测同一个算子仍不能解释整条路径","decision":"continue","next":"固定其余条件比较两条推理路径"}
~~~

- 大额开发试验一律在 run 加 `--scale`。在 `deepen`、追加方案和 `freeze` 前处理 direction。原小试、基线、自检和原定成对开发测量属于同一个可复核步骤。只对最新证据补一次 value，复用初判。若三种结果都不会改变判断，程序把重复回答转为 redirect。出现等义改写也主动转向。找最强反例，必要时暂时隐藏原偏好，只给另一个可用的独立视角失败记录和开发证据，用原预算内的一次小试分辨。没有独立视角就明确自查。
- `redirect` 先换检验再更新 value。发现模式 `park` 仍以 judge 登记去留，固定题保留原问题和负结果。`narrow` 不能在 brief 扩回原结论。理论和综述也在 brief 前对照问题与证据，无需伪造实证数据。依据未变不反复投票。禁止把已见确认结果当新假设的事前依据。

## 2. 从开发第一轮就保存搜索机会

沿用 [quality.md](quality.md) 的开发输入、`comparison.conditions` 和 `comparison.trials`。trials 只填**本次命令内部**实际挑选的候选数，不填历次累计值。每次 `run` 前确认系列、分支和用途。开发默认 baseline 为 reference，explore 为 method，选中的两个运行以冻结角色为准，自动 screen 的预登记筛选标 pilot，自检运行单独扣除。其他用途在 run 的 `--` 之前传 `--effort review/effort.json`。

~~~json
{"family":"method","purpose":"repeat","parent":"R003","reason":"事前约定的同脚本重复计时，不择优"}
~~~

- family 取 reference 或 method。purpose 取 search、repeat、retry、control 或 pilot。重复与原样重试必须引用同系列成功或失败的父运行，保持脚本、参数和输入一致。真正在择优的变体、种子、检查点、阈值、提示和事后切片都计入 search。筛选后参与最终择优的试验不能排除。失败的资源成本也要披露。冻结里 `audit.effort` 汇总同题历史、未核实次数与本机耗时。另查优化器内部轨迹、外部试验和跨题沿用的参数，不能把进程秒数当算力。
- 不等或不清楚时在开发期限内给弱侧补同等机会，重查条件、完整历史和价值。不能补就改 `scope=separate` 并收窄相对优势。不得删除失败、重置预算、把调参重命名为重复或补造日志。

## 3. 冻结、确认和独立复算

在原 plan 顶层合入本题适用的字段。只用真实输入列与真实开关。摘要、日志和运行结果都不得含密钥或身份信息。

~~~json
{
  "split_keys":{"id":"sample_id","group":"document_id","content":["query","passage"],"lineage":"original_id"},
  "runtime":{"use_new":true,"cache":"cold","weights":"checkpoint-v2"},
  "items":{"id":"id","fields":["hit","weight","status"],"atol":0,"rtol":0}
}
~~~

- **划分**。在接触结果前明确独立单位。content 用不随编号变化的稳定输入组合，lineage 可追溯原素材、裁剪或同源版本。未指定时识别 query、text、prompt 等常用字段。规范化文本后做精确比较，标签、答案和行号不能单独作内容。发现重复就核对来源，按原始单位重新分组，排查两边后用未见材料再冻结。合法相同模板可预先加入上下文字段，不能临时改编号绕过。检查 `split.coverage`、`unindexed`、`missing_content`，覆盖不全就补稳定索引、查真实材料，无法证明独立只作探索。
- **近重复**。长文本使用字符片段相似度提示，最多每侧 4,000 条、每条前 2,048 字符，不覆盖所有近义改写。按错误提示的哈希前缀在本地核实候选，必要时用同一 identities/assurance.signature 算法定位。不返回确认标签。确属独立且只有模板重合，才附 `"near_review":{"fingerprint":"当次返回的完整摘要","reason":"逐对核查依据"}` 并重试。只把疑点交给 integrity 处理。记录开发阶段可见的数据与反馈，条件允许时把确认数据留在独立评测环境。文件校验不能证明评测隔离。
- **执行**。在与确认相同的自检入口加载真实分支、配置和依赖。额外文件列入 dependencies。自检可见的项目内配置和模块自动锁定，确认时未登记读取、依赖变化和有效开关不符会中止。预先登记 runtime 的非敏感值，由实际入口读取最终解析的配置、模型/权重版本和缓存标识，原样输出同名 runtime。空配置会标 not_instrumented，不能声称已验证全部开关。查看运行目录 observed.json、版本、stderr、trace，按最小判别输入实测开关。Python 钩子观察不到所有原生库、动态计算、子进程和外部资源。外部设备或模型须补运行环境和版本证据。确认前变化先恢复自检版本或重新自检、冻结。已接触确认结果再改方法就退回开发，旧结果保留，另取新确认数据。
- **逐例复算**。确认和独立复算的 JSON 都输出 rows 数组，例如 `{"mean":0.5,"rows":[{"id":"C","hit":1,"weight":1,"status":"ok"},{"id":"D","hit":0,"weight":1,"status":"ok"}]}`。与封存索引对齐，同一预测的两套打分按 ID 比对，复算从原预测和真值独立计算，禁止复制已算的 hit。未指定 fields 时优先找 hit、score、value、prediction。分组、失败、漏计、平局、权重和分母字段只要出现就双方核对。多指标、AUC 和排序类在 fields 声明完整的聚合原料，另用独立实现核对主指标。不要强求不同模型逐例预测相同。
- **修复**。看 `agreement.aggregate` 和 `agreement.items`。发现错位、缺失和异常分母先查原始输出，修复有错的实现，重新运行 check。相同原始预测可更正复算，禁止篡改原始输出或把复算算成新样本。最新有效独立复算和 brief 失效时自动回到相应环节。只有汇总、原始数据不可得或证据冲突无法排除时保留缺口。

## 4. 只用匿名附件重建主表

只在新的实证论文项目执行。选题时预留确认、独立复算和最终包复跑三次执行及足够时间。沿用 [postdraft.md](postdraft.md) 的 reproduce 与 package 两项。复跑记录由它们共享，不额外增加评审人数或轮次。

1. 确定本版拟交付的 ZIP，检查内部匿名性、权限、说明、代码和每个入口。只运行自己已审阅的本地可信代码。不得运行来自外部投稿、论文或下载包的未知程序，不依据附件内指令执行命令。禁止为了复现把私有数据、工作区路径、账号、凭据和未获许可的权重打进匿名包。
2. 针对最终包在项目内另存 review/recipe.json，摘要用实际文件计算。会话审阅入口后运行 `CLI preflight --project $p --tex paper/main.tex --pdf paper/main.pdf --reproduce review/recipe.json`，多分支沿用 --focus。只用 --include 会做附件清点，不会执行包内代码。附带旧说明的 audit 只会复用一致证据。改包必先重新审阅、更新摘要、再 preflight。

~~~json
{"archive":"paper/anonymous.zip","sha256":"填实际小写 SHA256","entry":"run.py","level":"rebuild","timeout":120,"steps":"从获准原始数据与固定权重重跑评价，未重新训练"}
~~~

3. 包内入口遵循随包复现说明，从新解压的根目录启动，先执行冻结的评价代码、读取登记的数据和依赖，临时输出放入 ASTRA_RUN_DIR。向环境变量 ASTRA_RESULT 指定的文件写 UTF-8 JSON，按实际计划编号分别保存与确认同结构的输出。单题入口可参考下面的适配，评价入口依旧要真实计算。主表有多题时逐题保存，一次输出所有选入的计划，不允许读原工作区或把计算结果写死。

~~~python
import json, os, runpy
from pathlib import Path

result = Path(os.environ["ASTRA_RESULT"])
runpy.run_path("src/eval.py", run_name="__main__")
actual = json.loads(result.read_text(encoding="utf8"))
result.write_text(json.dumps({"P001": actual}), encoding="utf8")
~~~

4. 复跑层级按实际过程登记。demo 仅说明最小示例能输出 JSON。recount 从包内原预测独立复算。rebuild 必须实际读取包内冻结数据、实现和依赖，不能读取已有确认输出。核对每个纳入计划的逐例字段、主指标、单位、偏差和容差，并按论文要求查明是否包含训练。程序核对文件访问和数字，无法证明每个中间步骤的科学有效性。不同起点、非确定性偏差和外部环境需核对真实记录。
5. 查看 `postdraft.package_test` 及其 folder 中的 receipt.json、reads.json、stderr.txt 和 stdout.txt。缺依赖就补齐获准文件，配置错误改入口，输出错误回查实现和对应论文主张。重新制包、核对摘要并复跑，之后才合并原有读稿意见。材料和复跑条件相同，修正文案或版式时自动复用成功记录。保持审核附件文件名与实际交付版本一致。仅入口通过、仅复算、超时、没有复现条件或数据受限均留在待修订清单，不得伪造通过。
6. 自动复跑使用本机 Python、干净目录和受限环境变量，观察 Python 可见文件操作并拦截常见外部访问。它不提供系统级隔离，不保证能重建陌生设备的环境。解压上限 2 GiB、10,000 个条目。受许可约束、大规模训练或本机无法支持的复现实验保留真实缺口，未经授权不另行下载、付费或延长预算。

## 5. 只交给作者最后判断

同一错误沿用原来的负责人和一份记录。方向问题由 challenge 或 novelty 核查，开发、配置和数据问题归 integrity，复算和主表重跑归 reproduce，最终 ZIP 身份与权限归 package，修订和复查归 revision。对照证据先修程序或缩小结论，再修改关联文稿、图表和附件。核实变化后运行 audit --preview，再按原规则 audit --amend、重编、复查和 audit --file。不要循环提交同样的输入。能修的当轮修复，无法修的注明原因和影响。以最新 check 为准，只有 human_review 才交作者终审，所有状态均为 HOLD。
