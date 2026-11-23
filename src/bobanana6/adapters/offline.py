"""Deterministic ``LLMClient`` stand-ins for offline runs and CI.

These are **not** models: neither one generalizes past the point of "exercise
the real path without a network". They exist because the acceptance run has to
be reproducible, and because a test that needs a provider is not a test of the
kernel or of the wiring.

  * :class:`ScriptedClient` replays a fixed script (data, not logic). The script
    can live in a JSON file, so no example-specific behaviour is compiled in.
  * :class:`EchoToolResultClient` is message-driven and therefore generic: while
    it has no tool result it asks for the block's authorized source through the
    **read entry the menu advertises** (``sources.snapshot`` in legacy, ``read``
    in the short menu); afterwards it hands the payload back as its final answer.
    The *registry* is what binds the call to the block's authorized source --
    the client never decides who is allowed to read what.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.model import ModelResponse

__all__ = ["EchoToolResultClient", "ScriptedClient"]


def _as_response(entry: Mapping[str, Any]) -> ModelResponse:
    calls = entry.get("tool_calls") or ()
    if not isinstance(calls, Sequence) or isinstance(calls, (str, bytes)):
        raise TypeError("script entry tool_calls must be a list")
    return ModelResponse(
        text=str(entry.get("text") or ""),
        tool_calls=tuple(calls),
        usage=dict(entry.get("usage") or {}),
    )


class ScriptedClient:
    """Replay a fixed sequence of responses; the last one repeats."""

    def __init__(self, responses: Sequence[Mapping[str, Any] | ModelResponse]) -> None:
        parsed = tuple(r if isinstance(r, ModelResponse) else _as_response(r) for r in responses)
        if not parsed:
            raise ValueError("ScriptedClient needs at least one response")
        self.responses = parsed
        self.calls: list[tuple[int, int]] = []

    @classmethod
    def from_file(cls, path: str | Path) -> ScriptedClient:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(document, list):
            raise TypeError(f"{path}: a script must be a JSON list of responses")
        return cls(document)

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
        **kw: Any,
    ) -> ModelResponse:
        index = min(len(self.calls), len(self.responses) - 1)
        self.calls.append((len(messages), len(tools)))
        return self.responses[index]


@dataclass
class EchoToolResultClient:
    """Ask for the block's authorized source, then answer with what it returned.

    ★ D8c：入口跟着菜单走。它过去硬写 `sources.snapshot`，短菜单里没有这个名字
    ⇒ 一次工具都不调，块就被 read-gate 判"没读过"。现在按菜单挑：
    `sources.snapshot`（legacy）→ `read`（short），参数由入口自己决定。
    """

    #: 显式入口（空 = 按菜单自动挑：legacy 先 `sources.snapshot`，short 先 `read`）。
    tool_name: str = ""  # blame: whitelist — 空 = 按菜单自动挑，不是"没有入口"
    calls: int = 0

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
        **kw: Any,
    ) -> ModelResponse:
        self.calls += 1
        available = {
            str(spec.get("function", {}).get("name")) for spec in tools if isinstance(spec, Mapping)
        }
        last_tool = _last_tool_content(messages)
        if last_tool is None:
            entry = _source_entry(available, self.tool_name)
            if entry is not None:
                name, arguments = entry
                # No ref/path: the registry binds the call to this block's
                # authorized source. A worker picks *which* resource, not whether.
                return ModelResponse(
                    tool_calls=(
                        {
                            "id": f"offline-{self.calls}",
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments, ensure_ascii=False),
                            },
                        },
                    )
                )
            return ModelResponse(text=json.dumps({"rows": [], "columns": []}))
        return ModelResponse(text=_final_from_tool_result(last_tool), usage={"completion_tokens": 0})


def _source_entry(available: set[str], explicit: str) -> tuple[str, dict[str, Any]] | None:
    """这一轮该用哪个入口读来源（跟随菜单；返回空 = 本块没有来源入口）。"""
    if explicit:
        return (explicit, {"ref": ""}) if explicit.startswith("sources.") else (explicit, {"path": ""})
    # 旧菜单里两个入口都在 ⇒ 保持旧行为逐字不变（快照回执就是答案形状）；
    # 短菜单没有快照 ⇒ 走 read，再由回执身份还原成答案形状。
    if "sources.snapshot" in available:
        return ("sources.snapshot", {})
    if "read" in available:
        return ("read", {"path": ""})
    return None


def _final_from_tool_result(payload: str) -> str:
    """工具回执 → 最终答案。

    `read` 回的是行窗口（``identity`` + ``lines``），答案契约要的是
    ``ref`` + ``columns`` + ``rows``；这里按文本形状转换一次（CSV → 表格，
    其余 → 单列 text）。`sources.snapshot` 的回执本来就是答案形状，原样交回。
    """
    try:
        document = json.loads(payload)
    except (json.JSONDecodeError, TypeError):
        return payload
    if not isinstance(document, dict):
        return payload
    if "rows" in document and "columns" in document:
        return json.dumps(document, ensure_ascii=False)
    identity = document.get("identity")
    lines = document.get("lines")
    if not (isinstance(identity, str) and identity.startswith("source:") and isinstance(lines, list)):
        return json.dumps(document, ensure_ascii=False)
    ref = identity.split(":", 1)[1]
    text = "\n".join(
        str(line.get("text", "")) for line in lines if isinstance(line, Mapping)  # blame: fail-closed — 缺行按空串读
    )
    columns, rows = _rows_from_text(text)
    return json.dumps({"ref": ref, "columns": columns, "rows": rows}, ensure_ascii=False)


def _rows_from_text(text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """CSV 文本 → 列/行；不是表格就退回一列 ``text``（与 snapshot 的兜底一致）。"""
    first = text.split("\n", 1)[0]
    if "," in first:
        table = list(csv.reader(io.StringIO(text)))
        if table:
            header = table[0]
            columns = [{"name": name, "dtype": "str"} for name in header]
            rows = [dict(zip(header, row)) for row in table[1:] if row]
            return columns, rows
    if text:
        return [{"name": "text", "dtype": "str"}], [{"text": text}]
    return [], []  # blame: whitelist — 空来源就是空表，不是"拿不到"


def _declared_final(payload: str) -> str:
    """The echoed tool payload is this client's **final answer**.

    A payload that is not a JSON object is returned unchanged.
    """
    try:
        document = json.loads(payload)
    except json.JSONDecodeError:
        return payload
    if not isinstance(document, dict):
        return payload
    return json.dumps(document, ensure_ascii=False)


def _last_tool_content(messages: Sequence[Mapping[str, Any]]) -> str | None:
    for message in reversed(messages):
        if message.get("role") == "tool":
            content = message.get("content")
            if isinstance(content, str):
                return content
    return None
