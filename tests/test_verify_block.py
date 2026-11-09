"""verify blocks: construction guards, split legality, dispatch, and red fixtures.

The verify block is a *flow node*: it reads one write block's artifact, runs the
contract's declared constraints against it, and writes a fixed-schema report.
Three hard rules are asserted here:

  * the four split guards (`verify_target` / `verify_checks` / `verify_isolation`
    / `verify_coverage`) actually fire -- every one has a red fixture;
  * a verify block never reaches a worker (`_block_specs` skips it) and never
    calls the model (a counting proxy around the injected client stays at 0);
  * seven deliberately corrupted artifacts are all judged red -- a verifier that
    is always green is the exact failure mode this feature exists to prevent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fakes import bundle, constraint, contract, mini_ontology, plan, subtask

from bobanana6.agentloop.events import EventLog
from bobanana6.assemble_impl.produce import build_verify_report
from bobanana6.assemble_impl.runner import Runner
from bobanana6.assemble_impl.runtime import BlockRuntime
from bobanana6.contract import parse_contract
from bobanana6.core.checkers.base import CheckContext
from bobanana6.core.model import Artifact, Budget, PlanCosts
from bobanana6.core.split import STRUCTURAL_CHECKS, check_split
from bobanana6.decompose.strategies import (
    VERIFY_BLOCK_FEWSHOT,
    VERIFY_BLOCK_GUIDANCE,
    add_verify_blocks,
)
from bobanana6.sources import SnapshotStore

# --------------------------------------------------------------------------- #
# field validation (the six constructible rules from spec §2)
# --------------------------------------------------------------------------- #


def verify_block(**overrides: Any) -> Any:
    values = {
        "sid": "V1",
        "output": "verify/T-01.json",
        "inputs": ("out.csv",),
        "axis": "verification",
        "mode": "verify",
        "verifies": ("T-01",),
        "check_refs": ("C-1",),
    }
    values.update(overrides)
    return subtask(**values)


def test_verify_mode_is_legal_with_verifies_and_check_refs() -> None:
    block = verify_block()
    assert block.mode == "verify" and block.verifies == ("T-01",) and block.check_refs == ("C-1",)


def test_verify_block_requires_at_least_one_verifies() -> None:
    with pytest.raises(ValueError, match="at least one verified block"):
        verify_block(verifies=())


def test_verify_block_requires_at_least_one_check_ref() -> None:
    with pytest.raises(ValueError, match="at least one constraint id"):
        verify_block(check_refs=())


def test_verify_block_must_not_declare_reads() -> None:
    with pytest.raises(ValueError, match="must not declare reads"):
        verify_block(reads=(("s1", 0, 10),))


def test_verify_block_must_not_declare_output_fields() -> None:
    with pytest.raises(ValueError, match="must not declare output_fields"):
        verify_block(output_fields=("pd_3y",))


def test_verify_report_must_live_under_verify_dir() -> None:
    with pytest.raises(ValueError, match="under verify/"):
        verify_block(output="out.csv")


def test_non_verify_block_must_not_declare_verify_fields() -> None:
    with pytest.raises(ValueError, match="only a verify block"):
        subtask("T-02", mode="write", output="out.csv", verifies=("T-01",))


def test_unknown_mode_is_still_rejected() -> None:
    with pytest.raises(ValueError, match="unknown subtask mode"):
        subtask("T-01", mode="probe")


# --------------------------------------------------------------------------- #
# split legality: the four new structural guards
# --------------------------------------------------------------------------- #


def verify_plan(**overrides: Any) -> Any:
    writer = subtask("T-01", mode="write", output="out.csv", axis="source")
    verifier = verify_block()
    values = {
        "subtasks": (writer, verifier),
        "shape": "star",
        "interfaces": {"out.csv": "schema:pd"},
        "costs": PlanCosts(merge=1.0, execute=10.0),
    }
    values.update(overrides)
    return plan(**values)


def verify_bundle(**overrides: Any) -> Any:
    values = {"hard": (constraint("C-1", "presence", "out.csv", {"min_rows": 1}),)}
    values.update(overrides)
    return bundle(**values)


def split_report(item: Any = None, item_bundle: Any = None, contract_: Any = None, **kwargs: Any) -> Any:
    return check_split(
        item if item is not None else verify_plan(),
        contract_ if contract_ is not None else contract(),
        item_bundle if item_bundle is not None else verify_bundle(),
        mini_ontology(),
        frozen_hash=mini_ontology().content_hash(),
        **kwargs,
    )


def test_the_four_verify_guards_are_structural_checks() -> None:
    for name in ("verify_target", "verify_checks", "verify_isolation", "verify_coverage"):
        assert name in STRUCTURAL_CHECKS
    assert len(STRUCTURAL_CHECKS) == 8


def test_a_plan_with_one_write_and_one_verify_is_legal() -> None:
    result = split_report()
    assert result.ok, result.codes()
    assert set(result.checks_run) >= {"verify_target", "verify_checks", "verify_isolation", "verify_coverage"}


def test_verify_target_rejects_an_unknown_block() -> None:
    broken = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"), verify_block(verifies=("T-99",))))
    assert "verify_target" in split_report(item=broken).codes()


def test_verify_target_rejects_a_read_block() -> None:
    reader = subtask("R-01", mode="read", output="part.txt")
    writer = subtask("T-01", mode="write", output="out.csv")
    verifier = verify_block(verifies=("R-01",), inputs=("part.txt",))
    broken = verify_plan(subtasks=(reader, writer, verifier), interfaces={"out.csv": "s", "part.txt": "s"})
    assert "verify_target" in split_report(item=broken).codes()


def test_verify_target_rejects_a_verifier_below_its_target() -> None:
    # No dependency on the writer => both sit at layer 0 => not "above".
    broken = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"), verify_block(inputs=())))
    codes = split_report(item=broken).codes()
    assert "verify_target" in codes


def test_verify_checks_rejects_a_ref_that_is_not_in_the_bundle() -> None:
    broken = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"), verify_block(check_refs=("C-404",))))
    assert "verify_checks" in split_report(item=broken).codes()


def test_verify_isolation_rejects_a_report_declared_as_a_deliverable() -> None:
    broken = verify_plan(
        subtasks=(subtask("T-01", mode="write", output="out.csv"), verify_block()),
    )
    codes = split_report(item=broken, contract_=contract(("out.csv", "verify/T-01.json"))).codes()
    assert "verify_isolation" in codes


def test_verify_isolation_rejects_inputs_that_are_not_the_verified_outputs() -> None:
    broken = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"), verify_block(inputs=("other.csv",))))
    assert "verify_isolation" in split_report(item=broken).codes()


def test_verify_coverage_rejects_a_write_block_with_no_verifier() -> None:
    only_writer = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"),))
    assert "verify_coverage" in split_report(item=only_writer, require_verify=True).codes()


def test_verify_coverage_rejects_one_write_block_covered_twice() -> None:
    writer = subtask("T-01", mode="write", output="out.csv")
    first = verify_block(sid="V1", output="verify/T-01.json")
    second = verify_block(sid="V2", output="verify/T-01-copy.json")
    broken = verify_plan(subtasks=(writer, first, second))
    assert "verify_coverage" in split_report(item=broken).codes()


def test_require_verify_turns_coverage_on_even_with_zero_verify_blocks() -> None:
    legacy = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"),))
    assert "verify_coverage" not in split_report(item=legacy).codes()
    assert "verify_coverage" in split_report(item=legacy, require_verify=True).codes()


def test_decomposer_appends_one_verifier_per_write_block() -> None:
    writer = subtask("T-01", mode="write", output="out.csv")
    base = verify_plan(subtasks=(writer,))
    augmented = add_verify_blocks(base, verify_bundle().hard)
    assert [block.id for block in augmented.subtasks] == ["T-01", "V1"]
    verifier = augmented.subtasks[-1]
    assert verifier.mode == "verify"
    assert verifier.verifies == ("T-01",)
    assert verifier.check_refs == ("C-1",)
    assert verifier.output == "verify/T-01.json"
    # idempotent
    assert add_verify_blocks(augmented, verify_bundle().hard) is augmented


def test_verify_block_guidance_keeps_the_spec_wording() -> None:
    assert "每个 write 块后面必须跟一个 verify 块" in VERIFY_BLOCK_GUIDANCE
    assert "check_refs 写契约里已有的约束 id，不许现编" in VERIFY_BLOCK_GUIDANCE
    assert "没有 check_refs，等于没验" in VERIFY_BLOCK_FEWSHOT


# --------------------------------------------------------------------------- #
# dispatch: no worker, no model request
# --------------------------------------------------------------------------- #


class _NullClient:
    """Any call through this client is a bug: verify blocks issue no requests."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        raise AssertionError("verify block must not call the model")


