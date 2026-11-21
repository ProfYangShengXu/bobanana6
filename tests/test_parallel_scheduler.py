"""C2: read blocks run in parallel; the workspace keeps a single writer.

The scheduler already knew dependencies and the concurrency cap. What C2 adds is
the **workspace single-writer lock**: reads may overlap freely, but a write block
never overlaps another write block, and two writes that would overlap are
refused by name (``workspace_write_lock``) instead of "happening not to collide".

``--parallel`` still defaults to 1 (serial), which is byte-identical to before.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bobanana6.adapters import EchoToolResultClient
from bobanana6.agentloop.concurrency import GateConfig, RuntimeGate
from bobanana6.agentloop.events import EventLog
from bobanana6.assemble_impl import RunRefused
from bobanana6.contract import parse_contract
from bobanana6.core.model import ModelResponse
from bobanana6.core.plan_io import load_plan
from bobanana6.services.traces import TraceStore
from tests.test_runner import _runner, _tool_call

THREE_SOURCES = """
task_id: t-three
goal: build the panel
deliverables:
  - {name: out.csv, schema: {obligor: str, pd: float}}
sources:
  - {ref: src-1, locator: ONE_CSV}
  - {ref: src-2, locator: TWO_CSV}
  - {ref: src-3, locator: THREE_CSV}
constraints:
  hard:
    - {id: C-1, kind: presence, target: "*", spec: {min_rows: 1}, rationale: "no empty panels"}
