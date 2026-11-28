"""
platodoom/person_ortho.py — Local Frontal Orthographic Person Reference Generator.

Synthesizes a single sharp, full-color, head-to-toe frontal (`front`) orthographic portrait
(`1024x1024` opaque `#FFFFFF` 24-bit RGB PNG) for the `/films` `people` category using Gemini
(`gemini-3.1-flash-image-preview`), with:
  - Default standing pose: `neutral` (selectable overrides: `apose`, `tpose`)
  - Explicit full-color photorealistic rendering mandate (converting B&W/grayscale/tinted inputs)
  - 2D single-person topology, white-backdrop, vertical-crop, and full-color chroma gates
  - Thread-safe rate governor (`<= 16 RPM`, `>= 3.75s` minimum spacing)
  - Immediate fail-fast on missing/401/402/403 Gemini auth or billing errors
  - Atomic temporary file writes and lazy third-party imports so `platodoom/films.py` cold boot stays <= 500 ms.
"""

from __future__ import annotations

import collections
import datetime as dt
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

DEFAULT_MODEL_ID: str = "gemini-3.1-flash-image-preview"
CANONICAL_VIEWS: Tuple[str, ...] = ("front", "back", "left", "right")
VALID_POSES: Tuple[str, ...] = ("neutral", "apose", "tpose")
DEFAULT_FILMS_POSE: str = "neutral"
SUPPORTED_IMAGE_EXTENSIONS: Tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp")

FRONTAL_CANVAS_SIZE: int = 1024
FRONTAL_TARGET_SUBJECT_HEIGHT: int = 900
DEFAULT_MIN_IMAGE_DIM: int = 256
DEFAULT_MAX_SECONDARY_ISLAND_RATIO: float = 0.02
DEFAULT_MIN_FOREGROUND_CHROMA_DIFF: float = 3.5
DEFAULT_RATE_LIMIT_RPM: float = 16.0
DEFAULT_MIN_CALL_INTERVAL_SEC: float = 3.75


class FatalGeminiAuthOrBillingError(RuntimeError):
    """Raised on missing key or HTTP 401/402/403 auth/billing states to fail fast immediately."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 401,
        code: str = "GEMINI_AUTH_FAILED",
    ) -> None:
        super().__init__(message)
        self.status_code = int(status_code)
        self.code = str(code)


class TopologyValidationError(ValueError):
    """Raised when a generated 2D orthographic image violates single-subject, framing, or full-color gates."""

    def __init__(
        self,
        message: str,
        *,
        reason_code: str = "TOPOLOGY_FAILED",
    ) -> None:
        super().__init__(message)
        self.reason_code = str(reason_code)


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _atomic_write_bytes(target_path: str | Path, data: bytes) -> str:
    resolved = Path(target_path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{resolved.name}.",
        suffix=f".{os.getpid()}.{threading.get_ident()}.tmp",
        dir=str(resolved.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp_path), str(resolved))
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return str(resolved)


def _import_pil() -> Tuple[Any, Any]:
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError(
            "Pillow is required for local orthographic person synthesis. Install with: pip install Pillow"
        ) from exc
    return Image, ImageOps


def _import_numpy() -> Any:
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError(
            "NumPy is required for local orthographic person synthesis. Install with: pip install numpy"
        ) from exc
    return np


def _import_scipy_ndimage() -> Any:
    try:
        from scipy import ndimage
        return ndimage
    except ImportError:
        return None


def _load_rgb_exif_normalized(path_or_bytes: str | Path | bytes) -> Any:
    Image, ImageOps = _import_pil()
    src: Any = BytesIO(path_or_bytes) if isinstance(path_or_bytes, (bytes, bytearray)) else path_or_bytes
    with Image.open(src) as im:
        im.load()
        oriented = ImageOps.exif_transpose(im)
        return oriented.convert("RGB").copy()


def _compute_rgb_chroma_diff(rgb_arr: Any, mask: Optional[Any] = None) -> float:
    """Computes mean(|R - G| + |G - B|) over masked foreground pixels (or full image if mask is None)."""
    np = _import_numpy()
    arr = rgb_arr.astype(np.float32)
    diff = np.abs(arr[:, :, 0] - arr[:, :, 1]) + np.abs(arr[:, :, 1] - arr[:, :, 2])
    if mask is not None:
        selected = diff[mask]
        if selected.size == 0:
            return 0.0
        return float(selected.mean())
    if diff.size == 0:
        return 0.0
    return float(diff.mean())


def validate_input_image_bytes(
    data: bytes,
    filename: str = "person.png",
    label: str = "front_image",
) -> Dict[str, Any]:
    """
    Validates raw image bytes (`PNG`, `JPEG`, `WEBP`), normalizes EXIF orientation,
    verifies dimensions >= 64x64, and detects whether the input image is monochrome/grayscale.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise ValueError(f"Fatal: Input image '{label}' ({filename}) is empty (0 bytes).")
    raw_bytes = bytes(data)
    ext = os.path.splitext(str(filename or "").strip())[1].lower()
    if ext and ext not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(
            f"Fatal: Unsupported image extension '{ext}' for '{label}' ({filename}). "
            f"Supported: {SUPPORTED_IMAGE_EXTENSIONS}"
        )

    Image, ImageOps = _import_pil()
    np = _import_numpy()
    try:
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            fmt = str(im.format or "").upper()
            orig_mode = str(im.mode or "")
            if fmt and fmt not in ("PNG", "JPEG", "WEBP"):
                raise ValueError(
                    f"Fatal: Unsupported decoded image format '{fmt}' for '{label}' ({filename}). "
                    "Upload PNG, JPEG, or WebP."
                )
            oriented = ImageOps.exif_transpose(im)
            rgb = oriented.convert("RGB")
            w, h = rgb.size
            sample = rgb.copy()
            sample.thumbnail((128, 128))
            chroma_diff = _compute_rgb_chroma_diff(np.asarray(sample, dtype=np.uint8))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Fatal: Failed to decode input image for '{label}' ({filename}): {exc}") from exc

    if w < 64 or h < 64:
        raise ValueError(
            f"Fatal: Input image for '{label}' ({filename}) is too small ({w}x{h}); minimum is 64x64."
        )

    is_mono = (orig_mode in ("1", "L", "LA", "I", "F")) or (chroma_diff < 2.0)
    return {
        "filename": os.path.basename(str(filename or "person.png")),
        "sha256": sha256_bytes(raw_bytes),
        "resolution": [int(w), int(h)],
        "size_bytes": int(len(raw_bytes)),
        "is_monochrome": bool(is_mono),
        "input_chroma_diff": round(float(chroma_diff), 4),
    }


