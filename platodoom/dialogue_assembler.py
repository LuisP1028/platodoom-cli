"""
platodoom/dialogue_assembler.py — Deterministic Local Multi-Line Clip Dialogue Assembler
for FS-043 Part 2 (§4.1–§4.3, §8.1, EC-05, EC-06, EC-07, EC-12).

Pure Python standard-library runtime orchestrating local 2-pass FFmpeg mixing/loudness/
true-peak limiting, pure-Python RIFF exact-sample verification, and GCS hash-verified
artifact caching (`clip_<tok>_master_48k.wav` & `clip_<tok>_guide_32k.wav`).
"""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from platodoom.channels import (
    AUDIO_LATENT_HZ,
    CHAINED_AUDIO_TOKENS_BY_FRAMES,
    CLIP_FPS,
    CLIP_NUM_FRAMES,
    CONTINUATION_OVERLAP_FRAMES,
    DIALOGUE_DEFAULT_LINE1_OFFSET_SEC,
    DIALOGUE_DEFAULT_TURN_GAP_SEC,
    DIALOGUE_DURATION_PROBE_TOLERANCE_SEC,
    DIALOGUE_GUIDE_SAMPLE_RATE,
    DIALOGUE_GUIDE_SAMPLES_PER_TOKEN,
    DIALOGUE_MASTER_SAMPLE_RATE,
    DIALOGUE_MASTER_SAMPLES_PER_TOKEN,
    DIALOGUE_MAX_GAIN_DB,
    DIALOGUE_MAX_LINES_PER_CLIP,
    DIALOGUE_MIN_GAIN_DB,
    DIALOGUE_TAIL_SAFETY_MARGIN_SEC,
    DIALOGUE_TRACK_SCHEMA_VERSION,
    STANDALONE_AUDIO_TOKENS_BY_FRAMES,
    VALID_DIALOGUE_AUDIO_POLICIES,
    VALID_DIALOGUE_SPEAKER_TYPES,
    VALID_DIALOGUE_TRACK_MODES,
    compute_dialogue_speech_spans,
    compute_dialogue_track_hash,
    effective_clip_visible_frames,
    format_clip_index_token,
    is_dialogue_track_locked,
    recommend_fitting_frame_tier,
    resolve_dialogue_timeline_spec,
    resolve_dialogue_track_speakers,
    resolve_room_acoustics_preset,
    validate_channel_id,
    validate_dialogue_track,
    validate_episode_manifest,
)
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.gcs_storage import FilmsGCSStore, GCSStorageError, validate_gcs_object_path

# ---------------------------------------------------------------------------
# Public DSP & Mastering Constants (Empirically Verified on Local FFmpeg 9.0.1)
# ---------------------------------------------------------------------------
DIALOGUE_TARGET_LUFS: float = -17.0
DIALOGUE_TRUE_PEAK_CEILING_DBFS: float = -1.5
# -1.8 dBFS sample ceiling guarantees 4x oversampled EBU R128 true peak <= -1.5 dBFS
# on BOTH 48 kHz master and 32 kHz resampled guide even under heavy transient limiting.
DIALOGUE_LIMITER_CEILING_LINEAR: float = 0.812831
DIALOGUE_FADE_SEC: float = 0.010
DIALOGUE_SILENCE_GATE_LUFS: float = -60.0
DIALOGUE_MIN_GAIN_APPLY_DB: float = -36.0
DIALOGUE_MAX_GAIN_APPLY_DB: float = 24.0
DIALOGUE_FFMPEG_TIMEOUT_SEC: float = 30.0

_EBUR128_INTEGRATED_RE = re.compile(
    r"Integrated\s+loudness:\s*\r?\n\s*I:\s*([+-]?(?:\d+(?:\.\d+)?|inf|nan))\s*LUFS",
    flags=re.IGNORECASE,
)
_EBUR128_TRUE_PEAK_RE = re.compile(
    r"True\s+peak:\s*\r?\n\s*Peak:\s*([+-]?(?:\d+(?:\.\d+)?|inf|nan))\s*dBFS",
    flags=re.IGNORECASE,
)

__all__ = [
    # Re-exported §4.1 / §4.2 schema symbols
    "AUDIO_LATENT_HZ",
    "CHAINED_AUDIO_TOKENS_BY_FRAMES",
    "DIALOGUE_DEFAULT_LINE1_OFFSET_SEC",
    "DIALOGUE_DEFAULT_TURN_GAP_SEC",
    "DIALOGUE_DURATION_PROBE_TOLERANCE_SEC",
    "DIALOGUE_GUIDE_SAMPLE_RATE",
    "DIALOGUE_GUIDE_SAMPLES_PER_TOKEN",
    "DIALOGUE_MASTER_SAMPLE_RATE",
    "DIALOGUE_MASTER_SAMPLES_PER_TOKEN",
    "DIALOGUE_MAX_GAIN_DB",
    "DIALOGUE_MAX_LINES_PER_CLIP",
    "DIALOGUE_MIN_GAIN_DB",
    "DIALOGUE_TAIL_SAFETY_MARGIN_SEC",
    "DIALOGUE_TRACK_SCHEMA_VERSION",
    "STANDALONE_AUDIO_TOKENS_BY_FRAMES",
    "VALID_DIALOGUE_AUDIO_POLICIES",
    "VALID_DIALOGUE_SPEAKER_TYPES",
    "VALID_DIALOGUE_TRACK_MODES",
    "compute_dialogue_speech_spans",
    "compute_dialogue_track_hash",
    "is_dialogue_track_locked",
    "recommend_fitting_frame_tier",
    "resolve_dialogue_timeline_spec",
    "resolve_dialogue_track_speakers",
    "resolve_room_acoustics_preset",
    "validate_dialogue_track",
    # Local DSP & GCS assembly symbols
    "DIALOGUE_FADE_SEC",
    "DIALOGUE_FFMPEG_TIMEOUT_SEC",
    "DIALOGUE_LIMITER_CEILING_LINEAR",
    "DIALOGUE_MAX_GAIN_APPLY_DB",
    "DIALOGUE_MIN_GAIN_APPLY_DB",
    "DIALOGUE_SILENCE_GATE_LUFS",
    "DIALOGUE_TARGET_LUFS",
    "DIALOGUE_TRUE_PEAK_CEILING_DBFS",
    "align_sample_count_800",
    "align_wav_32k_to_800_samples",
    "assemble_clip_dialogue_track",
    "ensure_episode_dialogue_tracks_assembled",
    "mix_dialogue_wavs_local",
    "probe_audio_file_exact",
]


