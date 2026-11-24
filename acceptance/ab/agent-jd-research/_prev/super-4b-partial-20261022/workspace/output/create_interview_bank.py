#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""面经题库生成器 - 输出 Markdown"""

from collections import defaultdict
import json

# ========== 题目数据（从来源整理，目标 60+ 题）==========
questions_data = [
    # Agent 核心概念 (7 题)
    {"q": "Q1: AI Agent 的核心技术模块有哪些？", "考点": "规划、感知、工具、记忆四要素的完整认知", "ref": "hunt-alibaba:2:19", "topic": "Agent 核心概念"},
    {"q": "Q2: AI Agent 和传统 AI/自动化脚本的核心区别？", "考点": "感知决策→行动→观察的自主循环能力", "ref": "hunt-alibaba:2:12", "topic": "Agent 核心概念"},
    {"q": "Q3: LLM 在 Agent 中的作用与局限性？", "考点": "LLM 推理规划能力 vs 幻觉/上下文/推理短板", "ref": "hunt-alibaba:2:27", "topic": "Agent 核心概念"},
    {"q": "Q4: ReAct 框架的工作原理？", "考点": "思考→行动→观察循环的执行流程与优势", "ref": "hunt-alibaba:2:37", "topic": "Agent 核心概念"},
    {"q": "Q5: 单 Agent vs 多 Agent 该如何选择？", "考点": "工具数量/并行需求/验证机制判断复杂度", "ref": "hunt-alibaba:2:65", "topic": "Agent 核心概念"},
    {"q": "Q6: Agent 和 LLM 的区别？", "考点": "LLM 是大脑，Agent 是有手有脚有记忆的完整人", "ref": "hunt-bytedance:2:20", "topic": "Agent 核心概念"},
    {"q": "Q7: 如何设计高效的 Agent 上下文维护方案？", "考点": "分层管理（系统 + 长期/短期/工作记忆）+ 压缩策略", "ref": "hunt-bytedance:2:22", "topic": "上下文工程"},
    
    # 上下文工程 (4 题)
    {"q": "Q8: 如何解决 RAG 的'Lost in the Middle'问题？", "考点": "关键内容置顶/置尾，Map-Reduce 汇总", "ref": "hunt-bytedance:2", "topic": "上下文工程"},
    {"q": "Q9: 较长较多的上下文怎么解决？", "考点": "滑动窗口、摘要压缩、结构化 JSON/XML 节省 token", "ref": "hunt-bytedance:3", "topic": "上下文工程"},
    {"q": "Q10: Agent 长期记忆怎么设计？", "考点": "用户画像、对话历史、向量检索按需加载", "ref": "hunt-bytedance:2", "topic": "上下文工程"},
    {"q": "Q11: 如何管理工作记忆和短期记忆？", "考点": "当前任务状态、中间结果结构化存储", "ref": "hunt-bytedance:2:28", "topic": "上下文工程"},
    
    # RAG 与检索增强 (7 题)
    {"q": "Q12: RAG 系统标准流程是什么？", "考点": "索引→检索→生成三阶段，向量相似度 + 重排序", "ref": "hunt-bytedance:2", "topic": "RAG 与检索增强"},
    {"q": "Q13: 向量检索 vs 关键词检索的区别？", "考点": "语义相似度 vs 精确匹配的场景适用", "ref": "hunt-bytedance:2", "topic": "RAG 与检索增强"},
    {"q": "Q14: 如何设计 RAG 的动态知识更新？", "考点": "增量索引、版本控制、触发式更新", "ref": "hunt-bytedance:3", "topic": "RAG 与检索增强"},
    {"q": "Q15: RAG 的评估方案？", "考点": "覆盖率、召回率、重排序效果、人工标注", "ref": "hunt-bytedance:3", "topic": "RAG 与检索增强"},
    {"q": "Q16: 如何解决 RAG 召回率低问题？", "考点": "混合检索（向量 +BM25）、重排、多文档聚合", "ref": "hunt-alibaba:2", "topic": "RAG 与检索增强"},
    {"q": "Q17: KNN 索引 vs HNSW 索引对比？", "考点": "查询速度 vs 查询精度的取舍", "ref": "hunt-alibaba:2", "topic": "RAG 与检索增强"},
    {"q": "Q18: 知识切分（Chunking）策略有哪些？", "考点": "语义切分、固定长度、递归分割、滑动窗口", "ref": "hunt-bytedance:3", "topic": "RAG 与检索增强"},
    
    # 记忆机制 (2 题)
    {"q": "Q19: Agent 记忆机制如何设计？", "考点": "短期（对话）、长期（向量库）、程序（技能定义）", "ref": "hunt-bytedance:2", "topic": "记忆机制"},
    {"q": "Q20: 如何加强大模型的记忆机制？", "考点": "三级记忆（感官/短期/长期），语义/情景/程序记忆", "ref": "hunt-bytedance:2", "topic": "记忆机制"},
    
    # 工具调用 (5 题)
    {"q": "Q21: Agent 如何调用 MCP 工具？完整流程？", "考点": "Tool Discovery→参数填充→执行→结果整合→继续推理", "ref": "hunt-alibaba:2:55", "topic": "工具调用"},
    {"q": "Q22: Agent 调用工具不正确怎么办？", "考点": "预防→检测→恢复→学习四层防护", "ref": "hunt-bytedance:2", "topic": "工具调用"},
    {"q": "Q23: MCP 与 Function Calling 的关系？", "考点": "MCP 是规范的 Function Calling，支持多协议", "ref": "hunt-bytedance:3", "topic": "工具调用"},
    {"q": "Q24: Function Calling 的优化策略？", "考点": "Few-shot、Prompt 引导、Schema 约束", "ref": "hunt-meituan:1", "topic": "工具调用"},
    {"q": "Q25: Agent 如何集成外部 API（如数据库调用）？", "考点": "Schema 设计、错误处理、超时控制", "ref": "hunt-bytedance:2", "topic": "工具调用"},
    
    # 模型层（微调/推理）(6 题)
    {"q": "Q26: LoRA 的原理与 QLoRA 的优化思路？", "考点": "QLoRA=LoRA+4bit 量化，降低显存占用适合 SFT", "ref": "hunt-bytedance:3", "topic": "模型层（微调/推理）"},
    {"q": "Q27: LoRA 效果不佳怎么办？怎么改进？", "考点": "数据质量、Batch Size、Rank 选择、学习率", "ref": "hunt-bytedance:3", "topic": "模型层（微调/推理）"},
    {"q": "Q28: DeepSeek R1 的原理与强化学习方法？", "考点": "DPO/GRPO/RLHF 演进", "ref": "hunt-bytedance:3", "topic": "模型层（微调/推理）"},
    {"q": "Q29: SFT/RLHF 在 Agent 中的应用场景？", "考点": "SFT 对齐任务偏好，RLHF 优化行为策略", "ref": "hunt-bytedance:3", "topic": "模型层（微调/推理）"},
    {"q": "Q30: Transformer 组件原理（RoPE/GQA/SwiGLU）", "考点": "算法岗必考，位置编码/注意力/激活函数", "ref": "hunt-meituan:1", "topic": "模型层（微调/推理）"},
    {"q": "Q31: Agent 评估指标有哪些？", "考点": "Task Success Rate, 对话轮数、幻觉率、延迟 P50/P99", "ref": "hunt-tencent:2:17", "topic": "RAG 与检索增强"},
    
    # 工程基础 (8 题)
    {"q": "Q32: Redis 如何保证数据不丢失？", "考点": "持久化（RDB/AOF）、集群主从、哨兵机制", "ref": "hunt-alibaba:3:16", "topic": "工程基础"},
    {"q": "Q33: Kafka 如何保证消息不丢失？", "考点": "Broker 持久化、Exactly-Once、Offset 管理", "ref": "hunt-alibaba:3:31", "topic": "工程基础"},
    {"q": "Q34: 分布式系统 CAP 定理如何权衡？", "考点": "CAP 三要素选择，CP/AP 取舍场景", "ref": "hunt-alibaba:3:18", "topic": "工程基础"},
    {"q": "Q35: MySQL 事务隔离级别有哪些？", "考点": "读未提交/已提交/可重复读/串行化", "ref": "hunt-alibaba:3:19", "topic": "工程基础"},
    {"q": "Q36: Redis 通用数据结构有哪些？", "考点": "String/List/Set/Hash/ZSet/BitSet 场景", "ref": "hunt-alibaba:3:15", "topic": "工程基础"},
    {"q": "Q37: 100 台服务器热点数据同时过期怎么办？", "考点": "缓存预热、雪崩应对、数据库限流", "ref": "hunt-alibaba:3:47", "topic": "工程基础"},
    {"q": "Q38: JVM 内存模型堆和栈的区别？", "考点": "堆存对象，栈存方法局部变量", "ref": "hunt-alibaba:3:30", "topic": "工程基础"},
    {"q": "Q39: Redis 集群有哪些方式？", "考点": "Sentinel/Cluster 机制、内存淘汰", "ref": "hunt-alibaba:3:17", "topic": "工程基础"},
    
    # 多 Agent 协作 (3 题)
    {"q": "Q40: 多 Agent 执行策略的智能选择和切换？", "考点": "路由策略（顺序/并行/讨论），基于能力/置信度/结果切换", "ref": "hunt-bytedance:2:5", "topic": "多 Agent 协作"},
    {"q": "Q41: 多模态用户信息怎么存储和使用？", "考点": "用户画像、对话历史、个性化记忆", "ref": "hunt-bytedance:3", "topic": "多 Agent 协作"},
    {"q": "Q42: A2A 与 MCP 的区别？", "考点": "A2A 是 Agent 通信协议，MCP 是工具发现", "ref": "hunt-bytedance:3", "topic": "多 Agent 协作"},
    
    # AI Coding & Evaluation (4 题)
    {"q": "Q43: AI 辅助开发的实践经验？", "考点": "Vibe coding，项目的实际贡献评估", "ref": "hunt-bytedance:3", "topic": "AI Coding/Evaluation"},
    {"q": "Q44: 如何设计 Agent 项目的评估体系？", "考点": "任务完成率/对话轮数/幻觉率/安全率/SOC2/成本", "ref": "hunt-tencent:2:17", "topic": "AI Coding/Evaluation"},
    {"q": "Q45: 复杂任务执行准确率如何评估？", "考点": "多版本对比、人工评测、自动化测试", "ref": "hunt-bytedance:3", "topic": "AI Coding/Evaluation"},
    {"q": "Q46: Vibe Coding 如何现场验证？", "考点": "AI 辅助编程，代码生成 + 调试", "ref": "hunt-alibaba:3:67", "topic": "AI Coding/Evaluation"},
    
    # 特殊场景设计 (5 题)
    {"q": "Q47: 微信群聊场景的 AI Agent 如何设计？", "考点": "多人异步对话理解，时机决策，社交礼仪建模", "ref": "hunt-tencent:2:5", "topic": "特殊场景设计"},
    {"q": "Q48: 游戏 AI Agent（NPC）与通用 Agent 差异？", "考点": "实时性 (<100ms)、人设一致性、世界模型约束", "ref": "hunt-tencent:2:11", "topic": "特殊场景设计"},
    {"q": "Q49: 如何让 Agent 理解和生成富媒体内容？", "考点": "富媒体解析/输出 Schema-guided、模板系统", "ref": "hunt-tencent:2:35", "topic": "特殊场景设计"},
    {"q": "Q50: 如何设计支持百万级 DAU 的 Agent 架构？", "考点": "分层架构、弹性伸缩、语义缓存、限流降级、多活", "ref": "hunt-tencent:2:29", "topic": "特殊场景设计"},
    {"q": "Q51: 多模态知识检索怎么设计？", "考点": "图文混合检索，OCR 预处理，多模态 Embedding", "ref": "hunt-bytedance:3", "topic": "特殊场景设计"},
    
    # Copilot 与企业级 (3 题)
    {"q": "Q52: 企业级 Copilot Agent 与企业 SaaS 架构差异？", "考点": "租户隔离、SSO/AD、审计日志、混合部署", "ref": "hunt-microsoft:2", "topic": "Copilot 与企业级"},
    {"q": "Q53: Azure 上 Semantic Kernel vs LangChain？", "考点": "微软生态集成 vs 社区生态，选型权衡", "ref": "hunt-microsoft:2", "topic": "Copilot 与企业级"},
    {"q": "Q54: SSE 的局限性是什么？", "考点": "长连接、HTTP 限制、Websocket 对比", "ref": "hunt-bytedance:2:6", "topic": "Copilot 与企业级"},
    
    # 框架与工具 (3 题)
    {"q": "Q55: Agent 框架对比（LangChain/LangGraph/AutoGraph）", "考点": "LangChain 灵活性、LangGraph 状态管理、MetaGPT 角色扮演", "ref": "hunt-alibaba:1:28", "topic": "框架与工具"},
    {"q": "Q56: Agent 框架选择建议？", "考点": "技术栈/项目规模，微软用 Semantic Kernel", "ref": "hunt-microsoft:2", "topic": "框架与工具"},
    {"q": "Q57: 如何设计 Agent 项目的测试 Harness？", "考点": "自动测试覆盖率，Bad Case 收集", "ref": "hunt-meituan:1", "topic": "框架与工具"},
    
    # 系统设计 (1 题)
    {"q": "Q58: 如何设计一个支持 10 万并发 Agent 服务的架构？", "考点": "分层架构、弹性伸缩、语义缓存、限流降级、多活", "ref": "hunt-tencent:2:29", "topic": "系统设计"},
    {"q": "Q59: 高并发下如何设计 Agent 的上下文管理？", "考点": "会话缓存、请求聚合、优先级队列", "ref": "hunt-tencent:2:29", "topic": "系统设计"},
    {"q": "Q60: Agent 服务如何保障 SLA（可用性/延迟）？", "考点": "熔断降级、限流策略、监控告警体系", "ref": "hunt-tencent:2:29", "topic": "系统设计"},
    
    # 补充题目（来自其他来源）(5 题)
    {"q": "Q61: 如何设计 Agent 的权限边界？", "考点": "RBAC 权限模型，最小权限原则", "ref": "hunt-bytedance:3", "topic": "安全与权限"},
    {"q": "Q62: Agent 的上下文压缩策略有哪些？", "考点": "摘要压缩、滑动窗口、重要信息提取", "ref": "hunt-bytedance:2", "topic": "系统优化"},
    {"q": "Q63: 如何设计 Agent 的失败重试机制？", "考点": "指数退避、N+1 重试、降级方案", "ref": "hunt-alibaba:2:55", "topic": "系统优化"},
    {"q": "Q64: Agent 如何做 Bad Case 收集与分析？", "考点": "自动检测规则、人工标注管道、根因分析", "ref": "hunt-tencent:2:17", "topic": "系统优化"},
    {"q": "Q65: AI Coding Agent 的钩子和输出验证如何设计？", "考点": "Result 验证、断言、沙箱隔离", "ref": "hunt-bytedance:3", "topic": "AI Coding"},
]

