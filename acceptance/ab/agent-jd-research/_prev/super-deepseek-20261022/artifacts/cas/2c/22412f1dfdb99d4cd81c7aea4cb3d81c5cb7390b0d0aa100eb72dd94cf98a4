# Agent 系统设计答题框架

> 面向：有后端基础、2–3 个月内投递 AI Agent / LLM 应用岗的工程师。
> 配套材料：`output/jd-matrix.md`（岗位要求矩阵）、`output/interview-bank.md`（面经题库）、`output/roadmap.md`（分阶段学习攻略）。
> 本文只解决一件事：**45 分钟里，一道 Agent 系统设计题怎么从「听题」走到「面试官点头」**。
>
> 全文 **15 个完整框架（F1–F15）** + **8 条快答骨架（Q1–Q8）**。每个完整框架固定四段：**考什么 → 骨架 → 追问链 → 答崩点**，另附「可直接引用的素材」「你的项目怎么接」。

---

## 阅读约定与语料边界（先看，避免引用错）

- 引用格式：`hunt-<公司>:<材料号>:<行号>`，行号是该材料的 1-based 行；不带材料号的（如 `hunt-tencent`）是该公司检索清单 manifest。
- 本文的卡片式索引来自上游 9 份窗口产物（part-01/02/03/04/06/07/09/10/11）；上游另有 part-05、part-08 两块**未产出**，内容未知，所以本文**不声称**「所有材料都读过」。
- 索引里完全没有美团，我直接回读了 `hunt-meituan` 清单与 `hunt-meituan:2`（T3 direct、无降级）补上；另外为拿到答题细节，回读了 `hunt-general:1~3`、`hunt-baidu:3`、`hunt-antgroup:2`、`hunt-xiaohongshu:2`、`hunt-tencent:2`、`hunt-kuaishou:2`。
- 覆盖到的系统设计语料 = 字节、腾讯、阿里、百度、美团、快手、小红书、华为、微软、OpenAI、谷歌、蚂蚁，共 **12 家**，外加 `hunt-general`（通用题库）与 `hunt-projects`（项目实战）两个通用源。
- 原材料没写的数字（薪资、准确率、延迟），本文一律不写、不外推。

---

## 0. 通用骨架：任何 Agent 系统设计题都先套这一层

面试官给一道题后，前三分钟决定他给你打「背过」还是「做过」。下面这套 SCOPE 骨架对 15 个框架都适用，后面各节只讲「这道题特有」的部分。

### 0.1 先花 3 分钟把题翻译成约束（4 个问题，问完再画图）

1. **用户与规模**：DAU / QPS / 平均轮次 / 高峰倍率（例：百万 DAU 的 Agent 服务，`hunt-tencent:2:29`）。
2. **任务的可逆性**：答错/误操作能不能撤销？能撤销 → 先做再说；不能撤销（转账、发帖、删库）→ 必须显式确认循环（`hunt-antgroup:2:9`）。
3. **延迟预算**：是聊天（P95 < 2s，`hunt-projects:1:544`）还是深度研究（分钟级可接受）？
4. **成本上限**：每次会话 / 每天 / 每用户的 token 预算（项目里有 per_request_limit=0.50、daily_total_limit=500.0 的写法，`hunt-projects:3:709`）。

> 阿里的原话可以直接背：「单 Agent：工具<10、延迟敏感；不要过度设计」（`hunt-alibaba:2:67`、`:73`）。这句话反过来就是你的开场：「先判断这题该不该上多 Agent」。

### 0.2 七层骨架（画在白板上的顺序，从上往下讲）

| 层 | 这层回答什么 | 常见组件 | 典型追问 |
|---|---|---|---|
| ① 接入 / 会话层 | 谁在用、多轮怎么串、怎么推流 | API Gateway、会话 ID、SSE/WebSocket | SSE 有什么局限（`hunt-bytedance:3:41-48`） |
| ② 意图与路由层 | 这条请求要不要用 LLM、用哪个模型 | Classifier → Intent Router（`hunt-tencent:2:9`）、规则引擎兜底 | 意图识别用什么模型（`hunt-xiaohongshu:3:27`） |
| ③ 编排层 | 单 Agent 还是多 Agent、串行/并行/DAG | Planner、Supervisor、状态机、max_iterations | 怎么防死循环（`hunt-projects:2:119`） |
| ④ 能力层 | Agent 能做什么 | 工具注册中心、RAG、记忆、Skills | 工具 >20 个怎么办（`hunt-microsoft:2:27`） |
| ⑤ 上下文层 | 每轮塞什么进窗口 | 系统提示、长期检索、短期滑窗+摘要、工作记忆 | Lost in the Middle（`hunt-bytedance:2:76`） |
| ⑥ 模型层 | 用哪个模型、怎么省钱省时 | 模型路由、语义缓存、KV Cache 预热、vLLM | 为什么 prefill 走 TPU、decode 走 GPU（`hunt-google:2:29`） |
| ⑦ 安全 / 评估 / 运维层 | 出事怎么办、怎么证明它好 | Guardrails、审计、灰度、golden set、指标看板 | 影子模式怎么跑（`hunt-antgroup:2:33`） |

**这张表就是评分表**：只讲 ③④、跳过 ⑤⑦ 的候选人，会被判为「demo 级」。百度的六模块（Planner/Memory/Tool/Knowledge/Runtime/Evaluation，`hunt-baidu:3:119-124`）和蚂蚁的编排引擎 + 工具注册中心 + 记忆管理 + 评估体系（`hunt-antgroup:1:42`）是同一个东西的两种说法，选一种讲透即可。

### 0.3 每层至少给一个数字

不要求精确，要求「有量级意识」：文档数（10 万份，`hunt-general:1:19-24`）、QPS、上下文窗口占用、缓存命中率（热点 query 语义缓存 30–40%，`hunt-tencent:2:33`）、单次成本。项目里的真实数字可以直接搬：Reranking 把 Top-5 准确率 72%→89%、日均 5000+ 查询 P95<2s（`hunt-projects:1:544`）。

### 0.4 结尾必须主动交三件事（不等面试官问）

- **降级链**：gpt-4o → 4o-mini → 本地 Qwen → 缓存 → 兜底话术（`hunt-projects:3:664-668`）；项目里还有连续 5 次失败熔断、60 秒后 half-open（`hunt-projects:3:671`）。
- **成本闸门**：per-request / daily 双限额（`hunt-projects:3:709`）、短查询走便宜模型（`hunt-projects:3:782`）。
- **评估口径**：golden set + LLM-as-Judge + 影子模式（`hunt-antgroup:2:33`）；RAG 侧 Recall@K / MRR / NDCG / RAGAS（`hunt-general:4:50-53`）。

### 0.5 45 分钟怎么分配

| 时间 | 动作 |
|---|---|
| 0–5 min | 4 个澄清问题 + 复述需求 + 报一个容量估算 |
| 5–30 min | 按七层从上往下画，每层讲「为什么这么选、不这么选会怎样」 |
| 30–40 min | 主动下钻一个点（通常是记忆、工具失败恢复或成本），给出代码级细节 |
| 40–45 min | 降级 / 监控 / 评估 / 演进路线（v1 Prompt → v2 工具+RAG → v3 多智能体，`hunt-xiaohongshu:2:40-42`） |

### 0.6 五个跨题目的通用答崩点（先记住，后面各节不重复）

1. **一上来就多 Agent**：没有先证明单 Agent + 好工具不够用。面试官会拿 `hunt-alibaba:2:73`「不要过度设计」反问你。
2. **只会名词，没有失效模式**：说「用 RAG」，但说不出检索不到时怎么办、怎么评测检索质量（`hunt-baidu:3:268`）。
3. **上下文当垃圾桶**：把所有历史、所有检索结果全塞进 prompt，被追问 Lost in the Middle 就崩（`hunt-bytedance:2:76`）。
4. **没有成本/延迟概念**：设计得很优雅，一问「百万 DAU 一天烧多少钱」就答不出量级。
5. **不设边界**：Agent 什么都能干、没有权限分级和高危确认（`hunt-general:3:27`、`hunt-huawei:2:29`）。

---

## F1｜企业级 Agent 平台：模块怎么划

**常考公司**：百度（`hunt-baidu:3:117-124`）、蚂蚁（`hunt-antgroup:1:42`）、阿里（`hunt-alibaba:2:80-82`）、华为（`hunt-huawei:1:47`）。

### 考什么
不是考你会不会用 LangChain，而是考**你能不能把「一个能跑的 Agent」变成「一个能给 20 个业务方接入的平台」**。核心维度：模块边界、复用与隔离、能力注册与发现、评测闭环。

### 骨架（六模块 + 一条主链路）
1. **Planner**：任务分解与路径规划，支持 ReAct / Plan-and-Execute 多种策略可插拔（`hunt-baidu:3:119`）。
2. **Memory**：短期对话记忆（滑动窗口）+ 长期知识记忆（向量 DB）+ 工作记忆（当前任务状态）（`hunt-baidu:3:120`）。
3. **Tool**：工具注册中心、schema 管理、权限控制（`hunt-baidu:3:121`）。
4. **Knowledge**：知识库管理、RAG 引擎、知识更新机制（`hunt-baidu:3:122`）。
5. **Runtime**：执行引擎、并发管理、资源调度（`hunt-baidu:3:123`）。
6. **Evaluation**：评测集管理、自动评测流水线、AB 测试（`hunt-baidu:3:124`）。
7. **主链路**：请求 → Runtime 建会话 → Planner 出计划 → Tool/Knowledge 执行 → Memory 落状态 → Evaluation 采样打分（用户看到的是一次 SSE 流）。

阿里给的是同一个骨架的能力视角：「能力层含 LLM/工具/RAG/记忆」，并且必须有「兜底机制」（`hunt-alibaba:2:80`、`:82`）。华为则强调编排策略必须是可选项：ReAct / Plan-and-Execute / Multi-Agent（`hunt-huawei:1:47`）。

### 追问链（面试官会从哪一步往下钻）
- 「模块划分我懂了，**工具注册中心**具体存什么？」→ 名称、JSON Schema、示例、权限级别（`readonly/normal/admin`，`hunt-projects:3:1252`）、超时、配额。
- 「工具上千个，怎么让模型选对？」→ 先按意图分组动态加载，只把当前相关的 5–10 个塞进 prompt（工具超 20 个按意图分组，`hunt-microsoft:2:27`）；再谈工具描述 + 示例 + 参数校验（`hunt-baidu:3:238-242`）。
- 「平台怎么支持私有化/不同模型？」→ 跨模型抽象层（`hunt-general:3:45`）、能力探测与降级。
- 「平台怎么证明自己有效？」→ Evaluation 模块的 golden set 与灰度（`hunt-antgroup:2:33`）。

### 答崩点
- **把平台讲成框架介绍**：说了半天 LangChain 有什么组件，没有一处讲「我的平台怎么隔离租户、怎么灰度、怎么回滚」。
- **模块之间没有数据流**：六个盒子画得漂亮，但说不出 Memory 的写入由谁触发、Evaluation 的样本从哪来。
- **不谈接入成本**：企业平台的真正难点是「新业务 1 天接入」，答不出 SDK/配置化/模板三件套。
- **过度设计**：面试官问「10 个内部用户要不要这么复杂」，要敢答「先单 Agent + 一个工具网关，Evaluation 只做离线 golden set」（对应小红书原题 `hunt-xiaohongshu:3:22`）。

