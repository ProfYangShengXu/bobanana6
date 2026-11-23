"""D10：现场层洁净度（符号 / 工具教学 / 任务行 / 交付段去重）。

用真装配取 `messages[0]` 的 system，断言“模型实际收到的那一份”干净，
而不是只对常量做字符串检查。
"""

from __future__ import annotations

import re

from tests.test_volume_prompt import _system_prompt, _task

#: D10a：装饰符号禁用（作层级用时）。
FORBIDDEN = "★⚠①②③④●▲⇒→↑↓"


def _system(tmp_path, name: str) -> str:  # type: ignore[no-untyped-def]
    return _system_prompt(_task(tmp_path, name=name))


def test_rendered_system_has_no_decorative_symbols(tmp_path) -> None:  # type: ignore[no-untyped-def]
    system = _system(tmp_path, "d10a-symbols")
    hits = {char: system.count(char) for char in FORBIDDEN if char in system}
    assert hits == {}, hits


def test_the_guidance_is_sentences_not_fragments(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """句数不反弹、每句长度中位数 ≥ 28（碎句+符号 ⇒ 整句）。"""
    system = _system(tmp_path, "d10a-sentences")
    sentences = [
        re.sub(r"\s+", "", part)
        for part in re.split(r"[。\n；;]", system)
        if len(re.sub(r"\s+", "", part)) >= 12
    ]
    lengths = sorted(len(item) for item in sentences)
    median = lengths[len(lengths) // 2] if lengths else 0
    assert len(sentences) <= 85, len(sentences)
    assert median >= 28, median


# --------------------------------------------------------------------------- #
# D10b：八个工具各一行，按**实际菜单**渲染
# --------------------------------------------------------------------------- #

from dataclasses import replace  # noqa: E402

from bobanana6.assemble_impl import produce  # noqa: E402
from bobanana6.services.workspace import BoundWorkspace  # noqa: E402
from tests.fakes import toolset_for  # noqa: E402


def _teaching_names(toolset) -> list[str]:  # type: ignore[no-untyped-def]
    text = produce.tool_teaching(toolset)
    return re.findall(r"^- `(\w+)`：", text, re.M)


def test_tool_teaching_covers_the_whole_menu_exactly_once(tmp_path) -> None:  # type: ignore[no-untyped-def]
    tools = replace(
        toolset_for("T-1", sources=True),
        workspace=BoundWorkspace(root=tmp_path / "ws", write_region=("out.csv",), frozen_paths=()),
        has_deliverable=True,
        semantics_declared=True,
    )
    tools.workspace.write("out.csv", "x\n")  # type: ignore[union-attr]
    menu = [spec.name for spec in tools.specs()]
    names = _teaching_names(tools)
    assert sorted(names) == sorted(menu)
    assert len(names) == len(set(names)) == 8
    assert set(names) == {"read", "grep", "write", "edit", "run", "check", "describe", "semantics"}


def test_gated_tool_is_not_named_anywhere(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """没写过文件 ⇒ `edit` 不在菜单，也不许在提示词里被点名。"""
    tools = replace(
        toolset_for("T-1", sources=True),
        workspace=BoundWorkspace(root=tmp_path / "ws", write_region=("out.csv",), frozen_paths=()),
        has_deliverable=True,
    )
    assert "edit" not in {spec.name for spec in tools.specs()}
    assert "edit" not in _teaching_names(tools)
    assert "edit" not in produce.execution_discipline(
        produce.tool_families(tools), {spec.name for spec in tools.specs()}
    )


def test_check_and_semantics_teach_their_trigger() -> None:
    check_line = produce._TOOL_TEACHING["check"][0]
    semantics_line = produce._TOOL_TEACHING["semantics"][0]
    assert "交答案前" in check_line
    assert "契约里没有的词" in semantics_line


def test_the_prompt_names_exactly_the_menu(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """双向：prompt 点名的工具集合 == 菜单集合（被门控的不出现）。

    教学块只在 short 口径渲染；legacy 回退期仍按旧提示跑。
    """
    monkeypatch.setenv("BB6_TOOL_MENU", "short")
    system = _system(tmp_path, "d10b-menu")
    named = set(re.findall(r"`(\w+)`", system)) & set(produce._TOOL_TEACHING)
    assert named, "the prompt named no tool at all"
    assert "edit" not in named  # 本块还没写过文件
    assert {"read", "write", "run", "check", "describe", "grep"} <= named