# ---------------------------------------------------------------------------
# FS-046 EC-10 Exact 800-Sample 32 kHz AudioVAE Alignment (`crop_input=False`)
# ---------------------------------------------------------------------------
def align_sample_count_800(sample_count: int) -> int:
    """
    Rounds a positive sample count UP to the nearest exact multiple of
    `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN` (`800` samples @ 32 kHz = 1 AudioVAE token @ 40 Hz).
    """
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count <= 0:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"sample_count must be a positive integer (got {sample_count!r}).",
            status_code=400,
            details={"sample_count": repr(sample_count)},
        )
    step = DIALOGUE_GUIDE_SAMPLES_PER_TOKEN
    return ((sample_count + step - 1) // step) * step


def align_wav_32k_to_800_samples(
    input_wav_path: Union[Path, str],
    output_wav_path: Union[Path, str],
) -> Dict[str, Any]:
    """
    Pure-stdlib RIFF PCM 32 kHz WAV tail-padder enforcing exact 800-sample alignment
    with `crop_input=False` parity (0 leading samples dropped, eliminating upstream's
    12.5 ms leading-sample crop, FS-046 §4, EC-10).
    Supports in-place paths atomically and re-probes via `probe_audio_file_exact`.
    """
    in_path = Path(input_wav_path)
    out_path = Path(output_wav_path)
    if not in_path.is_file():
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"Input 32 kHz WAV file does not exist: '{in_path}'.",
            status_code=400,
            details={"input_path": str(in_path)},
        )
    file_size = int(in_path.stat().st_size)
    if file_size < 44:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"Input WAV file '{in_path.name}' is too small ({file_size} bytes) to be a valid RIFF PCM WAV.",
            status_code=400,
            details={"input_path": str(in_path), "size_bytes": file_size},
        )

    audio_fmt: Optional[int] = None
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    block_align: Optional[int] = None
    bits_per_sample: Optional[int] = None
    pcm_data: Optional[bytes] = None

    try:
        with open(in_path, "rb") as fh:
            hdr = fh.read(12)
            if len(hdr) != 12 or hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
                raise FilmsValidationError(
                    "INVALID_AUDIO_ALIGNMENT_INPUT",
                    f"Input file '{in_path.name}' is not a RIFF WAVE file.",
                    status_code=400,
                    details={"input_path": str(in_path)},
                )
            offset = 12
            while offset + 8 <= file_size:
                fh.seek(offset)
                chdr = fh.read(8)
                if len(chdr) < 8:
                    break
                cid_bytes = chdr[:4]
                csize = struct.unpack("<I", chdr[4:8])[0]
                cstart = offset + 8
                if cid_bytes == b"fmt ":
                    if csize < 16 or cstart + 16 > file_size:
                        raise FilmsValidationError(
                            "INVALID_AUDIO_ALIGNMENT_INPUT",
                            f"Corrupt WAV '{in_path.name}': truncated 'fmt ' chunk.",
                            status_code=400,
                            details={"input_path": str(in_path)},
                        )
                    audio_fmt, channels, sample_rate, _byte_rate, block_align, bits_per_sample = struct.unpack(
                        "<HHIIHH", fh.read(16)
                    )
                elif cid_bytes == b"data":
                    if cstart + csize > file_size:
                        raise FilmsValidationError(
                            "INVALID_AUDIO_ALIGNMENT_INPUT",
                            f"Corrupt WAV '{in_path.name}': truncated 'data' chunk.",
                            status_code=400,
                            details={"input_path": str(in_path)},
                        )
                    pcm_data = fh.read(csize)
                step_b = csize + (csize & 1)
                if step_b == 0 and cid_bytes == b"\x00\x00\x00\x00":
                    break
                offset = cstart + step_b
    except FilmsValidationError:
        raise
    except OSError as exc:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"Unable to read WAV '{in_path.name}': {exc}",
            status_code=400,
            details={"input_path": str(in_path)},
        ) from exc

    if audio_fmt != 1:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"align_wav_32k_to_800_samples requires uncompressed RIFF PCM WAV (audio_format=1; got {audio_fmt!r}).",
            status_code=400,
            details={"input_path": str(in_path), "audio_format": audio_fmt},
        )
    if sample_rate != DIALOGUE_GUIDE_SAMPLE_RATE:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"align_wav_32k_to_800_samples requires sample_rate={DIALOGUE_GUIDE_SAMPLE_RATE} Hz (got {sample_rate!r}).",
            status_code=400,
            details={"input_path": str(in_path), "sample_rate": sample_rate},
        )
    if bits_per_sample not in (16, 24, 32):
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"align_wav_32k_to_800_samples requires PCM bits_per_sample in (16, 24, 32) (got {bits_per_sample!r}).",
            status_code=400,
            details={"input_path": str(in_path), "bits_per_sample": bits_per_sample},
        )
    if channels is None or channels < 1 or channels > 8 or pcm_data is None:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"Invalid WAV stream metadata in '{in_path.name}' (channels={channels!r}).",
            status_code=400,
            details={"input_path": str(in_path), "channels": channels},
        )

    eff_align = block_align if (block_align is not None and block_align > 0) else (channels * (bits_per_sample // 8))
    if eff_align <= 0 or (len(pcm_data) % eff_align) != 0 or len(pcm_data) == 0:
        raise FilmsValidationError(
            "INVALID_AUDIO_ALIGNMENT_INPUT",
            f"Invalid PCM data length ({len(pcm_data)} bytes) for block_align={eff_align} in '{in_path.name}'.",
            status_code=400,
            details={"input_path": str(in_path), "data_bytes": len(pcm_data), "block_align": eff_align},
        )

    in_samples = len(pcm_data) // eff_align
    out_samples = align_sample_count_800(in_samples)
    padded_samples = out_samples - in_samples
    out_pcm = pcm_data + (b"\x00" * (padded_samples * eff_align))
    out_data_size = len(out_pcm)
    out_byte_rate = sample_rate * eff_align
    riff_size = 36 + out_data_size
    wav_header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        riff_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        out_byte_rate,
        eff_align,
        bits_per_sample,
        b"data",
        out_data_size,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".align800_", suffix=".wav", dir=str(out_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as out_fh:
            out_fh.write(wav_header)
            out_fh.write(out_pcm)
            out_fh.flush()
            os.fsync(out_fh.fileno())
        os.replace(str(tmp_path), str(out_path))
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise

    verified = probe_audio_file_exact(out_path)
    if (
        verified["source"] != "wav_riff"
        or verified["sample_rate"] != DIALOGUE_GUIDE_SAMPLE_RATE
        or verified["sample_count"] != out_samples
        or (verified["sample_count"] % DIALOGUE_GUIDE_SAMPLES_PER_TOKEN) != 0
    ):
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH",
            (
                f"Post-alignment RIFF verification failed for '{out_path.name}': "
                f"got {verified['sample_count']} samples @ {verified['sample_rate']} Hz, expected {out_samples}."
            ),
            status_code=500,
        )

    return {
        "ok": True,
        "input_sample_count": in_samples,
        "output_sample_count": out_samples,
        "padded_samples": padded_samples,
        "sample_rate": DIALOGUE_GUIDE_SAMPLE_RATE,
        "channels": int(channels),
        "bits_per_sample": int(bits_per_sample),
        "audio_tokens": out_samples // DIALOGUE_GUIDE_SAMPLES_PER_TOKEN,
        "crop_input": False,
        "output_path": str(out_path),
    }


# ---------------------------------------------------------------------------
# Pure-Stdlib Exact RIFF WAV & ffprobe Audio Probing
# ---------------------------------------------------------------------------
def probe_audio_file_exact(
    path: Path,
    *,
    ffprobe_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Measures exact unrounded audio duration, sample count, sample rate, channel count,
    and bit depth directly from disk:
      - Fast path: pure-Python streaming RIFF WAV chunk parser (zero full-file RAM read,
        handles extended/non-44-byte headers, odd-byte padding, and verifies non-truncation).
      - Fallback: `ffprobe` JSON metadata inspection for non-WAV formats (FLAC/MP3/M4A).
    Raises `FilmsValidationError("DIALOGUE_AUDIO_CORRUPT", status_code=400)` on empty,
    truncated, zero-duration, or unreadable audio files.
    """
    p = Path(path)
    if not p.is_file():
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Dialogue audio file does not exist: '{p}'.",
            status_code=400,
            details={"path": str(p)},
        )
    file_size = int(p.stat().st_size)
    if file_size <= 0:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Dialogue audio file '{p.name}' is empty (0 bytes).",
            status_code=400,
            details={"path": str(p), "size_bytes": 0},
        )

    try:
        with open(p, "rb") as fh:
            header = fh.read(12)
            if len(header) == 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
                channels: Optional[int] = None
                sample_rate: Optional[int] = None
                byte_rate: Optional[int] = None
                block_align: Optional[int] = None
                bits_per_sample: Optional[int] = None
                data_chunk_size: Optional[int] = None

                offset = 12
                while offset + 8 <= file_size:
                    fh.seek(offset)
                    chunk_hdr = fh.read(8)
                    if len(chunk_hdr) < 8:
                        break
                    chunk_id = chunk_hdr[:4]
                    chunk_size = struct.unpack("<I", chunk_hdr[4:8])[0]
                    chunk_start = offset + 8

                    if chunk_id == b"fmt ":
                        if chunk_size < 16 or chunk_start + 16 > file_size:
                            raise FilmsValidationError(
                                "DIALOGUE_AUDIO_CORRUPT",
                                f"Corrupted WAV file '{p.name}': truncated 'fmt ' chunk.",
                                status_code=400,
                                details={"path": str(p)},
                            )
                        fmt_bytes = fh.read(16)
                        audio_fmt, channels, sample_rate, byte_rate, block_align, bits_per_sample = struct.unpack(
                            "<HHIIHH", fmt_bytes
                        )
                        if audio_fmt not in (1, 3, 0xFFFE):
                            # Compressed WAV payload -> let ffprobe handle below
                            data_chunk_size = None
                            channels = None
                            break
                    elif chunk_id == b"data":
                        if chunk_start + chunk_size > file_size:
                            raise FilmsValidationError(
                                "DIALOGUE_AUDIO_CORRUPT",
                                (
                                    f"Corrupted WAV file '{p.name}': 'data' chunk declares {chunk_size} bytes "
                                    f"but only {max(0, file_size - chunk_start)} bytes remain."
                                ),
                                status_code=400,
                                details={"path": str(p), "declared_data_bytes": chunk_size, "file_size": file_size},
                            )
                        data_chunk_size = chunk_size

                    step = chunk_size + (chunk_size & 1)
                    if step == 0 and chunk_id == b"\x00\x00\x00\x00":
                        break
                    offset = chunk_start + step

                if channels is not None:
                    if (
                        sample_rate is None
                        or byte_rate is None
                        or byte_rate <= 0
                        or data_chunk_size is None
                        or data_chunk_size <= 0
                        or channels < 1
                        or channels > 8
                        or sample_rate < 8000
                    ):
                        raise FilmsValidationError(
                            "DIALOGUE_AUDIO_CORRUPT",
                            f"Corrupted WAV file '{p.name}': invalid or empty 'fmt '/'data' metadata.",
                            status_code=400,
                            details={"path": str(p)},
                        )
                    eff_align = (
                        block_align
                        if (block_align is not None and block_align > 0)
                        else (channels * max(1, (bits_per_sample or 16) // 8))
                    )
                    if eff_align <= 0 or (data_chunk_size // eff_align) <= 0:
                        raise FilmsValidationError(
                            "DIALOGUE_AUDIO_CORRUPT",
                            f"Corrupted WAV file '{p.name}': zero audio samples.",
                            status_code=400,
                            details={"path": str(p)},
                        )
                    sample_count = int(data_chunk_size // eff_align)
                    duration_sec = float(data_chunk_size) / float(byte_rate)
                    return {
                        "duration_sec": duration_sec,
                        "sample_count": sample_count,
                        "sample_rate": int(sample_rate),
                        "channels": int(channels),
                        "bits_per_sample": int(bits_per_sample or 16),
                        "source": "wav_riff",
                    }
    except FilmsValidationError:
        raise
    except OSError as exc:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Unable to read dialogue audio file '{p.name}': {exc}",
            status_code=400,
            details={"path": str(p)},
        ) from exc

    # Fallback: ffprobe for non-WAV formats (FLAC, MP3, M4A, compressed WAV)
    probe_exe = ffprobe_bin or shutil.which("ffprobe")
    if not probe_exe:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Cannot probe non-PCM audio file '{p.name}': 'ffprobe' binary not found on PATH.",
            status_code=400,
            details={"path": str(p)},
        )

    cmd = [
        probe_exe,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=sample_rate,channels,duration,nb_samples,bits_per_sample:format=duration",
        "-of",
        "json",
        str(p),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"ffprobe failed inspecting '{p.name}': {exc}",
            status_code=400,
            details={"path": str(p)},
        ) from exc

    if proc.returncode != 0:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Dialogue audio file '{p.name}' is unreadable or corrupt (ffprobe rc={proc.returncode}): {proc.stderr.strip()[:300]}",
            status_code=400,
            details={"path": str(p), "returncode": proc.returncode},
        )

    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"ffprobe returned invalid JSON for '{p.name}'.",
            status_code=400,
            details={"path": str(p)},
        ) from exc

    streams = payload.get("streams") if isinstance(payload, Mapping) else None
    fmt = payload.get("format") if isinstance(payload, Mapping) else None
    stream0 = streams[0] if (isinstance(streams, list) and streams and isinstance(streams[0], Mapping)) else {}
    try:
        sr = int(stream0.get("sample_rate") or 0)
        ch = int(stream0.get("channels") or 0)
        raw_dur = stream0.get("duration") or (fmt.get("duration") if isinstance(fmt, Mapping) else None)
        dur = float(raw_dur) if raw_dur is not None else 0.0
        raw_nb = stream0.get("nb_samples")
        nb_samples = int(raw_nb) if (raw_nb is not None and str(raw_nb).strip().isdigit()) else None
        raw_bps = stream0.get("bits_per_sample")
        bps = int(raw_bps) if (raw_bps is not None and int(raw_bps) > 0) else None
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Corrupted audio metadata in '{p.name}': {exc}",
            status_code=400,
            details={"path": str(p)},
        ) from exc

    if sr < 8000 or ch < 1 or not math.isfinite(dur) or dur <= 0.0:
        raise FilmsValidationError(
            "DIALOGUE_AUDIO_CORRUPT",
            f"Audio file '{p.name}' has invalid audio stream properties (sr={sr}, ch={ch}, duration={dur}).",
            status_code=400,
            details={"path": str(p), "sample_rate": sr, "channels": ch, "duration_sec": dur},
        )
    sample_count = nb_samples if (nb_samples is not None and nb_samples > 0) else int(round(dur * sr))
    return {
        "duration_sec": dur,
        "sample_count": int(sample_count),
        "sample_rate": sr,
        "channels": ch,
        "bits_per_sample": bps,
        "source": "ffprobe",
    }


# ---------------------------------------------------------------------------
# EBU R128 Stderr Parser & Deterministic 2-Pass FFmpeg Filtergraph Builders
# ---------------------------------------------------------------------------
def _parse_ebur128_summary(stderr_text: str) -> Tuple[Optional[float], Optional[float]]:
    """
    Extracts final `(integrated_lufs, true_peak_dbfs)` from FFmpeg `ebur128=peak=true`
    summary stderr, returning `None` gracefully for `-inf` / `nan` / absent entries.
    """
    text = str(stderr_text or "")

    def _parse_last(pattern: re.Pattern[str]) -> Optional[float]:
        matches = pattern.findall(text)
        if not matches:
            return None
        try:
            val = float(matches[-1])
        except (TypeError, ValueError):
            return None
        return val if math.isfinite(val) else None

    return _parse_last(_EBUR128_INTEGRATED_RE), _parse_last(_EBUR128_TRUE_PEAK_RE)


def _build_pass1_filtergraph(
    line_specs: Sequence[Mapping[str, Any]],
    *,
    master_sample_count: int,
) -> str:
    """
    Builds Pass 1 FFmpeg `filter_complex` string:
      - Exact `N_master_48k` silent 48 kHz stereo base canvas (`anullsrc`)
      - Per-line resampling via built-in `swr` (`aresample=48000` — NEVER `resampler=soxr`),
        48 kHz stereo float homogenization, per-line `gain_db`, `10 ms` click-free edge fades,
        and sample-exact `adelay={delay_s}S|{delay_s}S` placement
      - Unity-sum `amix=inputs={K+1}:duration=first:dropout_transition=0:normalize=0` (EC-07)
      - Simultaneous `asplit=2` emitting float pre-mix `[outmix]` + `ebur128=peak=true` `[mnull]`
    """
    n48 = int(master_sample_count)
    parts: List[str] = [
        f"anullsrc=r={DIALOGUE_MASTER_SAMPLE_RATE}:cl=stereo,atrim=end_sample={n48},asetpts=PTS-STARTPTS[base]"
    ]
    mix_labels: List[str] = ["[base]"]

    for i, spec in enumerate(line_specs):
        dur_i = float(spec["duration_sec"])
        gain_db = float(spec.get("gain_db") or 0.0)
        start_sec = float(spec.get("start_offset_sec") or 0.0)
        fade_d = min(DIALOGUE_FADE_SEC, max(0.0005, dur_i / 4.0))
        fade_out_st = max(0.0, dur_i - fade_d)
        delay_s = max(0, int(round(start_sec * DIALOGUE_MASTER_SAMPLE_RATE)))
        parts.append(
            f"[{i}:a]aresample={DIALOGUE_MASTER_SAMPLE_RATE},"
            f"aformat=sample_fmts=fltp:sample_rates={DIALOGUE_MASTER_SAMPLE_RATE}:channel_layouts=stereo,"
            f"volume={gain_db:.4f}dB,"
            f"afade=t=in:st=0:d={fade_d:.6f},"
            f"afade=t=out:st={fade_out_st:.6f}:d={fade_d:.6f},"
            f"adelay={delay_s}S|{delay_s}S[l{i}]"
        )
        mix_labels.append(f"[l{i}]")

    parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        f"apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS,"
        f"asplit=2[outmix][meas];"
        f"[meas]ebur128=peak=true[mnull]"
    )
    return ";".join(parts)


def _build_pass2_filtergraph(
    *,
    applied_gain_db: float,
    master_sample_count: int,
    guide_sample_count: int,
) -> str:
    """
    Builds Pass 2 FFmpeg `filter_complex` string:
      - Linear scalar loudness normalization (`volume={applied_gain_db}dB`) to `-17.0 LUFS`
      - Zero-drift transparent lookahead limiter (`alimiter=limit=0.812831:level=false:latency=true:attack=5:release=50`)
        guaranteeing `TP <= -1.5 dBFS` on 48 kHz master AND post-resample 32 kHz guide
      - Exact sample-count lock on `[m48]` (`T_aud * 1200`) and `[g32]` (`T_aud * 800`)
      - Simultaneous post-master `ebur128=peak=true` verification on `[meas48]`
    """
    n48 = int(master_sample_count)
    n32 = int(guide_sample_count)
    return (
        f"[0:a]volume={applied_gain_db:.6f}dB,"
        f"alimiter=limit={DIALOGUE_LIMITER_CEILING_LINEAR:.6f}:level=false:latency=true:attack=5:release=50,"
        f"apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS,"
        f"asplit=3[m48][to32][meas48];"
        f"[to32]aresample={DIALOGUE_GUIDE_SAMPLE_RATE},"
        f"aformat=sample_rates={DIALOGUE_GUIDE_SAMPLE_RATE}:channel_layouts=stereo,"
        f"alimiter=limit={DIALOGUE_LIMITER_CEILING_LINEAR:.6f}:level=false:latency=true:attack=5:release=50,"
        f"apad=whole_len={n32},atrim=end_sample={n32},asetpts=PTS-STARTPTS[g32];"
        f"[meas48]ebur128=peak=true[mnull]"
    )


def _compute_linear_normalization_gain_db(pre_lufs: Optional[float]) -> float:
    """Computes guarded linear gain to target `-17.0 LUFS`, returning `0.0 dB` on digital silence."""
    if pre_lufs is None or not math.isfinite(pre_lufs) or pre_lufs <= DIALOGUE_SILENCE_GATE_LUFS:
        return 0.0
    delta = DIALOGUE_TARGET_LUFS - float(pre_lufs)
    return max(DIALOGUE_MIN_GAIN_APPLY_DB, min(DIALOGUE_MAX_GAIN_APPLY_DB, delta))


# ---------------------------------------------------------------------------
# Deterministic Local 2-Pass FFmpeg Mixer & Exact-Sample Verifier
# ---------------------------------------------------------------------------
def mix_dialogue_wavs_local(
    line_entries: Sequence[Mapping[str, Any]],
    *,
    timeline_spec: Mapping[str, Any],
    out_master_48k_path: Path,
    out_guide_32k_path: Path,
    tmp_dir: Path,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes deterministic 2-pass local FFmpeg mastering:
      - Pass 1: Resample/homogenize heterogeneous inputs -> 48 kHz stereo float pre-mix + EBU R128 probe.
      - Pass 2: Apply clamped linear loudness gain + `-1.8 dBFS` zero-drift true-peak limiter ->
        bit-exact `48 kHz` 16-bit stereo master (`T_aud * 1200`), `32 kHz` 16-bit stereo guide
        (`T_aud * 800`, `% 800 == 0`), and post-master EBU R128 telemetry.
      - Pure-Python RIFF verification on both output WAVs (fail fast `DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH`).
    """
    exe = ffmpeg_bin or shutil.which("ffmpeg")
    if not exe:
        raise FilmsError(
            "FFMPEG_UNAVAILABLE",
            "Local 'ffmpeg' binary is not installed or not found on PATH; cannot assemble clip dialogue track.",
            status_code=503,
        )

    entries = [dict(e) for e in (line_entries or ()) if isinstance(e, Mapping)]
    if not entries:
        raise FilmsValidationError(
            "DIALOGUE_TRACK_EMPTY",
            "mix_dialogue_wavs_local requires at least 1 dialogue line entry.",
            status_code=400,
        )

    master_samples = int(timeline_spec["master_sample_count"])
    guide_samples = int(timeline_spec["guide_sample_count"])
    if guide_samples <= 0 or (guide_samples % DIALOGUE_GUIDE_SAMPLES_PER_TOKEN) != 0:
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH",
            f"Invalid target guide_sample_count={guide_samples} (must be positive multiple of {DIALOGUE_GUIDE_SAMPLES_PER_TOKEN}).",
            status_code=500,
        )

    out_master = Path(out_master_48k_path)
    out_guide = Path(out_guide_32k_path)
    out_master.parent.mkdir(parents=True, exist_ok=True)
    out_guide.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tmp_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    pre_mix_path = work_dir / "_pre_mix_48k_f32.wav"

    t0 = time.perf_counter()

    # Pass 1: Mix & measure EBU R128 integrated loudness
    fg1 = _build_pass1_filtergraph(entries, master_sample_count=master_samples)
    cmd1: List[str] = [exe, "-hide_banner", "-nostdin", "-y"]
    for entry in entries:
        cmd1.extend(["-i", str(entry["local_path"])])
    cmd1.extend(
        [
            "-filter_complex",
            fg1,
            "-map",
            "[outmix]",
            "-c:a",
            "pcm_f32le",
            "-ar",
            str(DIALOGUE_MASTER_SAMPLE_RATE),
            "-ac",
            "2",
            str(pre_mix_path),
            "-map",
            "[mnull]",
            "-f",
            "null",
            "-",
        ]
    )
    try:
        p1 = subprocess.run(
            cmd1,
            capture_output=True,
            text=True,
            timeout=DIALOGUE_FFMPEG_TIMEOUT_SEC,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_FFMPEG_FAILED",
            f"FFmpeg Pass 1 failed or timed out during clip dialogue assembly: {exc}",
            status_code=500,
        ) from exc

    if p1.returncode != 0 or not pre_mix_path.is_file():
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_FFMPEG_FAILED",
            f"FFmpeg Pass 1 failed (rc={p1.returncode}): {p1.stderr.strip()[-600:]}",
            status_code=500,
            details={"pass": 1, "returncode": p1.returncode},
        )

    pre_lufs, _pre_tp = _parse_ebur128_summary(p1.stderr)
    applied_gain_db = _compute_linear_normalization_gain_db(pre_lufs)

    # Pass 2: Normalize, true-peak limit, write 48k master + 32k guide, and verify post-LUFS/TP
    fg2 = _build_pass2_filtergraph(
        applied_gain_db=applied_gain_db,
        master_sample_count=master_samples,
        guide_sample_count=guide_samples,
    )
    cmd2: List[str] = [
        exe,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i",
        str(pre_mix_path),
        "-filter_complex",
        fg2,
        "-map",
        "[m48]",
        "-c:a",
        "pcm_s16le",
        "-ar",
        str(DIALOGUE_MASTER_SAMPLE_RATE),
        "-ac",
        "2",
        str(out_master),
        "-map",
        "[g32]",
        "-c:a",
        "pcm_s16le",
        "-ar",
        str(DIALOGUE_GUIDE_SAMPLE_RATE),
        "-ac",
        "2",
        str(out_guide),
        "-map",
        "[mnull]",
        "-f",
        "null",
        "-",
    ]
    try:
        p2 = subprocess.run(
            cmd2,
            capture_output=True,
            text=True,
            timeout=DIALOGUE_FFMPEG_TIMEOUT_SEC,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_FFMPEG_FAILED",
            f"FFmpeg Pass 2 failed or timed out during clip dialogue assembly: {exc}",
            status_code=500,
        ) from exc

    if p2.returncode != 0 or not out_master.is_file() or not out_guide.is_file():
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_FFMPEG_FAILED",
            f"FFmpeg Pass 2 failed (rc={p2.returncode}): {p2.stderr.strip()[-600:]}",
            status_code=500,
            details={"pass": 2, "returncode": p2.returncode},
        )

    measured_lufs, measured_tp = _parse_ebur128_summary(p2.stderr)
    assembly_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Pure-Python RIFF exact-sample verification on BOTH output WAVs (fail fast on any drift)
    try:
        master_probe = probe_audio_file_exact(out_master)
        guide_probe = probe_audio_file_exact(out_guide)
    except FilmsValidationError as exc:
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH",
            f"Assembled dialogue WAV failed RIFF verification: {exc.message}",
            status_code=500,
        ) from exc

    if (
        master_probe["source"] != "wav_riff"
        or master_probe["sample_rate"] != DIALOGUE_MASTER_SAMPLE_RATE
        or master_probe["channels"] != 2
        or master_probe["bits_per_sample"] != 16
        or master_probe["sample_count"] != master_samples
    ):
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH",
            (
                f"Assembled 48 kHz master WAV contract mismatch: got sr={master_probe['sample_rate']}, "
                f"ch={master_probe['channels']}, bps={master_probe['bits_per_sample']}, "
                f"samples={master_probe['sample_count']}; expected 48000 Hz, 2 ch, 16-bit, {master_samples} samples."
            ),
            status_code=500,
            details={"actual": master_probe, "expected_samples": master_samples},
        )

    if (
        guide_probe["source"] != "wav_riff"
        or guide_probe["sample_rate"] != DIALOGUE_GUIDE_SAMPLE_RATE
        or guide_probe["channels"] != 2
        or guide_probe["bits_per_sample"] != 16
        or guide_probe["sample_count"] != guide_samples
        or (guide_probe["sample_count"] % DIALOGUE_GUIDE_SAMPLES_PER_TOKEN) != 0
    ):
        raise FilmsError(
            "DIALOGUE_ASSEMBLY_SAMPLE_MISMATCH",
            (
                f"Assembled 32 kHz guide WAV contract mismatch: got sr={guide_probe['sample_rate']}, "
                f"ch={guide_probe['channels']}, bps={guide_probe['bits_per_sample']}, "
                f"samples={guide_probe['sample_count']}; expected 32000 Hz, 2 ch, 16-bit, {guide_samples} samples."
            ),
            status_code=500,
            details={"actual": guide_probe, "expected_samples": guide_samples},
        )

    return {
        "master_sample_count": master_samples,
        "guide_sample_count": guide_samples,
        "guide_audio_tokens": guide_samples // DIALOGUE_GUIDE_SAMPLES_PER_TOKEN,
        "crop_input": False,
        "pre_lufs": round(pre_lufs, 3) if pre_lufs is not None else None,
        "applied_gain_db": round(applied_gain_db, 4),
        "measured_lufs": round(measured_lufs, 3) if measured_lufs is not None else None,
        "measured_true_peak_dbfs": round(measured_tp, 3) if measured_tp is not None else None,
        "assembly_ms": assembly_ms,
    }


