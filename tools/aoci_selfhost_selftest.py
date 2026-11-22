#!/usr/bin/env python3
"""Self-tests for the self-host driver's deterministic pieces (no model)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO)]

from tools.aoci_selfhost import chunk_candidates  # noqa: E402


def _candidates(paths: list[str]) -> list[dict[str, str]]:
    return [{"path": path, "object_ref": f"code:{path}", "source_sha256": "x"} for path in paths]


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

    print("CHUNK_SELFTEST_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
