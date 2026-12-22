"""< 1.0s local status and trend reporting for `platodoom rsi`.

Reads ONLY `state/watermark.json` and `runs/*/score-index.json` via `os.scandir()`
(bypassing `manifest.json`, `scores/`, `diffs/`, `qwen-logs/`, and `internal-transcripts/`).
`status` runs two parallel read-only git checks; `trend` runs zero git calls.
"""

from __future__ import annotations

import math
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import SCORERS, RsiPaths, resolve_rsi_paths
from .fs_utils import file_exists, read_json_safe
from .state import load_resume_queue, load_unreviewed_failures, load_watermark, read_afk_status


def _short_sha(sha: Any, dirty: Any) -> str:
    if not isinstance(sha, str) or not sha:
        return "unknown"
    return f"{sha[:7]}{'*' if dirty else ''}"


def _is_valid_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and not math.isnan(float(val))


def _fmt_pct(rate: Any) -> str:
    if not _is_valid_num(rate):
        return "   N/A"
    return f"{float(rate) * 100:.1f}%".rjust(6, " ")


def _fmt_score(score: Any) -> str:
    if not _is_valid_num(score):
        return "  N/A"
    return f"{float(score):.3f}".rjust(5, " ")


def _fmt_signed_pct_delta(curr: Any, prev: Any) -> str:
    if not _is_valid_num(curr) or not _is_valid_num(prev):
        return "   n/a"
    diff = (float(curr) - float(prev)) * 100.0
    sign = "+" if diff > 0 else ""
    return f"{sign}{diff:.1f}%".rjust(6, " ")


def _fmt_signed_score_delta(curr: Any, prev: Any) -> str:
    if not _is_valid_num(curr) or not _is_valid_num(prev):
        return "   n/a"
    diff = float(curr) - float(prev)
    sign = "+" if diff > 0 else ""
    return f"{sign}{diff:.3f}".rjust(6, " ")


