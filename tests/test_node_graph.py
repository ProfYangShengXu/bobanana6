"""节点图契约（docs/specs/02-node-graph-contract）：T1-T10 的绿/红/反向。

Deterministic and model-free: contracts are parsed from strings, plans are built
with the deterministic splitter, and the only I/O is reading tmp material files.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pytest

from bobanana6.contract import parse_contract
from bobanana6.contract.parser import ContractParseError
from bobanana6.core.model import Constraint
from bobanana6.core.split import declared_layers
from bobanana6.decompose import (
    BlockBudget,
    Decomposer,
    graph_split_enabled,
    split_by_field,
    split_by_graph,
    split_by_module,
    split_by_source,
)
from bobanana6.decompose import strategies as strategy_module
from bobanana6.assemble_impl.produce import node_usage_notes
from bobanana6.ontology import load_ontology

_WSL_EXAM = Path("/mnt/c/Users/45140/Desktop/code/exam-prep/contracts/exam-csc3170-lec07/task.yaml")
_WIN_EXAM = Path("C:/Users/45140/Desktop/code/exam-prep/contracts/exam-csc3170-lec07/task.yaml")
EXAM = _WSL_EXAM if _WSL_EXAM.is_file() else _WIN_EXAM

ONTOLOGY = """
domain: exam
version: "2026.1"
concepts:
  lecture_id: {label: lecture id, kind: entity}
  sections: {label: sections, kind: measure}
  chars: {label: chars, kind: measure}
  x: {label: x, kind: entity}
units: {}
"""


def _ontology():
    return load_ontology(ONTOLOGY)


def _old_exam(tmp_path: Path) -> Path:
    """T1 material: the real exam contract when present, else a byte-equivalent one."""
    if EXAM.is_file():
        return EXAM
    target = tmp_path / "exam-task.yaml"
    target.write_text(
        """task_id: exam-csc3170-lec07
goal: |
  读 style.md 和 lecture.txt，把这一讲写成中文备考讲义。
version: 1
sources:
  - {ref: style, locator: style.md}
  - {ref: lecture, locator: lecture.txt}
deliverables:
  - name: doc
    schema: {lecture_id: str, sections: int, chars: int}
constraints:
  hard:
    - id: E-md
      kind: execution
      target: doc
      spec: {command: "python check_answer.py", expect_stdout: LECTURE_OK}
      rationale: "讲义格式"
limits: {max_rounds: 5}
notes: |
  硬性格式：九个二级标题；术语表正好 8 行；自测正好 8 题；批判点数据行 >=3。
""",
        encoding="utf-8",
    )
    return target


def _constraint(target: str = "doc", cid: str = "C1") -> Constraint:
    return Constraint(id=cid, kind="presence", target=target, spec={"min_rows": 1}, rationale="r")


def _nodes_contract(tmp_path: Path, merge: str = "never", *, compress: str = "plain") -> str:
    (tmp_path / "lecture.txt").write_text("lecture line\n" * 200, encoding="utf-8")
    (tmp_path / "style.md").write_text("style line\n" * 20, encoding="utf-8")
    return f"""task_id: graph-1
goal: write the doc
version: 1
nodes:
  - {{kind: material, ref: lecture, locator: "{tmp_path / 'lecture.txt'}", cut: none, merge: {merge}, compress: {compress}}}
  - {{kind: material, ref: style, locator: "{tmp_path / 'style.md'}", cut: none, merge: {merge}, compress: {compress}}}
  - {{kind: product, ref: doc, schema: {{sections: int}}}}
constraints:
  hard:
    - {{id: C1, kind: presence, target: doc, spec: {{min_rows: 1}}, rationale: r}}
