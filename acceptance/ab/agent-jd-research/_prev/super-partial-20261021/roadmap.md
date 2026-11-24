# AI Agent / LLM 应用岗：12 周分阶段转型攻略

> **面向谁**：有后端基础（Java / Go / Python 至少一门能独立写线上服务，懂数据库、缓存、并发、消息队列），想转 AI Agent / LLM 应用开发的人。
> **目标**：2-3 个月内具备投递 12 家大厂（字节 / 腾讯 / 阿里 / 百度 / 美团 / 快手 / 小红书 / 华为 / 微软 / OpenAI / 谷歌 / 蚂蚁）AI Agent 岗与 LLM 应用岗的能力。
> **口径**：本文每条「某公司要求什么 / 面试问什么」都带 `[ref]`，可直接回原文反查；ref 格式与 `output/jd-matrix.md`、`output/interview-bank.md`、`output/system-design.md` 一致。
> **结构**：共 **8 个阶段**（阶段 1 – 阶段 8），按 12 周排；每阶段写清「学什么 / 为什么是这个顺序 / 做到什么算过关 / 大概花多久」。阶段 6 与 `output/system-design.md` 的 11 个框架直接对接。

**阶段总览**（8 个阶段，每周约 13 小时）：

| # | 阶段 | 周次 | 一句话目标 |
|---|---|---|---|
| 1 | 术语校准与概念边界 | W1 上半 | 能一刀切开 Chatbot / Workflow / Agent |
| 2 | 上下文 / 结构化输出 / Function Calling 原理 | W1 下半 – W2 | 手上有能跑的工具调用 demo |
| 3 | RAG 全链路与评测 | W2 – W4 | 报得出召回与 rerank 的数字 |
| 4 | 工具、协议与权限边界 | W4 – W6 | 90 秒讲清 MCP / FC / A2A / Skill |
| 5 | 架构编排 + 上下文与记忆 | W6 – W8 | 记忆三问（何时压缩 / 留什么 / 丢什么）答满 5 分钟 |
| 6 | 生产化：评估 / 观测 / 成本 / 容错 / 安全 | W8 – W9 | 报得出熔断与预算参数 |
| 7 | 系统设计专项 + 算法八股保温 | W9 – W11 | 11 个框架任抽 3 题各讲 12 分钟 |
| 8 | 项目打磨 / AI Coding / 投递 | W11 – W12 | 项目 7 维稿 + 10 个预设追问 |

---

## 0. 开工前必须先做的两件事

### 0.1 把优先级分成三层，别平均用力

材料里最有价值的一条信号是：**这个方向不是「什么都要会」，而是「五件事必须能当场讲透，其余是加分」**。阿里的一面 Java 八股、二面偏 AI，且「Agent 概念就能筛掉 80%」[hunt-alibaba:3:73、hunt-alibaba:3:77]；小红书的 Agent 面「全程围绕项目，没有八股文」[hunt-xiaohongshu:3:33]；而字节同一场面试「一面硬核 / 必须演示项目 / AI Coding 占比高 / 手撕位置编码」[hunt-bytedance:3:84]。这说明筛人的重心是**项目能不能讲透 + 五个核心机制**，八股是保命线不是加分线。

| 优先级 | 内容 | 判断依据（原文） |
|---|---|---|
| **P0 必问，答不出直接挂** | ① Agent 与 Chatbot/Workflow 的区别、ReAct 与 Function Calling 的层次关系 ② Function Calling 的底层实现（SFT + Constrained Decoding）③ MCP 是什么、与 Function Calling / A2A 的关系 ④ RAG 全链路（分块 / 混合检索 / rerank / 评估）⑤ 上下文与记忆（压缩时机、保留什么、丢弃什么） | 小红书「全程围绕项目」[hunt-xiaohongshu:3:33]；快手二面挂点就是「系统设计经验不足」[hunt-kuaishou:3:164]；字节问「MCP 和 Function Calling 的关系」[hunt-bytedance:3:48]、「A2A 与 MCP 区别（新热点）」[hunt-bytedance:3:22]；通用面经直言「MCP 是 2025-2026 年最重要的 Agent 协议，面试官必考」[hunt-general:3:12] |
| **P1 高频，决定档位** | ⑥ 系统设计七步法（边界→模型→工具→记忆→编排→评估→兜底）⑦ 评估体系（golden set / 影子模式 / LLM-as-Judge）⑧ 安全（直接与间接 Prompt Injection、审批、审计）⑨ 成本与延迟（模型路由、语义缓存、熔断降级） | 百度把 Agent 设计固定成七段「边界→模型→工具→记忆→编排→评估→兜底」[hunt-baidu:3:48]；蚂蚁要求「编排引擎、工具注册中心、记忆管理、评估体系」四件套 [hunt-antgroup:1:42]，并给出 golden set / 影子模式 / LLM-as-Judge [hunt-antgroup:2:33]；通用系统设计题里安全、成本、A/B 都是独立题 [hunt-general:1:38、hunt-general:1:56、hunt-general:1:92] |
| **P2 加分，有余力再补** | ⑩ 微调（LoRA / QLoRA / DPO / GRPO 公式级）⑪ 推理优化（PagedAttention / MoE / KV Cache）⑫ 多模态、端侧、GraphRAG ⑬ 顶会论文 | 阿里三面会「手写 RoPE」「GRPO/DPO/PPO」[hunt-alibaba:3:61、hunt-alibaba:3:63]，蚂蚁「LoRA/SFT/RLHF/DPO 能写出公式」[hunt-antgroup:1:13]，百度「追问到公式级、手写 Tokenizer/Attention」[hunt-baidu:3:313]——**这些是算法岗的深水区，后端转应用岗先别一头扎进去**；加分项另有华为的「MindSpore / 昇腾生态优先」[hunt-huawei:1:16]、「GraphRAG」[hunt-huawei:1:48]，腾讯的「顶会论文」[hunt-tencent:1:44] |

**一句话结论**：P0 的 5 件事必须能画图 + 报数字 + 讲 trade-off；P1 要能按框架答满 15 分钟；P2 只在面到算法轮时兜底，时间不够就放弃公式推导、保住「知道它解决什么问题」。

### 0.2 12 家考法差异，决定你的复习重心

同样是「AI Agent 岗」，12 家的筛人方式完全不同。**别用一套话术打所有公司**：

