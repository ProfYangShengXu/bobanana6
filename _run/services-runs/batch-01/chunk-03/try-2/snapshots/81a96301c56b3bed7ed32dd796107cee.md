# AOCI 自举产出（导出件）

共 **33** 条。来源：`.aoci/runs/batch-*/entries.json`。
这些条目已由 bb6 块产出并通过 chunk 级检查（`ENTRIES_OK`），
尚未写入 aoci 正式索引 —— 提交层停在 governance 闸门（cognition volume 为空）。

格式：`path[标签]: F:事实 | R:引用 | A:动作 | S:反例/纪律`

## `.gitattributes`

```
.gitattributes[FC5T]: F:声明 git 换行策略：文本统一 LF 检出并覆盖 autocrlf 重写，二进制自动检测不改动，保证 AOCI baseline 逐字节比对在跨平台 checkout 后仍一致 | R:code:.gitattributes | A:* text=auto eol=lf | S:baseline 按原始字节比对，任何 checkout 端换行重写都会让整棵树判为过期；二进制文件由 git 自动识别并保持原样
```

## `.gitignore`

```
.gitignore[FC5T]: F:声明仓库忽略规则：排除 Python 构建产物与字节码、虚拟环境、测试与类型检查缓存、验收跑产物与日志、现场记录层及机器绑定本地配置 | R:code:.gitignore | A:acceptance/**/input/*, acceptance/**/truth/*.json, acceptance/**/_run/, out/, *.log, .bb6/ | S:验收跑的产物与每次 run 落在 workspace 的 .bb6/trace 属现场记录而非产物，均不入库；.codex/config.toml 为机器绑定配置，禁止提交
```

## `13f-AB差距归因-20261006.md`

```
13f-AB差距归因-20261006.md[SG5T]: F: 归因 13f 任务 A 臂（bb6 直跑）与 B 臂（Hermes 子代理）的产出差距：B 臂 8 个产物，A 臂 0 个；记录 A 臂 4/8 块失败形态、取证过程与无数据根因。 | R: code:checks/test_outputs.py,code:小模型采访设计-找壳的调优点-20261004.md | A: 0 一句话答案 | S: 判据为官方 checks/test_outputs.py 的 51 条不变量，挂在官方沙箱容器里跑，挂载 /input/checks、/app/data、/app/output。
```

## `AB实做-含实验设计错误自述-20261004.md`

```
AB实做-含实验设计错误自述-20261004.md[SG5T]: F:记录一次A/B实验：提示可跑测试在无工具裸模型上不改变行为；自述实验设计错误并收窄结论，给出复现路径与把v2接入bb6的下一步 | R:- | A:- | S:裸模型无工具，推论给了提示也不用⇒模型的账不成立；v2缺陷不跑测试撞不到；temperature 0不保证同prompt同结果
```

## `AB设计-单个agent会不会自己跑测试-20261004.md`

```
AB设计-单个agent会不会自己跑测试-20261004.md[SG5T]: F:设计单个agent跑代码任务的A/B实验：A版task不提验证，B版同位置只加一句『仓库里有测试，可以跑 python -m pytest』，其余全同；判据用同一套C-hidden-tests、同窗同模型同轮数，且不因提示而放宽 | R:- | A:- | S:必记中间读数：是否真跑过测试（看工具调用记录）、跑了几次、末次结果与提交是否一致；四种结果的结论事先写定：A挂B过=壳的账（task模板加验证手段一节），都挂没跑=模型的账，B跑了没修对=另开调优点，A过B过=题没区分度要加题
```

## `AGENTS.md`

```
AGENTS.md[SG5T]: F:面向本仓库 coding agent 的开发指引，指明先读哪份文档、SDD 规格先行纪律、state 与消息的边界、commit 与凭据规则及拿不准时的优先级顺序 | R:code:架构设计.md,code:实现规格.md,code:FORK-NOTES.md,code:docs/constitution.md,code:docs/reference/judgement.md | A:- | S:没有规格不许改；改了设计文档要两份同步；推断结论必须标注 [待验]；文档用中文、代码与注释用英文；凭据只走 env/secrets 绝不入库
```