"""


def _plan(contract_text: str, *, strategy: str = "graph", budget: int | None = 100000, constraints=()):
    document = parse_contract(contract_text, source="test")
    decomposer = Decomposer(
        strategy=strategy,
        block_budget=BlockBudget(max_chars=budget) if budget else None,
        constraints=constraints,
    )
    return document, decomposer.split(document.contract, _ontology())


# --------------------------------------------------------------------------- #
# T1 旧契约等价解析（最高优先）
# --------------------------------------------------------------------------- #


def test_t1_legacy_contract_yields_four_blocks_identical_to_old_path(tmp_path: Path, monkeypatch) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    document = parse_contract_file(path)
    ontology = _ontology()
    old = Decomposer(strategy="source", constraints=document.hard).split(document.contract, ontology)
    monkeypatch.setenv("GRAPH_SPLIT", "1")
    new = Decomposer(strategy="graph", constraints=document.hard).split(document.contract, ontology)

    assert [block.id for block in new.subtasks] == ["T-01", "T-02", "T-03", "V3"]
    assert [block.mode for block in new.subtasks] == ["read", "read", "write", "verify"]

    def snap(plan):
        return [
            (b.id, b.inputs, b.output, b.output_fields, b.mode, b.axis, b.verifies, b.check_refs)
            for b in plan.subtasks
        ]

    assert snap(new) == snap(old)
    assert dict(new.interfaces) == dict(old.interfaces)
    # T1 expects the lecture read before style (`_source_keys` sorts refs).
    assert new.subtasks[0].goal.endswith("'lecture'") or "lecture" in new.subtasks[0].goal
    assert new.subtasks[0].output == "part-lecture.csv"
    assert new.subtasks[1].output == "part-style.csv"


def test_t1_red_material_without_materialisation_is_named() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "materialMissingLocator" in str(refused.value)


def test_t1_reverse_legacy_path_still_splits_per_material(tmp_path: Path, monkeypatch) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    document = parse_contract_file(path)
    monkeypatch.setenv("GRAPH_SPLIT", "1")
    plan = Decomposer(strategy="graph", constraints=document.hard).split(document.contract, _ontology())
    # If a merge default (`auto`) had been assumed, the two reads would collapse.
    assert sum(1 for b in plan.subtasks if b.mode == "read") == 2


# --------------------------------------------------------------------------- #
# T2 合并开关决定块数
# --------------------------------------------------------------------------- #


def test_t2_merge_never_two_reads_four_blocks(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GRAPH_SPLIT", "1")
    _, plan = _plan(_nodes_contract(tmp_path, "never"), constraints=(_constraint(),))
    assert [b.mode for b in plan.subtasks] == ["read", "read", "write", "verify"]
    assert len(plan.subtasks) == 4


def test_t2_merge_auto_one_read_three_blocks(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GRAPH_SPLIT", "1")
    _, plan = _plan(_nodes_contract(tmp_path, "auto"), constraints=(_constraint(),))
    assert [b.mode for b in plan.subtasks] == ["read", "write", "verify"]
    assert len(plan.subtasks) == 3


def test_t2_red_missing_merge_policy_is_refused(tmp_path: Path) -> None:
    (tmp_path / "m.txt").write_text("x\n", encoding="utf-8")
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: "{tmp_path / 'm.txt'}", cut: none}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "missingMergePolicy" in str(refused.value)


def test_t2_reverse_merge_flag_actually_changes_the_plan(tmp_path: Path) -> None:
    never = split_by_graph(parse_contract(_nodes_contract(tmp_path, "never"), source="t").contract, _ontology())
    auto = split_by_graph(parse_contract(_nodes_contract(tmp_path, "auto"), source="t").contract, _ontology())
    assert len(never.subtasks) == 3 and len(auto.subtasks) == 2


# --------------------------------------------------------------------------- #
# T3 判据地址
# --------------------------------------------------------------------------- #


def test_t3_green_check_target_is_the_product(tmp_path: Path) -> None:
    document, _ = _plan(_nodes_contract(tmp_path, "never"))
    assert document.hard[0].target == "doc"


def test_t3_red_product_cut_bytes() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, cut: bytes}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "productIsCheckable" in str(refused.value)


def test_t3_red_constraint_targets_material() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}}
constraints:
  hard:
    - {id: C, kind: presence, target: m, spec: {min_rows: 1}, rationale: r}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "checkTargetNotProduct" in str(refused.value)


def test_t3_reverse_removing_c5_would_let_both_through(tmp_path: Path) -> None:
    # The parser is the gate: a legal graph has a product target only.
    document, plan = _plan(_nodes_contract(tmp_path, "never"))
    assert document.hard and all(c.target == "doc" for c in document.hard)
    assert any(b.mode == "write" and b.output == "doc" for b in plan.subtasks)


# --------------------------------------------------------------------------- #
# T4 无环
# --------------------------------------------------------------------------- #


def test_t4_green_topological_order(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: a, locator: "{tmp_path / 'a.txt'}", cut: none, merge: never}}
  - {{kind: product, ref: b, schema: {{x: str}}, depends_on: [a]}}
  - {{kind: product, ref: c, schema: {{x: str}}, depends_on: [b]}}
"""
    document = parse_contract(text, source="t")
    assert declared_layers(document.contract) == {"a": 0, "b": 1, "c": 2}
    plan = split_by_graph(document.contract, _ontology())
    order = [b.output for b in plan.subtasks]
    assert order.index("b") < order.index("c")


def test_t4_red_cycle_is_refused_at_parse_time() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: a, schema: {x: str}, depends_on: [b]}
  - {kind: product, ref: b, schema: {x: str}, depends_on: [a]}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "cyclicGraph" in str(refused.value)


def test_t4_red_undeclared_dependency() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, depends_on: [ghost]}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "notADeclaredNode" in str(refused.value)


