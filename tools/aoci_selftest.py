#!/usr/bin/env python3
"""Fixture E2E: a 3-file repository proves the full AOCI write path.

This is not the 188-file run. It creates a throwaway repo (`.gitattributes`,
`AGENTS.md`, `demo.py`), lets bb6 author the three Entries from one materials
pack, runs the deterministic gate, and submits the **complete** machine batch.
The only acceptance number that matters here: `aoci check` entries goes 0 -> 3,
i.e. a real `aoci_update_entry` batch is applied.

Usage: python tools/aoci_selftest.py --fixture /path/to/bb6-aoci-selftest
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO)]

from tools.aoci_selfhost import (
    A_DICT,
    B_DICT,
    CHECK,
    MCP_CLIENT,
    PY,
    _read_head,
    run_bb6,
    tag_hints,
)
from tools.aoci_selfhost import (
    REPO as DRIVER_REPO,
)


def render_materials(fixture: Path, candidates: list[dict]) -> str:
    lines = [
        "# AOCI 素材 · 自举夹具（3 个文件）",
        "# 一次读完：sources.read {ref:'materials', offset:0, limit:1000}。",
        f"# 标签字典：A={A_DICT}；B={B_DICT}；C=9最高..1最低。",
        "",
    ]
    for candidate in candidates:
        path = str(candidate["path"])
        lines.append(f"=== path: {path}")
        lines.append(f"=== object_ref: {candidate.get('object_ref')}")
        lines.append(f"=== source_sha256: {candidate.get('source_sha256')}")
        lines.append(f"=== tags: {tag_hints(path, str((candidate.get('expected_e') or ['T'])[0]))}")
        lines.append(_read_head(fixture / path, 2600).rstrip())
        lines.append("")
    return "\n".join(lines)


def render_contract(*, fixture: Path, materials: Path, only: str, tags: Path) -> str:
    template = (DRIVER_REPO / "contracts" / "aoci-batch.yaml").read_text(encoding="utf-8")
    replacements = {
        "__N__": "selftest",
        "__K__": "3",
        "__MATERIALS__": os.path.relpath(materials, DRIVER_REPO),
        "__PY__": str(PY),
        "__CHECK__": str(CHECK),
        "__BATCH__": str(fixture / ".aoci" / "batch.json"),
        "__ONLY__": only,
        "__TAGS__": str(tags),
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def aoci(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["aoci", *args], capture_output=True, text=True, timeout=timeout, check=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--skip-author", action="store_true")
    args = parser.parse_args()
    fixture = Path(args.fixture).resolve()
    batch = json.loads((fixture / ".aoci" / "batch.json").read_text(encoding="utf-8"))
    candidates = list(batch["candidates"])
    only = ",".join(str(candidate["path"]) for candidate in candidates)

    before = aoci("status", "--repo", str(fixture), timeout=120).stdout
    print("ENTRIES_BEFORE")
    print("\n".join(line for line in before.splitlines() if "索引条目" in line))

    run_dir = DRIVER_REPO / ".aoci" / "runs" / "selftest" / "try-1"
    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True)
    materials = run_dir / "materials.txt"
    materials.write_text(render_materials(fixture, candidates), encoding="utf-8")
    tags = run_dir / "tags.json"
    tags.write_text(
        json.dumps(
            {
                str(candidate["path"]): tag_hints(
                    str(candidate["path"]), str((candidate.get("expected_e") or ["T"])[0])
                )
                for candidate in candidates
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    task_file = run_dir / "task.yaml"
    task_file.write_text(
        render_contract(fixture=fixture, materials=materials, only=only, tags=tags), encoding="utf-8"
    )

    rc, log, wall = run_bb6(run_dir, task_file)
    print(f"BB6 rc={rc} wall={wall:.1f}s")
    print(log[-2500:])
    entries_file = run_dir / "workspace" / "entries.json"
    if rc != 0 or not entries_file.is_file():
        print(f"MISSING {entries_file}; cannot continue", file=sys.stderr)
        return 1

    check = subprocess.run(
        [
            str(PY), str(CHECK), "--batch", str(fixture / ".aoci" / "batch.json"),
            "--entries", str(entries_file), "--only", only, "--tags", str(tags),
        ],
        capture_output=True, text=True, check=False,
    )
    print("CHECK", check.returncode, check.stdout.strip(), check.stderr.strip()[:800])
    if check.returncode != 0:
        return 1

    entries = json.loads(entries_file.read_text(encoding="utf-8"))["entries"]
    by_path = {str(candidate["path"]): candidate for candidate in candidates}
    wire = []
    for entry in entries:
        candidate = by_path[str(entry["path"])]
        wire.append(
            {
                "path": candidate["path"],
                "candidate_id": candidate["candidate_id"],
                "source_sha256": candidate["source_sha256"],
                "new_entry": entry["entry"],
            }
        )
    payload = {
        "entries": wire,
        "code_batch_id": batch["code_plan"]["batch_id"],
        "observe_review": batch.get("observe_review"),
    }
    payload = {key: value for key, value in payload.items() if value is not None}
    print("SUBMITTING", len(wire), "entries")
    submit = subprocess.run(
        [str(PY), str(MCP_CLIENT), "--repo", str(fixture), "raw",
         "aoci_update_entry", json.dumps(payload, ensure_ascii=False)],
        capture_output=True, text=True, timeout=2400, check=False,
    )
    print("SUBMIT_RC", submit.returncode)
    print(submit.stdout[:5000])
    print(submit.stderr[:1000])

    after = aoci("check", "--repo", str(fixture), "--json", timeout=600)
    print("CHECK_AFTER_EXIT", after.returncode)
    print(after.stdout[:1500])
    status = aoci("status", "--repo", str(fixture), timeout=120).stdout
    print("ENTRIES_AFTER")
    print("\n".join(line for line in status.splitlines() if "索引条目" in line))
    return 0 if submit.returncode == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
