"""C3: TOCI proposition compression (mechanical half + read-block switch).

The model writes ``claim | condition | quote``; the shell computes anchors,
digests, identities and the mandatory-token check. A quote that is not in the
source is rejected (I1), identity is content-addressed (I6), and the product must
keep every mandatory token verbatim (I2) -- the two red examples from the spec
("must not" becoming "should avoid", "3.7%" becoming "about 4%") are tested.

``--read-compress`` defaults off: the read-block instruction is byte-identical to
today unless the switch is on.
"""

from __future__ import annotations

from pathlib import Path

from bobanana6.adapters import FileOntology
from bobanana6.contract import parse_contract
from bobanana6.core.model import InputSurvey, Recon
from bobanana6.decompose import BlockBudget, Decomposer
from bobanana6.services.toci import (
    build_propositions,
    find_span,
    locator,
    mandatory_missing,
    mandatory_tokens,
    prop_id,
    rehydrate,
    render_volume,
    stale,
    sufficiency_rate,
)
from tests.test_runner import ONTOLOGY, TWO_SOURCES, _write

SOURCE = """autoreload 只能在 spec 非空时补充 -m。
默认值是 3.7%。
必须 not 修改 tests/ 目录。
仅当 A 成立时才启用。
"""


def test_identity_is_content_addressed_and_idempotent() -> None:
    start, end = find_span(SOURCE, "3.7%")
    first = prop_id("doc.md", SOURCE, start, end)
    assert first == prop_id("doc.md", SOURCE, start, end)  # idempotent
    assert locator(SOURCE, start, end).startswith("p1:")
    assert rehydrate(SOURCE, start, end) == "3.7%"
    assert stale(first.split("/")[1], SOURCE, start, end) is False

    changed = SOURCE.replace("3.7%", "3.8%")
    assert prop_id("doc.md", changed, *find_span(changed, "3.8%")) != first


def test_a_row_without_a_real_anchor_is_rejected() -> None:
    props, rejected = build_propositions(
        "doc.md",
        SOURCE,
        [("spec 非空时补充 -m", "spec 非空", "spec 非空时补充 -m"), ("凭空的一句话", "-", "原文里没有")],
    )
    assert [prop.quote for prop in props] == ["spec 非空时补充 -m"]
    assert rejected and rejected[0].invariant == "I1"


def test_a_pronoun_claim_is_rejected() -> None:
    props, rejected = build_propositions("doc.md", SOURCE, [("它不支持这种启动方式", "-", "spec 非空")])
    assert props == ()
    assert rejected[0].invariant == "I3"


def test_duplicate_spans_are_kept_once() -> None:
    props, rejected = build_propositions("doc.md", SOURCE, [("a", "-", "3.7%"), ("b", "-", "3.7%")])
    assert len(props) == 1
    assert rejected[0].invariant == "I4"


def test_the_volume_is_one_row_per_proposition() -> None:
    props, _rejected = build_propositions("doc.md", SOURCE, [("默认值是 3.7%", "-", "3.7%")])
    rendered = render_volume("doc.md", props)
    assert "#TOCI-PROP-VOLUME: 1" in rendered
    line = rendered.splitlines()[-1]
    assert line.count("|") == 4
    assert line.split(" | ")[3] == "3.7%"


def test_mandatory_tokens_survive_or_the_compression_is_red() -> None:
    source = "不得启用；默认值是 3.7%。"
    good = "不得启用 | 默认 3.7%"
    bad = "可以启用 | 大约 4%"
    assert mandatory_missing(source, good) == ()
    missing = mandatory_missing(source, bad)
    assert "不" in missing and "3.7%" in missing


def test_mandatory_tokens_cover_the_spec_classes() -> None:
    tokens = mandatory_tokens(SOURCE)
    for expected in ("3.7%", "非", "仅", "当"):
        assert expected in tokens


def test_sufficiency_threshold_is_ninety_percent() -> None:
    assert sufficiency_rate(9, 10) >= 0.90
    assert sufficiency_rate(8, 10) < 0.90


def _plan(tmp_path: Path, *, compress: bool):
    document = parse_contract(TWO_SOURCES)
    ontology = FileOntology(_write(tmp_path, "ontology.yaml", ONTOLOGY)).obtain(
        document.contract, InputSurvey()
    )
    recon = Recon(
        evidence="",
        source_ids=("src-1", "src-2"),
        findings=(),
        source_lines={"src-1": tuple([10] * 200), "src-2": tuple([10] * 200)},
    )
    budget = BlockBudget(
        max_chars=1000, min_chars=100, write_min_chars=100, write_max_chars=400
    )
    return Decomposer(
        strategy="source", block_budget=budget, read_compress=compress
    ).split(document.contract, ontology, recon)


def test_read_compress_changes_the_read_instruction(tmp_path: Path) -> None:
    on = _plan(tmp_path, compress=True)
    off = _plan(tmp_path, compress=False)
    read_on = next(block for block in on.subtasks if block.mode == "read")
    read_off = next(block for block in off.subtasks if block.mode == "read")
    assert read_on.read_instruction.startswith("把你读到的材料压成【命题卷】")
    assert "claim | locator | condition | quote" in read_on.read_instruction
    assert not read_off.read_instruction.startswith("把你读到的材料压成【命题卷】")


def test_read_compress_is_off_by_default() -> None:
    from bobanana6.cli import _parser

    assert _parser().parse_args(["run", "task.yaml"]).read_compress is False
    assert _parser().parse_args(["run", "task.yaml", "--read-compress"]).read_compress is True
