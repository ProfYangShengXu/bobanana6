"""Split strategies: produce a ``SplitPlan`` that ``core/split.py`` accepts.

This is not "write some strategy" -- it is "emit a plan that passes the eleven
legality checks". The relevant ones, and how the shapes here satisfy them:

  * ``star``             a ``star`` plan carries no block-to-block inputs; a plan
                         with a merge layer is declared ``pipeline`` instead.
  * ``iface_complete``   every output and every input has an entry in ``interfaces``.
  * ``iface_match``      each consumer's ``expects`` equals the producer's entry.
  * ``verifiable``       the compiler adds a per-block constraint (``contract``).
  * ``axis_uniform``     one axis per dependency layer.
  * ``no_orphan``        every output is either a deliverable or consumed.
  * ``write_serial``     same-layer writers get distinct partitions.
  * ``merge_cheap``      ``estimate_costs`` keeps merge/execute well under 0.5.
  * ``concept_mapped``   output fields are mapped through the ontology.
  * ``round_budget``     ``RoundBudget`` caps refinement at ``MAX_ROUNDS``.
  * ``semantics_frozen`` the caller freezes the ontology; the plan only cites it.

Only the dimensions with real input exist: ``source`` (from the contract/recon)
and ``field`` (from the deliverable schemas). ``entity`` / ``window`` / ``module``
are valid ``Subtask.axis`` values but have no data source in the model yet.
"""

from __future__ import annotations

import os
from pathlib import Path

from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from dataclasses import replace

from ..contract import SOURCE_KIND_RESEARCH
from ..core.model import (
    DESC_BLOCK_MAX_CHARS,
    Constraint,
    Node,
    Ontology,
    PlanCosts,
    Recon,
    SourceRef,
    SplitPlan,
    Subtask,
    TaskContract,
)
from ..core.ontology import map_field
from ..core.split import declared_layers
from .budget import READ_FRAME_CHARS_PER_LINE, BlockBudget, RoundBudget, can_refine

__all__ = [
    "LAYERED_SPLIT",
    "SIZE_AWARE_SPLIT",
    "STRATEGIES",
    "TOCI_READ_INSTRUCTION",
    "VERIFY_BLOCK_FEWSHOT",
    "VERIFY_BLOCK_GUIDANCE",
    "Decomposer",
    "add_verify_blocks",
    "declared_dependencies",
    "GRAPH_SPLIT_ENV",
    "estimate_costs",
    "graph_split_enabled",
    "split_by_graph",
    "split_by_dependency",
    "split_by_field",
    "split_by_source",
    "split_read_then_product",
    "split_single",
]

STRATEGIES: tuple[str, ...] = ("source", "field", "module", "single", "graph")

#: Graph splitter switch (spec §5: stays off until the four open questions close).
GRAPH_SPLIT_ENV: str = "GRAPH_SPLIT"


def graph_split_enabled() -> bool:
    return os.environ.get(GRAPH_SPLIT_ENV, "0").strip() == "1"  # blame: fail-closed — 缺省关，旧路径不变

#: ★★ 规格 §5 的分解器提示词（原文）。本仓库的分解器是**确定性代码**（`Decomposer`），
#: 没有 LLM 提示词入口；所以这段文字在这里是**规则声明**，由 `add_verify_blocks`
#: 在代码里逐条落实。将来若接入 LLM 分解器，把它原样拼进对方的 system 提示即可。
VERIFY_BLOCK_GUIDANCE = """每个 write 块后面必须跟一个 verify 块：
  - verifies 写被验块的 id
  - check_refs 写契约里已有的约束 id，不许现编
  - output 固定写 verify/<被验块 id>.json

verify 块里不许写"检查结果是否正确"这类目标 —— 它没有模型，只有断言。
断言不够就去改契约的 constraints，不要在 verify 块里描述意图。"""

#: 规格 §5 的配套 fewshot（错误契约 → 为什么错 → 怎么改）。
VERIFY_BLOCK_FEWSHOT = """✗ verify 块写 goal: "确认 summary.csv 内容正确"
  错在：没有 check_refs，等于没验
✓ verify 块写 check_refs: [C3, C5]
  对的：两条断言都能退化成命令或结构比对"""


def add_verify_blocks(plan: SplitPlan, constraints: Sequence[Constraint]) -> SplitPlan:
    """Append one verify block per write block (spec v1 §2/§5).

    The deterministic decomposer has no model and no prompt, so the **prompt rule**
    is encoded here: every write block gets exactly one verifier whose
    ``check_refs`` are contract-declared hard constraints already pointing at that
    block (``target`` = block id or block output). No id is invented; a write block
    with no declared constraint gets no verifier, and ``verify_coverage`` then
    refuses the plan instead of fabricating a check.

    Idempotent: a plan that already carries verify blocks is returned unchanged.
    Appended at the tail so every producer is listed before its verifier (the
    layered wiring check requires that order).
    """
    if any(block.mode == "verify" for block in plan.subtasks):
        return plan
    appended: list[Subtask] = []
    taken_ids = {block.id for block in plan.subtasks}
    taken_outputs = {block.output for block in plan.subtasks}
    for index, block in enumerate(plan.subtasks, start=1):
        if block.mode != "write":
            continue
        refs = tuple(
            sorted({constraint.id for constraint in constraints if constraint.target in (block.id, block.output)})
        )
        if not refs:
            # ★ 只声明了全局（`target: "*"`）约束的契约，仍然有一条**可判定**的断言
            #   能落在这一块的产物上 —— 用它，而不是跳过（跳过会让 require_verify 拒掉
            #   一个本来合格的计划）。仍然只取已声明的 id，不现编。
            refs = tuple(sorted({constraint.id for constraint in constraints if constraint.target == "*"}))
        if not refs:
            # ★ 契约对这份产物一条约束都没写：`compile_bundle` 会为它合成
            #   `AUTO-<块 id>`（`presence.min_rows=1`）—— 那是系统自己"每块至少一条
            #   可判约束"的机制，不是模型现编。验证块引用这个**确定性 id**，
            #   `verify_checks` 会在编译后的 bundle 里找得到它。
            refs = (f"AUTO-{block.id}",)
        # ★ 不撞既有块 id / output：手写计划或未来策略可能已占用 `V1` / `verify/<id>.json`。
        verify_id = f"V{index}"
        while verify_id in taken_ids:
            verify_id = f"{verify_id}V"
        report_output = f"verify/{block.id}.json"
        while report_output in taken_outputs:
            report_output = f"verify/{block.id}-{index}.json"
        taken_ids.add(verify_id)
        taken_outputs.add(report_output)
        appended.append(
            Subtask(
                id=verify_id,
                goal=f"verify {block.id} against {', '.join(refs)}; report to {report_output}",
                inputs=(block.output,),
                output=report_output,
                contract_ref=block.contract_ref,
                axis="verification",
                mode="verify",
                verifies=(block.id,),
                check_refs=refs,
            )
        )
    if not appended:
        return plan
    # ★ `verify_required=True` 留在这份计划上：之后即使有人把 verify 块删掉，
    #   `verify_coverage` 仍然要求覆盖（"删掉唯一验证者"不会静默变绿）。
    return replace(plan, subtasks=(*plan.subtasks, *appended), verify_required=True)


#: ★★ C3：读块的 TOCI 命题卷指令。默认不用；`--read-compress` 打开时整段替换
#: 现有的 CSV 要点模板（协议五步 + 七条不变量 + 行格式）。
TOCI_READ_INSTRUCTION = """把你读到的材料压成【命题卷】，一行一条，字段固定为：
claim | locator | condition | quote
- claim 去指代、自包含（不许出现「它 / 该 / 上述 / 此」）；
- locator 必须机械可跳（p<页>:<行起>-<行止> 或 §<节>:<段>），给不出锚点的行不许写；
- condition 写适用条件（无条件写 -）；
- quote 是原文里逐字存在的片段，≤40 字，是解压键，不是复述。
五步：① 按结构切（标题/段落/表格行），切点落在句中就回退到句末；
② 一句一命题，长句拆主句 + 条件句；③ 去指代；
④ 记锚点与区间 sha（算不出就整条丢弃）；⑤ 只留「不可推断且漏了会错」的。
必保项逐字保留：数字 / 日期 / 金额 / 单位 / 百分比 / 专名 / 否定词 / 条件词 / 量词边界。
七条不变量：I1 无锚点不落盘 · I2 必保项逐字 · I3 去指代 · I4 同锚点同内容只留一条 ·
I5 一行一条不折叠 · I6 同 span 同 id · I7 配额（C9≤200 / C7≤80 / C5≤40 字）。"""