def build_person_ortho_prompts(
    pose: str = DEFAULT_FILMS_POSE,
    has_separate_face: bool = False,
    right_uses_left_and_front: bool = True,
    extra_instructions: Optional[str] = None,
    *,
    input_is_monochrome: bool = False,
) -> Dict[str, str]:
    """
    Constructs deterministic, single-subject, head-to-toe orthographic prompts for a plain person.
    Defaults to `neutral` pose for natural MiniMax-H3 acting/dialogue and unconditionally enforces
    natural full-color photorealistic rendering even on monochrome, sepia, or tungsten-tinted inputs.
    """
    pose_key = str(pose or DEFAULT_FILMS_POSE).strip().lower()
    if pose_key not in VALID_POSES:
        raise ValueError(f"Fatal: Unsupported pose '{pose}'. Must be one of {VALID_POSES}.")

    if pose_key == "apose":
        front_pose_clause = (
            "Symmetrical standing A-pose: both arms held straight outward and angled downward at 45 degrees "
            "away from the torso with clear open white space between the arms, hands, and hips, elbows straight, "
            "open palms facing forward, fingers straight; legs straight and feet flat shoulder-width apart pointing straight forward."
        )
        back_pose_clause = (
            "Matching symmetrical standing A-pose: both arms held straight outward and angled downward at 45 degrees "
            "away from the torso with clear open white space between the arms and hips, elbows straight, "
            "backs of hands/palms facing backward; legs straight and feet flat shoulder-width apart."
        )
        side_arm_clause = (
            "Arms aligned straight down vertically along the torso centerline in the coronal plane "
            "(not reaching forward or backward) so the full torso, leg, and shoe silhouette is unobstructed."
        )
    elif pose_key == "tpose":
        front_pose_clause = (
            "Strict symmetrical horizontal T-pose: both arms raised straight out horizontally at shoulder level "
            "forming a flat 90-degree T silhouette with generous zoomed-out white margin around both hands, head, and shoes, "
            "elbows locked straight, palms facing forward, fingers extended straight; legs straight and feet flat shoulder-width apart."
        )
        back_pose_clause = (
            "Matching strict symmetrical horizontal T-pose: both arms stretched straight out horizontally at shoulder level "
            "with generous zoomed-out white margin around both hands, head, and shoes, elbows locked straight, "
            "palms facing backward; legs straight and feet flat shoulder-width apart."
        )
        side_arm_clause = (
            "Arms aligned straight down vertically along the torso centerline in the coronal plane "
            "(not reaching forward or backward) so the full torso, leg, and shoe silhouette is clearly visible."
        )
    else:  # neutral (default)
        front_pose_clause = (
            "Relaxed, symmetrical upright neutral standing pose: both arms hanging naturally straight down at the sides "
            "with a slight clear white gap between hands and hips/thighs, relaxed shoulders, palms facing inward; "
            "legs straight and feet flat shoulder-width apart pointing straight forward, head-to-toe intact with shoes."
        )
        back_pose_clause = (
            "Matching relaxed symmetrical upright neutral standing pose: both arms hanging naturally straight down at the sides "
            "with a slight clear white gap between hands and thighs; legs straight and feet flat shoulder-width apart."
        )
        side_arm_clause = (
            "Arms hanging straight down vertically along the side of the torso (not reaching forward or backward), "
            "legs straight and feet flat."
        )

    full_color_clause = (
        "MANDATORY FULL-COLOR PHOTOREALISTIC RENDERING: Even if the input reference photograph is "
        "black-and-white, grayscale, sepia, monochrome, or tinted by warm indoor/tungsten lighting, "
        "you MUST synthesize this person in natural, lifelike full-color RGB (realistic natural skin tone, "
        "natural hair and eye color, and natural full-color fabric/wardrobe tones) under flat, neutral, "
        "shadowless #FFFFFF studio lighting. Never output a grayscale, black-and-white, desaturated, or monochrome image."
    )
    if input_is_monochrome:
        full_color_clause += (
            " IMPORTANT: The provided input photograph is black-and-white/monochrome — actively colorize the "
            "person's skin, lips, eyes, hair, wardrobe, and shoes into authentic, natural full-color photography."
        )

    suffix = f" {extra_instructions.strip()}" if (extra_instructions and extra_instructions.strip()) else ""

    if has_separate_face:
        front_subject_clause = (
            "Image 1 is the body/outfit reference photo and Image 2 is the close-up face reference photo of the same person. "
            "Match the exact face, facial features, facial hair, expression, hair, and headwear from Image 2, "
            "and the exact body proportions, clothing, pants/bottoms, and shoes from Image 1."
        )
    else:
        front_subject_clause = (
            "Match this exact person's face, facial features, facial hair, expression, hair, headwear/glasses, "
            "body proportions, full outfit, and shoes/footwear."
        )

    common_studio = (
        "Single isolated complete full-body figure from top of head to soles of shoes centered with clean white margin on all four sides. "
        "Pure parallel orthographic projection, eye-level camera, zero perspective distortion. "
        "Solid unbroken #FFFFFF pure white background, flat diffuse shadowless studio lighting, "
        "zero floor shadows, zero grid or guide lines, zero text, zero borders."
    )

    front_prompt = (
        f"Photorealistic full-color orthographic 0° front full-body view of this exact person on #FFFFFF white. "
        f"{front_subject_clause} "
        f"{front_pose_clause} "
        f"{full_color_clause} "
        f"{common_studio}{suffix}"
    )

    back_prompt = (
        f"Photorealistic full-color orthographic 180° back full-body view of the exact same person shown in Image 1 on #FFFFFF white. "
        f"Match Image 1's exact height, body proportions, hair/headwear from behind, full outfit back, and shoes, "
        f"showing only the back of the head and back of the clothing with zero facial features visible. "
        f"{back_pose_clause} "
        f"{full_color_clause} "
        f"{common_studio}{suffix}"
    )

    left_prompt = (
        f"Photorealistic full-color orthographic 90° left profile full-body view (person turned 90° perpendicular to camera, "
        f"face and toes pointing straight left) of the exact same person shown in Image 1 on #FFFFFF white. "
        f"Match Image 1's exact height, facial profile, hair/headwear, body proportions, clothing side profile, and shoes. "
        f"{side_arm_clause} "
        f"{full_color_clause} "
        f"{common_studio}{suffix}"
    )

    if right_uses_left_and_front:
        right_prompt = (
            f"Image 1 is the 90° left-facing orthographic profile and Image 2 is the 0° front orthographic view of this exact person. "
            f"Generate the opposite photorealistic full-color orthographic 90° right profile full-body view "
            f"(person turned 90° perpendicular to camera, face and toes pointing straight right) on #FFFFFF white. "
            f"Match Image 1's exact silhouette thickness, posture, height, and vertical alignment while reflecting Image 2's true right-side hair, "
            f"clothing details, and footwear. "
            f"{side_arm_clause} "
            f"{full_color_clause} "
            f"{common_studio}{suffix}"
        )
    else:
        right_prompt = (
            f"Photorealistic full-color orthographic 90° right profile full-body view (person turned 90° perpendicular to camera, "
            f"face and toes pointing straight right) of the exact same person shown in Image 1 on #FFFFFF white. "
            f"Match Image 1's exact height, facial profile, hair/headwear, body proportions, clothing side profile, and shoes. "
            f"{side_arm_clause} "
            f"{full_color_clause} "
            f"{common_studio}{suffix}"
        )

    return {
        "front": front_prompt,
        "back": back_prompt,
        "left": left_prompt,
        "right": right_prompt,
    }


