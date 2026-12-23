"""
Pure-local AGY-style Multimodal Vision Engine, Attachment Parser, and Loopback Transport Proxy
for platodoom-cli (Functional Specification 025).

Responsibilities:
- Magic-byte raster validation (< 100 ms fail-fast on corrupt/empty/spoofed/>50 MiB/PDF/SVG/video).
- Pre-send local image normalization across low (672px/100KiB), medium (1120px/250KiB), and high
  (1568px/500KiB) tiers with EXIF orientation, sRGB, Frame-0 animated GIF extraction, clean alpha
  compositing, never-upscale invariant, and dual-backend execution (Pillow primary + native macOS
  /usr/bin/sips fallback).
- Single-shot macOS osascript clipboard image capture (<= 500 ms, never hijacking plain text paste).
- Terminal drag-and-drop unescaping (spaces, quotes, Unicode, file:// URIs) and @path mention parser
  (ignoring emails, handles, and Python/TS decorators) + Tab completion.
- Thread-safe VisionImageLedger and LocalVisionTransportProxy enforcing:
  - Vision-OFF HTTP 400 local guardrail,
  - Agent read-tool detail-tier alignment & repeat-read high-detail upgrades,
  - Bounded active pixel window (<= 4 live images) + <= 2.0 MiB outbound b64 cap with deterministic
    FS-025 eviction stubs preserving 100% of assistant observations,
  - Idempotent llama.cpp ordinal+filename text separators for >= 2 images in a single message.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import http.client
import io
import json
import logging
import os
import platform
import re
import secrets
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import urllib.parse
import zlib
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

logger = logging.getLogger("platodoom.vision")


# ---------------------------------------------------------------------------
# Constants & Exceptions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VisionDetailSpec:
    name: str
    max_edge_px: int
    max_b64_bytes: int
    default_jpeg_quality: int


VISION_DETAIL_TIERS: Dict[str, VisionDetailSpec] = {
    "low": VisionDetailSpec(name="low", max_edge_px=672, max_b64_bytes=100 * 1024, default_jpeg_quality=80),
    "medium": VisionDetailSpec(name="medium", max_edge_px=1120, max_b64_bytes=250 * 1024, default_jpeg_quality=82),
    "high": VisionDetailSpec(name="high", max_edge_px=1568, max_b64_bytes=500 * 1024, default_jpeg_quality=85),
}

DEFAULT_VISION_DETAIL: str = "medium"
DEFAULT_ACTIVE_IMAGE_BUDGET: int = 4
DEFAULT_MAX_IMAGES_PER_TURN: int = 6
MAX_INPUT_FILE_BYTES: int = 50 * 1024 * 1024  # 50 MiB
MAX_REQUEST_IMAGE_B64_BYTES: int = 2 * 1024 * 1024  # 2.0 MiB

SUPPORTED_RASTER_FORMATS: Tuple[str, ...] = (
    "png",
    "jpeg",
    "webp",
    "gif",
    "bmp",
    "tiff",
    "heic",
    "heif",
)

SUPPORTED_RASTER_EXTENSIONS: frozenset[str] = frozenset({
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".tif",
    ".tiff",
    ".heic",
    ".heif",
})

UNSUPPORTED_MEDIA_EXTENSIONS: frozenset[str] = frozenset({
    ".pdf",
    ".svg",
    ".svgz",
    ".mp4",
    ".mov",
    ".m4v",
    ".webm",
    ".mkv",
    ".avi",
    ".wmv",
    ".flv",
    ".psd",
    ".ai",
    ".eps",
})

_FORMAT_TO_MIME: Dict[str, str] = {
    "png": "image/png",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "bmp": "image/bmp",
    "tiff": "image/tiff",
    "heic": "image/heic",
    "heif": "image/heif",
}

_SUPPORTED_FORMATS_LABEL = "PNG, JPEG, WebP, GIF, BMP, TIFF, HEIC/HEIF"
_SEPARATOR_RE = re.compile(r"^Image\s+\d+\s*\([^)]*\):\s*$")


class VisionError(RuntimeError):
    """Base exception for local multimodal vision failures."""


class VisionImageValidationError(VisionError):
    """Raised on corrupt, empty, oversized, spoofed, missing, or unsupported media inputs."""


class VisionBackendUnavailableError(VisionError):
    """Raised when neither Pillow nor native macOS sips can decode/normalize an image."""


class VisionDisabledRequestError(VisionError):
    """Raised when image blocks are sent while Vision is OFF."""


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class ImageHistoryRecord:
    attachment_id: str
    filename: str
    abs_path: str
    orig_width: int
    orig_height: int
    norm_width: int
    norm_height: int
    detail_tier: str
    sha256: str
    turn_index: int = 0
    source_kind: str = "file"
    evicted: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attachment_id": self.attachment_id,
            "filename": self.filename,
            "abs_path": self.abs_path,
            "orig_width": int(self.orig_width),
            "orig_height": int(self.orig_height),
            "norm_width": int(self.norm_width),
            "norm_height": int(self.norm_height),
            "detail_tier": self.detail_tier,
            "sha256": self.sha256,
            "turn_index": int(self.turn_index),
            "source_kind": self.source_kind,
            "evicted": bool(self.evicted),
            "stub": self.eviction_stub(),
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "ImageHistoryRecord":
        return cls(
            attachment_id=str(d.get("attachment_id") or f"img-{secrets.token_hex(4)}"),
            filename=str(d.get("filename") or "image.png"),
            abs_path=str(d.get("abs_path") or d.get("filename") or "image.png"),
            orig_width=int(d.get("orig_width") or 0),
            orig_height=int(d.get("orig_height") or 0),
            norm_width=int(d.get("norm_width") or 0),
            norm_height=int(d.get("norm_height") or 0),
            detail_tier=str(d.get("detail_tier") or DEFAULT_VISION_DETAIL),
            sha256=str(d.get("sha256") or ""),
            turn_index=int(d.get("turn_index") or 0),
            source_kind=str(d.get("source_kind") or "file"),
            evicted=bool(d.get("evicted", False)),
        )

    def eviction_stub(self) -> str:
        return build_eviction_stub(self)


@dataclass
class NormalizedImageAttachment:
    attachment_id: str
    filename: str
    source_path: str
    abs_path: str
    source_kind: str
    original_format: str
    mime_type: str
    orig_width: int
    orig_height: int
    norm_width: int
    norm_height: int
    detail_tier: str
    b64_data: str
    b64_bytes: int
    sha256: str
    animated_gif: bool = False
    was_resized: bool = False
    normalized_ms: float = 0.0
    temp_cache_path: Optional[str] = None

    def to_rpc_image(self) -> Dict[str, Any]:
        return {
            "type": "image",
            "data": self.b64_data,
            "mimeType": self.mime_type,
        }

    def to_data_url(self) -> str:
        return f"data:{self.mime_type};base64,{self.b64_data}"

    def to_history_record(self, turn_index: int = 0) -> ImageHistoryRecord:
        return ImageHistoryRecord(
            attachment_id=self.attachment_id,
            filename=self.filename,
            abs_path=self.abs_path,
            orig_width=self.orig_width,
            orig_height=self.orig_height,
            norm_width=self.norm_width,
            norm_height=self.norm_height,
            detail_tier=self.detail_tier,
            sha256=self.sha256,
            turn_index=int(turn_index),
            source_kind=self.source_kind,
            evicted=False,
        )

    def badge(self, index: int) -> str:
        return format_attachment_badge(index, self)


@dataclass
class ClipboardCaptureResult:
    kind: str  # "image" | "text" | "empty" | "unavailable"
    image_path: Optional[Path] = None
    text: Optional[str] = None
    hint: Optional[str] = None
    elapsed_ms: float = 0.0


@dataclass
class ParsedPromptMedia:
    clean_text: str
    image_paths: List[Path] = field(default_factory=list)
    text_file_refs: List[Path] = field(default_factory=list)
    rejected_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class VisionImageLedger:
    """Thread-safe registry tracking normalized image metadata, repeat tool-reads, and re-encode cache."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.by_sha256: Dict[str, ImageHistoryRecord] = {}
        self.records: List[ImageHistoryRecord] = []
        # (raw_sha256, target_tier) -> (mime_type, b64_data, norm_w, norm_h, orig_w, orig_h)
        self.reencoded_cache: Dict[Tuple[str, str], Tuple[str, str, int, int, int, int]] = {}
        self.tool_read_counts: Dict[str, int] = {}
        self._tool_call_tiers: Dict[str, str] = {}
        self._seen_tool_call_ids_by_path: Dict[str, List[str]] = {}

    def register(self, rec: ImageHistoryRecord) -> None:
        with self._lock:
            if rec.sha256:
                self.by_sha256[rec.sha256] = rec
            for idx, existing in enumerate(self.records):
                if existing.attachment_id == rec.attachment_id:
                    self.records[idx] = rec
                    return
            self.records.append(rec)

    def lookup_by_sha256(self, sha: str) -> Optional[ImageHistoryRecord]:
        if not sha:
            return None
        with self._lock:
            return self.by_sha256.get(sha)

    def record_tool_read_path(self, abs_path: str, tool_call_id: Optional[str] = None) -> int:
        norm = str(abs_path or "").strip()
        if not norm:
            return 1
        with self._lock:
            if tool_call_id:
                seen = self._seen_tool_call_ids_by_path.setdefault(norm, [])
                if tool_call_id not in seen:
                    seen.append(tool_call_id)
                self.tool_read_counts[norm] = len(seen)
                return seen.index(tool_call_id) + 1
            count = self.tool_read_counts.get(norm, 0) + 1
            self.tool_read_counts[norm] = count
            return count

    def get_or_assign_tool_call_tier(
        self,
        tool_call_id: Optional[str],
        abs_path: str,
        default_tier: str,
    ) -> str:
        eff_default = normalize_detail_tier(default_tier)
        with self._lock:
            if tool_call_id and tool_call_id in self._tool_call_tiers:
                return self._tool_call_tiers[tool_call_id]
            if abs_path:
                seen = self._seen_tool_call_ids_by_path.setdefault(abs_path, [])
                if tool_call_id:
                    if tool_call_id not in seen:
                        seen.append(tool_call_id)
                    occ = seen.index(tool_call_id) + 1
                else:
                    occ = self.tool_read_counts.get(abs_path, 0) + 1
                self.tool_read_counts[abs_path] = max(self.tool_read_counts.get(abs_path, 0), occ)
                chosen = "high" if occ >= 2 else eff_default
            else:
                chosen = eff_default
            if tool_call_id:
                self._tool_call_tiers[tool_call_id] = chosen
            return chosen

    def get_reencoded(self, raw_sha256: str, tier: str) -> Optional[Tuple[str, str, int, int, int, int]]:
        with self._lock:
            return self.reencoded_cache.get((raw_sha256, tier))

    def put_reencoded(
        self,
        raw_sha256: str,
        tier: str,
        value: Tuple[str, str, int, int, int, int],
    ) -> None:
        with self._lock:
            self.reencoded_cache[(raw_sha256, tier)] = value

    def clear(self) -> None:
        with self._lock:
            self.by_sha256.clear()
            self.records.clear()
            self.reencoded_cache.clear()
            self.tool_read_counts.clear()
            self._tool_call_tiers.clear()
            self._seen_tool_call_ids_by_path.clear()

    def export_records(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [r.to_dict() for r in self.records]

    def load_records(self, items: Iterable[Mapping[str, Any]]) -> None:
        with self._lock:
            self.by_sha256.clear()
            self.records.clear()
            for item in items or ():
                if isinstance(item, Mapping):
                    rec = ImageHistoryRecord.from_dict(item)
                    self.records.append(rec)
                    if rec.sha256:
                        self.by_sha256[rec.sha256] = rec


# ---------------------------------------------------------------------------
# Detail Tier, Formatting & Pure-Stdlib Inspection Helpers
# ---------------------------------------------------------------------------

def normalize_detail_tier(tier: Optional[str]) -> str:
    """Validates and returns canonical detail tier: 'low' | 'medium' | 'high'."""
    if tier is None or not str(tier).strip():
        return DEFAULT_VISION_DETAIL
    low = str(tier).strip().lower()
    if low not in VISION_DETAIL_TIERS:
        raise ValueError(
            f"Unsupported vision detail tier '{tier}'. Choose one of: low, medium, high."
        )
    return low


def format_attachment_badge(index: int, att: NormalizedImageAttachment) -> str:
    """Formats compact AGY-style inline badge for a pending image attachment."""
    frame_tag = " · frame 0" if att.animated_gif else ""
    return f"[Image #{int(index)}: {att.filename} · {att.norm_width}×{att.norm_height} · {att.detail_tier}{frame_tag}]"


def build_eviction_stub(rec: ImageHistoryRecord) -> str:
    """Builds the deterministic FS-025 eviction text stub preserving filename, dims, tier, and path."""
    dims = (
        f"{rec.orig_width}×{rec.orig_height} -> {rec.norm_width}×{rec.norm_height}"
        if (rec.orig_width > 0 and rec.orig_height > 0 and rec.norm_width > 0 and rec.norm_height > 0)
        else (
            f"{rec.norm_width}×{rec.norm_height}"
            if (rec.norm_width > 0 and rec.norm_height > 0)
            else "dimensions unknown"
        )
    )
    return (
        f"[Image previously inspected and evicted from active pixel buffer: "
        f"{rec.filename} ({dims}, {rec.detail_tier}) — path: {rec.abs_path}]"
    )


def build_llama_cpp_image_separator(ordinal: int, filename: str) -> str:
    """Builds the explicit ordinal+filename separator preventing llama.cpp frame-merging."""
    clean_name = str(filename or f"image_{ordinal}").strip() or f"image_{ordinal}"
    return f"Image {int(ordinal)} ({clean_name}):"


def make_probe_png_data_url() -> str:
    """Pure-stdlib 32x32 solid RGB PNG data URI generator for live multimodal readiness probes."""
    w, h = 32, 32

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw_rows = b"".join(b"\x00" + (b"\x20\x80\xe0" * w) for _ in range(h))
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows, level=6))
        + _chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def sniff_image_format(
    header_bytes: bytes,
    path_hint: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Pure-stdlib magic-byte detector returning `(format_name, unsupported_reason)`.
    Never trusts file extensions alone.
    """
    ext = Path(path_hint).suffix.lower() if path_hint else ""
    if not header_bytes:
        return None, "File is empty (0 bytes)."

    # 1. Directly supported raster signatures
    if header_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", None
    if header_bytes.startswith(b"\xff\xd8\xff"):
        return "jpeg", None
    if header_bytes.startswith((b"GIF87a", b"GIF89a")):
        return "gif", None
    if len(header_bytes) >= 12 and header_bytes[:4] == b"RIFF" and header_bytes[8:12] == b"WEBP":
        return "webp", None
    if header_bytes.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff", None
    if len(header_bytes) >= 26 and header_bytes[:2] == b"BM":
        dib_size = struct.unpack_from("<I", header_bytes, 14)[0]
        if dib_size in (12, 40, 52, 56, 64, 108, 124):
            return "bmp", None
    if len(header_bytes) >= 12 and header_bytes[4:8] == b"ftyp":
        major = header_bytes[8:12]
        compat: List[bytes] = [major]
        box_end = min(len(header_bytes), 64)
        for pos in range(16, box_end - 3, 4):
            compat.append(header_bytes[pos : pos + 4])
        heic_brands = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs"}
        heif_brands = {b"mif1", b"msf1", b"heif"}
        if any(b in heic_brands for b in compat):
            return "heic", None
        if any(b in heif_brands for b in compat):
            return "heif", None
        return None, (
            f"Unsupported video/ISO-BMFF container ('{major.decode('ascii', 'replace').strip()}'). "
            f"Only static raster images ({_SUPPORTED_FORMATS_LABEL}) are supported."
        )

    # 2. Explicit unsupported non-raster/video containers
    if header_bytes.startswith(b"%PDF-"):
        return None, (
            f"Unsupported document format (PDF). Rasterize pages to PNG/JPEG first; "
            f"supported raster formats: {_SUPPORTED_FORMATS_LABEL}."
        )
    if header_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return None, (
            f"Unsupported video container (WebM/MKV). Only static raster images ({_SUPPORTED_FORMATS_LABEL}) are supported."
        )
    if len(header_bytes) >= 12 and header_bytes[:4] == b"RIFF" and header_bytes[8:12] == b"AVI ":
        return None, (
            f"Unsupported video container (AVI). Only static raster images ({_SUPPORTED_FORMATS_LABEL}) are supported."
        )

    stripped_head = header_bytes.lstrip()[:256].lower()
    if stripped_head.startswith(b"<svg") or (stripped_head.startswith(b"<?xml") and b"<svg" in header_bytes[:1024].lower()) or ext in (".svg", ".svgz"):
        return None, (
            f"Unsupported vector image format (SVG). Render or export to PNG/JPEG first; "
            f"supported raster formats: {_SUPPORTED_FORMATS_LABEL}."
        )
    if ext == ".pdf":
        return None, (
            f"Unsupported document format (PDF). Rasterize pages to PNG/JPEG first; "
            f"supported raster formats: {_SUPPORTED_FORMATS_LABEL}."
        )
    if ext in (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".wmv", ".flv"):
        return None, (
            f"Unsupported video format ({ext.lstrip('.').upper()}). Only static raster images ({_SUPPORTED_FORMATS_LABEL}) are supported."
        )

    # 3. Spoofed / corrupt image header diagnosis
    if stripped_head.startswith((b"<!doctype html", b"<html")):
        return None, (
            f"File header is HTML text, not a valid raster image"
            + (f" (spoofed '{ext}' extension)" if ext in SUPPORTED_RASTER_EXTENSIONS else "")
            + f". Supported formats: {_SUPPORTED_FORMATS_LABEL}."
        )
    # Check if payload is mostly printable ASCII/UTF-8 text
    sample = header_bytes[:128]
    printable = sum(1 for b in sample if b in (9, 10, 13) or 32 <= b <= 126)
    if sample and (printable / len(sample)) >= 0.90:
        return None, (
            f"File contains plain text rather than a valid raster image header"
            + (f" (spoofed '{ext}' extension)" if ext in SUPPORTED_RASTER_EXTENSIONS else "")
            + f". Supported formats: {_SUPPORTED_FORMATS_LABEL}."
        )
    return None, (
        f"Unrecognized or corrupted binary image header"
        + (f" for '{Path(path_hint).name}'" if path_hint else "")
        + f". Supported formats: {_SUPPORTED_FORMATS_LABEL}."
    )


def is_gif_animated(raw_bytes: bytes) -> bool:
    """Pure-stdlib GIF block parser returning True iff >= 2 image frames exist."""
    if len(raw_bytes) < 14 or not raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        return False
    pos = 10
    packed = raw_bytes[pos]
    pos = 13
    if packed & 0x80:
        gct_size = 3 * (2 ** ((packed & 0x07) + 1))
        pos += gct_size
    frames = 0
    n = len(raw_bytes)
    while pos < n:
        marker = raw_bytes[pos]
        pos += 1
        if marker == 0x3B:  # Trailer
            break
        if marker == 0x2C:  # Image Descriptor
            frames += 1
            if frames >= 2:
                return True
            if pos + 9 > n:
                break
            img_packed = raw_bytes[pos + 8]
            pos += 9
            if img_packed & 0x80:
                lct_size = 3 * (2 ** ((img_packed & 0x07) + 1))
                pos += lct_size
            if pos >= n:
                break
            pos += 1  # LZW minimum code size
            while pos < n:
                sub_len = raw_bytes[pos]
                pos += 1
                if sub_len == 0:
                    break
                pos += sub_len
        elif marker == 0x21:  # Extension block
            if pos >= n:
                break
            pos += 1  # label
            while pos < n:
                sub_len = raw_bytes[pos]
                pos += 1
                if sub_len == 0:
                    break
                pos += sub_len
        else:
            break
    return frames >= 2


def read_raster_header_dimensions(raw_bytes: bytes) -> Tuple[int, int]:
    """Pure-stdlib width/height reader for PNG, GIF, BMP, JPEG, and WebP."""
    n = len(raw_bytes)
    if n >= 24 and raw_bytes.startswith(b"\x89PNG\r\n\x1a\n") and raw_bytes[12:16] == b"IHDR":
        w, h = struct.unpack_from(">II", raw_bytes, 16)
        return int(w), int(h)
    if n >= 10 and raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        w, h = struct.unpack_from("<HH", raw_bytes, 6)
        return int(w), int(h)
    if n >= 26 and raw_bytes[:2] == b"BM":
        dib = struct.unpack_from("<I", raw_bytes, 14)[0]
        if dib == 12 and n >= 22:
            w, h = struct.unpack_from("<HH", raw_bytes, 18)
            return int(w), int(h)
        w, h = struct.unpack_from("<ii", raw_bytes, 18)
        return abs(int(w)), abs(int(h))
    if n >= 4 and raw_bytes.startswith(b"\xff\xd8\xff"):
        pos = 2
        while pos + 4 <= n:
            if raw_bytes[pos] != 0xFF:
                pos += 1
                continue
            while pos < n and raw_bytes[pos] == 0xFF:
                pos += 1
            if pos >= n:
                break
            marker = raw_bytes[pos]
            pos += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if pos + 2 > n:
                break
            seg_len = struct.unpack_from(">H", raw_bytes, pos)[0]
            if seg_len < 2 or pos + seg_len > n:
                break
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if pos + 7 <= n:
                    h, w = struct.unpack_from(">HH", raw_bytes, pos + 3)
                    return int(w), int(h)
            pos += seg_len
    if n >= 30 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        chunk_tag = raw_bytes[12:16]
        if chunk_tag == b"VP8X" and n >= 30:
            w = 1 + (raw_bytes[24] | (raw_bytes[25] << 8) | (raw_bytes[26] << 16))
            h = 1 + (raw_bytes[27] | (raw_bytes[28] << 8) | (raw_bytes[29] << 16))
            return int(w), int(h)
        if chunk_tag == b"VP8 " and n >= 30 and raw_bytes[23:26] == b"\x9d\x01\x2a":
            w = struct.unpack_from("<H", raw_bytes, 26)[0] & 0x3FFF
            h = struct.unpack_from("<H", raw_bytes, 28)[0] & 0x3FFF
            return int(w), int(h)
        if chunk_tag == b"VP8L" and n >= 25 and raw_bytes[20] == 0x2F:
            bits = struct.unpack_from("<I", raw_bytes, 21)[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return int(w), int(h)
    return 0, 0


def _read_jpeg_exif_orientation(raw_bytes: bytes) -> int:
    """Minimal pure-stdlib EXIF Orientation tag (0x0112) reader for JPEG (used by sips fallback)."""
    if len(raw_bytes) < 16 or not raw_bytes.startswith(b"\xff\xd8\xff"):
        return 1
    pos = 2
    n = len(raw_bytes)
    while pos + 4 <= n:
        if raw_bytes[pos] != 0xFF:
            break
        marker = raw_bytes[pos + 1]
        if marker in (0xDA, 0xD9):
            break
        seg_len = struct.unpack_from(">H", raw_bytes, pos + 2)[0]
        if seg_len < 2 or pos + 2 + seg_len > n:
            break
        if marker == 0xE1 and raw_bytes[pos + 4 : pos + 10] == b"Exif\x00\x00":
            tiff = raw_bytes[pos + 10 : pos + 2 + seg_len]
            if len(tiff) < 8:
                return 1
            endian = "<" if tiff[:2] == b"II" else (">" if tiff[:2] == b"MM" else "")
            if not endian:
                return 1
            ifd_off = struct.unpack_from(endian + "I", tiff, 4)[0]
            if ifd_off + 2 > len(tiff):
                return 1
            entries = struct.unpack_from(endian + "H", tiff, ifd_off)[0]
            for i in range(entries):
                ent_off = ifd_off + 2 + i * 12
                if ent_off + 12 > len(tiff):
                    break
                tag = struct.unpack_from(endian + "H", tiff, ent_off)[0]
                if tag == 0x0112:
                    orient = struct.unpack_from(endian + "H", tiff, ent_off + 8)[0]
                    return int(orient) if 1 <= orient <= 8 else 1
        pos += 2 + seg_len
    return 1


def validate_image_file(
    path: Path | str,
    *,
    max_bytes: int = MAX_INPUT_FILE_BYTES,
) -> Tuple[Path, str, int]:
    """
    Validates local image file existence, size ceiling (<= 50 MiB), and magic bytes in < 100 ms.
    Returns `(resolved_path, format_name, file_size_bytes)`.
    """
    raw_str = str(path or "").strip()
    if not raw_str:
        raise VisionImageValidationError("Image path is empty.")
    p = Path(raw_str).expanduser()
    try:
        resolved = p.resolve()
    except OSError:
        resolved = p
    if not resolved.exists():
        raise VisionImageValidationError(f"Image file not found: '{raw_str}'.")
    if resolved.is_dir():
        raise VisionImageValidationError(f"Expected an image file, got a directory: '{resolved}'.")
    try:
        size = resolved.stat().st_size
    except OSError as exc:
        raise VisionImageValidationError(f"Cannot stat image file '{resolved}': {exc}") from exc
    if size <= 0:
        raise VisionImageValidationError(f"Image file '{resolved.name}' is empty (0 bytes).")
    if size > int(max_bytes):
        mib = size / (1024 * 1024)
        cap_mib = max_bytes / (1024 * 1024)
        raise VisionImageValidationError(
            f"Image file '{resolved.name}' is {mib:.1f} MiB, exceeding the {cap_mib:.0f} MiB safety limit."
        )
    try:
        with resolved.open("rb") as fh:
            head = fh.read(2048)
    except OSError as exc:
        raise VisionImageValidationError(f"Cannot read image file '{resolved}': {exc}") from exc
    fmt, reason = sniff_image_format(head, path_hint=str(resolved))
    if not fmt:
        raise VisionImageValidationError(
            f"Invalid image '{resolved.name}': {reason or 'unsupported or corrupted image file.'}"
        )
    return resolved, fmt, int(size)


# ---------------------------------------------------------------------------
# Dual-Backend Image Normalization (Pillow Primary + Native macOS sips Fallback)
# ---------------------------------------------------------------------------

def _pillow_available() -> bool:
    if str(os.environ.get("PLATODOOM_VISION_DISABLE_PILLOW") or "").strip().lower() in ("1", "true", "yes"):
        return False
    try:
        import PIL.Image  # noqa: F401
        return True
    except Exception:
        return False


def _pillow_heif_register() -> bool:
    try:
        import pillow_heif  # type: ignore

        pillow_heif.register_heif_opener()
        return True
    except Exception:
        return False


def _sips_path() -> Optional[str]:
    if str(os.environ.get("PLATODOOM_VISION_DISABLE_SIPS") or "").strip().lower() in ("1", "true", "yes"):
        return None
    if platform.system() != "Darwin":
        return None
    found = shutil.which("sips")
    if found:
        return found
    if Path("/usr/bin/sips").is_file():
        return "/usr/bin/sips"
    return None


def _encode_pil_within_budget(
    img: Any,
    *,
    orig_format: str,
    spec: VisionDetailSpec,
    has_alpha: bool,
) -> Tuple[bytes, str, int, int]:
    """Encodes a PIL Image (already oriented & resized to <= max_edge) strictly within spec.max_b64_bytes."""
    from PIL import Image

    cur = img
    # Attempt lossless PNG when source is PNG/GIF/BMP/WebP with alpha or crisp UI screenshots
    if orig_format in ("png", "gif", "bmp", "webp") or has_alpha:
        buf = io.BytesIO()
        png_img = cur if cur.mode in ("RGB", "RGBA", "L", "LA") else cur.convert("RGBA" if has_alpha else "RGB")
        png_img.save(buf, format="PNG", optimize=True)
        raw_png = buf.getvalue()
        if ((len(raw_png) + 2) // 3) * 4 <= spec.max_b64_bytes:
            return raw_png, "image/png", png_img.width, png_img.height

    # Composite alpha cleanly over neutral light background before JPEG encoding
    def _to_rgb_no_alpha(src: Any) -> Any:
        if src.mode in ("RGBA", "LA") or (src.mode == "P" and "transparency" in src.info):
            rgba = src.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (245, 245, 245))
            bg.paste(rgba, mask=rgba.split()[3])
            return bg
        if src.mode != "RGB":
            return src.convert("RGB")
        return src

    rgb = _to_rgb_no_alpha(cur)
    qualities = [spec.default_jpeg_quality, 76, 68, 58, 48, 38, 28]
    for scale_step in range(4):
        w, h = rgb.size
        for q in qualities:
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=q, optimize=True)
            raw_jpg = buf.getvalue()
            if ((len(raw_jpg) + 2) // 3) * 4 <= spec.max_b64_bytes:
                return raw_jpg, "image/jpeg", w, h
        # Downscale slightly if even quality 28 exceeded tier cap
        new_w = max(64, int(w * 0.8))
        new_h = max(64, int(h * 0.8))
        if (new_w, new_h) == (w, h):
            break
        rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Final guaranteed-within-budget fallback encode
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=24, optimize=True)
    return buf.getvalue(), "image/jpeg", rgb.width, rgb.height


def _normalize_with_pillow(
    raw_bytes: bytes,
    *,
    orig_format: str,
    spec: VisionDetailSpec,
) -> Tuple[bytes, str, int, int, int, int, bool, bool]:
    """Returns `(out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated_gif, was_resized)`."""
    from PIL import Image, ImageOps

    animated = False
    try:
        with Image.open(io.BytesIO(raw_bytes)) as opened:
            opened.load()
            if orig_format == "gif":
                n_frames = int(getattr(opened, "n_frames", 1) or 1)
                animated = n_frames > 1 or is_gif_animated(raw_bytes)
                opened.seek(0)
            # Apply EXIF orientation BEFORE reading dimensions or resizing
            transposed = ImageOps.exif_transpose(opened)
            if transposed is None:
                transposed = opened
            has_alpha = (
                transposed.mode in ("RGBA", "LA", "PA")
                or (transposed.mode == "P" and "transparency" in transposed.info)
            )
            # Normalize to sRGB-compatible RGB/RGBA
            working = transposed.convert("RGBA" if has_alpha else "RGB")
            orig_w, orig_h = int(working.width), int(working.height)
            if orig_w <= 0 or orig_h <= 0:
                raise VisionImageValidationError("Decoded image has zero dimensions.")
            was_resized = False
            max_edge = max(orig_w, orig_h)
            if max_edge > spec.max_edge_px:
                scale = spec.max_edge_px / float(max_edge)
                target_w = max(1, int(round(orig_w * scale)))
                target_h = max(1, int(round(orig_h * scale)))
                working = working.resize((target_w, target_h), Image.Resampling.LANCZOS)
                was_resized = True
            out_bytes, mime_type, norm_w, norm_h = _encode_pil_within_budget(
                working,
                orig_format=orig_format,
                spec=spec,
                has_alpha=has_alpha,
            )
            if (norm_w, norm_h) != (orig_w, orig_h):
                was_resized = True
            return out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated, was_resized
    except VisionImageValidationError:
        raise
    except Exception as exc:
        raise VisionImageValidationError(f"Failed to decode {orig_format.upper()} image: {exc}") from exc


def _sips_query_dimensions(sips_bin: str, img_path: Path) -> Tuple[int, int, bool]:
    proc = subprocess.run(
        [sips_bin, "-g", "pixelWidth", "-g", "pixelHeight", "-g", "hasAlpha", str(img_path)],
        capture_output=True,
        text=True,
        timeout=5.0,
    )
    if proc.returncode != 0:
        raise VisionImageValidationError(
            f"macOS sips could not inspect '{img_path.name}': {(proc.stderr or proc.stdout).strip()}"
        )
    w, h, has_alpha = 0, 0, False
    for line in (proc.stdout or "").splitlines():
        s = line.strip()
        if s.startswith("pixelWidth:"):
            try:
                w = int(s.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif s.startswith("pixelHeight:"):
            try:
                h = int(s.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif s.startswith("hasAlpha:"):
            has_alpha = s.split(":", 1)[1].strip().lower() == "yes"
    return w, h, has_alpha


def _normalize_with_sips(
    raw_bytes: bytes,
    *,
    orig_format: str,
    spec: VisionDetailSpec,
    source_path_hint: Optional[Path] = None,
) -> Tuple[bytes, str, int, int, int, int, bool, bool]:
    """Native macOS /usr/bin/sips image normalization fallback (supports HEIC/HEIF, PNG, JPEG, GIF, BMP, TIFF)."""
    sips_bin = _sips_path()
    if not sips_bin:
        raise VisionBackendUnavailableError(
            "No local image normalization backend available (Pillow not installed and macOS 'sips' unavailable). "
            "Install Pillow with: pip install 'Pillow>=10.0.0'"
        )
    animated = is_gif_animated(raw_bytes) if orig_format == "gif" else False
    ext_map = {
        "png": ".png",
        "jpeg": ".jpg",
        "webp": ".webp",
        "gif": ".gif",
        "bmp": ".bmp",
        "tiff": ".tiff",
        "heic": ".heic",
        "heif": ".heif",
    }
    ext = ext_map.get(orig_format, ".img")
    with tempfile.TemporaryDirectory(prefix="platodoom_sips_") as td:
        td_path = Path(td)
        if source_path_hint is not None and source_path_hint.is_file() and orig_format != "jpeg":
            in_path = source_path_hint
        else:
            in_path = td_path / f"input{ext}"
            in_path.write_bytes(raw_bytes)

        # Query native dims and handle EXIF rotation explicitly for JPEG when needed
        raw_w, raw_h, has_alpha = _sips_query_dimensions(sips_bin, in_path)
        if raw_w <= 0 or raw_h <= 0:
            raise VisionImageValidationError(
                f"Corrupted or unreadable {orig_format.upper()} image (0×0 pixels)."
            )

        work_src = in_path
        orig_w, orig_h = raw_w, raw_h
        if orig_format == "jpeg":
            orient = _read_jpeg_exif_orientation(raw_bytes)
            if orient in (2, 3, 4, 5, 6, 7, 8):
                rot_path = td_path / "oriented.jpg"
                shutil.copy2(str(in_path), str(rot_path))
                # Apply EXIF orientation via sips transforms
                if orient == 3:
                    subprocess.run([sips_bin, "-r", "180", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 6:
                    subprocess.run([sips_bin, "-r", "90", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 8:
                    subprocess.run([sips_bin, "-r", "270", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 2:
                    subprocess.run([sips_bin, "-f", "horizontal", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 4:
                    subprocess.run([sips_bin, "-f", "vertical", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 5:
                    subprocess.run([sips_bin, "-r", "90", "-f", "horizontal", str(rot_path)], capture_output=True, timeout=5.0)
                elif orient == 7:
                    subprocess.run([sips_bin, "-r", "270", "-f", "horizontal", str(rot_path)], capture_output=True, timeout=5.0)
                work_src = rot_path
                orig_w, orig_h, _ = _sips_query_dimensions(sips_bin, work_src)

        was_resized = False
        target_max = spec.max_edge_px
        need_resize = max(orig_w, orig_h) > target_max

        # Try lossless PNG first if alpha or PNG/GIF/BMP and within budget
        if orig_format in ("png", "gif", "bmp") or has_alpha:
            out_png = td_path / "out.png"
            cmd = [sips_bin, "-s", "format", "png"]
            if need_resize:
                cmd.extend(["-Z", str(target_max)])
            cmd.extend([str(work_src), "--out", str(out_png)])
            p_png = subprocess.run(cmd, capture_output=True, text=True, timeout=10.0)
            if p_png.returncode == 0 and out_png.is_file():
                png_bytes = out_png.read_bytes()
                if ((len(png_bytes) + 2) // 3) * 4 <= spec.max_b64_bytes:
                    nw, nh, _ = _sips_query_dimensions(sips_bin, out_png)
                    was_resized = (nw, nh) != (orig_w, orig_h)
                    return png_bytes, "image/png", orig_w, orig_h, nw, nh, animated, was_resized

        # Encode JPEG with adaptive quality + optional gentle downscale within tier budget
        eff_edge = min(max(orig_w, orig_h), target_max)
        qualities = [spec.default_jpeg_quality, 74, 64, 52, 40, 28]
        last_bytes = b""
        last_w, last_h = orig_w, orig_h
        for _step in range(4):
            for q in qualities:
                out_jpg = td_path / f"out_{eff_edge}_{q}.jpg"
                cmd = [
                    sips_bin,
                    "-s",
                    "format",
                    "jpeg",
                    "-s",
                    "formatOptions",
                    str(q),
                ]
                if eff_edge < max(orig_w, orig_h):
                    cmd.extend(["-Z", str(eff_edge)])
                cmd.extend([str(work_src), "--out", str(out_jpg)])
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10.0)
                if proc.returncode != 0 or not out_jpg.is_file():
                    err_txt = (proc.stderr or proc.stdout or "").strip()
                    raise VisionImageValidationError(
                        f"macOS sips failed to normalize {orig_format.upper()} image: {err_txt}"
                    )
                jpg_bytes = out_jpg.read_bytes()
                nw, nh, _ = _sips_query_dimensions(sips_bin, out_jpg)
                last_bytes, last_w, last_h = jpg_bytes, nw, nh
                if ((len(jpg_bytes) + 2) // 3) * 4 <= spec.max_b64_bytes:
                    was_resized = (nw, nh) != (orig_w, orig_h)
                    return jpg_bytes, "image/jpeg", orig_w, orig_h, nw, nh, animated, was_resized
            next_edge = max(64, int(eff_edge * 0.8))
            if next_edge == eff_edge:
                break
            eff_edge = next_edge

        was_resized = (last_w, last_h) != (orig_w, orig_h)
        return last_bytes, "image/jpeg", orig_w, orig_h, last_w, last_h, animated, was_resized


def normalize_image_bytes(
    raw_bytes: bytes,
    *,
    filename: str,
    abs_path: str,
    detail_tier: str = DEFAULT_VISION_DETAIL,
    source_kind: str = "tool_read",
    attachment_id: Optional[str] = None,
    source_path_hint: Optional[Path] = None,
    max_bytes: int = MAX_INPUT_FILE_BYTES,
) -> NormalizedImageAttachment:
    """Validates and normalizes raw raster image bytes locally into a NormalizedImageAttachment."""
    t0 = time.perf_counter()
    tier = normalize_detail_tier(detail_tier)
    spec = VISION_DETAIL_TIERS[tier]

    if not raw_bytes:
        raise VisionImageValidationError(f"Image '{filename}' is empty (0 bytes).")
    if len(raw_bytes) > int(max_bytes):
        raise VisionImageValidationError(
            f"Image '{filename}' is {len(raw_bytes) / (1024 * 1024):.1f} MiB, exceeding {max_bytes / (1024 * 1024):.0f} MiB limit."
        )
    orig_format, reason = sniff_image_format(raw_bytes[:2048], path_hint=filename)
    if not orig_format:
        raise VisionImageValidationError(f"Invalid image '{filename}': {reason}")

    has_pil = _pillow_available()
    has_sips = _sips_path() is not None

    out_bytes: bytes
    mime_type: str
    orig_w: int
    orig_h: int
    norm_w: int
    norm_h: int
    animated: bool
    was_resized: bool

    if orig_format in ("heic", "heif"):
        if has_pil and _pillow_heif_register():
            out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated, was_resized = _normalize_with_pillow(
                raw_bytes, orig_format=orig_format, spec=spec
            )
        elif has_sips:
            out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated, was_resized = _normalize_with_sips(
                raw_bytes, orig_format=orig_format, spec=spec, source_path_hint=source_path_hint
            )
        else:
            raise VisionBackendUnavailableError(
                "HEIC/HEIF image decoding requires macOS 'sips' or pillow-heif. "
                "Install with: pip install 'Pillow>=10.0.0' pillow-heif"
            )
    elif has_pil:
        out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated, was_resized = _normalize_with_pillow(
            raw_bytes, orig_format=orig_format, spec=spec
        )
    elif has_sips:
        out_bytes, mime_type, orig_w, orig_h, norm_w, norm_h, animated, was_resized = _normalize_with_sips(
            raw_bytes, orig_format=orig_format, spec=spec, source_path_hint=source_path_hint
        )
    else:
        raise VisionBackendUnavailableError(
            "No local image normalization backend available (Pillow not installed and macOS 'sips' unavailable). "
            "Install Pillow with: pip install 'Pillow>=10.0.0'"
        )

    b64_data = base64.b64encode(out_bytes).decode("ascii")
    sha256 = hashlib.sha256(out_bytes).hexdigest()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return NormalizedImageAttachment(
        attachment_id=attachment_id or f"img-{secrets.token_hex(4)}",
        filename=str(filename or "image.png"),
        source_path=str(abs_path or filename),
        abs_path=str(abs_path or filename),
        source_kind=str(source_kind or "file"),
        original_format=orig_format,
        mime_type=mime_type,
        orig_width=orig_w,
        orig_height=orig_h,
        norm_width=norm_w,
        norm_height=norm_h,
        detail_tier=tier,
        b64_data=b64_data,
        b64_bytes=len(b64_data),
        sha256=sha256,
        animated_gif=animated,
        was_resized=was_resized,
        normalized_ms=round(elapsed_ms, 2),
    )


def normalize_image_file(
    path: Path | str,
    *,
    detail_tier: str = DEFAULT_VISION_DETAIL,
    source_kind: str = "file",
    attachment_id: Optional[str] = None,
    cache_dir: Optional[Path] = None,
    max_bytes: int = MAX_INPUT_FILE_BYTES,
) -> NormalizedImageAttachment:
    """Validates and normalizes a local image file under the requested detail tier (<= 300 ms)."""
    resolved, _fmt, _size = validate_image_file(path, max_bytes=max_bytes)
    try:
        raw_bytes = resolved.read_bytes()
    except OSError as exc:
        raise VisionImageValidationError(f"Failed to read image file '{resolved}': {exc}") from exc

    att = normalize_image_bytes(
        raw_bytes,
        filename=resolved.name,
        abs_path=str(resolved),
        detail_tier=detail_tier,
        source_kind=source_kind,
        attachment_id=attachment_id,
        source_path_hint=resolved,
        max_bytes=max_bytes,
    )
    att.source_path = str(path)
    if cache_dir is not None and source_kind == "clipboard":
        att.temp_cache_path = str(resolved)
    return att


# ---------------------------------------------------------------------------
# macOS Clipboard Image Capture (<= 500 ms, never hijacks plain text)
# ---------------------------------------------------------------------------

def _next_clipboard_filename(cache_dir: Path, ext: str = ".png") -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(cache_dir), 0o700)
    except OSError:
        pass
    existing = sorted(cache_dir.glob("clipboard_*"))
    max_num = 0
    for p in existing:
        m = re.match(r"clipboard_(\d+)", p.stem)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return cache_dir / f"clipboard_{max_num + 1:03d}{ext}"


def capture_clipboard_image(
    cache_dir: Path,
    *,
    timeout_sec: float = 1.5,
) -> ClipboardCaptureResult:
    """
    Captures image data from the macOS clipboard into `<cache_dir>/clipboard_NNN.png` via a single
    `/usr/bin/osascript` invocation (typically ~150 ms, <= 500 ms budget).

    - If clipboard contains plain text (and no PNG screenshot), returns `kind="text"` with text
      so normal text paste works untouched.
    - If clipboard is empty or unreachable (headless / SSH), returns `kind="empty"` or `"unavailable"`
      with an actionable inline hint.
    """
    t0 = time.perf_counter()
    if platform.system() != "Darwin":
        return ClipboardCaptureResult(
            kind="unavailable",
            hint="Clipboard image capture is unavailable on this host — use @path/to/image.png or /attach <path>.",
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    if (os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY")) and not os.environ.get("PLATODOOM_ALLOW_SSH_CLIPBOARD"):
        return ClipboardCaptureResult(
            kind="unavailable",
            hint="Headless/SSH session detected (no GUI clipboard) — use @path/to/image.png or /attach <path>.",
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    osascript_bin = shutil.which("osascript") or ("/usr/bin/osascript" if Path("/usr/bin/osascript").is_file() else None)
    if not osascript_bin:
        return ClipboardCaptureResult(
            kind="unavailable",
            hint="Clipboard tool (osascript) unavailable — use @path/to/image.png or /attach <path>.",
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    out_png = _next_clipboard_filename(cache_dir, ".png")
    out_tiff = out_png.with_suffix(".tiff")
    applescript = r'''
on run argv
    set pngTarget to item 1 of argv
    set tiffTarget to item 2 of argv
    try
        set infoList to (clipboard info)
    on error
        return "UNAVAILABLE"
    end try
    if (count of infoList) is 0 then
        return "EMPTY"
    end if
    set hasPNG to false
    set hasTIFF to false
    set hasText to false
    repeat with itemPair in infoList
        set cls to item 1 of itemPair
        if cls is «class PNGf» then
            set hasPNG to true
        else if cls is TIFF picture then
            set hasTIFF to true
        else if cls is «class utf8» or cls is string or cls is Unicode text then
            set hasText to true
        end if
    end repeat
    if hasPNG then
        try
            set imgData to the clipboard as «class PNGf»
            set fRef to open for access (POSIX file pngTarget) with write permission
            set eof of fRef to 0
            write imgData to fRef
            close access fRef
            return "IMAGE_PNG"
        on error errMsg
            try
                close access (POSIX file pngTarget)
            end try
        end try
    end if
    if hasTIFF and (not hasText) then
        try
            set imgData to the clipboard as TIFF picture
            set fRef to open for access (POSIX file tiffTarget) with write permission
            set eof of fRef to 0
            write imgData to fRef
            close access fRef
            return "IMAGE_TIFF"
        on error errMsg
            try
                close access (POSIX file tiffTarget)
            end try
        end try
    end if
    if hasText then
        try
            set txtVal to the clipboard as «class utf8»
            return "TEXT:" & txtVal
        on error
            try
                set txtVal to the clipboard as string
                return "TEXT:" & txtVal
            on error
                return "TEXT:"
            end try
        end try
    end if
    return "EMPTY"
end run
'''
    try:
        proc = subprocess.run(
            [osascript_bin, "-e", applescript, str(out_png), str(out_tiff)],
            capture_output=True,
            text=True,
            timeout=max(0.2, float(timeout_sec)),
        )
    except subprocess.TimeoutExpired:
        return ClipboardCaptureResult(
            kind="unavailable",
            hint="Clipboard probe timed out — use @path/to/image.png or /attach <path>.",
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    except OSError as exc:
        return ClipboardCaptureResult(
            kind="unavailable",
            hint=f"Clipboard unavailable ({exc}) — use @path/to/image.png or /attach <path>.",
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    out_str = (proc.stdout or "").rstrip("\r\n")
    if proc.returncode != 0 or out_str == "UNAVAILABLE":
        return ClipboardCaptureResult(
            kind="unavailable",
            hint="Clipboard access unavailable — use @path/to/image.png or /attach <path>.",
            elapsed_ms=elapsed_ms,
        )
    if out_str == "IMAGE_PNG" and out_png.is_file() and out_png.stat().st_size > 0:
        try:
            os.chmod(str(out_png), 0o600)
        except OSError:
            pass
        return ClipboardCaptureResult(kind="image", image_path=out_png, elapsed_ms=elapsed_ms)
    if out_str == "IMAGE_TIFF" and out_tiff.is_file() and out_tiff.stat().st_size > 0:
        # Convert TIFF capture to clean PNG if possible so filename stays clipboard_NNN.png
        converted_path = out_tiff
        sips_bin = _sips_path()
        if sips_bin:
            conv = subprocess.run(
                [sips_bin, "-s", "format", "png", str(out_tiff), "--out", str(out_png)],
                capture_output=True,
                timeout=3.0,
            )
            if conv.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 0:
                try:
                    out_tiff.unlink()
                except OSError:
                    pass
                converted_path = out_png
        try:
            os.chmod(str(converted_path), 0o600)
        except OSError:
            pass
        return ClipboardCaptureResult(kind="image", image_path=converted_path, elapsed_ms=elapsed_ms)
    if out_str.startswith("TEXT:"):
        return ClipboardCaptureResult(kind="text", text=out_str[5:], elapsed_ms=elapsed_ms)
    return ClipboardCaptureResult(
        kind="empty",
        hint="Clipboard has no image — use @path/to/image.png or /attach <path>.",
        elapsed_ms=elapsed_ms,
    )


# ---------------------------------------------------------------------------
# Terminal Path Unescaping, Drag-and-Drop, @Mention Parsing & Tab Completion
# ---------------------------------------------------------------------------

def unescape_terminal_path(raw_text: str) -> str:
    """
    Unescapes terminal drag-and-drop / shell-escaped local paths:
    handles single/double quotes, backslash-escaped spaces/chars, Unicode, and file:// URIs.
    """
    s = str(raw_text or "").strip()
    if not s:
        return ""
    was_quoted = False
    if len(s) >= 2 and ((s[0] == "'" and s[-1] == "'") or (s[0] == '"' and s[-1] == '"')):
        q = s[0]
        s = s[1:-1]
        was_quoted = True
        if q == '"':
            s = re.sub(r'\\(["\\$`])', r"\1", s)
    if s.startswith("file://"):
        parsed = urllib.parse.urlparse(s)
        netloc = parsed.netloc
        path_part = urllib.parse.unquote(parsed.path)
        if netloc and netloc.lower() != "localhost":
            s = f"//{netloc}{path_part}"
        else:
            s = path_part
    elif not was_quoted:
        # Unescape shell-backslash escapes like `\ `, `\(`, `\)`, `\'`, `\"`, `\\`, `\&`, `\[`, `\]`, `\~`
        out: List[str] = []
        i = 0
        n = len(s)
        while i < n:
            if s[i] == "\\" and i + 1 < n:
                out.append(s[i + 1])
                i += 2
            else:
                out.append(s[i])
                i += 1
        s = "".join(out)
    return s


def _split_shell_paste_tokens(text: str) -> List[str]:
    """Splits a drag-and-drop paste string into path tokens respecting quotes and backslash escapes."""
    tokens: List[str] = []
    cur: List[str] = []
    i = 0
    n = len(text)
    in_quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if in_quote:
            if ch == "\\" and in_quote == '"' and i + 1 < n:
                cur.append(ch)
                cur.append(text[i + 1])
                i += 2
                continue
            cur.append(ch)
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_quote = ch
            cur.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            cur.append(ch)
            cur.append(text[i + 1])
            i += 2
            continue
        if ch.isspace():
            if cur:
                tokens.append("".join(cur))
                cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    if cur:
        tokens.append("".join(cur))
    return tokens


def _resolve_candidate_path(unescaped: str, cwd: Path) -> Optional[Path]:
    if not unescaped:
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", unescaped):
        return None
    try:
        p = Path(unescaped).expanduser()
        if not p.is_absolute():
            p = cwd / p
        return p.resolve()
    except OSError:
        return None


def extract_drag_and_drop_paths(pasted_text: str, cwd: Path | str) -> List[Path]:
    """
    Returns a list of verified local raster image paths ONLY if ALL whitespace-separated tokens
    in `pasted_text` resolve to existing local files with supported raster magic bytes.
    Otherwise returns `[]` so normal plain-text paste is untouched.
    """
    raw = str(pasted_text or "").strip()
    if not raw:
        return []
    cwd_path = Path(cwd).expanduser().resolve()
    tokens = _split_shell_paste_tokens(raw)
    if not tokens:
        return []
    resolved_paths: List[Path] = []
    for tok in tokens:
        unesc = unescape_terminal_path(tok)
        cand = _resolve_candidate_path(unesc, cwd_path)
        if cand is None or not cand.is_file():
            return []
        try:
            with cand.open("rb") as fh:
                head = fh.read(2048)
        except OSError:
            return []
        fmt, _reason = sniff_image_format(head, path_hint=str(cand))
        if not fmt:
            return []
        resolved_paths.append(cand)
    return resolved_paths


def _looks_like_explicit_media_token(unescaped: str) -> bool:
    ext = Path(unescaped).suffix.lower()
    if ext in SUPPORTED_RASTER_EXTENSIONS or ext in UNSUPPORTED_MEDIA_EXTENSIONS:
        return True
    return False


def parse_at_mentions(text: str, cwd: Path | str) -> ParsedPromptMedia:
    """
    Parses `@path` mentions from a user prompt (quoted, backslash-escaped, or bare):
    - Strictly ignores emails (`user@example.com`), handles (`@poteto`), and decorators (`@dataclass`, `@pytest.mark.skip`).
    - Resolves existing raster image files into `image_paths` (validated via magic bytes).
    - Keeps existing non-image workspace files in `text_file_refs` as lightweight references.
    - Fails fast into `rejected_errors` on missing explicit image/media paths, corrupt/spoofed images,
      oversized files (> 50 MiB), or unsupported binary media containers (PDF, SVG, video).
    """
    cwd_path = Path(cwd).expanduser().resolve()
    src = str(text or "")
    n = len(src)
    image_paths: List[Path] = []
    text_file_refs: List[Path] = []
    rejected_errors: List[str] = []
    warnings: List[str] = []
    seen_images: set[Path] = set()
    seen_texts: set[Path] = set()

    i = 0
    while i < n:
        if src[i] != "@":
            i += 1
            continue
        # Only match @ at start-of-string or after whitespace / opening punctuation
        if i > 0 and not (src[i - 1].isspace() or src[i - 1] in "([{,;"):
            i += 1
            continue
        j = i + 1
        if j >= n or src[j].isspace():
            i += 1
            continue

        # Parse token after '@'
        if src[j] in ("'", '"'):
            q = src[j]
            k = j + 1
            while k < n and src[k] != q:
                if src[k] == "\\" and q == '"' and k + 1 < n:
                    k += 2
                else:
                    k += 1
            raw_tok = src[j : min(n, k + 1)]
            i = min(n, k + 1)
        else:
            k = j
            while k < n and not src[k].isspace():
                if src[k] == "\\" and k + 1 < n:
                    k += 2
                else:
                    k += 1
            raw_tok = src[j:k]
            i = k

        unesc = unescape_terminal_path(raw_tok)
        if not unesc:
            continue

        cand = _resolve_candidate_path(unesc, cwd_path)
        trimmed_unesc = unesc.rstrip(".,;:!?)]}\"'")
        if (cand is None or not cand.exists()) and trimmed_unesc and trimmed_unesc != unesc:
            alt = _resolve_candidate_path(trimmed_unesc, cwd_path)
            if alt is not None and (alt.exists() or _looks_like_explicit_media_token(trimmed_unesc)):
                unesc = trimmed_unesc
                cand = alt

        if cand is not None and cand.is_file():
            ext = cand.suffix.lower()
            if ext in UNSUPPORTED_MEDIA_EXTENSIONS:
                try:
                    with cand.open("rb") as fh:
                        head = fh.read(2048)
                except OSError:
                    head = b""
                _fmt, reason = sniff_image_format(head, path_hint=str(cand))
                rejected_errors.append(
                    f"Unsupported media '@{unesc}': {reason or 'unsupported binary format.'}"
                )
                continue
            try:
                size = cand.stat().st_size
                with cand.open("rb") as fh:
                    head = fh.read(2048)
            except OSError as exc:
                rejected_errors.append(f"Cannot read '@{unesc}': {exc}")
                continue
            fmt, reason = sniff_image_format(head, path_hint=str(cand))
            if fmt:
                if size <= 0:
                    rejected_errors.append(f"Image '@{unesc}' is empty (0 bytes).")
                elif size > MAX_INPUT_FILE_BYTES:
                    rejected_errors.append(
                        f"Image '@{unesc}' is {size / (1024 * 1024):.1f} MiB, exceeding the 50 MiB safety limit."
                    )
                elif cand not in seen_images:
                    seen_images.add(cand)
                    image_paths.append(cand)
                continue
            # Check if magic bytes explicitly detected PDF/SVG/video even with unusual extension
            if reason and any(k in reason for k in ("PDF", "SVG", "video", "ISO-BMFF")):
                rejected_errors.append(f"Unsupported media '@{unesc}': {reason}")
                continue
            # If the file has an image extension (e.g. .png/.jpg) but failed magic-byte check -> fail fast!
            if ext in SUPPORTED_RASTER_EXTENSIONS:
                rejected_errors.append(f"Invalid image '@{unesc}': {reason or 'corrupted or spoofed file.'}")
                continue
            # Otherwise it is a valid non-image workspace file (keep lightweight reference)
            if cand not in seen_texts:
                seen_texts.add(cand)
                text_file_refs.append(cand)
        else:
            # Non-existent target: ONLY error if it clearly targets an image/media file!
            # Leaves @poteto, @dataclass, @pytest.mark.skip untouched with zero errors.
            if _looks_like_explicit_media_token(unesc):
                ext = Path(unesc).suffix.lower()
                if ext in UNSUPPORTED_MEDIA_EXTENSIONS:
                    rejected_errors.append(
                        f"Unsupported media format '@{unesc}' ({ext.lstrip('.').upper()}). "
                        f"Only static raster images ({_SUPPORTED_FORMATS_LABEL}) are supported."
                    )
                else:
                    rejected_errors.append(f"Image file not found: '@{unesc}'.")

    return ParsedPromptMedia(
        clean_text=src,
        image_paths=image_paths,
        text_file_refs=text_file_refs,
        rejected_errors=rejected_errors,
        warnings=warnings,
    )


def complete_at_path_token(
    buf: str,
    cursor: int,
    cwd: Path | str,
    *,
    max_results: int = 20,
) -> Tuple[str, int, List[str]]:
    """
    Computes Tab autocompletion for an `@<prefix>` path token at `cursor`.
    Ignores emails (e.g., `alice@example.com`).
    Returns `(new_buf, new_cursor, candidate_display_list)`.
    """
    s = str(buf or "")
    pos = max(0, min(int(cursor), len(s)))
    # Walk backwards to find token start
    start = pos
    while start > 0 and not s[start - 1].isspace():
        start -= 1
    token = s[start:pos]
    if not token.startswith("@"):
        return s, pos, []
    prefix_raw = token[1:]
    prefix = unescape_terminal_path(prefix_raw)
    cwd_path = Path(cwd).expanduser().resolve()

    if "/" in prefix:
        dir_part, name_prefix = prefix.rsplit("/", 1)
        base_dir_str = dir_part + "/"
        if dir_part.startswith("~"):
            search_dir = Path(dir_part).expanduser()
        elif dir_part.startswith("/"):
            search_dir = Path(dir_part)
        else:
            search_dir = cwd_path / dir_part
    else:
        base_dir_str = ""
        name_prefix = prefix
        search_dir = cwd_path

    if not search_dir.is_dir():
        return s, pos, []

    matches: List[str] = []
    try:
        entries = sorted(search_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError:
        return s, pos, []

    low_pref = name_prefix.lower()
    for ent in entries:
        if ent.name.startswith(".") and not name_prefix.startswith("."):
            continue
        if not ent.name.lower().startswith(low_pref):
            continue
        rel_val = base_dir_str + ent.name + ("/" if ent.is_dir() else "")
        matches.append(rel_val)
        if len(matches) >= max_results:
            break

    if not matches:
        return s, pos, []

    def _format_at_insert(rel: str) -> str:
        if any(ch.isspace() for ch in rel):
            return "@" + rel.replace(" ", "\\ ")
        return "@" + rel

    if len(matches) == 1:
        inserted = _format_at_insert(matches[0])
        new_buf = s[:start] + inserted + s[pos:]
        return new_buf, start + len(inserted), matches

    # Compute longest common prefix among matches
    lcp = os.path.commonprefix(matches)
    if len(lcp) > len(prefix):
        inserted = _format_at_insert(lcp)
        new_buf = s[:start] + inserted + s[pos:]
        return new_buf, start + len(inserted), matches
    return s, pos, matches


# ---------------------------------------------------------------------------
# Wire-Level Multimodal Policy & Local Loopback Transport Proxy
# ---------------------------------------------------------------------------

def _parse_data_url(url: str) -> Optional[Tuple[str, str]]:
    if not isinstance(url, str) or not url.startswith("data:"):
        return None
    comma = url.find(",")
    if comma < 0:
        return None
    meta = url[5:comma]
    b64 = url[comma + 1 :]
    if ";base64" not in meta.lower():
        return None
    mime = meta.split(";", 1)[0].strip() or "image/png"
    return mime, b64


def _extract_image_part_info(part: Mapping[str, Any]) -> Optional[Tuple[str, str, str]]:
    """
    Extracts `(kind, mime_type, b64_data)` from an OpenAI-compatible image content part.
    Returns None if `part` is not an image block.
    """
    ptype = str(part.get("type") or "").strip().lower()
    if ptype == "image_url":
        iu = part.get("image_url")
        url = iu.get("url") if isinstance(iu, Mapping) else (iu if isinstance(iu, str) else "")
        parsed = _parse_data_url(str(url or ""))
        if parsed:
            return ("image_url", parsed[0], parsed[1])
        if url:
            return ("image_url_remote", "image/unknown", "")
        return None
    if ptype in ("image", "input_image"):
        if isinstance(part.get("data"), str):
            mime = str(part.get("mimeType") or part.get("mime_type") or "image/png")
            return (ptype, mime, part["data"])
        if isinstance(part.get("image_url"), str):
            parsed = _parse_data_url(part["image_url"])
            if parsed:
                return (ptype, parsed[0], parsed[1])
    return None


def _build_tool_call_path_map(messages: Sequence[Mapping[str, Any]]) -> Dict[str, str]:
    """Maps tool_call_id -> local file path from preceding assistant tool_calls arguments."""
    out: Dict[str, str] = {}
    for msg in messages:
        if not isinstance(msg, Mapping):
            continue
        tcs = msg.get("tool_calls")
        if not isinstance(tcs, list):
            continue
        for tc in tcs:
            if not isinstance(tc, Mapping):
                continue
            tc_id = str(tc.get("id") or "").strip()
            fn = tc.get("function")
            if not tc_id or not isinstance(fn, Mapping):
                continue
            raw_args = fn.get("arguments")
            args_d: Optional[Mapping[str, Any]] = None
            if isinstance(raw_args, Mapping):
                args_d = raw_args
            elif isinstance(raw_args, str):
                try:
                    parsed = json.loads(raw_args)
                    if isinstance(parsed, Mapping):
                        args_d = parsed
                except Exception:
                    pass
            if isinstance(args_d, Mapping):
                p = args_d.get("path") or args_d.get("file_path") or args_d.get("filepath") or args_d.get("file")
                if isinstance(p, str) and p.strip():
                    out[tc_id] = p.strip()
    return out


def _detect_synthetic_tool_result_path(
    messages: Sequence[Mapping[str, Any]],
    msg_idx: int,
    tool_call_paths: Mapping[str, str],
) -> Tuple[Optional[str], Optional[str]]:
    """
    Correlates `omp`'s synthetic `role: 'user'` message ('Attached image(s) from tool result:')
    or a multimodal `role: 'tool'` message back to its `(tool_call_id, path)`.
    """
    msg = messages[msg_idx]
    role = str(msg.get("role") or "").strip().lower()
    if role == "tool":
        tc_id = str(msg.get("tool_call_id") or "").strip() or None
        return tc_id, tool_call_paths.get(tc_id or "")
    # omp openai-completions.ts places a synthetic user message directly after role=='tool' messages
    if role == "user":
        content = msg.get("content")
        is_tool_attach = False
        if isinstance(content, list):
            for p in content:
                if isinstance(p, Mapping) and str(p.get("type") or "") == "text":
                    if "attached image" in str(p.get("text") or "").lower() and "tool result" in str(p.get("text") or "").lower():
                        is_tool_attach = True
                        break
        if is_tool_attach:
            for back in range(msg_idx - 1, max(-1, msg_idx - 6), -1):
                prev = messages[back]
                if not isinstance(prev, Mapping):
                    continue
                if str(prev.get("role") or "").strip().lower() == "tool":
                    tc_id = str(prev.get("tool_call_id") or "").strip() or None
                    p = tool_call_paths.get(tc_id or "")
                    if p:
                        return tc_id, p
                elif str(prev.get("role") or "").strip().lower() == "assistant":
                    break
    return None, None


def enforce_outbound_multimodal_policy(
    payload: Mapping[str, Any],
    *,
    vision_enabled: bool,
    detail_tier: str = DEFAULT_VISION_DETAIL,
    active_image_budget: int = DEFAULT_ACTIVE_IMAGE_BUDGET,
    max_request_image_b64_bytes: int = MAX_REQUEST_IMAGE_B64_BYTES,
    image_ledger: Optional[VisionImageLedger] = None,
    insert_multi_image_separators: bool = True,
    normalize_tool_images: bool = True,
    engine: str = "auto",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Deterministic wire-level multimodal enforcer applied before requests leave localhost:
    1. Rejects payloads containing images when `vision_enabled` is False (`VisionDisabledRequestError`).
    2. Aligns agent `read`-tool images to `detail_tier` (auto-upgrading repeat reads of the same path
       to `'high'`, cached in `image_ledger.reencoded_cache` by `(sha256, tier)` -> 0 ms on re-sends).
    3. Enforces active pixel window `<= active_image_budget` (default 4) AND total outbound image
       base64 `<= max_request_image_b64_bytes` (default 2.0 MiB), replacing evicted image parts in
       place with deterministic FS-025 eviction stubs while preserving 100% of assistant text.
    4. Inserts idempotent `Image N (<filename>):` text separators before every live `image_url` part
       when >= 2 live images remain in a single message.

    Returns `(rewritten_payload, stats_dict)`.
    """
    eff_tier = normalize_detail_tier(detail_tier)
    eff_budget = max(1, int(active_image_budget or DEFAULT_ACTIVE_IMAGE_BUDGET))
    eff_max_b64 = max(1024, int(max_request_image_b64_bytes or MAX_REQUEST_IMAGE_B64_BYTES))
    ledger = image_ledger if image_ledger is not None else VisionImageLedger()

    out = copy.deepcopy(dict(payload))
    messages = out.get("messages")
    if not isinstance(messages, list):
        return out, {"live_images": 0, "evicted_images": 0, "total_b64_bytes": 0, "separators_inserted": 0}

    tool_call_paths = _build_tool_call_path_map(messages)

    # Pass 1: Collect every image part occurrence across all messages
    occurrences: List[Dict[str, Any]] = []
    for msg_idx, msg in enumerate(messages):
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "").strip().lower()
        if role == "assistant":
            continue  # Never strip or alter assistant observations
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        tc_id, tool_path = _detect_synthetic_tool_result_path(messages, msg_idx, tool_call_paths)
        is_tool_image_msg = (role == "tool") or (tc_id is not None) or (tool_path is not None)
        for part_idx, part in enumerate(content):
            if not isinstance(part, dict):
                continue
            extracted = _extract_image_part_info(part)
            if extracted is None:
                continue
            kind, mime, b64_data = extracted
            if not vision_enabled:
                raise VisionDisabledRequestError(
                    "Vision is currently OFF (text-only). Enable Vision with `/vision on` or `--vision` before sending images."
                )

            raw_bytes = b""
            sha = ""
            if b64_data:
                try:
                    raw_bytes = base64.b64decode(b64_data, validate=False)
                    sha = hashlib.sha256(raw_bytes).hexdigest()
                except Exception:
                    sha = hashlib.sha256(b64_data.encode("ascii", "ignore")).hexdigest()

            rec = ledger.lookup_by_sha256(sha) if sha else None

            # Align agent `read`-tool images to session detail_tier (or upgrade repeat read to 'high')
            if normalize_tool_images and is_tool_image_msg and raw_bytes and rec is None:
                abs_p = str(Path(tool_path).expanduser().resolve()) if tool_path else f"tool_image_{msg_idx}_{part_idx}.png"
                fname = Path(tool_path).name if tool_path else f"tool_image_{msg_idx}_{part_idx}.png"
                target_tier = ledger.get_or_assign_tool_call_tier(tc_id, abs_p, eff_tier)
                cached = ledger.get_reencoded(sha, target_tier)
                if cached is not None:
                    new_mime, new_b64, nw, nh, ow, oh = cached
                else:
                    # If the original file exists on disk and target_tier == 'high', normalize from disk so we get crisp 1568px!
                    disk_bytes = raw_bytes
                    if tool_path:
                        try:
                            p_disk = Path(tool_path).expanduser().resolve()
                            if p_disk.is_file() and p_disk.stat().st_size <= MAX_INPUT_FILE_BYTES:
                                disk_bytes = p_disk.read_bytes()
                        except OSError:
                            pass
                    try:
                        norm_att = normalize_image_bytes(
                            disk_bytes,
                            filename=fname,
                            abs_path=abs_p,
                            detail_tier=target_tier,
                            source_kind="tool_read",
                        )
                        new_mime = norm_att.mime_type
                        new_b64 = norm_att.b64_data
                        nw, nh = norm_att.norm_width, norm_att.norm_height
                        ow, oh = norm_att.orig_width, norm_att.orig_height
                        ledger.put_reencoded(sha, target_tier, (new_mime, new_b64, nw, nh, ow, oh))
                    except Exception:
                        ow, oh = read_raster_header_dimensions(raw_bytes)
                        new_mime, new_b64, nw, nh = mime, b64_data, ow, oh

                # Update content part in-place with normalized image data URI
                data_url = f"data:{new_mime};base64,{new_b64}"
                part["type"] = "image_url"
                part["image_url"] = {"url": data_url}
                part.pop("data", None)
                part.pop("mimeType", None)
                b64_data = new_b64
                mime = new_mime
                new_sha = hashlib.sha256(base64.b64decode(new_b64)).hexdigest()
                rec = ImageHistoryRecord(
                    attachment_id=f"tool-{tc_id or secrets.token_hex(3)}",
                    filename=fname,
                    abs_path=abs_p,
                    orig_width=ow,
                    orig_height=oh,
                    norm_width=nw,
                    norm_height=nh,
                    detail_tier=target_tier,
                    sha256=new_sha,
                    turn_index=msg_idx,
                    source_kind="tool_read",
                )
                ledger.register(rec)

            if rec is None:
                ow, oh = read_raster_header_dimensions(raw_bytes) if raw_bytes else (0, 0)
                fname = Path(tool_path).name if tool_path else f"image_{len(occurrences) + 1}.png"
                abs_p = str(Path(tool_path).expanduser().resolve()) if tool_path else fname
                rec = ImageHistoryRecord(
                    attachment_id=f"img-{msg_idx}-{part_idx}",
                    filename=fname,
                    abs_path=abs_p,
                    orig_width=ow,
                    orig_height=oh,
                    norm_width=ow,
                    norm_height=oh,
                    detail_tier=eff_tier,
                    sha256=sha,
                    turn_index=msg_idx,
                    source_kind="tool_read" if is_tool_image_msg else "file",
                )

            occurrences.append(
                {
                    "msg_idx": msg_idx,
                    "part_idx": part_idx,
                    "b64_len": len(b64_data),
                    "record": rec,
                    "evicted": False,
                }
            )

    if not occurrences:
        return out, {"live_images": 0, "evicted_images": 0, "total_b64_bytes": 0, "separators_inserted": 0}

    # Pass 2: Oldest-first eviction enforcing <= active_image_budget AND <= max_request_image_b64_bytes
    live_indices = list(range(len(occurrences)))
    while len(live_indices) > eff_budget:
        drop_i = live_indices.pop(0)
        occurrences[drop_i]["evicted"] = True

    def _live_b64_sum() -> int:
        return sum(int(occurrences[i]["b64_len"]) for i in live_indices)

    while len(live_indices) > 1 and _live_b64_sum() > eff_max_b64:
        drop_i = live_indices.pop(0)
        occurrences[drop_i]["evicted"] = True

    evicted_count = 0
    for occ in occurrences:
        if occ["evicted"]:
            evicted_count += 1
            rec = occ["record"]
            rec.evicted = True
            msg_content = messages[occ["msg_idx"]]["content"]
            msg_content[occ["part_idx"]] = {
                "type": "text",
                "text": build_eviction_stub(rec),
            }

    # Pass 3: Idempotent ordinal+filename text separators when >= 2 live images appear in one message
    separators_inserted = 0
    if insert_multi_image_separators:
        occ_by_msg_part: Dict[Tuple[int, int], ImageHistoryRecord] = {
            (o["msg_idx"], o["part_idx"]): o["record"]
            for o in occurrences
            if not o["evicted"]
        }
        for msg_idx, msg in enumerate(messages):
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            live_parts = [
                p_idx
                for p_idx, p in enumerate(content)
                if isinstance(p, dict) and _extract_image_part_info(p) is not None
            ]
            if len(live_parts) < 2:
                continue
            rebuilt: List[Any] = []
            ordinal = 0
            for p_idx, p in enumerate(content):
                if isinstance(p, dict) and _extract_image_part_info(p) is not None:
                    ordinal += 1
                    rec = occ_by_msg_part.get((msg_idx, p_idx))
                    fname = rec.filename if rec is not None else f"image_{ordinal}.png"
                    already_labeled = False
                    if rebuilt and isinstance(rebuilt[-1], dict) and str(rebuilt[-1].get("type") or "") == "text":
                        prev_txt = str(rebuilt[-1].get("text") or "").strip()
                        if _SEPARATOR_RE.match(prev_txt):
                            already_labeled = True
                    if not already_labeled:
                        rebuilt.append({"type": "text", "text": build_llama_cpp_image_separator(ordinal, fname)})
                        separators_inserted += 1
                rebuilt.append(p)
            msg["content"] = rebuilt

    return out, {
        "live_images": len(live_indices),
        "evicted_images": evicted_count,
        "total_b64_bytes": _live_b64_sum(),
        "separators_inserted": separators_inserted,
    }


