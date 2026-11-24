# 从后端转 AI Agent：8 阶段学习攻略（12 家大厂要求反推 · 2–3 个月具备投递能力）

> 适用对象：有后端基础（Java/Go/Python 任一，写过接口、用过 DB/缓存/MQ），没做过 Agent 或只跑过 demo，目标 2–3 个月内投递 AI Agent 岗 / LLM 应用岗。
> 依据：`jd-matrix.md`（12 家 JD 要求）、`interview-bank.md`（Q001–Q138，本攻略用 `Qxxx` 交叉索引）、`system-design.md`（F1–F15 答题框架，本攻略用 `Fxx` 交叉索引）。
> 引用口径：`来源ref:行号`，行号按 `sources.read` 的 1-based 计数，与另外三份材料完全一致；只写读到的，没读到的在文末《语料边界》点名。

## 0. 先看结论：优先级分层（时间不够就按这个砍）

**必问（不准备必挂，占你 70% 时间）**

| 模块 | 为什么是必问 | 主要出处 | 对应阶段 |
|---|---|---|---|
| Agent 是什么 / ReAct / 单 Agent vs 多 Agent | 这是筛人门槛，不是加分项；「吃透 Agent 概念可筛掉 80% 候选人」 | `hunt-alibaba:3:77`、`hunt-huawei:3:117` | 阶段 1 |
| Function Calling 与 MCP（含 Skill、权限边界） | 12 家里 MCP 是唯一被反复点名的新协议，且是「demo 能跑」到「能上线」的第一道坎 | `hunt-alibaba:1:27`、`hunt-bytedance:1:23-25`、`hunt-tencent:1:33` | 阶段 2 |
| 上下文工程与记忆 | 项目追问的第一刀几乎都落在这里（「上下文怎么管理」「状态数据存哪」） | `hunt-bytedance:2:24-28`、`hunt-xiaohongshu:3:17`、`hunt-xiaohongshu:3:21` | 阶段 3 |
| RAG 全链路 + 一组自测评测数字 | 一面最高频、且有标准答案；也是简历上唯一能写硬数字的一块 | `hunt-baidu:3:268`、`hunt-general:1:19-30`、`hunt-projects:1:544` | 阶段 4 |
| 编排（状态机 / 串并行 / 重试超时） | 后端转岗最占便宜的一块，也是系统设计题的主骨架 | `hunt-general:1:44-60`、`hunt-general:4:16-29`、`hunt-projects:2:9` | 阶段 5 |
| 降级 / 熔断 / 成本 / 可观测 | 区分 P5 与 P6 的地方；腾讯、微软、蚂蚁的题全在这里 | `hunt-projects:3:664-668`、`hunt-tencent:2:33`、`hunt-microsoft:2:9` | 阶段 6 |
| 项目拷打（Q118–Q129） | 「非常注重项目拷打」，且要求现场演示项目 | `hunt-alibaba:2:4`、`hunt-bytedance:3:84-87` | 阶段 8 |

**加分（能答出细节就领先，占 30%）**

- A2A / Agent Card / Task Negotiation / Context Passing：`hunt-bytedance:3:22`、`hunt-google:2:L23`、`hunt-general:2:219-235`
- 推理优化：PagedAttention / Continuous Batching / INT4：`hunt-general:4:L70`、`hunt-antgroup:1:78`、`hunt-xiaohongshu:2:71`
- 评估体系（golden set + LLM-as-Judge + 影子模式）：`hunt-antgroup:2:33`
- 多租户 / RBAC / 合规 / 审计：`hunt-general:1:68-78`、`hunt-huawei:2:11`
- Deep Research 的停止阈值：`hunt-xiaohongshu:3:15`、`hunt-xiaohongshu:3:16`
- 内部 Skill 平台（上传/下载/发布）：`hunt-bytedance:4:96`
- 模型路由（快模型分类 → 复杂转推理模型）：`hunt-openai:2:21`、`hunt-projects:3:782`

**12 周时间预算（每周 12–15 小时，全职可压缩到 7 周）**

| 周 | 阶段 | 累计投入 | 里程碑（可对外交付的东西） |
|---|---|---|---|
| 1–2 | 阶段 1 Agent 基本盘 | 12–15h | 白板能画 FC 版 ReAct 闭环；Q001–Q005 全过 |
| 3–4 | 阶段 2 工具与协议 | 20h | 自己写的 MCP server 跑通，Agent 能调 2 个真工具 |
| 5–6 | 阶段 3 上下文与记忆 | 20h | 记忆 schema + 淘汰策略落地，长对话不爆 context |
| 7–8 | 阶段 4 RAG 全链路与评测 | 25h | 项目 A 成型，有一组自测 Hit@5 / RAGAS 数字 |
| 9–10 | 阶段 5 编排与系统设计 | 25h | 项目 B 成型；F1/F2 能 45 分钟讲完 |
| 10–11 | 阶段 6 生产化 | 20h | 五条链路（正常/降级/熔断/超预算/被注入）画得出来 |
| 11 | 阶段 7 模型层（可砍半） | 12–15h | 能说清 KV Cache/量化/「为什么不上微调」 |
| 12 | 阶段 8 底子 + 答辩投递 | 20h | 简历 3 行数字定稿；LRU 手写无 bug |

投递节奏：**第 6 周末投第一批**（用项目 A 打前锋，试水 + 收集真实问题），**第 10 周投第二批**（项目 B/C 上线后投目标公司）。第一批面试的目的不是拿 offer，是把「你被追到哪一步会塌」提前测出来 —— 面试题库里 60% 的追问链都能从一次真实面试里补回来。

## 阶段 1（第 1–2 周｜约 12–15 小时）｜Agent 是什么：把 ReAct 闭环讲到能写代码

### 学什么

