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
    "ArrivalConfigError",
    "BRIEF_KEYS",
    "CONTRACT_TO_BRIEF",
    "INTERNAL_FIELDS",
    "MODEL_VISIBLE_FIELDS",
    "arrival_problems",
    "check_internal_fields",
    "prompt_tool_problems",
]

#: 装配层自己用、**不需要**到达模型的契约字段（不是"没地方放"，是"模型不该读"）。
INTERNAL_FIELDS: frozenset[str] = frozenset({"task_id", "sources_share_state"})

#: 真实该到达模型的字段 —— 谁把它们塞进 `INTERNAL_FIELDS`，就是白名单变垃圾桶。
MODEL_VISIBLE_FIELDS: frozenset[str] = frozenset({"goal", "deliverables", "sources", "notes"})

#: 契约字段 -> brief 里承载它的键（键由 `produce.py::prompt()` 现算，见 BRIEF_KEYS）。
CONTRACT_TO_BRIEF: dict[str, str] = {
    "goal": "what_this_task_is",
    "deliverables": "subtask",
    "sources": "authorized_sources",
    "notes": "notes",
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


#: 只强制 §1 按菜单**整段渲染**的两族（`semantics` / `check`）；`files`/`shell`/`sources`
#: 在无工作区/无来源的部署里仍是基础提示的一部分，不能拿它误报。
_TOOL_FAMILY_RE = re.compile(r"\b(semantics|check)\.[a-z_]+")


def prompt_tool_problems(system: str, menu_names: set[str] | frozenset[str]) -> tuple[str, ...]:
    """提示词点名了、但本块菜单里没有的工具族（返回族名，空 = 一致）。"""
    used = {match.group(1) for match in _TOOL_FAMILY_RE.finditer(str(system))}
    have = {str(name).split(".", 1)[0] for name in menu_names}
    return tuple(sorted(used - have))