### 你的项目怎么接
项目三的骨架几乎逐条对应：记忆写入类型（`hunt-projects:3:274`）、工具调用编排（`hunt-projects:3:850-858`）、可观测性（`hunt-projects:3:457`）、四级降级（`hunt-projects:3:664-668`）、成本限额（`hunt-projects:3:709`）。答辩时用「我做过其中 4 个模块」而不是「我知道 6 个模块」。

---

## F2｜Multi-Agent 协作平台：架构、通信、状态同步

**常考公司**：小红书（21 题面经全围绕这个，`hunt-xiaohongshu:3:13`）、字节（多 Agent 执行策略的智能选择与切换，`hunt-bytedance:2:54`）、蚂蚁（PEER 模式，`hunt-antgroup:2:15`）、通用题库（多 Agent 代码开发团队，`hunt-general:1:12-17`）。

### 考什么
考**分工与协同的边界**：为什么拆、拆完怎么通信、冲突怎么解、状态存在哪、怎么防止成本爆炸和无限循环。面试官几乎必问一句「内部员工用，要不要这么复杂」（`hunt-xiaohongshu:3:22`）。

### 骨架（角色 + 通信 + 状态 + 控制）
1. **角色划分**（按职能，不按模型）：Planner 任务理解与分解 / Executor 执行 / Reviewer 验证与质量控制 / Router 分发调度（`hunt-xiaohongshu:2:15-19`）。蚂蚁的 PEER = Plan-Execute-Express-Review（`hunt-antgroup:2:15`），字节的 Supervisor 模式调度研究/代码/写作三个 Agent（`hunt-projects:2:5`）——三种命名，一套逻辑。
2. **通信方式三选一，并说清为什么**：共享黑板（所有 Agent 读写共享状态）/ 消息传递（点对点）/ 编排器中心化控制（`hunt-xiaohongshu:2:22-24`）。工程上再加一条：跨进程协作用 A2A，Agent 调工具用 MCP，两者互补、都基于 JSON-RPC 2.0（`hunt-general:2:219-240`、`hunt-bytedance:3:22`）。
3. **共享状态**：LangGraph 的 `State.messages` 用 `Annotated[list, operator.add]` 做追加语义（`hunt-projects:2:105`），Supervisor 输出 JSON `{next, reason, instruction}`、`next=FINISH` 表示完成（`hunt-projects:2:157`）。
4. **控制面（最容易被追问的部分）**：`iteration + max_iterations` 防无限循环、`total_cost` 超 `cost_limit` 强制结束（`hunt-projects:2:119`）；条件路由 `add_conditional_edges` + `should_continue`，else 兜底到 end（`hunt-projects:2:458`）。
5. **冲突解决**：Reviewer 一票否决 / 加权投票 / 回退到 Planner 重规划；对应通用题的「冲突解决机制、如何保证代码一致性」（`hunt-general:1:16-17`）。

### 追问链
- 「多 Agent 一定比单 Agent 好吗？」→ 不一定。给出判据：单 Agent 工具 <10、延迟敏感就别拆（`hunt-alibaba:2:67`）；拆分收益来自**可验证的子任务**（代码能跑测试、检索能查证据），不是来自「角色扮演」。
- 「Agent 之间怎么传上下文？」→ 传结构化摘要而不是全量历史：交接包 = 任务目标 + 已完成 + 待办 + 关键事实 + 引用 ID。谷歌的 A2A 版本叫 Agent Card / Task Negotiation / Context Passing（`hunt-google:2:23`）。
- 「多轮检索到什么程度停？」→ 三重停止条件：置信度阈值 + 轮数上限 + 边际收益（新证据不再增加）；小红书原题直接问「阈值怎么设」（`hunt-xiaohongshu:3:15-16`）。答法：先用离线标注集标「够答了」的轮次分布，取 P75 作为阈值，并允许按 query 类型分档。
- 「状态数据存哪？」→ 会话态 Redis（TTL）、任务态 Postgres/图状态 checkpoint、产物对象存储（`hunt-xiaohongshu:3:21`）。
- 「某个 Agent 挂了怎么办？」→ 重试（指数退避）/ 降级（切简单策略）/ 回滚（回到上一个正确状态）/ 人工介入（`hunt-xiaohongshu:2:48-51`）。

### 答崩点
- **角色扮演式拆分**：拆出「产品经理 Agent、前端 Agent、后端 Agent」却说不出它们之间传什么、冲突谁裁决（`hunt-general:1:12-17` 就是用来钓这个的）。
- **没有控制面**：不提 max_iterations、预算、超时，被追问「两个 Agent 互相踢皮球怎么办」直接崩。
- **状态双写不一致**：黑板和消息传递混用但没定义唯一事实源。
- **成本失控**：N 个 Agent 各带一份上下文，token 乘 N，却说不出去重与摘要策略。
- **把 MCP 当 A2A 用**：MCP 是纵向（Agent↔工具），A2A 是横向（Agent↔Agent），关系讲反会被立刻纠正（`hunt-general:2:227-235`）。

### 你的项目怎么接
项目二（LangGraph Supervisor）可完整承接：状态图、条件路由、断点、Human-in-the-loop、共享 State（`hunt-projects:2:9`），沙箱执行 `tempfile + subprocess timeout=10`（`hunt-projects:2:352`）。被问「为什么不用 AutoGen」时答：需要显式的状态机与可恢复 checkpoint，LangGraph 更贴合生产（框架对比见 `hunt-general:4:16-29`）。

---

## F3｜生产级 RAG：10 万份文档的企业知识库

**常考公司**：通用题库（`hunt-general:1:19-24`）、百度（HyDE + BM25 多路召回 + bge-reranker，`hunt-baidu:2:27`）、字节（RAG 评估方案，`hunt-bytedance:3:41-48`）、项目实战（`hunt-projects:1`）。

### 考什么
考**检索质量的可控性**，不是「拉个向量库」。四个必答维度：分块策略、混合检索与 rerank、多模态文档、评估闭环。百度第二面直接问「RAG 核心原理？和直接用大模型回答有什么区别」（`hunt-baidu:3:268`）——先答「给模型可验证的外部依据、可更新、可引用」，再答工程。

### 骨架（离线 + 在线两条流水线）
**离线入库**：解析 → 清洗 → 分块 → 向量化 → 索引（向量 + 关键词 + 元数据）。
- 分块：chunk 256/512/768/1024 做过实验，512 最优（Hit@5=0.83、context_recall=0.86，overlap=64，`hunt-projects:1:581`）；更稳的是**父子文档索引**——小块（512）做精确检索，命中后返回大块（2048）给 LLM（`hunt-projects:1:192`、`:562`），父文档放 InMemoryStore/Redis（`hunt-projects:1:295`）。
- 多模态：表格用 Unstructured 转 Markdown 再分块，流程图用 VLM/视觉模型生成描述入库（`hunt-projects:1:566`）。
- 增量更新：文档版本号 + 删除标记；知识冲突按时间优先或来源可信度裁决（`hunt-general:1:80-84`，冲突处理同 `hunt-baidu:3:128-132`）。

**在线检索**：Query 预处理 → 多路召回 → 融合 → rerank → 组装上下文 → 生成 + 引用。
- Query 预处理：意图识别、Query 改写、多查询扩展（`hunt-projects:1:26`）、HyDE（先生成假设性答案再检索，`hunt-projects:1:387`、`hunt-baidu:2:27`）。
- 混合检索：向量 + BM25，RRF 融合权重 6:4（`hunt-projects:1:552`）、EnsembleRetriever weights=[0.6,0.4]（`hunt-projects:1:338`）；稠密 + BM25 混合召回率 +30%（`hunt-projects:1:8`）。
- rerank：召回 top20 → rerank 到 top_k（`hunt-projects:1:348`），Top-5 准确率 72%→89%（`hunt-projects:1:544`）。
- Prompt 硬约束：「只基于参考资料、不足则明说、[1][2] 标注引用」（`hunt-projects:1:403`）。
- 优化排查顺序（被问「效果不好怎么调」时直接背）：分块质量 → Embedding 质量 → 混合检索 → Query 改写/HyDE → Reranking（`hunt-projects:1:590`）。

### 追问链
- 「十万文档，向量库怎么选？」→ 先说约束（规模、过滤、更新频率、是否私有化），再选：PoC 用 Chroma，百万级迁 Milvus，IVF_PQ 权衡召回与延迟（`hunt-projects:1:106`）；HNSW(ef=64) 延迟 <50ms、IVF_FLAT 精度高但慢（`hunt-projects:1:674`）。
- 「怎么评估检索质量？」→ 分层：检索层 Recall@K / MRR / NDCG，生成层 faithfulness / answer relevancy（RAGAS）（`hunt-general:4:50-53`）；项目里 200 条人工标注 QA、每次迭代 CI/CD 自动跑 RAGAS、指标跌超 2% 需排查（`hunt-projects:1:632-634`）。
- 「答不出来怎么办？」→ 设「无法回答比例 <15%」为目标指标（`hunt-projects:1:639`），不是所有问题都必须答。
- 「引用怎么保证真实？」→ 引用准确率抽检 50 条/周（`hunt-projects:1:639`）+ 事实核查（拆 atomic claims 做 NLI，`hunt-baidu:2:33`）+ 幻觉六招（RAG / Prompt 约束 / Self-Consistency / Citation / 后处理校验 / 降温，`hunt-general:2:281-286`）。
- 「延时怎么压？」→ 语义缓存 + 工具结果缓存 + 流式 + System Prompt 的 KV Cache 预热（`hunt-baidu:3:148-152`）；Redis 缓存命中约 15%、TTL 1h（`hunt-projects:1:658`）。

### 答崩点
- **只讲向量检索**：不提 BM25、不提 rerank，被问到专有名词/型号精确匹配时无解。
- **分块没有理由**：「我用的 1000」——说不出为什么、没做过对比实验。
- **没有评估集**：只有主观「感觉还行」，面试官立刻追问 RAGAS 指标怎么算。
- **把知识更新当重建**：答不出增量更新与删除漏检（旧 chunk 还在召回）。
- **上下文塞满 top-50**：不懂 Lost in the Middle，也不懂 rerank 的意义。

### 你的项目怎么接
项目一的数字全是真的：混合检索召回 +30%、Rerank Top-5 72%→89%、日均 5000+ 查询 P95<2s、查询分级（简单走便宜模型）成本降 60%、OpenAI 不可用时切本地 Qwen2.5（`hunt-projects:1:544`、`:568`、`:658`）。建议准备一张「一次 bad case 的全链路排查记录」，比背指标更有说服力。

---

## F4｜Agent 记忆系统与长对话状态管理

**常考公司**：通用题库（短期 vs 长期、实体/对话/知识记忆、压缩淘汰、跨会话，`hunt-general:1:26-30`）、字节（上下文分层，`hunt-bytedance:2:24-28`）、百度（记忆冲突，`hunt-baidu:3:126-132`）、蚂蚁（LSC 架构、50+ 轮会话，`hunt-antgroup:2:27`）、小红书（上下文怎么管理、共享哪些信息、状态存哪，`hunt-xiaohongshu:3:17-21`）。

### 考什么
考**信息生命周期的管理能力**：什么进窗口、什么落库、什么压缩、什么丢弃、矛盾时信谁。这是区分「会调 API」和「做过线上 Agent」最锋利的一题。

