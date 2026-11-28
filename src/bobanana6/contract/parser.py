"""Parse a task contract into ``TaskContract`` + ``ConstraintBundle``.

The bundle is *compiled per plan* (``ConstraintSource``): a contract is written
before anything is cut, so per-block constraints can only exist once the blocks
do. :func:`parse_contract` produces the declarative document; :func:`compile_bundle`
turns it into a bundle for a concrete plan.

Two fields are load-bearing and are refused here rather than later:

  * ``Constraint.rationale`` -- the spec makes it mandatory, and a parser that
    let it through would push the failure into ``core``, far from the file that
    caused it;
  * ``ConstraintBundle.unmapped`` reasons -- an empty reason is the same as not
    declaring at all, which makes "the ontology does not cover this field"
    disappear silently.
"""

from __future__ import annotations

import codecs
import os
import re
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from graphlib import CycleError, TopologicalSorter
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from ..core.model import (
    COMPRESS_MODES,
    CUT_MODES,
    DEFAULT_LIMITS,
    DESC_MAX_CHARS,
    EOL_MODES,
    KNOWN_KINDS,
    MERGE_MODES,
    NODE_KINDS,
    Constraint,
    ConstraintGuide,
    ConstraintBundle,
    DeliverableField,
    DeliverableSpec,
    FieldSource,
    Limits,
    Node,
    SourceRef,
    SplitPlan,
    TaskContract,
)

__all__ = [
    "ContractDocument",
    "ContractParseError",
    "CoverageSpec",
    "compile_bundle",
    "parse_contract",
    "parse_contract_file",
]

_TOP_LEVEL_KEYS = frozenset(
    {
        "task_id",
        "goal",
        "version",
        "deliverables",
        "sources",
        "nodes",
        "notes",
        "constraints",
        "blind",
        "unmapped",
        "limits",
        # ★ 声明「哪份来源是题面」—— 题面全文要内联进每个块的 brief。
        "statement",
        # ★ ③: 声明"这些来源共享同一份状态"（多份局部视图 / 同一份账本）
        "sources_share_state",
        # ★ 内容检查的两个维度（来源 + 可见性）。声明的东西**必须有读者** ——
        #   见 `tests/test_ci_content.py::test_every_declared_top_level_key_has_a_reader`。
        "content_checks",
        # ★ 2026-10-20: 块内覆盖（第五道门）。声明了它 ⇒ 壳在切分之前跑一次预扫描、
        #   把项集冻住、并在块的 brief 里加上覆盖义务。★ 可选：不声明即一行不变。
        "coverage",
    }
)
_CONSTRAINT_KEYS = frozenset({"id", "kind", "target", "spec", "rationale"})

#: ★ `deliverables[].schema` 里一个字段声明的**唯一形状定义**：键集直接从
#: `DeliverableField` / `FieldSource` 这两个 dataclass 推导（与 `_limits` 用
#: `Limits.__dataclass_fields__` 同一做法），字段增删不会在这里留下一份手写副本。
#: 裸类型字符串（`{text: str}`）不走这张表 —— 它是「只声明了 type」的简写。
_FIELD_KEYS = frozenset(DeliverableField.__dataclass_fields__) - {"name"}
_FIELD_SOURCE_KEYS = frozenset(FieldSource.__dataclass_fields__)


class ContractParseError(ValueError):
    """A contract failure that names the file, the JSON path and the rule."""


CONTENT_SOURCES = ("external_runner", "invariants", "generate", "none")
#: 结果可见性（**独立于来源的第二个维度**）。默认 `sealed`：这是"能不能作弊"的开关，
#: 默认选错 ⇒ 整批读数作废（`设计原则.md` 原则四：默认必须 fail-closed）。
CONTENT_VISIBILITIES = ("sealed", "open")
DEFAULT_VISIBILITY = "sealed"

#: ★★ 来源的两种**取法**（`kind`）：
#:
#:     ""/"file"   已知位置 —— `locator` 是确定的地方，`SourcePort.fetch` 取回来
#:     "research"  还没定位 —— `question` 是要找什么，`seeds` 是起点（不是范围）
#:
#: ★ 空串（= 已知位置）是缺省值，也是 fail-closed 的那一侧：
#:   既有契约一个字不改，行为逐字不变。
SOURCE_KINDS = ("", "file", "research")
SOURCE_KIND_RESEARCH = "research"


@dataclass(frozen=True)
class ContentChecks:
    """这道题的**内容检查**怎么定、结果给不给块看（两个独立维度，都在契约里声明）。

    ★ 为什么两个维度独立：来源回答"检查从哪来"，可见性回答"结果去哪"，
    四种组合各有意义（测试×外部 / 测试×生成 / 工程×外部 / 工程×生成）。

    ★ `declared=False` 不是"没有内容检查"，而是"**没有声明**" —— 调用时具名拒
    （`content_checks_not_declared`）。"没有"必须由 `none: true` 显式说出。
    """

    declared: bool = False
    external_runner: Mapping[str, Any] | None = None
    invariants: tuple[Mapping[str, Any], ...] = ()
    #: ★★ **这份产物会被怎么消费**（逐字段机器比对 / 容差多大 / 非数值严格相等）。
    #: 与 `invariants` 回答的是**两个问题**：判据说"值该满足什么"，
    #: 这里说"产物会被怎么对待"。13f 官方 checker 实测：这两样都没送达时，
    #: 块级判定 8/8 全绿、官方 47/51（数值只留 7 位有效数字、多值字段拼成 `A-B`）。
    #: ★ 判分器的**实现细节**（分隔符白名单、哪列开恩）**不进这里** —— 塞进来就是偷看口。
    #: ★ 刻意**不算**一个"检查来源"（不进 `CONTENT_SOURCES`）：声明了比对方式
    #:   但一个检查都没声明，仍然该具名拒 —— 它们回答的不是同一个问题。
    comparisons: tuple[Mapping[str, Any], ...] = ()  # blame: fail-closed — 省略即"不知道会被怎么比对"⇒一条要求都不加（既有读数一字不变）
    generate: bool = False
    none: bool = False
    visibility: str = DEFAULT_VISIBILITY
    #: ★ 可见性是**显式声明的**还是**默认来的** —— 行为一样（都是 sealed），
    #: 但这个字段让读者不会被默认值静默误导（"默认要能说出来"）。
    visibility_defaulted: bool = True  # blame: fail-closed — 未声明可见性即按 sealed 记（作弊开关闭合）；`True` 是说"这个 sealed 是默认来的"，不假装是显式声明

    @property
    def sources(self) -> tuple[str, ...]:
        found = []
        if self.external_runner is not None:
            found.append("external_runner")
        if self.invariants:
            found.append("invariants")
        if self.generate:
            found.append("generate")
        if self.none:
            found.append("none")
        return tuple(found)


@dataclass(frozen=True)
class CoverageSpec:
    """块内覆盖（第五道门）的声明。

    ★ `axis` 是这次唯一的**新概念**：这份产物要逐项交代的"项"是什么
      （公司 / 题 / 阶段 / 需求点 / 错误码 / 关键事实）。它必须是**材料里客观存在**的
      东西，不是模型主观划分的 —— 否则分母就是模型自己编的，覆盖判定没有意义。

    ★ `deliverable` 回答"这份清单管哪份产物"。规格里的写法是一份产物配一段
      `coverage`；一道题有多份产物时，不点名就等于让壳替作者猜分母 —— 猜错会
      把"题库里少了两道题"记到"JD 矩阵"头上。所以多产物时不点名**具名拒**。
    """

    deliverable: str
    axis: str
    source: str
    alias: tuple[str, ...] = ()  # blame: fail-closed — 认不出别名只会少算命中，方向收紧
    threshold: float = 0.65  # blame: fail-closed — 缺省 0.65 是实测的通过线；调高才放宽，缺省不放宽
    #: 独立数出来的项数下界（`0` = 让壳去独立数一遍）。★ 这是本实现加的可选项，
    #: 只用来**收紧**清单可信性判定：给了就用它做 `len(checklist) >= expected*0.8`
    #: 的下界；不给就由预扫描的第二遍枚举给出。它不是"覆盖率阈值"，两件事别混。
    expected_count: int = 0  # blame: fail-closed — 0 不是'不查'，是'由独立枚举给下界'（比作者手填更严）