## `FORK-NOTES.md`

```
FORK-NOTES.md[SG5T]: F:Hermes agent loop 到 bobanana6 worker 的 fork 决策笔记：记录 agent 包规模、四类取舍与防御分支事故依据，附 6 份子代理索引与源码副本路径；主循环仅 1835 行，worker 场景最小内核几百行 | R:code:conversation_loop.py, code:tool_executor.py, code:turn_recovery.py, code:context_compressor.py, code:prompt_builder.py | A:_LoopState、_run_phase、_run_api_retry_loop | S:Hermes 为 MIT 许可，fork 须保留上游 LICENSE 与版权声明并在 README 注明派生；复杂度在上下文压缩（约 10332 行）与故障恢复（5561 行）子系统
```

## `LICENSE`

```
LICENSE[ZG5T]: F: 声明本项目的 MIT 许可条款，版权人 ProfYangShengXu（2026），允许自由使用、修改、再分发与商用，条件是保留版权与许可声明，并按现状提供、不附任何担保。文末注明项目包含来自 Hermes Agent（NousResearch/hermes-agent，同为 MIT）的衍生代码。 | R: code:src/bobanana6/agentloop/LICENSE.hermes | A: - | S: 上游许可文本保存在 src/bobanana6/agentloop/LICENSE.hermes，引用衍生代码时须指向该路径，不要把上游声明误并入本文件正文。
```

## `README.md`

```
README.md[SG5T]: F: 项目自述入口：给出架构总览（模型块并行干活，判定内核零模型、确定性、可复算，含块级/装配/归因三层判据，产出可解释报告）；声明 MIT 许可与派生来源。 | R: - | A: - | S: agentloop/ 派生自 NousResearch/hermes-agent（MIT），保留上游版权文本，fork 边界见 FORK-NOTES.md；未接线项：join_truncated_parts/continuation_overlap_length 无调用方，PROGRESS_RULER 无读者
```

## `ResearchPort落地报告-20261020.md`

```
ResearchPort落地报告-20261020.md[SG5T]: F: 记录 bb6 研究类任务（信息采集+总结）的实施落地：研究问题转成一批带元数据的 Snapshot，快照、溯源、写区、判定四套机制零改动，块级工具面零新增，附验收 JSON 结论 | R: code:pyproject.toml | A: Snapshot | S: 验收为 passed 5, total 5，含 middle_hook 试图提升为 T1 仍保持 T4 的反证项
```

## `StartLux-Decision接入bb6-三轮实验记录-20261004.md`

```
StartLux-Decision接入bb6-三轮实验记录-20261004.md[SG5T]: F:评估用概率决策模型替换或补充bb6规则判定器的可行性实验记录，覆盖环境搭建、三轮真实决策场景实跑、读数逐字记录与结论。 | R:- | A:- | S:核心问题是在规则判不了的两可场景能否给出有用分布，而非模型准确率。
```

## `agentloop-缺口-vs-AIE3672.md`

```
agentloop-缺口-vs-AIE3672.md[SG5T]: F: 以 AIE3672 课程判据对 agentloop 现有七文件做设计审查，列出结构性缺失与扩展现有文件的落点清单，最紧要三条为并发与调度层、checkpoint 恢复、责任归因 | R: - | A: - | S: 课程判据指方向不构成证据，本篇是设计审查而非实测结论，层级声明写在文档开头
```

## `code.run先落盘再跑-20261009.md`

```
code.run先落盘再跑-20261009.md[SG5T]: F: 方案 B 设计与验收记录：code.run 从贴代码即跑改为先落盘再跑，代码成为可被 files.patch 定点修改的磁盘对象；载明落盘约定（_code/<块id>/step-NNNN.py、序号单调不复位）、四条审计修复（元数据键前移、块级序号延续等）与八项判据结论 | R: code:services/workspace.py, code:core/ports.py, code:services/registry.py | A: run_code, _save_code, _tail_page, IGNORED_PARTS, CODE_DIR, build_registry | S: 落盘规则由壳定、模型不许选；目录排除用窄分量 _code/<块id>/ 而非宽 glob；reset 不重置序号也不删文件；_code/ 不进产物对账（ledger.changed() 不含它）；序号不用时间戳以保可复现
```

