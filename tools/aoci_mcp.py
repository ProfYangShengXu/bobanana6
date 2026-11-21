#!/usr/bin/env python3
"""Minimal stdio MCP client for AOCI (pure stdlib).

The CLI `aoci index` / `aoci update-entry` paths refuse this repository
("该命令或兼容写入路径不支持修改Volumes v1正式认知"), so the only writable
channel is the MCP server: `aoci mcp --repo .` over newline-delimited JSON-RPC.

This client is intentionally small and explicit:
  * one JSON object per line (MCP stdio framing), responses matched by id;
  * notifications (no id) are skipped, an error response raises;
  * a dead process / timeout raises with the stderr tail -- never an empty result.

Subcommands
  rules                     print aoci_rules
  header                    print aoci_header
  batch [--out FILE]        call aoci_maintain {} and store the batch JSON
  submit --entries FILE     validate + call aoci_update_entry
  raw TOOL [JSON]           call any tool and print the decoded result
"""

from __future__ import annotations

import argparse
import json
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Self

DEFAULT_BATCH = Path(".aoci/batch.json")
PROTOCOL_VERSION = "2024-11-05"


class McpError(RuntimeError):
    """The MCP server refused, died, or timed out."""


class McpClient:
    def __init__(self, repo: str | Path = ".", *, timeout: float = 2400.0) -> None:
        self.repo = Path(repo).resolve()
        binary = shutil.which("aoci")
        if binary is None:
            raise McpError("aoci is not on PATH")
        self.timeout = timeout
        self._next_id = 0
        self.proc = subprocess.Popen(
            [binary, "mcp", "--repo", str(self.repo)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        try:
            self._initialize()
        except BaseException:
            self.close()
            raise

    # -- transport ------------------------------------------------------ #

    def _send(self, payload: dict[str, Any]) -> None:
        if self.proc.stdin is None:
            raise McpError("MCP stdin is closed")
        try:
            self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise McpError(f"MCP server is gone: {exc}{self._stderr_tail()}") from exc

    def _readline(self, deadline: float) -> str:
        if self.proc.stdout is None:
            raise McpError("MCP stdout is closed")
        while True:
            if self.proc.poll() is not None:
                raise McpError(
                    f"MCP server exited with rc={self.proc.returncode}{self._stderr_tail()}"
                )
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise McpError(f"MCP response timed out after {self.timeout}s{self._stderr_tail()}")
            ready, _, _ = select.select([self.proc.stdout], [], [], min(remaining, 1.0))
            if not ready:
                continue
            line = self.proc.stdout.readline()
            if line == "":
                raise McpError(f"MCP server closed stdout{self._stderr_tail()}")
            if line.strip():
                return line

    def _response(self, wanted: int) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout
        while True:
            line = self._readline(deadline)
            try:
                message = json.loads(line)
            except json.JSONDecodeError as exc:
                raise McpError(f"MCP sent a non-JSON line: {line[:200]!r}") from exc
            if "id" not in message:
                continue  # server notification (logging / list_changed / progress)
            if message.get("id") != wanted:
                continue  # a stale response to an earlier, already-timed-out request
            if "error" in message:
                raise McpError(f"MCP error for id={wanted}: {json.dumps(message['error'], ensure_ascii=False)}")
            return message

    def _stderr_tail(self) -> str:
        if self.proc.stderr is None:
            return ""
        try:
            ready, _, _ = select.select([self.proc.stderr], [], [], 0)
            if not ready:
                return ""
            text = self.proc.stderr.read(4000)
        except (OSError, ValueError):
            return ""
        return f"\nserver stderr:\n{text.strip()}" if text else ""

    def request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self._next_id += 1
        request_id = self._next_id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})
        return self._response(request_id).get("result")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def _initialize(self) -> None:
        self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "bb6-aoci-selfhost", "version": "1"},
            },
        )
        self.notify("notifications/initialized")

    # -- tools ---------------------------------------------------------- #

    def tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        result = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        return decode_tool_result(result)

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self.proc.kill()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def decode_tool_result(result: Any) -> Any:
    """Unwrap an MCP tools/call result.

    AOCI returns a text content block. When that text is JSON we return the
    decoded object (callers need `authoring_batch`), otherwise the text itself.
    """
    if not isinstance(result, dict):
        return result
    if result.get("isError"):
        text = _content_text(result) or json.dumps(result, ensure_ascii=False)
        raise McpError(f"tool reported an error: {text}")
    text = _content_text(result)
    if text is None:
        return result
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _content_text(result: dict[str, Any]) -> str | None:
    content = result.get("content")
    if isinstance(content, list):
        parts = [str(item.get("text", "")) for item in content if isinstance(item, dict)]
        text = "\n".join(part for part in parts if part)
        return text or None
    if isinstance(content, str):
        return content
    return None


