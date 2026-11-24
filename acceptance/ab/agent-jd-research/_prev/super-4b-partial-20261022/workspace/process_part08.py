import json

# 读取 hunt projects:1 lines 346-695
with open('_shell/tool-01a161ed5f2e32c1aa64ffdc-90248-69819a-0067.txt', 'r', encoding='utf-8') as f:
    data1 = json.load(f)

# 读取 hunt projects:2 lines 1-331
with open('_shell/tool-01a161ed7dd090e76625bbb7-90248-69819a-0069.txt', 'r', encoding='utf-8') as f:
    data2 = json.load(f)

# 收集所有项目相关行
all_rows = []

# 处理 hunt-projects:1 - 使用 lines
for line in data1['lines']:
    line_num = line['line']
    text = line['text'].strip()
    if '项目' in text or 'Agent' in text or 'RAG' in text or '检索' in text:
        all_rows.append({'ref': 'hunt-projects:1', 'line': line_num, 'text': text})

# 处理 hunt-projects:2 - 使用 matches
for match in data2['matches']:
    line_num = match['line']
    text = match['text'].strip()
    if '项目' in text or 'Agent' in text or 'LangGraph' in text or 'Supervisor' in text:
        # 合并上下文
        context_text = ''
        for ctx in match.get('context', []):
            if ctx.get('match') and ctx['match']:
                context_text += str(ctx) + ' '
        all_rows.append({'ref': 'hunt-projects:2', 'line': line_num, 'text': text})

# 写 CSV
with open('output/part-08.csv', 'w', encoding='utf-8') as f:
    f.write('text,line,ref\n')
    for row in all_rows:
        f.write(f'{row["text"]},{row["line"]},{row["ref"]}\n')

print(f'Total rows: {len(all_rows)}')