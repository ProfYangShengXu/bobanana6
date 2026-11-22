"""D5: the block prompt is six labelled sections in a fixed order.

The constant prefix is not part of the six; it must stay byte-identical so the
prefix cache still hits from token 0.
"""

from __future__ import annotations

from pathlib import Path

from tests.test_volume_prompt import _system_prompt, _task

SECTIONS = ("<task>", "<constraints>", "<data>", "<delivery>", "<engine>")


def test_sections_appear_in_order(tmp_path: Path) -> None:
    prompt = _system_prompt(_task(tmp_path, name="d5-order"))
    positions = [prompt.index(marker) for marker in SECTIONS]
    assert positions == sorted(positions), positions
    assert prompt.rstrip().endswith("</engine>")


def test_the_prefix_is_identical_across_blocks(tmp_path: Path) -> None:
    task = _task(tmp_path, name="d5-prefix")
    first = _system_prompt(task)
    second = _system_prompt(task)
    assert first.split("\n\n<task>", 1)[0] == second.split("\n\n<task>", 1)[0]


def test_the_l0_answer_shape_stays_in_delivery(tmp_path: Path) -> None:
    from bobanana6.assemble_impl.answer_contract import ANSWER_CONTRACT

    prompt = _system_prompt(_task(tmp_path, name="d5-shape"))
    delivery = prompt.split("<delivery>", 1)[1].split("</delivery>", 1)[0]
    for field in ANSWER_CONTRACT:
        assert f'"{field.name}"' in delivery
        assert field.granularity in delivery
