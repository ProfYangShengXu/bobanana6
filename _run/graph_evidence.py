import hashlib, json, os, sys, tempfile
from pathlib import Path
sys.path[:0] = ['src', '.']

from bobanana6.contract import parse_contract, parse_contract_file
from bobanana6.contract.parser import ContractParseError
from bobanana6.core.model import Constraint
from bobanana6.core.split import declared_layers
from bobanana6.decompose import BlockBudget, Decomposer, graph_split_enabled
from bobanana6.decompose import strategies as sm
from bobanana6.decompose.budget import BlockBudget as BB
from bobanana6.decompose.strategies import split_by_field, split_by_graph, split_by_module
from bobanana6.assemble_impl.produce import node_usage_notes
from bobanana6.services.ci import _plan_document
from bobanana6.ontology import load_ontology

EXAM = Path('/mnt/c/Users/45140/Desktop/code/exam-prep/contracts/exam-csc3170-lec07/task.yaml')
if not EXAM.is_file():
    EXAM = Path('C:/Users/45140/Desktop/code/exam-prep/contracts/exam-csc3170-lec07/task.yaml')
ONTO = load_ontology('''domain: exam
version: "2026.1"
concepts:
  lecture_id: {label: id, kind: entity}
  sections: {label: n, kind: measure}
  chars: {label: c, kind: measure}
  x: {label: x, kind: entity}
units: {}
''')
def snap(plan):
    return [(b.id, list(b.inputs), b.output, list(b.output_fields), b.mode, b.axis,
             list(b.verifies), list(b.check_refs)) for b in plan.subtasks]
def show(label, value):
    print(f'[{label}] {value}')

def constraint(target='doc', cid='C1'):
    return Constraint(id=cid, kind='presence', target=target, spec={'min_rows': 1}, rationale='r')

def nodes_text(tmp, merge='never', compress='plain', extra=''):
    (tmp/'lecture.txt').write_text('l\n'*200, encoding='utf-8')
    (tmp/'style.md').write_text('s\n'*20, encoding='utf-8')
    return f'''task_id: graph-1
goal: write doc
version: 1
{extra}nodes:
  - {{kind: material, ref: lecture, locator: "{tmp/'lecture.txt'}", cut: none, merge: {merge}, compress: {compress}}}
  - {{kind: material, ref: style, locator: "{tmp/'style.md'}", cut: none, merge: {merge}, compress: {compress}}}
  - {{kind: product, ref: doc, schema: {{sections: int}}}}
constraints:
  hard:
    - {{id: C1, kind: presence, target: doc, spec: {{min_rows: 1}}, rationale: r}}
'''

print('== T1 legacy equivalence (exam-csc3170-lec07) ==')
doc = parse_contract_file(EXAM)
os.environ['GRAPH_SPLIT'] = '1'
old = Decomposer(strategy='source', constraints=doc.hard).split(doc.contract, ONTO)
new = Decomposer(strategy='graph', constraints=doc.hard).split(doc.contract, ONTO)
show('old_blocks', snap(old))
show('new_blocks', snap(new))
show('T1_equal', snap(old) == snap(new))
show('T1_plan_document_equal', _plan_document(old) == _plan_document(new))
show('T1_count', len(new.subtasks))
try:
    parse_contract('''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}}
''', source='red')
except ContractParseError as exc:
    show('T1_red', str(exc).split(': ', 1)[-1])
show('T1_reverse_read_blocks', sum(1 for b in new.subtasks if b.mode == 'read'))

print('== T2 merge policy ==')
for merge in ('never', 'auto'):
    tmp = Path(tempfile.mkdtemp())
    d = parse_contract(nodes_text(tmp, merge), source='t')
    plan = Decomposer(strategy='graph', constraints=(constraint(),), block_budget=BB(max_chars=100000)).split(d.contract, ONTO)
    show(f'merge_{merge}', snap(plan))
try:
    tmp = Path(tempfile.mkdtemp()); (tmp/'m.txt').write_text('x\n')
    parse_contract(f'''task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: "{tmp/'m.txt'}", cut: none}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
''', source='red')
except ContractParseError as exc:
    show('T2_red', str(exc).split(': ', 1)[-1])

print('== T3 check target ==')
try:
    parse_contract('''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, cut: bytes}
''', source='red')
except ContractParseError as exc:
    show('T3_red_bytes', str(exc).split(': ', 1)[-1])
try:
    parse_contract('''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}}
constraints:
  hard:
    - {id: C, kind: presence, target: m, spec: {min_rows: 1}, rationale: r}
''', source='red')
except ContractParseError as exc:
    show('T3_red_material_target', str(exc).split(': ', 1)[-1])

