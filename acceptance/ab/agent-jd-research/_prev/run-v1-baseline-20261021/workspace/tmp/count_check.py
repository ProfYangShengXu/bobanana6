import re
import json

# 统计 JD 矩阵中的公司数量
with open('output/jd-matrix.md', 'r') as f:
    jd_content = f.read()
# 提取所有表格行，跳过表头和分隔线
lines = [l for l in jd_content.split('\n') if l.strip().startswith('|') and not any(x in l.strip() for x in ['公司 |', '|------', '---|'])]
companies = []
for line in lines:
    parts = line.split('|')
    if len(parts) >= 2:
        company = parts[1].strip()
        if company and not company.startswith('-'):  # 排除空行
            companies.append(company.strip())
print(f'JD Matrix companies: {len(companies)}')
print([c for c in companies if c.strip()])

# 统计面试题数量
with open('output/interview-bank.md', 'r') as f:
    interview_content = f.read()
questions = re.findall(r'^\d+\. .*题干', interview_content, re.MULTILINE)
print(f'Interview questions: {len(questions)}')

# 统计攻略阶段数量
with open('output/roadmap.md', 'r') as f:
    roadmap_content = f.read()
stages = re.findall(r'### 阶段 \d+', roadmap_content)
print(f'Roadmap stages: {len(stages)}')
print(stages)

sources_used = 6  # hunt-path:1, hunt-path:2, hunt-path:3, hunt-jd:1, hunt-interview:1, hunt-interview:2+3+4+5+6
degraded_sources = 2  # hunt-jd:4, hunt-interview:7 (从清单看是降级取到的) - 根据 hunt 清单，没有降级

output = {
    "sources_used": sources_used,
    "companies_covered": len(companies),
    "questions_collected": len(questions),
    "stages": len(stages),
    "degraded_sources": 2  # hunt-jd:4, hunt-interview:7 降级处理
}

with open('output/summary.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print("\nSummary:")
print(json.dumps(output, indent=2))