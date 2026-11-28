"""读块（recon）与读自由：T1-T8 的绿 / 红 / 反向。

Every case is deterministic and model-free. The recon run itself is injected via
``evidence_producer`` / ``produce``; the switch (``BB6_FRAME_STAGE``) is set per
test so one case cannot leak into another.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "tools")]

import make_refs  # noqa: E402
import check_frame  # noqa: E402

_spec = importlib.util.spec_from_file_location("check_entries", REPO / "tools" / "check_entries.py")
check_entries = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_entries)

import aoci_selfhost as sh  # noqa: E402

GRAMMAR = REPO / "aoci.meta.txt"


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #


def _run(tool: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REPO / "tools" / tool), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO),
    )


def _frame(**overrides: Any) -> dict[str, Any]:
    frame: dict[str, Any] = {
        "understanding": "这次要为本仓库的每个源文件写一条 AOCI 条目，交付 entries.json；"
        "判定口径写在 contracts/aoci-batch.yaml 的 constraints 与 tools/check_entries.py。",
        "sources": [
            {
                "ref": "grammar",
                "locator": str(GRAMMAR),
                "purpose": "写条目时对照字段配额与标签表",
            }
        ],
        "risks": ["E 字母容易按印象写"],
        "open_questions": [],
    }
    frame.update(overrides)
    return frame


def _write_refs_spec(tmp_path: Path) -> Path:
    """A tiny refs declaration with one file source."""
    source = tmp_path / "source.txt"
    source.write_text("line\n" * 3, encoding="utf-8")
    spec = tmp_path / "refs.json"
    spec.write_text(
        json.dumps({"refs": [{"ref": "source", "source": "source.txt", "target": "source.txt"}]}),
        encoding="utf-8",
    )
    return spec


def _frame_dir(tmp_path: Path) -> Path:
    return tmp_path / "_run"


def _producer_returning(frame: dict[str, Any], reads: int = 1):
    def produce(frame_path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
        target = frame_path.parent / "ref" / "source.txt"
        frame.setdefault("sources", []).append({"ref": "source", "locator": str(target), "purpose": "候选摘要"})
        return frame, [{"tool": "read", "arguments": str(target)} for _ in range(reads)]

    return produce


# --------------------------------------------------------------------------- #
# T1 参考快照
# --------------------------------------------------------------------------- #


def test_t1_green_exports_declared_files_byte_identical(tmp_path: Path) -> None:
    out = tmp_path / "_run" / "ref"
    result = _run("make_refs.py", "--spec", str(REPO / "contracts" / "refs-aoci.json"), "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert "REFS_OK 3" in result.stdout
    # T1: entry-grammar.md must be byte-for-byte aoci.meta.txt
    assert (out / "entry-grammar.md").read_bytes() == GRAMMAR.read_bytes()


def test_t1_red_missing_aoci_is_named_and_writes_nothing(tmp_path: Path) -> None:
    spec = tmp_path / "refs.json"
    spec.write_text(
        json.dumps(
            {"refs": [{"ref": "rules", "command": ["aoci", "index", "header", "show"], "target": "rules.md"}]}
        ),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    env = dict(os.environ)
    env["PATH"] = ""  # aoci is not installed *for this run*
    result = _run("make_refs.py", "--spec", str(spec), "--out", str(out), env=env)
    assert result.returncode == 2
    assert "aoci 未安装" in result.stderr
    assert not (out / "rules.md").exists(), "must not write an empty file and call it success"


def test_t1_reverse_rerun_overwrites_instead_of_appending(tmp_path: Path) -> None:
    source = tmp_path / "source.txt"
    source.write_text("short\n", encoding="utf-8")
    spec = tmp_path / "refs.json"
    spec.write_text(
        json.dumps({"refs": [{"ref": "x", "source": "source.txt", "target": "x.md"}]}), encoding="utf-8"
    )
    out = tmp_path / "out"
    assert _run("make_refs.py", "--spec", str(spec), "--out", str(out)).returncode == 0
    first = (out / "x.md").read_text(encoding="utf-8")
    source.write_text("a much longer replacement body\n", encoding="utf-8")
    assert _run("make_refs.py", "--spec", str(spec), "--out", str(out)).returncode == 0
    second = (out / "x.md").read_text(encoding="utf-8")
    assert second == "a much longer replacement body\n"
    assert second != first + "a much longer replacement body\n"


# --------------------------------------------------------------------------- #
# T2 frame 通用结构
# --------------------------------------------------------------------------- #


def _check_frame_cli(tmp_path: Path, frame: Any) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "frame.json"
    path.write_text(json.dumps(frame, ensure_ascii=False), encoding="utf-8")
    return _run("check_frame.py", "--frame", str(path))


def test_t2_green_complete_frame(tmp_path: Path) -> None:
    result = _check_frame_cli(tmp_path, _frame())
    assert result.returncode == 0, result.stderr
    assert "FRAME_OK" in result.stdout


@pytest.mark.parametrize(
    ("frame", "message"),
    [
        (_frame(understanding="只有二十个字的理解，明显没有读文件"), "understanding too short"),
        (_frame(sources=[]), "sources must not be empty"),
        (
            _frame(sources=[{"ref": "g", "locator": str(GRAMMAR)}]),
            "source[0].purpose missing",
        ),
        (
            _frame(sources=[{"ref": "g", "locator": "/nonexistent/x.md", "purpose": "p"}]),
            "source[0].locator does not exist",
        ),
        (_frame(open_questions="none"), "open_questions must be a list"),
    ],
)
def test_t2_red_structural_failures(tmp_path: Path, frame: dict[str, Any], message: str) -> None:
    result = _check_frame_cli(tmp_path, frame)
    assert result.returncode == 1
    assert message in result.stderr


def test_t2_reverse_extra_risks_field_is_ignored(tmp_path: Path) -> None:
    result = _check_frame_cli(tmp_path, _frame(risks=["any", "prose"]))
    assert result.returncode == 0, result.stderr
    assert "FRAME_OK" in result.stdout


def test_t2_relative_locator_resolves_against_the_frame_directory_parent(tmp_path: Path) -> None:
    (tmp_path / "ref").mkdir()
    (tmp_path / "ref" / "x.md").write_text("x", encoding="utf-8")
    task_dir = tmp_path / "recon"
    task_dir.mkdir()
    frame = _frame(sources=[{"ref": "x", "locator": "../ref/x.md", "purpose": "p"}])
    path = task_dir / "frame.json"
    path.write_text(json.dumps(frame, ensure_ascii=False), encoding="utf-8")
    result = _run("check_frame.py", "--frame", str(path))
    assert result.returncode == 0, result.stderr
    assert "FRAME_OK" in result.stdout


# --------------------------------------------------------------------------- #
# T3 反过拟合
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("key", ["limits", "tag_rules", "schema"])
def test_t3_red_task_specific_key_is_overfit(tmp_path: Path, key: str) -> None:
    frame = _frame()
    frame[key] = {"F": 160} if key == "limits" else {"anything": True}
    result = _check_frame_cli(tmp_path, frame)
    assert result.returncode == 1
    assert f"overfit: {key}" in result.stderr


def test_t3_reverse_mentioning_the_limit_in_prose_is_not_overfit(tmp_path: Path) -> None:
    frame = _frame(
        understanding="这次要按 grammar 写条目，F≤160、E 四档、A/B 字母表都在 grammar 里；"
        "交付 entries.json，判定口径在 contracts/aoci-batch.yaml 与 tools/check_entries.py。"
    )
    result = _check_frame_cli(tmp_path, frame)
    assert result.returncode == 0, result.stderr
    assert "FRAME_OK" in result.stdout


# --------------------------------------------------------------------------- #
# T4 未决问题即停
# --------------------------------------------------------------------------- #


def test_t4_green_empty_open_questions_proceeds(tmp_path: Path) -> None:
    result = _check_frame_cli(tmp_path, _frame(open_questions=[]))
    assert result.returncode == 0
    assert "FRAME_OK" in result.stdout


def test_t4_red_non_empty_open_questions_exits_2(tmp_path: Path) -> None:
    result = _check_frame_cli(tmp_path, _frame(open_questions=["grammar 里 E 档只给了两档"]))
    assert result.returncode == 2
    assert "open_questions" in result.stderr
    assert "E 档只给了两档" in result.stderr


def test_t4_reverse_missing_field_is_red_not_empty(tmp_path: Path) -> None:
    frame = _frame()
    frame.pop("open_questions")
    result = _check_frame_cli(tmp_path, frame)
    assert result.returncode == 1
    assert "open_questions missing" in result.stderr


def test_t4_open_questions_stops_batch_with_no_entries_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sh, "RUNS", tmp_path / "runs")
    monkeypatch.setenv("BB6_FRAME_STAGE", "1")
    frame_dir = _frame_dir(tmp_path)
    refs_spec = _write_refs_spec(tmp_path)
    batch = {"candidates": [{"path": "src/bobanana6/core/foo.py", "object_ref": "code:x", "source_sha256": "x"}]}

    def produce(frame_path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
        target = frame_path.parent / "ref" / "source.txt"
        frame = _frame(open_questions=["grammar 里 E 档只给了两档"])
        frame["sources"] = [{"ref": "source", "locator": str(target), "purpose": "候选摘要"}]
        return frame, [{"tool": "read", "arguments": str(target)}]

    with pytest.raises(SystemExit) as stopped:
        sh.process_batch(
            1, chars=1000, files=1, dry_run=True, batch_override=batch,
            frame_dir=frame_dir, refs_spec=refs_spec, frame_producer=produce,
        )
    assert stopped.value.code == 2
    assert not (tmp_path / "runs" / "batch-01" / "entries.json").exists()


# --------------------------------------------------------------------------- #
# T5 执行块必须引 frame
# --------------------------------------------------------------------------- #


def test_t5_green_contract_references_frame(tmp_path: Path) -> None:
    result = _run("check_frame.py", "--contract", str(REPO / "contracts" / "aoci-batch.yaml"))
    assert result.returncode == 0, result.stderr
    assert "CONTRACT_OK" in result.stdout


def test_t5_red_contract_without_reference_is_violation(tmp_path: Path) -> None:
    contract = tmp_path / "contract.yaml"
    contract.write_text("task_id: x\ngoal: y\nversion: 1\n", encoding="utf-8")
    result = _run("check_frame.py", "--contract", str(contract))
    assert result.returncode == 1
    assert "contract_violation" in result.stderr
    assert "reference missing" in result.stderr


def test_t5_reverse_extra_grammar_examples_references_allowed(tmp_path: Path) -> None:
    contract = tmp_path / "contract.yaml"
    contract.write_text(
        "reference:\n"
        "  - {ref: frame, locator: /x/frame.json}\n"
        "  - {ref: grammar, locator: /x/entry-grammar.md}\n"
        "  - {ref: examples, locator: /x/examples.md}\n",
        encoding="utf-8",
    )
    result = _run("check_frame.py", "--contract", str(contract))
    assert result.returncode == 0, result.stderr
    assert "CONTRACT_OK" in result.stdout


def test_t5_rendered_contract_is_bb6_parseable_and_cites_frame(tmp_path: Path) -> None:
    from bobanana6.contract.parser import parse_contract_file

    frame_dir = _frame_dir(tmp_path)
    text = sh.render_contract(
        number=1, count=1, materials=tmp_path / "m.txt", only="a", tags=tmp_path / "t.json",
        frame=frame_dir / "frame.json", ref_dir=frame_dir / "ref",
    )
    assert "reference:" not in text  # expanded at render time
    contract = tmp_path / "task.yaml"
    contract.write_text(text, encoding="utf-8")
    document = parse_contract_file(contract)
    refs = [source.ref for source in document.contract.sources]
    assert "frame" in refs
    assert {"grammar", "rules", "examples"} <= set(refs)


# --------------------------------------------------------------------------- #
# T6 E 字母（aoci 专属，不进 frame）
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(("lines", "letter"), [(412, "L"), (401, "L"), (400, "M"), (200, "M"), (101, "S"), (100, "S"), (99, "T")])
def test_t6_e_scale_boundaries(lines: int, letter: str) -> None:
    assert check_entries.e_scale_for_lines(lines) == letter


def _entries_case(tmp_path: Path, source_lines: int, entry_letter: str) -> subprocess.CompletedProcess[str]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    source = tmp_path / "source.py"
    source.write_text("x = 1\n" * source_lines, encoding="utf-8")
    batch = tmp_path / "batch.json"
    batch.write_text(json.dumps({"candidates": [{"path": str(source)}]}), encoding="utf-8")
    entry = f"{source}[SG5{entry_letter}]: F:读配置并返回 | R:- | A:- | S:缺文件时非零退出"
    entries = tmp_path / "entries.json"
    entries.write_text(json.dumps({"entries": [{"path": str(source), "entry": entry}]}, ensure_ascii=False), encoding="utf-8")
    return _run("check_entries.py", "--batch", str(batch), "--entries", str(entries))


def test_t6_green_materials_and_entry_agree_on_e(tmp_path: Path) -> None:
    source = tmp_path / "source.py"
    source.write_text("x = 1\n" * 412, encoding="utf-8")
    materials = sh.render_materials(
        [{"path": str(source), "object_ref": "code:x", "source_sha256": "sha"}], 1, 1,
        frame_path=tmp_path / "frame.json", ref_dir=tmp_path / "ref",
    )
    tags_line = next(line for line in materials.splitlines() if line.startswith("=== tags:"))
    assert tags_line.endswith("L"), tags_line
    result = _entries_case(tmp_path, 412, "L")
    assert result.returncode == 0, result.stderr
    assert "ENTRIES_OK" in result.stdout


def test_t6_red_entry_e_disagrees_with_source_scale(tmp_path: Path) -> None:
    result = _entries_case(tmp_path, 412, "T")
    assert result.returncode == 1
    assert "E 与素材不符" in result.stderr


def test_t6_reverse_99_lines_is_t_and_101_is_s(tmp_path: Path) -> None:
    assert _entries_case(tmp_path / "a", 99, "T").returncode == 0
    assert _entries_case(tmp_path / "b", 101, "S").returncode == 0


def test_t6_materials_do_not_self_copy_the_grammar(tmp_path: Path) -> None:
    source = tmp_path / "source.py"
    source.write_text("x = 1\n" * 10, encoding="utf-8")
    materials = sh.render_materials(
        [{"path": str(source), "object_ref": "code:x", "source_sha256": "sha"}], 1, 1,
        frame_path=tmp_path / "frame.json", ref_dir=tmp_path / "ref",
    )
    assert "标签字典" not in materials
    assert "F ≤ 160" not in materials
    assert str(tmp_path / "ref" / "entry-grammar.md") in materials


# --------------------------------------------------------------------------- #
# T7 读自由的边界
# --------------------------------------------------------------------------- #


def test_t7_green_three_ref_reads_count_and_pass(tmp_path: Path) -> None:
    target = tmp_path / "ref" / "entry-grammar.md"
    calls = [{"tool": "read", "arguments": str(target)} for _ in range(3)]
    assert check_frame.count_ref_reads([target], calls) == 3
    assert check_frame.check_recon_reads([target], calls) == []


def test_t7_green_reads_by_source_ref_also_count(tmp_path: Path) -> None:
    """``sources.read {"ref": "grammar"}`` addresses the source by ref, not path."""
    target = tmp_path / "ref" / "entry-grammar.md"
    calls = [{"tool": "sources.read", "arguments": '{"ref": "grammar", "offset": 0}'} for _ in range(3)]
    assert check_frame.count_ref_reads([target], calls, ref_names=["grammar"]) == 3
    assert check_frame.check_recon_reads([target], calls, ref_names=["grammar"]) == []


def test_t7_red_zero_reads_is_empty_recon(tmp_path: Path) -> None:
    target = tmp_path / "ref" / "entry-grammar.md"
    assert check_frame.check_recon_reads([target], []) == [
        "empty_recon: the frame cites no ref it actually read"
    ]


def test_t7_reverse_same_file_three_times_is_not_red(tmp_path: Path) -> None:
    target = tmp_path / "ref" / "entry-grammar.md"
    calls = [{"tool": "read", "arguments": str(target)} for _ in range(3)]
    assert check_frame.count_ref_reads([target], calls) == 3
    assert check_frame.check_recon_reads([target], calls) == []


def test_t7_integration_zero_reads_stops_with_empty_recon(tmp_path: Path) -> None:
    monkeypatch_env = pytest.MonkeyPatch()
    try:
        monkeypatch_env.setenv("BB6_FRAME_STAGE", "1")
        refs_spec = _write_refs_spec(tmp_path)
        with pytest.raises(sh.EmptyRecon):
            sh.run_frame_stage(
                candidates=[], frame_dir=_frame_dir(tmp_path), refs_spec=refs_spec,
                produce=_producer_returning(_frame(), reads=0),
            )
        frame = sh.run_frame_stage(
            candidates=[], frame_dir=_frame_dir(tmp_path), refs_spec=refs_spec,
            produce=_producer_returning(_frame(), reads=3),
        )
        assert frame["open_questions"] == []
    finally:
        monkeypatch_env.undo()


def test_recon_relative_locators_are_resolved_against_the_task_dir(tmp_path: Path) -> None:
    frame = {"sources": [{"ref": "grammar", "locator": "../ref/entry-grammar.md", "purpose": "p"}]}
    fixed = sh._absolutize_frame_locators(frame, tmp_path / "recon")
    assert fixed["sources"][0]["locator"] == str((tmp_path / "ref" / "entry-grammar.md").resolve())


# --------------------------------------------------------------------------- #
# T8 回滚
# --------------------------------------------------------------------------- #


def test_t8_green_switch_off_runs_old_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BB6_FRAME_STAGE", "0")
    refs_spec = _write_refs_spec(tmp_path)
    called: list[Path] = []

    def produce(frame_path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
        called.append(frame_path)
        return _frame(), []

    assert sh.maybe_frame_stage(
        candidates=[], frame_dir=_frame_dir(tmp_path), refs_spec=refs_spec, produce=produce
    ) is None
    assert called == []
    assert not (_frame_dir(tmp_path) / "ref").exists(), "switch off must not export refs"


def test_t8_switch_off_renders_legacy_materials_and_contract(tmp_path: Path) -> None:
    import yaml

    source = tmp_path / "source.py"
    source.write_text("x = 1\n" * 10, encoding="utf-8")
    materials = sh.render_materials(
        [{"path": str(source), "object_ref": "code:x", "source_sha256": "s"}], 1, 1, legacy=True
    )
    assert "标签字典" in materials  # the old self-copied table is back
    assert "entry-grammar.md" not in materials

    text = sh.render_contract(
        number=1, count=1, materials=tmp_path / "m.txt", only="a", tags=tmp_path / "t.json",
        frame=tmp_path / "frame.json", ref_dir=tmp_path / "ref", frame_enabled=False,
    )
    document = yaml.safe_load(text)
    assert "reference:" not in text
    assert [source["ref"] for source in document["sources"]] == ["materials"]


def test_t8_reverse_switch_on_never_falls_back_on_validation_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BB6_FRAME_STAGE", "1")
    refs_spec = _write_refs_spec(tmp_path)

    def produce(frame_path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
        return {"understanding": "too short"}, [{"tool": "read", "arguments": str(frame_path.parent / "ref" / "source.txt")}]

    with pytest.raises(sh.FrameStageError):
        sh.maybe_frame_stage(
            candidates=[], frame_dir=_frame_dir(tmp_path), refs_spec=refs_spec, produce=produce
        )
