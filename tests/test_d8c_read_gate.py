"""D8c 批二：read-gate 按**回执身份**判定，不按工具名。

短菜单把 `sources.read` / `sources.snapshot` 合并成 `read`，`sources.grep` 合并成
`grep`。如果"读没读过来源"仍按 `name.startswith("sources.")` 记账，短菜单下每个块
都会被 read-gate 判"没读过"。

这里的判据只有一条：**成功回执的身份是 `source:<ref>` 才算读过来源**。
`file:<path>` / `upstream:<id>` 都不算；工具名完全不参与。
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from bobanana6.agentloop.tools import ToolCall
from bobanana6.assemble_impl.produce import LoopIOImpl
from bobanana6.core.model import Budget, Snapshot, Subtask
from bobanana6.services import BoundWorkspace, build_registry
from tests.fakes import toolset_for
from tests.test_files_read import _workspace


class _OneSource:
    """一块只被授权读一份来源的最小端口（`refs` / `resolve` / `snapshot` 齐）。"""

    def refs(self) -> tuple[str, ...]:
        return ("snap-1",)

    def resolve(self, ref: str) -> str:
        if not ref:
            return "snap-1"
        if ref != "snap-1":
            raise PermissionError(f"source {ref!r} is not authorized")
        return ref

    def snapshot(self, ref: str) -> Snapshot:
        return Snapshot(ref=ref, body_path=Path("gone.csv"), captured_at="T0")

    def locator(self, ref: str) -> str:
        return ""


def _read_block_io(tmp_path: Path, *, body: bytes = b"needle\n", workspace: BoundWorkspace | None = None):
    """一个"必须读来源"的短菜单块（只有来源一条取数路）。"""
    toolset = replace(
        toolset_for("T-01", sources=True),
        sources=_OneSource(),
        workspace=workspace,
        tool_menu="short",
    )
    return LoopIOImpl(
        client=None,
        toolset=toolset,
        registry=build_registry(toolset, lambda _snapshot: body),
        judge=None,
        subtask=Subtask(
            id="T-01",
            goal="read sources",
            inputs=(),
            output="draft.md",
            contract_ref="t",
            axis="source",
            mode="read",
        ),
        budget=Budget(max_calls=4, max_wall_s=10, max_output=128),
    )


def _call(io: LoopIOImpl, name: str, arguments: dict[str, str]) -> object:
    raw = json.dumps(arguments)
    return io.execute(
        (ToolCall(call_id=f"c-{name}", name=name, arguments=arguments, raw_arguments=raw),)
    )[0]


def test_short_read_of_a_source_satisfies_the_gate(tmp_path: Path) -> None:
    """正例：短菜单 `read` 读到来源（`source:<ref>`）⇒ read-gate 放行。"""
    io = _read_block_io(tmp_path)
    assert io._must_read_sources() is True
    assert io.read_sources is False

    result = _call(io, "read", {"path": ""})

    assert result.ok is True, result.content
    assert json.loads(result.content)["identity"] == "source:snap-1"
    assert io.read_sources is True
    assert io.read_source_refs == {"snap-1"}


def test_short_read_of_a_workspace_file_does_not_satisfy_the_gate(tmp_path: Path) -> None:
    """反例：`read` 读到 `file:<path>`（自己的产物）**不算**读过来源。"""
    workspace = _workspace(tmp_path / "ws", region=("draft.md",))
    workspace.write("draft.md", "first draft\n")
    io = _read_block_io(tmp_path, workspace=workspace)
    assert io._must_read_sources() is True

    result = _call(io, "read", {"path": "draft.md"})

    assert result.ok is True, result.content
    assert json.loads(result.content)["identity"] == "file:draft.md"
    assert io.read_sources is False, "a file identity must not open the source gate"
    assert io.read_source_refs == set()


def test_short_grep_hit_on_a_source_satisfies_the_gate(tmp_path: Path) -> None:
    """另一条通道：短菜单 `grep` 命中来源（match.path = `source:<ref>`）也算读过。"""
    io = _read_block_io(tmp_path, body=b"alpha\nneedle in a haystack\n")
    assert io.read_sources is False

    result = _call(io, "grep", {"pattern": "needle"})

    assert result.ok is True, result.content
    payload = json.loads(result.content)
    assert payload["total_matches"] == 1
    assert payload["matches"][0]["path"] == "source:snap-1"
    assert io.read_sources is True
    assert io.read_source_refs == {"snap-1"}


def test_a_failed_read_does_not_satisfy_the_gate(tmp_path: Path) -> None:
    """反例（沿用旧语义）：读失败的回执没拿到任何数据，不该开门。"""
    io = _read_block_io(tmp_path)
    result = _call(io, "read", {"path": "not-authorized.md"})

    assert result.ok is False
    assert io.read_sources is False
    assert io.read_source_refs == set()


def test_short_family_gates_still_hold(tmp_path: Path) -> None:
    """族门确认：无写区 ⇒ `write` 不广告；没写过文件 ⇒ `edit` 不出现，写过才出现。"""
    empty = replace(
        toolset_for("T-1"),
        workspace=BoundWorkspace(root=tmp_path / "empty", write_region=(), frozen_paths=()),
        tool_menu="short",
    )
    names = {spec.name for spec in empty.specs()}
    assert "write" not in names and "edit" not in names

    writable = replace(
        toolset_for("T-1"),
        workspace=BoundWorkspace(root=tmp_path / "ws", write_region=("out.csv",), frozen_paths=()),
        tool_menu="short",
    )
    assert "write" in {spec.name for spec in writable.specs()}
    assert "edit" not in {spec.name for spec in writable.specs()}
    writable.workspace.write("out.csv", "x\n")  # type: ignore[union-attr]
    assert "edit" in {spec.name for spec in writable.specs()}
