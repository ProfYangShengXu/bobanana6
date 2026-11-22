"""D8a: one `read` / one `grep`, identity resolved by the shell; old names are aliases."""

from __future__ import annotations

import json
from pathlib import Path

from bobanana6.services.registry import ToolRegistry
from tests.test_services import _full_toolset


def _call(registry: ToolRegistry, name: str, args: dict) -> dict:
    tool = registry.get(name)
    assert tool is not None, name
    return json.loads(tool.handler(args))


def _workspace_with_file(tmp_path: Path):
    tools, registry = _full_toolset(tmp_path)
    tools.workspace.write("out.csv", "obligor,pd\nA-1,0.01\nB-2,0.02\n")
    return tools, registry


def test_read_resolves_a_workspace_file_as_file_identity(tmp_path: Path) -> None:
    _tools, registry = _workspace_with_file(tmp_path)
    payload = _call(registry, "read", {"path": "out.csv", "offset": 0, "limit": 1})
    assert payload["identity"] == "file:out.csv"
    assert payload["total_lines"] == 3
    assert payload["next_offset"] == 1


def test_read_resolves_an_authorized_source_as_source_identity(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    payload = _call(registry, "read", {"path": "src-1"})
    assert payload["identity"] == "source:src-1"
    assert payload["lines"]


def test_read_resolves_an_upstream_path_as_upstream_identity(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    payload = _call(registry, "read", {"path": "@T-00/part-1"})
    assert payload["identity"] == "upstream:T-00"


def test_grep_returns_path_line_and_remaining(tmp_path: Path) -> None:
    _tools, registry = _workspace_with_file(tmp_path)
    payload = _call(registry, "grep", {"pattern": "B-2", "path": "out.csv"})
    assert payload["identity"] == "file:out.csv"
    assert payload["matches"][0]["line"] == 3
    assert "remaining" in payload or payload["truncated"] is False


def test_the_old_source_read_alias_returns_the_same_window(tmp_path: Path) -> None:
    _tools, registry = _full_toolset(tmp_path)
    new = _call(registry, "read", {"path": "src-1", "offset": 0, "limit": 2})
    old = _call(registry, "sources.read", {"ref": "src-1", "offset": 0, "limit": 2})
    assert new["lines"] == old["lines"]
    assert new["next_offset"] == old["next_offset"]


def test_the_alias_is_dispatchable_and_the_menu_has_the_new_entry(tmp_path: Path) -> None:
    tools, registry = _full_toolset(tmp_path)
    assert "read" in {spec.name for spec in tools.specs()}
    assert "sources.read" in registry.names()
