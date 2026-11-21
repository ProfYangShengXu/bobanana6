"""C8: Check first + target idempotence.

C8.1 -- a write block must have a **contract-declared** proof before any worker
starts; the proof is rendered into the block's system prompt. A contract with no
declared Check is refused at startup, before a single model request.
C8.2 -- if the target file already exists **and** its checks pass, the block is
skipped and ``summary.json`` records ``skipped: true``. A file that exists but
fails its assertion is not a skip.

Everything is behind ``--check-first`` (default off): with the switch off the
brief and the schedule are unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from bobanana6.adapters import EchoToolResultClient
from bobanana6.assemble_impl import RunRefused
from tests.test_runner import ONE_SOURCE, _csv, _runner

NO_CHECK = """
task_id: t-one
goal: build the panel
deliverables:
  - {name: out.csv, schema: {obligor: str, pd: float, amount: float}}
sources:
  - {ref: src-1, locator: SOURCE_CSV}
"""


class _Counting:
    """Counts real model calls and remembers the messages it saw."""

    def __init__(self) -> None:
        self.calls = 0
        self.messages: list[Any] = []
        self._inner = EchoToolResultClient()

    def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.messages.append(messages)
        return self._inner.complete(messages, tools, max_tokens, **kw)


def _summary(tmp_path: Path) -> dict[str, Any]:
    return json.loads((tmp_path / "reports" / "summary.json").read_text(encoding="utf-8"))


def _runner_with_workspace(tmp_path: Path, task: str, client: Any, *, rows: str) -> Any:
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    runner = _runner(tmp_path, task.replace("SOURCE_CSV", str(source)), client)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "out.csv").write_text(rows, encoding="utf-8")
    runner.workspace = workspace
    return runner


def test_a_contract_without_a_declared_check_is_refused_before_any_call(tmp_path: Path) -> None:
    client = _Counting()
    runner = _runner(tmp_path, NO_CHECK.replace("SOURCE_CSV", str(_csv(tmp_path, "p.csv", "a\n1\n"))), client)
    runner.check_first = True
    with pytest.raises(RunRefused) as caught:
        runner.run()
    assert caught.value.codes == ("check_missing",)
    assert client.calls == 0


def test_the_declared_check_is_rendered_in_the_block_prompt(tmp_path: Path) -> None:
    client = _Counting()
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    runner = _runner(tmp_path, ONE_SOURCE.replace("SOURCE_CSV", str(source)), client)
    runner.check_first = True
    result = runner.run()
    assert result.ok is True
    assert client.messages
    system = client.messages[0][0]["content"]
    assert "你的产物要过这条：" in system
    assert "C-1" in system


def test_an_existing_target_that_passes_its_checks_is_skipped(tmp_path: Path) -> None:
    client = _Counting()
    runner = _runner_with_workspace(
        tmp_path, ONE_SOURCE, client, rows="obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n"
    )
    runner.check_first = True
    result = runner.run()

    assert client.calls == 0
    block = _summary(tmp_path)["blocks_report"][0]
    assert block["skipped"] is True
    assert block["ok"] is True
    # ★ 跳过只省掉模型调用；装配的 provenance 仍按既有判据跑（不在这里放宽）。
    assert result.exit_reason in {"passed", "failed"}


def test_an_existing_target_that_fails_its_checks_is_not_skipped(tmp_path: Path) -> None:
    client = _Counting()
    runner = _runner_with_workspace(
        tmp_path, ONE_SOURCE, client, rows="obligor,pd,amount\n"  # header only: presence fails
    )
    runner.check_first = True
    runner.run()

    assert client.calls >= 1
    assert _summary(tmp_path)["blocks_report"][0].get("skipped") is not True


def test_the_switch_being_off_changes_nothing(tmp_path: Path) -> None:
    client = _Counting()
    runner = _runner_with_workspace(tmp_path, ONE_SOURCE, client, rows="obligor,pd,amount\n")
    result = runner.run()
    assert result is not None
    assert client.calls >= 1
    assert "skipped" not in _summary(tmp_path)["blocks_report"][0]
    assert "你的产物要过这条：" not in client.messages[0][0]["content"]
