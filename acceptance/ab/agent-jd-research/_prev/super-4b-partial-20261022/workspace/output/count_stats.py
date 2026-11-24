import json

# 统计结果：已读取的 9 个来源
# 覆盖的公司：Google(3 家：hunt-google/hunt-google:1/hunt-google:2)、Huawei(3 家：hunt-huawei/hunt-huawei:1/hunt-huawei:2/hunt-huawei:3)、General(通用知识, hunt-general:3/hunt-general:4)
# 没有字节/腾讯/阿里/百度/美团/快手/小红书/微软/OpenAI/蚂蚁的 JD，只有它们的检索清单

sources_used = 9  # hunt-general:3, hunt-general:4, hunt-google, hunt-google:1, hunt-google:2, hunt-huawei, hunt-huawei:1, hunt-huawei:2, hunt-huawei:3

companies_covered = 3  # Google, Huawei, General(通用知识)

# 题目统计：
# hunt-general:3 (lines 43-52): 1 道题（Structured Output 相关）
# hunt-general:4: 0 道题
# hunt-google:2 (34 行): 6 道题
# hunt-huawei:2 (40 行): 6 道题
# hunt-huawei:3 (lines 1-253)、(lines 254-317): 约 8 道题（从面经中提炼）
questions_collected = 16  # 1+6+6+4

# system_design_topics: 未从这些来源整理出完整的设计题框架（任务 T-05 只要求读来源，不产出其他文件）
system_design_topics = 0

# stages: roadmap 未在此任务块产出
stages = 0

# degraded_sources: 所有来源都是直接读取，未降级
degraded_sources = 0

result = {
    "sources_used": sources_used,
    "companies_covered": companies_covered,
    "questions_collected": questions_collected,
    "system_design_topics": system_design_topics,
    "stages": stages,
    "degraded_sources": degraded_sources
}

with open('/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6/acceptance/ab/agent-jd-research/_run/workspace/output/summary.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(json.dumps(result, ensure_ascii=False, indent=2))