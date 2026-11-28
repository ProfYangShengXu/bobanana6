#!/usr/bin/env bash
# T1-T8 绿 / 红 / 反向 的实际命令与输出（每条都真跑）。
set -u
REPO="/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6"
PY="/root/harborvenv/bin/python"
cd "$REPO" || exit 1
EV="_run/evidence"
rm -rf "$EV"
mkdir -p "$EV"

say() { echo; echo "### $*"; }
run() { echo "\$ $*"; "$@" 2>&1; echo "[exit $?]"; }

say "T1 绿：按声明导出，grammar 与 aoci.meta.txt 逐字节相同"
run "$PY" tools/make_refs.py --spec contracts/refs-aoci.json --out "$EV/ref"
run cmp "$EV/ref/entry-grammar.md" aoci.meta.txt
echo "cmp exit 0 = 逐字节相同"

say "T1 红：aoci 不在 PATH"
cat > "$EV/refs-red.json" <<'JSON'
{"refs":[{"ref":"rules","command":["aoci","index","header","show"],"target":"rules.md"}]}
JSON
echo '$ PATH= python tools/make_refs.py --spec _run/evidence/refs-red.json --out _run/evidence/ref-red'
env PATH= "$PY" tools/make_refs.py --spec "$EV/refs-red.json" --out "$EV/ref-red" 2>&1
echo "[exit $?]"; ls "$EV/ref-red" 2>&1

say "T1 反向：重复运行覆盖而非追加"
printf 'short\n' > "$EV/src.txt"
cat > "$EV/refs-dup.json" <<'JSON'
{"refs":[{"ref":"x","source":"src.txt","target":"x.md"}]}
JSON
"$PY" tools/make_refs.py --spec "$EV/refs-dup.json" --out "$EV/dup" >/dev/null
printf 'a much longer replacement body\n' > "$EV/src.txt"
"$PY" tools/make_refs.py --spec "$EV/refs-dup.json" --out "$EV/dup" >/dev/null
echo -n "content: "; cat "$EV/dup/x.md"; echo -n "bytes: "; wc -c < "$EV/dup/x.md"

say "T2 绿：完整 frame → FRAME_OK"
"$PY" - "$EV" <<'PY'
import json, sys
from pathlib import Path
ev = Path(sys.argv[1]); grammar = Path('aoci.meta.txt').resolve()
base = {"understanding": "这次要为仓库每个源文件写一条 AOCI 条目，交付 entries.json；"
        "判定口径写在 contracts/aoci-batch.yaml 的 constraints 与 tools/check_entries.py。",
        "sources": [{"ref": "grammar", "locator": str(grammar), "purpose": "写条目时对照字段配额与标签表"}],
        "risks": ["E 字母容易按印象写"], "open_questions": []}
(ev / "frame-ok.json").write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
red = dict(base); red["understanding"] = "只有二十个字的理解，明显没有读文件"
(ev / "frame-short.json").write_text(json.dumps(red, ensure_ascii=False), encoding="utf-8")
red = dict(base); red["sources"] = []
(ev / "frame-nosrc.json").write_text(json.dumps(red, ensure_ascii=False), encoding="utf-8")
red = dict(base); red["sources"] = [{"ref": "g", "locator": str(grammar)}]
(ev / "frame-nopurpose.json").write_text(json.dumps(red, ensure_ascii=False), encoding="utf-8")
red = dict(base); red["sources"] = [{"ref": "g", "locator": "/nonexistent/x.md", "purpose": "p"}]
(ev / "frame-nolocator.json").write_text(json.dumps(red, ensure_ascii=False), encoding="utf-8")
red = dict(base); red["open_questions"] = "none"
(ev / "frame-oq-type.json").write_text(json.dumps(red, ensure_ascii=False), encoding="utf-8")
open_q = dict(base); open_q["open_questions"] = ["grammar 里 E 档只给了两档"]
(ev / "frame-open.json").write_text(json.dumps(open_q, ensure_ascii=False), encoding="utf-8")
missing = dict(base); del missing["open_questions"]
(ev / "frame-missing-oq.json").write_text(json.dumps(missing, ensure_ascii=False), encoding="utf-8")
for key, value in (("limits", {"F": 160}), ("tag_rules", {"x": 1}), ("schema", {"y": 1})):
    over = dict(base); over[key] = value
    (ev / f"frame-{key}.json").write_text(json.dumps(over, ensure_ascii=False), encoding="utf-8")
