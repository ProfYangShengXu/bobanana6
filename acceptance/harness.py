"""把一道验收题跑成一份 :class:`AcceptanceReport`（`实现规格.md §14`）。

三条结构纪律在这里落地：

  * **只把 `input/` 交给系统** —— `truth/` 是判分器读的，运行期从不传进去。
    不隔离时「模型没答对」和「模型偷看了」分不开。
  * **三口径分开** —— 块级通过率 / 装配是否通过 / 归因准确率，各报各的。
  * **出口覆盖要声明** —— 从运行结果里认出走过哪些出口，其余的显式记 `not_hit`。

★ 这里不做判定：判定在 `core/`。本模块只负责「跑什么、怎么读结果」。
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .judge import AcceptanceReport, coverage_from_exits
from .truth import TruthVerdict, compare_rows, load_truth

__all__ = [
    "CommitMismatch",
    "TaskRun",
    "UnknownCommit",
    "pin_commit",
    "run_task",
    "workspace_seeded",
]

#: 这个验收集所在的仓库根 —— `pin_commit` 在这里解析 hash。
REPO = Path(__file__).resolve().parents[1]


#: ★ 规格 ③ 的读数口：这一跑的工作区**实际**播了哪些相对路径。
#: 只读不判 —— 谁都可以用它断言"checks/ 不在里面"。
_WORKSPACE_SEEDED: dict[Path, tuple[str, ...]] = {}


def workspace_seeded(workspace_dir: str | Path) -> tuple[str, ...]:
    """This run's workspace copy list (empty = nothing was copied)."""
    return _WORKSPACE_SEEDED.get(Path(workspace_dir), ())


class UnknownCommit(RuntimeError):
    """The requested commit hash is not in this repository."""


class CommitMismatch(RuntimeError):
    """The working tree is not at the commit the caller asked to verify."""


