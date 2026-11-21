"""§形式主义-2：块末写区外的旁文件，从「连坐」改成「具名忽略」。

红（改前）：一个合格的候选 + 块末留下 `_tmp.json` ⇒ `CandidateFormatError`
（`frozen_paths is None` 时 `may_write` 退化成"不在写区就拒"）。
绿（改后）：候选 passed、`files` 里没有 `_tmp.json`、`ignored_artifacts` 记下它。
反例：撞到 frozen（别人的交付物 / 任务来源）仍必须硬拒 —— 安全边界不许松。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl.produce import CandidateFormatError
from bobanana6.core.model import Artifact, Candidate
from bobanana6.services.workspace import WorkspaceLedger, WriteBudget
from tests.test_services import _merge_io


def _candidate() -> Candidate:
    return Candidate(
        subtask_id="T-04",
        source_id="panel-c",
        artifacts=(Artifact(name="panel.csv", rows=({"obligor": "C-001"},)),),
    )


def _wire(tmp_path: Path, *, frozen_paths):
    io = _merge_io(tmp_path, "{}", None)
    ws = tmp_path / "ws"
    ws.mkdir()
    ledger = WorkspaceLedger(root=ws)
    ledger.note_use()
    io.workspace = ws
    io.ledger = ledger
    io.write_budget = WriteBudget()
    io.write_region = ("panel.csv",)
    io.frozen_paths = frozen_paths
    return io, ws


def test_a_temp_file_at_block_end_no_longer_kills_the_candidate(tmp_path: Path) -> None:
    io, ws = _wire(tmp_path, frozen_paths=None)
    (ws / "_tmp.json").write_text("{}", encoding="utf-8")

    result = io._reconcile_workspace(_candidate(), "{}")

    assert "_tmp.json" not in result.files, result.files
    assert io.ignored_artifacts == ["_tmp.json"], io.ignored_artifacts


def test_the_frozen_boundary_still_hard_rejects(tmp_path: Path) -> None:
    """反例（必须红）：别人的交付物 / 任务来源，一个字节都不许改。"""
    io, ws = _wire(tmp_path, frozen_paths=("other/out.csv",))
    (ws / "other").mkdir()
    (ws / "other" / "out.csv").write_text("x", encoding="utf-8")

    with pytest.raises(CandidateFormatError) as refused:
        io._reconcile_workspace(_candidate(), "{}")
    assert refused.value.feedback()["code"] == "write_outside_region"
    assert "frozen" in refused.value.feedback()["problem"]
    assert "cannot be changed" in refused.value.feedback()["problem"]
    assert io.ignored_artifacts == []