def _runner(tmp_path: Path, task_text: str) -> Runner:
    document = parse_contract(task_text)
    store = SnapshotStore(root=tmp_path / "snapshots")
    client = _NullClient()
    return Runner(
        document=document,
        ontology_port=None,  # type: ignore[arg-type] — the verify path never uses it
        decomposer=None,  # type: ignore[arg-type]
        constraint_source=None,  # type: ignore[arg-type]
        runtime=BlockRuntime(
            client=client,
            store=store,
            contract=document.contract,
            budget=Budget(max_calls=4, max_wall_s=30, max_output=512),
            event_log=EventLog(),
        ),
        fetcher=None,  # type: ignore[arg-type]
        store=store,
        now="2026-11-09T00:00:00Z",
        epoch=lambda: 1.0,
        workspace=tmp_path,
        report_dir=tmp_path / "reports",
    )


def document_bundle(runner: Runner) -> Any:
    """The compiled bundle for the parsed document (declared hard + soft)."""
    return bundle(hard=tuple(runner.document.hard))


TASK_TEXT = """
task_id: verify-task
goal: produce a summary table
deliverables:
  - name: out/summary.csv
    schema: {name: str, value: str}
constraints:
  hard:
    - id: C-1
      kind: execution
      target: out/summary.csv
      spec:
        command: "python3 check_csv.py out/summary.csv"
        expect_stdout: "OK rows=3 sum=6"
      rationale: "the table must contain exactly the three measured rows"
"""