prose = dict(base)
prose["understanding"] = ("这次要按 grammar 写条目，F≤160、E 四档、A/B 字母表都在 grammar 里；"
                          "交付 entries.json，判定口径在 contracts/aoci-batch.yaml 与 tools/check_entries.py。")
(ev / "frame-prose.json").write_text(json.dumps(prose, ensure_ascii=False), encoding="utf-8")
PY
run "$PY" tools/check_frame.py --frame "$EV/frame-ok.json"

say "T2 红：understanding 20 字 / sources 空 / 缺 purpose / locator 不存在 / open_questions 非数组"
for name in frame-short frame-nosrc frame-nopurpose frame-nolocator frame-oq-type; do
  run "$PY" tools/check_frame.py --frame "$EV/$name.json"
done

say "T2 反向：多一个 risks 字段不判红"
run "$PY" tools/check_frame.py --frame "$EV/frame-ok.json"

say "T3 红：limits / tag_rules / schema → overfit"
for key in limits tag_rules schema; do
  run "$PY" tools/check_frame.py --frame "$EV/frame-$key.json"
done

say "T3 反向：understanding 正文提到 F≤160 不判红"
run "$PY" tools/check_frame.py --frame "$EV/frame-prose.json"

say "T4 绿/红/反向：open_questions [] / 非空 / 缺字段"
run "$PY" tools/check_frame.py --frame "$EV/frame-ok.json"
run "$PY" tools/check_frame.py --frame "$EV/frame-open.json"
run "$PY" tools/check_frame.py --frame "$EV/frame-missing-oq.json"

say "T5 绿：执行契约 reference 含 frame"
run "$PY" tools/check_frame.py --contract contracts/aoci-batch.yaml

say "T5 红：没有 reference → contract_violation"
printf 'task_id: x\ngoal: y\nversion: 1\n' > "$EV/contract-noref.yaml"
run "$PY" tools/check_frame.py --contract "$EV/contract-noref.yaml"

say "T5 反向：同时引 grammar / examples 允许"
cat > "$EV/contract-extra.yaml" <<'YAML'
reference:
  - {ref: frame, locator: /x/frame.json}
  - {ref: grammar, locator: /x/entry-grammar.md}
  - {ref: examples, locator: /x/examples.md}
YAML
run "$PY" tools/check_frame.py --contract "$EV/contract-extra.yaml"

say "T5 渲染：reference 展开成 sources（渲染后 task.yaml 仍能被 bb6 解析）"
"$PY" - "$EV" <<'PY'
import sys
sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh
from pathlib import Path
from bobanana6.contract.parser import parse_contract_file
ev = Path(sys.argv[1])
text = sh.render_contract(number=1, count=1, materials=Path('m.txt'), only='a', tags=Path('t.json'))
assert 'reference:' not in text
p = ev / 'rendered-task.yaml'; p.write_text(text, encoding='utf-8')
doc = parse_contract_file(p)
print('sources:', [s.ref for s in doc.contract.sources])
PY

say "T6 绿：412 行 → 素材 E=L，条目也写 L → ENTRIES_OK"
"$PY" - "$EV" <<'PY'
import json, sys
from pathlib import Path
ev = Path(sys.argv[1]); src = ev / 'source412.py'
src.write_text('x = 1\n' * 412, encoding='utf-8')
(ev / 'batch412.json').write_text(json.dumps({'candidates': [{'path': str(src)}]}), encoding='utf-8')
entry = f'{src}[SG5L]: F:读配置并返回 | R:- | A:- | S:缺文件时非零退出'
(ev / 'entries412-L.json').write_text(json.dumps({'entries': [{'path': str(src), 'entry': entry}]}, ensure_ascii=False), encoding='utf-8')
(ev / 'entries412-T.json').write_text(json.dumps({'entries': [{'path': str(src), 'entry': entry.replace('[SG5L]', '[SG5T]')}]}, ensure_ascii=False), encoding='utf-8')
PY
"$PY" - "$EV" <<'PY'
import sys
sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh
from pathlib import Path
ev = Path(sys.argv[1]); src = ev / 'source412.py'
text = sh.render_materials([{'path': str(src), 'object_ref': 'code:x', 'source_sha256': 'sha'}], 1, 1,
                           frame_path=ev / 'frame.json', ref_dir=ev / 'ref')
