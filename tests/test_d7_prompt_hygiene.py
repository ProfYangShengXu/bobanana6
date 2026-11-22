"""D7: no duplicate sentences, no harangue, completion+tool merged, tail bounded."""

from __future__ import annotations

import re
from pathlib import Path

from bobanana6.assemble_impl import produce
from tests.test_volume_prompt import _system_prompt, _task


def _prompt(tmp_path: Path, name: str) -> str:
    return _system_prompt(_task(tmp_path, name=name))


def test_no_sentence_appears_twice(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path, "d7-dup")
    seen: dict[str, int] = {}
    for part in re.split(r"[\n。；;！!？?]+", prompt):
        sentence = re.sub(r"[^\w\u4e00-\u9fff]", "", part)
        if len(sentence) >= 12:
            seen[sentence] = seen.get(sentence, 0) + 1
    assert {k: v for k, v in seen.items() if v > 1} == {}


def test_harangue_is_gone(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path, "d7-harangue")
    assert "那不是努力" not in prompt and "原地打转" not in prompt


def test_completion_and_tool_use_are_one_bounded_section() -> None:
    merged = produce.BLOCK_COMPLETION_GUIDANCE + produce.TOOL_USE_ENFORCEMENT_GUIDANCE
    assert len(merged) <= 350, len(merged)
    assert "取不到先换来源" in merged
    assert "要么有推进的调用" in merged


def test_the_tail_is_bounded(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path, "d7-tail")
    delivery = prompt.split("<delivery>", 1)[1].split("</delivery>", 1)[0]
    from bobanana6.assemble_impl.answer_contract import ANSWER_CONTRACT, render_prompt_contract

    prose = delivery.replace(render_prompt_contract(ANSWER_CONTRACT), "")
    assert len(prose) <= 250, len(prose)


def test_six_sections_stay_within_the_budget(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path, "d7-six")
    prefix, rest = prompt.split("\n\n<task>", 1)
    six = rest.split("</engine>", 1)[0]
    from bobanana6.assemble_impl.answer_contract import ANSWER_CONTRACT, render_prompt_contract

    six = six.replace(render_prompt_contract(ANSWER_CONTRACT), "")
    assert len(six) <= 3200, len(six)
    assert len(prefix) <= 1800, len(prefix)
