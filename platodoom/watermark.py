"""
platodoom/watermark.py — Deterministic 3.0s PLATODOOM Animated CRT Glitch Watermark,
Full-Frame CRT Shutdown, and Subtle Synchronized CRT Audio Post-Processing Engine.

Design invariants:
- Pure-stdlib module import (zero eager Pillow/NumPy imports so `platodoom films` cold boot <= 500 ms).
- Fail-fast on missing dependencies, missing/corrupt logo asset, corrupt/short videos, or probe failures.
- Bounded to strictly the final 3.0 seconds (clamped proportionally if duration < 3.0s).
- Streams raw RGBA logo overlay + final-0.30s CRT shutdown frames + 48 kHz stereo CRT SFX WAV
  into a single FFmpeg pass with atomic temp output validation and guaranteed temp cleanup.
"""

from __future__ import annotations

import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Dict, Mapping, Optional, Tuple
import wave

DEFAULT_WATERMARK_ENABLED: bool = True
DEFAULT_WATERMARK_DURATION_SEC: float = 3.0
MIN_WATERMARK_DURATION_SEC: float = 0.5
MAX_WATERMARK_DURATION_SEC: float = 10.0
MIN_VIDEO_DURATION_SEC: float = 0.15
MAX_AV_DURATION_DELTA_SEC: float = 0.10
WATERMARK_METADATA_MARKER: str = "platodoom_watermark_v1"
WATERMARK_LOGO_ASSET_REL: str = "platodoom/assets/platodoom_logo.png"
WATERMARK_GCS_LOGO_OBJECT_PATH: str = "studio_assets/platodoom_logo.png"
WATERMARK_DRIVE_ASSET_SUBFOLDER: str = ".assets"
WATERMARK_DRIVE_ASSET_FILENAME: str = "platodoom_logo.png"


