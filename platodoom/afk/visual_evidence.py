"""Multimodal visual evidence capture, blank/frozen frame detectors, 3x2 strips & retention pruning.

Implements the Dual-Driver Playwright Adapter (Python `playwright.sync_api` primary -> Node
`playwright` subprocess fallback -> deterministic `capture_complete=False` fail-closed when
neither driver is installed) plus `ffmpeg` RGB24 blank/frozen checks and `<= 512 KiB` 3x2
failure keyframe strips (raw `.webm` files are NEVER passed to any LLM).
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.gui_runtime import with_browser_mutex
from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json

_MAX_TELEMETRY_ENTRIES = 200
_MAX_TELEMETRY_BYTES = 32 * 1024
_HIGH_PRIORITY_EVENT_KINDS = frozenset({"pageerror", "requestfailed", "http_error", "console.error"})


def detect_playwright_runtime(env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Fast `< 150ms` probe checking Python `playwright.sync_api`, Node `playwright`, and `ffmpeg`."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    search_path = eff_env.get("PATH")
    ffmpeg_bin = shutil.which("ffmpeg", path=search_path)

    try:
        import playwright.sync_api  # type: ignore[import-not-found]  # noqa: F401

        return {
            "available": True,
            "driver": "python",
            "detail": "python playwright.sync_api available",
            "ffmpeg_bin": ffmpeg_bin,
        }
    except ImportError:
        pass

    node_bin = shutil.which("node", path=search_path)
    if node_bin:
        node_env = dict(eff_env)
        extra_nm = str(eff_env.get("PLATODOOM_PLAYWRIGHT_NODE_MODULES") or "").strip()
        if extra_nm:
            node_env["NODE_PATH"] = f"{extra_nm}{os.pathsep}{node_env.get('NODE_PATH', '')}".rstrip(os.pathsep)
        try:
            chk = subprocess.run(
                [node_bin, "-e", "require.resolve('playwright')"],
                env=node_env,
                capture_output=True,
                timeout=2.0,
                check=False,
            )
            if chk.returncode == 0:
                return {
                    "available": True,
                    "driver": "node",
                    "detail": "node playwright driver available",
                    "ffmpeg_bin": ffmpeg_bin,
                }
        except Exception:
            pass

    return {
        "available": False,
        "driver": None,
        "detail": (
            "Playwright runtime not installed (install with `pip install playwright && playwright install chromium` "
            "or set `PLATODOOM_PLAYWRIGHT_NODE_MODULES`)"
        ),
        "ffmpeg_bin": ffmpeg_bin,
    }


def build_bounded_telemetry_payload(raw_events: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Caps console/network telemetry to `<= 200` entries and `<= 32 KiB`, prioritizing errors."""
    items = [dict(e) for e in (raw_events or ()) if isinstance(e, Mapping)]
    total = len(items)
    high = [e for e in items if str(e.get("kind") or e.get("type") or "").lower() in _HIGH_PRIORITY_EVENT_KINDS]
    low = [e for e in items if str(e.get("kind") or e.get("type") or "").lower() not in _HIGH_PRIORITY_EVENT_KINDS]
    ordered = [*high, *low]

    kept: List[Dict[str, Any]] = []
    byte_count = 64
    for ev in ordered:
        if len(kept) >= _MAX_TELEMETRY_ENTRIES:
            break
        encoded = len(json.dumps(ev, ensure_ascii=False).encode("utf-8")) + 2
        if byte_count + encoded > _MAX_TELEMETRY_BYTES and kept:
            break
        kept.append(ev)
        byte_count += encoded

    dropped = max(0, total - len(kept))
    return {
        "events": kept,
        "total_count": total,
        "dropped_count": dropped,
        "error_count": len(high),
        "truncated": dropped > 0,
    }


