"""现场记录层：append-only 事件流（``<workspace>/.bb6/trace/events.jsonl``）。

为什么要有它（上一轮 v40 的现场，事后三个问题一个都答不上）：

```
① 模型在每一步到底看到了什么？   —— 只有一份 brief，中途上下文没记录
② 上下文是在哪一步被谁改的？     —— 裁剪/压缩发生了几次、砍了什么，不知道
③ 工具到底有没有生效？           —— 落盘成功与否只能靠事后 ls 推断
```

结构照 dsh 的会话存储（事件溯源 + request/context 留档 + call/result 成对 +
压缩留痕），**只借结构，不抄代码**：

* **只追加**：每条记录一次 ``os.write``（``O_APPEND``），从不回写已完成的行。
  进程崩溃后重跑**接在同一个文件后面**：``seq`` 续号，``prev`` 接上最后一条的摘要。
* **失败也写**：``run/end`` 由调用方在 ``finally`` 里落，异常/超时同样有终态。
* **成对可查**：``tool/call`` 与 ``tool/result`` 用 ``call_id`` 关联；
  ``model/request`` 与 ``model/response`` 用 ``src_seq`` 关联；配不上时
  ``tools/check_trace.py`` 能判出来。
* **裁剪留痕**：要裁一段原文，必须同时写下原始长度与裁剪规则
  （``{"chars": N, "truncated": true, "rule": "head10000+tail10000"}``）。

字段最小集（``A1``，少一个就不合格）::

    run_id   一次运行
    seq      单调递增（本文件内连续）
    t        毫秒时间戳
    type     事件类型（见 ``EVENT_TYPES``）
    block_id 哪个块（read/write/verify；跑测级事件为空串）
    step     块内第几步（没有就 0）
    payload  原样内容（裁剪必须带规则 + 原始长度）
    src_seq  指向产生这条的事件（能溯源；没有就 null）

另加 ``prev``：上一条**原始行字节**的 sha256。它让"行被改写"可被判出来
（改中间任何一行，下一行的 ``prev`` 就对不上），``check_trace.py`` 拿它做校验。
这不是对最小集的替代，是补一条篡改证据。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
import time
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

__all__ = [
    "ARTIFACT_IGNORED",
    "ARTIFACT_WRITE",
    "BLOCK_END",
    "BLOCK_START",
    "EVENT_TYPES",
    "MANIFEST_FILE",
    "MODEL_REQUEST",
    "MODEL_RESPONSE",
    "PRUNE",
    "RUN_END",
    "RUN_START",
    "TOOL_CALL",
    "TOOL_RESULT",
    "TRACE_DIR",
    "TRACE_TEXT_LIMIT",
    "VERIFY_REPORT",
    "TraceRecord",
    "clip_text",
    "events_path",
]

RUN_START = "run/start"
BLOCK_START = "block/start"
BLOCK_END = "block/end"
MODEL_REQUEST = "model/request"
MODEL_RESPONSE = "model/response"
TOOL_CALL = "tool/call"
TOOL_RESULT = "tool/result"
ARTIFACT_WRITE = "artifact/write"
#: ★ §形式主义-2：块末 diff 出一个**不登记为产物**的写区外文件（临时文件/草稿）。
#: 它不是失败，是一条「已忽略」的读数；报告里要写清忽略了哪几个。
ARTIFACT_IGNORED = "artifact/ignored"
VERIFY_REPORT = "verify/report"
PRUNE = "prune"
RUN_END = "run/end"

#: The event vocabulary this layer may emit. Keeping it closed means a typo at a
#: call site fails loudly instead of producing an unreadable trace.
EVENT_TYPES: tuple[str, ...] = (
    RUN_START,
    BLOCK_START,
    BLOCK_END,
    MODEL_REQUEST,
    MODEL_RESPONSE,
    TOOL_CALL,
    TOOL_RESULT,
    ARTIFACT_WRITE,
    ARTIFACT_IGNORED,
    VERIFY_REPORT,
    PRUNE,
    RUN_END,
)

TRACE_DIR = Path(".bb6") / "trace"
EVENTS_FILE = "events.jsonl"
MANIFEST_FILE = "manifest.json"
#: One payload field longer than this is clipped, with the original length and the
#: rule written next to it. 20k chars keeps one shell dump from dwarfing the file.
TRACE_TEXT_LIMIT = 20_000


def events_path(workspace: str | Path) -> Path:
    """Where this workspace's event stream lives (the path the spec names)."""
    return Path(workspace) / TRACE_DIR / EVENTS_FILE