class WatermarkError(RuntimeError):
    """Structured fail-fast error for PLATODOOM watermark post-processing."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = str(code)
        self.message = str(message)
        self.status_code = int(status_code)
        self.details: Dict[str, Any] = dict(details or {})

    def to_payload(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "ok": False,
            "error": self.code,
            "error_code": self.code,
            "code": self.code,
            "status_code": self.status_code,
            "message": self.message,
        }
        if self.details:
            out["details"] = self.details
        return out


def normalize_watermark_config(
    raw: Any = None,
    *,
    default_enabled: bool = DEFAULT_WATERMARK_ENABLED,
) -> Dict[str, Any]:
    """Normalizes channel/manifest watermark settings into a strict canonical dict."""
    enabled = bool(default_enabled)
    duration_sec = DEFAULT_WATERMARK_DURATION_SEC

    if isinstance(raw, bool):
        enabled = raw
    elif isinstance(raw, Mapping):
        inner = raw.get("watermark") if isinstance(raw.get("watermark"), Mapping) else raw
        if "enabled" in inner and inner.get("enabled") is not None:
            enabled = bool(inner.get("enabled"))
        elif "watermark_enabled" in inner and inner.get("watermark_enabled") is not None:
            enabled = bool(inner.get("watermark_enabled"))
        raw_dur = inner.get("duration_sec")
        if raw_dur is not None:
            try:
                parsed = float(raw_dur)
                if math.isfinite(parsed) and parsed > 0:
                    duration_sec = max(MIN_WATERMARK_DURATION_SEC, min(MAX_WATERMARK_DURATION_SEC, parsed))
            except (TypeError, ValueError):
                pass

    return {
        "enabled": bool(enabled),
        "duration_sec": round(float(duration_sec), 3),
        "marker": WATERMARK_METADATA_MARKER,
    }


def extract_watermark_enabled(
    manifest_or_cfg: Optional[Mapping[str, Any]],
    *,
    default_enabled: bool = DEFAULT_WATERMARK_ENABLED,
) -> bool:
    """Extracts canonical boolean watermark enabled state from a channel, episode, or swap manifest."""
    if not isinstance(manifest_or_cfg, Mapping):
        return bool(default_enabled)
    pp = manifest_or_cfg.get("post_processing")
    if isinstance(pp, Mapping) and "watermark" in pp:
        return bool(normalize_watermark_config(pp.get("watermark"), default_enabled=default_enabled)["enabled"])
    if "watermark" in manifest_or_cfg:
        return bool(normalize_watermark_config(manifest_or_cfg.get("watermark"), default_enabled=default_enabled)["enabled"])
    if "watermark_enabled" in manifest_or_cfg and manifest_or_cfg.get("watermark_enabled") is not None:
        return bool(manifest_or_cfg.get("watermark_enabled"))
    return bool(default_enabled)


def is_watermarked_filename(filename: str) -> bool:
    """Returns True if filename already carries the `_watermarked` sibling suffix."""
    stem = Path(str(filename or "").strip()).stem.lower()
    return bool(re.search(r"_watermarked(?:_\d+)?$", stem))


def build_watermarked_sibling_filename(source_filename: str) -> str:
    """Builds the deterministic non-destructive `<stem>_watermarked.mp4` sibling filename."""
    clean = os.path.basename(str(source_filename or "video.mp4").strip().replace("\\", "/"))
    stem = Path(clean).stem or "video"
    stem = re.sub(r"[\x00-\x1f\x7f/:*?\"<>|]+", "_", stem).strip().strip(".") or "video"
    if not re.search(r"_watermarked$", stem, flags=re.IGNORECASE):
        stem = f"{stem}_watermarked"
    if len(stem) > 170:
        stem = stem[:170].rstrip("._ ")
    return f"{stem}.mp4"


def resolve_logo_asset_path(
    *,
    explicit_path: Optional[Path | str] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Locates the canonical packaged transparent `platodoom_logo.png` asset or fails fast."""
    candidates = []
    if explicit_path and str(explicit_path).strip():
        candidates.append(Path(str(explicit_path).strip()).expanduser().resolve())
    if repo_dir and str(repo_dir).strip():
        candidates.append(Path(str(repo_dir).strip()).expanduser().resolve() / WATERMARK_LOGO_ASSET_REL)
    eff_env = env if env is not None else os.environ
    rt_root = str(eff_env.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
    if rt_root:
        candidates.append(Path(rt_root).expanduser().resolve() / WATERMARK_LOGO_ASSET_REL)
    pkg_root = Path(__file__).resolve().parent.parent
    candidates.append(pkg_root / WATERMARK_LOGO_ASSET_REL)
    candidates.append(Path.cwd().resolve() / WATERMARK_LOGO_ASSET_REL)

    seen = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        if cand.is_file() and cand.stat().st_size > 1024:
            return cand

    raise WatermarkError(
        "WATERMARK_LOGO_MISSING",
        f"Canonical PLATODOOM logo asset '{WATERMARK_LOGO_ASSET_REL}' was not found or is empty.",
        status_code=500,
        details={"searched": [str(c) for c in candidates]},
    )


def check_watermark_runtime_dependencies() -> Dict[str, str]:
    """Fail-fast check verifying ffmpeg, ffprobe, Pillow, and NumPy are available locally."""
    missing = []
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffmpeg_bin:
        missing.append("ffmpeg binary on PATH")
    if not ffprobe_bin:
        missing.append("ffprobe binary on PATH")
    pil_ver = ""
    np_ver = ""
    try:
        import PIL  # type: ignore

        pil_ver = str(getattr(PIL, "__version__", "ok"))
    except Exception:
        missing.append("Pillow (PIL) Python package")
    try:
        import numpy  # type: ignore

        np_ver = str(getattr(numpy, "__version__", "ok"))
    except Exception:
        missing.append("numpy Python package")

    if missing:
        raise WatermarkError(
            "WATERMARK_RUNTIME_DEPS_MISSING",
            f"Local watermark post-processing requires: {', '.join(missing)}.",
            status_code=503,
            details={"missing": missing},
        )
    return {
        "ffmpeg": str(ffmpeg_bin),
        "ffprobe": str(ffprobe_bin),
        "pillow": pil_ver,
        "numpy": np_ver,
    }


def _parse_fps(raw_rate: Any) -> float:
    txt = str(raw_rate or "").strip()
    if not txt or txt in ("0/0", "N/A"):
        return 0.0
    try:
        if "/" in txt:
            num_s, den_s = txt.split("/", 1)
            num, den = float(num_s), float(den_s)
            val = (num / den) if den > 0 else 0.0
        else:
            val = float(txt)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0
    if not math.isfinite(val) or val <= 0.5 or val > 120.5:
        return 0.0
    return val


def _parse_positive_duration(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    txt = str(raw).strip()
    if not txt or txt.upper() == "N/A":
        return None
    try:
        val = float(txt)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0.0:
        return None
    return val


def probe_video_for_watermark(video_path: Path | str, *, source_name: Optional[str] = None) -> Dict[str, Any]:
    """Probes an input video via ffprobe and fails fast on missing/corrupt/invalid streams."""
    p = Path(video_path).expanduser().resolve()
    if not p.is_file() or p.stat().st_size <= 1024:
        raise WatermarkError(
            "INVALID_SOURCE_VIDEO",
            f"Source video is missing or empty: {p.name}",
            status_code=400,
        )
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise WatermarkError(
            "WATERMARK_RUNTIME_DEPS_MISSING",
            "ffprobe binary is required on PATH for video inspection.",
            status_code=503,
        )
    try:
        res = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration,size,format_name:format_tags=comment,description,encoder:stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,avg_frame_rate,nb_frames,sample_rate,channels,duration",
                "-of",
                "json",
                str(p),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        info = json.loads(res.stdout or "{}")
    except Exception as exc:
        raise WatermarkError(
            "CORRUPT_SOURCE_VIDEO",
            f"Failed to probe video '{source_name or p.name}': {exc}",
            status_code=400,
        ) from exc

    fmt = info.get("format") if isinstance(info.get("format"), Mapping) else {}
    streams = info.get("streams") if isinstance(info.get("streams"), list) else []
    v_stream = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"), None)
    if not v_stream:
        raise WatermarkError(
            "NO_VIDEO_STREAM",
            f"File '{source_name or p.name}' does not contain a valid video stream.",
            status_code=400,
        )

    width = int(v_stream.get("width") or 0)
    height = int(v_stream.get("height") or 0)
    video_duration_sec = _parse_positive_duration(v_stream.get("duration"))
    audio_duration_sec = _parse_positive_duration(a_stream.get("duration")) if a_stream is not None else None
    format_duration_sec = _parse_positive_duration(fmt.get("duration"))
    duration = video_duration_sec if video_duration_sec is not None else (format_duration_sec or 0.0)
    if width <= 0 or height <= 0 or not math.isfinite(duration) or duration < MIN_VIDEO_DURATION_SEC:
        raise WatermarkError(
            "INVALID_VIDEO_GEOMETRY",
            f"Video '{source_name or p.name}' has invalid dimensions ({width}x{height}) or duration ({duration:.2f}s < {MIN_VIDEO_DURATION_SEC}s).",
            status_code=400,
        )

    fps = _parse_fps(v_stream.get("avg_frame_rate")) or _parse_fps(v_stream.get("r_frame_rate")) or 24.0
    # Clamp unusual smartphone VFR spikes to clean cinema/broadcast fps bounds
    fps = max(12.0, min(60.0, fps))
    if abs(fps - round(fps)) < 0.08:
        fps = float(round(fps))
    else:
        fps = round(fps, 3)

    tags = fmt.get("tags") if isinstance(fmt.get("tags"), Mapping) else {}
    comment_str = " ".join(str(tags.get(k) or "") for k in ("comment", "description"))
    marker_present = WATERMARK_METADATA_MARKER in comment_str.lower()
    fname_marked = is_watermarked_filename(source_name or p.name)

    return {
        "path": str(p),
        "width": width,
        "height": height,
        "even_width": max(2, width - (width % 2)),
        "even_height": max(2, height - (height % 2)),
        "fps": fps,
        "duration_sec": round(duration, 4),
        "video_duration_sec": round(video_duration_sec, 6) if video_duration_sec is not None else None,
        "audio_duration_sec": round(audio_duration_sec, 6) if audio_duration_sec is not None else None,
        "size_bytes": int(p.stat().st_size),
        "has_audio": a_stream is not None,
        "video_codec": str(v_stream.get("codec_name") or ""),
        "audio_codec": str(a_stream.get("codec_name") or "") if a_stream else None,
        "watermark_marker_present": marker_present,
        "already_watermarked": bool(marker_present or fname_marked),
    }


def _solve_perspective_coeffs(src_pts, dst_pts, np_mod):
    A, B = [], []
    for (xs, ys), (xd, yd) in zip(src_pts, dst_pts):
        A.append([xd, yd, 1.0, 0.0, 0.0, 0.0, -xs * xd, -xs * yd])
        B.append(xs)
        A.append([0.0, 0.0, 0.0, xd, yd, 1.0, -ys * xd, -ys * yd])
        B.append(ys)
    return np_mod.linalg.solve(np_mod.array(A, dtype=np_mod.float64), np_mod.array(B, dtype=np_mod.float64)).tolist()


def _render_y_rotated_logo(logo_rgba, slab_img, box_w: int, box_h: int, angle_rad: float, thickness_px: float, np_mod, Image):
    bw, bh = logo_rgba.size
    hw, hh = bw / 2.0, bh / 2.0
    cx, cy = box_w / 2.0, box_h / 2.0
    focal = max(box_w, box_h) * 1.45

    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    eff_cos = cos_a if abs(cos_a) >= 0.035 else (0.035 if cos_a >= 0 else -0.035)
    eff_sin = sin_a

    def project_quad(z_offset: float):
        pts3d = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        dst = []
        for x0, y0 in pts3d:
            xr = x0 * eff_cos + z_offset * eff_sin
            zr = -x0 * eff_sin + z_offset * eff_cos
            persp = focal / (focal + zr)
            dst.append((cx + xr * persp, cy + y0 * persp))
        return dst

    src_pts = [(0.0, 0.0), (float(bw), 0.0), (float(bw), float(bh)), (0.0, float(bh))]
    front_sign = 1.0 if cos_a >= 0 else -1.0
    z_steps = [-thickness_px * front_sign, -0.5 * thickness_px * front_sign, 0.0]

    acc = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    for idx, z_off in enumerate(z_steps):
        img_layer = logo_rgba if idx == len(z_steps) - 1 else slab_img
        coeffs = _solve_perspective_coeffs(src_pts, project_quad(z_off), np_mod)
        warped = img_layer.transform(
            (box_w, box_h),
            Image.Transform.PERSPECTIVE,
            coeffs,
            resample=Image.Resampling.BILINEAR,
        )
        acc = Image.alpha_composite(acc, warped)
    return np_mod.array(acc, dtype=np_mod.float32)


def _apply_crt_and_glitch_to_logo(frame_rgba, *, u: float, frame_idx: int, rng, np_mod):
    """
    Applies 4-phase CRT & glitch styling across the 3.0s window:
      - u in [0.00, 0.12): Glitch-in entrance (horizontal tear + wide RGB split + CRT sync lock)
      - u in [0.12, 0.80): Smooth Y-axis 3D CRT spin with scanlines, chromatic edge fringe & 2 subtle micro-twitches
      - u in [0.80, 0.90): Logo glitch-out breakup prior to full-frame CRT shutdown
      - u >= 0.90:         Cleared (full-frame CRT shutdown runs on full video frame)
    """
    h, w, _ = frame_rgba.shape
    if u >= 0.90:
        return np_mod.zeros((h, w, 4), dtype=np_mod.uint8)

    out = frame_rgba.copy()
    scale_x = max(0.5, w / 640.0)

    if u < 0.12:
        g_strength = (1.0 - (u / 0.12)) ** 1.3
        rgb_shift = max(1, int(round((3 + 19 * g_strength) * scale_x)))
        n_slices = int(round(5 + 14 * g_strength))
        max_dx = max(2, int(round((12 + 76 * g_strength) * scale_x)))
        lock_pattern = (0.55, 0.96, 0.42, 1.0, 0.80, 1.0, 0.92, 1.0)
        opacity = lock_pattern[frame_idx % len(lock_pattern)]
        y_jitter = int(rng.integers(-6, 7)) if g_strength > 0.35 else 0
    elif u >= 0.80:
        p = (u - 0.80) / 0.10
        g_strength = 0.28 + 0.72 * (p ** 1.1)
        rgb_shift = max(1, int(round((5 + 24 * g_strength) * scale_x)))
        n_slices = int(round(8 + 18 * g_strength))
        max_dx = max(2, int(round((18 + 92 * g_strength) * scale_x)))
        opacity = 0.24 if p > 0.84 else (0.95 if frame_idx % 2 == 0 else 0.52)
        y_jitter = int(rng.integers(-9, 10))
    else:
        micro_twitch = (0.35 <= u <= 0.385) or (0.62 <= u <= 0.65)
        g_strength = 0.26 if micro_twitch else 0.0
        rgb_shift = max(1, int(round((6 if micro_twitch else 2) * scale_x)))
        n_slices = 5 if micro_twitch else 0
        max_dx = max(2, int(round(20 * scale_x))) if micro_twitch else 0
        opacity = 0.965 + 0.035 * math.sin(frame_idx * 1.6)
        y_jitter = 0

    if y_jitter != 0:
        out = np_mod.roll(out, shift=y_jitter, axis=0)

    if n_slices > 0 and max_dx > 0:
        for _ in range(n_slices):
            sh = int(rng.integers(max(2, h // 48), max(5, h // 11)))
            sy = int(rng.integers(0, max(1, h - sh)))
            dx = int(rng.integers(-max_dx, max_dx + 1))
            if dx != 0:
                out[sy : sy + sh] = np_mod.roll(out[sy : sy + sh], shift=dx, axis=1)
            if g_strength > 0.42 and rng.random() < 0.28:
                if rng.random() < 0.55:
                    out[sy : sy + max(2, sh // 2), :, 3] *= 0.25
                else:
                    mask = out[sy : sy + max(2, sh // 3), :, 3] > 20
                    if mask.any():
                        tint = np_mod.array([255.0, 90.0, 95.0]) if rng.random() < 0.6 else np_mod.array([120.0, 235.0, 255.0])
                        out[sy : sy + max(2, sh // 3), :, :3][mask] = (
                            out[sy : sy + max(2, sh // 3), :, :3][mask] * 0.45 + tint * 0.55
                        )

    a_norm = out[:, :, 3] / 255.0
    pr = out[:, :, 0] * a_norm
    pg = out[:, :, 1] * a_norm
    pb = out[:, :, 2] * a_norm

    def shift_x(ch, dx: int):
        if dx == 0 or abs(dx) >= w:
            return ch
        res = np_mod.zeros_like(ch)
        if dx > 0:
            res[:, dx:] = ch[:, :-dx]
        else:
            res[:, :dx] = ch[:, -dx:]
        return res

    r_s = shift_x(pr, rgb_shift)
    g_s = pg
    b_s = shift_x(pb, -rgb_shift)
    ar_s = shift_x(a_norm, rgb_shift)
    ab_s = shift_x(a_norm, -rgb_shift)

    out_a = np_mod.clip(np_mod.maximum.reduce([a_norm, ar_s * 0.70, ab_s * 0.66]), 0.0, 1.0)
    safe_a = np_mod.maximum(out_a, 1e-4)
    fringe_b = np_mod.maximum(b_s, ab_s * (1.0 - a_norm) * 145.0)
    fringe_r = np_mod.maximum(r_s, ar_s * (1.0 - a_norm) * 215.0)
    rgb = np_mod.stack([fringe_r / safe_a, g_s / safe_a, fringe_b / safe_a], axis=2)

    y_idx = np_mod.arange(h, dtype=np_mod.float32)[:, None]
    scan = 0.77 + 0.23 * np_mod.sin((y_idx * (2.0 * math.pi / 3.0)) + frame_idx * 0.35)
    bar_y = (frame_idx * 15) % max(1, h)
    bar_dist = np_mod.abs(y_idx - bar_y)
    refresh_boost = 1.0 + 0.14 * np_mod.exp(-(bar_dist ** 2) / (2.0 * 14.0 ** 2))
    rgb *= (scan * refresh_boost)[:, :, None]

    grain = rng.normal(0.0, 5.5 + 13.0 * g_strength, size=(h, w, 1)).astype(np_mod.float32)
    rgb = np_mod.clip(rgb + grain, 0.0, 255.0)

    out_a = np_mod.clip(out_a * opacity, 0.0, 1.0)
    return np_mod.dstack([rgb, out_a * 255.0]).astype(np_mod.uint8)


def _apply_full_frame_crt_shutdown(frame_rgb, s: float, np_mod, Image):
    """Full-frame vintage CRT television power-off collapse for s in [0.0, 1.0]."""
    h, w, _ = frame_rgb.shape
    out = np_mod.zeros((h, w, 3), dtype=np_mod.float32)
    cy, cx = h / 2.0, w / 2.0

    if s < 0.42:
        p = s / 0.42
        frac_y = max(0.005, (1.0 - p) ** 2.3)
        new_h = max(3, int(round(h * frac_y)))
        sq = np_mod.array(
            Image.fromarray(frame_rgb, mode="RGB").resize((w, new_h), Image.Resampling.BILINEAR),
            dtype=np_mod.float32,
        )
        sy_idx = np_mod.arange(new_h, dtype=np_mod.float32)[:, None]
        sq *= (0.86 + 0.14 * np_mod.sin(sy_idx * 2.1))[:, :, None]
        edge_feather = np_mod.minimum(
            np_mod.clip((sy_idx + 1.0) / 5.0, 0.0, 1.0),
            np_mod.clip((new_h - sy_idx) / 5.0, 0.0, 1.0),
        )
        energy = 1.0 + 1.65 * (p ** 1.3)
        sq = np_mod.clip((sq * energy + 155.0 * (p ** 2.0)) * edge_feather[:, :, None], 0.0, 255.0)
        y0 = (h - new_h) // 2
        out[y0 : y0 + new_h, :, :] = sq

        yy = np_mod.arange(h, dtype=np_mod.float32)[:, None]
        sigma_y = max(2.0, new_h * 0.45 + 6.0)
        glow_env = np_mod.exp(-((yy - cy) ** 2) / (2.0 * sigma_y ** 2)) * (0.35 + 0.65 * p)
        glow_col = np_mod.array([255.0, 232.0, 235.0], dtype=np_mod.float32)
        out = np_mod.clip(out + glow_env[:, :, None] * glow_col * (0.45 * p), 0.0, 255.0)

    elif s < 0.78:
        p = (s - 0.42) / 0.36
        half_w = max(4.0, (w / 2.0) * ((1.0 - p) ** 2.2))
        xx = np_mod.arange(w, dtype=np_mod.float32)[None, :]
        yy = np_mod.arange(h, dtype=np_mod.float32)[:, None]

        core_y = np_mod.exp(-((yy - cy) ** 2) / (2.0 * (1.8 + 1.4 * p) ** 2))
        halo_y = np_mod.exp(-((yy - cy) ** 2) / (2.0 * (11.0 + 6.0 * p) ** 2))

        dx = np_mod.abs(xx - cx)
        line_x = np_mod.clip(1.0 - np_mod.maximum(0.0, dx - half_w) / max(8.0, half_w * 0.22), 0.0, 1.0)
        dot_r2 = (xx - cx) ** 2 + (yy - cy) ** 2
        dot_core = np_mod.exp(-dot_r2 / (2.0 * (5.5 + 3.0 * p) ** 2)) * (0.45 + 0.95 * p)
        dot_halo = np_mod.exp(-dot_r2 / (2.0 * 26.0 ** 2)) * (0.25 + 0.45 * p)

        intensity = core_y * line_x * 1.15 + halo_y * line_x * 0.38 + dot_core + dot_halo
        out[:, :, 0] = np_mod.clip(intensity * 255.0, 0.0, 255.0)
        out[:, :, 1] = np_mod.clip(intensity * 242.0, 0.0, 255.0)
        out[:, :, 2] = np_mod.clip(intensity * 248.0, 0.0, 255.0)

    else:
        p = (s - 0.78) / 0.22
        fade = max(0.0, (1.0 - p) ** 2.4)
        if fade > 0.015:
            xx = np_mod.arange(w, dtype=np_mod.float32)[None, :]
            yy = np_mod.arange(h, dtype=np_mod.float32)[:, None]
            dot_r2 = (xx - cx) ** 2 + (yy - cy) ** 2
            core = np_mod.exp(-dot_r2 / (2.0 * max(2.2, 6.0 * (1.0 - 0.5 * p)) ** 2)) * fade
            halo = np_mod.exp(-dot_r2 / (2.0 * 18.0 ** 2)) * fade * 0.40
            out[:, :, 0] = np_mod.clip((core + halo) * 255.0, 0.0, 255.0)
            out[:, :, 1] = np_mod.clip(core * 235.0 + halo * 165.0, 0.0, 255.0)
            out[:, :, 2] = np_mod.clip(core * 245.0 + halo * 180.0, 0.0, 255.0)

    return out.astype(np_mod.uint8)


def synthesize_crt_sfx_wav_bytes(duration_sec: float = DEFAULT_WATERMARK_DURATION_SEC, sample_rate: int = 48000) -> bytes:
    """
    Synthesizes a very subtle 48 kHz stereo CRT glitch-in -> faint hum -> glitch-out ->
    classic vintage CRT power-down sound effect matched to normalized phases u in [0, 1].
    """
    import numpy as np  # type: ignore

    eff_dur = max(MIN_VIDEO_DURATION_SEC, float(duration_sec))
    n = max(1, int(round(sample_rate * eff_dur)))
    t = np.linspace(0.0, eff_dur, n, endpoint=False, dtype=np.float64)
    u = t / max(eff_dur, 1e-6)
    rng = np.random.default_rng(1337)

    def simple_lp(x, alpha: float):
        k = max(1, int(round(1.0 / max(alpha, 0.01))))
        kernel = np.ones(k, dtype=np.float64) / k
        return np.convolve(x, kernel, mode="same")

    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)

    # 1) Glitch-in burst (u in [0.00, 0.12]): soft filtered static + brief sync-lock tone
    gi_raw = rng.standard_normal(n)
    gi_hp = gi_raw - simple_lp(gi_raw, 0.12)
    gi_env = np.where(u < 0.12, np.exp(-u / 0.042) * (0.55 + 0.45 * np.sin(2.0 * math.pi * 42.0 * t)), 0.0)
    gi_tone = np.sin(2.0 * math.pi * (1450.0 - 550.0 * np.clip(u / 0.12, 0.0, 1.0)) * t) * np.where(
        u < 0.09, np.exp(-u / 0.028), 0.0
    )
    sig_l += 0.052 * gi_hp * gi_env + 0.018 * gi_tone
    sig_r += 0.048 * np.roll(gi_hp, 5) * gi_env + 0.016 * gi_tone

    # 2) Barely perceptible warm CRT hum during active watermark (u in [0.02, 0.90])
    hum_env = np.clip((u - 0.01) / 0.04, 0.0, 1.0) * np.clip((0.90 - u) / 0.03, 0.0, 1.0)
    hum = 0.008 * np.sin(2.0 * math.pi * 60.0 * t) + 0.005 * np.sin(2.0 * math.pi * 120.0 * t)
    sig_l += hum * hum_env
    sig_r += hum * hum_env

    # Subtle micro-twitch crackles synced to u≈0.365 and u≈0.635
    for center_u in (0.365, 0.635):
        tw_env = np.exp(-((u - center_u) ** 2) / (2.0 * 0.012 ** 2))
        tw_noise = simple_lp(rng.standard_normal(n), 0.35) - simple_lp(rng.standard_normal(n), 0.06)
        sig_l += 0.024 * tw_noise * tw_env
        sig_r += 0.022 * np.roll(tw_noise, 4) * tw_env

    # 3) Logo glitch-out burst (u in [0.80, 0.90])
    go_raw = rng.standard_normal(n)
    go_bp = simple_lp(go_raw, 0.28) - simple_lp(go_raw, 0.04)
    go_phase = np.clip((u - 0.80) / 0.10, 0.0, 1.0)
    go_env = np.where((u >= 0.80) & (u < 0.90), np.maximum(0.0, np.sin(math.pi * go_phase)) ** 0.7, 0.0)
    sig_l += 0.066 * go_bp * go_env
    sig_r += 0.062 * np.roll(go_bp, -7) * go_env

    # 4) Full-frame CRT shutdown (u in [0.90, 1.00]): quiet relay click + descending tube discharge chirp
    sd_u = np.maximum(0.0, (u - 0.90) / 0.10)
    sd_active = (u >= 0.90).astype(np.float64)
    click_t = np.maximum(0.0, t - 0.90 * eff_dur)
    click = np.exp(-click_t / 0.004) * np.sin(2.0 * math.pi * 920.0 * click_t) * sd_active
    f_inst = 85.0 + 3900.0 * np.exp(-sd_u / 0.24)
    phase = 2.0 * math.pi * np.cumsum(f_inst * sd_active) / sample_rate
    chirp_env = np.exp(-sd_u / 0.34) * np.clip(1.0 - np.maximum(0.0, (sd_u - 0.85) / 0.15), 0.0, 1.0) * sd_active
    chirp = np.sin(phase) * chirp_env
    thump = np.sin(2.0 * math.pi * 72.0 * click_t) * np.exp(-click_t / 0.035) * sd_active

    sig_l += 0.050 * click + 0.078 * chirp + 0.040 * thump
    sig_r += 0.048 * click + 0.075 * chirp + 0.040 * thump

    stereo = np.stack([np.clip(sig_l, -0.85, 0.85), np.clip(sig_r, -0.85, 0.85)], axis=1)
    pcm = (stereo * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _extract_tail_rgb_frames(
    source_video: Path | str,
    *,
    start_sec: float,
    num_frames: int,
    width: int,
    height: int,
    fps: float,
    ffmpeg_bin: str,
    np_mod,
):
    """Extracts the exact tail RGB24 frames (scaled/padded to width x height) for full-frame CRT shutdown."""
    seek_t = max(0.0, float(start_sec))
    vf = (
        f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=rgb24"
    )
    cmd = [
        ffmpeg_bin,
        "-v",
        "error",
        "-ss",
        f"{seek_t:.6f}",
        "-i",
        str(source_video),
        "-vf",
        vf,
        "-frames:v",
        str(max(1, int(num_frames))),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    raw = res.stdout
    frame_bytes = width * height * 3
    count = len(raw) // frame_bytes
    if count <= 0:
        # Fallback retry from 0.0s for very short clips where -ss landed on EOF
        cmd_fb = [
            ffmpeg_bin,
            "-v",
            "error",
            "-i",
            str(source_video),
            "-vf",
            vf,
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ]
        raw = subprocess.run(cmd_fb, capture_output=True, check=True).stdout
        count = len(raw) // frame_bytes
    if count <= 0:
        raise WatermarkError(
            "SHUTDOWN_FRAME_EXTRACT_FAILED",
            f"Could not decode tail frames from '{Path(source_video).name}' for CRT shutdown.",
            status_code=500,
        )
    frames = np_mod.frombuffer(raw[: count * frame_bytes], dtype=np_mod.uint8).reshape((count, height, width, 3))
    out_list = [frames[min(i, count - 1)] for i in range(max(1, int(num_frames)))]
    return out_list


def generate_watermark_stream_bundle(
    *,
    width: int,
    height: int,
    fps: float,
    total_duration_sec: float,
    tail_source_video: Path | str,
    tail_source_seek_sec: float,
    logo_path: Path | str,
    work_dir: Path | str,
    duration_sec: float = DEFAULT_WATERMARK_DURATION_SEC,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates the 3 compact temp stream files inside `work_dir`:
      1. `wm_logo.raw`      — centered RGBA logo overlay for [T0, T1] (90% of window: glitch-in -> Y-spin -> glitch-out)
      2. `crt_shutdown.raw` — full-frame RGB24 CRT shutdown for [T1, D] (final 10% of window -> black)
      3. `crt_sfx.wav`      — 48 kHz stereo subtle synchronized CRT glitch & shutdown audio for [T0, D]
    """
    import numpy as np  # type: ignore
    from PIL import Image  # type: ignore

    ff_bin = ffmpeg_bin or shutil.which("ffmpeg")
    if not ff_bin:
        raise WatermarkError("WATERMARK_RUNTIME_DEPS_MISSING", "ffmpeg binary is required on PATH.", status_code=503)

    w_even = max(2, int(width) - (int(width) % 2))
    h_even = max(2, int(height) - (int(height) % 2))
    eff_fps = max(12.0, min(60.0, float(fps)))
    eff_win = min(max(MIN_VIDEO_DURATION_SEC, float(duration_sec)), float(total_duration_sec))
    t0 = max(0.0, float(total_duration_sec) - eff_win)
    logo_dur = eff_win * 0.90
    shutdown_dur = max(1.0 / eff_fps, eff_win - logo_dur)
    t1 = max(t0, float(total_duration_sec) - shutdown_dur)

    logo_frame_count = max(2, int(round(logo_dur * eff_fps)))
    shutdown_frame_count = max(4, int(round(shutdown_dur * eff_fps)))

    # Load and size logo dynamically across landscape (16:9), portrait (9:16), and square (1:1)
    with Image.open(str(logo_path)) as raw_im:
        logo_im = raw_im.convert("RGBA")

    # Fit cleanly within both width and height margins (never clips on narrow 9:16 portrait clips!)
    max_logo_w = int(round(w_even * 0.56))
    max_logo_h = int(round(h_even * 0.34))
    scale_fit = min(max_logo_w / max(1, logo_im.width), max_logo_h / max(1, logo_im.height))
    target_w = max(32, int(round(logo_im.width * scale_fit)))
    target_h = max(16, int(round(logo_im.height * scale_fit)))
    scaled_logo = logo_im.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Pre-build darker crimson 3D slab layer once for subtle Y-axis extrusion thickness
    slab_arr = np.array(scaled_logo, dtype=np.float32)
    slab_arr[:, :, 0] = np.clip(slab_arr[:, :, 0] * 0.58 + 25.0, 0, 255)
    slab_arr[:, :, 1] = np.clip(slab_arr[:, :, 1] * 0.35, 0, 255)
    slab_arr[:, :, 2] = np.clip(slab_arr[:, :, 2] * 0.38, 0, 255)
    slab_img = Image.fromarray(slab_arr.astype(np.uint8), mode="RGBA")

    box_w = min(w_even, max(target_w + 16, int(round(target_w * 1.42))))
    box_h = min(h_even, max(target_h + 16, int(round(target_h * 1.55))))
    box_w -= box_w % 2
    box_h -= box_h % 2
    ox = (w_even - box_w) // 2
    oy = (h_even - box_h) // 2
    thickness_px = max(3.5, min(8.5, target_w * 0.011))

    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    logo_raw_path = wd / "wm_logo.raw"
    shutdown_raw_path = wd / "crt_shutdown.raw"
    sfx_wav_path = wd / "crt_sfx.wav"

    rng = np.random.default_rng(2026)

    # 1. Stream-write centered RGBA logo animation frames (0.0 -> 0.90 normalized u)
    #    Smooth 360-deg Y-axis spin starting face-on (0 deg) during glitch-in, spinning smoothly
    #    through 3D depth, and arriving face-on (360 deg) right as logo glitch-out fires!
    with open(logo_raw_path, "wb") as lf:
        for i in range(logo_frame_count):
            spin_u = i / float(max(1, logo_frame_count - 1))  # 0.0 -> 1.0 over logo phase
            u = spin_u * 0.899
            # Gentle ease so opening & closing face-on moments read crisply while keeping constant motion
            eased = spin_u - 0.055 * math.sin(2.0 * math.pi * spin_u)
            angle_rad = eased * 2.0 * math.pi
            rot_rgba = _render_y_rotated_logo(
                scaled_logo, slab_img, box_w, box_h, angle_rad, thickness_px, np, Image
            )
            wm_rgba = _apply_crt_and_glitch_to_logo(rot_rgba, u=u, frame_idx=i, rng=rng, np_mod=np)
            lf.write(wm_rgba.tobytes())

    # 2. Extract actual final tail frames & render full-frame CRT shutdown -> pure black
    tail_frames = _extract_tail_rgb_frames(
        tail_source_video,
        start_sec=tail_source_seek_sec,
        num_frames=shutdown_frame_count,
        width=w_even,
        height=h_even,
        fps=eff_fps,
        ffmpeg_bin=ff_bin,
        np_mod=np,
    )
    with open(shutdown_raw_path, "wb") as sf:
        for i, src_rgb in enumerate(tail_frames):
            s = i / float(max(1, shutdown_frame_count - 1))
            shut_rgb = _apply_full_frame_crt_shutdown(src_rgb, s, np, Image)
            sf.write(shut_rgb.tobytes())

    # 3. Synthesize 48 kHz stereo subtle CRT glitch + shutdown audio WAV
    sfx_wav_path.write_bytes(synthesize_crt_sfx_wav_bytes(duration_sec=eff_win, sample_rate=48000))

    return {
        "logo_raw_path": str(logo_raw_path),
        "shutdown_raw_path": str(shutdown_raw_path),
        "sfx_wav_path": str(sfx_wav_path),
        "width": w_even,
        "height": h_even,
        "fps": eff_fps,
        "box_w": box_w,
        "box_h": box_h,
        "ox": ox,
        "oy": oy,
        "start_sec": round(t0, 6),
        "shutdown_start_sec": round(t1, 6),
        "end_sec": round(float(total_duration_sec), 6),
        "window_sec": round(eff_win, 6),
        "logo_frame_count": logo_frame_count,
        "shutdown_frame_count": shutdown_frame_count,
    }


def apply_platodoom_watermark(
    input_video: Path | str,
    output_video: Path | str,
    *,
    logo_path: Optional[Path | str] = None,
    duration_sec: float = DEFAULT_WATERMARK_DURATION_SEC,
    crf: float = 15.0,
    allow_double_watermark: bool = False,
    progress_cb: Optional[Callable[[str, str], None]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Applies the complete 3.0s PLATODOOM animated Y-axis CRT glitch watermark, logo glitch-out,
    full-frame CRT shutdown, and subtle synchronized CRT audio to `input_video` and atomically
    writes `output_video` after ffprobe verification.
    """
    t_begin = time.perf_counter()
    deps = check_watermark_runtime_dependencies()
    resolved_logo = resolve_logo_asset_path(explicit_path=logo_path, env=env)
    in_path = Path(input_video).expanduser().resolve()
    out_path = Path(output_video).expanduser().resolve()

    if progress_cb:
        progress_cb("probing", f"Probing {in_path.name}...")
    info = probe_video_for_watermark(in_path)
    if info["already_watermarked"] and not allow_double_watermark:
        raise WatermarkError(
            "ALREADY_WATERMARKED",
            f"Video '{in_path.name}' already has the PLATODOOM watermark applied.",
            status_code=409,
            details={"video": in_path.name, "marker": WATERMARK_METADATA_MARKER},
        )

    src_video_dur = float(
        info["video_duration_sec"] if info.get("video_duration_sec") is not None else info["duration_sec"]
    )
    eff_win = min(max(MIN_VIDEO_DURATION_SEC, float(duration_sec)), src_video_dur)
    shutdown_dur = max(1.0 / info["fps"], eff_win * 0.10)
    tail_seek = max(0.0, src_video_dur - shutdown_dur)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_wm_"))
    try:
        try:
            os.chmod(str(tmp_dir), 0o700)
        except OSError:
            pass

        if progress_cb:
            progress_cb("rendering", "Rendering 3s Y-axis CRT watermark, shutdown frames & subtle CRT audio...")
        bundle = generate_watermark_stream_bundle(
            width=info["even_width"],
            height=info["even_height"],
            fps=info["fps"],
            total_duration_sec=src_video_dur,
            tail_source_video=in_path,
            tail_source_seek_sec=tail_seek,
            logo_path=resolved_logo,
            work_dir=tmp_dir,
            duration_sec=eff_win,
            ffmpeg_bin=deps["ffmpeg"],
        )

        w_even = bundle["width"]
        h_even = bundle["height"]
        fps = bundle["fps"]
        t0 = bundle["start_sec"]
        t1 = bundle["shutdown_start_sec"]
        total_dur = bundle["end_sec"]
        delay_ms = max(0, int(round(t0 * 1000.0)))
        fade_st = min(total_dur, t1 + 0.015)
        fade_d = max(0.05, min(0.24, (total_dur - fade_st) * 0.65))

        filter_parts = [
            (
                f"[0:v]fps={fps},scale={w_even}:{h_even}:force_original_aspect_ratio=decrease,"
                f"pad={w_even}:{h_even}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=rgba,setpts=PTS-STARTPTS[vbase]"
            ),
            f"[1:v]setpts=PTS-STARTPTS+{t0:.6f}/TB[wmlogo]",
            f"[2:v]setpts=PTS-STARTPTS+{t1:.6f}/TB[crtshut]",
            (
                f"[vbase][wmlogo]overlay={bundle['ox']}:{bundle['oy']}:"
                f"enable='between(t,{t0:.6f},{t1:.6f})':eof_action=pass[vwm]"
            ),
            (
                f"[vwm][crtshut]overlay=0:0:"
                f"enable='gte(t,{t1:.6f})':eof_action=repeat,format=yuv420p[vout]"
            ),
            (
                f"[3:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS[asfx]"
            ),
        ]

        if info["has_audio"]:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{total_dur:.6f},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS,"
                f"afade=t=out:st={fade_st:.6f}:d={fade_d:.6f}[abase]"
            )
        else:
            filter_parts.append(
                f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{total_dur:.6f},apad=whole_dur={total_dur:.6f},atrim=0:{total_dur:.6f},asetpts=PTS-STARTPTS[abase]"
            )

        filter_parts.append(
            "[abase][asfx]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3,alimiter=limit=0.95:level=false[aout]"
        )

        tmp_mp4 = out_path.parent / f".{out_path.name}.{os.getpid()}.{threading.get_ident()}.part.mp4"
        cmd = [
            deps["ffmpeg"],
            "-y",
            "-v",
            "error",
            "-i",
            str(in_path),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{bundle['box_w']}x{bundle['box_h']}",
            "-r",
            str(fps),
            "-i",
            bundle["logo_raw_path"],
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{w_even}x{h_even}",
            "-r",
            str(fps),
            "-i",
            bundle["shutdown_raw_path"],
            "-i",
            bundle["sfx_wav_path"],
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-crf",
            f"{float(crf):.1f}",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-metadata",
            f"comment={WATERMARK_METADATA_MARKER}",
            "-movflags",
            "+faststart",
            str(tmp_mp4),
        ]

        if progress_cb:
            progress_cb("encoding", "Compositing CRT watermark & encoding MP4...")
        try:
            try:
                subprocess.run(cmd, capture_output=True, text=True, check=True)
            except subprocess.CalledProcessError as exc:
                stderr_tail = (exc.stderr or "").strip()[-800:]
                raise WatermarkError(
                    "WATERMARK_ENCODE_FAILED",
                    f"FFmpeg watermark compositing failed: {stderr_tail or exc}",
                    status_code=500,
                ) from exc

            out_probe = probe_video_for_watermark(tmp_mp4)
            if not out_probe["has_audio"]:
                raise WatermarkError(
                    "WATERMARK_OUTPUT_INVALID",
                    "Post-processed MP4 is missing the expected audio stream.",
                    status_code=500,
                    details={"output_path": str(out_path)},
                )
            out_v_dur = out_probe.get("video_duration_sec")
            out_a_dur = out_probe.get("audio_duration_sec")
            if (
                out_v_dur is None
                or out_a_dur is None
                or not math.isfinite(float(out_v_dur))
                or not math.isfinite(float(out_a_dur))
                or float(out_v_dur) <= 0.0
                or float(out_a_dur) <= 0.0
            ):
                raise WatermarkError(
                    "WATERMARK_OUTPUT_INVALID",
                    f"Post-processed MP4 has invalid stream durations (video={out_v_dur}, audio={out_a_dur}).",
                    status_code=500,
                    details={
                        "output_path": str(out_path),
                        "video_duration_sec": out_v_dur,
                        "audio_duration_sec": out_a_dur,
                    },
                )
            av_delta = abs(float(out_a_dur) - float(out_v_dur))
            if av_delta > MAX_AV_DURATION_DELTA_SEC:
                raise WatermarkError(
                    "WATERMARK_AV_DURATION_MISMATCH",
                    (
                        f"Post-processed MP4 failed A/V duration parity gate: "
                        f"video={float(out_v_dur):.4f}s, audio={float(out_a_dur):.4f}s, "
                        f"delta={av_delta:.4f}s > {MAX_AV_DURATION_DELTA_SEC:.2f}s."
                    ),
                    status_code=500,
                    details={
                        "output_path": str(out_path),
                        "video_duration_sec": round(float(out_v_dur), 6),
                        "audio_duration_sec": round(float(out_a_dur), 6),
                        "av_duration_delta_sec": round(av_delta, 6),
                        "max_delta_sec": MAX_AV_DURATION_DELTA_SEC,
                    },
                )
        except Exception:
            try:
                if tmp_mp4.exists():
                    tmp_mp4.unlink()
            except OSError:
                pass
            raise

        try:
            os.chmod(str(tmp_mp4), 0o600)
        except OSError:
            pass
        os.replace(str(tmp_mp4), str(out_path))

        return {
            "ok": True,
            "output_path": str(out_path),
            "width": out_probe["width"],
            "height": out_probe["height"],
            "fps": out_probe["fps"],
            "duration_sec": out_probe["duration_sec"],
            "video_duration_sec": round(float(out_v_dur), 6),
            "audio_duration_sec": round(float(out_a_dur), 6),
            "av_duration_delta_sec": round(av_delta, 6),
            "size_bytes": out_probe["size_bytes"],
            "has_audio": out_probe["has_audio"],
            "watermark_window_sec": bundle["window_sec"],
            "watermark_marker": WATERMARK_METADATA_MARKER,
            "elapsed_sec": round(time.perf_counter() - t_begin, 3),
        }
    finally:
        shutil.rmtree(str(tmp_dir), ignore_errors=True)


_EPISODE_OBJECT_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]*)/episodes/([^/]+)/([^/]+)$")
_SWAP_JOB_OBJECT_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]*)/jobs/([^/]+)/([^/]+)$")
_SOCIAL_OBJECT_RE = re.compile(r"^platodoomsocial/(\d{4}-\d{2}-\d{2})/([^/]+)/([^/]+)$")


def _check_cancelled(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise WatermarkError(
            "WATERMARK_CANCELLED",
            "On-demand watermark operation was cancelled.",
            status_code=499,
        )


def apply_watermark_on_gcs_object(
    gcs: Any,
    *,
    source_object_path: str,
    conflict_policy: str = "unique_suffix",
    channel_id: Optional[str] = None,
    channel_title: Optional[str] = None,
    video_id: Optional[str] = None,
    video_kind: Optional[str] = None,
    allow_double_watermark: bool = False,
    progress_cb: Optional[Callable[[str, str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    repo_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Streams `source_object_path` from GCS into an isolated `0o700` temp directory (`<= 16 MiB` RAM),
    enforces the Spec 002/003 double-watermark guard (`WATERMARK_ALREADY_APPLIED`), renders the 3.0s
    PLATODOOM Y-axis CRT glitch watermark + CRT shutdown non-destructively to `<stem>_watermarked.mp4`,
    uploads it alongside the source object in GCS, and atomically refreshes `web_<id>.mp4`,
    non-black `poster_<id>.jpg`, `video_meta.json`, and `feeds/catalog.json` for episode/swap renders.
    """
    from platodoom.gcs_storage import (
        GCSStorageError,
        STUDIO_LOGO_OBJECT_PATH,
        encode_object_id,
        package_rendered_video_for_web,
        validate_gcs_object_path,
    )

    t0 = time.perf_counter()
    _check_cancelled(cancel_event)

    try:
        valid_src = validate_gcs_object_path(source_object_path)
    except GCSStorageError as exc:
        raise WatermarkError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

    src_basename = os.path.basename(valid_src)
    if not allow_double_watermark and is_watermarked_filename(src_basename):
        raise WatermarkError(
            "WATERMARK_ALREADY_APPLIED",
            f"'{src_basename}' already carries the '_watermarked' suffix.",
            status_code=409,
            details={"object_path": valid_src},
        )

    eff_cid = str(channel_id or "").strip().lower() or None
    eff_vid = str(video_id or "").strip() or None
    eff_kind = str(video_kind or "").strip().lower() or None
    eff_output_prefix: Optional[str] = None

    ep_m = _EPISODE_OBJECT_RE.match(valid_src)
    swap_m = _SWAP_JOB_OBJECT_RE.match(valid_src)
    social_m = _SOCIAL_OBJECT_RE.match(valid_src)
    if ep_m:
        eff_cid = eff_cid or ep_m.group(1)
        eff_vid = eff_vid or ep_m.group(2)
        eff_kind = eff_kind or "scene"
    elif swap_m:
        eff_cid = eff_cid or swap_m.group(1)
        eff_vid = eff_vid or swap_m.group(2)
        eff_kind = eff_kind or "swap"
    elif social_m:
        eff_output_prefix = f"platodoomsocial/{social_m.group(1)}/{social_m.group(2)}"
        eff_vid = eff_vid or social_m.group(2)

    try:
        src_meta = gcs.head_object(valid_src)
    except GCSStorageError as exc:
        raise WatermarkError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

    if src_meta is None:
        raise WatermarkError(
            "SOURCE_VIDEO_NOT_FOUND",
            f"GCS video object '{valid_src}' was not found.",
            status_code=404,
            details={"object_path": valid_src},
        )

    custom_meta = src_meta.get("metadata") if isinstance(src_meta.get("metadata"), Mapping) else {}
    if not allow_double_watermark and str(custom_meta.get("platodoom_watermark") or "").lower() == WATERMARK_METADATA_MARKER:
        raise WatermarkError(
            "WATERMARK_ALREADY_APPLIED",
            f"GCS video '{src_basename}' already has '{WATERMARK_METADATA_MARKER}' metadata.",
            status_code=409,
            details={"object_path": valid_src},
        )

    existing_video_meta: Optional[Dict[str, Any]] = None
    social_meta_doc: Optional[Dict[str, Any]] = None
    if eff_output_prefix:
        try:
            existing_video_meta, _ = gcs.get_json(f"{eff_output_prefix}/video_meta.json", default=None)
        except Exception:
            existing_video_meta = None
        try:
            social_meta_doc, _ = gcs.get_json(f"{eff_output_prefix}/metadata.json", default=None)
        except Exception:
            social_meta_doc = None
        if isinstance(existing_video_meta, Mapping):
            eff_cid = eff_cid or (str(existing_video_meta.get("channel_id") or "").strip().lower() or None)
            eff_kind = eff_kind or (str(existing_video_meta.get("video_kind") or "").strip().lower() or None)
        if isinstance(social_meta_doc, Mapping):
            eff_cid = eff_cid or (str(social_meta_doc.get("channel_id") or "").strip().lower() or None)
            eff_kind = eff_kind or (str(social_meta_doc.get("video_kind") or "").strip().lower() or None)
        if (
            not allow_double_watermark
            and isinstance(existing_video_meta, Mapping)
            and bool(existing_video_meta.get("watermarked"))
        ):
            raise WatermarkError(
                "WATERMARK_ALREADY_APPLIED",
                f"Video '{eff_vid}' is already marked as watermarked in video_meta.json.",
                status_code=409,
                details={"object_path": valid_src, "video_id": eff_vid},
            )
    elif eff_kind in ("scene", "swap") and eff_cid and eff_vid:
        folder = "jobs" if eff_kind == "swap" else "episodes"
        meta_path = f"channels/{eff_cid}/{folder}/{eff_vid}/video_meta.json"
        try:
            existing_video_meta, _ = gcs.get_json(meta_path, default=None)
        except Exception:
            existing_video_meta = None
        if (
            not allow_double_watermark
            and isinstance(existing_video_meta, Mapping)
            and bool(existing_video_meta.get("watermarked"))
        ):
            raise WatermarkError(
                "WATERMARK_ALREADY_APPLIED",
                f"Video '{eff_vid}' is already marked as watermarked in video_meta.json.",
                status_code=409,
                details={"object_path": valid_src, "video_id": eff_vid},
            )

    tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_gcs_wm_"))
    try:
        try:
            os.chmod(str(tmp_dir), 0o700)
        except OSError:
            pass

        _check_cancelled(cancel_event)
        if progress_cb:
            progress_cb("downloading", f"Streaming {src_basename} from GCS...")

        ext = os.path.splitext(src_basename)[1].lower() or ".mp4"
        local_src = tmp_dir / f"source_input{ext}"
        gcs.download_to_path(valid_src, local_src)

        _check_cancelled(cancel_event)

        # Resolve logo locally or fetch studio_assets/platodoom_logo.png from GCS
        try:
            local_logo = resolve_logo_asset_path(repo_dir=repo_dir)
            if gcs.head_object(STUDIO_LOGO_OBJECT_PATH) is None:
                gcs.put_file_streaming(
                    STUDIO_LOGO_OBJECT_PATH,
                    local_logo,
                    content_type="image/png",
                    conflict_policy="replace",
                )
        except WatermarkError:
            logo_dl = tmp_dir / "platodoom_logo.png"
            try:
                gcs.download_to_path(STUDIO_LOGO_OBJECT_PATH, logo_dl)
                local_logo = logo_dl
            except Exception as exc:
                raise WatermarkError(
                    "WATERMARK_LOGO_MISSING",
                    f"PLATODOOM watermark logo missing locally and at gs://{gcs.bucket}/{STUDIO_LOGO_OBJECT_PATH}.",
                    status_code=500,
                ) from exc

        sibling_name = build_watermarked_sibling_filename(src_basename)
        local_out = tmp_dir / sibling_name

        try:
            wm_res = apply_platodoom_watermark(
                local_src,
                local_out,
                logo_path=local_logo,
                allow_double_watermark=allow_double_watermark,
                progress_cb=progress_cb,
            )
        except WatermarkError as exc:
            if exc.code == "ALREADY_WATERMARKED":
                raise WatermarkError(
                    "WATERMARK_ALREADY_APPLIED",
                    exc.message,
                    status_code=409,
                    details={"object_path": valid_src, **exc.details},
                ) from exc
            raise

        _check_cancelled(cancel_event)
        parent_prefix = os.path.dirname(valid_src)
        desired_out_path = f"{parent_prefix}/{sibling_name}" if parent_prefix else sibling_name

        if progress_cb:
            progress_cb("uploading", f"Uploading {sibling_name} to GCS...")

        uploaded_meta = gcs.put_file_streaming(
            desired_out_path,
            local_out,
            content_type="video/mp4",
            conflict_policy=conflict_policy,
            custom_metadata={
                "platodoom_watermark": WATERMARK_METADATA_MARKER,
                "source_object_path": valid_src,
            },
        )
        final_out_path = str(uploaded_meta["object_path"])

        web_pkg: Optional[Dict[str, Any]] = None
        if eff_kind in ("scene", "swap") and eff_cid and eff_vid:
            _check_cancelled(cancel_event)
            if progress_cb:
                progress_cb("packaging", "Generating web faststart MP4, non-black poster & updating catalog...")
            master_ref = (
                str(existing_video_meta.get("master_video_path"))
                if isinstance(existing_video_meta, Mapping) and existing_video_meta.get("master_video_path")
                else valid_src
            )
            eff_creator: Optional[str] = None
            eff_title: Optional[str] = None
            eff_description: Optional[str] = None
            if not isinstance(existing_video_meta, Mapping):
                manifest_rel = "swap_job.json" if eff_kind == "swap" else "episode.json"
                if eff_output_prefix:
                    manifest_path = f"{eff_output_prefix}/{manifest_rel}"
                else:
                    folder = "jobs" if eff_kind == "swap" else "episodes"
                    manifest_path = f"channels/{eff_cid}/{folder}/{eff_vid}/{manifest_rel}"
                try:
                    manifest_doc, _ = gcs.get_json(manifest_path, default=None)
                except Exception:
                    manifest_doc = None
                if isinstance(manifest_doc, Mapping):
                    eff_creator = manifest_doc.get("creator")
                    eff_title = manifest_doc.get("title")
                    eff_description = manifest_doc.get("description")
                elif isinstance(social_meta_doc, Mapping):
                    eff_creator = social_meta_doc.get("creator")
                    eff_title = social_meta_doc.get("title")
                    eff_description = social_meta_doc.get("description")
            eff_ch_title = (
                channel_title
                or (str(existing_video_meta.get("channel_title") or "") if isinstance(existing_video_meta, Mapping) else "")
                or eff_cid
            )
            eff_source = (
                "platodoomsocial"
                if eff_output_prefix
                else (str(existing_video_meta.get("source") or "studio") if isinstance(existing_video_meta, Mapping) else "studio")
            )
            web_pkg = package_rendered_video_for_web(
                gcs,
                local_master_or_active_mp4=local_out,
                channel_id=eff_cid,
                channel_title=eff_ch_title,
                video_id=eff_vid,
                video_kind=eff_kind,
                master_object_path=master_ref,
                watermarked_object_path=final_out_path,
                watermarked=True,
                source=eff_source,
                creator=eff_creator,
                title=eff_title,
                description=eff_description,
                gcs_output_prefix=eff_output_prefix,
            )

        if progress_cb:
            progress_cb("completed", f"Watermarked video saved to {uploaded_meta['gcs_uri']}")

        return {
            "ok": True,
            "source_object_path": valid_src,
            "source_gcs_uri": str(src_meta["gcs_uri"]),
            "output_object_path": final_out_path,
            "output_gcs_uri": str(uploaded_meta["gcs_uri"]),
            "output_id": encode_object_id(final_out_path),
            "output_name": os.path.basename(final_out_path),
            "generation": str(uploaded_meta["generation"]),
            "size_bytes": int(uploaded_meta["size"]),
            "width": int(wm_res["width"]),
            "height": int(wm_res["height"]),
            "fps": float(wm_res["fps"]),
            "duration_sec": float(wm_res["duration_sec"]),
            "has_audio": bool(wm_res["has_audio"]),
            "watermark_window_sec": float(wm_res["watermark_window_sec"]),
            "watermark_marker": WATERMARK_METADATA_MARKER,
            "elapsed_sec": round(time.perf_counter() - t0, 3),
            "web_package": web_pkg,
        }
    except WatermarkError:
        raise
    except GCSStorageError as exc:
        raise WatermarkError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc
    finally:
        shutil.rmtree(str(tmp_dir), ignore_errors=True)
