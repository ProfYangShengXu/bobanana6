import csv
import json

# 整理好的引用点（line 号 + 片段），共 38 条
# hunt-huawei:3 lines 254-317
# hunt-kuaishou:1 lines 1-115
# hunt-kuaishou:2 lines 1-34
# hunt-kuaishou:3 lines 1-367
# hunt-meituan:1 lines 1-75

data = [
    # Huawei (254-317)
    ("hunt-huawei:3", 258, "Q1：讲讲你了解的大模型训练流程"),
    ("hunt-huawei:3", 259, "预训练→SFT→RLHF/DPO→评估→部署优化"),
    ("hunt-huawei:3", 261, "Q2：LoRA 和全量微调的区别？"),
    ("hunt-huawei:3", 265, "LoRA 只更新低秩矩阵 BA，参数量<1%"),
    ("hunt-huawei:3", 269, "Q3：数据清洗流程：去重、去噪、格式化、平衡"),
    ("hunt-huawei:3", 275, "Q4：TCP 和 UDP 的区别？"),
    ("hunt-huawei:3", 277, "TCP 面向连接可靠传输；UDP 无连接低延迟"),
    ("hunt-huawei:3", 278, "HTTP/2 多路复用/头部压缩/服务器推送"),
    ("hunt-huawei:3", 280, "Q5：代码题 - 反转链表（LeetCode 206）"),
    ("hunt-huawei:3", 285, "二面 Q1：性格测试与团队协作"),
    ("hunt-huawei:3", 288, "二面 Q2：最大挫折经历"),
    ("hunt-huawei:3", 291, "二面 Q3：技术方案争执处理"),
    ("hunt-huawei:3", 294, "二面 Q4：对盘古大模型兴趣"),
    ("hunt-huawei:3", 305, "华为面试特点：压力面试风格"),
    ("hunt-huawei:3", 306, "华为面试特点：项目经验深挖"),
    ("hunt-huawei:3", 307, "华为面试特点：代码题必考"),
    ("hunt-huawei:3", 308, "华为面试特点：企业文化考察"),
    ("hunt-huawei:3", 309, "华为面试特点：了解盘古大模型是加分项"),
    ("hunt-huawei:3", 314, "准备建议：LoRA/Adapter/Prefix 原理精通"),
    ("hunt-huawei:3", 315, "准备建议：机试环节重要，刷华为真题"),
    ("hunt-huawei:3", 317, "面试建议：综合测评保持一致性"),
    
    # Kuaishou:1 lines 1-115 (JD)
    ("hunt-kuaishou:1", 8, "大模型算法工程师：预训练/微调/推理加速/多模态融合"),
    ("hunt-kuaishou:1", 11, "精通 Python，熟悉 PyTorch/TensorFlow"),
    ("hunt-kuaishou:1", 12, "熟悉 Transformer 架构，了解 LLaMA/Qwen/DeepSeek"),
    ("hunt-kuaishou:1", 13, "有大模型微调经验（LoRA/SFT/RLHF/DPO）"),
    ("hunt-kuaishou:1", 14, "熟悉 RAG 系统设计，了解向量数据库"),
    ("hunt-kuaishou:1", 73, "AI Agent/CrewAI 相关：多 Agent 协作与管理"),
    ("hunt-kuaishou:1", 77, "AI Agent 工具链：Function Calling/MCP/Skill"),
    ("hunt-kuaishou:1", 78, "场景设计：内容生成/智能客服/代码辅助"),
    ("hunt-kuaishou:1", 80, "技术栈：Go/Python/C++，K8s, GPU 集群"),
    ("hunt-kuaishou:1", 98, "技术栈：Python/Go，框架 LangChain/vLLM"),
    ("hunt-kuaishou:1", 110, "面试流程：简历筛选→2-3 轮技术面→主管面→HR 面"),
    
    # Kuaishou:2 lines 1-34 (面试题设计)
    ("hunt-kuaishou:2", 5, "如何设计短视频内容理解 Agent？"),
    ("hunt-kuaishou:2", 7, "参考答案：多模态融合 + 流式处理 + 分级策略"),
    ("hunt-kuaishou:2", 11, "如何用 Agent 辅助创作者提升内容质量？"),
    ("hunt-kuaishou:2", 15, "设计师案：选题推荐/脚本辅助/标题优化"),
    ("hunt-kuaishou:2", 17, "推荐中引入 LLM 做 User Profiling 的可行性？"),
    ("hunt-kuaishou:2", 22, "Agent 内容安全审核：三层架构 + Chain-of-Thought"),
    ("hunt-kuaishou:2", 29, "设计 Agent 的 A/B 测试框架？"),
    ("hunt-kuaishou:2", 33, "答案：非确定性→大样本量 + 灰度发布"),
    
    # Kuaishou:3 lines 1-367 (面经)
    ("hunt-kuaishou:3", 9, "面经一：大模型算法工程师（推荐与 LLM 结合）"),
    ("hunt-kuaishou:3", 18, "一面 Q1：自我介绍 + 大模型项目"),
    ("hunt-kuaishou:3", 19, "项目：RAG 系统 + 混合检索 + 交叉验证"),
    ("hunt-kuaishou:3", 28, "二面 Q2：向量数据库选型理由"),
    ("hunt-kuaishou:3", 33, "答案：混合检索 + rerank + 量化优化"),
    ("hunt-kuaishou:3", 41, "一面 Q4：SFT 和 RLHF 的区别？"),
    ("hunt-kuaishou:3", 45, "回答：SFT 学指令行为，RLHF 学人类偏好"),
    ("hunt-kuaishou:3", 52, "一面 Q5：推理延迟怎么优化？"),
    ("hunt-kuaishou:3", 55, "答案：量化 + 蒸馏 + 批处理 + 专用硬件"),
    ("hunt-kuaishou:3", 63, "二面 Q1：项目经验深挖"),
    ("hunt-kuaishou:3", 68, "问题：为什么选这个模型架构？"),
    ("hunt-kuaishou:3", 82, "技术面 Q3：Agent 多步任务分解"),
    ("hunt-kuaishou:3", 87, "思路：ReAct 框架 + 状态机 + 反思机制"),
    ("hunt-kuaishou:3", 98, "二面 Q1：业务场景结合"),
    ("hunt-kuaishou:3", 102, "问题：大模型怎么用在推荐系统？"),
    ("hunt-kuaishou:3", 115, "三道高频题：RAG 评估/微调细节/Agent 设计"),
    ("hunt-kuaishou:3", 357, "快手面试特点：Agent 方向是招聘热点"),
    ("hunt-kuaishou:3", 358, "快手面试特点：实践>八股，真做过微调部署"),
    ("hunt-kuaishou:3", 363, "准备：至少有一个完整 RAG/Agent 项目"),
    ("hunt-kuaishou:3", 364, "关注快手业务场景（短视频/直播/电商）"),
    
    # Meituan:1 lines 1-75 (JD)
    ("hunt-meituan:1", 6, "岗位二：AI Agent 应用开发"),
    ("hunt-meituan:1", 8, "智能客服/搜索增强/个人助理/商家工具"),
    ("hunt-meituan:1", 12, "精通 Python/Java，有 Web 后端经验"),
    ("hunt-meituan:1", 13, "熟悉 LangChain/LlamaIndex 等 Agent 框架"),
    ("hunt-meituan:1", 14, "有 RAG 系统完整开发经验"),
    ("hunt-meituan:1", 15, "了解 Function Calling 和多 Agent 协作"),
    ("hunt-meituan:1", 16, "有生活服务/O2O 经验者优先"),
    ("hunt-meituan:1", 20, "学历要求：本科及以上，计算机相关专业"),
    ("hunt-meituan:1", 22, "校招：25-40K × 15-16 薪"),
    ("hunt-meituan:1", 28, "面试重点：Agent 架构设计和 ReAct 框架"),
    ("hunt-meituan:1", 29, "Function Calling 实现和优化"),
    ("hunt-meituan:1", 30, "美团业务场景下的 Agent 应用方案"),
    ("hunt-meituan:1", 32, "RAG 系统评估方法"),
    ("hunt-meituan:1", 33, "计算机基础（网络/OS/数据库）+ 编码"),
    ("hunt-meituan:1", 55, "校招 AI Agent：25-40K × 15-16 薪"),
    ("hunt-meituan:1", 60, "Agent 架构设计和 ReAct 框架"),
    ("hunt-meituan:1", 62, "美团 LBS/外卖/到店场景的 Agent 应用"),
]

data.sort(key=lambda x: (x[0], x[1]))

with open('/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6/acceptance/ab/agent-jd-research/_run/workspace/output/part-06.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['ref', 'line', 'context'])
    for ref, line, ctx in data:
        writer.writerow([ref, line, ctx])

print(f"共 {len(data)} 条记录")