# ---------------------------------------------------------------------------
# GCS Hash-Verified Cache & End-to-End Clip / Episode Assembly Coordinators
# ---------------------------------------------------------------------------
def _check_gcs_dialogue_cache(
    gcs_store: FilmsGCSStore,
    *,
    master_gcs_path: str,
    guide_gcs_path: str,
    expected_hash: str,
    expected_master_samples: int,
    expected_guide_samples: int,
) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """
    Verifies ALL 6 GCS dialogue cache invariants via `head_object`:
      1. Both `master_48k.wav` and `guide_32k.wav` exist.
      2. Both custom metadata maps carry exact `dialogue_track_hash == expected_hash`.
      3. Both carry exact `expected_sample_count` (`T_aud * 1200` and `T_aud * 800`).
      4. Both carry exact `sample_rate` (`48000` and `32000`).
      5. Both carry `channels == "2"`.
      6. Both byte sizes satisfy `size_bytes >= expected_samples * 4 + 44` (16-bit stereo PCM WAV).
    """
    master_meta = gcs_store.head_object(master_gcs_path)
    if master_meta is None:
        return None
    guide_meta = gcs_store.head_object(guide_gcs_path)
    if guide_meta is None:
        return None

    m_cm = master_meta.get("metadata") if isinstance(master_meta.get("metadata"), Mapping) else {}
    g_cm = guide_meta.get("metadata") if isinstance(guide_meta.get("metadata"), Mapping) else {}
    m_size = int(master_meta.get("size_bytes") or master_meta.get("size") or 0)
    g_size = int(guide_meta.get("size_bytes") or guide_meta.get("size") or 0)

    if (
        str(m_cm.get("dialogue_track_hash") or "") != expected_hash
        or str(g_cm.get("dialogue_track_hash") or "") != expected_hash
        or str(m_cm.get("expected_sample_count") or "") != str(int(expected_master_samples))
        or str(g_cm.get("expected_sample_count") or "") != str(int(expected_guide_samples))
        or str(m_cm.get("sample_rate") or "") != str(DIALOGUE_MASTER_SAMPLE_RATE)
        or str(g_cm.get("sample_rate") or "") != str(DIALOGUE_GUIDE_SAMPLE_RATE)
        or str(m_cm.get("channels") or "") != "2"
        or str(g_cm.get("channels") or "") != "2"
        or m_size < (int(expected_master_samples) * 4 + 44)
        or g_size < (int(expected_guide_samples) * 4 + 44)
    ):
        return None

    return master_meta, guide_meta


