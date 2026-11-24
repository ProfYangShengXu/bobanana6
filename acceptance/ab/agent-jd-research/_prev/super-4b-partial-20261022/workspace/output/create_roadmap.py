#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""6 阶段学习攻略生成器"""

roadmap = [
    {
        "阶段": "阶段 1：基础补强（1-2 周）",
        "学习内容": [
            "Transformer 原理（RoPE/GQA/SwiGLU/Position Encoding）",
            "BERT/LLM 架构演进（GPT-2→5、Transformer 变体）",
            "KV Cache、Attention、Prompt Engineering 基础",
            "函数调用原理与 LangChain 框架介绍"
        ],
        "为什么": "AI Agent 的核心是 LLM，不懂底层原理会被问晕",
        "过关标准": "能手写 Attention 原理、能解释 Transformer 各组件、懂 PWD 工程",
        "时长周数": 2,
        "必坑": "只背概念不懂原理、不理解 Attention、不会 Prompt 设计",
        "实战": "写一个本地 LLaMA 的 Inference、手写 Attention 代码、用 Few-shot 优化 Prompt"
    },
    {
        "阶段": "阶段 2：Agent 核心（3-4 周）",
        "学习内容": [
            "Agent 四大模块（规划/感知/工具/记忆）",
            "ReAct 框架原理与实践",
            "工具调用（Function Calling）与错误处理",
            "多 Agent 协作原理（路由/仲裁）",
            "LangChain/LangGraph 框架使用"
        ],
        "为什么": "这是面试必考题，70% 以上公司必问",
        "过关标准": "能设计多 Agent 流程、能处理工具调用失败、能说清楚 ReAct",
        "时长周数": 4,
        "必坑": "只懂单 Agent、不懂多 Agent 路由、不会错误处理、框架只会用不会改",
        "实战": "实现一个 RAG+Agent 的客服系统、多 Agent 分工（规划/执行/评审）"
    },
    {
        "阶段": "阶段 3：上下文与记忆 (2-3 周)",
        "学习内容": [
            "上下文分层管理（系统/短期/长期/工作记忆）",
            "上下文压缩策略（摘要/提取/排序）",
            "向量数据库设计（向量检索 + 重排序）",
            "记忆机制（三级记忆）",
            "Lost in the Middle 问题及其解决方案"
        ],
        "为什么": "大厂必问点，体现你对 Agent 深度理解",
        "过关标准": "能设计上下文分层、能提出压缩方案、懂重排序原理",
        "时长周数": 3,
        "必坑": "只懂单轮对话、不懂上下文管理、说不出压缩策略",
        "实战": "实现上下文压缩、多轮对话 Agent、记忆检索系统 (user profile)"
    },
    {
        "阶段": "阶段 4：RAG 实战（3-4 周）",
        "学习内容": [
            "RAG 全链路（Index→检索→生成）",
            "混合检索（向量 +BM25）",
            "知识切分策略（Chunking）",
            "RAG 评估指标与 Bad Case 收集",
            "知识更新与增量索引"
        ],
        "为什么": "90% 以上公司必问，是落地最成熟的方案",
        "过关标准": "能设计 RAG 全流程、评估体系、评估方法",
        "时长周数": 4,
        "必坑": "不懂混合检索、评估体系不完善、切割策略不好",
        "实战": "实现企业级 RAG 系统、知识库更新、Bad Case 分析闭环"
    },
    {
        "阶段": "阶段 5：模型与工程（3-4 周）",
        "学习内容": [
            "LoRA/QLoRA 微调原理",
            "模型推理优化（vLLM、TGI、KV Cache 优化）",
            "函数调用错误防护（4 层）",
            "工程基础（Redis/Kafka/MySQL/并发）",
            "AI Coding、测试 Harness、Bad Case 收集"
        ],
        "为什么": "工程背景必考，证明你能落地生产",
        "过关标准": "懂微调原理、能优化推理、工程基础过关",
        "时长周数": 4,
        "必坑": "不懂微调原理、工程基础薄弱、推理优化不会",
        "实战": "LoRA SFT、vLLM 部署、AI Coding Agent、测试框架开发"
    },
    {
        "阶段": "阶段 6：项目打包与面试（1-2 周）",
        "学习内容": [
            "项目包装：从 0 到 1 搭建 Agent、优化、评估",
            "面试技巧：STAR 法则、项目亮点提炼",
            "系统设计题准备（8 个框架）",
            "公司差异：字节/腾讯/阿里/微软风格对比",
            "高频题演练（至少 60 题）"
        ],
        "为什么": "临门一脚，决定最终通过率",
        "过关标准": "面试流畅、系统设计清晰、能应对追问",
        "时长周数": 2,
        "必坑": "项目包装太简单、系统设计不会说、实战经验不足",
        "实战": "整理 60 道面试题库、画系统设计图、模拟面试、写项目文档 GitHub"
    }
]

def generate_roadmap():
    md = []
    md.append("# 2026 AI Agent 工程师·分阶段学习攻略")
    md.append("")
    md.append("目标人群：有后端基础、2-3 个月具备投递能力")
    md.append("")
    md.append(f"*总阶段数：{len(roadmap)}阶段*")
    md.append("")
    md.append("## 阶段规划概览")
    md.append("")
    total_days = sum(r["时长周数"] for r in roadmap)
    total_weeks = total_days // 7
    print(f"总历时：{total_days}天（约{total_weeks}周）")
    md.append(f"*预计总历时：{total_days}天（约{total_weeks}周）*")
    md.append("")
    md.append("## 详细阶段说明")
    md.append("")
    
    for stage in roadmap:
        md.append(f"## {stage['阶段']}")
        md.append("")
        md.append("**学习内容**：")
        for point in stage["学习内容"]:
            md.append(f"- `{point}`")
        md.append("")
        md.append("**为什么**：")
        md.append(f"{stage['为什么']}")
        md.append("")
        md.append("**过关标准**：")
        md.append(f"- {stage['过关标准']}")
        md.append("")
        md.append("**时长推荐**：{stage['时长周数']}周）")
        md.append("")
        md.append("**必坑**（只会名词会被戳穿）")
        md.append(f"- {stage['必坑']}")
        md.append("")
        md.append("**实战建议**：")
        md.append(f"{stage['实战']}")
        md.append("")
        md.append("---")
        md.append("")
    
    with open("output/roadmap.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"学习攻略已生成，共 {len(roadmap)} 阶段")

if __name__ == "__main__":
    generate_roadmap()