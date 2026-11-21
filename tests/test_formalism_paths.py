"""§形式主义③/④：答案 `files` 与工具面的路径归一。

工作区内的绝对路径 = 报坐标，不是越权；工作区外 / `..` 仍是安全边界。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl.produce import CandidateFormatError, parse_candidate
from tests.fakes import subtask


def _answer(files: dict[str, str]) -> str:
    return json.dumps(
        {
            "ref": "problem",
            "columns": [{"name": "x", "dtype": "str"}],
            "rows": [{"x": "1"}],
            "files": files,
        }
    )


def _parse(files: dict[str, str], *, root: Path | None):
    return parse_candidate(
        _answer(files),
        subtask=subtask("T-01", output="out.csv"),
        source_id="s",
        authorized_sources=("problem",),
        read_own_sources=True,
        workspace_root=root,
    )


def test_an_absolute_path_inside_the_workspace_is_folded(tmp_path: Path) -> None:
    candidate = _parse({str(tmp_path / "out" / "x.py"): "print(1)\n"}, root=tmp_path)
    assert set(candidate.files) == {"out/x.py"}, candidate.files


def test_a_relative_path_is_unchanged(tmp_path: Path) -> None:
    candidate = _parse({"out/x.py": "print(1)\n"}, root=tmp_path)
    assert set(candidate.files) == {"out/x.py"}


def test_an_absolute_path_outside_the_workspace_is_still_refused(tmp_path: Path) -> None:
    with pytest.raises(CandidateFormatError) as refused:
        _parse({"/etc/passwd": "x"}, root=tmp_path)
    assert refused.value.feedback()["code"] == "file_path_not_relative"
    assert "not inside the workspace" in refused.value.feedback()["problem"]


def test_a_dotdot_path_is_still_refused(tmp_path: Path) -> None:
    with pytest.raises(CandidateFormatError) as refused:
        _parse({"../escape.py": "x"}, root=tmp_path)
    assert refused.value.feedback()["code"] == "file_path_escapes"


# --------------------------------------------------------------------------- #
# ④ 工具面：files.* 与 shell 重定向共用同一个归一函数
# --------------------------------------------------------------------------- #

from bobanana6.services.workspace import BoundWorkspace, WorkspaceError, _workspace_relative_target


def test_an_absolute_tool_path_inside_the_workspace_is_folded(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    workspace = BoundWorkspace(root=root, write_region=("out.md",), frozen_paths=())
    written = workspace.write(str(root / "out.md"), "x")
    assert written["path"] == "out.md", written
    assert written["path_corrected_from"] == str(root / "out.md"), written
    assert (root / "out.md").read_text(encoding="utf-8") == "x"


def test_an_absolute_tool_path_outside_the_workspace_is_still_refused(tmp_path: Path) -> None:
    workspace = BoundWorkspace(root=tmp_path / "ws", write_region=("out.md",), frozen_paths=())
    with pytest.raises(WorkspaceError) as refused:
        workspace.write("/etc/passwd", "x")
    assert "must be relative to the workspace" in str(refused.value)


def test_shell_redirect_and_files_share_one_normalizer(tmp_path: Path) -> None:
    from bobanana6.services.workspace import workspace_relative_path

    target = str(tmp_path / "ws" / "out" / "x.md")
    assert workspace_relative_path(target, tmp_path / "ws") == _workspace_relative_target(
        target, tmp_path / "ws"
    )


# --------------------------------------------------------------------------- #
# ⑤ files 总量超限：硬拦不变，但要点名 append 逃生口
# --------------------------------------------------------------------------- #

from bobanana6.assemble_impl.produce import MAX_CODE_BYTES


def test_a_too_large_files_payload_names_the_append_escape(tmp_path: Path) -> None:
    big = "x" * (MAX_CODE_BYTES + 1)
    with pytest.raises(CandidateFormatError) as refused:
        _parse({"out/big.py": big}, root=tmp_path)
    feedback = refused.value.feedback()
    assert feedback["code"] == "files_too_large"
    assert str(MAX_CODE_BYTES + 1) in feedback["problem"], feedback
    assert str(MAX_CODE_BYTES) in feedback["problem"], feedback
    assert "append=true" in feedback["problem"], feedback
    assert "files:" in feedback["expected"], feedback


# --------------------------------------------------------------------------- #
# ⑥ 单次 files.write 超限：正文先落盘，模型能接着写；落盘文件不是产物
# --------------------------------------------------------------------------- #

import re

from bobanana6.services.workspace import MAX_WRITE_BYTES, WorkspaceLedger


def _oversize() -> str:
    return "x" * (MAX_WRITE_BYTES + 1)


def test_a_rejected_oversize_write_keeps_the_text_and_points_at_it(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    workspace = BoundWorkspace(root=root, write_region=("out.md",), frozen_paths=())
    with pytest.raises(WorkspaceError) as refused:
        workspace.write("out.md", _oversize())
    message = str(refused.value)
    assert ".bb6-rejected/" in message, message
    assert "append=false" in message, message
    assert "append=true" in message, message
    matched = re.search(r"kept at '([^']+)'", message)
    assert matched, message
    assert (root / matched.group(1)).read_text(encoding="utf-8") == _oversize()


def test_the_spilled_text_is_not_a_product(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    ledger = WorkspaceLedger(root=root, region=("out.md",))
    ledger.note_use()
    workspace = BoundWorkspace(
        root=root, write_region=("out.md",), frozen_paths=(), ledger=ledger
    )
    with pytest.raises(WorkspaceError):
        workspace.write("out.md", _oversize())
    assert ledger.changed() == (), ledger.changed()
