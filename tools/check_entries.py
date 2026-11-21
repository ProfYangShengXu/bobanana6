#!/usr/bin/env python3
"""Deterministic gate for one AOCI authoring batch (zero model).

It compares a candidate entries file against the machine-issued batch and checks
the structural rules the MCP server would otherwise only report after a submit:

  1. exactly one entry per batch candidate (or per --only subset);
  2. each entry is one line: ``<path>[<A><B><C><E>]: F:... | R:... | A:... | S:...``;
  3. quotas: F<=160, R<=360 chars / <=8 items, A<=400 / <=6, S by C band;
  4. every R item is ``-`` or ``code:<path>`` (or ``database://...``);
  5. an empty anchor is allowed, but S may not be ``-`` when C>=7.

On success it prints ``ENTRIES_OK`` (the contract's execution marker) and exits 0.
On failure every problem is printed to stderr with the entry path and the expected
shape, and the exit code is 1.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ENTRY_RE = re.compile(
    r"^(?P<path>[^\[\]]+)\[(?P<tags>[A-Z0-9]{4})\]: "
    r"F:(?P<f>.*?) \| R:(?P<r>.*?) \| A:(?P<a>.*?) \| S:(?P<s>.*)$"
)

S_QUOTA = {
    9: 600,
    8: 600,
    7: 200,
    6: 200,
    5: 200,
    4: 200,
    3: 50,
    2: 50,
    1: 50,
}
R_MAX_CHARS = 360
R_MAX_ITEMS = 8
A_MAX_CHARS = 400
A_MAX_ITEMS = 6
F_MAX_CHARS = 160


def _problems_for_entry(expected_path: str, entry: str) -> list[str]:
    problems: list[str] = []
    match = ENTRY_RE.match(entry)
    if not match:
        return [
            (
                f"{expected_path}: malformed entry; expected "
                "`<path>[<A><B><C><E>]: F:... | R:... | A:... | S:...`"
            )
        ]
    if match.group("path").strip() != expected_path:
        problems.append(
            f"{expected_path}: entry header names {match.group('path').strip()!r}, "
            f"expected {expected_path!r}"
        )
    tags = match.group("tags")
    c = int(tags[2])
    f, r, a, s = (
        match.group("f").strip(),
        match.group("r").strip(),
        match.group("a").strip(),
        match.group("s").strip(),
    )
    if not f:
        problems.append(f"{expected_path}: F is empty")
    if len(f) > F_MAX_CHARS:
        problems.append(f"{expected_path}: F is {len(f)} chars > {F_MAX_CHARS}")
    if len(r) > R_MAX_CHARS:
        problems.append(f"{expected_path}: R is {len(r)} chars > {R_MAX_CHARS}")
    if len(a) > A_MAX_CHARS:
        problems.append(f"{expected_path}: A is {len(a)} chars > {A_MAX_CHARS}")
    if len(s) > S_QUOTA.get(c, 50):
        problems.append(
            f"{expected_path}: S is {len(s)} chars > {S_QUOTA.get(c, 50)} (C{c} band)"
        )
    if r != "-":
        items = [item.strip() for item in r.split(",") if item.strip()]
        if len(items) > R_MAX_ITEMS:
            problems.append(f"{expected_path}: R has {len(items)} items > {R_MAX_ITEMS}")
        for item in items:
            if not item.startswith(("code:", "database://")):
                problems.append(
                    f"{expected_path}: R item {item!r} is neither `-` nor `code:<path>`"
                )
    if a != "-":
        items = [item.strip() for item in a.split(",") if item.strip()]
        if len(items) > A_MAX_ITEMS:
            problems.append(f"{expected_path}: A has {len(items)} items > {A_MAX_ITEMS}")
    if c >= 7 and s == "-":
        problems.append(f"{expected_path}: S is `-` but C{c} requires evidence (C>=7)")
    for field, value in (("F", f), ("R", r), ("A", a), ("S", s)):
        if "|" in value:
            problems.append(f"{expected_path}: {field} contains `|`, which splits the entry")
    return problems


def load_entries(path: Path) -> list[dict[str, str]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    entries = document.get("entries") if isinstance(document, dict) else document
    if not isinstance(entries, list):
        raise SystemExit(f"check_entries: {path} must be {{\"entries\": [...]}}")
    return [entry for entry in entries if isinstance(entry, dict)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch", required=True)
    parser.add_argument("--entries", required=True)
    parser.add_argument(
        "--only",
        default="",
        help="comma-separated subset of candidate paths/refs (for a per-chunk run)",
    )
    parser.add_argument(
        "--tags",
        default="",
        help="JSON map path -> four tag letters, needed when entries are structured",
    )
    args = parser.parse_args(argv)

    batch = json.loads(Path(args.batch).read_text(encoding="utf-8"))
    candidates = batch.get("candidates") or []
    expected = {}
    for candidate in candidates:
        ref = str(candidate.get("object_ref") or candidate.get("path"))
        expected[str(candidate.get("path"))] = ref
    only = {item.strip() for item in args.only.split(",") if item.strip()}
    if only:
        expected = {path: ref for path, ref in expected.items() if ref in only or path in only}

    entries = load_entries(Path(args.entries))
    tags = json.loads(Path(args.tags).read_text(encoding="utf-8")) if args.tags else {}
    problems: list[str] = []
    seen: set[str] = set()
    for item in entries:
        path = str(item.get("path") or "")
        if path not in expected:
            problems.append(f"{path or '<empty>'}: not a candidate in the requested subset")
            continue
        if path in seen:
            problems.append(f"{path}: duplicate entry")
            continue
        seen.add(path)
        entry = str(item.get("entry") or "")
        if not entry:
            fields = {name: str(item.get(name) or "").strip() for name in ("F", "R", "A", "S")}
            missing = [name for name, value in fields.items() if not value]
            if missing:
                problems.append(f"{path}: structured entry is missing {missing}")
                continue
            if path not in tags:
                problems.append(f"{path}: no tag hint for a structured entry")
                continue
            entry = (
                f"{path}[{tags[path]}]: F:{fields['F']} | R:{fields['R']} | "
                f"A:{fields['A']} | S:{fields['S']}"
            )
        problems.extend(_problems_for_entry(path, entry))
    for path in sorted(set(expected) - seen):
        problems.append(f"{path}: missing entry (exactly one per candidate is required)")

    if problems:
        for problem in problems:
            print(f"check_entries: {problem}", file=sys.stderr)
        print(f"check_entries: {len(problems)} problem(s); entries={len(entries)} "
              f"expected={len(expected)}", file=sys.stderr)
        return 1
    print("ENTRIES_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
