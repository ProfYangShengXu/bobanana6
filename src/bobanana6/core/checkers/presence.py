"""`presence` -- the deliverable exists and reaches a minimum row count."""

from __future__ import annotations

from ..model import Candidate, Constraint
from .base import CheckContext, CheckOutcome, artifact_for, fail, ok

KIND = "presence"


def check(constraint: Constraint, candidate: Candidate, context: CheckContext) -> CheckOutcome:
    artifact = artifact_for(constraint, candidate)
    if artifact is None:
        return fail(constraint, f"artifact for target {constraint.target!r} not found")
    #: ★ spec 03 R2：文档型交付物 —— 存在性 =「文件有正文」，不是行数。
    #: 正文由外侧从磁盘读进 `Artifact.text`（core 不读盘）；这里只判它空了没有。
    #: `min_chars` 只作参考（软），不拒收 —— 与 `reference/judgement.md` §2 同一条口径。
    if constraint.spec.get("mode") == "document":
        text = artifact.text or ""
        if not text.strip():
            return fail(constraint, f"{artifact.name!r} is present but empty: the document has no text")
        target = constraint.spec.get("min_chars", 0)  # blame: fail-open — 0 = 未声明的体量目标，只进 detail 不拒收
        note = ""
        if isinstance(target, int) and target > 0 and len(text) < target:
            note = f"; {len(text)} chars is below the declared target {target} (soft, not a failure)"
        return ok(constraint, f"{artifact.name!r} present as a document ({len(text)} chars){note}")
    min_rows = constraint.spec.get("min_rows", 0)  # blame: fail-open — ★该改成 1，但受"不动 core/"约束（§五①）：spec 没写 min_rows 时该约束**恒过**（>= 0 行永远成立）
    if not isinstance(min_rows, int) or min_rows < 0:
        return fail(constraint, "spec.min_rows must be a non-negative integer")
    if artifact.row_count < min_rows:
        return fail(constraint, f"{artifact.name!r} has {artifact.row_count} rows, needs >= {min_rows}")
    return ok(constraint, f"{artifact.name!r} present with {artifact.row_count} rows")
