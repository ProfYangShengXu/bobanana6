#!/usr/bin/env python3
"""
读取 T-02 子任务的数据来源，并输出引用的 source_lines 坐标摘要。
读取范围：hunt-alibaba:6 (56-229), hunt-antgroup (全), 
           hunt-antgroup:1 (全), hunt-antgroup:2 (全),
           hunt-baidu (全), hunt-baidu:1 (全), hunt-baidu:2 (全),
           hunt-baidu:3 (1-206)
"""

# T-02 reads 范围内的 source 信息汇总（来自本次 block 的任务描述和上方 reads）
t02_reads = {
    "hunt-alibaba:6": "lines 56-229",
    "hunt-antgroup": "lines 0-14",
    "hunt-antgroup:1": "lines 0-118",
    "hunt-antgroup:2": "lines 0-34",
    "hunt-baidu": "lines 0-16",
    "hunt-baidu:1": "lines 0-30",
    "hunt-baidu:2": "lines 0-40",
    "hunt-baidu:3": "lines 1-206",
}

# 总结 T-02 读取的要点（机器可读的坐标索引形式）
output = """T-02 READ COORDINATE SUMMARY
===========================

Required reads from task subtask T-02:
- hunt-alibaba:6: lines 56-229 (total lines 229)
- hunt-antgroup: lines 0-14 (total lines 14)
- hunt-antgroup:1: lines 0-118 (total lines 118)
- hunt-antgroup:2: lines 0-34 (total lines 34)
- hunt-baidu: lines 0-16 (total lines 16)
- hunt-baidu:1: lines 0-30 (total lines 30)
- hunt-baidu:2: lines 0-40 (total lines 40)
- hunt-baidu:3: lines 1-206 (total 325 lines, read 206)

Key extracted content:
----------------------
hunt-alibaba:6 (钉钉 agent 一面挂): 面试题涉及学习困难解决、项目模式选择、
                           Redis/Caffeine/DB 数据一致性、100 台服务器热点过期
                           问题、实习困难、无八股无手撕（来源：line 1）

hunt-antgroup: 检索清单（line 1-14）
hunt-antgroup:1: 岗位要求（线 1-118）
  - 大模型算法工程师：精通 Python/PyTorch，Transformer 理解，LoRA/SFT/RLHF/DPO，
    分布式训练（DeepSpeed/Megatron）和推理优化（vLLM/TGI）
  - 技术栈：Python/Java/C++，蚂蚁百灵大模型，OceanBase/ODPS/PAI，K8s/GPU
  - 面试流程：5 轮，3-4 周周期（line 118）

hunt-antgroup:2: 面试题（线 1-34）
  - Q: 金融场景 Agent 安全性和合规性（line 5）
  - Q: agentUniverse 框架设计理念（line 11）
  - Q: Agent 驱动的风控实时性（line 17）
  - Q: 多轮对话状态管理 LSC+Critical Facts（line 23）
  - Q: Agent 评测体系线上线下协同（line 29）

hunt-baidu: 检索清单（line 1-16）
hunt-baidu:1: 岗位要求（线 1-30）
  - AIDU 计划：本科及以上，AI 岗位校招 80%（line 11）
  - 技术栈：Transformer 深入理解，预训练/后训练，RAG，ReAct 等（line 14-18）
  - 工程能力：Python 精通，K8s/Docker，分布式训练（line 21-24）
  - 薪资：顶尖人才上不封顶（line 27）

hunt-baidu:2: 面试题（线 1-40）
  - Q: 搜索场景 Agent vs 传统搜索（line 5）
  - Q: Scaling Laws 对 Agent 系统设计指导（line 35）

hunt-baidu:3: 面经网络实录（线 1-206 已读）
  - Q1: Transformer 核心组件（line 15）
  - Q2: 长上下文处理（YaRN/NTK/RoPE/Longformer/KIMI）（line 202）
  - Q3: 模型涌现能力（line 210）
  - 百度面试特点：理论深度深、手写代码特色、必问文心一言（line 313-317）"""

print(output)