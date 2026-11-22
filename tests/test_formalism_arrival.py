"""§形式主义-4：装配点到达检查 —— 契约字段要么进 brief、要么登记为内部字段。

主判据：`notes` 原来两边都不是（brief 里没有、INTERNAL_FIELDS 里也没有）⇒ 静默无效。
改后：`notes` 真的进 brief；`arrival_problems()` 仍能抓住"没到且没登记"的字段。
反例：把 `goal` 塞进 INTERNAL_FIELDS ⇒ 判红（白名单不是垃圾桶）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from acceptance.harness import run_task
from bobanana6.assemble_impl.arrival import (
    BRIEF_KEYS,
    INTERNAL_FIELDS,
    ArrivalConfigError,
    arrival_problems,
    check_internal_fields,
    prompt_tool_problems,
)
from bobanana6.core.model import ModelResponse, TaskContract
from tests.test_convert_three import _block_of, _briefing, _task, _tool_call


def _brief_with_notes(task: Path) -> dict:
    briefs: dict[str, dict] = {}
    turns: dict[str, int] = {}

    class _Client:
        def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
            block = _block_of(messages) or "?"
            briefs.setdefault(block, _briefing(messages))
            turn = turns.get(block, 0)
            turns[block] = turn + 1
            if block == "T-01" and turn == 0:
                return ModelResponse(tool_calls=(_tool_call("r1", "sources.snapshot", {"ref": "seed"}),))
            return ModelResponse(
                text=json.dumps(
                    {
                        "ref": "seed",
                        "columns": [{"name": "obligor", "dtype": "str"}],
                        "rows": [{"obligor": "A-1"}],
                    }
                )
            )

    run_task(task, client=_Client(), env={}, workspace=True)
    return briefs


def test_notes_actually_reach_the_brief(tmp_path: Path) -> None:
    task = _task(tmp_path, name="notes-arrive")
    with (task / "task.yaml").open("a", encoding="utf-8") as handle:
        handle.write("\nnotes: |\n  测试备注：不要创建名为 fix 的文件。\n")
    briefs = _brief_with_notes(task)
    assert briefs
    for block, brief in briefs.items():
        assert brief.get("notes", "").strip(), (block, sorted(brief))
        assert "不要创建名为 fix 的文件" in brief["notes"], block


def test_the_check_catches_a_field_that_reaches_neither_place() -> None:
    contract = TaskContract(task_id="x", goal="g", notes="a note")
    assert arrival_problems(contract, BRIEF_KEYS) == ()
    # 模拟改前：brief 里没有 notes
    assert arrival_problems(contract, BRIEF_KEYS - {"notes"}) == ("notes",)


def test_the_whitelist_cannot_swallow_a_model_visible_field() -> None:
    """反例（必须红）：把 `goal` 塞进 INTERNAL_FIELDS。"""
    with pytest.raises(ArrivalConfigError):
        check_internal_fields(INTERNAL_FIELDS | {"goal"})
    # 既有的内部字段不误报
    check_internal_fields(INTERNAL_FIELDS)


def test_prompt_tool_families_must_be_in_the_menu() -> None:
    assert prompt_tool_problems("call semantics.lookup and check.local", {"files.write"}) == (
        "check.local",
        "semantics.lookup",
    )
    assert prompt_tool_problems("call semantics.lookup", {"semantics.lookup"}) == ()
