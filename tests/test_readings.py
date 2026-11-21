"""C6: ``summary.json`` readings -- block wall clock and run-level concurrency.

The switch is default-off: with ``readings=False`` the report is byte-for-byte
what it is today (no new keys). Turning it on must add, for every block,
``started_at`` / ``ended_at`` / ``wall_ms`` / ``retries`` / ``review_verdict``
and, for the run, ``peak_concurrency`` / ``write_lock_waits``. A missing field
would leave the report unable to answer "did it run in parallel?".
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from bobanana6.adapters import EchoToolResultClient
from tests.test_runner import ONE_SOURCE, _csv, _runner

_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
_READING_FIELDS = ("started_at", "ended_at", "wall_ms", "retries", "review_verdict")


def _summary(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "reports" / "summary.json").read_text(encoding="utf-8"))


def _run(tmp_path: Path, *, readings: bool) -> dict:
    source = _csv(tmp_path, "panel.csv", "obligor,pd,amount\nA-1,0.01,100\nA-2,0.02,200\n")
    runner = _runner(tmp_path, ONE_SOURCE.replace("SOURCE_CSV", str(source)), EchoToolResultClient())
    runner.readings = readings
    result = runner.run()
    assert result.ok is True
    return _summary(tmp_path)


def test_readings_are_off_by_default(tmp_path: Path) -> None:
    """Reverse acceptance: switch off ⇒ none of the C6 fields appear."""
    summary = _run(tmp_path, readings=False)
    block = summary["blocks_report"][0]
    for field in _READING_FIELDS:
        assert field not in block
    assert "run" not in summary


def test_readings_record_block_and_run(tmp_path: Path) -> None:
    summary = _run(tmp_path, readings=True)
    block = summary["blocks_report"][0]
    for field in _READING_FIELDS:
        assert field in block, f"C6 field {field} is missing from blocks_report"
    assert _TIMESTAMP.match(block["started_at"])
    assert _TIMESTAMP.match(block["ended_at"])
    assert block["wall_ms"] >= 0
    assert block["retries"] == 0
    assert block["review_verdict"] == ""

    run = summary["run"]
    assert run["peak_concurrency"] == 1  # the default path is serial
    assert run["write_lock_waits"] == 0


def test_every_block_gets_a_reading_row(tmp_path: Path) -> None:
    summary = _run(tmp_path, readings=True)
    for block in summary["blocks_report"]:
        assert all(field in block for field in _READING_FIELDS)