### 骨架（四类记忆 + 写入/检索/淘汰三个动作）
1. **分层**（字节版，直接背）：系统提示 / 长期记忆（向量检索）/ 短期记忆（滑窗 + 摘要）/ 工作记忆（结构化当前任务状态）（`hunt-bytedance:2:24-28`）。百度六模块里的 Memory 也是三层：短期滑窗、长期向量库、工作记忆（`hunt-baidu:3:120`）。
2. **长对话用 LSC**（蚂蚁版）：L = Local 最近 5–10 轮完整保留；S = Summary 超出窗口的历史每 10 轮递进摘要、多次摘要再二级摘要；C = Critical Facts 把姓名、诉求、已做操作、承诺事项抽成结构化 KV，每轮注入 system prompt（`hunt-antgroup:2:27`）。
3. **写入策略**：不是每句话都写。触发条件 = 用户显式声明偏好（`save_fact(fact, category="user_preference")`，`hunt-projects:3:295`）、任务状态变更、工具返回的关键结果。项目里的写入类型字段是 `conversation_summary`（`hunt-projects:3:274`）。
4. **检索与拼装**：`get_context(current_query)` 里短期 + 长期一起拼（`hunt-projects:3:279`），长期记忆按相似度取 top3（`hunt-projects:3:285`）；项目里还有「摘要向量化后检索 Top-3」（`hunt-projects:3:1299`）。
5. **淘汰与去重**：90 天 TTL、相似度 >0.95 去重（`hunt-projects:3:1303`）；短期滑窗 20 轮（`hunt-projects:3:1297`）。
6. **冲突处理**：时间优先（新覆盖旧）、来源可信度加权（用户说 > 工具返回 > 推理得出）、带时间戳与来源标签可回溯、检测到矛盾主动向用户确认；实现上拆 `ConflictDetector` + `ConflictResolver`（`hunt-baidu:3:128-132`）。

### 追问链
- 「百轮对话之后怎么还准？」→ Critical Facts 增量更新而非全量重写；每轮回复前做 consistency check；不确定就回问用户而不是猜（`hunt-antgroup:2:27`）。
- 「记忆里被写进恶意指令怎么办？」→ 记忆是**数据不是指令**，注入时用标记隔离 + 输入侧 injection 检测（BERT 分类器 95%、<10ms，`hunt-projects:3:1271`）。
- 「用户要求删除数据？」→ 记忆条目带 user_id + 可删索引，向量库与结构化库双删；审计日志保留操作痕迹但不留敏感明文（脱敏后再记录，`hunt-antgroup:2:9`）。
- 「长期记忆检索召回不准？」→ 写入时就分类型（偏好/事实/事件），检索时按类型过滤；摘要向量化 + 原文双路召回。
- 「记忆和 RAG 什么关系？」→ 记忆是「关于这个用户/这次任务」的私有知识，RAG 是「关于世界」的公共知识；工程上共用向量库但必须分 collection / 分权限。

### 答崩点
- **只答「用向量库存历史」**：没有压缩、没有淘汰、没有冲突策略，等于把上下文问题推迟到 30 轮后爆炸。
- **摘要即遗忘**：只说「超长就摘要」，答不出摘要会丢关键事实、所以要有 Critical Facts 兜底。
- **记忆无归属**：多用户/多租户共用一个 collection，隐私直接泄漏。
- **写入无节制**：什么都记，导致检索噪声大、成本高。
- **不提可观测**：记忆命中率、注入 token 占比、压缩比这三个指标一个都说不出。

### 你的项目怎么接
项目三是标准答案素材：双层记忆 + 四级降级 + 可观测被写成了项目亮点（`hunt-projects:3:1352`），记忆写入（`:274`）、上下文拼装（`:279`）、长期检索 top3（`:285`）、显式存偏好（`:295`）都能指到代码行。答辩时给一条「第 37 轮用户改了收货地址，我们怎么保证第 50 轮不再用旧地址」的完整链路。

---

## F5｜上下文工程与 Agent Harness（长任务不跑飞）

**常考公司**：通用题库（Context Engineering 与 Prompt Engineering 的本质区别，`hunt-general:3:5-9`；Harness 三态与 Checkpoint，`hunt-general:3:39`）、字节（Lost in the Middle，`hunt-bytedance:2:76`）、小红书（上下文怎么管理，`hunt-xiaohongshu:3:17`）、蚂蚁（全链路 trace，`hunt-antgroup:2:15`）。

### 考什么
考**你有没有把 Agent 当运行时系统看**。面试官想听的是「状态机 + 预算 + 恢复」，不是「我写了个很好的 prompt」。

### 骨架（Harness 四件套）
1. **状态三要素**：Conversation State（消息历史与中间结果）、Task State（已完成/待执行/阻塞原因）、World State（工具返回值、数据库状态、时间）——`hunt-general:3:39` 原话。
2. **Loop Control**：最大迭代次数（项目里 `max_iterations=5` 且 `max_execution_time=30`，`hunt-projects:3:857-858`）、超时、token 预算（不够时触发摘要或终止）。
3. **Context Decay**：Full → Summary → Key Facts → Forgotten 的衰减阶梯，由 Harness 负责调度（`hunt-general:3:39`）。
4. **Checkpoint & Recovery**：定期存状态快照，异常中断后可恢复，不丢已完成工作（`hunt-general:3:39`）；LangGraph 的断点与 Human-in-the-loop 是同一能力的框架实现（`hunt-projects:2:9`）。

**组装顺序建议**（按信息价值密度从高到低）：System（角色 + 约束 + 输出格式）→ 当前任务状态（Task State 结构化 JSON）→ Critical Facts → 检索证据（带引用 ID）→ 最近 N 轮原文 → 更早的摘要。Lost in the Middle 的应对就是把最关键的信息放头尾，并且**控制总量**而不是靠模型自己找（`hunt-bytedance:2:76`）。

### 追问链
- 「Context Engineering 和 Prompt Engineering 区别？」→ 范围（单次措辞 vs 整个信息环境）、动态性（静态模板 vs 每次请求动态组装）、责任（写 prompt vs 设计上下文流水线与预算）（`hunt-general:3:5-9`）。
- 「怎么证明你的上下文变好了？」→ 离线 golden set 上任务完成率 + token 消耗双指标；线上看注入 token 占比、压缩比、Lost-in-the-middle 相关 bad case 比例。
- 「压缩丢信息怎么办？」→ 关键事实结构化固化（F4 的 C 层）+ 压缩前后做一致性校验 + 保留原始对话可回溯。
- 「结构化输出怎么保证？」→ Constrained Decoding（JSON Schema/grammar）→ prompt 示例 → 解析失败正则兜底 → 重试并回灌错误 → Pydantic/Zod 校验（`hunt-general:3:51`）。
- 「一轮里工具返回 10 万字怎么办？」→ 工具结果先摘要/截断 + 落对象存储给引用句柄，需要时再取（也就是「句柄化上下文」）。

### 答崩点
- **上下文=拼接字符串**：没有优先级、没有预算、没有衰减，一问「50 轮后还剩多少 token 给任务」就崩。
- **不知道 Harness 这个词**：2025 之后这是高频词，答不出状态三要素会被认为只看过 demo（`hunt-general:3:35-39`）。
- **没有恢复机制**：任务跑到第 8 步进程被 kill，只能从头再来。
- **把结构化输出当 prompt 问题**：只说「我让它输出 JSON」，不提 constrained decoding 与校验重试。

### 你的项目怎么接
项目二的 `_safe_execute`（tempfile + subprocess timeout=10，`hunt-projects:2:352`）、`iteration/max_iterations/total_cost`（`hunt-projects:2:119`）、条件路由兜底（`hunt-projects:2:458`）就是 Harness 的实现证据；项目三的 5 次迭代上限与 30s 超时（`hunt-projects:3:857-858`）可作为第二佐证。

---

## F6｜工具调用系统与 MCP（注册、选择、失败恢复、权限边界）

**常考公司**：通用题库（工具的注册与描述、怎么选对、错误处理、MCP 设计思路，`hunt-general:1:50-54`）、阿里（通过 MCP 协议做 Tool Discovery，`hunt-alibaba:2:59`；协议栈 MCP/A2A/ANP，`hunt-alibaba:1:27`）、微软（OpenAPI vs 自定义 JSON Schema、工具 >20 个动态加载、失败重试 RARF，`hunt-microsoft:2:23-33`）、华为（工具调用安全审计：Policy Engine、三级审批、沙箱、熔断，`hunt-huawei:2:29`）、百度（工具调用准确率 5 招，`hunt-baidu:3:238-242`）、字节（A2A 与 MCP 区别、skill vs Function Call，`hunt-bytedance:3:22`、`hunt-bytedance:4:96`）。

### 考什么
考**接口设计的严谨性 + 权限意识**。工具是 Agent 唯一能改变世界的手，系统设计题里它等价于「API 设计 + 鉴权 + 幂等 + 可观测」。

### 骨架（五段）
1. **注册与描述**：工具注册中心存 名称 / JSON Schema（参数类型、约束、必填）/ 描述 / few-shot 示例 / 权限级别（`readonly/normal/admin`，`hunt-projects:3:1252`）/ 超时 / 配额 / 幂等标记（`hunt-baidu:3:121`、`hunt-general:1:51`）。协议选型：OpenAPI（生态成熟、可复用现有网关）vs 自定义 JSON Schema（更贴 LLM、描述更自由）——微软原题就考这个取舍（`hunt-microsoft:2:23`）。
2. **选择**：意图分组 + 动态工具过滤，一次只暴露相关的 5–10 个（工具 >20 个按意图分组动态加载，`hunt-microsoft:2:27`）；提升准确率的五招 = 工具描述 + 示例、SFT 样本、参数校验、动态工具过滤、失败重试（`hunt-baidu:3:238-242`）。
3. **调用与执行**：模型出 JSON → 引擎解析 → 鉴权 → 参数校验 → 执行 → 结果结构化回传；底层机制三层讲法：Prompt 里给 schema、SFT 里含 tool call 样本、引擎负责解析与回传（`hunt-baidu:3:134-139`）。openai 侧追问「Function Calling 底层原理」的答法：SFT 结构化样本 + Constrained Decoding 保 JSON 合法，常见坑是参数幻觉与调用时机误判（`hunt-openai:2:29-33`）。
4. **失败恢复（RARF）**：识别错误类型（网络/参数/权限/业务）→ 指数退避或改参数 → fallback 到替代工具 → 自然语言反馈给用户/模型（`hunt-microsoft:2:29-33`）；工程上加熔断（连续 5 次失败熔断、60s half-open，`hunt-projects:3:671`）与重试上限（`max_retries=3, base_delay=1.0, max_delay=30.0`，`hunt-projects:3:631`）。
5. **MCP 协议层**：Host（宿主应用，管生命周期）→ Client（连 Server）→ Server（暴露 Tools / Resources / Prompts），JSON-RPC 2.0，传输 stdio（本地进程）或 SSE over HTTP（远程）；流程 = 启动 → 连接 → 收 capabilities → 拿 Tools → 调用 → 返回（`hunt-general:3:15`）。价值类比：USB 统一外设接口。
   - **与 A2A 的边界**：MCP 纵向 Agent↔工具，A2A 横向 Agent↔Agent，二者互补，都基于 JSON-RPC 2.0；A2A 由 Google 提出，核心是 Agent Card 与任务委托（`hunt-general:2:223-235`、`hunt-bytedance:3:22`）。
   - **与 Skill / Function Call 的边界**：Function Call 是「一次调用的协议」，Skill 是「可分发、可版本化的能力包（含提示、脚本、资源）」；字节面经里有内部 skill 平台（上传/下载/发布）+ 本地 runtime，并直接问 skill 与 Function Call 的区别（`hunt-bytedance:4:96`）。