def _parse_optional_float_meta(meta: Mapping[str, Any], key: str) -> Optional[float]:
    cm = meta.get("metadata") if isinstance(meta.get("metadata"), Mapping) else {}
    raw = cm.get(key)
    if raw is None or not str(raw).strip():
        return None
    try:
        v = float(raw)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _build_dialogue_artifact_paths(
    *,
    channel_id: str,
    episode_id: str,
    clip_index: int,
    gcs_output_prefix: Optional[str] = None,
) -> Tuple[str, str]:
    tok = format_clip_index_token(int(clip_index))
    clean_prefix = str(gcs_output_prefix or "").strip().strip("/")
    base = clean_prefix if clean_prefix else f"channels/{channel_id}/episodes/{episode_id}"
    master_path = validate_gcs_object_path(f"{base}/dialogue/clip_{tok}_master_48k.wav")
    guide_path = validate_gcs_object_path(f"{base}/dialogue/clip_{tok}_guide_32k.wav")
    return master_path, guide_path


def _resolve_target_frames_and_continuation(
    *,
    target_frame_count: Optional[int],
    num_frames: Optional[int],
    chain_from_previous: bool,
    continuation: Optional[Mapping[str, Any]],
) -> Tuple[int, Optional[Dict[str, Any]], Dict[str, Any]]:
    is_chained = bool(chain_from_previous)
    eff_cont: Optional[Dict[str, Any]] = dict(continuation) if isinstance(continuation, Mapping) else None

    if target_frame_count is not None:
        if isinstance(target_frame_count, bool) or not isinstance(target_frame_count, int):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
                f"target_frame_count must be an integer; got {target_frame_count!r}.",
                status_code=400,
            )
        timeline_spec = resolve_dialogue_timeline_spec(target_frame_count, chain_from_previous=is_chained)
        if num_frames is not None:
            eff_from_num = effective_clip_visible_frames(
                int(num_frames),
                chain_from_previous=is_chained,
                continuation=eff_cont,
            )
            if eff_from_num != target_frame_count:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
                    (
                        f"target_frame_count ({target_frame_count}) conflicts with num_frames={num_frames} "
                        f"(visible frames={eff_from_num}, chain_from_previous={is_chained})."
                    ),
                    status_code=400,
                )
            eff_num_frames = int(num_frames)
        else:
            eff_num_frames = int(target_frame_count)
            if is_chained and eff_cont is None:
                eff_cont = {
                    "overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                    "extension_frames": int(target_frame_count),
                    "window_frames": CONTINUATION_OVERLAP_FRAMES + int(target_frame_count),
                }
        return eff_num_frames, eff_cont, timeline_spec

    eff_num_frames = int(num_frames) if num_frames is not None else CLIP_NUM_FRAMES
    eff_target = effective_clip_visible_frames(
        eff_num_frames,
        chain_from_previous=is_chained,
        continuation=eff_cont,
    )
    timeline_spec = resolve_dialogue_timeline_spec(eff_target, chain_from_previous=is_chained)
    return eff_num_frames, eff_cont, timeline_spec