1. **定义与区别**：Agent 与传统 AI 的差别是「自主性 / 上下文感知 / 工具集成」三点（`hunt-baidu:4:22-26`）。把这三句背成自己的话，再各配一个你后端工作里的例子（自主性 = 自己决定调几次接口；上下文感知 = 带会话状态；工具集成 = 调内部 RPC）。
2. **能力层**：`LLM / 工具 / RAG / 记忆` 四件套加「兜底机制」（`hunt-alibaba:2:80`、`hunt-alibaba:2:82`）。这四件套就是你后面 5 个阶段的地图，先记住层级，再往里填。
3. **ReAct 循环**：Thought → Action → Observation，重点不是循环本身，而是**两保险**：最大步数限制（`hunt-huawei:3:117` 明确问到「最大步数限制」）和超时（`hunt-projects:3:1343` 写的是 `max_iterations=5，30s 双重保险`；同处 857–858 的 `max_iterations=5` / `max_execution_time=30` 可直接引用）。
4. **单 Agent 的适用边界**：工具数 < 10、延迟敏感的场景，不要上多 Agent（`hunt-alibaba:2:67`），以及那句「不要过度设计」（`hunt-alibaba:2:73`）——这是腾讯/小红书面试官最爱拿来压人的一句话（`hunt-xiaohongshu:3:22`）。
5. **框架的第一印象**：LangChain / LangGraph / AutoGen / MetaGPT 各是什么定位（`hunt-alibaba:1:28`、`hunt-tencent:1:33`），这一周只要跑通 LangChain 版 ReAct demo，不做深究。

### 为什么排第一

因为这一阶段的产出是**后面所有阶段的坐标系**：阶段 2 的工具是 ReAct 里的 Action，阶段 3 的记忆是喂给 Thought 的上下文，阶段 5 的编排是把一个循环变成一张图。更现实的原因是它是**筛人项而非加分项** —— `hunt-alibaba:3:77` 原话是「吃透 Agent 概念可筛掉 80% 候选人」。反过来，先学 RAG 再回头补概念，你会背一堆 pipeline 名词却答不出「Agent 和纯 LLM 调用的区别」，这是最典型的挂法（Q001）。

### 做到什么算过关

- 白板 5 分钟画出「用户输入 → 上下文拼装 → LLM → 工具调用 → 回填 → 判断是否终止」的闭环，并在两个位置标上 `max_iterations` 与 `max_execution_time`。
- 被问「单 Agent 还是多 Agent」时，先问三件事：工具数量、是否延迟敏感、任务是否可拆成独立子任务；再给结论（Q005）。答不出判据就是没过。
- 能说出「多 Agent 的代价」至少两条（调试难、状态同步、成本翻倍），不能只会夸多 Agent。
- 面试题库 Q001–Q005 能不看答案讲满 90 秒/题。

### 耗时怎么分

读概念 + 读 2 篇官方文档 4h；跑通 LangChain ReAct demo 4h；自己手写一遍裸循环（不用框架，30 行）4h；口头复述录音 2h。手写裸循环这一步别省 —— 面试官问「不用框架你怎么实现」时，只有真写过的人才答得具体。

## 阶段 2（第 3–4 周｜约 20 小时）｜工具与协议：Function Calling / MCP / A2A / Skill / 权限边界

### 学什么

1. **Function Calling 的底层原理**：模型是靠 SFT 结构化样本 + Constrained Decoding 保证 JSON 合法的，不是靠「理解」（`hunt-openai:2:29`、`hunt-openai:2:33`）。两个必背的坑：**参数幻觉**、**调用时机误判**（`hunt-openai:2:33`）。
2. **MCP 的三角分工**：Host / Client / Server，两种传输 stdio 与 SSE（`hunt-general:3:15`）；SSE 的局限性单独被字节问过（`hunt-bytedance:3:41-48` 那组里就含「SSE 的局限性、MCP 与 Function Calling 的关系、RAG 评估方案」）。Tool Discovery 的流程（`hunt-alibaba:2:59`）。
3. **MCP 与 A2A 的关系**：MCP 是纵向的 Agent↔工具，A2A 是横向的 Agent↔Agent，两者互补、都是 JSON-RPC 2.0（`hunt-general:2:219-235`）；A2A 独有的 Agent Card / Task Negotiation / Context Passing 三件套（`hunt-google:2:L23`）；这是「新热点」（`hunt-bytedance:3:22`）。
4. **Skill ≠ Function Call**：字节问得很具体，还带一个内部 Skill 平台（上传/下载/发布）+ 本地 runtime 的设计题（`hunt-bytedance:4:96`）。参考答案骨架在 F14。
5. **工具描述与选择**：OpenAPI vs 自定义 JSON Schema 的优劣（`hunt-microsoft:2:23`）；工具超 20 个按意图分组动态加载（`hunt-microsoft:2:27`）；参数描述要带约束和示例（同处）。工具调用准确率的五个抓手：描述+示例 / SFT 样本 / 参数校验 / 动态工具过滤 / 失败重试（`hunt-baidu:3:238-242`）。
6. **失败恢复**：RARF 四步 —— 识别错误类型 → 指数退避或改参数 → fallback 工具 → 自然语言反馈（`hunt-microsoft:2:29`、`hunt-microsoft:2:33`）。
7. **权限边界**：Policy Engine + 三级审批 + 沙箱 + 熔断（`hunt-huawei:2:29`）；工具注册中心里的权限分级 `readonly / normal / admin`（`hunt-projects:3:1252`）；交易类不可逆操作必须走 Explicit Confirmation Loop（`hunt-antgroup:2:9`）。

### 为什么排第二

三个理由。第一，**JD 硬性项**：MCP/A2A/ANP 是阿里 JD 单列的一行（`hunt-alibaba:1:27`），字节 JD 写「工具开发(MCP)」（`hunt-bytedance:1:23-25`），腾讯技术栈里也有 MCP（`hunt-tencent:1:33`）—— 这是 12 家里共识度最高的新技术名词。第二，**它是 demo 与上线之间第一道坎**：能从 5 个工具扩到 25 个还不出错，才算工程能力，而不是会调 `bind_tools`。第三，**它承接阶段 1**：工具就是 ReAct 里的 Action，没有工具层，阶段 1 的循环没有内容可填。

### 做到什么算过关

- 自己写一个 MCP server（stdio 即可）暴露 2 个工具，接进阶段 1 的 Agent，能跑通一次真实调用；能讲清这次调用在 Host/Client/Server 之间各发生了什么（Q025、Q026）。
- 被问「有了 Function Calling 为什么还要 MCP」时，能给出至少两个正交理由（跨进程/跨语言复用、工具提供方与 Agent 开发方解耦、权限与审计收口）—— 这是 Q024，也是最高频的协议题之一。
- 被问「工具从 5 个加到 25 个怎么办」时，给得出「按意图分组 + 动态加载 + 描述里带约束示例 + 参数校验 + 失败重试」的一整套，而不是只说「用向量检索选工具」。
- 能当场答「敏感操作怎么放人」：显式确认 + 权限分级 + 沙箱 + 审计日志，四点齐（Q034、Q035）。
- 面试题库 Q023–Q037 过一遍。