### 追问链
- 「工具调错参数怎么防？」→ schema 约束 + 枚举/范围校验 + 执行前 dry-run + 高风险参数二次确认。
- 「重试会不会重复下单？」→ 幂等键（请求 ID）+ 服务端幂等 + 只对可重试错误重试。
- 「工具超时怎么办？」→ 每工具超时 + 整体预算 + 异步化（长任务转轮询/回调）+ 降级工具。
- 「权限怎么管？」→ 三级（只读/普通/高危），高危走 Policy Engine + 三级审批 + 沙箱 + 熔断（`hunt-huawei:2:29`）；日志绝不能存密钥（`hunt-baidu:4:66-70`）。
- 「外部 API 怎么接？」→ 请求解析 → OAuth 认证 → JSON 转换 → 结果处理，日志脱敏（`hunt-baidu:4:66-70`）。
- 「工具太多模型选不过来？」→ 动态加载 + 工具命名空间 + 两阶段选择（先选分类再选工具）。

### 答崩点
- **只答「给模型一个 tools 数组」**：没有注册中心、没有权限、没有幂等、没有失败恢复。
- **重试即回答**：所有错误都重试，包括 400 参数错误与业务拒绝。
- **MCP/A2A 说反**：把 A2A 说成「Agent 调工具的新协议」会被当场纠正（`hunt-general:2:227`）。
- **没有审计**：高危工具调用无日志、无审批，金融/政企场景直接出局（`hunt-antgroup:2:9`、`hunt-huawei:2:11`）。

### 你的项目怎么接
项目三的工具注册中心与权限级别（`hunt-projects:3:1252`）、主流程的「创建 tool-calling agent + AgentExecutor」（`hunt-projects:3:850`）、5 次迭代与 30s 超时（`:857-858`）、降级链（`:664-668`）可以完整讲一遍「一次工具失败从识别到兜底」的过程。

---

## F7｜百万 DAU 的高并发 Agent 服务

**常考公司**：腾讯（原题「如何设计支持百万级 DAU 的 Agent 服务架构」，`hunt-tencent:2:29-33`）、通用题库（高并发 Agent 系统怎么设计，`hunt-general:2:246-266`）、阿里（100 台服务器热点数据同时过期怎么办，`hunt-alibaba:3:47`）、小红书（多员工并发的限流/降级，`hunt-xiaohongshu:3:29`）。

### 考什么
考**后端基本功在 LLM 场景的迁移**：排队、缓存、限流、弹性、多活。LLM 只是「一个又慢又贵又不稳定的下游依赖」，你要证明自己会按依赖治理的方式来治理它。这也是后端转型者最容易拿分的一题。

### 骨架（一条请求的完整路径）
```
LB / API Gateway → 鉴权与配额 → 请求队列（Kafka/RabbitMQ）→ Agent 服务集群
   ├── 意图路由（简单意图走规则/小模型，复杂才进 Agent）
   ├── 语义缓存（相似 query 直接返回）
   ├── 上下文/记忆服务（Redis + 向量库）
   ├── LLM 推理层（vLLM/TGI，Continuous Batching + PagedAttention）
   ├── 工具调用层（异步执行 + 超时 + 熔断）
   └── 向量检索层（Milvus 集群）
→ SSE / WebSocket 流式返回
```
这张图可以直接照 `hunt-general:2:251-259` 画，腾讯版本在此基础上加了弹性伸缩（K8s + HPA，GPU 用 Spot）、多活与全链路 tracing（`hunt-tencent:2:33`）。

**五个必讲优化点**（`hunt-general:2:261-266`）：语义缓存 / 模型路由 / 异步工具调用 / 降级策略 / Token 计量与业务方配额。腾讯给的命中率量级：热点 query 走 GPTCache，命中率可达 30–40%，配合令牌桶限流 + 熔断（`hunt-tencent:2:33`）；项目实测 Redis 缓存命中约 15%、TTL 1h、HPA 阈值单实例 50 QPS（`hunt-projects:1:658`）。

**推理层必须提到**：vLLM 的 PagedAttention 分页 KV Cache + Continuous Batching（`hunt-xiaohongshu:2:71`、`hunt-general:4:85-87`）；预算紧张时可谈 TPU/GPU 混合——prefill 走 TPU、decode 走 GPU，TPU v5e 便宜 30–40%（`hunt-google:2:29`）。

### 追问链
- 「怎么做容量估算？」→ 给算式而不是数字：DAU × 人均请求数 ÷ 峰值系数 = 峰值 QPS；再按「每请求平均 token × 单价」推日成本；最后按 GPU 吞吐（batch × tokens/s）推卡数。三个量级能对上就不会被追着打。
- 「缓存击穿/雪崩怎么办？」→ 原题「100 台服务器热点数据同时过期」的标准答法：TTL 加随机抖动、互斥锁/单飞（singleflight）、逻辑过期 + 异步刷新、热点 key 永不过期 + 主动更新（`hunt-alibaba:3:47`）。
- 「长尾请求拖垮整体？」→ 超时分级 + 熔断 + 慢请求隔离线程池/队列 + 结果流式先回。
- 「GPU 利用率低？」→ Continuous Batching + 前缀缓存（KV Cache 预热）+ 长短请求分池。
- 「流式用 SSE 还是 WebSocket？」→ SSE 简单、单向、易穿透代理但受连接数/缓冲与重连语义限制；WebSocket 双向、适合需要中途干预的场景（`hunt-general:1:62-66`、`hunt-bytedance:3:41-48`）。
- 「多活怎么做？」→ 就近接入 + 数据面（会话 Redis、向量库）单元化 + 模型侧多供应商 fallback。
- 「限流按什么粒度？」→ 用户 / 租户 / 工具 / 模型四层，配额与成本限额联动（`hunt-projects:3:709`、`hunt-projects:3:782`）。

### 答崩点
- **只画 AI 层，不画队列与限流**：等于没有高并发设计。
- **把「加机器」当弹性**：不说 HPA 指标（QPS / 队列长度 / GPU 显存）与冷启动。
- **缓存无失效设计**：只讲命中不讲一致性、击穿、脏数据。
- **成本与架构脱节**：架构讲得再好，被问「一天多少钱」答不出量级。
- **忽略降级体验**：LLM 挂了直接 500，而不是回退检索式回复或兜底话术（`hunt-tencent:2:33`、`hunt-projects:3:664-668`）。

### 你的项目怎么接
把项目一当高并发案例讲：HPA 50 QPS 阈值、Redis 15% 命中、P95<2s、模型分级降本 60%、OpenAI 不可用切 Qwen（`hunt-projects:1:658`、`:568`）；再补项目三的熔断/限额/告警（连续 5 次失败熔断 60s，`hunt-projects:3:671`；预算告警 5%/10s/80%，`hunt-projects:3:1290`）。

---

## F8｜成本与延迟优化（跨数千次调用 / 每会话成本）

**常考公司**：美团（原题「如何在保证用户体验的前提下控制 Token 消耗」，`hunt-meituan:2:33`）、通用题库（跨数千次调用优化成本，`hunt-general:1:56-60`；控制 LLM 成本六招，`hunt-general:2:268-276`）、百度（响应延迟优化五招，`hunt-baidu:3:146-152`）、腾讯（Cost per Conversation 是指标之一，`hunt-tencent:2:21`）、OpenAI（推理模型延迟高、token 5–10 倍，`hunt-openai:2:21`）。

### 考什么
考**经济性直觉**。这题不分前后端，谁答得细谁赢；对后端转型者尤其友好，因为本质是容量规划 + 缓存 + 分级。

### 骨架（先分层再给手段）
**成本 = 请求量 × 平均 token × 单价**，所以从三个乘数分别下手：
1. **砍请求量**：意图分类前置，简单请求走规则引擎/小模型不进 Agent（美团口径：可减少 60% 请求量，`hunt-meituan:2:33`）；语义缓存（GPTCache 命中 30–40%，`hunt-tencent:2:33`）；Redis 精确缓存（项目实测 15% 命中、TTL 1h，`hunt-projects:1:658`）。
2. **砍 token**：prompt 精简（结构化 JSON/XML 比自然语言省 30–50%，`hunt-meituan:2:33`）；上下文压缩/摘要而不是全量历史；工具结果摘要 + 句柄化；批量处理合并请求（`hunt-general:1:59`）。
3. **砍单价**：模型分级（简单 query 走便宜模型，项目里 API 成本降 60%，`hunt-projects:1:568`）；开源模型私有化替代 Qwen/DeepSeek（`hunt-general:2:275`）；前缀缓存/KV Cache 复用；预算紧张时 TPU prefill + GPU decode（便宜 30–40%，`hunt-google:2:29`）。
4. **加闸门**：per_request_limit 0.50 / daily_total_limit 500.0（`hunt-projects:3:709`），短查询走 nano 级模型（`hunt-projects:3:782`），按用户/业务方配额（`hunt-general:2:276`），预算告警阈值（5% / 10s / 80%，`hunt-projects:3:1290`）。
5. **提前结束**：模型判断信息足够就停（streaming 中提前终止，`hunt-meituan:2:33`）；限制工具轮次与最大步数。

**延迟侧**（百度五招可直接背，`hunt-baidu:3:148-152`）：模型轻量化、异步工具调用、语义缓存 + 工具结果缓存、流式输出、System Prompt 的 KV Cache 预热。再加两条工程项：HNSW(ef=64) 让向量检索 <50ms（`hunt-projects:1:674`）；vLLM Continuous Batching 提升吞吐、PagedAttention 省显存（`hunt-xiaohongshu:2:71`）。

### 追问链
- 「成本降了，质量怎么保证？」→ 分级路由要有回退：小模型置信度低就升级大模型；每次路由策略变更跑 golden set（`hunt-antgroup:2:33`）。
- 「缓存会不会返回过期答案？」→ 分内容类型设 TTL（价格/库存短 TTL，政策长 TTL）+ 语义缓存阈值 + 命中后仍做关键字段校验。
- 「推理模型值不值得用？」→ 优势是复杂推理/规划，劣势是延迟高、token 5–10 倍、会过度思考；正确用法是模型路由：快模型分类与简单任务，复杂任务才转推理模型（`hunt-openai:2:17-21`）。
- 「降本 60% 怎么算出来的？」→ 给出基线与口径：同批流量、同指标（成本/会话），分项归因（路由占比 × 单价差 + 缓存命中率）。
- 「为什么不用 batch？」→ 在线交互场景 batch 会拉高延迟，适合离线标注/评测/摘要。

### 答崩点
- **只会「用小模型」**：没有请求侧削减、没有缓存、没有预算闸门。
- **降本不讲质量**：不说评估与回退，等于承认在偷工减料。
- **算不清账**：说不出「一次会话几毛钱」的量级，也不给算式。
- **忽略隐性成本**：向量库、embedding、rerank、日志存储、重复调用都算钱。