print('== T4 acyclic order ==')
tmp = Path(tempfile.mkdtemp()); (tmp/'a.txt').write_text('a\n')
d4 = parse_contract(f'''task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: a, locator: "{tmp/'a.txt'}", cut: none, merge: never}}
  - {{kind: product, ref: b, schema: {{x: str}}, depends_on: [a]}}
  - {{kind: product, ref: c, schema: {{x: str}}, depends_on: [b]}}
''', source='t')
show('T4_layers', declared_layers(d4.contract))
show('T4_write_order', [b.output for b in split_by_graph(d4.contract, ONTO).subtasks if b.mode == 'write'])
for name, body in (
    ('T4_red_cycle', '''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: a, schema: {x: str}, depends_on: [b]}
  - {kind: product, ref: b, schema: {x: str}, depends_on: [a]}
'''),
    ('T4_red_undeclared', '''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, depends_on: [ghost]}
''')):
    try:
        parse_contract(body, source='red')
    except ContractParseError as exc:
        show(name, str(exc).split(': ', 1)[-1])

print('== T5 heterogeneous parts ==')
tmp = Path(tempfile.mkdtemp()); (tmp/'p.txt').write_text('p\n'); (tmp/'t.txt').write_text('t\n')
d5 = parse_contract(f'''task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: p1, locator: "{tmp/'p.txt'}", cut: none, merge: never, compress: plain}}
  - {{kind: material, ref: p2, locator: "{tmp/'t.txt'}", cut: none, merge: never, compress: toc}}
  - {{kind: product, ref: out, schema: {{x: str}}}}
''', source='t')
plan5 = split_by_graph(d5.contract, ONTO)
show('T5_interfaces', dict(plan5.interfaces))
show('T5_write_expects', dict([b for b in plan5.subtasks if b.mode == 'write'][0].expects))
old_fields = sm._PART_FIELDS['toc']; sm._PART_FIELDS['toc'] = sm._PART_FIELDS['plain']
try:
    split_by_graph(d5.contract, ONTO)
except ValueError as exc:
    show('T5_red_collapsed', str(exc))
finally:
    sm._PART_FIELDS['toc'] = old_fields

print('== T6 legacy strategy mapping ==')
for strategy in ('module', 'field'):
    old6 = (split_by_field(doc.contract, ONTO) if strategy == 'field'
            else split_by_module(doc.contract, ONTO, None))
    new6 = split_by_graph(doc.contract, ONTO, strategy=strategy)
    show(f'T6_{strategy}_equal', snap(old6) == snap(new6))
    show(f'T6_{strategy}_blocks', [b.id for b in new6.subtasks])
show('T6_nodes_contract_explicit', d5.contract.explicit_nodes)

print('== T7 notes -> guidance ==')
show('T7_sha_equal', hashlib.sha256(doc.contract.notes.encode()).hexdigest()
     == hashlib.sha256(doc.contract.product_nodes[0].guidance.encode()).hexdigest())
show('T7_digits_notes', __import__('re').findall(r'\d+', doc.contract.notes))
show('T7_digits_guidance', __import__('re').findall(r'\d+', doc.contract.product_nodes[0].guidance))

print('== T8 switch off / identical old path ==')
os.environ.pop('GRAPH_SPLIT', None)
show('T8_default_enabled', graph_split_enabled())
p1 = Decomposer(strategy='source', constraints=doc.hard).split(doc.contract, ONTO)
p2 = Decomposer(strategy='source', constraints=doc.hard).split(doc.contract, ONTO)
show('T8_two_runs_identical', snap(p1) == snap(p2))
show('T8_plan_json_identical', json.dumps(_plan_document(p1), sort_keys=True, ensure_ascii=False) == json.dumps(_plan_document(p2), sort_keys=True, ensure_ascii=False))

print('== T10 desc injection ==')
tmp = Path(tempfile.mkdtemp()); (tmp/'m.txt').write_text('m\n')
d10 = parse_contract(f'''task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: "{tmp/'m.txt'}", cut: none, merge: never, desc: "结构照它，内容一句都不许抄"}}
  - {{kind: product, ref: p, schema: {{x: str}}, depends_on: [m], desc: "这是最终产物"}}
''', source='t')
show('T10_read_notes', node_usage_notes(d10.contract, ('m',)))
show('T10_write_notes', node_usage_notes(d10.contract, ('p', 'm')))
try:
    parse_contract(f'''task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: x, cut: none, merge: never, desc: "{'长'*81}"}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
''', source='red')
except ContractParseError as exc:
    show('T10_red_over80', str(exc).split(': ', 1)[-1])
try:
    parse_contract('''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, guidance: "整体先读源再写产物", desc: "整体先读源再写产物"}
''', source='red')
except ContractParseError as exc:
    show('T10_red_duplicate', str(exc).split(': ', 1)[-1])
try:
    parse_contract('''task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never, desc: "本讲讲哈希冲突的三种解法：链地址、开放定址、再哈希"}
  - {kind: product, ref: p, schema: {x: str}}
''', source='red')
except ContractParseError as exc:
    show('T10_red_content', str(exc).split(': ', 1)[-1])
legacy10 = parse_contract('''task_id: t
goal: g
version: 1
sources:
  - {ref: m, locator: x}
deliverables:
  - {name: p, schema: {x: str}}
''', source='t')
show('T10_reverse_empty', node_usage_notes(legacy10.contract, ()))