| 公司 | 面试形态的关键差异（原文） | 你的准备重心 |
|---|---|---|
| 字节 | 一面 16 题硬核、**必须演示项目**、AI Coding 占比高、手撕位置编码 [hunt-bytedance:3:84、hunt-bytedance:3:10]；还会问「抖音智能客服这是 AI agent 嘛」这种概念边界题 [hunt-bytedance:4:72] | 项目要能现场跑；概念边界要能一刀切清 |
| 腾讯 | 门槛写明「硕士及以上」[hunt-tencent:1:13]；群聊 Agent 题要答到**决策延迟 <100ms**、Should-I-Respond 分类器 [hunt-tencent:2:9、hunt-tencent:2:15] | 实时性 + 降级；学历不足就用项目强度补 |
| 阿里 | 一面 Java 八股、二面偏 AI [hunt-alibaba:3:73]；项目「拷打 7 维：背景/选型/实现/挑战/质量/贡献/反思」[hunt-alibaba:2:113]，每个项目讲 15-20 分钟 [hunt-alibaba:2:5] | 后端底子别丢 + 项目要按 7 维写成稿 |
| 百度 | 追问到公式级、手写 Tokenizer/Attention、必问文心一言 [hunt-baidu:3:313]；平台题考六模块 [hunt-baidu:3 L117] | RAG 与平台架构；模型层能讲到公式 |
| 美团 | RAG 完整开发经验 [hunt-meituan:1:46]、ReAct + 计算机基础 + Java 基础 [hunt-meituan:1:60-65]；L7 35-60K、L8 50-80K [hunt-meituan:1:24-25] | Java 底子 + RAG 落地 |
| 快手 | Agent 架构 + 工具调用 + 多 Agent + 记忆 [hunt-kuaishou:1:39]；二面挂因「系统设计经验不足」[hunt-kuaishou:3:164] | **系统设计专项必须练** |
| 小红书 | 全程围绕项目，没八股 [hunt-xiaohongshu:3:33]；要求 Agent Runtime（状态机 / 并发队列 / 超时重试 / 权限审计）[hunt-xiaohongshu:1:20] | 把项目讲成「一个分布式系统」 |
| 华为 | 机试 ACM 风格 3 题 200 分 [hunt-huawei:1:109]；会问端侧部署与离线降级 [hunt-huawei:2:5、hunt-huawei:2:39] | 算法手感 + 降级设计 |
| 微软 | 企业级 Copilot：Tenant-Aware 上下文、Azure AD/SSO、SOC2/ISO27001、Zero Data Retention [hunt-microsoft:2:9、hunt-microsoft:2:21]；Semantic Kernel vs LangChain 取舍 [hunt-microsoft:2:11] | 多租户 + 合规 + 框架选型 |
| OpenAI | RLHF 在 Agent 中的差异、对齐策略、o1/o3 何时用、Benchmark、Function Calling 原理 [hunt-openai:2:5、hunt-openai:2:11、hunt-openai:2:17、hunt-openai:2:23、hunt-openai:2:29] | 训练/评估视角，不能只讲工程 |
| 谷歌 | **JD 材料是空壳（`> TODO: 补充岗位 JD`）**[hunt-google:1:3]，只能从 5 道面经题反推：多模态、PB 级 ML Pipeline、搜索 Agent 幻觉、A2A vs MCP、TPU/GPU 推理成本 [hunt-google:2:5、hunt-google:2:11、hunt-google:2:17、hunt-google:2:23、hunt-google:2:29] | 大规模系统 + 多模态，别背国内八股 |
| 蚂蚁 | P5 30-50K×16薪 / P6 40-70K / P7 60-100K [hunt-antgroup:1:25]；金融场景「交易不可逆 → Explicit Confirmation Loop + 审计追溯 + AML」[hunt-antgroup:2:9]；客服单次 50+ 轮 [hunt-antgroup:2:27] | 高可靠 + 长对话记忆（LSC） |

**这一节的用法**：投递前按目标公司把表里「准备重心」那一列抄进自己的复习清单，只补这一列，别的先不碰。

---

## 阶段 1｜术语校准与概念边界（第 1 周上半，约 8-10 小时）

### 学什么

1. **一句话切开四个东西**：Chatbot / Workflow / Agent / Multi-Agent。判据是「下一步动作由谁决定」——写死的分支是 Workflow，模型在运行时自己选下一步才是 Agent。
2. **两个层次别混**：ReAct 是**策略层**（Thought → Action → Observation 循环，决定「什么时候该动手」），Function Calling 是**能力层**（模型输出结构化调用，决定「怎么把话变成参数」）[hunt-general:3:33、hunt-projects:4 L7]。
3. **Agent 平台的六个模块**：Planner / Memory / Tool / Knowledge / Runtime / Evaluation [hunt-baidu:3 L117]。**这六个词要能默写，它是后面所有系统设计题的地基**（`output/system-design.md` 框架 1 就是按这六块展开的）。
4. **概念边界题的标准答法**：「『抖音智能客服』这是 AI agent 嘛」[hunt-bytedance:4:72]——先给判据（自主决策 / 工具调用 / 状态持久化 / 失败恢复），再给结论（是不是取决于它有没有运行时决策，而不是有没有用 LLM）。

### 为什么是这个顺序

阿里明确说「Agent 概念就能筛掉 80%」[hunt-alibaba:3:77]，字节一面第一梯队就是「多模态 / MCP / 项目细节」[hunt-bytedance:3:10]。**这一层花 8 小时，能挡掉最廉价的一轮淘汰**；反过来，如果先钻 RAG 细节，面试官一句「你说的这个和 Agent 有什么区别」就把你打回原形。

### 做到什么算过关

- 白纸上 3 分钟画出 ReAct 循环，并标出「哪一步是模型决策、哪一步是引擎执行」；
- 能不看资料说出 ReAct 与 Function Calling 的层次关系，以及 ReAct 与 Plan-and-Execute 的取舍（后者先整体规划再执行，省 token 但不适应环境变化）[hunt-general:2:33、hunt-kuaishou:1:44]；
- 能默写 Agent 平台六模块，并给每个模块举一个「不做会出什么事」的例子；
- 能当场判断一个产品是不是 Agent，并说出判据。

### 大概花多久

3-4 天，8-10 小时。**不要读论文**，读 ReAct 的伪代码 + 一份 Agent 平台架构文就够了。

---

## 阶段 2｜LLM 应用地基：上下文、结构化输出、工具调用原理（第 1 周下半 – 第 2 周，约 15-18 小时）

### 学什么

1. **Context Engineering > Prompt Engineering**：前者管的是「这一次请求里到底放什么、放多少、按什么顺序放」[hunt-general:3:5]。典型手段：system prompt 硬约束（「只基于参考资料不编造、不足则明确告知」+ `[1][2]` 引用标注）[hunt-projects:1 L403、L405]、上下文四层（系统 / 长期 / 短期 / 工作）[hunt-bytedance:2 L22]、Lost in the Middle（中间位置关注度最低，长上下文要重排）[hunt-bytedance:2 L76、hunt-general:2:132]。
2. **Structured Output**：Constrained Decoding / `json_schema` 约束解码保证 JSON 合法 [hunt-general:3:47]；Schema-guided Generation 在 system prompt 里定义输出 Schema [hunt-tencent:2 L39]。
3. **Function Calling 的底层原理**（这题 OpenAI 直接问）[hunt-openai:2:29]：SFT 学结构化调用 JSON → Constrained Decoding 保证合法 → 支持 parallel function calling；难点是**参数幻觉**和**调用时机误判** [hunt-openai:2:33]。工具调用工程实现 = system prompt 里写 JSON Schema + SFT 增强 + 引擎解析回传 [hunt-baidu:3 L134]；准确率提升五招：描述优化 / SFT 增强 / 参数校验 / 动态过滤 / 重试 [hunt-baidu:3 L236]。
4. **跨模型兼容**：抽象层 + Function Calling 标准化，避免绑死一家 [hunt-general:3:45]。

### 为什么是这个顺序

RAG、工具、记忆，本质都是「往上下文里塞什么」的具体实例。**先掌握上下文与结构化输出，后面三块才有共同语言**；而且这一步产出的代码（一个能跑通工具调用的 50 行 demo）是阶段 3 之后所有项目的骨架。

### 做到什么算过关

- 能写出一份工具定义的 JSON Schema，并解释模型是靠什么学会「何时调用、怎么填参」；
- 能说出至少 3 种压低参数幻觉的手段（参数校验、描述优化、重试 + 动态过滤）[hunt-baidu:3 L236]；
- 能用 3 句话说清 Context Engineering 与 Prompt Engineering 的差别，并各举一例；
- 手上有能跑的 demo：一个函数 + 一次调用 + 一次失败重试，代码能贴到屏幕上。

### 大概花多久

7 天，15-18 小时。**过关判据是代码能跑，不是笔记写完**。

---

## 阶段 3｜RAG 全链路与评测（第 2 – 4 周，约 28 小时）

### 学什么

按「离线 → 在线 → 评测」三段学，每一段都要能报数字：