#: ★ 层次切分的能力开关（反证用）：`False` = 忽略契约里的 `depends_on`，回到改动前的形状。
#: 它不是部署开关，而是把「层间可依赖」这件事做成**可开可关的一条能力** —— 这样
#: 「不修 → 稳定复现、修 → 消失」才能被同一条输入演示两次。读取点只有一个：
#: `Decomposer._build`（单点收口）。
LAYERED_SPLIT: bool = True

#: ★★ 按大小开并行的能力开关（反证用）：`False` = 忽略来源尺寸，读层回到
#: 「一份源一块」。与 `LAYERED_SPLIT` 同一族 —— 判据做成可开可关的一条能力，
#: 「关掉 ⇒ 块形状退回改动前」才能在**同一条输入**上被演示两次。读取点只有一个：
#: `split_read_then_product`（单点收口；`_build` 只负责选策略）。
SIZE_AWARE_SPLIT: bool = True


def estimate_costs(block_count: int) -> PlanCosts:
    """A transparent first-order estimate: execution ~ per-block work, merge ~ joins.

    The constants are arbitrary but fixed; what matters is that they are declared
    at all (``core/split.py::merge_cheap`` refuses an undeclared estimate rather
    than assuming the cut is cheap).
    """
    blocks = max(1, block_count)
    return PlanCosts(merge=float(max(0, blocks - 1)), execute=float(10 * blocks))


def _mapped(ontology: Ontology, fields: Iterable[str]) -> tuple[str, ...]:
    """Field names -> concept ids where the ontology covers them.

    An unmapped field keeps its raw name, so ``concept_mapped`` still flags it
    instead of the strategy silently dropping it.
    """
    return tuple(map_field(name, ontology) or name for name in sorted(set(fields)))


def _deliverable_fields(contract: TaskContract) -> tuple[str, ...]:
    return tuple(sorted({name for deliverable in contract.deliverables for name in deliverable.schema}))


def _descriptor(fields: Iterable[str]) -> str:
    names = sorted(set(fields))
    return "schema:" + "|".join(names) if names else "schema:empty"


def _source_keys(contract: TaskContract, recon: Recon | None) -> tuple[str, ...]:
    """The sources the plan is cut over.

    ★ A06: when a survey is given it is authoritative -- it is the record of what was
    actually fetched. A block cut for a source nobody holds can only fail, and keeping
    it would turn "one input is missing" into "the whole run fails". With no survey
    (planning outside a run) the contract's own list is used.
    """
    if recon is not None and recon.source_ids:
        return tuple(sorted(recon.source_ids))
    return tuple(sorted({source.ref for source in contract.sources}))


def _merge_blocks(
    contract: TaskContract,
    ontology: Ontology,
    parts: Sequence[str],
    interfaces: dict[str, str],
    *,
    first_id: int,
    axis: str,
) -> list[Subtask]:
    blocks: list[Subtask] = []
    for offset, deliverable in enumerate(contract.deliverables):
        fields = tuple(sorted(deliverable.schema)) or ("value",)
        interfaces[deliverable.name] = _descriptor(fields)
        blocks.append(
            Subtask(
                id=f"T-{first_id + offset:02d}",
                goal=f"assemble {deliverable.name!r}",
                inputs=tuple(parts),
                output=deliverable.name,
                contract_ref=contract.task_id,
                axis=axis,
                mode="write",
                partition=f"deliverable:{deliverable.name}",
                expects=tuple((name, interfaces[name]) for name in parts),
                output_fields=_mapped(ontology, fields),
                # ★★ 写块与读块对称：契约声明了体量目标（`min_chars > 0`）时，写块
                #   收到一条固定的产出指令；没声明 ⇒ `""`，一个字都不加（fail-closed）。
                write_instruction=_write_output_instruction(
                    deliverable_name=deliverable.name,
                    min_chars=deliverable.min_chars,
                    has_parts=bool(parts),
                ),
            )
        )
    return blocks


def split_by_source(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None = None,
    *,
    round: int = 1,
    version: int = 1,
    read_compress: bool = False,  # blame: fail-closed — 缺省关，读块指令逐字不变
) -> SplitPlan:
    """One read block per source, then one write block per deliverable."""
    keys = _source_keys(contract, recon)
    if len(keys) < 2:
        return split_single(contract, ontology, round=round, version=version)
    # ★ ③: 判据是【声明】：这些来源共享同一份状态，按来源扇出就是 fake parallelism。
    #   注意这不是"来源数不够"—— 5 个来源也照样回落（判据换掉了的证明）。
    #   ★ `#33`: 这一处判断与 split_by_module 共用（同一条判据只写一遍）。
    refusal = _shared_state_refusal(contract, ontology, round=round, version=version, axis="source")
    if refusal is not None:
        return refusal

    part_fields = _deliverable_fields(contract) or ("value",)
    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    parts: list[str] = []
    for index, key in enumerate(keys, start=1):
        output = f"part-{key}.csv"
        parts.append(output)
        interfaces[output] = _descriptor(part_fields)
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=f"read source {key!r}",
                inputs=(),
                output=output,
                contract_ref=contract.task_id,
                axis="source",
                mode="read",
                output_fields=_mapped(ontology, part_fields),
                read_instruction=TOCI_READ_INSTRUCTION if read_compress else "",
            )
        )
    blocks.extend(_merge_blocks(contract, ontology, parts, interfaces, first_id=len(keys) + 1, axis="source"))
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="pipeline",
        interfaces=interfaces,
        recon_evidence=recon.evidence if recon is not None else "",
        costs=estimate_costs(len(blocks)),
    )


def _shared_state_refusal(
    contract: TaskContract,
    ontology: Ontology,
    *,
    round: int,
    version: int,
    axis: str,
) -> SplitPlan | None:
    """★ 判据只有一条：契约声明"这些来源共享同一份状态" → 拒绝扇出、回落单块。

    ★ `#33`: 按来源与按模块两个策略**共用这一处** —— 判据写在两遍会让它自己的
    mutation 锚点不再唯一（`tools/reverse_validation.py` 的 preflight 会当场报），
    更糟的是两份判断迟早会长歪。
    """
    if contract.sources_share_state:
        return split_single(
            contract,
            ontology,
            round=round,
            version=version,
            refusal=(
                "the contract declares the sources share one state; "
                f"a split by {axis} would cut it"
            ),
        )
    return None


def _modules(contract: TaskContract) -> dict[str, tuple[SourceRef, ...]]:
    """`{模块名: 它的来源们}` —— 只认**声明**（`sources[].module`），不猜路径/语言。"""
    grouped: dict[str, list[SourceRef]] = {}
    for source in contract.sources:
        if source.module:
            grouped.setdefault(source.module, []).append(source)
    return {name: tuple(refs) for name, refs in grouped.items()}


