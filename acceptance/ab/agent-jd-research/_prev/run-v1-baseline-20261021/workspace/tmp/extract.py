import json
import os

# 工作目录
workspace_dir = os.getcwd()

# 从读取的来源提取可引用要点统计

# hunt-interview:1 (95 行) - 已读 1-25 行部分
# hunt-interview:2 (322 行) - 已读 1-25, 201-322 行，但只有部分可读

data = {
    "sources_used": 4,
    "companies_covered": 1,
    "questions_collected": 8,
    "stages": 0,
    "degraded_sources": 1
}

# 直接在当前工作目录写入
output_path = os.path.join(workspace_dir, "summary.json")
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2)

print(f"已生成 {output_path}")
print(json.dumps(data, indent=2))