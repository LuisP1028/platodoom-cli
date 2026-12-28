#!/usr/bin/env python3
"""
Standalone Cron Entrypoint for the SSH Server Mac Batch Orchestrator.

Example crontab configuration (runs every 3 hours, configurable via env/args without code edits):
  0 */3 * * * /Users/server/.platodoom/venv/bin/python3 /path/to/platodoom-cli/scripts/batch_cron_orchestrator.py --json >> ~/.platodoom/logs/cron_stdout.log 2>&1
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import List, Optional

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def build_cron_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="batch_cron_orchestrator.py",
        description="SSH Server Mac Cron Orchestrator for PLATODOOM // FILMS FIFO Batch Queues",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="run",
        choices=("run", "compile", "status"),
        help="Action to execute (default: 'run' for cron ticks)",
    )
    parser.add_argument(
        "--queue",
        dest="queue",
        default=os.environ.get("PLATODOOM_BATCH_QUEUE_FILTER", "all"),
        choices=("all", "episodes", "swap"),
        help="Restrict tick to 'episodes', 'swap', or 'all' (default: all)",
    )
    parser.add_argument(
        "--compile-only",
        action="store_true",
        help="Sweep PENDING_COMPILE website submissions via Gemini API and exit without booting Colab",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Inspect live GCS queue demand and last orchestrator run receipt without booting Colab",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run compile sweep + <=3s queue demand pre-check without launching Brave/Colab",
    )
    parser.add_argument(
        "--social-safety-check",
        action="store_true",
        help="Enforce single-session (<=1 Colab notebook) + post-exit queue re-check for on-demand & 5-minute safety check",
    )
    parser.add_argument(
        "--single-session",
        action="store_true",
        help="Enforce strictly <= 1 active Colab notebook session",
    )
    parser.add_argument(
        "--auto-continue",
        action="store_true",
        help="Automatically continue launching bounded Colab batch sessions until backlog is empty (3-strike circuit breaker)",
    )
    parser.add_argument(
        "--cooldown-sec",
        type=float,
        default=None,
        help="Inter-session cooldown in seconds for --auto-continue (strictly bounded 30-60s, default: 45s)",
    )
    parser.add_argument(
        "--queue-scope",
        dest="queue_scope",
        default=os.environ.get("PLATODOOM_BATCH_QUEUE_SCOPE", "all"),
        choices=("all", "platodoomsocial", "studio"),
        help="Queue namespace scope to inspect and drain (default: all)",
    )
    parser.add_argument(
        "--bucket",
        dest="bucket",
        default=None,
        help="Optional GCS bucket override (sets PLATODOOM_GCS_BUCKET)",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--headless",
        dest="headless",
        action="store_true",
        default=None,
        help="Force headless Chromium/Brave execution (default on SSH Server Mac)",
    )
    mode_group.add_argument(
        "--headed",
        dest="headless",
        action="store_false",
        help="Run Chromium/Brave with a visible window",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON receipt to stdout",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_cron_parser()
    args = parser.parse_args(list(argv if argv is not None else sys.argv[1:]))

    if args.cooldown_sec is not None and not (30.0 <= float(args.cooldown_sec) <= 60.0):
        parser.error(
            f"--cooldown-sec must be between 30 and 60 seconds; got {args.cooldown_sec}."
        )

    from platodoom.batch_orchestrator import (
        _format_human_status,
        get_batch_orchestrator_status,
        run_batch_orchestrator_tick,
    )

    eff_env = dict(os.environ)
    if args.bucket and str(args.bucket).strip():
        eff_env["PLATODOOM_GCS_BUCKET"] = str(args.bucket).strip()

    if args.status or args.action == "status":
        st = get_batch_orchestrator_status(env=eff_env)
        if args.json:
            print(json.dumps(st, indent=2, ensure_ascii=False))
        else:
            print(_format_human_status(st))
        return 0

    compile_only = bool(args.compile_only or args.action == "compile")
    single_session = bool(args.social_safety_check or args.single_session)
    res = run_batch_orchestrator_tick(
        queue_filter=args.queue,
        compile_only=compile_only,
        dry_run=bool(args.dry_run),
        headless=args.headless,
        env=eff_env,
        repo_dir=_REPO_ROOT,
        max_concurrent_sessions_override=(1 if single_session else None),
        recheck_after_exit=bool(args.social_safety_check),
        queue_scope=str(args.queue_scope or "all"),
        auto_continue=bool(args.auto_continue),
        cooldown_sec=args.cooldown_sec,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[batch-cron] {res.get('status')}: {res.get('message')} ({res.get('elapsed_sec')}s)")
    return int(res.get("exit_code") or 0)


if __name__ == "__main__":
    raise SystemExit(main())
