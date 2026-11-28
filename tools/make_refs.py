#!/usr/bin/env python3
"""Export the reference snapshots a task declares, into ``_run/ref/``.

The recon block reads *files*, not a paraphrase. This tool is deliberately
ignorant of the task: a JSON declaration says what to copy (or which command to
run) and where it goes; the tool only moves bytes.

Declaration (paths are relative to ``root``, which defaults to the spec's dir)::

    {
      "root": "..",
      "refs": [
        {"ref": "grammar", "source": "aoci.meta.txt", "target": "entry-grammar.md"},
        {"ref": "rules",   "command": ["aoci", "index", "header", "show"], "target": "rules.md"}
      ]
    }

Every ref has exactly one of ``source`` (a file to copy byte-for-byte) or
``command`` (an argv list whose stdout is the snapshot). A failed ref never
leaves an empty file behind: the declaration is resolved first, the bytes are
captured, and only then is the target written.

Usage::

    python tools/make_refs.py --spec contracts/refs-aoci.json --out _run/ref
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


class RefError(RuntimeError):
    """A declaration could not be honoured; the message is the whole report."""


def _target_path(out_dir: Path, target: str) -> Path:
    """Resolve ``target`` and refuse to escape ``out_dir``."""
    candidate = (out_dir / target).resolve()
    root = out_dir.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise RefError(f"target {target!r} escapes the output directory {root}") from exc
    return candidate


def _run_command(argv: list[str], *, cwd: Path) -> bytes:
    executable = shutil.which(argv[0]) if "/" not in argv[0] else argv[0]
    if executable is None:
        # Not "the tool failed" -- the tool is not installed. Do not pretend.
        raise RefError(f"{argv[0]} 未安装（PATH 里找不到可执行文件），不写空文件冒充成功")
    try:
        completed = subprocess.run(
            [executable, *argv[1:]], cwd=str(cwd), capture_output=True, check=False
        )
    except OSError as exc:
        raise RefError(f"command {argv!r} could not start: {exc}") from exc
    if completed.returncode != 0:
        tail = (completed.stderr or b"").decode("utf-8", "replace").strip()[-500:]
        raise RefError(f"command {argv!r} exited {completed.returncode}: {tail or '<no stderr>'}")
    if not completed.stdout:
        raise RefError(f"command {argv!r} produced no output; refusing to write an empty ref")
    return completed.stdout


def load_spec(path: Path) -> tuple[dict[str, Any], Path]:
    """Return ``(spec, base_dir)`` with ``root`` already resolved."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict):
        raise RefError(f"{path}: the declaration must be a JSON object")
    base = path.resolve().parent
    root = str(spec.get("root") or "").strip()
    if root:
        base = (base / root).resolve()
    return spec, base


def export_refs(spec: dict[str, Any], base_dir: Path, out_dir: Path) -> list[dict[str, str]]:
    """Materialise every declared ref; return the written refs.

    Raises :class:`RefError` on the first bad declaration. Nothing is written
    for a failed ref (bytes are captured before the target is opened).
    """
    raw_refs = spec.get("refs")
    if not isinstance(raw_refs, list) or not raw_refs:
        raise RefError("the declaration must contain a non-empty `refs` list")
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[dict[str, str]] = []
    for index, raw in enumerate(raw_refs):
        if not isinstance(raw, dict):
            raise RefError(f"refs[{index}] must be an object")
        ref = str(raw.get("ref") or "").strip()
        target = str(raw.get("target") or "").strip()
        source = raw.get("source")
        command = raw.get("command")
        if not ref:
            raise RefError(f"refs[{index}].ref missing")
        if not target:
            raise RefError(f"refs[{index}].target missing")
        if (source is None) == (command is None):
            raise RefError(f"refs[{index}] needs exactly one of `source` / `command`")
        if source is not None:
            source_path = Path(str(source))
            if not source_path.is_absolute():
                source_path = base_dir / source_path
            if not source_path.is_file():
                raise RefError(f"ref {ref!r}: source not found: {source_path}")
            data = source_path.read_bytes()
        else:
            if not isinstance(command, list) or not command or not all(
                isinstance(item, str) and item for item in command
            ):
                raise RefError(f"refs[{index}].command must be a non-empty list of strings")
            data = _run_command([str(item) for item in command], cwd=base_dir)
        destination = _target_path(out_dir, target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        # ``write_bytes`` truncates, so a re-run overwrites instead of appending.
        destination.write_bytes(data)
        written.append({"ref": ref, "target": str(destination)})
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--spec", required=True, help="JSON declaration of the refs to export")
    parser.add_argument("--out", required=True, help="output directory (e.g. _run/ref)")
    parser.add_argument("--json", action="store_true", help="print the written refs as JSON")
    args = parser.parse_args(argv)
    try:
        spec, base_dir = load_spec(Path(args.spec))
        written = export_refs(spec, base_dir, Path(args.out))
    except RefError as exc:
        print(f"make_refs: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"refs": written}, ensure_ascii=False, indent=2))
    else:
        for item in written:
            print(f"{item['ref']}: {item['target']}")
        print(f"REFS_OK {len(written)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
