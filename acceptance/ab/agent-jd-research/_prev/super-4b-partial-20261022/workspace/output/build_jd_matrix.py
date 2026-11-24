#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JD 矩阵和面经题库生成器"""

# ========== JD 矩阵数据 ==========
jd_matrix = [
    {"公司": "阿里巴巴", "项目": "AI Agent 工程师 · AI Coding Agent/企业级平台", "学历经验": "本科及以上，硕士优先", "技术栈": "Python 精通，Go/Java/C++ 熟悉; Transformer 深度理解; Prompt 工程、RAG、ReAct; MCP/A2A 协议; LangChain/LangGraph; 0-1 搭建 Agent 经验", "加分项": "顶会论文 (ACL/EMNLP); 知名开源贡献; IDE 插件/开发者工具经验"},
    {"公司": "字节跳动", "项目": "AI Agent 研发工程师 (开发者服务/巨量星图)", "学历经验": "本科及以上", "技术栈": "Java/Python/Go/C++/JS; 上下文工程、Agent 流程设计、MCP; 0-1 搭建 Agent; Prompt/ReAct/RAG", "加分项": "强创新能力; AI Coding; 业务理解"},
    {"公司": "腾讯", "项目": "AI Agent 工程师 (Agent Infra/Coding Agent/多智能体)", "学历经验": "硕士及以上优先", "技术栈": "Python 精通; PyTorch; LangChain/LangGraph/AutoGen/MCP; 规划记忆反思机制; 分布式训练/推理系统; K8s/Docker", "加分项": "Coding Agent 落地; 混元模型; 游戏 AI 经验"},
    {"公司": "百度", "项目": "AI Agent 工程师 (AIDU 计划)", "学历经验": "本科及以上", "技术栈": "Transformer 深度理解; RLHF/DPO/PPO; RAG 优化; ReAct/工具调用/多 Agent; Python", "加分项": "AIDU 项目; 搜索引擎 Agent 化"},
    {"公司": "美团", "项目": "AI Agent 应用开发/评测工程师", "学历经验": "本科 (L7 年薪 30-55K)", "技术栈": "Python/Java; LangChain; Function Calling; RAG; Java/O2O经验", "加分项": "智能客服/搜索 Agent"},
    {"公司": "快手", "项目": "AI Agent 开发工程师", "学历经验": "本科及以上", "技术栈": "Python; LangChain/LlamaIndex; Function Calling; Milvus/Pinecone; vLLM/TGI; 推荐经验", "加分项": "Agent 评估; 快手业务场景"},
    {"公司": "小红书", "项目": "Serverless/AI Agent 研发", "学历经验": "本科及以上", "技术栈": "Java/Go/Python; K8s/Knative; LangChain/LangGraph; RAG/工具调用/任务拆分", "加分项": "Serverless; 内容搜索场景"},
    {"公司": "华为", "项目": "AI Agent 研发工程师/盘古大模型", "学历经验": "本科及以上，硕士/博士优先", "技术栈": "Python/Java/Go; ModelEngine; ReAct/Plan-and-Execute; GraphRAG; 盘古/昇腾", "加分项": "盘古微调; 行业 AI 落地"},
    {"公司": "微软", "项目": "Copilot 平台工程师", "学历经验": "本科及以上", "技术栈": "Semantic Kernel/C#; Microsoft Graph; Azure AI Search; 企业 SaaS Agent; SOC2/ISO", "加分项": "Azure 经验; 企业安全"},
    {"公司": "OpenAI", "项目": "AI Agent/研究工程师", "学历经验": "MSc/PhD 优先", "技术栈": "LLM 研究; GPT 架构; Agent 研究; 技术写作", "加分项": "顶会论文 (NeurIPS/ICML)"},
    {"公司": "谷歌", "项目": "大模型/Agent 研究", "学历经验": "PhD 优先", "技术栈": "Transformer; Gemma; Research+Engineering; AIGC; 隐私安全", "加分项": "DeepMind/Brain"},
    {"公司": "蚂蚁集团", "项目": "AI Agent 平台/金融应用", "学历经验": "硕士以上，P5 起步", "技术栈": "Java/Python; Agent 编排; 金融安全合规; Function Calling/Tool Use; 风控/NLP", "薪资": "P6:40-70K×16+股票; P7:60-100K×16+股票"}
]

def build_jd_matrix():
    header = "| 公司 | 岗位方向 | 学历/经验门槛 | 硬性技术栈 | 加分项 | 职级/薪资量级 | 出处 |\n"
    header += "| --- | --- | --- | --- | --- | --- | --- |\n"
    
    rows = []
    for row in jd_matrix:
        # 生成出处引用
        if row["公司"] == "蚂蚁集团":
            ref = "hunt-antgroup:1"
        elif row["公司"] == "美团":
            ref = "hunt-meituan:1"
        elif row["公司"] == "快手":
            ref = "hunt-kuaishou:1"
        elif row["公司"] == "小红书":
            ref = "hunt-xiaohongshu:1"
        elif row["公司"] == "华为":
            ref = "hunt-huawei:1"
        elif row["公司"] == "字节跳动":
            ref = "hunt-bytedance:3"
        elif row["公司"] == "腾讯":
            ref = "hunt-tencent:1"
        elif row["公司"] == "百度":
            ref = "hunt-baidu:1"
        elif row["公司"] == "阿里巴巴":
            ref = "hunt-alibaba:1"
        elif row["公司"] == "微软":
            ref = "hunt-microsoft:2"
        elif row["公司"] == "OpenAI":
            ref = "hunt-openai:1"
        elif row["公司"] == "谷歌":
            ref = "hunt-google:1"
        else:
            ref = "unknown"
        
        bonus = row.get("加分项", "无")
        salary = row.get("薪资", "无")
        
        rows.append("| " + row["公司"] + " | " + row["项目"] + " | " + row["学历经验"] + " | " + row["技术栈"] + " | " + bonus + " | " + salary + " | " + ref + " |")
    
    return header + "\n".join(rows)

if __name__ == "__main__":
    content = build_jd_matrix()
    with open("output/jd-matrix.md", "w", encoding="utf-8") as f:
        f.write(content)
    print(f"JD 矩阵已生成，共 {len(jd_matrix)+1} 行（含表头）")