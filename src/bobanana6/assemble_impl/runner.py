"""The end-to-end pipeline: contract -> ontology -> gates -> blocks -> assembly -> reports.

This is where the pieces are *ordered*, and the order is itself a judgment the
design makes (``实现规格 §10``, ``架构设计 §8``):

  1. the ontology is frozen **before** any worker exists, because a moving
     semantics layer is what makes two blocks disagree;
  2. four gates run **before** the cluster starts -- ontology self-consistency,
     the split legality checks, the constraint-bundle consistency checks, and
     the fetch of every declared source. ``实现规格 §8`` is explicit that any hit
     refuses the run: starting a cluster on a plan that cannot be assembled only
     burns the budget;
  3. a source that fails to fetch is a *named* failure, never an empty snapshot;
  4. per block: run -> judge -> converge; then assembly over the produced pieces;
  5. if anything failed, attribute it to a layer and turn the blame into actions
     (``AGENTS §6``: a conclusion without an action is not a conclusion worth
     printing).

Nothing in this module decides whether a block is good -- it calls
``core/kernel.py`` and reports what came back.
"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import json
import os
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from ..agentloop.attribution import (
    BLAME_ACTIONS,
    Attribution,
    Experiment,
    actions_for,
    attribute,
)
from ..agentloop.brief import render_coverage_obligation
from ..agentloop.events import EventLog
from ..agentloop.metrics import text_tool_call_metrics, tool_metrics
from ..contract import SOURCE_KIND_RESEARCH, ContractDocument
from ..core.assemble import AssemblyReport, check_assembly, derive_costs
from ..core.capabilities import BlockSpec, Capability, WorkerCapabilities
from ..core.checkers import check_kind
from ..core.checkers.base import CheckContext
from ..core.consist import ConsistencyReport, check_consistency
from ..core.floor import Attempt, render_keep, select
from ..core.kernel import compare_across, converge
from ..core.session import set_session
from ..core.model import (
    DEFAULT_LIMITS,
    Artifact,
    AssemblyOutcome,
    Budget,
    Candidate,
    Classification,
    Constraint,
    ConstraintBundle,
    ConvergeDecision,
    Convergence,
    DeliverableSpec,
    Limits,
    Ontology,
    Provenance,
    Recon,
    ResearchBudget,
    ResearchQuestion,
    Snapshot,
    SnapshotBody,
    SourceRef,
    SplitPlan,
    Subtask,
    TaskContract,
    Verdict,
)
from ..core.ontology import validate_ontology
from ..core.plan_io import validate_plan
from ..core.ports import (
    Checklist,
    CoveragePort,
    DecomposerPort,
    OntologyPort,
    ResearchPort,
    SnapshotReader,
    SourcePort,
)
from ..core.split import SplitReport, check_split
from ..report import ReportBundle, build_reports
from ..services import (
    TOOL_NAMES,
    BoundChecks,
    artifact_payload,
    build_toolset,
    judge_environment_problems,
)
from ..services.artifacts import ArtifactStore, BlockRecord
from ..services.ci import invariant_findings, truncation_findings
from ..services.textops import split_lines
from ..services.trace_record import (
    BLOCK_END,
    BLOCK_START,
    RUN_END,
    RUN_START,
    VERIFY_REPORT,
    TraceRecord,
)
from ..services.traces import TraceStore
from ..sources import (
    SnapshotStore,
    SourceError,
    SourceFormError,
    decode_body,
    form_for,
    forms_for,
)
from ..sources.prefetch import checklist_problems, read_materials_text
from ..sources.research import ResearchNeedsAuthorization, ResearchUnavailable
from .arrival import BRIEF_KEYS, arrival_problems
from .produce import artifact_from_disk, constraint_applies_to, write_verify_report
from .runtime import (
    BlockDeclined,
    BlockRuntime,
    BlockRuntimeError,
    ContractConstraintSource,
    block_bundle,
)

__all__ = ["RunRefused", "RunResult", "Runner"]

#: Severity order used when several blocks converge differently. The aggregate
#: reports the *most demanding* decision, because reporting DELIVER while one
#: block still needs arbitration would be the one lie that matters.
_DECISION_ORDER: tuple[ConvergeDecision, ...] = (
    ConvergeDecision.DELIVER,
    ConvergeDecision.REFINE_SPLIT,
    ConvergeDecision.NORMALIZE_DEFINITION,
    ConvergeDecision.RECORD_CONFLICT,
    ConvergeDecision.ARBITRATE,
)


#: ★ 2026-10-20 第五道门：「冻住的清单」在工作区里的**台账**（工作区相对路径）。
#: 它进 `frozen_paths`，于是块写不了它；清单正文本身在 `<run>/checklist/`（写区之外）。
FROZEN_MANIFEST = ".bobanana6/checklist.json"


class RunRefused(RuntimeError):
    """A pre-cluster gate refused the run. ``codes`` names the exact rule(s)."""

    def __init__(self, gate: str, detail: str, codes: tuple[str, ...] = ()) -> None:
        # ★ 把规则名带进消息：只报「没通过」而不报「哪条没过」，调用方拿到的是一句
        #   无法行动的话，得回头翻源码才知道去改什么（实测代价：一次 run 白等一轮）。
        suffix = f" [{', '.join(codes)}]" if codes else ""
        super().__init__(f"{gate}: {detail}{suffix}")
        self.gate = gate
        self.detail = detail
        self.codes = codes


@dataclass(frozen=True)
class RunResult:
    task_id: str
    ontology: Ontology
    plan: SplitPlan
    bundle: ConstraintBundle
    recon: Recon
    snapshots: Mapping[str, Snapshot]
    candidates: Mapping[str, Candidate]
    verdicts: Mapping[str, Verdict]
    convergence: Convergence
    assembly: AssemblyReport
    split_report: SplitReport
    consistency: ConsistencyReport
    ontology_codes: tuple[str, ...]
    attribution: Attribution | None
    attribution_actions: tuple[str, ...]
    metrics: Mapping[str, Any]
    outcome: AssemblyOutcome
    exit_reason: str
    #: ★ A06: sources that could not be fetched. The run continued without them and
    #: this is where that is written down -- a degraded run has to say so.
    fetch_failures: Mapping[str, str] = field(default_factory=dict)
    #: ★ 2026-10-20 第五道门：这一跑**实际用的分母**（`deliverable -> items`）。
    #: 它必须在结果里，否则报告说"缺 15 项"时，没人能回答"这 15 项是哪份清单"。
    checklists: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # blame: whitelist — 结果里带出这一跑的分母供报告复核，不参与判定
    #: ★ verify 块写出的判定报告：`block id -> 报告路径`。失败时它就是 task 状态里的
    #: 「为什么失败」的落点（规格 §4 ③）。
    verify_reports: Mapping[str, str] = field(default_factory=dict)  # blame: whitelist — 只记录报告位置，不参与判定
    reports: ReportBundle | None = None

    @property
    def ok(self) -> bool:
        return self.outcome.passed


class _CountingClient:
    """A transparent view of the injected client that counts ``complete`` calls.

    ★ 只用于 verify 块的 0 请求断言：调用方在函数作用域内把 ``runtime.client``
    换成它，任何真正走到模型的路径都会把 ``calls`` 加一；结束前还原。
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls = 0

    def complete(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        return self._inner.complete(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


@dataclass(frozen=True)
class _BlockOutcome:
    """★ 块产出的**全部东西**，跟着返回值走，不写共享字段。

    这是纯重构（第二步：抽 ``_run_one``）的界面：``_run_one`` 只读传入的快照，
    把这一块的裁决 / 候选 / 产物 / 交接件 / 痕迹路径 / 事件整理成一个不可变对象；
    写入 ``pieces`` / ``handoffs`` / ``verdicts`` / ``commits`` / 事件流这些**共享**
    状态的动作，全部留给调用方在**主线程串行**做（``_merge``）。

    ★ 为什么必须这样：``BlockRuntime`` 的 ``traces`` / ``last_judge`` / ``last_cleanliness``
    都是**单实例字段**，两个块同时跑必然互相覆盖。串行时没有这个区别，
    并发时它是正确性问题，不是风格问题。
    """

    subtask: Subtask
    #: ``"ok"`` | ``"failed"`` | ``"declined"``（与写进 verdict / commit 的档位同源）。
    status: str
    verdict: Verdict
    candidate: Candidate | None
    #: 本块产生的收敛判定（串行时按 plan 顺序进 ``decisions``）。
    decisions: tuple[Convergence, ...]
    #: 交给下游的产物（成功路径 = 候选产物；失败/弃权但盘上有 = 磁盘产物）。
    piece: Artifact | None
    #: 候选自带的逐行溯源（只有成功路径有）。
    provenance: tuple[Provenance, ...] | None
    #: 交接件**除** ``producer_commit`` 外的全部字段（commit 要到 merge 才知道）。
    handoff_base: Mapping[str, Any] | None
    #: ``_commit_block`` 要提交的路径（与串行时逐字相同）。
    trace_paths: tuple[str, ...]
    commit_verdict: str
    commit_summary: str
    #: 这块自己的 runtime（并发时是 ``runtime_factory()`` 造的新实例）。
    runtime: BlockRuntime
    #: 这块自己的事件流（并发时每块一份，归并时按 plan 顺序并回主日志）。
    event_log: EventLog
    gate_ok: bool
    gate_detail: Mapping[str, Any]
    #: ★★ C8.2：这块在开工前就发现目标已经为真（文件在、断言过）⇒ 跳过并记 `skipped`。
    skipped: bool = False  # blame: whitelist — 只进报告，不参与判定
    #: ★★ C5：有界反思实际用掉几轮（进 C6 的 `retries` 读数）。
    retries: int = 0  # blame: whitelist — 只进报告，不参与判定


def _passed_checks(bundle: ConstraintBundle, runtime: BlockRuntime) -> frozenset[str]:
    """The hard-constraint ids this attempt actually passed (for the floor)."""
    ids = {constraint.id for constraint in bundle.hard}
    verdict = getattr(getattr(runtime, "last_judge", None), "last_verdict", None)
    if verdict is None:
        return frozenset()
    return frozenset(ids - set(verdict.failed))


def _readings_row(
    *,
    started_at: float,
    wall_s: float,
    retries: int = 0,  # blame: whitelist — 只进报告读数，不参与判定
    review_verdict: str = "",  # blame: whitelist — 同上，只进报告读数
) -> dict[str, Any]:
    """One block's C6 readings row (wall clock timestamps + monotonic wall time).

    ``retries`` / ``review_verdict`` are carried here so the later reflection and
    review layers write into the same row instead of re-deriving it.
    """
    wall_s = max(0.0, wall_s)
    ended_at = started_at + wall_s
    return {
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started_at)),
        "ended_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ended_at)),
        "wall_ms": int(wall_s * 1000),
        "retries": retries,
        "review_verdict": review_verdict,
    }


#: C8 only accepts a **contract-declared** proof. The shell's synthesized
#: ``AUTO-<block>`` presence constraint is a safety net, not a declared Check.
_AUTO_CHECK_PREFIX = "AUTO-"


def _declared_checks(subtask: Subtask, bundle: ConstraintBundle) -> tuple[Constraint, ...]:
    """The declared (non-synthesized) hard constraints that hold this block."""
    return tuple(
        constraint
        for constraint in bundle.hard
        if not constraint.id.startswith(_AUTO_CHECK_PREFIX)
        and constraint_applies_to(constraint, subtask)
    )


def _render_check_instruction(checks: tuple[Constraint, ...]) -> str:
    """``你的产物要过这条：<command> / <assert ids>`` -- the brief's proof line."""
    if not checks:
        return ""
    commands = [
        str(constraint.spec.get("command")).strip()
        for constraint in checks
        if constraint.kind == "execution" and str(constraint.spec.get("command") or "").strip()
    ]
    ids = ", ".join(constraint.id for constraint in checks)
    return "你的产物要过这条：" + " / ".join((*commands, ids))