def split_by_module(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None = None,
    *,
    round: int = 1,
    version: int = 1,
) -> SplitPlan:
    """★ `#33`: 一个**模块**一块（写区互斥），共享抽象那一块**排在最前**。

    与 `split_by_source` 的差别就是 §15.5 要的那个轴：切口落在**模块边界**上，而不是
    "一个来源一块"。模块由契约声明（`sources[].module`），壳体不去解析路径猜包结构。

    约定（写在这里，别处不重复）：**契约的第一份交付物 = 共享抽象**。
    它先被实现（T-01），模块块**把它声明成自己的输入**（"接口先冻结、再实现"），
    再各自改自己模块内的文件 —— 所以每块只改自己写区里的那几个文件。

    ★ 全局测试挂在本轮**最后一块**上：那时所有模块都改完了，"块内过 ≠ 整体过"才有意义。

    ★ 少于两个模块 → 回落单块（切口不存在，不硬拆 —— 这就是 §15.5 反例形状的挡板）。
    """
    modules = _modules(contract)
    if len(modules) < 2:
        return split_single(contract, ontology, round=round, version=version)
    refusal = _shared_state_refusal(contract, ontology, round=round, version=version, axis="module")
    if refusal is not None:
        return refusal
    if not contract.deliverables:
        return split_single(contract, ontology, round=round, version=version)

    declared = {deliverable.name: deliverable for deliverable in contract.deliverables}
    shared = contract.deliverables[0]
    #: ★ 约定之二：**第二份交付物 = 冻结的接口清单**（先定，再实现）。没有就只出两层。
    #: 但它必须**【不是】任何模块的产出** —— 否则接口块会和模块块抢同一个 output
    #: （`duplicate_output` 会当场拒绝；那说明契约里根本没有独立的接口产物）。
    module_locations = {refs[0].locator for refs in modules.values() if refs}
    interface_deliverable = None
    if len(contract.deliverables) > 1 and contract.deliverables[1].name not in module_locations:
        interface_deliverable = contract.deliverables[1]

    def fields_of(name: str) -> tuple[str, ...]:
        """这一块产出那份交付物自己的字段 —— 不是全部交付物字段的并集。"""
        spec = declared.get(name)
        return tuple((spec.schema if spec is not None else None) or {"text": "str"})

    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    if interface_deliverable is not None:
        # ① 接口先冻结：这一块把冻结的接口读成数据，后面每一块都拿它当输入。
        interfaces[interface_deliverable.name] = _descriptor(fields_of(interface_deliverable.name))
        blocks.append(
            Subtask(
                id="T-01",
                goal=f"freeze the interface {interface_deliverable.name!r} the implementation must match",
                inputs=(),
                output=interface_deliverable.name,
                contract_ref=contract.task_id,
                axis="module",
                mode="write",
                partition=f"deliverable:{interface_deliverable.name}",
                output_fields=_mapped(ontology, fields_of(interface_deliverable.name)),
                write_instruction=_write_output_instruction(
                    deliverable_name=interface_deliverable.name,
                    min_chars=interface_deliverable.min_chars,
                    has_parts=False,
                ),
            )
        )
    frozen_input = (interface_deliverable.name,) if interface_deliverable is not None else ()
    shared_id = f"T-{len(blocks) + 1:02d}"
    interfaces[shared.name] = _descriptor(fields_of(shared.name))
    blocks.append(
        Subtask(
            id=shared_id,
            goal=f"implement the shared abstraction {shared.name!r} the modules will delegate to",
            inputs=frozen_input,
            output=shared.name,
            contract_ref=contract.task_id,
            axis="module",
            mode="write",
            partition=f"deliverable:{shared.name}",
            expects=tuple((name, interfaces[name]) for name in frozen_input),
            output_fields=_mapped(ontology, fields_of(shared.name)),
            write_instruction=_write_output_instruction(
                deliverable_name=shared.name,
                min_chars=shared.min_chars,
                has_parts=bool(frozen_input),
            ),
        )
    )
    module_inputs = (*frozen_input, shared.name)
    module_outputs: list[str] = []
    for index, name in enumerate(sorted(modules), start=len(blocks) + 1):
        refs = modules[name]
        # 模块的产出 = 它第一份来源的**路径**（工作区相对）—— 与写区、交付物名字同一套。
        output = refs[0].locator or f"{name}.source"
        module_outputs.append(output)
        interfaces[output] = _descriptor(("text",))
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=f"converge module {name!r} onto the shared abstraction",
                # ★ 模块块**声明共享抽象（和冻结的接口）为输入** —— 接口因此真的被送到
                #   它手上，而不是"库文件恰好在工作区里"。
                inputs=module_inputs,
                output=output,
                contract_ref=contract.task_id,
                axis="module",
                mode="write",
                # ★ 写区互斥：partition 就是模块本身 —— 同级写者不会共享它。
                partition=f"module:{name}",
                expects=tuple((item, interfaces[item]) for item in module_inputs),
                output_fields=_mapped(ontology, fields_of(output)),
                # 模块产出一份文件：它**恰好是**某份交付物时才带着那份的体量目标；
                # 不是交付物（没有任何声明）⇒ 0 ⇒ 不下发，不凭空给代码块一个字数目标。
                write_instruction=_write_output_instruction(
                    deliverable_name=output,
                    min_chars=declared[output].min_chars if output in declared else 0,
                    has_parts=bool(module_inputs),
                ),
            )
        )
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="pipeline",
        interfaces=interfaces,
        recon_evidence=recon.evidence if recon is not None else "",
        costs=estimate_costs(len(blocks)),
    )


def split_by_field(
    contract: TaskContract,
    ontology: Ontology,
    *,
    round: int = 1,
    version: int = 1,
    fields: Iterable[str] | None = None,
) -> SplitPlan:
    """One read block per field, then one write block per deliverable."""
    all_fields = tuple(sorted(set(_deliverable_fields(contract)) | set(fields or ())))
    if len(all_fields) < 2:
        return split_single(contract, ontology, round=round, version=version)

    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    parts: list[str] = []
    for index, field in enumerate(all_fields, start=1):
        output = f"part-{field}.csv"
        parts.append(output)
        interfaces[output] = _descriptor((field,))
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=f"extract field {field!r}",
                inputs=(),
                output=output,
                contract_ref=contract.task_id,
                axis="field",
                mode="read",
                output_fields=_mapped(ontology, (field,)),
            )
        )
    blocks.extend(_merge_blocks(contract, ontology, parts, interfaces, first_id=len(all_fields) + 1, axis="field"))
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="pipeline",
        interfaces=interfaces,
        costs=estimate_costs(len(blocks)),
    )



def _block_goal(contract: TaskContract, deliverable_name: str) -> str:
    """块目标从哪里来。

    默认由交付物名生成（``produce 'x'``）—— 那是**完成判据的地址**，不是任务语义。
    调度层若显式给了任务目标（``BB6_BLOCK_GOAL=task``），就用它：
    目标归调度层，交付物只做写区约束与判据核对（先验：memdoor WORKFLOWS.md:37-38
    把 prompt 与 target 分成两个字段；Terminal-Bench 的 task 定义里没有 deliverables）。
    """
    if os.environ.get("BB6_BLOCK_GOAL") == "task" and contract.goal.strip():
        return contract.goal.strip()
    return f"produce {deliverable_name!r}"


def split_single(
    contract: TaskContract,
    ontology: Ontology,
    *,
    round: int = 1,
    version: int = 1,
    refusal: str = "",
) -> SplitPlan:
    """No fan-out: one write block per deliverable, all at the same layer (star)."""
    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    for index, deliverable in enumerate(contract.deliverables, start=1):
        fields = tuple(sorted(deliverable.schema)) or ("value",)
        interfaces[deliverable.name] = _descriptor(fields)
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=_block_goal(contract, deliverable.name),
                inputs=(),
                output=deliverable.name,
                contract_ref=contract.task_id,
                axis="source",
                mode="write",
                partition=f"deliverable:{deliverable.name}",
                output_fields=_mapped(ontology, fields),
                # 单块也一样：契约声明了体量目标就下发，没声明就一个字都不加。
                write_instruction=_write_output_instruction(
                    deliverable_name=deliverable.name,
                    min_chars=deliverable.min_chars,
                    has_parts=False,
                ),
            )
        )
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="star",
        interfaces=interfaces,
        costs=estimate_costs(len(blocks)),
        refusal=refusal,
    )


