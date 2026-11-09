"""现场记录层（A1/A2/A3）+ 三条工具修复（B1/B2/B3）+ 七条反例。

七条反例逐条对应任务书「阶段 2」：

```
① 契约给绝对 output，规范化后仍绝对           → 红   test_absolute_deliverable_outside_the_workspace_is_refused
② shell 重定向写交付物                          → 被拒 test_shell_redirect_into_a_deliverable_is_refused
③ files_write 回执缺 sha256                    → 红   test_a_receipt_without_sha256_fails_the_validator
④ 事件流缺 model/request                       → 校验脚本红
⑤ 事件流 seq 不单调 / 行被改写                 → 校验脚本红
⑥ 抛异常的那次运行没有 run/end                 → 红
⑦ prune 发生但没写 prune 记录                  → 红
```

`tools/check_trace.py` 是独立脚本；这里用 importlib 载入它的 ``validate_records``。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fakes import toolset_for

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bobanana6.agentloop.tools import ToolCall
from bobanana6.assemble_impl.produce import LoopIOImpl
from bobanana6.contract import ContractParseError, parse_contract
from bobanana6.core.model import Budget, Subtask
from bobanana6.services import BoundWorkspace, WorkspaceError, build_registry
from bobanana6.services.trace_record import (
    ARTIFACT_WRITE,
    BLOCK_END,
    BLOCK_START,
    MODEL_REQUEST,
    MODEL_RESPONSE,
    PRUNE,
    RUN_END,
    RUN_START,
    TOOL_CALL,
    TOOL_RESULT,
    VERIFY_REPORT,
    TraceRecord,
    clip_text,
)
from bobanana6.services.workspace import shell_write_targets

# --------------------------------------------------------------------------- #
# 独立校验脚本
# --------------------------------------------------------------------------- #


def _checker():
    spec = importlib.util.spec_from_file_location("check_trace", REPO / "tools" / "check_trace.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_stream(path: Path, records: list[dict]) -> None:
    """Write a synthetic stream with a correct ``prev`` chain (for negative cases)."""
    lines: list[bytes] = []
    previous = ""
    for record in records:
        payload = dict(record)
        payload.setdefault("run_id", "r1")
        payload.setdefault("t", 1)
        payload.setdefault("block_id", "T-01")
        payload.setdefault("step", 0)
        payload.setdefault("src_seq", None)
        payload["prev"] = previous
        line = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        lines.append(line)
        previous = hashlib.sha256(line).hexdigest()
    path.write_bytes(b"\n".join(lines) + b"\n")


def _valid_stream() -> list[dict]:
    sha = hashlib.sha256(b"sys").hexdigest()
    return [
        {"seq": 1, "type": RUN_START, "block_id": "", "payload": {"task": "t"}},
        {"seq": 2, "type": BLOCK_START, "block_id": "T-01", "payload": {"block_id": "T-01"}},
        {
            "seq": 3,
            "type": MODEL_REQUEST,
            "block_id": "T-01",
            "payload": {
                "messages": 10,
                "est_input_tokens": 100,
                "system_sha256": sha,
                "tools": ["files.write"],
            },
        },
        {"seq": 4, "type": MODEL_RESPONSE, "block_id": "T-01", "payload": {"tool_calls": ["files.write"]}},
        {"seq": 5, "type": TOOL_CALL, "block_id": "T-01", "payload": {"call_id": "c1", "tool": "files.write"}},
        {"seq": 6, "type": TOOL_RESULT, "block_id": "T-01", "payload": {"call_id": "c1", "ok": True}},
        {
            "seq": 7,
            "type": ARTIFACT_WRITE,
            "block_id": "T-01",
            "payload": {
                "path": "out.csv",
                "path_abs": "/ws/out.csv",
                "bytes": 3,
                "sha256": sha,
                "overwrote": False,
            },
        },
        {"seq": 8, "type": PRUNE, "block_id": "T-01", "payload": {"dropped_messages": 2, "reason": "compaction"}},
        {
            "seq": 9,
            "type": MODEL_REQUEST,
            "block_id": "T-01",
            "payload": {
                "messages": 6,
                "est_input_tokens": 60,
                "system_sha256": sha,
                "tools": ["files.write"],
            },
        },
        {"seq": 10, "type": VERIFY_REPORT, "block_id": "V1", "payload": {"assertion_id": "C1", "ok": True}},
        {"seq": 11, "type": BLOCK_END, "block_id": "T-01", "payload": {"block_id": "T-01"}},
        {
            "seq": 12,
            "type": RUN_END,
            "block_id": "",
            "payload": {"reward": 1.0, "requests": 2, "tokens": 160, "ok": True},
        },
    ]


def test_a_valid_stream_passes_the_validator(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    _write_stream(path, _valid_stream())
    problems, summary = _checker().check_file(path)
    assert problems == []
    assert summary["events"] == 12


def test_missing_model_request_fails_the_validator(tmp_path: Path) -> None:
    """④ 缺 model/request → 红（它回答的是"模型当时看到了什么"）。"""
    records = [record for record in _valid_stream() if record["type"] != MODEL_REQUEST]
    path = tmp_path / "events.jsonl"
    _write_stream(path, records)
    problems, _summary = _checker().check_file(path)
    assert any("model/request" in problem for problem in problems)


def test_non_monotonic_seq_fails_the_validator(tmp_path: Path) -> None:
    """⑤ seq 不单调 → 红。"""
    records = _valid_stream()
    records[4]["seq"] = 99
    path = tmp_path / "events.jsonl"
    _write_stream(path, records)
    problems, _summary = _checker().check_file(path)
    assert any("seq is not contiguous" in problem for problem in problems)


def test_rewritten_line_fails_the_validator(tmp_path: Path) -> None:
    """⑤ 行被改写 → prev 链对不上 → 红。"""
    path = tmp_path / "events.jsonl"
    _write_stream(path, _valid_stream())
    lines = path.read_bytes().split(b"\n")
    lines[2] = lines[2].replace(b'"messages":10', b'"messages":11')  # rewrite line 3 in place
    path.write_bytes(b"\n".join(lines))
    problems, _summary = _checker().check_file(path)
    assert any("rewritten" in problem for problem in problems)


def test_missing_run_end_fails_the_validator(tmp_path: Path) -> None:
    """⑥ 抛异常的那次运行没有 run/end → 红。"""
    records = [record for record in _valid_stream() if record["type"] != RUN_END]
    path = tmp_path / "events.jsonl"
    _write_stream(path, records)
    problems, _summary = _checker().check_file(path)
    assert any("no run/end" in problem for problem in problems)


def test_prune_missing_when_messages_shrink_fails_the_validator(tmp_path: Path) -> None:
    """⑦ prune 发生但没写 prune 记录 → 红（靠 messages 条数下降反查）。"""
    records = [record for record in _valid_stream() if record["type"] != PRUNE]
    # The second request must move up so seq stays contiguous after the removal.
    records[7]["seq"] = 8
    records[8]["seq"] = 9
    records[9]["seq"] = 10
    records[10]["seq"] = 11
    path = tmp_path / "events.jsonl"
    _write_stream(path, records)
    problems, _summary = _checker().check_file(path)
    assert any("no prune record" in problem for problem in problems)


def test_a_receipt_without_sha256_fails_the_validator(tmp_path: Path) -> None:
    """③ files_write 回执缺 sha256 → 红。"""
    records = _valid_stream()
    for record in records:
        if record["type"] == ARTIFACT_WRITE:
            record["payload"].pop("sha256")
    path = tmp_path / "events.jsonl"
    _write_stream(path, records)
    problems, _summary = _checker().check_file(path)
    assert any("artifact/write.sha256" in problem for problem in problems)


# --------------------------------------------------------------------------- #
# A1 / A2 / A3：事件流本身
# --------------------------------------------------------------------------- #


def test_event_stream_has_the_required_fields_and_types(tmp_path: Path) -> None:
    trace = TraceRecord(root=tmp_path / "ws", run_id="run-1", fsync=False)
    sha = hashlib.sha256(b"system").hexdigest()
    trace.emit(RUN_START, {"task": "t", "model": "m"})
    trace.emit(BLOCK_START, {"block_id": "T-01"}, block_id="T-01")
    request_seq = trace.emit(
        MODEL_REQUEST,
        {"messages": 2, "system_sha256": sha, "tools": [], "est_input_tokens": 5},
        block_id="T-01",
        step=1,
    )
    trace.emit(
        MODEL_RESPONSE,
        {"finish_reason": "stop", "content_chars": 3, "tool_calls": []},
        block_id="T-01",
        step=1,
        src_seq=request_seq,
    )
    call_seq = trace.emit(TOOL_CALL, {"call_id": "c1", "tool": "files.write"}, block_id="T-01", step=1)
    trace.emit(
        TOOL_RESULT, {"call_id": "c1", "ok": True, "exit_code": None}, block_id="T-01", step=1, src_seq=call_seq
    )
    trace.emit(
        ARTIFACT_WRITE,
        {"path": "out.csv", "path_abs": "/ws/out.csv", "bytes": 3, "sha256": sha, "overwrote": False},
        block_id="T-01",
        step=1,
    )
    trace.emit(VERIFY_REPORT, {"assertion_id": "C1", "ok": True, "detail": ""}, block_id="V1")
    trace.emit(PRUNE, {"dropped_messages": 1, "reason": "compaction"}, block_id="T-01", step=2)
    trace.emit(BLOCK_END, {"block_id": "T-01", "exit_reason": "ok", "duration_ms": 5}, block_id="T-01")
    trace.emit(RUN_END, {"reward": 1.0, "requests": 1, "tokens": None, "ok": True})
    trace.close(run_meta={"task": "t", "model": "m"})

    path = tmp_path / "ws" / ".bb6" / "trace" / "events.jsonl"
    lines = path.read_text(encoding="utf-8").split("\n")[:-1]
    records = [json.loads(line) for line in lines]
    assert [record["type"] for record in records] == [
        RUN_START,
        BLOCK_START,
        MODEL_REQUEST,
        MODEL_RESPONSE,
        TOOL_CALL,
        TOOL_RESULT,
        ARTIFACT_WRITE,
        VERIFY_REPORT,
        PRUNE,
        BLOCK_END,
        RUN_END,
    ]
    for index, record in enumerate(records, 1):
        assert record["seq"] == index
        assert record["run_id"] == "run-1"
        assert isinstance(record["t"], int) and record["t"] > 0
        assert isinstance(record["block_id"], str)
        assert isinstance(record["step"], int)
        assert isinstance(record["payload"], dict)
        assert "src_seq" in record
    # 成对：tool/result 指向 tool/call 的 seq；model/response 指向 model/request 的 seq。
    assert records[4]["src_seq"] is None
    assert records[5]["src_seq"] == records[4]["seq"]
    assert records[2]["src_seq"] is None
    assert records[3]["src_seq"] == records[2]["seq"]
    # 校验脚本本身也认这份流。
    problems, _summary = _checker().check_file(path)
    assert problems == []
    # manifest 回答 run_id -> 任务名 / 模型 / 起止时间。
    manifest = json.loads((tmp_path / "ws" / ".bb6" / "trace" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["runs"]["run-1"]["task"] == "t"
    assert manifest["runs"]["run-1"]["model"] == "m"
    assert manifest["events"]["count"] == 11


def test_a_crashed_run_resumes_on_the_same_file(tmp_path: Path) -> None:
    """A3: 进程崩溃后重跑接在同一个文件后面（seq 续号、残行丢弃）。"""
    root = tmp_path / "ws"
    first = TraceRecord(root=root, run_id="run-1", fsync=False)
    first.emit(RUN_START, {"task": "t"})
    first.emit(RUN_END, {"reward": None, "requests": 0, "tokens": None, "ok": False})
    first.close()
    path = root / ".bb6" / "trace" / "events.jsonl"
    assert path.read_bytes().endswith(b"\n")
    # Simulate a torn final write: half a record, no newline.
    with path.open("ab") as handle:
        handle.write(b'{"run_id":"run-2","seq":3,"type":"run/start"')

    second = TraceRecord(root=root, run_id="run-2", fsync=False)
    assert second.recovered is True
    assert second.resumed_from == 2
    seq = second.emit(BLOCK_START, {"block_id": "T-01"}, block_id="T-01")
    assert seq == 3
    second.emit(RUN_END, {"reward": None, "requests": 0, "tokens": None, "ok": False})
    second.close(run_meta={"task": "t", "model": "m"})
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [record["seq"] for record in records] == [1, 2, 3, 4]
    assert records[2]["prev"] == hashlib.sha256(
        path.read_text(encoding="utf-8").splitlines()[1].encode()
    ).hexdigest()


def test_clip_text_reports_the_rule_and_original_length() -> None:
    stored, meta = clip_text("x" * 100, limit=10)
    assert len(stored) > 10
    assert meta["chars"] == 100 and meta["truncated"] is True
    assert "rule" in meta


# --------------------------------------------------------------------------- #
# B1：契约 output / deliverable 一律相对路径
# --------------------------------------------------------------------------- #

B1_CONTRACT = """
task_id: t
goal: g
deliverables:
  - name: {name}
    schema: {{text: str}}
    depends_on: {depends_on}