@dataclass(frozen=True)
class ContractDocument:
    """The declarative half: a task plus constraints that are not yet per-block."""

    contract: TaskContract
    version: int = 1
    #: ★ 任务声明的「哪份来源是**题面**」—— 一个已声明的 source ref；空 = 不声明。
    #: 题面全文会被内联进**每个块**的 brief（`produce.py::_statement_entry`），
    #: 而不是让八个块各自去取、各自理解。
    statement: str = ""
    hard: tuple[Constraint, ...] = ()
    soft: tuple[Constraint, ...] = ()
    blind: tuple[str, ...] = ()
    unmapped: tuple[tuple[str, str], ...] = ()
    limits: Limits = DEFAULT_LIMITS
    #: ★ 内容检查的两个维度：来源（从哪来）+ 可见性（可不可见）。见 `ContentChecks`。
    content_checks: ContentChecks = field(default_factory=ContentChecks)
    #: ★ 2026-10-20: 块内覆盖。`None` = 这道题没声明 ⇒ **不跑预扫描，行为完全不变**
    #: （向后兼容的那一侧）。声明了就必须成形成功，否则 `coverage_malformed` 具名拒。
    #: ★ 一条声明一项目标产物；一道题可以有多条（JD 矩阵按"公司"、题库按"题"）。
    coverage: tuple[CoverageSpec, ...] = ()  # blame: fail-closed — 空元组 = 未声明 ⇒ 不跑预扫描，行为逐字不变


def _fail(source: str, path: str, message: str, rule: str) -> None:
    raise ContractParseError(f"{source}:{path}: {message} (rule: {rule})")


def _is_absolute_path(text: str) -> bool:
    return text.startswith("/") or (len(text) > 1 and text[1] == ":")


def _normalize_declared_path(
    raw: str,
    workspace: str | Path | None,
    *,
    source: str,
    path: str,
) -> str:
    """One declared output path -> the single accepted form: workspace-relative.

    ★ 缺陷 A 的修法（`bb6-现场记录-与工具修复-v1.md` B1）：契约的 deliverable /
    output 若是**绝对路径且以 workspace 为前缀**，规范化为相对路径；不在前缀内
    一律报错（不许猜）。brief 里从此只有一种说法，模型不用在两种写法之间试。

    ★ 不做字符串前缀判断：那会把 ``/app2/x`` 当成 ``/app`` 里面的路径。按路径段
    比较（``/app/`` 前缀），与 ``services/workspace.py::relative_parts`` 的归一规则一致。
    """
    text = str(raw).strip().replace("\\", "/")
    if not text:
        _fail(source, path, "the declared path is empty", "path")
    if not _is_absolute_path(text):
        parts = tuple(part for part in text.split("/") if part not in ("", "."))
        if not parts:
            _fail(source, path, f"{raw!r} names the workspace root, not a file", "path")
        if any(part == ".." for part in parts):
            _fail(source, path, f"{raw!r} escapes the workspace", "path")
        return "/".join(parts)
    if workspace is None or not str(workspace).strip():
        _fail(
            source,
            path,
            f"{raw!r} is absolute, but no workspace was declared; "
            "only a workspace-relative path can be accepted",
            "path",
        )
    workspace_text = os.path.normpath(str(workspace)).replace("\\", "/").rstrip("/")
    candidate = os.path.normpath(text).replace("\\", "/")
    if workspace_text and candidate == workspace_text:
        _fail(source, path, f"{raw!r} names the workspace root, not a file", "path")
    prefix = f"{workspace_text}/" if workspace_text else "/"
    if not candidate.startswith(prefix):
        _fail(
            source,
            path,
            f"{raw!r} is absolute and not under the workspace {workspace_text!r}; "
            "refusing to guess a relative path",
            "path",
        )
    relative = candidate[len(prefix) :]
    parts = tuple(part for part in relative.split("/") if part not in ("", "."))
    if not parts or any(part == ".." for part in parts):
        _fail(source, path, f"{raw!r} is not a legal workspace-relative file path", "path")
    return "/".join(parts)


def _normalize_deliverable_names(
    data: Mapping[str, Any],
    workspace: str | Path | None,
    source: str,
) -> dict[str, str]:
    """Relativise every declared deliverable name in place; return ``{original: normalized}``.

    The rename map is what lets dependent fields (``depends_on`` / constraint
    ``target`` / ``coverage.deliverable``) point at the same normalized name instead
    of silently becoming orphans.
    """
    raw_items = data.get("deliverables")
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        return {}
    renames: dict[str, str] = {}
    for index, item in enumerate(raw_items):
        if not isinstance(item, Mapping):
            continue
        name = item.get("name")
        if isinstance(name, str) and name:
            renames[name] = _normalize_declared_path(
                name, workspace, source=source, path=f"$.deliverables[{index}].name"
            )
    if not renames:
        return {}
    for index, item in enumerate(raw_items):
        if not isinstance(item, Mapping):
            continue
        name = item.get("name")
        if isinstance(name, str) and name in renames:
            item["name"] = renames[name]  # type: ignore[index]
        depends_on = item.get("depends_on")
        if isinstance(depends_on, Sequence) and not isinstance(depends_on, (str, bytes)):
            item["depends_on"] = [  # type: ignore[index]
                renames.get(str(entry), str(entry)) for entry in depends_on
            ]
    return renames


def _load(text: str, source: str) -> Mapping[str, Any]:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"{mark.line + 1}:{mark.column + 1}" if mark is not None else "<unknown>"
        problem = getattr(exc, "problem", None) or str(exc).strip()
        raise ContractParseError(f"{source}:{where}: YAML parse error: {problem}") from exc
    if not isinstance(data, Mapping):
        _fail(source, "$", "the contract must be a mapping", "type")
    unknown = sorted(set(data) - _TOP_LEVEL_KEYS)
    if unknown:
        _fail(source, "$", f"unknown top-level keys {unknown!r}", "additionalProperties")
    return data


def _fields(
    raw: Mapping[Any, Any],
    source: str,
    path: str,
    *,
    declared_sources: frozenset[str],
) -> dict[str, DeliverableField]:
    """`deliverables[].schema` -> ``{field name: declaration}``.

    Two legal spellings, one shape:

      * a bare type name -- ``{text: str}`` -- is the historical form and stays
        legal; it becomes a field that declares only its type. Every contract
        written before this existed keeps parsing (and keeps its payload).
      * a mapping -- ``{CUSIP: {type: str, domain: ..., granularity: ...,
        source: {ref: infotable, locator: CUSIP}}}`` -- declares the extra facts.

    A ``source.ref`` that is not one of the contract's declared sources is a
    contract error here, next to the file, not a silent dangling reference.
    """
    fields: dict[str, DeliverableField] = {}
    for raw_name, raw_value in raw.items():
        if not isinstance(raw_name, str) or not raw_name:
            _fail(source, f"{path}.<name>", "field names must be non-empty strings", "required")
        field_path = f"{path}.{raw_name}"
        if isinstance(raw_value, str):
            fields[raw_name] = DeliverableField(name=raw_name, type=raw_value)
            continue
        if not isinstance(raw_value, Mapping):
            _fail(source, field_path, "a field must be a type name or a declaration mapping", "type")
        unknown = sorted(str(key) for key in set(raw_value) - _FIELD_KEYS)
        if unknown:
            _fail(source, field_path, f"unknown field keys {unknown!r}", "additionalProperties")
        dtype = raw_value.get("type")
        if not isinstance(dtype, str) or not dtype:
            _fail(source, f"{field_path}.type", "type must be a non-empty string", "required")
        fields[raw_name] = DeliverableField(
            name=raw_name,
            type=dtype,
            domain=_optional_text(raw_value.get("domain"), source, f"{field_path}.domain"),
            granularity=_optional_text(raw_value.get("granularity"), source, f"{field_path}.granularity"),
            source=_field_source(raw_value.get("source"), source, field_path, declared_sources=declared_sources),
        )
    return fields


def _optional_text(raw: Any, source: str, path: str) -> str:
    """An optional declaration string; absent or ``None`` = not declared."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        _fail(source, path, "must be a string", "type")
    return raw


def _field_source(
    raw: Any,
    source: str,
    path: str,
    *,
    declared_sources: frozenset[str],
) -> FieldSource | None:
    """`source: {ref, locator}` -- the carrier one field's values come from."""
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        _fail(source, f"{path}.source", "source must be a mapping", "type")
    unknown = sorted(str(key) for key in set(raw) - _FIELD_SOURCE_KEYS)
    if unknown:
        _fail(source, f"{path}.source", f"unknown source keys {unknown!r}", "additionalProperties")
    ref = raw.get("ref")
    if not isinstance(ref, str) or not ref:
        _fail(source, f"{path}.source.ref", "ref must be a non-empty string", "required")
    if ref not in declared_sources:
        _fail(
            source,
            f"{path}.source.ref",
            f"{ref!r} is not a declared source",
            "source",
        )
    return FieldSource(ref=ref, locator=_optional_text(raw.get("locator"), source, f"{path}.source.locator"))


