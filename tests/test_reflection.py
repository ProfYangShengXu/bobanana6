"""C5: bounded reflection on block failure.

One reflection feeds the rejection, the block's diff, and the previous failure
signature, and asks for three lines before resubmitting. The bound is two
reflections; an unchanged signature stops immediately.

Default is ``--reflect=0``: a failure is terminal and the block runs exactly once
(the old behaviour, byte for byte).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from bobanana6.core.model import ModelResponse
from tests.test_runner import ONE_SOURCE, _csv, _runner

COLUMNS = [
    {"name": "obligor", "dtype": "str"},
    {"name": "pd", "dtype": "float"},
    {"name": "amount", "dtype": "float"},
]
TOOL_CALL = {
    "id": "c1",
    "type": "function",
    "function": {"name": "sources.snapshot", "arguments": "{}"},
}


def _answer(rows: list[dict[str, Any]]) -> str:
    return json.dumps({"ref": "src-1", "rows": rows, "columns": COLUMNS, "done": True})


class _ScriptedBlocks:
    """A client whose answers differ per *block attempt* (not per call).

    A new attempt starts with a fresh transcript (system + user), which is how
    this double tells "the block was re-run" apart from "the block reasked once
    inside the same run".
    """

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.calls = 0
        self.attempts = 0
        self.seen: list[Any] = []
        self._read = False

    def _new_attempt(self, messages: list[dict[str, Any]]) -> bool:
        if len(messages) > 2:
            return False
        self.attempts += 1
        self._read = False
        return True

    def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.seen.append(messages)
        self._new_attempt(messages)
        attempt = self.attempts

        if self.mode == "same":
            return ModelResponse(text="not json")
        if self.mode == "cap":
            return ModelResponse(text=f"not json attempt {attempt}")
        # "changing": attempt 1 format failure, attempt 2 judge rejection, attempt 3 ok.
        if attempt == 1:
            return ModelResponse(text="not json")
        if not self._read:
            self._read = True
            return ModelResponse(text="", tool_calls=(TOOL_CALL,))
        if attempt == 2:
            return ModelResponse(text=_answer([]))  # presence rejects: a different signature
        return ModelResponse(text=_answer([{"obligor": "A-1", "pd": 0.1, "amount": 100.0}]))


def _runner_at(tmp_path: Path, reflect: int, mode: str) -> tuple[Any, _ScriptedBlocks]:
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\n")
    client = _ScriptedBlocks(mode)
    runner = _runner(tmp_path, ONE_SOURCE.replace("SOURCE_CSV", str(source)), client)
    runner.reflect = reflect
    return runner, client


def test_no_reflection_by_default(tmp_path: Path) -> None:
    runner, client = _runner_at(tmp_path, 0, "same")
    result = runner.run()
    assert result.ok is False
    assert client.attempts == 1  # a failure is terminal at reflect=0


def test_the_same_signature_stops_immediately(tmp_path: Path) -> None:
    runner, client = _runner_at(tmp_path, 2, "same")
    result = runner.run()
    assert result.ok is False
    assert client.attempts == 2  # one reflection, then the signature did not change


def test_a_changed_signature_allows_another_reflection(tmp_path: Path) -> None:
    runner, client = _runner_at(tmp_path, 2, "changing")
    result = runner.run()
    assert result.ok is True
    assert client.attempts == 3  # two reflections were allowed because the signature changed
    preamble = [message for seen in client.seen for message in seen if "失败签名" in str(message.get("content"))]
    assert preamble, "the reflection preamble must reach the model"
    assert "① 失败在哪" in str(preamble[0]["content"])


def test_the_reflection_cap_is_two_even_when_the_signature_keeps_changing(tmp_path: Path) -> None:
    from bobanana6.assemble_impl.runtime import BlockRuntimeError
    from bobanana6.core.model import Subtask

    class _ChangingFailure:
        def __init__(self) -> None:
            self.calls = 0

        def run(self, *args: Any, **kwargs: Any) -> Any:
            self.calls += 1
            raise BlockRuntimeError("boom", exit_reason=f"reason-{self.calls}", errors=(f"place-{self.calls}",))

    runner, _client = _runner_at(tmp_path, 99, "cap")
    subtask = Subtask(
        id="T-01", goal="g", inputs=(), output="out.csv", contract_ref="t-one", axis="source", mode="write"
    )
    fake = _ChangingFailure()
    with pytest.raises(BlockRuntimeError):
        runner._run_block_with_reflection(
            subtask, bundle=None, ontology=None, toolset=None, runtime=fake, dag_subtasks=()
        )
    assert fake.calls == 3  # initial + at most two reflections, signatures kept changing


def test_the_reflect_flag_is_off_by_default() -> None:
    from bobanana6.cli import _parser

    assert _parser().parse_args(["run", "task.yaml"]).reflect == 0
    assert _parser().parse_args(["run", "task.yaml", "--reflect", "2"]).reflect == 2