def declared_dependencies(contract: TaskContract) -> dict[str, tuple[str, ...]]:
    """`{产物名: 它声明的上游产物们}` —— 只收**非空**的声明。

    ★ 依赖信息只有一条来源：契约（`DeliverableSpec.depends_on`）。`decompose/` 不解析
    散文、不猜语言，也**不发明**依赖 —— 这样切分对同一份契约是逐字可复现的。
    一份声明都没有 ⇒ 空字典 ⇒ `Decomposer._build` 走原来的形状（这是 ④ 的回落）。
    """
    return {
        deliverable.name: tuple(deliverable.depends_on)
        for deliverable in contract.deliverables
        if deliverable.depends_on
    }


def _windows_for(line_chars: Sequence[int], budget: BlockBudget) -> list[tuple[int, int]]:
    """One source's lines -> maximal windows each within the block budget.

    Greedy, line-aligned, deterministic. **Line boundary is the repo's own
    convention**: `sources.read` is addressed by `offset`/`limit` in *lines*, so a
    window is the only cut a reader can actually re-request. Cutting at a character
    offset (or on a semantic boundary) would produce a range the read tool cannot
    express -- a declaration with no delivery path.

    The one window that can exceed the budget is a **single line** longer than the
    budget: it is emitted alone rather than dropped or split mid-line (the same case
    LangChain only logs a warning about; here it stays an explicit, bounded
    exception), and `_read_blocks` gives that source no other line.
    """
    windows: list[tuple[int, int]] = []
    start = 0
    total = len(line_chars)
    while start < total:
        end = start
        cost = 0
        while end < total:
            add = line_chars[end] + READ_FRAME_CHARS_PER_LINE
            # ★ the first line always goes in: there is no smaller cut on this axis.
            if end > start and cost + add > budget.max_chars:
                break
            cost += add
            end += 1
        windows.append((start, end))
        start = end
    return windows


def _read_blocks(
    keys: Sequence[str],
    lines_by_ref: Mapping[str, tuple[int, ...]],
    budget: BlockBudget,
) -> list[tuple[tuple[tuple[str, int, int], ...], tuple[str, ...]]]:
    """The read layer: one `(windows, covered refs)` entry per block.

    Two structural rules, both size-driven -- no "source count" proxy anywhere:

    ```
    一份源【超过】单块预算  ⇒ 按行切成多个窗口（每个窗口 <= 预算）
    多份源【都远小于】预算  ⇒ 合成一块（别为一份 1.8 KB 的清单开一个整块）
    ```

    Packing is **greedy first-fit in source order** (not size-descending bin packing):
    each piece goes into the first block it still fits, so a small source can join an
    earlier partly-filled block even when a full window sits between them. Determinism
    is total -- pieces follow `keys` order, blocks are scanned in creation order, and
    no `set`/`dict` iteration enters the decision. A source whose extent we were not
    told gets a whole-source block of its own and is never merged (we cannot bound
    what we cannot measure).

    ★ When a **floor** is declared (``min_chars > 0``) this fill-to-cap behavior is
    replaced by :func:`_banded_read_blocks`: the group count comes from the amount of
    material and the groups are balanced against each other, so no block falls under
    the floor. Without a floor there is nothing to balance toward, and this function
    keeps the pre-change shape byte for byte.
    """
    if budget.min_chars > 0:
        return _banded_read_blocks(keys, lines_by_ref, budget)
    blocks: list[list[tuple[str, int, int]]] = []
    refs_by_block: list[list[str]] = []
    costs: list[int] = []

    def own_block(ref: str) -> None:
        blocks.append([])
        refs_by_block.append([ref])
        costs.append(budget.max_chars)

    for ref in keys:
        line_chars = lines_by_ref.get(ref)
        if not line_chars:
            # ★ no size fact (or an empty source) ⇒ own block, never merged.
            own_block(ref)
            continue
        for start, end in _windows_for(line_chars, budget):
            piece = (ref, start, end)
            piece_cost = budget.cost_of(line_chars[start:end])
            for index in range(len(blocks)):
                if costs[index] + piece_cost <= budget.max_chars:
                    blocks[index].append(piece)
                    if ref not in refs_by_block[index]:
                        refs_by_block[index].append(ref)
                    costs[index] += piece_cost
                    break
            else:
                blocks.append([piece])
                refs_by_block.append([ref])
                costs.append(piece_cost)
    return [(tuple(windows), tuple(refs)) for windows, refs in zip(blocks, refs_by_block, strict=True)]