def _deliverables(
    data: Mapping[str, Any], source: str, *, declared_sources: frozenset[str]
) -> tuple[DeliverableSpec, ...]:
    raw_items = data.get("deliverables")
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)) or not raw_items:
        _fail(source, "$.deliverables", "at least one deliverable is required", "required")
    for index, raw in enumerate(raw_items):
        if not isinstance(raw, Mapping) or not isinstance(raw.get("name"), str) or not raw["name"]:
            _fail(source, f"$.deliverables[{index}].name", "deliverable name must be a non-empty string", "required")
    #: ★ 层次切分：先收齐名字，再校验依赖 —— 声明了一个不存在的产物是**契约错误**，
    #: 在文件旁边当场报（与 `#32` 的 encoding/eol 同一条纪律），不留到运行期才炸。
    names = {str(raw["name"]) for raw in raw_items}
    deliverables: list[DeliverableSpec] = []
    for index, raw in enumerate(raw_items):
        path = f"$.deliverables[{index}]"
        name = str(raw["name"])
        schema = raw.get("schema", {})  # blame: fail-open — ★该改：缺字段声明 ⇒ 空 schema ⇒ schema checker 无从收紧；这里只是把"没声明"如实记成空
        if not isinstance(schema, Mapping):
            _fail(source, f"{path}.schema", "deliverable schema must be a mapping", "type")
        fields = _fields(schema, source, f"{path}.schema", declared_sources=declared_sources)
        required = raw.get("required", True)  # blame: fail-closed — 缺声明即"必须有"，方向保守
        if not isinstance(required, bool):
            _fail(source, f"{path}.required", "required must be a boolean", "type")
        depends_on = _depends_on(raw.get("depends_on", ()), source, path, name=name, names=names)  # blame: fail-open — ★该改：缺声明 ⇒ 没有依赖链 ⇒ 分层/接口检查都无从谈起，切分器照样扇出
        #: ★★ 期望体量：契约声明的"这份交付物本身至少要写多少字符"。缺声明 = 0，
        #: 写块就收不到任何产出指令（fail-closed，行为与改动前逐字相同）。
        #: 校验定在文件旁边：不是整数 / 负数当场拒，不留到切分或运行时才炸。
        min_chars = raw.get("min_chars", 0)  # blame: fail-closed — 0 = 未声明  # blame: fail-closed — 缺声明即 0（未声明）⇒ 不下发产出指令，不凭空压一个体量
        if isinstance(min_chars, bool) or not isinstance(min_chars, int):
            _fail(source, f"{path}.min_chars", "min_chars must be an integer", "type")
        if min_chars < 0:
            _fail(source, f"{path}.min_chars", "min_chars must be >= 0", "minimum")
        #: ★ spec 03：交付物形态。缺声明 = table（老契约逐字不变）。
        kind = raw.get("kind", "table")  # blame: fail-closed — 缺声明即 table，老契约行为逐字不变
        if kind not in ("table", "document"):
            _fail(source, f"{path}.kind", "kind must be 'table' or 'document'", "enum")
        doc_path = raw.get("path", "")  # blame: fail-closed — 缺省空；kind=document 时下面当场拒，不留到运行期
        if not isinstance(doc_path, str):
            _fail(source, f"{path}.path", "path must be a string", "type")
        if kind == "document":
            if not doc_path.strip():
                _fail(source, f"{path}.path", "kind=document requires a non-empty path", "required")
            if ".." in Path(doc_path.replace("\\", "/")).parts or doc_path.startswith(("/", "\\")):
                _fail(source, f"{path}.path", "path must be workspace-relative and must not escape it", "safety")
        try:
            deliverables.append(
                DeliverableSpec(
                    name=name, schema=fields, required=required, depends_on=depends_on,
                    min_chars=min_chars, kind=kind, path=doc_path.strip(),
                )
            )
        except ValueError as exc:
            _fail(source, path, str(exc), "deliverable")
    return tuple(deliverables)


def _depends_on(raw: Any, source: str, path: str, *, name: str, names: set[str]) -> tuple[str, ...]:
    """`deliverables[].depends_on` -> a de-duplicated tuple of declared upstream names.

    A missing key and an explicit `[]` are the same thing: no declared chain, so
    the cut falls back to whatever it did before layered splitting existed. A name
    that is not another deliverable of the same contract is refused here rather
    than silently dropped -- a dropped dependency is a missing input, and a
    missing input is what makes a worker invent one.
    """
    if raw is None:
        return ()
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        _fail(source, f"{path}.depends_on", "depends_on must be a list of deliverable names", "type")
    ordered: list[str] = []
    for entry in raw:
        if not isinstance(entry, str) or not entry:
            _fail(source, f"{path}.depends_on", "depends_on entries must be non-empty strings", "type")
        if entry == name:
            _fail(source, f"{path}.depends_on", f"{entry!r} depends on itself", "selfReference")
        if entry not in names:
            _fail(source, f"{path}.depends_on", f"{entry!r} is not a declared deliverable", "additionalProperties")
        if entry not in ordered:
            ordered.append(entry)
    return tuple(ordered)



#: ``nodes[]`` accepts exactly these keys; anything else is refused by name.
_NODE_KEYS = frozenset(
    {
        "kind", "ref", "schema", "depends_on", "cut", "compress", "merge",
        "guidance", "locator", "explore", "inline", "desc", "required", "min_chars",
    }
)


def _desc_problem(ref: str, desc: str, guidance: str) -> str:
    """R8-D1/D2/D3. Returns a named error, or ``""`` when the desc is legal."""
    if len(desc) > DESC_MAX_CHARS:
        return f"descOverBudget: node {ref!r} desc is {len(desc)} chars > {DESC_MAX_CHARS}"
    if guidance and SequenceMatcher(None, desc, guidance).ratio() > 0.8:
        return f"descDuplicatesGuidance: node {ref!r} desc repeats its guidance"
    # D1: an enumeration after a colon is content, not a usage note. The spec's
    # own counterexample ("三种解法：链地址、开放定址、再哈希") trips this.
    if re.search(r"[：:].*[、，,].*[、，,]", desc) or re.search(
        r"(三种|四种|几种|以下|包括|如下).*[、，,].*[、，,]", desc
    ):
        return f"descContainsContent: node {ref!r} desc lists concrete content"
    return ""


def _topological_order(nodes: Sequence[Node], *, source: str) -> tuple[str, ...]:
    """R4: dependency depth order; a cycle is refused here, not at run time."""
    names = {node.ref for node in nodes}
    graph = {
        node.ref: [dep for dep in node.depends_on if dep in names]
        for node in nodes
    }
    sorter = TopologicalSorter(graph)
    try:
        return tuple(sorter.static_order())
    except CycleError as exc:
        raise ContractParseError(
            f"{source}:$.nodes: {exc.args[0]} (rule: cyclicGraph)"
        ) from exc


