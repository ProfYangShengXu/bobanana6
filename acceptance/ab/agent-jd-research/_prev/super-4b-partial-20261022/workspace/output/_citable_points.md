# 可引用要点索引（来源：hunt-projects:2 与 hunt-projects:3）

hunt-projects:2: 1: 多 Agent 协作系统，基于 LangGraph Supervisor 模式
hunt-projects:2: 5: 由调度 Agent 协调研究、代码、写作三个专业 Agent 协作
hunt-projects:2: 8: Supervisor 路由架构，动态决策任务分发，支持多轮协作
hunt-projects:2: 9: 有状态图，支持条件路由、循环、断点
hunt-projects:2: 10: Human-in-the-loop 机制，关键决策需人工确认
hunt-projects:2: 11: 结构化 State 设计，Agent 间通过共享状态通信
hunt-projects:2: 12: 完善的错误处理、超时控制和成本上限
hunt-projects:2: 835: LangGraph Supervisor 模式，有状态图 + 条件路由
hunt-projects:2: 836: 3 个专业 Agent + 共享 State 通信
hunt-projects:2: 837: interrupt_before 实现 Human-in-the-loop
hunt-projects:2: 838: 三层错误处理 + 迭代上限 + 成本上限
hunt-projects:2: 839: LangSmith Tracing + 结构化日志 + 可视化回放
hunt-projects:2: 840: 模型分级 + 实时追踪 + 上限控制，平均 $0.15/任务

hunt-projects:3: 1: 面向企业的生产级 AI Agent 应用
hunt-projects:3: 5: 具备工具调用、长短期记忆、安全防护、可观测性和运维体系
hunt-projects:3: 8: 完整的安全防护链路：输入过滤 → 沙箱执行 → 输出过滤
hunt-projects:3: 9: Guardrails 机制防止 prompt injection、敏感信息泄露、有害内容生成
hunt-projects:3: 10: 短期记忆（对话窗口）+ 长期记忆（向量存储）双层记忆系统
hunt-projects:3: 11: OpenTelemetry + LangSmith 全链路 Tracing
hunt-projects:3: 12: 优雅降级策略：LLM 不可用时自动回退
hunt-projects:3: 835: 安全防护 | 三层 Guardrails（输入/沙箱/输出），Prompt Injection 检测准确率 95%
hunt-projects:3: 836: 记忆系统 | 短期滑动窗口 + 长期向量存储，自动摘要压缩
hunt-projects:3: 837: 可靠性 | 四级 LLM 降级 + 熔断器，两次 OpenAI 故障期间可用性 99.5%
hunt-projects:3: 838: 可观测 | OpenTelemetry Tracing + Prometheus Metrics + ELK Logs
hunt-projects:3: 839: 成本控制 | 三层限额 + 模型自动选择，API 成本降低 60%
hunt-projects:3: 840: 工具安全 | 权限分级 + 参数校验 + 沙箱隔离 + 人工审批