## `code.run删除-20261009.md`

```
code.run删除-20261009.md[SG5T]: F:记录删除 code.run 的变更报告：基表、注册表、部署开关与 _Code* 实现四处删净，files.write/files.patch/shell.run 描述改指 shell.run，工具面 19→18，测试 1173 passed、arch_guard 41 与 ruff 绿 | R:code:tests/test_services.py, code:tests/test_tool_face.py, code:tests/test_workspace_told.py, code:tests/test_patch_edits.py, code:tests/test_traces.py | A:- | S:实测 BOBANANA6_CODE_RUN=off 时 code.run 0 次、shell.run 72 次，开关默认开即兜底即默认路径；任务书 §二能力对照有一条不成立：shell.run 无 full_output_path 换页，头截 4000 字符、默认 60s 超时
```

## `contracts/aoci-batch.yaml`

```
contracts/aoci-batch.yaml[FC5T]: F:单批 AOCI 作者化契约：声明任务目标、素材来源、交付物 schema 与 E-schema 硬约束，占位符由 tools/aoci_selfhost.py 按批渲染后成为可执行块 | R:- | A:- | S:entries 即答案 rows 候选，E-schema 检查读的是答案自带的 files payload（entries.json 字符串），不是模型另行写盘的文件
```

## `contracts/aoci-ontology.yaml`

```
contracts/aoci-ontology.yaml[FC5T]: F: AOCI 自举任务的最小本体声明文件，定义 domain aoci 与 version 2026.1，声明 entries.json 会用到的概念：path、entry、summary、F/R/A/S、object_ref、source_sha256，并固定时区 Asia/Shanghai。 | R: code:src/bobanana6/adapters/ontology.py | A: load_ontology | S: units 与 definitions 均为空映射，concepts 全部为 kind entity，calendar.timezone 取 Asia/Shanghai。
```

## `docs/AOCI.md`

```
docs/AOCI.md[SG5T]: F:仓库AOCI认知操作手册，从AGENTS.md搬出（2026-11-22，内容未改）；定义aoci.txt作为面向模型的结构化认知索引，说明Header、目录段与Entry如何组成完整仓库索引，以及建立、生成、恢复、Curation等流程入口与最小使用方式 | R:code:AGENTS.md | A:aoci.txt | S:本文是AOCI怎么用的操作说明，不是agent行为规则；行为规则在AGENTS.md §1–§9。受管理内容变化时通常只维护受影响的Entry，不重生成整个索引；专项流程只按对应Guide或工具返回的指令执行，不预加载不自行重建
```

## `docs/bb6-改动-v1.md`

```
docs/bb6-改动-v1.md[SG5T]: F:bb6改动文档v1（契约作者+单块能力），依据bb6-改动规格-v1.md逐条file:line核对实际代码，只写改什么/改在哪/怎么判，不改代码；划定bb6harbor/bb6_agent.py不在本仓库的边界与双落点规则 | R:code:../bb6-改动规格-v1.md, code:contract/parser.py, code:/root/bb6harbor/bb6_agent.py | A:Bb6Agent, SplitPlan | S:锚定revision bobanana6@5f7b74b与bb6_agent.py（526行，md5 c903f4eff79b342e4d4044f29b6eafb4）；写yaml之前的动作须在/root/bb6harbor单独交付，本仓库把同一不变量落contract/parser.py；file:line校验只做存在+行号在范围内（误报34–63%），验收只认可执行pytest节点
```

## `docs/history/2026-10-阶段记录.md`

```
docs/history/2026-10-阶段记录.md[SG5T]: F: 记录 2026-10 之前的项目阶段演进、bobanana6 主线 21 步端到端跑通状态，以及验收即调优工具、四条调优点判据与采访防污染原则。 | R: code:架构设计.md,code:实现规格.md,code:FORK-NOTES.md,code:agentloop-缺口-vs-AIE3672.md | A: 阶段记录（2026-10 之前） | S: 建验收集看架构设计 §15 与 §5.3 加实现规格 §14；调单个 worker 能力看架构设计 §5.2；两份主文档必须一起看。
```