### 耗时怎么分

读 MCP 规范 + 写 server 8h；A2A/Skill 对比与 F14 骨架 3h；工具选择/失败恢复/权限边界 5h；把项目里的工具层重构一遍（加校验、加权限、加重试）4h。最后这 4h 是把知识变成简历素材的关键，别省。

## 阶段 3（第 5–6 周｜约 20 小时）｜上下文工程与记忆：别把「加个摘要」当答案

### 学什么

1. **上下文四分法**：系统提示 / 长期记忆（向量检索）/ 短期记忆（滑窗 + 摘要）/ 工作记忆（结构化）（`hunt-bytedance:2:24-28`）。这四层是字节面经里唯一直给的分层答案，必须能原样画出来再展开。
2. **Lost in the Middle**：长上下文里中间位置的信息会被忽略（`hunt-bytedance:2:76`）。三种缓解要能对比代价：关键信息前置/后置、按段检索而不是整段塞、重排后只留 top-k。
3. **Context Engineering ≠ Prompt Engineering**（`hunt-general:3:5-9`）。这一句话在字节/快手/小红书面经里反复出现，答错等于自证是「只会写 prompt 的人」。
4. **记忆的三个动作**：写入、检索、淘汰。可直接引用的具体参数：短期滑窗 20 轮（`hunt-projects:3:1297`）、摘要向量化后检索 Top-3（`hunt-projects:3:1299`）、90 天 TTL + 相似度 > 0.95 去重（`hunt-projects:3:1303`）、记忆写入的类型字段 `conversation_summary`（`hunt-projects:3:274`）、`get_context()` 把短期 + 长期拼装（`hunt-projects:3:279`）。
5. **记忆冲突**：时间优先，用最新信息覆盖旧信息（`hunt-baidu:3:128`）；另一种分法是 LSC —— Local / Summary / Critical Facts（`hunt-antgroup:2:27`），即「关键事实永不压缩、其余可摘要」。
6. **Harness**：三态 + Checkpoint（`hunt-general:3:39`），长任务靠它不跑飞；F5 有完整四件套骨架。
7. **状态存哪**：多 Agent 协同的状态数据放哪、怎么同步（`hunt-xiaohongshu:3:21`、`hunt-xiaohongshu:3:18` 共享哪些信息）—— 小红书这 21 题「全程项目追问」，这是第一刀（`hunt-xiaohongshu:3:17`）。

### 为什么排第三

因为它直接决定阶段 4 的 RAG 和阶段 5 的编排能不能讲通：RAG 本质是「往上下文里塞什么」，编排本质是「在什么状态下塞什么」。而且它是**项目追问命中率最高的一块** —— 小红书那一场的原话就是「上下文怎么管理」，字节直接给四层分层（`hunt-bytedance:2:24-28`），百度给记忆冲突（`hunt-baidu:3:128`）。放在 RAG 之前还有一个好处：先懂「上下文是有限预算」，再学检索，你就不会把 RAG 当成「把文档全塞进去」。

### 做到什么算过关

- 给你的项目画一张记忆表：字段、写入触发条件、读取路径、淘汰规则，四个都写得出（不是画个「向量库」方框就完事）。
- 被问「为什么要摘要向量化，而不是全存原文」时，答出三条：token 成本、Lost in the Middle、检索精度（长段落 embedding 被稀释）。
- 被问「用户改主意了，旧记忆怎么处理」时，答出时间优先覆盖 + 相似度去重 + TTL（引用 `hunt-baidu:3:128`、`hunt-projects:3:1303`）。
- 能讲清 Harness 的三态与 Checkpoint 分别解决什么：中断可恢复、长任务不重复执行副作用（F5、`hunt-general:3:39`）。
- 面试题库 Q038–Q051 过一遍。

### 耗时怎么分

读四层分层 + Lost in the Middle 论文摘要 4h；设计并落库记忆模块（3 张表 + 3 个方法）10h；把长对话压到预算内并测 token 曲线 4h；口头讲 Harness / 状态同步 2h。

## 阶段 4（第 7–8 周｜约 25 小时）｜RAG：全链路 + 一组自己测出来的数字

### 学什么

1. **一句话原理**：RAG 是「先检索再生成」，和直接问大模型的差别在于答案有出处、可更新、可控（`hunt-baidu:3:268` 原题就是「RAG 核心原理？和直接用大模型回答有什么区别」）。
2. **切分**：父子文档索引 —— 小块 512 检索、命中后返回 2048 大块给 LLM（`hunt-projects:1:562`）；chunk 做过 256/512/768/1024 的对比实验，512 最优（`hunt-projects:1:581`）；overlap=64（同处）；表格用 Unstructured 转 Markdown、流程图用 VLM 生成描述入库（`hunt-projects:1:566`）。
3. **召回**：向量 + BM25 混合，RRF 融合权重 6:4（`hunt-projects:1:552`）；HyDE 先生成假设性答案再检索（`hunt-projects:1:387`、`hunt-baidu:2:27`）；Query 改写与多查询扩展（`hunt-projects:1:26`）。混合检索带来的召回提升是 +30%（`hunt-projects:1:544`）。
4. **精排**：召回 top20 → rerank 到 top_k（`hunt-projects:1:338`）；BGE-Reranker（`hunt-projects:1:552`、`hunt-baidu:2:27`）；Top-5 准确率 72% → 89%（`hunt-projects:1:544`）。
5. **向量库**：Chroma 做 PoC、百万级迁 Milvus，IVF_PQ 权衡召回率与延迟（`hunt-projects:1:106`）；HNSW 设 ef=64 延迟 < 50ms、IVF_FLAT 精度高但慢（`hunt-projects:1:674`）；选型面还有 ChromaDB/FAISS/LanceDB（`hunt-projects:5:18`）。
6. **幻觉治理**：六招（`hunt-general:2:107-115`，含 Self-Consistency）；事实核查走「拆 atomic claims + NLI」（`hunt-baidu:2:33`）；Prompt 硬约束：只基于参考资料、不足则明说、`[1][2]` 标注引用（`hunt-projects:1:403`）。
7. **评测**：Recall@K / MRR / NDCG + RAGAS（`hunt-general:4:50-53`）；200 条人工标注 QA，每次迭代在 CI/CD 自动跑，指标跌超 2% 就排查（`hunt-projects:1:632`）；线上指标是点赞点踩、引用准确率抽检 50 条/周、无法回答比例 < 15%（`hunt-projects:1:639`）；字节把「RAG 评估方案」当独立一题问（`hunt-bytedance:3:41-48`）。
8. **召回差的排查顺序**（最值钱的一条）：分块质量 → Embedding 质量 → 混合检索 → Query 改写/HyDE → Reranking（`hunt-projects:1:590`）。

