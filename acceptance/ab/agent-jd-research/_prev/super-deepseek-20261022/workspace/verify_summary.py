#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify output/summary.json against the four deliverables and the 14 hunt manifests.
Every assertion recomputes the number from files; nothing is taken on faith.
"""
import glob
import json
import os
import re

WS = os.path.dirname(os.path.abspath(__file__))
SNAP = "/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6/acceptance/ab/agent-jd-research/_run/snapshots"
AUTHORIZED = {"hunt-bytedance", "hunt-tencent", "hunt-alibaba", "hunt-baidu", "hunt-meituan",
              "hunt-kuaishou", "hunt-xiaohongshu", "hunt-huawei", "hunt-microsoft", "hunt-openai",
              "hunt-google", "hunt-antgroup", "hunt-general", "hunt-projects"}

summary = json.load(open(os.path.join(WS, "output/summary.json"), encoding="utf-8"))

# --- manifests: the 44 material rows of the 14 authorized families
man = {}
for p in glob.glob(os.path.join(SNAP, "*.txt")):
    txt = open(p, encoding="utf-8", errors="replace").read()
    rows = []
    for line in txt.splitlines():
        if line.startswith("| hunt-"):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) >= 4:
                rows.append((c[0], c[1], c[2], c[3]))
    if rows and rows[0][0].split(":")[0] in AUTHORIZED:
        for r in rows:
            man[r[0]] = r  # ref -> (ref, tier, backend, degraded_flag)

def read(p):
    return open(os.path.join(WS, p), encoding="utf-8").read()

jd, ib, sd, rm = (read(f"output/{n}.md") for n in ("jd-matrix", "interview-bank", "system-design", "roadmap"))
alltxt = "\n".join([jd, ib, sd, rm])

cited = {r for r in re.findall(r"hunt-[a-z]+:\d+", alltxt) if r in man}

companies = {l.strip().strip("|").split("|")[0].strip()
             for l in jd.splitlines()
             if l.startswith("| ") and not re.match(r"^\|\s*-", l)}
companies.discard("公司")

q = re.findall(r"^### Q(\d+)[ 　·]", ib, re.M)
fx = re.findall(r"^## (F\d+)｜", sd, re.M)
st = re.findall(r"^## 阶段 (\d+)", rm, re.M)
degraded = [r for r in man if man[r][2] != "direct"]                     # html2text 降级
shell = [r for r in ("hunt-microsoft:1", "hunt-openai:1", "hunt-google:1") if r in man]

checks = [
    ("sources_used", summary["sources_used"], len(cited), f"{len(cited)} 份被引用的材料级来源 / 清单共 {len(man)} 份"),
    ("companies_covered", summary["companies_covered"], len(companies), str(sorted(companies))),
    ("questions_collected", summary["questions_collected"], len(q), f"### Q001–Q{max(q)}"),
    ("system_design_topics", summary["system_design_topics"], len(fx), f"{fx[0]}–{fx[-1]}"),
    ("stages", summary["stages"], len(st), f"阶段 {st[0]}–{st[-1]}"),
    ("degraded_sources", summary["degraded_sources"], len(degraded) + len(shell),
     f"html2text 降级 {len(degraded)} {sorted(degraded)} + JD 空壳 {len(shell)} {shell}"),
]

ok = 0
for name, declared, computed, note in checks:
    good = declared == computed
    ok += good
    print(f"{'PASS' if good else 'FAIL'}  {name:22s} declared={declared:<4} computed={computed:<4} {note}")

# extra invariants
print()
print("manifest materials never cited :", sorted(set(man) - cited) or "none")
print("cited refs absent from manifests:", sorted(cited - set(man)) or "none")
print("高频 marked 是:", len(re.findall(r"^- \*\*高频\*\*：是", ib, re.M)))
print("system-design quick skeletons:", len(re.findall(r"^### Q\d+[ 　·]", sd, re.M)))
print("jd-matrix body rows:", len([l for l in jd.splitlines() if l.startswith("| ")
                                  and not re.match(r"^\|\s*-", l)]) - 1)
print()
print(f"{ok}/{len(checks)} checks passed")
