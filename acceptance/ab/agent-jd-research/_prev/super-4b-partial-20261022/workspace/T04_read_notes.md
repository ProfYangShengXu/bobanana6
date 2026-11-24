# T-04 数据读取结果汇总

## 读取来源（6 个）
1. hunt-bytedance:4 (line 33-48): 31 题 | 字节一面
2. hunt-bytedance:5 (line 33-48): 30 题 | 字节二面
3. hunt-general (all 16 lines): 检索清单
4. hunt-general:1 (all 96 lines): Agent 系统设计面试题
5. hunt-general:2 (all 286 lines): AI Agent 面试核心概念详解（18 题）
6. hunt-general:3 (lines 1-42): 2025 高频面试新题

## 字节面经核心题目

### 一面 16 题（hunt-bytedance:4, line ~33-48）
1. 多模态大模型的具体结构
2. 多模态用户信息存储和使用
3. Agent 项目背景
4. RAG 系统流程
5. LoRA 原理与 QLoRA 显存优化
6. Agent 项目实现细节
7. AI 辅助开发实践
8. Agent 预期与效果评估
9. AI 代码贡献占比
10. 多模态知识检索
11. RAG+MCP 构建方案
12. A2A 与 MCP 区别
13. 项目困难与解决
14. 长上下文处理
15. 项目架构选型
16. Agent 开发框架

### 二面 16 题（hunt-bytedance:5, line ~33-48）
1. 项目拷打
2. 多模态大模型理解
3. Agent skills
4. 大模型记忆机制加强
5. 多 Agent 执行策略设计
6. SSE 局限性
7. LoRA 效果优化
8. RAG 动态知识更新
9. 大模型项目问题
10. LoRA 缺点与改进
11. 复杂任务评估方法
12. 多轮对话方案
13. RAG 评估方案
14. 市面 Agent 产品
15. AI 大模型介绍
16. MCP 与 Function Calling

## General 核心概念题（hunt-general:2, 18 题）

### Q1-Q8: 基础概念
1. AI Agent 定义（自主感知、决策、执行、迭代）vs 传统 AI
2. Agent 核心组件（感知、规划、记忆、工具、行动）
3. ReAct 框架：Reasoning+Acting 交替迭代
4. Agent 记忆系统设计（短期 Context + 长期 Vector DB）
5. RAG 完整流程（离线：收集→预处理→分块→Embedding→向量库；在线：查询→检索→重排序）
6. Chunk 大小确定原则（30-800 词，保持语义完整性）
7. 向量召回不准：混合检索 + 重排序 + 查询改写
8. RAG vs 微调：新领域知识→RAG；长期逻辑→微调；小样本→微调

### Q9-Q18: 进阶概念
9. Lost in the Middle：关键信息放开头/结尾
10. LoRA 原理 & QLoRA 4bit 量化
11. LoRA 效果优化：调秩/增加步数/混合微调
12. RLHF 三阶段：RLAIF→PPO→奖励建模
13. DPO vs RLHF：DPO 不用奖励模型，更简单
14. DeepSeek GRPO：去掉 Critic，用组内相对奖励
15. MCP（工具协议）vs A2A（Agent 间通信）
16. 高并发 Agent 设计：限流、批量、异步、熔断
17. LLM 成本控制：缓存/批处理/小模型替代/动态路由
18. 幻觉解决方案：RAG 依据+Prompt 约束 +Self-Consistency+Citation+后处理 + 温度调低 (0.1-0.3)

## General 系统设计题（hunt-general:1, 15 题）

1. 自主客服 Agent（升级边界、知识检索、状态管理、合规性）
2. 多 Agent 代码开发团队（GitHub Squad: PM+Frontend+Backend+QA）
3. Agent 知识更新（增量更新、过时效处理、冲突解决）
4. AI 代码迁移（Python→TypeScript 迁移）
5. Agent A/B 测试（Prompt/模型/工具对比、统计显著性）
6. 营销会场秒杀系统设计
7. ~~Redis 分布式锁~~、**MySQL 索引设计**、**八股文**

## General 高频新题（hunt-general:3, 4 题）

1. **Context Engineering** 与 Prompt Engineering 本质区别
   - 范围：Context 是动态组装，Prompt 是静态模板
   - Context 每次请求根据用户需求动态变化

2. **MCP 协议架构**
   - Host：宿主应用（如 Claude Desktop）
   - Client：运行在 Host 中的 MCP 客户端
   - Server：暴露能力的服务端（提供 Tools、Prompts、Resources）

3. **Agent Harness 设计**
   - 状态管理三要素：
     1. Conversation State（对话状态）
     2. Task State（任务执行进度）
     3. World State（世界状态快照）
   - Loop Control：迭代限制、超时、失败条件
   - Context Decay：长对话中早期信息压缩（Full→Summary→Key Facts→遗忘）
   - Checkpoint & Recovery：定期保存快照、异常恢复

4. **跨模型兼容 Agent**
   - 问题：同一架构/Prompt 在不同模型输出风格差异
   - 核心：统一 Prompt 设计 + 后处理标准化

## 统计汇总

```
┌────────────────────────────┬──────────┐
│ 数据来源                    │ 问题数量 │
├────────────────────────────┼──────────┤
│ hunt-bytedance:4/5（一面）     │    16 题  │
│ hunt-bytedance:5（二面）       │    16 题  │
│ General 核心概念题（Q1-Q18）   │    18 题  │
│ General 高频新题              │     4 题  │
│ Agent 系统设计题              │    15 题  │
└────────────────────────────┴──────────┘

总计：从 5 个验证来源获取 65+ 道可引用面试题
```

## 产物文件

1. **byt_interview_points.txt** - 字节面经引用点（35 行）
2. **general_interview_points.txt** - General 核心概念 18 题完整解答
3. **high_freq_new_questions.txt** - 高频新题 4 题完整解答
4. **T04_read_notes.md** - 本文汇总文档
5. **T04_summary.md** - 任务完成总结