"""


class _ByBlock:
    """Answers each block by id; a test double for a deterministic multi-block run."""

    def __init__(self, script: Mapping[str, Sequence[Mapping[str, Any]]]) -> None:
        self.script = {key: list(value) for key, value in script.items()}
        self.calls = 0

    def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
        self.calls += 1
        block = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                try:
                    block = json.loads(str(message.get("content")))["subtask"]["id"]
                except (json.JSONDecodeError, KeyError, TypeError):
                    block = ""
                if block:
                    break
        queued = self.script.get(block) or []
        entry = queued.pop(0) if len(queued) > 1 else (queued[0] if queued else {"text": "{}"})
        return ModelResponse(text=str(entry.get("text") or ""), tool_calls=tuple(entry.get("tool_calls") or ()))


def _read_payload(ref: str, row: dict[str, str]) -> str:
    return json.dumps(
        {
            "ref": ref,
            "columns": [{"name": "obligor", "dtype": "str"}, {"name": "pd", "dtype": "str"}],
            "rows": [row],
            "done": True,
        }
    )


def _merged_payload() -> str:
    rows = [{"obligor": "A-1", "pd": "0.01"}, {"obligor": "A-2", "pd": "0.02"}, {"obligor": "A-3", "pd": "0.03"}]
    return json.dumps(
        {
            "ref": "src-1",
            "columns": [{"name": "obligor", "dtype": "str"}, {"name": "pd", "dtype": "str"}],
            "rows": rows,
            "done": True,
        }
    )


def _three_read_one_write_plan() -> dict[str, Any]:
    reads = [
        {
            "id": f"T-0{index}",
            "goal": f"read source src-{index}",
            "inputs": [],
            "output": f"part-src-{index}.csv",
            "contract_ref": "t-three",
            "axis": "source",
            "mode": "read",
            "partition": None,
            "output_fields": ["obligor", "pd"],
        }
        for index in (1, 2, 3)
    ]
    write = {
        "id": "T-04",
        "goal": "assemble out.csv",
        "inputs": ["part-src-1.csv", "part-src-2.csv", "part-src-3.csv"],
        "output": "out.csv",
        "contract_ref": "t-three",
        "axis": "source",
        "mode": "write",
        "partition": "deliverable:out.csv",
        "expects": [[f"part-src-{i}.csv", "schema:obligor|pd"] for i in (1, 2, 3)],
        "output_fields": ["obligor", "pd"],
    }
    verify = {
        "id": "V1",
        "goal": "verify T-04",
        "inputs": ["out.csv"],
        "output": "verify/T-04.json",
        "contract_ref": "t-three",
        "axis": "verification",
        "mode": "verify",
        "verifies": ["T-04"],
        "check_refs": ["C-1"],
    }
    return {
        "task_id": "t-three",
        "version": 1,
        "round": 1,
        "shape": "pipeline",
        "interfaces": {
            "part-src-1.csv": "schema:obligor|pd",
            "part-src-2.csv": "schema:obligor|pd",
            "part-src-3.csv": "schema:obligor|pd",
            "out.csv": "schema:obligor|pd",
        },
        "costs": {"merge": 1.0, "execute": 40.0},
        "subtasks": [*reads, write, verify],
    }


def _two_write_plan() -> dict[str, Any]:
    def write(block: str, output: str) -> dict[str, Any]:
        return {
            "id": block,
            "goal": f"produce {output}",
            "inputs": [],
            "output": output,
            "contract_ref": "t-three",
            "axis": "source",
            "mode": "write",
            "partition": f"deliverable:{output}",
        }

    def verify(block: str, output: str) -> dict[str, Any]:
        return {
            "id": f"V-{block}",
            "goal": f"verify {block}",
            "inputs": [output],
            "output": f"verify/{block}.json",
            "contract_ref": "t-three",
            "axis": "verification",
            "mode": "verify",
            "verifies": [block],
            "check_refs": ["C-1"],
        }

    return {
        "task_id": "t-three",
        "version": 1,
        "round": 1,
        "shape": "pipeline",
        "interfaces": {"one.csv": "schema:obligor|pd", "two.csv": "schema:obligor|pd"},
        "costs": {"merge": 1.0, "execute": 30.0},
        "subtasks": [
            write("T-01", "one.csv"),
            write("T-02", "two.csv"),
            verify("T-01", "one.csv"),
            verify("T-02", "two.csv"),
        ],
    }


def _wire_parallel(runner: Any) -> None:
    base = runner.runtime
    runner.runtime_factory = lambda: replace(
        base,
        traces=TraceStore(),
        event_log=EventLog(),
        gate=RuntimeGate(GateConfig(max_concurrent=1, default_timeout=0.0)),
    )
    runner.parallel = 4


def _task_text(tmp_path: Path, plan: dict[str, Any]) -> str:
    one = tmp_path / "one.csv"
    one.write_text("obligor,pd\nA-1,0.01\n", encoding="utf-8")
    two = tmp_path / "two.csv"
    two.write_text("obligor,pd\nA-2,0.02\n", encoding="utf-8")
    three = tmp_path / "three.csv"
    three.write_text("obligor,pd\nA-3,0.03\n", encoding="utf-8")
    return (
        THREE_SOURCES.replace("ONE_CSV", str(one))
        .replace("TWO_CSV", str(two))
        .replace("THREE_CSV", str(three))
    )


def test_three_reads_run_in_parallel_and_the_write_starts_last(tmp_path: Path) -> None:
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(_three_read_one_write_plan()), encoding="utf-8")
    client = _ByBlock(
        {
            "T-01": [
                {"tool_calls": (_tool_call("sources.snapshot", {"ref": "src-1"}, "c1"),)},
                {"text": _read_payload("src-1", {"obligor": "A-1", "pd": "0.01"})},
            ],
            "T-02": [
                {"tool_calls": (_tool_call("sources.snapshot", {"ref": "src-2"}, "c2"),)},
                {"text": _read_payload("src-2", {"obligor": "A-2", "pd": "0.02"})},
            ],
            "T-03": [
                {"tool_calls": (_tool_call("sources.snapshot", {"ref": "src-3"}, "c3"),)},
                {"text": _read_payload("src-3", {"obligor": "A-3", "pd": "0.03"})},
            ],
            "T-04": [
                {"tool_calls": (_tool_call("task.upstream", {"name": "part-src-1.csv"}, "u1"),)},
                {"tool_calls": (_tool_call("task.upstream", {"name": "part-src-2.csv"}, "u2"),)},
                {"tool_calls": (_tool_call("task.upstream", {"name": "part-src-3.csv"}, "u3"),)},
                {"text": _merged_payload()},
            ],
        }
    )
    task = _task_text(tmp_path, _three_read_one_write_plan())
    runner = _runner(tmp_path, task, client)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    runner.workspace = workspace
    runner.plan = load_plan(plan_path, runner.document.contract)
    runner.readings = True
    _wire_parallel(runner)

    result = runner.run()
    assert result.ok is True, result.verdicts

    summary = json.loads((tmp_path / "reports" / "summary.json").read_text(encoding="utf-8"))
    blocks = {block["subtask"]: block for block in summary["blocks_report"]}
    assert summary["run"]["peak_concurrency"] == 3
    reads_end = max(blocks[f"T-0{i}"]["ended_at"] for i in (1, 2, 3))
    assert blocks["T-04"]["started_at"] >= reads_end


def test_two_write_blocks_are_refused_by_the_workspace_lock(tmp_path: Path) -> None:
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(_two_write_plan()), encoding="utf-8")
    task = _task_text(tmp_path, _two_write_plan())
    runner = _runner(tmp_path, task, EchoToolResultClient())
    workspace = tmp_path / "ws"
    workspace.mkdir()
    runner.workspace = workspace
    runner.plan = load_plan(plan_path, runner.document.contract)
    _wire_parallel(runner)

    with pytest.raises(RunRefused) as caught:
        runner.run()
    assert caught.value.codes == ("workspace_write_lock",)


def test_parallel_one_keeps_the_serial_path(tmp_path: Path) -> None:
    task = _task_text(tmp_path, {})
    runner = _runner(tmp_path, task, EchoToolResultClient())
    assert runner.parallel == 1
    assert parse_contract(task).contract.task_id == "t-three"
