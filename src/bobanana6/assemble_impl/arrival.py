"""§形式主义-4：装配点的**到达检查**（1 秒内失败，而不是跑三小时才发现）。

两个断言：

  ① 提示词里点名的每个工具族，必须真在本块菜单里（或整段不渲染，见 §1）；
  ② 契约声明的每个非空字段，要么出现在 brief 的键里，要么登记在 `INTERNAL_FIELDS`
     —— `notes` 原来两边都不是，于是用户在 `notes` 里写的叮嘱 100% 无效。

白名单不是垃圾桶：真实该到达模型的字段（`goal` / `deliverables` / `sources` / `notes`）
若被塞进 `INTERNAL_FIELDS`，`check_internal_fields()` 直接判红。
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

__all__ = [
    "BRIEF_KEYS",
    "CONTRACT_TO_BRIEF",
    "INTERNAL_FIELDS",
    "MODEL_VISIBLE_FIELDS",
    "ArrivalConfigError",
    "PromptToolError",
    "arrival_problems",
    "check_internal_fields",
    "check_prompt_tools",
    "prompt_tool_problems",
]

#: 装配层自己用、**不需要**到达模型的契约字段（不是"没地方放"，是"模型不该读"）。
INTERNAL_FIELDS: frozenset[str] = frozenset({"task_id", "sources_share_state", "explicit_nodes"})

#: 真实该到达模型的字段 —— 谁把它们塞进 `INTERNAL_FIELDS`，就是白名单变垃圾桶。
MODEL_VISIBLE_FIELDS: frozenset[str] = frozenset({"goal", "deliverables", "sources", "notes"})

#: 契约字段 -> brief 里承载它的键（键由 `produce.py::prompt()` 现算，见 BRIEF_KEYS）。
CONTRACT_TO_BRIEF: dict[str, str] = {
    "goal": "what_this_task_is",
    "deliverables": "subtask",
    "sources": "authorized_sources",
    "notes": "notes",
    # R8: the nodes themselves are the graph; what reaches the brief is each
    # consuming node's short desc under `usage_notes`.
    "nodes": "usage_notes",
}

#: `produce.py::prompt()` 可能产出的 brief 键（本模块只用来回答"字段有没有地方放"）。
BRIEF_KEYS: frozenset[str] = frozenset(
    {
        "_collapsed",
        "authorized_sources",
        "comparison",
        "constraints",
        "content_checks",
        "coverage",
        "deliverable_spec",
        "delivered_inputs",
        "handoff_note",
        "input_gaps",
        "notes",
        "read_instruction",
        "reference_index",
        "reference_note",
        "source_files",
        "source_profiles",
        "source_trust",
        "statement",
        "subtask",
        "usage_notes",
        "task",
        "upstream",
        "what_this_task_is",
        "workspace",
        "write_instruction",
        "write_region",
    }
)


class ArrivalConfigError(ValueError):
    """白名单把真实该到达模型的字段吞了 —— 配置错误，启动即拒。"""


def check_internal_fields(internal: frozenset[str] | set[str] = INTERNAL_FIELDS) -> None:  # blame: whitelist — 模块常量即默认值
    """白名单不许包含模型可见字段（防止它变成"什么都往里塞"的垃圾桶）。"""
    bad = sorted(set(internal) & MODEL_VISIBLE_FIELDS)
    if bad:
        raise ArrivalConfigError(
            f"INTERNAL_FIELDS contains model-visible fields: {bad}; "
            "these must reach the model (brief key or rendered prompt), not be swallowed"
        )


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, bool):
        return value
    try:
        return bool(value)
    except Exception:  # noqa: BLE001 — 不可判空的值按"有"处理（宁报不吞）
        return True


def arrival_problems(
    contract: Any,
    brief_keys: frozenset[str] | set[str] = BRIEF_KEYS,  # blame: whitelist — 模块常量即默认值
    internal_fields: frozenset[str] | set[str] = INTERNAL_FIELDS,  # blame: whitelist — 模块常量即默认值
) -> tuple[str, ...]:
    """哪些契约字段既没进 brief、也没登记为内部字段。空元组 = 全到达。"""
    check_internal_fields(internal_fields)  # type: ignore[arg-type]
    problems: list[str] = []
    for field in dataclasses.fields(contract):
        name = field.name
        if not _present(getattr(contract, name, None)):
            continue
        if name in internal_fields:
            continue
        carrier = CONTRACT_TO_BRIEF.get(name)
        if carrier and carrier in brief_keys:
            continue
        problems.append(name)
    return tuple(problems)


#: ★ D4：新工具面的 8 个动词。只有在**工具调用形状**里出现才算点名：
#: 反引号（`` `read` ``）或后跟左括号（`read(`）—— 散文里的 "read the file" 不算。
_NEW_TOOL_VERBS = frozenset({"read", "grep", "write", "edit", "run", "check", "describe", "semantics"})
_DOTTED_TOOL_RE = re.compile(r"\b((?:sources|files|task|check|semantics|traces|shell)\.[a-z_]+)\b")
_BACKTICK_RE = re.compile(r"`([a-z_]+)`")
_CALL_RE = re.compile(r"\b(read|grep|write|edit|run|check|describe|semantics)\(")


class PromptToolError(RuntimeError):
    """D4: the system prompt names a tool this block's menu does not contain."""

    code = "prompt_names_missing_tool"

    def __init__(self, missing: tuple[str, ...], menu: tuple[str, ...]) -> None:
        self.missing = missing
        self.menu = menu
        super().__init__(
            f"prompt names tools missing from this block's menu: {{'missing': {list(missing)!r}, "
            f"'menu': {list(menu)!r}}}"
        )


def prompt_tool_problems(system: str, menu_names: set[str] | frozenset[str]) -> tuple[str, ...]:
    """D4: tool names written in the prompt that this block's menu does not hold.

    Old dotted names (``files.write``) are always tool references; the new bare
    verbs count only in a call shape (backticked or followed by ``(``).
    """
    text = str(system)
    used = {match.group(1) for match in _DOTTED_TOOL_RE.finditer(text)}
    used |= {match.group(1) for match in _BACKTICK_RE.finditer(text) if match.group(1) in _NEW_TOOL_VERBS}
    used |= {match.group(1) for match in _CALL_RE.finditer(text) if match.group(1) in _NEW_TOOL_VERBS}
    have = {str(name) for name in menu_names}
    return tuple(sorted(used - have))


def check_prompt_tools(system: str, menu_names: set[str] | frozenset[str]) -> None:
    """Raise :class:`PromptToolError` when the prompt names an unavailable tool."""
    missing = prompt_tool_problems(system, menu_names)
    if missing:
        raise PromptToolError(missing, tuple(sorted(str(name) for name in menu_names)))
