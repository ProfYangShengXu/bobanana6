"""D2: a block with an empty write region must not advertise files.* .

Old behaviour (advertise + describe "no write region") is still reachable behind
BB6_ADVERTISE_WRITE_WITHOUT_REGION=1; the default hides the file tools and adds
one sentence to the identity section.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from bobanana6.assemble_impl.produce import no_write_scope_note
from bobanana6.core.ports import ToolSet
from bobanana6.services.workspace import BoundWorkspace
from tests.test_services import _full_toolset


def _blocked(toolset: ToolSet, tmp_path: Path) -> ToolSet:
    return replace(
        toolset,
        workspace=BoundWorkspace(root=tmp_path / "empty", write_region=(), frozen_paths=()),
    )


def test_an_empty_write_region_hides_every_file_tool(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    names = {spec.name for spec in _blocked(toolset, tmp_path).specs()}
    assert not {name for name in names if name.startswith("files.")}
    # D8c 门镜像：短名的写/改入口与 files.* 同门；read 仍可读来源，run 不受写区影响
    assert not ({"write", "edit"} & names)
    assert "read" in names
    # everything else the block held is still there (write gate only)
    assert "run" in names


def test_the_old_advertising_is_restored_by_the_switch(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    restored = replace(_blocked(toolset, tmp_path), advertise_empty_write=True)
    names = {spec.name for spec in restored.specs()}
    assert {"write", "read"} <= names
    assert {"files.patch", "edit"} <= {spec.name for spec in restored.servable_specs()}


def test_the_identity_note_only_appears_without_a_write_region(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    assert no_write_scope_note(toolset) == ""
    assert "没有写权限" in no_write_scope_note(_blocked(toolset, tmp_path))
    assert no_write_scope_note(replace(_blocked(toolset, tmp_path), advertise_empty_write=True)) == ""


def test_a_write_block_keeps_files_write_and_has_no_note(tmp_path: Path) -> None:
    toolset, _registry = _full_toolset(tmp_path)
    names = {spec.name for spec in toolset.specs()}
    assert "write" in names
    assert no_write_scope_note(toolset) == ""
