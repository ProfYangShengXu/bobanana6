#!/usr/bin/env python
"""跑 jd-research 实习版（task-intern.yaml：3 份产物 / 15 个来源 / 3 条硬约束）。

与超级版的全部差别：任务书换成 task-intern.yaml，产物换成实习三件套。
sources 段与超级版逐字相同 ⇒ 材料全部命中缓存，不重新抓。

在 WSL 里跑：

    set -a; . /root/.bb6_super.env; set +a
    python3 acceptance/ab/agent-jd-research/run_intern.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("BB6_REPO") or "/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6")
TASK = REPO / "acceptance" / "ab" / "agent-jd-research"
OUTPUT = TASK / "_run" / "workspace" / "output"


def main() -> int:
    sys.path[:0] = [str(REPO), str(REPO / "src")]
    from acceptance.harness import run_task  # noqa: E402
    from bobanana6.adapters import (  # noqa: E402
        LLMSettings,
        OpenAICompatibleClient,
        TokenRateLimiter,
    )

    settings = LLMSettings.from_env(os.environ)
    print(f"模型 = {settings.model}", flush=True)
    max_calls = int(os.environ.get("BB6_MAX_CALLS", "150"))
    max_wall_s = int(os.environ.get("BB6_MAX_WALL_S", "14400"))
    print(f"每块轮次上限 = {max_calls}  |  整跑总墙钟 = {max_wall_s}s", flush=True)

    started = time.time()
    client = OpenAICompatibleClient(
        settings,
        limiter=TokenRateLimiter(tpm_limit=settings.tpm_limit, rpm_limit=settings.rpm_limit),
    )
    run = run_task(
        TASK,
        client=client,
        env={},
        workspace=True,
        strategy="source",
        task_file="task-intern.yaml",
        max_calls=max_calls,
        max_wall_s=max_wall_s,
    )
    seconds = time.time() - started

    print()
    print("=" * 66)
    print(f"耗时 {seconds:.0f}s")
    verdicts = run.verdicts or {}
    ok = sum(1 for v in verdicts.values() if v.ok)
    print(f"块判定：{ok}/{len(verdicts)} 通过")
    for block, verdict in sorted(verdicts.items()):
        evidence = dict(verdict.evidence or {})
        print(
            f"  {block}  ok={bool(verdict.ok)}  failed={sorted(str(c) for c in verdict.failed)}  "
            f"exit={evidence.get('exit')}  errors={str(evidence.get('errors'))[:200]}"
        )
    print("=" * 66)

    print()
    print("产物：")
    for path in sorted(OUTPUT.glob("*")) if OUTPUT.is_dir() else []:
        print(f"  {path.name:24s} {path.stat().st_size:8d} 字节")

    summary = TASK / "_run" / "reports" / "summary.json"
    if summary.is_file():
        report = json.loads(summary.read_text(encoding="utf-8"))
        snaps = report.get("snapshots") or []
        deg = sum(1 for s in snaps if s.get("degraded"))
        print()
        print(f"冻结材料 {len(snaps)} 份（降级 {deg} 份）")
        plan = report.get("plan") or {}
        print("块数:", len(plan.get("blocks") or []), "| recon:", plan.get("recon_evidence"))
        print("assembly:", json.dumps(report.get("assembly"), ensure_ascii=False)[:300])
        print("exit_reason:", report.get("exit_reason"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