def _nodes(data: Mapping[str, Any], source: str, *, workspace: str | Path | None) -> tuple[Node, ...]:
    """Parse the explicit ``nodes:`` graph (R1/R3/R4/R8)."""
    raw_items = data.get("nodes")
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)) or not raw_items:
        _fail(source, "$.nodes", "nodes must be a non-empty list", "required")
    # Pass 1: kind / ref / duplicate, so every depends_on and field source can be
    # checked against the full set of names.
    infos: list[tuple[str, str]] = []
    for index, raw in enumerate(raw_items):
        path = f"$.nodes[{index}]"
        if not isinstance(raw, Mapping):
            _fail(source, path, "a node must be a mapping", "type")
        unknown = sorted(set(raw) - _NODE_KEYS)
        if unknown:
            _fail(source, path, f"unknown node keys {unknown!r}", "additionalProperties")
        kind = raw.get("kind")
        if kind not in NODE_KINDS:
            _fail(source, f"{path}.kind", f"kind must be one of {NODE_KINDS!r}", "enum")
        ref = raw.get("ref")
        if not isinstance(ref, str) or not ref.strip():
            _fail(source, f"{path}.ref", "ref must be a non-empty string", "required")
        if any(existing == ref for _kind, existing in infos):
            _fail(source, f"{path}.ref", f"duplicate node ref {ref!r}", "unique")
        infos.append((str(kind), ref))
    all_refs = frozenset(ref for _kind, ref in infos)
    material_refs = frozenset(ref for kind, ref in infos if kind == "material")

    nodes: list[Node] = []
    for index, raw in enumerate(raw_items):
        path = f"$.nodes[{index}]"
        kind, ref = infos[index]
        depends_on: list[str] = []
        raw_deps = raw.get("depends_on", ())  # blame: whitelist — 空 = 没有上游
        if raw_deps is None:
            raw_deps = ()
        if not isinstance(raw_deps, Sequence) or isinstance(raw_deps, (str, bytes)):
            _fail(source, f"{path}.depends_on", "depends_on must be a list of node refs", "type")
        for entry in raw_deps:
            if not isinstance(entry, str) or not entry:
                _fail(source, f"{path}.depends_on", "depends_on entries must be non-empty strings", "type")
            if entry == ref:
                _fail(source, f"{path}.depends_on", f"{entry!r} depends on itself", "selfReference")
            if entry not in all_refs:
                _fail(source, f"{path}.depends_on", f"{entry!r} is not a declared node", "notADeclaredNode")
            if entry not in depends_on:
                depends_on.append(entry)

        cut = str(raw.get("cut", "") or "")  # blame: whitelist — 空 = 未声明，按 none 处理
        if cut not in CUT_MODES:
            _fail(source, f"{path}.cut", f"cut must be one of {CUT_MODES!r}", "enum")
        merge = str(raw.get("merge", "") or "")  # blame: fail-closed — 空 = 未声明，material 会报 missingMergePolicy
        if merge not in MERGE_MODES:
            _fail(source, f"{path}.merge", f"merge must be one of {MERGE_MODES!r}", "enum")
        compress = str(raw.get("compress", "plain") or "plain")  # blame: whitelist — 缺省 plain 是最小列集
        if compress not in COMPRESS_MODES:
            _fail(source, f"{path}.compress", f"compress must be one of {COMPRESS_MODES!r}", "enum")
        desc = str(raw.get("desc", "") or "")  # blame: whitelist — 空 = 不注入
        guidance = str(raw.get("guidance", "") or "")  # blame: whitelist — 空 = 没有 guidance
        problem = _desc_problem(ref, desc, guidance)
        if problem:
            _fail(source, f"{path}.desc", problem, "desc")

        schema: dict[str, DeliverableField] = {}
        if kind == "material":
            spots = [key for key in ("locator", "explore", "inline") if raw.get(key) is not None]
            if not spots:
                _fail(
                    source,
                    path,
                    "a material needs exactly one of locator / explore / inline",
                    "materialMissingLocator",
                )
            if len(spots) > 1:
                _fail(
                    source,
                    path,
                    f"a material declares {spots!r}; exactly one materialisation is allowed",
                    "materialMaterializationAmbiguous",
                )
            if cut == "bytes" and not raw.get("locator"):
                _fail(source, f"{path}.cut", "cut: bytes needs a located material", "materialMissingLocator")
            if not merge:
                _fail(
                    source,
                    f"{path}.merge",
                    "a material must declare merge: auto | never (the default is undecided, spec §5.2)",
                    "missingMergePolicy",
                )
        else:  # product
            if not schema and "schema" not in raw:
                _fail(source, f"{path}.schema", "a product must declare schema", "productMissingSchema")
            raw_schema = raw.get("schema")
            if not isinstance(raw_schema, Mapping) or not raw_schema:
                _fail(source, f"{path}.schema", "a product must declare a non-empty schema", "productMissingSchema")
            schema = _fields(raw_schema, source, f"{path}.schema", declared_sources=material_refs)
            if cut == "bytes":
                _fail(
                    source,
                    f"{path}.cut",
                    "a product cannot be cut by bytes: the check has no single artifact to address",
                    "productIsCheckable",
                )
            if merge in {"auto", "never"}:
                _fail(
                    source,
                    f"{path}.merge",
                    "a product never participates in merge: the check would lose its address",
                    "productIsCheckable",
                )

        required = raw.get("required", True)  # blame: fail-closed — 缺声明即"必须有"
        if not isinstance(required, bool):
            _fail(source, f"{path}.required", "required must be a boolean", "type")
        min_chars = raw.get("min_chars", 0)  # blame: fail-closed — 0 = 未声明
        if isinstance(min_chars, bool) or not isinstance(min_chars, int) or min_chars < 0:
            _fail(source, f"{path}.min_chars", "min_chars must be a non-negative integer", "minimum")
        nodes.append(
            Node(
                kind=kind,
                ref=ref,
                schema=schema,
                depends_on=tuple(depends_on),
                cut=cut,
                compress=compress,
                merge=merge,
                guidance=guidance,
                locator=str(raw.get("locator", "") or ""),  # blame: whitelist — 空 = 非 file material
                explore=str(raw.get("explore", "") or ""),  # blame: whitelist — 空 = 非探索源
                inline=str(raw.get("inline", "") or ""),  # blame: whitelist — 空 = 非内联 material
                desc=desc,
                required=required,
                min_chars=min_chars,
            )
        )
    _topological_order(tuple(nodes), source=source)
    return tuple(nodes)


def _nodes_from_legacy(
    sources: Sequence[SourceRef], deliverables: Sequence[DeliverableSpec], notes: str
) -> tuple[Node, ...]:
    """R6: old ``sources``/``deliverables`` project into the same node graph.

    ``cut`` / ``merge`` stay empty on purpose -- ``--strategy`` supplies them,
    and the legacy split functions remain the implementation of that path.
    """
    nodes: list[Node] = []
    for source in sources:
        nodes.append(
            Node(
                kind="material",
                ref=source.ref,
                locator=source.locator,
                explore="research" if source.kind == SOURCE_KIND_RESEARCH else "",
                compress="plain",
                cut="",
                merge="",
            )
        )
    for deliverable in deliverables:
        nodes.append(
            Node(
                kind="product",
                ref=deliverable.name,
                schema=deliverable.schema,
                depends_on=deliverable.depends_on,
                guidance=notes,
                required=deliverable.required,
                min_chars=deliverable.min_chars,
            )
        )
    return tuple(nodes)


def _sources_from_nodes(nodes: Sequence[Node]) -> tuple[SourceRef, ...]:
    sources: list[SourceRef] = []
    for node in nodes:
        if node.kind != "material":
            continue
        if node.explore:
            sources.append(
                SourceRef(
                    ref=node.ref,
                    kind=SOURCE_KIND_RESEARCH,
                    question=node.desc or f"explore {node.explore}",
                )
            )
        else:
            sources.append(SourceRef(ref=node.ref, locator=node.locator))
    return tuple(sources)


def _deliverables_from_nodes(nodes: Sequence[Node]) -> tuple[DeliverableSpec, ...]:
    product_refs = frozenset(node.ref for node in nodes if node.kind == "product")
    deliverables: list[DeliverableSpec] = []
    for node in nodes:
        if node.kind != "product":
            continue
        deliverables.append(
            DeliverableSpec(
                name=node.ref,
                schema=node.schema,
                required=node.required,
                depends_on=tuple(dep for dep in node.depends_on if dep in product_refs),
                min_chars=node.min_chars,
            )
        )
    return tuple(deliverables)


def _validate_constraint_targets(
    document: ContractDocument, nodes: Sequence[Node], source: str
) -> None:
    """R3: a constraint target may only address a product (``*`` stays global)."""
    products = {node.ref for node in nodes if node.kind == "product"}
    for group in (document.hard, document.soft):
        for constraint in group:
            if constraint.target == "*":
                continue
            if constraint.target not in products:
                _fail(
                    source,
                    f"$.constraints ({constraint.id})",
                    f"target {constraint.target!r} is not a product node; checks may only address products",
                    "checkTargetNotProduct",
                )


