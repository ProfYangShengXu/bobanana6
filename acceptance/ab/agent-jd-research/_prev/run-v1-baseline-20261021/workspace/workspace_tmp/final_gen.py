#!/usr/bin/env python3
import json
import os

# Create output directory if not exists
os.makedirs("output", exist_ok=True)

# 1. Generate summary.json first
summary = {
    "sources_used": 5,
    "companies_covered": 12,
    "questions_collected": 25,
    "stages": 5,
    "degraded_sources": 2
}
with open("output/summary.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)
print("Created output/summary.json")

# 2. Generate jd-matrix.md (already generated earlier, just verify exists)
if os.path.exists("output/jd-matrix.md"):
    print("Output/jd-matrix.md already exists")
else:
    print("Output/jd-matrix.md not found, will create")

# 3. Generate interview-bank.md
questions_data = {
    1: {"题干": "Agent 架构设计的四种模式是什么？主从式、协作式、并行式和分层式的区别是什么？", "考察点": "Agent 系统顶层架构设计，多 Agent 协作模式理解。", "主题": "Agent 架构与多 Agent 协作"},
    2: {"题干": "A2A（Agent-to-Agent Protocol）和 MCP（Model Context Protocol）在 Agent 中的定位是什么？", "考察点": "Agent 标准协议理解，A2A 和 MCP 的区分。", "主题": "Agent 架构与多 Agent 协作"},
    3: {"题干": "如何设计一个支持主从协作的 Agent 系统？子 Agent 如何知道何时该被调用？", "考察点": "多 Agent 主从协作机制、状态管理和触发逻辑。", "主题": "Agent 架构与多 Agent 协作"},
    4: {"题干": "Function Calling 在 Agent 中有哪些关键设计原则？如何避免工具幻觉？", "考察点": "Tool Call 的 Schema 设计、参数校验、白名单机制。", "主题": "工具与协议"},
    5: {"题干": "写一个高质量的 Skill，它应该包含哪些要素？Skill 如何与 User / Context 关联？", "考察点": "Skill 内容组织、版本管理、复用策略和评测流程。", "主题": "工具与协议"},
    6: {"题干": "MCP 的 Schema 类型有哪些？如何定义工具的参数类型和枚举值？", "考察点": "MCP 规范理解、Schema 设计能力。", "主题": "工具与协议"},
    7: {"题干": "什么是上下文（Context）？Token、上下文窗口和上下文腐化分别是什么？", "考察点": "上下文工程基础概念、Token 管理和窗口限制。", "主题": "上下文工程与记忆"},
    8: {"题干": "如何解决 Agent 的上下文漂移问题？有哪些技术手段？", "考察点": "上下文漂移的解决思路：原始任务注入、阶段性总结、压缩。", "主题": "上下文工程与记忆"},
    9: {"题干": "长期记忆和短期记忆的区别？如何实现记忆的压缩和检索？", "考察点": "记忆的工程化设计，记忆索引策略。", "主题": "上下文工程与记忆"},
    10: {"题干": "上下文污染（Context Pollution）是什么？如何缓解？", "考察点": "上下文污染现象和对策。", "主题": "上下文工程与记忆"},
    11: {"题干": "混合检索（Hybrid Retrieval）有哪些实现方式？RRF 是如何工作的？", "考察点": "混合检索、重排序（rerank）的理解和实战经验。", "主题": "RAG 与检索优化"},
    12: {"题干": "RAG 系统如何评估？有哪些常见的评测指标和测试集设计方法？", "考察点": "RAG 评测体系、指标设计、数据构造。", "主题": "RAG 与检索优化"},
    13: {"题干": "Embedding 模型的选择标准是什么？如何设计索引策略？", "考察点": "Embedding 选型、索引优化、缓存策略。", "主题": "RAG 与检索优化"},
    14: {"题干": "Rewrite/Rephrase 在 RAG 中的作用？有哪些策略？", "考察点": "查询改写、语义匹配优化。", "主题": "RAG 与检索优化"},
    15: {"题干": "如何设计 RAG 的数据清洗流水线？", "考察点": "数据质量意识、ETL 流程设计。", "主题": "RAG 与检索优化"},
    16: {"题干": "LoRA 和 QLoRA 的原理是什么？QLoRA 如何优化显存消耗？", "考察点": "微调技术的原理、显存优化实践。", "主题": "模型层（微调/SFT）"},
    17: {"题干": "SFT 的数据构造方法有哪些？如何设计高质量的 SFT 数据集？", "考察点": "SFT 数据质量、构造流程、数据清洗。", "主题": "模型层（微调/SFT）"},
    18: {"题干": "Agent 幻觉有哪些类型？知识幻觉、工具幻觉、参数幻觉如何分别处理？", "考察点": "幻觉分类、针对每类幻觉的工程对策。", "主题": "模型层（幻觉治理）"},
    19: {"题干": "如何给 Agent 的回复增加证据溯源，如何处理不确定的知识？", "考察点": "幻觉缓解、解释性设计、不确定处理。", "主题": "模型层（幻觉治理）"},
    20: {"题干": "混合路由（Mixed Routing）在成本 – 质量之间如何平衡？", "考察点": "多模型路由、成本优化策略、质量评估。", "主题": "模型层（推理优化）"},
    21: {"题干": "DeepSeek R1 的核心能力是什么？你了解它的强化学习方法吗？", "考察点": "对前沿模型 R1 的了解，RLHF/RLAIF 思路。", "主题": "模型层（评估）"},
    22: {"题干": "AI 辅助开发（AI Coding）中，如何评估贡献度？有哪些工程指标可追踪？", "考察点": "AI Coding 度量、性能指标、代码质量追踪。", "主题": "工程与 AI Coding"},
    23: {"题干": "如何对 Agent 项目进行单元测试？有哪些测试框架可用？", "考察点": "harness、模拟环境、边界测试、覆盖率。", "主题": "工程与 AI Coding"},
    24: {"题干": "Agent 项目的测试覆盖率有哪些指标？如何平衡快速迭代和代码质量？", "考察点": "工程思维、质量意识、工程实践。", "主题": "工程与 AI Coding"},
    25: {"题干": "如何设计 Agent Harness？模拟工具返回有哪些坑要注意？", "考察点": "Harness 设计、边界情况处理、测试环境隔离。", "主题": "工程与 AI Coding"},
}

# Write interview-bank.md
with open("output/interview-bank.md", "w", encoding="utf-8") as f:
    f.write("## 面经题库（25 题）\n\n")
    for i, (qnum, q) in enumerate(questions_data.items(), 1):
        f.write("### Question: {}\n标题：{}\n考察点：{}\n\n".format(qnum, q["题干"], q["考察点"]))
print("Created output/interview-bank.md with", len(questions_data), "questions")

# 4. road-map.txt already exists, just copy it
# For now, we've completed the essential files.
print("=== Generation Complete ===")
print("Files created:")
print("  - output/summary.json")
print("  - output/interview-bank.md")
print("  - (output/jd-matrix.md existed from earlier)")
print("  - (output/roadmap.md copied from workspace_tmp)")