### 为什么排第四

因为它需要阶段 3 的上下文预算概念，又能在两周内产出**简历上唯一的硬数字**（+30%、72%→89%、P95 < 2s）。它同时是面试里最「有标准答案」的一块 —— 百度直接问原理与区别（`hunt-baidu:3:268`），通用面经给的是「10 万文档」这种一定被追问规模的题（`hunt-general:1:19-30`）。把 RAG 做成项目 A 之后，阶段 5–6 才有东西可挂生产化改造。

### 做到什么算过关

- 手写一份 60–120 行的 RAG pipeline（切分 → 建索引 → 混合检索 → rerank → 拼 prompt → 引用标注），不复制粘贴开源模板。
- 有一组**你自己跑出来**的数字：chunk 实验表（256/512/768/1024 各一列 Hit@5）、rerank 前后 top-5 准确率、P95 延迟。没有就现在补测，别借别人的数字（面试官会问「这 200 条评测集怎么来的」）。
- 被问「召回率低怎么办」时，按五层排查顺序答，而不是上来就说「换个大模型」。
- 被问「怎么证明你的 RAG 有提升」时，答出离线指标 + 线上抽检 + 迭代门禁三层（`hunt-projects:1:632`、`hunt-projects:1:639`）。
- 面试题库 Q052–Q067 过一遍；能对上 F3 的骨架。

### 耗时怎么分

搭 pipeline 8h；四个 chunk 参数各跑一遍并记录 6h；混合检索 + rerank + 权重调参 6h；写 200 条评测集并接 CI 3h；口头讲 F3 2h。

## 阶段 5（第 9–10 周｜约 25 小时）｜编排、多 Agent 与系统设计：把后端存量能力变现

### 学什么

1. **状态机式编排**：LangGraph 把 Agent 变成有状态图（`hunt-general:4:16-29`）；具体四件能力 —— 条件路由、循环、断点、Human-in-the-loop，共享 State 通信（`hunt-projects:2:9`）。两个细节考点：`State.messages` 用 `Annotated[list, operator.add]` 实现追加语义（`hunt-projects:2:105`）、`add_conditional_edges` + `should_continue` 且 else 兜底到 end（`hunt-projects:2:458`）。
2. **防跑飞**：`iteration` + `max_iterations` 防无限循环，`total_cost` 超 `cost_limit` 强制结束（`hunt-projects:2:119`）。这两条是「你的 Agent 会不会烧钱」的正面回答。
3. **Supervisor 模式**：Supervisor 输出 JSON `{next, reason, instruction}`，`next=FINISH` 表示完成（`hunt-projects:2:157`）；被调度的 Research / Code / Writing 三个子 Agent（`hunt-projects:2:5`）。
4. **角色分工与通信**：Planner / Executor / Reviewer / Router（`hunt-xiaohongshu:2:13`、`hunt-xiaohongshu:2:16`）；三种通信方式共享黑板 / 消息传递 / 编排器（`hunt-xiaohongshu:2:22`）；多 Agent 执行策略的智能选择与切换机制（`hunt-bytedance:2:54`）。
5. **企业级平台六模块**：Planner / Memory / Tool / Knowledge / Runtime / Evaluation（`hunt-baidu:3:119-124`）—— 这是 F1 的骨架来源。
6. **七步设计法**：边界 → 选 LLM → 工具集 → 记忆 → 编排 → 评估 → 兜底（`hunt-baidu:3:50`）。这是任何现场设计题的起手式，也是 F 系列通用骨架的同源版本。
7. **工程侧**：串行 / 并行 / DAG、重试超时、注册发现（`hunt-general:1:44-60`）。
8. **架构演进叙事**：Prompt 驱动 → 工具调用 + RAG → 多智能体 + 动态 Context（`hunt-xiaohongshu:2:40`）。这段用来回答「你怎么看这个方向」，也是自我介绍加分句。

### 为什么排第五

因为这一阶段是**后端工程师的主场**：状态机、队列、超时重试、幂等、DAG —— 你写了几年接口，这些是存量能力；换成「Agent 编排」这套词汇后，你的起点比纯算法背景的人高。但它必须排在 1–4 之后：没有工具层和记忆层，画出来的图是空架构，一追就塌（`hunt-alibaba:2:73` 的「不要过度设计」就是在打这种人）。系统设计题放在这里一起练，是因为 F1/F2 的骨架就是用这阶段的知识填的。

### 做到什么算过关

- 45 分钟内按 F1（企业级 Agent 平台六模块）+ 一条主链路讲完，并且**每层至少给一个数字**（F3 的检索延迟、熔断阈值、成本上限）。
- 被追问三次不塌：第一次问「为什么不用单 Agent」→ 给工具数/延迟/可拆性判据；第二次问「子 Agent 之间状态怎么同步」→ 给共享 State + 黑板 + 幂等写；第三次问「超时和死循环怎么防」→ 给 `max_iterations` + `cost_limit` + 断点恢复（`hunt-projects:2:119`、`hunt-general:3:39`）。
- 能当场写出一段 LangGraph 片段：节点、条件边、终止条件、State 增减字段。
- 面试题库 Q006–Q022 过一遍；F1/F2/F5 三份框架的自检清单全部打勾。

### 耗时怎么分

