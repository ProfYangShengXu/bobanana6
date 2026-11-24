import json, glob, os, re

store = {}
for p in sorted(glob.glob('_shell/tool-call_*.txt')):
    try:
        raw = open(p, encoding='utf-8').read()
    except Exception:
        continue
    # find json objects embedded
    for m in re.finditer(r'\{"ref": "hunt-projects:3".*', raw):
        s = m.group(0)
        try:
            obj = json.loads(s)
        except Exception:
            continue
        for ln in obj.get('lines', []):
            store[ln['line']] = ln['text']

lo, hi = 272, 928
with open('digest.txt', 'w', encoding='utf-8') as f:
    for n in range(lo, hi + 1):
        if n in store:
            t = store[n].strip()
            if t:
                f.write(f"{n}|{t[:88]}\n")
print('lines captured:', len([n for n in store if lo <= n <= hi]), 'of', hi - lo + 1)
print('file lines:', sum(1 for _ in open('digest.txt', encoding='utf-8')))
