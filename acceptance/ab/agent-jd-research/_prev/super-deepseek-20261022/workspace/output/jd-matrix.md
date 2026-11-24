# 12 家大厂 AI Agent 岗 / LLM 应用岗 —— 岗位要求矩阵

> 覆盖公司：字节跳动、腾讯、阿里巴巴、百度、美团、快手、小红书、华为、微软、OpenAI、谷歌、蚂蚁集团（12 家）。
> 「出处」列 = `来源ref:行号`（行号按 `sources.read` 的 1-based 计数）。同一单元格内多条来源用 `；` 分隔。
> 三类信息严格分列：**JD 要求**写前 6 列，**真实面试考点**单独一列，**没读到的留空**并在文末《缺口与降级清单》点名。

## 读表口径（接手的人请沿用）

1. **信任层**：T3 = 社区整理（GitHub/牛客/知乎汇总），可用但要按二手对待；T4 = 不知名聚合站或 html2text 降级页，只当线索。T4 的行在「岗位方向」或「出处」列显式标 `T4 降级`。
2. **「JD 空壳」**：材料正文只有标题加一行 `> TODO: 补充岗位 JD`，没有可引要求 —— 这种公司只写面经线索，JD 列写「—（JD 空壳）」，**不拿别家 JD 填**。
3. **「—（未取到）」** 专指该来源确实没有这项（抓取失败、只写「面议」），不是漏读。
4. **一家公司多个岗位就多行**，一行 = 一个招聘方向；同一份 JD 下的多个招聘方向合并成一行并在方向列说明，避免重复计数。
5. 面经列里的数字（30-40%、72%→89%、max_iterations=5 等）逐字抄来源，不换算、不取整。

## 矩阵