def _balanced_line_groups(
    atoms: Sequence[tuple[str, int, int]],
    max_chars: int,
) -> list[list[tuple[str, int, int]]]:
    """Line atoms -> balanced groups each no larger than ``max_chars``.

    ``atoms`` are ``(ref, line_index, framed_cost)`` in material order; every cost
    is already ``<= max_chars`` (an over-budget single line is emitted alone by the
    caller). The group count is the *fewest* that can hold the material,
    ``ceil(total / max_chars)``; each group then closes once it has taken its fair
    share of what is left (``remaining / groups_left``), so the groups come out
    balanced instead of each being filled to the ceiling.

    ★ Why not greedy fill-to-cap: with coarse source windows it leaves a small tail.
    On the acceptance corpus (296,727 framed characters, cap 39,321) fill-to-cap
    yields 9 groups, two of them under the 0.6 x threshold floor (22,985 / 16,560).
    Picking the group count first and re-deriving the fair share after every cut is
    what puts every group in band. The comparison is done in integers
    (``carried * groups_left >= remaining``) so it stays exact and deterministic.
    """
    total = sum(cost for _, _, cost in atoms)
    if total <= 0:
        return []
    groups_left = max(1, -(-total // max_chars))
    groups: list[list[tuple[str, int, int]]] = []
    current: list[tuple[str, int, int]] = []
    carried = 0
    remaining = total
    for atom in atoms:
        # Close when the next atom no longer fits, or when this group has had its
        # fair share -- but always keep room for the groups still to come.
        if current and (
            carried + atom[2] > max_chars or (groups_left > 1 and carried * groups_left >= remaining)
        ):
            groups.append(current)
            remaining -= carried
            groups_left = max(1, groups_left - 1)
            current, carried = [], 0
        current.append(atom)
        carried += atom[2]
    if current:
        groups.append(current)
    return groups


def _windows_from_lines(
    group: Sequence[tuple[str, int, int]],
) -> tuple[tuple[str, int, int], ...]:
    """Consecutive line atoms -> the ``(ref, start, end)`` windows a reader can re-request.

    ``sources.read`` is addressed by line offset/limit, so the only cut a block can
    re-ask for is a line range. Atoms arrive in source then line order, so equal-ref
    runs are exactly the contiguous windows.
    """
    windows: list[tuple[str, int, int]] = []
    ref = ""
    start = 0
    previous = -1
    for line_ref, index, _cost in group:
        if line_ref == ref and index == previous + 1:
            previous = index
            continue
        if ref:
            windows.append((ref, start, previous + 1))
        ref, start, previous = line_ref, index, index
    if ref:
        windows.append((ref, start, previous + 1))
    return tuple(windows)


def _banded_read_blocks(
    keys: Sequence[str],
    lines_by_ref: Mapping[str, tuple[int, ...]],
    budget: BlockBudget,
) -> list[tuple[tuple[tuple[str, int, int], ...], tuple[str, ...]]]:
    """The read layer packed into the declared band ``[min_chars, max_chars]``.

    ★ Only reached when a floor is declared (``budget.min_chars > 0``); without one
    ``_read_blocks`` keeps the pre-change fill-to-cap shape.

    The band is what makes the cut "by amount of work": the number of blocks comes
    from the material (``ceil(total / max_chars)``) and the block boundaries are
    balanced, instead of each block being filled until it hits the ceiling. A source
    with no size fact still gets a whole block of its own and is never merged -- it
    just splits the material into independently balanced runs.
    """
    packed: list[tuple[list[tuple[str, int, int]], list[str]]] = []

    def flush(atoms: list[tuple[str, int, int]]) -> None:
        if not atoms:
            return
        for group in _balanced_line_groups(atoms, budget.max_chars):
            windows = _windows_from_lines(group)
            packed.append((list(windows), list(dict.fromkeys(ref for ref, _, _ in windows))))

    pending: list[tuple[str, int, int]] = []
    for ref in keys:
        line_chars = lines_by_ref.get(ref)
        if not line_chars:
            flush(pending)
            pending = []
            packed.append(([], [ref]))  # no size fact: own block, never merged
            continue
        for index, size in enumerate(line_chars):
            cost = size + READ_FRAME_CHARS_PER_LINE
            if cost > budget.max_chars:
                # The one indivisible unit: a single line longer than the ceiling is
                # emitted alone rather than dropped or cut mid-line (same rule as
                # `_windows_for`).
                flush(pending)
                pending = []
                packed.append(([(ref, index, index + 1)], [ref]))
                continue
            pending.append((ref, index, cost))
    flush(pending)
    return [(tuple(windows), tuple(refs)) for windows, refs in packed]


def _read_output_instruction(*, input_chars: int, output_floor: int, output_cap: int) -> str:
    """The shell's fixed output instruction for one read block.

    Three disciplines, all load-bearing:

    * **index, not argument** -- emit coordinates another machine can recompute from
      the same material (line number / short verbatim fragment), never prose;
    * the line numbers must be the ones ``sources.read`` returns (1-based) and must
      fall inside the window(s) this block was told to read;
    * **fixed shape** (one entry per line) so the write block can consume it.
    """
    floor_clause = (
        f"aim for at least {output_floor} characters so the assembly block is fed"
        if 0 < output_floor <= output_cap
        else "do not pad"
    )
    return (
        "READ BLOCK OUTPUT RULES.\n"
        "- Compress the material you read into **citable points with line numbers**: "
        "one entry per line (one row of `text`).\n"
        "- Every entry starts with the source line number it comes from -- the 1-based "
        "`line` value `sources.read` returns -- and that line must lie inside one of the "
        "windows this block was told to read (the brief's `reads`, or the range in your task).\n"
        "- Index, not prose: give coordinates another machine can recompute from the same "
        "material (line number + a short verbatim fragment). Do NOT write commentary such as "
        "\"this section explains ...\".\n"
        "- Fixed shape: no free-form paragraphs around the entries.\n"
        f"- Input budget: you were handed {input_chars} characters of material.\n"
        f"- Output budget: at most {output_cap} characters; {floor_clause}.\n"
    )


def _write_output_instruction(*, deliverable_name: str, min_chars: int, has_parts: bool) -> str:
    """The shell's fixed output instruction for one write block.

    The mirror image of :func:`_read_output_instruction`: the read block is told how
    to *shrink* material into citable points, the write block is told what its
    artifact must *be*. Four disciplines, all load-bearing:

    * the artifact is the deliverable **itself** -- not a summary, not an outline;
    * when the contract declares a floor (``min_chars > 0``) it is a **volume** target
      for the finished text;
    * text is written straight into the file (``files.write`` / ``append``), and a
      script that loops out prose is refused by name -- a script may only compute
      (parse / count / convert), never generate the text itself;
    * every substantive statement carries a coordinate, and each appended segment is
      read back with ``files.read`` before the next one is written.

    ``min_chars <= 0`` means the contract declared no floor: the whole instruction is
    withheld (empty string) rather than guessing one, so a contract written before
    this option existed behaves exactly as it did before.

    ``has_parts`` is whether the block really was handed input parts: when it was not,
    the coordinate clause must not claim "the line numbers in the input you got" --
    that premise would be false (``AGENTS §7⑬``).
    """
    if min_chars <= 0:
        return ""
    volume_line = f"- 体量：至少 {min_chars} 字符的成品内容。\n"
    coordinate = "（你收到的输入里带着的行号）" if has_parts else "（你依据的那份输入/来源中的位置）"
    return (
        "WRITE BLOCK OUTPUT RULES.\n"
        f"- 你产出的是 {deliverable_name} 【本身】，不是它的摘要或提纲。\n"
        + volume_line
        + "- 直接写进文件：第一次 `files.write`（不带 `append`），"
        "之后每写一段用 `files.write` + `append=true` 续写。\n"
        "- ★ 不许写「生成这段文字的脚本」再跑它 —— 脚本循环填出来的是模板"
        "（同一个值会被填进每一行）。脚本只用于【要算的东西】（解析/统计/格式转换）。\n"
        f"- 每一条实质性的说法都要带上它的【坐标】{coordinate}。"
        "这份产物之所以有价值，就在于它可复核。\n"
        "- 每 append 一段，用 `files.read`（带 offset）回读【刚写的尾巴】，"
        "确认接上了再写下一段。别靠记忆接。\n"
    )


def _read_goal(
    windows: Sequence[tuple[str, int, int]],
    refs: Sequence[str],
    lines_by_ref: Mapping[str, tuple[int, ...]],
) -> str:
    """The model-facing coverage line for one read block (lines are 1-based here)."""
    if not windows:
        return f"read source {refs[0]!r}"
    described = []
    for ref, start, end in windows:
        total = len(lines_by_ref[ref]) if ref in lines_by_ref else 0
        if start == 0 and end >= total:
            described.append(f"{ref!r} (all {total} lines)")
        else:
            described.append(f"{ref!r} lines {start + 1}-{end} of {total}")
    if len(described) == 1:
        return f"read source {described[0]}"
    return "read sources " + ", ".join(described)


def split_read_then_product(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None = None,
    *,
    round: int = 1,  # blame: fail-closed — 省略即第 1 轮，不隐式进入 refine
    version: int = 1,  # blame: fail-closed — 省略即 v1；计划版本只增不减
    block_budget: BlockBudget | None = None,  # blame: fail-closed — 缺省即"没声明单块容量"⇒不按大小拆/合，回落一份源一块
    read_compress: bool = False,  # blame: fail-closed — 缺省关，读块指令逐字不变
) -> SplitPlan:
    """★★ 读层 + 产物层**两层叠加** —— 而不是在两者里挑一个。

    ## 为什么必须两层（实测的账，不是推的）

    ```
    split_by_dependency   有产物依赖、★ 没有读层
                          ⇒ 每个产物块【自己扛全部源】
                          ⇒ 实测：10 份材料 290 KB ≈ 135K tokens
                          ⇒ 上下文爆 ⇒ 压缩 ⇒ ★ 忘了读过 ⇒ 重读
                          ⇒ 撞 max_restarts ⇒ restart_cap 判死

    split_by_source       有读层、★ 表达不了产物依赖
                          ⇒ "声明过的链在切分里蒸发"（`Decomposer.refine` 的顾虑）
    ```

    ## 形状

    ```
    读层   T-01..T-R     read <窗口>      →  part-<序号>.csv   ← 按【大小】切/合，互相零依赖
    产物层 T-(R+1)..     assemble <产物>  →  <产物>            ← 一块一份产物
                         inputs = 全部 part-*.csv + 自己声明的上游产物
    ```

    ★★ 读层的切口维度是**大小**，不是"源有几份"：
      超过单块预算的源按行拆成多块；多份远小于预算的源合成一块。
      `axis="window"` 就是这件事的名字（枚举里一直有它，此前没有实作）。
      ★ 声明了下界（`BlockBudget.min_chars`）时按【任务量】均衡切：块数 =
      `ceil(总字符 / 上界)`，块边界让每块落在 `[min, max]` —— 不是"填满再开下一块"
      （那会在尾部留一个低于下界的小块）。

    ★ 读块的产出也有预算，而且是**倒推**出来的：写块吃全部 part，上限
      `write_max_chars`，所以 N 个读块每块最多写 `write_max_chars / N`
      （下限同理用 `write_min_chars / N` 向上取整）。两个数连同一条固定的
      「可引用要点 + 行号、一条一行」指令交给读块 —— 只读不写的读块会把写层再撑爆一次。

    ★ 产物块读的是**读层的产物**（小），不是原文（大）。
      产出块再也不需要自己扛全部材料 —— 上下文爆的那条路被切掉了。

    ★ 产物之间的 `depends_on` 照常接线（层号 = 依赖深度），所以
      "声明过的链"不会蒸发；同层产物块之间仍然零依赖、可并行。

    ★ 没有单块预算（`block_budget is None`）时**一个字节都不变**：读层回到
      「一份源一块」、`axis="source"`、`reads=()` —— 这就是反证那一臂的形状。
    """
    keys = _source_keys(contract, recon)
    lines_by_ref: Mapping[str, tuple[int, ...]] = recon.source_lines if recon is not None else {}
    # ★ 判据是"**有没有尺寸事实**"，不是"是不是研究题"：哪怕一条来源也没有尺寸，
    #   整层就回落 —— 一份源一块、`axis="source"`、`reads=()`（反证那一臂的形状）。
    sized = SIZE_AWARE_SPLIT and block_budget is not None and any(lines_by_ref.get(key) for key in keys)
    part_fields = _deliverable_fields(contract) or ("value",)
    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    parts: list[str] = []

    if sized:
        assert block_budget is not None  # narrowed by `sized`
        packed = _read_blocks(keys, lines_by_ref, block_budget)
        # ★★ 由写层预算【倒推】读层的产出上限：写块吃所有 part，所以 N 个读块
        #   每块最多写 write_max_chars / N —— 上限写进每个读块的指令里。
        #   没有写层预算（write_max_chars == 0）时不给上限、也不下发指令（fail-closed）。
        output_cap = block_budget.read_output_cap(len(packed))
        output_floor = block_budget.read_output_floor(len(packed))
        for index, (windows, refs) in enumerate(packed, start=1):
            # ★ 序号命名（不是 `part-<源>`）：一个块可能覆盖多个窗口 / 多份源，
            #   名字必须无歧义且唯一；覆盖范围由 `reads` 与 `goal` 声明并送进 brief。
            output = f"part-{index:02d}.csv"
            parts.append(output)
            interfaces[output] = _descriptor(part_fields)
            input_chars = sum(
                sum(lines_by_ref[ref][start:end]) + READ_FRAME_CHARS_PER_LINE * (end - start)
                for ref, start, end in windows
            )
            read_instruction = (
                TOCI_READ_INSTRUCTION
                if read_compress and windows
                else (
                    _read_output_instruction(
                        input_chars=input_chars, output_floor=output_floor, output_cap=output_cap
                    )
                    if windows and output_cap > 0
                    else ""
                )
            )
            blocks.append(
                Subtask(
                    id=f"T-{index:02d}",
                    goal=_read_goal(windows, refs, lines_by_ref),
                    inputs=(),
                    output=output,
                    contract_ref=contract.task_id,
                    axis="window",
                    mode="read",
                    reads=windows,
                    output_fields=_mapped(ontology, part_fields),
                    read_instruction=read_instruction,
                )
            )
    else:
        for index, key in enumerate(keys, start=1):
            output = f"part-{key}.csv"
            parts.append(output)
            interfaces[output] = _descriptor(part_fields)
            blocks.append(
                Subtask(
                    id=f"T-{index:02d}",
                    goal=f"read source {key!r}",
                    inputs=(),
                    output=output,
                    contract_ref=contract.task_id,
                    axis="source",
                    mode="read",
                    output_fields=_mapped(ontology, part_fields),
                )
            )
    read_count = len(blocks)

    layers = declared_layers(contract)
    ordered = sorted(contract.deliverables, key=lambda deliverable: layers.get(deliverable.name, 0))  # blame: whitelist — 未声明依赖的产物在第 0 层（没有上游）；沿用既有口径
    for offset, deliverable in enumerate(ordered, start=1):
        fields = tuple(sorted(deliverable.schema)) or ("value",)
        interfaces[deliverable.name] = _descriptor(fields)
        upstream = tuple(deliverable.depends_on)
        # ★ 读层的全部产物 + 自己声明的上游产物。两者都要：
        #   少了前者，产出块没有材料可用；少了后者，声明的链会断。
        inputs = tuple(parts) + upstream
        blocks.append(
            Subtask(
                id=f"T-{read_count + offset:02d}",
                goal=f"assemble {deliverable.name!r}",
                inputs=inputs,
                output=deliverable.name,
                contract_ref=contract.task_id,
                axis="product",
                mode="write",
                partition=f"deliverable:{deliverable.name}",
                expects=tuple((name, interfaces[name]) for name in inputs),
                output_fields=_mapped(ontology, fields),
                # ★★ 与读块对称：读块在同一个函数里收到 `_read_output_instruction`，
                #   写块在这里收到它的另一半 —— 否则"读块被告知写多少、写块没人管"。
                write_instruction=_write_output_instruction(
                    deliverable_name=deliverable.name,
                    min_chars=deliverable.min_chars,
                    has_parts=bool(inputs),
                ),
            )
        )
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="layered",
        interfaces=interfaces,
        recon_evidence=recon.evidence if recon is not None else "",
        costs=estimate_costs(len(blocks)),
    )


def _research_fanout(contract: TaskContract, recon: Recon | None) -> int:
    """研究来源**展开**出了几份材料 —— 只有这种源才需要垫读层。

    ## 为什么不能用"源数 ≥ 2"当判据（实测的账）

    一开始写的是 `len(_source_keys(...)) >= 2`，结果**打坏了既有任务**：
    13f 那种契约声明了产物链、也有 ≥2 个来源，于是被一并改成"读层 + 产物层"，
    `test_declared_dependencies_produce_a_layered_plan` 当场红
    （期望 `[(), ('a.csv',), …]`，实得 `[(), (), ('part-src-1.csv', …), …]`）。

    ★ 两者的差别是**源的来源**，不是源的个数：

    ```
    file 源    契约【写死】两三份，块直接读是对的 —— 它本来就知道自己要读哪份
    research   契约只写了一个【问题】，运行时才展开出 N 份 ⇒ 这才是可并行的独立文档
    ```

    ⇒ 判据：契约里有 `kind: research` 的来源，且它展开了 ≥2 份（`<ref>:1`…）。
    """
    expanded = {ref for ref in (recon.source_ids if recon is not None else ()) if ":" in ref}
    researched = {source.ref for source in contract.sources if source.kind == SOURCE_KIND_RESEARCH}
    return len({ref for ref in expanded if ref.split(":", 1)[0] in researched})


def split_by_dependency(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None = None,
    *,
    round: int = 1,
    version: int = 1,
) -> SplitPlan:
    """★ 层次切分：一份产物一块，按契约声明的 `depends_on` 接线。

    与 `split_single` 的唯一差别是 `inputs`：这里的输入是**上一层产物**，于是
    块与块之间真的有数据流（runner 把上游的 `piece` 递给下一块）。同层的块之间
    **没有**边 —— 层号就是依赖深度（`core/split.py::subtask_layers`），所以
    同一层永远可以并行、且每块只声明它真正需要的那几件上游（接口数 = 声明边数，
    不是 N(N-1)/2）。

    没有收缩成"只按声明的产物图切"的地方：**读源**（`split_by_source` 的读块）不在
    这张图里 —— 产物图是交付物之间的图，叶子产物自己去读它需要的源。这是刻意的：
    把"读哪个源"和"依赖哪份产物"混成一件事，会把两种不同的依赖塞进一个字段。

    形状声明为 `layered`（不是 `pipeline`）：`pipeline` 今天指"读层 → 写层"的两层
    扇出（写块之间零依赖），`layered` 才是真正逐层传动的那一种。两者都不许再含糊。

    ★ **块按拓扑序排**：runner 是普通 for（`runner.py:252`），按 `plan.subtasks` 顺序执行；
    契约里把下游写在前面是合法的（`depends_on` 不规定书写顺序），但那样排出来的计划
    跑不了（下游开工时输入还没产出）。所以这里按**声明层**稳定排序（同层保持契约顺序），
    `core/split.py::layer_wiring` 再把"顺序可执行"写成断言。
    """
    interfaces: dict[str, str] = {}
    for deliverable in contract.deliverables:
        fields = tuple(sorted(deliverable.schema)) or ("value",)
        interfaces[deliverable.name] = _descriptor(fields)
    layers = declared_layers(contract)
    ordered = sorted(contract.deliverables, key=lambda deliverable: layers.get(deliverable.name, 0))
    blocks: list[Subtask] = []
    for index, deliverable in enumerate(ordered, start=1):
        fields = tuple(sorted(deliverable.schema)) or ("value",)
        upstream = tuple(deliverable.depends_on)
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=f"produce {deliverable.name!r}",
                inputs=upstream,
                output=deliverable.name,
                contract_ref=contract.task_id,
                axis="product",
                mode="write",
                partition=f"deliverable:{deliverable.name}",
                expects=tuple((name, interfaces[name]) for name in upstream),
                output_fields=_mapped(ontology, fields),
                write_instruction=_write_output_instruction(
                    deliverable_name=deliverable.name,
                    min_chars=deliverable.min_chars,
                    has_parts=bool(upstream),
                ),
            )
        )
    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="layered",
        interfaces=interfaces,
        recon_evidence=recon.evidence if recon is not None else "",
        costs=estimate_costs(len(blocks)),
    )



