import pathlib, re

t = pathlib.Path('output/roadmap.md').read_text(encoding='utf-8')
print('chars', len(t))
print('h2/h3 headings', len(re.findall(r'^#{2,3}\s+\S', t, re.M)))
stages = re.findall(r'^## 阶段 (\d)', t, re.M)
print('stages', len(stages), stages)
for tag in ['学什么', '为什么', '过关', '耗时']:
    print(tag, len(re.findall(tag, t)))
refs = re.findall(r'hunt-[a-z]+(?::\d+)?:\d+', t)
print('refs total', len(refs), 'unique', len(set(refs)))
print('companies', sorted({r.split(':')[0] for r in refs}))
q = re.findall(r'Q\d{3}', t)
print('Q refs', len(q), 'unique', len(set(q)))
f = sorted({x for x in re.findall(r'\bF\d{1,2}\b', t)})
print('F refs', f)