def pin_commit(at_commit: str, *, repo: Path | None = None) -> str:
    """★ 验收跑在**要交付的那一版**上，不是"当前工作区"（规格 §0.5③：跑错版本 = 白验）。

    fail-closed 的形态：不认识的 hash ⇒ 具名拒；HEAD 不是它 ⇒ **也**具名拒。
    刻意**不**自动 checkout：本 harness 在进程内 import 被测模块（`from bobanana6 import cli`），
    自动切换工作树会造成"看的是 A 版、跑的是 B 版"——那比不验还坏。要么你在那一版上跑，
    要么它具名拒。
    """
    root = Path(repo) if repo is not None else REPO
    # ★ 这个仓库挂在 Windows 挂载点上，git 默认会以"可疑属主"拒答 —— 与仓库里其它
    #   git 调用同一条豁免（`-c safe.directory=*`），不是放宽什么权限。
    safe = ["git", "-c", "safe.directory=*", "-C", str(root)]
    resolved = subprocess.run(
        [*safe, "rev-parse", "--verify", "--quiet", f"{at_commit}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    sha = resolved.stdout.strip()
    if resolved.returncode != 0 or not sha:
        raise UnknownCommit(f"unknown commit {at_commit!r}: not found in {root}")
    head = subprocess.run(
        [*safe, "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if head != sha:
        raise CommitMismatch(
            f"asked to verify {sha[:12]}, but the working tree is at {head[:12] or '(no HEAD)'}; "
            "check out that commit first — this harness runs in-process, so it can only verify "
            "the tree it is actually running"
        )
    return sha

#: 从运行结果里认得出的出口 → 结果里长什么样。
#: ★ 认不出的一律不写进 coverage（宁可不声明，也不发明一个没被走到的出口）。
_EXIT_FROM_REASON: Mapping[str, str] = {
    "degrade_single_agent": "degrade_single",
    "declined": "decline",
    "abort": "abort",
    "reshard": "reshard",
    # ★ `retry` / `retry_after_error` 是 loop 的**续跑**理由（`PhaseResult.cont`），
    #   不是终态：下一轮会把 `exit_reason` 覆盖掉，预算用尽时是 `budget_exhausted`。
    #   这两条映射今天【到不了】（见 tests/test_agentloop_loop.py 里的看门狗）——
    #   留着是因为词表按 `RecoveryAction` 对齐；真要收 `retry_local`，得先让运行期
    #   把它记成"发生过一次重试"（那是壳的改动，不是采集的改动）。
    "retry": "retry_local",
    "retry_after_error": "retry_local",
}

#: ★ `#30`：**计划层**的出口。`refuse_split` / `single_agent` 不是 run 级 exit、也不在
#: 任何块 verdict 里 —— 它们由切分决策产生（`SplitPlan.decision` / `.fallback`）。
#: 只读 run 级与块级时，这两条出口【结构上不可能出现】——那不是"没走到"，是"没被读"。
_PLAN_EXITS: Mapping[str, str] = {
    "refuse_split": "refuse_split",
    "single_agent": "single_agent",
}


@dataclass(frozen=True)
class TaskRun:
    """One acceptance task's outcome, judged."""

    task: str
    report: AcceptanceReport
    #: The gate that refused the run before any worker started, if any.
    refused: str | None = None
    #: ★ `#44`: the codes that gate named (empty when nothing was refused).
    refused_codes: tuple[str, ...] = ()
    plan_shape: str = ""
    blocks: tuple[str, ...] = ()
    verdicts: Mapping[str, Any] = field(default_factory=dict)
    #: ★ What each block actually produced -- kept so a test can read the artifact
    #: (e.g. prove a value was normalised) instead of inferring it from a verdict.
    candidates: Mapping[str, Any] = field(default_factory=dict)
    #: ★ 三层 CI 门的输入（`services/ci.py`）：跑测**实际用的**计划 / 约束包 / 本体 / 快照。
    #: `None` = 这次跑没有可判的东西（例如在装配点之前就被拒了）。
    #: 由 harness 从 `RunResult` 顺手带出来，比让 CI 数据层**重新推导**一遍计划可信。
    plan: Any = None
    bundle: Any = None
    ontology: Any = None
    snapshots: Mapping[str, Any] = field(default_factory=dict)
    assembly_codes: tuple[str, ...] = ()
    snapshot_refs: tuple[str, ...] = ()
    #: ★ The paths handed to the system -- so a test can prove `truth/` was not among them.
    inputs_given: tuple[str, ...] = ()
    #: ★ The fourth reading, kept apart from the three axes: is the answer *right*?
    truth: TruthVerdict | None = None
    #: ★ `#33`: the workspace this run wrote code into (``None`` unless asked for).
    workspace: Path | None = None
    #: ★ `#43`: where the inheritance guard dropped its observations (``None`` unless asked for).
    observations_dir: Path | None = None
    #: ★ 这次验收被钉在哪个 commit 上（`at_commit` 给的；空 = 没钉）。
    pinned_commit: str = ""


def _materialise(task_dir: Path) -> None:
    """Run the task's generator, if it has one. Input and truth land in separate dirs."""
    generator = task_dir / "generate.py"
    if not generator.is_file():
        return
    spec = importlib.util.spec_from_file_location(f"_acceptance_generate_{task_dir.name}", generator)
    if spec is None or spec.loader is None:  # pragma: no cover - a broken generator is a broken task
        raise ImportError(f"cannot load {generator}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.generate()


def _exits_from_run(result: Any) -> set[str]:
    """这一跑真正走过哪些出口 —— **三层信号合起来**才算完整（`#30` 量的）。

    * **run 级** —— `ok`（装配过 + 全部块合格）与 `exit_reason`（`passed` / `declined` / `failed`）；
    * **块级** —— 每个 verdict 的 `evidence["exit"]`（loop 的终态理由，含具名门）；
    * **计划层** —— `SplitPlan.decision` / `.fallback`（`refuse_split` / `single_agent`）。

    ★ 缺了第三层时，「该不该拆」这条判据走得再真也进不了图 —— `#25` 修好的
    `refuse_split` / `single_agent` 因此在那之前的每一张图上都是 `not_hit`。
    """
    seen: set[str] = set()
    if result.ok:
        seen.add("deliver")
    run_reason = str(getattr(result, "exit_reason", ""))
    if run_reason in _EXIT_FROM_REASON:
        seen.add(_EXIT_FROM_REASON[run_reason])
    for verdict in result.verdicts.values():
        reason = str(verdict.evidence.get("exit", ""))
        mapped = _EXIT_FROM_REASON.get(reason)
        if mapped is not None:
            seen.add(mapped)
    plan = getattr(result, "plan", None)
    if plan is not None:
        for name in (getattr(plan, "decision", ""), getattr(plan, "fallback", "")):
            mapped = _PLAN_EXITS.get(str(name))
            if mapped is not None:
                seen.add(mapped)
    return seen


def _contract_sources(task_dir: Path, task_file: str = "task.yaml") -> tuple[str, ...]:
    """The declared source refs of the task, read for the degradation note only."""
    import yaml

    document = yaml.safe_load((task_dir / task_file).read_text(encoding="utf-8"))
    return tuple(str(row.get("ref", "")) for row in (document.get("sources", ()) or ()) if isinstance(row, dict))


def _contract_locators(task_dir: Path, task_file: str = "task.yaml") -> tuple[str, ...]:
    """The declared source **addresses** — the only things the workspace copies.

    ★ 规格 ③：工作区原来整目录拷 `input/`，连 `input/checks/test_outputs.py`（官方判分器）
    一起拷进去 ⇒ 块一个 `ls -R input/` 就看见判分器了（实测：8 轮里有块直接 cat 它，
    而那与块级通过数改善同步发生 ⇒ 变量混在一起，那段读数无法归因）。

    改成按 **locator 逐个拷**（保持同样的相对路径），`checks/` 不在 sources 里 ⇒ 自然不拷。
    ★ 如果某道题的 `input/` 里某个文件是需要的，那它**该被声明为 source** ——
    这是契约的责任，不是拷目录的理由。
    """
    import yaml

    document = yaml.safe_load((task_dir / task_file).read_text(encoding="utf-8"))
    rows = document.get("sources", ()) or ()
    return tuple(
        str(row.get("locator", "")) for row in rows if isinstance(row, dict) and row.get("locator")
    )


def _auto_ontology(task_dir: Path, task_file: str = "task.yaml") -> Path:
    """缺 ``ontology.yaml`` 时，按**契约声明的产出字段**生成一份兜底本体。

    ★ 为什么不是「跳过 concept_mapped 检查」：那条检查问的是「产出字段能不能挂到
      共享语义上」。跳过它等于把"没有语义"判成"语义没问题"，而缺本体时该承认的是
      "还没声明语义"——所以这里做的是**从契约里能读到的东西推一份**：每个交付物的
      每个字段就是一个概念，字段名即概念 id，`map_field` 精确匹配，切分门自然通过。

    ★ 为什么写在 `_run/` 而不是契约目录：这是跑出来的派生物，不是用户写的输入；
      放 `_run/` 与 trace / snapshots 同层，删 `_run` 就干净了。
    """
    declared = task_dir / "ontology.yaml"
    if declared.is_file():
        return declared

    import yaml

    document: dict = {}
    try:
        document = yaml.safe_load((task_dir / task_file).read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 - 读不出来就交给 loader 的兜底
        return declared

    lines: list[str] = [
        "# 自动生成：契约目录里没有 ontology.yaml，概念取自交付物 schema 的字段名。",
        "domain: auto-derived",
        'version: "0"',
        "concepts:",
    ]
    seen: set[str] = set()
    for row in document.get("deliverables") or ():
        schema = (row or {}).get("schema") if isinstance(row, dict) else None
        if not isinstance(schema, dict):
            continue
        for field, kind in schema.items():
            name = str(field).strip()
            if not name or name in seen:
                continue
            seen.add(name)
            concept_kind = "measure" if str(kind).lower() in {"int", "float", "number"} else "attribute"
            lines.append(f"  {name}: {{label: {name}, kind: {concept_kind}}}")
    if not seen:
        return declared

    auto = task_dir / "_run" / "ontology.auto.yaml"
    auto.parent.mkdir(parents=True, exist_ok=True)
    auto.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return auto


def _contract_deliverables(task_dir: Path, task_file: str = "task.yaml") -> tuple[str, ...]:
    """The declared deliverable paths — read to **prepare the workspace**, nothing else.

    ★ 用途只有一个：工作区播种时按它们建好父目录（见 ``run_task`` 里的注记）。
    ★ 读不到就返回空 —— 这不是判定，缺了只影响"目录先建好"这个便利，
      不许因此让任何一跑失败。
    """
    import yaml

    try:
        document = yaml.safe_load((task_dir / task_file).read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 - 准备工作，读不出来就不建
        return ()
    rows = document.get("deliverables") or ()
    if not isinstance(rows, (list, tuple)):
        return ()
    names: list[str] = []
    for row in rows:
        name = str((row or {}).get("name", "")) if isinstance(row, dict) else str(row or "")
        if name and not name.startswith(("/", "\\")) and ".." not in Path(name).parts:
            names.append(name)
    return tuple(names)


def run_task(
    task_dir: str | Path,
    *,
    client: Any = None,
    env: Mapping[str, str] | None = None,
    strategy: str = "source",
    expected_blame: str | None = None,
    offline: bool = False,
    concurrency: int | None = None,
    parallel: int | None = None,
    task_file: str = "task.yaml",
    workspace: bool = False,
    workspace_seed: Callable[[Path], None] | None = None,
    observe: bool = False,
    max_calls: int | None = None,
    max_wall_s: int | None = None,
    at_commit: str | None = None,
) -> TaskRun:
    """Run one acceptance task through the real assembly point.

    ``client`` exists for the deterministic mechanism tests: it is substituted *at*
    ``cli.build_client`` (the single construction site) rather than by reaching
    around the assembly point.

    ``task_file`` selects which contract file to run. It exists because a task
    directory can hold **several versions of the same question** and the interesting
    one is sometimes not ``task.yaml`` — e.g. the counterexample's
    ``party-task.yaml`` declares ``sources_share_state`` and is refused a split,
    while its ``task.yaml`` is the single-source counterpart. Without this knob the
    refusal could only be run *outside* the harness, so its exit never reached the
    coverage map（`#30`）.

    ``at_commit`` pins the verification to an exact revision: an unknown hash is
    refused by name, and so is a working tree that is not at that commit（见 `pin_commit`）。
    """
    from bobanana6 import cli
    from bobanana6.assemble_impl import RunRefused, RunResult

    pinned = pin_commit(at_commit) if at_commit is not None else ""
    base = Path(task_dir).resolve()
    _materialise(base)
    out = base / "_run" / "reports"
    # ★ `#33`: 代码类任务要有工作区 —— 它是 `input/` 的一份**可写**拷贝：冻结的测试文件、
    #   模块、接口都在里面，块只改自己写区里的那几个文件。播种在验收层（准备 fixture），
    #   写区守卫与冻结比对在壳里。
    workspace_dir = base / "_run" / "workspace"
    if workspace:
        shutil.rmtree(workspace_dir, ignore_errors=True)
        # ★ 保持与 locator 同一套相对路径：locator 写的是 `input/...`，工作区里也就是
        #   `<ws>/input/...` —— 冻结比对与写区检查都按这一条比较（不猜布局）。
        workspace_dir.mkdir(parents=True, exist_ok=True)
        # ★ 规格 ③：**只**拷契约声明的那些 locator 对应的文件，不整目录拷。
        #   题目原目录的 `input/` **一个字节都不动**（官方 checker 仍从那里读）。
        locators = _contract_locators(base, task_file)
        if locators:
            copied: list[str] = []
            for locator in locators:
                candidate = Path(locator)
                if candidate.is_absolute() or ".." in candidate.parts:
                    continue
                source = base / candidate
                if not source.is_file():
                    continue
                target = workspace_dir / candidate
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                copied.append(candidate.as_posix())
            workspace_seeded = tuple(copied)
        else:
            # 没有声明任何 locator ⇒ 不拷（也不整目录拷）。这一格是**声明驱动**的。
            workspace_seeded = ()
        _WORKSPACE_SEEDED[workspace_dir] = workspace_seeded
        # ★★ 工作区必须**能完成这道题**：契约声明的产物目录要先存在。
        #   实测（13f）：deliverables 是 `output/*.csv`，而块要生成一份 1681 行的
        #   CSV 只能靠 `shell.run` 跑个脚本（手写不了），于是 Python 里
        #   `df.to_csv('output/x.csv')` 直接
        #     `OSError: Cannot save file into a non-existent directory: 'output'`
        #   —— `files.write` 会自建父目录，`shell.run` **不会**。
        #   ⇒「块自己算、再落盘」这条路在**环境层面**就是断的；
        #     那是壳的账，不是模型的账（模型再怎么听话也写不出来）。
        #   ★ 按**契约自己声明的**交付物建目录，不特判任何题目。
        for name in _contract_deliverables(base, task_file):
            parent = (workspace_dir / name).parent
            if parent != workspace_dir:
                parent.mkdir(parents=True, exist_ok=True)
        if workspace_seed is not None:
            # ★ 反证钩子：播种之后、开跑之前动工作区（例如把测试改松）——
            #   "测试文件被改"必须在装配期被抓住，而不是靠没人去改。
            workspace_seed(workspace_dir)
    # ★ `#43`: 继承守卫的观测目录 —— 拒收时把"池子 + 交上来的行 + 逐键差异"落在这里。
    #   只落盘、不改判定；不开这个开关就【一个字节都不写】（既有读数不受影响）。
    observations_dir = base / "_run" / "observations"
    if observe:
        shutil.rmtree(observations_dir, ignore_errors=True)
        observations_dir.mkdir(parents=True, exist_ok=True)
    snapshots = base / "_run" / "snapshots"
    argv = [
        "run",
        str(base / task_file),
        "--ontology",
        str(_auto_ontology(base, task_file)),
        "--strategy",
        strategy,
        "--out",
        str(out),
        "--snapshots",
        str(snapshots),
    ]
    if max_calls is not None:
        # ★ 轮次上限跟着声明的 budget 走（`runtime.py` 的 `LoopConfig(max_turns=budget.max_calls)`），
        #   所以这一个开关同时管"多少次模型调用"和"多少轮"。
        argv.extend(["--max-calls", str(max_calls)])
    if max_wall_s is not None:
        # ★ 整跑总墙钟（`Budget.max_wall_s` 是**总闸**，见 `services/escalation.py`）。
        #   不传时 CLI 默认 3600 秒 —— 多块长任务会跑到一半被总闸掐掉，
        #   而掐掉时 reports/ 还没写，表现为"进程突然没了、找不到失败原因"。
        argv.extend(["--max-wall-s", str(max_wall_s)])
    if offline:
        argv.append("--offline")
    if workspace:
        argv.extend(["--workspace", str(workspace_dir)])
    if observe:
        argv.extend(["--observe-dir", str(observations_dir)])
    if concurrency is not None:
        # ★ The declared worker pool is a *deployment* fact, not a task property:
        #   a 20–40 block plan legitimately needs the deployment to say it can serve
        #   that concurrency, or the capability check reports ``capability_short``.
        argv.extend(["--concurrency", str(concurrency)])
    if parallel is not None:
        # ★ 执行旋钮（与 `--concurrency` 能力申报正交）：默认不传 = 串行。
        argv.extend(["--parallel", str(parallel)])
    previous = Path.cwd()
    if client is not None:
        original = cli.build_client
        cli.build_client = lambda args, source_env: client  # type: ignore[assignment]
    else:
        original = None
    os.chdir(base)  # the task's locators are relative to its own directory
    try:
        args = cli._parser().parse_args(argv)
        app = cli.build_app(args, env=dict(env or {}))
        try:
            result: RunResult | None = app.run()
            refused: str | None = None
        except RunRefused as refusal:
            result = None
            refused = refusal.gate
            refused_codes = tuple(refusal.codes)
        else:
            refused_codes = ()
    finally:
        os.chdir(previous)
        if original is not None:
            cli.build_client = original  # type: ignore[assignment]

    given = tuple(sorted(str(path.relative_to(base)) for path in (base / "input").glob("*")))
    if result is None:
        return TaskRun(
            task=base.name,
            report=AcceptanceReport(
                block_pass_rate=0.0,
                assembly_passed=False,
                attribution_accuracy=0.0,
                coverage=coverage_from_exits(()),
                notes=(f"the run was refused at the {refused!r} gate before any worker started",),
            ),
            refused=refused,
            refused_codes=refused_codes,
            inputs_given=given,
            workspace=workspace_dir if workspace else None,
            observations_dir=observations_dir if observe else None,
            pinned_commit=pinned,
        )

    exits = _exits_from_run(result)
    base_sources = _contract_sources(base, task_file)
    total = len(result.verdicts)
    passed = sum(1 for verdict in result.verdicts.values() if verdict.ok)
    accuracy = 0.0
    notes: list[str] = []
    if expected_blame is not None:
        actual = result.attribution.blame if result.attribution is not None else None
        accuracy = 1.0 if actual == expected_blame else 0.0
        notes.append(f"attribution: expected {expected_blame!r}, got {actual!r}")
    else:
        notes.append("attribution was not evaluated: no labelled failure was supplied")
    if exits and "decline" in exits:
        notes.append("a block declined (the third legal exit)")

    coverage = coverage_from_exits(exits)
    if "taint" not in exits:
        notes.append("taint: no tool failed repeatedly in this task")

    # ★ A06: a degraded run has to say so -- "we ran without source X" must not be
    #   something the reader only discovers by diffing the panel against the truth.
    if result.fetch_failures:
        missing = ", ".join(sorted(result.fetch_failures))
        notes.append(f"sources unavailable: {missing} ({len(result.fetch_failures)} of {len(base_sources)})")

    # ★ 第四条读数：与真值对照。它不进那三个维度（§15.6 禁单一总分），单独报。
    verdict_truth: TruthVerdict | None = None
    truth_path = base / "truth" / "truth.json"
    if truth_path.is_file():
        document = load_truth(base)
        deliverable = str(document.get("deliverable", ""))
        produced = next(
            (
                candidate.artifact(deliverable)
                for candidate in result.candidates.values()
                if candidate.artifact(deliverable) is not None
            ),
            None,
        )
        rows = [] if produced is None else [dict(row) for row in produced.rows]
        verdict_truth = compare_rows(rows, document)
        notes.append(verdict_truth.render())

    return TaskRun(
        task=base.name,
        report=AcceptanceReport(
            block_pass_rate=(passed / total) if total else 0.0,
            assembly_passed=result.assembly.passed,
            attribution_accuracy=accuracy,
            coverage=coverage,
            notes=tuple(notes),
        ),
        plan_shape=result.plan.shape,
        blocks=result.plan.subtask_ids,
        verdicts=dict(result.verdicts),
        candidates=dict(result.candidates),
        # ★ 三层的 CI 门（`services/ci.py`）要吃的正是这三样：计划、约束包、本体。
        #   它们已经在 `RunResult` 里了 —— 让 harness 顺手带出来，
        #   比让 CI 的数据层**重新推导**一遍计划更可信（重推会引入"跑的是 A、验的是 B"）。
        plan=result.plan,
        bundle=result.bundle,
        ontology=result.ontology,
        snapshots=dict(result.snapshots),
        assembly_codes=result.assembly.codes(),
        snapshot_refs=tuple(sorted(result.snapshots)),
        inputs_given=given,
        truth=verdict_truth,
        workspace=workspace_dir if workspace else None,
        observations_dir=observations_dir if observe else None,
        pinned_commit=pinned,
    )