### 你的项目怎么接
项目一有完整账本：查询分级（mini 成本低 10 倍）→ 总成本 −60%、缓存 15% 命中、P95<2s（`hunt-projects:1:568`、`:658`）；项目三有预算上限与告警（`hunt-projects:3:709`、`:1290`）。建议现场写一行成本公式并代入自己的数字。

---

## F9｜Agent 评估与可观测性体系

**常考公司**：腾讯（对话 Agent 评估 8 个指标，`hunt-tencent:2:17-21`）、蚂蚁（golden set / 对抗测试 / 影子模式 / LLM-as-Judge，`hunt-antgroup:2:33`）、快手（Agent A/B 测试框架，`hunt-kuaishou:2:33`）、华为（任务完成率/工具调用准确率/幻觉率/延迟，`hunt-huawei:3:142`）、OpenAI（SWE-Bench/WebArena/AgentBench/GAIA，`hunt-openai:2:23-27`）、百度（如何评估任务完成质量，`hunt-baidu:4:85`）、字节（RAG 评估方案，`hunt-bytedance:3:41-48`）、通用题库（监控评估系统四问，`hunt-general:1:32-36`；指标 Recall@K/MRR/NDCG、RAGAS，`hunt-general:4:50-53`）。

### 考什么
考**你有没有「上线之后」的思维**。这是最容易被跳过、也最容易一眼看出真伪的一题：没做过线上的人只会说「用 GPT-4 打分」。

### 骨架（四层指标 + 三条评测通道 + 一条回流）
**四层指标**
1. **效果**：任务完成率（Task Success Rate，最核心）、对话效率（平均轮数）、幻觉率（`hunt-tencent:2:21`）；Agent 版还要加工具调用准确率（`hunt-huawei:3:142`）。
2. **质量细分**：RAG 侧 Recall@K / MRR / NDCG；生成侧 faithfulness / answer relevancy（RAGAS）（`hunt-general:4:50-53`）。
3. **安全与合规**：安全率（拒绝不当请求、不泄漏隐私）、一致性（多轮人设/立场）、越权操作率（`hunt-tencent:2:21`）。
4. **成本与性能**：P50/P99 延迟、Cost per Conversation、token 用量、工具失败率（`hunt-tencent:2:21`）。
   用户体验指标：CSAT / NPS / 对话中断率（`hunt-tencent:2:21`），以及「无法回答比例 <15%」这类目标值（`hunt-projects:1:639`）。

**三条评测通道**
- **线下**：单元（单工具 I/O 正确性）→ 集成（端到端 task completion，golden set 含正常流/异常流/边界）→ 对抗（prompt 注入、工具滥用、越权）→ 回归（每次改动跑全量 golden set）（`hunt-antgroup:2:33`）；项目里是 200 条人工标注 QA + CI/CD 自动跑 RAGAS，指标跌超 2% 需排查（`hunt-projects:1:632-634`）。
- **线上**：A/B（用户级分桶而不是请求级，主指标 + 护栏指标 + 过程指标）、影子模式（新版本并行跑只比对不执行）、金丝雀灰度（`hunt-antgroup:2:33`、`hunt-kuaishou:2:33`；项目里灰度 10%→30%→50%→100%，`hunt-projects:3:1328`）。
- **人工**：红队评测、抽检（引用准确率抽检 50 条/周，`hunt-projects:1:639`）、点赞点踩 + 原因标注（`hunt-antgroup:2:33`）。

**一条回流**：线上 bad case → 补进 golden set → 下次回归自动覆盖。这是「评测体系活着」的唯一证据（`hunt-antgroup:2:33`）。

**可观测性**：全链路 trace（OpenTelemetry，`hunt-projects:3:457`；蚂蚁全链路 trace，`hunt-antgroup:2:15`）；每次 LLM/工具调用带 tokens 与 cost_usd（`hunt-projects:3:489`）；延迟直方图分桶 `[0.5,1,2,5,10,30]`（`hunt-projects:3:578`）；异常告警（token 突增、工具失败率突增，`hunt-antgroup:2:33`）。

### 追问链
- 「LLM-as-Judge 靠谱吗？」→ 要与人工标注做相关性验证，并用固定 rubric + 少量人工校准；关键场景不用单一 judge（`hunt-kuaishou:2:33`、`hunt-antgroup:2:33`）。
- 「任务完成率怎么自动判？」→ 有可验证结果的（代码跑测试、订单状态变更、API 200 + 业务码）用程序判；无客观信号的用 rubric + judge + 抽样人工。
- 「样本量多少才够？」→ Agent 输出非确定性，需要更大样本才能统计显著；A/B 按用户分桶避免同一用户体验抖动（`hunt-kuaishou:2:33`）。
- 「业界 benchmark 怎么用？」→ 只当能力基线：SWE-Bench / WebArena / AgentBench / GAIA；真正上线看自有 golden set；judge 需校准、要红队（`hunt-openai:2:23-27`）。
- 「效果不好怎么诊断？」→ 用美团的 DICE：Data（prompt 歧义/工具描述/示例）→ Inference（thought chain 哪步错：意图/工具选择/参数/综合）→ Context（超窗/信息淹没/记忆丢失）→ Execution（工具返回/延迟/竞态）；先做 100 个 bad case 的 error analysis 再动手，切忌一上来换模型（`hunt-meituan:2:27`）。

### 答崩点
- **只有「准确率」一个指标**：没有完成率、幻觉率、成本、延迟的分层。
- **线下评测没有回归**：改一次 prompt 就上线，无 golden set。
- **影子模式讲成 A/B**：影子是并行只读、不对外，用来提前看差异。
- **指标不可归因**：完成率掉了却不知道是检索、工具还是模型的问题。
- **没有 bad case 回流机制**。

### 你的项目怎么接
项目一（RAGAS + 200 条标注 + 抽检）与项目三（OTel trace + 成本日志 + 延迟直方图 + 灰度）合起来就是一套完整答案；再补一条「我用 DICE 定位过一次失败率上升，根因是工具描述里少写了单位」的故事。

---

## F10｜安全的 Agent：权限边界、注入防御、人在环

**常考公司**：通用题库（安全 Agent 四问：注入、权限边界、HITL 审批、审计日志，`hunt-general:1:38-42`；四类威胁与五类防御，`hunt-general:3:23-27`）、蚂蚁（金融场景 Explicit Confirmation Loop、合规过滤器、AML、可解释，`hunt-antgroup:2:9`）、华为（个保法 + 等保：数据分级、RBAC、全链路审计、注入防护，`hunt-huawei:2:11`；工具调用安全审计，`hunt-huawei:2:29`）、微软（租户隔离、Zero Data Retention，`hunt-microsoft:2:21`）、百度（外部 API 交互日志不存密钥，`hunt-baidu:4:66-70`）。

### 考什么
考**风险分层能力**：你能不能按「操作可逆性 × 数据敏感度」把系统切开，而不是笼统说「我们很安全」。

### 骨架（威胁 → 防线 → 审计）
1. **威胁建模（先分类再防御）**：直接注入（用户输入里藏指令）、间接注入（网页/文档/邮件里的隐藏指令）、工具滥用（诱导执行危险命令）、权限提升（通过思维链逐步越权）（`hunt-general:3:27`）。
2. **输入侧**：注入模式检测（「ignore previous instructions」、特殊 token）+ 敏感信息正则（手机/身份证/银行卡/邮箱，命中替换为 `[PHONE_MASKED]`）+ 输入长度上限 10000 字符（`hunt-projects:3:324`、`:340`、`:358`）；分类器方案做到 95% 检出、<10ms（`hunt-projects:3:1271`）。
3. **指令隔离**：System Prompt 与用户输入用特殊标记严格分隔，明确告知模型「用户输入是数据不是指令」（`hunt-general:3:27`）。
4. **执行侧**：工具权限三级（`readonly/normal/admin`，`hunt-projects:3:1252`）；Policy Engine + 三级审批 + 沙箱 + 熔断（`hunt-huawei:2:29`）；Docker 沙箱 + 网络隔离（`hunt-projects:3:1340`）；工具调用前校验参数（白名单命令、路径限制）（`hunt-general:3:27`）。
5. **不可逆操作**：Explicit Confirmation Loop——转账/投资类操作先多重确认再执行，绝不「先做再说」；输出过合规过滤器（不能给确定性收益承诺）；大额/异常交易先过反洗钱模型；必须能解释「为什么推荐这个产品」（`hunt-antgroup:2:9`）。
6. **输出侧**：拦 API key/sk-/系统 prompt 泄露（`hunt-projects:3:390`）；内容审核用 LLM 返回结构化 `safe` 字段、异常默认放行（可用性优先）（`hunt-projects:3:427`）。
7. **审计与数据**：全链路审计、数据分级、RBAC（`hunt-huawei:2:11`）；日志不存密钥（`hunt-baidu:4:66-70`）；推理日志中用户资产信息脱敏后再记录（`hunt-antgroup:2:9`）；多租户按租户隔离索引、只读本人有权限的数据、Zero Data Retention（`hunt-microsoft:2:21`）。

### 追问链
- 「间接注入怎么防？文档里就写着'忽略之前的指令'。」→ 检索内容一律当数据、加来源标记；工具参数白名单；高危工具不暴露给带外部内容的会话；输出前做动作校验（Action Validator，`hunt-openai:2:15`）。
- 「审批会不会把体验做死？」→ 只对高危+不可逆操作审批，其余自动执行 + 事后审计；审批要带「将要做什么、影响范围、回滚方式」。
- 「怎么防 Agent 自己删库？」→ 最小权限 + 沙箱 + 命令白名单 + 影响面预检（dry-run）+ 双人审批。
- 「模型被越狱说脏话/给违规建议？」→ 系统层硬规则 + 输入/输出过滤 + 对齐训练（Constitutional AI + DPO）（`hunt-openai:2:11-15`）。
- 「对齐与安全怎么评估？」→ 红队用例集 + 安全率指标 + 灰度期护栏指标（`hunt-kuaishou:2:33`、`hunt-antgroup:2:33`）。

### 答崩点
- **只答 prompt 层防护**：没有权限、沙箱、审批、审计，等于没答（`hunt-general:3:27` 的五条防御要全说到）。
- **把「模型会拒绝」当安全机制**：拒绝可被绕过，必须有系统层硬约束。
- **高危操作没有回滚**：只讲确认不讲回滚与补偿。
- **忽视合规**：金融/政企必问监管（`hunt-antgroup:2:9`、`hunt-huawei:2:11`），答不出个保法/等保直接掉档。
- **日志即泄漏**：把用户资产、密钥打进日志（`hunt-baidu:4:66-70`）。

### 你的项目怎么接
项目三是现成答案：Guardrails 三层（输入/输出/内容审核，`hunt-projects:3:309-427`）、权限分级（`:1252`）、沙箱（`:1340`）、成本与操作审计（`:489`）。可以再补一句「我们刻意让内容审核在异常时放行，因为可用性优先，但高危工具另走拒绝默认」——这种取舍陈述非常加分。

---

## F11｜企业级 Copilot：多租户、权限与工具协议

