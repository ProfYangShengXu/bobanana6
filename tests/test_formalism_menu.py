"""§形式主义-1：提示词里点名的工具族，必须真的在本块菜单里。

红（改前）：裸 schema 契约的 system 里仍然出现 `semantics.lookup` —— 菜单里没有这一族
（`core/ports.py:758-760` 按 `semantics_declared` 门控），模型照提示去调 ⇒ `unknown tool`，
账还记在模型头上（`services/registry.py:220`）。

绿（改后）：裸 schema ⇒ 不提 `semantics.*`；声明了 semantics ⇒ 那一段必须还在
（反例：不许一刀切删段）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from acceptance.harness import run_task
from bobanana6.assemble_impl.produce import (
    block_completion_guidance,
    execution_discipline,
    tool_families,
)
from bobanana6.core.model import ModelResponse
from tests.test_convert_three import _block_of, _briefing, _task, _tool_call


def _capture_with_task(task: Path):
    """跑一道题，把每个块收到的 system 原样抓下来（与 test_workspace_told 同法）。"""
    systems: dict[str, str] = {}
    turns: dict[str, int] = {}

    class _Client:
        def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
            block = _block_of(messages) or "?"
            systems.setdefault(
                block,
                "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system"),
            )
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
    return systems


def test_a_bare_schema_block_does_not_name_semantics_tools(tmp_path: Path) -> None:
    systems = _capture_with_task(_task(tmp_path, name="bare-menu"))
    assert systems, "no block was ever asked"
    for block, system in systems.items():
        assert "semantics.lookup" not in system, (block, system[:500])
        assert "semantics.map" not in system, block


def test_a_declared_semantics_block_still_names_them(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("BB6_TOOL_MENU", "short")
    """反例：声明了 semantics 的契约若渲染不出那一段 ⇒ 红（不许一刀切删段）。"""
    task = _task(tmp_path, name="declared-menu")
    text = (task / "task.yaml").read_text(encoding="utf-8")
    text = text.replace(
        "schema: {obligor: str}",
        "schema: {obligor: {type: str, domain: 'ENT-xx'}}",
        1,
    )
    (task / "task.yaml").write_text(text, encoding="utf-8")
    systems = _capture_with_task(task)
    assert systems
    write_system = systems.get("T-01", "")
    assert "先查 `semantics`" in write_system, write_system[:500]
    assert "`check` 是辅助" in write_system, write_system[:500]


def test_the_renderer_drops_only_the_missing_family() -> None:
    """★ 主判据的渲染层：缺哪族删哪段，有的族一个字都不许少。"""
    bare = execution_discipline({"sources", "files", "shell"})
    assert "semantics.lookup" not in bare
    assert "check.local" not in bare
    # 有 semantics、没有 check ⇒ 只缺 check 那段
    semantics_only = execution_discipline({"sources", "semantics"})
    assert "semantics.lookup" in semantics_only
    assert "check.local" not in semantics_only
    # 两族都在 ⇒ 两段都在（反例：一刀切删段会红）
    both = execution_discipline({"sources", "semantics", "check"})
    assert "semantics.lookup" in both
    assert "check.local" in both


def test_block_completion_guidance_does_not_name_sources_without_them() -> None:
    no_sources = block_completion_guidance({"files", "shell"})
    assert "sources.*" not in no_sources
    with_sources = block_completion_guidance({"sources", "files", "shell"})
    assert "sources.*" in with_sources


def test_tool_families_reads_the_live_menu() -> None:
    class _Toolset:
        def specs(self):  # type: ignore[no-untyped-def]
            return (SimpleNamespace(name="sources.read"), SimpleNamespace(name="files.write"))

    assert tool_families(_Toolset()) == {"sources", "files"}