def _classify_gemini_fatal_error(exc: BaseException) -> Optional[Tuple[int, str]]:
    """Classifies HTTP 401/402/403 auth or billing failures for immediate fail-fast aborts."""
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    try:
        code_int = int(code) if code is not None else None
    except (TypeError, ValueError):
        code_int = None

    msg = str(exc)
    low = msg.lower()

    if code_int == 402 or any(
        tok in low
        for tok in (
            "402",
            "payment_required",
            "billing",
            "insufficient_credits",
            "credit balance",
            "billing_not_active",
        )
    ):
        return 402, "GEMINI_BILLING_REQUIRED"

    if code_int == 403 or any(tok in low for tok in ("403", "permission_denied", "forbidden")):
        return 403, "GEMINI_AUTH_FAILED"

    if code_int == 401 or any(
        tok in low
        for tok in (
            "401",
            "api_key_invalid",
            "invalid api key",
            "unauthenticated",
            "api key not valid",
        )
    ):
        return 401, "GEMINI_AUTH_FAILED"

    return None


class GeminiImageGovernor:
    """
    Thread-safe token-bucket rate governor (`<= 16 RPM`, `>= 3.75s` minimum spacing)
    and bounded-retry wrapper for `gemini-3.1-flash-image-preview`.
    Immediately raises `FatalGeminiAuthOrBillingError` on missing key or HTTP 401/402/403
    without retrying auth/billing failures.
    """

    def __init__(
        self,
        api_key: str,
        model_id: str = DEFAULT_MODEL_ID,
        *,
        max_concurrent: int = 4,
        rpm: float = DEFAULT_RATE_LIMIT_RPM,
        min_interval: float = DEFAULT_MIN_CALL_INTERVAL_SEC,
        burst_capacity: float = 1.0,
        max_api_attempts: int = 4,
    ) -> None:
        cleaned_key = str(api_key or "").strip()
        if not cleaned_key:
            raise FatalGeminiAuthOrBillingError(
                "Gemini API key is not configured for local orthographic person synthesis. "
                "Enter a valid GEMINI_API_KEY in the /films Gemini Key bar or enable 'Just upload this reference as-is'.",
                status_code=401,
                code="GEMINI_KEY_MISSING",
            )
        self._api_key = cleaned_key
        self.model_id = str(model_id or DEFAULT_MODEL_ID).strip()
        self._client: Any = None
        self._client_lock = threading.Lock()
        self._sem = threading.Semaphore(max(1, int(max_concurrent)))
        self.rpm = float(rpm)
        rpm_interval = 60.0 / max(1.0, self.rpm)
        self.min_interval = max(float(min_interval), rpm_interval) if min_interval > 0 else rpm_interval
        self._burst_capacity = max(1.0, float(burst_capacity))
        self._tokens = self._burst_capacity
        self._last_refill_ts = time.monotonic()
        self._bucket_lock = threading.Lock()
        self._max_api_attempts = max(1, int(max_api_attempts))
        self.fatal_abort_event = threading.Event()
        self.fatal_error_message: Optional[str] = None
        self.fatal_status_code: int = 401
        self.fatal_code: str = "GEMINI_AUTH_FAILED"
        self._calls_lock = threading.Lock()
        self.total_calls = 0

    def _get_client(self) -> Any:
        with self._client_lock:
            if self._client is None:
                try:
                    from google import genai
                except ImportError as exc:
                    raise RuntimeError(
                        "google-genai SDK is required for local orthographic synthesis. "
                        "Install with: pip install google-genai"
                    ) from exc
                self._client = genai.Client(api_key=self._api_key, vertexai=False)
            return self._client

    def _acquire_rate_token(self) -> None:
        while True:
            if self.fatal_abort_event.is_set():
                raise FatalGeminiAuthOrBillingError(
                    self.fatal_error_message or "Aborted due to fatal Gemini auth/billing error.",
                    status_code=self.fatal_status_code,
                    code=self.fatal_code,
                )
            with self._bucket_lock:
                now = time.monotonic()
                elapsed = max(0.0, now - self._last_refill_ts)
                self._last_refill_ts = now
                self._tokens = min(
                    self._burst_capacity,
                    self._tokens + (elapsed / self.min_interval),
                )
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
                wait_sec = (1.0 - self._tokens) * self.min_interval
            time.sleep(min(wait_sec, 0.5))

    def __call__(self, view: str, reference_paths: Sequence[str], prompt_text: str) -> bytes:
        try:
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError(
                "google-genai SDK is required for local orthographic synthesis. "
                "Install with: pip install google-genai"
            ) from exc

        if self.fatal_abort_event.is_set():
            raise FatalGeminiAuthOrBillingError(
                self.fatal_error_message or "Aborted due to prior fatal Gemini auth/billing failure.",
                status_code=self.fatal_status_code,
                code=self.fatal_code,
            )

        ref_images = [_load_rgb_exif_normalized(p) for p in reference_paths]
        contents: List[Any] = [*ref_images, prompt_text]

        last_err: Optional[BaseException] = None
        for attempt in range(1, self._max_api_attempts + 1):
            if self.fatal_abort_event.is_set():
                raise FatalGeminiAuthOrBillingError(
                    self.fatal_error_message or "Aborted due to fatal Gemini auth/billing failure.",
                    status_code=self.fatal_status_code,
                    code=self.fatal_code,
                )
            try:
                with self._sem:
                    self._acquire_rate_token()
                    with self._calls_lock:
                        self.total_calls += 1
                    client = self._get_client()
                    resp = client.models.generate_content(
                        model=self.model_id,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_modalities=["IMAGE"],
                            image_config=types.ImageConfig(aspect_ratio="1:1"),
                        ),
                    )
                for cand in getattr(resp, "candidates", None) or []:
                    content = getattr(cand, "content", None)
                    for part in getattr(content, "parts", None) or []:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            return bytes(inline.data)
                raise RuntimeError(
                    f"Model '{self.model_id}' returned zero inline image parts for view '{view}'."
                )
            except FatalGeminiAuthOrBillingError as fexc:
                self.fatal_error_message = str(fexc)
                self.fatal_status_code = fexc.status_code
                self.fatal_code = fexc.code
                self.fatal_abort_event.set()
                raise
            except Exception as exc:
                last_err = exc
                fatal_info = _classify_gemini_fatal_error(exc)
                if fatal_info is not None:
                    f_status, f_code = fatal_info
                    self.fatal_status_code = f_status
                    self.fatal_code = f_code
                    self.fatal_error_message = (
                        f"Gemini API rejected local orthographic synthesis (HTTP {f_status} {f_code}): {exc}. "
                        "Configure or fund your GEMINI_API_KEY, or enable 'Just upload this reference as-is'."
                    )
                    self.fatal_abort_event.set()
                    raise FatalGeminiAuthOrBillingError(
                        self.fatal_error_message,
                        status_code=f_status,
                        code=f_code,
                    ) from exc

                if attempt < self._max_api_attempts:
                    msg = str(exc).lower()
                    code = getattr(exc, "code", None)
                    is_rate = code in (429, 503) or any(
                        tok in msg for tok in ("429", "503", "resource_exhausted", "unavailable", "quota", "rate")
                    )
                    base_sleep = (2.2 if is_rate else 1.2) * (1.8 ** (attempt - 1))
                    time.sleep(min(18.0, base_sleep + random.uniform(0.15, 0.75)))
                    continue
                raise RuntimeError(
                    f"Fatal: Gemini synthesis failed after {self._max_api_attempts} API attempts on view '{view}': {last_err}"
                ) from exc

        raise RuntimeError(f"Fatal: Gemini synthesis exhausted retries on view '{view}': {last_err}")


