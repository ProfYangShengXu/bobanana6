# -*- coding: utf-8 -*-
"""从 output/interview-bank.md 正文解析题号/出处/高频，生成「附 B 覆盖索引」，并打印统计。"""
import re
import json
from collections import defaultdict, OrderedDict

DOC = "output/interview-bank.md"

CN = {
    "bytedance": "字节跳动",
    "tencent": "腾讯",
    "alibaba": "阿里",
    "baidu": "百度",
    "meituan": "美团",
    "kuaishou": "快手",
    "xiaohongshu": "小红书",
    "huawei": "华为",
    "microsoft": "微软",
    "openai": "OpenAI",
    "google": "谷歌",
    "antgroup": "蚂蚁",
    "general": "通用题库(非公司)",
    "projects": "项目实战(非公司)",
}

with open(DOC, encoding="utf-8") as f:
    raw = f.read()
# 幂等：重跑时先把上一次生成的「附 B」删掉，再重新生成
MARK = "\n## 附 B."
cut = raw.find(MARK)
if cut != -1:
    raw = raw[:cut].rstrip("\n") + "\n"
lines = raw.split("\n")

qid_re = re.compile(r"^### (Q\d{3}) ·\s*(.+)$")
ref_re = re.compile(r"hunt-([a-z]+)(?::(\d+))?")

questions = []
cur = None
for i, ln in enumerate(lines):
    m = qid_re.match(ln)
    if m:
        cur = {"id": m.group(1), "title": m.group(2).strip(), "src": "", "hot": "", "line": i}
        questions.append(cur)
        continue
    if cur is None:
        continue
    if ln.startswith("- **出处**："):
        cur["src"] = ln
    elif ln.startswith("- **高频**："):
        cur["hot"] = ln

per_company = defaultdict(list)     # company -> qids
per_material = defaultdict(list)    # material ref e.g. hunt-baidu:3 -> qids
unref = []
for q in questions:
    comps = set()
    for key, mat in ref_re.findall(q["src"]):
        comps.add(key)
        material = "hunt-" + key + (":" + mat if mat else "")
        per_material[material].append(q["id"])
    if not comps:
        unref.append(q["id"])
    for c in comps:
        per_company[c].append(q["id"])

hot = [q for q in questions if q["hot"].startswith("- **高频**：是")]
companies = [c for c in per_company if c not in ("general", "projects")]

out = []
out.append("")
out.append("---")
out.append("")
out.append("## 附 B. 覆盖索引与统计（本附录由脚本从正文解析生成，数字与正文一一对应）")
out.append("")
out.append("### B.1 每家公司在题库里命中多少题")
out.append("")
out.append("> 口径：一道题只要**出处里出现该公司的材料**就计入（例：Q017 引用 `hunt-general:1`、`hunt-kuaishou:3`、`hunt-meituan:2`，则通用/快手/美团各计 1 次）。所以各列相加会大于总题数。")
out.append("")
out.append("| 公司 | 命中题数 | 题号 |")
out.append("| --- | --- | --- |")
order = sorted(per_company.items(), key=lambda kv: (-len(kv[1]), kv[0]))
for c, ids in order:
    name = CN.get(c, c)
    idstr = "、".join(sorted(set(ids)))
    out.append("| %s | %d | %s |" % (name, len(set(ids)), idstr))
out.append("")
out.append("### B.2 被引用到的来源材料")
out.append("")
out.append("| 来源材料 | 被引用的题数 |")
out.append("| --- | --- |")
mat_order = sorted(per_material.items(), key=lambda kv: (-len(kv[1]), kv[0]))
for mat, ids in mat_order:
    out.append("| `%s` | %d |" % (mat, len(set(ids))))
out.append("")
out.append("### B.3 统计")
out.append("")
out.append("| 指标 | 数值 |")
out.append("| --- | --- |")
out.append("| 题目总数 | %d |" % len(questions))
out.append("| 标【高频】的题数 | %d |" % len(hot))
out.append("| 高频覆盖率 | %.1f%% |" % (100.0 * len(hot) / len(questions)))
out.append("| 覆盖公司数（12 家大厂口径，不含通用题库/项目实战） | %d |" % len(companies))
out.append("| 出现过的公司（含通用题库/项目实战两个非公司来源） | %d |" % len(per_company))
out.append("| 被引用的来源材料份数（含 `hunt-x` 清单与 `hunt-x:N` 材料） | %d |" % len(per_material))
groups = len(re.findall(r"^## \d+\. .*?（Q\d{3}–Q\d{3}", raw, re.M))
out.append("| 分组数（不含第 0 节口径说明与附录） | %d |" % groups)
out.append("")

with open(DOC, "w", encoding="utf-8") as f:
    f.write(raw + "\n".join(out) + "\n")

stats = {
    "questions": len(questions),
    "hot": len(hot),
    "companies_covered": len(companies),
    "companies_all": len(per_company),
    "materials": len(per_material),
    "groups": groups,
    "unreferenced_questions": unref,
    "per_company": {CN.get(k, k): len(set(v)) for k, v in per_company.items()},
}
print(json.dumps(stats, ensure_ascii=False, indent=2))
