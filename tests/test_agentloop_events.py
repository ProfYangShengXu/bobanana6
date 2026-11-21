"""Structured event stream: kinds, seq ownership, filtering."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from bobanana6.agentloop.events import EVENT_KINDS, Event, EventLog, EventSink

REPO = Path(__file__).resolve().parents[1]


def test_the_event_kinds() -> None:
    """★ `#65` 补了 `produce_failure`；`#49` 补 `text_tool_call`；本块补 `compaction_failed`。"""
    assert EVENT_KINDS == (
        "call",
        "retry",
        "truncate",
        "tool_result",
        "gate_check",
        "checkpoint",
        "attribute",
        "produce_failure",
        "text_tool_call",
        "compaction_failed",
        "artifact/ignored",
    )


def test_event_rejects_an_unknown_kind() -> None:
    with pytest.raises(ValueError, match="unknown event kind"):
        Event(seq=1, task_id="t", worker_id="w", kind="chatter", at=0.0, duration_ms=0, ok=True)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"seq": 0},
        {"at": -1.0},
        {"duration_ms": -1},
        {"task_id": ""},
        {"worker_id": ""},
    ],
)
def test_event_rejects_impossible_fields(kwargs: dict) -> None:
    base = {"seq": 1, "task_id": "t", "worker_id": "w", "kind": "call", "at": 0.0, "duration_ms": 0, "ok": True}
    with pytest.raises(ValueError):
        Event(**{**base, **kwargs})


def test_log_assigns_monotonic_seq() -> None:
    log = EventLog()
    first = log.record(kind="call", task_id="t", worker_id="w", at=0.0)
    second = log.record(kind="retry", task_id="t", worker_id="w", at=1.0)
    assert (first.seq, second.seq) == (1, 2)
    assert len(log) == 2


def test_log_refuses_an_event_with_a_foreign_seq() -> None:
    log = EventLog()
    with pytest.raises(ValueError, match="assigns seq itself"):
        log.emit(Event(seq=5, task_id="t", worker_id="w", kind="call", at=0.0, duration_ms=0, ok=True))


def test_log_accepts_the_next_seq() -> None:
    log = EventLog()
    log.emit(Event(seq=1, task_id="t", worker_id="w", kind="call", at=0.0, duration_ms=0, ok=True))
    assert len(log) == 1


def test_log_filters_by_kind_and_worker() -> None:
    log = EventLog()
    log.record(kind="call", task_id="t", worker_id="w1", at=0.0)
    log.record(kind="tool_result", task_id="t", worker_id="w1", at=1.0, ok=False)
    log.record(kind="call", task_id="t", worker_id="w2", at=2.0)
    assert len(log.of_kind("call")) == 2
    assert len(log.for_worker("w1")) == 2
    assert log.of_kind("gate_check") == ()


def test_detail_is_structured_not_prose() -> None:
    log = EventLog()
    event = log.record(kind="tool_result", task_id="t", worker_id="w", at=0.0, detail={"tool": "read", "args_ok": True})
    assert event.detail["tool"] == "read"
    assert event.detail["args_ok"] is True


def test_event_log_is_an_event_sink() -> None:
    assert isinstance(EventLog(), EventSink)


def test_artifact_ignored_is_a_known_kind() -> None:
    """★ §2 具名忽略引入的回归：trace 词表加了这一格，agentloop 词表漏了。"""
    assert "artifact/ignored" in EVENT_KINDS
    event = EventLog().record(kind="artifact/ignored", task_id="t", worker_id="w", at=0.0)
    assert event.kind == "artifact/ignored"


def _module_for(path: Path) -> str:
    relative = path.relative_to(REPO / "src").with_suffix("")
    parts = list(relative.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _kind_of(node: ast.Call, module: object) -> str | None:
    for keyword in node.keywords:
        if keyword.arg != "kind":
            continue
        value = keyword.value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return value.value
        if isinstance(value, ast.Name):
            resolved = getattr(module, value.id, None)
            return resolved if isinstance(resolved, str) else None
        if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
            holder = getattr(module, value.value.id, None)
            resolved = getattr(holder, value.attr, None) if holder is not None else None
            return resolved if isinstance(resolved, str) else None
    return None


def test_every_record_kind_in_the_tree_is_in_the_vocabulary() -> None:
    """★ 反例：任何 `record(kind=...)` 落在一个 EVENT_KINDS 之外的名字上，单测红。

    这条不等到跑真题才炸：它扫 `src/bobanana6` 里每个 `record(...)` / `Event(...)` 的
    `kind=`，字面量与同模块常量都解析；解析不出来的（变量/表达式）跳过。
    """
    offenders: list[str] = []
    for path in sorted((REPO / "src" / "bobanana6").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        try:
            module = importlib.import_module(_module_for(path))
        except Exception:  # noqa: BLE001 — 导入失败不是本测试要判的层
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else (
                node.func.id if isinstance(node.func, ast.Name) else ""
            )
            if name not in ("record", "Event"):
                continue
            kind = _kind_of(node, module)
            if kind is not None and kind not in EVENT_KINDS:
                offenders.append(f"{path.relative_to(REPO)}:{node.lineno} kind={kind!r}")
    assert offenders == [], f"record/Event kinds outside EVENT_KINDS: {offenders}"