print(next(line for line in text.splitlines() if line.startswith('=== tags:')))
PY
run "$PY" tools/check_entries.py --batch "$EV/batch412.json" --entries "$EV/entries412-L.json"

say "T6 红：素材 L 但条目写 T → E 与素材不符"
run "$PY" tools/check_entries.py --batch "$EV/batch412.json" --entries "$EV/entries412-T.json"

say "T6 反向：99 行 → T；101 行 → S"
"$PY" - <<'PY'
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location('ce', 'tools/check_entries.py')
ce = importlib.util.module_from_spec(spec); spec.loader.exec_module(ce)
print('99 ->', ce.e_scale_for_lines(99), '| 101 ->', ce.e_scale_for_lines(101),
      '| 412 ->', ce.e_scale_for_lines(412))
PY

say "T7 绿：真 recon trace 里读到的 ref 数 > 0"
"$PY" - <<'PY'
import sys
sys.path[:0] = ['tools']
import check_frame
from pathlib import Path
trace = Path('_run/recon/workspace/.bb6/trace/events.jsonl')
calls = check_frame.read_tool_calls(trace)
refs = [Path('_run/ref/entry-grammar.md'), Path('_run/ref/rules.md'), Path('_run/ref/examples.md')]
print('trace tool calls:', len(calls))
print('ref reads:', check_frame.count_ref_reads(refs, calls, ref_names=['grammar', 'rules', 'examples']))
print('problems:', check_frame.check_recon_reads(refs, calls, ref_names=['grammar', 'rules', 'examples']))
PY

say "T7 红：0 次读取 → empty_recon"
"$PY" - <<'PY'
import sys
sys.path[:0] = ['tools']
import check_frame
from pathlib import Path
target = Path('_run/ref/entry-grammar.md')
print(check_frame.check_recon_reads([target], []))
PY

say "T7 反向：同一文件读 3 次不判红（只记账）"
"$PY" - <<'PY'
import sys
sys.path[:0] = ['tools']
import check_frame
from pathlib import Path
target = Path('_run/ref/entry-grammar.md')
calls = [{'tool': 'read', 'arguments': str(target)} for _ in range(3)]
print('count:', check_frame.count_ref_reads([target], calls))
print('problems:', check_frame.check_recon_reads([target], calls))
PY

say "T8 绿：BB6_FRAME_STAGE=0 走旧路径（不导出 ref、不跑 recon）"
BB6_FRAME_STAGE=0 "$PY" - <<'PY'
import sys
sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh
from pathlib import Path
called = []
def produce(p):
    called.append(p); return ({}, [])
print('enabled:', sh.frame_stage_enabled())
print('maybe_frame_stage:', sh.maybe_frame_stage(candidates=[], frame_dir=Path('_run/evidence/frame-off'),
      refs_spec=Path('contracts/refs-aoci.json'), produce=produce))
print('producer called:', called)
print('ref dir exists:', Path('_run/evidence/frame-off/ref').exists())
PY

say "T8 反向：开关开着但 frame 校验失败 → 不许静默回退"
BB6_FRAME_STAGE=1 "$PY" - <<'PY'
import sys
sys.path[:0] = ['src', 'tools']
import aoci_selfhost as sh
from pathlib import Path
def produce(p):
    return ({'understanding': 'too short'}, [{'tool': 'read', 'arguments': str(p.parent / 'ref' / 'entry-grammar.md')}])
try:
    sh.maybe_frame_stage(candidates=[], frame_dir=Path('_run/evidence/frame-bad'),
                         refs_spec=Path('contracts/refs-aoci.json'), produce=produce)
except sh.FrameStageError as exc:
    print('FrameStageError:', exc)
PY
