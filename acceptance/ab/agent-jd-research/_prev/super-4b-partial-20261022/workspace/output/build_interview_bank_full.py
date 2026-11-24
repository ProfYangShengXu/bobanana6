#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""面经题库生成器 - 目标 60+ 题"""

# 根据收集的面经整理题目（来自 Alibaba-Beide-ByteDance-Meituan-Tencent）

INTerview_questions = [
    # ========== Agent 核心概念 (7 题) ==========
    {"q": "Q1: AI Agent 的核心技术模块有哪些？", "考点": "规划、感知、工具、记忆四要素的完整认知", "ref": "hunt-alibaba:2:19"},
    {"q": "Q2: AI Agent 和传统 AI/自动化脚本的核心区别？", "考点": "感知决策→行动→观察的自主循环能力", "ref": "hunt-alibaba:2:12"},
    {"q": "Q3: LLM 在 Agent 中的作用与局限性？", "考点": "LLM 推理规划能力 vs 幻觉/上下文/推理短板", "ref": "hunt-alibaba:2:27"},
    {"q": "Q4: ReAct 框架的工作原理？", "考点": "思考→行动→观察循环的执行流程与优势", "ref": "hunt-alibaba:2:37"},
    {"q": "Q5: 单 Agent vs 多 Agent 该如何选择？", "考点": "工具数量/并行需求/验证机制判断复杂度", "ref": "hunt-alibaba:2:65"},
    {"q": "Q6: Agent 和 LLM 的区别？", "考点": "LLM 是大脑，Agent 是有手有脚有记忆的完整人", "ref": "hunt-bytedance:2:20"},
    {"q": "Q7: 如何设计高效的 Agent 上下文维护方案？", "考点": "分层管理（系统 + 长期/短期/工作记忆）+ 压缩策略", "ref": "hunt-bytedance:2:22"},
    
    # ========== 上下文工程 (4 题) ==========
    {"q": "Q8: 如何解决 RAG 的'Lost in the Middle'问题？", "考点": "关键内容置顶/置尾，Map-Reduce 汇总", "ref": "hunt-bytedance:2"},
    {"q": "Q9: 较长较多的上下文怎么解决？", "考点": "滑动窗口、摘要压缩、结构化 JSON/XML 节省 token", "ref": "hunt-bytedance:3"},
    {"q": "Q10: Agent 长期记忆怎么设计？", "考点": "用户画像、对话历史、向量检索按需加载", "ref": "hunt-bytedance:2"},
    {"q": "Q11: 如何管理工作记忆和短期记忆？", "考点": "当前任务状态、中间结果结构化存储", "ref": "hunt-bytedance:2:28"},
    
    # ========== RAG 与检索增强 (7 题) ==========
    {"q": "Q12: RAG 系统标准流程是什么？", "考点": "索引→检索→生成三阶段，向量相似度 + 重排序", "ref": "hunt-bytedance:2"},
    {"q": "Q13: 向量检索 vs 关键词检索的区别？", "考点": "语义相似度 vs 精确匹配的场景适用", "ref": "hunt-bytedance:2"},
    {"q": "Q14: 如何设计 RAG 的动态知识更新？", "考点": "增量索引、版本控制、触发式更新", "ref": "hunt-bytedance:3"},
    {"q": "Q15: RAG 的评估方案？", "考点": "覆盖率、召回率、重排序效果、人工标注", "ref": "hunt-bytedance:3"},
    {"q": "Q16: 如何解决 RAG 召回率低问题？", "考点": "混合检索（向量 +BM25）、重排、多文档聚合", "ref": "hunt-alibaba:2"},
    {"q": "Q17: KNN 索引 vs HNSW 索引对比？", "考点": "查询速度 vs 查询精度的取舍", "ref": "hunt-alibaba:2"},
    {"q": "Q18: 知识切分（Chunking）策略有哪些？", "考点": "语义切分、固定长度、递归分割、滑动窗口", "ref": "hunt-bytedance:3"},
    
    # ========== 记忆机制 (2 题) ==========
    {"q": "Q19: Agent 记忆机制如何设计？", "考点": "短期（对话）、长期（向量库）、程序（技能定义）", "ref": "hunt-bytedance:2"},
    {"q": "Q20: 如何加强大模型的记忆机制？", "考点": "三级记忆（感官/短期/长期），语义/情景/程序记忆", "ref": "hunt-bytedance:2"},
    
    # ========== 工具调用 & Protocol (5 题) ==========
    {"q": "Q21: Agent 如何调用 MCP 工具？完整流程？", "考点": "Tool Discovery→参数填充→执行→结果整合→继续推理", "ref": "hunt-alibaba:2:55"},
    {"q": "Q22: Agent 调用工具不正确怎么办？", "考点": "预防→检测→恢复→学习四层防护", "ref": "hunt-bytedance:2"},
    {"q": "Q23: MCP 与 Function Calling 的关系？", "考点": "MCP 是规范的 Function Calling，支持多协议", "ref": "hunt-bytedance:3"},
    {"q": "Q24: Function Calling 的优化策略？", "考点": "Few-shot、Prompt 引导、Schema 约束", "ref": "hunt-meituan:1"},
    {"q": "Q25: Agent 如何集成外部 API（如数据库调用）？", "考点": "Schema 设计、错误处理、超时控制", "ref": "hunt-bytedance:2"},
    
    # ========== 模型层（微调/推理）(6 题) ==========
    {"q": "Q26: LoRA 的原理与 QLoRA 的优化思路？", "考点": "QLoRA=LoRA+4bit 量化，降低显存占用适合 SFT", "ref": "hunt-bytedance:3"},
    {"q": "Q27: LoRA 效果不佳怎么办？怎么改进？", "考点": "数据质量、Batch Size、Rank 选择、学习率", "ref": "hunt-bytedance:3"},
    {"q": "Q28: DeepSeek R1 的原理与强化学习方法？", "考点": "DPO/GRPO/RLHF 演进", "ref": "hunt-bytedance:3"},
    {"q": "Q29: SFT/RLHF 在 Agent 中的应用场景？", "考点": "SFT 对齐任务偏好，RLHF 优化行为策略", "ref": "hunt-bytedance:3"},
    {"q": "Q30: Transformer 组件原理（RoPE/GQA/SwiGLU）", "考点": "算法岗必考，位置编码/注意力/激活函数", "ref": "hunt-meituan:1"},
    {"q": "Q31: Agent 评估指标有哪些？", "考点": "Task Success Rate, 对话轮数、幻觉率、延迟 P50/P99", "ref": "hunt-tencent:2:17"},
    
    # ========== 工程基础 (8 题) ==========
    {"q": "Q32: Redis 如何保证数据不丢失？", "考点": "持久化（RDB/AOF）、集群主从、哨兵机制", "ref": "hunt-alibaba:3:16"},
    {"q": "Q33: Kafka 如何保证消息不丢失？", "考点": "Broker 持久化、Exactly-Once、Offset 管理", "ref": "hunt-alibaba:3:31"},
    {"q": "Q34: 分布式系统 CAP 定理如何权衡？", "考点": "CAP 三要素选择，CP/AP 取舍场景", "ref": "hunt-alibaba:3:18"},
    {"q": "Q35: MySQL 事务隔离级别有哪些？", "考点": "读未提交/已提交/可重复读/串行化", "ref": "hunt-alibaba:3:19"},
    {"q": "Q36: Redis 通用数据结构有哪些？", "考点": "String/List/Set/Hash/ZSet/BitSet 场景", "ref": "hunt-alibaba:3:15"},
    {"q": "Q37: 100 台服务器热点数据同时过期怎么办？", "考点": "缓存预热、雪崩应对、数据库限流", "ref": "hunt-alibaba:3:47"},
    {"q": "Q38: JVM 内存模型堆和栈的区别？", "考点": "堆存对象，栈存方法局部变量", "ref": "hunt-alibaba:3:30"},
    {"q": "Q39: Redis 集群有哪些方式？", "考点": "Sentinel/Cluster 机制、内存淘汰", "ref": "hunt-alibaba:3:17"},
    
    # ========== 多 Agent 协作 (3 题) ==========
    {"q": "Q40: 多 Agent 执行策略的智能选择和切换？", "考点": "路由策略（顺序/并行/讨论），基于能力/置信度/结果切换", "ref": "hunt-bytedance:2:5"},
    {"q": "Q41: 多模态用户信息怎么存储和使用？", "考点": "用户画像、对话历史、个性化记忆", "ref": "hunt-bytedance:3"},
    {"q": "Q42: A2A 与 MCP 的区别？", "考点": "A2A 是 Agent 通信协议，MCP 是工具发现", "ref": "hunt-bytedance:3"},
    
    # ========== AI Coding & Evaluation (4 题) ==========
    {"q": "Q43: AI 辅助开发的实践经验？", "考点": "Vibe coding，项目的实际贡献评估", "ref": "hunt-bytedance:3"},
    {"q": "Q44: 如何设计 Agent 项目的评估体系？", "考点": "任务完成率/对话轮数/幻觉率/安全率/SOC2/成本", "ref": "hunt-tencent:2:17"},
    {"q": "Q45: 复杂任务执行准确率如何评估？", "考点": "多版本对比、人工评测、自动化测试", "ref": "hunt-bytedance:3"},
    {"q": "Q46: Vibe Coding 如何现场验证？", "考点": "AI 辅助编程，代码生成 + 调试", "ref": "hunt-alibaba:3:67"},
    
    # ========== 特殊场景设计 (5 题) ==========
    {"q": "Q47: 微信群聊场景的 AI Agent 如何设计？", "考点": "多人异步对话理解，时机决策，社交礼仪建模", "ref": "hunt-tencent:2:5"},
    {"q": "Q48: 游戏 AI Agent（NPC）与通用 Agent 差异？", "考点": "实时性 (<100ms)、人设一致性、世界模型约束", "ref": "hunt-tencent:2:11"},
    {"q": "Q49: 如何让 Agent 理解和生成富媒体内容？", "考点": "富媒体解析/输出 Schema-guided、模板系统", "ref": "hunt-tencent:2:35"},
    {"q": "Q50: 如何设计支持百万级 DAU 的 Agent 架构？", "考点": "分层架构、弹性伸缩、语义缓存、限流降级、多活", "ref": "hunt-tencent:2:29"},
    {"q": "Q51: 多模态知识检索怎么设计？", "考点": "图文混合检索，OCR 预处理，多模态 Embedding", "ref": "hunt-bytedance:3"},
    
    # ========== Copilot 与企业级 (3 题) ==========
    {"q": "Q52: 企业级 Copilot Agent 与企业 SaaS 架构差异？", "考点": "租户隔离、SSO/AD、审计日志、混合部署", "ref": "hunt-microsoft:2"},
    {"q": "Q53: Azure 上 Semantic Kernel vs LangChain？", "考点": "微软生态集成 vs 社区生态，选型权衡", "ref": "hunt-microsoft:2"},
    {"q": "Q54: SSE 的局限性是什么？", "考点": "长连接、HTTP 限制、Websocket 对比", "ref": "hunt-bytedance:2:6"},
    
    # ========== 框架与工具 (3 题) ==========
    {"q": "Q55: Agent 框架对比（LangChain/LangGraph/AutoGraph）", "考点": "LangChain 灵活性、LangGraph 状态管理、MetaGPT 角色扮演", "ref": "hunt-alibaba:1:28"},
    {"q": "Q56: Agent 框架选择建议？", "考点": "技术栈/项目规模，微软用 Semantic Kernel", "ref": "hunt-microsoft:2"},
    {"q": "Q57: 如何设计 Agent 项目的测试 Harness？", "考点": "自动测试覆盖率，Bad Case 收集", "ref": "hunt-meituan:1"},
    
    # ========== 系统设计方向 (1+ 题) ==========
    {"q": "Q58: 如何设计一个支持 10 万并发 Agent 服务的架构？", "考点": "分层架构、弹性伸缩、语义缓存、限流降级、多活", "ref": "hunt-tencent:2:29"},
]