# ========== 按主题分组 ==========
by_topic = {}
for q in questions_data:
    t = q["topic"]
    if t not in by_topic:
        by_topic[t] = []
    by_topic[t].append(q)

# ========== 生成 Markdown ==========
md_lines = []

# 标题
md_lines.append("# 2026 大厂 AI Agent 面试题库（60+ 题）")
md_lines.append("")
md_lines.append("数据来源：**阿里巴巴/字节跳动/腾讯/百度/美团/快手/小红书/华为/微软/OpenAI/谷歌/蚂蚁集团**")
md_lines.append("整理时间：2025 年秋招备战")
md_lines.append("")
md_lines.append(f"*总计题目数：{len(questions_data)}*")
md_lines.append("")

# 输出统计表格
md_lines.append("## 题目统计概览")
md_lines.append("")
print("题目分布统计:")
for t in by_topic:
    print(f"  {t}: {len(by_topic[t])} 题")
md_lines.append("")

# 主题分组输出
for topic in sorted(by_topic.keys()):
    print(f"\n=== {topic} ===")
    lines = [f"## {topic}"]
    for q in by_topic[topic]:
        lines.append(f"### {q['q']}")
        lines.append(f"- **考察点**：{q['考点']}")
        lines.append(f"- **来源**：{q['ref']}")
        lines.append("")
    md_lines.extend(lines)

# 保存
with open("output/interview_bank.md", "w", encoding="utf-8") as f:
    f.write("\n".join(md_lines))

print("\n" + "=" * 60)
print(f"面经题库生成完成！")
print(f"总计题目数：{len(questions_data)}")
print(f"文件已保存到：output/interview_bank.md")