def assemble_clip_dialogue_track(
    gcs_store: FilmsGCSStore,
    *,
    channel_id: str,
    episode_id: str,
    clip_index: int,
    visual_references: Sequence[Mapping[str, Any]],
    lines: Sequence[Mapping[str, Any]],
    target_frame_count: Optional[int] = None,
    num_frames: Optional[int] = None,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
    audio_policy: str = "studio_dialogue_only",
    room_acoustics_preset: str = "auto",
    scene_text: str = "",
    force_reassemble: bool = False,
    gcs_output_prefix: Optional[str] = None,
    ffmpeg_bin: Optional[str] = None,
    ffprobe_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    End-to-end deterministic local clip dialogue assembler & GCS hash cache coordinator:
      1. Resolves exact §4.1 timeline spec (`T_aud`, `N_guide_32k`, `N_master_48k`, `max_spoken_end_sec`).
      2. Pre-validates speaker bindings (`DIALOGUE_SPEAKER_NOT_IN_CLIP`), line caps, languages, gains, and paths.
      3. Verifies every source line's GCS existence via `head_object` (`DIALOGUE_AUDIO_MISSING`) and captures
         live `audio_generation` for EC-12 cache invalidation.
      4. Checks strict 6-invariant GCS hash cache (`cache_hit=True` skips download, FFmpeg, and upload).
      5. On miss: streams unique line WAVs into a `0o700` temp dir, probes exact durations (`<= 50 ms`
         tolerance -> `DIALOGUE_DURATION_MISMATCH`), enforces authoritative EC-05 hard fit gate
         (`DIALOGUE_EXCEEDS_CLIP_WINDOW`), executes 2-pass FFmpeg mastering (`-17 LUFS`, `TP <= -1.5 dBFS`),
         verifies RIFF sample counts, uploads `master_48k.wav` & `guide_32k.wav` with custom metadata,
         and returns the finalized canonical §4.2 `dialogue_track` plus telemetry.
    """
    cid = validate_channel_id(channel_id)
    ep_id = str(episode_id or "").strip()
    if not ep_id or "/" in ep_id or "\\" in ep_id or ".." in ep_id or "\x00" in ep_id:
        raise FilmsValidationError(
            "INVALID_EPISODE_ID",
            f"Invalid episode_id {episode_id!r} for dialogue assembly.",
            status_code=400,
        )
    c_idx = int(clip_index)
    format_clip_index_token(c_idx)

    eff_num_frames, eff_cont, timeline_spec = _resolve_target_frames_and_continuation(
        target_frame_count=target_frame_count,
        num_frames=num_frames,
        chain_from_previous=bool(chain_from_previous),
        continuation=continuation,
    )
    master_gcs_path, guide_gcs_path = _build_dialogue_artifact_paths(
        channel_id=cid,
        episode_id=ep_id,
        clip_index=c_idx,
        gcs_output_prefix=gcs_output_prefix,
    )

    raw_lines_copy = [dict(ln) for ln in (lines or ()) if isinstance(ln, Mapping)]
    # Step 2: Pre-validate schema & speaker bindings before any GCS network roundtrips
    pre_track = validate_dialogue_track(
        {
            "schema_version": DIALOGUE_TRACK_SCHEMA_VERSION,
            "mode": "voice_studio_locked",
            "audio_policy": audio_policy,
            "target_frame_count": timeline_spec["target_frame_count"],
            "lines": raw_lines_copy,
        },
        visual_references=visual_references,
        num_frames=eff_num_frames,
        chain_from_previous=bool(chain_from_previous),
        continuation=eff_cont,
        channel_id=cid,
        episode_id=ep_id,
        clip_index=c_idx,
        gcs_output_prefix=gcs_output_prefix,
        require_assembled=False,
        allow_unprobed_duration=True,
        room_acoustics_preset=room_acoustics_preset,
        scene_text=scene_text,
    )
    assert pre_track is not None

    # Step 3: Verify every unique source audio object exists in GCS & capture live `audio_generation`
    source_meta_by_path: Dict[str, Dict[str, Any]] = {}
    for ln in pre_track["lines"]:
        audio_path = str(ln["audio_gcs_path"])
        if audio_path in source_meta_by_path:
            continue
        try:
            meta = gcs_store.head_object(audio_path)
        except GCSStorageError as exc:
            raise FilmsValidationError(
                "DIALOGUE_AUDIO_MISSING",
                f"Clip {c_idx}: failed checking GCS source dialogue audio '{audio_path}': {exc.message}",
                status_code=400,
                details={"clip_index": c_idx, "line_id": ln["line_id"], "audio_gcs_path": audio_path},
            ) from exc
        if meta is None:
            raise FilmsValidationError(
                "DIALOGUE_AUDIO_MISSING",
                f"Clip {c_idx}: dialogue line '{ln['line_id']}' audio '{audio_path}' was not found in GCS.",
                status_code=400,
                details={"clip_index": c_idx, "line_id": ln["line_id"], "audio_gcs_path": audio_path},
            )
        sz = int(meta.get("size_bytes") or meta.get("size") or 0)
        if sz <= 0:
            raise FilmsValidationError(
                "DIALOGUE_AUDIO_MISSING",
                f"Clip {c_idx}: dialogue line '{ln['line_id']}' audio '{audio_path}' is empty (0 bytes) in GCS.",
                status_code=400,
                details={"clip_index": c_idx, "line_id": ln["line_id"], "audio_gcs_path": audio_path, "size_bytes": sz},
            )
        source_meta_by_path[audio_path] = meta

    # Inject live GCS `audio_generation` onto every line copy
    lines_with_gen: List[Dict[str, Any]] = []
    all_timings_known = True
    for raw_ln in raw_lines_copy:
        ln_copy = dict(raw_ln)
        ap = str(ln_copy.get("audio_gcs_path") or "").strip()
        if ap in source_meta_by_path:
            gen_str = str(source_meta_by_path[ap].get("generation") or "").strip()
            if gen_str:
                ln_copy["audio_generation"] = gen_str
        if ln_copy.get("duration_sec") is None:
            all_timings_known = False
        lines_with_gen.append(ln_copy)

    # Step 4: Early cache check when all durations are already declared and not force_reassemble
    if all_timings_known and not force_reassemble:
        early_validated = validate_dialogue_track(
            {
                "schema_version": DIALOGUE_TRACK_SCHEMA_VERSION,
                "mode": "voice_studio_locked",
                "audio_policy": audio_policy,
                "target_frame_count": timeline_spec["target_frame_count"],
                "lines": lines_with_gen,
            },
            visual_references=visual_references,
            num_frames=eff_num_frames,
            chain_from_previous=bool(chain_from_previous),
            continuation=eff_cont,
            channel_id=cid,
            episode_id=ep_id,
            clip_index=c_idx,
            gcs_output_prefix=gcs_output_prefix,
            require_assembled=False,
            allow_unprobed_duration=False,
            room_acoustics_preset=room_acoustics_preset,
            scene_text=scene_text,
        )
        assert early_validated is not None
        cached = _check_gcs_dialogue_cache(
            gcs_store,
            master_gcs_path=master_gcs_path,
            guide_gcs_path=guide_gcs_path,
            expected_hash=early_validated["dialogue_track_hash"],
            expected_master_samples=timeline_spec["master_sample_count"],
            expected_guide_samples=timeline_spec["guide_sample_count"],
        )
        if cached is not None:
            master_meta, guide_meta = cached
            final_track = dict(early_validated)
            final_track["assembled_master_48k_gcs_path"] = master_gcs_path
            final_track["assembled_guide_32k_gcs_path"] = guide_gcs_path
            final_track["assembled_master_sample_count"] = timeline_spec["master_sample_count"]
            final_track["assembled_guide_sample_count"] = timeline_spec["guide_sample_count"]
            total_spoken_end = max(float(ln["end_offset_sec"]) for ln in final_track["lines"])
            remaining_margin = round(float(timeline_spec["max_spoken_end_sec"]) - total_spoken_end, 6)
            return {
                "ok": True,
                "dialogue_track": final_track,
                "cache_hit": True,
                "total_spoken_end_sec": round(total_spoken_end, 6),
                "clip_duration_sec": timeline_spec["clip_duration_sec"],
                "remaining_margin_sec": remaining_margin,
                "dialogue_track_hash": final_track["dialogue_track_hash"],
                "master_meta": master_meta,
                "guide_meta": guide_meta,
                "measured_lufs": _parse_optional_float_meta(master_meta, "measured_lufs"),
                "measured_true_peak_dbfs": _parse_optional_float_meta(master_meta, "measured_true_peak_dbfs"),
                "assembly_ms": 0.0,
            }

    # Step 5: Cache miss / force_reassemble / unprobed durations -> download, exact probe, mix, upload
    tmp_dir = Path(tempfile.mkdtemp(prefix=f"platodoom_dialogue_c{c_idx:02d}_"))
    try:
        try:
            os.chmod(tmp_dir, 0o700)
        except OSError:
            pass

        local_by_path: Dict[str, Path] = {}
        probe_by_path: Dict[str, Dict[str, Any]] = {}
        for idx_u, audio_path in enumerate(source_meta_by_path.keys()):
            suffix = Path(audio_path).suffix.lower() or ".wav"
            local_fp = tmp_dir / f"src_{idx_u:02d}{suffix}"
            try:
                dl_meta = gcs_store.download_to_path(audio_path, local_fp)
            except GCSStorageError as exc:
                if exc.status_code == 404 or exc.code == "GCS_NOT_FOUND":
                    raise FilmsValidationError(
                        "DIALOGUE_AUDIO_MISSING",
                        f"Clip {c_idx}: source dialogue audio '{audio_path}' disappeared during download.",
                        status_code=400,
                        details={"clip_index": c_idx, "audio_gcs_path": audio_path},
                    ) from exc
                raise FilmsError(
                    "DIALOGUE_AUDIO_DOWNLOAD_FAILED",
                    f"Clip {c_idx}: failed downloading dialogue audio '{audio_path}': {exc.message}",
                    status_code=502,
                    details={"clip_index": c_idx, "audio_gcs_path": audio_path},
                ) from exc
            if isinstance(dl_meta, Mapping) and dl_meta.get("generation"):
                source_meta_by_path[audio_path] = dict(dl_meta)
            local_by_path[audio_path] = local_fp
            probe_by_path[audio_path] = probe_audio_file_exact(local_fp, ffprobe_bin=ffprobe_bin)

        # Verify declared vs probed duration within <= 50 ms tolerance & update exact durations
        probed_lines_input: List[Dict[str, Any]] = []
        for idx_l, raw_ln in enumerate(lines_with_gen, start=1):
            ln_copy = dict(raw_ln)
            ap = str(ln_copy.get("audio_gcs_path") or "").strip()
            lid = str(ln_copy.get("line_id") or f"line_{idx_l:02d}")
            p_info = probe_by_path[ap]
            probed_dur = float(p_info["duration_sec"])

            if ln_copy.get("duration_sec") is not None:
                declared_dur = float(ln_copy["duration_sec"])
                delta = abs(probed_dur - declared_dur)
                if delta > DIALOGUE_DURATION_PROBE_TOLERANCE_SEC + 1e-9:
                    raise FilmsValidationError(
                        "DIALOGUE_DURATION_MISMATCH",
                        (
                            f"Clip {c_idx}: dialogue line '{lid}' declared duration_sec={declared_dur:.4f}s "
                            f"differs from actual GCS WAV duration {probed_dur:.4f}s by {delta * 1000.0:.1f} ms "
                            f"(tolerance <= {DIALOGUE_DURATION_PROBE_TOLERANCE_SEC * 1000.0:.0f} ms)."
                        ),
                        status_code=400,
                        details={
                            "clip_index": c_idx,
                            "line_id": lid,
                            "audio_gcs_path": ap,
                            "declared_duration_sec": round(declared_dur, 6),
                            "probed_duration_sec": round(probed_dur, 6),
                            "delta_sec": round(delta, 6),
                            "tolerance_sec": DIALOGUE_DURATION_PROBE_TOLERANCE_SEC,
                        },
                    )

            ln_copy["duration_sec"] = round(probed_dur, 6)
            live_gen = str(source_meta_by_path[ap].get("generation") or "").strip()
            if live_gen:
                ln_copy["audio_generation"] = live_gen
            probed_lines_input.append(ln_copy)

        # Authoritative validation on exact probed durations (hard EC-05 fit gate before FFmpeg!)
        validated_track = validate_dialogue_track(
            {
                "schema_version": DIALOGUE_TRACK_SCHEMA_VERSION,
                "mode": "voice_studio_locked",
                "audio_policy": audio_policy,
                "target_frame_count": timeline_spec["target_frame_count"],
                "lines": probed_lines_input,
            },
            visual_references=visual_references,
            num_frames=eff_num_frames,
            chain_from_previous=bool(chain_from_previous),
            continuation=eff_cont,
            channel_id=cid,
            episode_id=ep_id,
            clip_index=c_idx,
            gcs_output_prefix=gcs_output_prefix,
            require_assembled=False,
            allow_unprobed_duration=False,
            room_acoustics_preset=room_acoustics_preset,
            scene_text=scene_text,
        )
        assert validated_track is not None
        final_hash = validated_track["dialogue_track_hash"]

        # Secondary cache check for calls that omitted durations on input
        if not all_timings_known and not force_reassemble:
            cached2 = _check_gcs_dialogue_cache(
                gcs_store,
                master_gcs_path=master_gcs_path,
                guide_gcs_path=guide_gcs_path,
                expected_hash=final_hash,
                expected_master_samples=timeline_spec["master_sample_count"],
                expected_guide_samples=timeline_spec["guide_sample_count"],
            )
            if cached2 is not None:
                master_meta, guide_meta = cached2
                final_track = dict(validated_track)
                final_track["assembled_master_48k_gcs_path"] = master_gcs_path
                final_track["assembled_guide_32k_gcs_path"] = guide_gcs_path
                final_track["assembled_master_sample_count"] = timeline_spec["master_sample_count"]
                final_track["assembled_guide_sample_count"] = timeline_spec["guide_sample_count"]
                total_spoken_end = max(float(ln["end_offset_sec"]) for ln in final_track["lines"])
                remaining_margin = round(float(timeline_spec["max_spoken_end_sec"]) - total_spoken_end, 6)
                return {
                    "ok": True,
                    "dialogue_track": final_track,
                    "cache_hit": True,
                    "total_spoken_end_sec": round(total_spoken_end, 6),
                    "clip_duration_sec": timeline_spec["clip_duration_sec"],
                    "remaining_margin_sec": remaining_margin,
                    "dialogue_track_hash": final_hash,
                    "master_meta": master_meta,
                    "guide_meta": guide_meta,
                    "measured_lufs": _parse_optional_float_meta(master_meta, "measured_lufs"),
                    "measured_true_peak_dbfs": _parse_optional_float_meta(master_meta, "measured_true_peak_dbfs"),
                    "assembly_ms": 0.0,
                }

        # Step 6: Execute deterministic 2-pass local FFmpeg mix & mastering
        out_master_local = tmp_dir / "master_48k.wav"
        out_guide_local = tmp_dir / "guide_32k.wav"
        mix_entries = [
            {
                "line_id": ln["line_id"],
                "local_path": local_by_path[str(ln["audio_gcs_path"])],
                "start_offset_sec": float(ln["start_offset_sec"]),
                "duration_sec": float(ln["duration_sec"]),
                "gain_db": float(ln.get("gain_db") or 0.0),
            }
            for ln in validated_track["lines"]
        ]
        mix_stats = mix_dialogue_wavs_local(
            mix_entries,
            timeline_spec=timeline_spec,
            out_master_48k_path=out_master_local,
            out_guide_32k_path=out_guide_local,
            tmp_dir=tmp_dir,
            ffmpeg_bin=ffmpeg_bin,
        )

        # Step 7: Upload both artifacts to GCS with cache custom metadata
        lufs_str = f"{mix_stats['measured_lufs']:.3f}" if mix_stats["measured_lufs"] is not None else ""
        tp_str = f"{mix_stats['measured_true_peak_dbfs']:.3f}" if mix_stats["measured_true_peak_dbfs"] is not None else ""

        master_custom_meta = {
            "dialogue_track_hash": final_hash,
            "target_audio_tokens": str(timeline_spec["target_audio_tokens"]),
            "expected_sample_count": str(timeline_spec["master_sample_count"]),
            "sample_rate": str(DIALOGUE_MASTER_SAMPLE_RATE),
            "channels": "2",
            "measured_lufs": lufs_str,
            "measured_true_peak_dbfs": tp_str,
        }
        compact_speech_spans = [
            {
                "start_sec": sp["start_sec"],
                "end_sec": sp["end_sec"],
                "speaker_id": sp["speaker_id"],
                "voice_id": sp.get("voice_id"),
            }
            for sp in (validated_track.get("speech_spans") or ())
        ]
        guide_custom_meta = {
            "dialogue_track_hash": final_hash,
            "target_audio_tokens": str(timeline_spec["target_audio_tokens"]),
            "expected_sample_count": str(timeline_spec["guide_sample_count"]),
            "sample_rate": str(DIALOGUE_GUIDE_SAMPLE_RATE),
            "channels": "2",
            "measured_lufs": lufs_str,
            "measured_true_peak_dbfs": tp_str,
            "audio_vae_crop_input": "false",
            "speech_spans": json.dumps(compact_speech_spans, separators=(",", ":"), ensure_ascii=False),
            "speech_token_spans": json.dumps(validated_track.get("speech_token_spans") or [], separators=(",", ":")),
            "room_acoustics_preset": str(validated_track.get("room_acoustics_preset") or "auto"),
            "room_acoustics_resolved": str(
                (validated_track.get("room_acoustics_resolved") or {}).get("resolved_preset") or "subtle_room"
            ),
        }

        master_meta = gcs_store.put_file_streaming(
            master_gcs_path,
            out_master_local,
            content_type="audio/wav",
            conflict_policy="replace",
            custom_metadata=master_custom_meta,
        )
        guide_meta = gcs_store.put_file_streaming(
            guide_gcs_path,
            out_guide_local,
            content_type="audio/wav",
            conflict_policy="replace",
            custom_metadata=guide_custom_meta,
        )

        final_track = dict(validated_track)
        final_track["assembled_master_48k_gcs_path"] = master_gcs_path
        final_track["assembled_guide_32k_gcs_path"] = guide_gcs_path
        final_track["assembled_master_sample_count"] = timeline_spec["master_sample_count"]
        final_track["assembled_guide_sample_count"] = timeline_spec["guide_sample_count"]

        total_spoken_end = max(float(ln["end_offset_sec"]) for ln in final_track["lines"])
        remaining_margin = round(float(timeline_spec["max_spoken_end_sec"]) - total_spoken_end, 6)

        return {
            "ok": True,
            "dialogue_track": final_track,
            "cache_hit": False,
            "total_spoken_end_sec": round(total_spoken_end, 6),
            "clip_duration_sec": timeline_spec["clip_duration_sec"],
            "remaining_margin_sec": remaining_margin,
            "dialogue_track_hash": final_hash,
            "master_meta": master_meta,
            "guide_meta": guide_meta,
            "measured_lufs": mix_stats["measured_lufs"],
            "measured_true_peak_dbfs": mix_stats["measured_true_peak_dbfs"],
            "assembly_ms": mix_stats["assembly_ms"],
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def ensure_episode_dialogue_tracks_assembled(
    gcs_store: FilmsGCSStore,
    manifest: Mapping[str, Any],
    *,
    gcs_output_prefix: Optional[str] = None,
    ffmpeg_bin: Optional[str] = None,
    ffprobe_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Iterates every clip in `manifest["clips"]`; for every clip with
    `dialogue_track.mode == "voice_studio_locked"`, calls `assemble_clip_dialogue_track(...)`
    (automatically hitting GCS hash cache on clean clips), updates `clip["dialogue_track"]`
    with finalized assembled GCS paths & exact sample counts, and enforces `voice_references = []`.
    Returns a deep-copied manifest without mutating caller input on failure.
    """
    working = copy.deepcopy(dict(manifest))
    cid = validate_channel_id(str(working.get("channel_id") or ""))
    ep_id = str(working.get("episode_id") or "").strip()
    clean_prefix = str(gcs_output_prefix or working.get("gcs_output_prefix") or "").strip().strip("/") or None

    clips = working.get("clips")
    if not isinstance(clips, list):
        return working

    for idx, clip in enumerate(clips, start=1):
        if not isinstance(clip, dict):
            continue
        dt = clip.get("dialogue_track")
        if not is_dialogue_track_locked(dt):
            continue
        c_idx = int(clip.get("clip_index") or idx)
        c_frames = int(clip.get("num_frames") or CLIP_NUM_FRAMES)
        c_chained = bool(clip.get("chain_from_previous", False))
        c_cont = clip.get("continuation") if isinstance(clip.get("continuation"), Mapping) else None
        clip_acoustics_req = str(clip.get("room_acoustics_preset") or dt.get("room_acoustics_preset") or "auto")
        clip_scene_hint = str(clip.get("situation") or clip.get("prompt") or "")
        result = assemble_clip_dialogue_track(
            gcs_store,
            channel_id=cid,
            episode_id=ep_id,
            clip_index=c_idx,
            visual_references=clip.get("references") or (),
            lines=dt.get("lines") or (),
            num_frames=c_frames,
            chain_from_previous=c_chained,
            continuation=c_cont,
            audio_policy=str(dt.get("audio_policy") or "studio_dialogue_only"),
            room_acoustics_preset=clip_acoustics_req,
            scene_text=clip_scene_hint,
            force_reassemble=False,
            gcs_output_prefix=clean_prefix,
            ffmpeg_bin=ffmpeg_bin,
            ffprobe_bin=ffprobe_bin,
        )
        clip["dialogue_track"] = result["dialogue_track"]
        clip["voice_references"] = []
        clip["dialogue_mode"] = "dialogue_allowed"
        clip["voice_mode"] = "precision_override"
        clip["room_acoustics_preset"] = result["dialogue_track"]["room_acoustics_preset"]
        clip["room_acoustics_resolved"] = result["dialogue_track"]["room_acoustics_resolved"]

    return working