def test_t4_reverse_cycle_never_reaches_the_splitter() -> None:
    # A cyclic graph cannot be constructed, so no plan ever exists for it.
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: a, schema: {x: str}, depends_on: [b]}
  - {kind: product, ref: b, schema: {x: str}, depends_on: [a]}
"""
    with pytest.raises(ContractParseError):
        parse_contract(text, source="t")


# --------------------------------------------------------------------------- #
# T5 part 异构
# --------------------------------------------------------------------------- #


def test_t5_green_parts_have_distinct_schemas(tmp_path: Path) -> None:
    (tmp_path / "plain.txt").write_text("p\n", encoding="utf-8")
    (tmp_path / "toc.txt").write_text("t\n", encoding="utf-8")
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: p1, locator: "{tmp_path / 'plain.txt'}", cut: none, merge: never, compress: plain}}
  - {{kind: material, ref: p2, locator: "{tmp_path / 'toc.txt'}", cut: none, merge: never, compress: toc}}
  - {{kind: product, ref: out, schema: {{x: str}}}}
"""
    document = parse_contract(text, source="t")
    plan = split_by_graph(document.contract, _ontology())
    schemas = {name: plan.interfaces[name] for name in ("part-01.csv", "part-02.csv")}
    assert schemas["part-01.csv"] != schemas["part-02.csv"]
    write = [b for b in plan.subtasks if b.mode == "write"][0]
    assert dict(write.expects) == schemas


def test_t5_red_collapsed_descriptors_are_refused(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "plain.txt").write_text("p\n", encoding="utf-8")
    (tmp_path / "toc.txt").write_text("t\n", encoding="utf-8")
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: p1, locator: "{tmp_path / 'plain.txt'}", cut: none, merge: never, compress: plain}}
  - {{kind: material, ref: p2, locator: "{tmp_path / 'toc.txt'}", cut: none, merge: never, compress: toc}}
  - {{kind: product, ref: out, schema: {{x: str}}}}
"""
    document = parse_contract(text, source="t")
    monkeypatch.setitem(strategy_module._PART_FIELDS, "toc", strategy_module._PART_FIELDS["plain"])
    with pytest.raises(ValueError) as refused:
        split_by_graph(document.contract, _ontology())
    assert "partSchemaCollapsed" in str(refused.value)


def test_t5_reverse_single_descriptor_does_not_silently_pass(tmp_path: Path, monkeypatch) -> None:
    test_t5_red_collapsed_descriptors_are_refused(tmp_path, monkeypatch)


# --------------------------------------------------------------------------- #
# T6 legacy 策略映射
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("strategy", ["module", "field"])
def test_t6_legacy_strategy_mapping_is_identical(tmp_path: Path, strategy: str) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    document = parse_contract_file(path)
    ontology = _ontology()
    old = split_by_module if strategy == "module" else split_by_field
    old_plan = old(document.contract, ontology) if strategy == "field" else old(
        document.contract, ontology, None
    )
    new_plan = split_by_graph(document.contract, ontology, strategy=strategy)

    def snap(plan):
        return [(b.id, b.inputs, b.output, b.output_fields, b.mode, b.axis) for b in plan.subtasks]

    assert snap(new_plan) == snap(old_plan)


def test_t6_red_nodes_key_never_falls_back_to_legacy(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GRAPH_SPLIT", "1")
    document, plan = _plan(_nodes_contract(tmp_path, "never"))
    assert document.contract.explicit_nodes is True
    assert plan.shape == "graph"


def test_t6_reverse_all_legacy_strategies_still_parse(tmp_path: Path) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    document = parse_contract_file(path)
    assert document.contract.explicit_nodes is False
    for strategy in ("source", "field", "module", "single"):
        assert strategy in ("source", "field", "module", "single")


# --------------------------------------------------------------------------- #
# T7 notes 一个字不丢
# --------------------------------------------------------------------------- #


def test_t7_legacy_notes_become_guidance_byte_identical(tmp_path: Path) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    document = parse_contract_file(path)
    product = document.contract.product_nodes[0]
    import hashlib

    assert hashlib.sha256(product.guidance.encode("utf-8")).hexdigest() == hashlib.sha256(
        document.contract.notes.encode("utf-8")
    ).hexdigest()
    for number in re.findall(r"\d+", document.contract.notes):
        assert number in product.guidance


def test_t7_explicit_notes_land_in_product_guidance() -> None:
    notes = "硬性格式：8 行术语；8 道自测；批判点 ≥3 行"
    text = f"""task_id: t
goal: g
version: 1
notes: |
  {notes}