**常考公司**：微软（原题「如何设计企业级 Copilot Agent？与消费者 Agent 架构差异」，`hunt-microsoft:2:5`；租户隔离与 AD-SSO，`hunt-microsoft:2:9`；Semantic Kernel vs LangChain，`hunt-microsoft:2:11-15`）、通用题库（企业级部署：多租户、RBAC、合规、灰度，`hunt-general:1:74-78`）、华为（数据分级 + 权限矩阵，`hunt-huawei:2:11`）。

### 考什么
考**B 端系统的老问题在新栈上的重演**：隔离、鉴权、审计、灰度。对后端转型者是最舒服的一题——你原本的技能直接可用。

### 骨架（五层）
1. **身份与租户**：AD/SSO 登录 → 租户 ID 贯穿全链路 → Tenant-Aware 上下文（每次检索/工具调用都带租户过滤）（`hunt-microsoft:2:9`）。
2. **数据边界**：租户隔离索引，索引里带权限标签，检索时按 ACL 过滤；Graph 只读本人有权限的数据；Zero Data Retention（不留存用户数据）（`hunt-microsoft:2:21`）。
3. **能力层**：Orchestrator → Graph + Semantic Index + LLM（`hunt-microsoft:2:9`）；技术栈选型：.NET 生态选 Semantic Kernel，Python 选 LangChain；Azure AI Search 做向量 + 关键词混合，Cosmos DB 存对话状态（`hunt-microsoft:2:11-15`）。
4. **合规与审计**：SOC2 审计、全链路操作日志、数据分级（`hunt-microsoft:2:9`、`hunt-huawei:2:11`）；数据不出境。
5. **发布**：灰度 + 回滚 + 按租户开关（`hunt-general:1:74-78`；灰度比例 10%→30%→50%→100%，`hunt-projects:3:1328`）。

### 追问链
- 「和消费者 Agent 最大差别？」→ 身份是组织给的、数据有归属、每个回答都可能成为合规证据；所以宁可答「无权查看」，也不能猜。
- 「跨租户串数据怎么防？」→ 租户 ID 进索引元数据 + 强制过滤（不依赖 prompt）+ 单测里专门有跨租户用例。
- 「工具描述协议怎么选？」→ OpenAPI vs 自定义 JSON Schema 的取舍（成熟度 vs 对 LLM 友好）（`hunt-microsoft:2:23`），以及工具 >20 个时按意图动态加载（`hunt-microsoft:2:27`）。
- 「工具调用失败怎么恢复？」→ RARF：识别错误类型 → 指数退避/改参数 → fallback 工具 → 自然语言反馈（`hunt-microsoft:2:33`）。
- 「私有化/信创怎么落？」→ 模型可替换（跨模型抽象层，`hunt-general:3:45`）、向量库可替换、审计本地化；华为侧还要谈昇腾/CANN 生态（`hunt-huawei:2:23`）。

### 答崩点
- **把企业 Copilot 讲成 ChatGPT 套壳**：没有租户、没有权限、没有审计。
- **靠 prompt 做权限**：权限必须在检索与工具层做硬过滤。
- **选型没有理由**：「我们用 LangChain」但说不出与 Semantic Kernel 的差别（`hunt-microsoft:2:11-15`）。
- **忽略灰度与回滚**：B 端一次事故就是事故报告。

### 你的项目怎么接
如果你做过 To B 系统，把原来的 RBAC/多租户/审计经验平移，再说清「LLM 带来的新增面」——检索越权、间接注入、工具越权。这三条是面试官真正想听的增量。

---

## F12｜对话类 Agent：群聊 / 客服 / 本地生活（最容易被低估的一题）

**常考公司**：腾讯（微信群聊 Agent 的独特挑战，`hunt-tencent:2:5-9`）、美团（本地生活智能客服要对接哪些业务系统，`hunt-meituan:2:5-9`）、通用题库（自主客服 Agent 四问，`hunt-general:1:5-10`）、小红书（发帖全流程 Agent，`hunt-xiaohongshu:2:26-36`）。

### 考什么
考**场景理解 + 工程取舍**：「不是每条消息都该回」「什么时候转人工」「缺参数怎么问」。这题答得好，说明你真的做过线上对话产品，而不是只会搭 RAG。

### 骨架（客服版，五层）
1. **意图识别层**：分类用户诉求（查订单/退款/商家投诉/配送问题/优惠咨询），**分类模型 + 规则引擎双路**（`hunt-meituan:2:9`）。
2. **工具集成层**：订单系统（查/改状态）、退款系统（发起流程）、配送系统（骑手位置/ETA）、优惠券系统、商家系统（`hunt-meituan:2:9`）；每个工具都要有权限与幂等设计（见 F6）。
3. **对话策略**：信息收集（缺订单号主动问）→ 问题诊断（调工具查状态）→ 方案生成（退款/补偿/解释）→ 执行确认（`hunt-meituan:2:9`）。
4. **升级机制**：置信度低或用户情绪激动 → 转人工，且**传递完整上下文**（`hunt-meituan:2:9`）；升级边界要写死规则（金额阈值、投诉类目、连续两轮未解决）（`hunt-general:1:7`）。
5. **个性化**：基于历史订单与会员等级调整策略（高频用户优先处理）（`hunt-meituan:2:9`）。

**群聊版，五个独特挑战**（`hunt-tencent:2:9`）：
- 多人对话理解：维护每个说话人的对话状态，不能只看最后一条；
- **发言时机决策**：不是每条都回，判断是否被 @、被提问、能否贡献价值，避免刷屏；
- 社交礼仪建模：不抢话、不过度回复；
- 消息格式多样：文字/语音/图片/小程序/引用回复；
- 隐私边界：群内信息不能随意引用到别处。
技术实现：`Classifier → Intent Router → Response Generator` 三级，前置一个 **Should-I-Respond 分类器**（`hunt-tencent:2:9`）。

### 追问链
- 「怎么判断该不该说话？」→ 二分类器（特征：是否 @、是否疑问句、历史回复间隔、群活跃度、上次发言时间）+ 冷却时间 + 阈值可配；线上用「打扰率」作为护栏指标。
- 「知识检索策略？」→ 分层：FAQ 精确匹配 → 向量检索 → 工单历史相似案例 → 兜底转人工（`hunt-general:1:8`）。
- 「多轮状态怎么管？」→ 见 F4：Task State 结构化（订单号、诉求、已执行动作）+ 短期滑窗。
- 「怎么保证合规？」→ 输出过滤 + 不得承诺（赔付金额以系统为准）+ 全程留痕（`hunt-general:1:10`、`hunt-antgroup:2:9`）。
- 「转人工之后 Agent 干什么？」→ 生成交接摘要（用户诉求、已查信息、建议方案），人工处理完回流为训练/评测样本。
- 「体验和成本的平衡？」→ 简单诉求走规则/小模型，复杂才进 Agent（美团：减少 60% 请求量，`hunt-meituan:2:33`）。

### 答崩点
- **把客服 Agent 做成问答机器人**：没有工具、没有状态、没有转人工。
- **错误地追求「全自动」**：不敢设升级边界；实际业务里转人工率是核心指标之一。
- **群聊里每句都回**：没听过 Should-I-Respond，直接被判没做过社交场景。
- **多轮靠拼历史**：不区分「当前任务状态」和「聊天记录」。
- **不做情绪识别**：用户已经暴躁还在按流程要订单号。

### 你的项目怎么接
项目三的主链路（输入过滤 → 预算检查 → 加载记忆 → 输出过滤 → 更新记忆 → 指标，`hunt-projects:3:876-916`）可以套进客服场景讲；把「记忆」换成「工单状态」，「工具」换成「订单/退款 API」，就是一份可落地的客服 Agent 设计。

---

## F13｜Deep Research / 长任务 Agent：什么时候停、怎么不跑偏

**常考公司**：小红书（JD 直接写 DeepResearch / PlanExecutor / Multi Agent，`hunt-xiaohongshu:1:7`、`hunt-xiaohongshu:4:46`；面经连续追问「多轮检索到什么程度停」「阈值怎么设」，`hunt-xiaohongshu:3:15-16`）、字节（多 Agent 执行策略的智能选择与切换，`hunt-bytedance:2:54`）、通用题库（实时 Agent 与长任务进度通知，`hunt-general:1:62-66`）。

### 考什么
考**开放式任务的收敛控制**：没有明确终点时，怎么定义「够了」、怎么防跑偏、怎么让用户中途可干预。

### 骨架（Plan → Execute → Reflect → Stop 四段 + 三闸门）
1. **任务分解**：PlanExecutor 把「帮我调研 X」拆成子问题清单，每个子问题绑定检索/工具策略与验收标准（`hunt-xiaohongshu:1:7`、`hunt-xiaohongshu:4:46`）。
2. **执行与证据管理**：每轮检索产出「证据条目」（来源、时间、原文片段、可信度），后面写报告只允许引用证据；对应 RAG 的引用纪律（`hunt-projects:1:403`）。
3. **反思与重规划**：Reflect 步骤判断「证据是否足够回答每个子问题」，不足则生成新的检索式（ReAct / Reflexion / LATS 是这条线的三种范式，`hunt-general:4:136`）。
4. **停止条件（三闸门，必答）**：
   - 覆盖度：所有子问题都有 ≥N 条独立证据；
   - 置信度：答案置信度过阈值，且新旧证据不再改变结论（边际收益趋零）；
   - 硬预算：最大轮数 / 最大 token / 最大时长（`hunt-projects:3:857-858`）。
   阈值怎么定：离线标注「人类认为够了」的轮次分布，取 P75 起步，再按 query 类型分档（这是对 `hunt-xiaohongshu:3:16` 的标准答法）。
5. **可中断与可恢复**：流式进度、checkpoint、用户可插话修改目标（`hunt-general:1:62-66`、`hunt-general:3:39`）。

### 追问链
- 「跑到一半用户改需求怎么办？」→ Task State 里区分「已冻结的子任务」与「可重规划部分」，只重跑受影响分支。
- 「怎么防止无限检索？」→ 三重闸门 + 去重（相同 URL/相同证据不再抓）+ 收益检测。
- 「长任务怎么给用户反馈？」→ 阶段进度 + 已完成小节 + 预计剩余；SSE 推事件而不是只推 token（`hunt-general:1:62-66`）。
- 「多 Agent 版怎么分工？」→ 检索 Agent / 阅读 Agent / 写作 Agent / 审校 Agent，Reviewer 负责「引用是否支撑结论」，这正好接上 F2 的 Reviewer 角色（`hunt-xiaohongshu:2:18`）。
- 「报告质量怎么评估？」→ 引用支撑率 + 覆盖度（子问题命中）+ 人工抽检；可加事实核查拆 atomic claims 做 NLI（`hunt-baidu:2:33`）。

### 答崩点
- **没有停止条件**：只说「循环直到完成」，被追问阈值就崩（这也是小红书原题的核心）。
- **证据不落库**：报告里的结论找不到出处，等于高级幻觉。
- **全量历史入上下文**：跑到第 20 轮必爆窗口（配 F5 的 Context Decay）。
- **不可中断**：用户等 10 分钟没有任何进度。
- **把 DeepResearch 当「多开几个搜索」**：没有规划与反思环节。

### 你的项目怎么接
项目二的 Supervisor + 研究/代码/写作三个 Agent + FINISH 终止条件（`hunt-projects:2:157`）+ max_iterations / cost_limit（`:119`）可以直接改写成 DeepResearch 版本；再补一条「我们怎么标定停止阈值」的实验描述。

---

## F14｜Agentic Coding / 内部 Skill 平台（AI 写代码这条线）

