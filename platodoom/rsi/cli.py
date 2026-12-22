"""CLI parser and end-to-end stage orchestrator for `platodoom rsi`."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.config import resolve_platodoom_config

from platodoom.rsi.afk import AfkLoopConfig, run_afk_loop
from platodoom.rsi.config import (
    DEFAULT_MODEL_ALIAS,
    SCORER_BY_NAME,
    SCORERS,
    VALID_FAILOVER_POLICIES,
    RsiPaths,
    RsiRepos,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.extract import run_extract_stage
from platodoom.rsi.filter import run_filter_cli
from platodoom.rsi.fs_utils import (
    create_run_logger,
    ensure_dir_cached,
    file_exists,
    generate_run_id,
    parse_duration_sec,
    read_json_safe,
)
from platodoom.rsi.improve import run_improve_stage
from platodoom.rsi.omp_runner import ColabEndpointManager
from platodoom.rsi.preflight import run_preflight
from platodoom.rsi.report import (
    find_prior_watermarked_score_index,
    format_run_delta_summary,
    run_status_command,
    run_trend_command,
)
from platodoom.rsi.score import run_score_stage
from platodoom.rsi.state import flush_watermark_queue

VALID_SUBCOMMANDS = frozenset({"preflight", "run", "afk", "watch", "filter", "status", "trend"})
VALID_MODES = frozenset({"seed", "weekly"})
VALID_STAGES = frozenset({"extract", "score", "improve", "all"})
VALID_FLEETS = frozenset({"colab", "colab-agy"})

_VALUE_FLAGS = frozenset(
    {
        "--mode",
        "--since",
        "--limit",
        "--stage",
        "--run-id",
        "--fleet",
        "--model",
        "--gpu",
        "--concurrency",
        "--agy-concurrency",
        "--session",
        "--scorer",
        "--timeout",
        "--per-call-timeout",
        "--last",
        "--from",
        "--to",
        "--failover",
        "--sources",
        "--interval",
        "--improve-threshold",
        "--max-staleness",
        "--max-cycles",
        "--scan-root",
    }
)

_BOOL_FLAGS = frozenset(
    {
        "--single-chat",
        "--separate-scorers",
        "--dry-run",
        "--no-watermark",
        "--wait-for-quota",
        "--force-rescore",
        "--include-calibration",
        "--warm-only",
        "--no-colab",
        "--include-recent",
        "--once",
        "--help",
        "-h",
    }
)


@dataclass
class RsiCliOptions:
    help: bool = False
    subcommand: Optional[str] = None
    mode: str = "weekly"
    since: Optional[str] = None
    limit: Optional[int] = None
    stage: str = "all"
    run_id: Optional[str] = None
    fleet: str = "colab"
    model: str = DEFAULT_MODEL_ALIAS
    model_explicit: bool = False
    gpu: Optional[str] = None
    single_chat: bool = True
    separate_scorers: bool = False
    concurrency: Optional[int] = None
    agy_concurrency: int = 1
    dry_run: bool = False
    no_watermark: bool = False
    wait_for_quota: bool = False
    force_rescore: bool = False
    session_filter: Optional[str] = None
    scorer_filter: Optional[str] = None
    timeout_sec: Optional[float] = None
    per_call_timeout_sec: Optional[float] = None
    include_calibration: bool = False
    last: Optional[int] = None
    from_run_id: Optional[str] = None
    to_run_id: Optional[str] = None
    warm_only: bool = False
    failover: str = "queue"
    sources: str = "platodoom,sandcastle"
    include_recent: bool = False
    once: bool = False
    interval_sec: float = 60.0
    improve_threshold: int = 3
    max_staleness_sec: Optional[float] = 86400.0
    max_cycles: Optional[int] = None
    scan_roots: Tuple[Path, ...] = ()


def get_cli_help_text() -> str:
    return "\n".join(
        [
            "Usage: platodoom rsi <subcommand> [options]",
            "",
            "Subcommands:",
            "  preflight   Verify active/selected model GPU compatibility, Colab auth/endpoint, omp/bun/agy binaries, and bundled prompt assets (0 LLM, 0 GPU boot)",
            "  run         Execute standalone RSI outer-loop stages (extract -> score -> improve) under ~/.platodoom/rsi/",
            "  afk|watch   Run the standalone autonomous AFK RSI loop (supports --once, --interval, --warm-only, --failover)",
            "  filter      Run zero-LLM local FS-011 chat & Blackboard filter (`platodoom rsi filter <in> --out <md>`)",
            "  status      Show watermark counts, unreviewed failures, resume queue, AFK status, and latest run summary (<1s)",
            "  trend       Render multi-run per-scorer pass-rate & mean-score trend table (<1s)",
            "",
            "Options:",
            "  --fleet <colab|colab-agy>           Inference fleet (default: colab — $0 API / 0% agy quota)",
            "  --model <alias|active>              Colab model alias (default: active — borrows live warm model)",
            "  --gpu <tier>                        Colab GPU tier override (auto, G4, H100, A100-80GB, A100, L4, T4, v6e-1, v5e-1)",
            "  --warm-only, --no-colab             Warm-GPU borrow only; never cold-boot a new Colab notebook",
            "  --failover <fail-fast|queue|fallback-agy>  Failure policy on Colab drop/429 (default: queue — 0 AGY calls)",
            "  --sources <csv>                     Discovery sources: platodoom,sandcastle,agy,all (default: platodoom,sandcastle)",
            "  --include-recent                    Include chats modified within the last 5 minutes (active leases still skipped)",
            "  --scan-root <dir>                   Explicit workspace scan root for terminal chat discovery (repeatable)",
            "  --once                              Run one AFK cycle and exit (for `afk`/`watch`)",
            "  --interval <dur>                    Sleep interval between AFK cycles (default: 60s)",
            "  --improve-threshold <n>             Unreviewed FAIL threshold to trigger Step 3 in AFK mode (default: 3)",
            "  --max-staleness <dur>               Max failure age before triggering Step 3 in AFK mode (default: 24h)",
            "  --max-cycles <n>                    Stop AFK loop after N cycles",
            "  --mode <seed|weekly>                Extraction mode (default: weekly)",
            "  --since <date|iso>                  Override extraction lower-bound timestamp (e.g. 2026-11-09)",
            "  --limit <n>                         Max sessions to select (default: unlimited weekly, 75 seed; 0 = unlimited)",
            "  --stage <extract|score|improve|all> Stage(s) to run (default: all)",
            "  --run-id <id>                       Target/resume an explicit run ID",
            "  --single-chat                       Run 1 filtered file -> 1 scorer chat per session (default)",
            "  --separate-scorers                  Opt into separate per-scorer chats",
            "  --concurrency <n>                   Remote Colab omp worker count (default: >= 2; 6 on G4, 4 on H100)",
            "  --agy-concurrency <n>               Local agy worker count in colab-agy (default: 1)",
            "  --dry-run                           Stage proposals & dry-run-prs/ locally without pushing",
            "  --no-watermark                      Do not advance scored_ids/last_run_at (calibration mode)",
            "  --wait-for-quota                    Sleep until agy quota reset & auto-resume on 429",
            "  --force-rescore                     Ignore watermark & existing score files to re-run pairs",
            "  --session <session_id>              Filter extraction/scoring to a single session_id",
            "  --scorer <scorer_name>              Filter Step 2 scoring to a single scorer",
            "  --timeout <duration>                Optional global wall-clock cap (0/none = unlimited, default: unlimited)",
            "  --per-call-timeout <duration>       Optional per-call cap (0/none = unlimited, default: unlimited)",
            "  --include-calibration               Include --no-watermark calibration runs in `trend`",
            "  --last <n>                          Limit `trend` to the last N runs",
            "  --from <run_id>                     Lower run_id bound for `trend`",
            "  --to <run_id>                       Upper run_id bound for `trend`",
            "  -h, --help                          Print this help text",
        ]
    )


def _parse_int_in_range(raw: Optional[str], flag_name: str, min_val: int = 1, max_val: int = 10_000_000) -> Optional[int]:
    if raw is None:
        return None
    cleaned = str(raw).strip()
    if not cleaned.isdigit():
        raise ValueError(f"Flag {flag_name} expects a non-negative integer; received '{raw}'")
    n = int(cleaned)
    if n < min_val or n > max_val:
        raise ValueError(f"Flag {flag_name} must be between {min_val} and {max_val}; received {n}")
    return n


def parse_rsi_args(argv: Sequence[str]) -> RsiCliOptions:
    """Strictly parses `platodoom rsi` subcommand and flags without colliding with top-level CLI flags."""
    values: Dict[str, Any] = {}
    scan_roots_list: List[Path] = []
    positionals: List[str] = []

    tokens = list(argv)
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--":
            positionals.extend(tokens[idx + 1 :])
            break

        if tok in _BOOL_FLAGS:
            values[tok] = True
            idx += 1
            continue

        if "=" in tok and tok.startswith("--"):
            flag_name, flag_val = tok.split("=", 1)
            if flag_name == "--scan-root":
                if flag_val.strip():
                    scan_roots_list.append(Path(flag_val.strip()).expanduser().resolve())
                idx += 1
                continue
            if flag_name in _VALUE_FLAGS:
                values[flag_name] = flag_val
                idx += 1
                continue
            if flag_name in _BOOL_FLAGS:
                raise ValueError(f"Boolean flag {flag_name} does not accept a value")
            raise ValueError(f"Unknown option '{flag_name}'")

        if tok in _VALUE_FLAGS:
            if idx + 1 >= len(tokens):
                raise ValueError(f"Option '{tok}' requires a value")
            if tok == "--scan-root":
                if tokens[idx + 1].strip():
                    scan_roots_list.append(Path(tokens[idx + 1].strip()).expanduser().resolve())
            else:
                values[tok] = tokens[idx + 1]
            idx += 2
            continue

        if tok.startswith("-"):
            raise ValueError(f"Unknown option '{tok}'")

        positionals.append(tok)
        idx += 1

    if values.get("--help") or values.get("-h"):
        return RsiCliOptions(help=True, subcommand=positionals[0] if positionals else None)

    if not positionals:
        raise ValueError(
            "Missing subcommand (expected one of: preflight, run, afk, watch, filter, status, trend)"
        )
    if len(positionals) > 1:
        raise ValueError(f"Unexpected extra positional argument(s): {' '.join(positionals[1:])}")

    subcommand = positionals[0].strip().lower()
    if subcommand not in VALID_SUBCOMMANDS:
        raise ValueError(
            f"Unknown subcommand '{subcommand}' (expected one of: preflight, run, afk, watch, filter, status, trend)"
        )

    mode = str(values.get("--mode") or "weekly").strip().lower()
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid --mode '{mode}' (expected 'seed' or 'weekly')")

    stage = str(values.get("--stage") or "all").strip().lower()
    if stage not in VALID_STAGES:
        raise ValueError(f"Invalid --stage '{stage}' (expected 'extract', 'score', 'improve', or 'all')")

    fleet = str(values.get("--fleet") or "colab").strip().lower()
    if fleet not in VALID_FLEETS:
        raise ValueError(f"Invalid --fleet '{fleet}' (expected 'colab' or 'colab-agy')")

    failover = str(values.get("--failover") or "queue").strip().lower()
    if failover not in VALID_FAILOVER_POLICIES:
        raise ValueError(
            f"Invalid --failover '{failover}' (expected one of: {', '.join(sorted(VALID_FAILOVER_POLICIES))})"
        )

    scorer_filter = str(values["--scorer"]).strip() if values.get("--scorer") else None
    if scorer_filter and scorer_filter not in SCORER_BY_NAME:
        valid_names = ", ".join(SCORER_BY_NAME.keys())
        raise ValueError(f"Unknown --scorer '{scorer_filter}'. Valid scorers: {valid_names}")

    parsed_limit = _parse_int_in_range(values.get("--limit"), "--limit", min_val=0, max_val=1_000_000)
    if parsed_limit is not None:
        limit: Optional[int] = None if parsed_limit == 0 else parsed_limit
    else:
        limit = 75 if mode == "seed" else None

    concurrency = _parse_int_in_range(values.get("--concurrency"), "--concurrency", min_val=1)
    agy_concurrency = _parse_int_in_range(values.get("--agy-concurrency"), "--agy-concurrency", min_val=1)
    if agy_concurrency is None:
        agy_concurrency = 1
    last = _parse_int_in_range(values.get("--last"), "--last", min_val=1, max_val=10_000)
    improve_threshold = _parse_int_in_range(values.get("--improve-threshold"), "--improve-threshold", min_val=1, max_val=1000)
    if improve_threshold is None:
        improve_threshold = 3
    max_cycles = _parse_int_in_range(values.get("--max-cycles"), "--max-cycles", min_val=1, max_val=1_000_000)

    timeout_sec = (
        parse_duration_sec(values["--timeout"], allow_zero=True) if values.get("--timeout") else None
    )
    per_call_timeout_sec = (
        parse_duration_sec(values["--per-call-timeout"], allow_zero=True)
        if values.get("--per-call-timeout")
        else None
    )
    interval_sec = (
        parse_duration_sec(values["--interval"]) if values.get("--interval") else 60.0
    ) or 60.0
    max_staleness_sec = (
        parse_duration_sec(values["--max-staleness"], allow_zero=True)
        if values.get("--max-staleness")
        else 86400.0
    )

    separate_scorers_raw = bool(values.get("--separate-scorers", False))
    # FS-011 / FS-023 default: 1 filtered file -> 1 scorer chat per session unless --separate-scorers is passed
    single_chat_val = not separate_scorers_raw

    raw_model_arg = str(values.get("--model") or "").strip()
    if raw_model_arg.lower() in ("", "active", "selected"):
        model_explicit = False
        model_val = DEFAULT_MODEL_ALIAS
    elif raw_model_arg.lower().startswith("selected:"):
        stripped = raw_model_arg.split(":", 1)[1].strip()
        model_explicit = bool(stripped and stripped.lower() not in ("active", "selected"))
        model_val = stripped or DEFAULT_MODEL_ALIAS
    else:
        model_explicit = True
        model_val = raw_model_arg
    gpu_val = str(values["--gpu"]).strip() if values.get("--gpu") else None

    warm_only_val = bool(values.get("--warm-only", False) or values.get("--no-colab", False))
    sources_val = str(values.get("--sources") or "platodoom,sandcastle").strip()

    return RsiCliOptions(
        help=False,
        subcommand=subcommand,
        mode=mode,
        since=str(values["--since"]).strip() if values.get("--since") else None,
        limit=limit,
        stage=stage,
        run_id=str(values["--run-id"]).strip() if values.get("--run-id") else None,
        fleet=fleet,
        model=model_val,
        model_explicit=model_explicit,
        gpu=gpu_val,
        single_chat=single_chat_val,
        separate_scorers=separate_scorers_raw,
        concurrency=concurrency,
        agy_concurrency=agy_concurrency,
        dry_run=bool(values.get("--dry-run", False)),
        no_watermark=bool(values.get("--no-watermark", False)),
        wait_for_quota=bool(values.get("--wait-for-quota", False)),
        force_rescore=bool(values.get("--force-rescore", False)),
        session_filter=str(values["--session"]).strip() if values.get("--session") else None,
        scorer_filter=scorer_filter,
        timeout_sec=timeout_sec,
        per_call_timeout_sec=per_call_timeout_sec,
        include_calibration=bool(values.get("--include-calibration", False)),
        last=last,
        from_run_id=str(values["--from"]).strip() if values.get("--from") else None,
        to_run_id=str(values["--to"]).strip() if values.get("--to") else None,
        warm_only=warm_only_val,
        failover=failover,
        sources=sources_val,
        include_recent=bool(values.get("--include-recent", False)),
        once=bool(values.get("--once", False)),
        interval_sec=float(interval_sec),
        improve_threshold=improve_threshold,
        max_staleness_sec=max_staleness_sec,
        max_cycles=max_cycles,
        scan_roots=tuple(scan_roots_list),
    )


def resolve_latest_run_id_requiring_artifact(runs_dir: Path | str, artifact_filename: str) -> str:
    """Finds the most recent run directory under `runs_dir` containing `artifact_filename`."""
    base = Path(runs_dir)
    if not file_exists(base) or not base.is_dir():
        raise FileNotFoundError(
            f"No existing runs found in {base}; pass --run-id or run --stage extract first"
        )

    candidates: List[Tuple[int, str]] = []
    for entry in base.iterdir():
        if not entry.is_dir():
            continue
        target = entry / artifact_filename
        try:
            st = target.stat()
            if target.is_file():
                candidates.append((int(st.st_mtime_ns), entry.name))
        except OSError:
            continue

    if not candidates:
        raise FileNotFoundError(
            f"No run containing '{artifact_filename}' found under {base}; specify --run-id explicitly"
        )

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return candidates[0][1]


def _load_active_session_endpoint_from_env(
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Reads `PLATODOOM_ACTIVE_SESSION_DIR/endpoint.json` (mode 0600 on local disk) when RSI is
    invoked from an active PlatoDoom session's agent shell (zero secrets in shell env).
    """
    eff_env = env if env is not None else os.environ
    sess_dir_raw = str(eff_env.get("PLATODOOM_ACTIVE_SESSION_DIR") or "").strip()
    if not sess_dir_raw:
        return None
    ep_path = Path(sess_dir_raw).expanduser().resolve() / "endpoint.json"
    if not ep_path.is_file():
        return None
    data = read_json_safe(ep_path)
    if not isinstance(data, dict):
        return None
    if str(data.get("status") or "").strip().lower() == "offline":
        return None
    if not str(data.get("endpoint_url") or "").strip():
        return None
    out = dict(data)
    if not out.get("active_model") and eff_env.get("PLATODOOM_ACTIVE_MODEL"):
        out["active_model"] = str(eff_env.get("PLATODOOM_ACTIVE_MODEL")).strip()
    if not out.get("gpu_tier") and eff_env.get("PLATODOOM_ACTIVE_GPU"):
        out["gpu_tier"] = str(eff_env.get("PLATODOOM_ACTIVE_GPU")).strip()
    if not out.get("session_slug") and eff_env.get("PLATODOOM_ACTIVE_SESSION_SLUG"):
        out["session_slug"] = str(eff_env.get("PLATODOOM_ACTIVE_SESSION_SLUG")).strip()
    return out