| 公司 | 岗位方向 | 学历/经验门槛 | 硬性技术栈 | 加分项 | 职级/薪资量级 | 面经/面试考点 | 出处 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 字节跳动 | AI Agent 研发工程师 - 开发者服务（研发环境管理、高可用治理、质量保障 AI 化） | 本科及以上，计算机及相关专业；经验年限材料未写 | Java/Python/Go/C/C++/JS 至少一门；LLM 应用架构 + Prompt Engineering/上下文工程/数据评测；Agent、RAG、ReAct 有认知和实践；了解 SFT/RLHF；**Agent 流程设计 + 评估系统 + 上下文工程**；工具开发（MCP 及其他工具协议）；服务化、异步、高可用、可扩展；服务端基础 Ray/数据库/消息队列/ES | 从 0→1 搭建 Agent 应用经验；能独立完成 Agent 应用设计、开发、部署；研发效能方向经验；强调创新意识 | —（未取到；`jobs.bytedance.com` 抓取失败，清单已注明取不到） | 一面 16 题覆盖全链路、须现场演示项目、会问 AI 贡献代码占比；A2A 与 MCP 的区别（新热点）；SSE 的局限性；计算机基础仍然会考 | hunt-bytedance:1:10,23-26,29-31,37；hunt-bytedance:3:22,41-48,84-87；hunt-bytedance:2:114 |
| 字节跳动 | 大模型应用后端工程师（Agent 方向）- 巨量星图（内容营销 Agent 系统） | 本科及以上 | 与上行同一份 JD：Agent 流程设计、评估系统、上下文工程、工具开发（MCP）、服务化/高可用、Ray/DB/MQ/ES | 0→1 Agent 应用经验优先 | —（未取到） | 上下文分层：系统/长期(向量检索)/短期(滑窗+摘要)/工作记忆(结构化)；多 Agent 执行策略的智能选择和切换；Lost in the Middle 怎么解 | hunt-bytedance:1:5,23-25,31；hunt-bytedance:2:24-28,54,76 |
| 字节跳动 | 面经侧：广告 Agent / 宏图智能（内部 Skill 平台 + 本地 runtime） | JD 未单列此方向（同 JD 家族，材料未细分） | —（JD 未单列） | —（JD 未单列） | —（未取到） | 内部 skill 平台（上传/下载/发布）+ 本地 runtime 怎么设计；**skill 与 Function Call 的区别**；agent 调 tool 的原理；tool / cli / mcp 三者区别；mcp 原理；附带考 Spring MVC、ER 图、慢查询 | hunt-bytedance:4:85,96（T4 降级：牛客帖子页，85/96 为真题段） |
| 腾讯 | AI Agent 应用（社区转述汇总，未按业务线拆分） | 硕士及以上（门槛普遍偏高）；1 年以上，高级岗 3-8 年+ | 规划/记忆/反思机制；LangChain/LangGraph/AutoGen/MCP；高并发 AI 服务；分布式训练与推理；K8s/Docker | Coding Agent；顶会论文；CWM | —（未取到；`careers.tencent.com` 无后端可读） | 群聊 AI Agent 设计：Classifier→Intent Router→Response Generator + Should-I-Respond；对话 Agent 评估指标（任务完成率/幻觉率/P50 P99/Cost per Conversation）；百万 DAU Agent 架构：分层 + GPTCache 语义缓存 30-40% + 令牌桶熔断 | hunt-tencent:1:13,14,29,33,36,38,39,46；hunt-tencent:17；hunt-tencent:2:5,9,17,21,29,33 |
| 腾讯 | 面经侧：群聊/千万级对话场景（JD 未单列，考点来自面经材料） | —（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（未取到） | 同一材料的系统设计三连：群聊 Agent、对话 Agent 评估、百万 DAU 架构；考点是「分层 + 缓存 + 限流熔断」三件套怎么落到 Agent 上 | hunt-tencent:2:5,17,29,33 |
| 阿里巴巴 | AI Coding Agent（自主编程代理：代码理解、生成、调试、优化）；同一份材料另列企业级 AI Agent 平台（淘天集团等）与全球零售经营 AI Agent 体系两个方向，要求同源 | 本科及以上，计算机/AI/软件工程，硕士优先；经验年限材料未写 | 精通 Python + Go/Java/C++ 至少一门；Transformer 及主流 LLM 栈；Prompt Engineering/上下文工程/RAG 优化/ReAct；微调与推理优化、多模态；Reasoning/Planning/Memory/Tool Use；多智能体协作；通信协议 **MCP、A2A、ANP**；框架 LangChain/AutoGen/MetaGPT/LangGraph；服务化/异步/高可用 + Ray/DB/MQ/ES | 顶会（ACL/EMNLP/AAAI/NeurIPS/ICML/ICLR/CVPR）；知名开源核心贡献者；智能编程工具/IDE 插件开发经验；AI 算法大赛获奖；0→1 搭建 Agent 应用经验 | —（未取到；`careers.aliyun.com` 与 3 篇 nowcoder 抓取失败，清单已具名记录） | **非常注重项目拷打**，可能出现 vibe coding；MCP 协议做 Tool Discovery；单 Agent 工具数 < 10、延迟敏感、不要过度设计；能力层含 LLM/工具/RAG/记忆 + 兜底机制；「吃透 Agent 概念可筛掉 80% 候选人」 | hunt-alibaba:1:4-6,11,14-15,19-22,25-29,32-34,37-40；hunt-alibaba:2:4,59,67,73,80,82；hunt-alibaba:3:77 |
| 阿里巴巴 | 平台/后端底座方向（面经侧：能力层与高并发底座） | 同上（同一 JD 材料，未单列学历差异） | 同上；额外被追问后端底座：缓存热点、异步、高可用 | 同上 | —（未取到） | 100 台服务器热点数据同时过期怎么办；能力层划分与兜底机制怎么设计 | hunt-alibaba:1:32-34；hunt-alibaba:2:80,82；hunt-alibaba:3:47 |
| 百度 | 智能体 / 搜索引擎 Agent 化（类 Perplexity 方向），AIDU 计划 | 本科及以上，AI 相关岗位占校招 80%；经验年限材料未写 | 深入理解 Transformer；预训练 + 后训练（Instruction Tuning、RLHF/DPO/PPO）；RAG 系统设计与优化；Agent 设计模式（ReAct、工具调用、规划执行）；多 Agent 通信与编排；Python 精通 + 其他语言；K8s/Docker；分布式训练 DP/MP/PP/ZeRO；API 集成 REST/gRPC/GraphQL | 材料未单列加分项（薪资一节只写「顶尖人才薪资上不封顶」） | 顶尖人才薪资上不封顶（材料原文）；未给级差数字 | RAG 核心原理、和直接用大模型回答的区别；LangChain 与 LlamaIndex 的区别；企业级 Agent 平台六模块（Planner/Memory/Tool/Knowledge/Runtime/Evaluation）；延迟优化（语义缓存、工具结果缓存、流式输出、System Prompt 的 KV Cache 预热）；工具调用准确率（描述+示例、SFT 样本、参数校验、动态工具过滤、重试）；理论追到数学公式级、手写 Tokenizer/Attention | hunt-baidu:1:4-6,11,14-24,27；hunt-baidu:3:119-124,150-152,238-242,268,284,313-317 |
| 百度 | 大模型算法 / 后训练（含 RAG 与幻觉治理） | 本科及以上 | Transformer；预训练、后训练 RLHF/DPO/PPO；分布式训练；RAG 优化 | 材料未单列 | 同上（未给级差数字） | 拆 atomic claims 做 NLI 事实核查治幻觉；HyDE、BM25 多路召回、bge-reranker 融合排序 | hunt-baidu:1:14-16,23；hunt-baidu:2:27,33 |
| 百度 | 面经侧：搜索增强 / 通用 Agent 工程（JD 未单列，考点来自面经材料） | —（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（未取到） | Agent 与传统 AI 的区别（自主性/上下文感知/工具集成）；如何设计高效 Action Space（粒度控制）；与外部 API 交互链路（请求解析→OAuth 认证→JSON 转换→结果处理，日志不存密钥）；如何评估任务完成质量 | hunt-baidu:4:22-26,35,66-70,85（T4 降级：html2text 站，正文 20-134 行） |
| 美团 | AI Agent 应用开发（智能客服、搜索增强、个人助理、商家工具） | 本科及以上，计算机相关专业；经验年限材料未写 | 精通 Python/Java + Web 后端开发；LangChain/LlamaIndex；RAG 系统完整开发；Function Calling 与多 Agent 协作 | 生活服务/O2O 领域经验；推荐系统或搜索经验 | 校招 25-40K × 15-16薪；社招 L7 30-55K × 15-16薪；社招 L8 45-75K × 15-16薪 | ReAct 与 Agent 架构；Function Calling 实现和优化；美团业务场景下的 Agent 方案；RAG 评估方法；计算机基础（网络/OS/数据库）+ 编码；Java 基础（Java 栈） | hunt-meituan:1:41,44-49,52,55-57,60-65 |
| 美团 | 大模型算法工程师（基座：数据建设、预训练、压缩、推理优化、Agent、MoE、Scaling Law、评估） | 硕士及以上，计算机/数学/统计；校招 985/211，博士优先 | 精通 Python/PyTorch；深入理解 Transformer 架构；预训练/微调/RLHF 经验；分布式训练与推理优化；推荐/搜索/NLP 背景优先 | 顶会论文；推荐系统/搜索/NLP 经验 | 校招 30-50K × 15-16薪 + 股票期权；社招 L7 35-60K × 15-16薪；社招 L8 50-80K × 15-16薪（已上市，股票可变现） | Transformer 各组件原理（RoPE/GQA/SwiGLU）、Scaling Laws 与涌现、解码策略（Greedy/Beam/Top-K/Top-P）、分布式训练策略、算法 Medium + 系统设计、项目与业务理解 | hunt-meituan:1:8,11-16,19-20,23-26,29-34 |
| 美团 | AI Agent 评测工程师（功能评测、用户体验与多场景测试、评测标准、数据分析） | 本科及以上 | 熟悉 Python + 自动化测试；了解 AI/大模型基本原理；数据分析（SQL/Excel/Python）；测试框架 | AB 测试设计与分析；QA/测试开发经验；文档与沟通 | 校招 20-35K × 15-16薪；社招 L6-L7 25-50K × 15-16薪 | 评测方案设计（覆盖率、边界 case）；指标异常排查；Agent 基本概念；本地生活客服 Agent 怎么设计并对接订单/退款/配送/优惠券系统；Agent 与运筹优化的边界；效果诊断框架 DICE；Token 成本控制 | hunt-meituan:1:72,75-80,83,86-87,90-94；hunt-meituan:2:5,11,23,27,29 |
| 快手 | AI Agent 开发工程师（Agent 架构、工具调用框架、多 Agent 协作、记忆管理） | 本科及以上，计算机相关；社招更看重项目经验，学历要求相对灵活 | 精通 Python（异步编程 + 系统设计）；LangChain/LlamaIndex/LangGraph；设计模式 ReAct、Plan-and-Execute、Multi-Agent；Function Calling/Tool Use 实践；向量数据库 Milvus/Pinecone/Qdrant | Agent 评估体系设计经验；大模型应用部署 vLLM/TGI | 校招 25-45K × 15-16薪；社招 35-70K × 15-16薪 | Agent 系统架构设计（记忆、规划、工具调用）；长期记忆实现方案；多轮对话中 Attention 的局限性及解决方案；结合快手业务的 Agent 场景设计；算法题 + 系统设计 | hunt-kuaishou:1:39-48,51-52,55-56,59-63 |
| 快手 | 大模型算法工程师（预训练、微调、推理加速、多模态融合，结合推荐/搜索/广告/AIGC） | 硕士及以上，计算机/人工智能/数学；校招 985/211 优先 | 精通 Python + PyTorch/TensorFlow；Transformer 变体与主流开源模型（LLaMA/Qwen/DeepSeek）；微调 LoRA/SFT/RLHF/DPO + 训练推理优化；RAG 设计与向量库 | 推荐系统或搜索领域经验；大规模分布式训练经验；顶会（ACL/EMNLP/NeurIPS/ICML） | 校招 30-50K（硕士）/40-60K（博士）× 15-16薪；社招 40-80K × 15-16薪；部分岗位有股票期权 | RAG 设计与优化（评估方法、召回优化）；微调实践（LoRA 参数选择、数据构建、训练 trick）；推荐与 LLM 结合；算法 Medium（DP 与数据结构为主）；项目深挖「为什么这么做、效果如何、还能怎么优化」 | hunt-kuaishou:1:5,8,11-16,19-20,23-25,28-32 |
| 快手 | 大模型应用开发工程师（智能客服、内容生成、创作助手，端到端上线） | 本科及以上 | 精通 Python + Web 后端（FastAPI/Flask）；完整 RAG 开发经验；大模型 API 与 Prompt Engineering；部署 vLLM/TGI 与推理优化；微调 LoRA/SFT + 评估方法；工程能力与代码规范 | 材料在加分项处未单列 | 校招 20-40K × 15-16薪；社招 30-60K × 15-16薪 | 材料未单列该岗位面经（同材料岗位一/二的面试侧重点可参考） | hunt-kuaishou:1:70,73-78,81,84-85 |
| 小红书 | AI Agent 工程师（智能体系统与上下文工程） | 3 年以上后端/AI 工程经验 | Java/Go/Python 至少一门 + 扎实算法与数据结构；LangChain/LangGraph/SpringAI；RAG/工具调用/任务拆分优先；可运行 Agent 五件事：意图识别、任务分解、规划执行、工具调用、记忆管理、失败恢复；Runtime：会话/任务状态机、并发队列、超时重试、权限审计、降级回滚 | 可靠性、可观测性、成本优化；Agent 评估体系构建 | —（未取到；:4 仅写「薪资面议」，无数字） | 21 题全程项目追问无八股：Multi-Agent 架构、协同机制、状态同步；Deep Research 多轮检索的停止条件与阈值怎么设；上下文怎么管理/共享哪些信息/状态数据存哪；模型切换策略与复杂度判断；内部员工用要不要这么复杂 | hunt-xiaohongshu:1:13,15,19,20,24,25；hunt-xiaohongshu:3:13,15,16,17,18,20,21,22,25,26,27,29,33 |
| 小红书 | 校招 Serverless / AI Agent（T4 降级：html2text 站，JD 正文仅 39-56 行） | 本科及以上；Java/Go/Python；大规模项目经验优先 | DeepResearch / PlanExecutor / Multi Agent / 通用 Agent；面向 Agent 的评估体系；K8S/Knative/Operator 优先 | 材料未单列 | 薪资面议；工作地北京/上海 | 平台 Multi-Agent 架构（Planner/Executor/Reviewer/Router）；通信三种：共享黑板、消息传递、编排器模式；「让世界适应 AI（结构化接口）而非模拟 UI」；演进路线 Prompt→工具调用+RAG→多智能体+动态 Context；vLLM PagedAttention + Continuous Batching | hunt-xiaohongshu:4:46,48,52,53,29,31；hunt-xiaohongshu:2:13,16,22,28,40,71 |
| 小红书 | 面经侧：Deep Research / 通用 Agent 产品化（Vibe-Coding 写 Skill、MCP） | —（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（未取到） | Vibe-Coding 写 Skill、MCP 成普遍要求；岗位普遍要 LangChain、RAG；「代替你发完全流程的 Agent」而不是模拟 UI 操作 | hunt-xiaohongshu:5:81；hunt-xiaohongshu:3:55,58,67（:5 为 T4 降级原始帖） |
| 华为 | 岗位二：AI Agent 研发 | 本科及以上；社招看项目与系统设计 | Python/Java/Go 至少一门 + 后端开发经验；熟悉 ReAct / Plan-and-Execute / Multi-Agent；GraphRAG；ModelEngine 优先；技术栈 MindSpore + PyTorch + 昇腾 NPU + ModelArts | ModelEngine 使用经验；昇腾生态经验 | 校招 14 级 25-35K × 16薪；社招 17 级 50-80K × 16薪 | 机试是基本门槛（ACM 风格 3 题 200 分）；必考文化认同与加班态度；流程 机试→测评→技术 2-3 轮→主管→HR；ReAct 详解 Thought→Action→Observation + 最大步数限制；KG+LLM 的 GraphRAG 多跳做故障诊断；Agent 评估（完成率/工具调用准确率/幻觉率/延迟）；工业质检场景设计（漏检率 < 0.1%）；LRU Cache（LC146） | hunt-huawei:1:40,47,48,50,54,58-60,62-67,104,109,111,114,121；hunt-huawei:3:117,124,142,160,237,305 |
| 华为 | 岗位一：大模型算法（盘古） | 硕士及以上，校招 985/211 定级 13-15 | PyTorch；LoRA；分布式训练；模型压缩 | 材料未单列（岗位共同特点：昇腾生态） | 13 级 20-30K × 16薪；社招 16-18 级 40-100K | 材料未单列该岗位逐题实录（同公司面经集中在 ReAct/GraphRAG/评估/代码题） | hunt-huawei:1:5,19,24-27,104-105；hunt-huawei:3:305 |
| 华为 | 岗位三：NLP 算法工程师（大模型方向） | 硕士及以上 | NLP 基础（分词、NER、文本分类、情感分析）；BERT/GPT 系列；SFT/RLHF；RAG 设计；LSTM/GRU 理论基础 | MindSpore 使用经验 | 校招 14 级 25-35K × 16薪；社招 16 级 35-55K × 16薪 | 深度学习基础（BatchNorm/LayerNorm/激活/反向传播）；LSTM/GRU 门控；涌现与 Scaling Laws；训练不稳定性处理；代码题偏基础（链表、树、排序）；TCP/UDP、HTTP1.1 vs HTTP2 多路复用 | hunt-huawei:1:71,77-82,85,88-89,92-96；hunt-huawei:3:275 |
| 华为 | 面经侧：昇腾/端侧与工具调用安全（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（未取到） | 端侧部署：INT4 量化/剪枝/蒸馏、端云协同、KV Cache 压缩；离线 Agent：端侧小模型 + FAISS lite + 工具子集 + 增量同步；个保法 + 等保：数据分级、RBAC 权限矩阵、全链路审计、Prompt 注入防护；工具调用安全审计：Policy Engine、三级审批、沙箱、熔断；Ascend Da Vinci Cube+Vector / CANN vs NVIDIA CUDA；鸿蒙分布式 Agent（软总线、原子化服务、ArkTS） | hunt-huawei:2:5,11,17,23,29,35 |
| 微软 | 企业级 Copilot Agent（**JD 空壳**：材料只有标题 + `> TODO: 补充岗位 JD`） | —（JD 空壳） | —（JD 空壳；仅面经线索：Orchestrator→Graph + Semantic Index + LLM、Azure AI Search 向量+关键词混合、Cosmos DB 存对话状态） | —（JD 空壳） | —（未取到；材料无薪资/职级） | 企业级 Copilot 与消费者 Agent 的架构差异；租户数据隔离（Tenant-Aware 上下文 / AD-SSO 权限 / SOC2 审计）；Graph 只读本人有权限数据、租户隔离索引带权限过滤、Zero Data Retention；OpenAPI vs 自定义 JSON Schema 的工具描述协议优劣；工具超 20 个按意图分组动态加载、参数描述带约束和示例；调用失败的错误恢复 RARF（识别错误类型→指数退避/改参数→fallback 工具→自然语言反馈） | hunt-microsoft:1:3；hunt-microsoft:2:5,9,21,23,27,29,33 |
| 微软 | 面经侧：Azure 技术栈选型（JD 未单列） | —（JD 空壳） | —（JD 空壳） | —（JD 空壳） | —（未取到） | Semantic Kernel vs LangChain 怎么选：.NET 生态选 SK、Python 选 LangChain；Azure 上建 Agent 的组件选型 | hunt-microsoft:1:3；hunt-microsoft:2:11,15 |
| OpenAI | Agent 训练与对齐（**JD 空壳**：材料只有标题 + `> TODO: 补充岗位 JD`） | —（JD 空壳） | —（JD 空壳；仅面经线索：RLHF/DPO、Constitutional AI） | —（JD 空壳） | —（未取到） | RLHF 在 Agent 训练与聊天模型中的应用差异（Agent 奖励=任务是否完成、延迟奖励要解 credit assignment、沙箱/offline RL）；Agent 对齐策略：Constitutional AI + DPO、系统层硬/软规则、Input/Output Filter + Action Validator | hunt-openai:1:3；hunt-openai:2:5,9,11,15 |
| OpenAI | 面经侧：推理模型选型与 Agent 评估（JD 未单列） | —（JD 空壳） | —（JD 空壳） | —（JD 空壳） | —（未取到） | o1/o3 推理模型在 Agent 场景的优劣与何时用（延迟高、token 5-10 倍、过度思考 → 模型路由：快模型分类、复杂转推理模型）；主流 Benchmark 与评估方法（SWE-Bench/WebArena/AgentBench/GAIA、过程评估、LLM-as-Judge 需校准、Red Team）；Function Calling 底层原理（SFT 结构化样本 + Constrained Decoding 保 JSON 合法；坑：参数幻觉、调用时机误判） | hunt-openai:1:3；hunt-openai:2:17,21,23,27,29,33 |
| 谷歌 | 搜索 / 多模态 LLM 应用（**JD 空壳**：材料只有标题 + `> TODO: 补充岗位 JD`） | —（JD 空壳） | —（JD 空壳；仅面经线索：Grounded Generation、Fact-Checking、置信度校准） | —（JD 空壳） | —（未取到） | Gemini 原生多模态 vs GPT-4V 先视觉编码再拼接；搜索 Agent 的可靠性：Grounded Generation + 引用、Fact-Checking、置信度校准 | hunt-google:1:3；hunt-google:2:5,17 |
| 谷歌 | 面经侧：基础设施与推理底座（JD 未单列） | —（JD 空壳） | —（JD 空壳） | —（JD 空壳） | —（未取到） | PB 级 ML Pipeline：Beam/Dataflow、Feature Store 防 train-serve skew；TPU/GPU 混合部署：prefill 走 TPU、decode 走 GPU，TPU v5e 便宜 30-40%；A2A vs MCP：Agent Card / Task Negotiation / Context Passing | hunt-google:1:3；hunt-google:2:11,23,29 |
| 蚂蚁集团 | 岗位二：AI Agent 平台工程师（支付宝助手、金融问答的底层 Agent 能力：编排引擎、工具注册中心、记忆管理、评估体系） | 本科及以上，计算机相关；社招更看重系统设计和项目经验 | 精通 Java/Python + 大型系统架构设计；LangChain/AutoGen；Function Calling/Tool Use 实践；了解金融场景安全合规要求 | 多 Agent 协作系统开发经验；平台化/PaaS 产品经验 | 社招 P6 35-65K × 16薪 + 股票；社招 P7 55-90K × 16薪 + 股票 | Agent 平台架构（模块划分、边界定义）；金融场景安全性保障；多 Agent 协作与冲突解决；系统性能与高可用；Java 系统设计题；交易不可逆 → Explicit Confirmation Loop；agentUniverse 内置 PEER 模式；记忆 LSC（Local/Summary/Critical Facts）；评测 golden set、LLM-as-Judge、影子模式 | hunt-antgroup:1:42,45-50,53-54,57-58,61-65；hunt-antgroup:2:9,15,27,33 |
| 蚂蚁集团 | 岗位一：大模型算法工程师（金融/安全/搜索场景：预训练、SFT/RLHF 对齐、推理加速） | 硕士及以上，计算机/数学/统计；校招 P5 起步，社招 P6-P7 | 精通 Python/PyTorch；深入 Transformer；LoRA/SFT/RLHF/DPO（能写数学公式）；分布式训练 DeepSpeed/Megatron-LM；推理优化 vLLM/TGI；RAG 与重排序 | MoE 经验；金融 NLP/反洗钱/风控经验；顶会（NeurIPS/ICML/ACL/AAAI） | 校招 P5 30-50K × 16薪 + 股票；社招 P6 40-70K × 16薪；社招 P7 60-100K × 16薪 | 理论深度：LoRA 原理（A/B 初始化）、DPO loss 公式推导、MoE 路由机制；项目要有「亮点」和创新点；推理优化 PagedAttention、KV Cache 压缩；LeetCode Medium-Hard | hunt-antgroup:1:8,11-17,20-22,25-28,31-35 |
| 蚂蚁集团 | 岗位三：大模型推理优化工程师（量化、KV Cache、推理框架、GPU 算子） | 硕士及以上，计算机/电子相关 | 精通 C++/CUDA + GPU 编程；vLLM/TGI/TensorRT-LLM；量化 GPTQ/AWQ/SmoothQuant；FlashAttention/PagedAttention | 分布式推理系统开发经验 | 社招 P6 45-80K × 16薪 + 股票；社招 P7 70-120K × 16薪（推理优化方向人才稀缺，薪资溢价高） | GPU 架构与 CUDA 编程；推理优化的具体经验与数据；FlashAttention/PagedAttention 原理；内存管理与性能分析；手写算子代码 | hunt-antgroup:1:72,75-79,82,85-87,90-94 |
| 蚂蚁集团 | 面经侧：金融级 Agent 的确认与评测（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（JD 未单列） | —（未取到） | 交易不可逆场景必须显式确认环；PEER 模式怎么落到编排；记忆分层 LSC；评测三件套（golden set / LLM-as-Judge / 影子模式） | hunt-antgroup:2:9,15,27,33 |