# ---------------------------------------------------------------------------
# Pure-NumPy Fallback Morphological Helpers (used only if SciPy is unavailable)
# ---------------------------------------------------------------------------
def _sobel_gradient_magnitude(gray: Any) -> Any:
    np = _import_numpy()
    ndimage = _import_scipy_ndimage()
    if ndimage is not None:
        return np.hypot(ndimage.sobel(gray, axis=1), ndimage.sobel(gray, axis=0))
    p = np.pad(gray, 1, mode="edge")
    gx = (
        -p[:-2, :-2] + p[:-2, 2:]
        - 2.0 * p[1:-1, :-2] + 2.0 * p[1:-1, 2:]
        - p[2:, :-2] + p[2:, 2:]
    )
    gy = (
        -p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:]
        + p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
    )
    return np.hypot(gx, gy)


def _binary_propagation_4conn(seed: Any, mask: Any) -> Any:
    np = _import_numpy()
    ndimage = _import_scipy_ndimage()
    if ndimage is not None:
        return ndimage.binary_propagation(seed, mask=mask)
    h, w = mask.shape
    visited = (seed & mask).copy()
    ys, xs = np.where(visited)
    queue = collections.deque(zip(ys.tolist(), xs.tolist()))
    while queue:
        y, x = queue.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))
    return visited


def _binary_closing_edge_safe(mask: Any, size: int) -> Any:
    """Applies morphological binary closing without zero-border erosion artifacts."""
    np = _import_numpy()
    pad = size // 2
    if pad <= 0:
        return mask.copy()
    ndimage = _import_scipy_ndimage()
    padded = np.pad(mask, pad_width=pad, mode="edge")
    if ndimage is not None:
        closed = ndimage.binary_closing(padded, structure=np.ones((size, size), dtype=bool))
        return closed[pad:-pad, pad:-pad]
    # Pure-NumPy dilation then erosion over (size x size) box
    h_p, w_p = padded.shape
    dil = np.zeros_like(padded, dtype=bool)
    for dy in range(-pad, pad + 1):
        for dx in range(-pad, pad + 1):
            y0_s = max(0, -dy)
            y1_s = min(h_p, h_p - dy)
            x0_s = max(0, -dx)
            x1_s = min(w_p, w_p - dx)
            dil[y0_s + dy : y1_s + dy, x0_s + dx : x1_s + dx] |= padded[y0_s:y1_s, x0_s:x1_s]
    ero = np.ones_like(dil, dtype=bool)
    for dy in range(-pad, pad + 1):
        for dx in range(-pad, pad + 1):
            y0_s = max(0, -dy)
            y1_s = min(h_p, h_p - dy)
            x0_s = max(0, -dx)
            x1_s = min(w_p, w_p - dx)
            ero[y0_s + dy : y1_s + dy, x0_s + dx : x1_s + dx] &= dil[y0_s:y1_s, x0_s:x1_s]
    return ero[pad:-pad, pad:-pad]


def _label_8conn(mask: Any) -> Tuple[Any, int]:
    np = _import_numpy()
    ndimage = _import_scipy_ndimage()
    if ndimage is not None:
        return ndimage.label(mask, structure=np.ones((3, 3), dtype=int))
    h, w = mask.shape
    labeled = np.zeros((h, w), dtype=np.int32)
    cur = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and labeled[y, x] == 0:
                cur += 1
                labeled[y, x] = cur
                q = collections.deque([(y, x)])
                while q:
                    cy, cx = q.popleft()
                    for ny in range(max(0, cy - 1), min(h, cy + 2)):
                        for nx in range(max(0, cx - 1), min(w, cx + 2)):
                            if mask[ny, nx] and labeled[ny, nx] == 0:
                                labeled[ny, nx] = cur
                                q.append((ny, nx))
    return labeled, cur


def _fill_holes(mask: Any) -> Any:
    np = _import_numpy()
    ndimage = _import_scipy_ndimage()
    if ndimage is not None:
        return ndimage.binary_fill_holes(mask)
    inv = ~mask
    seed = np.zeros_like(inv, dtype=bool)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    seed &= inv
    outside = _binary_propagation_4conn(seed, inv)
    return ~outside