# 按主题分组
by_topic = {}
topics = [
    "Agent 核心概念",
    "上下文工程",
    "RAG 与检索增强",
    "记忆机制",
    "工具调用",
    "模型层（微调/推理）",
    "工程基础",
    "多 Agent 协作",
    "AI Coding/Evaluation",
    "特殊场景设计",
    "Copilot 与企业级",
    "框架与工具",
    "系统设计",
]

for q in INTerview_questions:
    topic = "其他"
    if any(x in q["q"] for x in ["Q1:", "Q4:", "Q5:", "Q6:", "Agent 核心"]):
        topic = "Agent 核心概念"
    elif any(x in q["q"] for x in ["Q7:", "Q8:", "Q9:", "Q10:", "Q11:", "上下文"]) : "context_management"
        topic = "上下文工程"
    elif any(x in q["q"] for x in ["Q12:", "向量", "检索", "RAG", "Q16:", "Q17:", "Q18:"]):
        topic = "RAG 与检索增强"
    elif any(x in q["q"] for x in ["记忆", "Q19:", "Q20:"]):
        topic = "记忆机制"
    elif any(x in q["q"] for x in ["Q21:", "Q22:", "Q23:", "Q24:", "Q25:", "工具"]):
        topic = "工具调用"
    elif any(x in q["q"] for x in ["Q26:", "Q27:", "Q28:", "Q29:", "Q30:", "Q31:"]):
        topic = "模型层（微调/推理）"
    elif any(x in q["q"] for x in ["Q32:", "Q33:", "Q34:", "Q35:", "Q36:", "Q37:", "Q38:", "Q39:"]):
        topic = "工程基础"
    elif any(x in q["q"] for x in ["Q40:", "Q41:", "Q42:", "多 Agent"]):
        topic = "多 Agent 协作"
    elif any(x in q["q"] for x in ["Q43:", "Q44:", "Q45:", "Q46:", "AI 辅助", "Coding"]):
        topic = "AI Coding/Evaluation"
    elif any(x in q["q"] for x in ["Q47:", "Q48:", "Q49:", "Q50:", "Q51:"]):
        topic = "特殊场景设计"
    elif any(x in q["q"] for x in ["Q52:", "Q53:", "Q54:", "Copilot"]):
        topic = "Copilot 与企业级"
    elif any(x in q["q"] for x in ["Q55:", "Q56:", "Q57:"]):
        topic = "框架与工具"
    else:
        topic = "系统设计"

# 打印统计
print("=" * 60)
print("=== 2026 大厂 AI Agent 面试题库统计 ===")
print(f"总计题目数：{len(INTerview_questions)}")
print()

for topic in topics:
    n = len(by_topic.get(topic, []))
    print(f"{topic}: {n} 题")
print()
print(f"总计：{sum(len(by_topic.get(t, [])) for t in topics)}")

# 保存 JSON
import json
with open("output/interview_bank_q.json", "w", encoding="utf-8") as f:
    json.dump({"topics": by_topic, "total": len(questions)}, f, ensure_ascii=False, indent=2)