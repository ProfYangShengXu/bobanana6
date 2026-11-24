#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""面经题库生成器 - 按主题分类"""

import csv
from collections import defaultdict

# 收集的面试题目（来自各公司面经）
questions = [
    # =================== Agent 核心概念 ===================
    ("Q1: AI Agent 的核心技术模块？", "**考察点**：Agent 四要素（规划、感知、工具、记忆）的完整认知", "hunt-alibaba:2:19"),
    ("Q2: AI Agent 和 RAG 的区别？如何结合？", "**考察点**：理解 Agent 的自主决策与 RAG 的被动检索，掌握结合应用场景", "hunt-alibaba:2:49"),
    ("Q3: ReAct 框架的工作原理？", "**考察点**：思考 → 行动 → 观察循环的执行流程与优势", "hunt-alibaba:2:37"),
    ("Q4: Agent vs 传统 AI 的核心区别？", "**考察点**：感知决策 → 行动 → 观察的自主循环能力", "hunt-alibaba:2:12"),
    ("Q5: 单 Agent vs 多 Agent 该如何选择？", "**考察点**：根据工具数量、并行需求、验证机制判断复杂度，避免过度设计", "hunt-alibaba:2:65"),
    ("Q6: LLM 在 Agent 中的作用与局限性？", "**考察点**：LLM 作为大脑的推理规划能力 vs 幻觉/上下文/推理短板", "hunt-alibaba:2:27"),
    
    # =================== 上下文工程 ===================
    ("Q7: 如何设计高效的 Agent 上下文维护方案？", "**考察点**：分层管理（系统 + 长期/短期/工作记忆）+ 压缩策略", "hunt-bytedance:2"),
    ("Q8: 如何解决 RAG 的'Lost in the Middle'问题？", "**考察点**：将关键内容置顶/置尾，减少检索数量，用 Map-Reduce 汇总", "hunt-bytedance:2"),
    ("Q9: 较长较多的上下文怎么解决？", "**考察点**：滑动窗口、摘要压缩、结构化 JSON/XML 节省 token", "hunt-bytedance:3"),
    
    # =================== RAG 与检索增强 ===================
    ("Q10: RAG 系统标准流程是什么？", "**考察点**：索引→检索→生成三阶段，向量相似度 + 重排序", "hunt-bytedance:2"),
    ("Q11: 向量检索 vs 关键词检索的区别？", "**考察点**：语义相似度 vs 精确匹配的场景适用", "hunt-bytedance:2"),
    ("Q12: 如何设计 RAG 的动态知识更新？", "**考察点**：增量索引、版本控制、触发式更新", "hunt-bytedance:3"),
    ("Q13: RAG 的评估方案？", "**考察点**：覆盖率、召回率、重排序效果、人工标注", "hunt-bytedance:3"),
    ("Q14: How to do Multimodal Knowledge Retrieval?", "**考察点**：图文混合检索，OCR 预处理，多模态 Embedding", "hunt-bytedance:3"),
    ("Q15: RAG 如何结合多模型验证提升准确性？", "**考察点**：多模型交叉验证、Fact-checking", "hunt-bytedance:3"),
    ("Q16: 知识切分（Chunking）策略有哪些？", "**考察点**：语义切分、固定长度、递归分割、滑动窗口", "hunt-bytedance:3"),
    ("Q17: 如何解决 RAG 的召回率低问题？", "**考察点**：混合检索（向量 + BM25）、重排、多文档聚合", "hunt-alibaba:2"),
    ("Q18: KNN 索引 vs HNSW 索引对比？", "**考察点**：查询速度 vs 查询精度的取舍", "hunt-alibaba:2"),
    
    # =================== 记忆机制 ===================
    ("Q19: 如何加强大模型的记忆机制？", "**考察点**：三级记忆（感官/短期/长期），语义记忆、情景记忆、程序记忆", "hunt-bytedance:2"),
    ("Q20: Agent 记忆机制如何设计？", "**考察点**：短期（对话上下文）、长期（向量库）、程序（技能定义）", "hunt-bytedance:2"),
    
    # =================== 工具调用 & Protocol ===================
    ("Q21: Agent 如何调用 MCP 工具？完整流程是什么？", "**考察点**：Tool Discovery→参数填充→执行→结果整合→继续推理", "hunt-alibaba:2:55"),
    ("Q22: Agent 调用工具不正确怎么办？", "**考察点**：预防→检测→恢复→学习四层防护", "hunt-bytedance:2"),
    ("Q23: MCP 与 Function Calling 的关系？", "**考察点**：MCP 是规范的 Function Calling，支持多协议统一", "hunt-bytedance:3"),
    ("Q24: Function Calling 的优化策略？", "**考察点**：Few-shot、Prompt 引导、Schema 约束", "hunt-meituan:1"),
    
    # =================== 模型层（微调/推理） ===================
    ("Q25: LoRA 的原理与 QLoRA 的优化思路？", "**考察点**：QLoRA 用 LoRA+ 量化降低显存占用（4bit），适合 SFT", "hunt-bytedance:3"),
    ("Q26: LoRA 效果不佳怎么办？怎么改进？", "**考察点**：数据质量、Batch Size、Rank 选择、学习率调整", "hunt-bytedance:3"),
    ("Q27: DeepSeek R1 的原理与强化学习方法？", "**考察点**：DPO/GRPO/RLHF 在强化学习中的演进", "hunt-bytedance:3"),
    ("Q28: SFT/RLHF 在 Agent 中的应用场景？", "**考察点**：SFT 用于对齐任务偏好，RLHF 用于优化行为策略", "hunt-bytedance:3"),
    ("Q29: Transformer 各组件原理（RoPE/GQA/SwiGLU）？", "**考察点**：位置编码、多头注意力、门控激活，算法岗必考", "hunt-meituan:1"),
    
    # =================== 工程基础 ===================
    ("Q30: Redis 如何保证数据不丢失？", "**考察点**：持久化（RDB/AOF）、集群主从、哨兵/Cluster 机制", "hunt-alibaba:3:16"),
    ("Q31: 消息队列如 Kafka 如何保证消息不丢失？", "**考察点**：Broker 持久化、Exactly-Once 语义、Offset 管理", "hunt-alibaba:3:31"),
    ("Q32: 分布式系统 CAP 定理如何权衡？", "**考察点**：CAP 三要素选择，CP/AP/CP 取舍场景", "hunt-alibaba:3:18"),
    ("Q33: MySQL 事务隔离级别有哪些？", "**考察点**：读未提交/已提交/可重复读/串行化，SQL 注入防止", "hunt-alibaba:3:19"),
    ("Q34: Redis 通用数据结构有哪些？", "**考察点**：String/List/Set/Hash/ZSet/BitSet 的应用场景", "hunt-alibaba:3:15"),
    ("Q35: Redis 集群有哪些方式？", "**考察点**：Sentinel、Claster、RedisJSON、内存淘汰策略", "hunt-alibaba:3:17"),
    ("Q36: 工厂模式与抽象工厂的区别？", "**考察点**：单类 vs 多系列对象的工厂抽象", "hunt-alibaba:3:32"),
    ("Q37: Go 和 Java 对比，多态应用场景？", "**考察点**：接口继承 vs 类继承，泛型提前曝光", "hunt-alibaba:3:33"),
    ("Q38: 100 台服务器热点数据同时过期怎么办？", "**考察点**：缓存预热、雪崩应对、数据库限流，架构应对", "hunt-alibaba:3:47"),
    ("Q39: JVM 内存模型堆和栈的区别？", "**考察点**：堆存对象，栈存方法局部变量，堆溢出/栈溢出", "hunt-alibaba:3:30"),
    
    # =================== 多 Agent 协作 ===================
    ("Q40: 多 Agent 执行策略的智能选择和切换机制？", "**考察点**：路由策略（顺序/并行/讨论），基于能力/置信度/结果切换", "hunt-bytedance:2:5"),
    ("Q41: 多模态用户信息怎么存储和使用？", "**考察点**：用户画像、对话历史、个性化记忆存储策略", "hunt-bytedance:3"),
    ("Q42: A2A 与 MCP 的区别？", "**考察点**：A2A 是 Agent 通信协议，MCP 是工具发现协议", "hunt-bytedance:3"),
    
    # =================== AI Coding & Evaluation ===================
    ("Q43: AI 辅助开发的实践经验？AI 贡献了百分之多少？", "**考察点**：vibe coding，AI 在项目中的实际贡献评估**, "hunt-bytedance:3"),
    ("Q44: 如何设计 Agent 项目的评估体系？", "**考察点**：任务完成率/对话轮数/幻觉率/安全率/SOC2/成本", "hunt-tencent:2:17"),
    ("Q45: Vibe Coding 如何现场验证？", "**考察点**：AI 辅助编程，代码生成 + 调试能力", "hunt-alibaba:3:67"),
    ("Q46: 复杂任务执行准确率如何评估？", "**考察点**：多版本对比、人工评测、自动化测试", "hunt-bytedance:3"),
    ("Q47: 智能体项目的测试框架设计？", "**考察点**：Harness 设计，自动测试覆盖率，Bad Case 收集", "hunt-meituan:1"),
    
    # =================== 特殊场景设计 ===================
    ("Q48: 微信群聊场景的 AI Agent 如何设计？", "**考察点**：多人异步对话理解，时机决策，社交礼仪建模", "hunt-tencent:2:5"),
    ("Q49: 游戏 AI Agent（NPC）与通用 Agent 的核心差异？", "**考察点**：实时性(<100ms)、人设一致性、世界模型约束", "hunt-tencent:2:11"),
    ("Q50: 如何让 Agent 理解和生成富媒体内容（小程序卡片）？", "**考察点**：富媒体解析/输出 Schema-gui ved，模板系统", "hunt-tencent:2:35"),
    ("Q51: 如何设计支持百万级 DAU 的 Agent 服务架构？", "**考察点**：分层架构、弹性伸缩、语义缓存、限流降级、多活", "hunt-tencent:2:29"),
    ("Q52: 企业级 Copilot Agent 与企业 SaaS 架构差异？", "**考察点**：数据隔离、SSO/AD 集成、审计合规、混合部署", "hunt-microsoft:2"),
    ("Q53: Azure 上构建 Agent：Semantic Kernel vs LangChain？", "**考察点**：微软生态集成 vs 社区生态，选型权衡", "hunt-microsoft:2"),
    
    # =================== 系统设计 ===================
    ("Q54: 如何设计一个企业级 Copilot Agent？", "**考察点**：租户隔离、SPO/SSO、审计日志、混合部署", "hunt-microsoft:2"),
    ("Q55: SSE 的局限性是什么？", "**考察点**：长连接、HTTP 协议限制、Websocket 对比", "hunt-bytedance:2:6"),
    
    # =================== 框架与工具推荐 ===================
    ("Q56: Agent 主流框架对比（LangChain/Graph/Agent/Graphs）", "**考察点**：LangChain 灵活性，LangGraph 状态管理，MetaGPT 角色扮演", "hunt-alibaba:1:28"),
    ("Q57: Agent 框架选择建议？", "**考察点**：根据技术栈/项目规模，微软用 Semantic Kernel", "hunt-microsoft:2"),
]

# 按主题分组
by_topic = defaultdict(list)
topics = [
    "Agent 核心概念",
    "上下文工程",
    "RAG 与检索增强",
    "记忆机制",
    "工具调用 & Protocol",
    "模型层（微调/推理）",
    "工程基础",
    "多 Agent 协作",
    "AI Coding & Evaluation",
    "特殊场景设计",
    "系统设计",
]

for q in questions:
    topic = None
    if q[0].startswith("Q25") or "LoRA" in q[0] or "QLoRA" in q[0]:
        topic = "AI 模型与微调"
    elif any(x in q[0] for x in ["Redis", "MySQL", "Kafka", "CAP", "JVM", "Go/Java"]):
        topic = "工程基础"
    elif any(x in q[0] for x in ["Agent 核心", "Agent vs", "单 Agent", "多 Agent"]):
        topic = "Agent 核心概念"
    elif any(x in q[0] for x in ["上下文", "长期", "短期", "记忆"]):
        topic = "上下文工程"
    elif any(x in q[0] for x in ["RAG", "检索", "向量"]):
        topic = "RAG 与检索增强"
    elif any(x in q[0] for x in ["工具调用", "MCP", "Function"]):
        topic = "工具调用 & Protocol"
    elif any(x in q[0] for x in ["微信群", "游戏", "多模态", "Copilot", "SSE", "Copilot"]):
        topic = "特殊场景设计"
    elif any(x in q[0] for x in ["架构", "设计", "Copilot", "enterprise", "DAU"]):
        topic = "系统设计"
    elif "LoRA" in q[0]:
        topic = "AI 模型与微调"
    else:
        topic = "其他"
    
    by_topic[topic].append(q)

# 输出题目统计
print("=== 面经题库 ===")
print(f"总计题目数：{len(questions)}")

for topic in sorted(by_topic.keys()):
    print(f"\n{topic}:")
    for q in by_topic[topic][:8]:  # 每类最多打印 8 题
        print(f"\n  {q[0]}")
        print(f"    考察点：{q[1]}")
        print(f"    出处：{q[2]}")