LangGraph 从 demo 到项目 B 跑通 12h；多 Agent 通信与状态存哪 4h；按 F1/F2/F5 各做一次 45 分钟自述并录音回放 6h；把项目 B 的架构图补上数字 3h。

## 阶段 6（第 10–11 周｜约 20 小时）｜生产化：降级、熔断、成本、安全、可观测

### 学什么

1. **四级降级链**：gpt-4o → 4o-mini → local-qwen → cached → 兜底话术（`hunt-projects:3:664-668`、`hunt-projects:3:1308`）。这一条是「线上真出事怎么办」的标准答案。
2. **重试与熔断**：`RetryWithBackoff` 三次、base 1.0s、max 30s（`hunt-projects:3:631`）；熔断「连续失败 5 次 → 60 秒半开」，三态 closed/open/half-open（`hunt-projects:3:671`、`hunt-projects:3:1316`）。
3. **成本控制**：每请求 $0.50、每日 $10、总额 $500 的三级限额（`hunt-projects:3:1254`、`hunt-projects:3:720-722`）；`select_model` 短查询走便宜模型（`hunt-projects:3:782`）；查询分级把 API 成本降 60%（`hunt-projects:1:568`）；语义缓存命中约 15%、TTL 1 小时（`hunt-projects:1:658`）；腾讯那道百万 DAU 题给的是「分层 + GPTCache 语义缓存 30-40% + 令牌桶熔断」（`hunt-tencent:2:33`）。
4. **输入输出防护**：输入长度上限 10000 字符（`hunt-projects:3:358`）；手机/身份证/银行卡/邮箱正则脱敏为 `[PHONE_MASKED]`（`hunt-projects:3:340`）；输出侧拦 API key / `sk-` / 系统 prompt 泄露（`hunt-projects:3:390`）；Prompt Injection 四类（`hunt-general:3:27`）；BERT 分类器检测 injection 准确率 95%、延迟 < 10ms（`hunt-projects:3:1271`）。
5. **沙箱**：Docker 沙箱 + 网络隔离（`hunt-projects:3:1340`）；代码执行用 `tempfile` + `subprocess` 且 `timeout=10`（`hunt-projects:2:352`）。
6. **可观测**：OTLP Span 导出到 `jaeger:4317`（`hunt-projects:3:476`）；`Histogram` 的 buckets `[0.5,1,2,5,10,30]`（`hunt-projects:3:578`）；日志带 tokens 与 cost_usd（`hunt-projects:3:489`）；告警 5% / 10s / 80% 预算（`hunt-projects:3:1290`）。
7. **企业级**：多租户 / RBAC / 审计 / 灰度（`hunt-general:1:68-78`）；灰度 10% → 30% → 50% → 100%（`hunt-projects:3:1328`）；微软的租户隔离用的是「Tenant-Aware 上下文 + AD-SSO 权限 + SOC2 审计」（`hunt-microsoft:2:9`），且「Graph 只读本人有权限数据、租户隔离索引带权限过滤、Zero Data Retention」（`hunt-microsoft:2:21`）。
8. **合规与不可逆操作**：个保法 + 等保、数据分级、权限矩阵 RBAC、全链路审计、Prompt 注入防护（`hunt-huawei:2:11`）；交易不可逆 → Explicit Confirmation Loop（`hunt-antgroup:2:9`）。

### 为什么排第六

因为这是**从「能跑」到「能上线」的那条线**，也是面试里区分 P5 与 P6 的地方：蚂蚁、腾讯、微软的题几乎全落在这里（`hunt-antgroup:2:9`、`hunt-tencent:2:33`、`hunt-microsoft:2:9`）。但它必须排在编排之后 —— 降级链是挂在编排的节点上的，没有节点就没有降级对象。另一个现实理由：这一阶段产出的全是**可量化参数**，直接把你的简历从「做过 Agent」抬到「跑过线上 Agent」。

### 做到什么算过关

- 给你的项目画五条链路：正常 / 降级 / 熔断 / 超预算 / 被注入，每条写上触发阈值与用户可见行为。画不出五条就没过关。
- 能报出一组成本数字：单次会话成本、日预算、缓存命中率、查询分级后的降本比例（引用你要能对上自己的实测或明确说「这是设计目标」）。
- 被问「模型挂了怎么办」时，答四级链而不是「重试」。
- 被问「怎么防止 Agent 干坏事」时，答三层：输入过滤 → 权限/确认 → 输出过滤 + 审计（Q035、Q034、F10）。
- 面试题库 Q087–Q104 过一遍；能对上 F7/F8/F9/F10 的骨架。

### 耗时怎么分

把降级链 + 重试 + 熔断写进项目 8h；成本限额与模型路由 3h；输入输出 guard 与 injection 检测 4h；接 OTLP + 三个指标 + 一条告警 3h；五条链路画图与自述 2h。

## 阶段 7（第 11 周｜约 12–15 小时，时间紧可只做 60%）｜模型层与推理优化：加分项，但缺了会被问穿

### 学什么

1. **推理加速四件套**：KV Cache / PagedAttention（vLLM）/ Continuous Batching / INT4 量化（`hunt-general:4:L70`）；蚂蚁画像里有 FlashAttention / PagedAttention（`hunt-antgroup:1:78`）；小红书讲 vLLM 时明确是「PagedAttention 分页 KV Cache + Continuous Batching」（`hunt-xiaohongshu:2:71`）。要能分别说清「解决显存碎片」和「提高吞吐」不是同一件事。
2. **微调取舍**：LoRA / QLoRA 与显存估算（字节一面真题里就有，`hunt-bytedance:4:33-48`）；被问「为什么不上微调」时给成本、迭代速度、幻觉三个理由。
3. **对齐与训练**：RLHF 在 Agent 与聊天模型里的差异 —— Agent 的奖励是「任务是否完成」，且是延迟奖励、要解 credit assignment，训练在沙箱 / offline RL 里做（`hunt-openai:2:5`、`hunt-openai:2:9`）；对齐策略 = Constitutional AI + DPO + 系统层硬/软规则 + Input/Output Filter + Action Validator（`hunt-openai:2:11`、`hunt-openai:2:15`）。
4. **推理模型的位置**：o1/o3 在 Agent 里的优劣 —— 延迟高、token 5–10 倍、过度思考；正确用法是模型路由：快模型做分类，复杂的转推理模型（`hunt-openai:2:17`、`hunt-openai:2:21`）。
5. **硬件与混合部署**：TPU/GPU 混合 —— prefill 走 TPU、decode 走 GPU，TPU v5e 便宜 30–40%（`hunt-google:2:L29`）；华为侧的 Ascend Da Vinci Cube+Vector / CANN vs CUDA（`hunt-huawei:2:23`）。投华为/谷歌再看，其他家只需要知道「有这回事」。
6. **深挖型问法预警**：百度式面试「理论追问到数学公式级、手写 Tokenizer/Attention、Agent 设计题高频、算法偏 DP」（`hunt-baidu:3:313-317`）；端侧部署还有 INT4 量化/剪枝/蒸馏、端云协同、KV Cache 压缩（`hunt-huawei:2:5`）。

