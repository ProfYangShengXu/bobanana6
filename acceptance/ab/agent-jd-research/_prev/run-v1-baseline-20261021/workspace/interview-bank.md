# 大厂 AI Agent 岗 / LLM 应用岗 面试题库（30 题）

**数据来源**：`hunt-interview:1`（牛客网）, `hunt-interview:2-7`（卡码笔记等）

## Agent 架构与多 Agent 协作

1. | 多 Agent 框架与调度：你使用 LangChain/LangGraph 实现过一个多 Agent 协作系统吗？如何设计的？
      考察点：LangGraph 状态机 vs 普通流程，agent 状态管理，主从结构
2. | A2A（Agent-to-Agent）协议与 Model Context Protocol 的核心区别是什么？
      考察点：Agent 通信协议对比，工具生态扩展能力
3. | 主从 Agent 架构中，主 Agent 如何有效引导从 Agent 完成复杂任务？
      考察点：主从协作模式，任务分解，失败处理
4. | ReAct 模式与传统 Workflow 的实现差异与适用场景？
      考察点：ReAct 推理流程，Workflow 编排，决策模型
5. | 多 Agent 系统如何保证执行的可观测性和故障隔离？
      考察点：Agent Reliability，可观测性设计

## 工具与协议（Function Calling / MCP / Skill）

6. | Function Calling 的 Schema 设计原则是什么？如何避免工具调用幻觉？
      考察点：Schema 设计，参数校验，反幻觉技巧
7. | 什么是 Model Context Protocol (MCP)? 解决了什么问题？
      考察点：MCP 核心概念，Agent 扩展性方案
8. | Skill 与 Model Context Protocol（MCP）的区别是什么？
      考察点：Skill 作为任务方法论，MCP 作为工具生态
9. | Agent 如何设计安全边界，避免权限越界（如误删数据）？
      考察点：权限控制，Human in the Loop，安全设计
10. | 自定义 Tool 的标准编写流程和最佳实践？
      考察点：Tool 注册、调用、Schema 验证

## 上下文工程与记忆（长会话、压缩、长期记忆）

11. | Agent 的上下文漂移如何解决？有哪些压缩策略？
      考察点：上下文管理，压缩算法，漂移治理
12. | 长会话的记忆机制：用户偏好/历史如何存储与检索？
      考察点：Memory 设计，VectorDB 查询，压缩存储
13. | 如何防止上下文污染？对话过程中的关键信息如何提取？
      考察点：上下文压缩，关键信息抽取，污染检测
14. | 长期记忆与短期会话记忆如何平衡存储成本？
      考察点：记忆存储策略，成本权衡
15. | 用户偏好/历史如何持久化？插入时机与检索时机？
      考察点：记忆生命周期，读写策略

## RAG（检索、改写、混合检索、RRF、rerank、评测）

16. | 混合检索（向量 + 关键词）的 RRF 原理是什么？
      考察点：RRF 重排序公式，混合检索优化
17. | 如何评估一个 RAG 系统的 Recall@K？需要哪些指标？
      考察点：RAG 评估指标，Ground Truth 构造
18. | RAG 中的 Rerank 作用是什么？何时使用？
      考察点：Rerank 过滤原理，检索质量优化
19. | 长文档（100K+ token）的 RAG 如何处理？分块策略？
      考察点：长上下文 RAG，分块优化
20. | 小样本 Prompt + RAG 的组合方案？
      考察点：Prompt 增强，检索效率，准确率

## 模型层（微调/SFT、推理优化、幻觉治理、评估）

21. | LoRA 和 QLoRA 的原理及显存优化技巧？
      考察点：LoRA 微调机制，量化策略
22. | 如何减少模型的幻觉？有哪些技术手段？
      考察点：幻觉治理，证据链输出
23. | SFT 的数据构造技巧？标注规范？
      考察点：SFT 数据流程，样本质量
24. | DeepSeek R1 的推理方法论是什么？CoT 与 ToT 的区别？
      考察点：推理模型，思维链技巧
25. | 幻觉治理的核心手段：检索增强 vs 微调 vs Prompt？
      考察点：幻觉来源，治理方案对比

## 工程与 AI Coding（框架对比、harness、测试与覆盖率）

26. | 如何给 Agent 写评测 Harness？覆盖率如何提升？
      考察点：Harness 设计，测试覆盖，SUT 自动化
27. | 如何保证 Agent 生成的代码能跑通？测试策略？
      考察点：Agent 可执行性验证，代码测试
28. | Agent 单元测试的覆盖率如何定义？
      考察点：测试覆盖率指标，断言覆盖率
29. | Agent 监控：GPU 显存、请求耗时、Token 使用量的监控指标？
      考察点：Agent 可观测性，成本监控
30. | 多 Agent 任务如何划分，如何保证分布式执行的有效性？
      考察点：任务拆分，分布式容错

---
**说明**：以上 30 道题目覆盖 6 大类主题，每类 5 题，可直接用于面试准备或模拟面试。