"""D3: a tool whose precondition is absent is not registered.

`task.upstream` / `task.upstream_all` only exist when the block declares at
least one input. The gate must be on `allowed_inputs`, not on "the tool slot
exists" (the slot always exists -- that is the counterexample).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.test_services import _full_toolset


def test_upstream_tools_disappear_without_declared_inputs(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    without = replace(toolset, allowed_inputs=())
    names = {spec.name for spec in without.specs()}
    assert "task.upstream" not in names
    assert "task.upstream_all" not in names


def test_upstream_tools_stay_when_inputs_are_declared(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    with_inputs = replace(toolset, allowed_inputs=("part.csv",))
    names = {spec.name for spec in with_inputs.specs()}
    # D8c: 合并入口 describe 在菜单上；旧的两个取上游入口仍可派发
    assert "describe" in names
    assert {"task.upstream", "task.upstream_all"} <= {
        spec.name for spec in with_inputs.servable_specs()
    }


def test_the_gate_is_on_inputs_not_on_the_tool_slot(tmp_path: Path) -> None:
    """Reverse guard: both tools exist in the base table, so a slot check passes."""
    from bobanana6.core.ports import _BASE_TOOL_SPECS

    slots = {spec.name for spec in _BASE_TOOL_SPECS}
    assert {"task.upstream", "task.upstream_all"} <= slots
    toolset, _registry = _full_toolset(tmp_path)
    assert "task.upstream" not in {spec.name for spec in replace(toolset, allowed_inputs=()).specs()}


def test_build_toolset_wires_allowed_inputs_from_the_subtask(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    assert toolset.allowed_inputs == tuple(toolset.task.mysubtask()["inputs"])