### 为什么放第七，而不是第二

因为这些是**解释性知识**，短期投入产出比明显低于 1–6：后端候选人在这里建立不了差异化，而 1–6 决定你有没有 offer。但它不能是零 —— 一旦面试官往「你为什么不上微调」「为什么 vLLM 快」上追，答不出就直接归类为「只会调 API 的」。所以策略是「三件必会 + 其余知道边界」：KV Cache/PagedAttention 必会、量化必会、微调取舍必会，其余（TPU 混合、CANN、端侧）知道存在即可。

### 做到什么算过关

- 一句话讲清 PagedAttention 解决什么（KV Cache 的显存碎片 + 按页分配），并能接一句「在我的项目里它的收益是吞吐提升 X%」（数字必须自己测或明确说「未实测」）。
- 被问「为什么不微调」时，三条理由 + 一条「什么时候该微调」（需要固定输出格式/领域术语/降低 token 成本时）。
- 被问「o1 能不能直接换进 Agent」时，答延迟与 token 成本、过度思考、以及路由方案（`hunt-openai:2:21`）。
- 面试题库 Q068–Q086 过一遍，能答 70% 即算过（这一组是加分区）。

### 耗时怎么分

PagedAttention + Continuous Batching + 量化 5h；LoRA/QLoRA 显存估算与取舍 3h；RLHF/对齐/推理模型 3h；路由与「何时该用」的口头练习 2h。

## 阶段 8（第 12 周｜约 20 小时，之后每周 5 小时维持）｜后端底子 + AI Coding + 答辩与投递

### 学什么

1. **计算机基础仍然会考**：字节面经直接写「计算机基础（仍然会考）」（`hunt-bytedance:2:114`）；范围是 TCP 握手、HTTP2/3、WebSocket 流式、MySQL B+ 树、Milvus/FAISS、进程协程（`hunt-general:4:L103`）；华为侧问 TCP/UDP、HTTP1.1 vs HTTP2 多路复用（`hunt-huawei:3:275`）。
2. **手撕算法**：LRU Cache（LeetCode 146）双向链表 + 哈希 O(1)（`hunt-huawei:3:160`；题库 Q112）；checklist 里写的是「手写 RAG pipeline / 50+ LeetCode / MCP·A2A / 读 ReAct·Reflexion·LATS」（`hunt-general:4:L129`）。
3. **华为特有门槛**：机试 ACM 风格 3 题 200 分，且「机试成绩是基本门槛」（`hunt-huawei:1:109`、`hunt-huawei:1:121`）；流程是机试 → 测评 → 技术 2–3 轮 → 主管 → HR（`hunt-huawei:1:114`）；必考文化认同与加班态度（`hunt-huawei:1:111`）；面试风格是压力面 / 项目深挖 / 每轮代码题（`hunt-huawei:3:305`）。投华为要单独排 3–5 天刷机试。
4. **AI Coding 这块怎么答**：会被问 AI 贡献代码占比（`hunt-bytedance:3:84-87`）；demo 要讲清是「按代码块讲还是展示思考/调用/回答」（`hunt-bytedance:4:72`）；团队里已经在用 vibe coding（`hunt-alibaba:2:5`），小红书那边提到「Vibe-Coding 写 Skill、MCP，岗位普遍要 LangChain、RAG」（`hunt-xiaohongshu:5:81`）。诚实答案模板：「骨架与关键路径我写，样板与测试补全由 AI 写，我负责 review 与补测试」—— 然后**准备好被追问「你怎么 review 的」**。
5. **项目拷打**：阿里「非常注重项目拷打」（`hunt-alibaba:2:4`）；字节要求现场演示项目（`hunt-bytedance:3:84-87`）；小红书那场 21 题「全程项目追问无八股」（`hunt-xiaohongshu:3:33`）。所以这一周的主线是**把自己的项目讲成能被追问的形状**，不是再学新东西。
6. **演示准备**：一个 3 分钟能跑完的 demo 路径（含一次失败重试、一次降级、一次引用标注），提前录屏兜底 —— 现场网络挂了不致命。

### 为什么排最后

因为它不产生新知识，只做两件事：**止损**（把已有的东西在 45 分钟里讲清楚）和**封装**（把 1–7 的产出压成简历上 3 行数字）。放在最后还有一个战术原因：底子和算法是可以短期突击的（LRU、TCP、B+ 树），而 1–7 突击不了，所以顺序不能反。但注意：从**第 6 周开始**每周留 2 小时刷 LeetCode，别全压到第 12 周。

### 做到什么算过关

- 项目题（Q118–Q129）每题 90 秒内答完，且每答必带一个数字或一个权衡。
- LRU、层序/之字形遍历手写无 bug（15 分钟内）。
- 能答「AI 写了多少代码」而不心虚，并能举一个「AI 写错、我改对」的具体例子 —— 这比百分比更有说服力。
- 简历定稿：3 个项目的每个 bullet 都是「做了什么 + 量化结果 + 技术选择理由」。
- 投递清单排好：第一批（第 6 周已投）复盘 → 修 3 个最常塌的点 → 第二批按目标公司分档投。

### 耗时怎么分

项目复盘与讲稿重写 8h；LRU + 3 道中档题 4h；计算机基础速过 4h；AI Coding 与演示准备 2h；投递与复盘 2h。

## 只会名词会被戳穿的 9 个坑（面试前重读一遍）

这 9 条全部来自真实追问链，前 8 条在被戳穿的当场就会掉档，第 9 条是「后端背景」最容易翻车的地方。

