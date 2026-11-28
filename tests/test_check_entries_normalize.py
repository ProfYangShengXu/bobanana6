"""check_entries: 形式归一化不该把干对了的条目判死，实质缺陷仍然要红。"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_entries", REPO / "tools" / "check_entries.py")
check_entries = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_entries)

ENTRY = "src/a.py[CG9T]: F:读配置并返回 | R:code:src/b.py | A:load | S:缺文件时非零退出"


def test_separator_drift_is_normalized_not_rejected() -> None:
    """模型写 "F:…。R:" 或 ". R:" —— 意思一样，判死是壳的错。"""
    for drift in ("。R:", ". R:", "；R:"):
        raw = ENTRY.replace(" | R:", f"{drift}")
        fixed, notes = check_entries.normalize_entry(raw, "src/a.py")
        assert " | R:" in fixed
        assert check_entries._problems_for_entry("src/a.py", fixed) == []


def test_overlong_field_is_clipped_and_noted() -> None:
    raw = "src/a.py[CG9T]: F:" + "很长的职责" * 40 + " | R:- | A:x | S:证据"
    fixed, notes = check_entries.normalize_entry(raw, "src/a.py")
    assert check_entries._problems_for_entry("src/a.py", fixed) == []
    assert any("F 超长" in note for note in notes)
    assert len(fixed.split(" | ")[0].split("F:", 1)[1]) <= check_entries.F_MAX_CHARS


def test_real_defect_still_fails() -> None:
    """归一化只收形式，不掩盖实质：R 项不以 code: 开头照样红。"""
    fixed, _notes = check_entries.normalize_entry(ENTRY.replace("code:src/b.py", "src/b.py"), "src/a.py")
    problems = check_entries._problems_for_entry("src/a.py", fixed)
    assert any("R item" in p for p in problems)


def test_missing_s_is_still_a_problem() -> None:
    raw = "src/a.py[CG9T]: F:读配置 | R:- | A:load | S:-"
    fixed, _ = check_entries.normalize_entry(raw, "src/a.py")
    assert any("requires evidence" in p for p in check_entries._problems_for_entry("src/a.py", fixed))


def test_cli_writes_normalized_entries_back(tmp_path: Path) -> None:
    batch = tmp_path / "batch.json"
    batch.write_text(json.dumps({"candidates": [{"path": "src/a.py", "object_ref": "code:src/a.py"}]}), encoding="utf-8")
    entries = tmp_path / "entries.json"
    entries.write_text(json.dumps({"entries": [{"path": "src/a.py", "entry": ENTRY.replace(" | R:", "。R:")}]},
                                  ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(REPO / "tools" / "check_entries.py"),
         "--batch", str(batch), "--entries", str(entries), "--write-normalized"],
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "ENTRIES_OK" in result.stdout
    written = json.loads(entries.read_text(encoding="utf-8"))["entries"][0]["entry"]
    assert " | R:" in written


def test_cli_still_reports_missing_candidates(tmp_path: Path) -> None:
    batch = tmp_path / "batch.json"
    batch.write_text(json.dumps({"candidates": [{"path": "src/a.py"}, {"path": "src/b.py"}]}), encoding="utf-8")
    entries = tmp_path / "entries.json"
    entries.write_text(json.dumps({"entries": [{"path": "src/a.py", "entry": ENTRY}]}), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(REPO / "tools" / "check_entries.py"),
         "--batch", str(batch), "--entries", str(entries)],
        capture_output=True, text=True)
    assert result.returncode == 1
    assert "src/b.py: missing entry" in result.stderr
