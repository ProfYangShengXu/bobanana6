"""C4: the review layer is a model opinion, never a reward input.

``--review`` asks the model for findings and writes ``verify/review-<block>.json``.
A ``fail`` there must coexist with ``assembly.passed == true`` -- merging the two
would make a model opinion decide the reward, which the spec forbids.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bobanana6.adapters import EchoToolResultClient
from bobanana6.core.model import ModelResponse
from tests.test_runner import ONE_SOURCE, _csv, _runner

REVIEW = {
    "verdict": "fail",
    "findings": [
        {
            "severity": "high",
            "file": "src/example.py",
            "line": 7,
            "claim": "the guard only covers the empty case",
            "evidence": "p3:214",
        }
    ],
}


class _ReviewingClient:
    def __init__(self) -> None:
        self.inner = EchoToolResultClient()
        self.review_calls = 0

    def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
        if any("You are reviewing" in str(message.get("content")) for message in messages):
            self.review_calls += 1
            return ModelResponse(text=json.dumps(REVIEW))
        return self.inner.complete(messages, tools, max_tokens, **kw)


def _runner_at(tmp_path: Path, client: Any):
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    runner = _runner(tmp_path, ONE_SOURCE.replace("SOURCE_CSV", str(source)), client)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    runner.workspace = workspace
    return runner, workspace


def test_a_review_failure_does_not_change_the_reward(tmp_path: Path) -> None:
    client = _ReviewingClient()
    runner, workspace = _runner_at(tmp_path, client)
    runner.review = True
    runner.readings = True
    result = runner.run()

    assert client.review_calls == 1
    assert result.verdicts["T-01"].ok is True
    assert result.assembly.passed is True
    assert result.ok is True
    assert result.outcome.failed_blocks == ()

    report_path = workspace / "verify" / "review-T-01.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["verdict"] == "fail"
    assert report["findings"] and report["findings"][0]["file"] == "src/example.py"

    summary = json.loads((tmp_path / "reports" / "summary.json").read_text(encoding="utf-8"))
    block = summary["blocks_report"][0]
    assert block["ok"] is True
    assert block["review_verdict"] == "fail"


def test_review_is_off_by_default(tmp_path: Path) -> None:
    client = _ReviewingClient()
    runner, workspace = _runner_at(tmp_path, client)
    result = runner.run()

    assert result.ok is True
    assert client.review_calls == 0
    assert not (workspace / "verify" / "review-T-01.json").exists()


def test_the_review_flag_is_off_by_default() -> None:
    from bobanana6.cli import _parser

    assert _parser().parse_args(["run", "task.yaml"]).review is False
    assert _parser().parse_args(["run", "task.yaml", "--review"]).review is True
