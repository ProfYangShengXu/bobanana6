"""C7: the floor -- a later candidate replaces an earlier one only by proof.

The first candidate that passes every assertion is adopted. A later candidate
that passes the same set (different wording, no new check) is recorded as
``drop`` in ``keep.txt`` and may not replace the earlier one. With ``--floor``
off no comparison happens and no file is written.
"""

from __future__ import annotations

from pathlib import Path

from bobanana6.core.floor import Attempt, render_keep, select
from tests.test_reflection import _runner_at


def test_the_first_fully_passing_candidate_is_adopted() -> None:
    decision = select([Attempt(0, frozenset({"C-1", "C-2"}), 2)])
    assert decision.adopted == 0
    assert decision.entries == ("kept   attempt-0   2/2 checks",)


def test_a_candidate_that_adds_no_check_is_dropped() -> None:
    decision = select(
        [Attempt(0, frozenset({"C-1"}), 2), Attempt(1, frozenset({"C-1"}), 2)]
    )
    assert decision.adopted == 0
    assert any(line.startswith("drop   attempt-1") for line in decision.entries)
    assert "no new check passed" in decision.entries[-1]


def test_a_candidate_that_passes_a_new_check_replaces_the_old_one() -> None:
    decision = select(
        [Attempt(0, frozenset({"C-1"}), 2), Attempt(1, frozenset({"C-1", "C-2"}), 2)]
    )
    assert decision.adopted == 1
    assert decision.entries[0].startswith("kept   attempt-0")
    assert "replaced by attempt-1" in decision.entries[0]
    assert decision.entries[-1].startswith("kept   attempt-1")


def test_keep_file_shape_is_the_documented_pair() -> None:
    decision = select(
        [Attempt(0, frozenset({"C-1", "C-2"}), 3), Attempt(1, frozenset({"C-1", "C-2"}), 3)]
    )
    rendered = render_keep("T-01", decision)
    assert rendered.startswith("[T-01]\n")
    assert "kept   attempt-0   2/3 checks" in rendered
    assert "drop   attempt-1   2/3 checks" in rendered


def test_floor_on_writes_keep_txt_after_a_reflection(tmp_path: Path) -> None:
    runner, client = _runner_at(tmp_path, 2, "changing")
    runner.floor = True
    result = runner.run()

    assert result.ok is True
    keep = (tmp_path / "reports" / "keep.txt").read_text(encoding="utf-8")
    assert keep.startswith("[T-01]")
    assert "kept   attempt-0" in keep
    # attempt-1 changed nothing (same 0/2) ⇒ dropped; attempt-2 passed everything.
    assert "drop   attempt-1   0/2 checks" in keep
    assert "kept   attempt-2   2/2 checks" in keep
    assert client.attempts == 3


def test_floor_off_writes_no_file(tmp_path: Path) -> None:
    runner, client = _runner_at(tmp_path, 2, "changing")
    result = runner.run()
    assert result.ok is True
    assert not (tmp_path / "reports" / "keep.txt").exists()
    assert client.attempts == 3


def test_the_floor_flag_is_off_by_default() -> None:
    from bobanana6.cli import _parser

    assert _parser().parse_args(["run", "task.yaml"]).floor is False
    assert _parser().parse_args(["run", "task.yaml", "--floor"]).floor is True
