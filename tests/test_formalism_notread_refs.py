"""§CU-BB6-07：not_read 的 ref 级判据。

只有【壳真的把 statement 内联进 brief】的 ref 才计入已读；仅仅被授权、但没内联、也没真调
`sources.*` 的 ref，答案引用它时仍然必须报 `not_read`。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl.produce import CandidateFormatError
from tests.test_services import _AnsweringClient, _merge_io, _state

_ANSWER = '{"ref": "panel-c", "rows": [{"obligor": "C-001", "amount": 90000.0}]}'


def _io(tmp_path: Path):
    io = _merge_io(tmp_path, "{}", None)
    io._must_read_sources = lambda: True  # type: ignore[method-assign]
    io.read_sources = False
    io.read_source_refs = set()
    io.client = _AnsweringClient(_ANSWER)
    return io


def test_an_inlined_statement_ref_counts_as_read(tmp_path: Path) -> None:
    io = _io(tmp_path)
    io._inlined_source_refs = lambda: {"panel-c"}  # type: ignore[method-assign]
    assert io._read_gate_missing(_ANSWER) is None
    proposal = io.produce(_state())
    assert proposal.candidate is not None, proposal


def test_a_cited_read_ref_is_allowed(tmp_path: Path) -> None:
    io = _io(tmp_path)
    io._inlined_source_refs = lambda: set()  # type: ignore[method-assign]
    io.read_source_refs = {"panel-c"}
    assert io._read_gate_missing(_ANSWER) is None


def test_a_cited_non_inlined_unread_ref_still_reports_not_read(tmp_path: Path) -> None:
    """反例（必须红）：引用了没内联、也没读过的已授权 ref ⇒ 仍 not_read。"""
    io = _io(tmp_path)
    io._inlined_source_refs = lambda: {"some-other-inlined"}  # type: ignore[method-assign]
    assert io._read_gate_missing(_ANSWER) == "panel-c"

    # 第一次是 §3 告知，第二次仍不读 ⇒ CandidateFormatError(not_read)，且点出那个 ref
    notice = io.produce(_state())
    assert notice.candidate is None and not notice.tool_calls
    with pytest.raises(CandidateFormatError) as refused:
        io.produce(_state())
    assert refused.value.feedback()["code"] == "not_read"
    assert "panel-c" in refused.value.feedback()["problem"]


def test_a_prose_answer_falls_back_to_the_old_gate(tmp_path: Path) -> None:
    io = _io(tmp_path)
    io._inlined_source_refs = lambda: set()  # type: ignore[method-assign]
    assert io._read_gate_missing("just prose") == ""
    io.read_sources = True
    assert io._read_gate_missing("just prose") is None
