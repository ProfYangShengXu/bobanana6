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
