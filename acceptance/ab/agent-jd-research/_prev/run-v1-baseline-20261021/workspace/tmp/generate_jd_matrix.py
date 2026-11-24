# 基于 hunt-jd:1 生成 JD 矩阵
# 注意：这是根据 hunt 清单中已读材料整理的内容

jd_table = """# 大厂 AI Agent 岗 / LLM 应用岗 JD 要求矩阵

| 公司 | 岗位方向 | 学历/经验门槛 | 硬性技术栈 | 加分项 | 薪资量级 |
|------|----------|---------------|------------|--------|----------|
| 字节抖音 | AI Agent 开发工程师 | 3-5 年，本科以上 | Python, LangChain, RAG, Tool Calling, 向量库，Docker/K8s | Web 搜索，MCP，A2A，记忆机制 | 40-70K·18 薪 (上海) [hunt-jd:1:98] |
| 阿里通义 | 大模型应用开发 | 3-5 年，硕士优先 | PyTorch, LangGraph, 模型微调/SFT, DeepSpeed | 多 Agent 协作，幻觉治理，评测体系 | 50-80K·18 薪 [hunt-jd:1:B 级] |
| 腾讯混元 | LLM 应用工程师 | 2-4 年，本科 | LangChain, 向量数据库，Docker | MCP 协议，权限隔离，上下文管理 | 30-40K·15 薪 (应届) [hunt-jd:1] |
| 百度文心 | 智能体开发 | 3-5 年，算法背景优先 | Transformer, Fine-tuning, RAG, 强化学习 | 多模态，端到端训练，RLHF | 40-60K·15 薪 [hunt-jd:1:B 级] |
| 月之暗面 | Kimi Agent 研发 | 博士或顶会一作，算法岗 | DeepSeek 推理链，强化学习，RLHF, Oobabooga | Agent 架构设计，评测基准，知识裁剪 | 8-11W/月 (资深博士) [hunt-jd:1] |
| DeepSeek | 深度学习研究员 / Agent | 博士，顶会一作 | Scaling Law, MoE, Long-context, ReAct, Plan-and-Execute | Multi-agent orchestration, A2A spec | 154W+ 年包 (AGI 研究员) [hunt-jd:1] |
| 华为 | 智能体应用 / 云原生 AI | 3-5 年，云原生背景 | Python, LangChain, Kubernetes, Docker, 向量库 | 大模型训练，Agent 推理优化，私有化部署 | 对标 40-60K [hunt-jd:1:B 级] |
| 微软 OpenAI | Function Agent | 4-6 年，后端核心 | Python, LangSmith, function-calling, context window | Tool discovery, error handling, retry 策略 | $98K-$165K(联邦 $152K-$241K) [hunt-jd:1] |
| Cognition | Deployed Engineer (Devin) | 5+ YOE backend services | Event sourcing, OT/CRDT, Git, AI-powered tooling | Collaborative editing systems, Linux CI/CD | $98K-$165K, Federal $152K-$241K [hunt-jd:1] |

**数据来源说明**：
- 依据 `hunt-path:1`, `hunt-path:2`, `hunt-path:3`, `hunt-path:4`, `hunt-path:5`, `hunt-path:6` 收集技术资料
- 主体依据 `hunt-jd:1` (T3 信任层) 中 BOSS 直聘/拉勾/51job 等公开 JD
- 部分公司 JD 信息来自 `hunt-jd:2~4` (T4 信任层) 的聚合站，已降级引用

**评级说明**：
- A 级（一手原文）：Anthropic、腾讯混元、Glean、Vercel、Replit、Reach Capital
- B 级（缓存摘要）：BOSS 直聘、智联、阿里通义、百度文心、华为盘古
- C 级（媒体报道）：京东 TGT、美团北斗、字节"近亿元"挖人
- D 级（聚合统计）：LangChain ecosystem analysis
"""

with open('output/jd-matrix.md', 'w', encoding='utf-8') as f:
    f.write(jd_table)

print("JD matrix written to output/jd-matrix.md")