| 段 | 必学点 | 可引用的量化锚点 |
|---|---|---|
| 离线索引 | 分块策略（大小 / overlap / 父子文档）、Embedding 选型、向量库选型 | 分块 512 tokens 经实验最优、过小语义断裂、overlap 64 [hunt-projects:1 L237、L240]；父子索引：小块 512 做精确检索、命中后返回大块 2048 给 LLM [hunt-projects:1 L562、L192]；BGE-Large-zh-v1.5 1024 维 [hunt-projects:1 L112]；PoC 用 Chroma、百万级迁 Milvus、IVF_PQ 权衡召回与延迟 [hunt-projects:1 L104-106]；归一化后用 IP、IVF_FLAT、nlist 1024 [hunt-projects:1 L274] |
| 在线检索 | Query 改写 / 多查询扩展 / HyDE、混合检索、rerank、多轮检索停止条件 | Query 预处理 = 意图识别 + 改写 + 多查询扩展 [hunt-projects:1 L26]；HyDE、多路召回、bge-reranker [hunt-baidu:2:27]；稠密 k20 + BM25 k20、RRF 融合 weights=[0.6,0.4]、召回 top20 → rerank 到 top_k [hunt-projects:1 L321、L335、L338、L348]；BGE-Reranker-v2-m3 [hunt-projects:1 L121]；多轮检索「到什么程度停止 / 阈值」是小红书原题 [hunt-xiaohongshu:3:15] |
| 评测与排障 | RAGAS 四指标、检索指标、排障分层 | faithfulness / answer_relevancy / context_precision / context_recall，>0.85 合格 [hunt-projects:1 L624]；Recall@K、MRR、NDCG + RAGAS [hunt-general:4:51]；召回不准的五层排查：分块质量 → Embedding → BM25 混合（10-30%）→ Query 改写与 HyDE → Rerank Top-20→Top-5（10-15%）[hunt-projects:1 L592] |

另外两条必须能答的判断题：
- **RAG vs 微调 vs 直接回答**：减幻觉 / 可更新 / 可溯源是选 RAG 的三条理由 [hunt-baidu:3 L268]，微调是改风格与格式、不是补知识 [hunt-kuaishou:3 L309]；
- **路由降本**：简单查询走小模型、复杂走大模型，可降本 60-80% [hunt-baidu:2:39、hunt-projects:1 L568]。

### 为什么排第三

RAG 是「后端转应用」最容易做出可量化成果的一块：美团直接把「RAG 完整开发经验」写进硬要求 [hunt-meituan:1:46]，快手 JD 有「RAG 设计 + 向量数据库」[hunt-kuaishou:1:14]，而几乎每家的系统设计池里都有「设计一个 10 万份文档的 RAG 系统」[hunt-general:1:19]。**它同时是简历上唯一能靠两周做出来的可量化项目**。

### 做到什么算过关

- 能画出离线 / 在线 / 评估三层链路图，并标出每一步的输入输出；
- 能报出至少两个自己测出来的数字（例如「混合检索召回 +30%」「rerank 后 Top-5 72%→89%」）[hunt-projects:1 L8、L10]；
- 被问「召回不准怎么办」时，能按五层排查**从便宜到贵**的顺序讲，而不是直接说「换个大模型」[hunt-projects:1 L592]；
- 能解释父子文档为什么能兼顾精度与上下文，并说出代价（存储翻倍、需维护映射）[hunt-projects:1 L562]；
- 踩过的坑能讲一个：例如 PDF 扫描件表格识别率低，先 OCR 再走标准流程 [hunt-projects:1 L619]。

### 大概花多久

14 天，约 28 小时。**其中至少 12 小时必须花在跑数和评测上**——没有数字的 RAG 项目在面试里等于没做。

---

## 阶段 4｜工具、协议与权限边界（第 4 – 6 周，约 20 小时）

### 学什么

1. **三组关系必须一句话答清**（这是当前最热的筛人点）：
   - **MCP 与 Function Calling**：MCP 是「模型 ↔ 外部能力」的**协议层**（Anthropic 2024.11 提出）[hunt-general:2:225]，Function Calling 是**模型能力层**；有了 MCP，工具不再硬编码进每个应用，而是由 Server 暴露、Client 发现——**MCP Tool Discovery** 是原题 [hunt-alibaba:2:59]；
   - **MCP 与 A2A**：**互补不是竞争**——MCP 管 Agent 调工具，A2A 管 Agent 之间通信 [hunt-general:2:232、hunt-bytedance:3:22]；阿里 JD 里 MCP / A2A / ANP 并列出现 [hunt-alibaba:1:27]；
   - **Skill 与 Function Call**：Skill 是可发布、可版本化的「能力包」，Function Call 是一次具体调用；字节直接考「设计内部 skill 平台（上传 / 下载 / 发布）」+「skill 和 Function Call 的区别」[hunt-bytedance:4:96]，还有「`tool.cli` 与 mcp 的区别」[hunt-bytedance:4:85]。
2. **工具描述协议**：OpenAPI 冗长耗 token，自定义 JSON Schema 无标准；**超过 20 个工具时按意图分组、动态加载工具子集** [hunt-microsoft:2:23、hunt-microsoft:2:27]。工具少就别上多 Agent——「工具 < 10 用单 Agent」[hunt-alibaba:2:67]。
3. **权限边界与执行安全**（后端背景在这里最占便宜）：
   - **工具注册中心**统一管理注册、权限、沙箱策略 [hunt-projects:3 L154]，权限分 `readonly / normal / admin`，高危需人工审批 [hunt-projects:3 L1252]；
   - **Policy Engine 放在 tool execution layer** [hunt-huawei:2:15]，而不是只在 prompt 里写「不要删库」；
   - **沙箱执行**：`subprocess + tempfile`、`timeout=10` [hunt-projects:2 L352]；生产侧是「输入过滤 → 沙箱执行 → 输出过滤」整条链路 [hunt-projects:3 L8]；
   - **结果**：三层 Guardrails 下 Prompt Injection 检测 95% [hunt-projects:3 L1351]——**有数字才叫做过**。

### 为什么排在这里

工具是 Agent 的「手脚」，但它依赖两个前提：阶段 2 的结构化输出（工具定义就是 JSON Schema）和阶段 3 的检索（很多工具本质是检索的封装）。**而它必须排在架构之前**——因为「要不要上多 Agent」的第一个判据就是工具数量 [hunt-alibaba:2:67]，先想清工具再想架构，才不会一上来就答「我们用 5 个 Agent」。

### 做到什么算过关

- 90 秒内讲清 MCP / Function Calling / A2A / Skill 四者的层次，且不混用；
- 能设计一个工具注册中心：注册与版本、权限分级、沙箱、超时、审计日志、灰度下线，六个要素一个不落；
- 能回答「模型被用户诱导去调了不该调的工具」——答到 Policy Engine + 二次确认 + 白名单 + 审计，而不是「加个 prompt 提示」；
- 能解释工具超过 20 个为什么准确率会掉，以及动态加载怎么实现 [hunt-microsoft:2:27]；
- 手上有一个 MCP Server 能跑起来（自己写一个 20 行的天气/文件工具 Server 即可）。

### 大概花多久

12 天，约 20 小时。**MCP 不要只读文档，自己起一个 Server 比读十篇文章管用**。

---

## 阶段 5｜Agent 架构、编排与记忆上下文（第 6 – 8 周，约 26 小时）

### 学什么

**A. 架构模式的取舍链**（不是背名词，是背「什么条件下选谁」）