def extract_foreground_mask(
    img_pil: Any,
    bg_thresh: int = 250,
    alpha_thresh: int = 15,
) -> Tuple[Any, Any]:
    """
    Computes the border-connected background mask via gradient/chroma-aware flood fill
    and returns `(comp_rgb, raw_fg_mask)` without discarding secondary components yet
    (so topology auditing can inspect detached islands before final cleanup).
    """
    Image, _ = _import_pil()
    np = _import_numpy()

    rgba = np.asarray(img_pil.convert("RGBA"), dtype=np.uint8)
    rgb, alpha = rgba[:, :, :3], rgba[:, :, 3]
    has_trans = bool(np.any(alpha < 250) and np.any(alpha > alpha_thresh))
    if has_trans:
        white_bg = Image.new("RGBA", img_pil.size, (255, 255, 255, 255))
        comp_rgb = np.asarray(
            Image.alpha_composite(white_bg, img_pil.convert("RGBA")).convert("RGB"),
            dtype=np.uint8,
        )
        non_white = np.any(comp_rgb < bg_thresh, axis=-1)
        alpha_fg = alpha > alpha_thresh
        raw_mask = (alpha_fg & non_white) if np.any(alpha_fg & non_white) else alpha_fg
        return comp_rgb, raw_mask

    comp_rgb = rgb.copy()
    h_raw, w_raw, _ = comp_rgb.shape
    bw, bh = max(1, int(w_raw * 0.04)), max(1, int(h_raw * 0.04))
    corners = np.concatenate(
        [
            comp_rgb[:bh, :bw].reshape(-1, 3),
            comp_rgb[:bh, w_raw - bw :].reshape(-1, 3),
        ],
        axis=0,
    ).astype(np.float32)
    bg_median = np.median(corners, axis=0)
    if np.all(bg_median >= 215):
        im_f = comp_rgb.astype(np.float32)
        dist = np.linalg.norm(im_f - bg_median[None, None, :], axis=-1)
        gray = im_f.mean(axis=-1)
        grad = _sobel_gradient_magnitude(gray)
        rgb_i16 = comp_rgb.astype(np.int16)
        c_min = np.min(rgb_i16, axis=-1)
        c_max = np.max(rgb_i16, axis=-1)
        chroma = c_max - c_min
        yy = np.arange(h_raw)[:, None]
        bg_like = (
            ((dist <= 26.0) & (chroma <= 10) & (grad < 14.0))
            | ((c_min >= 235) & (chroma <= 8) & (grad < 14.0))
            | np.all(comp_rgb >= bg_thresh, axis=-1)
        )
        floor_shadow = (yy > int(h_raw * 0.85)) & (c_min >= 185) & (chroma <= 14) & (grad < 14.0)
        bg_candidates = bg_like | floor_shadow
        seed = np.zeros((h_raw, w_raw), dtype=bool)
        seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
        seed &= bg_candidates
        bg_connected = _binary_propagation_4conn(seed, bg_candidates)
        raw_mask = ~bg_connected
    else:
        dist = np.linalg.norm(comp_rgb.astype(np.float32) - bg_median[None, None, :], axis=-1)
        raw_mask = dist > 18.0
    return comp_rgb, raw_mask


def extract_foreground_bbox(
    img_pil: Any,
    bg_thresh: int = 250,
    alpha_thresh: int = 15,
) -> Tuple[int, int, int, int, Any, Any]:
    """
    Isolates the primary connected foreground subject mask, fills interior holes
    (preserving white clothing, eyes, teeth, and shoes inside the silhouette),
    and returns `(x0, y0, x1, y1, comp_rgb, clean_mask)`.
    """
    np = _import_numpy()
    comp_rgb, raw_mask = extract_foreground_mask(
        img_pil, bg_thresh=bg_thresh, alpha_thresh=alpha_thresh
    )
    if not np.any(raw_mask):
        raise TopologyValidationError(
            "No foreground subject pixels detected in image.",
            reason_code="EMPTY_FOREGROUND",
        )

    bridged = _binary_closing_edge_safe(raw_mask, 7)
    labeled, n_feat = _label_8conn(bridged)
    if n_feat == 0:
        raise TopologyValidationError(
            "Zero connected foreground components detected.",
            reason_code="EMPTY_FOREGROUND",
        )
    sizes = np.bincount(labeled.ravel())
    sizes[0] = 0
    main_comp = int(np.argmax(sizes))
    clean_mask = raw_mask & (labeled == main_comp)
    clean_mask = _fill_holes(clean_mask)

    ys, xs = np.where(clean_mask)
    if len(ys) == 0 or len(xs) == 0:
        raise TopologyValidationError(
            "Foreground mask empty after noise filtering.",
            reason_code="EMPTY_FOREGROUND",
        )
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, comp_rgb, clean_mask