@dataclass
class Runner:
    document: ContractDocument
    ontology_port: OntologyPort
    decomposer: DecomposerPort
    constraint_source: ContractConstraintSource
    runtime: BlockRuntime
    fetcher: SourcePort
    store: SnapshotStore
    #: ISO-8601 "now", injected because ``freshness`` never reads a clock.
    now: str
    #: Monotonic seconds for evidence timestamps, injected for the same reason.
    epoch: Callable[[], float]
    #: ★★ 块级并发旋钮：``1`` = 串行（默认，逐字沿用重构前的 ``for`` 循环），
    #: ``>= 2`` = 同时最多跑这么多块。★ 与 ``--concurrency``（能力申报）是**两个**
    #: 独立旋钮：后者只被 ``core/capabilities.py`` 拿去做判定，这里一个字都不读它。
    parallel: int = 1  # blame: fail-closed — 缺省即串行（1），并发必须显式声明
    #: ★★ 并发时每块一个 ``BlockRuntime``：它的 ``traces`` / ``last_judge`` /
    #: ``last_cleanliness`` / ``gate`` 都是单实例状态，共享必串。只有 ``parallel >= 2``
    #: 会调用它；``parallel >= 2`` 而这里为 ``None`` ⇒ **具名拒**（不静默退化成串行）。
    runtime_factory: Callable[[], BlockRuntime] | None = None  # blame: fail-closed — 缺省即"没有工厂"⇒ 并发请求被具名拒，不静默串行
    #: ★★ 规格 §3「没有验证的产物不许算完成」：``True`` ⇒ `verify_coverage` 即使
    #: plan 里一个 verify 块都没有也照样要求「每个 write 块恰好被一个 verify 块覆盖」。
    #: 缺省 ``False`` 只为不把既有手工 plan / 验收夹具一刀切拒掉；生产入口（cli）传 True。
    require_verify: bool = False  # blame: fail-closed — 缺省 False 是向后兼容；生产入口必须显式打开
    #: ★ `#33`: the workspace the blocks write code into (``None`` = none declared).
    #: The frozen-vs-workspace comparison happens outside; core only compares digests.
    workspace: Path | None = None
    #: ★ A11: whoever turns a frozen carrier into rows core may judge. Injected at
    #: the assembly point; ``None`` means the content check cannot run and the
    #: chain honestly degrades to the name check.
    reader: SnapshotReader | None = None
    limits: Limits = DEFAULT_LIMITS
    budget: Budget = field(default_factory=lambda: Budget(max_calls=64, max_wall_s=5400, max_output=8192))  # blame: fail-open — 与 runtime.py 的同一份默认重复出现，两处会漂移；2026-11-26 起同步为 90min
    #: The capabilities the deployment declares. ``None`` means "nothing was
    #: declared", and then capability matching is not evaluated at all rather
    #: than being reported as a gap (an undeclared pool is not a missing pool).
    worker_pool: tuple[WorkerCapabilities, ...] | None = None
    event_log: EventLog = field(default_factory=EventLog)
    report_dir: Path | None = None
    exit_reason: str = "unknown"
    fetch_failures: dict[str, str] = field(default_factory=dict)
    #: ★★ 痕迹层（规格 §2 第1层）：每个块跑完 = 一个 commit。``None`` = 这个部署没有
    #: 工作区（或显式关掉）—— 那就没有可提交的文件，追溯也随之关闭（如实，不假装）。
    #: 默认由 `workspace` 派生（`<workspace>.parent/artifacts`），见 `_artifact_store`。
    artifacts: ArtifactStore | None = None
    #: ★★ 研究类取数的入口（`core/ports.py::ResearchPort`）。``None`` = 这个部署不会上网。
    #: 契约里出现 `kind: research` 的来源而这里是 ``None`` ⇒ **具名拒**（不静默跳过那条来源，
    #: 那会让"没上网"看起来像"查过了但没有"）。
    researcher: ResearchPort | None = None  # blame: fail-closed — None ⇒ 声明了研究来源就【具名拒】，不静默跳过
    #: 一次检索花多少。缺省即 `ResearchBudget` 的保守值（8 份 / 扩 1 层 / 4MB）。
    research_budget: ResearchBudget = field(default_factory=ResearchBudget)  # blame: fail-closed — 缺省走 ResearchBudget 自己的保守值，不在这里另写一套
    #: ★★ 2026-10-20 第五道门：预扫描入口（`core/ports.py::CoveragePort`）。
    #: ``None`` 而契约声明了 `coverage` ⇒ **具名拒**（`checklist_unavailable`）：
    #: 不跑预扫描就没有分母，而"没有分母"绝不能读成"全覆盖"。
    coverage_port: CoveragePort | None = None  # blame: fail-closed — None ⇒ 声明了 coverage 就具名拒，不静默跳过
    #: 本次 run 冻住的清单：`deliverable -> items`。判定器从 `CheckContext` 读它。
    checklists: dict[str, tuple[str, ...]] = field(default_factory=dict)  # blame: fail-closed — 空字典 = 这道题没声明 coverage（第五道门不跑）
    #: 本次 run 的清单落盘位置（`<run>/checklist/*.json`）。空串 = 还没有 run 目录。
    checklist_dir: Path | None = None  # blame: whitelist — 只记录清单落盘目录，不参与判定
    #: ★★ 现场记录层（`services/trace_record.py`）。``None`` + 有 workspace ⇒ `run()`
    #: 自己建一份（`<workspace>/.bb6/trace/events.jsonl`）；显式传入则直接用（测试/嵌入方）。
    trace: TraceRecord | None = None  # blame: fail-closed — 省略且无 workspace ⇒ 不记现场，不会写到别处假装有
    #: `run/start` 里要写的「模型名」/「契约文件路径」。装配点（cli）填；测试留空，
    #: manifest 会如实写 unknown，不编一个模型名。
    model_name: str = ""  # blame: whitelist — 只是记录字段，不参与任何判定
    contract_path: str = ""  # blame: whitelist — 只是记录字段（拿去算契约文件 sha256）
    #: ★★ C6：``summary.json`` 的读数（块级 start/end/墙钟/重试/审查 + run 级峰值并发/写锁等待）。
    #: 默认 ``False`` ⇒ 报告里**一个字节都不加**（与今天逐字相同）；开起来才写这些字段。
    readings: bool = False  # blame: whitelist — 只加报告字段，不参与任何判定
    #: ★★ C1：外部声明的 plan（`--plan`）。``None`` ⇒ 由分解器推导（逐字不变）；
    #: 非空 ⇒ 加载期已过 `validate_plan` 五条，`_run` 里还会再拒一次（装配点不消失）。
    plan: SplitPlan | None = None  # blame: fail-closed — 缺省即"没有外部计划"⇒走现有推导
    #: ★★ C8：Check 先定 + target 幂等。默认关 ⇒ brief 不加验收证明、不跳过、不启动期拒。
    check_first: bool = False  # blame: fail-closed — 缺省关，保持既有行为逐字不变
    #: ★★ C5：有界反思轮数。``0`` = 失败即终态（默认，逐字不变）；最多 2 轮。
    reflect: int = 0  # blame: fail-closed — 缺省 0，保持既有行为逐字不变
    #: ★★ C7：地板选择。默认关 ⇒ 不比较候选、不写 keep.txt、不多一次调用。
    floor: bool = False  # blame: fail-closed — 缺省关，保持既有行为逐字不变
    #: ★★ C4：审查层（有模型，只出 finding，不进 reward）。默认关 ⇒ 零额外调用、零文件。
    review: bool = False  # blame: fail-closed — 缺省关，判定语义一个字不动

    # -- the pipeline ------------------------------------------------------ #

    def _ensure_trace(self) -> TraceRecord | None:
        """Open this run's trace (once). No workspace ⇒ no trace (it says so)."""
        if self.trace is not None:
            return self.trace
        if self.workspace is None:
            return None
        run_id = f"{time.strftime('%Y%m%dT%H%M%S')}-{os.getpid()}"
        try:
            self.trace = TraceRecord(root=Path(self.workspace), run_id=run_id)
        except OSError:
            # ★ 痕迹是辅助：建不出目录/只读盘不许把业务跑挂（与 `_commit_block` 同一条纪律）。
            self.trace = None
        return self.trace

    def _mirror_trace(self, trace: TraceRecord) -> None:
        """Put a copy of the finished trace under ``--out`` (containers copy that back)."""
        if self.report_dir is None:
            return
        try:
            report_dir = Path(self.report_dir).resolve()
            workspace = Path(trace.root).resolve()
        except OSError:
            return
        if report_dir == workspace or workspace in report_dir.parents:
            return  # already inside the workspace; no second copy
        trace.mirror_to(report_dir)

    def _contract_sha256(self) -> str:
        if self.contract_path:
            try:
                return hashlib.sha256(Path(self.contract_path).read_bytes()).hexdigest()
            except OSError:
                return ""
        return ""

    def _trace_block_start(self, subtask: Subtask) -> int | None:
        if self.trace is None:
            return None
        if subtask.mode == "verify":
            kind = "verify"
        elif subtask.output in self.document.contract.deliverable_names:
            kind = "write"
        else:
            kind = "read"
        return self.trace.emit(
            BLOCK_START,
            {
                "block_id": subtask.id,
                "kind": kind,
                "inputs": list(subtask.inputs),
                "output": subtask.output,
                "partition": subtask.partition or "",
                "axis": subtask.axis,
            },
            block_id=subtask.id,
        )

    def _trace_block_end(
        self,
        subtask: Subtask,
        started: float,
        start_seq: int | None,
        outcome: _BlockOutcome | None,
    ) -> None:
        if self.trace is None:
            return
        duration_ms = int(max(0.0, time.monotonic() - started) * 1000)
        if outcome is None:
            payload: dict[str, Any] = {
                "block_id": subtask.id,
                "exit_reason": "exception",
                "status": "exception",
                "duration_ms": duration_ms,
            }
        else:
            payload = {
                "block_id": subtask.id,
                "exit_reason": str(outcome.gate_detail.get("exit") or outcome.status),
                "status": outcome.status,
                "duration_ms": duration_ms,
                "failed": list(outcome.verdict.failed),
            }
        self.trace.emit(BLOCK_END, payload, block_id=subtask.id, src_seq=start_seq)

    def run(self) -> RunResult:
        """Run the whole pipeline with the trace's lifecycle wrapped around it.

        ``run/start`` .. ``run/end`` must bracket **every** run, including one that
        raises: the acceptance counterexample ⑥ is exactly "the run that threw has
        no ``run/end``".
        """
        trace = self._ensure_trace()
        if trace is not None and self.runtime is not None:
            # ★ 块里每一次模型请求/工具调用/落盘/判定都写这一份（同一个 writer）。
            self.runtime.trace = trace
        started_at = time.time()
        if trace is not None:
            trace.emit(
                RUN_START,
                {
                    "task": self.document.contract.task_id,
                    "model": self.model_name or "unknown",
                    "budget": {
                        "max_calls": int(self.budget.max_calls),
                        "max_wall_s": int(self.budget.max_wall_s),
                    },
                    "workspace": str(Path(self.workspace).resolve()) if self.workspace else "",
                    "contract_sha256": self._contract_sha256(),
                    "contract_path": self.contract_path,
                    "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started_at)),
                    "resumed_from": trace.resumed_from,
                    "recovered_torn_line": trace.recovered,
                },
            )
        error: BaseException | None = None
        result: RunResult | None = None
        try:
            result = self._run()
        except BaseException as exc:  # re-raised after writing the terminal event
            error = exc
            raise
        finally:
            if trace is not None:
                totals = trace.totals
                ended_at = time.time()
                terminal: dict[str, Any] = {
                    "requests": totals["requests"],
                    "tokens": totals["tokens"],
                    "input_tokens": totals["input_tokens"],
                    "output_tokens": totals["output_tokens"],
                    "ok": bool(result is not None and result.ok),
                    "exit_reason": (result.exit_reason if result is not None else "exception"),
                    # bb6 没有外部 reward 输入：pass/fail 来自装配 + 裁决，写明依据。
                    "reward": (1.0 if result.ok else 0.0) if result is not None else None,
                    "reward_basis": "bb6 assembly.passed and every verdict ok",
                    "ended_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ended_at)),
                    "error": None if error is None else f"{type(error).__name__}: {error}",
                }
                trace.emit(RUN_END, terminal, src_seq=None)
                # ★ 痕迹落盘失败不许掩盖真正的运行错误（事件已逐条落盘，manifest 只是索引）。
                with contextlib.suppress(Exception):
                    trace.close(
                        run_meta={
                            "task": self.document.contract.task_id,
                            "model": self.model_name or "unknown",
                            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started_at)),
                            "ended_at": terminal["ended_at"],
                            "error": terminal["error"],
                        }
                    )
                self._mirror_trace(trace)
        assert result is not None
        return result

    def _run(self) -> RunResult:
        contract = self.document.contract
        # ★ §形式主义-4②：装配点到达检查 —— 契约字段要么进 brief、要么登记为内部；
        #   不通过就在 1 秒内失败，而不是跑三小时才发现 notes 从来没到达模型。
        missed = arrival_problems(contract, BRIEF_KEYS)
        if missed:
            raise RunRefused(
                "arrival",
                f"{', '.join(missed)} 未到达模型且未登记为内部字段",
                ("field_not_delivered",),
            )
        # ★★ 过程级信息交换（ARTEX 机制 ②）：**一次 run 一份**过程记录。
        #   在这里重置，是为了"同一个 Runner 被复用两次"时不会把上一轮的过程带进来
        #   （那会让下游检索到别的 run 的现场 —— 比没有更糟）。
        self.runtime.traces = TraceStore()
        # ★ 同一条纪律：上一轮的取回失败不许带进这一轮（否则 SOURCES.md/拒绝理由
        #   会引用上一轮研究失败的现场）。`fetch_failures` 之前漏了这一步。
        self.fetch_failures = {}
        # ★ 同一条纪律：上一轮冻住的清单不许带进这一轮 —— 那会让这一轮拿上一轮
        #   材料算出来的分母去判这一轮的产物（换题不换分母 = 假绿）。
        self.checklists = {}
        self.checklist_dir = None
        survey_note = f"{len(contract.sources)} declared sources"
        from ..core.model import InputSurvey

        survey = InputSurvey(source_refs=tuple(source.ref for source in contract.sources), notes=survey_note)

        # 1. semantics first, frozen before any worker exists.
        ontology = self.ontology_port.obtain(contract, survey)
        ontology = ontology.freeze()
        ontology_report = validate_ontology(ontology)
        ontology_codes = ontology_report.codes()
        if ontology_codes:
            raise RunRefused(
                "ontology",
                "the shared semantics are not self-consistent; refusing to start workers",
                ontology_codes,
            )

        # 2. freeze every source into a snapshot (or fail by name).
        snapshots = self._fetch_sources(contract)

        # 3. plan, bundle, and the gates that keep a bad plan from being shipped.
        recon = Recon(
            evidence=f"fetched {len(snapshots)} of {len(contract.sources)} declared sources",
            source_ids=tuple(sorted(snapshots)),
            findings=tuple(f"{ref}: {snapshot.source_kind}" for ref, snapshot in sorted(snapshots.items())),
            # ★★ 尺寸事实交给切分器：`recon` 是 `DecomposerPort.split` 唯一能带运行期数据的
            #   通道（装配点建 `Decomposer` 时还不知道取回了哪几份、多大）。
            source_lines=self._source_lines(contract, snapshots),
        )
        # ★★ C1：外部声明的 plan（`--plan`）优先；不传 ⇒ 走现有推导，逐字不变。
        #   加载期已经用 `validate_plan` 的五条规则拒过一遍，这里再拒一次是因为
        #   `Runner` 也可以被直接构造（绕过 cli），判定不能在装配点消失。
        if self.plan is not None:
            plan = self.plan
            plan_problems = validate_plan(plan, contract)
            if plan_problems:
                raise RunRefused(
                    "plan",
                    "; ".join(f"{problem.code}: {problem.detail}" for problem in plan_problems),
                    tuple(problem.code for problem in plan_problems),
                )
        else:
            plan = self.decomposer.split(contract, ontology, recon)
        bundle = self.constraint_source.compile(contract, plan, ontology)
        split_report = check_split(
            plan,
            contract,
            bundle,
            ontology,
            frozen_hash=ontology.content_hash(),
            limits=self.limits,
            require_verify=self.require_verify,
        )
        if not split_report.ok:
            raise RunRefused("split", "the plan does not pass the legality checks", split_report.codes())
        # ★★ C8.1：Check 先定 —— **开工前**每个 write 块必须有一条契约声明的证明。
        #   拿不到就现在拒（不派块、不发请求），而不是跑完才说"没有判据"。
        #   默认关 ⇒ 这段一次都不跑，既有行为逐字不变。
        if self.check_first:
            missing = [
                block.id
                for block in plan.subtasks
                if block.mode == "write" and not _declared_checks(block, bundle)
            ]
            if missing:
                raise RunRefused(
                    "check",
                    "write blocks have no contract-declared Check: " + ", ".join(sorted(missing)),
                    ("check_missing",),
                )
        consistency = check_consistency(
            plan,
            contract,
            bundle,
            ontology,
            budget=self.budget,
            # ★ The capability inventory is the tool surface this deployment can
            #   actually serve; without it the check refuses to guess.
            available_capabilities=TOOL_NAMES,
            limits=self.limits,
            frozen_hash=ontology.content_hash(),
        )
        if not consistency.start_allowed:
            raise RunRefused("consist", "the plan and its bundle are not self-consistent", consistency.codes())

        # ★ `#44`: 第四道门 —— 判据命令必须能在**这个环境**里跑起来。跑不起来（解释器/包/
        #   `cd` 目标缺失）⇒ 具名拒 + **0 次模型调用**，而不是跑完整轮之后把它记成"判据太严"
        #   （`壳问题三连-首轮AB暴露-20261005.md` §2）。只查环境，不碰命令的输入文件。
        judge_problems = judge_environment_problems(
            bundle.hard + bundle.soft,
            # ★ Execution commands run with the **workspace** as cwd (that is where
            #   the deliverable is); preflight must judge the same directory.
            cwd=Path(self.workspace) if self.workspace is not None else Path.cwd(),
        )
        if judge_problems:
            detail = "; ".join(f"{code}: {problem}" for code, problem in judge_problems)
            raise RunRefused(
                "judge",
                f"a judge command cannot run in this environment -- {detail}",
                tuple(code for code, _problem in judge_problems),
            )

        # 3.5 ★★ 第五道门：预扫描 + 冻结清单。
        #   **在派块之前**，而且**只在壳里**跑：清单是判定的分母，分母不能由干活的那一方
        #   决定（块一参与，它就能按"我已经写了什么"反推一份短清单）。
        #   三道读数在这里落地：① 接地（每项都在材料里查得到）；
        #   ② 独立计数（另跑一遍从头数）；③ 冻住（落盘 + 摘要，事后改不了）。
        self._prefetch_checklists(contract, plan, snapshots)
        #: 冻住的清单文件登记进这一跑的"谁都不许写"清单（串行路径的 runtime 在这里补；
        #: 并发路径由 `_new_block_runtime` 补）。
        self.runtime.frozen_extra = self._checklist_paths()

        # 4. run the blocks.
        context = CheckContext(
            ontology=ontology,
            snapshots=snapshots,
            snapshot_bodies=self._snapshot_bodies(snapshots),
            frozen_files=self._frozen_files(snapshots),
            unmapped_fields=bundle.unmapped_fields,
            # ★ 字段声明里的 source{ref,locator} 由契约解析，在这里进判定上下文；
            #   判定器今天不读它（改语义不在本单元），但通道是接上的、可断言的。
            declared_field_sources=contract.declared_field_sources,
            now=self.now,
            limits=self.limits,
            custom_checks=self._custom_checks(),
            #: ★ 冻住的清单只在这里进判定器。空 = 这道题没声明 coverage（第五道门不跑）。
            checklists=dict(self.checklists),
        )
        self.runtime.context = context
        pieces: dict[str, Any] = {}
        #: ★★ 交接件：产物之外，把"上游写过哪些文件 + 它写给接手人的说明"也带下去。
        #: 键与 `pieces` 同源（交付物路径），所以下游按 `subtask.inputs` 找得到。
        handoffs: dict[str, dict[str, Any]] = {}
        piece_provenance: dict[str, tuple[Provenance, ...]] = {}
        candidates: dict[str, Candidate] = {}
        verdicts: dict[str, Verdict] = {}
        decisions: list[Convergence] = []
        #: 交付物路径 -> 负责产出它的块 id：输入缺失时要能追到"降级起点"。
        producer_of = {block.output: block.id for block in plan.subtasks}
        #: 交付物路径 -> 产出它的 commit（痕迹层）。下游的溯源基准就是它。
        commits: dict[str, str] = {}
        #: verify 块 -> 它写出的判定报告路径（进 RunResult，失败时就是 task 状态）。
        verify_reports: dict[str, str] = {}
        #: verify 块的裁决单独收：它们不是 worker 块，不能进 `verdicts` 的分母。
        verify_verdicts: dict[str, Verdict] = {}
        #: ★★ C6：块级读数。只有 `self.readings` 才写进报告；默认空 ⇒ 报告逐字不变。
        block_readings: dict[str, dict[str, Any]] = {}
        run_readings: dict[str, Any] = {"peak_concurrency": 1, "write_lock_waits": 0}
        #: ★★ C8.2：本跑被跳过的块（默认空 ⇒ 报告里不加 `skipped` 字段）。
        skipped_blocks: dict[str, bool] = {}
        if self.parallel <= 1:
            # ★ 默认路径：**逐字**沿用重构前的串行行为（不传新参数时一个字节都不变）。
            for subtask in plan.subtasks:
                # ★ 现场记录：块边界 + 耗时 + 退出原因（`block/start` / `block/end`）。
                block_start_seq = self._trace_block_start(subtask)
                block_started = time.monotonic()
                block_started_at = time.time()
                outcome = None
                try:
                    if subtask.mode == "verify":
                        # ★ verify 是流程节点，不是 worker：不 spawn、不发请求。
                        outcome = self._run_verify_block(
                            subtask,
                            plan=plan,
                            bundle=bundle,
                            context=context,
                            pieces=pieces,
                            candidates=candidates,
                            piece_provenance=piece_provenance,
                        )
                    else:
                        outcome = self._run_one(
                            subtask,
                            plan=plan,
                            bundle=bundle,
                            ontology=ontology,
                            snapshots=snapshots,
                            context=context,
                            pieces=pieces,
                            handoffs=handoffs,
                            piece_provenance=piece_provenance,
                            producers=producer_of,
                            runtime=self.runtime,
                            event_log=self.event_log,
                        )
                    self._merge(
                        outcome,
                        pieces=pieces,
                        handoffs=handoffs,
                        piece_provenance=piece_provenance,
                        candidates=candidates,
                        verdicts=verdicts,
                        commits=commits,
                    )
                    decisions.extend(outcome.decisions)
                    if subtask.mode == "verify":
                        verify_reports[subtask.id] = str(outcome.gate_detail.get("verify_report", ""))  # blame: whitelist — 报告路径只是展示
                        verify_verdicts[subtask.id] = outcome.verdict
                finally:
                    self._trace_block_end(
                        subtask, block_started, block_start_seq, outcome
                    )
                    if outcome is not None and outcome.skipped:
                        skipped_blocks[subtask.id] = True
                    if self.readings:
                        block_readings[subtask.id] = _readings_row(
                            started_at=block_started_at,
                            wall_s=time.monotonic() - block_started,
                            retries=outcome.retries if outcome is not None else 0,
                        )
        else:
            run_readings = self._run_parallel(
                plan=plan,
                bundle=bundle,
                ontology=ontology,
                snapshots=snapshots,
                context=context,
                pieces=pieces,
                handoffs=handoffs,
                piece_provenance=piece_provenance,
                producers=producer_of,
                candidates=candidates,
                verdicts=verdicts,
                commits=commits,
                decisions=decisions,
                verify_reports=verify_reports,
                verify_verdicts=verify_verdicts,
                readings=block_readings if self.readings else None,
                skipped=skipped_blocks,
            ) or run_readings

        # ★★ C4：审查层。**只出 finding、只写报告**：它不碰 verdicts / failed_blocks /
        #   assembly，所以 review=fail 与 assembly=passed 可以同时成立（两条独立读数）。
        #   默认关 ⇒ 一次调用都不发、一个文件都不写。
        if self.review:
            review_verdicts = self._run_review(contract=contract, plan=plan, candidates=candidates)
            for block_id, review_verdict in review_verdicts.items():
                if block_id in block_readings:
                    block_readings[block_id]["review_verdict"] = review_verdict

        # ★ `#63`: 装配关只拿 pieces —— 两个块的候选从来不会被放在一起，于是
        #   "两个权威源对同一实体给出不同值"这件事在架构上测不到。这里在块跑完之后
        #   把各块的候选按【实体键】对齐、按内核的三分法分类（口径不一致 / 真冲突），
        #   并把结果并进这一轮的分类里 —— 调用方（报告）照旧读同一个载荷。
        cross_block = compare_across(candidates.values(), context)
        if not cross_block.is_empty:
            self.event_log.record(
                kind="gate_check",
                task_id=self.document.contract.task_id,
                worker_id="runner",
                at=self.epoch(),
                ok=False,
                detail={
                    "conflicts": len(cross_block.conflicts),
                    "definition_mismatches": len(cross_block.definition_mismatches),
                    "concepts": sorted({c.concept_id for c in cross_block.conflicts}),
                },
            )
        convergence = self._aggregate(decisions, cross_block=cross_block)
        # ★ §形式主义⑦：分块器没算成本 ⇒ 按块数派生保守估算并记一条事件，不让
        #   "缺估算"把已经跑完的所有块作废；显式 ≤0 仍由 core 判死。
        if plan.costs is None:
            derived = derive_costs(plan)
            plan = replace(plan, costs=derived)
            self.event_log.record(
                kind="gate_check",
                task_id=contract.task_id,
                worker_id="runner",
                at=self.epoch(),
                ok=True,
                detail={
                    "gate": "cost_defaulted",
                    "blocks": len(plan.subtasks),
                    "merge": derived.merge,
                    "execute": derived.execute,
                },
            )
        assembly = check_assembly(
            plan,
            contract,
            bundle,
            pieces,
            context,
            provenance=tuple(p for candidate in candidates.values() for p in candidate.provenance),
            snapshots=snapshots,
            limits=self.limits,
            blocks=self._block_specs(plan) if self.worker_pool is not None else None,
            workers=self.worker_pool,
        )

        # ★ verify 块没有候选（它不派 worker）⇒ 块覆盖率的分母只算 worker 块。
        worker_blocks = sum(1 for block in plan.subtasks if block.mode != "verify")
        all_verdicts = {**verdicts, **verify_verdicts}
        outcome = AssemblyOutcome(
            passed=assembly.passed and all(v.ok for v in all_verdicts.values()),
            failed_blocks=tuple(sorted({block for block, verdict in all_verdicts.items() if not verdict.ok})),
            coverage={"blocks": f"{len(candidates)}/{worker_blocks}", "pieces": str(len(pieces))},
        )
        attribution, actions = self._attribute(outcome)
        metrics = self._metrics()

        self.exit_reason = (
            "passed"
            if outcome.passed
            else ("declined" if verdicts and all(v.failed == ("declined",) for v in verdicts.values()) else "failed")
        )
        reports = None
        if self.report_dir is not None:
            reports = build_reports(
                contract=contract,
                plan=plan,
                recon=recon,
                ontology=ontology,
                bundle=bundle,
                convergence=convergence,
                outcome=outcome,
                verdicts=verdicts,
                candidates=candidates,
                snapshots=snapshots,
                provenances=tuple(p for candidate in candidates.values() for p in candidate.provenance),
                fetch_failures=self.fetch_failures,
                metrics=metrics,
                attribution=self._attribution_view(attribution, actions),
                blocks=self._block_rows(plan) if self.worker_pool is not None else (),
                capability_matching=self._matching_view(assembly),
                exit_reason=self.exit_reason,
                readings=(
                    {"blocks": block_readings, "run": run_readings}
                    if self.readings
                    else None
                ),
                skipped_blocks=tuple(skipped_blocks),
            )
            reports.write(self.report_dir)

        return RunResult(
            task_id=contract.task_id,
            ontology=ontology,
            plan=plan,
            bundle=bundle,
            recon=recon,
            snapshots=snapshots,
            candidates=candidates,
            verdicts=verdicts,
            convergence=convergence,
            assembly=assembly,
            split_report=split_report,
            consistency=consistency,
            ontology_codes=ontology_codes,
            attribution=attribution,
            attribution_actions=actions,
            metrics=metrics,
            outcome=outcome,
            exit_reason=self.exit_reason,
            fetch_failures=dict(self.fetch_failures),
            checklists=dict(self.checklists),
            verify_reports=dict(verify_reports),
            reports=reports,
        )

    # -- bounded reflection (C5) ------------------------------------------- #

    def _run_block_with_reflection(
        self,
        subtask: Subtask,
        *,
        bundle: ConstraintBundle,
        ontology: Ontology,
        toolset: Any,
        runtime: BlockRuntime,
        dag_subtasks: tuple[Subtask, ...],
        attempts: list[Attempt] | None = None,  # blame: whitelist — C7 只在开关打开时收集
    ) -> tuple[Candidate, Subtask, int, str]:
        """Run one block, reflecting at most ``min(reflect, 2)`` times on failure.

        A reflection re-runs the block with a preamble built from the rejection,
        this block's diff, and the previous failure signature. The loop stops
        immediately when the signature does not change -- retrying the same
        failure in the same place is the thing this bound exists to prevent.
        """
        reflections = 0
        last_signature = ""
        while True:
            try:
                candidate = runtime.run(
                    subtask,
                    bundle,
                    ontology,
                    toolset,
                    self.budget,
                    dag_subtasks=dag_subtasks,
                )
                if attempts is not None:
                    attempts.append(
                        Attempt(
                            index=len(attempts),
                            passed=_passed_checks(bundle, runtime),
                            total=len(bundle.hard),
                        )
                    )
                return candidate, subtask, reflections, last_signature
            except BlockDeclined:
                # ★ 拒答是第三种合法出口，不是失败：C5 不反思它。
                raise
            except BlockRuntimeError as retryable:
                if attempts is not None:
                    attempts.append(
                        Attempt(
                            index=len(attempts),
                            passed=_passed_checks(bundle, runtime),
                            total=len(bundle.hard),
                        )
                    )
                signature = self._failure_signature(retryable, runtime=runtime)
                limit = max(0, min(self.reflect, 2))
                if reflections >= limit or signature == last_signature:
                    raise
                last_signature = signature
                reflections += 1
                subtask = replace(
                    subtask,
                    write_instruction=self._reflection_instruction(
                        retryable, signature, runtime=runtime
                    ),
                )

    def _failure_signature(self, failure: BlockRuntimeError, *, runtime: BlockRuntime) -> str:
        """The stable "same code + same place" signature used to stop retries."""
        verdict = getattr(getattr(runtime, "last_judge", None), "last_verdict", None)
        if verdict is not None and verdict.failed:
            facts = "|".join(
                f"{constraint}: {verdict.evidence.get(constraint, '')}"  # blame: whitelist — 只做签名文本
                for constraint in verdict.failed
            )
            return f"{failure.exit_reason}|{facts}"
        return f"{failure.exit_reason}|{'|'.join(failure.errors)}"

    def _reflection_instruction(
        self,
        failure: BlockRuntimeError,
        signature: str,
        *,
        runtime: BlockRuntime,
    ) -> str:
        """The three-line preamble plus the rejection and the block's diff."""
        verdict = getattr(getattr(runtime, "last_judge", None), "last_verdict", None)
        rejected = ""
        if verdict is not None and verdict.failed:
            rejected = "\n".join(
                f"- {constraint}: {verdict.evidence.get(constraint, '')}"  # blame: whitelist — 只进反思前言
                for constraint in verdict.failed
            )
        details = rejected or "\n".join(f"- {error}" for error in failure.errors) or str(failure)
        diff = self._reflection_diff()
        return (
            "你的上一轮被拒了。在答案里先用三行写清楚：\n"
            "① 失败在哪（引用具体的 file:line 或断言 id）\n"
            "② 我打算改什么\n"
            "③ 为什么这次会过\n"
            f"【失败签名】{signature}\n"
            f"【原始拒绝】{failure.exit_reason}: {details}\n"
            "【本块 diff】\n"
            f"{diff or '（没有可读的 diff）'}"
        )

    def _reflection_diff(self) -> str:
        """This workspace's current diff, for the reflection preamble (never raises)."""
        if self.workspace is None:
            return ""
        try:
            completed = subprocess.run(
                ["git", "-C", str(self.workspace), "diff", "--"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        return completed.stdout.strip()[:8000]

    def _write_keep(self, block_id: str, decision: Any) -> None:
        """Append this block's floor decision to ``<report_dir>/keep.txt``.

        The decision is evidence, not judgment: a failure to write it must not
        take the block down (same discipline as the trace mirror).
        """
        if self.report_dir is None:
            return
        try:
            path = Path(self.report_dir) / "keep.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as stream:
                stream.write(render_keep(block_id, decision))
        except OSError:
            return

    # -- one block -> one outcome -> serial merge --------------------------- #

    def _run_one(
        self,
        subtask: Subtask,
        *,
        plan: SplitPlan,
        bundle: ConstraintBundle,
        ontology: Ontology,
        snapshots: Mapping[str, Snapshot],
        context: CheckContext,
        pieces: Mapping[str, Any],
        handoffs: Mapping[str, Mapping[str, Any]],
        piece_provenance: Mapping[str, tuple[Provenance, ...]],
        producers: Mapping[str, str],
        runtime: BlockRuntime,
        event_log: EventLog,
    ) -> _BlockOutcome:
        """Run **one** block and return everything it produced (no shared writes).

        ★ 纯重构（第一步）的界面：这里不写 ``self.<可变字段>``，也不碰
        ``pieces`` / ``handoffs`` / ``verdicts`` / ``commits`` / ``runtime.traces``。
        读的输入全是调用方传进来的**快照**；写入共享状态的动作全部在 ``_merge``
        里由调用方**串行**做。这样第二步的调度器可以安全地并发跑多个 ``_run_one``。
        """
        #: ★★ 第五道门：把这一块的覆盖义务织进它的 brief。只读 `self.checklists`
        #: （在 `run()` 里已经定稿并冻住），所以并发安全；没有清单的块拿到空串，
        #: `produce.py` 因此**一个字节都不加**（既有任务逐字不变）。
        # ★ 网关会话隔离（CU-GW-11）：粒度是【块】。并发时每个线程各自设一次，
        #   同一个块的多轮调用共用同一个值 —— 增量续用，跨块不串味。
        set_session(f"{self.document.contract.task_id}:{subtask.id}")
        obligation = self._coverage_instruction(subtask)
        if obligation:
            subtask = replace(subtask, coverage_instruction=obligation)
        # ★★ C8：Check 先定。把契约声明的验收证明织进 system 块后缀；写块若目标
        #   已经为真（文件在 + 断言过）就跳过 —— 文件在但断言不过则**不跳**。
        #   默认关 ⇒ 这一段一次都不跑，`subtask` 逐字不变。
        if self.check_first:
            checks = _declared_checks(subtask, bundle)
            instruction = _render_check_instruction(checks)
            if instruction:
                base = subtask.write_instruction.strip()
                subtask = replace(
                    subtask,
                    write_instruction=(base + "\n\n" + instruction) if base else instruction,
                )
            if subtask.mode == "write":
                ready = self._target_ready(
                    subtask, checks, context, runtime=runtime, event_log=event_log
                )
                if ready is not None:
                    return ready
        #: ★★ 输入缺失**不再短路**（旧前置门：一件没到就 0 次调用、记 inputs_unavailable）。
        #:   实测代价（13f，8 块）：T-01 的答案信封不合法 ⇒ T-02..T-08 **全部**停工，
        #:   八个块实际只跑过 1 个。第一道工序填错工单，后面七道陪葬。
        #:   新约束：**照样开工，但不许编** —— 缺哪几份、谁答应的，作为已知事实带进
        #:   这一块的 brief（`produce.py::_input_gaps`）与证据（下面的 `input_gaps`）；
        #:   它自己的成败由它自己的产物决定，不再因上游失败被判死。
        gaps = self._input_gaps(subtask, pieces, producers)
        available = [name for name in subtask.inputs if name in pieces]
        if subtask.inputs and not available:
            all_inputs_missing = True
        else:
            all_inputs_missing = False
        gap_note = self._gap_note(gaps, all_inputs_missing=all_inputs_missing)
        inherited = tuple(
            sorted({p.snapshot_ref for name in subtask.inputs for p in piece_provenance.get(name, ())})
        )
        toolset = self._toolset(
            plan, subtask, bundle, ontology, snapshots, pieces, piece_provenance, inherited, context,
            handoffs,
        )
        reflections = 0
        floor_attempts: list[Attempt] = []
        try:
            candidate, subtask, reflections, _last_signature = self._run_block_with_reflection(
                subtask,
                bundle=bundle,
                ontology=ontology,
                toolset=toolset,
                runtime=runtime,
                dag_subtasks=tuple(plan.subtasks),
                attempts=floor_attempts if self.floor else None,
            )
        except BlockDeclined as declined:
            declined_detail: dict[str, Any] = {"exit": declined.exit_reason, "declined": True}
            declined_evidence: dict[str, str] = {"exit": declined.exit_reason}
            if gaps:
                declined_detail["input_gaps"] = self._gap_event(gaps)
                declined_evidence["input_gaps"] = gap_note
            # ★★ 判定失败 ≠ 产物不存在：它可能只是信封没封好，活早就干完了。
            artifact = self._disk_artifact(subtask)
            # ★ 记理由（★ 只加记录，判定一个字不动）：declined 也是"没通过"，
            #   原来"产物在盘上"这条路径写空串 —— 与 failed 一边修好、一边留空
            #   是同一种"归不了因"。具名拒的 code 就是它的 exit_reason。
            commit_summary = f"declined: {declined.exit_reason}"
            if artifact is not None:
                declined_evidence["artifact_on_disk"] = subtask.output
                declined_detail["artifact_on_disk"] = subtask.output
                handoff_base = self._disk_handoff(subtask, "declined", runtime)
            else:
                handoff_base = None
            return _BlockOutcome(
                subtask=subtask,
                status="declined",
                retries=reflections,
                verdict=Verdict(ok=False, failed=("declined",), evidence=declined_evidence),
                candidate=None,
                decisions=(),
                piece=artifact,
                provenance=None,
                handoff_base=handoff_base,
                trace_paths=(subtask.output,),
                commit_verdict="declined",
                commit_summary=commit_summary,
                runtime=runtime,
                event_log=event_log,
                gate_ok=False,
                gate_detail=declined_detail,
            )
        except BlockRuntimeError as failed:
            # ★ §7⑫: a withheld candidate was rejected by the *judge*, and the
            #   judge still holds which constraints did it -- that is the
            #   declaration, recorded here on the real event stream.
            failure_evidence = self._failure_evidence(failed, runtime=runtime)
            failure_detail: dict[str, Any] = {"exit": failed.exit_reason}
            if failure_evidence.get("rejected_by"):
                failure_detail["constraint_rejected"] = True
            if failure_evidence.get("cause"):
                failure_detail["cause"] = failure_evidence["cause"]
            if gaps:
                # ★ 降级起点不能丢：这一块是在"缺输入"的前提下失败/成功的，报告要能追到。
                failure_detail["input_gaps"] = self._gap_event(gaps)
                failure_evidence["input_gaps"] = gap_note
            # ★★ 判定失败 ≠ 产物不存在（见 `_publish_disk_artifact`）：产物照样给下游，
            #   但 `verdicts` 仍是 ok=False —— 两件事独立，绝不因为它在盘上就改成通过。
            artifact = self._disk_artifact(subtask)
            # ★ 失败理由进 commit（★ 只加记录，判定一个字不动）：原来"产物在盘上"
            #   这条路径写的是空串 —— 而它恰恰是最需要理由的一类失败（活干完了、
            #   只是信封没封好）。空 summary 让下一个读的人学不到、也归不了因。
            commit_summary = self._failed_commit_summary(failed.exit_reason, failure_evidence)
            if artifact is not None:
                failure_evidence["artifact_on_disk"] = subtask.output
                failure_detail["artifact_on_disk"] = subtask.output
                handoff_base = self._disk_handoff(subtask, "failed", runtime)
            else:
                # ★ 盘上没有产物，但这个块**跑过** —— 照样留一个 commit（规格 §2 第1层）。
                handoff_base = None
            return _BlockOutcome(
                subtask=subtask,
                status="failed",
                retries=reflections,
                verdict=Verdict(
                    ok=False,
                    failed=("runtime",),
                    evidence=failure_evidence,
                    cause=failure_evidence.get("cause", ""),
                ),
                candidate=None,
                decisions=(),
                piece=artifact,
                provenance=None,
                handoff_base=handoff_base,
                trace_paths=(subtask.output,),
                commit_verdict="failed",
                commit_summary=commit_summary,
                runtime=runtime,
                event_log=event_log,
                gate_ok=False,
                gate_detail=failure_detail,
            )
        judge = runtime.last_judge
        verdict = judge.last_verdict if judge is not None and judge.last_verdict is not None else judge.admit(candidate)
        if self.floor and floor_attempts:
            # ★ C7：候选按「过了哪些断言」比较；换写法但不增断言 ⇒ 记 drop。
            self._write_keep(subtask.id, select(floor_attempts))
        # ★ §形式主义-2：写区外的旁文件不再连坐；但"忽略了哪几个"必须进报告（不静默）。
        ignored = tuple(getattr(runtime, "last_ignored", ()) or ())
        if ignored:
            verdict = replace(
                verdict,
                evidence={
                    **verdict.evidence,
                    "artifact_ignored": f"已忽略 {len(ignored)} 个写区外文件：{', '.join(ignored)}",
                },
            )
        if gaps:
            # ★★ 它自己的产物决定了成败，但"这一条是从缺输入那一步开始降级的"必须留下痕迹 ——
            #   否则报告看起来一切正常（`exit` 里没有门了，`input_gaps` 就是那条痕迹）。
            verdict = replace(verdict, evidence={**verdict.evidence, "input_gaps": gap_note})
        # ★★ 改动 A ③：**契约声明的**对账关系（`content_checks.invariants`）重算一遍。
        #   判据来自声明，不硬编码（"权重和=1"这种规则必须由契约写出来）。
        #   ★ 分档：不一致 ⇒ **块级拒收**（verdict 记 failed + 具名理由），
        #   **绝不升格**成整跑失败；产物照旧进 pieces（既有"失败≠不存在"的规矩）。
        content_failures, content_notices = self._content_judgements(
            subtask, candidate.artifact(subtask.output), pieces, handoffs, event_log=event_log
        )
        if content_failures:
            verdict = replace(
                verdict,
                ok=False,
                failed=(*verdict.failed, *(one["who"] for one in content_failures)),
                evidence={
                    **verdict.evidence,
                    **{str(one["who"]): f"{one['violated']} (expected: {one['expected']}; got: {one['got']})" for one in content_failures},
                },
            )
        if content_notices:
            # ★ 第 0 档：**只记录不拒**（截短判据跑够一轮再谈升档）。
            verdict = replace(
                verdict,
                evidence={**verdict.evidence, "content_notices": [dict(one) for one in content_notices]},
            )
        artifact = candidate.artifact(subtask.output)
        # ★★ 痕迹层：这个块跑完 = 一个 commit（作者 = 块 id，信息 = summary + verdict +
        #   它用的输入）。判定失败也提交 —— 「产物在不在」与「谁通过了」是两件事。
        trace_paths = tuple(
            sorted({str(name) for name in candidate.files} | ({subtask.output} if artifact is not None else set()))
        )
        handoff_base: dict[str, Any] | None = None
        if artifact is not None:
            # ★★ 交接件（`#66`）：产物之外，把上游**写过哪些文件**（客观，来自
            #   `candidate.files`）与**它写给接手人的说明**（自述，标注未判定）一起带上。
            #   ★ `producer_commit` 要到 `_merge` 提交后才知道，这里先不放。
            handoff_base = {
                "from": subtask.id,
                "files": sorted(str(name) for name in candidate.files),
                "note": candidate.summary,
                "producer_verdict": "ok" if verdict.ok else "failed",
                # ★ 规格 ②：下游要知道拿到的东西是不是【照着判分器做的】。
                **self._cleanliness(runtime),
            }
        # ★ §7⑫: this verdict comes from the judge, so its ``failed`` names the
        #   constraints that rejected the block -- the judge is the party that
        #   declares it. Written here (not inferred downstream) so attribution
        #   reads a declaration in a *real* run, not only in a hand-made trace.
        gate_detail: dict[str, Any] = {"failed": list(verdict.failed)}
        if gaps:
            gate_detail["input_gaps"] = self._gap_event(gaps)
        if not verdict.ok:
            gate_detail["constraint_rejected"] = True
            if verdict.cause:
                # ★ `#44`: 检查器一致声明的原因（目前只有"判据命令自己没跑起来" ⇒ tool）
                #   原文照录 —— 归因层读声明，不去猜字符串。
                gate_detail["cause"] = verdict.cause
        # ★ 失败理由进 commit（★ 只加记录，判定一个字不动）：模型自己写的 summary
        #   保留；判失败时，把**判据 id + 判据自己那句话**也记进去 —— 空字符串
        #   让下一个读的人学不到东西，也归不了因。
        commit_summary = candidate.summary
        if not verdict.ok:
            reason = self._verdict_commit_summary(verdict)
            commit_summary = f"{reason}\n{commit_summary}" if commit_summary.strip() else reason
        return _BlockOutcome(
            subtask=subtask,
            status="ok",
            retries=reflections,
            verdict=verdict,
            candidate=candidate,
            # ★ judged against this block's slice, not the whole plan's bundle
            decisions=(converge(block_bundle(bundle, subtask, ontology), (candidate,), context),),
            piece=artifact,
            provenance=candidate.provenance,
            handoff_base=handoff_base,
            trace_paths=trace_paths,
            commit_verdict="ok" if verdict.ok else "failed",
            commit_summary=commit_summary,
            runtime=runtime,
            event_log=event_log,
            gate_ok=verdict.ok,
            gate_detail=gate_detail,
        )

    def _merge(
        self,
        outcome: _BlockOutcome,
        *,
        pieces: dict[str, Any],
        handoffs: dict[str, dict[str, Any]],
        piece_provenance: dict[str, tuple[Provenance, ...]],
        candidates: dict[str, Candidate],
        verdicts: dict[str, Verdict],
        commits: dict[str, str],
    ) -> None:
        """Serialise one block outcome into the shared run state (main thread only).

        ★ 这是**唯一**写入跑测级共享状态的地方：块级并发时，worker 只负责算出
        ``_BlockOutcome``，所有 dict 写入与事件落流都回到主线程按同一份代码串行做 ——
        于是"并发跑的判定结果"与串行跑到这里走的是同一条路。
        """
        subtask = outcome.subtask
        if outcome.candidate is not None:
            candidates[subtask.id] = outcome.candidate
        if outcome.provenance is not None:
            piece_provenance[subtask.output] = outcome.provenance
        # ★ verify 不是 worker 块：它的裁决不进 `verdicts`（那是"块通过率"的分母），
        #   失败经由 `_run_verify_block` 的调用方记进 `verify_verdicts` 与
        #   `AssemblyOutcome.failed_blocks` —— 这样既有验收口径的分母不被新节点污染。
        if subtask.mode != "verify":
            verdicts[subtask.id] = outcome.verdict
        if outcome.piece is not None:
            pieces[subtask.output] = outcome.piece
        record = self._commit_block(
            subtask,
            verdict=outcome.commit_verdict,
            paths=outcome.trace_paths,
            summary=outcome.commit_summary,
            commits=commits,
            runtime=outcome.runtime,
            event_log=outcome.event_log,
        )
        if outcome.piece is not None and record is not None:
            # ★ 输出路径 -> 产出它的 commit：下游按它溯源（即使这份产物是行数据、
            #   磁盘上没有对应文件——"哪个块、什么时候产出的"仍然有确定答案）。
            commits[subtask.output] = record.commit
        if outcome.piece is not None and outcome.handoff_base is not None:
            # ★ `producer_commit` 在这里补上（`_run_one` 还不知道 commit）。
            handoffs[subtask.output] = {
                **outcome.handoff_base,
                "producer_commit": record.commit if record is not None else "",
            }
        self._note_gate(subtask, outcome.gate_ok, outcome.gate_detail, event_log=outcome.event_log)

    # -- code review: a model layer that never enters the reward (C4) ------- #

    def _run_review(
        self,
        *,
        contract: TaskContract,
        plan: SplitPlan,
        candidates: Mapping[str, Candidate],
    ) -> dict[str, str]:
        """Ask the model for findings per write block and write review-<id>.json.

        The return value is recorded in the report (C6 ``review_verdict``); it is
        never merged into a block verdict, so it cannot change the reward.
        """
        verdicts: dict[str, str] = {}
        for block in plan.subtasks:
            if block.mode == "verify":
                continue
            candidate = candidates.get(block.id)
            if candidate is None:
                continue
            artifact = candidate.artifact(block.output)
            if artifact is not None and artifact.text:
                body = artifact.text
            elif artifact is not None:
                body = json.dumps(
                    {"rows": [dict(row) for row in artifact.rows], "columns": list(artifact.columns)},
                    ensure_ascii=False,
                    default=str,
                )
            else:
                body = ""
            request = {
                "goal": contract.goal,
                "deliverable": block.output,
                "answer": body[:6000],
                "workspace_diff": self._reflection_diff()[:6000],
                "shape": {
                    "verdict": "pass|concern|fail",
                    "findings": [
                        {"severity": "high", "file": "", "line": 0, "claim": "", "evidence": ""}
                    ],
                },
            }
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are reviewing a produced artifact for semantic errors the deterministic "
                        "checks cannot see. Return ONLY JSON: {\"verdict\": \"pass|concern|fail\", "
                        "\"findings\": [{\"severity\", \"file\", \"line\", \"claim\", \"evidence\"}]}. "
                        "You do not decide acceptance."
                    ),
                },
                {"role": "user", "content": json.dumps(request, ensure_ascii=False)},
            ]
            verdict = "concern"
            findings: list[Any] = []
            try:
                response = self.runtime.client.complete(messages, [], min(2048, self.budget.max_output))
                document = json.loads(str(getattr(response, "text", "") or ""))
                value = str(document.get("verdict") or "concern")
                verdict = value if value in {"pass", "concern", "fail"} else "concern"
                raw_findings = document.get("findings")
                findings = list(raw_findings) if isinstance(raw_findings, list) else []
            except Exception as exc:  # noqa: BLE001 - review must never take the run down
                findings = [
                    {
                        "severity": "high",
                        "file": "",
                        "line": 0,
                        "claim": f"review output was not usable: {type(exc).__name__}",
                        "evidence": "",
                    }
                ]
            report = {"verdict": verdict, "findings": findings}
            self._write_review(block.id, report)
            verdicts[block.id] = verdict
            self.event_log.record(
                kind="gate_check",
                task_id=contract.task_id,
                worker_id=block.id,
                at=self.epoch(),
                ok=verdict != "fail",
                detail={"gate": "review", "verdict": verdict, "findings": len(findings)},
            )
        return verdicts

    def _write_review(self, block_id: str, report: Mapping[str, Any]) -> None:
        """Write ``verify/review-<block>.json``; a write failure is not a run failure."""
        try:
            if self.workspace is not None:
                path = Path(self.workspace) / "verify" / f"review-{block_id}.json"
            elif self.report_dir is not None:
                path = Path(self.report_dir) / "verify" / f"review-{block_id}.json"
            else:
                return
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            return

    # -- verify blocks: deterministic, zero-request flow nodes --------------- #

    def _run_verify_block(
        self,
        subtask: Subtask,
        *,
        plan: SplitPlan,
        bundle: ConstraintBundle,
        context: CheckContext,
        pieces: Mapping[str, Any],
        candidates: Mapping[str, Candidate] | None = None,  # blame: fail-closed — 缺候选 ⇒ 用盘上产物 + 溯源兜底
        piece_provenance: Mapping[str, tuple[Provenance, ...]] | None = None,  # blame: fail-closed — 缺溯源 ⇒ provenance 检查判红
    ) -> _BlockOutcome:
        """Run one verify block: assertions only, then write the fixed-schema report.

        ★★ 规格的硬约束：**0 次模型请求**。这里不调 ``runtime.run``，并且把
        ``runtime.client`` 临时包一层计数代理 —— 任何路径（包括将来某个检查器）
        真走到模型，计数就不为 0，函数在写报告之前抛断言，而不是把"验过了"写进状态。
        ★ 它不改交付物：只读 ``pieces``、只往 ``verify/<id>.json`` 写报告。
        """
        by_id = {block.id: block for block in plan.subtasks}
        verified = [by_id[name] for name in subtask.verifies if name in by_id]
        # ★ 优先用被验块**自己的候选**：它带着逐行 provenance / claims / 口径版本，
        #   否则 `provenance` 这类检查会对着一个"有产物没出处"的壳判红（误伤）。
        #   块失败、只剩盘上产物时（candidates 里没有），退回 pieces + 该块溯源。
        source_candidate = (candidates or {}).get(verified[0].id) if verified else None
        if source_candidate is not None:
            candidate = source_candidate
        else:
            artifacts = tuple(pieces[block.output] for block in verified if block.output in pieces)
            provenance = tuple(
                point
                for block in verified
                for point in (piece_provenance or {}).get(block.output, ())  # blame: fail-closed — 缺溯源 ⇒ provenance 检查会判红，不静默通过
            )
            candidate = Candidate(
                subtask_id=verified[0].id if verified else subtask.id,
                source_id=self.document.contract.task_id,
                artifacts=artifacts,
                provenance=provenance,
            )
        constraints = {constraint.id: constraint for constraint in bundle.hard}
        entries: list[dict[str, Any]] = []
        failed: list[str] = []
        evidence: dict[str, str] = {}
        guard = _CountingClient(self.runtime.client)
        original = self.runtime.client
        self.runtime.client = guard
        try:
            # ★ 先验"产物在不在"：契约的断言可能只跑外部命令（`execution`），
            #   产物丢了它照样能绿 —— 那会产出 `ok:true` 而块根本没交东西。
            for block in verified:
                present = candidate.artifact(block.output) is not None or block.output in pieces
                if not present:
                    ref = f"{block.output}:artifact"
                    detail = f"[{ref}] verified artifact {block.output!r} is missing from the candidate and from the pieces"
                    entries.append({"id": ref, "kind": "presence", "ok": False, "detail": detail})
                    failed.append(ref)
                    evidence[ref] = detail
            for ref in subtask.check_refs:
                constraint = constraints.get(ref)
                if constraint is None:
                    # fail-closed: a reference that resolves to nothing is a failure,
                    # never a silent pass.
                    detail = f"[{ref}] constraint {ref!r} is not in bundle.hard"
                    entries.append({"id": ref, "kind": "", "ok": False, "detail": detail})
                    failed.append(ref)
                    evidence[ref] = detail
                    continue
                outcome = check_kind(constraint, candidate, context)
                facts = "; ".join(outcome.facts) if outcome.facts else (
                    "ok" if outcome.ok else "check reported a failure without facts"
                )
                # ★ 可定位：断言 id + 期望 vs 实际（facts 由检查器给出这两样）。
                detail = f"[{constraint.id}] {facts}"
                entries.append({"id": constraint.id, "kind": constraint.kind, "ok": outcome.ok, "detail": detail})
                if not outcome.ok:
                    failed.append(constraint.id)
                    evidence[constraint.id] = detail
        finally:
            self.runtime.client = original
        if guard.calls:
            raise AssertionError(
                f"verify block {subtask.id!r} must issue 0 model requests, but {guard.calls} were observed"
            )
        # ★ 现场记录：verify 块的**每条断言**（id / ok / 它自己的话）。
        if self.trace is not None:
            for entry in entries:
                documented = str(entry.get("detail") or "")
                self.trace.emit(
                    VERIFY_REPORT,
                    {
                        "assertion_id": str(entry.get("id") or ""),
                        "kind": str(entry.get("kind") or ""),
                        "ok": bool(entry.get("ok")),
                        "detail": documented[:20_000],
                        "detail_chars": len(documented),
                    },
                    block_id=subtask.id,
                )
        try:
            report_path = write_verify_report(
                self._verify_report_target(subtask),
                block=subtask.id,
                verifies=subtask.verifies,
                checks=entries,
            )
        except OSError as exc:
            # ★ 报告写不出去是**可见失败**，不是整跑崩溃：落一条具名证据，
            #   verdict 判红（拿不到报告 = 这一块没有可复核的判定）。
            report_path = None
            failed.append("verify-report")
            evidence["verify-report"] = f"[verify-report] could not write {subtask.output!r}: {type(exc).__name__}: {exc}"
        # ★ 报告**不进 pieces**：它是判定材料，不是被装配的产物（规格 §2 固定
        #   "不算交付物"）。写盘 + 路径进 task 状态就够了。
        ok = not failed
        detail = {
            "verify_report": str(report_path) if report_path is not None else "",
            "verifies": list(subtask.verifies),
            "failed": list(failed),
            "failed_count": len(failed),
        }
        return _BlockOutcome(
            subtask=subtask,
            status="ok" if ok else "failed",
            verdict=Verdict(ok=ok, failed=tuple(failed), evidence=evidence),
            candidate=None,
            decisions=(),
            piece=None,
            provenance=None,
            handoff_base=None,
            trace_paths=(subtask.output,),
            commit_verdict="ok" if ok else "failed",
            commit_summary=("verify ok" if ok else "verify failed: " + ", ".join(failed)),
            runtime=self.runtime,
            event_log=self.event_log,
            gate_ok=ok,
            gate_detail=detail,
        )

    def _verify_report_target(self, subtask: Subtask) -> Path:
        """Where the report lands: workspace-relative when there is a workspace."""
        relative = subtask.output
        if self.workspace is not None:
            return Path(self.workspace) / relative
        if self.report_dir is not None:
            return Path(self.report_dir) / relative
        return Path(relative)

    # -- concurrent block execution (opt-in; default stays serial) ---------- #

    def _run_parallel(
        self,
        *,
        plan: SplitPlan,
        bundle: ConstraintBundle,
        ontology: Ontology,
        snapshots: Mapping[str, Snapshot],
        context: CheckContext,
        pieces: dict[str, Any],
        handoffs: dict[str, dict[str, Any]],
        piece_provenance: dict[str, tuple[Provenance, ...]],
        producers: Mapping[str, str],
        candidates: dict[str, Candidate],
        verdicts: dict[str, Verdict],
        commits: dict[str, str],
        decisions: list[Convergence],
        verify_reports: dict[str, str] | None = None,  # blame: whitelist — 只为把报告路径带回 run()
        verify_verdicts: dict[str, Verdict] | None = None,  # blame: whitelist — 同上，只做记账
        readings: dict[str, dict[str, Any]] | None = None,  # blame: whitelist — C6 块级读数，不参与判定
        skipped: dict[str, bool] | None = None,  # blame: whitelist — C8 跳过的块，不参与判定
    ) -> dict[str, Any]:
        """Run blocks concurrently, but keep every shared write on the main thread.

        ★ 调度规则（三条，硬约束）：
          ① **依赖**：一个块的全部 ``inputs`` 的产出者都**跑完**才可开始。
             产出者没交出产物也算跑完 —— 串行时下游照样开工（见 ``_run_one`` 的输入缺失处理），
             这里必须一致，否则并发会"多跑"或"少跑"块。
          ② **写区互斥**：正在跑的块占着的 `partition`（非 ``None``），另一个同名块不得同时跑。
          ③ **并发上限** = ``self.parallel``。
        ★ 主线程只做：发车、收车、``_merge``；worker 里只有一个只读快照，不碰共享可变状态。
        ★ 归并顺序 **按 `plan.subtasks` 的原始顺序**（不是完成顺序）：``decisions`` 与事件流
          只有这样才可能与串行逐字一致。
        """
        factory = self.runtime_factory
        if factory is None:
            raise ValueError(
                "parallel >= 2 requires runtime_factory: each block needs its own "
                "BlockRuntime (traces / last_judge / gate are per-instance state)"
            )
        # ★★ C2：工作区并发不再是整条拒。写者由下面的**工作区单写者锁**约束：
        #   同一时刻只允许一个 write 块在跑；读块不受限。两个 write 同时就绪 ⇒
        #   具名拒 `workspace_write_lock`，不许"碰巧没撞"。
        order = [block.id for block in plan.subtasks]
        main_traces = self.runtime.traces
        unstarted = list(plan.subtasks)
        finished: set[str] = set()
        running: dict[Future[_BlockOutcome], tuple[Subtask, BlockRuntime, float, float]] = {}
        outcomes: dict[str, _BlockOutcome] = {}
        workers = max(1, min(self.parallel, len(plan.subtasks))) if plan.subtasks else 1
        reports = verify_reports if verify_reports is not None else {}
        verify_marks = verify_verdicts if verify_verdicts is not None else {}
        #: ★★ C6：run 级读数。`peak_concurrency` 是**实测**同时在跑的块数（不是配置值）；
        #: `write_lock_waits` 要等 C2 的 workspace 单写者锁落地才有非零值，今天恒 0。
        peak_concurrency = 0
        write_lock_waits = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while unstarted or running:
                # ★ verify 块在**主线程**跑：它是流程节点，不 spawn worker、不占并发槽、
                #   不发模型请求；前置条件与普通块同一条（被验块的产出者已跑完）。
                while True:
                    ready_verify = next(
                        (
                            block
                            for block in unstarted
                            if block.mode == "verify"
                            and self._inputs_ready(block, pieces, finished, producers)
                        ),
                        None,
                    )
                    if ready_verify is None:
                        break
                    unstarted.remove(ready_verify)
                    verify_started_at = time.time()
                    verify_started = time.monotonic()
                    outcome = self._run_verify_block(
                        ready_verify,
                        plan=plan,
                        bundle=bundle,
                        context=context,
                        pieces=pieces,
                        candidates=candidates,
                        piece_provenance=piece_provenance,
                    )
                    outcomes[ready_verify.id] = outcome
                    self._merge(
                        outcome,
                        pieces=pieces,
                        handoffs=handoffs,
                        piece_provenance=piece_provenance,
                        candidates=candidates,
                        verdicts=verdicts,
                        commits=commits,
                    )
                    finished.add(ready_verify.id)
                    reports[ready_verify.id] = str(outcome.gate_detail.get("verify_report", ""))  # blame: whitelist — 报告路径只是展示
                    verify_marks[ready_verify.id] = outcome.verdict
                    if readings is not None:
                        readings[ready_verify.id] = _readings_row(
                            started_at=verify_started_at,
                            wall_s=time.monotonic() - verify_started,
                        )
                while unstarted and len(running) < self.parallel:
                    busy = {
                        block.partition
                        for block, _runtime, _started, _started_at in running.values()
                        if block.partition is not None
                    }
                    write_active = any(
                        block.mode == "write"
                        for block, _runtime, _started, _started_at in running.values()
                    )
                    ready = None
                    for block in unstarted:
                        if block.mode == "verify":
                            continue
                        if not self._inputs_ready(block, pieces, finished, producers):
                            continue
                        if self._partition_conflict(block, busy):
                            continue
                        if self.workspace is not None and block.mode == "write" and write_active:
                            raise RunRefused(
                                "parallel",
                                "two write blocks would run concurrently in one workspace; "
                                "the workspace allows a single writer",
                                ("workspace_write_lock",),
                            )
                        ready = block
                        break
                    if ready is None:
                        break
                    unstarted.remove(ready)
                    runtime = self._new_block_runtime(factory)
                    runtime.context = context
                    self._seed_traces(runtime, main_traces)
                    started_at = time.time()
                    started = time.monotonic()
                    # ★ 传**快照**：worker 读这三份映射时主线程仍会写它们。
                    future = pool.submit(
                        self._run_one,
                        ready,
                        plan=plan,
                        bundle=bundle,
                        ontology=ontology,
                        snapshots=snapshots,
                        context=context,
                        pieces=dict(pieces),
                        handoffs=dict(handoffs),
                        piece_provenance=dict(piece_provenance),
                        producers=producers,
                        runtime=runtime,
                        event_log=runtime.event_log,
                    )
                    running[future] = (ready, runtime, started, started_at)
                    peak_concurrency = max(peak_concurrency, len(running))
                if not running:
                    # ★ 主线程刚跑完最后一个 verify 块 ⇒ unstarted 已空，正常收车。
                    if not unstarted:
                        break
                    stuck = ", ".join(block.id for block in unstarted)
                    raise RuntimeError(f"no block is ready and none is running (dependency cycle?): {stuck}")
                done, _pending = wait(tuple(running), return_when=FIRST_COMPLETED)
                for future in done:
                    block, runtime, started, started_at = running.pop(future)
                    outcome = future.result()
                    outcomes[block.id] = outcome
                    if readings is not None:
                        readings[block.id] = _readings_row(
                            started_at=started_at,
                            wall_s=time.monotonic() - started,
                            retries=outcome.retries,
                        )
                    if skipped is not None and outcome.skipped:
                        skipped[block.id] = True
                    # ★ 立刻 merge：下游块要读 pieces / handoffs / commits。
                    self._merge(
                        outcome,
                        pieces=pieces,
                        handoffs=handoffs,
                        piece_provenance=piece_provenance,
                        candidates=candidates,
                        verdicts=verdicts,
                        commits=commits,
                    )
                    self._absorb_traces(main_traces, runtime, block)
                    finished.add(block.id)
        # ★ 确定性归并：decisions / 事件流 / traces 的丢弃清单都按 plan 顺序拼。
        for block_id in order:
            outcome = outcomes.get(block_id)
            if outcome is not None:
                decisions.extend(outcome.decisions)
        self._replay_events([outcomes[block_id].event_log for block_id in order if block_id in outcomes])
        main_traces.dropped = [
            entry
            for block_id in order
            if block_id in outcomes
            for entry in outcomes[block_id].runtime.traces.dropped
        ]
        return {
            "peak_concurrency": max(1, peak_concurrency),
            "write_lock_waits": write_lock_waits,
        }

    def _new_block_runtime(self, factory: Callable[[], BlockRuntime]) -> BlockRuntime:
        """One isolated runtime per block; sharing any of it would串状态."""
        runtime = factory()
        if runtime is self.runtime or runtime.traces is self.runtime.traces or runtime.event_log is self.event_log:
            raise ValueError(
                "runtime_factory must return an isolated BlockRuntime "
                "(own traces + own event_log), not share the runner's"
            )
        #: ★ 并发路径的 runtime 是工厂新造的，它没见过这次 run 冻住的清单路径 ——
        #: 在这里补上，写区守卫才对每一块都成立（不是只有串行那块）。
        runtime.frozen_extra = self._checklist_paths()
        return runtime

    def _checklist_paths(self) -> tuple[str, ...]:
        """The frozen-checklist **ledger**, as a workspace-relative path.

        ★★ 这里只能给工作区相对路径。`frozen_paths` 的每一条都会被
          `services/workspace.py::_normalized()` 按工作区相对路径归一，绝对路径会
          直接抛 `WorkspaceError` —— 于是一块想写自己的草稿（写区之外的合法动作）
          就整跑 abort，而报文指向一个模型从没碰过的路径。
        ★ 清单正文在 `<run>/checklist/`（工作区之外），靠"`..` 被拒 + 写区之外"挡住；
          工作区里的这份台账才是 `frozen_paths` 真正保护、也真正说得出口的东西。
        """
        if self.checklist_dir is None or self.workspace is None:
            return ()
        manifest = Path(self.workspace) / FROZEN_MANIFEST
        return (FROZEN_MANIFEST,) if manifest.is_file() else ()

    @staticmethod
    def _inputs_ready(
        block: Subtask, pieces: Mapping[str, Any], finished: set[str], producers: Mapping[str, str]
    ) -> bool:
        """Every declared input either arrived, or its producer has already run."""
        for name in block.inputs:
            if name in pieces:
                continue
            producer = producers.get(name)
            if producer is None or producer in finished:
                continue
            return False
        return True

    @staticmethod
    def _partition_conflict(block: Subtask, busy: set[str]) -> bool:
        """A non-``None`` partition is a write region; two blocks must not share it at once."""
        return block.partition is not None and block.partition in busy

    @staticmethod
    def _seed_traces(runtime: BlockRuntime, main_traces: TraceStore) -> None:
        """Give this block the process records the serial run would already have."""
        runtime.traces.by_block = {block_id: list(entries) for block_id, entries in main_traces.by_block.items()}
        runtime.traces.chars_by_block = dict(main_traces.chars_by_block)

    @staticmethod
    def _absorb_traces(main_traces: TraceStore, runtime: BlockRuntime, block: Subtask) -> None:
        """Copy **this block's own** entries back (seeded upstream entries are already there)."""
        if block.id in runtime.traces.by_block:
            main_traces.by_block[block.id] = list(runtime.traces.by_block[block.id])
        if block.id in runtime.traces.chars_by_block:
            main_traces.chars_by_block[block.id] = runtime.traces.chars_by_block[block.id]

    def _replay_events(self, logs: Sequence[EventLog]) -> None:
        """Append per-block event logs to the run's log **in the given (plan) order**.

        ★ 事件流的读者是归因与指标；`EventLog` 是单写者、自己发 `seq`，所以并发时
          每块一份、最后由主线程按 plan 顺序重编号并回 —— 与串行时同序。
        """
        for log in logs:
            for event in log.events:
                self.event_log.emit(replace(event, seq=len(self.event_log) + 1))

    # -- helpers ----------------------------------------------------------- #

    def _fetch_sources(self, contract: TaskContract) -> dict[str, Snapshot]:
        """Freeze every source we can, and refuse only when there is nothing left.

        ★ A06: one dead source used to refuse the whole run -- which throws away the
        sources that *did* answer. The rule is drawn where it belongs:

        * **nothing** could be fetched (or the only source is down) -> refuse at the
          ``sources`` gate. There is no task left to run.
        * **some** sources are unavailable -> continue with the rest and *mark* the
          missing ones (``fetch_failures`` -> ``SOURCES.md`` + the survey evidence).
          Refusing here would be the wrong exit: the defect is one input, not the run.

        An empty snapshot is still never manufactured -- "no data" must not read as
        "the data is empty".
        """
        snapshots: dict[str, Snapshot] = {}
        for source in contract.sources:
            if source.kind == SOURCE_KIND_RESEARCH:
                snapshots.update(self._research(source))
                continue
            try:
                snapshots[source.ref] = self.fetcher.fetch(SourceRef(ref=source.ref, locator=source.locator))
            except SourceError as exc:
                self.fetch_failures[source.ref] = str(exc)
        research_refs = [source.ref for source in contract.sources if source.kind == SOURCE_KIND_RESEARCH]

        def _has_material(ref: str) -> bool:
            # ★ 只认"材料"（`<ref>:i`），不认清单本身 —— 否则任何只回清单的实现都过关
            return any(name.startswith(ref + ":") for name in snapshots)

        if research_refs and not any(_has_material(ref) for ref in research_refs):
            # ★★ 红线：声明了"去找依据"，却一份都没拿到 ⇒ 停止，**不许块在缺少依据下照写**。
            #   不是静默跳过（那会把"没找到"读成"没有东西可找"），也不是一份"共找到 0 份"的清单。
            detail = "; ".join(
                f"{ref}: {self.fetch_failures.get(ref, '<no reason recorded>')[:200]}"  # blame: fail-closed — 缺理由写明，不假装成功
                for ref in research_refs
            )
            needs_authorization = any(
                self.fetch_failures.get(ref, "").startswith("needs authorization:")  # blame: fail-closed — 缺理由按"没证据"归
                for ref in research_refs
            )
            raise RunRefused(
                "sources",
                f"a declared research source produced no evidence -- {detail}; "
                "refusing to let blocks write without basis",
                ("research_needs_authorization" if needs_authorization else "research_no_evidence",),
            )
        if not snapshots:
            # ★ The *why* travels with the refusal: "src-1 failed" sends the operator
            #   to the logs, "src-1: cannot read .../missing.csv" sends them to the file.
            detail = "; ".join(f"{ref}: {reason[:120]}" for ref, reason in sorted(self.fetch_failures.items()))
            raise RunRefused(
                "sources",
                f"no source could be fetched -- {detail or '<none declared>'}; there is no task left to run",
                ("fetch_failed",),
            )
        return snapshots

    def _source_lines(
        self, contract: TaskContract, snapshots: Mapping[str, Snapshot]
    ) -> dict[str, tuple[int, ...]]:
        """Each frozen source's **per-line character counts** -- the size fact the splitter runs on.

        ★ Only the *sizes* leave this method; the text itself is dropped on the spot.
        ★ Lines are split with `services.textops.split_lines`, the same ruler
          `sources.read` uses -- otherwise a window boundary computed here would not
          be the boundary the block can re-request (`offset`/`limit` are line-addressed).
        ★ A source whose size cannot be measured keeps **no entry**, so the splitter
          falls back to one block for it rather than treating "unknown" as zero
          (the failure direction stays conservative).
        """
        forms = forms_for(contract.sources)
        measured: dict[str, tuple[int, ...]] = {}
        for ref, snapshot in sorted(snapshots.items()):
            try:
                text = decode_body(self.store.read(snapshot), form_for(forms, ref)).text
            except (SourceError, SourceFormError, OSError, ValueError, TypeError, UnicodeError, LookupError) as exc:
                self.fetch_failures.setdefault(ref, f"size probe failed: {type(exc).__name__}: {exc}")
                continue
            measured[ref] = tuple(len(line) for line in split_lines(text))
        return measured

    def _research(self, source: SourceRef) -> dict[str, Snapshot]:
        """把一条【研究来源】展开成一批快照 —— 名字里带冒号的那些（`<ref>:1`, `<ref>:2`…）。

        ## 权限：**契约本身就是开关**，不另造一个

        ```
        契约声明了 kind: research  ⇒ 允许上网（这道题就是要上网查）
        契约没有这条              ⇒ 压根不上网（既有契约一个字不改）
        ```

        ★ 再加一道 fail-closed 的拒：**`visibility` 不是 `open` 却要研究** ⇒ 当场拒。
          判分结果藏着不给块看、同时让它在网上找 —— 那组合的实际效果是
          "绕过判分器去网上找答案"（13f 那类题的底层数据是公开的）。
          这不是能力，是作弊通道，所以它必须是一道**显式的拒**而不是一条注释。

        ★ `research()` 返回的第一份是检索清单（ref 就是 `source.ref`），
          其余是材料（ref 是 `<source.ref>:<i>`）—— 全都进快照表，
          下游照旧只认识 `Snapshot`，四套机制一个字不用改。
        """
        if self.document.content_checks.visibility != "open":
            raise RunRefused(
                "sources",
                f"source {source.ref!r} asks for research, but content_checks.visibility is "
                f"{self.document.content_checks.visibility!r} -- a task that hides its checks "
                "must not also go looking for the answer on the network",
                ("research_forbidden",),
            )
        if self.researcher is None:
            raise RunRefused(
                "sources",
                f"source {source.ref!r} asks for research, but no researcher is wired into "
                "this deployment (a silent skip would read as 'searched, found nothing')",
                ("research_unavailable",),
            )
        question = ResearchQuestion(ref=source.ref, question=source.question, seeds=source.seeds)
        try:
            found = self.researcher.research(question, self.research_budget)
        except ResearchNeedsAuthorization as exc:
            # ★ 不是失败，也不是"不许"：这条交回给有授权的一方（run 级具名拒，
            #   不静默跳过 —— 跳过会让"没拿到授权"读成"查过了但没有"）。
            self.fetch_failures[source.ref] = f"needs authorization: {exc}"
            return {}
        except ResearchUnavailable as exc:
            # ★★ 红线：拿不到依据 ⇒ 具名弃权。`_fetch_sources` 会据此拒绝整跑，
            #   绝不退回一份"共找到 0 份"的清单让块照写。
            self.fetch_failures[source.ref] = f"no evidence: {exc}"
            return {}
        except Exception as exc:  # noqa: BLE001 — 取数失败是一种**已归因**的结果，不是一个崩点
            self.fetch_failures[source.ref] = f"researcher error: {type(exc).__name__}: {exc}"
            return {}
        # ★★ "只回了清单"不算有依据：清单的 ref 就是 `question.ref`，它不能自己证明
        #   自己找到了东西。至少要有 **一份材料**（`<ref>:i`）才算研究成立。
        materials = {snapshot.ref: snapshot for snapshot in found if snapshot.ref != source.ref}
        if not materials:
            self.fetch_failures[source.ref] = "no evidence: the researcher returned no material beyond the manifest"
            return {}
        # ★ 单条材料失败也要进 SOURCES.md（"4 个种子死 3 个"不能只藏在清单正文里）
        for locator, reason in getattr(self.researcher, "last_errors", {}).items():
            self.fetch_failures[f"{source.ref}:{locator}"] = str(reason)[:200]
        return {snapshot.ref: snapshot for snapshot in found}

    # -- the fifth gate: pre-scan, freeze, hand over ------------------------ #

    def _run_root(self) -> Path:
        """Where `<run>/checklist/` goes. Derived, never guessed."""
        if self.report_dir is not None:
            return Path(self.report_dir).parent
        if self.workspace is not None:
            return Path(self.workspace).parent
        return Path.cwd()

    def _prefetch_checklists(
        self,
        contract: TaskContract,
        plan: SplitPlan,
        snapshots: Mapping[str, Snapshot],
    ) -> None:
        """Enumerate every declared axis **before** a worker exists, and freeze it.

        Three things are deliberately separate here, because the measurement says
        any one of them alone is worth nothing:

          预扫描（枚举）  只有它 ⇒ 就是 +F（0.35）：材料在上下文里，但没有"必须用"的义务
          覆盖义务        只有它 ⇒ 清单不可信：模型按写出来的结果反推清单
          冻住            只有它 ⇒ 有清单不用，还是 +F
        """
        specs = self.document.coverage
        if not specs:
            return
        if self.coverage_port is None:
            raise RunRefused(
                "coverage",
                "this task declares `coverage`, but no pre-scan port is wired into this deployment "
                "-- without a pre-scan there is no denominator, and 'no denominator' must not read as full coverage",
                ("checklist_unavailable",),
            )
        outputs = {block.output for block in plan.subtasks}
        frozen_entries: dict[str, Any] = {}
        for spec in specs:
            if spec.deliverable not in outputs:
                raise RunRefused(
                    "coverage",
                    f"coverage names deliverable {spec.deliverable!r}, but no block in the plan produces it",
                    ("checklist_target_missing",),
                )
            materials = self._coverage_materials(spec.source, snapshots)
            if not materials:
                raise RunRefused(
                    "coverage",
                    f"coverage.source {spec.source!r} has no frozen snapshot, so the {spec.axis!r} "
                    "checklist cannot be enumerated from it",
                    ("checklist_source_missing",),
                )
            try:
                # ★ 材料按**复数**交下去：研究类来源的 `<ref>` 是检索清单（种子地址表），
                #   真材料是 `<ref>:1..N`。只喂清单，枚举器从地址表里数公司只能数出 0 家。
                checklist: Checklist = self.coverage_port.enumerate(spec.axis, materials, spec.alias)
                # ★ 同一份材料再取一次文本做接地校验（不是另一条读取路径：同一个函数）。
                source_text, _read_truncated = read_materials_text(materials)
            except Exception as exc:
                raise RunRefused(
                    "coverage",
                    f"the pre-scan for {spec.deliverable!r} did not complete: {type(exc).__name__}: {exc}",
                    ("checklist_unavailable",),
                ) from exc
            expected = max(spec.expected_count, int(getattr(checklist, "expected", 0) or 0))
            items = tuple(getattr(checklist, "items", ()) or ())
            codes = checklist_problems(items, source_text, expected)
            if codes:
                detail = ", ".join(codes)
                raise RunRefused(
                    "coverage",
                    f"the {spec.axis!r} checklist for {spec.deliverable!r} is not trustworthy "
                    f"({detail}): {len(items)} items grounded, {expected} counted independently "
                    "-- refusing to judge a product against it",
                    codes,
                )
            self.checklists[spec.deliverable] = items
            payload = self._freeze_checklist(spec, items, expected, contract, checklist)
            frozen_entries[spec.deliverable] = payload
            #: ★ 枚举器编过的项、材料被截断 —— 两件都**不拦**（剔掉/照用），
            #:   但都留下事件读数。它们正是"清单为什么短"的两个具体解释。
            self.event_log.record(
                kind="gate_check",
                task_id=contract.task_id,
                worker_id="runner",
                at=self.epoch(),
                ok=True,
                detail={
                    "gate": "coverage",
                    "deliverable": spec.deliverable,
                    "checklist": len(items),
                    "expected": expected,
                    "invented": list(getattr(checklist, "invented", ()) or ()),
                    "truncated": bool(getattr(checklist, "truncated", False) or _read_truncated),
                },
            )
        self._write_frozen_manifest(contract, frozen_entries)

    @staticmethod
    def _coverage_materials(source_ref: str, snapshots: Mapping[str, Snapshot]) -> list[Snapshot]:
        """The material(s) one coverage source expands to.

        ★ 研究来源在契约里只声明"要找什么"，找到的材料是 `<ref>:1..N`；`<ref>` 自己
          是**检索清单**（ref / 信任层 / 地址的表格）。枚举项集要的是材料，不是清单。
          所以先收 `<ref>:*`，一份都没有才退回 `<ref>` 本身（载体来源：它就是材料）。
        """
        expanded = [snapshot for ref, snapshot in sorted(snapshots.items()) if ref.startswith(f"{source_ref}:")]
        if expanded:
            return expanded
        found = snapshots.get(source_ref)
        return [found] if found is not None else []

    def _freeze_checklist(
        self,
        spec,
        items: tuple[str, ...],
        expected: int,
        contract: TaskContract,
        checklist: Checklist,
    ) -> dict[str, Any]:
        """Write `<run>/checklist/<deliverable>.json`, then **read it back** and verify.

        ★ 落盘是"冻住"的可核对形态：清单在块动手**之前**就已经是一份带摘要的文件。
          读回复核让 `digest` 有真正的读者 —— 只写不验的摘要等于装饰。
        ★ 写不进去是**具名门**（`checklist_unfreezable`），不是一句裸 OSError：
          只读挂载/权限错误要让归因停在 coverage 这一层。
        """
        digest = hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()
        payload = {
            "task_id": contract.task_id,
            "deliverable": spec.deliverable,
            "axis": spec.axis,
            "source": spec.source,
            "alias": list(spec.alias),
            "threshold": spec.threshold,
            "expected": expected,
            "total": len(items),
            "items": list(items),
            "invented": list(getattr(checklist, "invented", ()) or ()),
            "truncated": bool(getattr(checklist, "truncated", False)),
            "frozen_at": self.now,
            "digest": digest,
        }
        safe = spec.deliverable.replace("/", "__").replace("\\", "__")
        try:
            directory = self._run_root() / "checklist"
            directory.mkdir(parents=True, exist_ok=True)
            self.checklist_dir = directory
            path = directory / f"{safe}.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            written = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise RunRefused(
                "coverage",
                f"the frozen checklist for {spec.deliverable!r} cannot be written to disk "
                f"({type(exc).__name__}: {exc}); refusing to judge against a checklist nobody can audit",
                ("checklist_unfreezable",),
            ) from exc
        if written.get("digest") != digest or tuple(written.get("items", ())) != items:  # blame: fail-closed — 读回的东西缺字段就判'不能审计'，不当作空清单
            raise RunRefused(
                "coverage",
                f"the frozen checklist for {spec.deliverable!r} does not round-trip "
                "(what landed on disk is not what the judge will use)",
                ("checklist_unfreezable",),
            )
        return payload

    def _write_frozen_manifest(self, contract: TaskContract, entries: Mapping[str, Any]) -> None:
        """Record the freeze inside the **workspace**, where the write barrier lives.

        ★ 为什么不把 `<run>/checklist/*.json` 本身塞进 `frozen_paths`：那个目录不在
          工作区里，而 `frozen_paths` 的每一条都会被 `_normalized()` 当作**工作区相对
          路径**归一 —— 绝对路径会让它抛 `WorkspaceError`，于是一块想写自己的草稿
          （写区之外的那个合法动作）就整跑 abort。同一件事有两层：清单文件在写区之外
          （`..` 已被拒），而这份**清单台账**在工作区里，由 `frozen_paths` 真正挡住。
        """
        if self.workspace is None or not entries:
            return
        manifest = self.workspace / FROZEN_MANIFEST
        try:
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text(
                json.dumps(
                    {
                        "task_id": contract.task_id,
                        "frozen_at": self.now,
                        "checklists": {
                            deliverable: {
                                "digest": payload["digest"],
                                "total": payload["total"],
                                "expected": payload["expected"],
                                "axis": payload["axis"],
                                "source": payload["source"],
                                "path": "checklist/" + deliverable.replace("/", "__") + ".json",
                            }
                            for deliverable, payload in sorted(entries.items())
                        },
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError as exc:
            raise RunRefused(
                "coverage",
                f"the frozen checklist manifest cannot be written into the workspace "
                f"({type(exc).__name__}: {exc})",
                ("checklist_unfreezable",),
            ) from exc

    def _coverage_instruction(self, subtask: Subtask) -> str:
        """The obligation text for one block, or ``""`` when nothing was frozen for it."""
        items = self.checklists.get(subtask.output)
        if not items:
            return ""
        return render_coverage_obligation(items)

    def _authorized(
        self, contract: TaskContract, snapshots: Mapping[str, Snapshot]
    ) -> tuple[SourceRef, ...]:
        """本块**可以读**的来源 = 契约声明的 + 本次实际冻住的。

        ★★ 为什么必须加上后者（实测的账）：**研究来源在契约里只声明"要找什么"**，
          具体找到哪几份是**运行时**才知道的（`hunt` 展开成 `hunt:1`…`hunt:8`）。
          那些材料已经冻在快照表里、带着完整溯源，就是块该读的东西。

          ★ 不加这一步的后果实测过：`sources.read {"ref":"hunt:1"}` 被判
            `PermissionError: not authorized`，块拿得到检索清单、**一份材料都读不到**，
            只能去 `ls` 自己的目录乱找，最后三个块全部 `failed: no_output`。
            —— 取数那一层是全通的，断的是**接缝**。

        ★ 这里**没有放宽任何东西**：只有【本次真的冻结过】的 ref 才进得来，
          块自己编的名字仍然进不来（判据仍是 `ref in self.refs()`）。
        """
        declared = {source.ref for source in contract.sources}
        expanded = tuple(
            SourceRef(ref=ref) for ref in sorted(snapshots) if ref not in declared
        )
        return tuple(contract.sources) + expanded

    def _bound_checks(
        self,
        subtask: Subtask,
        context: CheckContext,
        *,
        split_report: SplitReport,
    ) -> BoundChecks:
        """The ``check.*`` tools for one block, including the read-only self-check data.

        ★ ``check.local`` cannot own the three things it needs: the **declared**
        constraints (never the compiled bundle's synthesized ``AUTO-*`` copies),
        the one belonging rule, and a reader for the block's product as it sits on
        disk *before* submission. Wiring them here is the injection point; drop it
        and ``check.local`` falls back to its fail-closed ``None`` -- which is
        exactly the state that made the tool useless (it returned the verdict,
        which does not exist yet).
        """
        declared = (*self.document.hard, *self.document.soft)
        workspace = self.workspace

        def current_product() -> Candidate | None:
            """The deliverable as it sits on disk right now, or ``None`` (never raises)."""
            if workspace is None:
                return None
            path = Path(workspace) / subtask.output
            if not path.is_file():
                return None
            try:
                artifact = artifact_from_disk(subtask.output, path)
            except (OSError, ValueError):
                # 读不回 ≠ 不存在：让检查器照实说"没有产物"，不要在这里杀块。
                return None
            return Candidate(subtask_id=subtask.id, source_id=subtask.id, artifacts=(artifact,))

        def private_context() -> CheckContext:
            # ★ A fresh ``RecordedEvidence`` per call: the self-check must not be
            #   able to append to the judge's evidence (``BlockJudge.verify`` reads
            #   ``evidence.last()``). This is what keeps ``check.local`` read-only
            #   with respect to the verdict.
            return replace(context, custom_checks=self._custom_checks())

        return BoundChecks(
            block=subtask.id,
            verdict=None,
            provenance_report=None,
            split_report=split_report,
            constraints=declared,
            applies_to=constraint_applies_to,
            subtask=subtask,
            local_context=private_context,
            product=current_product,
        )

    def _custom_checks(self) -> Mapping[str, Callable[..., Any]]:
        """The ``custom`` / ``execution`` checks this host is willing to run (see services/checks.py)."""
        from ..services import (
            EXECUTION_CHECK,
            SHELL_COMMAND_CHECK,
            RecordedEvidence,
            execution_check,
            shell_command_check,
        )

        evidence = RecordedEvidence()
        checks: dict[str, Callable[..., Any]] = {
            SHELL_COMMAND_CHECK: shell_command_check(evidence, self.epoch)
        }
        # ★ `execution` needs a cwd where the deliverable lives. No workspace =
        #   nothing to run the contract's command against, so the runner stays
        #   unregistered and the checker fails closed ("never ran" is not "passed").
        if self.workspace is not None:
            checks[EXECUTION_CHECK] = execution_check(cwd=Path(self.workspace))
        return checks

    def _frozen_files(self, snapshots: Mapping[str, Snapshot]) -> dict[str, tuple[str, str]]:
        """★ `#33`: 冻结载体 vs 工作区里那份 —— 只算两个摘要，判定在 `core`。

        只观测**契约声明了 locator 且工作区里确实存在**的那几份；没观测到的
        不写进上下文 —— `frozen_files` 判据会为它具名失败，而不是静默放过。
        """
        if self.workspace is None:
            return {}
        locators = {source.ref: source.locator for source in self.document.contract.sources}
        observed: dict[str, tuple[str, str]] = {}
        for ref, snapshot in sorted(snapshots.items()):
            locator = locators.get(ref, "")
            if not locator:
                continue
            path = self.workspace / locator
            if not path.is_file():
                continue
            observed[ref] = (
                self.store.digest(snapshot),
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
        return observed

    def _snapshot_bodies(self, snapshots: Mapping[str, Snapshot]) -> dict[str, SnapshotBody]:
        """Read every fetched snapshot's frozen rows, once, before any judgment.

        A snapshot that cannot be read back is an error, not a reason to quietly
        fall back to the weaker name-only check. ★ It is raised as the **sources
        gate** (``RunRefused``), not as a generic failure: "failed" is the
        phenomenon, "the run was stopped at the sources gate" is the location
        (``AGENTS.md §5.2``). This is the *form* of the refusal, never its
        semantics -- without the carrier the content check does not run at all,
        so A11's hole is not reopened. Which gate stopped the run and which layer
        owns the failure are two different questions (the latter belongs to A07).
        """
        if self.reader is None:
            return {}
        bodies: dict[str, SnapshotBody] = {}
        for ref, snapshot in sorted(snapshots.items()):
            try:
                bodies[ref] = self.reader.body(snapshot)
            except (SourceError, OSError, ValueError, TypeError, csv.Error) as exc:
                # ★ `csv.Error` 也在列：载体里有一个超过 `MAX_CSV_FIELD_CHARS` 的字段时
                #   `csv.reader` 抛的是它（不是 ValueError）。不接住它，源载体的读回失败
                #   就不是具名的 sources 门，而是一路冒到顶层的未捕获异常。
                raise RunRefused(
                    "sources",
                    f"the frozen carrier for {ref!r} cannot be read back "
                    f"({type(exc).__name__}: {exc}); the provenance check will not silently degrade to names",
                    (ref,),
                ) from exc
        return bodies

    def _toolset(
        self,
        plan: SplitPlan,
        subtask: Subtask,
        bundle: ConstraintBundle,
        ontology: Ontology,
        snapshots: Mapping[str, Snapshot],
        pieces: Mapping[str, Any],
        piece_provenance: Mapping[str, tuple[Provenance, ...]],
        inherited_sources: tuple[str, ...],
        context: CheckContext,
        handoffs: Mapping[str, Mapping[str, Any]] | None = None,
    ) -> Any:
        # ★ The upstream tool hands over the *content* of the declared inputs, not
        #   a summary: a block that can only see a row count cannot merge anything.
        upstream = {}
        for name in subtask.inputs:
            artifact = pieces.get(name)
            if artifact is None:
                # ★ It names itself: "missing: true" without a name tells the caller
                #   that *something* is absent, not which input, and a consumer that
                #   cannot tell will keep asking for it (observed: the merge block
                #   burned its whole budget re-requesting an input nobody produced).
                upstream[name] = {"name": name, "schema": plan.interfaces.get(name, ""), "missing": True}
                # ★ 谁答应的这份输入（产出它的块 id）—— 下游 brief 与报告都要能追到
                #   "这一条从哪一步开始降级"（`produce.py::_input_gaps` 读它）。
                upstream[name]["producer"] = next(
                    (block.id for block in plan.subtasks if block.output == name), ""
                )
            else:
                upstream[name] = {
                    "schema": plan.interfaces.get(name, ""),
                    **artifact_payload(artifact),
                    # ★★ `#66` 交接件：上游写过哪些文件（客观）+ 它写给接手人的说明（自述）。
                    #   下游据此能直接复用上游的脚本、并沿用同一套口径，而不是从数据反推。
                    **({"handoff": dict(handoffs[name])} if handoffs and name in handoffs else {}),
                    # ★ A11: the part's own per-row citations travel with it, so the
                    #   consumer can inherit a truthful chain instead of inventing one.
                    "provenance": [
                        {
                            "value_ref": point.value_ref,
                            "snapshot_ref": point.snapshot_ref,
                            "locator": point.locator,
                            "source_row": point.source_row,
                        }
                        for point in piece_provenance.get(name, ())
                    ],
                }
        checks = self._bound_checks(
            subtask, context, split_report=self._split_report_for(plan, bundle, ontology)
        )
        return build_toolset(
            plan=plan,
            subtask=subtask,
            contract=self.document.contract,
            ontology=ontology,
            authorized=self._authorized(self.document.contract, snapshots),
            fetched=snapshots,
            upstream=upstream,
            checks=checks,
            inherited_sources=inherited_sources,
            # ★ 题面声明（`ContractDocument.statement`）—— 每个块都拿到同一个 ref，
            #   由 `produce.py::_statement_entry` 把题面**全文**内联进它的 brief。
            statement=self.document.statement,
        )

    def _split_report_for(self, plan: SplitPlan, bundle: ConstraintBundle, ontology: Ontology) -> SplitReport:
        return check_split(
            plan,
            self.document.contract,
            bundle,
            ontology,
            frozen_hash=ontology.content_hash(),
            limits=self.limits,
            require_verify=self.require_verify,
        )

    def _block_specs(self, plan: SplitPlan) -> tuple[BlockSpec, ...]:
        specs: list[BlockSpec] = []
        for subtask in plan.subtasks:
            # ★ verify 块不参与 worker 分配（规格 §2/§4）：不生成 BlockSpec ⇒ 不进
            #   capability 匹配、不占并发槽。
            if subtask.mode == "verify":
                continue
            needs = (
                frozenset({Capability.READ, Capability.COMPUTE})
                if subtask.mode == "read"
                else frozenset({Capability.COMPUTE, Capability.WRITE_DELIVERABLE})
            )
            specs.append(
                BlockSpec(
                    block_id=subtask.id,
                    dimension=subtask.axis,
                    needs=needs,
                    produces=self._deliverable_for(subtask.output),
                    partition=subtask.partition,
                )
            )
        return tuple(specs)

    def _deliverable_for(self, name: str) -> DeliverableSpec:

        for deliverable in self.document.contract.deliverables:
            if deliverable.name == name:
                return deliverable
        return DeliverableSpec(name=name)

    def _publish_disk_artifact(
        self,
        subtask: Subtask,
        pieces: dict[str, Any],
        handoffs: dict[str, dict[str, Any]],
        *,
        commits: dict[str, str],
        verdict: str = "failed",
        summary: str = "",
    ) -> Artifact | None:
        """Hand a failed block's on-disk deliverable to downstream anyway.

        ★★ 根因：壳原来把「块判定失败」和「产物不存在」当成一回事。它们独立 ——
        块可能只是**信封没封好**（散文开头、格式不对），它干出来的活早写到磁盘上了。
        13f 实测：T-03..T-06 四个块只是交答案时写了句散文，四份产物却都被下游当成
        `missing`，逼得 T-08 自己绕过 brief 去磁盘上找。

        边界（这条最要紧）：`pieces` 管「下游拿得到什么」，`verdicts` 管「谁通过了」。
        这里**只动** `pieces` / `handoffs`，调用方的 `verdicts[...]` 始终是 ok=False。

        ★ 不许静默降级：交接件里写明 `from_disk: true` + `producer_verdict`，并把产出
        它的那个 **commit** 一起带上（规格 §2 第1层）—— 下游 brief 与最终报告都看得见。
        """
        artifact = self._disk_artifact(subtask)
        if artifact is None:
            return None
        return self._publish_artifact(
            artifact,
            subtask,
            pieces,
            handoffs,
            commits=commits,
            verdict=verdict,
            summary=summary,
            runtime=self.runtime,
            event_log=self.event_log,
        )

    def _disk_artifact(self, subtask: Subtask) -> Artifact | None:
        """Read a failed block's on-disk deliverable, or ``None`` (never raises).

        ★ 这一步在调用方的 `except BlockDeclined / BlockRuntimeError` 处理器里跑：
          它一抛，杀掉的不是这一块而是整个 run（13f 就是这么死的）。已堵的病根之外
          还有残余 IO 风险（`is_file()` 与 `read_text()` 之间文件被删/权限变化）。
          读不回 ≠ 不存在：退到"下游拿不到这份件"，块照旧记 failed，run 继续。
        """
        if self.workspace is None:
            return None
        path = Path(self.workspace) / subtask.output
        if not path.is_file():
            return None
        try:
            return artifact_from_disk(subtask.output, path)
        except (OSError, ValueError):
            return None

    def _target_ready(
        self,
        subtask: Subtask,
        checks: tuple[Constraint, ...],
        context: CheckContext,
        *,
        runtime: BlockRuntime,
        event_log: EventLog,
    ) -> _BlockOutcome | None:
        """C8.2: skip a write block whose target already exists **and passes**.

        A file on disk is not enough: the declared checks must all pass, otherwise
        the block still runs (the counterexample is "file exists but assertion
        fails ⇒ may not skip").
        """
        if self.workspace is None or not checks:
            return None
        path = Path(self.workspace) / subtask.output
        if not path.is_file():
            return None
        try:
            artifact = artifact_from_disk(subtask.output, path)
        except (OSError, ValueError):
            return None
        candidate = Candidate(
            subtask_id=subtask.id,
            source_id=self.document.contract.task_id,
            files={subtask.output: path},
            artifacts=(artifact,),
            summary="skipped: the target already exists and passes its checks",
        )
        outcomes = tuple(check_kind(constraint, candidate, context) for constraint in checks)
        if not all(outcome.ok for outcome in outcomes):
            return None
        evidence = {
            constraint.id: ("; ".join(outcome.facts) if outcome.facts else "ok")
            for constraint, outcome in zip(checks, outcomes)
        }
        return _BlockOutcome(
            subtask=subtask,
            status="ok",
            verdict=Verdict(ok=True, evidence=evidence),
            candidate=candidate,
            decisions=(),
            piece=artifact,
            provenance=None,
            handoff_base={
                "from": subtask.id,
                "files": [subtask.output],
                "note": "skipped: the target already exists and passes its checks",
                "producer_verdict": "ok",
                **self._cleanliness(runtime),
            },
            trace_paths=(subtask.output,),
            commit_verdict="skipped",
            commit_summary="skipped: the target already exists and passes its checks",
            runtime=runtime,
            event_log=event_log,
            gate_ok=True,
            gate_detail={"exit": "skipped", "skipped": True},
            skipped=True,
        )

    def _disk_handoff(self, subtask: Subtask, verdict: str, runtime: BlockRuntime) -> dict[str, Any]:
        """On-disk handoff without ``producer_commit`` (``_merge`` adds it after committing)."""
        return {
            "from": subtask.id,
            "files": [],
            "note": "",
            "from_disk": True,
            "producer_verdict": verdict,
            # ★ 块失败也照记 cleanliness（产物的属性 ≠ 块的成功/失败）
            **self._cleanliness(runtime),
        }

    def _publish_artifact(
        self,
        artifact: Artifact,
        subtask: Subtask,
        pieces: dict[str, Any],
        handoffs: dict[str, dict[str, Any]],
        *,
        commits: dict[str, str],
        verdict: str,
        summary: str = "",
        runtime: BlockRuntime | None = None,  # blame: whitelist — 缺省即用 self.runtime（串行既有行为），只为并发注入 per-block runtime
        event_log: EventLog | None = None,
    ) -> Artifact:
        """Shared write for the "judged failed but the artifact is on disk" path."""
        pieces[subtask.output] = artifact
        # ★ 产物落进 git：即使这个块判定失败，它写过的文件也留一个 commit（痕迹）。
        record = self._commit_block(
            subtask,
            verdict=verdict,
            paths=[subtask.output],
            summary=summary,
            commits=commits,
            runtime=runtime,
            event_log=event_log,
        )
        if record is not None:
            commits[subtask.output] = record.commit
        handoffs[subtask.output] = {
            "from": subtask.id,
            "files": [],
            "note": "",
            "from_disk": True,
            "producer_verdict": verdict,
            "producer_commit": record.commit if record is not None else "",
            # ★ 块失败也照记 cleanliness（产物的属性 ≠ 块的成功/失败）
            **self._cleanliness(runtime),
        }
        return artifact

    # -- the trace layer (one block = one commit) --------------------------- #

    def _trace_finished_block(
        self,
        subtask: Subtask,
        *,
        verdict: str,
        summary: str,
        commits: Mapping[str, str] | None = None,
        runtime: BlockRuntime | None = None,  # blame: whitelist — 缺省即用 self.runtime（串行既有行为），只为并发注入 per-block runtime
        event_log: EventLog | None = None,
    ) -> BlockRecord | None:
        """★ 规格 §2 第1层：**每个块跑完 = 一个 commit** —— 包括没在盘上留文件的失败块。

        `_publish_disk_artifact` 只在磁盘上**真有**产物时才提交。纯行数据的块
        （主验题的读块、13f 的 T-03..T-06）失败时，磁盘上没有对应文件，
        于是**一个 commit 都没有** —— "哪块、什么时候、用什么输入、什么结果"在 git 里查不到。
        实测（`panel-three-sources` 离线跑）：四个块全失败 ⇒ `_run/artifacts/tree` **根本不存在**。

        这里兜底：产物不在盘上也提交。`commit.json` 带 `block / verdict / inputs / summary`，
        所以"这个块跑过、结果是失败"这件事本身留痕；`files` 为空是事实（它真没写出文件）。
        """
        return self._commit_block(
            subtask,
            verdict=verdict,
            paths=[subtask.output],
            summary=summary,
            commits=commits,
            runtime=runtime,
            event_log=event_log,
        )

    def _content_judgements(
        self,
        subtask: Subtask,
        artifact: Artifact | None,
        pieces: Mapping[str, Any],
        handoffs: Mapping[str, Mapping[str, Any]] | None = None,  # blame: fail-closed — 省略即"没有上游交接件"⇒一条失败来源都指认不出（既有读数一字不变）
        event_log: EventLog | None = None,
    ) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
        """★ 改动 A：把"产物打开能不能正常用"变成**确定性判据**。

        ① 分隔符：在 `produce.py`（两个通道都过）—— 那里才有原始正文
        ② 数值截短：**只记 notice**（第 0 档起步）
        ③ 契约声明的对账关系：在这里重算 —— 只有 runner 手上有 `ContractDocument`
        （`content_checks` 挂在契约文档上，不在 `TaskContract` 上）

        返回 `(violations, notices)`；两者都**只影响这一个块**，不影响整跑。
        """
        checks = getattr(self.document, "content_checks", None)
        log = event_log if event_log is not None else self.event_log
        # ★★ 规格 三①②（fail-closed，上一轮没落实）：**没声明 content_checks ⇒ 具名拒**，
        #   不许静默跳过 —— 第 ④ 格的内容层设计里就写着这一条。
        #   ★ 注意处置：这是**规格缺口**，不是这个块的错 ⇒ 记一条**具名拒绝**进证据，
        #   **不让块失败**（守卫纪律：拒了要说清，但别把没做成的判死）。
        if checks is None or not getattr(checks, "declared", False):
            log.record(
                kind="gate_check",
                task_id=self.document.contract.task_id,
                worker_id=subtask.id,
                at=self.epoch(),
                ok=True,
                detail={
                    "content_checks_not_declared": (
                        "the contract declares no content_checks, so the result-level judgements "
                        "(delimiter is always on; invariants need a declaration) never ran. "
                        "Silence is not 'none' -- declare `content_checks` (see the spec extractor)"
                    )
                },
            )
        invariants = tuple(getattr(checks, "invariants", ()) or ())
        # ★★ 乙：**上游判失败（或被弃权）⇒ 它那份产物不参与本块的判据**。
        #
        #   为什么：产物照发给下游是"失败 ≠ 不存在"（`_publish_disk_artifact` 的规矩），
        #   但"这份料是坏的"这口锅在**产出它的那一块**，不在拿它的人身上。
        #   实测（qwen4b14）：T-02 被 503 打挂 ⇒ 产物照发下游 ⇒ 判据在 T-03/04/05
        #   身上各跑一遍，三块全挂 —— 而它们**写不了那个文件**，改无可改，
        #   报告上还长得像"这三块自己算错了"。
        #
        #   ★ 另一半（缺了它这条就是掩盖）：**上游自己也得挨判**。本块产出自己那份
        #     照旧进 payload（下面的 `setdefault`），所以产出者跑得完就跑不掉。
        #   ★ 分档：这条**只记录不拒**（与截短判据同一档，进 `content_notices`）——
        #     "下游拿着坏输入还硬交"仍然是事实，报告要能追到，但不记在它头上。
        from_failed: list[dict[str, Any]] = []  # blame: fail-closed — 空 = 没有上游失败要记；这一档【只记录不拒】，空白即无人被指认
        skipped_names: set[str] = set()
        if handoffs:
            for name in pieces:
                record = handoffs.get(str(name)) or {}
                verdict_of_producer = str(record.get("producer_verdict") or "")
                if verdict_of_producer not in ("failed", "declined"):
                    continue
                skipped_names.add(str(name))
                from_failed.append(
                    {
                        "judgement": "input_from_failed_block",
                        "who": str(record.get("from") or ""),
                        "expected": "the producer of this input passed; it did not",
                        "got": f"{name} (producer_verdict={verdict_of_producer})",
                        "violated": (
                            f"{name} comes from {record.get('from') or '?'} which was judged "
                            f"{verdict_of_producer} -- it is NOT charged to this block"
                        ),
                    }
                )
        payload = {
            str(name): {
                "columns": [{"name": column.name, "dtype": column.dtype} for column in piece.columns],
                "rows": [dict(row) for row in piece.rows],
            }
            for name, piece in pieces.items()
            if isinstance(piece, Artifact) and str(name) not in skipped_names
        }
        if artifact is not None:
            payload.setdefault(
                artifact.name,
                {
                    "columns": [{"name": c.name, "dtype": c.dtype} for c in artifact.columns],
                    "rows": [dict(row) for row in artifact.rows],
                },
            )
        violations: tuple[dict[str, Any], ...] = ()
        skipped: tuple[dict[str, Any], ...] = ()
        if invariants:
            evaluated = invariant_findings(invariants, payload)
            violations = tuple(entry for entry in evaluated if not entry.get("ok"))
            # ★ 规格 ①(c)：**跳过要可见** —— "本块不产出 X" 必须写得出来，不许静默。
            skipped = tuple(entry for entry in evaluated if entry.get("skipped"))
            for entry in evaluated:
                if entry.get("judgement") == "declared_tolerance":
                    log.record(
                        kind="gate_check",
                        task_id=self.document.contract.task_id,
                        worker_id=subtask.id,
                        at=self.epoch(),
                        ok=True,
                        detail={"content_declared_tolerance": dict(entry)},
                    )
        if skipped:
            log.record(
                kind="gate_check",
                task_id=self.document.contract.task_id,
                worker_id=subtask.id,
                at=self.epoch(),
                ok=True,
                detail={
                    "content_invariants_skipped": [
                        {"who": entry["who"], "why": entry["got"]} for entry in skipped
                    ]
                },
            )
        notices = (*truncation_findings(payload), *from_failed)
        return violations, notices

    def _cleanliness(self, runtime: BlockRuntime | None = None) -> dict[str, Any]:  # blame: whitelist — 缺省即读 self.runtime，只为并发传入本块的 runtime
        """★ 规格 ②：本块结束时算出的 cleanliness（干净 / 污染）。

        它是**产物的属性**，不是块的成功/失败 —— 所以 `_publish_disk_artifact` 那条
        "判定失败但产物在盘上"的路径也照记（两件事不许混）。
        它**不参与判定**：不拒收产物、不让块失败、不停跑，只标读数的可信度。
        """
        recorded = getattr(runtime if runtime is not None else self.runtime, "last_cleanliness", None)
        if not isinstance(recorded, dict) or not recorded:
            # ★ 缺省不是"没扫"，是"这次跑没有可扫的读类调用"—— 仍然给出可判的形状。
            return {"cleanliness": "clean", "cleanliness_evidence": [], "cleanliness_scanned": 0}
        return {
            "cleanliness": str(recorded.get("cleanliness", "clean")),
            "cleanliness_evidence": list(recorded.get("cleanliness_evidence") or ()),
            "cleanliness_scanned": int(recorded.get("cleanliness_scanned", 0)),
        }

    def _artifact_store(self) -> ArtifactStore | None:
        """The run's git-backed trace store, derived from the workspace.

        ``<workspace>.parent/artifacts`` —— 放在工作区**外面**：工作区里的东西会被块自己的
        ledger 当成"改动"，痕迹仓库不能混进去。
        """
        if self.artifacts is not None:
            return self.artifacts
        if self.workspace is None:
            return None
        root = Path(self.workspace).parent / "artifacts"
        self.artifacts = ArtifactStore(root, source_root=Path(self.workspace))
        return self.artifacts

    def _commit_block(
        self,
        subtask: Subtask,
        *,
        verdict: str,
        paths: Sequence[str],
        summary: str = "",
        commits: Mapping[str, str] | None = None,
        runtime: BlockRuntime | None = None,  # blame: whitelist — 缺省即用 self.runtime（串行既有行为），只为并发注入 per-block runtime
        event_log: EventLog | None = None,
    ) -> BlockRecord | None:
        """Commit what this block produced; inputs are named **with their producing commit**."""
        store = self._artifact_store()
        if store is None:
            return None
        runtime = runtime if runtime is not None else self.runtime
        log = event_log if event_log is not None else self.event_log
        inputs = tuple(
            (name, (commits or {}).get(name, "")) for name in getattr(subtask, "inputs", ()) or ()
        )
        try:
            record = store.commit_block(
                block_id=subtask.id,
                verdict=verdict,
                paths=paths,
                summary=summary,
                inputs=inputs,
                # ★ 过程记录与产物同一个 commit：事后复盘读的就是这份。
                traces=runtime.traces.as_lines(subtask.id),
                # ★ 预算丢掉的那几条**要有读数**（丢的是过程；静默丢就没人知道少了什么）。
                traces_dropped=runtime.traces.dropped_for(subtask.id),
            )
        except (OSError, subprocess.SubprocessError, UnicodeError) as exc:  # 痕迹不能把业务跑挂
            log.record(
                kind="gate_check",
                task_id=self.document.contract.task_id,
                worker_id=subtask.id,
                at=self.epoch(),
                ok=False,
                detail={"trace_unavailable": f"{type(exc).__name__}: {exc}"},
            )
            return None
        return record

    @staticmethod
    def _input_gaps(
        subtask: Subtask, pieces: Mapping[str, Any], producer_of: Mapping[str, str]
    ) -> tuple[tuple[str, str], ...]:
        """(declared input that did not arrive, the block that owed it) pairs.

        Order follows ``subtask.inputs`` so the report reads like the plan.
        """
        return tuple(
            (name, producer_of.get(name, "")) for name in subtask.inputs if name not in pieces
        )

    @staticmethod
    def _gap_note(gaps: tuple[tuple[str, str], ...], *, all_inputs_missing: bool = False) -> str:
        """The gap as one human-readable string for a verdict's evidence (``str -> str``)."""
        detail = "; ".join(f"{name} (produced by {producer or 'unknown'})" for name, producer in gaps)
        if all_inputs_missing:
            detail += " [every declared input is absent]"
        return detail

    @staticmethod
    def _gap_event(gaps: tuple[tuple[str, str], ...]) -> list[dict[str, str]]:
        """The gap as structured event detail (kept structured so a reader can filter it)."""
        return [{"input": name, "producer": producer} for name, producer in gaps]

    def _failure_evidence(self, failed: BlockRuntimeError, runtime: BlockRuntime | None = None) -> dict[str, str]:  # blame: whitelist — 缺省即读 self.runtime，只为并发传入本块的 runtime
        """Why the block produced nothing -- including a check that rejected it.

        ``exit=degrade_single_agent`` with no further detail answers "it failed"
        and stops there, which is the phenomenon layer (``AGENTS §5.2``). A
        withheld candidate was rejected by a *named* constraint, and the judge still
        holds that verdict, so the report can say which rule and on what facts.
        """
        evidence = {"exit": failed.exit_reason, "errors": "; ".join(failed.errors)}
        judge = (runtime if runtime is not None else self.runtime).last_judge
        withheld = judge.last_verdict if judge is not None else None
        if withheld is not None and not withheld.ok:
            evidence["rejected_by"] = ", ".join(withheld.failed)
            if withheld.cause:
                # ★ `#44`: 检查器一致声明的原因（例如"判据命令自己没跑起来" ⇒ tool）。
                #   放进证据里，报告与归因都能看见，而不是只看到一个"runtime"标签。
                evidence["cause"] = withheld.cause
            for constraint_id, fact in sorted(withheld.evidence.items()):
                if constraint_id in withheld.failed:
                    evidence[constraint_id] = fact
        return evidence

    @staticmethod
    def _failed_commit_summary(exit_reason: str, evidence: Mapping[str, Any]) -> str:
        """A non-empty ``commit.json`` summary for a block that failed to submit.

        The artifact-on-disk failure path used to record ``""`` -- and that is the
        failure that matters most: the work was done, only the envelope was not.
        The empty summary taught the next reader nothing and made the failure
        unattributable. This keeps the ``failed: <exit>; rejected_by=...`` prefix
        the no-artifact path already had and appends each rejected constraint's
        own fact (judge id + the sentence the judge printed).
        """
        parts = [f"failed: {exit_reason}"]
        # ★ 记录补齐：`errors` 是 _failure_evidence 一定填的字段（exit_reason + 循环自己攒的
        #   错误文本），但这里原来只读 rejected_by —— 于是 fix_constraint 这类"没有 judge
        #   判决"的失败落盘只剩一句 "failed: abort"，原文被丢。只加记录，判定一个字不动。
        if evidence.get("errors"):
            parts.append(f"errors: {evidence['errors']}")
        rejected = [one for one in str(evidence.get("rejected_by") or "").split(", ") if one]
        if rejected:
            parts.append(f"rejected_by={', '.join(rejected)}")
            for constraint_id in rejected:
                fact = evidence.get(constraint_id)
                if fact:
                    parts.append(f"{constraint_id}: {fact}")
        return "; ".join(parts)

    @staticmethod
    def _verdict_commit_summary(verdict: Verdict) -> str:
        """Why a judged block failed, as ``<constraint id>: <facts>`` lines.

        The judge is the party that declares the rejection, so its own ids and
        facts are written into the trace verbatim (never re-derived downstream).
        """
        lines = [f"failed: {', '.join(str(one) for one in verdict.failed) or 'unspecified'}"]
        for constraint_id in verdict.failed:
            fact = verdict.evidence.get(constraint_id)
            if fact:
                lines.append(f"{constraint_id}: {fact}")
        return "\n".join(lines)

    def _block_rows(self, plan: SplitPlan) -> tuple[Mapping[str, Any], ...]:
        return tuple(
            {
                "block": spec.block_id,
                "dimension": spec.dimension,
                "needs": sorted(capability.value for capability in spec.needs),
                "partition": spec.partition,
            }
            for spec in self._block_specs(plan)
        )

    @staticmethod
    def _matching_view(assembly: AssemblyReport) -> Mapping[str, Any]:
        """The §6.8 needs<->provides outcome, or an explicit "not evaluated"."""
        matched = assembly.matched
        if matched is None:
            return {"evaluated": False, "reason": "no worker pool was declared"}
        return {
            "evaluated": True,
            "assignments": [
                {"block": a.block_id, "worker": a.worker_id, "surplus": [c.value for c in a.surplus]}
                for a in matched.assignments
            ],
            "issues": [{"issue": str(i.issue), "block": i.block_id, "detail": i.detail} for i in matched.issues],
        }

    def _aggregate(self, decisions: list[Convergence], *, cross_block: Classification | None = None) -> Convergence:
        if not decisions:
            return Convergence(decision=ConvergeDecision.ARBITRATE, note="no block produced a candidate")
        worst = max(decisions, key=lambda c: _DECISION_ORDER.index(c.decision))
        merged = Classification(
            blind_spots=tuple(item for c in decisions for item in c.classification.blind_spots),
            conflicts=tuple(item for c in decisions for item in c.classification.conflicts)
            + tuple(cross_block.conflicts if cross_block is not None else ()),
            definition_mismatches=tuple(item for c in decisions for item in c.classification.definition_mismatches)
            + tuple(cross_block.definition_mismatches if cross_block is not None else ()),
        )
        # ★ 真冲突的处置是【记录】（`ConvergeDecision.RECORD_CONFLICT`），不是"当无事发生"：
        #   它只在比当前最坏决策更靠后时抬上去，绝不把更重的决策降下来。
        decision = worst.decision
        if cross_block is not None and cross_block.conflicts:
            recorded = ConvergeDecision.RECORD_CONFLICT
            if _DECISION_ORDER.index(recorded) > _DECISION_ORDER.index(decision):
                decision = recorded
        return Convergence(
            decision=decision,
            verdicts=tuple(v for c in decisions for v in c.verdicts),
            classification=merged,
            note=worst.note,
        )

    def _attribute(self, outcome: AssemblyOutcome) -> tuple[Attribution | None, tuple[str, ...]]:
        if outcome.passed:
            return None, ()
        failure = f"assembly failed on {len(outcome.failed_blocks)} block(s)"
        result = attribute(failure, self.event_log.events, experiment=Experiment.NOT_RUN)
        self.event_log.record(
            kind="attribute",
            task_id=self.document.contract.task_id,
            worker_id="runner",
            at=self.epoch(),
            ok=result.blame is not None,
            detail={"blame": result.blame, "confidence": result.confidence},
        )
        actions = actions_for(result.blame) if result.blame is not None else ()
        return result, tuple(actions)

    def _attribution_view(self, attribution: Attribution | None, actions: tuple[str, ...]) -> Mapping[str, Any] | None:
        if attribution is None:
            return None
        return {
            "failure": attribution.failure,
            "blame": attribution.blame,
            "confidence": attribution.confidence,
            "experiment": attribution.experiment,
            "actions": list(actions),
            "evidence": [f"{event.kind}({event.worker_id})" for event in attribution.evidence],
        }

    def _metrics(self) -> Mapping[str, Any]:
        tool = tool_metrics(self.event_log.events)
        text = text_tool_call_metrics(self.event_log.events)
        return {
            "tool.calls": tool.calls,
            "tool.call_accuracy": tool.call_accuracy,
            "tool.argument_correctness": tool.argument_correctness,
            "tool.task_success_rate": tool.task_success_rate,
            "tool.failure_recovery_rate": tool.failure_recovery_rate,
            # ★ 文本形式工具调用：单独一格（**不并进 `tool.calls`** —— 它不是一个动作，
            #   也不是"没想调"）。`chars` 是烧掉的正文长度，用来量这层损耗。
            "text.tool_calls": text.calls,
            "text.tool_call_chars": text.chars,
            # ★ No delivery number: it needs labelled outcomes, and none were
            #   supplied. 0/0 would print as 0.0 and read as "nothing worked".
            "delivery": "not evaluated (no labelled outcomes were supplied)",
            "blame_actions": {str(blame): list(actions) for blame, actions in BLAME_ACTIONS.items()},
        }

    def _note_gate(
        self, subtask: Subtask, ok: bool, detail: Mapping[str, Any], event_log: EventLog | None = None  # blame: whitelist — 缺省即用 self.event_log，只为并发注入 per-block log
    ) -> None:
        """Record one block's outcome on the structured event stream.

        ``gate_check`` is the only kind that fits a block outcome: the event
        vocabulary is fixed by ``agentloop/events.py`` and inventing a new kind
        would be a change to the runtime, not to the wiring.
        """
        (event_log if event_log is not None else self.event_log).record(
            kind="gate_check",
            task_id=self.document.contract.task_id,
            worker_id=subtask.id,
            at=self.epoch(),
            ok=ok,
            detail=dict(detail),
        )