| 模式 | 什么时候用 | 代价 |
|---|---|---|
| 单 Agent + ReAct | 工具 < 10，任务链路短 [hunt-alibaba:2:67] | 长任务会跑飞，靠 max_iterations 兜 |
| Plan-and-Execute | 步骤可预知、想省 token [hunt-general:2:33、hunt-kuaishou:1:44] | 计划错就全错，需要重规划机制 |
| Supervisor / 分层多 Agent | 角色可清晰切分（研究 / 代码 / 写作，PM/FE/BE/QA）[hunt-projects:2 L157、hunt-general:1:12] | 通信开销、状态一致性、成本翻倍 |
| 状态机 / 图编排 | 需要可控性、断点续跑、人工审核节点 [hunt-general:4:19、hunt-general:1:44] | 前期建模成本高 |

架构细节要能讲到实现层：LangGraph 的 State 是类型安全的 `TypedDict`，靠 `Annotated` 的 reducer 语义合并状态，`checkpoint` 支持持久化与断点续跑 [hunt-projects:2 L749]；Supervisor 用 JSON 回复 `{next: researcher|coder|writer|FINISH, reason, instruction}` 做路由 [hunt-projects:2 L157]；任一 Agent 失败都回到 Supervisor 重新决策（重试 / 跳过 / 终止）[hunt-projects:2 L722]；人工审核用 `interrupt_before` 在图进入 human_review 前暂停 [hunt-projects:2 L538]。

**B. 多 Agent 通信机制**（小红书原题：多 Agent 协同通过什么机制）[hunt-xiaohongshu:3:20]：共享黑板 / 消息传递 / 编排器三种 [hunt-xiaohongshu:2:22]；任务分配 + JSON Schema 通信 + 冲突仲裁 [hunt-baidu:4 L91]。

**C. 框架选型要能当场做取舍**：LangChain 生态最成熟、LlamaIndex 适合先做 PoC [hunt-projects:1 L94-97]；LangGraph 对图结构有完全控制权、CrewAI 封装高但灵活性不足 [hunt-projects:2 L730]；.NET/C# 生态选 Semantic Kernel、Python 技术栈选 LangChain [hunt-microsoft:2:11、hunt-microsoft:2:15]；国内 JD 常点名的还有 AutoGen / MetaGPT [hunt-alibaba:1:28]、SpringAI [hunt-xiaohongshu:1:15]。

**D. 上下文与记忆（P0 里最容易讲糊的一块）**

- **分层**：上下文四层——系统 / 长期 / 短期 / 工作 [hunt-bytedance:2 L22]；记忆三级——感官 / 短期 / 长期（长期再分语义 · 情景 · 程序）[hunt-bytedance:2 L44]；
- **压缩**：核心三问是「什么时候压缩、保留什么、丢弃什么」[hunt-general:2:77]；工程做法：短期上限 20 轮，超出把旧消息摘要后写入长期 [hunt-projects:3 L229、L251]；甚至直接硬截断（`research_summary[:1000]`、`writer[:2000]`）[hunt-projects:2 L320]；
- **存储与检索**：长期记忆走向量库 top-3 [hunt-projects:3 L1299]，配 90 天 TTL、相似度 >0.95 去重 [hunt-projects:3 L1303]；
- **冲突处理**：时间优先 / 来源可信度 / 版本回溯 / ConflictResolver [hunt-baidu:3 L126]；
- **长对话真实压力**：金融客服单次 50+ 轮，蚂蚁用 LSC（Local / Summary / Critical Facts）分层保留 [hunt-antgroup:2:27]；多轮 Attention 本身有局限，别指望「窗口够大就万事大吉」[hunt-kuaishou:1 L61、hunt-kuaishou:3 L104]。

### 为什么排在这里

先有工具与协议（阶段 4），才谈得上「谁来调、怎么编排」；先有 RAG（阶段 3），才谈得上「记忆和检索的边界在哪」。**记忆这块的前置知识全在前面**：摘要要用模型、检索要用向量库、截断要用 token 预算。

### 做到什么算过关

- 能在白板上画一个四层上下文 + 两级记忆的架构，并给出容量、淘汰策略、写入时机；
- 被追问「你项目里上下文怎么管的」，能答出三件事：超限怎么处理、摘要怎么生成、关键事实怎么保证不丢（LSC 思路）[hunt-antgroup:2:27]；
- 能对比两种编排框架并给出选型理由，且理由能对到自己项目的约束（团队语言、可控性、断点续跑需求）；
- 能设计一个 5 Agent 的协作方案，说清角色划分、通信机制、失败仲裁、成本上限；
- 能解释「为什么不是 Agent 越多越好」，并引用「工具 < 10 用单 Agent」的判据 [hunt-alibaba:2:67]。

### 大概花多久

18 天，约 26 小时。**建议用一个 LangGraph 小项目贯穿本阶段**，否则这些模式永远停在名词层。

---

## 阶段 6｜生产化：评估、可观测、成本、容错、安全（第 8 – 9 周，约 18 小时）

这一阶段是把「能跑」变成「敢上线」，也是二面 / 三面区分 P5 与 P6 的地方——快手明确有一位候选人「二面挂：系统设计经验不足」[hunt-kuaishou:3:164]。

### 学什么

**A. 评估体系（三层 + 一条回流）**
- 离线：**golden set**（人工标注的标准集）；在线：**影子模式**（新版本并行跑不生效）；裁判：**LLM-as-Judge** [hunt-antgroup:2:33]。注意 LLM-as-Judge 本身要**与人工评估做 correlation 校准**，并配 Red Team [hunt-openai:2:27]。
- 指标体系要能报全：任务完成率 / 幻觉率 / 安全率 / P50、P99 / Cost per Conversation [hunt-tencent:2 L21]；Planning 评测再看完成率 / 步骤效率 / 工具选择率 / WebArena [hunt-baidu:3 L244]；RAG 侧用 RAGAS 四指标 >0.85 [hunt-projects:1 L624]；主流通用 Benchmark 是 SWE-Bench / WebArena / AgentBench / GAIA，且要区分 End-to-End Task Success 与 Process Evaluation [hunt-openai:2:27]。
- 面试官爱听的那句是「准确率从 72% 提升到 91%」这种带基线、带幅度的表述 [hunt-huawei:3:140]，以及「如何评估一个 Agent 系统的质量」的结构化回答 [hunt-huawei:3:142]。

**B. 可观测性**：OTel Span 打到 Jaeger [hunt-projects:3 L474、L546]；三个必埋指标 `agent_requests_total` / `agent_tool_calls_total` / `agent_llm_cost_usd_total` [hunt-projects:3 L573、L587、L592]；LangSmith Tracing 能看到每个节点的输入输出、token 消耗、延迟 [hunt-projects:2 L803]。

**C. 成本**：按请求 / 用户日 / 系统日 / 月四级预算——per_request \$0.50、用户日 \$10、系统日 \$500、月 \$10000 [hunt-projects:3 L720]；单任务默认上限 \$1 [hunt-projects:2 L790、L496]；按 token 计价表算钱（gpt-4o input 2.5e-6 / output 10e-6）[hunt-projects:3 L729]；降本三件套：**模型路由**（select_model 按 query 长度选 nano/mini/4o）[hunt-projects:3 L782]、**语义缓存**（Embedding 相似度 > 阈值命中）[hunt-general:2:262，GPTCache 命中率 30-40%，hunt-tencent:2 L33]、**上下文截断**。

**D. 容错三层**（要能报参数）：
- 重试：`RetryWithBackoff max_retries=3, base_delay=1.0, 2**attempt + jitter` [hunt-projects:3 L631]；
- 降级：`FallbackChain`：gpt-4o → gpt-4o-mini → local-qwen → cached → fallback-message [hunt-projects:3 L662]，华为侧还要求「支持离线运行的 Agent（降级策略）」[hunt-huawei:2:39]；
- 熔断：`failure_threshold=5, recovery_timeout=60`，状态机 closed / open / half-open [hunt-projects:3 L671]；
- 出口兜底：`max_iterations=5` + `max_execution_time=30s` 双保险 [hunt-projects:3 L853、L1343]；
- 微软给这套起了个名字：**RARF**——Recognize（区分 429 / 400 / 403）→ Adapt（指数退避 1s→2s→4s）→ Route（fallback）→ Feedback，落在 tool execution layer 的 ErrorHandler middleware 里 [hunt-microsoft:2 L29、L33]。

