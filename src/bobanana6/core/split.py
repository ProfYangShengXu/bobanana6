"""Split legality: is this cut a sound one?

The checks here answer "may this split be shipped", never "how should the task
be cut" -- deciding a strategy is the decomposer's job and lives outside
``core/``. Every violation names the block(s) it is about, so a failed split can
be repaired locally instead of re-cut from scratch.

Structural guards that the spec's check list does not name are still enforced
(empty plan, duplicate ids, duplicate outputs). A shape with zero blocks would
otherwise satisfy every rule vacuously, and a duplicated id would make
"which block failed" unanswerable.
"""

from __future__ import annotations

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter

from .model import (
    DEFAULT_LIMITS,
    ConstraintBundle,
    Limits,
    Ontology,
    SplitPlan,
    Subtask,
    TaskContract,
)
from .ontology import map_field

__all__ = ["CHECKS", "SplitReport", "SplitViolation", "check_split", "declared_layers", "subtask_layers"]

#: The checks the spec enumerates, in reporting order.
CHECKS: tuple[str, ...] = (
    "star",
    "layer_lateral",
    "layer_wiring",
    "iface_complete",
    "iface_match",
    "verifiable",
    "axis_uniform",
    "no_orphan",
    "write_serial",
    "merge_cheap",
    "concept_mapped",
    "round_budget",
    "semantics_frozen",
)

#: Structural guards outside the spec list, kept separate so the check list
#: stays exactly as specified. The four ``verify_*`` guards are the verify-block
#: spec (v1 §3): the fourteen named checks above are untouched.
STRUCTURAL_CHECKS: tuple[str, ...] = (
    "empty_plan",
    "duplicate_id",
    "duplicate_output",
    "cycle",
    "verify_target",
    "verify_checks",
    "verify_isolation",
    "verify_coverage",
)


@dataclass(frozen=True)
class SplitViolation:
    check: str
    detail: str
    subtask_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class SplitReport:
    violations: tuple[SplitViolation, ...] = ()
    checks_run: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.violations

    def codes(self) -> tuple[str, ...]:
        return tuple(v.check for v in self.violations)


def _by_output(plan: SplitPlan) -> dict[str, Subtask]:
    mapping: dict[str, Subtask] = {}
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        mapping.setdefault(subtask.output, subtask)
    return mapping


def _depth(
    nodes: tuple[tuple[str, str, tuple[str, ...]], ...],
) -> tuple[dict[str, int], tuple[str, ...]]:
    """Longest-path depth over `(id, output, inputs)` nodes, plus a cycle report.

    One implementation for two callers: the plan's own blocks (``subtask_layers``)
    and the **contract's declared deliverable graph** (used by the layered check to
    have a layering that does not come from the plan itself). Nodes and edges are
    inserted in sorted order: ``TopologicalSorter`` keeps insertion order, so
    unsorted input would make the result depend on dict ordering.
    """
    order_of = sorted(nodes, key=lambda item: item[0])
    producer: dict[str, str] = {}
    for node_id, output, _inputs in order_of:
        producer.setdefault(output, node_id)
    ids = [node_id for node_id, _output, _inputs in order_of]
    graph: dict[str, list[str]] = {node_id: [] for node_id in ids}
    for node_id, _output, inputs in order_of:
        for name in sorted(set(inputs)):
            upstream = producer.get(name)
            if upstream is not None and upstream != node_id and upstream in graph:
                graph[node_id].append(upstream)

    sorter = TopologicalSorter({node_id: graph[node_id] for node_id in ids})
    try:
        order = list(sorter.static_order())
    except CycleError as exc:
        cycle = tuple(str(part) for part in exc.args[1]) if len(exc.args) > 1 else ()
        return ({node_id: 0 for node_id in ids}, cycle)

    depth: dict[str, int] = {node_id: 0 for node_id in ids}
    for node_id in order:
        for upstream in graph[node_id]:
            depth[node_id] = max(depth[node_id], depth[upstream] + 1)
    return depth, ()


def subtask_layers(plan: SplitPlan) -> tuple[dict[str, int], tuple[str, ...]]:
    """Dependency depth per subtask, plus a cycle report."""
    nodes = tuple((subtask.id, subtask.output, tuple(subtask.inputs)) for subtask in plan.subtasks)
    return _depth(nodes)