def _sources(data: Mapping[str, Any], source: str) -> tuple[SourceRef, ...]:
    raw_items = data.get("sources", ())  # blame: fail-open — ★该改：缺声明 ⇒ 没有来源可授权，读授权检查失去对象
    if raw_items is None:
        raw_items = ()
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        _fail(source, "$.sources", "sources must be a list", "type")
    sources: list[SourceRef] = []
    for index, raw in enumerate(raw_items):
        path = f"$.sources[{index}]"
        if not isinstance(raw, Mapping) or not isinstance(raw.get("ref"), str) or not raw["ref"]:
            _fail(source, f"{path}.ref", "source ref must be a non-empty string", "required")
        encoding = str(raw.get("encoding", "") or "")  # blame: fail-closed — 空串 = 未声明，且这个状态被显式写进投递载荷（不是静默按 utf-8 替换）
        eol = str(raw.get("eol", "") or "")  # blame: fail-closed — 同上：空串 = 未声明，不静默改行尾
        # ★ `#32`: 载体的形式由任务声明；**声明错了当场报**（别留到运行时才炸）。
        if encoding:
            try:
                codecs.lookup(encoding)
            except LookupError:
                _fail(source, f"{path}.encoding", f"unknown encoding {encoding!r}", "source")
        if eol not in EOL_MODES:
            _fail(source, f"{path}.eol", f"unknown eol {eol!r}; expected one of {EOL_MODES!r}", "source")
        # ★★ `kind`: 这份来源是"已知位置"还是"一个还没定位的问题"。
        #   缺省空串 = 现状（已知位置）。不许写别的值 —— 写错了当场拒，别留到取数时才炸。
        kind = str(raw.get("kind", "") or "")  # blame: fail-closed — 缺省空串 = "已知位置"，不会把普通来源误当研究问题去搜
        if kind not in SOURCE_KINDS:
            _fail(source, f"{path}.kind", f"unknown kind {kind!r}; expected one of {SOURCE_KINDS!r}", "source")
        if kind == SOURCE_KIND_RESEARCH and not str(raw.get("question", "") or "").strip():  # blame: fail-closed — 拿不到问题就拒，不放它空转去搜
            # ★ 研究来源**必须有**研究问题 —— 没有问题的"研究"是空转
            _fail(source, f"{path}.question", "a research source must declare what to look for", "required")
        # ★ 种子是**起点，不是范围** —— 允许一条都不给（问题可以只给方向）。
        #   给错了当场拒（不是字符串 / 不是列表），不静默丢。
        seeds_raw = raw.get("seeds", ())  # blame: whitelist — 缺省空种子：问题可以只给方向，让实作自己找入口
        if seeds_raw is None:
            seeds_raw = ()
        if not isinstance(seeds_raw, Sequence) or isinstance(seeds_raw, (str, bytes)):
            _fail(source, f"{path}.seeds", "seeds must be a list", "type")
        # ★ 重复 ref 是静默覆盖的入口（`_fetch_sources` 用 dict 收，后来者覆盖前者）。
        #   "同一个名字指两样东西"必须当场说，不能等到取数才发现少了那份。
        if any(existing.ref == raw["ref"] for existing in sources):
            _fail(source, f"{path}.ref", f"duplicate source ref {raw['ref']!r}", "unique")
        if kind == SOURCE_KIND_RESEARCH and str(raw.get("locator", "") or "").strip():  # blame: fail-closed — 缺 locator 正是研究来源的正常形态
            # ★ 研究来源的"位置"就是要找的东西；再写一个 locator 只会是被静默忽略的一行
            _fail(
                source,
                f"{path}.locator",
                "a research source declares what to look for; a locator would be ignored",
                "additionalProperties",
            )
        validated_seeds: list[str] = []
        for seed in seeds_raw:
            if not isinstance(seed, str) or not seed.strip():
                # ★ 以前 `str(one)` 会把 123 / {...} 静默变成字符串，最后变成一条永远抓不到的地址
                _fail(source, f"{path}.seeds", f"seed {seed!r} must be a non-empty string", "type")
            validated_seeds.append(seed.strip())
        try:
            sources.append(
                SourceRef(
                    ref=raw["ref"],
                    locator=str(raw.get("locator", "")),  # blame: fail-closed — 无定位 ⇒ 取网层具名失败，不会拿别的定位顶上
                    encoding=encoding,
                    eol=eol,
                    module=str(raw.get("module", "") or ""),  # blame: fail-closed — 不属于任何模块 ⇒ 不参与写区，方向保守
                    kind=kind,
                    question=str(raw.get("question", "") or ""),  # blame: fail-closed — 拿不到就是空串；空串的研究来源在上面的 question 检查里已经被拒了
                    seeds=tuple(validated_seeds),
                )
            )
        except ValueError as exc:
            _fail(source, path, str(exc), "source")
    return tuple(sources)


def _constraints(
    raw_items: Any,
    *,
    source: str,
    group: str,
    renames: Mapping[str, str] | None = None,  # blame: whitelist — 缺省即"没有改名表"，target 原样
) -> tuple[Constraint, ...]:
    if raw_items is None:
        return ()
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        _fail(source, f"$.constraints.{group}", "constraints must be a list", "type")
    constraints: list[Constraint] = []
    for index, raw in enumerate(raw_items):
        path = f"$.constraints.{group}[{index}]"
        if not isinstance(raw, Mapping):
            _fail(source, path, "a constraint must be a mapping", "type")
        unknown = sorted(set(raw) - _CONSTRAINT_KEYS)
        if unknown:
            _fail(source, path, f"unknown keys {unknown!r}", "additionalProperties")
        for key in ("id", "kind", "target"):
            if not isinstance(raw.get(key), str) or not raw[key]:
                _fail(source, f"{path}.{key}", f"{key} must be a non-empty string", "required")
        # ★ rationale is mandatory: refuse it here, not deep inside core.
        if not isinstance(raw.get("rationale"), str) or not raw["rationale"].strip():
            _fail(source, f"{path}.rationale", "rationale must not be empty", "non_empty")
        if raw["kind"] not in KNOWN_KINDS:
            _fail(source, f"{path}.kind", f"unknown constraint kind {raw['kind']!r}", "enum")
        spec = raw.get("spec", {})  # blame: fail-closed — 空 spec 会被各 checker 具名拒（它们要求 spec.x），方向保守
        if not isinstance(spec, Mapping):
            _fail(source, f"{path}.spec", "spec must be a mapping", "type")
        try:
            target = str(raw["target"])
            constraints.append(
                Constraint(
                    id=raw["id"],
                    kind=raw["kind"],
                    # ★ B1: a target that named a renamed deliverable follows the rename.
                    target=(renames or {}).get(target, target),
                    spec=dict(spec),
                    rationale=raw["rationale"],
                )
            )
        except ValueError as exc:
            _fail(source, path, str(exc), "constraint")
    return tuple(constraints)


def _checklist(raw_items: Any, *, source: str) -> tuple[ConstraintGuide, ...]:
    """D6: `constraints.checklist[]` -> (rule, example, counter); example is mandatory."""
    if raw_items is None:
        return ()
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        _fail(source, "$.constraints.checklist", "checklist must be a list", "type")
    guides: list[ConstraintGuide] = []
    for index, raw in enumerate(raw_items):
        path = f"$.constraints.checklist[{index}]"
        if not isinstance(raw, Mapping):
            _fail(source, path, "a checklist item must be a mapping", "type")
        unknown = sorted(set(raw) - {"rule", "example", "counter"})
        if unknown:
            _fail(source, path, f"unknown keys {unknown!r}", "additionalProperties")
        rule = raw.get("rule")
        example = raw.get("example")
        counter = raw.get("counter", "")  # blame: whitelist — 反例可缺省，缺了只少一行
        if not isinstance(rule, str) or not rule.strip():
            _fail(source, f"{path}.rule", "rule must be a non-empty string", "required")
        if not isinstance(example, str) or not example.strip():
            _fail(source, f"{path}.example", "example must be a non-empty string", "required")
        if not isinstance(counter, str):
            _fail(source, f"{path}.counter", "counter must be a string", "type")
        guides.append(ConstraintGuide(rule=rule.strip(), example=example.strip(), counter=counter.strip()))
    return tuple(guides)


def _unmapped(data: Mapping[str, Any], source: str) -> tuple[tuple[str, str], ...]:
    raw_items = data.get("unmapped", ())  # blame: fail-closed — 缺声明 ⇒ 没有"允许未映射"的例外，方向保守
    if raw_items is None:
        raw_items = ()
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        _fail(source, "$.unmapped", "unmapped must be a list", "type")
    unmapped: list[tuple[str, str]] = []
    for index, raw in enumerate(raw_items):
        path = f"$.unmapped[{index}]"
        if not isinstance(raw, Mapping) or not isinstance(raw.get("field"), str) or not raw["field"]:
            _fail(source, f"{path}.field", "field must be a non-empty string", "required")
        # ★ an empty reason is not a declaration.
        if not isinstance(raw.get("reason"), str) or not raw["reason"].strip():
            _fail(source, f"{path}.reason", "an empty reason is the same as no declaration", "non_empty")
        unmapped.append((raw["field"], raw["reason"]))
    return tuple(unmapped)