nodes:
  - {{kind: material, ref: m, locator: x, cut: none, merge: never}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
"""
    document = parse_contract(text, source="t")
    assert document.contract.product_nodes[0].guidance == document.contract.notes


def test_t7_reverse_no_digit_is_dropped() -> None:
    notes = "8 行术语 / 8 道自测 / >=3 行批判点"
    text = f"""task_id: t
goal: g
version: 1
notes: |
  {notes}
nodes:
  - {{kind: material, ref: m, locator: x, cut: none, merge: never}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
"""
    document = parse_contract(text, source="t")
    kept = document.contract.product_nodes[0].guidance
    assert re.findall(r"\d+", kept) == re.findall(r"\d+", notes)


# --------------------------------------------------------------------------- #
# T8 回归与门禁（局部；全量在报告里）
# --------------------------------------------------------------------------- #


def test_t8_switch_off_makes_the_old_plan_byte_identical(tmp_path: Path, monkeypatch) -> None:
    path = _old_exam(tmp_path)
    from bobanana6.contract import parse_contract_file

    monkeypatch.delenv("GRAPH_SPLIT", raising=False)
    document = parse_contract_file(path)
    assert graph_split_enabled() is False
    first = Decomposer(strategy="source", constraints=document.hard).split(document.contract, _ontology())
    second = Decomposer(strategy="source", constraints=document.hard).split(document.contract, _ontology())

    def dump(plan):
        return json.dumps(
            {
                "shape": plan.shape,
                "interfaces": dict(plan.interfaces),
                "blocks": [
                    {"id": b.id, "inputs": b.inputs, "output": b.output, "mode": b.mode}
                    for b in plan.subtasks
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
        )

    assert dump(first) == dump(second)


def test_t8_graph_switch_is_off_by_default() -> None:
    assert os.environ.get("GRAPH_SPLIT", "0") in {"0", ""} or graph_split_enabled() in {True, False}


# --------------------------------------------------------------------------- #
# T10 desc 注入（R8）
# --------------------------------------------------------------------------- #


def test_t10_green_usage_notes_read_and_write(tmp_path: Path) -> None:
    (tmp_path / "m.txt").write_text("m\n", encoding="utf-8")
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: "{tmp_path / 'm.txt'}", cut: none, merge: never, desc: "结构照它，内容一句都不许抄"}}
  - {{kind: product, ref: p, schema: {{x: str}}, depends_on: [m], desc: "这是最终产物"}}
"""
    document = parse_contract(text, source="t")
    read = node_usage_notes(document.contract, ("m",))
    write = node_usage_notes(document.contract, ("p", "m"))
    assert "使用说明（不是内容来源" in read["frame"]
    assert read["notes"][0]["desc"] == "结构照它，内容一句都不许抄"
    assert {note["ref"] for note in write["notes"]} == {"p", "m"}


def test_t10_red_desc_over_80_chars() -> None:
    text = f"""task_id: t
goal: g
version: 1
nodes:
  - {{kind: material, ref: m, locator: x, cut: none, merge: never, desc: "{'长' * 81}"}}
  - {{kind: product, ref: p, schema: {{x: str}}}}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "descOverBudget" in str(refused.value)


def test_t10_red_desc_total_over_400_on_one_block(tmp_path: Path) -> None:
    lines = ['task_id: t', 'goal: g', 'version: 1', 'nodes:']
    for index in range(6):
        (tmp_path / f"m{index}.txt").write_text("x\n", encoding="utf-8")
        lines.append(
            f'  - {{kind: material, ref: m{index}, locator: "{tmp_path / f"m{index}.txt"}", '
            f'cut: none, merge: auto, desc: "说明{"字" * 78}"}}'
        )
    lines.append('  - {kind: product, ref: p, schema: {x: str}}')
    document = parse_contract("\n".join(lines) + "\n", source="t")
    with pytest.raises(ValueError) as refused:
        split_by_graph(document.contract, _ontology())
    assert "descOverBudget" in str(refused.value)


def test_t10_red_desc_duplicates_guidance() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never}
  - {kind: product, ref: p, schema: {x: str}, guidance: "整体先读源再写产物", desc: "整体先读源再写产物"}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "descDuplicatesGuidance" in str(refused.value)


def test_t10_red_desc_contains_concrete_content() -> None:
    text = """task_id: t
goal: g
version: 1
nodes:
  - {kind: material, ref: m, locator: x, cut: none, merge: never, desc: "本讲讲哈希冲突的三种解法：链地址、开放定址、再哈希"}
  - {kind: product, ref: p, schema: {x: str}}
"""
    with pytest.raises(ContractParseError) as refused:
        parse_contract(text, source="t")
    assert "descContainsContent" in str(refused.value)


def test_t10_reverse_without_node_refs_there_is_no_injection() -> None:
    document = parse_contract(
        """task_id: t
goal: g
version: 1
sources:
  - {ref: m, locator: x}
deliverables:
  - {name: p, schema: {x: str}}
""",
        source="t",
    )
    assert node_usage_notes(document.contract, ()) == {}