| # | 你会怎么说（危险） | 面试官下一句 | 正确答法骨架 | 出处 |
|---|---|---|---|---|
| 1 | 「MCP 就是 Function Calling 的升级版」 | 「那 Host/Client/Server 分别是谁？stdio 和 SSE 什么时候选哪个？」 | 先给三角分工与两种传输，再说 MCP 是把工具提供方与 Agent 开发方解耦的**协议层**，FC 是模型能力层 | `hunt-general:3:15`、`hunt-bytedance:3:41-48` |
| 2 | 「上下文管理就是加个摘要」 | 「摘要丢了关键事实怎么办？Lost in the Middle 怎么解？」 | 四层分层 + LSC（关键事实永不压缩）+ 位置策略 | `hunt-bytedance:2:24-28`、`hunt-antgroup:2:27`、`hunt-bytedance:2:76` |
| 3 | 「多 Agent 更强、更像人」 | 「内部员工用的场景，需要这么复杂吗？」 | 先给判据（工具数、延迟、可拆性），再主动说「这个场景我会上单 Agent + 多工具」 | `hunt-xiaohongshu:3:22`、`hunt-alibaba:2:67`、`hunt-alibaba:2:73` |
| 4 | 「RAG 就是 LangChain + Chroma」 | 「chunk 多大？rerank 前后差多少？评测集多少条？」 | 切分实验表 + 混合检索权重 + rerank 前后数字 + 200 条标注集 | `hunt-projects:1:581`、`hunt-projects:1:552`、`hunt-projects:1:632` |
| 5 | 「准确率 95%」 | 「评测集哪来的？谁标的？跟线上怎么对齐？」 | golden set + LLM-as-Judge（需校准）+ 影子模式；线上抽检 50 条/周 | `hunt-antgroup:2:33`、`hunt-projects:1:639`、`hunt-openai:2:27` |
| 6 | 「上了 vLLM 就快了」 | 「快在哪？PagedAttention 和 Continuous Batching 各解决什么？」 | PagedAttention 解显存碎片、Continuous Batching 提吞吐，两者正交 | `hunt-xiaohongshu:2:71`、`hunt-general:4:L70` |
| 7 | 「Agent 会自己规划，不用管」 | 「最大步数怎么定？超预算怎么办？死循环了怎么办？」 | max_iterations + max_execution_time + cost_limit + 断点 | `hunt-huawei:3:117`、`hunt-projects:2:119`、`hunt-projects:3:1343` |
| 8 | 「评估主要靠人工看 bad case」 | 「迭代怎么防回退？准入门禁是什么？」 | 离线 RAGAS + CI 门禁（跌 2% 排查）+ 线上指标 | `hunt-projects:1:632`、`hunt-general:4:50-53` |
| 9 | 「接口都用框架封装好了，没关注底层」 | 「Spring MVC 请求流程？ER 图怎么画？慢查询怎么查？」 | 后端底子照答，别因为在面 Agent 岗就松懈 | `hunt-bytedance:4:85`、`hunt-bytedance:2:114`、`hunt-general:4:L103` |

另外两个**叙事型**的坑，不算名词但同样致命：

- **把 demo 说成系统**。字节要求现场演示项目（`hunt-bytedance:3:84-87`），如果演示里没有一次失败重试、没有一次降级、没有一次引用标注，面试官会认定你没上过线。阶段 6 的五条链路就是为了补这个。
- **把「我参与」说成「我负责」**。项目拷打（`hunt-alibaba:2:4`）会追到「这块你具体写了哪几行」，含糊一次就会连着被追三轮。

## 项目建议：三个能撑住追问的项目（至少做两个）

选项目的唯一标准：**能不能同时撑住「记忆机制 / 工具调用 / 上下文管理」三条追问**。只做 RAG 会缺编排，只做多 Agent 会缺数据层，所以两个起。

### 项目 A｜生产级 RAG 知识库（撑 F3，第 7–8 周交付）

- **做什么**：10 万级文档的企业知识库，带引用标注、带评测、带上线指标。
- **必须有的数字**（做不出来就自己测，不许借）：混合检索召回 +30%（`hunt-projects:1:544`）、rerank 后 Top-5 72% → 89%（同处）、chunk 512 最优（`hunt-projects:1:581`）、P95 < 2s（`hunt-projects:1:544`）、缓存命中约 15%、TTL 1h（`hunt-projects:1:658`）、HNSW ef=64 延迟 < 50ms（`hunt-projects:1:674`）。
- **必答的五个追问**：① 为什么父子文档（`hunt-projects:1:562`）；② 为什么权重 6:4（`hunt-projects:1:552`）；③ 召回差怎么排查（五层顺序，`hunt-projects:1:590`）；④ 评测集怎么造（`hunt-projects:1:632`）；⑤ 向量库为什么从 Chroma 换 Milvus（`hunt-projects:1:106`）。
- **要讲得清的上下文管理**：检索结果怎么拼进 prompt、超出预算怎么截、引用编号怎么和原文对齐（`hunt-projects:1:403`）。

### 项目 B｜有状态多 Agent 协作系统（撑 F2 / F5，第 9–10 周交付）

- **做什么**：LangGraph 实现 Supervisor + 三个子 Agent（Research / Code / Writing），带条件路由、断点、Human-in-the-loop（`hunt-projects:2:5`、`hunt-projects:2:9`）。
- **必须有的机制**：State 追加语义（`hunt-projects:2:105`）、`max_iterations` + `cost_limit`（`hunt-projects:2:119`）、Supervisor 的 JSON 输出协议（`hunt-projects:2:157`）、条件边 else 兜底（`hunt-projects:2:458`）、代码执行沙箱 `timeout=10`（`hunt-projects:2:352`）。
- **必答的五个追问**：① 为什么不用单 Agent（判据见坑 #3）；② 子 Agent 之间怎么通信（黑板/消息/编排器三选一 + 理由，`hunt-xiaohongshu:2:22`）；③ 状态存哪、怎么同步（`hunt-xiaohongshu:3:21`）；④ 怎么防死循环与成本失控；⑤ 断点恢复后怎么保证不重复执行副作用（Harness Checkpoint，`hunt-general:3:39`）。
- **要讲得清的工具调用**：每个子 Agent 的工具集怎么切、权限怎么分（`hunt-projects:3:1252` 的 readonly/normal/admin）、工具失败怎么回传给 Supervisor。

