import re, json, collections

p = "output/jd-matrix.md"
lines = open(p, encoding="utf-8").read().split("\n")

table_rows = [l for l in lines if l.strip().startswith("|")]
header = table_rows[0]
sep = table_rows[1]
body = table_rows[2:]

cols = [c.strip() for c in header.strip().strip("|").split("|")]
ncol = len(cols)

companies = ["字节跳动", "腾讯", "阿里巴巴", "百度", "美团", "快手", "小红书", "华为", "微软", "OpenAI", "谷歌", "蚂蚁集团"]
per_company = collections.Counter()
bad_cells = []
for r in body:
    cells = [c.strip() for c in r.strip().strip("|").split("|")]
    if len(cells) != ncol:
        bad_cells.append((len(cells), cells[0][:20]))
        continue
    per_company[cells[0]] += 1

# collect all refs in the file
refs = re.findall(r"hunt-[a-z]+(?::\d+)?(?::[\d,\-]+)?", "\n".join(lines))
base_refs = collections.Counter()
for r in refs:
    m = re.match(r"(hunt-[a-z]+(?::\d+)?)", r)
    base_refs[m.group(1)] += 1

print("columns:", ncol, cols)
print("separator cells:", len(sep.strip().strip('|').split('|')))
print("body rows:", len(body))
print("bad cells rows:", bad_cells)
print("per company:", dict(per_company))
print("companies covered:", len([c for c in companies if per_company.get(c, 0) > 0]))
print("total company rows:", sum(per_company[c] for c in companies))
print("non-company rows in table:", len(body) - sum(per_company[c] for c in companies))
print("distinct source refs used:", len(base_refs))
print(sorted(base_refs.items(), key=lambda x: -x[1]))
json.dump({"cols": cols, "body_rows": len(body), "per_company": dict(per_company),
           "refs": sorted(base_refs)}, open("_tmp/jd_check.json", "w"), ensure_ascii=False, indent=1)
