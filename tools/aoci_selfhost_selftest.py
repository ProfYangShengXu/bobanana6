#!/usr/bin/env python3
"""Self-tests for the self-host driver's deterministic pieces (no model)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO)]

from tools.aoci_selfhost import (  # noqa: E402
    apply_file_limit,
    chunk_candidates,
    derive_remaining,
    parse_submit_result,
    submit_succeeded,
)


def _candidates(paths: list[str]) -> list[dict[str, str]]:
    return [{"path": path, "object_ref": f"code:{path}", "source_sha256": "x"} for path in paths]


def _batch(count: int = 33, total: int = 199, remaining: int = 166) -> dict:
    return {
        "authoring_batch": {"included": count, "remaining": remaining, "total_targets": total},
        "candidates": _candidates([f"file-{index}.py" for index in range(count)]),
    }


def _check_bookkeeping() -> None:
    # --limit-files: the receipt must use the truncated candidate count, and a
    # truncated batch must never look like a complete machine batch.
    batch = _batch()
    limited, receipt = apply_file_limit(batch, 2)
    assert receipt == {
        "truncated": True,
        "limit_files": 2,
        "candidates_before": 33,
        "candidates_after": 2,
        "included": 2,
        "remaining": 197,
    }, receipt
    assert len(limited["candidates"]) == 2
    assert limited["authoring_batch"]["included"] == 2
    assert limited["authoring_batch"]["remaining"] == 197
    assert limited["authoring_batch"]["complete_candidate_set_for_current_batch"] is False
    # the original machine batch is untouched
    assert len(batch["candidates"]) == 33
    assert batch["authoring_batch"]["included"] == 33

    # remaining must follow accepted, not the frozen summary.remaining
    assert derive_remaining(total=199, included=33, remaining_before=166, accepted=33) == 166
    assert derive_remaining(total=199, included=33, remaining_before=166, accepted=2) == 197
    assert derive_remaining(total=199, included=31, remaining_before=166, accepted=31) == 166
    assert derive_remaining(total=None, included=31, remaining_before=166, accepted=10) == 187

    # submit success: rc=0 is not enough; stopped/applied=0 must fail loudly
    stopped = (
        '{\n  "status": "stopped",\n  "attempted": 31,\n  "applied": 0,\n'
        '  "findings": [{"code": "code_candidate_batch_incomplete"}]\n}\n'
        'status           : stopped\nrepair_required  : False\n'
    )
    parsed = parse_submit_result(stopped)
    assert parsed is not None and parsed["status"] == "stopped", parsed
    assert submit_succeeded(parsed, 0)[0] is False
    assert submit_succeeded({"status": "applied", "applied": 0}, 0)[0] is False
    assert submit_succeeded({"status": "applied", "applied": 33}, 0)[0] is True
    assert submit_succeeded({"status": "applied", "applied": 33}, 1)[0] is False


def main() -> int:
    small = _candidates(["tools/aoci_mcp.py", "tools/check_entries.py", "tools/aoci_selfhost.py", "pyproject.toml", ".gitattributes"])
    chunks = chunk_candidates(small, chars=14000, files=5)
    assert len(chunks) <= 2, f"5 small candidates must not become {len(chunks)} chunks"
    assert all(len(chunk) >= 3 for chunk in chunks) or len(chunks) == 1, [len(c) for c in chunks]
    assert sum(len(chunk) for chunk in chunks) == 5

    # five large files must not degrade into five one-file chunks
    large = _candidates(["AGENTS.md"] * 5)
    large_chunks = chunk_candidates(large, chars=6000, files=5)
    assert len(large_chunks) <= 2, f"large candidates became {len(large_chunks)} chunks"
    assert sum(len(chunk) for chunk in large_chunks) == 5

    # 7 files with files_per_chunk=3 -> 2 balanced chunks (4/3), never 3/2/2
    seven = _candidates(["pyproject.toml"] * 7)
    seven_chunks = chunk_candidates(seven, chars=14000, files=3)
    assert len(seven_chunks) == 2, [len(c) for c in seven_chunks]
    assert min(len(chunk) for chunk in seven_chunks) >= 3

    # 20 small files with files_per_chunk=5 -> 4 chunks of 5
    twenty = _candidates(["tools/aoci_mcp.py"] * 20)
    twenty_chunks = chunk_candidates(twenty, chars=100000, files=5)
    assert len(twenty_chunks) == 4, [len(c) for c in twenty_chunks]
    assert all(len(chunk) == 5 for chunk in twenty_chunks)

    _check_bookkeeping()

    print("CHUNK_SELFTEST_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
