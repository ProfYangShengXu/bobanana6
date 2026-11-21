"""The floor (C7): a later candidate may replace an earlier one only by proof.

The rule is deliberately narrow: the first candidate that passes **every**
assertion is adopted, and a later candidate replaces it only when it passes a
check the earlier one did not. "Different wording, same passing set" is not an
improvement -- it is churn, and it is recorded as ``drop`` in ``keep.txt``.

This module is a pure selector (zero model, zero IO); the runner writes the
decision file. Keeping the comparison here makes the rule directly testable and
keeps the ``core/`` layer free of decisions about where files live.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

__all__ = ["Attempt", "FloorDecision", "render_keep", "select"]


@dataclass(frozen=True)
class Attempt:
    """One candidate's passing set, in attempt order."""

    index: int
    passed: frozenset[str]
    total: int

    @property
    def line(self) -> str:
        return f"{len(self.passed)}/{self.total} checks"


@dataclass(frozen=True)
class FloorDecision:
    adopted: int
    #: ``keep.txt`` lines, one per attempt (the adopted line comes first).
    entries: tuple[str, ...] = ()  # blame: whitelist — 只写决策记录，不参与判定


def select(attempts: Sequence[Attempt]) -> FloorDecision:
    """Choose the candidate to keep; never rewards a candidate for re-wording."""
    if not attempts:
        return FloorDecision(adopted=-1, entries=())
    first = attempts[0]
    if len(first.passed) >= first.total:
        return FloorDecision(adopted=first.index, entries=(f"kept   attempt-{first.index}   {first.line}",))

    adopted = first
    lines = [f"kept   attempt-{first.index}   {first.line}"]
    adopted_line = 0
    for attempt in attempts[1:]:
        if attempt.passed - adopted.passed:
            lines[adopted_line] = (
                f"kept   attempt-{adopted.index}   {adopted.line}   "
                f"(replaced by attempt-{attempt.index}: {len(attempt.passed)}/{attempt.total} checks)"
            )
            adopted = attempt
            adopted_line = len(lines)
            lines.append(f"kept   attempt-{attempt.index}   {attempt.line}")
        else:
            lines.append(
                f"drop   attempt-{attempt.index}   {attempt.line}   "
                f"(same {len(attempt.passed)}, no new check passed)"
            )
    return FloorDecision(adopted=adopted.index, entries=tuple(lines))


def render_keep(block_id: str, decision: FloorDecision) -> str:
    """One block's keep.txt section (headers keep multi-block runs readable)."""
    body = "\n".join(decision.entries)
    return f"[{block_id}]\n{body}\n"
