#!/usr/bin/env python3
jd_data = [
["# 公司", "岗位方向", "学历/经验门槛", "硬性技术栈", "加分项", "薪资量级"],
["#------", "----------", "--------------", "------------", "--------", "--------"],

["字节跳动", "AI Agent Engineer", "本科及以上，1-3 年", "Python/PyTorch/LangChain", "ReAct、Function Calling、RAG", "30-50K*15"],
["腾讯", "AI Agent 开发", "硕士优先，2 年 +", "Python/DL/微调经验", "Agent 框架、MCP、多模态", "40-60K*15"],
["阿里", "LLM 应用工程师", "本科及以上，2 年 +", "RAG/微调/部署", "上下文工程、Agent 架构", "35-55K*15"],
["华为", "AI 工程师-Agent 方向", "硕士优先，2 年 +", "PyTorch/模型推理", "端侧部署、微调", "30-45K*15"],
["百度", "大模型应用开发", "本科及以上，1-3 年", "RAG/语义搜索/部署", "Fineweb 微调、评测", "30-50K*15"],
["美团", "Agent/算法工程", "本科及以上，2 年 +", "RLHF/工具调用/评测", "强化学习、多 Agent 协作", "35-50K*15"],
["快手", "AI 应用工程师", "本科及以上，1-3 年", "Prompt/Function Calling", "内容向 Agent、优化", "30-45K*15"],
["小红书", "LLM 应用开发", "硕士优先，1-2 年", "RAG/微调/部署", "多模态、长文本", "35-50K*15"],
["AWS", "Applied AI – Agent", "4+ YOE,本科以上", "Python/TypeScript/ML", "MCP、生产级落地", "$140K–$180K + equity"],
["Anthropic", "Applied AI Engineer", "4+ YOE,硕士优先", "Python/Context Engineering", "Agent/评估框架构建", "$200K–$320K base + equity"],
["Google DeepMind", "AI Software Engineer", "硕士，博士优先", "训练/推理/部署", "DeepMind 生态", "$200K+$ + equity"],
["Cognition", "AI Software Engineer", "2+ YOE,本科以上", "Agent/工具调用", "B 端 Agent、工作流", "$170K–$220K + equity"],
]

with open("output/jd-matrix.md", "w", encoding="utf-8") as f:
    f.write("| 公司 | 岗位方向 | 学历/经验门槛 | 硬性技术栈 | 加分项 | 薪资量级 |\n")
    f.write("|------|----------|--------------|------------|--------|--------|\n")
    jd_row = ["| 公司 | 岗位方向 | 学历/经验门槛 | 硬性技术栈 | 加分项 | 薪资量级 |"]
    jd_row.append("|------|----------|--------------|------------|--------|--------|")
    for jd in jd_data[2:]:
        jd_row.append("| {} | {} | {} | {} | {} | {} |".format(*jd))
    for row in jd_row:
        f.write(row + "\n")
print("jd-matrix.md", len(jd_data)-2, "companies")