## 横向规律（只写读出来的，每条带出处）

1. **语言是硬门槛，不是加分项**：几乎每家都要求 Python + 至少一门后端/编译型语言（阿里 `hunt-alibaba:1:14-15`、字节 `hunt-bytedance:1:13`、美团 `hunt-meituan:1:44`、快手 `hunt-kuaishou:1:42` 与 `:73`、小红书 `hunt-xiaohongshu:1:13`、华为 `hunt-huawei:1:40`、蚂蚁 `hunt-antgroup:1:45`）。后端背景在这个方向是**入场券**，不是差异化。
2. **Agent 四件套是共同骨架**：Reasoning / Planning / Memory / Tool Use 在阿里（`hunt-alibaba:1:25`）、字节（`hunt-bytedance:1:23-24`）、快手（`hunt-kuaishou:1:39,44`）、美团（`hunt-meituan:1:47`）、华为（`hunt-huawei:1:47`）都点名。真正的分水岭是**有没有「评估系统」**：字节 JD 直接把它列为核心项（`hunt-bytedance:1:23`），快手把它放进加分项（`hunt-kuaishou:1:47`），蚂蚁把它写进平台岗位职责（`hunt-antgroup:1:42`）。
3. **协议层是 2026 的新热点，但深浅不同**：阿里 JD 点名 MCP / A2A / ANP 三件套（`hunt-alibaba:1:27`），字节只要求「工具开发（MCP 及其他工具协议）」（`hunt-bytedance:1:24`），而字节面经已经把「A2A 与 MCP 区别」当新热点问（`hunt-bytedance:3:22`）。只会说「我知道 MCP」会被追问到 Host/Client/Server 与 stdio+SSE 传输（`hunt-general:3:15`）。
4. **学历门槛分两档**：硕士档 —— 腾讯「硕士及以上（门槛普遍偏高）」（`hunt-tencent:1:13`）、美团算法岗（`hunt-meituan:1:19`）、快手算法岗（`hunt-kuaishou:1:19`）、蚂蚁算法与推理岗（`hunt-antgroup:1:20,82`）、华为 NLP 岗（`hunt-huawei:1:85`）；本科档 —— 字节（`hunt-bytedance:1:10`）、阿里（`hunt-alibaba:1:11`）、美团 Agent 应用与评测岗（`hunt-meituan:1:52,83`）、快手 Agent 与应用岗（`hunt-kuaishou:1:51`）、蚂蚁平台岗（`hunt-antgroup:1:53`）、小红书校招岗（`hunt-xiaohongshu:4:52`）。**应用/平台岗普遍本科可投，算法/推理岗普遍卡硕士**。
5. **薪资能对上的四家**（单位均为 ×15-16薪 或 ×16薪，逐字抄）：美团 Agent 应用 校招 25-40K / L7 30-55K / L8 45-75K（`hunt-meituan:1:55-57`）；快手 Agent 开发 校招 25-45K / 社招 35-70K（`hunt-kuaishou:1:55-56`）；蚂蚁平台岗 P6 35-65K / P7 55-90K、推理优化岗 P6 45-80K / P7 70-120K（`hunt-antgroup:1:57-58,85-86`）；华为 Agent 研发 校招 14 级 25-35K / 社招 17 级 50-80K（`hunt-huawei:1:58-60`）。其余各家本矩阵一律留空。
6. **面试风格差异极大，备考要分厂**：百度理论追到数学公式级、手写 Tokenizer/Attention（`hunt-baidu:3:313-317`）；华为压力面 + 每轮代码题 + 文化面（`hunt-huawei:3:305`）；小红书全程项目追问、几乎无八股（`hunt-xiaohongshu:3:33`）；阿里重项目拷打、可能现场 vibe coding（`hunt-alibaba:2:4`）；字节一面 16 题覆盖全链路、须现场演示项目并问 AI 贡献代码占比（`hunt-bytedance:3:84-87`）；美团校招先过 AI 视频面试再 2-3 轮技术（`hunt-meituan:1:107,116-121`）。
7. **后端八股回潮得很直白**：腾讯问百万 DAU 分层 + 缓存 + 熔断（`hunt-tencent:2:29,33`），阿里问「100 台服务器热点数据同时过期」（`hunt-alibaba:3:47`），美团明确列「计算机基础（网络/OS/数据库）+ 编码」（`hunt-meituan:1:64`），华为问 TCP/UDP 与 HTTP1.1 vs HTTP2（`hunt-huawei:3:275`），字节注明「计算机基础（仍然会考）」（`hunt-bytedance:2:114`）。转型背景的人最容易在这里翻车。

