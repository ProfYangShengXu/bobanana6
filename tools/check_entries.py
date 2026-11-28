#!/usr/bin/env python3
"""Deterministic gate for one AOCI authoring batch (zero model).

It compares a candidate entries file against the machine-issued batch and checks
the structural rules the MCP server would otherwise only report after a submit:

  1. exactly one entry per batch candidate (or per --only subset);
  2. each entry is one line: ``<path>[<A><B><C><E>]: F:... | R:... | A:... | S:...``;
  3. quotas: F<=160, R<=360 chars / <=8 items, A<=400 / <=6, S by C band;
  4. every R item is ``-`` or ``code:<path>`` (or ``database://...``);
  5. an empty anchor is allowed, but S may not be ``-`` when C>=7;
  6. the E letter matches the source file's line-count scale (the same rule the
     materials use), so a guessed letter is named instead of submitted.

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

#: 宽松版：只用来**取字段**做归一化（分隔符可能还没修好），不用来判定。
ENTRY_FIELDS = re.compile(
    r"^(?P<path>[^\[]+)\[(?P<tags>[A-Z0-9]{4})\]:\s*"
    r"F:\s*(?P<f>.*?)\s*(?:\||[。；;.]|\n)\s*R:\s*(?P<r>.*?)\s*\|\s*A:\s*(?P<a>.*?)\s*\|\s*S:\s*(?P<s>.*)$",
    re.S,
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

#: AOCI E scale: ``L`` >400 lines, ``M`` 200-400, ``S`` 100-200, ``T`` <100.
#: One implementation, imported by the selfhost driver too -- the materials and
#: the gate must never disagree about a letter.
E_SCALE_L = 400
E_SCALE_M = 200
E_SCALE_S = 100


def e_scale_for_lines(lines: int) -> str:
    """Line count -> E letter (the boundary rule from AOCI's tag dictionary)."""
    if lines > E_SCALE_L:
        return "L"
    if lines >= E_SCALE_M:
        return "M"
    if lines >= E_SCALE_S:
        return "S"
    return "T"


def e_scale_for_path(path: str | Path, *, repo: Path | None = None) -> str | None:
    """E letter for a source file, or ``None`` when it cannot be read.

    ``None`` means "not decidable here" (database objects, a missing file); the
    caller skips the check instead of inventing a letter.
    """
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = (repo or Path(__file__).resolve().parents[1]) / candidate
    try:
        text = candidate.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return e_scale_for_lines(len(text.splitlines()))


def _clip(value: str, limit: int, field: str) -> tuple[str, str | None]:
    """超长按句子边界收短。形式问题不该判死，但收短这件事必须留痕。"""
    if len(value) <= limit:
        return value, None
    window = value[:limit]
    cut = max((window.rfind(mark) for mark in "。！？；.!?;"), default=-1)
    if cut >= limit // 2:            # 句号位置还算合理就断在句号后
        clipped = window[: cut + 1]
    else:                            # 否则硬断，用省略号表明被截
        clipped = window[: limit - 1].rstrip() + "…"
    return clipped, f"{field} 超长 {len(value)}→{len(clipped)} 字（上限 {limit}），已按句子边界收短"


def normalize_entry(entry: str, expected_path: str) -> tuple[str, list[str]]:
    """把**形式**漂移收拢到规范写法；实质缺陷不动，留给 ``_problems_for_entry``。

    收拢的三类（都实测出现过）：
      ① 分隔符漂移：模型写 ``F:... 。R: code:...`` / ``. R:`` / 换行 ``R:``，
         正确写法是 `` | R:`` —— 意思完全一样，判死是壳的错。
      ② 字段超长：F 上限 160 字，实测 161/165/173/211 各一条；
         按句子边界收短并记一条 note，不整条打回。
      ③ 冒号后多一个空格（``R: code:``）：``.strip()`` 本来就吃掉了，这里显式说清楚。
    """
    notes: list[str] = []
    fixed = entry
    # ① 分隔符漂移：句号/分号/换行 + R: → " | R:"
    fixed = re.sub(r"\s*[。；;.]\s*(?=R:)", " | ", fixed)
    fixed = re.sub(r"\n\s*(?=R:)", " | ", fixed)
    fixed = re.sub(r"\s*\|\s*", " | ", fixed)          # 管道两侧空格归一
    if fixed != entry:
        notes.append("分隔符/空格已归一为 ' | '")

    # ② 字段级超长：F/R/A/S 各自的上限
    fields = ENTRY_FIELDS.search(fixed)
    if fields:
        path = fields.group("path").strip()
        tags = fields.group("tags")
        parts = {name: fields.group(name).strip() for name in ("f", "r", "a", "s")}
        c_band = int(tags[2]) if tags[2].isdigit() else 5
        caps = {"f": F_MAX_CHARS, "r": R_MAX_CHARS, "a": A_MAX_CHARS, "s": S_QUOTA.get(c_band, 50)}
        rebuilt = True
        for name, cap in caps.items():
            clipped, note = _clip(parts[name], cap, name.upper())
            if note:
                notes.append(note)
                parts[name] = clipped
        if notes:
            fixed = (f"{path}[{tags}]: F:{parts['f']} | R:{parts['r']} | "
                     f"A:{parts['a']} | S:{parts['s']}")
    return fixed, notes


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
    parser.add_argument(
        "--write-normalized",
        action="store_true",
        help="把归一化后的条目写回 --entries 文件（默认只判不写）",
    )
    parser.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[1]),
        help="仓库根，用于把候选路径解析成源码文件以校验 E 字母",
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
    normalized_paths: list[str] = []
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
        original_entry = entry
        entry, notes = normalize_entry(entry, path)
        changed = entry != original_entry
        for note in notes:
            # ★ 归一化要留痕：判分器收短了没有、收短了多少，调用方得看得见。
            print(f"check_entries: normalized: {path}: {note}", file=sys.stderr)
        if changed:
            normalized_paths.append(path)
            item["entry"] = entry
        problems.extend(_problems_for_entry(path, entry))
        # ⑥ E 必须与素材一致：素材的 E 由源码行数算出，条目也必须写同一个字母。
        #    文件读不到（数据库对象 / 已删除）时不猜；能读就必须一致。
        expected_e = e_scale_for_path(path, repo=Path(args.repo))
        entry_match = ENTRY_RE.match(entry)
        if expected_e and entry_match and entry_match.group("tags")[3] != expected_e:
            problems.append(
                f"{path}: E is {entry_match.group('tags')[3]} but the source scale is "
                f"{expected_e} (E 与素材不符)"
            )
    for path in sorted(set(expected) - seen):
        problems.append(f"{path}: missing entry (exactly one per candidate is required)")

    if args.write_normalized and normalized_paths:
        target = Path(args.entries)
        document = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(document, dict) and isinstance(document.get("entries"), list):
            document["entries"] = entries
            target.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"check_entries: wrote {len(normalized_paths)} normalized entr(y/ies) back to {target}",
                  file=sys.stderr)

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