def _plan() -> Any:
    writer = subtask("T-01", mode="write", output="out/summary.csv")
    verifier = verify_block(output="verify/T-01.json", inputs=("out/summary.csv",))
    return plan(
        subtasks=(writer, verifier),
        shape="star",
        interfaces={"out/summary.csv": "schema:name|value"},
        costs=PlanCosts(merge=1.0, execute=10.0),
    )


def test_block_specs_skip_verify_blocks() -> None:
    runner = _runner(Path("/tmp"), TASK_TEXT)
    specs = runner._block_specs(_plan())
    assert [spec.block_id for spec in specs] == ["T-01"]


def test_run_verify_block_writes_a_report_and_issues_no_request(tmp_path: Path) -> None:
    runner = _runner(tmp_path, TASK_TEXT)
    (tmp_path / "check_csv.py").write_text(
        "import csv,sys\n"
        "rows=list(csv.reader(open(sys.argv[1],encoding='utf-8')))\n"
        "print('OK rows=3 sum=6' if len(rows)-1==3 else f'FAIL: rows={len(rows)-1}')\n",
        encoding="utf-8",
    )
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "summary.csv").write_text("name,value\na,1\nb,2\nc,3\n", encoding="utf-8")
    context = CheckContext(custom_checks=runner._custom_checks())
    pieces = {"out/summary.csv": Artifact(name="out/summary.csv")}
    outcome = runner._run_verify_block(
        _plan().subtasks[1], plan=_plan(), bundle=document_bundle(runner), context=context, pieces=pieces
    )
    report = json.loads((tmp_path / "verify" / "T-01.json").read_text(encoding="utf-8"))
    assert outcome.verdict.ok is True
    assert report["ok"] is True and report["failed_count"] == 0
    assert report["block"] == "V1" and report["verifies"] == ["T-01"]
    assert list(report) == ["block", "verifies", "ok", "checks", "failed_count"]
    assert outcome.gate_detail["verify_report"].endswith("verify/T-01.json")
    assert runner.runtime.client.calls == 0


# --------------------------------------------------------------------------- #
# seven red fixtures: each corrupts the artifact in a different way
# --------------------------------------------------------------------------- #

_GOOD = "name,value\na,1\nb,2\nc,3\n"

