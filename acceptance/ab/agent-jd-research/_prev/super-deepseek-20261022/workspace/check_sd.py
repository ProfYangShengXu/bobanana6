import re, json, collections

p = "output/system-design.md"
t = open(p, encoding="utf-8").read()

fws = re.findall(r"^## (F\d+)｜(.+)$", t, re.M)
qs = re.findall(r"^### (Q\d+) (.+)$", t, re.M)
print("frameworks:", len(fws))
for k, v in fws:
    print("  ", k, v[:40])
print("quick skeletons:", len(qs), [a for a, _ in qs])

cites = re.findall(r"`(hunt-[a-z]+(?::\d+)?(?::\d+(?:-\d+)?)?)`", t)
print("citation tokens:", len(cites), "unique:", len(set(cites)))
ids = collections.Counter()
bad = []
src = re.compile(r"^(hunt-[a-z]+)(?::\d+)?(?::\d+(?:-\d+)?)?$")
authorized = set("""hunt-bytedance hunt-tencent hunt-alibaba hunt-baidu hunt-meituan hunt-kuaishou
hunt-xiaohongshu hunt-huawei hunt-microsoft hunt-openai hunt-google hunt-antgroup hunt-general
hunt-projects""".split())
for c in set(cites):
    m = src.match(c)
    if not m:
        bad.append(c)
        continue
    ids[m.group(1)] += 1
print("bad tokens:", bad)
print("per-source citations:")
for k, v in sorted(ids.items()):
    print("  ", k, v, "OK" if k in authorized else "NOT AUTHORIZED")

print("lines:", t.count("\n") + 1, "chars:", len(t), "bytes:", len(t.encode()))
for token in ["TODO", "待补", "占位", "xxx", "示例值"]:
    print("token", token, "->", t.count(token))
print("headings h2:", len(re.findall(r"^## ", t, re.M)), "h3:", len(re.findall(r"^### ", t, re.M)))