def _get_harness_versions_for_status(paths: RsiPaths) -> Dict[str, Any]:
    """Reads live SHAs via `git_gh.get_harness_versions` (or read-only fallback), degrading gracefully."""
    fallback = {
        "agy_skills_sha": "unavailable",
        "agy_skills_dirty": False,
        "mycastle_sha": "unavailable",
        "mycastle_dirty": False,
    }
    try:
        from . import git_gh  # type: ignore[attr-defined]

        try:
            return git_gh.get_harness_versions(paths=paths)
        except Exception:
            return fallback
    except ImportError:
        def _probe_repo(repo_path: Path) -> tuple[str, bool]:
            try:
                head = subprocess.run(
                    ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if head.returncode != 0:
                    return ("unavailable", False)
                st = subprocess.run(
                    ["git", "-C", str(repo_path), "status", "--porcelain"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if st.returncode != 0:
                    return (head.stdout.strip() or "unavailable", False)
                return (head.stdout.strip() or "unavailable", bool(st.stdout.strip()))
            except OSError:
                return ("unavailable", False)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_skills = pool.submit(_probe_repo, paths.skills_repo)
            f_castle = pool.submit(_probe_repo, paths.mycastle_repo)
            skills_sha, skills_dirty = f_skills.result()
            castle_sha, castle_dirty = f_castle.result()
        return {
            "agy_skills_sha": skills_sha,
            "agy_skills_dirty": skills_dirty,
            "mycastle_sha": castle_sha,
            "mycastle_dirty": castle_dirty,
        }


def load_all_run_score_indices(
    include_calibration: bool = True,
    paths: Optional[RsiPaths] = None,
) -> List[Dict[str, Any]]:
    """Loads `score-index.json` across `runs/*/` sorted chronologically by `(created_at|scored_at, run_id)`."""
    resolved = paths or resolve_rsi_paths()
    if not file_exists(resolved.runs_dir):
        return []

    try:
        with os.scandir(resolved.runs_dir) as it:
            run_dirs = [Path(ent.path) for ent in it if ent.is_dir(follow_symlinks=True)]
    except OSError:
        return []

    def _read_one(run_dir: Path) -> Optional[Dict[str, Any]]:
        index_path = run_dir / "score-index.json"
        try:
            idx = read_json_safe(index_path)
        except (ValueError, OSError):
            return None
        return idx if isinstance(idx, dict) else None

    if not run_dirs:
        return []

    with ThreadPoolExecutor(max_workers=min(8, len(run_dirs))) as pool:
        loaded = list(pool.map(_read_one, run_dirs))

    filtered: List[Dict[str, Any]] = []
    for idx in loaded:
        if idx is None:
            continue
        if not include_calibration and idx.get("no_watermark") is True:
            continue
        filtered.append(idx)

    filtered.sort(
        key=lambda idx: (
            str(idx.get("created_at") or idx.get("scored_at") or ""),
            str(idx.get("run_id") or ""),
        )
    )
    return filtered


def find_prior_watermarked_score_index(
    exclude_run_id: str,
    paths: Optional[RsiPaths] = None,
) -> Optional[Dict[str, Any]]:
    """Returns the most recent watermarked `score-index.json` excluding `exclude_run_id`."""
    all_runs = load_all_run_score_indices(include_calibration=False, paths=paths)
    filtered = [idx for idx in all_runs if idx.get("run_id") != exclude_run_id]
    return filtered[-1] if filtered else None


def format_run_delta_summary(
    current_score_index: Optional[Dict[str, Any]],
    prior_score_index: Optional[Dict[str, Any]] = None,
) -> str:
    """Formats the 10-scorer summary table with signed pass-rate and mean-score deltas."""
    if not isinstance(current_score_index, dict):
        return "No score-index available."

    lines: List[str] = []
    hv = current_score_index.get("harness_versions") or {}
    cal_note = ", calibration/no-watermark" if current_score_index.get("no_watermark") else ""
    lines.append(
        f"=== RSI Run Summary: {current_score_index.get('run_id')} "
        f"(mode={current_score_index.get('mode') or 'weekly'}, "
        f"sessions={current_score_index.get('session_count') if current_score_index.get('session_count') is not None else 0}"
        f"{cal_note}) ==="
    )
    lines.append(
        f"Harness SHAs: agy-skills={_short_sha(hv.get('agy_skills_sha'), hv.get('agy_skills_dirty'))} | "
        f"myCastle={_short_sha(hv.get('mycastle_sha'), hv.get('mycastle_dirty'))}"
    )
    if prior_score_index:
        lines.append(f"Compared Against Prior Run: {prior_score_index.get('run_id')}")
    lines.append("")

    header = (
        "Scorer                             | Appl | Pass | Fail |  N/A |  Err | PassRate |  Mean | dPass  | dMean "
    )
    lines.append(header)
    lines.append("-" * len(header))

    curr_summary = current_score_index.get("scorer_summary") or {}
    prev_summary = (prior_score_index.get("scorer_summary") if prior_score_index else None) or {}
    default_s = {
        "applicable_count": 0,
        "pass_count": 0,
        "fail_count": 0,
        "na_count": 0,
        "error_count": 0,
        "pass_rate": None,
        "mean_score": None,
    }

    for spec in SCORERS:
        s = curr_summary.get(spec.name) or default_s
        p = prev_summary.get(spec.name)
        row = " | ".join(
            [
                spec.name.ljust(34, " "),
                str(s.get("applicable_count") if s.get("applicable_count") is not None else 0).rjust(4, " "),
                str(s.get("pass_count") if s.get("pass_count") is not None else 0).rjust(4, " "),
                str(s.get("fail_count") if s.get("fail_count") is not None else 0).rjust(4, " "),
                str(s.get("na_count") if s.get("na_count") is not None else 0).rjust(4, " "),
                str(s.get("error_count") if s.get("error_count") is not None else 0).rjust(4, " "),
                f"{_fmt_pct(s.get('pass_rate'))}  ",
                _fmt_score(s.get("mean_score")),
                _fmt_signed_pct_delta(s.get("pass_rate"), p.get("pass_rate")) if p else "   n/a",
                _fmt_signed_score_delta(s.get("mean_score"), p.get("mean_score")) if p else "   n/a",
            ]
        )
        lines.append(row)

    return "\n".join(lines) + "\n"


def run_status_command(paths: Optional[RsiPaths] = None) -> str:
    """Produces the `< 1.0s` local standalone RSI pipeline status report."""
    resolved = paths or resolve_rsi_paths()
    with ThreadPoolExecutor(max_workers=5) as pool:
        wm_fut = pool.submit(load_watermark, resolved)
        hv_fut = pool.submit(_get_harness_versions_for_status, resolved)
        runs_fut = pool.submit(load_all_run_score_indices, True, resolved)
        uf_fut = pool.submit(load_unreviewed_failures, resolved)
        rq_fut = pool.submit(load_resume_queue, resolved)
        wm = wm_fut.result()["raw"]
        harness = hv_fut.result()
        all_runs = runs_fut.result()
        unreviewed = uf_fut.result()
        resume_q = rq_fut.result()
    afk_stat = read_afk_status(resolved)
    afk_label = (
        f"{afk_stat.get('state', 'unknown')} (cycles={afk_stat.get('cycles', 0)}, pid={afk_stat.get('pid', '?')})"
        if isinstance(afk_stat, dict)
        else "idle / not started"
    )

    lines: List[str] = [
        "=== RSI Pipeline Status ===",
        f"Data Store:          {resolved.rsi_home}",
        f"Watermark Scored:    {len(wm['scored_ids'])} session(s)",
        f"RSI Internal IDs:    {len(wm['rsi_internal_ids'])} excluded self-session(s)",
        f"Last Watermark Run:  {wm.get('last_run_id') or 'none'} ({wm.get('last_run_at') or 'never'})",
        f"Unreviewed Failures: {len(unreviewed.get('entries') or ())} FAIL entry/entries",
        f"Resume Queue:        {len(resume_q.get('items') or ())} parked session(s)",
        f"AFK Loop Status:     {afk_label}",
        f"platodoom-cli SHA:   {_short_sha(harness.get('platodoom_cli_sha'), harness.get('platodoom_cli_dirty'))}",
        f"Skills Dir:          {resolved.platodoom_skills_dir}",
        f"Live agy-skills SHA: {_short_sha(harness.get('agy_skills_sha'), harness.get('agy_skills_dirty'))} ({resolved.skills_repo})",
        f"Live myCastle SHA:   {_short_sha(harness.get('mycastle_sha'), harness.get('mycastle_dirty'))} ({resolved.mycastle_repo})",
    ]

    if not all_runs:
        lines.append("")
        lines.append(f"Latest Scored Run:   none found under {resolved.runs_dir}/")
        return "\n".join(lines) + "\n"

    latest = all_runs[-1]
    prior: Optional[Dict[str, Any]] = None
    if len(all_runs) >= 2:
        for cand in reversed(all_runs[:-1]):
            if not cand.get("no_watermark"):
                prior = cand
                break
        if prior is None:
            prior = all_runs[-2]

    lines.append("")
    lines.append(format_run_delta_summary(latest, prior).rstrip())
    return "\n".join(lines) + "\n"


def run_trend_command(
    last: Optional[int] = None,
    from_run: Optional[str] = None,
    to_run: Optional[str] = None,
    include_calibration: bool = False,
    paths: Optional[RsiPaths] = None,
) -> str:
    """Produces the `< 1.0s` chronological trend matrix across scored runs (zero git calls)."""
    runs = load_all_run_score_indices(include_calibration=bool(include_calibration), paths=paths)

    if from_run:
        from_idx = next((i for i, r in enumerate(runs) if r.get("run_id") == from_run), -1)
        if from_idx != -1:
            runs = runs[from_idx:]
        else:
            runs = [r for r in runs if str(r.get("run_id") or "") >= str(from_run)]

    if to_run:
        to_idx = next((i for i, r in enumerate(runs) if r.get("run_id") == to_run), -1)
        if to_idx != -1:
            runs = runs[: to_idx + 1]
        else:
            runs = [r for r in runs if str(r.get("run_id") or "") <= str(to_run)]

    if isinstance(last, int) and not isinstance(last, bool) and last > 0 and len(runs) > last:
        runs = runs[-last:]

    resolved = paths or resolve_rsi_paths()
    if not runs:
        return f"=== RSI Score Trend ===\nNo matching scored runs found under {resolved.runs_dir}/.\n"

    cal_label = ", including calibration" if include_calibration else ""
    plural = "" if len(runs) == 1 else "s"
    lines: List[str] = [
        f"=== RSI Score Trend ({len(runs)} run{plural}{cal_label}) ===",
        "Run ID                    | Date       | Mode   | Sess | agy-skills | myCastle",
        "-" * 82,
    ]

    for r in runs:
        date_str = str(r.get("created_at") or r.get("scored_at") or "")[:10] or "unknown   "
        hv = r.get("harness_versions") or {}
        sess_count = r.get("session_count") if r.get("session_count") is not None else 0
        lines.append(
            f"{str(r.get('run_id') or '').ljust(25, ' ')} | "
            f"{date_str.ljust(10, ' ')} | "
            f"{str(r.get('mode') or 'weekly').ljust(6, ' ')} | "
            f"{str(sess_count).rjust(4, ' ')} | "
            f"{_short_sha(hv.get('agy_skills_sha'), hv.get('agy_skills_dirty')).ljust(10, ' ')} | "
            f"{_short_sha(hv.get('mycastle_sha'), hv.get('mycastle_dirty'))}"
        )

    lines.append("")
    baseline = runs[0]
    latest = runs[-1]
    run_cols = [str(r.get("run_id") or "")[:15].rjust(15, " ") for r in runs]
    header_parts = ["Scorer".ljust(34, " "), *run_cols]
    if len(runs) >= 2:
        header_parts.append("Delta (Pass / Mean)")
    matrix_header = " | ".join(header_parts)
    lines.append(matrix_header)
    lines.append("-" * len(matrix_header))

    for spec in SCORERS:
        cells: List[str] = []
        for r in runs:
            s = (r.get("scorer_summary") or {}).get(spec.name)
            if not isinstance(s, dict) or not _is_valid_num(s.get("pass_rate")):
                cells.append("    N/A /   N/A")
            else:
                cells.append(f"{_fmt_pct(s.get('pass_rate'))}/{_fmt_score(s.get('mean_score'))}".rjust(15, " "))

        row_parts = [spec.name.ljust(34, " "), *cells]
        if len(runs) >= 2:
            b_sum = (baseline.get("scorer_summary") or {}).get(spec.name) or {}
            l_sum = (latest.get("scorer_summary") or {}).get(spec.name) or {}
            d_pass = _fmt_signed_pct_delta(l_sum.get("pass_rate"), b_sum.get("pass_rate"))
            d_mean = _fmt_signed_score_delta(l_sum.get("mean_score"), b_sum.get("mean_score"))
            row_parts.append(f"{d_pass} / {d_mean}".ljust(19, " "))
        lines.append(" | ".join(row_parts))

    return "\n".join(lines) + "\n"