constraints:
  hard:
    - id: C1
      kind: presence
      target: {target}
      spec: {{min_bytes: 1}}
      rationale: "needs the file"
coverage:
  deliverable: {coverage}
  axis: item
  source: seed
sources:
  - {{ref: seed, locator: seed.txt}}
"""


def _b1_document(**overrides):
    name = overrides.pop("name", "/app/out.csv")
    values = {
        "name": name,
        "depends_on": "[]",
        "target": name,
        "coverage": name,
    }
    values.update(overrides)
    return parse_contract(B1_CONTRACT.format(**values), workspace="/app")


def test_an_absolute_deliverable_under_the_workspace_becomes_relative() -> None:
    document = _b1_document(depends_on="[]")
    assert [item.name for item in document.contract.deliverables] == ["out.csv"]
    # ★ 依赖字段跟着改名 —— 不同步就会亲手造出 orphan_target / 未知依赖。
    assert document.hard[0].target == "out.csv"
    assert document.coverage[0].deliverable == "out.csv"


def test_depends_on_follows_the_rename() -> None:
    text = """
task_id: t
goal: g
deliverables:
  - name: /app/a.csv
    schema: {text: str}
  - name: /app/b.csv
    schema: {text: str}
    depends_on: [/app/a.csv]
limits: {max_rounds: 1}
"""
    document = parse_contract(text, workspace="/app")
    assert [item.name for item in document.contract.deliverables] == ["a.csv", "b.csv"]
    assert document.contract.deliverables[1].depends_on == ("a.csv",)


def test_absolute_deliverable_outside_the_workspace_is_refused() -> None:
    """① 契约给绝对 output，规范化后仍绝对（不在 workspace 前缀内）→ 红。"""
    with pytest.raises(ContractParseError, match="not under the workspace"):
        parse_contract(B1_CONTRACT.format(name="/etc/passwd", depends_on="[]", target="/etc/passwd", coverage="/etc/passwd"), workspace="/app")


def test_absolute_deliverable_without_a_workspace_is_refused() -> None:
    with pytest.raises(ContractParseError, match="no workspace was declared"):
        parse_contract(B1_CONTRACT.format(name="/app/out.csv", depends_on="[]", target="/app/out.csv", coverage="/app/out.csv"))


def test_a_similar_prefix_is_not_the_workspace() -> None:
    """"/app2/x" 不是 "/app" 里的路径（字符串前缀判断会误伤）。"""
    with pytest.raises(ContractParseError, match="not under the workspace"):
        parse_contract(B1_CONTRACT.format(name="/app2/out.csv", depends_on="[]", target="/app2/out.csv", coverage="/app2/out.csv"), workspace="/app")


# --------------------------------------------------------------------------- #
# B2：shell 重定向写交付物 → 拒绝
# --------------------------------------------------------------------------- #


def test_shell_write_targets_extraction() -> None:
    assert shell_write_targets("echo x > out.csv") == ("out.csv",)
    assert shell_write_targets("echo x >> out.csv") == ("out.csv",)
    assert shell_write_targets("echo x >out.csv") == ("out.csv",)
    assert shell_write_targets("echo x >| out.csv") == ("out.csv",)
    assert shell_write_targets("echo x &> out.csv") == ("out.csv",)
    assert shell_write_targets("cmd 2> err.log") == ("err.log",)
    assert shell_write_targets("cmd 2>&1") == ()
    assert shell_write_targets("cmd >&2") == ()
    assert shell_write_targets("ls | tee -a a.txt b.txt") == ("a.txt", "b.txt")
    # heredoc 的**正文**不是命令：里面的 `>` 不许被当成写目标。
    assert shell_write_targets("cat <<EOF > prog.py\n echo x > fake\nEOF") == ("prog.py",)
    assert shell_write_targets("cat <<EOF\n echo x > fake\nEOF") == ()


def _workspace_with_deliverable(root: Path) -> BoundWorkspace:
    return BoundWorkspace(
        root=root,
        write_region=("out.csv",),
        frozen_paths=(),
        deliverable_paths=("out.csv",),
    )


def test_shell_redirect_into_a_deliverable_is_refused(tmp_path: Path) -> None:
    """② shell 重定向写交付物 → 被拒，且拒绝理由指明用 files.write。"""
    workspace = _workspace_with_deliverable(tmp_path / "ws")
    for command in (
        "printf x > out.csv",
        "printf x >> out.csv",
        "printf x >| out.csv",
        "cat > out.csv <<'EOF'\nhi\nEOF",
        "printf x | tee out.csv",
        "printf x | tee -a out.csv",
    ):
        with pytest.raises(WorkspaceError, match="files.write"):
            workspace.run(command)
    # 拒就是拒：一个字节都没落盘。
    assert not (tmp_path / "ws" / "out.csv").exists()


def test_non_deliverable_redirects_are_still_allowed(tmp_path: Path) -> None:
    workspace = _workspace_with_deliverable(tmp_path / "ws")
    workspace.run("printf x > scratch.txt")
    workspace.run("printf x > out.csv.bak")
    assert (tmp_path / "ws" / "scratch.txt").read_text() == "x"
    assert (tmp_path / "ws" / "out.csv.bak").read_text() == "x"


def test_an_absolute_redirect_into_the_deliverable_is_refused(tmp_path: Path) -> None:
    workspace = BoundWorkspace(
        root=tmp_path / "ws",
        write_region=("out.csv",),
        frozen_paths=(),
        deliverable_paths=("out.csv",),
    )
    with pytest.raises(WorkspaceError, match="files.write"):
        workspace.run(f"printf x > {tmp_path / 'ws' / 'out.csv'}")


# --------------------------------------------------------------------------- #
# B3：files_write 回执确认落点
# --------------------------------------------------------------------------- #


def _write_io(tmp_path: Path) -> tuple[LoopIOImpl, TraceRecord]:
    workspace_root = tmp_path / "ws"
    workspace_root.mkdir(parents=True, exist_ok=True)
    workspace = BoundWorkspace(
        root=workspace_root,
        write_region=("out.csv",),
        frozen_paths=(),
        deliverable_paths=("out.csv",),
    )
    toolset = replace(toolset_for("T-01"), workspace=workspace, has_deliverable=True)
    registry = build_registry(toolset, lambda _snapshot: b"")
    subtask = Subtask(
        id="T-01",
        goal="write the deliverable",
        inputs=(),
        output="out.csv",
        contract_ref="t",
        axis="field",
        mode="write",
    )
    trace = TraceRecord(root=workspace_root, run_id="r", fsync=False)
    io = LoopIOImpl(
        client=None,  # type: ignore[arg-type]
        toolset=toolset,
        registry=registry,
        judge=None,  # type: ignore[arg-type]
        subtask=subtask,
        budget=Budget(max_calls=4, max_wall_s=60, max_output=1024),
        workspace=workspace_root,
        trace=trace,
    )
    return io, trace


def _write_call(call_id: str, path: str, content: str) -> ToolCall:
    return ToolCall(
        call_id=call_id,
        name="files.write",
        arguments={"path": path, "content": content},
        raw_arguments=json.dumps({"path": path, "content": content}),
        effect="write",
    )


def test_files_write_receipt_confirms_the_landing_spot(tmp_path: Path) -> None:
    io, trace = _write_io(tmp_path)
    first = io.execute((_write_call("c1", "out.csv", "a,b\n1,2\n"),))[0]
    receipt = json.loads(first.content)
    assert receipt["path"] == "out.csv"
    assert receipt["path_abs"] == str((tmp_path / "ws" / "out.csv").resolve())
    assert receipt["bytes"] == 8
    assert receipt["sha256"] == hashlib.sha256(b"a,b\n1,2\n").hexdigest()
    assert receipt["overwrote"] is False
    assert "已写入" in receipt["message"] and receipt["path_abs"] in receipt["message"]

    second = io.execute((_write_call("c2", "out.csv", "a,b\n3,4\n"),))[0]
    assert json.loads(second.content)["overwrote"] is True

    # artifact/write 与 tool/result 对得上（同一份 sha256 / 字节数）。
    events = [json.loads(line) for line in (tmp_path / "ws" / ".bb6" / "trace" / "events.jsonl").read_text().splitlines()]
    artifacts = [event for event in events if event["type"] == ARTIFACT_WRITE]
    results = [event for event in events if event["type"] == TOOL_RESULT]
    assert len(artifacts) == 2 and len(results) == 2
    assert artifacts[0]["payload"]["sha256"] == receipt["sha256"]
    assert artifacts[1]["payload"]["overwrote"] is True
    trace.close()


def test_a_refused_shell_redirect_is_recorded_as_a_failed_tool_result(tmp_path: Path) -> None:
    """② 被拒之后要**留下拒绝记录**：tool/result ok=False，理由指向 files.write。"""
    io, trace = _write_io(tmp_path)
    command = "printf x > out.csv"
    call = ToolCall(
        call_id="c1",
        name="shell.run",
        arguments={"command": command},
        raw_arguments=json.dumps({"command": command}),
        effect="write",
    )
    result = io.execute((call,))[0]
    assert result.ok is False
    assert "files.write" in result.content
    events = [
        json.loads(line)
        for line in (tmp_path / "ws" / ".bb6" / "trace" / "events.jsonl").read_text().splitlines()
    ]
    recorded = [event for event in events if event["type"] == TOOL_RESULT]
    assert len(recorded) == 1
    assert recorded[0]["payload"]["ok"] is False
    assert recorded[0]["payload"]["tool"] == "shell.run"
    assert "files.write" in recorded[0]["payload"]["content"]
    trace.close()


# --------------------------------------------------------------------------- #
# 端到端：runner 真的把 trace 落在 <workspace>/.bb6/trace
# --------------------------------------------------------------------------- #


def test_a_real_run_writes_the_trace_under_the_workspace(tmp_path: Path) -> None:
    from acceptance.harness import run_task

    base = tmp_path / "task"
    # Reuse a tiny offline acceptance task: copy it so the repo stays clean.
    import shutil

    source = REPO / "acceptance" / "smoke" / "smoke-panel-one-source"
    shutil.copytree(source, base)
    run = run_task(base, offline=True, env={}, workspace=True)
    assert run.workspace is not None
    trace_path = Path(run.workspace) / ".bb6" / "trace" / "events.jsonl"
    assert trace_path.is_file()
    problems, _summary = _checker().check_file(trace_path)
    assert problems == []
    types = {json.loads(line)["type"] for line in trace_path.read_text().splitlines()}
    assert {RUN_START, BLOCK_START, MODEL_REQUEST, RUN_END} <= types
    manifest = json.loads((Path(run.workspace) / ".bb6" / "trace" / "manifest.json").read_text())
    assert manifest["runs"]