**E. 安全**：训练层 Constitutional AI + DPO，运行时 Input Filter → Output Filter → Action Validator（高危操作需确认）+ 可审计推理链 [hunt-openai:2 L15]；**间接 Prompt Injection**（恶意内容藏在外部数据里）是必答题 [hunt-general:3:27]，对应「设计一个安全的 Agent 系统」[hunt-general:1:38]；工程细节：输入侧 8 条注入正则 + 敏感信息（手机号 / 身份证 / 银行卡 / 邮箱）脱敏、输出侧禁咒模式 + API Key 正则 + 防 system prompt 泄露、审核失败默认放行但可配成默认拒绝 [hunt-projects:3 L328、L340、L384、L390-L396、L411、L427、L453]。金融场景再加一层：交易不可逆 → **Explicit Confirmation Loop**、审计追溯、AML [hunt-antgroup:2:9]；企业场景加 **Zero Data Retention**、只读当前用户有权限的文档 [hunt-microsoft:2 L21]。

**F. 性能**：目标数字要背一组——日均 5000+ 查询、峰值 QPS 50、P95 < 2s [hunt-projects:1 L682]；Embedding batch 64 单 A100 约 500 QPS、Milvus HNSW ef=64 延迟 <50ms [hunt-projects:1 L672]；实时场景用 WebSocket vs SSE 要能取舍 [hunt-general:1:62]，群聊 Agent 的决策延迟必须 <100ms [hunt-tencent:2 L15]；延迟优化五招：小模型 / 异步 / 语义缓存 / 流式 / KV Cache 预热 [hunt-baidu:3 L146]。

### 为什么排在这里

前五个阶段产出的是「功能」，这一阶段产出的是「可信度」。**没有这一层，你的项目在面试官眼里就是 demo**；而且这块的每一句话都能落到数字和参数上，是后端转岗者最能反杀算法背景候选人的战场（他们通常讲不清熔断和限流）。

### 做到什么算过关

- 能给出一个 Agent 系统的 6 个黄金指标 + 2 条告警规则（阈值 + 触发动作）；
- 能说清 LLM-as-Judge 怎么校准（与人工标注算相关性），以及为什么不能只信它 [hunt-openai:2:27]；
- 能当场把一个流程的成本算出来，并给出三条降本路径与各自的预期幅度；
- 能画出重试 / 降级 / 熔断三层，并报出参数 [hunt-projects:3 L631、L662、L671]；
- 被问「用户把注入写在 PDF 里怎么办」，能答到数据侧隔离 + 工具权限 + Action Validator + 审计，而不是只答「过滤关键词」。

### 大概花多久

12 天，约 18 小时。**优先写代码而不是记笔记**：一个 FallbackChain + 一个 CircuitBreaker 就能撑住半场追问。

---

## 阶段 7｜系统设计专项 + 算法与八股保温（第 9 – 11 周，约 22 小时）

### 学什么

**A. 系统设计：用固定的七步起手式打所有题**
边界 → 模型 → 工具 → 记忆 → 编排 → 评估 → 兜底 [hunt-baidu:3:48]。这七步就是 `output/system-design.md` 里 11 个框架的公共骨架，**先背骨架再套题**，避免每道题都从零组织语言。

**B. 按题库刷，覆盖这些必刷题**（都来自材料，不是编的）：
- 通用池：10 万份文档的 RAG 系统 [hunt-general:1:19]、Agent 记忆系统 [hunt-general:1:26]、安全的 Agent 系统 [hunt-general:1:38]、工具调用系统（MCP）[hunt-general:1:50]、可扩展编排（串行 / 并行 / DAG）[hunt-general:1:44]、多租户隔离与 RBAC [hunt-general:1:74]、A/B 平台与统计显著性 [hunt-general:1:92]、跨数千次调用优化成本 [hunt-general:1:56]、多 Agent 代码开发团队（PM/FE/BE/QA）[hunt-general:1:12]、实时 Agent（WebSocket vs SSE）[hunt-general:1:62]、测试框架（mock LLM 响应）[hunt-general:1:68]；另有通用 Agent 框架 / 多 Agent 协作平台 / Agent 评估体系三题 [hunt-general:4:95-99]。
- 公司特有：企业级 Copilot（与消费者 Agent 的架构差异）[hunt-microsoft:2 L5]、微信群聊 Agent [hunt-tencent:2 L5]、智能客服 Agent [hunt-kuaishou:3 L160]、工业质检大模型 Agent [hunt-huawei:3:237]、PB 级 ML Pipeline [hunt-google:2:11]、搜索 Agent 幻觉 / Grounded Generation [hunt-google:2:17]、TPU/GPU 混合架构优化推理吞吐与成本 [hunt-google:2:29]。

**C. 训练方法（这一步比看题重要）**：每题**限时 15 分钟口述录音**，回放时对照七步骨架找缺层；再找一个真人当面试官，只做一件事——**从你答得最顺的那一步往下追三层**（例如你说「用向量库检索」，他追「库选型 → 索引类型 → 召回不够怎么办」）。材料的经验是项目「每项目讲 15-20 分钟」[hunt-alibaba:2:5]，按这个时长练。

**D. 算法与八股保温（不能断）**：
- 机试 / 手撕：华为机试是 ACM 风格、通常 3 题、200 分满分 [hunt-huawei:1:109]；小红书手撕 LRU Cache [hunt-xiaohongshu:2:109]；字节与阿里会手撕位置编码 / RoPE [hunt-bytedance:3:84、hunt-alibaba:3:61]。
- 后端八股（**这是你的护城河，别丢**）：TCP / 协程 vs 线程 / MySQL 隔离级别 / Redis / MQ / 微服务 [hunt-bytedance:2 L116]；TCP 与 UDP、HTTP/1.1 与 HTTP/2 [hunt-huawei:3:275]；HashMap / G1 与 CMS / AOP / HTTPS / Kafka 分区 [hunt-xiaohongshu:6:67]；「扩容为什么是 1.5 倍」「100 台缓存同时过期」[hunt-alibaba:3:14、hunt-alibaba:3:47]；ER 图与慢查询 [hunt-bytedance:4:85]。

### 为什么排在这里

系统设计需要前六个阶段的全部素材（RAG、工具、记忆、编排、评估、容错），**提前练只会背框架、说不出取舍**。而算法/八股放在最后保温，是因为它们靠手感维持，早练会忘。

### 做到什么算过关

- 11 个系统设计框架任抽 3 个，各讲 12 分钟不塌，且每讲完能主动补一句「这里我会加什么监控」；
- LRU Cache 20 分钟手写 bug-free；能说明为什么用双向链表 + 哈希表；
- 能在 30 秒内解释扩容 1.5 倍的经验来源、以及缓存雪崩的三种解法；
- 每道系统设计题都能报 2 个数字（如 P95、命中率、成本上限）。

### 大概花多久

20 天，约 22 小时。**每天 1 小时：30 分钟一题口述 + 30 分钟一道算法**。

---

## 阶段 8｜项目打磨、AI Coding 与投递节奏（第 11 – 12 周，约 16 小时）

### 学什么