## 缺口与降级清单（读到的 / 没读到的分开）

**上游缺失（不影响 12 家覆盖，但要知情）**

- `part-05.csv`、`part-08.csv` 两份上游产物未到达（T-05、T-08 失败）。其中**美团整块**没有被任何上游分块覆盖：本矩阵由我直读 `hunt-meituan`（清单，2 份材料均 T3 direct 无降级）、`hunt-meituan:1`（122 行岗位要求，3 个岗位）、`hunt-meituan:2`（34 行面试题，5 道系统设计问答）补齐，行号全部落在这两份材料的可见行内。
- `part-08` 的归属公司无法从索引判断；12 家现已全部有行，但若 `part-08` 原本覆盖某家公司的 JD 细节，那一处的证据强度可能弱于原本应有的水平。

**JD 空壳（材料只有标题 + `> TODO: 补充岗位 JD`，无要求可引）**

- 谷歌 `hunt-google:1:3`、OpenAI `hunt-openai:1:3`、微软 `hunt-microsoft:1:3`。这三家的 4 列 JD 信息一律写「—（JD 空壳）」，只用面经材料 `hunt-google:2` / `hunt-openai:2` / `hunt-microsoft:2` 填「面经/面试考点」列，**没有拿别家 JD 顶替**。

**抓取失败（清单具名记录，非本矩阵漏读）**

