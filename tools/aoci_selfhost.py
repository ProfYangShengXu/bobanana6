#!/usr/bin/env python3
"""Self-host bb6's AOCI index: maintain -> author (bb6) -> submit -> check.

One machine-issued batch is authored by one or more **independent bb6 runs**
(chunks), merged into a single `entries.json`, and submitted **once**. That keeps
the machine contract ("one full batch per update") while staying inside the
model's context: each chunk embeds a truncated view of a few source files.

Everything that can be deterministic is: tags, anchors/quotas, candidate
coverage, submit validation. The model only writes F/R/A/S in zh-CN.

Usage:
  python tools/aoci_selfhost.py --once          # process the current .aoci/batch.json
  python tools/aoci_selfhost.py                 # loop until no candidates / 25 batches
  python tools/aoci_selfhost.py --dry-run       # author + local check, no submit
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[1]
PY = Path(sys.executable)
TOOLS = REPO / "tools"
RUNS = REPO / ".aoci" / "runs"
BATCH_FILE = REPO / ".aoci" / "batch.json"
CONTRACT_TEMPLATE = REPO / "contracts" / "aoci-batch.yaml"
ONTOLOGY = REPO / "contracts" / "aoci-ontology.yaml"
MCP_CLIENT = TOOLS / "aoci_mcp.py"
CHECK = TOOLS / "check_entries.py"
FRAME_SPEC = REPO / "contracts" / "refs-aoci.json"
FRAME_DIR = REPO / "_run"
RECON_CONTRACT = REPO / "contracts" / "recon.yaml"
RECON_ONTOLOGY = REPO / "contracts" / "recon-ontology.yaml"

#: 判分器的形式归一直接复用同一份实现 —— 判的和交的必须是同一个函数的结果。
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
from check_entries import e_scale_for_lines, normalize_entry  # noqa: E402
import check_frame  # noqa: E402
import make_refs  # noqa: E402

ENV = {
    "BOBANANA6_BASE_URL": "http://172.17.0.1:8800/v1",
    "BOBANANA6_API_KEY": "sk-local-cuhk",
    "BOBANANA6_MODEL": "glm-5.3-flash",
    "BOBANANA6_TIMEOUT_S": "200",
}

A_DICT = {
    "C": "共享基础", "E": "入口边界", "A": "应用编排", "D": "领域逻辑", "K": "算法计算",
    "M": "中间件", "P": "持久化", "I": "集成适配", "R": "运行基础", "L": "库与SDK",
    "F": "声明配置", "O": "运维交付", "T": "测试验证", "S": "文档规范", "X": "开发工具", "Z": "其他",
}
B_DICT = {
    "G": "跨域通用", "U": "用户交互", "B": "核心业务", "D": "数据状态", "I": "身份权限",
    "N": "网络协议", "M": "消息事件", "S": "安全隐私", "C": "配置策略", "O": "可观测性",
    "R": "可靠性恢复", "P": "性能资源", "W": "流程调度", "A": "分析智能", "H": "硬件设备",
    "L": "本地化", "V": "构建发布", "Q": "质量保障", "E": "扩展插件", "Z": "其他",
}


def _line_count_for(path: str) -> int | None:
    """Source line count for the E scale; ``None`` for non-files (e.g. tables)."""
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = REPO / candidate
    try:
        return len(candidate.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return None


def tag_hints(
    path: str, expected_e: str, *, line_count: int | None = None
) -> str:
    """Deterministic A+B+C+E for one file.

    E is derived from the source's line count when the file exists (AOCI's own
    scale: >400 L, 200-400 M, 100-200 S, <100 T). The machine batch's
    ``expected_e`` is only a fallback for non-file objects -- guessing from it
    would make the materials and the gate disagree.
    """
    lower = path.lower()
    if lower.startswith("tests/") or "/test_" in lower or lower.endswith(("_test.py",)):
        a, b, c = "T", "Q", 6
    elif lower.startswith("tools/"):
        a, b, c = "X", "Q", 6
    elif lower.startswith("contracts/") or lower in {"pyproject.toml", ".gitignore", ".gitattributes"}:
        a, b, c = "F", "C", 5
    elif lower.startswith("examples/"):
        a, b, c = "T", "Q", 4
    elif lower.startswith("acceptance/"):
        a, b, c = "T", "Q", 5
    elif lower.startswith("docs/") or lower.endswith(".md"):
        a, b, c = "S", "G", 5
    elif lower.endswith(("cli.py", "__main__.py")):
        a, b, c = "E", "G", 9
    elif "/core/" in lower:
        a, b, c = "C", "G", 9
    elif "/agentloop/" in lower:
        a, b, c = "R", "W", 8
    elif "/assemble_impl/" in lower:
        a, b, c = "A", "W", 8
    elif "/adapters/" in lower:
        a, b, c = "I", "N", 7
    elif "/services/" in lower:
        a, b, c = "M", "G", 7
    elif "/decompose/" in lower or "/contract/" in lower or "/ontology/" in lower:
        a, b, c = "D", "G", 7
    elif "/sources/" in lower:
        a, b, c = "I", "N", 7
    elif "/report/" in lower:
        a, b, c = "M", "G", 6
    elif lower.endswith((".yaml", ".yml", ".json", ".toml")):
        a, b, c = "F", "C", 5
    else:
        a, b, c = "Z", "G", 5
    if line_count is None:
        line_count = _line_count_for(path)
    if line_count is not None:
        e = e_scale_for_lines(line_count)
    else:
        e = (expected_e or "T").strip().upper()
        if e not in {"L", "M", "S", "T"}:
            e = "T"
    return f"{a}{b}{c}{e}"


def _read_head(path: Path, cap: int) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"(cannot read: {exc})"
    if len(text) > cap:
        # keep the head and a short tail so the entry can still name the end of a file
        head = text[: cap - 800]
        tail = text[-600:]
        return f"{head}\n... (truncated, {len(text)} chars total) ...\n{tail}"
    return text


class FrameStageError(RuntimeError):
    """The frame stage refused to let the execution blocks start."""


class FrameStop(FrameStageError):
    """``open_questions`` is non-empty -- report and stop the whole batch."""

    def __init__(self, questions: list[Any]) -> None:
        self.questions = list(questions)
        super().__init__(f"open_questions non-empty ({len(self.questions)})")


class EmptyRecon(FrameStageError):
    """The frame was written without reading a single declared ref."""


def frame_stage_enabled() -> bool:
    """``BB6_FRAME_STAGE=1`` (default) runs the recon block; ``0`` is the old path."""
    return os.environ.get("BB6_FRAME_STAGE", "1").strip() != "0"


def _posix(path: Path) -> str:
    return path.as_posix()


def _repo_relative(path: Path) -> str:
    """Sources must be **repo-relative**: bb6's frozen-path guard rejects absolute
    locators (``relative_parts`` raises ``WorkspaceError``), so every declared
    source is passed the same way ``materials`` always was. Outside the repo we
    have no choice but to keep the absolute path.
    """
    candidate = Path(path).resolve()
    try:
        return candidate.relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return candidate.as_posix()


def _yaml_string(value: str) -> str:
    # JSON string syntax is valid YAML double-quoted syntax, and the value is
    # already in posix form so there are no Windows escapes to misread.
    return json.dumps(value, ensure_ascii=False)


def render_recon_contract(*, frame_path: Path, candidates_file: Path, source_refs: list[tuple[str, str]]) -> str:
    """Render the generic recon contract (``contracts/recon.yaml``)."""
    lines = [
        f"  - {{ref: {ref}, locator: {_yaml_string(_repo_relative(Path(locator)))}}}"
        for ref, locator in source_refs
    ]
    lines.append(f"  - {{ref: candidates, locator: {_yaml_string(_repo_relative(candidates_file))}}}")
    replacements = {
        "__REF_SOURCES__": "\n".join(lines),
        "__FRAME__": _repo_relative(frame_path),
        "__PY__": _posix(PY),
        "__CHECK_FRAME__": _posix(TOOLS / "check_frame.py"),
    }
    template = RECON_CONTRACT.read_text(encoding="utf-8")
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def _absolutize_frame_locators(frame: Any, base_dir: Path) -> Any:
    """Resolve a relative ``sources[].locator`` against the task directory.

    The frame spec wants absolute paths. A recon block may still write
    ``../ref/x.md`` (relative to the task it was given); resolving it here is a
    deterministic path fix, not a guess -- the file must still exist for the
    structural check to pass.
    """
    if not isinstance(frame, dict):
        return frame
    sources = frame.get("sources")
    if not isinstance(sources, list):
        return frame
    for source in sources:
        if not isinstance(source, dict):
            continue
        locator = str(source.get("locator") or "").strip()
        if not locator or Path(locator).is_absolute():
            continue
        # Sources are handed over repo-relative, but a model may echo them as
        # paths relative to the task it was given. Try the repo root first, then
        # the task dir; only then fall back to "resolve it anyway".
        for base in (REPO, base_dir):
            candidate = (base / locator).resolve()
            if candidate.exists():
                source["locator"] = str(candidate)
                break
        else:
            source["locator"] = str((base_dir / locator).resolve())
    return frame


def _produce_frame(
    candidates: list[dict[str, Any]],
    *,
    root: Path,
    written: list[dict[str, str]],
    frame_path: Path,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Run one recon block and return its frame plus the trace's tool calls."""
    root.mkdir(parents=True, exist_ok=True)
    candidates_file = root / "recon-candidates.txt"
    candidates_file.write_text(
        "# 本次执行块的候选对象清单（只用于理解范围，recon 阶段不要读这些源文件本身）\n"
        + "\n".join(str(candidate.get("path") or "") for candidate in candidates)
        + "\n",
        encoding="utf-8",
    )
    source_refs = [(str(item["ref"]), str(item["target"])) for item in written]
    recon_dir = root / "recon"
    recon_dir.mkdir(parents=True, exist_ok=True)
    task_file = recon_dir / "task.yaml"
    task_file.write_text(
        render_recon_contract(frame_path=frame_path, candidates_file=candidates_file, source_refs=source_refs),
        encoding="utf-8",
    )
    rc, log, _wall = run_bb6(recon_dir, task_file, ontology=RECON_ONTOLOGY)
    produced = recon_dir / "workspace" / "frame.json"
    if rc != 0 or not produced.is_file():
        tail = (log or "")[-1200:]
        raise FrameStageError(
            f"contract_violation: recon run produced no frame.json (rc={rc}); tail={tail!r}"
        )
    try:
        frame = json.loads(produced.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FrameStageError(f"contract_violation: frame.json is not valid JSON: {exc}") from exc
    frame = _absolutize_frame_locators(frame, recon_dir)
    frame_path.parent.mkdir(parents=True, exist_ok=True)
    frame_path.write_text(json.dumps(frame, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tool_calls = check_frame.read_tool_calls(recon_dir / "workspace" / ".bb6" / "trace" / "events.jsonl")
    return frame, tool_calls


def run_frame_stage(
    *,
    candidates: list[dict[str, Any]],
    frame_dir: Path | None = None,
    refs_spec: Path | None = None,
    produce: Any = None,
) -> dict[str, Any]:
    """Export refs, obtain + validate the frame, then apply the open-question gate.

    ``produce(frame_path) -> (frame, tool_calls)`` is injectable so tests never
    need a model run; the default runs one real recon block.
    """
    root = Path(frame_dir) if frame_dir is not None else FRAME_DIR
    ref_dir = root / "ref"
    frame_path = root / "frame.json"
    try:
        declaration, base_dir = make_refs.load_spec(Path(refs_spec) if refs_spec else FRAME_SPEC)
        written = make_refs.export_refs(declaration, base_dir, ref_dir)
    except make_refs.RefError as exc:
        raise FrameStageError(f"refs: {exc}") from exc
    ref_files = [Path(item["target"]) for item in written]
    if produce is not None:
        frame, tool_calls = produce(frame_path)
    elif frame_path.is_file():
        # One recon per task, not one per batch: reuse the frame already produced
        # (its reads still come from the recon trace; deleting ``_run/`` re-runs it).
        try:
            frame = json.loads(frame_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise FrameStageError(f"contract_violation: frame.json is not valid JSON: {exc}") from exc
        tool_calls = check_frame.read_tool_calls(
            root / "recon" / "workspace" / ".bb6" / "trace" / "events.jsonl"
        )
    else:
        frame, tool_calls = _produce_frame(candidates, root=root, written=written, frame_path=frame_path)
    problems = check_frame.validate_frame(frame, base_dir=root)
    if problems:
        raise FrameStageError("; ".join(problems))
    # R5: a real open question stops the batch *before* any authoring happens.
    if check_frame.frame_needs_decision(frame):
        raise FrameStop(frame.get("open_questions") or [])
    problems = check_frame.check_recon_reads(
        ref_files, tool_calls, ref_names=[str(item["ref"]) for item in written]
    )
    if problems:
        raise EmptyRecon(problems[0])
    return frame


def maybe_frame_stage(
    *,
    candidates: list[dict[str, Any]],
    frame_dir: Path | None = None,
    refs_spec: Path | None = None,
    produce: Any = None,
) -> dict[str, Any] | None:
    """The switch: ``None`` means the old path ran unchanged."""
    if not frame_stage_enabled():
        return None
    return run_frame_stage(
        candidates=candidates, frame_dir=frame_dir, refs_spec=refs_spec, produce=produce
    )


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def apply_file_limit(batch: dict[str, Any], limit: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Truncate a machine batch for a debug authoring run.

    The receipt is the source of truth for the limited run: `included` is the
    truncated candidate count (not the machine summary's count), and `remaining`
    is derived from the same logical plan. A truncated batch is never a complete
    machine batch, so the caller must not submit it.
    """
    candidates = [candidate for candidate in (batch.get("candidates") or []) if isinstance(candidate, dict)]
    limited = candidates[: max(0, limit)]
    summary = dict(batch.get("authoring_batch") or {})
    included_before = _as_int(summary.get("included"))
    remaining_before = _as_int(summary.get("remaining"))
    total = _as_int(summary.get("total_targets"))
    if remaining_before is None:
        remaining_after = None
    elif total is not None and included_before is not None:
        # covered = total - included - remaining; skipping candidates keeps them pending
        remaining_after = max(0, total - (total - included_before - remaining_before) - len(limited))
    elif total is not None:
        remaining_after = max(0, total - len(limited))
    else:
        remaining_after = max(0, (included_before or 0) + remaining_before - len(limited))
    summary["included"] = len(limited)
    if remaining_after is not None:
        summary["remaining"] = remaining_after
    summary["complete_candidate_set_for_current_batch"] = False
    limited_batch = dict(batch)
    limited_batch["candidates"] = limited
    limited_batch["authoring_batch"] = summary
    receipt = {
        "truncated": True,
        "limit_files": limit,
        "candidates_before": len(candidates),
        "candidates_after": len(limited),
        "included": len(limited),
        "remaining": remaining_after,
    }
    return limited_batch, receipt


def derive_remaining(*, total: int | None, included: int, remaining_before: int | None, accepted: int) -> int | None:
    """Remaining sources after `accepted` of this batch were authored.

    `summary.remaining` describes the state after the *whole* machine batch, so
    copying it makes every reading look frozen. Deriving from `accepted` keeps
    the arithmetic on the same plan: covered = total - included - remaining_before.
    """
    if remaining_before is None:
        return None
    if total is not None:
        covered_before = max(0, total - included - remaining_before)
        return max(0, total - covered_before - accepted)
    return max(0, included + remaining_before - accepted)


def parse_submit_result(output: str) -> dict[str, Any] | None:
    """Decode the JSON object aoci_mcp prints before its human-readable lines."""
    try:
        result, _end = json.JSONDecoder().raw_decode(output.lstrip())
    except (json.JSONDecodeError, AttributeError):
        return None
    return result if isinstance(result, dict) else None


def submit_succeeded(result: dict[str, Any] | None, returncode: int) -> tuple[bool, str]:
    """A submit only succeeded when AOCI actually applied entries.

    aoci_mcp exits 0 when `repair_required` is false, even if the tool returned
    `status=stopped, applied=0` (e.g. code_candidate_batch_incomplete). Treating
    that as success silently loses the whole batch.
    """
    if returncode != 0:
        return False, f"aoci_mcp rc={returncode}"
    if not isinstance(result, dict):
        return False, "aoci_update_entry returned no JSON object"
    status = str(result.get("status") or "")
    applied = _as_int(result.get("applied")) or 0
    findings = [str(item.get("code")) for item in (result.get("findings") or []) if isinstance(item, dict)]
    if status == "stopped":
        return False, f"aoci_update_entry stopped (applied={applied}, findings={findings})"
    if applied <= 0:
        return False, f"aoci_update_entry applied no entries (status={status!r}, findings={findings})"
    return True, ""


def chunk_candidates(candidates: list[dict[str, Any]], *, chars: int, files: int) -> list[list[dict[str, Any]]]:
    """Split a machine batch into balanced chunks.

    The failure this replaces: a cost-driven first-fit produced one-file chunks
    (188 files -> 188 bb6 runs). The rule now is:
      * chunk count = max(ceil(total_cost/chars), ceil(N/files_per_chunk));
      * but never more chunks than floor(N/3) when N>=3, so a chunk does not fall
        under 3 files just because one source is large;
      * sizes are balanced (round-robin), not first-fit.
    """
    count = len(candidates)
    if count == 0:
        return []
    costs = []
    for candidate in candidates:
        path = REPO / str(candidate["path"])
        size = path.stat().st_size if path.is_file() else 0
        costs.append(min(size, 2600) + 400)
    by_chars = max(1, -(-sum(costs) // max(1, chars)))
    by_files = max(1, -(-count // max(1, files)))
    chunks_wanted = max(by_chars, by_files)
    if files >= 3 and count >= 3:
        # only the "no chunk below 3 files" rule applies when the caller asked for >=3
        chunks_wanted = min(chunks_wanted, max(1, count // 3))
    chunks_wanted = min(chunks_wanted, count)
    groups: list[list[dict[str, Any]]] = [[] for _ in range(chunks_wanted)]
    for index, candidate in enumerate(candidates):
        groups[index % chunks_wanted].append(candidate)
    groups = [group for group in groups if group]
    if len(groups) > 1 and len(groups[-1]) == 1:
        # never leave a 1-file chunk when the caller asked for 2+
        groups[-2].extend(groups.pop())
    return groups


def render_materials(
    chunk: list[dict[str, Any]],
    number: int,
    total: int,
    *,
    frame_path: Path | None = None,
    ref_dir: Path | None = None,
    legacy: bool = False,
) -> str:
    frame = Path(frame_path) if frame_path is not None else FRAME_DIR / "frame.json"
    refs = Path(ref_dir) if ref_dir is not None else FRAME_DIR / "ref"
    if legacy:
        # ``BB6_FRAME_STAGE=0``: byte-shaped like the pre-recon materials, including
        # the self-copied tag dictionary (no ref files are exported on this path).
        line_count = sum(
            len(_read_head(REPO / str(c["path"]), 2600).splitlines()) for c in chunk
        ) + 4 * len(chunk)
        lines = [
            f"# AOCI 素材 · batch chunk {number}/{total}",
            "# 每个文件给出：path / E 档 / sha256 / 截断后的正文。",
            "# A/B/C 标签由壳预判（不用你写）；你只写 F/R/A/S。",
            f"# 标签字典：A={A_DICT}；B={B_DICT}；C=9最高..1最低。",
            f"# 整份素材只有这些行（{line_count} 行左右）：",
            "#   一次读完：sources.read {ref:'materials', offset:0, limit:1000}；不要分段读、不要 grep。",
            "#   读完所有文件后再用一次 files.write 写 entries.json；中间不要写占位符。",
            "",
        ]
    else:
        lines = [
            f"# AOCI 素材 · batch chunk {number}/{total}",
            "# 每个文件给出：path / object_ref / source_sha256 / tags / 截断后的正文。",
            "# A/B/C 由壳预判，E 由源码行数算出；你只写 F/R/A/S。",
            "",
            "# 写之前先读这几份参考快照 —— 它们才是判据来源，本素材不抄第二份规则：",
            f"#   frame       {_posix(frame)}",
            f"#   grammar     {_posix(refs / 'entry-grammar.md')}",
            f"#   rules       {_posix(refs / 'rules.md')}",
            f"#   examples    {_posix(refs / 'examples.md')}",
            "# 读法：sources.read 可以反复读、分段读、grep；本文件不设次数上限（只计 budget）。",
            "# 条目格式与字段配额以 grammar / rules 为准；E 字母照本素材给的 tags 写。",
            "",
        ]
    for candidate in chunk:
        path = str(candidate["path"])
        lines.append(f"=== path: {path}")
        lines.append(f"=== object_ref: {candidate.get('object_ref') or ('code:' + path)}")
        lines.append(f"=== source_sha256: {candidate.get('source_sha256')}")
        lines.append(
            f"=== tags: {tag_hints(path, str(candidate.get('expected_e') or ''))}"
        )
        lines.append(_read_head(REPO / path, 2600).rstrip())
        lines.append("")
    return "\n".join(lines)


def render_contract(
    *,
    number: int,
    count: int,
    materials: Path,
    only: str,
    tags: Path,
    frame: Path | None = None,
    ref_dir: Path | None = None,
    frame_enabled: bool = True,
) -> str:
    frame_path = Path(frame) if frame is not None else FRAME_DIR / "frame.json"
    refs = Path(ref_dir) if ref_dir is not None else FRAME_DIR / "ref"
    template = CONTRACT_TEMPLATE.read_text(encoding="utf-8")
    # Windows 路径带反斜杠，直接塞进 YAML 双引号会被当成转义序列
    # （C:\\Users → \\U 要求 8 位十六进制）→ task.yaml 解析失败、chunk 起不来。
    # 统一走正斜杠：Windows 的 argv 解析接受 C:/a/b，YAML 也不需要转义。
    def _path(value: object) -> str:
        return value.as_posix() if isinstance(value, Path) else str(value)

    replacements = {
        "__N__": str(number),
        "__K__": str(count),
        "__MATERIALS__": _path(materials),
        "__PY__": _path(PY),
        "__CHECK__": _path(CHECK),
        "__BATCH__": _path(BATCH_FILE),
        "__ONLY__": only,
        "__TAGS__": _path(tags),
        "__FRAME__": _repo_relative(frame_path),
        "__REFS__": _repo_relative(refs),
    }
    for key, value in replacements.items():
        template = template.replace(key, value)

    # ``reference:`` is the selfhost-layer contract: with the recon stage on, the
    # execution block must cite the frame (and may cite grammar/rules/examples).
    # The bb6 parser has a closed top-level key set, so the rendered task.yaml
    # carries these as ``sources`` -- same files, same authorization, no kernel
    # change. With ``BB6_FRAME_STAGE=0`` the whole section is dropped: the old
    # contract (materials only) is rendered verbatim.
    document = yaml.safe_load(template)
    reference = document.pop("reference", None) or []
    sources = list(document.get("sources") or [])
    if frame_enabled:
        problems = check_frame.validate_contract_document({"reference": reference})
        if problems:
            raise FrameStageError("; ".join(problems))
        sources.extend(reference)
    document["sources"] = sources
    return yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=100000)


def run_bb6(
    run_dir: Path, task_file: Path, *, timeout: int = 1200, ontology: Path | None = None
) -> tuple[int, str, float]:
    """Run one chunk with a hard 1200s wall; on expiry kill the whole process group."""
    run_dir.mkdir(parents=True, exist_ok=True)
    workspace = run_dir / "workspace"
    workspace.mkdir(exist_ok=True)
    out = run_dir / "reports"
    snapshots = run_dir / "snapshots"
    log = run_dir / "bb6.log"
    env = os.environ.copy()
    env.update(ENV)
    env["PYTHONPATH"] = str(REPO / "src") + os.pathsep + env.get("PYTHONPATH", "")
    command = [
        str(PY), "-m", "bobanana6.cli", "run", str(task_file),
        "--ontology", str(ontology or ONTOLOGY),
        "--out", str(out),
        "--snapshots", str(snapshots),
        "--workspace", str(workspace),
        "--strategy", "single",
        "--max-calls", "60",
        "--max-wall-s", "1200",
        "--max-output", "8192",
        "--context-length", "32768",
    ]
    started = time.monotonic()
    try:
        with log.open("w", encoding="utf-8") as stream:
            proc = subprocess.Popen(
                command,
                cwd=str(REPO),
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                proc.wait(timeout=timeout)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                # hard wall: kill the whole group so no orphan request holds the gateway
                try:
                    os.killpg(os.getpgid(proc.pid), 9)
                except (ProcessLookupError, PermissionError):
                    proc.kill()
                proc.wait(timeout=30)
                rc = 124
    except (OSError, ValueError) as exc:
        return -1, f"bb6 could not start: {type(exc).__name__}: {exc}", time.monotonic() - started
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return -2, f"bb6 log missing after run: {type(exc).__name__}: {exc}", time.monotonic() - started
    return rc, text, time.monotonic() - started


def gateway_completions(start_epoch: float, end_epoch: float) -> int:
    """How many `once model=...` completions gw.log recorded in [start, end].

    The wall clock alone cannot tell "slow" from "hang": the gateway logs one
    completion line per finished request. A killed chunk whose window contains
    completions was making progress (slow); an empty window is a real hang.
    """
    log = Path("/root/gw/gw.log")
    if not log.is_file():
        return -1
    today = time.strftime("%Y-%m-%d")
    count = 0
    low, high = start_epoch - 90.0, end_epoch + 30.0
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return -1
    for line in lines:
        match = re.match(r"\[(\d{2}:\d{2}:\d{2})\] once model=", line)
        if not match:
            continue
        try:
            stamp = time.mktime(time.strptime(f"{today} {match.group(1)}", "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            continue
        if low <= stamp <= high:
            count += 1
    return count


def trace_totals(workspace: Path) -> dict[str, int]:
    totals = {"requests": 0, "tokens": 0}
    events = workspace / ".bb6" / "trace" / "events.jsonl"
    if not events.is_file():
        return totals
    for line in events.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "run/end":
            payload = event.get("payload") or {}
            totals["requests"] = int(payload.get("requests") or 0)
            totals["tokens"] = int(payload.get("tokens") or 0)
    return totals


def run_check(run_dir: Path, *, batch: Path, entries: Path, only: str, tags: Path) -> tuple[bool, str]:
    command = [
        str(PY), str(CHECK), "--batch", str(batch), "--entries", str(entries),
        "--only", only, "--tags", str(tags),
    ]
    completed = subprocess.run(command, cwd=str(run_dir), capture_output=True, text=True, check=False)
    return completed.returncode == 0, (completed.stdout + completed.stderr).strip()


def author_chunk(
    candidates: list[dict[str, Any]], *, number: int, chunk_index: int, chunk_total: int,
    chars: int, files: int, frame_dir: Path | None = None, frame_enabled: bool = True,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    root = Path(frame_dir) if frame_dir is not None else FRAME_DIR
    chunk_dir = RUNS / f"batch-{number:02d}" / f"chunk-{chunk_index:02d}"
    shutil.rmtree(chunk_dir, ignore_errors=True)
    chunk_dir.mkdir(parents=True)
    materials = chunk_dir / "materials.txt"
    materials.write_text(
        render_materials(
            candidates, chunk_index, chunk_total,
            frame_path=root / "frame.json", ref_dir=root / "ref",
            legacy=not frame_enabled,
        ),
        encoding="utf-8",
    )
    tags = {
        str(candidate["path"]): tag_hints(
            str(candidate["path"]), str(candidate.get("expected_e") or "")
        )
        for candidate in candidates
    }
    tags_path = chunk_dir / "tags.json"
    tags_path.write_text(json.dumps(tags, ensure_ascii=False, indent=2), encoding="utf-8")
    only = ",".join(str(candidate["path"]) for candidate in candidates)
    task_file = chunk_dir / "task.yaml"
    task_file.write_text(
        render_contract(
            number=number,
            count=len(candidates),
            materials=Path(os.path.relpath(materials, REPO)),
            only=only,
            tags=tags_path,
            frame=root / "frame.json",
            ref_dir=root / "ref",
            frame_enabled=frame_enabled,
        ),
        encoding="utf-8",
    )

    reading: dict[str, Any] = {"chunk": chunk_index, "files": len(candidates), "rounds": 0, "hangs": 0}
    for attempt in range(1, 4):
        reading["rounds"] = attempt
        started = time.time()
        rc, _log, wall = run_bb6(chunk_dir / f"try-{attempt}", task_file)
        finished = time.time()
        workspace_entries = chunk_dir / f"try-{attempt}" / "workspace" / "entries.json"
        reading.update(
            {
                "rc": rc,
                "wall_s": round(wall, 1),
                "bb6_tail": (_log or "")[-3000:],
                **trace_totals(chunk_dir / f"try-{attempt}" / "workspace"),
            }
        )
        if rc == 124:
            completions = gateway_completions(started, finished)
            reading["gateway_completions"] = completions
            if completions > 0:
                reading["slow"] = True
                reading["error"] = f"chunk was slow (killed at 1200s; gw.log has {completions} completions)"
                continue
            reading["hangs"] += 1
            reading["error"] = f"true hang (no gw.log completion in window; {completions=})"
            if reading["hangs"] >= 2:
                raise SystemExit(
                    f"STOP: chunk {chunk_index} had two consecutive true hangs (no gw.log completion); "
                    f"last bb6_tail={(reading.get('bb6_tail') or '')[-1200:]}"
                )
            continue
        if rc != 0 or not workspace_entries.is_file():
            reading["error"] = f"bb6 rc={rc}" if rc else "entries.json missing"
            continue
        candidates_entries = json.loads(workspace_entries.read_text(encoding="utf-8"))
        raw_file = chunk_dir / f"try-{attempt}" / "entries.raw.json"
        raw_file.write_text(json.dumps(candidates_entries, ensure_ascii=False, indent=2), encoding="utf-8")
        ok, detail = run_check(
            chunk_dir, batch=BATCH_FILE, entries=raw_file, only=only, tags=tags_path
        )
        reading["local_check"] = detail.splitlines()[-1] if detail else ""
        if ok:
            return [entry for entry in candidates_entries.get("entries", []) if isinstance(entry, dict)], reading
        reading["error"] = detail
        # keep the failed attempt for diagnosis; the next attempt gets a fresh dir/model sample
    return [], reading


def compose_entry(path: str, tags: str, fields: dict[str, Any]) -> str:
    def clean(name: str) -> str:
        value = str(fields.get(name) or "").strip().replace("|", "／")
        return value

    return (
        f"{path}[{tags}]: F:{clean('F')} | R:{clean('R') or '-'} | "
        f"A:{clean('A') or '-'} | S:{clean('S') or '-'}"
    )


def load_completed_entries(batch_dir: Path, candidates: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Reuse entries from earlier chunk runs that already passed the local gate.

    chunk-01/02's six entries are good work; a slow chunk-03 must not throw them
    away. Anything that fails the gate is dropped and re-authored.
    """
    found: dict[str, dict[str, Any]] = {}
    sources = [batch_dir / "reuse.json", *sorted(batch_dir.glob("chunk-*/try-*/workspace/entries.json"))]
    for path in sources:
        if not path.is_file():
            continue
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for entry in document.get("entries", []):
            if isinstance(entry, dict) and entry.get("path") and entry.get("entry"):
                found[str(entry["path"])] = entry
    expected = {str(candidate["path"]) for candidate in candidates}
    found = {path: entry for path, entry in found.items() if path in expected}
    if not found:
        return {}

    # ★ 逐条复用，不做「全过才复用」——
    #   旧写法把 28 条捆在一起判，只要一条不过就整批丢弃（实测：一条 F 超长 1 个字，
    #   28 条全部重写）。既然是逐条作者化的，回收也该逐条。
    probe = batch_dir / "reuse.json"
    tags = batch_dir / "reuse-tags.json"
    tags.write_text("{}", encoding="utf-8")
    kept: dict[str, dict[str, Any]] = {}
    rejected: dict[str, str] = {}
    for path, entry in found.items():
        probe.write_text(json.dumps({"entries": [entry]}, ensure_ascii=False), encoding="utf-8")
        ok, detail = run_check(
            batch_dir,
            batch=BATCH_FILE,
            entries=probe,
            only=path,
            tags=tags,
        )
        if ok:
            kept[path] = entry
        else:
            rejected[path] = (detail or "")[-300:].strip()
    if rejected:
        (batch_dir / "reuse-rejected.json").write_text(
            json.dumps(rejected, ensure_ascii=False, indent=2), encoding="utf-8")
    if not kept:
        return {}
    probe.write_text(json.dumps({"entries": list(kept.values())}, ensure_ascii=False), encoding="utf-8")
    return kept


def process_batch(
    number: int,
    *,
    chars: int,
    files: int,
    dry_run: bool,
    allow_submit: bool = True,
    batch_override: dict[str, Any] | None = None,
    frame_dir: Path | None = None,
    refs_spec: Path | None = None,
    frame_producer: Any = None,
    frame_enabled: bool | None = None,
) -> dict[str, Any]:
    batch = batch_override if batch_override is not None else json.loads(BATCH_FILE.read_text(encoding="utf-8"))
    summary = batch.get("authoring_batch") or {}
    candidates = [candidate for candidate in (batch.get("candidates") or []) if isinstance(candidate, dict)]
    identity = str(summary.get("batch_identity") or "")
    reading: dict[str, Any] = {
        "batch": number,
        "batch_identity": identity,
        "included": len(candidates),
        "remaining": None,
        "chunks": 0,
        "accepted": 0,
        "requests": 0,
        "tokens": 0,
        "wall_s": 0.0,
        "repair_rounds": 0,
    }
    if not candidates:
        return reading

    # R1: no frame, no execution block. With ``BB6_FRAME_STAGE=0`` this is a
    # no-op and the old materials/contract path is rendered instead.
    enabled = frame_stage_enabled() if frame_enabled is None else frame_enabled
    if enabled:
        try:
            frame = run_frame_stage(
                candidates=candidates,
                frame_dir=frame_dir,
                refs_spec=refs_spec,
                produce=frame_producer,
            )
        except FrameStop as stop:
            reading["frame_stop"] = list(stop.questions)
            print(
                "FRAME_STOP: open_questions non-empty; the whole batch stops and no "
                "entries.json is written",
                file=sys.stderr,
            )
            for question in stop.questions:
                print(f"  - {question}", file=sys.stderr)
            raise SystemExit(2)
        except FrameStageError as exc:
            reading["frame_error"] = str(exc)
            print(f"FRAME_ERROR: {exc}", file=sys.stderr)
            raise SystemExit(1)
        reading["frame"] = str(
            (Path(frame_dir) if frame_dir is not None else FRAME_DIR) / "frame.json"
        )

    batch_dir = RUNS / f"batch-{number:02d}"
    batch_dir.mkdir(parents=True, exist_ok=True)
    existing = load_completed_entries(batch_dir, candidates)
    pending = [candidate for candidate in candidates if str(candidate["path"]) not in existing]
    chunks = chunk_candidates(pending, chars=chars, files=files)
    collected: dict[str, dict[str, Any]] = {str(path): entry for path, entry in existing.items()}
    reading["reused"] = len(existing)
    chunk_readings = []
    zero_streak = 0
    for index, chunk in enumerate(chunks, start=1):
        entries, chunk_reading = author_chunk(
            chunk, number=number, chunk_index=index, chunk_total=len(chunks), chars=chars, files=files,
            frame_dir=frame_dir, frame_enabled=enabled,
        )
        chunk_readings.append(chunk_reading)
        reading["requests"] += int(chunk_reading.get("requests") or 0)
        reading["tokens"] += int(chunk_reading.get("tokens") or 0)
        reading["wall_s"] += float(chunk_reading.get("wall_s") or 0.0)
        for entry in entries:
            collected[str(entry["path"])] = entry
        if not entries:
            zero_streak += 1
            if zero_streak >= 3:
                reading["stop_reason"] = "three consecutive chunks produced 0 entries"
                reading["last_rejection"] = (chunk_reading.get("error") or "")[:4000]
                reading["last_bb6_rc"] = chunk_reading.get("rc")
                raise SystemExit(
                    "STOP: three consecutive chunks produced 0 entries; "
                    f"last rc={chunk_reading.get('rc')} check={chunk_reading.get('local_check')!r} "
                    f"bb6_tail={(chunk_reading.get('bb6_tail') or '')[-1500:]}"
                )
        else:
            zero_streak = 0
        if len(entries) < len(chunk):
            reading.setdefault("failed_chunks", []).append(
                {"chunk": index, "expected": len(chunk), "got": len(entries), "error": chunk_reading.get("error")}
            )
    reading["chunks"] = len(chunks)
    reading["chunk_runs"] = chunk_readings

    tags = {
        str(candidate["path"]): tag_hints(
            str(candidate["path"]), str(candidate.get("expected_e") or "")
        )
        for candidate in candidates
    }
    final_entries = []
    normalized: list[dict[str, object]] = []
    for candidate in candidates:
        path = str(candidate["path"])
        entry = collected.get(path)
        if entry is None:
            continue
        raw_entry = entry.get("entry") or compose_entry(path, tags[path], entry)
        # ★ 送进去的必须是**判分器看到的那一条**：判分时会做形式归一（分隔符、超长），
        #   如果提交还用原始文本，等于"判的和交的不是同一个东西"。
        entry_text, notes = normalize_entry(raw_entry, path)
        if notes:
            normalized.append({"path": path, "notes": notes})
        final_entries.append(
            {
                "object_ref": candidate.get("object_ref") or f"code:{path}",
                "path": path,
                "candidate_id": candidate.get("candidate_id"),
                "source_sha256": candidate.get("source_sha256"),
                "entry": entry_text,
            }
        )
    if normalized:
        reading["normalized"] = normalized
    batch_dir = RUNS / f"batch-{number:02d}"
    batch_dir.mkdir(parents=True, exist_ok=True)
    entries_file = batch_dir / "entries.json"
    entries_file.write_text(
        json.dumps({"batch_identity": identity, "entries": final_entries}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    reading["accepted"] = len(final_entries)
    reading["remaining"] = derive_remaining(
        total=_as_int(summary.get("total_targets")),
        included=len(candidates),
        remaining_before=_as_int(summary.get("remaining")),
        accepted=len(final_entries),
    )
    reading["entries_file"] = str(entries_file)
    reading["complete"] = len(final_entries) == len(candidates)

    if dry_run or not reading["complete"] or not allow_submit:
        reading["submitted"] = False
        if not allow_submit:
            reading["submitted_reason"] = "truncated batch is not a complete machine batch"
        return reading

    # submit once, then at most one repair of the same full batch
    for repair_round in range(2):
        reading["repair_rounds"] = repair_round
        completed = subprocess.run(
            [str(PY), str(MCP_CLIENT), "submit", "--entries", str(entries_file), "--batch", str(BATCH_FILE)],
            cwd=str(REPO), capture_output=True, text=True, check=False,
        )
        output = (completed.stdout + completed.stderr).strip()
        (batch_dir / f"submit-{repair_round}.out").write_text(output, encoding="utf-8")
        result = parse_submit_result(output)
        ok, reason = submit_succeeded(result, completed.returncode)
        reading["submit_rc"] = completed.returncode
        reading["submit_status"] = (result or {}).get("status")
        reading["submit_attempted"] = (result or {}).get("attempted")
        reading["submit_applied"] = (result or {}).get("applied")
        reading["submitted"] = ok
        if ok:
            reading["submit_error"] = ""
            break
        reading["submit_error"] = reason
        if (result or {}).get("status") == "stopped":
            break
        if "repair_required" not in output and "repair" not in output.lower():
            break
    return reading


def aoci_check() -> dict[str, Any]:
    completed = subprocess.run(
        ["aoci", "check", "--repo", str(REPO), "--json"], capture_output=True, text=True, timeout=2400, check=False
    )
    try:
        document = json.loads(completed.stdout)
    except json.JSONDecodeError:
        document = {"exit_code": completed.returncode, "raw": (completed.stdout + completed.stderr)[:2000]}
    document["exit_code"] = completed.returncode
    return document


def aoci_status_entries() -> int | None:
    completed = subprocess.run(
        ["aoci", "status", "--repo", str(REPO)], capture_output=True, text=True, timeout=600, check=False
    )
    match = re.search(r"索引条目\s*(\d+)", completed.stdout)
    return int(match.group(1)) if match else None


def refresh_batch() -> dict[str, Any]:
    completed = subprocess.run(
        [str(PY), str(MCP_CLIENT), "batch", "--out", str(BATCH_FILE)],
        cwd=str(REPO), capture_output=True, text=True, check=False, timeout=2400,
    )
    if completed.returncode != 0:
        raise SystemExit(f"aoci_maintain failed rc={completed.returncode}: {completed.stderr[-2000:]}")
    return json.loads(BATCH_FILE.read_text(encoding="utf-8"))


def append_ledger(reading: dict[str, Any]) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    with (RUNS / "ledger.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(reading, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--once", action="store_true", help="process the current .aoci/batch.json only")
    parser.add_argument("--dry-run", action="store_true", help="author + local check, do not submit")
    parser.add_argument("--max-batches", type=int, default=25)
    parser.add_argument("--chunk-chars", type=int, default=14000)
    parser.add_argument("--files-per-chunk", type=int, default=2)
    parser.add_argument("--refresh", action="store_true", help="call aoci_maintain before the first batch")
    parser.add_argument("--limit-files", type=int, default=0, help="debug: only author the first N candidates")
    args = parser.parse_args(argv)

    if args.refresh or not BATCH_FILE.is_file():
        refresh_batch()
    if (RUNS / "state.json").is_file():
        state = json.loads((RUNS / "state.json").read_text(encoding="utf-8"))
    else:
        state = {"batch": 0, "seen": []}

    done = 0
    while done < args.max_batches:
        batch = json.loads(BATCH_FILE.read_text(encoding="utf-8"))
        candidates = batch.get("candidates") or []
        summary = batch.get("authoring_batch") or {}
        identity = str(summary.get("batch_identity") or "")
        inclusion = (identity, int(summary.get("included") or 0))
        if not candidates:
            print("no candidates left; stopping")
            break
        if inclusion in {tuple(item) for item in state.get("seen", [])}:
            print(f"no progress: batch_identity {identity[:12]} with included={inclusion[1]} seen twice; stopping")
            break
        state["batch"] += 1
        number = state["batch"]
        limit_receipt = None
        batch_override = None
        if args.limit_files:
            batch_override, limit_receipt = apply_file_limit(batch, args.limit_files)
            summary = batch_override.get("authoring_batch") or {}
        print(f"=== batch {number}: included={summary.get('included')} remaining={summary.get('remaining')} ===")
        reading = process_batch(
            number,
            chars=args.chunk_chars,
            files=args.files_per_chunk,
            dry_run=args.dry_run,
            allow_submit=limit_receipt is None,
            batch_override=batch_override,
        )
        if limit_receipt:
            reading.update(limit_receipt)
            append_ledger(reading)
            print(json.dumps({key: reading.get(key) for key in (
                "batch", "included", "remaining", "accepted", "truncated", "candidates_before",
                "candidates_after",
            )}, ensure_ascii=False))
            print(
                "limited authoring run: full batch left in .aoci/batch.json and NOT submitted "
                f"({limit_receipt['candidates_after']}/{limit_receipt['candidates_before']} candidates)",
                file=sys.stderr,
            )
            return 0
        if not args.dry_run:
            if reading.get("complete") and not reading.get("submitted"):
                append_ledger(reading)
                print(f"SUBMIT FAILED: {reading.get('submit_error')}", file=sys.stderr)
                print(
                    f"batch {number} left in .aoci/batch.json for inspection; nothing was applied",
                    file=sys.stderr,
                )
                return 2
            check = aoci_check()
            reading["check_exit"] = check.get("exit_code")
            reading["check_findings"] = len(check.get("findings") or [])
            reading["index_entries"] = aoci_status_entries()
        append_ledger(reading)
        if not reading.get("complete") and not args.dry_run:
            print("batch incomplete: not submitting; stopping for repair")
            break
        print(json.dumps({key: reading.get(key) for key in (
            "batch", "included", "accepted", "requests", "wall_s", "submit_rc",
            "check_exit", "check_findings", "index_entries",
        )}, ensure_ascii=False))
        state.setdefault("seen", []).append(list(inclusion))
        (RUNS / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.move(str(BATCH_FILE), str(RUNS / f"batch-{number:02d}" / "batch.json"))
        done += 1
        if args.once:
            break
        refresh_batch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