def _blind(data: Mapping[str, Any], source: str) -> tuple[str, ...]:
    raw_items = data.get("blind", ())  # blame: fail-closed — 同上：没有预声明的盲区
    if raw_items is None:
        raw_items = ()
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        _fail(source, "$.blind", "blind must be a list of strings", "type")
    if any(not isinstance(item, str) or not item for item in raw_items):
        _fail(source, "$.blind", "blind entries must be non-empty strings", "items")
    return tuple(raw_items)


def _limits(data: Mapping[str, Any], source: str) -> Limits:
    raw = data.get("limits")
    if raw is None:
        return DEFAULT_LIMITS
    if not isinstance(raw, Mapping):
        _fail(source, "$.limits", "limits must be a mapping", "type")
    known = set(Limits.__dataclass_fields__)
    unknown = sorted(set(raw) - known)
    if unknown:
        _fail(source, "$.limits", f"unknown limit keys {unknown!r}", "additionalProperties")
    try:
        return Limits(**dict(raw))
    except (TypeError, ValueError) as exc:
        _fail(source, "$.limits", str(exc), "limits")


def parse_contract(
    text: str,
    *,
    source: str = "<string>",
    workspace: str | Path | None = None,  # blame: fail-closed — 没有 workspace 就拒绝绝对交付物（不猜）
) -> ContractDocument:
    """Parse a contract document. Pure: no I/O beyond what the caller passes in.

    ``workspace`` is only needed to relativise an **absolute** declared deliverable
    name (``bb6-现场记录-与工具修复-v1.md`` B1). Without it such a contract is
    refused by name -- guessing what an absolute path was relative to is exactly the
    ambiguity that made the model try both forms.
    """
    data = _load(text, source)
    # ★ B1: 交付物名的规范形状只有一种 —— 工作区相对路径。绝对路径若在 workspace
    #   前缀内就剥成相对；不在前缀内报错。依赖字段（depends_on / target / coverage）
    #   用同一张改名表跟上，否则规范化会亲手制造 orphan。
    deliverable_renames = _normalize_deliverable_names(data, workspace, source)
    if not isinstance(data.get("task_id"), str) or not data["task_id"]:
        _fail(source, "$.task_id", "task_id must be a non-empty string", "required")
    if not isinstance(data.get("goal"), str) or not data["goal"]:
        _fail(source, "$.goal", "goal must be a non-empty string", "required")
    version = data.get("version", 1)  # blame: fail-closed — 缺版本按 1，不去猜更新的版本
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        _fail(source, "$.version", "version must be an integer >= 1", "minimum")
    constraints = data.get("constraints", {})  # blame: fail-open — ★该改：缺约束声明 ⇒ 只剩 compile_bundle 补的 AUTO presence，字段级规则一条都没有
    if constraints is None:
        constraints = {}
    if not isinstance(constraints, Mapping):
        _fail(source, "$.constraints", "constraints must be a mapping of hard/soft", "type")
    unknown = sorted(set(constraints) - {"hard", "soft", "checklist"})
    if unknown:
        _fail(source, "$.constraints", f"unknown groups {unknown!r}", "additionalProperties")
    share_state = data.get("sources_share_state", False)  # blame: fail-open — ★★该改：#25 那条代判据的落点。缺声明即"不共享状态"⇒ 切分器照样按来源扇出；正确的告警是"这件事没被声明"
    if not isinstance(share_state, bool):
        _fail(source, "$.sources_share_state", "sources_share_state must be a boolean", "type")
    notes = data.get("notes", "")  # blame: fail-closed — 无备注
    if not isinstance(notes, str):
        _fail(source, "$.notes", "notes must be a string", "type")

    # ★ 版本显式判定（plan §6③）：有 `nodes` 键走新路径，否则逐字走 legacy。
    explicit_nodes = "nodes" in data
    if explicit_nodes:
        nodes = _nodes(data, source, workspace=workspace)
        sources = _sources_from_nodes(nodes)
        deliverables = _deliverables_from_nodes(nodes)
        if notes:
            # R7: the contract's notes become the product's guidance, verbatim.
            nodes = tuple(
                replace(node, guidance=notes)
                if node.kind == "product" and not node.guidance
                else node
                for node in nodes
            )
    else:
        #: ★ 字段声明的 `source.ref` 要在解析 deliverables 时就能对照已声明来源，
        #: 所以 sources 先解析（契约错误仍在文件旁边当场报，只是顺序固定）。
        sources = _sources(data, source)
        deliverables = _deliverables(data, source, declared_sources=frozenset(item.ref for item in sources))
        nodes = _nodes_from_legacy(sources, deliverables, notes)
    # ★ 题面来源：值必须是**已声明**的 source ref；不填就是不声明（退回今天的行为）。
    #   指向不存在的 ref ⇒ 具名拒（说清"你指的哪份来源不存在"），绝不静默忽略。
    statement = data.get("statement", "") or ""  # blame: fail-closed — 未声明题面 ⇒ 不内联（退回旧行为），绝不伪造一份题面
    if not isinstance(statement, str):
        _fail(source, "$.statement", "statement must be a declared source ref", "type")
    if statement and statement not in {item.ref for item in sources}:
        _fail(
            source,
            "$.statement",
            f"{statement!r} is not a declared source; known refs: {sorted(item.ref for item in sources)!r}",
            "statement",
        )
    contract = TaskContract(
        task_id=data["task_id"],
        goal=data["goal"],
        deliverables=deliverables,
        sources=sources,
        nodes=nodes,
        explicit_nodes=explicit_nodes,
        notes=notes,
        sources_share_state=share_state,
        checklist=_checklist(constraints.get("checklist"), source=source),
    )
    document = ContractDocument(
        contract=contract,
        version=version,
        statement=statement,
        hard=_constraints(
            constraints.get("hard"), source=source, group="hard", renames=deliverable_renames
        ),
        soft=_constraints(
            constraints.get("soft"), source=source, group="soft", renames=deliverable_renames
        ),
        blind=_blind(data, source),
        unmapped=_unmapped(data, source),
        limits=_limits(data, source),
        content_checks=_content_checks(data, source),
        coverage=_coverage(
            data,
            source,
            declared_sources=frozenset(item.ref for item in sources),
            deliverable_names=frozenset(item.name for item in deliverables),
            deliverable_renames=deliverable_renames,
        ),
    )
    if explicit_nodes:
        _validate_constraint_targets(document, nodes, source)
    return document


#: `coverage` 段认哪些键。`expected_count` 是本实现加的可选旁路（见 `CoverageSpec`）。
_COVERAGE_KEYS = frozenset({"deliverable", "axis", "source", "alias", "threshold", "expected_count"})

#: 第五道门的失败码。约束 id 以它开头 ⇒ 它直接出现在 `Verdict.failed` 里。
COVERAGE_FAILURE_CODE = "coverage_missing"


