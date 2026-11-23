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
