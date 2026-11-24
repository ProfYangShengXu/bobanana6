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

REPO = Path(__file__).resolve().parents[1]
PY = Path(sys.executable)
TOOLS = REPO / "tools"
RUNS = REPO / ".aoci" / "runs"
BATCH_FILE = REPO / ".aoci" / "batch.json"
CONTRACT_TEMPLATE = REPO / "contracts" / "aoci-batch.yaml"
ONTOLOGY = REPO / "contracts" / "aoci-ontology.yaml"
MCP_CLIENT = TOOLS / "aoci_mcp.py"
CHECK = TOOLS / "check_entries.py"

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


def tag_hints(path: str, expected_e: str) -> str:
    """Deterministic A+B+C+E for one file (E comes from the machine batch)."""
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


def render_materials(chunk: list[dict[str, Any]], number: int, total: int) -> str:
    lines = [
        f"# AOCI 素材 · batch chunk {number}/{total}",
        "# 每个文件给出：path / E 档 / sha256 / 截断后的正文。",
        "# A/B/C 标签由壳预判（不用你写）；你只写 F/R/A/S。",
        f"# 标签字典：A={A_DICT}；B={B_DICT}；C=9最高..1最低。",
        f"# 整份素材只有这些行（{sum(len(_read_head(REPO / str(c['path']), 2600).splitlines()) for c in chunk) + 4 * len(chunk)} 行左右）：",
        "#   一次读完：sources.read {ref:'materials', offset:0, limit:1000}；不要分段读、不要 grep。",
        "#   读完所有文件后再用一次 files.write 写 entries.json；中间不要写占位符。",
        "",
    ]
    for candidate in chunk:
        path = str(candidate["path"])
        lines.append(f"=== path: {path}")
        lines.append(f"=== object_ref: {candidate.get('object_ref') or ('code:' + path)}")
        lines.append(f"=== source_sha256: {candidate.get('source_sha256')}")
        lines.append(f"=== tags: {tag_hints(path, str(candidate.get('expected_e') or ''))}")
        lines.append(_read_head(REPO / path, 2600).rstrip())
        lines.append("")
    return "\n".join(lines)


def render_contract(*, number: int, count: int, materials: Path, only: str, tags: Path) -> str:
    template = CONTRACT_TEMPLATE.read_text(encoding="utf-8")
    # Windows 路径带反斜杠，直接塞进 YAML 双引号会被当成转义序列
    # （C:\\Users → \\U 要求 8 位十六进制）→ task.yaml 解析失败、chunk 起不来。
    # 统一走正斜杠：Windows 的 argv 解析接受 C:/a/b，YAML 也不需要转义。
    def _posix(value: object) -> str:
        return value.as_posix() if isinstance(value, Path) else str(value)

    replacements = {
        "__N__": str(number),
        "__K__": str(count),
        "__MATERIALS__": _posix(materials),
        "__PY__": _posix(PY),
        "__CHECK__": _posix(CHECK),
        "__BATCH__": _posix(BATCH_FILE),
        "__ONLY__": only,
        "__TAGS__": _posix(tags),
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def run_bb6(run_dir: Path, task_file: Path, *, timeout: int = 1200) -> tuple[int, str, float]:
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
        "--ontology", str(ONTOLOGY),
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
    chars: int, files: int,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    chunk_dir = RUNS / f"batch-{number:02d}" / f"chunk-{chunk_index:02d}"
    shutil.rmtree(chunk_dir, ignore_errors=True)
    chunk_dir.mkdir(parents=True)
    materials = chunk_dir / "materials.txt"
    materials.write_text(render_materials(candidates, chunk_index, chunk_total), encoding="utf-8")
    tags = {str(candidate["path"]): tag_hints(str(candidate["path"]), str(candidate.get("expected_e") or "")) for candidate in candidates}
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
    probe = batch_dir / "reuse.json"
    probe.write_text(json.dumps({"entries": list(found.values())}, ensure_ascii=False), encoding="utf-8")
    tags = batch_dir / "reuse-tags.json"
    tags.write_text("{}", encoding="utf-8")
    ok, _detail = run_check(
        batch_dir,
        batch=BATCH_FILE,
        entries=probe,
        only=",".join(sorted(found)),
        tags=tags,
    )
    return found if ok else {}


def process_batch(
    number: int,
    *,
    chars: int,
    files: int,
    dry_run: bool,
    allow_submit: bool = True,
    batch_override: dict[str, Any] | None = None,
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
            chunk, number=number, chunk_index=index, chunk_total=len(chunks), chars=chars, files=files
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
        str(candidate["path"]): tag_hints(str(candidate["path"]), str(candidate.get("expected_e") or ""))
        for candidate in candidates
    }
    final_entries = []
    for candidate in candidates:
        path = str(candidate["path"])
        entry = collected.get(path)
        if entry is None:
            continue
        final_entries.append(
            {
                "object_ref": candidate.get("object_ref") or f"code:{path}",
                "path": path,
                "candidate_id": candidate.get("candidate_id"),
                "source_sha256": candidate.get("source_sha256"),
                "entry": entry.get("entry") or compose_entry(path, tags[path], entry),
            }
        )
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