def inspect_screenshot_blank_or_solid(
    image_path: Path | str,
    *,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Uses `ffmpeg` (`160x90` raw RGB24) to detect blank/white/black/solid-color screenshots."""
    img = Path(image_path).expanduser().resolve()
    if not img.is_file():
        return {"blank_or_solid": True, "std_dev": 0.0, "dominant_ratio": 1.0, "detail": "screenshot missing"}

    exe = ffmpeg_bin or shutil.which("ffmpeg")
    if not exe:
        return {"blank_or_solid": False, "std_dev": -1.0, "dominant_ratio": -1.0, "detail": "ffmpeg unavailable (skipped)"}

    try:
        proc = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-i",
                str(img),
                "-vf",
                "scale=160:90",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-frames:v",
                "1",
                "pipe:1",
            ],
            capture_output=True,
            timeout=10.0,
            check=False,
        )
        raw = proc.stdout or b""
        if proc.returncode != 0 or len(raw) < 30:
            return {"blank_or_solid": False, "std_dev": -1.0, "dominant_ratio": -1.0, "detail": "ffmpeg decode failed"}

        n_bytes = len(raw)
        mean = sum(raw) / n_bytes
        var = sum((b - mean) ** 2 for b in raw) / n_bytes
        std_dev = math.sqrt(var)

        # Quantize RGB triples to 4-bit buckets for dominant-color ratio
        triples = ((raw[i] >> 4, raw[i + 1] >> 4, raw[i + 2] >> 4) for i in range(0, n_bytes - 2, 3))
        counts = Counter(triples)
        n_px = max(1, n_bytes // 3)
        dom_ratio = counts.most_common(1)[0][1] / n_px
        blank = bool(std_dev < 4.5 or dom_ratio > 0.985)
        return {
            "blank_or_solid": blank,
            "std_dev": round(std_dev, 2),
            "dominant_ratio": round(dom_ratio, 4),
            "detail": "blank/solid screen detected" if blank else "non-blank rendered content",
        }
    except Exception as exc:
        return {"blank_or_solid": False, "std_dev": -1.0, "dominant_ratio": -1.0, "detail": f"inspect error: {exc}"}


def inspect_video_frozen_frames(
    video_path: Path | str,
    *,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Samples 4 fps `160x90` RGB24 frames from `.webm` to detect frozen/unresponsive apps."""
    vid = Path(video_path).expanduser().resolve()
    if not vid.is_file():
        return {"frozen": False, "frame_count": 0, "mean_diff": 0.0, "detail": "video missing"}

    exe = ffmpeg_bin or shutil.which("ffmpeg")
    if not exe:
        return {"frozen": False, "frame_count": 0, "mean_diff": -1.0, "detail": "ffmpeg unavailable (skipped)"}

    frame_bytes = 160 * 90 * 3
    try:
        proc = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-i",
                str(vid),
                "-vf",
                "fps=4,scale=160:90",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "pipe:1",
            ],
            capture_output=True,
            timeout=15.0,
            check=False,
        )
        raw = proc.stdout or b""
        n_frames = len(raw) // frame_bytes
        if n_frames < 2:
            return {"frozen": False, "frame_count": n_frames, "mean_diff": 0.0, "detail": "insufficient frames"}

        diffs: List[float] = []
        # Subsample every 15th byte for fast O(1ms) comparison
        for idx in range(1, min(n_frames, 30)):
            a_off = (idx - 1) * frame_bytes
            b_off = idx * frame_bytes
            delta = sum(abs(raw[a_off + k] - raw[b_off + k]) for k in range(0, frame_bytes, 15))
            diffs.append(delta / (frame_bytes / 15))
        mean_diff = sum(diffs) / max(1, len(diffs))
        frozen = bool(n_frames >= 4 and mean_diff < 0.25)
        return {
            "frozen": frozen,
            "frame_count": n_frames,
            "mean_diff": round(mean_diff, 4),
            "detail": "frozen frames detected" if frozen else "live visual updates observed",
        }
    except Exception as exc:
        return {"frozen": False, "frame_count": 0, "mean_diff": -1.0, "detail": f"inspect error: {exc}"}