def audit_2d_single_person_orthographic(
    view_name: str,
    png_path_or_bytes: str | Path | bytes,
    *,
    max_secondary_island_ratio: float = DEFAULT_MAX_SECONDARY_ISLAND_RATIO,
    check_vertical_crop: bool = True,
    require_full_color: bool = True,
    min_fg_chroma_diff: float = DEFAULT_MIN_FOREGROUND_CHROMA_DIFF,
) -> Dict[str, Any]:
    """
    2D Single-Person Connected-Foreground Topology, Framing & Full-Color Gate:
      1. Rejects corrupt or undersized (< 256x256) images (`UNDERSIZED_IMAGE`).
      2. Rejects non-white outer studio backdrop (`NON_WHITE_BACKGROUND`).
      3. Rejects empty (< 1.5%) or over-filled (> 92%) foreground (`EMPTY_FOREGROUND` / `NON_WHITE_BACKGROUND`).
      4. Rejects detached secondary islands >= `max_secondary_island_ratio` (`SECONDARY_ISLAND`).
      5. Rejects vertically clipped crown or shoes touching canvas edges (`VERTICAL_CROP`).
      6. Rejects monochrome/grayscale outputs when `require_full_color=True` (`MONOCHROME_OUTPUT`).
      7. Measures foreground Laplacian sharpness (`lap_std`).
    """
    Image, _ = _import_pil()
    np = _import_numpy()
    ndimage = _import_scipy_ndimage()

    src: Any = BytesIO(png_path_or_bytes) if isinstance(png_path_or_bytes, (bytes, bytearray)) else png_path_or_bytes
    label_ref = "<bytes>" if isinstance(png_path_or_bytes, (bytes, bytearray)) else str(png_path_or_bytes)
    with Image.open(src) as im:
        im.load()
        w, h = im.size
        if w < DEFAULT_MIN_IMAGE_DIM or h < DEFAULT_MIN_IMAGE_DIM:
            raise TopologyValidationError(
                f"View '{view_name}' is too small ({w}x{h}); minimum is {DEFAULT_MIN_IMAGE_DIM}px.",
                reason_code="UNDERSIZED_IMAGE",
            )
        comp_rgb, raw_mask = extract_foreground_mask(im)

    # Check outer studio border is clean white (#FFFFFF / >= 235 median per RGB channel)
    bw, bh = max(2, int(w * 0.03)), max(2, int(h * 0.03))
    border_pixels = np.concatenate(
        [
            comp_rgb[:bh, :].reshape(-1, 3),
            comp_rgb[h - bh :, :].reshape(-1, 3),
            comp_rgb[:, :bw].reshape(-1, 3),
            comp_rgb[:, w - bw :].reshape(-1, 3),
        ],
        axis=0,
    ).astype(np.float32)
    border_median = np.median(border_pixels, axis=0)
    if not bool(np.all(border_median >= 235.0)):
        raise TopologyValidationError(
            f"View '{view_name}' lacks a clean solid #FFFFFF studio background "
            f"(outer border median RGB={[round(float(v), 1) for v in border_median]} < 235): {label_ref}",
            reason_code="NON_WHITE_BACKGROUND",
        )

    if not np.any(raw_mask):
        raise TopologyValidationError(
            f"View '{view_name}' has empty foreground: {label_ref}",
            reason_code="EMPTY_FOREGROUND",
        )

    fg_area_frac = float(np.count_nonzero(raw_mask)) / float(w * h)
    if fg_area_frac < 0.015:
        raise TopologyValidationError(
            f"View '{view_name}' foreground coverage too small ({fg_area_frac * 100:.2f}%): {label_ref}",
            reason_code="EMPTY_FOREGROUND",
        )
    if fg_area_frac > 0.92:
        raise TopologyValidationError(
            f"View '{view_name}' appears to lack a clean solid white background "
            f"(foreground covers {fg_area_frac * 100:.1f}%): {label_ref}",
            reason_code="NON_WHITE_BACKGROUND",
        )

    closed = _binary_closing_edge_safe(raw_mask, 5)
    labeled, n_feat = _label_8conn(closed)
    if n_feat == 0:
        raise TopologyValidationError(
            f"View '{view_name}' has zero connected components.",
            reason_code="EMPTY_FOREGROUND",
        )

    raw_components: List[Tuple[int, List[int]]] = []
    if ndimage is not None:
        slices = ndimage.find_objects(labeled)
        for lbl_idx, slc in enumerate(slices, start=1):
            if slc is None:
                continue
            ys_slc, xs_slc = slc
            sub = labeled[ys_slc, xs_slc] == lbl_idx
            area = int(np.count_nonzero(sub))
            if area >= 16:
                raw_components.append(
                    (
                        area,
                        [
                            int(xs_slc.start),
                            int(ys_slc.start),
                            int(xs_slc.stop - xs_slc.start),
                            int(ys_slc.stop - ys_slc.start),
                        ],
                    )
                )
    else:
        for lbl_idx in range(1, n_feat + 1):
            ys_c, xs_c = np.where(labeled == lbl_idx)
            area = int(ys_c.size)
            if area >= 16:
                raw_components.append(
                    (
                        area,
                        [
                            int(xs_c.min()),
                            int(ys_c.min()),
                            int(xs_c.max() - xs_c.min() + 1),
                            int(ys_c.max() - ys_c.min() + 1),
                        ],
                    )
                )

    if not raw_components:
        raise TopologyValidationError(
            f"View '{view_name}' has no valid foreground components.",
            reason_code="EMPTY_FOREGROUND",
        )

    raw_total = float(sum(a for a, _ in raw_components))
    kept = [(a, bb) for a, bb in raw_components if (a / raw_total) >= 0.005] or [
        max(raw_components, key=lambda item: item[0])
    ]
    kept.sort(key=lambda item: -item[0])
    total_fg = float(sum(a for a, _ in kept))

    offending = [
        {"area_px": a, "area_ratio": round(a / total_fg, 5), "bbox_xywh": bb}
        for a, bb in kept[1:]
        if (a / total_fg) >= max_secondary_island_ratio
    ]
    if offending:
        raise TopologyValidationError(
            f"View '{view_name}' has detached secondary island(s) >= "
            f"{max_secondary_island_ratio * 100:.1f}% foreground area: {json.dumps(offending)}",
            reason_code="SECONDARY_ISLAND",
        )

    counts_all = np.bincount(labeled.ravel())
    counts_all[0] = 0
    primary_label = int(np.argmax(counts_all))
    primary_mask = _fill_holes(raw_mask & (labeled == primary_label))

    top_touch = int(np.count_nonzero(primary_mask[0, :]))
    bot_touch = int(np.count_nonzero(primary_mask[-1, :]))
    if check_vertical_crop and (top_touch > 0 or bot_touch > 0):
        raise TopologyValidationError(
            f"View '{view_name}' is vertically cropped at canvas edge "
            f"(top_edge_fg_px={top_touch}, bottom_edge_fg_px={bot_touch}).",
            reason_code="VERTICAL_CROP",
        )

    fg_chroma_diff = _compute_rgb_chroma_diff(comp_rgb, mask=primary_mask)
    is_full_color = bool(fg_chroma_diff >= float(min_fg_chroma_diff))
    if require_full_color and not is_full_color:
        raise TopologyValidationError(
            f"View '{view_name}' failed full-color check: output is monochrome/grayscale "
            f"(fg_chroma_diff={fg_chroma_diff:.2f} < {float(min_fg_chroma_diff):.2f}).",
            reason_code="MONOCHROME_OUTPUT",
        )

    arr_f = comp_rgb.astype(np.float32)
    gray = 0.299 * arr_f[:, :, 0] + 0.587 * arr_f[:, :, 1] + 0.114 * arr_f[:, :, 2]
    lap = (
        -4.0 * gray[1:-1, 1:-1]
        + gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
    )
    inner_mask = primary_mask[1:-1, 1:-1]
    lap_vals = lap[inner_mask] if np.any(inner_mask) else lap
    lap_std = float(lap_vals.std()) if lap_vals.size else 0.0

    max_sec = (kept[1][0] / total_fg) if len(kept) > 1 else 0.0
    return {
        "raw_resolution": [int(w), int(h)],
        "foreground_coverage_ratio": round(fg_area_frac, 5),
        "total_fg_px": int(total_fg),
        "primary_area_ratio": round(kept[0][0] / total_fg, 5),
        "max_secondary_area_ratio": round(max_sec, 5),
        "component_count_above_05pct": len(kept),
        "top_edge_fg_px": top_touch,
        "bottom_edge_fg_px": bot_touch,
        "fg_chroma_diff": round(float(fg_chroma_diff), 3),
        "is_full_color": is_full_color,
        "lap_std": round(lap_std, 3),
    }