#: Part columns derive from the material's ``compress`` (R5). These are the
#: columns the read block is asked to emit; a product never assumes one shape.
_PART_FIELDS: dict[str, tuple[str, ...]] = {
    "plain": ("text",),
    "toc": ("toc", "locator"),
    "summary": ("summary", "locator"),
}


def _part_fields(node: Node) -> tuple[str, ...]:
    return _PART_FIELDS.get(node.compress or "plain", _PART_FIELDS["plain"])


def _line_counts(contract: TaskContract, recon: Recon | None) -> dict[str, tuple[int, ...]]:
    """Line character counts for the materials, from recon first then the file."""
    counts: dict[str, tuple[int, ...]] = {}
    if recon is not None:
        counts.update({ref: tuple(value) for ref, value in recon.source_lines.items()})
    for node in contract.material_nodes:
        if node.ref in counts:
            continue
        if node.inline:
            counts[node.ref] = tuple(len(line) + 1 for line in node.inline.splitlines())
            continue
        if not node.locator:
            continue
        try:
            text = Path(node.locator).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        counts[node.ref] = tuple(len(line) + 1 for line in text.splitlines())
    return counts


def _desc_budget(refs: Sequence[str], node_by_ref: Mapping[str, Node]) -> None:
    total = sum(len(node_by_ref[ref].desc) for ref in refs if ref in node_by_ref)
    if total > DESC_BLOCK_MAX_CHARS:
        raise ValueError(
            f"descOverBudget: block receives {total} chars of desc > {DESC_BLOCK_MAX_CHARS}"
        )


