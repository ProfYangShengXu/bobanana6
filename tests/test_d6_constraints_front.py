"""D6: task-level hard constraints render into <constraints> before <engine>."""

from __future__ import annotations

from pathlib import Path

import pytest

from bobanana6.assemble_impl.produce import render_constraint_checklist
from bobanana6.contract import parse_contract
from bobanana6.contract.parser import ContractParseError
from tests.test_services import _SchemaRefusingClient, _produce_io, _state

BASE = """
task_id: t-d6
goal: build the panel
deliverables:
  - {name: out.csv, schema: {obligor: str, pd: float}}
sources:
  - {ref: src-1, locator: panel.csv}
constraints:
  hard:
    - {id: C-1, kind: presence, target: "*", spec: {min_rows: 1}, rationale: "no empty panels"}
"""

CHECKLIST = """
  checklist:
    - rule: "单行格式：<path>[ABC E]: F:… | R:… | A:… | S:…"
      example: "cli.py[EG7T]: F:入口 | R:- | A:main | S:…"
      counter: "三行分开写"
    - rule: "F 不超过 160 字"
      example: "F: 一句话说清职责"
      counter: "F 写 300 字含函数清单"
"""


def _document(text: str):
    return parse_contract(text)


def test_a_contract_without_a_checklist_renders_nothing(tmp_path: Path) -> None:
    document = _document(BASE)
    io = _produce_io(tmp_path, _SchemaRefusingClient(), contract_document=document.contract)
    system = io.prompt(_state())[0]["content"]
    assert "<constraints>" not in system


def test_a_checklist_renders_before_engine(tmp_path: Path) -> None:
    document = _document(BASE + CHECKLIST)
    assert len(document.contract.checklist) == 2
    io = _produce_io(tmp_path, _SchemaRefusingClient(), contract_document=document.contract)
    system = io.prompt(_state())[0]["content"]
    assert "<constraints>" in system
    assert system.index("<constraints>") < system.index("<engine>")
    assert "单行格式" in system and "正例" in system and "反例" in system


def test_an_item_without_an_example_is_refused_at_parse_time() -> None:
    with pytest.raises(ContractParseError) as caught:
        _document(BASE + """
  checklist:
    - rule: "缺正例"
      counter: "不许"
""")
    assert "example" in str(caught.value)


def test_the_renderer_is_empty_for_no_items() -> None:
    document = _document(BASE)
    assert render_constraint_checklist(document.contract) == ""