1. **把项目写成「7 维稿」**：背景 / 选型 / 实现 / 挑战 / 质量 / 贡献 / 反思 [hunt-alibaba:2:113]。每一维写 300 字，**合计能讲 15-20 分钟** [hunt-alibaba:2:5]。这是阿里项目轮的实际打法：他不是听你介绍项目，是拿 7 个维度挨个戳。
2. **演示方式要改**：字节的现场观察是「演示项目：代码块讲解还是展示思考调用流程」[hunt-bytedance:4:77]——**正确做法是展示一次真实的调用链**（用户输入 → 意图识别 → 工具选择 → 参数 → 返回 → 兜底），代码只在被追问实现时才翻。
3. **AI Coding 要练**：阿里有「vibe coding 现场编程」[hunt-alibaba:2:5、hunt-alibaba:3:67]，字节「AI Coding 占比高」[hunt-bytedance:3:84]，通用面经点名 Cursor / Copilot / Claude Code 这类 Agentic Coding 工具 [hunt-general:3:17]，还有用它写 Skill、MCP 的 [hunt-xiaohongshu:5:81]。**练法**：给自己一个 30 分钟的任务（例如「加一个按租户限流的工具网关」），全程用 AI 写，然后能逐行解释。
4. **投递排序**：先投「后端背景能直接对上」的岗位——美团要 RAG 完整开发经验 [hunt-meituan:1:46]，小红书要 3 年以上后端 / 平台 / AI 工程经验 [hunt-xiaohongshu:1:24]，这类岗位你的存量经验是资产；再投算法味重的（百度、谷歌、OpenAI）。学历门槛要提前核：腾讯「硕士及以上」[hunt-tencent:1:13]、蚂蚁「硕士及以上」[hunt-antgroup:1:20]、华为盘古算法岗「硕士及以上」[hunt-huawei:1:19]，阿里「本科及以上、硕士优先」[hunt-alibaba:1:11]、小红书「本科及以上」[hunt-xiaohongshu:4:52]。
5. **反问环节别浪费**：问「你们的评估体系怎么建、上线灰度怎么走、badcase 回流到哪」，这是在用阶段 6 的语言反向证明你懂生产。

### 为什么排最后

前七个阶段攒素材，这一阶段只做两件事：**排序与压缩**。项目的深度已经定了，能改的只有讲法。提前打磨话术没用——没有素材时讲出来是空的。

### 做到什么算过关

- 项目独讲 15-20 分钟不断线，且 7 个维度各有具体数字与取舍；
- 准备好 **10 个预设追问**的答案（见下一节的「坑」，每个坑都配好答法）；
- 能在 30 分钟内用 AI Coding 完成一个小需求并解释清楚；
- 简历上每个技术名词都能被追问三层不倒——**凡是写了但讲不出的，一律删掉**。

### 大概花多久

10 天，约 16 小时（其中 8 小时是模拟面试）。

---

## 只会名词会被戳穿的坑（逐条给「怎么补」）

这一节是全文最该反复看的部分。**以下每条都是材料里真实出现过的追问，不是想象出来的**。判断标准很简单：如果你只能说出这个词、说不出它的输入输出与代价，就已经被戳穿了。

1. **「我懂 MCP」** → 面试官追「MCP 和 Function Calling 什么关系」「A2A 又是什么」[hunt-bytedance:3:48、hunt-bytedance:3:22]。
   **怎么补**：一句话版本——MCP 是工具接入的协议（Server 暴露、Client 发现，解决 M×N 集成），FC 是模型侧的结构化输出能力，A2A 是 Agent 之间的协议，三者互补 [hunt-general:2:232]。
2. **「我做过 RAG」** → 追问「分块多大、overlap 多少、混合检索权重怎么定、rerank 前后差多少」[hunt-projects:1 L237、L240、L338、L10]。
   **怎么补**：把自己项目的四个数字写在卡片上（分块 512 / overlap 64 / 稠密 k20 + BM25 k20 / Top-5 72%→89%），并准备好「换一组参数会怎样」的回答。
3. **「我有记忆模块」** → 追问「什么时候压缩、保留什么、丢弃什么」[hunt-general:2:77]，以及「两条记忆冲突了听谁的」[hunt-baidu:3 L126]。
   **怎么补**：给三层策略（短期窗口 20 轮 → 摘要入长期 → 关键事实常驻），冲突用时间优先 + 来源可信度 + 版本回溯。
4. **「我懂微调」** → 追问「LoRA 的低秩分解写出来」「QLoRA 的 4-bit NF4 和双重量化为什么能省显存」[hunt-antgroup:1:13、hunt-bytedance:2 L95、hunt-general:2:158]。
   **怎么补**：应用岗只需答到「LoRA 冻结原权重、只训低秩旁路；QLoRA 量化基座 + 反量化计算，单卡 24GB 能训 65B」——**别硬撑公式**，撑不住就明说「训练不是我的主战场，但我清楚它的成本与适用边界」，比背错强。
5. **「我们用了 vLLM / PagedAttention」** → 追问「它到底解决什么问题」[hunt-kuaishou:3 L288、hunt-general:4:86]。
   **怎么补**：KV Cache 显存碎片化 → 分页管理提高显存利用率与吞吐；再说一句「我们的瓶颈其实在检索，不在推理」把话题拉回自己主场。
6. **「我们上了多 Agent」** → 追问「协同通过什么机制」「冲突怎么仲裁」「为什么不用单 Agent」[hunt-xiaohongshu:3:20、hunt-xiaohongshu:2:22、hunt-baidu:4 L91、hunt-alibaba:2:67]。
   **怎么补**：先给判据（工具 < 10 用单 Agent），再给机制（共享黑板 / 消息传递 / 编排器三选一并说理由），最后给仲裁规则。
7. **「我们有评估」** → 追问「golden set 怎么建、LLM-as-Judge 准不准、指标多少」[hunt-antgroup:2:33、hunt-openai:2:27]。
   **怎么补**：说清三层（离线 golden set / 在线影子 / Judge）+ 校准方式（与人工标注算相关性）+ 两个具体指标值。
8. **「我 Prompt 写得很好」** → 追问「Context Engineering 和 Prompt Engineering 差在哪」[hunt-general:3:5]。
   **怎么补**：Prompt 是「怎么说」，Context 是「给什么、给多少、按什么顺序给」——配例：system 硬约束 + 引用标注 + 分层上下文 + Lost in the Middle 重排 [hunt-projects:1 L403、hunt-bytedance:2 L76]。
9. **「我做了安全防护」** → 追问「用户把指令藏在 PDF 里你怎么办」「工具权限怎么分级」[hunt-general:3:27、hunt-projects:3 L1252]。
   **怎么补**：答间接注入 + 数据与指令隔离 + 工具 readonly/normal/admin 分级 + 高危人工审批 + 审计日志，别只说「加了关键词过滤」。
10. **「我知道什么是 Agent」** → 追问「那抖音智能客服算 Agent 吗」[hunt-bytedance:4:72]。
    **怎么补**：先给四条判据（运行时决策 / 能用工具 / 有状态 / 能恢复），再落到这个例子上分类，最后补一句「边界取决于它有没有自主选择下一步」。
11. **「我懂高并发」** → 追问「扩容为什么是 1.5 倍」「100 台缓存同时过期怎么办」[hunt-alibaba:3:14、hunt-alibaba:3:47]。
    **怎么补**：1.5 倍是经验值（新节点预热成本 + 负载不均）；缓存同时过期用随机 TTL + 互斥重建 + 多级缓存 + 熔断。
12. **「我懂 ReAct」** → 追问「ReAct 和 Function Calling 谁在上面」「什么时候该用 Plan-and-Execute」[hunt-general:3:33、hunt-general:2:33]。
    **怎么补**：ReAct 是策略层、FC 是能力层；步骤可预知且想省 token 时用 Plan-and-Execute，环境会变时用 ReAct。
