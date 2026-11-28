#!/usr/bin/env python3
"""Structural gate for a recon ``frame.json`` and for an execution contract.

The frame is **task-agnostic**: it says what this task is and what still has to
be read, never what the task's criteria are. Field quotas, tag tables and enum
bands belong to the contract and its checker; a frame that repeats them is
overfitting and is refused here.

Checks (R4 of ``docs/specs/01-recon-block/spec.md``)::

    understanding    non-empty string, >= 80 chars
    sources          >= 1 item, each needs ref/locator/purpose, locator must exist
    risks            optional, ignored (the reverse test adds one and must stay green)
    open_questions   must be a list; missing is still a failure
    any other key    ``overfit: <key>`` -- only the four keys above are allowed

Exit codes::

    0   FRAME_OK
    1   structurally invalid
    2   structurally valid but ``open_questions`` is non-empty (the batch stops)

The same module answers the execution-contract question: the contract must carry
a ``reference:`` section that includes the frame (and may also include grammar /
examples). Missing ``reference:`` is ``contract_violation``.

Usage::

    python tools/check_frame.py --frame _run/frame.json
    python tools/check_frame.py --contract contracts/aoci-batch.yaml
    python tools/check_frame.py --frame _run/frame.json --structural-only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

MIN_UNDERSTANDING_CHARS = 80
ALLOWED_FRAME_KEYS = ("understanding", "sources", "risks", "open_questions")


def _locator_exists(locator: str, base_dir: Path | None) -> bool:
    """A locator is live if it exists as given, or relative to a sane base.

    The frame spec asks for absolute paths, but a recon block may write a path
    relative to the task it was handed. Trying the frame's own directory, its
    parent (the task directory) and cwd keeps a correct relative path from being
    rejected while still requiring the file to actually exist.
    """
    candidate = Path(locator).expanduser()
    if candidate.is_absolute():
        return candidate.exists()
    bases: list[Path] = []
    if base_dir is not None:
        bases.append(base_dir)
        bases.extend(base_dir.parents[:3])  # workspace -> task dir -> run dir -> repo
    bases.append(Path.cwd())
    return any((base / candidate).exists() for base in bases)


def validate_frame(frame: Any, *, base_dir: Path | None = None) -> list[str]:
    """Return every structural problem, in a stable order. Empty means valid."""
    if not isinstance(frame, dict):
        return ["frame must be a JSON object"]
    problems: list[str] = []

    # ① Only the four task-agnostic keys. Anything else is a task criterion
    #    leaking into the frame -- the exact failure this spec exists to stop.
    for key in frame:
        if key not in ALLOWED_FRAME_KEYS:
            problems.append(f"overfit: {key}")

    # ② understanding
    understanding = frame.get("understanding")
    if not isinstance(understanding, str) or not understanding.strip():
        problems.append("understanding missing")
    elif len(understanding.strip()) < MIN_UNDERSTANDING_CHARS:
        problems.append("understanding too short")

    # ③ sources
    sources = frame.get("sources")
    if not isinstance(sources, list):
        problems.append("sources must be a list")
    elif not sources:
        problems.append("sources must not be empty")
    else:
        for index, source in enumerate(sources):
            if not isinstance(source, dict):
                problems.append(f"source[{index}] must be an object")
                continue
            for key in ("ref", "locator", "purpose"):
                if not str(source.get(key) or "").strip():
                    problems.append(f"source[{index}].{key} missing")
            locator = str(source.get("locator") or "").strip()
            if locator and not _locator_exists(locator, base_dir):
                problems.append(f"source[{index}].locator does not exist")

    # ④ open_questions: absent is not "none".
    if "open_questions" not in frame:
        problems.append("open_questions missing")
    elif not isinstance(frame["open_questions"], list):
        problems.append("open_questions must be a list")

    # ``risks`` is intentionally not validated: the reverse test adds a field and
    # must stay green. It is optional prose, not a criterion.
    return problems


def frame_needs_decision(frame: Any) -> bool:
    """True when the frame structurally says 'stop and report'."""
    if not isinstance(frame, dict):
        return False
    questions = frame.get("open_questions")
    return isinstance(questions, list) and bool(questions)


def validate_reference(reference: Any) -> list[str]:
    """``reference:`` section of an execution contract must include the frame."""
    if reference is None:
        return ["contract_violation: reference missing"]
    if not isinstance(reference, list) or not reference:
        return ["contract_violation: reference must be a non-empty list"]
    has_frame = False
    for index, item in enumerate(reference):
        if not isinstance(item, dict):
            return [f"contract_violation: reference[{index}] must be an object"]
        ref = str(item.get("ref") or "").strip()
        locator = str(item.get("locator") or "").strip()
        if not ref or not locator:
            return [f"contract_violation: reference[{index}] needs ref and locator"]
        if ref == "frame" or Path(locator).name == "frame.json":
            has_frame = True
    if not has_frame:
        return ["contract_violation: reference must include frame.json"]
    return []


def validate_contract_document(document: Any) -> list[str]:
    """Validate a parsed execution contract (the selfhost template layer)."""
    if not isinstance(document, dict):
        return ["contract_violation: contract must be a mapping"]
    return validate_reference(document.get("reference"))


#: Tool names that count as "reading" in a recon trace (old and new menus).
READ_TOOLS = frozenset(
    {"read", "grep", "files.read", "sources.read", "sources.grep", "sources.snapshot"}
)


def count_ref_reads(
    ref_files: Sequence[Path | str],
    tool_calls: Iterable[Any],
    *,
    ref_names: Sequence[str] = (),
) -> int:
    """How many tool calls actually touched one of the declared ref files.

    A ref may be read any number of times (R2: reading is free, only budget is
    counted). A call counts when its arguments name the file (path or basename)
    **or** its declared ``ref`` (``sources.read {"ref": "grammar"}``), because
    the read tool addresses sources by ref, not by path.

    Only *zero* reads is a failure -- that means the frame was written from the
    paraphrase, not from the material.
    """
    names: set[str] = {str(name) for name in ref_names if str(name).strip()}
    for item in ref_files:
        path = Path(item)
        names.add(str(path))
        names.add(path.name)
    count = 0
    for call in tool_calls:
        if isinstance(call, dict):
            tool = str(call.get("tool") or "")
            arguments = call.get("arguments")
        elif isinstance(call, (tuple, list)) and len(call) >= 2:
            tool = str(call[0])
            arguments = call[1]
        else:
            continue
        if tool not in READ_TOOLS:
            continue
        if not isinstance(arguments, str):
            try:
                arguments = json.dumps(arguments, ensure_ascii=False)
            except (TypeError, ValueError):
                continue
        if any(name and name in arguments for name in names):
            count += 1
    return count


def check_recon_reads(
    ref_files: Sequence[Path | str],
    tool_calls: Iterable[Any],
    *,
    ref_names: Sequence[str] = (),
) -> list[str]:
    if count_ref_reads(ref_files, tool_calls, ref_names=ref_names) == 0:
        return ["empty_recon: the frame cites no ref it actually read"]
    return []


def read_tool_calls(trace_path: Path) -> list[dict[str, str]]:
    """Extract ``tool/call`` payloads from a trace's ``events.jsonl``."""
    calls: list[dict[str, str]] = []
    if not trace_path.is_file():
        return calls
    for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") != "tool/call":
            continue
        payload = event.get("payload") or {}
        calls.append(
            {"tool": str(payload.get("tool") or ""), "arguments": str(payload.get("arguments") or "")}
        )
    return calls


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"frame is not valid JSON: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--frame", help="path to frame.json")
    parser.add_argument("--contract", help="path to the execution contract template")
    parser.add_argument(
        "--structural-only",
        action="store_true",
        help="treat a non-empty open_questions as valid (the caller stops the batch later)",
    )
    args = parser.parse_args(argv)
    if not args.frame and not args.contract:
        parser.error("one of --frame / --contract is required")

    if args.frame:
        try:
            frame = _load_json(Path(args.frame))
        except (OSError, ValueError) as exc:
            print(f"check_frame: {exc}", file=sys.stderr)
            return 1
        problems = validate_frame(frame, base_dir=Path(args.frame).resolve().parent)
        if problems:
            for problem in problems:
                print(f"check_frame: {problem}", file=sys.stderr)
            return 1
        if not args.structural_only and frame_needs_decision(frame):
            print(f"check_frame: open_questions non-empty ({len(frame['open_questions'])}):", file=sys.stderr)
            for question in frame["open_questions"]:
                print(f"check_frame: - {question}", file=sys.stderr)
            return 2
        print("FRAME_OK")
        return 0

    # --contract
    import yaml

    path = Path(args.contract)
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        print(f"check_frame: {exc}", file=sys.stderr)
        return 1
    problems = validate_contract_document(document)
    if problems:
        for problem in problems:
            print(f"check_frame: {problem}", file=sys.stderr)
        return 1
    print("CONTRACT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
