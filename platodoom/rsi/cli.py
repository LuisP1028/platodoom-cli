"""CLI parser and end-to-end stage orchestrator for `platodoom rsi`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import signal
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from platodoom.rsi.config import (
    SCORER_BY_NAME,
    SCORERS,
    RsiPaths,
    RsiRepos,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.extract import run_extract_stage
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

VALID_SUBCOMMANDS = frozenset({"preflight", "run", "status", "trend"})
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
    model: str = "qwen4-35b-official"
    gpu: Optional[str] = None
    single_chat: bool = False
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


def get_cli_help_text() -> str:
    return "\n".join(
        [
            "Usage: platodoom rsi <subcommand> [options]",
            "",
            "Subcommands:",
            "  preflight   Verify Qwen4 GPU compatibility, Colab auth, omp/bun/agy/gh binaries, git repos, and prompt assets (0 LLM, 0 GPU boot)",
            "  run         Execute RSI outer-loop stages (extract -> score -> improve)",
            "  status      Show watermark counts, active harness SHAs, and latest run summary (<1s)",
            "  trend       Render multi-run per-scorer pass-rate & mean-score trend table (<1s)",
            "",
            "Options:",
            "  --fleet <colab|colab-agy>     Inference fleet (default: colab — $0 API / 0% agy quota)",
            "  --model <alias>               Colab Qwen4 model alias (default: qwen4-35b-official)",
            "  --gpu <tier>                  Colab GPU tier override (H100, G4, A100-80GB; default: model preferred)",
            "  --mode <seed|weekly>          Extraction mode (default: weekly)",
            "  --since <date|iso>            Override extraction lower-bound timestamp (e.g. 2026-11-09)",
            "  --limit <n>                   Max sessions to select (default: unlimited weekly, 75 seed; 0 = unlimited)",
            "  --stage <extract|score|improve|all>  Stage(s) to run (default: all)",
            "  --run-id <id>                 Target/resume an explicit run ID",
            "  --single-chat                 Run 1 chat/session instead of default separate scorers",
            "  --separate-scorers            Explicitly run separate per-scorer chats (default)",
            "  --concurrency <n>             Remote Colab omp worker count (default: 6 on G4, 4 on H100, 2 on A100-80GB)",
            "  --agy-concurrency <n>         Local agy worker count in colab-agy (default: 1 for 8 GiB RAM host)",
            "  --dry-run                     Skip git push & gh pr create; write dry-run-prs/ locally",
            "  --no-watermark                Do not advance scored_ids/last_run_at (calibration mode)",
            "  --wait-for-quota              Sleep until agy quota reset & auto-resume on 429",
            "  --force-rescore               Ignore watermark & existing score files to re-run pairs",
            "  --session <session_id>        Filter extraction/scoring to a single session_id",
            "  --scorer <scorer_name>        Filter Step 2 scoring to a single scorer",
            "  --timeout <duration>          Optional global wall-clock cap (default: none / unlimited)",
            "  --per-call-timeout <duration> Optional per-call cap (default: none / unlimited)",
            "  --include-calibration         Include --no-watermark calibration runs in `trend`",
            "  --last <n>                    Limit `trend` to the last N runs",
            "  --from <run_id>               Lower run_id bound for `trend`",
            "  --to <run_id>                 Upper run_id bound for `trend`",
            "  -h, --help                    Print this help text",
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
        raise ValueError("Missing subcommand (expected one of: preflight, run, status, trend)")
    if len(positionals) > 1:
        raise ValueError(f"Unexpected extra positional argument(s): {' '.join(positionals[1:])}")

    subcommand = positionals[0].strip().lower()
    if subcommand not in VALID_SUBCOMMANDS:
        raise ValueError(
            f"Unknown subcommand '{subcommand}' (expected one of: preflight, run, status, trend)"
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

    timeout_sec = parse_duration_sec(values["--timeout"]) if values.get("--timeout") else None
    per_call_timeout_sec = (
        parse_duration_sec(values["--per-call-timeout"]) if values.get("--per-call-timeout") else None
    )

    single_chat_raw = bool(values.get("--single-chat", False))
    separate_scorers_raw = bool(values.get("--separate-scorers", False))

    model_val = str(values.get("--model") or "qwen4-35b-official").strip()
    gpu_val = str(values["--gpu"]).strip() if values.get("--gpu") else None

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
        gpu=gpu_val,
        single_chat=single_chat_raw and not separate_scorers_raw,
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


def run_rsi_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    paths: Optional[RsiPaths] = None,
    repos: Optional[RsiRepos] = None,
) -> int:
    """Entry point for `platodoom rsi <preflight|run|status|trend>`."""
    raw_argv = list(argv) if argv is not None else list(sys.argv[1:])
    try:
        opts = parse_rsi_args(raw_argv)
    except ValueError as exc:
        sys.stderr.write(f"[platodoom rsi] Argument error: {exc}\n\n{get_cli_help_text()}\n")
        return 1

    if opts.help:
        sys.stdout.write(f"{get_cli_help_text()}\n")
        return 0

    eff_paths = paths if paths is not None else resolve_rsi_paths()
    eff_repos = repos if repos is not None else resolve_rsi_repos(paths=eff_paths)

    if opts.subcommand == "preflight":
        try:
            report = run_preflight(
                fleet=opts.fleet,
                model=opts.model,
                gpu_tier=opts.gpu,
                full_remote_check=not opts.dry_run,
                require_colab=True,
                require_agy=(opts.fleet == "colab-agy"),
                paths=eff_paths,
                repos=eff_repos,
            )
            sk_info = report["repos"]["agySkills"]
            mc_info = report["repos"]["myCastle"]
            sk_sha = str(sk_info.get("sha") or "")[:7] + ("*" if sk_info.get("dirty") else "")
            mc_sha = str(mc_info.get("sha") or "")[:7] + ("*" if mc_info.get("dirty") else "")
            colab_auth = report["colab_auth"]
            lines = [
                "=== platodoom rsi preflight OK ===",
                f"fleet:         {report['fleet']}",
                f"model:         {report['model']} ({report['precision']} on {report['gpu_tier']})",
                f"omp / bun:     {report['omp_version']} / {report['bun_version']}",
                f"agy version:   {report['agy_version'] or 'not required (colab fleet)'}",
                f"colab auth:    signed in (tunnel={colab_auth.get('tunnel_provider', 'ngrok')})",
                f"gh account:    {report['gh_user'] or 'not required (--dry-run)'}",
                f"agy-skills:    {sk_sha} ({eff_paths.skills_repo})",
                f"myCastle:      {mc_sha} ({eff_paths.mycastle_repo})",
                "",
            ]
            sys.stdout.write("\n".join(lines))
            return 0
        except Exception as exc:
            sys.stderr.write(f"{exc}\n")
            return 1

    if opts.subcommand == "status":
        try:
            out = run_status_command(paths=eff_paths)
            sys.stdout.write(out)
            return 0
        except Exception as exc:
            sys.stderr.write(f"[platodoom rsi status] Failed: {exc}\n")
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
            sys.stdout.write(out)
            return 0
        except Exception as exc:
            sys.stderr.write(f"[platodoom rsi trend] Failed: {exc}\n")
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

        logger.info(
            f"Starting platodoom rsi run '{run_id}' (fleet={opts.fleet}, model={opts.model}, "
            f"gpu={opts.gpu or 'auto'}, stage={opts.stage}, mode={opts.mode}, "
            f"dry_run={opts.dry_run}, no_watermark={opts.no_watermark}, wait_for_quota={opts.wait_for_quota})"
        )

        pf_report = run_preflight(
            fleet=opts.fleet,
            model=opts.model,
            gpu_tier=opts.gpu,
            full_remote_check=full_remote_check,
            require_colab=require_colab,
            require_agy=require_agy,
            paths=eff_paths,
            repos=eff_repos,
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
                agent_dir=run_dir / "internal-transcripts" / ".omp-agent",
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
                )

        if isinstance(score_index, dict):
            prior_idx = find_prior_watermarked_score_index(run_id, paths=eff_paths)
            sys.stdout.write(f"\n{format_run_delta_summary(score_index, prior_idx)}")

        logger.info(f"RSI run '{run_id}' completed cleanly.")
        return 0
    except Exception as exc:
        logger.error(f"RSI run '{run_id}' failed: {exc}")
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
