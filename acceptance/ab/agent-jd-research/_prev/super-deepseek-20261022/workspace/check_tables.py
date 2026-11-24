import re
lines = open("output/system-design.md", encoding="utf-8").read().split("\n")
blocks, cur, in_code = [], [], False
for i, ln in enumerate(lines):
    if ln.strip().startswith("```"):
        in_code = not in_code
        continue
    if not in_code and ln.strip().startswith("|"):
        cur.append((i + 1, ln))
    else:
        if cur:
            blocks.append(cur)
            cur = []
if cur:
    blocks.append(cur)
for b in blocks:
    counts = {ln.count("|") for _, ln in b}
    print(f"table @line {b[0][0]}: rows={len(b)} pipecounts={sorted(counts)} {'OK' if len(counts)==1 else 'RAGGED'}")