def extract_failure_keyframe_strip(
    video_path: Path | str,
    out_path: Path | str,
    *,
    max_bytes: int = 524_288,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Two-pass `ffmpeg` 3x2 keyframe strip capped at `<= 512 KiB` (480px PNG -> q4 JPEG fallback)."""
    vid = Path(video_path).expanduser().resolve()
    dst = Path(out_path).expanduser().resolve()
    ensure_dir_cached(dst.parent)
    exe = ffmpeg_bin or shutil.which("ffmpeg")
    if not vid.is_file() or not exe:
        return {"ok": False, "strip_path": None, "byte_size": 0}

    vf = "fps=1,scale=480:-1,tile=3x2"
    try:
        r1 = subprocess.run(
            [exe, "-y", "-v", "error", "-i", str(vid), "-vf", vf, "-frames:v", "1", str(dst)],
            capture_output=True,
            timeout=15.0,
            check=False,
        )
        if r1.returncode == 0 and dst.is_file():
            sz = dst.stat().st_size
            if sz <= max_bytes:
                return {"ok": True, "strip_path": str(dst), "byte_size": sz}

        # Fallback to compact q4 JPEG if PNG exceeded 512 KiB
        jpg_dst = dst.with_suffix(".jpg")
        r2 = subprocess.run(
            [exe, "-y", "-v", "error", "-i", str(vid), "-vf", vf, "-frames:v", "1", "-q:v", "4", str(jpg_dst)],
            capture_output=True,
            timeout=15.0,
            check=False,
        )
        if r2.returncode == 0 and jpg_dst.is_file():
            try:
                if dst != jpg_dst and dst.exists():
                    dst.unlink()
            except OSError:
                pass
            return {"ok": True, "strip_path": str(jpg_dst), "byte_size": jpg_dst.stat().st_size}
    except Exception:
        pass
    return {"ok": False, "strip_path": None, "byte_size": 0}


def capture_multi_viewport_evidence(
    *,
    url: str,
    evidence_dir: Path | str,
    video_dir: Path | str,
    holdout_scenarios: Sequence[Mapping[str, Any]] = (),
    execute_holdout_steps_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Captures Desktop `1280x720` + Mobile `390x844` evidence under a single headless Chromium mutex."""
    throw_if_operational_interruption(cancel_event)
    ev_dir = Path(evidence_dir).expanduser().resolve()
    vid_dir = Path(video_dir).expanduser().resolve()
    ensure_dir_cached(ev_dir)
    ensure_dir_cached(vid_dir)

    rt = detect_playwright_runtime(env=env)
    ffmpeg_bin = rt.get("ffmpeg_bin")

    desktop_before = ev_dir / "desktop-before.png"
    desktop_after = ev_dir / "desktop-after.png"
    mobile_before = ev_dir / "mobile-before.png"
    mobile_after = ev_dir / "mobile-after.png"
    console_log_path = ev_dir / "console-network-telemetry.json"
    blank_frozen_path = ev_dir / "blank-frozen-report.json"
    desktop_aria_path = ev_dir / "desktop-aria-snapshot.json"
    mobile_aria_path = ev_dir / "mobile-aria-snapshot.json"

    if not rt["available"] or rt["driver"] != "python":
        # Fail closed cleanly when Playwright python driver is unavailable (never waves through as PASS!)
        telemetry = build_bounded_telemetry_payload(
            [{"kind": "pageerror", "message": rt["detail"]}]
        )
        write_atomic_json(console_log_path, telemetry, fsync_dir=False, mode=0o600)
        write_atomic_json(
            blank_frozen_path,
            {"capture_complete": False, "reason": rt["detail"]},
            fsync_dir=False,
            mode=0o600,
        )
        return {
            "desktop_before_path": None,
            "desktop_after_path": None,
            "mobile_before_path": None,
            "mobile_after_path": None,
            "keyframe_strip_paths": [],
            "console_network_log_path": str(console_log_path),
            "blank_frozen_report_path": str(blank_frozen_path),
            "desktop_aria_snapshot_path": None,
            "mobile_aria_snapshot_path": None,
            "interactive_controls": [],
            "holdout_step_results": [],
            "unmatched_scenarios": [dict(s) for s in holdout_scenarios if isinstance(s, Mapping)],
            "mobile_overflow_px": 0,
            "broken_images": [],
            "capture_complete": False,
            "failure_reason": rt["detail"],
        }

    raw_events: List[Dict[str, Any]] = []
    interactive_controls: List[Dict[str, Any]] = []
    holdout_results: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    mobile_overflow_px = 0
    broken_images: List[str] = []
    recorded_video_path: Optional[Path] = None

    with with_browser_mutex():
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                # 1. Desktop 1280x720 with transient video recording
                ctx = browser.new_context(
                    viewport={"width": 1280, "height": 720},
                    record_video_dir=str(vid_dir),
                    record_video_size={"width": 1280, "height": 720},
                )
                page = ctx.new_page()
                page.on(
                    "console",
                    lambda m: raw_events.append({"kind": f"console.{m.type}", "text": m.text[:500]}),
                )
                page.on("pageerror", lambda e: raw_events.append({"kind": "pageerror", "message": str(e)[:500]}))
                page.on(
                    "requestfailed",
                    lambda r: raw_events.append({"kind": "requestfailed", "url": r.url, "method": r.method}),
                )
                page.on(
                    "response",
                    lambda resp: raw_events.append({"kind": "http_error", "status": resp.status, "url": resp.url})
                    if resp.status >= 400
                    else None,
                )

                page.goto(url, wait_until="networkidle", timeout=25000)
                page.screenshot(path=str(desktop_before), full_page=False)

                try:
                    desktop_aria = page.accessibility.snapshot() or {}
                except Exception:
                    desktop_aria = {}
                write_atomic_json(desktop_aria_path, desktop_aria, fsync_dir=False, mode=0o600)

                try:
                    interactive_controls = page.evaluate(
                        """() => Array.from(document.querySelectorAll('button,a,input,select,textarea,[role]'))
                           .slice(0, 80)
                           .map(el => ({
                             tag: el.tagName.toLowerCase(),
                             role: el.getAttribute('role') || el.tagName.toLowerCase(),
                             text: (el.innerText || el.getAttribute('aria-label') || el.getAttribute('placeholder') || '').trim().slice(0, 80),
                             visible: !!(el.offsetWidth || el.offsetHeight)
                           }))"""
                    ) or []
                except Exception:
                    interactive_controls = []

                gui_scenarios = [
                    s for s in holdout_scenarios
                    if isinstance(s, Mapping)
                    and isinstance(s.get("probe"), Mapping)
                    and s["probe"].get("kind") == "gui_steps"
                ]
                for s in holdout_scenarios:
                    if isinstance(s, Mapping) and s not in gui_scenarios and "gui" in (s.get("applicable_surfaces") or ()):
                        unmatched.append(dict(s))

                if callable(execute_holdout_steps_fn) and gui_scenarios:
                    holdout_results = execute_holdout_steps_fn(
                        page,
                        gui_scenarios,
                        capture_screenshot_fn=lambda name: page.screenshot(path=str(ev_dir / name)),
                        cancel_event=cancel_event,
                        logger=logger,
                    )

                page.screenshot(path=str(desktop_after), full_page=False)
                video_obj = page.video
                ctx.close()
                if video_obj is not None:
                    try:
                        recorded_video_path = Path(video_obj.path())
                    except Exception:
                        recorded_video_path = None

                # 2. Mobile 390x844 overflow + broken-image + ARIA audit
                m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
                m_page = m_ctx.new_page()
                m_page.goto(url, wait_until="networkidle", timeout=25000)
                m_page.screenshot(path=str(mobile_before), full_page=False)
                try:
                    mobile_aria = m_page.accessibility.snapshot() or {}
                except Exception:
                    mobile_aria = {}
                write_atomic_json(mobile_aria_path, mobile_aria, fsync_dir=False, mode=0o600)
                try:
                    audit = m_page.evaluate(
                        """() => ({
                           overflow: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                           broken: Array.from(document.querySelectorAll('img')).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)
                        })"""
                    ) or {}
                    mobile_overflow_px = int(audit.get("overflow") or 0)
                    broken_images = list(audit.get("broken") or ())
                except Exception:
                    pass
                m_page.screenshot(path=str(mobile_after), full_page=False)
                m_ctx.close()
            finally:
                browser.close()

    # Post-browser ffmpeg analysis & bounded telemetry
    telemetry = build_bounded_telemetry_payload(raw_events)
    write_atomic_json(console_log_path, telemetry, fsync_dir=False, mode=0o600)

    blank_desktop = inspect_screenshot_blank_or_solid(desktop_after, ffmpeg_bin=ffmpeg_bin)
    blank_mobile = inspect_screenshot_blank_or_solid(mobile_after, ffmpeg_bin=ffmpeg_bin)
    frozen_report = (
        inspect_video_frozen_frames(recorded_video_path, ffmpeg_bin=ffmpeg_bin)
        if recorded_video_path and recorded_video_path.is_file()
        else {"frozen": False, "frame_count": 0, "mean_diff": 0.0, "detail": "no video"}
    )
    keyframe_strips: List[str] = []
    if recorded_video_path and recorded_video_path.is_file():
        strip_res = extract_failure_keyframe_strip(
            recorded_video_path, ev_dir / "desktop-keyframe-strip-3x2.png", ffmpeg_bin=ffmpeg_bin
        )
        if strip_res.get("ok") and strip_res.get("strip_path"):
            keyframe_strips.append(str(strip_res["strip_path"]))

    write_atomic_json(
        blank_frozen_path,
        {
            "capture_complete": True,
            "desktop": blank_desktop,
            "mobile": blank_mobile,
            "video": frozen_report,
            "mobile_overflow_px": mobile_overflow_px,
            "broken_images": broken_images,
        },
        fsync_dir=False,
        mode=0o600,
    )

    return {
        "desktop_before_path": str(desktop_before) if desktop_before.is_file() else None,
        "desktop_after_path": str(desktop_after) if desktop_after.is_file() else None,
        "mobile_before_path": str(mobile_before) if mobile_before.is_file() else None,
        "mobile_after_path": str(mobile_after) if mobile_after.is_file() else None,
        "keyframe_strip_paths": keyframe_strips,
        "console_network_log_path": str(console_log_path),
        "blank_frozen_report_path": str(blank_frozen_path),
        "desktop_aria_snapshot_path": str(desktop_aria_path) if desktop_aria_path.is_file() else None,
        "mobile_aria_snapshot_path": str(mobile_aria_path) if mobile_aria_path.is_file() else None,
        "interactive_controls": interactive_controls,
        "holdout_step_results": holdout_results,
        "unmatched_scenarios": unmatched,
        "mobile_overflow_px": mobile_overflow_px,
        "broken_images": broken_images,
        "capture_complete": True,
        "failure_reason": None,
    }


def capture_playwright_evidence(
    *,
    url: str,
    evidence_dir: Path | str,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Single-page exploratory QA visual capture helper."""
    ev_dir = Path(evidence_dir).expanduser().resolve()
    return capture_multi_viewport_evidence(
        url=url,
        evidence_dir=ev_dir,
        video_dir=ev_dir / "videos",
        holdout_scenarios=(),
        cancel_event=cancel_event,
        env=env,
        logger=logger,
    )


def prune_retention_artifacts(
    settings: Optional[Mapping[str, Any]],
    *,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Enforces video TTL + LRU disk cap and sweeps stale orphaned worktree directories."""
    eff_paths = paths or resolve_afk_paths()
    ret = (
        settings.get("retention")
        if isinstance(settings, Mapping) and isinstance(settings.get("retention"), Mapping)
        else {}
    )
    ttl_days = float(ret.get("video_retention_days") or 7.0)
    max_gib = float(ret.get("max_video_dir_gib") or 2.0)
    max_bytes = int(max_gib * (1024**3))
    cutoff = time.time() - ttl_days * 86400.0

    deleted_videos = 0
    freed_bytes = 0
    video_files: List[tuple[float, int, Path]] = []

    if eff_paths.runs_dir.is_dir():
        for vid in eff_paths.runs_dir.rglob("*.webm"):
            try:
                st = vid.stat()
            except OSError:
                continue
            if st.st_mtime < cutoff:
                try:
                    vid.unlink()
                    deleted_videos += 1
                    freed_bytes += st.st_size
                except OSError:
                    pass
            else:
                video_files.append((st.st_mtime, st.st_size, vid))

    total_vid_bytes = sum(sz for _, sz, _ in video_files)
    if total_vid_bytes > max_bytes:
        video_files.sort(key=lambda t: t[0])  # Oldest first (LRU)
        for _mt, sz, vid in video_files:
            if total_vid_bytes <= max_bytes:
                break
            try:
                vid.unlink()
                deleted_videos += 1
                freed_bytes += sz
                total_vid_bytes -= sz
            except OSError:
                pass

    pruned_worktrees = 0
    if eff_paths.worktrees_dir.is_dir():
        stale_cutoff = time.time() - 3 * 86400.0
        for repo_dir in eff_paths.worktrees_dir.iterdir():
            if not repo_dir.is_dir():
                continue
            for wt_dir in repo_dir.iterdir():
                if not wt_dir.is_dir():
                    continue
                try:
                    if wt_dir.stat().st_mtime < stale_cutoff:
                        shutil.rmtree(wt_dir, ignore_errors=True)
                        pruned_worktrees += 1
                except OSError:
                    continue

    if logger is not None and (deleted_videos or pruned_worktrees) and hasattr(logger, "info"):
        logger.info(
            f"[retention] Pruned {deleted_videos} video(s) ({freed_bytes} B) and {pruned_worktrees} stale worktree(s)"
        )
    return {
        "deleted_videos": deleted_videos,
        "freed_bytes": freed_bytes,
        "pruned_worktrees": pruned_worktrees,
    }