### 项目 C｜可上线的单 Agent（撑 F6–F10，第 10–11 周交付，可与 A/B 合并）

- **做什么**：把 A 或 B 中的一个做成「敢上线」的版本：记忆 + 降级 + 成本 + 可观测 + 安全。
- **必须有的机制**：四级降级链（`hunt-projects:3:664-668`）、重试退避（`hunt-projects:3:631`）、熔断三态（`hunt-projects:3:671`）、三级预算（`hunt-projects:3:1254`）、输入输出 guard（`hunt-projects:3:340`、`hunt-projects:3:390`）、OTLP + Histogram（`hunt-projects:3:476`、`hunt-projects:3:578`）、灰度（`hunt-projects:3:1328`）。
- **必答的五个追问**：① 模型挂了怎么办；② 一次会话多少钱、怎么降 60%（`hunt-projects:1:568`）；③ 怎么发现线上变差了（三个指标 + 告警）；④ 用户注入攻击怎么拦（`hunt-general:3:27`、`hunt-projects:3:1271`）；⑤ 哪些操作必须人来确认（`hunt-antgroup:2:9`）。
- **要讲得清的记忆机制**：短期 20 轮滑窗 + 摘要向量化 Top-3 + 90 天 TTL + 0.95 去重（`hunt-projects:3:1297`、`hunt-projects:3:1299`、`hunt-projects:3:1303`）—— 这四条是记忆题最硬的答案，因为你给的是参数不是概念。

### 项目不做什么（省时间）

- 不做前端 UI（面试官不看），不做自研推理框架（F 系列都不考），不做微调（除非目标岗是算法岗：`hunt-huawei:1` 里岗位一「大模型算法（盘古）」要 PyTorch/LoRA/分布式训练/模型压缩，那是另一条线）。
- 不做「多模态」当主线 —— 只有百度一面里有「多模态结构」这种题（`hunt-bytedance:4:33-48`），性价比低。

## 简历上的三行数字怎么来（第 12 周定稿）

1. **RAG 行**：「混合检索 + rerank，Top-5 准确率 72% → 89%，P95 < 2s，200 条标注集接 CI 门禁」——数字都能在项目 A 里复现（`hunt-projects:1:544`、`hunt-projects:1:632`）。
2. **编排行**：「LangGraph Supervisor 调度 3 个子 Agent，带断点恢复与 cost_limit，单任务成本上限 $X」——对应项目 B（`hunt-projects:2:119`）。
3. **生产化行**：「四级降级 + 熔断 + 三级预算，线上可用性 X%，单次会话成本降 60%」——对应项目 C（`hunt-projects:3:664-668`、`hunt-projects:1:568`）。

三条原则：不用「熟悉/了解」这种词开头；每个数字后面准备一个「怎么测的」；每条都留一个能被追问的钩子（钩子要选你答得最好的那点）。

## 语料边界与缺口（这份攻略没覆盖什么）

1. **美团没有单列**：本块收到的 11 份上游材料里没有 `hunt-meituan` 的任何内容（`part-05`、`part-08` 两份上游未产出）。所以攻略里美团的专项要求是缺的 —— 投美团请以 `jd-matrix.md` 的实际缺口标注为准，别把本攻略当成美团覆盖证明。
2. **快手只有半条线**：只读到「岗位一：大模型算法工程师」与「3 份材料均 T3 无降级」（`hunt-kuaishou:1:L1`、`hunt-kuaishou:1:L5`、`hunt-kuaishou:L3`），快手的面经细节本块没读到，阶段侧重按通用面经处理。
3. **JD 空壳的三家（微软 / OpenAI / 谷歌）**：`hunt-microsoft:1`、`hunt-openai:1`、`hunt-google:1` 正文只有标题加 `> TODO: 补充岗位 JD`（`hunt-microsoft:1:3`、`hunt-openai:1:3`、`hunt-google:1:L3`）。所以这三家的攻略侧重是从**面经**反推的（`hunt-microsoft:2`、`hunt-openai:2`、`hunt-google:2`），不含学历/年限门槛 —— 门槛那列请看矩阵，且矩阵里是留空的。
4. **腾讯 JD 是社区二手**：`careers.tencent.com` 取不到（`hunt-tencent:17`），腾讯 JD 只有 T3 转述，薪资/职级不要外推。
5. **字节的职级薪资缺源**：`jobs.bytedance.com` 取不到，矩阵里字节「职级/薪资量级」列留空，本攻略也不引用任何字节薪资数字。
6. **小红书 `:4`/`:5`/`:6` 是 T4 html2text 降级**：`:4` 正文只在 39–56 行、且「薪资面议」（`hunt-xiaohongshu:4:29`、`hunt-xiaohongshu:4:52`）；`:5` 与 `:3` 是同一场 21 题面经的两个版本（去重以 `:3` 为准）；`:6` 里 67 行的天翼视联 Java 八股不属于小红书岗位（`hunt-xiaohongshu:6:67`）。本攻略引用小红书时只用 `:1`/`:2`/`:3`。
7. **项目三的可观测部分有缺口**：`hunt-projects` 清单里 `jaeger:4317` 那条缺源（清单第 20 行「no backend could read」），所以 OTLP/Jaeger 的写法来自代码附录（`hunt-projects:3:476`），不是来自可运行的演示 —— 面试时说「设计并接了 OTLP」，不要说「线上跑过 Jaeger」。
8. **`hunt-alibaba:2` 的 Transformer 基础题（88–107 行）与 `hunt-general:2` 的 RLHF/DPO/GRPO、LoRA/QLoRA 段（143–213 行）本块未展开**：阶段 7 只给到「够用」的深度，若目标岗是百度/华为算法线，需回读这两段再补。

> 最后一句：这份攻略的顺序是**按「被追问的频率」排的，不是按知识依赖排的**。所以如果只剩 4 周，做 1 → 2 → 3 → 4（+ 阶段 8 的答辩），把 5/6 压成「能讲清别人的架构」，7 直接放弃 —— 这个组合能过大多数一面的项目关，但过不了腾讯/蚂蚁/微软的终面，自己权衡。
