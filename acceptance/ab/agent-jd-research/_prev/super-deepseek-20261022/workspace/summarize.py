#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compute the summary.json counters from the four deliverables + the 14 hunt manifests.

Nothing here is hand-counted: every number printed is parsed from the files.
"""
import json
import os
import re
import glob

WS = os.path.dirname(os.path.abspath(__file__))
SNAP = "/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6/acceptance/ab/agent-jd-research/_run/snapshots"

OUT = {}
print("=" * 70)
print("A. manifests (检索清单)")
print("=" * 70)

manifest_files = []
for p in glob.glob(os.path.join(SNAP, "*.txt")):
    try:
        head = open(p, encoding="utf-8", errors="replace").read(4000)
    except Exception:
        continue
    if head.startswith("# 检索清单："):
        manifest_files.append(p)

AUTHORIZED = {"hunt-bytedance", "hunt-tencent", "hunt-alibaba", "hunt-baidu", "hunt-meituan",
              "hunt-kuaishou", "hunt-xiaohongshu", "hunt-huawei", "hunt-microsoft", "hunt-openai",
              "hunt-google", "hunt-antgroup", "hunt-general", "hunt-projects"}

man_rows = []  # (manifest_name, ref, tier, backend, degraded)
not_found = 0
not_found_by_fam = {}
for p in sorted(manifest_files):
    txt = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"^# 检索清单：2026 年(.+?)AI Agent", txt, re.M)
    name = m.group(1).strip() if m else "?"
    rows_here = []
    for line in txt.splitlines():
        if not line.startswith("| hunt-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        ref, tier, backend, deg = cells[0], cells[1], cells[2], cells[3]
        rows_here.append((name, ref, tier, backend, deg))
    if not rows_here:
        continue
    fam = rows_here[0][1].split(":")[0]
    if fam not in AUTHORIZED:
        print("  [skip non-authorized manifest]", name, fam)
        continue
    man_rows.extend(rows_here)
    sec = re.search(r"## 没取到的.*?\n(.*?)(?=\n## |\Z)", txt, re.S)
    if sec:
        n = len(re.findall(r"^- `http", sec.group(1), re.M))
        not_found += n
        not_found_by_fam[fam] = n

print("manifest files found:", len(manifest_files))
print("authorized-family material rows:", len(man_rows))
print("distinct authoring flags (降级 cell values):", sorted({r[4] for r in man_rows}))
print("rows whose backend != 'direct':")
for r in man_rows:
    if r[3] != "direct":
        print("   ", r)
degraded_man = [r for r in man_rows if r[4] != "否"]
print("degraded (降级 != 否) in manifests:", len(degraded_man))
for r in degraded_man:
    print("   DEGRADED", r)
print("unreachable URLs listed under 没取到的:", not_found)
print("  by family:", not_found_by_fam)
tiers = {}
for r in man_rows:
    tiers[r[2]] = tiers.get(r[2], 0) + 1
print("tier distribution:", tiers)
backends = {}
for r in man_rows:
    backends[r[3]] = backends.get(r[3], 0) + 1
print("backend distribution:", backends)

print()
print("=" * 70)
print("B. deliverables")
print("=" * 70)

def read(p):
    return open(os.path.join(WS, p), encoding="utf-8").read()

jd = read("output/jd-matrix.md")
ib = read("output/interview-bank.md")
sd = read("output/system-design.md")
rm = read("output/roadmap.md")

REF = re.compile(r"hunt-[a-z]+(?::\d+)?")
FAM = re.compile(r"hunt-[a-z]+")

for name, txt in [("jd-matrix", jd), ("interview-bank", ib), ("system-design", sd), ("roadmap", rm)]:
    refs = [r for r in REF.findall(txt) if r.split(":")[0] in AUTHORIZED]
    fams = [f for f in FAM.findall(txt) if f in AUTHORIZED]
    print(f"{name:16s} chars={len(txt):7d} lines={len(txt.splitlines()):5d} "
          f"ref_mentions={len(refs):5d} distinct_material_refs={len(set(refs)):3d} "
          f"distinct_families={len(set(fams)):3d}")

alltxt = jd + "\n" + ib + "\n" + sd + "\n" + rm
fams_all = set(FAM.findall(alltxt)) & AUTHORIZED
refs_all = {r for r in REF.findall(alltxt) if r.split(":")[0] in AUTHORIZED}
print("ALL distinct material refs (authorized families):", len(refs_all))
print("ALL distinct families (authorized)          :", len(fams_all), sorted(fams_all))
manifest_refs = {r[1] for r in man_rows}
print("cited refs NOT present in any manifest:", sorted(refs_all - manifest_refs))
print("manifest refs never cited in deliverables:", len(manifest_refs - refs_all),
      sorted(manifest_refs - refs_all))

# questions
qs = re.findall(r"^### Q(\d+)[ 　·]", ib, re.M)
print("questions (### Qn ·):", len(qs), "max id:", max(int(x) for x in qs) if qs else None)
print("  unique ids:", len(set(qs)))
hf = re.findall(r"^- \*\*高频\*\*：是", ib, re.M)
print("  marked 高频:是:", len(hf))

# jd matrix table rows
tbl = [l for l in jd.splitlines() if l.startswith("| ") and not re.match(r"^\|\s*-", l)]
print("jd-matrix pipe rows total (incl header):", len(tbl))
body = tbl[1:] if tbl else []
print("jd-matrix body rows:", len(body))
companies = []
for l in body:
    c = l.strip().strip("|").split("|")[0].strip()
    companies.append(c)
from collections import Counter
print("companies in jd body:", Counter(companies))
print("distinct companies:", len(set(companies)))

# system design frameworks
fs = re.findall(r"^## (F\d+)｜", sd, re.M)
print("system-design full frameworks:", len(fs), fs)
quick = re.findall(r"^### (Q\d+)[ 　·]", sd, re.M)
print("system-design quick skeletons (### Qn):", len(quick), quick)

# roadmap stages
st = re.findall(r"^## 阶段 (\d+)", rm, re.M)
print("roadmap stages:", len(st), st)

# degraded sources named in the deliverables
print()
print("degraded / 空壳 / 未取到 mentions per deliverable:")
for name, txt in [("jd", jd), ("ib", ib), ("sd", sd), ("rm", rm)]:
    hits = re.findall(r"[^\n]{0,40}(?:T4 降级|T4\b|空壳|抓取失败|取不到|未取到)[^\n]{0,60}", txt)
    print(f"  {name}: {len(hits)}")
for tok in ["hunt-baidu:4", "hunt-bytedance:4", "hunt-xiaohongshu:4", "hunt-xiaohongshu:5",
            "hunt-xiaohongshu:6", "hunt-microsoft:1", "hunt-openai:1", "hunt-google:1"]:
    print("  token", tok, "in any deliverable:", tok in alltxt)
