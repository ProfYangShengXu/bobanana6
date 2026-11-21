"""C1: a plan can be supplied from outside, but only after five load-time checks.

Red: each of the five illegal shapes is refused by ``validate_plan`` /
``load_plan`` with its own code -- before a single block runs.
Green: a legal plan loads, round-trips, and produces the same run readings as the
internally derived plan. With no ``--plan`` the pipeline is byte-identical.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from bobanana6.adapters import EchoToolResultClient
from bobanana6.contract import parse_contract
from bobanana6.core.plan_io import (
    PlanInvalid,
    load_plan,
    plan_from_payload,
    plan_to_payload,
    validate_plan,
)
from bobanana6.decompose import Decomposer
from tests.test_runner import ONE_SOURCE, _csv, _runner


def _contract():
    return parse_contract(ONE_SOURCE).contract


def _block(block_id: str, output: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": block_id,
        "goal": f"produce {output}",
        "inputs": [],
        "output": output,
        "contract_ref": "t-one",
        "axis": "source",
        "mode": "write",
        "partition": f"deliverable:{output}",
    }
    payload.update(overrides)
    return payload


def _verify(verifies: tuple[str, ...]) -> dict[str, Any]:
    return {
        "id": "V1",
        "goal": "verify the deliverable",
        "inputs": ["out.csv"],
        "output": "verify/T-01.json",
        "contract_ref": "t-one",
        "axis": "verification",
        "mode": "verify",
        "verifies": list(verifies),
        "check_refs": ["C-1"],
    }


def _payload(subtasks: list[dict[str, Any]], **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "task_id": "t-one",
        "version": 1,
        "round": 1,
        "shape": "pipeline",
        "subtasks": subtasks,
    }
    payload.update(overrides)
    return payload


def _valid_payload() -> dict[str, Any]:
    return _payload(
        [_block("T-01", "out.csv"), _verify(("T-01",))],
        shape="star",
        interfaces={"out.csv": "schema:amount|obligor|pd"},
        costs={"merge": 0.0, "execute": 10.0},
        verify_required=True,
    )


def _codes(problems) -> set[str]:
    return {problem.code for problem in problems}


def test_a_legal_plan_passes_all_five_checks() -> None:
    plan = plan_from_payload(_valid_payload())
    assert validate_plan(plan, _contract()) == ()


def test_a_cycle_is_refused() -> None:
    payload = _payload(
        [
            _block("T-01", "a.csv", inputs=["b.csv"], partition=None),
            _block("T-02", "b.csv", inputs=["a.csv"], partition=None),
            _verify(("T-01", "T-02")),
        ]
    )
    assert "plan_cycle" in _codes(validate_plan(plan_from_payload(payload), _contract()))


def test_a_duplicate_output_is_refused() -> None:
    payload = _payload(
        [
            _block("T-01", "out.csv", partition=None),
            _block("T-02", "out.csv", partition=None),
            _verify(("T-01", "T-02")),
        ]
    )
    assert "plan_duplicate_output" in _codes(validate_plan(plan_from_payload(payload), _contract()))


def test_two_write_blocks_in_one_layer_may_not_share_a_partition() -> None:
    payload = _payload(
        [
            _block("T-01", "out.csv", partition="deliverable:shared"),
            _block("T-02", "other.csv", partition="deliverable:shared"),
            _verify(("T-01", "T-02")),
        ]
    )
    assert "plan_partition_conflict" in _codes(validate_plan(plan_from_payload(payload), _contract()))


def test_a_write_block_without_a_verifier_is_refused() -> None:
    payload = _payload([_block("T-01", "out.csv")])
    assert "plan_write_unverified" in _codes(validate_plan(plan_from_payload(payload), _contract()))


def test_an_input_that_names_no_upstream_output_is_refused() -> None:
    payload = _payload(
        [
            _block("T-01", "out.csv", inputs=["不存在.csv"]),
            _verify(("T-01",)),
        ]
    )
    assert "plan_unknown_input" in _codes(validate_plan(plan_from_payload(payload), _contract()))


def test_load_plan_refuses_before_the_first_block_runs(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(_payload([_block("T-01", "out.csv")])), encoding="utf-8")
    with pytest.raises(PlanInvalid) as caught:
        load_plan(path, _contract())
    assert caught.value.codes == ("plan_write_unverified",)


def test_load_plan_reads_and_round_trips_a_legal_plan(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")
    plan = load_plan(path, _contract())
    assert plan.subtask_ids == ("T-01",)
    assert [block.id for block in plan.subtasks] == ["T-01", "V1"]
    assert plan_from_payload(plan_to_payload(plan)) == plan


def test_a_loaded_plan_runs_end_to_end(tmp_path: Path) -> None:
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")
    runner = _runner(tmp_path, ONE_SOURCE.replace("SOURCE_CSV", str(source)), EchoToolResultClient())
    runner.plan = load_plan(path, runner.document.contract)
    result = runner.run()

    assert result.ok is True
    assert result.plan.subtask_ids == ("T-01",)
    assert [block.id for block in result.plan.subtasks] == ["T-01", "V1"]
    assert result.verdicts["T-01"].ok is True
    assert "V1" in result.verify_reports


def test_the_plan_flag_is_off_by_default() -> None:
    """Reverse acceptance: no ``--plan`` ⇒ ``None`` on the runner (internal derivation)."""
    from bobanana6.cli import _parser

    default = _parser().parse_args(["run", "task.yaml"])
    assert default.plan == ""
    explicit = _parser().parse_args(["run", "task.yaml", "--plan", "plan.json"])
    assert explicit.plan == "plan.json"


def test_a_loaded_plan_matches_the_internal_derivation(tmp_path: Path) -> None:
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    task = ONE_SOURCE.replace("SOURCE_CSV", str(source))

    # run A: the decomposer derives the plan (with verify blocks, as production does).
    runner_a = _runner(tmp_path, task, EchoToolResultClient())
    runner_a.decomposer = Decomposer(strategy="source", constraints=runner_a.document.hard)
    result_a = runner_a.run()

    # run B: the very same plan, serialized and loaded through the validator.
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan_to_payload(result_a.plan)), encoding="utf-8")
    second = tmp_path / "b"
    second.mkdir()
    runner_b = _runner(second, task, EchoToolResultClient())
    runner_b.plan = load_plan(path, runner_b.document.contract)
    result_b = runner_b.run()

    assert result_a.plan == result_b.plan
    assert result_a.verdicts.keys() == result_b.verdicts.keys()
    assert result_a.assembly.passed is True
    assert result_b.assembly.passed is True