- `careers.aliyun.com` + 3 篇 nowcoder 失败（`hunt-alibaba:18-21`）→ 阿里 JD 只有 `hunt-alibaba:1` 一份，薪资/职级列留空。
- `careers.tencent.com` 无后端可读（`hunt-tencent:17`）→ 腾讯 JD 只有社区 T3 二手转述，薪资/职级列留空。
- `jobs.bytedance.com` 取不到（`hunt-bytedance` 清单）→ 字节薪资/职级列留空。

**薪资/职级未取到汇总**

- 无任何数字：阿里巴巴、腾讯、字节跳动、微软 / OpenAI / 谷歌（JD 空壳）。
- 只写「薪资面议」：小红书（`hunt-xiaohongshu:4:29`）。
- 只写「顶尖人才薪资上不封顶」：百度（`hunt-baidu:1:27`）。
- 有具体档位：美团、快手、蚂蚁集团、华为（见上文第 5 条）。

**T4 降级来源（只当线索，已在行内标注）**

- `hunt-baidu:4`（html2text，正文 20-134 行）、`hunt-bytedance:4`（牛客帖子页，85/96 两行才是真题）、`hunt-xiaohongshu:4` / `:5` / `:6`（html2text 聚合页，导航垃圾占多半行数）。凡引用这几份的行，在「岗位方向」或「出处」列都已写明 `T4 降级`。
- 另注：`hunt-xiaohongshu:3` 与 `hunt-xiaohongshu:5` 是**同一场**「小红书 Ai agent 算法一面」21 题的两个版本，去重时以 `:3` 为准，本矩阵没有重复计数。

## 附：项目类来源的用法（不算公司行，供后续 roadmap / system-design 引用）

- `hunt-projects`（5 份材料：RAG / 多 Agent / 生产级 Agent / ReAct / 智能文档问答）是**项目实战素材**，不是公司 JD，因此不占矩阵行。其中 `hunt-projects` 清单自报有一处缺口：「jaeger:4317 no backend could read」。
- 可直接引用作面试项目答辩的锚点：RAG 混合检索召回 +30%、Reranking 让 Top-5 从 72%→89%（`hunt-projects:1:8,10`）；父子文档索引 512/2048（`hunt-projects:1:192`）；LangGraph Supervisor 多 Agent + `iteration`/`cost_limit` 防跑飞（`hunt-projects:2:5,119`）；生产级 Agent 的 FallbackChain 与熔断（`hunt-projects:3:1308-1316`）、工具注册中心权限 readonly/normal/admin（`hunt-projects:3:1252`）、成本限额 $0.50/$10/$500（`hunt-projects:3:1254`）。
- 反面提醒：`hunt-general:2` 已把 MCP（纵向 Agent↔工具）与 A2A（横向 Agent↔Agent）的定位讲清（`hunt-general:2:219-235`），项目里若把两者混着说，很容易在追问时崩。