class LocalVisionTransportProxy:
    """
    Per-session local loopback HTTP proxy (`127.0.0.1:<ephemeral>`) positioned between `omp`
    and the upstream Colab/local OpenAI-compatible server.

    Applies `enforce_outbound_multimodal_policy()` on `/v1/chat/completions` BEFORE pixels leave
    localhost, and transparently streams SSE/JSON responses with `TCP_NODELAY` and zero buffering.
    """

    def __init__(
        self,
        upstream_base_url: str,
        *,
        api_key: Optional[str] = None,
        vision_enabled: bool = True,
        detail_tier: str = DEFAULT_VISION_DETAIL,
        active_image_budget: int = DEFAULT_ACTIVE_IMAGE_BUDGET,
        max_request_image_b64_bytes: int = MAX_REQUEST_IMAGE_B64_BYTES,
        image_ledger: Optional[VisionImageLedger] = None,
        engine: str = "auto",
        timeout_sec: Optional[float] = None,
        connect_timeout_sec: float = 10.0,
    ) -> None:
        raw_up = str(upstream_base_url or "").strip().rstrip("/")
        if raw_up.endswith("/v1"):
            raw_up = raw_up[:-3].rstrip("/")
        self.upstream_origin = raw_up
        self.api_key = str(api_key or "").strip() or None
        self.timeout_sec: Optional[float] = None if timeout_sec is None else max(0.1, float(timeout_sec))
        self.connect_timeout_sec: float = max(1.0, float(connect_timeout_sec))

        self._policy_lock = threading.Lock()
        self.vision_enabled = bool(vision_enabled)
        self.detail_tier = normalize_detail_tier(detail_tier)
        self.active_image_budget = max(1, int(active_image_budget or DEFAULT_ACTIVE_IMAGE_BUDGET))
        self.max_request_image_b64_bytes = max(100 * 1024, int(max_request_image_b64_bytes or MAX_REQUEST_IMAGE_B64_BYTES))
        self.engine = str(engine or "auto")
        self.image_ledger = image_ledger if image_ledger is not None else VisionImageLedger()

        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: Optional[int] = None
        self.last_stats: Dict[str, Any] = {}

    def update_policy(
        self,
        *,
        vision_enabled: Optional[bool] = None,
        detail_tier: Optional[str] = None,
        active_image_budget: Optional[int] = None,
        engine: Optional[str] = None,
        image_ledger: Optional[VisionImageLedger] = None,
    ) -> None:
        with self._policy_lock:
            if vision_enabled is not None:
                self.vision_enabled = bool(vision_enabled)
            if detail_tier is not None:
                self.detail_tier = normalize_detail_tier(detail_tier)
            if active_image_budget is not None and int(active_image_budget) > 0:
                self.active_image_budget = int(active_image_budget)
            if engine is not None:
                self.engine = str(engine)
            if image_ledger is not None:
                self.image_ledger = image_ledger

    def _snapshot_policy(self) -> Dict[str, Any]:
        with self._policy_lock:
            return {
                "vision_enabled": self.vision_enabled,
                "detail_tier": self.detail_tier,
                "active_image_budget": self.active_image_budget,
                "max_request_image_b64_bytes": self.max_request_image_b64_bytes,
                "engine": self.engine,
                "image_ledger": self.image_ledger,
            }

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise RuntimeError("LocalVisionTransportProxy has not been started.")
        return f"http://127.0.0.1:{self.port}/v1"

    def start(self) -> str:
        if self._server is not None and self.port is not None:
            return self.base_url

        proxy = self

        class _ProxyHTTPServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json_error(self, status: int, code: str, message: str) -> None:
                body = json.dumps({"error": {"code": code, "message": message}}).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()

            def _forward(self, method: str) -> None:
                try:
                    self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except OSError:
                    pass
                content_length = int(self.headers.get("Content-Length") or "0")
                raw_body = self.rfile.read(content_length) if content_length > 0 else b""
                req_path = self.path or "/"
                parsed_path = urllib.parse.urlsplit(req_path).path.rstrip("/")

                if method == "POST" and parsed_path in ("/v1/chat/completions", "/chat/completions"):
                    try:
                        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
                    except Exception as exc:
                        self._send_json_error(400, "invalid_json", f"Invalid JSON body: {exc}")
                        return
                    if isinstance(payload, dict):
                        pol = proxy._snapshot_policy()
                        try:
                            rewritten, stats = enforce_outbound_multimodal_policy(
                                payload,
                                vision_enabled=pol["vision_enabled"],
                                detail_tier=pol["detail_tier"],
                                active_image_budget=pol["active_image_budget"],
                                max_request_image_b64_bytes=pol["max_request_image_b64_bytes"],
                                image_ledger=pol["image_ledger"],
                                insert_multi_image_separators=True,
                                normalize_tool_images=True,
                                engine=pol["engine"],
                            )
                            proxy.last_stats = stats
                            raw_body = json.dumps(rewritten, ensure_ascii=False).encode("utf-8")
                        except VisionDisabledRequestError as exc:
                            self._send_json_error(400, "vision_disabled", str(exc))
                            return

                parsed_up = urllib.parse.urlsplit(proxy.upstream_origin)
                scheme = (parsed_up.scheme or "http").lower()
                host = parsed_up.hostname or "127.0.0.1"
                port = parsed_up.port or (443 if scheme == "https" else 80)
                base_prefix = parsed_up.path.rstrip("/")
                target_path = base_prefix + req_path if base_prefix and not req_path.startswith(base_prefix) else req_path

                fwd_headers: Dict[str, str] = {}
                for hk, hv in self.headers.items():
                    low = hk.lower()
                    if low in ("host", "content-length", "connection", "transfer-encoding", "accept-encoding"):
                        continue
                    fwd_headers[hk] = hv
                if proxy.api_key and "authorization" not in {k.lower() for k in fwd_headers}:
                    fwd_headers["Authorization"] = f"Bearer {proxy.api_key}"
                fwd_headers.setdefault("ngrok-skip-browser-warning", "true")
                fwd_headers["Content-Length"] = str(len(raw_body))
                fwd_headers["Connection"] = "close"

                conn: Optional[http.client.HTTPConnection] = None
                try:
                    eff_connect = (
                        min(proxy.connect_timeout_sec, proxy.timeout_sec)
                        if proxy.timeout_sec is not None
                        else proxy.connect_timeout_sec
                    )
                    if scheme == "https":
                        conn = http.client.HTTPSConnection(host, port, timeout=eff_connect)
                    else:
                        conn = http.client.HTTPConnection(host, port, timeout=eff_connect)
                    conn.connect()
                    if conn.sock is not None:
                        conn.sock.settimeout(proxy.timeout_sec)
                        try:
                            conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                        except OSError:
                            pass
                    conn.timeout = proxy.timeout_sec  # type: ignore[assignment]
                    conn.request(method, target_path, body=raw_body if method in ("POST", "PUT", "PATCH") else None, headers=fwd_headers)
                    resp = conn.getresponse()

                    resp_ct = str(resp.getheader("Content-Type") or "")
                    is_sse = "text/event-stream" in resp_ct.lower()
                    self.send_response(resp.status, resp.reason)
                    hop_by_hop = {"transfer-encoding", "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "upgrade"}
                    if is_sse:
                        for hk, hv in resp.getheaders():
                            if hk.lower() in hop_by_hop or hk.lower() == "content-length":
                                continue
                            self.send_header(hk, hv)
                        self.send_header("Cache-Control", "no-cache")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        while True:
                            chunk = resp.read1(4096) if hasattr(resp, "read1") else resp.read(4096)
                            if not chunk:
                                break
                            try:
                                self.wfile.write(chunk)
                                self.wfile.flush()
                            except (BrokenPipeError, ConnectionResetError, OSError):
                                break
                    else:
                        data = resp.read()
                        for hk, hv in resp.getheaders():
                            if hk.lower() in hop_by_hop or hk.lower() == "content-length":
                                continue
                            self.send_header(hk, hv)
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Connection", "close")
                        self.end_headers()
                        if data:
                            try:
                                self.wfile.write(data)
                                self.wfile.flush()
                            except (BrokenPipeError, ConnectionResetError, OSError):
                                pass
                except Exception as exc:
                    try:
                        self._send_json_error(502, "upstream_proxy_error", f"Upstream request failed: {exc}")
                    except OSError:
                        pass
                finally:
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass

            def do_GET(self) -> None:
                self._forward("GET")

            def do_POST(self) -> None:
                self._forward("POST")

            def do_DELETE(self) -> None:
                self._forward("DELETE")

        srv = _ProxyHTTPServer(("127.0.0.1", 0), _Handler)
        self._server = srv
        self.port = int(srv.server_address[1])
        t = threading.Thread(
            target=srv.serve_forever,
            kwargs={"poll_interval": 0.1},
            name=f"platodoom-vision-proxy-{self.port}",
            daemon=True,
        )
        t.start()
        self._thread = t
        return self.base_url

    def close(self) -> None:
        srv = self._server
        t = self._thread
        self._server = None
        self._thread = None
        self.port = None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass
        if t is not None and t.is_alive():
            try:
                t.join(timeout=2.0)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Session Temporary Vision Cache Hygiene
# ---------------------------------------------------------------------------

def prune_vision_cache(
    cache_dir: Path | str,
    *,
    clear_all: bool = False,
    ttl_sec: int = 86400,
) -> int:
    """Deletes temporary session vision/clipboard files on `/clear` or exceeding TTL."""
    root = Path(cache_dir)
    if not root.is_dir():
        return 0
    removed = 0
    now = time.time()
    cutoff = now - max(0, int(ttl_sec))
    try:
        for entry in list(root.iterdir()):
            if not entry.is_file():
                continue
            try:
                if clear_all or entry.stat().st_mtime < cutoff:
                    entry.unlink()
                    removed += 1
            except OSError:
                continue
    except OSError:
        return removed
    return removed


def extract_message_text_for_history(msg: Mapping[str, Any]) -> str:
    """
    Safely extracts text + compact attachment stubs from a persisted session message
    (handles both string content, structured list content, and `attachments` metadata without
    failing if temporary clipboard files no longer exist on disk).
    """
    raw = msg.get("content")
    parts: List[str] = []
    if isinstance(raw, str):
        if raw.strip():
            parts.append(raw)
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, Mapping):
                itype = str(item.get("type") or "").lower()
                if itype == "text" and item.get("text"):
                    parts.append(str(item["text"]))
                elif itype in ("image_url", "image", "input_image"):
                    parts.append("[Image attachment]")
            elif isinstance(item, str) and item.strip():
                parts.append(item)
    elif raw is not None:
        parts.append(str(raw))

    atts = msg.get("attachments")
    if isinstance(atts, list) and atts:
        stubs: List[str] = []
        for a in atts:
            if isinstance(a, Mapping):
                stub = str(a.get("stub") or "").strip()
                if not stub:
                    stub = ImageHistoryRecord.from_dict(a).eviction_stub()
                if stub and stub not in ("\n".join(parts)):
                    stubs.append(stub)
        if stubs:
            parts.append("\n".join(stubs))
    return "\n".join(p for p in parts if p)