def _coverage_entry(
    raw: Any,
    where: str,
    *,
    source: str,
    declared_sources: frozenset[str],
    deliverable_names: frozenset[str],
    default_deliverable: str,
    deliverable_renames: Mapping[str, str] | None = None,  # blame: whitelist — 缺省即"没有改名表"，值原样
) -> CoverageSpec:
    """One `coverage` entry. Every failure is named `coverage_malformed`, never defaulted."""
    if not isinstance(raw, Mapping):
        _fail(
            source,
            where,
            "coverage must be a mapping (deliverable / axis / source / alias / threshold)",
            "coverage_malformed",
        )
    unknown = sorted(set(raw) - _COVERAGE_KEYS)
    if unknown:
        _fail(source, where, f"unknown keys {unknown!r}", "coverage_malformed")

    deliverable = raw.get("deliverable", default_deliverable)
    if not isinstance(deliverable, str) or not deliverable.strip():
        _fail(
            source,
            f"{where}.deliverable",
            "deliverable must name one of the declared deliverables",
            "coverage_malformed",
        )
    deliverable = deliverable.strip()
    deliverable = (deliverable_renames or {}).get(deliverable, deliverable)
    if deliverable not in deliverable_names:
        _fail(
            source,
            f"{where}.deliverable",
            f"{deliverable!r} is not a declared deliverable; known: {sorted(deliverable_names)!r}",
            "coverage_malformed",
        )

    axis = raw.get("axis")
    if not isinstance(axis, str) or not axis.strip():
        _fail(
            source,
            f"{where}.axis",
            "axis must be a non-empty string naming what this deliverable accounts for item by item",
            "coverage_malformed",
        )
    ref = raw.get("source")
    if not isinstance(ref, str) or not ref.strip():
        _fail(source, f"{where}.source", "source must name one of the declared source refs", "coverage_malformed")
    if ref not in declared_sources:
        _fail(
            source,
            f"{where}.source",
            f"{ref!r} is not a declared source; known refs: {sorted(declared_sources)!r}",
            "coverage_malformed",
        )

    raw_alias = raw.get("alias", ())  # blame: fail-closed — 认不出别名只会少算命中，方向收紧
    if raw_alias is None:
        raw_alias = ()
    if isinstance(raw_alias, str):
        _fail(
            source,
            f"{where}.alias",
            "alias must be a list of strings (write `alias: [公司]`), not a bare string",
            "coverage_malformed",
        )
    if not isinstance(raw_alias, (list, tuple)):
        _fail(source, f"{where}.alias", "alias must be a list of strings", "coverage_malformed")
    alias: list[str] = []
    for position, entry in enumerate(raw_alias):
        if not isinstance(entry, str) or not entry.strip():
            _fail(
                source,
                f"{where}.alias[{position}]",
                "every alias must be a non-empty string",
                "coverage_malformed",
            )
        alias.append(entry.strip())

    raw_threshold = raw.get("threshold", 0.65)  # blame: fail-closed — 缺省 0.65 是实测的通过线；调高才放宽
    if isinstance(raw_threshold, bool) or not isinstance(raw_threshold, (int, float)):
        _fail(source, f"{where}.threshold", "threshold must be a number in (0, 1]", "coverage_malformed")
    threshold = float(raw_threshold)
    if not 0.0 < threshold <= 1.0:
        _fail(
            source,
            f"{where}.threshold",
            f"threshold must be in (0, 1], got {threshold!r}",
            "coverage_malformed",
        )

    raw_expected = raw.get("expected_count", 0)  # blame: fail-closed — 0 不是'不查'，是'由独立枚举给下界'
    if isinstance(raw_expected, bool) or not isinstance(raw_expected, int) or raw_expected < 0:
        _fail(
            source,
            f"{where}.expected_count",
            "expected_count must be a non-negative integer (0 = count it independently)",
            "coverage_malformed",
        )

    return CoverageSpec(
        deliverable=deliverable,
        axis=axis.strip(),
        source=ref,
        alias=tuple(alias),
        threshold=threshold,
        expected_count=raw_expected,
    )


def _coverage(
    data: Mapping[str, Any],
    source: str,
    *,
    declared_sources: frozenset[str],
    deliverable_names: frozenset[str],
    deliverable_renames: Mapping[str, str] | None = None,  # blame: whitelist — 缺省即"没有改名表"，值原样
) -> tuple[CoverageSpec, ...]:
    """解析 `coverage` 段。**不声明 = 不跑预扫描**，返回值就是空元组。

    接受的形状（两种都写成规格里的样子）：

        coverage:                       # 一道题只有一份产物时，可以省略 deliverable
          axis: company
          source: hunt

        coverage:                       # 多份产物：每条点名管谁
          - {deliverable: output/jd-matrix.md, axis: company, source: hunt}
          - {deliverable: output/interview-bank.md, axis: 题目, source: hunt}

    ★ 规矩和 `content_checks` 那条一样：**声明了就必须成形成功**。
      `axis` / `source` 缺一个 ⇒ 具名拒 `coverage_malformed` —— 绝不"按常识补一个"。
      补出来的 `axis` 会是一个模型没见过的分母，整份覆盖判定都成了自娱自乐。
    ★ `source` 必须指向**已声明**的来源：从一份不存在（或打不开）的材料里枚举项集，
      得到的清单没有任何依据，比没有清单更坏。
    ★ 多份产物而不点名 ⇒ 也具名拒：猜错会把"题库少两道题"记到"JD 矩阵"头上。
    """
    raw = data.get("coverage")
    if raw is None:
        return ()  # blame: fail-closed — 未声明即不跑预扫描：既有契约一个字不改，行为逐字不变
    if isinstance(raw, Mapping):
        entries: list[Any] = [raw]
    elif isinstance(raw, (list, tuple)):
        entries = list(raw)
    else:
        _fail(
            source,
            "$.coverage",
            "coverage must be a mapping or a list of mappings",
            "coverage_malformed",
        )
    if not entries:
        _fail(source, "$.coverage", "coverage is declared but empty", "coverage_malformed")

    if len(deliverable_names) == 1:
        only = next(iter(deliverable_names))
        default_deliverable = only
    elif len(entries) == 1 and len(deliverable_names) != 1:
        default_deliverable = ""
    else:
        default_deliverable = ""

    specs: list[CoverageSpec] = []
    for position, entry in enumerate(entries):
        where = "$.coverage" if isinstance(raw, Mapping) else f"$.coverage[{position}]"
        if not default_deliverable and not (
            isinstance(entry, Mapping) and isinstance(entry.get("deliverable"), str) and entry.get("deliverable")
        ):
            _fail(
                source,
                where,
                "this task declares several deliverables, so every coverage entry must name `deliverable`",
                "coverage_malformed",
            )
        specs.append(
            _coverage_entry(
                entry,
                where,
                source=source,
                declared_sources=declared_sources,
                deliverable_names=deliverable_names,
                default_deliverable=default_deliverable,
                deliverable_renames=deliverable_renames,
            )
        )
    seen: dict[str, str] = {}
    for spec in specs:
        previous = seen.get(spec.deliverable)
        if previous is not None:
            _fail(
                source,
                "$.coverage",
                f"two coverage entries both claim {spec.deliverable!r}; one deliverable has one checklist",
                "coverage_malformed",
            )
        seen[spec.deliverable] = spec.axis
    return tuple(specs)


def _invariant(entry: Mapping[str, Any], *, source: str, path: str) -> dict[str, Any]:
    """★ 判据里的 `tol` 是**数**（容差定义上就是个数）—— 在解析期归一，不留给每个读者。

    为什么必须在这里做：YAML 的浮点写法**要求带小数点** —— `tol: 1e-10` 会被 PyYAML
    解析成**字符串** `'1e-10'`（写 `1.0e-10` 或 `0.0000000001` 才是 float）。
    于是契约里声明的容差一路是字符串，下游每个读者各自 `float(...)` 兜着
    （`produce.py` / `core/checkers/provenance.py` / `services/ci.py`）；
    ★ 而**给模型看的那一份**（`produce.py::_content_checks_entry`）会把字符串原样带出去 ——
    模型读到的"公差"就不是个数。这里一次归位，判定器与模型看到的是同一个数。

    ★ 只归 `tol`：`right` 可能是类别名（例：`"abs_tol"`），其余键一律原样。
    ★ 取不到数 ⇒ **具名拒**（不是静默丢掉：丢了就是判据悄悄放宽，正是 fail-closed 的反面）。
    """
    out = dict(entry)
    if "tol" not in out:
        return out
    raw = out["tol"]
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        _fail(source, f"{path}.tol", f"tol must be a number, got {type(raw).__name__}", "type")
    try:
        out["tol"] = float(raw)
    except (TypeError, ValueError):
        _fail(source, f"{path}.tol", f"tol must be a number, got {raw!r}", "type")
    return out