## `docs/prompt/D6-D8-progress.md`

```
docs/prompt/D6-D8-progress.md[SG5T]: F:按commit追加D6/D8进度：记录每步files、red/green/reverse/full读数与notes；D8c菜单切换被回退BLOCKED，批三默认short菜单并修正压力题生成卫生 | R:code:docs/prompt/D6-D8-progress.md | A:BB6_TOOL_MENU | S:commit栏在commit时回填；无skip/xfail，read-gate判据未放宽；两类菜单均1863 passed，全量跑完git status --porcelain acceptance/stress/为空
```

## `docs/prompt/D8c-classification.md`

```
docs/prompt/D8c-classification.md[SG5T]: F:复核上轮121条红测的迁移分类：给出五种P0状态的红测数（54/45/52/156/113），钉住根因——短菜单下提示词必须改说短名，真正要迁移的是52条，并给出三批落点与首条要钉的族映射断言 | R:- | A:- | S:三批落点：批一=P0（族映射从能力现算+BB6_TOOL_MENU开关+短名渲染+门镜像），删1/迁39/增3；批二=行为类迁约12；批三=默认切short留legacy对照；先钉断言：同一组能力下short与legacy族集合必须相同，只有sources的块族为sources+task
```

## `docs/prompt/constraints-example.md`

```
docs/prompt/constraints-example.md[SG5T]: F:展示 constraints.checklist 六条契约的写法与渲染产物：每条含 rule/example/counter 三行，渲染为 <constraints> 段并说明其注入位置与解析失败行为 | R:code:produce.render_constraint_checklist | A:render_constraint_checklist | S:checklist 缺失则整段不出现；任一条缺 example 即 ContractParseError 启动期拒，非 warning；Entry 必须单行且字段内无竖线
```

## `examples/ontology.yaml`

```
examples/ontology.yaml[TQ4T]: F:credit-risk 领域最小示例本体：声明 domain、version 与 obligor、pd、amount 三概念及 units、pd 的带版本定义与边界情形，供结构校验与语义自洽检查使用 | R:code:ontology/schemas/ontology.schema.json, code:core/ontology.py | A:- | S:写法须与 ontology/schemas/ontology.schema.json 一致；pd 按债务人主体计不按账户计，edge_cases 含重组后重新起算与逾期 90 天视同违约，时区 Asia/Shanghai
```

## `examples/panel.csv`

```
examples/panel.csv[TQ4T]: F: 提供示例信用组合面板数据，作为示例流程的输入契约：首行为表头 obligor,pd,amount，随后每行一条债务人记录，pd 为违约概率、amount 为敞口金额。 | R: - | A: - | S: 数据逐字为 A-001,0.011,1200000；A-002,0.024,800000；A-003,0.007,400000，共 3 条记录；读取时以表头 obligor,pd,amount 定位列，勿假设其它列名或行序。
```

## `examples/task.yaml`

```
examples/task.yaml[TQ4T]: F: 端到端最小示例任务（task_id example-panel）：单交付物 out.csv（obligor:str, pd:float, amount:float）、单源 panel-2026q1:panel.csv、硬约束 C-rows 与 C-prov、limits.max_rounds:3，走完整判定链路。 | R: code:tests/test_runner.py | A: deliverables.out.csv, constraints.C-rows, constraints.C-prov | S: sources 的 locator 相对任务目录而非仓库根，写错时表现为 sources 门被拒而非路径错误；本示例只覆盖 2026Q1，无跨期数据
```

## `pyproject.toml`

```
pyproject.toml[FC5T]: F: 声明项目构建与 pytest 配置：pythonpath 为 [., src]，测试直接从 src 导入 bobanana6，无需安装或构建即可验证内核 | R: - | A: - | S: testpaths 为 [tests]；注册 arch_guard（确定性、无模型、无网络的架构纯度守卫）与 acceptance_smoke（仅用 fakes 的内核端到端冒烟）两个 marker，验收集按 spec §14 以包形式导入，故 pythonpath 必须包含 .
```

## `shell.run补四条-20261009.md`

