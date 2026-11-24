rows = [
"hunt-baidu:3:119-124 企业级Agent平台模块划分：Planner/Memory/Tool/Knowledge/Runtime/Evaluation",
"hunt-baidu:3:128 多轮对话记忆冲突：时间优先，用最新信息覆盖旧信息",
"hunt-baidu:3:150-152 延迟优化：语义缓存、工具结果缓存、流式输出、System Prompt 的KV Cache预热",
"hunt-baidu:3:238-242 工具调用准确率优化：工具描述+示例、SFT样本、参数校验、动态工具过滤、失败重试",
"hunt-baidu:3:268 RAG核心原理？和直接用大模型回答有什么区别",
"hunt-baidu:3:284 用过什么Agent框架？LangChain和LlamaIndex的区别",
"hunt-baidu:3:313-317 百度面试特点：理论追问到数学公式级、手写Tokenizer/Attention、Agent设计题高频、算法偏DP",
"hunt-baidu:4:22-26 Agent与传统AI区别：自主性/上下文感知/工具集成",
"hunt-baidu:4:35 如何设计高效的Action Space（动作空间）：粒度控制",
"hunt-baidu:4:66-70 Agent与外部API交互：请求解析→OAuth认证→JSON转换→结果处理，日志不存密钥",
"hunt-baidu:4:85 如何评估Agent的任务完成质量",
"hunt-bytedance:1:23-25 JD：Agent流程设计/评估系统/上下文工程、工具开发(MCP)、0→1经验优先",
"hunt-bytedance:1:31 服务端基础：Ray、数据库、消息队列、ES",
"hunt-bytedance:2:24-28 上下文分层：系统/长期(向量检索)/短期(滑窗+摘要)/工作记忆(结构化)",
"hunt-bytedance:2:54 多Agent执行策略的智能选择和切换机制",
"hunt-bytedance:2:76 如何解决Lost in the Middle问题",
"hunt-bytedance:2:114 计算机基础（仍然会考）",
"hunt-bytedance:3:22 A2A与MCP区别（新热点）",
"hunt-bytedance:3:41-48 SSE的局限性、MCP与Function Calling的关系、RAG评估方案",
"hunt-bytedance:3:84-87 一面16题覆盖全链路、须现场演示项目、会问AI贡献代码占比",
"hunt-bytedance:4:33-48 一面16道真题：多模态结构、RAG流程、LoRA/QLoRA显存、上下文过长、Agent框架",
]
print(len(rows), sum(len(r) for r in rows))
import json
json.dump(rows, open("rows.json", "w"), ensure_ascii=False)
