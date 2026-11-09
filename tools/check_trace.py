#!/usr/bin/env python3
"""独立校验：一条 bb6 事件流（``.bb6/trace/events.jsonl``）能不能回答那三个问题。

用法::

    python tools/check_trace.py <events.jsonl> [--json]

它判验收规格阶段 2 的四条反例（不依赖项目代码，纯标准库）：

```
④ 事件流缺 model/request      → 红  （"模型当时看到了什么"没有留档，这套就不合格）
⑤ seq 不单调 / 行被改写       → 红  （seq 必须连续递增；prev 链必须接得上）
⑥ 抛异常的那次运行没有 run/end → 红  （每个 run/start 都必须有终态）
⑦ prune 发生但没写 prune 记录  → 红  （同一块的 messages 条数下降，中间必须有 prune）
```

另外判：call/result 成对、artifact/write 的落点字段完整、run/end 的字段形状。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = ("run_id", "seq", "t", "type", "block_id", "step", "payload", "src_seq")
#: Events that only happen **after** a model request was made. A run that has any of
#: them but no ``model/request`` is the ④ counterexample.
AFTER_REQUEST = ("model/response", "tool/call", "tool/result", "artifact/write")
_HEX = set("0123456789abcdef")


def _is_sha256(value: Any) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in _HEX for char in value)
    )


def load_events(path: str | Path) -> tuple[list[dict[str, Any]], list[bytes], list[str]]:
    """Read physical byte lines; a bad line is reported by number, never skipped silently."""
    raw = Path(path).read_bytes()
    raw_lines = [line for line in raw.split(b"\n") if line]
    records: list[dict[str, Any]] = []
    problems: list[str] = []
    for index, line in enumerate(raw_lines, 1):
        try:
            record = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            problems.append(f"line {index}: not valid JSON ({type(exc).__name__}: {exc})")
            records.append({})
            continue
        if not isinstance(record, dict):
            problems.append(f"line {index}: record is {type(record).__name__}, not an object")
            records.append({})
            continue
        records.append(record)
    return records, raw_lines, problems


def validate_records(records: list[dict[str, Any]], raw_lines: list[bytes]) -> list[str]:
    """Return the list of failures (empty = the stream is usable)."""
    problems: list[str] = []
    if not records:
        return ["no events: the run did not leave a trace"]

    # -- A1 fields + seq monotonic (⑤) ------------------------------------- #
    previous_seq = 0
    previous_line: bytes | None = None
    for index, record in enumerate(records, 1):
        missing = [name for name in REQUIRED_FIELDS if name not in record]
        if missing:
            problems.append(f"line {index}: missing fields {missing}")
            continue
        seq = record.get("seq")
        if not isinstance(seq, int) or seq < 1:
            problems.append(f"line {index}: seq must be an int >= 1, got {seq!r}")
            continue
        expected = previous_seq + 1
        if seq != expected:
            problems.append(
                f"line {index}: seq is not contiguous (expected {expected}, got {seq}) "
                "— rewritten/reordered line or a second writer"
            )
        previous_seq = seq
        # -- tamper evidence (⑤): prev == sha256(previous raw line) --------- #
        if index == 1:
            if record.get("prev") != "":
                problems.append("line 1: prev must be empty")
        elif previous_line is not None:
            digest = hashlib.sha256(previous_line).hexdigest()
            if record.get("prev") != digest:
                problems.append(
                    f"line {index}: prev does not match sha256(line {index - 1}) "
                    "— a completed line was rewritten"
                )
        previous_line = raw_lines[index - 1] if index - 1 < len(raw_lines) else None
        if not isinstance(record.get("block_id"), str):
            problems.append(f"line {index}: block_id must be a string")
        if not isinstance(record.get("step"), int):
            problems.append(f"line {index}: step must be an int")
        if not isinstance(record.get("payload"), dict):
            problems.append(f"line {index}: payload must be an object")
        if record.get("type") not in EVENT_TYPES:
            problems.append(f"line {index}: unknown type {record.get('type')!r}")

    # -- per-run lifecycle (④⑥) + field shapes ----------------------------- #
    starts: dict[str, int] = {}
    ends: dict[str, int] = {}
    requests: dict[str, int] = {}
    declared_requests: dict[str, int] = {}
    after: dict[str, int] = {}
    for index, record in enumerate(records, 1):
        run_id = record.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            continue
        kind = record.get("type")
        if kind == "run/start":
            starts[run_id] = starts.get(run_id, 0) + 1
        elif kind == "run/end":
            ends[run_id] = ends.get(run_id, 0) + 1
            payload = record.get("payload") or {}
            if "reward" not in payload:
                problems.append(f"line {index}: run/end has no reward field (null is allowed)")
            if isinstance(payload.get("requests"), int):
                declared_requests[run_id] = int(payload["requests"])
            else:
                problems.append(f"line {index}: run/end.requests must be an int")
            if payload.get("tokens") is not None and not isinstance(payload.get("tokens"), int):
                problems.append(f"line {index}: run/end.tokens must be an int or null")
        elif kind == "model/request":
            requests[run_id] = requests.get(run_id, 0) + 1
            _check_request(index, record, problems)
        elif kind in AFTER_REQUEST:
            after[run_id] = after.get(run_id, 0) + 1
            if kind == "artifact/write":
                _check_artifact(index, record, problems)
    for run_id, count in starts.items():
        if count != 1:
            problems.append(f"run {run_id!r}: {count} run/start records (expected 1)")
    for run_id in starts:
        if run_id not in ends:
            problems.append(f"run {run_id!r}: run/start has no run/end (failed runs must close too)")
    for run_id in ends:
        if run_id not in starts:
            problems.append(f"run {run_id!r}: run/end without run/start")
    if not requests and after:
        problems.append("no model/request anywhere — what the model saw was not recorded")
    for run_id, count in after.items():
        if run_id not in requests:
            problems.append(f"run {run_id!r}: has {count} post-request events but no model/request")
    for run_id, declared in declared_requests.items():
        actual = requests.get(run_id, 0)
        if declared > actual:
            problems.append(
                f"run {run_id!r}: run/end reports {declared} model request(s) but the stream "
                f"has {actual} — model/request record(s) missing"
            )

    # -- tool call/result pairing ------------------------------------------ #
    calls: dict[tuple[str, str], int] = {}
    results: dict[tuple[str, str], int] = {}
    for index, record in enumerate(records, 1):
        kind = record.get("type")
        if kind not in ("tool/call", "tool/result"):
            continue
        payload = record.get("payload") or {}
        call_id = payload.get("call_id")
        if not isinstance(call_id, str) or not call_id:
            problems.append(f"line {index}: {kind} has no call_id")
            continue
        key = (str(record.get("run_id")), call_id)
        if kind == "tool/call":
            calls[key] = calls.get(key, 0) + 1
        else:
            results[key] = results.get(key, 0) + 1
    for key, count in calls.items():
        if count != 1:
            problems.append(f"run {key[0]!r}: tool call_id {key[1]!r} declared {count} times")
        if key not in results:
            problems.append(f"run {key[0]!r}: tool call_id {key[1]!r} has no result")
    for key in results:
        if key not in calls:
            problems.append(f"run {key[0]!r}: tool result {key[1]!r} has no call")

    # -- ⑦ prune: a shrinking message count needs a prune record ----------- #
    problems.extend(_check_prunes(records))
    return problems


def _check_request(index: int, record: dict[str, Any], problems: list[str]) -> None:
    payload = record.get("payload") or {}
    for name in ("messages", "est_input_tokens"):
        if not isinstance(payload.get(name), int):
            problems.append(f"line {index}: model/request.{name} must be an int")
    for name in ("system_sha256",):
        if not _is_sha256(payload.get(name)):
            problems.append(f"line {index}: model/request.{name} must be a sha256 hex")
    if not isinstance(payload.get("tools"), list):
        problems.append(f"line {index}: model/request.tools must be a list")


def _check_artifact(index: int, record: dict[str, Any], problems: list[str]) -> None:
    payload = record.get("payload") or {}
    absolute = payload.get("path_abs")
    if not isinstance(absolute, str) or not absolute.startswith("/"):
        problems.append(f"line {index}: artifact/write.path_abs must be an absolute path")
    if not isinstance(payload.get("bytes"), int):
        problems.append(f"line {index}: artifact/write.bytes must be an int")
    if not _is_sha256(payload.get("sha256")):
        problems.append(f"line {index}: artifact/write.sha256 must be a sha256 hex")
    if not isinstance(payload.get("overwrote"), bool):
        problems.append(f"line {index}: artifact/write.overwrote must be a boolean")


def _check_prunes(records: list[dict[str, Any]]) -> list[str]:
    problems: list[str] = []
    last_count: dict[tuple[str, str], tuple[int, int]] = {}  # (run, block) -> (seq, messages)
    prunes: dict[tuple[str, str], list[int]] = {}
    for index, record in enumerate(records, 1):
        payload = record.get("payload") or {}
        key = (str(record.get("run_id")), str(record.get("block_id")))
        if record.get("type") == "prune":
            if not isinstance(payload.get("dropped_messages"), int):
                problems.append(f"line {index}: prune.dropped_messages must be an int")
            if not isinstance(payload.get("reason"), str) or not payload["reason"].strip():
                problems.append(f"line {index}: prune.reason must be a non-empty string")
            prunes.setdefault(key, []).append(index)
        elif record.get("type") == "model/request":
            count = payload.get("messages")
            if not isinstance(count, int):
                continue
            previous = last_count.get(key)
            if previous is not None:
                previous_seq, previous_count = previous
                if count < previous_count:
                    between = [
                        item
                        for item in prunes.get(key, [])
                        if previous_seq < item < index
                    ]
                    if not between:
                        problems.append(
                            f"line {index}: block {key[1]!r} messages dropped "
                            f"{previous_count} -> {count} with no prune record"
                        )
            last_count[key] = (index, count)
    return problems


EVENT_TYPES = {
    "run/start",
    "block/start",
    "block/end",
    "model/request",
    "model/response",
    "tool/call",
    "tool/result",
    "artifact/write",
    "verify/report",
    "prune",
    "run/end",
}


def check_file(path: str | Path) -> tuple[list[str], dict[str, Any]]:
    records, raw_lines, problems = load_events(path)
    problems.extend(validate_records(records, raw_lines))
    summary = {
        "path": str(path),
        "events": len(records),
        "runs": len({record.get("run_id") for record in records if record.get("run_id")}),
        "blocks": len(
            {
                record.get("block_id")
                for record in records
                if record.get("block_id")
            }
        ),
        "types": sorted({str(record.get("type")) for record in records}),
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="validate one bb6 events.jsonl")
    parser.add_argument("events", help="path to <workspace>/.bb6/trace/events.jsonl")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    problems, summary = check_file(args.events)
    if problems:
        print(f"FAIL {summary['path']}: {len(problems)} problem(s)", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(
            f"PASS {summary['path']}: events={summary['events']} runs={summary['runs']} "
            f"blocks={summary['blocks']} types={','.join(summary['types'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