def _content_checks(data: Mapping[str, Any], source: str) -> ContentChecks:
    """★ 内容检查的两个维度都在契约里声明（规格 §二①）—— 不写在代码里。

    fail-closed 的三条：
      · **没声明** ≠ **没有**：`declared=False` 会让内容层具名拒（`content_checks_not_declared`）
      · 声明了却一个来源都没给 ⇒ 具名拒（不许静默当成 `none`）
      · `none: true` 与别的来源同时出现 ⇒ 具名拒（自相矛盾）
    """
    if "content_checks" not in data:
        return ContentChecks()
    raw = data["content_checks"]
    if raw is None:
        _fail(source, "$.content_checks", "content_checks must be a mapping, not null", "type")
    if not isinstance(raw, Mapping):
        _fail(source, "$.content_checks", "content_checks must be a mapping", "type")
    unknown = sorted(set(raw) - {*CONTENT_SOURCES, "visibility", "comparisons"})
    if unknown:
        _fail(
            source,
            "$.content_checks",
            f"unknown keys {unknown!r}; expected any of {[*CONTENT_SOURCES, 'visibility', 'comparisons']!r}",
            "additionalProperties",
        )

    external = raw.get("external_runner")
    if external is not None and not isinstance(external, Mapping):
        _fail(source, "$.content_checks.external_runner", "external_runner must be a mapping", "type")
    if isinstance(external, Mapping):
        command = external.get("command")
        if not isinstance(command, (list, tuple)) or not command or not all(
            isinstance(part, str) and part for part in command
        ):
            _fail(
                source,
                "$.content_checks.external_runner.command",
                "external_runner.command must be a non-empty list of non-empty strings",
                "type",
            )

    invariants_raw = raw.get("invariants", [])  # blame: fail-closed — 没有 reconcile 声明即逐值相同（收紧），不做任何放宽
    if not isinstance(invariants_raw, (list, tuple)):
        _fail(source, "$.content_checks.invariants", "invariants must be a list", "type")
    invariants: list[Mapping[str, Any]] = []
    for index, entry in enumerate(invariants_raw):
        if not isinstance(entry, Mapping):
            _fail(source, f"$.content_checks.invariants[{index}]", "each invariant must be a mapping", "type")
        missing = sorted({"left", "right", "op"} - set(entry))
        if missing:
            _fail(
                source,
                f"$.content_checks.invariants[{index}]",
                f"invariant is missing {missing!r}",
                "required",
            )
        invariants.append(_invariant(entry, source=source, path=f"$.content_checks.invariants[{index}]"))

    # ★★ 比对方式（消费方式）：每条必须说清「约束哪份产物」+「怎么比」。
    #   与 `invariants` 同一套 fail-closed：拿不到/形状不对 ⇒ 具名拒，不静默丢。
    # blame: fail-closed — 缺声明即"没有比对方式"⇒ 壳一个字都不加（不会凭空替它放宽/收紧）
    comparisons_raw = raw.get("comparisons", [])
    if not isinstance(comparisons_raw, (list, tuple)):
        _fail(source, "$.content_checks.comparisons", "comparisons must be a list", "type")
    comparisons: list[Mapping[str, Any]] = []  # blame: fail-closed — 空 = 契约没声明比对方式；壳不加要求，也不替它放宽/收紧
    for index, entry in enumerate(comparisons_raw):
        if not isinstance(entry, Mapping):
            _fail(source, f"$.content_checks.comparisons[{index}]", "each comparison must be a mapping", "type")
        missing = sorted({"applies_to", "compare"} - set(entry))
        if missing:
            _fail(
                source,
                f"$.content_checks.comparisons[{index}]",
                f"comparison is missing {missing!r}",
                "required",
            )
        comparison: dict[str, Any] = {
            "applies_to": str(entry["applies_to"]),
            "compare": str(entry["compare"]),
            "numeric_atol": float(entry.get("numeric_atol", 0.0)),  # blame: fail-closed — 没给容差即按 0（最严）算，不假定宽松
            "text": str(entry.get("text", "exact")),
        }
        comparisons.append(comparison)

    generate = raw.get("generate", False)  # blame: fail-closed — 缺声明即"不生成"；不会因为忘了写就自动派 worker 出去
    if not isinstance(generate, bool):
        _fail(source, "$.content_checks.generate", "generate must be a boolean", "type")
    declared_none = raw.get("none", False)  # blame: fail-closed — 缺声明即"不是 none"⇒ 内容层会要求一个来源或具名拒，不会静默跳过
    if not isinstance(declared_none, bool):
        _fail(source, "$.content_checks.none", "none must be a boolean", "type")

    declared = ContentChecks(
        declared=True,
        external_runner=dict(external) if isinstance(external, Mapping) else None,
        invariants=tuple(invariants),
        comparisons=tuple(comparisons),
        generate=generate,
        none=declared_none,
    )
    if declared.none and len(declared.sources) > 1:
        _fail(
            source,
            "$.content_checks",
            f"`none: true` contradicts {[s for s in declared.sources if s != 'none']!r}",
            "oneOf",
        )
    if not declared.sources:
        _fail(
            source,
            "$.content_checks",
            f"declared but names no source; expected one of {list(CONTENT_SOURCES)!r} -- "
            f'"no content check" must be said with `none: true`, never by silence',
            "required",
        )

    visibility_defaulted = "visibility" not in raw
    visibility = raw.get("visibility", DEFAULT_VISIBILITY)
    if visibility not in CONTENT_VISIBILITIES:
        _fail(
            source,
            "$.content_checks.visibility",
            f"visibility must be one of {list(CONTENT_VISIBILITIES)!r}, got {visibility!r}",
            "enum",
        )
    return ContentChecks(
        declared=True,
        external_runner=declared.external_runner,
        invariants=declared.invariants,
        comparisons=declared.comparisons,
        generate=declared.generate,
        none=declared.none,
        visibility=str(visibility),
        visibility_defaulted=visibility_defaulted,
    )


def parse_contract_file(
    path: str | Path,
    *,
    workspace: str | Path | None = None,  # blame: fail-closed — 没有 workspace 就拒绝绝对交付物（不猜）
) -> ContractDocument:
    file = Path(path)
    try:
        text = file.read_text(encoding="utf-8")
    except OSError as exc:
        raise ContractParseError(f"{file}: cannot read the contract file: {exc}") from exc
    return parse_contract(text, source=str(file), workspace=workspace)


def compile_bundle(document: ContractDocument, plan: SplitPlan) -> ConstraintBundle:
    """Instantiate the bundle for one plan (implements what ``ConstraintSource`` promises).

    Declared constraints are carried verbatim. Any block left without a hard
    constraint targeting it gets a synthesized ``presence`` constraint, because
    ``core/split.py::verifiable`` refuses a block that cannot be checked -- and a
    block that cannot be checked cannot be retried locally.
    """
    covered: set[str] = set()
    for constraint in document.hard:
        covered.add(constraint.target)
    hard: list[Constraint] = list(document.hard)
    #: ★ 2026-10-20: 声明了 `coverage` ⇒ 为那份产物合成一条 `item_coverage` 硬约束。
    #: 它**不改四道门中的任何一道**：这是校验器注册表里的第 17 个 kind，
    #: 和新加的其它 kind 走同一条分派路径。清单本身不在这里 —— 清单由壳在预扫描后
    #: 挂到 `CheckContext.checklists` 上（块拿不到分母，正是这个机制的全部意思）。
    for spec in document.coverage:
        hard.append(
            Constraint(
                #: ★ 失败码就是 id 本身：一块被判"漏了项"时，`Verdict.failed` 里出现的就是
                #: 这串 `coverage_missing:<产物>`，报告不用再翻译一次。后缀保证一题多份产物时
                #: id 仍唯一（`ConstraintBundle` 要求 id 唯一）。
                id=f"{COVERAGE_FAILURE_CODE}:{spec.deliverable}",
                kind="item_coverage",
                target=spec.deliverable,
                spec={
                    "axis": spec.axis,
                    "alias": list(spec.alias),
                    "threshold": spec.threshold,
                },
                rationale=(
                    f"this deliverable must account for every item on the frozen checklist "
                    f"(axis={spec.axis!r}); a missing item is a named failure, not a lower score"
                ),
            )
        )
    for subtask in plan.subtasks:
        # ★ verify 块不产出被 presence 判的行数据；它的可判定性来自 `check_refs`
        #   （`core/split.py::verify_checks` 查存在性）。给它合成一条指向自己的
        #   presence 约束只会让 bundle 里多一条永远没人跑的规则。
        if subtask.mode == "verify":
            continue
        if subtask.id in covered or subtask.output in covered:
            continue
        # ★ spec 03 R2：文档型交付物的存在性 =「文件存在且非空」，不是行数。
        #   形态从契约声明里查（`deliverable:<名字>` 或按产物名），查不到还是行数口径。
        spec_payload: dict = {"min_rows": 1}
        block_name = (
            subtask.partition.split(":", 1)[1]
            if (subtask.partition or "").startswith("deliverable:")
            else str(subtask.output)
        )
        for declared in document.contract.deliverables:
            if declared.kind == "document" and declared.name == block_name:
                spec_payload = {
                    "mode": "document",
                    "path": declared.path,
                    "min_chars": declared.min_chars,
                }
                break
        hard.append(
            Constraint(
                id=f"AUTO-{subtask.id}",
                kind="presence",
                target=subtask.id,
                spec=spec_payload,
                rationale="every block needs at least one decidable constraint (split.verifiable)",
            )
        )
    return ConstraintBundle(
        task_id=plan.task_id,
        version=max(document.version, plan.version),
        hard=tuple(hard),
        soft=document.soft,
        blind=document.blind,
        unmapped=document.unmapped,
        limits=document.limits,
    )
