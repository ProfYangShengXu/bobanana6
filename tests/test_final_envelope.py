"""答案入口的 ``{"final": "<json object>"}`` 信封：严格四条件 + 四条反例。

拆包是入口处独立的一步（`unwrap_final_envelope`），`parse_candidate` 一字未改。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl.final_envelope import FinalEnvelopeError, unwrap_final_envelope
from bobanana6.assemble_impl.produce import CandidateFormatError, parse_candidate
from tests.fakes import subtask
from tests.test_services import _AnsweringClient, _merge_io, _state

_VALID_INNER = '{"ref": "panel-c", "rows": [{"obligor": "C-001", "amount": 90000.0}]}'


def _envelope(inner: str) -> str:
    return "Some prose before it. " + json.dumps({"final": inner}, ensure_ascii=False)


def test_a_strict_envelope_with_prose_is_unwrapped() -> None:
    assert unwrap_final_envelope(_envelope(_VALID_INNER)) == _VALID_INNER


def test_non_string_final_is_not_unwrapped() -> None:
    with pytest.raises(FinalEnvelopeError):
        unwrap_final_envelope('{"final": 123}')
    with pytest.raises(FinalEnvelopeError):
        unwrap_final_envelope('{"final": ["not", "text"]}')


def test_prose_that_only_mentions_final_is_not_an_envelope() -> None:
    text = "Tests pass. Ready to give the final answer with a fix summary."
    assert unwrap_final_envelope(text) == text


def test_two_envelopes_are_ambiguous_and_refused() -> None:
    with pytest.raises(FinalEnvelopeError):
        unwrap_final_envelope(_envelope(_VALID_INNER) + _envelope(_VALID_INNER))
    nested = json.dumps({"final": '{"final": "{\\"a\\": 1}"}'})
    with pytest.raises(FinalEnvelopeError):
        unwrap_final_envelope(nested)


def test_inner_invalid_is_reported_by_the_original_parse() -> None:
    """拆了也必须被原有 parse 判死：错误是内层的（missing_ref），不是 not_json。"""
    inner = unwrap_final_envelope('{"final": "{\\"a\\": 1}"}')
    with pytest.raises(CandidateFormatError) as refused:
        parse_candidate(
            inner,
            subtask=subtask("T-01", output="out.csv"),
            source_id="s",
            authorized_sources=("problem",),
            read_own_sources=True,
        )
    assert refused.value.feedback()["code"] != "not_json"
    assert refused.value.feedback()["code"] == "missing_ref"


def test_prose_that_only_mentions_final_still_fails_as_not_json() -> None:
    with pytest.raises(CandidateFormatError) as refused:
        parse_candidate(
            "Tests pass. Ready to give the final answer with a fix summary.",
            subtask=subtask("T-01", output="out.csv"),
            source_id="s",
        )
    assert refused.value.feedback()["code"] == "not_json"


# --------------------------------------------------------------------------- #
# produce 入口：合法包能到候选；非字符串包仍 not_json
# --------------------------------------------------------------------------- #


def _io(tmp_path: Path, text: str):
    io = _merge_io(tmp_path, "{}", None)
    io.read_sources = True
    io.read_source_refs = {"panel-c"}
    io.client = _AnsweringClient(text)
    return io


def test_a_final_envelope_reaches_the_candidate(tmp_path: Path) -> None:
    io = _io(tmp_path, _envelope(_VALID_INNER))
    proposal = io.produce(_state())
    assert proposal.candidate is not None, proposal


def test_a_non_string_final_envelope_still_reports_not_json(tmp_path: Path) -> None:
    io = _io(tmp_path, '{"final": 123}')
    with pytest.raises(CandidateFormatError) as refused:
        io.produce(_state())
    assert refused.value.feedback()["code"] == "not_json"
