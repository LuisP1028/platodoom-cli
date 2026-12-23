"""Live error trigger scanner: rotation-safe server logs, ETag GitHub Actions, and live-URL probe hook."""

from __future__ import annotations

import datetime as _dt
import hashlib
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.git_gh import (
    get_failed_run_log,
    get_repo_pages_config,
    list_failed_workflow_runs,
)
from platodoom.rsi.fs_utils import write_atomic

DEFAULT_MAX_LOG_DELTA_BYTES = 2 * 1024 * 1024
LOG_READ_CHUNK_BYTES = 64 * 1024
PAGES_CACHE_TTL_MS = 6 * 3_600_000
MAX_SIGNALS_PER_LOG_FILE = 5
DEFAULT_LIVE_URL_PROBE_INTERVAL_SECONDS = 900

_ERROR_START_RE = re.compile(
    r"(?:\b(?:Uncaught|UnhandledPromiseRejection|UnhandledRejection|FATAL|PANIC|CRITICAL|"
    r"Traceback \(most recent call last\)|TypeError|ReferenceError|SyntaxError|RangeError|"
    r"URIError|EvalError|AssertionError|AggregateError|ECONNREFUSED|EADDRINUSE|ENOMEM|"
    r"SIGSEGV|SIGABRT)\b|\b[A-Za-z0-9_]+(?:Error|Exception):|\b(?:status|HTTP/[0-9.]+)\s+5\d\d\b|"
    r'"\s*5\d\d\s+\d+|\bERROR\b[:\]\s-])',
    re.IGNORECASE,
)
_STACK_FRAME_RE = re.compile(
    r'^\s*(?:at\s+\S+|File\s+"[^"]+",\s+line\s+\d+|Caused by:|Traceback\b|\.\.\.\s+\d+\s+more)'
)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_error_fingerprint(text: Any) -> str:
    """Deterministic 16-hex SHA-256 normalizing timestamps, UUIDs, hex pointers, PIDs, ports, and large ints."""
    s = str(text or "")
    s = re.sub(
        r"\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?",
        "<TS>",
        s,
    )
    s = re.sub(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
        "<UUID>",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\b0x[0-9a-f]+\b", "<HEX>", s, flags=re.IGNORECASE)
    s = re.sub(r"\bpid[=:\s]+\d+\b", "pid=<PID>", s, flags=re.IGNORECASE)
    s = re.sub(r":\d{4,5}\b", ":<PORT>", s)
    s = re.sub(r"\b\d{5,}\b", "<NUM>", s)
    s = re.sub(r"\s+", " ", s).strip()[:500]
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def _extract_deduplicated_log_errors(
    log_path: Path,
    read_start: int,
    read_end: int,
    skip_partial_first_line: bool,
) -> List[Dict[str, Any]]:
    clusters: Dict[str, Dict[str, Any]] = {}
    active_lines: List[str] = []
    trailing_stack = 0

    def _commit() -> None:
        nonlocal active_lines, trailing_stack
        if not active_lines:
            return
        sig_src = "\n".join(active_lines[:3])
        fp = normalize_error_fingerprint(sig_src)
        existing = clusters.get(fp)
        if existing is not None:
            existing["count"] += 1
        else:
            clusters[fp] = {
                "fingerprint": fp,
                "headline": active_lines[0][:220],
                "excerpt": "\n".join(active_lines)[:2000],
                "count": 1,
            }
        active_lines = []
        trailing_stack = 0

    def _process_line(raw_line: str) -> None:
        nonlocal active_lines, trailing_stack
        line = raw_line.rstrip("\r")
        if not line.strip():
            _commit()
            return
        if active_lines:
            if _STACK_FRAME_RE.match(line) and trailing_stack < 8:
                active_lines.append(line[:400])
                trailing_stack += 1
                return
            _commit()
        if _ERROR_START_RE.search(line):
            active_lines = [line[:400]]
            trailing_stack = 0

    with open(log_path, "rb") as fh:
        fh.seek(read_start)
        pos = read_start
        leftover = ""
        skipping_first = bool(skip_partial_first_line)

        while pos < read_end:
            to_read = min(LOG_READ_CHUNK_BYTES, read_end - pos)
            chunk = fh.read(to_read)
            if not chunk:
                break
            pos += len(chunk)
            text = leftover + chunk.decode("utf-8", errors="replace")
            parts = text.split("\n")
            leftover = parts.pop() if parts else ""
            for seg in parts:
                if skipping_first:
                    skipping_first = False
                    continue
                _process_line(seg)
            if len(leftover) > 65_536:
                if not skipping_first:
                    _process_line(leftover[:4096])
                leftover = ""
                skipping_first = False

        if leftover and not skipping_first:
            _process_line(leftover)
        _commit()

    return sorted(clusters.values(), key=lambda c: (-int(c["count"]), str(c["fingerprint"])))


def scan_mac_server_logs(
    repo: Mapping[str, Any],
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Rotation-safe, 64 KiB chunked, `max_log_delta_bytes`-capped local server log scanner."""
    if not isinstance(repo, Mapping) or repo.get("mode") not in ("active", "maintenance"):
        return {"signals": [], "cursor_updates": []}

    runtime = repo.get("runtime") if isinstance(repo.get("runtime"), Mapping) else {}
    log_paths = [
        p.strip()
        for p in (runtime.get("server_log_paths") or ())
        if isinstance(p, str) and p.strip()
    ]
    if not log_paths:
        return {"signals": [], "cursor_updates": []}

    limits = settings.get("limits") if isinstance(settings.get("limits"), Mapping) else {}
    max_delta_raw = limits.get("max_log_delta_bytes")
    max_delta = (
        int(max_delta_raw)
        if isinstance(max_delta_raw, int) and not isinstance(max_delta_raw, bool) and max_delta_raw >= 65_536
        else DEFAULT_MAX_LOG_DELTA_BYTES
    )

    repo_id = str(repo.get("id") or "")
    cursors = state.get("log_cursors") if isinstance(state.get("log_cursors"), Mapping) else {}
    now = now_iso or _utc_now_iso()

    signals: List[Dict[str, Any]] = []
    cursor_updates: List[Dict[str, Any]] = []

    for raw_lp in log_paths:
        abs_p = Path(raw_lp).expanduser().resolve()
        try:
            st = abs_p.stat()
        except OSError:
            continue
        if not abs_p.is_file():
            continue

        prev = cursors.get(str(abs_p)) or cursors.get(raw_lp)
        prev_ino = prev.get("inode") if isinstance(prev, Mapping) else None
        prev_off = prev.get("byte_offset") if isinstance(prev, Mapping) else None
        rotated = bool(
            prev is not None
            and (
                not isinstance(prev_ino, int)
                or not isinstance(prev_off, int)
                or int(st.st_ino) != prev_ino
                or int(st.st_size) < prev_off
            )
        )
        eff_offset = 0 if (prev is None or rotated) else int(prev_off)
        delta = int(st.st_size) - eff_offset

        if delta <= 0:
            if rotated:
                cursor_updates.append(
                    {"path": str(abs_p), "inode": int(st.st_ino), "byte_offset": int(st.st_size)}
                )
            continue

        read_start = eff_offset
        truncated_bytes = 0
        if delta > max_delta:
            truncated_bytes = delta - max_delta
            read_start = int(st.st_size) - max_delta

        clusters = _extract_deduplicated_log_errors(
            abs_p,
            read_start,
            int(st.st_size),
            skip_partial_first_line=truncated_bytes > 0,
        )

        for cluster in clusters[:MAX_SIGNALS_PER_LOG_FILE]:
            signals.append(
                {
                    "signal_id": f"live-error:log:{repo_id}:{cluster['fingerprint']}",
                    "repo_id": repo_id,
                    "source_type": "live-error",
                    "priority_tier": 1,
                    "priority_subrank": 1,
                    "summary": f"Server log error ({repo_id}, x{cluster['count']}): {cluster['headline']}",
                    "raw_evidence_paths": [str(abs_p)],
                    "metadata": {
                        "error_source": "mac-server-log",
                        "log_path": str(abs_p),
                        "fingerprint": cluster["fingerprint"],
                        "occurrence_count": cluster["count"],
                        "sample_excerpt": cluster["excerpt"],
                        "truncated_backlog": truncated_bytes > 0,
                        "truncated_backlog_bytes": truncated_bytes,
                        "rotated": rotated,
                    },
                    "discovered_at": now,
                }
            )

        cursor_updates.append(
            {"path": str(abs_p), "inode": int(st.st_ino), "byte_offset": int(st.st_size)}
        )

    return {"signals": signals, "cursor_updates": cursor_updates}


def scan_github_actions_failures(
    repo: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_ms: Optional[float] = None,
    evidence_dir: Optional[Path | str] = None,
    gh_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Scans failed GitHub Actions workflow runs via conditional ETag + 6h Pages cache.

    Cleanly skips local-only repos (`github_slug is None`) with zero subprocess calls.
    """
    if not isinstance(repo, Mapping) or repo.get("mode") not in ("active", "maintenance"):
        return {
            "signals": [],
            "etag_updates": {},
            "handled_run_ids": [],
            "pages_cache_update": None,
        }
    github_slug = repo.get("github_slug")
    if not isinstance(github_slug, str) or not github_slug.strip():
        return {
            "signals": [],
            "etag_updates": {},
            "handled_run_ids": [],
            "pages_cache_update": None,
        }

    repo_id = str(repo.get("id") or "")
    endpoint = f"repos/{github_slug}/actions/runs?status=failure&per_page=10"
    prev_etag = (state.get("etag_by_endpoint") or {}).get(endpoint)
    handled = set((state.get("handled_workflow_run_ids_by_repo") or {}).get(repo_id) or [])
    cur_ms = float(now_ms) if now_ms is not None else time.time() * 1000.0
    now_iso = _utc_now_iso()

    resp = list_failed_workflow_runs(github_slug, etag=prev_etag, per_page=10, gh_bin=gh_bin)
    etag_updates: Dict[str, Optional[str]] = {}
    if resp.get("etag"):
        etag_updates[endpoint] = resp["etag"]

    signals: List[Dict[str, Any]] = []
    new_run_ids: List[str] = []
    if not resp.get("not_modified"):
        for run in resp.get("runs") or ():
            if not isinstance(run, Mapping) or run.get("id") is None:
                continue
            rid = str(run["id"])
            if rid in handled:
                continue
            new_run_ids.append(rid)
            ev_paths: List[str] = []
            log_excerpt = ""
            if evidence_dir:
                try:
                    log_excerpt = get_failed_run_log(github_slug, rid, gh_bin=gh_bin)
                    if log_excerpt:
                        ev_file = Path(evidence_dir) / f"gha-{repo_id}-{rid}.log"
                        write_atomic(ev_file, log_excerpt, mode=0o600)
                        ev_paths.append(str(ev_file))
                except Exception:
                    pass
            signals.append(
                {
                    "signal_id": f"live-error:gha:{repo_id}:{rid}",
                    "repo_id": repo_id,
                    "source_type": "live-error",
                    "priority_tier": 1,
                    "priority_subrank": 1,
                    "summary": f"CI failure ({repo_id}): {run.get('name') or 'workflow'} #{run.get('run_number') or rid}",
                    "raw_evidence_paths": ev_paths,
                    "metadata": {
                        "error_source": "github-actions",
                        "workflow_run_id": rid,
                        "workflow_name": run.get("name"),
                        "head_branch": run.get("head_branch"),
                        "head_sha": run.get("head_sha"),
                        "html_url": run.get("html_url"),
                        "log_excerpt": log_excerpt[:1500] if log_excerpt else None,
                    },
                    "discovered_at": now_iso,
                }
            )

    pages_cache_update: Optional[Dict[str, Any]] = None
    prev_pages = (state.get("pages_cache_by_repo") or {}).get(repo_id)
    prev_checked_ms = prev_pages.get("checked_at_ms") if isinstance(prev_pages, Mapping) else None
    if not isinstance(prev_checked_ms, (int, float)) or (cur_ms - float(prev_checked_ms)) >= PAGES_CACHE_TTL_MS:
        pages_cfg = get_repo_pages_config(github_slug, gh_bin=gh_bin)
        pages_cache_update = {
            "checked_at_ms": cur_ms,
            "html_url": pages_cfg.get("html_url") if isinstance(pages_cfg, Mapping) else None,
            "status": pages_cfg.get("status") if isinstance(pages_cfg, Mapping) else None,
        }

    return {
        "signals": signals,
        "etag_updates": etag_updates,
        "handled_run_ids": new_run_ids,
        "pages_cache_update": pages_cache_update,
    }


def scan_live_urls_with_shared_browser(
    repos: Sequence[Mapping[str, Any]],
    state: Mapping[str, Any],
    settings: Mapping[str, Any],
    *,
    now_ms: Optional[float] = None,
    force_probe_repo_ids: Sequence[str] = (),
    live_url_probe_fn: Optional[Callable[..., Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Cadence-gated live-URL probe delegating browser inspection to Part 2's `live_url_probe_fn`."""
    if live_url_probe_fn is None:
        return {
            "signals": [],
            "probed_repo_timestamps": {},
            "flake_records": [],
            "unconfigured": True,
        }

    sched = settings.get("scheduling") if isinstance(settings.get("scheduling"), Mapping) else {}
    interval_sec = float(
        sched.get("live_url_probe_interval_seconds") or DEFAULT_LIVE_URL_PROBE_INTERVAL_SECONDS
    )
    interval_ms = max(1.0, interval_sec) * 1000.0
    cur_ms = float(now_ms) if now_ms is not None else time.time() * 1000.0
    forced = set(force_probe_repo_ids or ())
    last_probes = (
        state.get("last_live_url_probe_by_repo")
        if isinstance(state.get("last_live_url_probe_by_repo"), Mapping)
        else {}
    )

    due_repos: List[Mapping[str, Any]] = []
    for repo in repos or ():
        if not isinstance(repo, Mapping) or repo.get("mode") not in ("active", "maintenance"):
            continue
        runtime = repo.get("runtime") if isinstance(repo.get("runtime"), Mapping) else {}
        live_urls = runtime.get("live_urls") or []
        if not live_urls:
            continue
        repo_id = str(repo.get("id") or "")
        last_ts = last_probes.get(repo_id)
        if repo_id in forced or not isinstance(last_ts, (int, float)) or (cur_ms - float(last_ts)) >= interval_ms:
            due_repos.append(repo)

    if not due_repos:
        return {
            "signals": [],
            "probed_repo_timestamps": {},
            "flake_records": [],
            "unconfigured": False,
        }

    res = live_url_probe_fn(due_repos, state=state, settings=settings, now_ms=cur_ms)
    return {
        "signals": list(res.get("signals") or []),
        "probed_repo_timestamps": dict(
            res.get("probed_repo_timestamps") or {str(r["id"]): cur_ms for r in due_repos}
        ),
        "flake_records": list(res.get("flake_records") or []),
        "unconfigured": False,
    }