```
shell.run补四条-20261009.md[SG5T]: F:为shell.run补回截断换页、头尾预览加全量落盘、描述写明默认超时、超时收整棵进程树四条能力的改动记录。 | R:- | A:- | S:落盘文件不进产物，落盘失败时返回全量正文且truncated为False，绝不出现截断后取不回。
```

## `src/bobanana6/__init__.py`

```
src/bobanana6/__init__.py[ZG5T]: F: bobanana6 包根，本单元只暴露稳定侧 bobanana6.core，触环境的模块留待后续单元 | R: - | A: core | S: 模型、网络、契约解析与 CLI 组装点等触及环境的部分禁止从此包根导入，__all__ 仅含 core
```

## `src/bobanana6/__main__.py`

```
src/bobanana6/__main__.py[EG9T]: F: python -m bobanana6 的模块入口边界：仅负责把命令行参数转交 cli.main 并以 SystemExit 上抛退出码，无任何业务逻辑 | R: code:src/bobanana6/cli.py | A: main, SystemExit | S: 真正的工作全在 cli.py，入口本身不解析参数；直接运行该模块时以 main(sys.argv[1:]) 的返回值作为进程退出码
```

## `src/bobanana6/adapters/__init__.py`

```
src/bobanana6/adapters/__init__.py[IN7T]: F:实现 core/ports.py::LLMClient 与 OntologyPort 的易变侧适配：OpenAICompatibleClient、离线 ScriptedClient 与 EchoToolResultClient、TokenRateLimiter 与本体起草，只做协议转换不做判定，判定永远在 core | R:code:core/ports.py, code:core/ontology.py | A:OpenAICompatibleClient, ScriptedClient, EchoToolResultClient, TokenRateLimiter, DraftingOntology, FileOntology | S:本包不 import core.kernel/checkers/split/assemble/consist/ontology/capabilities/provenance，由 tests/test_arch_guard.py 的 test_adapters_* 守着；起草出的本体是候选，语义校验由装配点调用 core/ontology.py 完成
```

## `src/bobanana6/adapters/offline.py`

```
src/bobanana6/adapters/offline.py[IN7T]: F:离线与 CI 用的确定性 LLMClient 替身：ScriptedClient 按固定脚本重放响应且末条重复，EchoToolResultClient 在无工具结果时经菜单声明的读取入口取块的授权来源，再把工具结果负载作为最终答案返回 | R:code:src/bobanana6/core/model.py | A:EchoToolResultClient, ScriptedClient | S:注册表决定替身可读哪个来源，替身自身不做授权判定；非 JSON 对象的负载原样返回不重编码
```

## `src/bobanana6/adapters/ontology.py`

```
src/bobanana6/adapters/ontology.py[IN7T]: F: OntologyPort 的两个实现：FileOntology 复用冻结的手写本体文件，DraftingOntology 经一次模型调用产出本体候选；候选必须通过与手写文件相同的结构化加载器，再交由 core/ontology.py 的 validate_ontology 校验。 | R: code:src/bobanana6/core/ontology.py | A: DraftingOntology, FileOntology, OntologyDraftError | S: 模块不导入任何 judgment 组件；草稿为空或解析失败时抛 OntologyDraftError，JSON 草稿走 load_ontology 的 YAML 同一加载路径，source 记为 <draft>。
```

## `src/bobanana6/adapters/openai_compat.py`

```
src/bobanana6/adapters/openai_compat.py[IN7T]: F:OpenAI兼容的LLMClient适配器，只做协议翻译：HTTP进、ModelResponse出；配置从env读取（BOBANANA6_BASE_URL/_API_KEY/_MODEL，回退OPENAI_*拼写）；HTTP传输用urllib，代理由环境自动带上 | R:code:src/bobanana6/core/model.py, code:src/bobanana6/adapters/rate_limit.py, code:src/bobanana6/adapters/tool_names.py | A:ModelResponse, TokenRateLimiter | S:模块内不含任何判断逻辑：不知道什么是好答案、不检查约束、不判定block是否通过；代理规则与sources/一致，从不清除代理设置；公开DEFAULT_429/RPM/TPM等限流常量与LLMConfigError、ToolNameMap
```
