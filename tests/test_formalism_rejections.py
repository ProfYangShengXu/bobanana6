"""§形式主义-3：五种拒绝文案统一成「发生了什么 / 下一步 / 例子」。

主判据：5 个 code 各触发一次，模型可见文案必须同时含「下一步：」与「例子：」。
守卫：code 取值集合逐字不变（只改文案，不改分支）。
反例：`next_step='请检查你的输入'` 这类空话必须判红（动词开头 + 具体对象）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl.produce import CandidateFormatError, parse_candidate
from bobanana6.services.rejections import RejectionTextError, render_rejection
from bobanana6.services.workspace import BoundWorkspace, WorkspaceError
from tests.fakes import subtask
from tests.test_services import _AnsweringClient, _merge_io, _state


def _sections(text: str) -> None:
    assert "发生了什么：" in text, text
    assert "下一步：" in text, text
    assert "例子：" in text, text


def test_write_outside_region_is_rendered(tmp_path: Path) -> None:
    io = _merge_io(tmp_path, "{}", None)
    io.workspace = tmp_path / "ws"
    io.workspace.mkdir()
    io.write_region = ("panel.csv",)
    io.frozen_paths = ("other.csv",)
    with pytest.raises(CandidateFormatError) as refused:
        io._persist_files(json.dumps({"files": {"other.csv": ""}}), None)
    assert refused.value.feedback()["code"] == "write_outside_region"
    _sections(refused.value.feedback()["problem"])


def test_frozen_path_is_rendered(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "keep.csv").write_text("x", encoding="utf-8")
    workspace = BoundWorkspace(root=ws, write_region=("out.csv",), frozen_paths=("keep.csv",))
    with pytest.raises(WorkspaceError) as refused:
        workspace.read("keep.csv")
    _sections(str(refused.value))


def test_patch_old_string_is_rendered(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "out.csv").write_text("hello\nworld\n", encoding="utf-8")
    workspace = BoundWorkspace(root=ws, write_region=("out.csv",), frozen_paths=())
    with pytest.raises(WorkspaceError) as refused:
        workspace.patch("out.csv", "not-here", "x")
    _sections(str(refused.value))
    assert "nearby text" in str(refused.value)


def test_json_parse_failure_is_rendered() -> None:
    with pytest.raises(CandidateFormatError) as refused:
        parse_candidate("The answer is: {}", subtask=subtask("T-01", output="panel.csv"), source_id="x")
    assert refused.value.feedback()["code"] == "not_json"
    _sections(refused.value.feedback()["problem"])


def _not_read_io(tmp_path: Path):
    io = _merge_io(tmp_path, "{}", None)
    io._must_read_sources = lambda: True  # type: ignore[method-assign]
    io.read_sources = False
    io.client = _AnsweringClient('{"ref": "panel-c", "rows": []}')
    return io


def test_not_read_is_rendered(tmp_path: Path) -> None:
    """★ CU-BB6-06：第一次不读是**告知**（不是终局）；第二次仍不读才判死。"""
    io = _not_read_io(tmp_path)
    notice = io.produce(_state())
    assert notice.candidate is None and not notice.tool_calls
    _sections(notice.notice)

    with pytest.raises(CandidateFormatError) as refused:
        io.produce(_state())
    assert refused.value.feedback()["code"] == "not_read"
    _sections(refused.value.feedback()["problem"])


def test_a_read_after_the_notice_lets_the_answer_through(tmp_path: Path) -> None:
    """反例的正面：补了一次 `sources.*`（read_sources=True）之后，同一答案必须能过。"""
    io = _not_read_io(tmp_path)
    io.produce(_state())  # first: notice
    io.read_sources = True
    io.read_source_refs = {"panel-c"}  # a successful sources.read ref=panel-c
    proposal = io.produce(_state())
    assert proposal.candidate is not None, proposal


def test_an_empty_next_step_is_rejected() -> None:
    """反例（必须红）：把「下一步」写成「请检查你的输入」这类空话。"""
    with pytest.raises(RejectionTextError):
        render_rejection(
            "frozen_path",
            what="x",
            next_step="请检查你的输入",
            example="files.write path='out.csv' content='...'",
        )