#: (name, file content or None = do not write the artifact, extra files)
_CORRUPTIONS = [
    ("missing column", "name\na\nb\nc\n", {}),
    ("extra row", "name,value\na,1\nb,2\nc,3\nd,4\n", {}),
    ("wrong value", "name,value\na,1\nb,2\nc,4\n", {}),
    ("empty file", "", {}),
    ("wrong delimiter", "name;value\na;1\nb;2\nc;3\n", {}),
    ("wrong filename", None, {"out/other.csv": _GOOD}),
    ("wrong order", "name,value\nc,3\nb,2\na,1\n", {}),
]


@pytest.mark.parametrize(("case", "content", "extra"), _CORRUPTIONS, ids=[row[0] for row in _CORRUPTIONS])
def test_each_corrupted_artifact_is_judged_red(
    tmp_path: Path, case: str, content: str | None, extra: dict[str, str]
) -> None:
    runner = _runner(tmp_path, TASK_TEXT)
    (tmp_path / "check_csv.py").write_text(
        "import csv,sys\n"
        "rows=list(csv.reader(open(sys.argv[1],encoding='utf-8')))\n"
        "if not rows: print('FAIL: empty file'); sys.exit(0)\n"
        "header=rows[0]; body=rows[1:]\n"
        "if header!=['name','value']: print(f'FAIL: header {header}'); sys.exit(0)\n"
        "if len(body)!=3: print(f'FAIL: rows={len(body)}'); sys.exit(0)\n"
        "if [r[0] for r in body]!=['a','b','c']: print(f\"FAIL: order {[r[0] for r in body]}\"); sys.exit(0)\n"
        "total=sum(int(r[1]) for r in body)\n"
        "if total!=6: print(f'FAIL: sum={total}'); sys.exit(0)\n"
        "print('OK rows=3 sum=6')\n",
        encoding="utf-8",
    )
    (tmp_path / "out").mkdir()
    if content is not None:
        (tmp_path / "out" / "summary.csv").write_text(content, encoding="utf-8")
    for name, text in extra.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    context = CheckContext(custom_checks=runner._custom_checks())
    pieces = {"out/summary.csv": Artifact(name="out/summary.csv")}
    outcome = runner._run_verify_block(
        _plan().subtasks[1], plan=_plan(), bundle=document_bundle(runner), context=context, pieces=pieces
    )
    report = json.loads((tmp_path / "verify" / "T-01.json").read_text(encoding="utf-8"))
    assert outcome.verdict.ok is False, case
    assert report["ok"] is False and report["failed_count"] == 1, case
    check = report["checks"][0]
    assert check["id"] == "C-1" and check["kind"] == "execution"
    assert "OK rows=3 sum=6" in check["detail"], check["detail"]
    assert "FAIL" in check["detail"] or "does not contain" in check["detail"], check["detail"]
    assert runner.runtime.client.calls == 0


def test_build_verify_report_enforces_the_fixed_schema() -> None:
    report = build_verify_report(
        "V1",
        ["T-01"],
        [
            {"id": "C-1", "kind": "execution", "ok": False, "detail": "[C-1] expected 48 got 47"},
            {"id": "C-2", "kind": "presence", "ok": True, "detail": "[C-2] ok"},
        ],
    )
    assert report["ok"] is False and report["failed_count"] == 1
    assert report["checks"][0] == {
        "id": "C-1",
        "kind": "execution",
        "ok": False,
        "detail": "[C-1] expected 48 got 47",
    }


def test_deleting_the_only_verify_block_still_reports_coverage() -> None:
    """criterion ⑥: the plan remembers it was verify-enabled, so a deletion is red."""
    from dataclasses import replace

    base = verify_plan(subtasks=(subtask("T-01", mode="write", output="out.csv"),))
    augmented = add_verify_blocks(base, verify_bundle().hard)
    assert split_report(item=augmented).ok
    removed = replace(augmented, subtasks=tuple(block for block in augmented.subtasks if block.mode != "verify"))
    assert "verify_coverage" in split_report(item=removed).codes()


def test_verify_checks_rejects_a_ref_that_targets_another_block() -> None:
    writer = subtask("T-01", mode="write", output="out.csv")
    other = subtask("T-02", mode="write", output="other.csv")
    verifier = verify_block(check_refs=("C-other",))
    item = verify_plan(
        subtasks=(writer, other, verifier),
        interfaces={"out.csv": "s", "other.csv": "s"},
    )
    item_bundle = bundle(
        hard=(
            constraint("C-1", "presence", "out.csv", {"min_rows": 1}),
            constraint("C-other", "presence", "other.csv", {"min_rows": 1}),
        )
    )
    assert "verify_checks" in split_report(item=item, item_bundle=item_bundle).codes()


