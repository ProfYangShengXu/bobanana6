import json
d = json.load(open('_tmp/part-01.json'))
texts = [r['text'] for r in d['rows']]
print('rows', len(texts), 'textchars', sum(len(t) for t in texts))
out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
print('jsonchars', len(out))
for t in texts:
    print(len(t), t[:24])
