"""Plan input: read a serialized ``SplitPlan`` and refuse it before any block runs.

The orchestrator can take its plan from outside (``--plan``). That plan is
*declared*, not derived, so five structural rules must hold before it is allowed
to schedule anything:

1. the dependency graph has no cycle;
2. every ``output`` is globally unique;
3. write blocks in the same layer never claim the same partition;
4. every write block is covered by a verify block;
5. every input names the output of an *upstream* block.

The checks live here (zero-model) so a bad plan fails at load time with a named
code instead of failing after a worker already burned calls. Nothing in this
module looks at model behaviour: it is a pure function of the plan and contract.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .model import PlanCosts, SplitPlan, Subtask, TaskContract
from .split import subtask_layers

__all__ = [
    "CODES",
    "PlanInvalid",
    "PlanProblem",
    "load_plan",
    "plan_from_payload",
    "plan_to_payload",
    "validate_plan",
]

#: Stable codes, in reporting order. A caller can branch on these without
#: parsing the English detail text.
CODES: tuple[str, ...] = (
    "plan_cycle",
    "plan_duplicate_output",
    "plan_partition_conflict",
    "plan_write_unverified",
    "plan_unknown_input",
    "plan_malformed",
)


@dataclass(frozen=True)
class PlanProblem:
    code: str
    detail: str
    block_ids: tuple[str, ...] = ()  # blame: whitelist — 只用于报错定位，不参与判定


class PlanInvalid(ValueError):
    """A plan was refused at load time. ``codes`` names the exact rule(s)."""

    def __init__(self, problems: tuple[PlanProblem, ...]) -> None:
        self.problems = problems
        self.codes = tuple(problem.code for problem in problems)
        detail = "; ".join(f"{problem.code}: {problem.detail}" for problem in problems)
        super().__init__(detail or "the plan is invalid")


def _text(payload: Mapping[str, Any], key: str, default: str = "") -> str:  # blame: whitelist — 解析缺省值，不参与判定
    value = payload.get(key)
    return default if value is None else str(value)


def _strings(payload: Mapping[str, Any], key: str) -> tuple[str, ...]:
    value = payload.get(key) or ()
    if not isinstance(value, (list, tuple)):
        raise TypeError(f"{key} must be a list")
    return tuple(str(item) for item in value)


def _subtask_from_payload(payload: Mapping[str, Any], *, task_id: str) -> Subtask:
    if not isinstance(payload, Mapping):
        raise TypeError("every subtask must be an object")
    expects = payload.get("expects") or ()
    reads = payload.get("reads") or ()
    return Subtask(
        id=str(payload["id"]),
        goal=_text(payload, "goal"),
        inputs=_strings(payload, "inputs"),
        output=str(payload["output"]),
        contract_ref=_text(payload, "contract_ref", task_id),
        axis=_text(payload, "axis", "source"),
        mode=_text(payload, "mode", "write"),
        partition=None if payload.get("partition") is None else str(payload["partition"]),
        expects=tuple((str(left), str(right)) for left, right in expects),
        output_fields=_strings(payload, "output_fields"),
        reads=tuple((str(ref), int(start), int(end)) for ref, start, end in reads),
        verifies=_strings(payload, "verifies"),
        check_refs=_strings(payload, "check_refs"),
    )


def plan_from_payload(payload: Mapping[str, Any]) -> SplitPlan:
    """Build a :class:`SplitPlan` from its JSON form (no validation yet)."""
    if not isinstance(payload, Mapping):
        raise TypeError("the plan must be a JSON object")
    task_id = str(payload["task_id"])
    subtasks = payload.get("subtasks")
    if not isinstance(subtasks, (list, tuple)):
        raise TypeError("subtasks must be a list")
    costs = payload.get("costs")

    return SplitPlan(
        task_id=task_id,
        version=int(payload.get("version") or 1),
        round=int(payload.get("round") or 0),
        subtasks=tuple(_subtask_from_payload(item, task_id=task_id) for item in subtasks),
        shape=_text(payload, "shape", "pipeline"),
        interfaces=dict(payload.get("interfaces") or {}),
        recon_evidence=_text(payload, "recon_evidence"),
        costs=None
        if costs is None
        else PlanCosts(merge=int(costs.get("merge", 0)), execute=int(costs.get("execute", 0))),  # blame: whitelist — 缺失成本按 0 读，随后由切分检查判
        refusal=_text(payload, "refusal"),
        verify_required=bool(payload.get("verify_required", False)),  # blame: whitelist — 缺失标记按 False 读，不参与判定
    )


def plan_to_payload(plan: SplitPlan) -> dict[str, Any]:
    """The exact JSON form :func:`plan_from_payload` reads back."""
    return {
        "task_id": plan.task_id,
        "version": plan.version,
        "round": plan.round,
        "shape": plan.shape,
        "interfaces": dict(plan.interfaces),
        "recon_evidence": plan.recon_evidence,
        "costs": None
        if plan.costs is None
        else {"merge": plan.costs.merge, "execute": plan.costs.execute},
        "refusal": plan.refusal,
        "verify_required": plan.verify_required,
        "subtasks": [
            {
                "id": block.id,
                "goal": block.goal,
                "inputs": list(block.inputs),
                "output": block.output,
                "contract_ref": block.contract_ref,
                "axis": block.axis,
                "mode": block.mode,
                "partition": block.partition,
                "expects": [[left, right] for left, right in block.expects],
                "output_fields": list(block.output_fields),
                "reads": [[ref, start, end] for ref, start, end in block.reads],
                "verifies": list(block.verifies),
                "check_refs": list(block.check_refs),
            }
            for block in plan.subtasks
        ],
    }


def _producers(plan: SplitPlan) -> dict[str, str]:
    """``output -> block id``. Duplicate outputs keep the first id (rule 2 names them)."""
    mapping: dict[str, str] = {}
    for block in sorted(plan.subtasks, key=lambda item: item.id):
        mapping.setdefault(block.output, block.id)
    return mapping


def _ancestors(plan: SplitPlan, producers: Mapping[str, str]) -> dict[str, set[str]]:
    """Every block's transitive upstream block ids (cycle-free input expected)."""
    direct: dict[str, set[str]] = {block.id: set() for block in plan.subtasks}
    for block in plan.subtasks:
        for name in block.inputs:
            upstream = producers.get(name)
            if upstream is not None and upstream != block.id:
                direct[block.id].add(upstream)
    result: dict[str, set[str]] = {}
    for block in plan.subtasks:
        seen: set[str] = set()
        stack = list(direct[block.id])
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(direct.get(current, ()))  # blame: whitelist — 无上游即空，不参与判定
        result[block.id] = seen
    return result