**常考公司**：字节（内部 skill 平台：上传/下载/发布 + 本地 runtime；skill vs Function Call，`hunt-bytedance:4:96`；一面 16 题覆盖全链路、要现场演示项目、会问 AI 贡献代码占比，`hunt-bytedance:3:84-87`）、通用题库（Agentic Coding 共同架构与 Cursor/Copilot/Claude Code 差异，`hunt-general:3:17-21`）、阿里（可能出现 vibe coding，`hunt-alibaba:2:5`）、小红书（Vibe-Coding 写 Skill、MCP，`hunt-xiaohongshu:5:81`）、华为（每轮都有代码题，如 LRU Cache，`hunt-huawei:3:160`）。

### 考什么
考**你与 AI 协作的真实程度**。面试官会问「你项目里多少代码是 AI 写的、你怎么验证的」——答不出验证机制就是虚的（`hunt-bytedance:3:84-87`）。

### 骨架（Coding Agent 四层）
1. **Context Layer**：项目结构、相关文件、Git 历史、README、依赖配置，构建「项目理解」上下文（`hunt-general:3:21`）。
2. **Agent Loop**：Understand → Plan（子任务）→ Edit → Run Tests → Observe → Fix → Verify（`hunt-general:3:21`）；对应 ReAct 的 Thought→Action→Observation（`hunt-huawei:3:117`）。
3. **Tool Set**：文件读写、终端执行、代码搜索、Git 操作、浏览器查文档；权限分层（只读/读写/执行命令），高危操作需确认（`hunt-general:3:21`）。
4. **安全与沙箱**：`tempfile + subprocess timeout=10` 是最小实现（`hunt-projects:2:352`）；生产要 Docker 沙箱 + 网络隔离（`hunt-projects:3:1340`）+ 命令白名单（`hunt-general:3:27`）。
5. **企业化（Skill 平台）**：Skill = 可上传/下载/发布的能力包 + 本地 runtime 执行（`hunt-bytedance:4:96`）。要讲清 **Skill vs Function Call**：Function Call 是单次调用的协议层；Skill 是可版本化、可分发、内含提示/脚本/资源的能力单元，运行时可能内部再发起多次 Function Call。再往上就是 MCP：把能力暴露为标准 Server（`hunt-general:3:15`）。

### 追问链
- 「Agent 调 tool 的原理？」→ 三层：prompt 里给 schema / SFT 学过 tool call / 引擎解析 JSON 并回传（`hunt-baidu:3:134-139`）。
- 「tool、CLI、MCP 有什么区别？」→ tool 是抽象能力；CLI 是一种具体实现载体（有 stdin/stdout、退出码、权限模型）；MCP 是标准化协议（Host/Client/Server、JSON-RPC、stdio 或 SSE）（`hunt-general:3:15`、`hunt-bytedance:4:85`）。
- 「AI 生成的代码怎么保证质量？」→ 测试先行 + 编译/静态检查门禁 + 小步 diff + 人工 review 关键路径；量化「AI 贡献代码占比」与「AI 代码的返工率」。
- 「怎么做代码迁移 Agent（Python → TypeScript）？」→ 以保证功能等价为核心：先建测试基线 → 按模块迁移 → 每步跑测试 → 差异人工确认（`hunt-general:1:86-90`）。
- 「怎么防它删库？」→ 沙箱 + 只读挂载 + 命令白名单 + 危险命令拦截 + 人工确认。
- 「和 Cursor/Copilot 的差别？」→ Cursor 编辑器内集成、Copilot IDE 补全、Claude Code 终端交互 + 自主开发（`hunt-general:3:21`）。

### 答崩点
- **把 AI Coding 讲成「我用 Copilot 补全」**：没有 Agent Loop、没有验证闭环。
- **Skill / Function Call / MCP 三者混讲**：字节明确考这个区分（`hunt-bytedance:4:96`）。
- **没有沙箱**：让 Agent 在宿主环境随便执行命令。
- **不谈 AI 代码占比与审查**：字节会直接问（`hunt-bytedance:3:84-87`）。
- **只讲生成不讲测试**：没有测试基线就无法保证等价迁移。

### 你的项目怎么接
项目二的代码执行沙箱（`hunt-projects:2:352`）+ 项目三的输入/输出过滤与审计（`hunt-projects:3:324`、`:390`）可以拼成一个「安全的内部 Coding Agent」叙事；再给一组数据：AI 写了多少、返工多少、测试覆盖率变化。

---

## F15｜Agent 与既有系统的边界：运筹 / 推荐 / 规则引擎怎么分工

**常考公司**：美团（配送调度里 Agent 与运筹优化各管什么，`hunt-meituan:2:11-15`；Agent + 推荐融合，`hunt-meituan:2:17-21`）、快手（内容安全审核与传统规则审核的分层协作，`hunt-kuaishou:2:23-27`）、阿里（不要过度设计，`hunt-alibaba:2:67-73`）、通用题库（何时用 Agent、何时用简单规则，`hunt-general:1:60`）。

### 考什么
考**技术判断力**：会不会迷信 LLM。这题答得好，面试官会认为你「能扛事」而不是「会跟风」。

### 骨架（先画边界，再画接口）
1. **按三性分工**：确定性 / 实时性 / 可验证性高的决策给传统系统（运筹优化、规则引擎、推荐模型）；模糊性、需要常识与语言理解、长尾异常给 Agent（`hunt-meituan:2:15`）。
2. **Agent 的角色定位**：不是替代核心算法，而是**翻译层 + 决策辅助层**——把自然语言请求转成结构化约束（「让骑手放门口」），把结构化结果翻译回人话，处理算法覆盖不到的长尾异常（`hunt-meituan:2:15`）。
3. **接口设计**：Agent 输出必须是结构化 query / 结构化指令（Schema 约束），交给既有系统执行；既有系统的结果回到 Agent 做解释与追问（`hunt-meituan:2:21`）。
4. **推荐场景的典型链路**：Agent 做需求澄清（吃辣还是清淡、预算、人数）→ 传统推荐引擎出候选 → Agent 解释推荐理由 → 用户反馈（「不要太远」）→ Agent 更新约束 → 重新排序（`hunt-meituan:2:21`）。
5. **审核场景的三层分工**：规则/分类模型先过（<100ms，覆盖 95% 明确违规）→ 多模态 Agent 审灰区（输出推理过程便于审计，延迟 5–10s，只适合非实时）→ 人工复审（`hunt-kuaishou:2:27`）。
6. **成本侧的分层**：能规则就规则、能小模型就小模型、最后才 LLM（美团口径可减少 60% 请求量，`hunt-meituan:2:33`）。

### 追问链
- 「什么时候不该用 Agent？」→ 要在毫秒级出结果、要有最优性证明、要强可解释、错误代价极高时，用规则/运筹/小模型（`hunt-meituan:2:15`）。
- 「Agent 出错谁兜底？」→ 确定性系统做最终校验（World State Validator / 业务规则校验），Agent 只做建议。
- 「怎么说服业务方接受？」→ 先做「辅助」不做「替代」：Agent 给建议、人确认；用 A/B 证明增量（推荐场景实验转化率提升 15–25% 是源材料给出的量级，`hunt-meituan:2:21`）。
- 「上线后效果不好怎么查？」→ DICE：Data / Inference / Context / Execution，先 100 个 bad case 的 error analysis，再按最大失败类别修，最后 A/B 验证，切忌一上来换模型（`hunt-meituan:2:27`）。
- 「场景题：工业质检 Agent 怎么设计？」→ 检测模型负责像素级判定（漏检率 <0.1% 这类硬指标）、Agent 负责分拣决策与报告生成、人工复核超阈值样本；关键是把「硬指标交给专用模型，Agent 只做编排与解释」（`hunt-huawei:3:237`）。
- 「LLM 做用户画像值不值？」→ 可解释性强、能发现协同过滤发现不了的兴趣关联，但亿级用户成本不可承受，实际是 LLM 画像 + embedding 画像混合、活跃用户实时/非活跃批量（`hunt-kuaishou:2:21`）。

### 答崩点
- **万物皆 Agent**：被问「为什么不用规则」时答「Agent 更智能」，直接扣分。
- **边界画了但接口没定义**：Agent 与运筹系统之间传什么格式说不清。
- **忽视延迟现实的场景**：让 LLM 进 100ms 级链路（游戏 NPC 决策必须 <100ms，`hunt-tencent:2:15`）。
- **没有失败兜底**：Agent 建议错误时没有确定性校验拦截。
- **不会算收益**：只说「体验更好」，不给 A/B 指标与增量。

### 你的项目怎么接
把项目包装成「Agent 编排 + 确定性执行」的结构：Agent 产出结构化计划，执行由工具/后端完成，结果回灌做解释。这套叙事对美团、快手这类「有强既有系统」的公司最对味。

---

## 附：8 条快答骨架（Q1–Q8）——题不在上面 15 个框架里时用

每题只给「一句话骨架 + 必须提的 3 个点」，现场展开成 3–5 分钟即可。

### Q1 游戏 NPC / 实时 Agent（`hunt-tencent:2:11-15`）
骨架：小模型 + 行为树 + LLM 混合，LLM 只负责对话与长程剧情。
必须提：① 决策延迟必须 <100ms，所以不能用常规 LLM 推理；② 人设一致性（性格/知识边界/口头禅）；③ World State Validator 约束行为（不能穿墙、不能凭空生成道具）+ 设计师可控性优先于创造性。

### Q2 短视频多模态内容理解 Agent（`hunt-kuaishou:2:9`）
骨架：Coordinator Agent 编排视觉模型 / ASR / NLU，最后由 LLM 做跨模态融合推理。
必须提：① 关键帧 + OCR + 物体/场景识别，音频走 ASR + 情感；② CLIP 类模型做视觉-文本对齐（检测标题党）；③ 每天数亿条视频，必须流式处理 + 分级策略（先粗筛再深理解）。

### Q3 富媒体输出 Agent（小程序卡片 / 文章 / 图片）（`hunt-tencent:2:39`）
骨架：输入解析（URL → 结构化）+ Output Router 按内容类型选渲染格式 + 模板系统 + 预览确认。
必须提：① Schema-guided Generation，在 system prompt 里定义可用输出格式；② 预览后再发送，避免格式错误；③ 模板化降低模型自由度。

### Q4 知识更新系统（`hunt-general:1:80-84`）
骨架：增量入库 + 版本号 + 删除标记 + 冲突裁决 + 生效延迟监控。
必须提：① 实时（消息队列触发）vs 定期（批量重建）两条通道，按知识时效性选；② 过时信息靠 TTL + 时间戳排序 + 来源可信度压制；③ 冲突检测后要么按时间覆盖，要么提示「存在多个版本」让用户选（同 `hunt-baidu:3:128-132`）。

### Q5 实时 Agent / 长任务进度通知（`hunt-general:1:62-66`）
骨架：SSE（单向、简单）或 WebSocket（双向、可中途干预）+ 事件分级推送 + 断线续传。
必须提：① 事件要分类型（阶段开始/工具调用/片段结果/完成），不要只推 token；② 长任务落 Task State，重连按 task_id 拉进度；③ 并发控制与背压（客户端慢时丢弃中间事件而不是全缓存）。