def _legacy_for_strategy(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None,
    *,
    strategy: str,
    round: int,
    version: int,
    block_budget: BlockBudget | None,
    read_compress: bool,
) -> SplitPlan:
    """Old contracts keep their old strategy, byte for byte (R6)."""
    if strategy == "field":
        return split_by_field(contract, ontology, round=round, version=version)
    if strategy == "module":
        return split_by_module(contract, ontology, recon, round=round, version=version)
    if strategy == "single":
        return split_single(contract, ontology, round=round, version=version)
    # "graph" on a legacy contract maps to the historical default (source).
    return split_by_source(
        contract, ontology, recon, round=round, version=version, read_compress=read_compress
    )


def split_by_graph(
    contract: TaskContract,
    ontology: Ontology,
    recon: Recon | None = None,  # blame: fail-closed — 缺省即不按 recon 的尺寸事实切
    *,
    round: int = 1,  # blame: fail-closed — 省略即第 1 轮
    version: int = 1,  # blame: fail-closed — 省略即 v1
    strategy: str = "graph",  # blame: whitelist — legacy 契约按它映射旧策略
    block_budget: BlockBudget | None = None,  # blame: fail-closed — 缺省即不按大小切/合
    read_compress: bool = False,  # blame: fail-closed — 缺省关，读块指令不变
) -> SplitPlan:
    """One cut path for both node kinds (spec R2/R3/R4/R5/R8).

    * legacy contracts delegate to the old strategy (T1/T6 equivalence);
    * explicit ``nodes:`` contracts cut materials by ``cut``, merge by ``merge``,
      emit one part per read block, then one write block per product, and hand
      each product the parts plus its declared upstream products.
    """
    if not contract.explicit_nodes:
        return _legacy_for_strategy(
            contract,
            ontology,
            recon,
            strategy=strategy,
            round=round,
            version=version,
            block_budget=block_budget,
            read_compress=read_compress,
        )

    materials = list(contract.material_nodes)
    products = list(contract.product_nodes)
    if not materials and not products:
        return split_single(contract, ontology, round=round, version=version)
    node_by_ref = {node.ref: node for node in contract.nodes}
    line_counts = _line_counts(contract, recon)
    max_chars = block_budget.max_chars if block_budget is not None else 0

    # ① one "chunk" per (material, window); merge then groups chunks into blocks.
    chunks: list[dict[str, Any]] = []
    for material in materials:
        lines = line_counts.get(material.ref)
        windows: list[tuple[int, int]]
        if material.cut == "bytes" and lines and block_budget is not None:
            windows = _windows_for(lines, block_budget)
        else:
            windows = [(0, len(lines))] if lines else []
        if not windows:
            chunks.append({"ref": material.ref, "windows": [], "cost": 0})
        for start, end in windows:
            cost = block_budget.cost_of(lines[start:end]) if (block_budget and lines) else 0
            chunks.append(
                {"ref": material.ref, "windows": [(material.ref, start, end)], "cost": cost}
            )

    groups: list[list[dict[str, Any]]] = []
    if all(material.merge == "never" for material in materials):
        groups = [[chunk] for chunk in chunks]
    else:
        # auto: greedily merge consecutive chunks while the block stays in budget;
        # no declared budget => merge everything (the pre-change "one block" arm).
        current: list[dict[str, Any]] = []
        current_cost = 0
        for chunk in chunks:
            fits = max_chars <= 0 or current_cost + int(chunk["cost"]) <= max_chars
            if current and max_chars > 0 and not fits:
                groups.append(current)
                current, current_cost = [], 0
            current.append(chunk)
            current_cost += int(chunk["cost"])
        if current:
            groups.append(current)

    interfaces: dict[str, str] = {}
    blocks: list[Subtask] = []
    part_outputs: list[str] = []
    for index, group in enumerate(groups, start=1):
        output = f"part-{index:02d}.csv"
        part_outputs.append(output)
        refs = tuple(dict.fromkeys(chunk["ref"] for chunk in group))
        fields: tuple[str, ...] = ()
        for ref in refs:
            fields = tuple(sorted(set(fields) | set(_part_fields(node_by_ref[ref]))))
        interfaces[output] = _descriptor(fields)
        windows = tuple(window for chunk in group for window in chunk["windows"])
        _desc_budget(refs, node_by_ref)
        if windows:
            goal = _read_goal(windows, refs, line_counts)
        elif len(refs) == 1:
            goal = f"read source {refs[0]!r}"
        else:
            goal = "read sources " + ", ".join(repr(ref) for ref in refs)
        read_instruction = TOCI_READ_INSTRUCTION if read_compress else ""
        blocks.append(
            Subtask(
                id=f"T-{index:02d}",
                goal=goal,
                inputs=(),
                output=output,
                contract_ref=contract.task_id,
                axis="window" if windows else "source",
                mode="read",
                reads=windows,
                output_fields=_mapped(ontology, fields),
                read_instruction=read_instruction,
                node_refs=refs,
            )
        )

    # ② one write block per product, ordered by declared dependency depth.
    layers = declared_layers(contract)
    ordered = [
        node for _index, node in sorted(
            enumerate(products), key=lambda item: (layers.get(item[1].ref, 0), item[0])  # blame: whitelist — 未声明依赖在第 0 层
        )
    ]
    read_count = len(blocks)
    for offset, product in enumerate(ordered, start=1):
        fields = tuple(sorted(product.schema)) or ("value",)
        interfaces[product.ref] = _descriptor(fields)
        upstream = tuple(dep for dep in product.depends_on if dep in {node.ref for node in products})
        inputs = tuple(part_outputs) + upstream
        # R8: the product's desc goes to its own write block and every downstream
        # block; the closure (not just direct edges) is what "所有 depends_on 它的
        # 下游块" means.
        upstream_closure: list[str] = []
        pending = list(product.depends_on)
        while pending:
            ref = pending.pop(0)
            if ref in upstream_closure or ref == product.ref:
                continue
            upstream_closure.append(ref)
            pending.extend(node_by_ref[ref].depends_on if ref in node_by_ref else ())
        _desc_budget((product.ref,) + tuple(upstream_closure), node_by_ref)
        blocks.append(
            Subtask(
                id=f"T-{read_count + offset:02d}",
                goal=f"assemble {product.ref!r}",
                inputs=inputs,
                output=product.ref,
                contract_ref=contract.task_id,
                axis="product",
                mode="write",
                partition=f"deliverable:{product.ref}",
                expects=tuple((name, interfaces[name]) for name in inputs),
                output_fields=_mapped(ontology, fields),
                write_instruction=_write_output_instruction(
                    deliverable_name=product.ref,
                    min_chars=product.min_chars,
                    has_parts=bool(inputs),
                ),
                node_refs=(product.ref,) + tuple(upstream_closure),
            )
        )

    # R5: heterogeneous parts must actually be heterogeneous. If the caller
    # collapsed them (one descriptor for every part) while materials disagree on
    # compress, refuse instead of silently dropping columns.
    descriptors = {interfaces[output] for output in part_outputs}
    if (
        len(part_outputs) > 1
        and len(descriptors) == 1
        and len({node.compress for node in materials}) > 1
    ):
        raise ValueError(
            "partSchemaCollapsed: every part got the same schema although the materials "
            "declare different compress modes"
        )

    return SplitPlan(
        task_id=contract.task_id,
        version=version,
        round=round,
        subtasks=tuple(blocks),
        shape="graph",
        interfaces=interfaces,
        recon_evidence=recon.evidence if recon is not None else "",
        costs=estimate_costs(len(blocks)),
    )


