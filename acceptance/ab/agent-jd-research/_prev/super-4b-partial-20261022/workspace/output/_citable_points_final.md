# 项目二：多 Agent 协作系统（hunt-projects:2)

**一句话描述**：基于 LangGraph Supervisor 模式的多 Agent 系统，由调度 Agent 协调研究/代码/写作三个专业 Agent 完成复杂任务。

**技术亮点**：
- Supervisor 路由架构，动态决策任务分发，支持多轮协作
- 有状态图，支持条件路由、循环、断点
- Human-in-the-loop 机制，关键决策需人工确认
- 结构化 State 设计，Agent 间通过共享状态通信
- 完善的错误处理、超时控制和成本上限
- 支持流式输出和执行过程可视化

## 项目亮点总结
| 维度 | 内容 |
|------|------|
| 架构 | LangGraph Supervisor 模式，有状态图 + 条件路由 |
| Agent 设计 | 3 个专业 Agent + 共享 State 通信 |
| 人工介入 | interrupt_before 实现 Human-in-the-loop |
| 健壮性 | 三层错误处理 + 迭代上限 + 成本上限 |
| 可观测 | LangSmith Tracing + 结构化日志 + 可视化回放 |
| 成本 | 模型分级 + 实时追踪 + 上限控制，平均 $0.15/任务 |

---

# 项目三：生产级 Agent 应用（hunt-projects:3)

**一句话描述**：面向企业的生产级 AI Agent，具备工具调用、长短期记忆、安全防护 (Guardrails)、可观测性 (Tracing) 和完善的运维体系。

## 项目亮点总结
| 维度 | 内容 |
|------|------|
| 安全防护 | 三层 Guardrails（输入/沙箱/输出），Prompt Injection 检测准确率 95% |
| 记忆系统 | 短期滑动窗口 + 长期向量存储，自动摘要压缩 |
| 可靠性 | 四级 LLM 降级 + 熔断器，两次 OpenAI 故障期间可用性 99.5% |
| 可观测 | OpenTelemetry Tracing + Prometheus Metrics + ELK Logs |
| 成本控制 | 三层限额 + 模型自动选择，API 成本降低 60% |
| 部署 | Docker + K8s + Istio 灰度发布，4 步渐进放量 |
| 工具安全 | 权限分级 + 参数校验 + 沙箱隔离 + 人工审批 |