def normalize_frontal_1024_rgb(
    src_path_or_bytes: str | Path | bytes,
    out_path: str | Path,
    *,
    canvas_size: int = FRONTAL_CANVAS_SIZE,
    target_subject_height: int = FRONTAL_TARGET_SUBJECT_HEIGHT,
) -> Dict[str, Any]:
    """
    Normalizes an audited frontal orthographic person image onto an exact `1024x1024`
    opaque `#FFFFFF` 24-bit `RGB` (`color_type=2`) PNG canvas with clean `#FFFFFF` background
    and comfortable crown/shoe margins. Writes `out_path` atomically.
    """
    Image, _ = _import_pil()
    np = _import_numpy()

    src: Any = BytesIO(src_path_or_bytes) if isinstance(src_path_or_bytes, (bytes, bytearray)) else src_path_or_bytes
    with Image.open(src) as im:
        im.load()
        work = im.copy()

    raw_w, raw_h = work.size
    x0, y0, x1, y1, comp_rgb, clean_mask = extract_foreground_bbox(work)
    bw, bh = x1 - x0, y1 - y0
    if bw <= 0 or bh <= 0:
        raise TopologyValidationError("Empty subject bounding box during frontal normalization.", reason_code="EMPTY_FOREGROUND")

    cleaned_rgb = comp_rgb.copy()
    cleaned_rgb[~clean_mask] = 255

    canvas = np.full((canvas_size, canvas_size, 3), 255, dtype=np.uint8)

    # Preserve native sharp pixels directly when source is already exact canvas_size x canvas_size
    # and subject fits cleanly within margins without upscaling/downscaling blur.
    max_fit_dim = int(target_subject_height)
    min_margin = max(16, (canvas_size - max_fit_dim) // 4)
    if (
        raw_w == canvas_size
        and raw_h == canvas_size
        and bw <= (canvas_size - 2 * min_margin)
        and bh <= (canvas_size - 2 * min_margin)
        and bh >= int(max_fit_dim * 0.72)
    ):
        px = (canvas_size - bw) // 2
        py = (canvas_size - bh) // 2
        canvas[py : py + bh, px : px + bw] = cleaned_rgb[y0:y1, x0:x1]
        sub_bbox = [int(px), int(py), int(px + bw), int(py + bh)]
    else:
        eff_h = int(target_subject_height)
        if (float(bw) / float(bh)) > 1.0:
            eff_h = max(1, int(round(float(target_subject_height) * (float(bh) / float(bw)))))
        scale = float(eff_h) / float(bh)
        sw = max(1, min(canvas_size, int(round(bw * scale))))
        sh = max(1, min(canvas_size, int(eff_h)))

        crop_rgb = Image.fromarray(cleaned_rgb[y0:y1, x0:x1], mode="RGB")
        crop_m = Image.fromarray((clean_mask[y0:y1, x0:x1].astype(np.uint8)) * 255, mode="L")
        s_rgb = np.asarray(crop_rgb.resize((sw, sh), resample=Image.Resampling.LANCZOS), dtype=np.uint8)
        s_m = np.asarray(crop_m.resize((sw, sh), resample=Image.Resampling.LANCZOS), dtype=np.uint8) >= 128

        s_clean = s_rgb.copy()
        s_clean[~s_m] = 255

        px = (canvas_size - sw) // 2
        py = (canvas_size - sh) // 2
        canvas[py : py + sh, px : px + sw] = s_clean
        sub_bbox = [int(px), int(py), int(px + sw), int(py + sh)]

    out_im = Image.fromarray(canvas, mode="RGB")
    buf = BytesIO()
    out_im.save(buf, format="PNG", compress_level=6)
    png_bytes = buf.getvalue()
    written_path = _atomic_write_bytes(out_path, png_bytes)

    return {
        "output_path": written_path,
        "output_sha256": sha256_bytes(png_bytes),
        "resolution": [int(canvas_size), int(canvas_size)],
        "size_bytes": int(len(png_bytes)),
        "color_mode": "RGB",
        "background_hex": "#FFFFFF",
        "subject_bbox": sub_bbox,
    }


def synthesize_frontal_person_ortho(
    *,
    front_image_bytes: bytes,
    front_filename: str = "person.png",
    face_image_bytes: Optional[bytes] = None,
    face_filename: Optional[str] = None,
    pose: str = DEFAULT_FILMS_POSE,
    extra_instructions: Optional[str] = None,
    api_key: Optional[str] = None,
    model_id: str = DEFAULT_MODEL_ID,
    output_dir: Optional[str] = None,
    max_attempts: int = 3,
    max_secondary_island_ratio: float = DEFAULT_MAX_SECONDARY_ISLAND_RATIO,
    check_vertical_crop: bool = True,
    require_full_color: bool = True,
    min_fg_chroma_diff: float = DEFAULT_MIN_FOREGROUND_CHROMA_DIFF,
    rpm: float = DEFAULT_RATE_LIMIT_RPM,
    generator_fn: Optional[Callable[[str, Sequence[str], str], bytes]] = None,
) -> Dict[str, Any]:
    """
    Primary `/films` frontal-only orthographic synthesis entrypoint:
      1. Validates pose, retry bounds, and Gemini API key (fail-fast before any file writes).
      2. Validates input person photo (and optional close-up face photo) + detects monochrome inputs.
      3. Writes inputs atomically into an isolated temporary workspace directory.
      4. Synthesizes strictly 1 view (`front`) with bounded retries, rate-governed <= 16 RPM,
         auditing single-person topology, #FFFFFF backdrop, vertical crop, and full-color chroma.
      5. Normalizes onto exact `1024x1024` opaque `#FFFFFF` RGB PNG (`front_1024_rgb.png`)
         and immediately deletes temporary raw input copies so only the generated PNG remains staged.
    """
    pose_key = str(pose or DEFAULT_FILMS_POSE).strip().lower()
    if pose_key not in VALID_POSES:
        raise ValueError(f"Unsupported pose '{pose}'. Must be one of {VALID_POSES}.")
    if max_attempts < 1 or max_attempts > 5:
        raise ValueError("max_attempts must be between 1 and 5.")

    # Fail fast on missing Gemini API key before writing any temporary files
    governor: Optional[GeminiImageGovernor] = None
    eff_generator: Optional[Callable[[str, Sequence[str], str], bytes]] = generator_fn
    if eff_generator is None:
        resolved_key = str(
            api_key
            if api_key is not None
            else (os.environ.get("PLATODOOM_GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY") or "")
        ).strip()
        governor = GeminiImageGovernor(
            api_key=resolved_key,
            model_id=model_id,
            rpm=rpm,
            min_interval=max(DEFAULT_MIN_CALL_INTERVAL_SEC, 60.0 / max(1.0, float(rpm))),
        )
        eff_generator = governor

    input_meta = validate_input_image_bytes(front_image_bytes, filename=front_filename, label="front_image")
    face_meta: Optional[Dict[str, Any]] = None
    if face_image_bytes is not None and len(face_image_bytes) > 0:
        face_meta = validate_input_image_bytes(
            face_image_bytes,
            filename=face_filename or "face.png",
            label="face_image",
        )

    prompts = build_person_ortho_prompts(
        pose=pose_key,
        has_separate_face=face_meta is not None,
        extra_instructions=extra_instructions,
        input_is_monochrome=bool(input_meta["is_monochrome"]),
    )
    front_prompt = prompts["front"]

    created_temp_dir = False
    if output_dir is not None and str(output_dir).strip():
        work_dir = Path(str(output_dir)).expanduser().resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
    else:
        work_dir = Path(tempfile.mkdtemp(prefix="platodoom_ortho_"))
        try:
            os.chmod(str(work_dir), 0o700)
        except OSError:
            pass
        created_temp_dir = True

    raw_input_paths: List[Path] = []
    raw_front_path = work_dir / "raw_front.png"
    final_front_path = work_dir / "front_1024_rgb.png"

    t0 = time.monotonic()
    try:
        # Stage normalized RGB input references atomically inside isolated temp workspace
        Image, _ = _import_pil()
        front_rgb_im = _load_rgb_exif_normalized(front_image_bytes)
        front_buf = BytesIO()
        front_rgb_im.save(front_buf, format="PNG", compress_level=6)
        front_ref_path = Path(_atomic_write_bytes(work_dir / "input_front.png", front_buf.getvalue()))
        raw_input_paths.append(front_ref_path)

        ref_paths: List[str] = [str(front_ref_path)]
        if face_image_bytes is not None and len(face_image_bytes) > 0:
            face_rgb_im = _load_rgb_exif_normalized(face_image_bytes)
            face_buf = BytesIO()
            face_rgb_im.save(face_buf, format="PNG", compress_level=6)
            face_ref_path = Path(_atomic_write_bytes(work_dir / "input_face.png", face_buf.getvalue()))
            raw_input_paths.append(face_ref_path)
            ref_paths.append(str(face_ref_path))

        last_err: Optional[Exception] = None
        topo_audit: Optional[Dict[str, Any]] = None
        attempts_used = 0
        for attempt in range(1, max_attempts + 1):
            attempts_used = attempt
            try:
                assert eff_generator is not None
                gen_bytes = eff_generator("front", ref_paths, front_prompt)
                if not gen_bytes:
                    raise RuntimeError("Empty image payload returned for view 'front'.")
                with Image.open(BytesIO(gen_bytes)) as gen_im:
                    gen_im.load()
                    rgb = gen_im.convert("RGB")
                    if rgb.size[0] < DEFAULT_MIN_IMAGE_DIM or rgb.size[1] < DEFAULT_MIN_IMAGE_DIM:
                        raise TopologyValidationError(
                            f"View 'front' is too small ({rgb.size[0]}x{rgb.size[1]}); minimum is {DEFAULT_MIN_IMAGE_DIM}px.",
                            reason_code="UNDERSIZED_IMAGE",
                        )
                    out_buf = BytesIO()
                    rgb.save(out_buf, format="PNG", compress_level=6)
                    _atomic_write_bytes(raw_front_path, out_buf.getvalue())

                topo_audit = audit_2d_single_person_orthographic(
                    "front",
                    raw_front_path,
                    max_secondary_island_ratio=max_secondary_island_ratio,
                    check_vertical_crop=check_vertical_crop,
                    require_full_color=require_full_color,
                    min_fg_chroma_diff=min_fg_chroma_diff,
                )
                break
            except FatalGeminiAuthOrBillingError:
                raise
            except Exception as exc:
                last_err = exc
                if attempt < max_attempts:
                    if governor is not None:
                        time.sleep(min(2.0, 0.5 * attempt))
                    continue
                if isinstance(exc, TopologyValidationError):
                    raise TopologyValidationError(
                        f"Orthographic frontal synthesis failed topology/color audit after {max_attempts} attempt(s): {exc}",
                        reason_code=exc.reason_code,
                    ) from exc
                raise RuntimeError(
                    f"Orthographic frontal synthesis failed after {max_attempts} attempt(s): {exc}"
                ) from exc

        assert topo_audit is not None
        norm_meta = normalize_frontal_1024_rgb(
            raw_front_path,
            final_front_path,
            canvas_size=FRONTAL_CANVAS_SIZE,
            target_subject_height=FRONTAL_TARGET_SUBJECT_HEIGHT,
        )
        png_bytes = Path(norm_meta["output_path"]).read_bytes()

        # Immediately remove raw input & intermediate raw files so ONLY the generated 1024x1024 RGB PNG remains staged
        for tmp_f in [*raw_input_paths, raw_front_path]:
            try:
                if tmp_f.exists():
                    tmp_f.unlink()
            except OSError:
                pass

        latency_ms = round((time.monotonic() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "created_at": _utc_now_iso(),
            "model_id": model_id,
            "pose": pose_key,
            "view": "front",
            "output_dir": str(work_dir),
            "output_path": norm_meta["output_path"],
            "output_sha256": norm_meta["output_sha256"],
            "resolution": norm_meta["resolution"],
            "size_bytes": norm_meta["size_bytes"],
            "color_mode": norm_meta["color_mode"],
            "background_hex": norm_meta["background_hex"],
            "subject_bbox": norm_meta["subject_bbox"],
            "attempts": int(attempts_used),
            "total_api_calls": governor.total_calls if governor is not None else attempts_used,
            "latency_ms": latency_ms,
            "prompt_sha256": sha256_text(front_prompt),
            "input_meta": input_meta,
            "face_meta": face_meta,
            "diagnostics": {
                **topo_audit,
                "input_is_monochrome": bool(input_meta["is_monochrome"]),
                "subject_bbox": norm_meta["subject_bbox"],
            },
            "png_bytes": png_bytes,
        }
    except Exception:
        if created_temp_dir:
            shutil.rmtree(str(work_dir), ignore_errors=True)
        else:
            for tmp_f in [*raw_input_paths, raw_front_path, final_front_path]:
                try:
                    if tmp_f.exists():
                        tmp_f.unlink()
                except OSError:
                    pass
        raise