class Decomposer:
    """Implements ``core.ports.DecomposerPort`` for the strategies that exist."""

    def __init__(
        self,
        *,
        strategy: str = "source",
        budget: RoundBudget | None = None,
        block_budget: BlockBudget | None = None,  # blame: fail-closed — 缺省即"调用方没声明单块容量"⇒读层回落一份源一块
        constraints: Sequence[Constraint] | None = None,  # None = 不启用 verify 生成（既有调用方逐字不变）
        read_compress: bool = False,  # blame: fail-closed — 缺省关，读块指令逐字不变
    ) -> None:
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}; expected one of {STRATEGIES}")
        self._strategy = strategy
        self._budget = budget or RoundBudget()
        self._block_budget = block_budget
        # ★ 三态，不是空列表：None = "调用方没有声明契约约束 ⇒ 不生成 verify 块"
        #   （测试与旧调用方逐字不变）；空元组 = "声明了、但契约一条约束都没有"
        #   ⇒ 仍然生成（check_refs 引用系统合成的 AUTO-<id>），由覆盖率检查兜底。
        self._constraints = None if constraints is None else tuple(constraints)
        # ★★ C3：读块是否改走 TOCI 命题卷。默认关 ⇒ 下面仍走现有的 CSV 要点模板。
        self._read_compress = bool(read_compress)
        self._version = 0

    @property
    def strategy(self) -> str:
        return self._strategy

    @property
    def budget(self) -> RoundBudget:
        return self._budget

    @property
    def block_budget(self) -> BlockBudget | None:
        return self._block_budget

    def split(self, contract: TaskContract, ontology: Ontology, recon: Recon | None = None) -> SplitPlan:
        self._version += 1
        plan = self._build(contract, ontology, recon, round=1, version=self._version)
        return self._with_verify_blocks(plan)

    def _with_verify_blocks(self, plan: SplitPlan) -> SplitPlan:
        if self._constraints is None:
            return plan
        return add_verify_blocks(plan, self._constraints)

    def refine(self, contract: TaskContract, ontology: Ontology, plan: SplitPlan, outcome) -> SplitPlan:
        """Refine when the ceiling allows; otherwise return the plan unchanged.

        ★ Returning the plan unchanged is the point: an uncapped refine would
        refund the iteration budget forever.
        """
        if not can_refine(plan, self._budget):
            return plan
        self._version += 1
        # ★ 声明过的链不许在 refine 里蒸发：重切也走同一张产物图（`_build` 的收口点在
        #   这里补一份 —— 否则"第一次分层、第二次拍平"会是一条静默的退化路径）。
        if self._strategy == "graph" and graph_split_enabled():
            next_round = plan.round + 1
            refined = split_by_graph(
                contract,
                ontology,
                round=next_round,
                version=self._version,
                block_budget=self._block_budget,
                read_compress=self._read_compress,
            )
            return self._with_verify_blocks(refined)
        if LAYERED_SPLIT and declared_dependencies(contract):
            refined = split_by_dependency(contract, ontology, round=plan.round + 1, version=self._version)
            return self._with_verify_blocks(refined)
        failed = tuple(sorted(set(getattr(outcome, "failed_blocks", ()))))
        fields = tuple(sorted({field for block in plan.subtasks if block.id in failed for field in block.output_fields}))
        refined = split_by_field(
            contract,
            ontology,
            round=plan.round + 1,
            version=self._version,
            fields=fields or None,
        )
        return self._with_verify_blocks(refined)

    def _build(self, contract: TaskContract, ontology: Ontology, recon: Recon | None, *, round: int, version: int) -> SplitPlan:
        # ★★ 层次切分：契约一旦声明了"产物依赖产物"，这条链就是任务自己给的切口，
        #   任何策略都不许把它丢掉 —— 所以在派发之前收口一次（单点判断）。没有声明
        #   （含单产物任务）时一个字节都不变，走下面的原策略。`LAYERED_SPLIT` 是反证开关。
        #
        #   ★★ 但"有产物链"和"有读层"是**两件事**，不是二选一（实测的账）：
        #     `split_by_dependency` 把叶子产物直接对着源 ⇒ 每个产物块自己扛全部源。
        #     源小而少时没事；**研究类任务源 = 290 KB** ⇒ 上下文爆 ⇒ 压缩 ⇒
        #     忘了读过 ⇒ 重读 ⇒ 撞 `max_restarts` 判死（真实读数：
        #     `.bobanana6/ab/` 那轮的 T-01，46 条 trace 里 11 轮重复同一批调用）。
        #   ⇒ 【研究来源展开出多份材料】时才两层叠加（那才是可并行的独立文档）。
        #     file 源是契约写死的两三份、块本来就该直接读 ⇒ 判据不算它，形状一字不变。
        # ★ GRAPH_SPLIT=1 + `--strategy graph`: one node-graph cut path. With the
        #   switch off this branch does not exist, so the old path is byte-identical.
        if self._strategy == "graph":
            if graph_split_enabled():
                return split_by_graph(
                    contract,
                    ontology,
                    recon,
                    round=round,
                    version=version,
                    block_budget=self._block_budget,
                    read_compress=self._read_compress,
                )
            return split_by_source(
                contract, ontology, recon, round=round, version=version, read_compress=self._read_compress
            )
        if LAYERED_SPLIT and declared_dependencies(contract) and _research_fanout(contract, recon) >= 2:
            return split_read_then_product(
                contract,
                ontology,
                recon,
                round=round,
                version=version,
                block_budget=self._block_budget,
                read_compress=self._read_compress,
            )
        if LAYERED_SPLIT and declared_dependencies(contract):
            return split_by_dependency(contract, ontology, recon, round=round, version=version)
        if self._strategy == "source":
            return split_by_source(
                contract, ontology, recon, round=round, version=version, read_compress=self._read_compress
            )
        if self._strategy == "field":
            return split_by_field(contract, ontology, round=round, version=version)
        if self._strategy == "module":
            return split_by_module(contract, ontology, recon, round=round, version=version)
        return split_single(contract, ontology, round=round, version=version)