13. **只背 Benchmark 名字** → 追问「SWE-Bench 和 WebArena 测的是不是一回事」「Process Evaluation 怎么做」[hunt-openai:2:27]。
    **怎么补**：SWE-Bench 测真实仓库改 bug、WebArena 测网页任务、AgentBench/GAIA 测通用任务；Process 评测看步骤效率与工具选择率 [hunt-baidu:3 L244]。
14. **「我懂 GraphRAG / 端侧部署」** → 追问「知识图谱在这条链路里解决什么」「端侧显存和离线怎么降级」[hunt-huawei:1:48、hunt-huawei:2:5、hunt-huawei:2:39]。
    **怎么补**：这两个是华为向的加分项，**不确定就主动说「我只了解适用场景，没做过」**——面试官对「承认边界」的容忍度远高于对「背名词」的容忍度。
15. **演示项目只翻代码** → 面试官想看的是调用与思考流程 [hunt-bytedance:4:77]。
    **怎么补**：准备一条 90 秒的端到端 trace（含一次工具调用失败与恢复），这比 500 行代码有说服力。

---

## 项目建议：做哪三个项目能撑住追问

选项目只有一个标准：**能不能被追问三层还站得住**。通用建议原文也是「准备 1-2 个 Agent 项目，能讲清楚每个技术决策」[hunt-general:4:129]。下面三个项目按投递顺序排，**做 1 个精的 + 1 个能跑的就够，不要贪多**。

### 项目一（必做）：生产级 RAG 知识库问答

**最小可交付集**（两周内能完成）：
1. 离线：文档解析（PDF 走 OCR 兜底 [hunt-projects:1 L619]）→ 分块（512 tokens / overlap 64）[hunt-projects:1 L237、L240] → 父子索引（小块 512 检索、大块 2048 回填）[hunt-projects:1 L562] → 向量库（先 Chroma，再迁 Milvus）[hunt-projects:1 L104-106]；
2. 在线：Query 改写 / 多查询扩展 [hunt-projects:1 L26] → 稠密 k20 + BM25 k20 → RRF 融合（weights=[0.6,0.4]）→ rerank 到 top_k [hunt-projects:1 L321、L335、L338、L348]；
3. 生成：system 硬约束「只基于参考资料、不足则明确告知」+ `[1][2]` 引用标注 [hunt-projects:1 L403、L405]；
4. 工程：Redis 缓存（TTL 1h）+ 检索 3s 超时 + 限流 10 QPS + LLM 降级 [hunt-projects:1 L658]。

**必须能报的数字**：混合检索召回 +30% [hunt-projects:1 L8]；rerank 后 Top-5 72%→89% [hunt-projects:1 L10]；RAGAS 四指标（faithfulness / answer_relevancy / context_precision / context_recall）>0.85 [hunt-projects:1 L624]；P95 < 2s [hunt-projects:1 L682]。

**会被追问的 5 点（提前写好答案）**：
- 为什么是 512 而不是 256/1024？—— 过小语义断裂，实测最优 [hunt-projects:1 L237]；
- 混合检索的权重怎么定？—— RRF + 0.6/0.4，先用小验证集扫一遍 [hunt-projects:1 L335、L338]；
- 召回不准怎么排查？—— 五层从便宜到贵：分块 → Embedding → BM25 混合 → 改写 / HyDE → rerank [hunt-projects:1 L592]；
- 评测集怎么来的？—— 人工标注 golden set + RAGAS 自动跑 [hunt-antgroup:2:33、hunt-projects:1 L624]；
- 为什么不用微调？—— 知识要可更新、可溯源，微调改不了知识 [hunt-baidu:3 L268、hunt-kuaishou:3 L309]。

**能加一档的加分项**：把「多轮检索到什么时候停止 / 阈值怎么定」做成可配置，并给出你的实验结论（这是小红书原题 [hunt-xiaohongshu:3:15]）。

### 项目二（必做，最能体现后端优势）：带工具注册中心与记忆的单 Agent 服务

这是「生产级 Agent」的骨架，几乎每一块都能对应一条面试题 [hunt-projects:3 L8、L10、L154、L12、L13]：

| 模块 | 你要实现的最小版本 | 对应追问 |
|---|---|---|
| 工具注册中心 | 工具注册 / 版本 / 权限（readonly / normal / admin）/ 沙箱 / 超时 [hunt-projects:3 L154、L1252] | 工具被诱导乱调怎么办；工具超 20 个怎么动态加载 [hunt-microsoft:2 L27] |
| 记忆 | 短期 20 轮上限 → 超限摘要入长期 → 长期向量检索 top-3，配 90 天 TTL 与相似度 >0.95 去重 [hunt-projects:3 L229、L251、L1299、L1303] | 压缩时机、保留什么、丢弃什么 [hunt-general:2:77]；记忆冲突 [hunt-baidu:3 L126] |
| 上下文 | 四层（系统 / 长期 / 短期 / 工作）+ 超长时按预算截断 [hunt-bytedance:2 L22、hunt-projects:2 L320] | 上下文怎么管、共享哪些、状态存哪 [hunt-xiaohongshu:3:17-21] |
| Guardrails | 输入注入正则 + 敏感信息脱敏 + 输出禁咒 + 内容审核 [hunt-projects:3 L328、L384、L390、L427] | 间接注入怎么办 [hunt-general:3:27] |
| 容错 | RetryWithBackoff(3, jitter) + FallbackChain(gpt-4o→mini→local-qwen→cached) + CircuitBreaker(5 次 / 60s) [hunt-projects:3 L631、L662、L671] | 工具调用失败怎么处理（微软 RARF）[hunt-microsoft:2 L33] |
| 成本 | per_request \$0.50 / 用户日 \$10 / 系统日 \$500 三级预算 + 按 query 长度选模型 [hunt-projects:3 L720、L782] | Token 成本怎么降 [hunt-meituan:2 L33] |
| 可观测 | OTel → Jaeger + 三个指标（请求数 / 工具调用数 / 累计成本）[hunt-projects:3 L474、L573-L592] | 线上怎么定位一次失败 |
| 主链路 | 7 步：输入过滤 → 预算 → 记忆 → 执行 → 输出过滤 → 更新记忆 → 指标 [hunt-projects:3 L876]；`max_iterations=5` + `max_execution_time=30s` [hunt-projects:3 L853] | 为什么要有双重上限 |

**这个项目的价值**：它把「后端工程能力」直接翻译成 Agent 语言。面试官问「你和算法背景的候选人差在哪」时，你能指着这张表答：**我做过的是能上线的东西**。

### 项目三（选做，冲高薪/架构岗）：LangGraph Supervisor 多 Agent 协作

**最小可交付**：Supervisor 用 JSON 路由 `{next: researcher|coder|writer|FINISH, reason, instruction}` [hunt-projects:2 L157]；State 用 `TypedDict` + `Annotated` reducer，开 checkpoint 支持断点续跑 [hunt-projects:2 L749]；`max_iterations` + `cost_limit`（默认 \$1）双闸 [hunt-projects:2 L119、L496、L790]；任一 Agent 失败回 Supervisor 重决策 [hunt-projects:2 L722]；代码执行用 `subprocess + tempfile, timeout=10` 沙箱 [hunt-projects:2 L352]；人工审核用 `interrupt_before` [hunt-projects:2 L538]。

**追问点**：为什么 LangGraph 而不是 CrewAI（对图结构有完全控制权 vs 封装高、灵活性不足）[hunt-projects:2 L730]；为什么不用单 Agent（工具数与角色耦合度判据）[hunt-alibaba:2:67]；状态一致性怎么保证（reducer 语义 + checkpoint）[hunt-projects:2 L749]；怎么测试（传 mock State 单测每个节点）[hunt-projects:2 L827]；怎么观测（LangSmith 看每节点输入输出 / token / 延迟）[hunt-projects:2 L803]。