def _resolve_active_endpoint_context(
    *,
    active_session: Optional[Any],
    attached_endpoint: Optional[Mapping[str, Any]],
    env: Optional[Mapping[str, str]],
) -> Optional[Dict[str, Any]]:
    if active_session is not None:
        ep_url = str(getattr(active_session, "endpoint_url", None) or "").strip()
        if not ep_url:
            return None
        return {
            "endpoint_url": ep_url,
            "bearer_token": getattr(active_session, "bearer_token", None),
            "active_model": str(getattr(active_session, "active_model", None) or "").strip(),
            "gpu_tier": str(getattr(active_session, "gpu_tier", None) or "").strip() or None,
            "max_model_len": (
                getattr(active_session, "max_model_len", None)
                or getattr(active_session, "active_context_length", None)
            ),
            "hf_repo_id": str(getattr(active_session, "hf_repo_id", None) or "").strip(),
            "session_slug": str(getattr(active_session, "session_slug", None) or "").strip() or None,
        }
    if isinstance(attached_endpoint, Mapping) and str(attached_endpoint.get("endpoint_url") or "").strip():
        return dict(attached_endpoint)
    return _load_active_session_endpoint_from_env(env=env)


def run_rsi_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    paths: Optional[RsiPaths] = None,
    repos: Optional[RsiRepos] = None,
    active_session: Optional[Any] = None,
    attached_endpoint: Optional[Mapping[str, Any]] = None,
    output_fn: Optional[Callable[[str], None]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """Entry point for `platodoom rsi <preflight|run|status|trend>` (standalone or in-session)."""
    eff_env = env if env is not None else os.environ

    def _emit_out(text: str) -> None:
        if output_fn is not None:
            output_fn(text.rstrip("\n"))
        else:
            sys.stdout.write(text)

    def _emit_err(text: str) -> None:
        if output_fn is not None:
            output_fn(text.rstrip("\n"))
        else:
            sys.stderr.write(text)

    raw_argv = list(argv) if argv is not None else list(sys.argv[1:])
    if raw_argv and raw_argv[0].strip().lower() == "filter":
        return run_filter_cli(
            raw_argv[1:],
            output_fn=output_fn,
            error_fn=output_fn,
        )

    try:
        opts = parse_rsi_args(raw_argv)
    except ValueError as exc:
        _emit_err(f"[platodoom rsi] Argument error: {exc}\n\n{get_cli_help_text()}\n")
        return 1

    if opts.help:
        _emit_out(f"{get_cli_help_text()}\n")
        return 0

    eff_paths = paths if paths is not None else resolve_rsi_paths(env=eff_env)
    eff_repos = repos if repos is not None else resolve_rsi_repos(paths=eff_paths, env=eff_env)

    resolved_active_ep = _resolve_active_endpoint_context(
        active_session=active_session,
        attached_endpoint=attached_endpoint,
        env=eff_env,
    )

    # Dynamic model resolution when --model was not explicitly pinned
    if not opts.model_explicit:
        dynamic_model = ""
        if active_session is not None:
            dynamic_model = str(getattr(active_session, "active_model", None) or "").strip()
        if not dynamic_model and isinstance(resolved_active_ep, Mapping):
            dynamic_model = str(
                resolved_active_ep.get("active_model") or resolved_active_ep.get("model") or ""
            ).strip()
        if not dynamic_model:
            dynamic_model = str(
                eff_env.get("PLATODOOM_ACTIVE_MODEL") or eff_env.get("PLATODOOM_MODEL") or ""
            ).strip()
        if dynamic_model:
            if dynamic_model.lower().startswith("selected:"):
                dynamic_model = dynamic_model.split(":", 1)[1].strip()
            if dynamic_model and dynamic_model.lower() not in ("active", "selected"):
                opts.model = dynamic_model

    if opts.gpu is None and isinstance(resolved_active_ep, Mapping):
        live_gpu = str(resolved_active_ep.get("gpu_tier") or "").strip()
        if live_gpu:
            opts.gpu = live_gpu

    if opts.subcommand in ("afk", "watch"):
        afk_cfg = AfkLoopConfig(
            interval_sec=opts.interval_sec,
            once=opts.once,
            max_cycles=opts.max_cycles,
            warm_only=opts.warm_only,
            failover=opts.failover,
            improve_threshold=opts.improve_threshold,
            max_staleness_sec=opts.max_staleness_sec,
            dry_run=True if not opts.dry_run else opts.dry_run,
            sources=opts.sources,
            include_recent=opts.include_recent,
            scan_roots=opts.scan_roots,
        )
        return run_afk_loop(
            opts,
            afk_cfg,
            paths=eff_paths,
            active_session=active_session,
            attached_endpoint=resolved_active_ep,
            output_fn=output_fn,
            env=eff_env,
        )

    if opts.subcommand == "preflight":
        if active_session is not None and resolved_active_ep is None:
            _emit_err(
                "[platodoom rsi preflight] No active Colab model endpoint is connected in this session. "
                "Select/boot a model first (e.g. `/model`) before running in-session RSI.\n"
            )
            return 1
        try:
            report = run_preflight(
                fleet=opts.fleet,
                model=opts.model,
                gpu_tier=opts.gpu,
                full_remote_check=not opts.dry_run,
                require_colab=True,
                require_agy=(opts.fleet == "colab-agy"),
                warm_only=opts.warm_only,
                standalone=True,
                paths=eff_paths,
                repos=eff_repos,
                env=eff_env,
                active_endpoint=resolved_active_ep,
            )
            sk_info = report["repos"]["agySkills"]
            mc_info = report["repos"]["myCastle"]
            sk_sha = str(sk_info.get("sha") or "")[:7] + ("*" if sk_info.get("dirty") else "")
            mc_sha = str(mc_info.get("sha") or "")[:7] + ("*" if mc_info.get("dirty") else "")
            colab_auth = report["colab_auth"]
            colab_status_line = (
                f"attached to active session ({colab_auth.get('endpoint_url')})"
                if colab_auth.get("attached_active_session")
                else f"signed in (tunnel={colab_auth.get('tunnel_provider', 'ngrok')})"
            )
            lines = [
                "=== platodoom rsi preflight OK ===",
                f"fleet:         {report['fleet']}",
                f"model:         {report['model']} ({report['precision']} on {report['gpu_tier']})",
                f"omp / bun:     {report['omp_version']} / {report['bun_version']}",
                f"agy version:   {report['agy_version'] or 'not required (colab fleet)'}",
                f"colab auth:    {colab_status_line}",
                f"gh account:    {report['gh_user'] or 'not required (--dry-run)'}",
                f"agy-skills:    {sk_sha} ({eff_paths.skills_repo})",
                f"myCastle:      {mc_sha} ({eff_paths.mycastle_repo})",
                "",
            ]
            _emit_out("\n".join(lines))
            return 0
        except Exception as exc:
            _emit_err(f"{exc}\n")
            return 1

    if opts.subcommand == "status":
        try:
            out = run_status_command(paths=eff_paths)
            _emit_out(out)
            return 0
        except Exception as exc:
            _emit_err(f"[platodoom rsi status] Failed: {exc}\n")
            return 1

    if opts.subcommand == "trend":
        try:
            out = run_trend_command(
                last=opts.last,
                from_run=opts.from_run_id,
                to_run=opts.to_run_id,
                include_calibration=opts.include_calibration,
                paths=eff_paths,
            )
            _emit_out(out)
            return 0
        except Exception as exc:
            _emit_err(f"[platodoom rsi trend] Failed: {exc}\n")
            return 1

    # Subcommand: `run`
    explicit_run_id = bool(opts.run_id)
    run_id = opts.run_id
    if not run_id:
        if opts.stage == "score":
            try:
                run_id = resolve_latest_run_id_requiring_artifact(eff_paths.runs_dir, "manifest.json")
            except Exception as exc:
                sys.stderr.write(f"{exc}\n")
                return 1
        elif opts.stage == "improve":
            try:
                run_id = resolve_latest_run_id_requiring_artifact(eff_paths.runs_dir, "score-index.json")
            except Exception as exc:
                sys.stderr.write(f"{exc}\n")
                return 1
        else:
            run_id = generate_run_id()
    opts.run_id = run_id

    ensure_dir_cached(eff_paths.state_dir)
    ensure_dir_cached(eff_paths.runs_dir)
    ensure_dir_cached(eff_paths.logs_dir)

    logger = create_run_logger(eff_paths.logs_dir / f"{run_id}.log")
    cancel_event = threading.Event()
    deadline_epoch: Optional[float] = None
    deadline_timer: Optional[threading.Timer] = None

    if opts.timeout_sec is not None and opts.timeout_sec > 0:
        deadline_epoch = time.time() + float(opts.timeout_sec)

        def _on_timeout() -> None:
            logger.warn(f"Explicit RSI --timeout ({opts.timeout_sec}s) exceeded; signalling cancellation.")
            cancel_event.set()

        deadline_timer = threading.Timer(float(opts.timeout_sec), _on_timeout)
        deadline_timer.daemon = True
        deadline_timer.start()

    prev_sigint: Any = None
    prev_sigterm: Any = None
    installed_signals = False
    if threading.current_thread() is threading.main_thread():
        def _on_signal(signum: int, _frame: Any) -> None:
            sig_name = signal.Signals(signum).name if signum in signal.Signals._value2member_map_ else str(signum)
            logger.warn(f"Received {sig_name}; cancelling active RSI work cleanly...")
            cancel_event.set()

        try:
            prev_sigint = signal.signal(signal.SIGINT, _on_signal)
            prev_sigterm = signal.signal(signal.SIGTERM, _on_signal)
            installed_signals = True
        except (ValueError, OSError):
            installed_signals = False

    stages_include_extract = opts.stage in ("extract", "all")
    stages_include_score = opts.stage in ("score", "all")
    stages_include_improve = opts.stage in ("improve", "all")

    endpoint_mgr: Optional[ColabEndpointManager] = None

    try:
        full_remote_check = stages_include_improve and not opts.dry_run
        target_scorers_pf = (
            [SCORER_BY_NAME[opts.scorer_filter]] if opts.scorer_filter else list(SCORERS)
        )
        uses_separate = (not opts.single_chat) or bool(opts.scorer_filter)

        if opts.fleet == "colab":
            require_colab = stages_include_score or stages_include_improve
            require_agy = False
        else:
            require_colab = (
                stages_include_score
                and uses_separate
                and any(s.provider != "agy" for s in target_scorers_pf)
            )
            require_agy = stages_include_improve or (
                stages_include_score
                and ((not uses_separate) or any(s.provider == "agy" for s in target_scorers_pf))
            )

        if active_session is not None and require_colab and resolved_active_ep is None:
            raise RuntimeError(
                "No active Colab model endpoint is connected in this session. "
                "Select/boot a model first before launching an in-session AFK RSI run."
            )

        logger.info(
            f"Starting platodoom rsi run '{run_id}' (fleet={opts.fleet}, model={opts.model}, "
            f"gpu={opts.gpu or 'auto'}, stage={opts.stage}, mode={opts.mode}, "
            f"dry_run={opts.dry_run}, no_watermark={opts.no_watermark}, wait_for_quota={opts.wait_for_quota}, "
            f"attached_active_session={bool(resolved_active_ep)})"
        )

        pf_report = run_preflight(
            fleet=opts.fleet,
            model=opts.model,
            gpu_tier=opts.gpu,
            full_remote_check=full_remote_check,
            require_colab=require_colab,
            require_agy=require_agy,
            warm_only=opts.warm_only,
            standalone=True,
            paths=eff_paths,
            repos=eff_repos,
            env=eff_env,
            active_endpoint=resolved_active_ep,
        )

        run_dir = eff_paths.runs_dir / run_id
        manifest_path = run_dir / "manifest.json"
        score_index_path = run_dir / "score-index.json"

        if require_colab:
            endpoint_mgr = ColabEndpointManager(
                model_alias=pf_report["model"] or opts.model,
                gpu_tier=pf_report["gpu_tier"] or opts.gpu,
                workspace_dir=eff_paths.rsi_home,
                logger=logger,
                active_session=active_session,
                attached_endpoint=resolved_active_ep,
                env=eff_env,
                auto_provision=not opts.warm_only,
                model_explicit=opts.model_explicit,
            )

        manifest: Optional[Dict[str, Any]] = None
        if stages_include_extract:
            existing_manifest = read_json_safe(manifest_path) if explicit_run_id else None
            if isinstance(existing_manifest, dict) and opts.stage == "all" and not opts.force_rescore:
                sess_len = len(existing_manifest.get("sessions") or [])
                logger.info(f"Resuming existing manifest for run '{run_id}' ({sess_len} sessions)")
                manifest = existing_manifest
            else:
                manifest = run_extract_stage(
                    run_id=run_id,
                    mode=opts.mode,
                    since=opts.since,
                    limit=opts.limit,
                    session_filter=opts.session_filter,
                    force_rescore=opts.force_rescore,
                    no_watermark=opts.no_watermark,
                    logger=logger,
                    cancel_event=cancel_event,
                    paths=eff_paths,
                    sources=opts.sources,
                    include_recent=opts.include_recent,
                    scan_roots=opts.scan_roots,
                    env=eff_env,
                )

        score_index: Optional[Dict[str, Any]] = None
        if stages_include_score:
            if manifest is None:
                loaded_manifest = read_json_safe(manifest_path)
                if not isinstance(loaded_manifest, dict):
                    raise FileNotFoundError(f"Cannot run --stage score: missing manifest at {manifest_path}")
                manifest = loaded_manifest
            score_index = run_score_stage(
                opts,
                manifest,
                endpoint_mgr,
                logger,
                cancel_event,
                deadline_epoch,
                paths=eff_paths,
                env=eff_env,
            )

        if stages_include_improve:
            step2_quota_paused = score_index.get("quota_paused") if isinstance(score_index, dict) else None
            step2_endpoint_paused = score_index.get("endpoint_paused") if isinstance(score_index, dict) else None
            if opts.stage == "all" and (step2_quota_paused or step2_endpoint_paused):
                pause_obj = step2_quota_paused or step2_endpoint_paused or {}
                reason_lbl = "quota" if step2_quota_paused else "Colab endpoint drop"
                resume_cmd = pause_obj.get("resume_command") or f"platodoom rsi run --run-id {run_id} --stage score"
                improve_cmd = f"platodoom rsi run --run-id {run_id} --stage improve" + (
                    " --dry-run" if opts.dry_run else ""
                )
                logger.warn(
                    f"Pausing before Step 3 [improve] because Step 2 stopped early on {reason_lbl} "
                    f"({pause_obj.get('remaining_tasks', '?')} task(s) remaining). Resume scoring with:\n"
                    f"  {resume_cmd}\nOr run Step 3 now on partial scores with:\n  {improve_cmd}"
                )
            else:
                if score_index is None:
                    loaded_idx = read_json_safe(score_index_path)
                    if not isinstance(loaded_idx, dict):
                        raise FileNotFoundError(
                            f"Cannot run --stage improve: missing score-index at {score_index_path}"
                        )
                    score_index = loaded_idx
                run_improve_stage(
                    opts,
                    score_index,
                    endpoint_mgr,
                    logger,
                    cancel_event,
                    deadline_epoch,
                    paths=eff_paths,
                    repos=eff_repos,
                    standalone=True,
                )

        if isinstance(score_index, dict):
            prior_idx = find_prior_watermarked_score_index(run_id, paths=eff_paths)
            _emit_out(f"\n{format_run_delta_summary(score_index, prior_idx)}")

        logger.info(f"RSI run '{run_id}' completed cleanly.")
        if output_fn is not None:
            _emit_out(f"[platodoom rsi] Run '{run_id}' completed cleanly.")
        return 0
    except Exception as exc:
        logger.error(f"RSI run '{run_id}' failed: {exc}")
        if output_fn is not None:
            _emit_err(f"[platodoom rsi] Run '{run_id}' failed: {exc}")
        return 1
    finally:
        if deadline_timer is not None:
            deadline_timer.cancel()
        if installed_signals:
            try:
                signal.signal(signal.SIGINT, prev_sigint)
                signal.signal(signal.SIGTERM, prev_sigterm)
            except (ValueError, OSError):
                pass
        if endpoint_mgr is not None:
            endpoint_mgr.release()
        try:
            flush_watermark_queue()
        except Exception:
            pass
        try:
            logger.close()
        except Exception:
            pass
