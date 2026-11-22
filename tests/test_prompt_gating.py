"""C10：纪律段按工具族装配 —— 读块不该收到写盘纪律。

背景：`EXECUTION_DISCIPLINE` 原来是一份常量，读块（`you_may_write` 为空）
也收到 7 次 `files.write`，与契约里「不要写文件」直接冲突。
现在每段声明自己需要哪些工具族，缺族整段不出现。

★ 反向（本文件的核心）：把 `files` 从族名里拿掉 —— 写盘段必须消失，且不影响其余段；
  把它加回来 —— 必须重新出现。两条都要断言，否则「一直不出现」也能通过。
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.assemble_impl import produce

READ_ONLY = {"sources"}
FULL = {"sources", "files", "shell", "check"}


def test_read_block_gets_no_write_discipline() -> None:
    text = produce.execution_discipline(READ_ONLY)
    assert "files.write" not in text
    assert "append=true" not in text
    assert "files.patch" not in text
    assert "files.read" not in text


def test_write_block_gets_write_discipline() -> None:
    text = produce.execution_discipline(FULL)
    assert text.count("files.write") >= 4
    assert "append=true" in text
    assert "files.patch" in text


def test_read_block_still_gets_the_shared_sections() -> None:
    """删掉写盘段，不许连坐把通用段也删了。"""
    read = produce.execution_discipline(READ_ONLY)
    for header in ("## 工具说没有", "## 拿到空结果", "## 先拿到手", "## 来源里的值原样抄", "## 交之前"):
        assert header in read, header


def test_completion_guidance_drops_the_script_bullet_without_files() -> None:
    read = produce.block_completion_guidance(READ_ONLY)
    assert "大表不要手写" not in read
    write = produce.block_completion_guidance(FULL)
    assert "大表不要手写" in write


def test_legacy_constant_is_still_the_full_text() -> None:
    """旧名字保留全量：快照测试与外部引用不受影响。"""
    assert "files.write" in produce.EXECUTION_DISCIPLINE
    assert "## 产物长就分几次写" in produce.EXECUTION_DISCIPLINE


def test_families_decide_only_by_capability_not_by_name() -> None:
    """只给 `files` 不给 `shell`：脚本类那一段（要 files+shell）仍应消失。"""
    only_files = produce.execution_discipline({"sources", "files"})
    assert "## 数字必须真的算过" not in only_files
    assert "## 写在文件里的，要回读确认" in only_files