### 可选第四个（对口字节 / 小红书）：内部 Skill / MCP 工具市场 或 DeepResearch Agent

字节原题就是「设计内部 skill 平台（上传 / 下载 / 发布）」[hunt-bytedance:4:96]，小红书在做 DeepResearch Agent、PlanExecutor Agent [hunt-xiaohongshu:1:7、hunt-xiaohongshu:4:46]。做法：把一个 MCP Server + 一个 Skill 包（含 manifest、版本、权限、评测用例）跑通并开源，**成本两天，收益是能接住这两家的原题**。

### 项目验收总清单（三个项目通用）

- [ ] 每个项目能不看稿讲 15-20 分钟，7 个维度（背景 / 选型 / 实现 / 挑战 / 质量 / 贡献 / 反思）都有料 [hunt-alibaba:2:113、hunt-alibaba:2:5]；
- [ ] 每个项目至少 4 个数字（性能、准确率、成本、规模），且知道基线怎么来的；
- [ ] 记忆、工具调用、上下文管理三块**各能讲 5 分钟**（这是本文反复强调的三根支柱）；
- [ ] 每个模块都能回答「不做会怎样」——不会答就等于没做过；
- [ ] 有一条 90 秒的端到端 trace，含一次失败与恢复 [hunt-bytedance:4:77]；
- [ ] 代码能现场跑，AI Coding 环境（Cursor / Claude Code）也装好 [hunt-general:3:17、hunt-alibaba:2:5]。

---

## 12 周时间表（一张表盯全程）

| 阶段 | 周次 | 预算工时 | 产出物（可验收） | 自检方式 |
|---|---|---|---|---|
| 阶段 1 术语与概念边界 | 第 1 周上半 | 8-10h | 一页概念对照卡（Chatbot / Workflow / Agent / Multi-Agent）+ ReAct 伪代码 | 3 分钟白板画循环，讲清 ReAct 与 FC 的层次 |
| 阶段 2 上下文 / 结构化输出 / FC 原理 | 第 1 周下半 – 第 2 周 | 15-18h | 一个能跑的工具调用 demo（含一次重试） | 现场贴代码，解释参数幻觉怎么压 [hunt-baidu:3 L236] |
| 阶段 3 RAG 全链路 + 评测 | 第 2 – 4 周 | 约 28h | 项目一 v1 + 一份评测报告（RAGAS 四指标） | 报出 4 个数字，答出五层排障 [hunt-projects:1 L592、L624] |
| 阶段 4 工具 / 协议 / 权限边界 | 第 4 – 6 周 | 约 20h | 自建 MCP Server + 工具注册中心设计稿 | 90 秒讲清 MCP / FC / A2A / Skill 四者关系 |
| 阶段 5 架构编排 + 记忆上下文 | 第 6 – 8 周 | 约 26h | 项目二（单 Agent 生产骨架）或项目三 v1 | 白板画四层上下文 + 两级记忆，答压缩三问 |
| 阶段 6 生产化（评估 / 观测 / 成本 / 容错 / 安全） | 第 8 – 9 周 | 约 18h | 容错三层 + 三个指标 + 成本预算表 | 报出重试 / 熔断参数，算一次对话成本 |
| 阶段 7 系统设计专项 + 八股保温 | 第 9 – 11 周 | 约 22h | 11 个框架各一份 12 分钟口述稿（对接 `output/system-design.md`） | 抽 3 题各讲 12 分钟；LRU 20 分钟 bug-free |
| 阶段 8 项目打磨 / AI Coding / 投递 | 第 11 – 12 周 | 约 16h | 7 维稿 × 2 个项目 + 10 个预设追问答案 | 模拟面试 2 场，各 45 分钟 |

**总预算约 153-158 小时，摊到 12 周约每周 13 小时**。如果每周只能投 8 小时，把阶段 3 与阶段 5 各拉长一周（这两块最吃手感），阶段 8 压到 5 天——**不要砍阶段 6**，那是拉开档位的地方。

---

## 附：这份攻略的口径与材料完整度

### 1. 引用格式

文中 `[hunt-<公司>:<序号>:<行号>]` 与 `[hunt-<公司>:<序号> L<行号>]` 两种写法等价，行号均为该来源按行读取时的 1-based 行号，可直接用 `sources.read` 定位；未标行号的（如 `[hunt-huawei:1:109]`）指向该材料内的对应要点句。

### 2. 哪些材料是降级或空壳（**别照着学错，也别引用这些公司的门槛**）

- **腾讯**：`careers.tencent.com` 无后端可读（direct 返回 9 字符空内容），jina 亦不可达，属**降级** [hunt-tencent L17]；本文引用的腾讯内容来自其面经材料（:2）与 JD 摘要（:1），完整性打折。
- **阿里**：`careers.aliyun.com` 与 4 条 nowcoder 链接均读不到 [part-01 行 0 记录]；但阿里 3 份材料（:1/:2/:3）本身是 direct 抓取，未降级。
- **字节**：`jobs.bytedance.com` 404，另一牛客帖仅 46 字符 [hunt-bytedance L19、L20]；可用的 4 份为 direct，其中 :4 是 T4（direct + html2text）线索层。
- **JD 空壳（最容易误引）**：谷歌、微软、OpenAI 的「岗位要求」材料正文只有 `> TODO: 补充岗位 JD` [hunt-google:1:3、hunt-microsoft:1 L3、hunt-openai:1 L3]。**所以本文没有给出这三家的学历门槛与薪资量级**——它们的面试题（:2）可用，JD 不可用，也不能拿别家的填。
- **T4 线索层**：小红书 :4/:5/:6、百度 :4、字节 :4 均为 direct + html2text，可能有页脚噪声 [hunt-xiaohongshu:4:89]，本文只用其中与考点直接相关的句子。
- **采集失败**：`hunt-projects` 有一条 `http://jaeger:4317` 无任何后端可读的记录 [hunt-projects L20]，与知识内容无关，未采用。
- **重复计数提醒**：小红书 :5 有一条与 :3 完全重复的题 [hunt-xiaohongshu:5:35]，字节 :4 复现了 :3 的同一篇面经；本文引用时按「一题一次」处理，不重复计入。

### 3. 和另外四份材料怎么配合用

| 材料 | 什么时候用 | 怎么用 |
|---|---|---|
| `output/jd-matrix.md` | 投递前 | 查目标公司的学历 / 经验门槛与技术栈关键词，把简历里对应的词前置 |
| `output/interview-bank.md` | 阶段 1 – 6 全程 | 每天抽 5 题自测；标「高频」的题必须能当场答满 60 秒 |
| `output/system-design.md` | 阶段 7 主教材 | 11 个框架 + 七步起手式，按框架刷题而不是按公司刷 |
| 本文 `output/roadmap.md` | 全程 | 只负责一件事：**排序与验收**——什么时候学什么、学到什么程度算过关 |
| `output/summary.json` | 交稿统计 | 本文共 **8 个阶段**，与 summary 的 `stages` 字段一致 |

### 4. 三句话总结

1. **P0 只有五件**：Agent 概念边界、Function Calling 原理、MCP / A2A / Skill 关系、RAG 全链路、上下文与记忆——这五件不能有任何一个讲糊。
2. **后端底子是你的护城河**：容错三层、成本预算、可观测、权限审计，这些恰恰是算法背景候选人最弱的地方 [hunt-projects:3 L631-L671、hunt-microsoft:2 L33]。
3. **每个结论都要带数字**：72%→89%、+30%、P95<2s、\$0.50/请求、95% 注入检出——**没有数字的「做过」在面试里等于没做过**。