def declared_layers(contract: TaskContract) -> dict[str, int]:
    """Layer per **declared** deliverable, from the contract's `depends_on` graph.

    This is the independent side of the layered check: the plan is one statement of
    the graph, the contract is another, and `layer_lateral` compares them. An
    undeclared deliverable has no edge, so it sits at layer 0.
    """
    if contract.explicit_nodes and contract.nodes:
        # Graph contract: materials sit at layer 0; every product's layer is one
        # past its deepest declared upstream (material or product).
        nodes = tuple(
            (node.ref, node.ref, tuple(node.depends_on)) for node in contract.nodes
        )
    else:
        nodes = tuple(
            (deliverable.name, deliverable.name, tuple(deliverable.depends_on))
            for deliverable in contract.deliverables
        )
    depth, _cycle = _depth(nodes)
    return depth


def check_split(
    plan: SplitPlan,
    contract: TaskContract,
    bundle: ConstraintBundle,
    ontology: Ontology | None,
    *,
    frozen_hash: str | None = None,
    limits: Limits = DEFAULT_LIMITS,
    require_verify: bool = False,  # blame: fail-closed — 缺省 False 只为旧计划兼容；生产入口显式打开
) -> SplitReport:
    """Apply the split-legality checks to ``plan``.

    ``require_verify`` turns ``verify_coverage`` on for a plan with **no** verify
    block at all. It defaults to False so a plan written before the verify-block
    feature existed is still legal (that is what keeps the older fixtures and the
    acceptance harness runnable); the production entry point passes True, so a
    plan that lost its only verify block cannot pass silently.
    """
    violations: list[SplitViolation] = []

    def add(check: str, detail: str, *ids: str) -> None:
        violations.append(SplitViolation(check=check, detail=detail, subtask_ids=tuple(sorted(ids))))

    # -- structural guards -------------------------------------------------
    if not plan.subtasks:
        add("empty_plan", "a plan with no blocks cannot be shipped")
        return SplitReport(violations=tuple(violations), checks_run=(*STRUCTURAL_CHECKS, *CHECKS))

    ids = [subtask.id for subtask in plan.subtasks]
    duplicates = sorted({value for value in ids if ids.count(value) > 1})
    if duplicates:
        add("duplicate_id", f"duplicate subtask ids {duplicates!r}", *duplicates)

    outputs: list[str] = [subtask.output for subtask in plan.subtasks]
    duplicate_outputs = sorted({value for value in outputs if outputs.count(value) > 1})
    if duplicate_outputs:
        add("duplicate_output", f"duplicate outputs {duplicate_outputs!r}")

    depth, cycle = subtask_layers(plan)
    if cycle:
        add("cycle", f"block graph has a cycle: {cycle}", *cycle)

    # -- verify blocks (v1 §3) --------------------------------------------
    # ★ 这四条与上面四条同级：它们问的也是「这份切分能不能发」，而不是「该怎么切」。
    by_id = {subtask.id: subtask for subtask in plan.subtasks}
    verify_blocks = sorted(
        (subtask for subtask in plan.subtasks if subtask.mode == "verify"), key=lambda s: s.id
    )
    constraints_by_id = {constraint.id: constraint for constraint in bundle.hard}

    # verify_target: the verified block exists, is a write block, and sits lower.
    for subtask in verify_blocks:
        for target_id in subtask.verifies:
            target = by_id.get(target_id)
            if target is None:
                add("verify_target", f"verify block {subtask.id!r} verifies unknown block {target_id!r}", subtask.id)
                continue
            if target.mode != "write":
                add(
                    "verify_target",
                    f"verify block {subtask.id!r} verifies {target_id!r}, which is a {target.mode!r} block (expected 'write')",
                    subtask.id,
                    target_id,
                )
            target_layer = depth.get(target_id)
            verifier_layer = depth.get(subtask.id)
            if target_layer is not None and verifier_layer is not None and target_layer >= verifier_layer:
                add(
                    "verify_target",
                    f"verify block {subtask.id!r} is not above the block it verifies "
                    f"({target_id!r}: layer {target_layer} >= {verifier_layer})",
                    subtask.id,
                    target_id,
                )

    # verify_checks: every reference names a hard constraint in this bundle **and
    # that constraint talks about the block being verified** (its id / output) or
    # is a global invariant (`*`). A reference to a neighbour's rule would run a
    # check against the wrong artifact.
    for subtask in verify_blocks:
        allowed_targets = {"*"}
        for target_id in subtask.verifies:
            target = by_id.get(target_id)
            if target is not None:
                allowed_targets.add(target.id)
                allowed_targets.add(target.output)
        for ref in subtask.check_refs:
            constraint = constraints_by_id.get(ref)
            if constraint is None:
                add(
                    "verify_checks",
                    f"verify block {subtask.id!r} references constraint {ref!r}, which is not in bundle.hard",
                    subtask.id,
                )
            elif constraint.target not in allowed_targets:
                add(
                    "verify_checks",
                    f"verify block {subtask.id!r} references constraint {ref!r}, "
                    f"which targets {constraint.target!r} (not the verified block or '*')",
                    subtask.id,
                )

    # verify_isolation: the report is not a deliverable; inputs are exactly the
    # artifacts of the blocks it verifies.
    for subtask in verify_blocks:
        if subtask.output in contract.deliverable_names:
            add(
                "verify_isolation",
                f"verify block {subtask.id!r} writes {subtask.output!r} into the deliverable set",
                subtask.id,
            )
        expected = {by_id[target_id].output for target_id in subtask.verifies if target_id in by_id}
        if set(subtask.inputs) != expected:
            add(
                "verify_isolation",
                f"verify block {subtask.id!r} declares inputs {sorted(set(subtask.inputs))!r} "
                f"but must equal the verified outputs {sorted(expected)!r}",
                subtask.id,
            )

    # verify_coverage: every write block is covered by exactly one verify block
    # (one-to-one this round; a verifier covering two writers is also reported).
    coverage_on = require_verify or plan.verify_required or bool(verify_blocks)
    if coverage_on:
        for subtask in verify_blocks:
            if len(set(subtask.verifies)) != 1:
                add(
                    "verify_coverage",
                    f"verify block {subtask.id!r} verifies {len(set(subtask.verifies))} blocks; this round is one-to-one",
                    subtask.id,
                )
        for subtask in sorted(plan.subtasks, key=lambda s: s.id):
            if subtask.mode != "write":
                continue
            covering = sorted(block.id for block in verify_blocks if subtask.id in block.verifies)
            if len(covering) != 1:
                add(
                    "verify_coverage",
                    f"write block {subtask.id!r} is covered by {len(covering)} verify block(s)"
                    f"{' ' + repr(covering) if covering else ''}; exactly one is required",
                    subtask.id,
                    *covering,
                )

    produced = set(outputs)
    consumed = {name for subtask in plan.subtasks for name in subtask.inputs}

    # -- star: no lateral dependency --------------------------------------
    if plan.shape == "star":
        for subtask in sorted(plan.subtasks, key=lambda s: s.id):
            # ★ verify 节点按定义依赖它验证的那一块；它不是星形里的数据块。
            if subtask.mode == "verify":
                continue
            bad = sorted(name for name in set(subtask.inputs) if name in produced)
            if bad:
                add("star", f"block {subtask.id!r} depends on block outputs {bad!r}", subtask.id)

    # -- layered: same-layer independence + wiring exactly as declared ------
    # ★ 层次切分新增的两条约束：
    #   ① `layer_lateral` —— 同层内不许有横向依赖。层取**契约声明的图**
    #      （`declared_layers`），不是计划自己的分层 —— 两边是两份独立声明，比较才有意义：
    #      一个块把"契约里与它同层的产物"当输入，就是横向依赖。
    #   ③ `layer_wiring`  —— 接口数纪律：一个块**只许**声明它真正需要的上游，
    #      即契约为它声明的那几条边。禁止"把上层的全部产物都当输入"（§4.3 的
    #      N(N-1)/2 灾难）；自依赖也在这里拦（自己吃自己的产物不是接线，是环）。
    #   ② 跨层无环由既有的 `cycle` 覆盖（它在分层之前就算，对每种形状都跑）。
    if plan.shape == "layered":
        producer_by_output = _by_output(plan)
        declared_deps = {deliverable.name: tuple(deliverable.depends_on) for deliverable in contract.deliverables}
        layer_of = declared_layers(contract)
        position = {block.id: index for index, block in enumerate(plan.subtasks)}
        for subtask in sorted(plan.subtasks, key=lambda s: s.id):
            consumer_layer = layer_of.get(subtask.output)
            for name in sorted(set(subtask.inputs)):
                upstream = producer_by_output.get(name)
                if upstream is None:
                    continue  # iface_complete 已经就"指向不存在的接口"报过
                if upstream.id == subtask.id:
                    add("layer_wiring", f"block {subtask.id!r} declares its own output {name!r} as an input", subtask.id)
                    continue
                # ★ 计划【写下来的顺序】必须能被执行：块按 subtasks 顺序串行跑，上游排在
                #   下游后面 ⇒ 下游开工时输入还没有（前置门 `inputs_unavailable`，0 次调用）。
                #   这不是"运行时运气"，是计划本身的合法性。
                if position.get(upstream.id, 0) > position.get(subtask.id, 0):  # blame: fail-open — ★该改但不动 core（§五①）：缺项按 0 ⇒ 会与首层混淆
                    add(
                        "layer_wiring",
                        f"block {subtask.id!r} is listed before its upstream {upstream.id!r} ({name!r})",
                        subtask.id,
                        upstream.id,
                    )
                producer_layer = layer_of.get(name)
                if consumer_layer is not None and producer_layer is not None and producer_layer == consumer_layer:
                    add(
                        "layer_lateral",
                        f"block {subtask.id!r} depends on same-layer block {upstream.id!r} ({name!r})",
                        subtask.id,
                        upstream.id,
                    )
            if subtask.output in declared_deps:
                # 只比【交付物之间】的边：读块产出的部件不在契约的 depends_on 里
                # （契约声明的是产物图，不是"读哪个源"），它由 ① 的同层约束管。
                deliverable_inputs = {name for name in subtask.inputs if name in contract.deliverable_names}
                want = set(declared_deps[subtask.output])
                if deliverable_inputs != want:
                    add(
                        "layer_wiring",
                        f"block {subtask.id!r} declares inputs {sorted(deliverable_inputs)!r} "
                        f"but the contract declares {sorted(want)!r} for {subtask.output!r}",
                        subtask.id,
                    )

    # -- iface_complete ----------------------------------------------------
    known_interfaces = set(plan.interfaces)
    contract_deliverables = set(contract.deliverable_names)
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        # ★ verify 的产出是**判定报告**，不是接口：它不参与下游数据装配。
        if subtask.mode != "verify" and subtask.output not in known_interfaces:
            add("iface_complete", f"output {subtask.output!r} has no interface declaration", subtask.id)
        for name in sorted(set(subtask.inputs)):
            if name not in known_interfaces and name not in contract_deliverables:
                add("iface_complete", f"input {name!r} resolves to no interface", subtask.id)

    # -- iface_match -------------------------------------------------------
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        for name, expected in sorted(subtask.expects):
            actual = plan.interfaces.get(name)
            if actual != expected:
                add("iface_match", f"input {name!r} expects {expected!r} but producer declares {actual!r}", subtask.id)

    # -- verifiable --------------------------------------------------------
    targets_by_id: dict[str, list[str]] = {subtask.id: [] for subtask in plan.subtasks}
    for constraint in bundle.hard:
        for subtask in plan.subtasks:
            if constraint.target in (subtask.id, subtask.output):
                targets_by_id[subtask.id].append(constraint.kind)
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        # ★ verify 块的可判定性由 `check_refs` 表达（`verify_checks` 已查存在性），
        #   而不是由一条 target 指向它自己的约束表达。
        if subtask.mode == "verify":
            continue
        if not targets_by_id[subtask.id]:
            add("verifiable", f"block {subtask.id!r} has no decidable hard constraint", subtask.id)

    # -- axis_uniform ------------------------------------------------------
    # ★ verify 块不是 worker，axis 对它是占位（规格 §10 Q2）；它若与写块同层，
    #   参与比较只会把「一个节点 + 一个验证者」误报成「同层混轴」。
    axis_by_layer: dict[int, set[str]] = {}
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        if subtask.mode == "verify":
            continue
        axis_by_layer.setdefault(depth.get(subtask.id, 0), set()).add(subtask.axis)  # blame: fail-open — ★该改但不动 core（§五①）：缺项按 0 ⇒ 同层判定可能漏报
    for layer in sorted(axis_by_layer):
        if len(axis_by_layer[layer]) > 1:
            members = sorted(  # blame: fail-open — ★同上（同一判据的另一半）
                s.id for s in plan.subtasks if s.mode != "verify" and depth.get(s.id, 0) == layer
            )
            add("axis_uniform", f"layer {layer} mixes axes {sorted(axis_by_layer[layer])!r}", *members)

    # -- no_orphan ---------------------------------------------------------
    # `contract_deliverables` deliberately includes optional deliverables: the
    # check asks "is this output wanted by anyone", and a declared optional
    # deliverable is wanted by definition. Being unconsumed by another block is
    # fine for a deliverable -- it is the terminal artifact of the task, not an
    # orphan. (Contrast assemble.cut_complete, which only *requires* the
    # `required=True` ones to actually exist.)
    for subtask in sorted(plan.subtasks, key=lambda s: s.id):
        # ★ verify 的报告不是交付物、也不被另一块消费：它是收尾材料，不是孤儿。
        if subtask.mode == "verify":
            continue
        if subtask.output not in contract_deliverables and subtask.output not in consumed:
            add("no_orphan", f"output {subtask.output!r} is neither delivered nor consumed", subtask.id)

    # -- write_serial ------------------------------------------------------
    writes_by_layer: dict[int, list[Subtask]] = {}
    for subtask in plan.subtasks:
        if subtask.mode == "write":
            writes_by_layer.setdefault(depth.get(subtask.id, 0), []).append(subtask)  # blame: fail-open — ★同上
    for layer in sorted(writes_by_layer):
        writers = sorted(writes_by_layer[layer], key=lambda s: s.id)
        if len(writers) <= 1:
            continue
        partitions = [subtask.partition for subtask in writers]
        if any(partition is None for partition in partitions):
            add("write_serial", f"layer {layer} has concurrent writes without partitions", *(s.id for s in writers))
        else:
            counts: dict[str, int] = {}
            for partition in partitions:
                counts[str(partition)] = counts.get(str(partition), 0) + 1  # blame: fail-closed — 缺项按 0 ⇒ 更容易触发 partition_conflict，方向保守
            shared = sorted(name for name, count in counts.items() if count > 1)
            if shared:
                add("write_serial", f"layer {layer} writes share partitions {shared!r}", *(s.id for s in writers))

    # -- merge_cheap -------------------------------------------------------
    if plan.costs is None:
        add("merge_cheap", "merge/execute cost estimates are not declared; cheapness cannot be proven")
    else:
        if plan.costs.execute <= 0.0:
            add("merge_cheap", "execution cost estimate must be > 0")
        else:
            ratio = plan.costs.merge / plan.costs.execute
            if ratio >= limits.merge_cost_ratio:
                add("merge_cheap", f"merge/execute ratio {ratio:.4f} >= limit {limits.merge_cost_ratio}")

    # -- shared_state ------------------------------------------------------
    # ★ ③: 契约说"这些来源共享同一份状态"，而计划仍然把它们切成多块 ——
    #   这就是 fake parallelism 的形状（每块单独看都合格，整体拼不上）。
    #   判据是【声明】，不是"来源数"：5 个来源声明了也一样拦。
    if contract.sources_share_state and len(plan.subtasks) > 1:
        # ★ 只数**派工的块**：verify 节点不切来源，把它算进来会让"1 块 + 1 验证者"
        #   被误报成扇出。
        workers = plan.worker_subtasks
        if len(workers) > 1:
            add(
                "shared_state",
                "the contract declares the sources share one state, but the plan splits them "
                f"across {len(workers)} blocks",
                *(subtask.id for subtask in workers),
            )

    # -- concept_mapped ----------------------------------------------------
    if ontology is None:
        add("concept_mapped", "ontology is required to prove output fields map to shared semantics")
    else:
        for subtask in sorted(plan.subtasks, key=lambda s: s.id):
            unmapped = sorted(
                field_name
                for field_name in set(subtask.output_fields)
                if map_field(field_name, ontology) is None and field_name not in bundle.unmapped_fields
            )
            if unmapped:
                add("concept_mapped", f"output fields {unmapped!r} map to no concept and are not declared unmapped", subtask.id)

    # -- round_budget ------------------------------------------------------
    if plan.round > limits.max_rounds:
        add("round_budget", f"plan.round {plan.round} exceeds max {limits.max_rounds}")

    # -- semantics_frozen --------------------------------------------------
    if ontology is None:
        add("semantics_frozen", "ontology is required to prove shared semantics are frozen")
    elif not ontology.is_frozen:
        add("semantics_frozen", "ontology was not frozen before the first worker starts")
    elif frozen_hash is not None and frozen_hash != ontology.content_hash():
        add("semantics_frozen", f"frozen hash {frozen_hash!r} != ontology content hash {ontology.content_hash()!r}")

    ordered = sorted(violations, key=lambda v: (v.check, v.subtask_ids, v.detail))
    return SplitReport(violations=tuple(ordered), checks_run=(*STRUCTURAL_CHECKS, *CHECKS))