def print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def cmd_rules(client: McpClient, _args: argparse.Namespace) -> int:
    print_json(client.tool("aoci_rules"))
    return 0


def cmd_header(client: McpClient, _args: argparse.Namespace) -> int:
    result = client.tool("aoci_header")
    print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_batch(client: McpClient, args: argparse.Namespace) -> int:
    batch = client.tool("aoci_maintain", {})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = batch.get("authoring_batch", {}) if isinstance(batch, dict) else {}
    candidates = batch.get("candidates", []) if isinstance(batch, dict) else []
    print(f"status           : {batch.get('status') if isinstance(batch, dict) else '?'}")
    print(f"total_targets    : {summary.get('total_targets')}")
    print(f"included         : {summary.get('included')}")
    print(f"remaining        : {summary.get('remaining')}")
    print(f"batch_identity   : {summary.get('batch_identity')}")
    print(f"candidates       : {len(candidates)}")
    for candidate in candidates[:3]:
        print(f"  - {candidate.get('path')}")
    print(f"saved            : {out}")
    return 0


def cmd_submit(client: McpClient, args: argparse.Namespace) -> int:
    batch_path = Path(args.batch)
    if not batch_path.is_file():
        raise McpError(f"batch file not found: {batch_path} (run `batch` first)")
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    payload = json.loads(Path(args.entries).read_text(encoding="utf-8"))
    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries:
        raise McpError("entries file must be {\"entries\": [...]} with at least one entry")

    candidates = batch.get("candidates") or []
    expected = {str(candidate.get("object_ref") or candidate.get("path")) for candidate in candidates}
    supplied = {str(entry.get("object_ref") or entry.get("path")) for entry in entries}
    missing = sorted(expected - supplied)
    extra = sorted(supplied - expected)
    if missing or extra:
        raise McpError(
            "entries do not match the machine-issued batch: "
            f"missing={missing[:5]} extra={extra[:5]}"
        )

    by_ref = {str(candidate.get("object_ref") or candidate.get("path")): candidate for candidate in candidates}
    wire_entries = []
    for entry in entries:
        ref = str(entry.get("object_ref") or entry.get("path"))
        candidate = by_ref[ref]
        new_entry = entry.get("new_entry") or entry.get("entry")
        if not new_entry:
            raise McpError(f"entry {ref} has neither `new_entry` nor `entry`")
        source_sha = entry.get("source_sha256") or candidate.get("source_sha256")
        wire_entries.append(
            {
                "path": entry.get("path") or candidate.get("path"),
                "candidate_id": candidate.get("candidate_id"),
                "source_sha256": source_sha,
                "new_entry": str(new_entry),
            }
        )

    summary = batch.get("authoring_batch") or {}
    arguments: dict[str, Any] = {"entries": wire_entries}
    code_batch_id = summary.get("batch_id") or (batch.get("code_plan") or {}).get("batch_id")
    if code_batch_id:
        arguments["code_batch_id"] = code_batch_id
    result = client.tool("aoci_update_entry", arguments)
    print_json(result)
    status = result.get("status") if isinstance(result, dict) else None
    repair = bool(result.get("repair_required")) if isinstance(result, dict) else False
    print(f"status           : {status}")
    print(f"repair_required  : {repair}")
    if isinstance(result, dict) and result.get("findings"):
        print("findings         :")
        for finding in result["findings"]:
            print(f"  - {json.dumps(finding, ensure_ascii=False)}")
    return 1 if repair else 0


def cmd_raw(client: McpClient, args: argparse.Namespace) -> int:
    arguments = json.loads(args.arguments) if args.arguments else {}
    print_json(client.tool(args.tool, arguments))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aoci_mcp", description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".", help="repository root (default: .)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("rules", help="print aoci_rules").set_defaults(func=cmd_rules)
    sub.add_parser("header", help="print aoci_header").set_defaults(func=cmd_header)

    batch = sub.add_parser("batch", help="call aoci_maintain {} and save the batch")
    batch.add_argument("--out", default=str(DEFAULT_BATCH))
    batch.set_defaults(func=cmd_batch)

    submit = sub.add_parser("submit", help="submit a complete batch via aoci_update_entry")
    submit.add_argument("--entries", required=True)
    submit.add_argument("--batch", default=str(DEFAULT_BATCH))
    submit.set_defaults(func=cmd_submit)

    raw = sub.add_parser("raw", help="call any AOCI tool and print the result")
    raw.add_argument("tool")
    raw.add_argument("arguments", nargs="?", default="")
    raw.set_defaults(func=cmd_raw)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with McpClient(args.repo) as client:
            return int(args.func(client, args))
    except McpError as exc:
        print(f"aoci_mcp: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