def validate_plan(plan: SplitPlan, contract: TaskContract) -> tuple[PlanProblem, ...]:
    """Apply the five load-time rules; return every violation, in a stable order."""
    problems: list[PlanProblem] = []
    depth, cycle = subtask_layers(plan)
    if cycle:
        problems.append(
            PlanProblem("plan_cycle", f"the block graph has a cycle: {', '.join(cycle)}", cycle)
        )

    outputs = [block.output for block in plan.subtasks]
    duplicates = sorted({value for value in outputs if outputs.count(value) > 1})
    for output in duplicates:
        ids = tuple(sorted(block.id for block in plan.subtasks if block.output == output))
        problems.append(
            PlanProblem("plan_duplicate_output", f"output {output!r} is produced by {list(ids)}", ids)
        )

    by_layer: dict[int, dict[str, list[str]]] = {}
    for block in plan.subtasks:
        if block.mode != "write" or block.partition is None:
            continue
        layer = depth.get(block.id, 0)  # blame: whitelist — 环上无层，隔离检查随后由环报红
        by_layer.setdefault(layer, {}).setdefault(block.partition, []).append(block.id)
    for layer in sorted(by_layer):
        for partition, ids in sorted(by_layer[layer].items()):
            if len(ids) > 1:
                problems.append(
                    PlanProblem(
                        "plan_partition_conflict",
                        f"write blocks {sorted(ids)} share partition {partition!r} in layer {layer}",
                        tuple(sorted(ids)),
                    )
                )

    covered = {
        target
        for block in plan.subtasks
        if block.mode == "verify"
        for target in block.verifies
    }
    for block in plan.subtasks:
        if block.mode == "write" and block.id not in covered:
            problems.append(
                PlanProblem(
                    "plan_write_unverified",
                    f"write block {block.id!r} has no verify block",
                    (block.id,),
                )
            )

    if not cycle:
        producers = _producers(plan)
        ancestors = _ancestors(plan, producers)
        for block in plan.subtasks:
            for name in block.inputs:
                upstream = producers.get(name)
                if upstream is None:
                    problems.append(
                        PlanProblem(
                            "plan_unknown_input",
                            f"block {block.id!r} reads {name!r}, which no block declares as its output",
                            (block.id,),
                        )
                    )
                elif upstream not in ancestors[block.id]:
                    problems.append(
                        PlanProblem(
                            "plan_unknown_input",
                            f"block {block.id!r} reads {name!r} from {upstream!r}, which is not upstream of it",
                            (block.id, upstream),
                        )
                    )
    return tuple(problems)


def load_plan(path: str | Path, contract: TaskContract) -> SplitPlan:
    """Read, build, and validate ``path``; raise :class:`PlanInvalid` on any problem."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        plan = plan_from_payload(payload)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise PlanInvalid(
            (PlanProblem("plan_malformed", f"cannot read a plan from {path}: {exc}"),)
        ) from exc
    problems = validate_plan(plan, contract)
    if problems:
        raise PlanInvalid(problems)
    return plan