def clip_text(  # blame: whitelist — limit 只是展示裁剪的字节预算，缺省取常量
    text: str, limit: int = TRACE_TEXT_LIMIT
) -> tuple[str, dict[str, Any]]:
    """``(stored_text, metadata)`` -- a clipped field always carries its own rule.

    ``A1`` says a clipped payload must record the rule **and the original length**;
    returning them together makes it impossible to clip without saying so.
    """
    value = str(text)
    if len(value) <= limit:
        return value, {"chars": len(value), "truncated": False}
    head = limit // 2
    tail = limit - head
    marker = f"\n…[{len(value) - limit} chars omitted]…\n"
    return value[:head] + marker + value[-tail:], {
        "chars": len(value),
        "truncated": True,
        "rule": f"head{head}+tail{tail}",
    }


def _safe_line(obj: Mapping[str, Any]) -> bytes:
    """Serialize one record to bytes that are safe to write (lone surrogates replaced)."""
    line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)
    return line.encode("utf-8", "replace")


class TraceRecord:
    """One run's append-only event stream. The only place ``seq`` is assigned.

    Single writer by construction: every block, the runner, and the model/tool
    adapters hold the **same** instance, and ``emit`` takes one lock around
    "assign seq -> append one line". A second process is out of scope (the harness
    runs one), so no file locking is attempted.
    """

    def __init__(
        self,
        root: str | Path,
        run_id: str,
        *,
        fsync: bool = True,  # blame: fail-closed — 默认每条 fsync：崩溃最多丢最后一条，代价是慢一点
    ) -> None:
        if not run_id:
            raise ValueError("TraceRecord.run_id must not be empty")
        self.root = Path(root).resolve()
        self.run_id = str(run_id)
        self.dir = self.root / TRACE_DIR
        self.path = self.dir / EVENTS_FILE
        self.manifest_path = self.dir / MANIFEST_FILE
        self._fsync = bool(fsync)
        self._lock = threading.Lock()
        self._seq = 0
        self._prev = ""
        self._counts: Counter[str] = Counter()
        #: Token totals are only ever upstream-reported; if the upstream never gave
        #: usage, ``totals()["tokens"]`` stays ``None`` (explicitly unknown, never 0).
        self._input_tokens = 0
        self._output_tokens = 0
        self._tokens_known = False
        #: Appends that failed (disk full / read-only). The trace is auxiliary: a
        #: broken stream must never fail the business run, but it must not pretend
        #: the record was written either -- the count lands in the manifest.
        self.write_failures = 0
        self.last_write_error = ""
        self._started_at = time.time()
        self._ended_at: float | None = None
        #: True when the previous run died mid-line and we dropped the torn tail.
        self.recovered = False
        self._resumed_from = 0
        self.dir.mkdir(parents=True, exist_ok=True)
        self._fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        self._resume()

    # -- recovery ---------------------------------------------------------- #

    def _resume(self) -> None:
        """Continue an existing stream: keep its seq, chain onto its last line.

        A torn tail (process died between ``write`` and the next line) is dropped:
        it was never a committed record. Complete lines are **never** rewritten.
        """
        try:
            raw = self.path.read_bytes()
        except OSError:
            return
        if not raw:
            return
        if not raw.endswith(b"\n"):
            keep = raw[: raw.rfind(b"\n") + 1] if b"\n" in raw else b""
            with self.path.open("r+b") as handle:
                handle.truncate(len(keep))
                handle.flush()
                os.fsync(handle.fileno())
            raw = keep
            self.recovered = True
        lines = [line for line in raw.split(b"\n") if line]
        for line in lines:
            try:
                record = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            try:
                seq = int(record.get("seq") or 0)
            except (TypeError, ValueError):
                continue
            self._seq = max(self._seq, seq)
        if lines:
            self._prev = hashlib.sha256(lines[-1]).hexdigest()
        self._resumed_from = self._seq

    # -- write ------------------------------------------------------------- #

    def emit(  # blame: fail-closed — 可选字段缺省即"没有"，不凭空造一条来源
        self,
        event_type: str,
        payload: Mapping[str, Any] | None = None,
        *,
        block_id: str = "",
        step: int = 0,
        src_seq: int | None = None,
    ) -> int:
        """Append one event and return its ``seq``."""
        if event_type not in EVENT_TYPES:
            raise ValueError(
                f"unknown trace event type {event_type!r}; expected one of {EVENT_TYPES}"
            )
        with self._lock:
            seq = self._seq + 1
            record: dict[str, Any] = {
                "run_id": self.run_id,
                "seq": seq,
                "t": int(time.time() * 1000),
                "type": event_type,
                "block_id": str(block_id or ""),
                "step": int(step or 0),
                "payload": dict(payload or {}),
                "src_seq": src_seq,
                "prev": self._prev,
            }
            try:
                data = _safe_line(record)
            except (TypeError, ValueError) as exc:  # a bad payload must not kill the run
                data = _safe_line(
                    {
                        **record,
                        "payload": {"error": f"payload was not serialisable: {type(exc).__name__}: {exc}"},
                    }
                )
            framed = data + b"\n"
            written = 0
            try:
                while written < len(framed):
                    written += os.write(self._fd, framed[written:])
                if self._fsync:
                    os.fsync(self._fd)
            except OSError as exc:
                # The trace is auxiliary: a full/read-only disk must not fail the
                # run. But it must not pretend either -- the manifest records how
                # many appends were lost.
                self.write_failures += 1
                self.last_write_error = f"{type(exc).__name__}: {exc}"
                # Keep the numbering monotonic so a later append does not reuse a
                # seq; the gap is itself evidence that a record was lost.
                self._seq = seq
                return seq
            self._prev = hashlib.sha256(data).hexdigest()
            self._seq = seq
            self._counts[event_type] += 1
            return seq

    # -- readings ---------------------------------------------------------- #

    @property
    def resumed_from(self) -> int:
        """The seq this process continued from (0 = a fresh file)."""
        return int(self._resumed_from)

    def count(self, event_type: str) -> int:
        return int(self._counts.get(event_type, 0))  # blame: whitelist — 没记过就是 0，只用于读数

    def note_usage(self, usage: Mapping[str, Any] | None) -> tuple[int, int] | None:
        """Accumulate one response's token usage; ``None`` when the upstream gave none.

        Returns ``(input_tokens, output_tokens)`` for this response, or ``None`` if
        the upstream reported nothing (the trace's total then stays explicit null).
        """
        if not isinstance(usage, Mapping) or not usage:
            return None
        prompt = usage.get("prompt_tokens", usage.get("input_tokens"))
        completion = usage.get("completion_tokens", usage.get("output_tokens"))
        if not isinstance(prompt, int) and not isinstance(completion, int):
            return None
        input_tokens = int(prompt or 0)
        output_tokens = int(completion or 0)
        self._input_tokens += input_tokens
        self._output_tokens += output_tokens
        self._tokens_known = True
        return input_tokens, output_tokens

    @property
    def totals(self) -> dict[str, Any]:
        return {
            "requests": self.count(MODEL_REQUEST),
            "responses": self.count(MODEL_RESPONSE),
            "events": int(sum(self._counts.values())),
            "last_seq": self._seq,
            "input_tokens": self._input_tokens if self._tokens_known else None,
            "output_tokens": self._output_tokens if self._tokens_known else None,
            "tokens": (self._input_tokens + self._output_tokens) if self._tokens_known else None,
        }

    # -- close / manifest -------------------------------------------------- #

    def close(  # blame: whitelist — run_meta 只是 manifest 的附加说明，缺省照样写
        self, *, run_meta: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Close the stream and atomically rewrite the manifest.

        The manifest answers ``run_id -> 任务名 / 模型 / 起止时间`` (``A4``) and
        carries the whole file's digest so an external reader can tell whether the
        stream changed after the run ended. Written once via temp + ``os.replace``.
        """
        with self._lock:
            if self._ended_at is None:
                self._ended_at = time.time()
            try:
                os.fsync(self._fd)
            except OSError:
                pass
            try:
                os.close(self._fd)
            finally:
                self._fd = -1
            raw = self.path.read_bytes() if self.path.exists() else b""
            entry = {
                "run_id": self.run_id,
                "started_at": self._started_at,
                "ended_at": self._ended_at,
                "events": int(sum(self._counts.values())),
                "last_seq": self._seq,
                "resumed_from": self._resumed_from,
                "recovered_torn_line": self.recovered,
                "write_failures": self.write_failures,
                "last_write_error": self.last_write_error,
                **dict(run_meta or {}),
            }
            manifest: dict[str, Any] = {}
            if self.manifest_path.exists():
                try:
                    existing = json.loads(self.manifest_path.read_text(encoding="utf-8"))
                    if isinstance(existing, dict):
                        manifest = existing
                except (OSError, json.JSONDecodeError):
                    manifest = {}
            runs = manifest.get("runs")
            if not isinstance(runs, dict):
                runs = {}
            runs[self.run_id] = entry
            manifest["runs"] = runs
            manifest["events"] = {
                "path": str(self.path),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "count": len([line for line in raw.split(b"\n") if line]),
                "last_seq": self._seq,
            }
            tmp = self.manifest_path.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            os.replace(tmp, self.manifest_path)
            return entry

    def mirror_to(self, directory: str | Path) -> Path | None:
        """Copy the finished stream to ``directory`` (a retrievable location).

        ★ 为什么需要：跑批容器把 ``--out`` 拷回宿主，但**工作区不会**。canonical 仍然
        是 ``<workspace>/.bb6/trace``（A4）；这里只是把**同一份字节**再放一份到
        ``<report_dir>/.bb6/trace``，让宿主侧能拿它做校验。不是第二套记录。
        """
        target = Path(directory) / TRACE_DIR
        try:
            target.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                shutil.copyfile(self.path, target / EVENTS_FILE)
            if self.manifest_path.exists():
                shutil.copyfile(self.manifest_path, target / MANIFEST_FILE)
        except OSError:
            return None
        return target

    def close_if_open(self) -> None:
        """Idempotent close for a ``finally`` that may run twice."""
        if self._fd >= 0:
            self.close()
