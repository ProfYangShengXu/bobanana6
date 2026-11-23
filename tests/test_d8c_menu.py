"""D8c P0：菜单开关 / 族映射 / 短名渲染 / 门镜像。

批三起 ``BB6_TOOL_MENU`` 默认是 ``short``；``legacy`` 仍可显式回退（环境变量或
``replace(tool_menu="legacy")``）。下面每条都构造明确口径的 ToolSet，不依赖进程环境。
"""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from bobanana6.assemble_impl import produce
from bobanana6.assemble_impl.arrival import prompt_tool_problems
from bobanana6.core.ports import _SHORT_MENU_NAMES, ToolSet
from bobanana6.services.registry import build_registry
from bobanana6.services.workspace import BoundWorkspace
from tests.fakes import toolset_for
from tests.test_services import _full_toolset


class _Menu:
    """只有菜单的轻量替身：族映射只读 `specs()`。"""

    def __init__(self, *names: str) -> None:
        self._names = names

    def specs(self) -> tuple[SimpleNamespace, ...]:
        return tuple(SimpleNamespace(name=name) for name in self._names)


def test_verb_to_family_mapping_is_explicit() -> None:
    """钉子：短菜单的 8 个动词逐个映回族名，不是从名字前缀猜。"""
    expected = {
        "write": "files",
        "edit": "files",
        "run": "shell",
        "check": "check",
        "describe": "task",
        "semantics": "semantics",
    }
    for verb, family in expected.items():
        assert produce.tool_families(_Menu(verb)) == {family}, verb
    # read / grep 有歧义：没有能力上下文时保守算 sources
    assert produce.tool_families(_Menu("read")) == {"sources"}
    assert produce.tool_families(_Menu("grep")) == {"sources"}
    # 旧名仍按前缀取族（legacy 口径）
    assert produce.tool_families(_Menu("files.write", "sources.read")) == {"files", "sources"}


class _CapabilityMenu:
    """菜单只有 read，能力由属性给出 —— 用来证明 read 的族是**按能力**算的。"""

    def __init__(self, **capabilities: object) -> None:
        self.__dict__.update(capabilities)

    def specs(self) -> tuple[SimpleNamespace, ...]:
        return (SimpleNamespace(name="read"),)


def test_read_family_follows_the_capability() -> None:
    """反例：只有工作区的块，`read` 服务的是 files，不能因为短名就硬算 sources。"""
    assert produce.tool_families(_CapabilityMenu(workspace=object())) == {"files"}
    assert produce.tool_families(_CapabilityMenu(sources=object())) == {"sources"}
    assert produce.tool_families(_CapabilityMenu(traces=object())) == {"traces"}
    assert produce.tool_families(_CapabilityMenu(allowed_inputs=("in.csv",))) == {"task"}


def test_short_menu_is_exactly_the_eight_verbs() -> None:
    assert _SHORT_MENU_NAMES == {
        "read",
        "grep",
        "write",
        "edit",
        "run",
        "check",
        "describe",
        "semantics",
    }
    tools = toolset_for("T-1", sources=True)
    assert {spec.name for spec in replace(tools, tool_menu="short").specs()} <= _SHORT_MENU_NAMES
    # legacy 仍是旧名 + 新名（回退口径保留旧广告）
    assert "sources.snapshot" in {spec.name for spec in replace(tools, tool_menu="legacy").specs()}


def test_short_prompt_renders_only_menu_tools() -> None:
    """D4：短菜单下提示词点名的工具必须都在菜单里（旧名一个都不剩）。"""
    text = produce.render_tool_names(produce.EXECUTION_DISCIPLINE, short=True)
    for old in (
        "files.write",
        "files.patch",
        "files.read",
        "shell.run",
        "sources.read",
        "sources.grep",
        "sources.snapshot",
        "check.local",
        "semantics.lookup",
        "task.upstream_all",
    ):
        assert old not in text, old
    short_menu = set(_SHORT_MENU_NAMES)
    assert prompt_tool_problems(text, short_menu) == ()


def test_short_rendering_leaves_legacy_bytes_untouched() -> None:
    assert produce.render_tool_names(produce.EXECUTION_DISCIPLINE, short=False) == produce.EXECUTION_DISCIPLINE


def test_edit_gate_mirrors_files_patch(tmp_path) -> None:  # type: ignore[no-untyped-def]
    tools, _registry = _full_toolset(tmp_path)
    short = replace(tools, tool_menu="short")
    assert "edit" not in {spec.name for spec in short.specs()}
    assert "edit" in {spec.name for spec in short.servable_specs()}
    short.workspace.write("out.csv", "x\n")  # type: ignore[union-attr]
    assert "edit" in {spec.name for spec in short.specs()}


def test_empty_write_region_hides_write_and_read_like_files(tmp_path) -> None:  # type: ignore[no-untyped-def]
    empty = BoundWorkspace(root=tmp_path / "empty", write_region=(), frozen_paths=())
    bare = replace(toolset_for("T-1"), workspace=empty, tool_menu="short")
    names = {spec.name for spec in bare.specs()}
    assert not ({"write", "edit", "read"} & names)
    # 来源还在时 read 不许被空白写区一起藏掉（它还能读来源）
    with_source = replace(bare, sources=object())
    assert "read" in {spec.name for spec in with_source.specs()}


def test_aliases_still_dispatch_when_the_menu_is_short(tmp_path) -> None:  # type: ignore[no-untyped-def]
    tools, _registry = _full_toolset(tmp_path)
    short = replace(tools, tool_menu="short", semantics_declared=True)
    registry = build_registry(short, lambda _snap: b"")
    served = set(registry.names())
    assert {"read", "write", "edit", "run", "check", "describe", "semantics"} <= served
    assert {"files.write", "files.patch", "files.read", "shell.run", "sources.snapshot"} <= served


def test_default_menu_is_short_with_the_eight_entries(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """批三：不设环境变量时默认 short；写块开场 7（edit 门），写过文件后 8。"""
    assert ToolSet.__dataclass_fields__["tool_menu"].default == "short"
    assert len(_SHORT_MENU_NAMES) == 8

    tools = replace(
        toolset_for("T-1", sources=True),
        workspace=BoundWorkspace(root=tmp_path / "ws", write_region=("out.csv",), frozen_paths=()),
        has_deliverable=True,
        semantics_declared=True,
    )
    opening = {spec.name for spec in tools.specs()}
    assert "edit" not in opening
    assert opening <= _SHORT_MENU_NAMES
    tools.workspace.write("out.csv", "x\n")  # type: ignore[union-attr]
    assert {spec.name for spec in tools.specs()} == _SHORT_MENU_NAMES
