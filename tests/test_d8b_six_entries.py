"""D8b: write/edit/run/check/describe/semantics as six entries over the old impls."""

from __future__ import annotations

import json
from pathlib import Path

from tests.test_services import _full_toolset


def _call(registry, name: str, args: dict) -> dict:  # type: ignore[no-untyped-def]
    tool = registry.get(name)
    assert tool is not None, name
    return json.loads(tool.handler(args))


def test_write_edit_run_are_reachable(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    written = _call(registry, "write", {"path": "out.csv", "content": "a,b\n1,2\n"})
    assert written["bytes"] > 0 and written.get("sha256")
    edited = _call(registry, "edit", {"path": "out.csv", "edits": [{"oldText": "1,2", "newText": "1,3"}]})
    assert edited.get("sha256")
    ran = _call(registry, "run", {"command": "printf ran"})
    assert "ran" in json.dumps(ran)


def test_check_dispatches_by_level(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    local = _call(registry, "check", {"level": "local"})
    assert local is None or "checks" in local
    provenance = _call(registry, "check", {"level": "provenance"})
    assert provenance is None or isinstance(provenance, (dict, list))
    dryrun = _call(registry, "check", {"level": "dryrun"})
    assert "ok" in dryrun


def test_describe_dispatches_by_what(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    assert _call(registry, "describe", {})["id"] == "T-01"
    assert _call(registry, "describe", {"what": "contract"})["task_id"] == "task-1"
    assert "part-1" in _call(registry, "describe", {"what": "inputs"})


def test_semantics_lookup_and_field(tmp_path: Path) -> None:
    from dataclasses import replace

    from bobanana6.services.registry import build_registry

    tools, _registry = _full_toolset(tmp_path)
    registry = build_registry(replace(tools, semantics_declared=True), lambda _snap: b"")
    looked = _call(registry, "semantics", {"term": "credit.pd"})
    assert looked["found"] is True and looked["concept"] == "credit.pd"
    mapped = _call(registry, "semantics", {"term": "field:pd"})
    assert "field" in mapped


def test_the_six_entries_are_in_the_menu_with_the_old_ones(tmp_path: Path) -> None:
    tools, registry = _full_toolset(tmp_path)
    names = {spec.name for spec in tools.specs()}
    # D8c 门镜像：`edit` 与 `files.patch` 同门 —— 本块写过文件之后才亮出来。
    assert {"write", "run", "check", "describe"} <= names
    assert "edit" not in names
    tools.workspace.write("out.csv", "x\n")
    assert "edit" in {spec.name for spec in tools.specs()}
    assert {"files.write", "files.patch", "shell.run", "check.local"} <= set(registry.names())