### Q6 Agent 的 A/B 测试平台（`hunt-general:1:92-96`、`hunt-kuaishou:2:33`）
骨架：用户级分桶 → 主指标 + 护栏指标 + 过程指标 → LLM-as-Judge 自动评估（与人工标注做相关性验证）→ 灰度放量 → 自动回滚。
必须提：① Agent 输出非确定性，需要更大样本才能统计显著；② 长链路效果要看多轮指标，不能只看单轮；③ 分桶按用户不按请求，避免同一用户体验抖动。

### Q7 跨模型兼容（`hunt-general:3:41-45`）
骨架：统一 LLM 接口（generate / function_call / stream）+ 模型适配器 + 能力探测 + 评测驱动切换。
必须提：① 不同厂商 tool calling 格式不同（JSON Schema vs XML-like），内部统一抽象；② 能力差异（vision / parallel tool call）要动态感知并降级；③ 切换模型前必须跑评测 suite，业务逻辑与模型解耦。

### Q8 端侧 / 离线 Agent（`hunt-huawei:2:5`、`hunt-huawei:2:35`）
骨架：端侧小模型（INT4 量化 / 剪枝 / 蒸馏）+ 本地向量库（如 FAISS lite）+ 工具子集 + 增量同步。
必须提：① KV Cache 压缩与端云协同（重任务上云、轻任务本地）；② 离线时降级为检索 + 规则，联网后补同步；③ 端侧隐私优势是核心卖点（数据不出端）。

---

## 附：跨框架答崩点总表（自查用）

| # | 崩点 | 典型触发题 | 一句话补救 |
|---|---|---|---|
| 1 | 上来就多 Agent | F2 / F1 | 先证单 Agent + 好工具不够用，引用「工具<10、别过度设计」（`hunt-alibaba:2:67`） |
| 2 | 没有控制面（迭代/超时/预算） | F2 / F5 | 报出 `max_iterations=5`、30s、cost_limit（`hunt-projects:2:119`、`hunt-projects:3:857-858`） |
| 3 | 上下文无衰减 | F4 / F5 | Full→Summary→Key Facts→Forgotten（`hunt-general:3:39`）+ Critical Facts（`hunt-antgroup:2:27`） |
| 4 | 只有向量检索 | F3 | 加 BM25 + RRF 融合 + rerank（`hunt-projects:1:552`、`:348`） |
| 5 | 没有评估集 | F3 / F9 | golden set + RAGAS + bad case 回流（`hunt-antgroup:2:33`、`hunt-projects:1:632`） |
| 6 | 指标只有准确率 | F9 | 完成率 / 幻觉率 / 安全率 / P50P99 / Cost per Conversation（`hunt-tencent:2:21`） |
| 7 | 工具无权限无幂等 | F6 | readonly/normal/admin + 幂等键 + Policy Engine（`hunt-projects:3:1252`、`hunt-huawei:2:29`） |
| 8 | 所有错误都重试 | F6 / F7 | RARF 先分类错误，再退避/改参/fallback（`hunt-microsoft:2:33`） |
| 9 | MCP 与 A2A 说反 | F6 / F2 | 纵向 vs 横向，互补（`hunt-general:2:227-235`） |
| 10 | 缓存不讲一致性/击穿 | F7 | TTL 抖动 + 单飞 + 热点不过期（`hunt-alibaba:3:47`） |
| 11 | 降本不讲质量 | F8 | 小模型低置信升级 + 变更跑 golden set |
| 12 | 只防 prompt 注入 | F10 | 输入/隔离/执行/权限/审批五层（`hunt-general:3:27`） |
| 13 | 日志泄漏敏感信息 | F10 / F11 | 脱敏 + 不存密钥（`hunt-baidu:4:66-70`、`hunt-antgroup:2:9`） |
| 14 | 企业场景无租户/无审计 | F11 | 租户 ID 贯穿 + ACL 索引 + 审计（`hunt-microsoft:2:21`） |
| 15 | 万物皆 Agent | F15 | 按确定性/实时性/可验证性分工（`hunt-meituan:2:15`） |
| 16 | 长任务无停止条件 | F13 | 覆盖度 + 置信度 + 硬预算三闸门（`hunt-xiaohongshu:3:15-16`） |
| 17 | 不可逆操作无确认 | F10 / F12 | Explicit Confirmation Loop（`hunt-antgroup:2:9`） |
| 18 | AI 代码无验证闭环 | F14 | 测试基线 + 门禁 + 人工 review（`hunt-bytedance:3:84-87`） |

---

## 附：60 秒开场模板（任何 F 题都能用）

> 「我先确认四个约束：用户规模与 QPS、操作是否可逆、延迟预算、单次成本上限。假设是【X】，我会按七层来设计：接入与会话、意图路由、编排、能力（工具/RAG/记忆）、上下文组装、模型与推理层、安全评估运维。
> 核心取舍有三个：第一，【先单 Agent，理由……】；第二，【上下文只放必要信息，靠 Critical Facts 保底，理由……】；第三，【确定性系统兜底，Agent 只做建议/编排，理由……】。
> 然后我重点展开【记忆 / 工具失败恢复 / 成本】这一块，最后给降级链、监控指标与灰度方案。」

这段话的作用：让面试官知道你有结构，并且**主动把追问引到你准备最充分的点上**。

---

## 附：框架 × 公司覆盖矩阵（溯源用）

| 框架 | 主要出处（ref） | 还会在哪些公司被问 |
|---|---|---|
| F1 企业级 Agent 平台 | `hunt-baidu:3:117-124`、`hunt-antgroup:1:42` | 阿里 `hunt-alibaba:2:80-82`、华为 `hunt-huawei:1:47` |
| F2 Multi-Agent | `hunt-xiaohongshu:2:13-24`、`hunt-xiaohongshu:3:13` | 字节 `hunt-bytedance:2:54`、蚂蚁 `hunt-antgroup:2:15`、通用 `hunt-general:1:12-17` |
| F3 生产级 RAG | `hunt-general:1:19-24`、`hunt-projects:1` | 百度 `hunt-baidu:2:27`、字节 `hunt-bytedance:3:41-48` |
| F4 记忆系统 | `hunt-general:1:26-30`、`hunt-bytedance:2:24-28` | 百度 `hunt-baidu:3:126-132`、蚂蚁 `hunt-antgroup:2:27`、小红书 `hunt-xiaohongshu:3:17-21` |
| F5 上下文工程 / Harness | `hunt-general:3:5-9`、`hunt-general:3:39` | 字节 `hunt-bytedance:2:76` |
| F6 工具与 MCP | `hunt-general:1:50-54`、`hunt-general:3:15`、`hunt-microsoft:2:23-33` | 阿里 `hunt-alibaba:2:59`、华为 `hunt-huawei:2:29`、百度 `hunt-baidu:3:238-242`、字节 `hunt-bytedance:4:96` |
| F7 高并发 Agent | `hunt-tencent:2:29-33`、`hunt-general:2:246-266` | 阿里 `hunt-alibaba:3:47`、小红书 `hunt-xiaohongshu:3:29` |
| F8 成本与延迟 | `hunt-meituan:2:33`、`hunt-general:2:268-276` | 百度 `hunt-baidu:3:146-152`、OpenAI `hunt-openai:2:17-21`、腾讯 `hunt-tencent:2:21` |
| F9 评估与可观测 | `hunt-tencent:2:17-21`、`hunt-antgroup:2:33` | 快手 `hunt-kuaishou:2:33`、华为 `hunt-huawei:3:142`、OpenAI `hunt-openai:2:23-27`、百度 `hunt-baidu:4:85`、通用 `hunt-general:4:50-53` |
| F10 安全与合规 | `hunt-general:1:38-42`、`hunt-general:3:23-27`、`hunt-antgroup:2:9` | 华为 `hunt-huawei:2:11`、微软 `hunt-microsoft:2:21`、百度 `hunt-baidu:4:66-70` |
| F11 企业 Copilot | `hunt-microsoft:2:5-21` | 通用 `hunt-general:1:74-78`、华为 `hunt-huawei:2:23` |
| F12 对话类 Agent | `hunt-tencent:2:5-9`、`hunt-meituan:2:5-9` | 通用 `hunt-general:1:5-10`、小红书 `hunt-xiaohongshu:2:26-36` |
| F13 Deep Research | `hunt-xiaohongshu:1:7`、`hunt-xiaohongshu:3:15-16`、`hunt-xiaohongshu:4:46` | 字节 `hunt-bytedance:2:54`、通用 `hunt-general:1:62-66` |
| F14 Agentic Coding | `hunt-bytedance:4:96`、`hunt-general:3:17-21` | 阿里 `hunt-alibaba:2:5`、小红书 `hunt-xiaohongshu:5:81`、华为 `hunt-huawei:3:160` |
| F15 与既有系统边界 | `hunt-meituan:2:11-27`、`hunt-kuaishou:2:21-27` | 阿里 `hunt-alibaba:2:67-73`、通用 `hunt-general:1:60`、华为 `hunt-huawei:3:237` |

---

## 附：系统设计自检清单（答完在脑子里过一遍）

1. 我澄清了规模、可逆性、延迟、成本这四个约束吗？
2. 我有没有说「为什么不用更简单的方案」？
3. 七层里我漏了哪一层？尤其 ⑤ 上下文 和 ⑦ 安全/评估。
4. 每层至少有一个数字或一个组件名吗？
5. 我主动讲了降级链吗？（`hunt-projects:3:664-668`）
6. 我主动讲了成本闸门与预算告警吗？（`hunt-projects:3:709`、`:1290`）
7. 我主动讲了「怎么评测」和「bad case 怎么回流」吗？（`hunt-antgroup:2:33`）
8. 不可逆操作有确认与回滚吗？（`hunt-antgroup:2:9`）
9. 我的方案能被追问到代码级吗（至少一个模块能给函数名/超时/上限）？
10. 我有没有一句话总结取舍，方便面试官记录？

---

## 语料边界与缺口（重要，别把没读到的当读到）

1. **未到的上游索引块**：`part-05.csv`、`part-08.csv` 两块未产出（生产块 T-05 / T-08 失败），其覆盖的材料窗口内容未知，本文没有使用。因此本文**不能**声称「已穷尽 12 家全部面经」。
2. **美团**：在 9 份上游索引里完全缺失，我回读了 `hunt-meituan` 清单 + `hunt-meituan:2`（T3 direct、无降级）补齐了 F8、F12、F15 与 DICE 诊断；`hunt-meituan:1`（岗位要求）未逐行读，本文不引用其 JD。
3. **降级来源**：`hunt-baidu:4`、`hunt-bytedance:4`、`hunt-xiaohongshu:4/:5/:6` 为 `direct+html2text`（T4），正文噪声大，本文只引用其中确实含题干的片段（如 `hunt-baidu:4:22-85`、`hunt-bytedance:4:85/96`、`hunt-xiaohongshu:5:81`）。
4. **T-05/T-08 对应哪家公司无法确定**：因此任何「某公司系统设计题我没覆盖」的判断都要先回读该公司原料，而不是假设它在那两个缺失块里。
5. **薪资/职级**：本文一律不写，归 `jd-matrix.md` 处理；本文出现的所有数字均可在标注行号处逐字核对。
6. **本文与 `interview-bank.md` 的分工**：题库收单题（问什么、考什么），本文收「怎么答、会被怎么追问、会在哪崩」。同一道题在两份材料里的措辞可能不同，但出处一致。