def test_verify_output_cannot_escape_the_verify_directory() -> None:
    with pytest.raises(ValueError, match="stay inside verify/"):
        verify_block(output="verify/../../pwned.json")


def test_verify_does_not_change_the_deliverable(tmp_path: Path) -> None:
    """criterion ④: the verifier reads the artifact; its sha256 must not move."""
    import hashlib

    runner = _runner(tmp_path, TASK_TEXT)
    (tmp_path / "check_csv.py").write_text(
        "import csv,sys\n"
        "rows=list(csv.reader(open(sys.argv[1],encoding='utf-8')))\n"
        "print('OK rows=3 sum=6' if len(rows)-1==3 else 'FAIL')\n",
        encoding="utf-8",
    )
    (tmp_path / "out").mkdir()
    deliverable = tmp_path / "out" / "summary.csv"
    deliverable.write_text("name,value\na,1\nb,2\nc,3\n", encoding="utf-8")
    before = hashlib.sha256(deliverable.read_bytes()).hexdigest()
    context = CheckContext(custom_checks=runner._custom_checks())
    runner._run_verify_block(
        _plan().subtasks[1],
        plan=_plan(),
        bundle=document_bundle(runner),
        context=context,
        pieces={"out/summary.csv": Artifact(name="out/summary.csv")},
    )
    after = hashlib.sha256(deliverable.read_bytes()).hexdigest()
    assert before == after
    assert (tmp_path / "verify" / "T-01.json").is_file()


def test_a_missing_artifact_makes_the_report_red_even_if_the_command_passes(tmp_path: Path) -> None:
    """A command-only assertion must not certify a block that never produced anything."""
    runner = _runner(tmp_path, TASK_TEXT)
    (tmp_path / "check_csv.py").write_text("print('OK rows=3 sum=6')\n", encoding="utf-8")
    context = CheckContext(custom_checks=runner._custom_checks())
    outcome = runner._run_verify_block(
        _plan().subtasks[1],
        plan=_plan(),
        bundle=document_bundle(runner),
        context=context,
        pieces={},
    )
    report = json.loads((tmp_path / "verify" / "T-01.json").read_text(encoding="utf-8"))
    assert outcome.verdict.ok is False
    assert report["ok"] is False
    assert any("artifact" in entry["id"] for entry in report["checks"])


def test_an_unwritable_report_is_a_named_failure(tmp_path: Path) -> None:
    """Report IO failure = named failed verdict, not a run-level crash."""
    runner = _runner(tmp_path, TASK_TEXT)
    (tmp_path / "check_csv.py").write_text("print('OK rows=3 sum=6')\n", encoding="utf-8")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "summary.csv").write_text("name,value\na,1\nb,2\nc,3\n", encoding="utf-8")
    (tmp_path / "verify").write_text("not a directory", encoding="utf-8")
    context = CheckContext(custom_checks=runner._custom_checks())
    outcome = runner._run_verify_block(
        _plan().subtasks[1],
        plan=_plan(),
        bundle=document_bundle(runner),
        context=context,
        pieces={"out/summary.csv": Artifact(name="out/summary.csv")},
    )
    assert outcome.verdict.ok is False
    assert "verify-report" in outcome.verdict.failed


def test_generated_verify_ids_do_not_collide_with_existing_blocks() -> None:
    """A hand-written plan may already own `V1`; the generated verifier must move."""
    writer = subtask("V1", mode="write", output="out.csv")
    other = subtask("T-02", mode="write", output="other.csv")
    base = verify_plan(subtasks=(writer, other), interfaces={"out.csv": "s", "other.csv": "s"})
    augmented = add_verify_blocks(
        base,
        (
            constraint("C-1", "presence", "out.csv", {"min_rows": 1}),
            constraint("C-2", "presence", "other.csv", {"min_rows": 1}),
        ),
    )
    ids = [block.id for block in augmented.subtasks]
    outputs = [block.output for block in augmented.subtasks]
    assert len(ids) == len(set(ids))
    assert len(outputs) == len(set(outputs))
    assert [block.id for block in augmented.subtasks if block.mode == "verify"] == ["V1V", "V2"]
