"""
Pure-Stdlib Atomic Local Chapter Workspace & Fast-Path Director Tools (`platodoom/director_tools.py`).

Layer 0 module for FS-050 Part 3 (§3.2.2, §3.2.4, B-02, EC-10):
  - Strictly Python standard library imports ONLY (zero `platodoom.*`, `yaml`, `pydantic`, `PIL`, or `google`).
  - Cold import latency <= 25 ms; fast-pathed CLI cold latency <= 50 ms.
  - Manages `~/.platodoom/films/director/<channel_id>/<chapter_id>/` (`0o700` dirs, `0o600` JSON files)
    with cross-runtime POSIX atomic `.write.lock` locking interoperable with `bin/platodoom.mjs`,
    temp-file + `os.fsync` + `os.replace` atomic commits, and monotonic integer `version` OCC
    (`WORKSPACE_VERSION_CONFLICT`).
  - Enforces strict channel/chapter path confinement (`WORKSPACE_SCOPE_VIOLATION`) and secret scrubbing.
  - Implements strictly read-only `films_context` (`list`, `search`, `get` with 3-consecutive-call
    `WORKER_TOOL_LOOP_STALL` guard) and async `films_message` (Single-Hop Reply Invariant blocking
    nested `needs_reply=True` with `MESSAGE_RECURSION_BLOCKED`).
  - Manages multi-chapter `channel_continuity.json` persistence and optional non-blocking async
    `{GCS Single Source of Truth}` mirroring under `channels/<channel_id>/director/<chapter_id>/`.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import secrets
import sys
import tempfile
import threading
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA_VERSION = 1

CHANNEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
CHAPTER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
RECORD_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$")

VALID_CONTEXT_KINDS: Tuple[str, ...] = (
    "chapter",
    "scenes",
    "entities",
    "shots",
    "sequences",
    "world_deltas",
    "visual_briefs",
    "messages",
    "prior_chapters",
)

SINGLETON_KINDS: Tuple[str, ...] = ("chapter", "entities", "world_deltas", "messages")
COLLECTION_KINDS: Tuple[str, ...] = ("scenes", "shots", "visual_briefs")
SEARCHABLE_KINDS: Tuple[str, ...] = (
    "chapter",
    "scenes",
    "entities",
    "shots",
    "sequences",
    "world_deltas",
    "visual_briefs",
    "messages",
    "prior_chapters",
)

VALID_ROLES: Tuple[str, ...] = (
    "screenwriter",
    "entity_finder",
    "shot_director",
    "visual_designer",
    "operator",
    "system",
)

ROLE_ALIASES: Dict[str, str] = {
    "01": "screenwriter",
    "01_screenwriter": "screenwriter",
    "02": "entity_finder",
    "02_entity_finder": "entity_finder",
    "04": "shot_director",
    "04_shot_director": "shot_director",
    "05": "visual_designer",
    "05a": "visual_designer",
    "05b": "visual_designer",
    "05c": "visual_designer",
    "05a_subject_visual_brief": "visual_designer",
    "05b_setting_visual_brief": "visual_designer",
    "05c_asset_visual_brief": "visual_designer",
    "subject_visual_designer": "visual_designer",
    "setting_visual_designer": "visual_designer",
    "environment_designer": "visual_designer",
    "asset_visual_designer": "visual_designer",
}

VALID_MESSAGE_STATUSES: Tuple[str, ...] = ("open", "replied", "acknowledged")

STALL_ABORT_THRESHOLD = 3
LOCK_STALE_SEC = 5.0
LOCK_WAIT_TIMEOUT_SEC = 5.0

_SECRET_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhf_[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bsk-or-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bxai-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bya29\.[0-9A-Za-z._-]+\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"),
)

_ENV_SECRET_KEYS: Tuple[str, ...] = (
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "PLATODOOM_HF_TOKEN",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENROUTER_API_KEY",
    "XAI_API_KEY",
    "PLATODOOM_LLM_API_KEY",
)

_IN_PROCESS_LOCKS_GUARD = threading.Lock()
_IN_PROCESS_LOCKS: Dict[str, threading.RLock] = {}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_in_process_lock(lock_key: str) -> threading.RLock:
    with _IN_PROCESS_LOCKS_GUARD:
        lock = _IN_PROCESS_LOCKS.get(lock_key)
        if lock is None:
            lock = threading.RLock()
            _IN_PROCESS_LOCKS[lock_key] = lock
        return lock


def _collect_env_secrets(env: Optional[Mapping[str, str]] = None) -> Tuple[str, ...]:
    eff_env = env if env is not None else os.environ
    found: List[str] = []
    for k in _ENV_SECRET_KEYS:
        val = str(eff_env.get(k) or "").strip()
        if len(val) >= 8:
            found.append(val)
    return tuple(found)


def scrub_director_secrets(value: Any, *, extra_secrets: Sequence[str] = ()) -> Any:
    """
    Recursively redacts API tokens, Bearer headers, and any literal `extra_secrets`
    across strings, dicts, lists, and tuples before persistence or telemetry emission.
    """
    literals = tuple(s for s in (str(x) for x in extra_secrets if x) if len(s) >= 6)

    def _scrub_str(text: str) -> str:
        out = text
        for pat in _SECRET_PATTERNS:
            out = pat.sub("[REDACTED]", out)
        for lit in literals:
            if lit in out:
                out = out.replace(lit, "[REDACTED]")
        return out

    if isinstance(value, str):
        return _scrub_str(value)
    if isinstance(value, dict):
        return {
            (_scrub_str(k) if isinstance(k, str) else k): scrub_director_secrets(v, extra_secrets=literals)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [scrub_director_secrets(item, extra_secrets=literals) for item in value]
    if isinstance(value, tuple):
        return [scrub_director_secrets(item, extra_secrets=literals) for item in value]
    return value


class DirectorToolError(Exception):
    """Structured fail-fast exception for Layer 0 Director workspace & tool boundaries."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Mapping[str, Any]] = None,
        extra_secrets: Sequence[str] = (),
    ) -> None:
        self.code = str(code or "DIRECTOR_TOOL_ERROR").strip()
        self.message = str(scrub_director_secrets(str(message or self.code), extra_secrets=extra_secrets))
        self.status_code = int(status_code)
        self.details: Dict[str, Any] = (
            dict(scrub_director_secrets(dict(details), extra_secrets=extra_secrets))
            if isinstance(details, Mapping)
            else {}
        )
        super().__init__(f"[{self.code}] {self.message}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.code,
            "message": self.message,
            "status_code": self.status_code,
            "details": copy.deepcopy(self.details),
        }


def resolve_director_user_home(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    Pure-stdlib mirror of `platodoom.config.resolve_user_platodoom_home()` (exact 4-level precedence):
      1. `PLATODOOM_CONFIG_DIR`
      2. `PLATODOOM_HOME` (unless `PLATODOOM_HOME_IS_WORKSPACE=1` and equals `PLATODOOM_WORKSPACE_HOME`)
      3. `PLATODOOM_USER_HOME`
      4. `~/.platodoom`
    """
    eff_env = env if env is not None else os.environ

    explicit_cfg = str(eff_env.get("PLATODOOM_CONFIG_DIR") or "").strip()
    if explicit_cfg:
        return Path(explicit_cfg).expanduser().resolve()

    explicit_home = str(eff_env.get("PLATODOOM_HOME") or "").strip()
    is_workspace_default = str(eff_env.get("PLATODOOM_HOME_IS_WORKSPACE") or "").strip() == "1"
    workspace_home_raw = str(eff_env.get("PLATODOOM_WORKSPACE_HOME") or "").strip()

    if explicit_home:
        home_path = Path(explicit_home).expanduser().resolve()
        workspace_matches = False
        if is_workspace_default:
            if not workspace_home_raw:
                workspace_matches = True
            else:
                try:
                    workspace_matches = home_path == Path(workspace_home_raw).expanduser().resolve()
                except OSError:
                    workspace_matches = True
        if not workspace_matches:
            return home_path

    user_home_override = str(eff_env.get("PLATODOOM_USER_HOME") or "").strip()
    if user_home_override:
        return Path(user_home_override).expanduser().resolve()

    return (Path.home() / ".platodoom").resolve()


def _has_unsafe_path_chars(raw: str) -> bool:
    if not raw or ".." in raw or "/" in raw or "\\" in raw or "\x00" in raw:
        return True
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in raw)


def validate_scoped_identifier(value: str, *, kind: str) -> str:
    """
    Validates `channel_id`, `chapter_id`, or `record_id` strictly, failing fast with
    `WORKSPACE_SCOPE_VIOLATION` (HTTP 403) on traversal, path separators, control chars,
    or pattern violations.
    """
    if not isinstance(value, str):
        raise DirectorToolError(
            "WORKSPACE_SCOPE_VIOLATION",
            f"Scoped identifier for '{kind}' must be a non-empty string.",
            status_code=403,
            details={"kind": kind},
        )
    cleaned = value.strip()
    if _has_unsafe_path_chars(cleaned):
        raise DirectorToolError(
            "WORKSPACE_SCOPE_VIOLATION",
            f"Forbidden path characters in {kind}: '{cleaned[:80]}'.",
            status_code=403,
            details={"kind": kind},
        )
    if kind == "channel_id":
        if not CHANNEL_ID_RE.fullmatch(cleaned):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Invalid channel_id '{cleaned}' (must match {CHANNEL_ID_RE.pattern}).",
                status_code=403,
                details={"kind": kind, "value": cleaned},
            )
        return cleaned
    if kind == "chapter_id":
        if not CHAPTER_ID_RE.fullmatch(cleaned):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Invalid chapter_id '{cleaned}' (must match {CHAPTER_ID_RE.pattern}).",
                status_code=403,
                details={"kind": kind, "value": cleaned},
            )
        return cleaned
    if kind == "record_id":
        if not RECORD_ID_RE.fullmatch(cleaned):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Invalid record_id '{cleaned}' (must match {RECORD_ID_RE.pattern}).",
                status_code=403,
                details={"kind": kind, "value": cleaned},
            )
        return cleaned
    raise DirectorToolError(
        "WORKSPACE_SCOPE_VIOLATION",
        f"Unknown scoped identifier kind '{kind}'.",
        status_code=403,
        details={"kind": kind},
    )


def assert_within_scope(candidate: Path, allowed_roots: Sequence[Path]) -> Path:
    """
    Resolves symlinks and enforces that `candidate` stays strictly inside at least one
    allowed root directory; fails fast with `WORKSPACE_SCOPE_VIOLATION` (HTTP 403).
    """
    try:
        resolved_cand = Path(candidate).resolve()
    except OSError as exc:
        raise DirectorToolError(
            "WORKSPACE_SCOPE_VIOLATION",
            f"Unable to resolve path safely: {exc}",
            status_code=403,
        ) from exc

    for root in allowed_roots:
        try:
            resolved_root = Path(root).resolve()
            if resolved_cand == resolved_root or resolved_cand.is_relative_to(resolved_root):
                return resolved_cand
        except OSError:
            continue

    raise DirectorToolError(
        "WORKSPACE_SCOPE_VIOLATION",
        f"Path '{resolved_cand}' escapes confined Director workspace scope.",
        status_code=403,
        details={"candidate": str(resolved_cand)},
    )


def normalize_role_name(role: str) -> str:
    """Normalizes role names & prompt-prefix aliases into canonical Production Room role IDs."""
    raw = str(role or "").strip().lower()
    if raw in ROLE_ALIASES:
        raw = ROLE_ALIASES[raw]
    if raw not in VALID_ROLES:
        raise DirectorToolError(
            "INVALID_ROLE",
            f"Unsupported Production Room role '{role}'. Expected one of {VALID_ROLES}.",
            status_code=400,
            details={"role": str(role or ""), "valid_roles": list(VALID_ROLES)},
        )
    return raw


def _ensure_dir_0700(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(str(path), 0o700)
    except OSError:
        pass
    return path


def atomic_write_json_0600(path: Path, payload: Mapping[str, Any]) -> None:
    """
    Atomically writes canonical UTF-8 JSON with `0o700` parent dir, `0o600` temp file,
    `os.fsync(fd)`, and `os.replace(tmp, dest)`.
    """
    target = Path(path)
    _ensure_dir_0700(target.parent)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    data = serialized.encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".tmp.{target.name}.",
        suffix=f".{os.getpid()}.{secrets.token_hex(4)}",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(target))
        try:
            os.chmod(str(target), 0o600)
        except OSError:
            pass
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class _CrossRuntimeDirLock:
    """
    Cross-runtime POSIX atomic `mkdir` lock interoperable between Python stdlib and Node ESM:
      - Acquires an in-process `threading.RLock` first so threads serialize cleanly.
      - Atomically creates `<lock_dir>` (`0o700`) and writes `owner.json` (`pid`, `acquired_at`).
      - Reclaims stale lock dirs (> 5.0 s old with dead or unreadable owner PID).
    """

    def __init__(self, lock_dir: Path, *, timeout_sec: float = LOCK_WAIT_TIMEOUT_SEC) -> None:
        self.lock_dir = Path(lock_dir)
        self.owner_file = self.lock_dir / "owner.json"
        self.timeout_sec = float(timeout_sec)
        self._rlock = _get_in_process_lock(str(self.lock_dir.resolve()))
        self._acquired_fs = False

    def _try_reclaim_stale(self) -> bool:
        try:
            st = self.lock_dir.stat()
        except FileNotFoundError:
            return True
        except OSError:
            return False

        age_sec = max(0.0, time.time() - st.st_mtime)
        if age_sec < LOCK_STALE_SEC:
            return False

        owner_alive = False
        try:
            owner_doc = json.loads(self.owner_file.read_text(encoding="utf-8"))
            pid = int(owner_doc.get("pid") or 0)
            if pid > 0 and _is_pid_alive(pid):
                owner_alive = True
        except Exception:
            owner_alive = False

        if owner_alive:
            return False

        try:
            if self.owner_file.exists():
                self.owner_file.unlink()
        except OSError:
            pass
        try:
            self.lock_dir.rmdir()
            return True
        except OSError:
            return False

    def __enter__(self) -> "_CrossRuntimeDirLock":
        self._rlock.acquire()
        _ensure_dir_0700(self.lock_dir.parent)
        deadline = time.monotonic() + self.timeout_sec
        attempt = 0
        while True:
            try:
                os.mkdir(str(self.lock_dir), 0o700)
                self._acquired_fs = True
                try:
                    self.owner_file.write_text(
                        json.dumps({"pid": os.getpid(), "acquired_at": time.time()}) + "\n",
                        encoding="utf-8",
                    )
                    os.chmod(str(self.owner_file), 0o600)
                except OSError:
                    pass
                return self
            except FileExistsError:
                self._try_reclaim_stale()
                if time.monotonic() >= deadline:
                    self._rlock.release()
                    raise DirectorToolError(
                        "WORKSPACE_LOCK_TIMEOUT",
                        f"Timed out waiting for workspace lock '{self.lock_dir.name}' after {self.timeout_sec:.1f}s.",
                        status_code=409,
                    )
                attempt += 1
                jitter = (attempt % 5) * 0.002
                time.sleep(0.002 + jitter)
            except Exception:
                self._rlock.release()
                raise

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        try:
            if self._acquired_fs:
                try:
                    if self.owner_file.exists():
                        self.owner_file.unlink()
                except OSError:
                    pass
                try:
                    self.lock_dir.rmdir()
                except OSError:
                    pass
                self._acquired_fs = False
        finally:
            self._rlock.release()


class DirectorGCSMirror:
    """
    Optional non-blocking background mirror persisting scrubbed workspace JSON records
    to `{GCS Single Source of Truth}` under `channels/<channel_id>/director/<chapter_id>/`
    and `channels/<channel_id>/director/channel_continuity.json`.
    """

    def __init__(
        self,
        gcs_store: Any,
        *,
        channel_id: str,
        chapter_id: str,
        extra_secrets: Sequence[str] = (),
    ) -> None:
        self.channel_id = validate_scoped_identifier(channel_id, kind="channel_id")
        self.chapter_id = validate_scoped_identifier(chapter_id, kind="chapter_id")
        self._gcs_store = gcs_store
        self._extra_secrets = tuple(extra_secrets)
        self._queue: "queue.Queue[Optional[Tuple[str, Dict[str, Any]]]]" = queue.Queue()
        self._closed = False
        self._lock = threading.Lock()
        self.errors: List[Dict[str, Any]] = []
        self.mirrored_paths: List[str] = []
        self._worker = threading.Thread(
            target=self._run_loop,
            name=f"director-gcs-mirror-{self.channel_id}-{self.chapter_id}",
            daemon=True,
        )
        self._worker.start()

    def _run_loop(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                object_path, payload = item
                if self._gcs_store is not None:
                    self._gcs_store.put_json(
                        object_path,
                        payload,
                        cache_control="no-cache, max-age=0",
                    )
                    with self._lock:
                        self.mirrored_paths.append(object_path)
            except Exception as exc:
                with self._lock:
                    self.errors.append(
                        {
                            "object_path": item[0] if isinstance(item, tuple) else None,
                            "error": str(scrub_director_secrets(str(exc), extra_secrets=self._extra_secrets)),
                            "recorded_at": _utc_now_iso(),
                        }
                    )
            finally:
                self._queue.task_done()

    def enqueue_mirror(self, rel_path: str, payload: Mapping[str, Any]) -> None:
        if self._closed or self._gcs_store is None:
            return
        clean_rel = str(rel_path or "").strip().lstrip("/")
        if not clean_rel or ".." in clean_rel.split("/") or "\\" in clean_rel:
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Invalid GCS mirror relative path '{rel_path}'.",
                status_code=403,
            )
        object_path = f"channels/{self.channel_id}/director/{self.chapter_id}/{clean_rel}"
        scrubbed = scrub_director_secrets(copy.deepcopy(dict(payload)), extra_secrets=self._extra_secrets)
        self._queue.put((object_path, scrubbed))

    def enqueue_continuity(self, payload: Mapping[str, Any]) -> None:
        if self._closed or self._gcs_store is None:
            return
        object_path = f"channels/{self.channel_id}/director/channel_continuity.json"
        scrubbed = scrub_director_secrets(copy.deepcopy(dict(payload)), extra_secrets=self._extra_secrets)
        self._queue.put((object_path, scrubbed))

    def flush(self, timeout_sec: float = 10.0) -> bool:
        deadline = time.monotonic() + max(0.05, float(timeout_sec))
        while self._queue.unfinished_tasks > 0:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.01)
        return True

    def close(self, timeout_sec: float = 10.0) -> None:
        if self._closed:
            return
        self._closed = True
        self.flush(timeout_sec=timeout_sec)
        self._queue.put(None)
        self._worker.join(timeout=max(0.5, float(timeout_sec)))


class ChapterWorkspace:
    """
    Atomic local chapter workspace rooted at:
      `~/.platodoom/films/director/<channel_id>/<chapter_id>/`
    with channel continuity at:
      `~/.platodoom/films/director/<channel_id>/channel_continuity.json`.
    """

    def __init__(
        self,
        channel_id: str,
        chapter_id: str,
        *,
        user_home: Optional[Path] = None,
        env: Optional[Mapping[str, str]] = None,
        gcs_mirror: Optional[DirectorGCSMirror] = None,
        extra_secrets: Sequence[str] = (),
        create_dirs: bool = True,
    ) -> None:
        self.channel_id = validate_scoped_identifier(channel_id, kind="channel_id")
        self.chapter_id = validate_scoped_identifier(chapter_id, kind="chapter_id")
        self._env = dict(env) if env is not None else dict(os.environ)
        self.user_home = Path(user_home).expanduser().resolve() if user_home is not None else resolve_director_user_home(self._env)
        self.director_root = (self.user_home / "films" / "director").resolve()
        self.channel_dir = (self.director_root / self.channel_id).resolve()
        self.chapter_dir = (self.channel_dir / self.chapter_id).resolve()
        assert_within_scope(self.channel_dir, [self.director_root])
        assert_within_scope(self.chapter_dir, [self.channel_dir])

        self.continuity_path = self.channel_dir / "channel_continuity.json"
        self.write_lock_dir = self.chapter_dir / ".write.lock"
        self.continuity_lock_dir = self.channel_dir / ".continuity.write.lock"
        self.stall_state_path = self.chapter_dir / "stall_state.json"

        self.gcs_mirror = gcs_mirror
        self._extra_secrets: Tuple[str, ...] = tuple(
            dict.fromkeys([*extra_secrets, *_collect_env_secrets(self._env)])
        )

        if create_dirs:
            self.ensure_layout()

    def ensure_layout(self) -> None:
        for d in (
            self.user_home,
            self.user_home / "films",
            self.director_root,
            self.channel_dir,
            self.chapter_dir,
            self.chapter_dir / "scenes",
            self.chapter_dir / "shots",
            self.chapter_dir / "visual_briefs",
        ):
            _ensure_dir_0700(d)

    def _resolve_record_path(
        self,
        kind: str,
        record_id: Optional[str] = None,
        *,
        for_write: bool = False,
    ) -> Tuple[Path, str]:
        if not isinstance(kind, str) or _has_unsafe_path_chars(kind.strip()):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Invalid artifact kind '{kind}'.",
                status_code=403,
            )
        norm_kind = kind.strip().lower()
        if norm_kind not in VALID_CONTEXT_KINDS:
            raise DirectorToolError(
                "INVALID_CONTEXT_KIND",
                f"Unknown context kind '{kind}'. Expected one of {VALID_CONTEXT_KINDS}.",
                status_code=400,
                details={"kind": kind, "valid_kinds": list(VALID_CONTEXT_KINDS)},
            )
        if norm_kind in ("prior_chapters", "sequences"):
            if for_write:
                raise DirectorToolError(
                    "WORKSPACE_SCOPE_VIOLATION",
                    f"Kind '{norm_kind}' is strictly read-only in this chapter workspace.",
                    status_code=403,
                    details={"kind": norm_kind},
                )
            raise DirectorToolError(
                "INVALID_OPERATION",
                f"Kind '{norm_kind}' must be accessed through dedicated read helpers.",
                status_code=400,
            )

        if norm_kind in SINGLETON_KINDS:
            if record_id is not None and str(record_id).strip():
                rid = validate_scoped_identifier(str(record_id), kind="record_id")
                if norm_kind == "chapter" and rid not in (self.chapter_id, "chapter"):
                    raise DirectorToolError(
                        "WORKSPACE_SCOPE_VIOLATION",
                        f"Cannot access chapter record '{rid}' from chapter '{self.chapter_id}'.",
                        status_code=403,
                    )
            rel = f"{norm_kind}.json"
            cand = self.chapter_dir / rel
            assert_within_scope(cand, [self.chapter_dir])
            return cand, rel

        # Collection kinds: scenes, shots, visual_briefs
        if record_id is None or not str(record_id).strip():
            raise DirectorToolError(
                "MISSING_RECORD_ID",
                f"record_id is required for collection kind '{norm_kind}'.",
                status_code=400,
                details={"kind": norm_kind},
            )
        rid = validate_scoped_identifier(str(record_id), kind="record_id")
        rel = f"{norm_kind}/{rid}.json"
        cand = self.chapter_dir / norm_kind / f"{rid}.json"
        assert_within_scope(cand, [self.chapter_dir])
        return cand, rel

    def _read_json_file(self, path: Path, allowed_roots: Sequence[Path]) -> Optional[Dict[str, Any]]:
        safe_path = assert_within_scope(path, allowed_roots)
        if not safe_path.is_file():
            return None
        try:
            raw = safe_path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise DirectorToolError(
                "WORKSPACE_CORRUPT_JSON",
                f"Corrupt JSON in workspace file '{safe_path.name}': {exc}",
                status_code=500,
            ) from exc
        if not isinstance(parsed, dict):
            raise DirectorToolError(
                "WORKSPACE_CORRUPT_JSON",
                f"Workspace file '{safe_path.name}' must contain a JSON object.",
                status_code=500,
            )
        return parsed

    def init_chapter(
        self,
        metadata: Mapping[str, Any],
        *,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Initializes canonical workspace files (`chapter.json`, `entities.json`, `world_deltas.json`, `messages.json`)."""
        self.ensure_layout()
        now = _utc_now_iso()
        base_chapter: Dict[str, Any] = {
            "channel_id": self.channel_id,
            "chapter_id": self.chapter_id,
            "episode_title": str(metadata.get("episode_title") or ""),
            "summary": str(metadata.get("summary") or ""),
            "status": str(metadata.get("status") or "initialized"),
            "scene_marker_bypassed": bool(metadata.get("scene_marker_bypassed", False)),
            "source_paragraphs": copy.deepcopy(list(metadata.get("source_paragraphs") or [])),
            "paragraph_count": int(metadata.get("paragraph_count") or len(metadata.get("source_paragraphs") or [])),
            "scene_boundaries": copy.deepcopy(list(metadata.get("scene_boundaries") or [])),
            "channel_aesthetic": str(metadata.get("channel_aesthetic") or ""),
            "aspect_ratio": str(metadata.get("aspect_ratio") or "9:16"),
            "visual_style": copy.deepcopy(dict(metadata.get("visual_style") or {"id": "photorealistic", "is_stylized": False, "style_label": ""})),
            "render_profile": str(metadata.get("render_profile") or "realism_30step"),
            "created_at": str(metadata.get("created_at") or now),
        }
        for k, v in metadata.items():
            if k not in base_chapter and k not in ("schema_version", "version", "updated_at"):
                base_chapter[k] = copy.deepcopy(v)

        chapter_path = self.chapter_dir / "chapter.json"
        if overwrite or not chapter_path.is_file():
            chapter_doc = self.write_record("chapter", base_chapter)
        else:
            chapter_doc = self.read_record("chapter")

        if not (self.chapter_dir / "entities.json").is_file():
            self.write_record("entities", {"subjects": {}, "settings": {}, "assets": {}})
        if not (self.chapter_dir / "world_deltas.json").is_file():
            self.write_record(
                "world_deltas",
                {
                    "shot_bindings": [],
                    "state_variants": {},
                    "surviving_world_deltas": {},
                    "phase2_manifest": {},
                },
            )
        if not (self.chapter_dir / "messages.json").is_file():
            self.write_record("messages", {"messages": []})
        return chapter_doc

    def read_record(self, kind: str, record_id: Optional[str] = None) -> Dict[str, Any]:
        norm_kind = str(kind or "").strip().lower()
        if norm_kind == "sequences":
            return self.read_sequences(record_id=record_id)
        if norm_kind == "prior_chapters":
            return self.read_prior_chapter(record_id=record_id)

        target, _rel = self._resolve_record_path(norm_kind, record_id, for_write=False)
        doc = self._read_json_file(target, [self.chapter_dir])
        if doc is None:
            raise DirectorToolError(
                "RECORD_NOT_FOUND",
                f"Workspace record ({norm_kind}, {record_id or norm_kind}) does not exist.",
                status_code=404,
                details={"kind": norm_kind, "record_id": record_id},
            )
        return doc

    def write_record(
        self,
        kind: str,
        payload: Mapping[str, Any],
        *,
        record_id: Optional[str] = None,
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise DirectorToolError("INVALID_PAYLOAD", "Record payload must be a JSON object.", status_code=400)

        target, rel_path = self._resolve_record_path(kind, record_id, for_write=True)
        self.ensure_layout()

        with _CrossRuntimeDirLock(self.write_lock_dir):
            existing = self._read_json_file(target, [self.chapter_dir])
            current_version = int(existing.get("version") or 0) if isinstance(existing, dict) else 0
            if expected_version is not None and current_version != int(expected_version):
                raise DirectorToolError(
                    "WORKSPACE_VERSION_CONFLICT",
                    (
                        f"Optimistic concurrency conflict writing '{rel_path}': "
                        f"expected_version={int(expected_version)}, current_version={current_version}."
                    ),
                    status_code=409,
                    details={
                        "artifact": rel_path,
                        "kind": str(kind).strip().lower(),
                        "record_id": record_id,
                        "expected_version": int(expected_version),
                        "current_version": current_version,
                    },
                )

            scrubbed = scrub_director_secrets(copy.deepcopy(dict(payload)), extra_secrets=self._extra_secrets)
            scrubbed["schema_version"] = SCHEMA_VERSION
            scrubbed["version"] = current_version + 1
            scrubbed["updated_at"] = _utc_now_iso()
            atomic_write_json_0600(target, scrubbed)

        if self.gcs_mirror is not None:
            self.gcs_mirror.enqueue_mirror(rel_path, scrubbed)
        return copy.deepcopy(scrubbed)

    def delete_record(self, kind: str, record_id: str) -> bool:
        norm_kind = str(kind or "").strip().lower()
        if norm_kind not in COLLECTION_KINDS:
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"delete_record is only allowed for collection kinds {COLLECTION_KINDS} (got '{kind}').",
                status_code=403,
            )
        target, _rel = self._resolve_record_path(norm_kind, record_id, for_write=True)
        with _CrossRuntimeDirLock(self.write_lock_dir):
            safe_target = assert_within_scope(target, [self.chapter_dir])
            if safe_target.is_file():
                safe_target.unlink()
                return True
            return False

    def _iter_collection_docs(self, kind: str) -> List[Tuple[str, Dict[str, Any]]]:
        subdir = self.chapter_dir / kind
        if not subdir.is_dir():
            return []
        assert_within_scope(subdir, [self.chapter_dir])
        out: List[Tuple[str, Dict[str, Any]]] = []
        for fp in sorted(subdir.glob("*.json")):
            if fp.name.startswith(".tmp."):
                continue
            doc = self._read_json_file(fp, [self.chapter_dir])
            if doc is not None:
                out.append((fp.stem, doc))
        return out

    def compute_sequences(self) -> Dict[str, Dict[str, Any]]:
        """Computes live `sequences` index across committed `scenes/` and `shots/`."""
        seqs: Dict[str, Dict[str, Any]] = {}
        for scene_id, sdoc in self._iter_collection_docs("scenes"):
            for beat in sdoc.get("beats") or ():
                if not isinstance(beat, Mapping):
                    continue
                seq_id = str(beat.get("sequence_id") or "").strip()
                if not seq_id:
                    continue
                bucket = seqs.setdefault(
                    seq_id,
                    {
                        "sequence_id": seq_id,
                        "scene_ids": [],
                        "beat_ids": [],
                        "shot_ids": [],
                        "beats": [],
                        "shots": [],
                    },
                )
                if scene_id not in bucket["scene_ids"]:
                    bucket["scene_ids"].append(scene_id)
                bid = str(beat.get("beat_id") or "").strip()
                if bid and bid not in bucket["beat_ids"]:
                    bucket["beat_ids"].append(bid)
                bucket["beats"].append({"scene_id": scene_id, **copy.deepcopy(dict(beat))})

        for scene_id, shdoc in self._iter_collection_docs("shots"):
            for shot in shdoc.get("shots") or ():
                if not isinstance(shot, Mapping):
                    continue
                seq_id = str(shot.get("sequence_id") or "").strip()
                if not seq_id:
                    continue
                bucket = seqs.setdefault(
                    seq_id,
                    {
                        "sequence_id": seq_id,
                        "scene_ids": [],
                        "beat_ids": [],
                        "shot_ids": [],
                        "beats": [],
                        "shots": [],
                    },
                )
                if scene_id not in bucket["scene_ids"]:
                    bucket["scene_ids"].append(scene_id)
                sid = str(shot.get("shot_id") or "").strip()
                if sid and sid not in bucket["shot_ids"]:
                    bucket["shot_ids"].append(sid)
                bucket["shots"].append({"scene_id": scene_id, **copy.deepcopy(dict(shot))})
        return seqs

    def read_sequences(self, record_id: Optional[str] = None) -> Dict[str, Any]:
        seqs = self.compute_sequences()
        if record_id is None or not str(record_id).strip():
            return {
                "schema_version": SCHEMA_VERSION,
                "sequences": seqs,
                "sequence_ids": sorted(seqs.keys()),
            }
        rid = validate_scoped_identifier(str(record_id), kind="record_id")
        if rid not in seqs:
            raise DirectorToolError(
                "RECORD_NOT_FOUND",
                f"Sequence '{rid}' was not found in chapter '{self.chapter_id}'.",
                status_code=404,
                details={"kind": "sequences", "record_id": rid},
            )
        return seqs[rid]

    def load_channel_continuity(self) -> Dict[str, Any]:
        doc = self._read_json_file(self.continuity_path, [self.channel_dir])
        if doc is None:
            return {
                "schema_version": SCHEMA_VERSION,
                "version": 0,
                "channel_id": self.channel_id,
                "completed_chapters": [],
                "entities": {},
                "closing_scene_end_state": [],
                "surviving_world_deltas": {},
                "updated_at": None,
            }
        return doc

    def save_channel_continuity(
        self,
        payload: Mapping[str, Any],
        *,
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise DirectorToolError("INVALID_PAYLOAD", "Continuity payload must be a JSON object.", status_code=400)
        self.ensure_layout()
        with _CrossRuntimeDirLock(self.continuity_lock_dir):
            existing = self._read_json_file(self.continuity_path, [self.channel_dir])
            current_version = int(existing.get("version") or 0) if isinstance(existing, dict) else 0
            if expected_version is not None and current_version != int(expected_version):
                raise DirectorToolError(
                    "WORKSPACE_VERSION_CONFLICT",
                    (
                        f"Optimistic concurrency conflict writing channel_continuity.json: "
                        f"expected_version={int(expected_version)}, current_version={current_version}."
                    ),
                    status_code=409,
                    details={
                        "artifact": "channel_continuity.json",
                        "expected_version": int(expected_version),
                        "current_version": current_version,
                    },
                )
            scrubbed = scrub_director_secrets(copy.deepcopy(dict(payload)), extra_secrets=self._extra_secrets)
            scrubbed["schema_version"] = SCHEMA_VERSION
            scrubbed["channel_id"] = self.channel_id
            scrubbed["version"] = current_version + 1
            scrubbed["updated_at"] = _utc_now_iso()
            atomic_write_json_0600(self.continuity_path, scrubbed)

        if self.gcs_mirror is not None:
            self.gcs_mirror.enqueue_continuity(scrubbed)
        return copy.deepcopy(scrubbed)

    def list_prior_chapters(self) -> List[Dict[str, Any]]:
        """Read-only inventory of sibling chapters in the SAME channel plus continuity records."""
        out: List[Dict[str, Any]] = []
        seen: set[str] = set()
        if self.channel_dir.is_dir():
            for child in sorted(self.channel_dir.iterdir()):
                if not child.is_dir() or child.name.startswith(".") or child.name == self.chapter_id:
                    continue
                if not CHAPTER_ID_RE.fullmatch(child.name):
                    continue
                try:
                    safe_child = assert_within_scope(child, [self.channel_dir])
                except DirectorToolError:
                    continue
                chap_file = safe_child / "chapter.json"
                if chap_file.is_file():
                    doc = self._read_json_file(chap_file, [self.channel_dir]) or {}
                    seen.add(child.name)
                    out.append(
                        {
                            "chapter_id": child.name,
                            "episode_title": str(doc.get("episode_title") or ""),
                            "status": str(doc.get("status") or ""),
                            "version": int(doc.get("version") or 0),
                            "scene_count": len(doc.get("scene_boundaries") or ()),
                            "updated_at": doc.get("updated_at"),
                        }
                    )
        cont = self.load_channel_continuity()
        for entry in cont.get("completed_chapters") or ():
            if not isinstance(entry, Mapping):
                continue
            cid = str(entry.get("chapter_id") or "").strip()
            if cid and cid != self.chapter_id and cid not in seen:
                seen.add(cid)
                out.append(
                    {
                        "chapter_id": cid,
                        "episode_title": str(entry.get("episode_title") or ""),
                        "status": "completed",
                        "version": int(cont.get("version") or 0),
                        "scene_count": int(entry.get("scene_count") or 0),
                        "updated_at": entry.get("completed_at"),
                    }
                )
        return out

    def read_prior_chapter(self, record_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Strictly read-only lookup of same-channel `channel_continuity.json` (`record_id="continuity"`
        or omitted) or a sibling prior chapter (`<prior_chapter_id>`, `<prior_chapter_id>:entities`,
        `<prior_chapter_id>:scenes:<scene_id>`, etc.). Cross-channel or traversal probes fail fast
        with `WORKSPACE_SCOPE_VIOLATION` (HTTP 403).
        """
        if record_id is None or not str(record_id).strip() or str(record_id).strip().lower() == "continuity":
            return self.load_channel_continuity()

        raw_id = str(record_id).strip()
        if _has_unsafe_path_chars(raw_id):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Forbidden traversal or path separator in prior_chapters id '{raw_id[:80]}'.",
                status_code=403,
            )

        parts = raw_id.split(":")
        prior_chap_id = validate_scoped_identifier(parts[0], kind="chapter_id")
        if prior_chap_id == self.chapter_id:
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Chapter '{prior_chap_id}' is the active chapter; query active kinds instead of prior_chapters.",
                status_code=403,
            )

        prior_dir = assert_within_scope(self.channel_dir / prior_chap_id, [self.channel_dir])
        if not prior_dir.is_dir():
            # Fallback to summary inside channel_continuity.json if local dir was archived
            cont = self.load_channel_continuity()
            for entry in cont.get("completed_chapters") or ():
                if isinstance(entry, Mapping) and str(entry.get("chapter_id") or "") == prior_chap_id:
                    return {
                        "chapter_id": prior_chap_id,
                        "continuity_entry": copy.deepcopy(dict(entry)),
                        "entities": copy.deepcopy(cont.get("entities") or {}),
                        "closing_scene_end_state": copy.deepcopy(cont.get("closing_scene_end_state") or []),
                        "surviving_world_deltas": copy.deepcopy(cont.get("surviving_world_deltas") or {}),
                    }
            raise DirectorToolError(
                "RECORD_NOT_FOUND",
                f"Prior chapter '{prior_chap_id}' was not found in channel '{self.channel_id}'.",
                status_code=404,
            )

        if len(parts) == 1:
            chap_doc = self._read_json_file(prior_dir / "chapter.json", [self.channel_dir]) or {}
            ent_doc = self._read_json_file(prior_dir / "entities.json", [self.channel_dir]) or {}
            wd_doc = self._read_json_file(prior_dir / "world_deltas.json", [self.channel_dir]) or {}
            return {
                "chapter_id": prior_chap_id,
                "chapter": chap_doc,
                "entities": ent_doc,
                "world_deltas": wd_doc,
            }

        subkind = parts[1].strip().lower()
        if subkind in SINGLETON_KINDS and len(parts) == 2:
            doc = self._read_json_file(prior_dir / f"{subkind}.json", [self.channel_dir])
            if doc is None:
                raise DirectorToolError("RECORD_NOT_FOUND", f"Prior chapter record '{raw_id}' not found.", status_code=404)
            return doc
        if subkind in COLLECTION_KINDS and len(parts) == 3:
            sub_rec_id = validate_scoped_identifier(parts[2], kind="record_id")
            doc = self._read_json_file(prior_dir / subkind / f"{sub_rec_id}.json", [self.channel_dir])
            if doc is None:
                raise DirectorToolError("RECORD_NOT_FOUND", f"Prior chapter record '{raw_id}' not found.", status_code=404)
            return doc

        raise DirectorToolError(
            "WORKSPACE_SCOPE_VIOLATION",
            f"Malformed prior_chapters selector '{raw_id}'.",
            status_code=403,
        )

    def compute_workspace_version_stamp(self) -> str:
        """Fast deterministic fingerprint over all committed workspace JSON versions (excluding stall_state.json)."""
        entries: List[str] = []
        for s_kind in SINGLETON_KINDS:
            fp = self.chapter_dir / f"{s_kind}.json"
            if fp.is_file():
                try:
                    doc = json.loads(fp.read_text(encoding="utf-8"))
                    entries.append(f"{s_kind}.json:{doc.get('version', 0)}:{doc.get('updated_at', '')}")
                except Exception:
                    entries.append(f"{s_kind}.json:err")
        for c_kind in COLLECTION_KINDS:
            subdir = self.chapter_dir / c_kind
            if subdir.is_dir():
                for fp in sorted(subdir.glob("*.json")):
                    if fp.name.startswith(".tmp."):
                        continue
                    try:
                        doc = json.loads(fp.read_text(encoding="utf-8"))
                        entries.append(f"{c_kind}/{fp.name}:{doc.get('version', 0)}:{doc.get('updated_at', '')}")
                    except Exception:
                        entries.append(f"{c_kind}/{fp.name}:err")
        if self.continuity_path.is_file():
            try:
                cdoc = json.loads(self.continuity_path.read_text(encoding="utf-8"))
                entries.append(f"continuity:{cdoc.get('version', 0)}:{cdoc.get('updated_at', '')}")
            except Exception:
                entries.append("continuity:err")
        raw = "\n".join(entries).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:24]

    def list_inventory(self, *, kind: Optional[str] = None) -> Dict[str, Any]:
        """Builds complete schema-typed inventory of IDs, kinds, and monotonic versions."""
        if kind is not None and str(kind).strip():
            raw_k = str(kind).strip()
            if _has_unsafe_path_chars(raw_k):
                raise DirectorToolError("WORKSPACE_SCOPE_VIOLATION", f"Invalid kind '{raw_k}'.", status_code=403)
            norm_k = raw_k.lower()
            if norm_k not in VALID_CONTEXT_KINDS:
                raise DirectorToolError(
                    "INVALID_CONTEXT_KIND",
                    f"Unknown context kind '{kind}'. Expected one of {VALID_CONTEXT_KINDS}.",
                    status_code=400,
                )
            kinds_to_list: Tuple[str, ...] = (norm_k,)
        else:
            kinds_to_list = VALID_CONTEXT_KINDS

        inventory: Dict[str, Any] = {}
        for k in kinds_to_list:
            if k in SINGLETON_KINDS:
                fp = self.chapter_dir / f"{k}.json"
                doc = self._read_json_file(fp, [self.chapter_dir])
                if doc is None:
                    inventory[k] = []
                else:
                    entry: Dict[str, Any] = {
                        "id": self.chapter_id if k == "chapter" else k,
                        "version": int(doc.get("version") or 0),
                        "updated_at": doc.get("updated_at"),
                    }
                    if k == "entities":
                        entry["counts"] = {
                            "subjects": len(doc.get("subjects") or {}),
                            "settings": len(doc.get("settings") or {}),
                            "assets": len(doc.get("assets") or {}),
                        }
                    elif k == "messages":
                        msgs = doc.get("messages") or []
                        entry["total"] = len(msgs)
                        entry["open_needs_reply"] = sum(
                            1 for m in msgs if isinstance(m, Mapping) and m.get("needs_reply") and m.get("status") == "open"
                        )
                    inventory[k] = [entry]
            elif k in COLLECTION_KINDS:
                items = []
                for rid, doc in self._iter_collection_docs(k):
                    items.append(
                        {
                            "id": rid,
                            "version": int(doc.get("version") or 0),
                            "updated_at": doc.get("updated_at"),
                        }
                    )
                inventory[k] = items
            elif k == "sequences":
                seqs = self.compute_sequences()
                inventory[k] = [
                    {
                        "id": seq_id,
                        "scene_ids": list(info["scene_ids"]),
                        "beat_count": len(info["beat_ids"]),
                        "shot_count": len(info["shot_ids"]),
                    }
                    for seq_id, info in sorted(seqs.items())
                ]
            elif k == "prior_chapters":
                prior = self.list_prior_chapters()
                cont = self.load_channel_continuity()
                items_p = [
                    {
                        "id": "continuity",
                        "version": int(cont.get("version") or 0),
                        "completed_chapters": len(cont.get("completed_chapters") or ()),
                        "entity_count": len(cont.get("entities") or {}),
                    }
                ]
                for p in prior:
                    items_p.append(
                        {
                            "id": p["chapter_id"],
                            "version": p["version"],
                            "episode_title": p["episode_title"],
                            "status": p["status"],
                        }
                    )
                inventory[k] = items_p

        return {
            "channel_id": self.channel_id,
            "chapter_id": self.chapter_id,
            "workspace_version_stamp": self.compute_workspace_version_stamp(),
            "inventory": inventory,
        }


def _record_stall_check(
    workspace: ChapterWorkspace,
    *,
    tool: str,
    op: str,
    args_payload: Mapping[str, Any],
    worker_id: Optional[str],
    turn_id: Optional[str],
) -> Optional[str]:
    """
    Tracks normalized `(tool, op, args_hash)` + `workspace_version_stamp` in `stall_state.json`
    under `(worker_id, turn_id)`:
      - count == 1 -> None
      - count == 2 -> returns deduplication_notice string
      - count >= 3 -> raises `DirectorToolError("WORKER_TOOL_LOOP_STALL", status_code=422)`
    """
    if not worker_id and not turn_id:
        return None
    w_key = f"{str(worker_id or 'worker').strip()}::{str(turn_id or 'default').strip()}"
    canonical_args = json.dumps(args_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    args_hash = hashlib.sha256(canonical_args.encode("utf-8")).hexdigest()[:24]
    state_digest = workspace.compute_workspace_version_stamp()
    call_sig = f"{tool}|{op}|{args_hash}"

    with _CrossRuntimeDirLock(workspace.write_lock_dir):
        stall_doc = workspace._read_json_file(workspace.stall_state_path, [workspace.chapter_dir]) or {
            "schema_version": SCHEMA_VERSION,
            "trackers": {},
        }
        trackers = stall_doc.get("trackers")
        if not isinstance(trackers, dict):
            trackers = {}
            stall_doc["trackers"] = trackers

        prev = trackers.get(w_key) if isinstance(trackers.get(w_key), dict) else None
        if prev and prev.get("call_sig") == call_sig and prev.get("state_digest") == state_digest:
            streak = int(prev.get("streak") or 1) + 1
        else:
            streak = 1

        trackers[w_key] = {
            "call_sig": call_sig,
            "tool": tool,
            "op": op,
            "args_hash": args_hash,
            "state_digest": state_digest,
            "streak": streak,
            "updated_at": _utc_now_iso(),
        }
        stall_doc["updated_at"] = _utc_now_iso()
        atomic_write_json_0600(workspace.stall_state_path, stall_doc)

    if streak >= STALL_ABORT_THRESHOLD:
        raise DirectorToolError(
            "WORKER_TOOL_LOOP_STALL",
            (
                f"Worker '{w_key}' repeated identical unchanged {tool}({op}) call "
                f"{streak} consecutive times (threshold={STALL_ABORT_THRESHOLD}); aborting wedged turn."
            ),
            status_code=422,
            details={
                "worker_id": worker_id,
                "turn_id": turn_id,
                "tool": tool,
                "op": op,
                "args_hash": args_hash,
                "state_digest": state_digest,
                "streak": streak,
            },
        )
    if streak == 2:
        return (
            f"Deduplication notice: identical {tool}({op}) query repeated with unchanged workspace state; "
            "proceed using the returned record rather than re-querying (a 3rd consecutive repeat aborts with WORKER_TOOL_LOOP_STALL)."
        )
    return None


def _flatten_searchable_fields(obj: Any, prefix: str = "") -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    if isinstance(obj, str):
        if obj.strip():
            pairs.append((prefix or "value", obj))
    elif isinstance(obj, Mapping):
        for k, v in obj.items():
            sub_prefix = f"{prefix}.{k}" if prefix else str(k)
            pairs.extend(_flatten_searchable_fields(v, sub_prefix))
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            sub_prefix = f"{prefix}[{idx}]"
            pairs.extend(_flatten_searchable_fields(item, sub_prefix))
    return pairs


def _score_record_for_query(doc: Mapping[str, Any], query_lower: str, tokens: Sequence[str]) -> Tuple[float, List[str], str]:
    score = 0.0
    matched_fields: List[str] = []
    best_excerpt = ""
    for field_path, text in _flatten_searchable_fields(doc):
        low = text.lower()
        field_hits = 0
        if query_lower and query_lower in low:
            score += 5.0
            field_hits += 1
        for tok in tokens:
            if tok in low:
                score += 1.0
                field_hits += 1
        if field_hits > 0:
            if len(matched_fields) < 8 and field_path not in matched_fields:
                matched_fields.append(field_path)
            if not best_excerpt:
                snippet = " ".join(text.split())
                best_excerpt = snippet[:220]
    return score, matched_fields, best_excerpt


def films_context(
    workspace: ChapterWorkspace,
    *,
    op: str,
    kind: Optional[str] = None,
    record_id: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
    worker_id: Optional[str] = None,
    turn_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Strictly read-only Production Room workspace tool (`list`, `search`, `get`).
    Returns complete schema-typed JSON records with zero raw byte-slicing and enforces
    3-consecutive-call `WORKER_TOOL_LOOP_STALL` protection.
    """
    norm_op = str(op or "").strip().lower()
    if norm_op not in ("list", "search", "get"):
        raise DirectorToolError(
            "INVALID_CONTEXT_OP",
            f"Unsupported films_context operation '{op}'. Expected 'list', 'search', or 'get'.",
            status_code=400,
            details={"op": str(op or "")},
        )

    norm_kind: Optional[str] = None
    if kind is not None and str(kind).strip():
        raw_k = str(kind).strip()
        if _has_unsafe_path_chars(raw_k):
            raise DirectorToolError(
                "WORKSPACE_SCOPE_VIOLATION",
                f"Forbidden path characters in context kind '{raw_k[:80]}'.",
                status_code=403,
            )
        norm_kind = raw_k.lower()
        if norm_kind not in VALID_CONTEXT_KINDS:
            raise DirectorToolError(
                "INVALID_CONTEXT_KIND",
                f"Unknown context kind '{kind}'. Expected one of {VALID_CONTEXT_KINDS}.",
                status_code=400,
            )

    clean_limit = max(1, min(200, int(limit or 20)))
    clean_query = str(query or "").strip()
    clean_rec_id = str(record_id).strip() if record_id is not None and str(record_id).strip() else None

    dedup_notice = _record_stall_check(
        workspace,
        tool="films_context",
        op=norm_op,
        args_payload={
            "kind": norm_kind or "",
            "record_id": clean_rec_id or "",
            "query": clean_query.lower(),
            "limit": clean_limit,
        },
        worker_id=worker_id,
        turn_id=turn_id,
    )

    if norm_op == "list":
        result = {"ok": True, "op": "list", **workspace.list_inventory(kind=norm_kind)}
        if dedup_notice:
            result["deduplication_notice"] = dedup_notice
        return scrub_director_secrets(result, extra_secrets=workspace._extra_secrets)

    if norm_op == "get":
        if not norm_kind:
            raise DirectorToolError(
                "MISSING_CONTEXT_KIND",
                "films_context(op='get') requires 'kind'.",
                status_code=400,
            )
        record = workspace.read_record(norm_kind, clean_rec_id)
        result = {
            "ok": True,
            "op": "get",
            "kind": norm_kind,
            "id": clean_rec_id or (workspace.chapter_id if norm_kind == "chapter" else norm_kind),
            "version": int(record.get("version") or 0) if isinstance(record, Mapping) else 0,
            "record": record,
        }
        if dedup_notice:
            result["deduplication_notice"] = dedup_notice
        return scrub_director_secrets(result, extra_secrets=workspace._extra_secrets)

    # norm_op == "search"
    if not clean_query:
        raise DirectorToolError(
            "MISSING_SEARCH_QUERY",
            "films_context(op='search') requires a non-empty 'query'.",
            status_code=400,
        )
    query_lower = clean_query.lower()
    tokens = [t for t in re.findall(r"[a-z0-9_]+", query_lower) if t]
    search_kinds: Sequence[str] = (norm_kind,) if norm_kind else SEARCHABLE_KINDS

    candidates: List[Tuple[str, str, int, Dict[str, Any]]] = []
    for k in search_kinds:
        if k in SINGLETON_KINDS:
            fp = workspace.chapter_dir / f"{k}.json"
            doc = workspace._read_json_file(fp, [workspace.chapter_dir])
            if doc is not None:
                candidates.append((k, workspace.chapter_id if k == "chapter" else k, int(doc.get("version") or 0), doc))
        elif k in COLLECTION_KINDS:
            for rid, doc in workspace._iter_collection_docs(k):
                candidates.append((k, rid, int(doc.get("version") or 0), doc))
        elif k == "sequences":
            for seq_id, sdoc in sorted(workspace.compute_sequences().items()):
                candidates.append((k, seq_id, 0, sdoc))
        elif k == "prior_chapters":
            cont = workspace.load_channel_continuity()
            if int(cont.get("version") or 0) > 0 or cont.get("entities") or cont.get("completed_chapters"):
                candidates.append((k, "continuity", int(cont.get("version") or 0), cont))
            for p_info in workspace.list_prior_chapters():
                try:
                    pdoc = workspace.read_prior_chapter(p_info["chapter_id"])
                    candidates.append((k, p_info["chapter_id"], int(p_info.get("version") or 0), pdoc))
                except DirectorToolError:
                    continue

    hits: List[Dict[str, Any]] = []
    for k, rid, ver, doc in candidates:
        score, matched_fields, excerpt = _score_record_for_query(doc, query_lower, tokens)
        if score > 0.0:
            hits.append(
                {
                    "kind": k,
                    "id": rid,
                    "version": ver,
                    "score": round(score, 3),
                    "matched_fields": matched_fields,
                    "excerpt": excerpt,
                }
            )
    hits.sort(key=lambda h: (-h["score"], h["kind"], h["id"]))
    result = {
        "ok": True,
        "op": "search",
        "query": clean_query,
        "kind": norm_kind,
        "total_matches": len(hits),
        "results": hits[:clean_limit],
    }
    if dedup_notice:
        result["deduplication_notice"] = dedup_notice
    return scrub_director_secrets(result, extra_secrets=workspace._extra_secrets)


def films_message(
    workspace: ChapterWorkspace,
    *,
    from_role: str,
    to_role: str,
    body: str,
    needs_reply: bool = False,
    reply_to_message_id: Optional[str] = None,
    artifact_refs: Sequence[str] = (),
    servicing_message_id: Optional[str] = None,
    expected_version: Optional[int] = None,
    worker_id: Optional[str] = None,
    turn_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Persists a structured peer message into `messages.json` under OCC and enforces the
    Single-Hop Reply Invariant (`MESSAGE_RECURSION_BLOCKED` whenever `needs_reply=True`
    is emitted while servicing an incoming request or replying to a message).
    """
    _ = (worker_id, turn_id)
    norm_from = normalize_role_name(from_role)
    norm_to = normalize_role_name(to_role)
    raw_body = str(body or "").strip()
    if not raw_body:
        raise DirectorToolError(
            "EMPTY_MESSAGE_BODY",
            "films_message requires a non-empty 'body'.",
            status_code=400,
        )

    clean_reply_to = str(reply_to_message_id).strip() if reply_to_message_id is not None and str(reply_to_message_id).strip() else None
    clean_servicing = str(servicing_message_id).strip() if servicing_message_id is not None and str(servicing_message_id).strip() else None

    if clean_reply_to is not None:
        validate_scoped_identifier(clean_reply_to, kind="record_id")
    if clean_servicing is not None:
        validate_scoped_identifier(clean_servicing, kind="record_id")

    # Single-Hop Reply Invariant (FS-050 §3.2.4, EC-10)
    if bool(needs_reply) and (clean_servicing is not None or clean_reply_to is not None):
        raise DirectorToolError(
            "MESSAGE_RECURSION_BLOCKED",
            (
                "Single-Hop Reply Invariant violated: a worker servicing an incoming needs_reply=true "
                "message (or replying to a message) cannot emit another needs_reply=true request."
            ),
            status_code=409,
            details={
                "from_role": norm_from,
                "to_role": norm_to,
                "servicing_message_id": clean_servicing,
                "reply_to_message_id": clean_reply_to,
            },
        )

    clean_refs: List[str] = []
    for ref in artifact_refs or ():
        s_ref = str(ref or "").strip()
        if s_ref:
            clean_refs.append(str(scrub_director_secrets(s_ref, extra_secrets=workspace._extra_secrets)))

    scrubbed_body = str(scrub_director_secrets(raw_body, extra_secrets=workspace._extra_secrets))

    workspace.ensure_layout()
    target = workspace.chapter_dir / "messages.json"
    with _CrossRuntimeDirLock(workspace.write_lock_dir):
        existing = workspace._read_json_file(target, [workspace.chapter_dir])
        current_version = int(existing.get("version") or 0) if isinstance(existing, dict) else 0
        if expected_version is not None and current_version != int(expected_version):
            raise DirectorToolError(
                "WORKSPACE_VERSION_CONFLICT",
                (
                    f"Optimistic concurrency conflict writing messages.json: "
                    f"expected_version={int(expected_version)}, current_version={current_version}."
                ),
                status_code=409,
                details={
                    "artifact": "messages.json",
                    "expected_version": int(expected_version),
                    "current_version": current_version,
                },
            )

        messages: List[Dict[str, Any]] = (
            copy.deepcopy(list(existing.get("messages") or [])) if isinstance(existing, dict) else []
        )
        now = _utc_now_iso()
        seq_num = len(messages) + 1
        msg_id = f"msg_{seq_num:04d}_{secrets.token_hex(4)}"

        if clean_reply_to is not None:
            matched_parent: Optional[Dict[str, Any]] = None
            for m in messages:
                if isinstance(m, dict) and str(m.get("message_id") or "") == clean_reply_to:
                    matched_parent = m
                    break
            if matched_parent is None:
                raise DirectorToolError(
                    "RECORD_NOT_FOUND",
                    f"Cannot reply to unknown message_id '{clean_reply_to}'.",
                    status_code=404,
                    details={"reply_to_message_id": clean_reply_to},
                )
            matched_parent["status"] = "replied"
            matched_parent["replied_at"] = now
            matched_parent["replied_by_message_id"] = msg_id

        new_msg: Dict[str, Any] = {
            "message_id": msg_id,
            "from_role": norm_from,
            "to_role": norm_to,
            "needs_reply": bool(needs_reply),
            "reply_to_message_id": clean_reply_to,
            "artifact_refs": clean_refs,
            "body": scrubbed_body,
            "created_at": now,
            "status": "open" if bool(needs_reply) else "acknowledged",
        }
        messages.append(new_msg)

        new_version = current_version + 1
        messages_doc: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "version": new_version,
            "messages": messages,
            "updated_at": now,
        }
        atomic_write_json_0600(target, messages_doc)

    if workspace.gcs_mirror is not None:
        workspace.gcs_mirror.enqueue_mirror("messages.json", messages_doc)

    return {
        "ok": True,
        "message": copy.deepcopy(new_msg),
        "messages_version": new_version,
    }


def list_messages(
    workspace: ChapterWorkspace,
    *,
    to_role: Optional[str] = None,
    from_role: Optional[str] = None,
    status: Optional[str] = None,
    needs_reply: Optional[bool] = None,
) -> Dict[str, Any]:
    """Lists persisted messages in `messages.json` with optional filters."""
    target = workspace.chapter_dir / "messages.json"
    doc = workspace._read_json_file(target, [workspace.chapter_dir]) or {"version": 0, "messages": []}
    norm_to = normalize_role_name(to_role) if to_role is not None and str(to_role).strip() else None
    norm_from = normalize_role_name(from_role) if from_role is not None and str(from_role).strip() else None
    norm_status = str(status).strip().lower() if status is not None and str(status).strip() else None
    if norm_status is not None and norm_status not in VALID_MESSAGE_STATUSES:
        raise DirectorToolError(
            "INVALID_MESSAGE_STATUS",
            f"Unsupported message status '{status}'. Expected one of {VALID_MESSAGE_STATUSES}.",
            status_code=400,
        )

    matched: List[Dict[str, Any]] = []
    for m in doc.get("messages") or ():
        if not isinstance(m, Mapping):
            continue
        if norm_to is not None and m.get("to_role") != norm_to:
            continue
        if norm_from is not None and m.get("from_role") != norm_from:
            continue
        if norm_status is not None and m.get("status") != norm_status:
            continue
        if needs_reply is not None and bool(m.get("needs_reply")) != bool(needs_reply):
            continue
        matched.append(copy.deepcopy(dict(m)))

    return {
        "ok": True,
        "messages_version": int(doc.get("version") or 0),
        "count": len(matched),
        "messages": matched,
    }


def _parse_flag_args(tokens: Sequence[str]) -> Tuple[List[str], Dict[str, List[str]], set[str]]:
    """Lightweight zero-argparse flag parser (faster cold start than `argparse` for <= 50 ms budget)."""
    positionals: List[str] = []
    values: Dict[str, List[str]] = {}
    flags: set[str] = set()
    bool_flags = {"--needs-reply", "--help", "-h"}

    idx = 0
    n = len(tokens)
    while idx < n:
        tok = tokens[idx]
        if tok == "--":
            positionals.extend(tokens[idx + 1 :])
            break
        if tok.startswith("--"):
            if "=" in tok:
                k, v = tok.split("=", 1)
                values.setdefault(k, []).append(v)
                idx += 1
            elif tok in bool_flags:
                flags.add(tok)
                idx += 1
            elif idx + 1 < n:
                values.setdefault(tok, []).append(tokens[idx + 1])
                idx += 2
            else:
                flags.add(tok)
                idx += 1
        elif tok == "-h":
            flags.add("-h")
            idx += 1
        else:
            positionals.append(tok)
            idx += 1
    return positionals, values, flags


def _first_val(values: Mapping[str, List[str]], *keys: str, default: Optional[str] = None) -> Optional[str]:
    for k in keys:
        arr = values.get(k)
        if arr:
            return arr[-1]
    return default


def run_director_tool_cli(
    argv: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """
    Pure-stdlib CLI entrypoint invoked directly by `platodoom/cli.py` fast-path for:
      - `platodoom films context list|search|get ...`
      - `platodoom films message [send|list] ...`
    Emits scrubbed JSON to stdout and returns 0 on success or 1 on error.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    extra_secrets = _collect_env_secrets(eff_env)

    def _emit(payload: Mapping[str, Any], exit_code: int) -> int:
        clean = scrub_director_secrets(dict(payload), extra_secrets=extra_secrets)
        sys.stdout.write(json.dumps(clean, ensure_ascii=False) + "\n")
        sys.stdout.flush()
        return exit_code

    try:
        tokens = list(argv or ())
        if not tokens:
            raise DirectorToolError(
                "INVALID_CLI_USAGE",
                "Expected subcommand 'context' or 'message'.",
                status_code=400,
            )

        tool_name = str(tokens[0]).strip().lower()
        rest = tokens[1:]
        positionals, values, flags = _parse_flag_args(rest)

        if "--help" in flags or "-h" in flags:
            return _emit(
                {
                    "ok": True,
                    "usage": [
                        "platodoom films context list [--kind <k>] [--channel <cid>] [--chapter <chap>]",
                        "platodoom films context search --query <q> [--kind <k>] [--limit <n>] [--channel <cid>] [--chapter <chap>]",
                        "platodoom films context get --kind <k> [--id <id>] [--channel <cid>] [--chapter <chap>]",
                        "platodoom films message send --from <role> --to <role> --body <text> [--needs-reply] [--reply-to <msg_id>] [--artifact-ref <id> ...]",
                        "platodoom films message list [--to <role>] [--from <role>] [--status open|replied|acknowledged]",
                    ],
                },
                0,
            )

        channel_id = _first_val(values, "--channel", "--channel-id") or eff_env.get("PLATODOOM_DIRECTOR_CHANNEL_ID")
        chapter_id = _first_val(values, "--chapter", "--chapter-id") or eff_env.get("PLATODOOM_DIRECTOR_CHAPTER_ID")
        if not channel_id or not chapter_id:
            raise DirectorToolError(
                "MISSING_WORKSPACE_SCOPE",
                "Both --channel (or PLATODOOM_DIRECTOR_CHANNEL_ID) and --chapter (or PLATODOOM_DIRECTOR_CHAPTER_ID) are required.",
                status_code=400,
            )

        worker_id = _first_val(values, "--worker-id") or eff_env.get("PLATODOOM_DIRECTOR_WORKER_ID") or None
        turn_id = _first_val(values, "--turn-id") or eff_env.get("PLATODOOM_DIRECTOR_TURN_ID") or None

        ws = ChapterWorkspace(
            channel_id,
            chapter_id,
            env=eff_env,
            extra_secrets=extra_secrets,
            create_dirs=(tool_name == "message" and (not positionals or positionals[0].lower() != "list")),
        )

        if tool_name == "context":
            op = positionals[0].lower() if positionals else (_first_val(values, "--op") or "")
            kind = _first_val(values, "--kind")
            rec_id = _first_val(values, "--id", "--record-id")
            query_str = _first_val(values, "--query", "--q")
            limit_raw = _first_val(values, "--limit")
            limit_int = int(limit_raw) if limit_raw is not None and str(limit_raw).strip() else 20
            out = films_context(
                ws,
                op=op,
                kind=kind,
                record_id=rec_id,
                query=query_str,
                limit=limit_int,
                worker_id=worker_id,
                turn_id=turn_id,
            )
            return _emit(out, 0)

        if tool_name == "message":
            sub_op = positionals[0].lower() if positionals else "send"
            if sub_op == "list":
                to_r = _first_val(values, "--to", "--to-role")
                from_r = _first_val(values, "--from", "--from-role")
                st = _first_val(values, "--status")
                out = list_messages(ws, to_role=to_r, from_role=from_r, status=st)
                return _emit(out, 0)
            if sub_op != "send":
                raise DirectorToolError(
                    "INVALID_MESSAGE_OP",
                    f"Unsupported films message action '{sub_op}'. Expected 'send' or 'list'.",
                    status_code=400,
                )

            from_role = _first_val(values, "--from", "--from-role") or eff_env.get("PLATODOOM_DIRECTOR_ROLE") or ""
            to_role = _first_val(values, "--to", "--to-role") or ""
            body = _first_val(values, "--body", "--message") or ""
            needs_reply = "--needs-reply" in flags or str(_first_val(values, "--needs-reply") or "").lower() in ("1", "true", "yes")
            reply_to = _first_val(values, "--reply-to", "--reply-to-message-id")
            servicing = _first_val(values, "--servicing-message-id") or eff_env.get("PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID")
            exp_ver_raw = _first_val(values, "--expected-version")
            exp_ver = int(exp_ver_raw) if exp_ver_raw is not None and str(exp_ver_raw).strip() else None
            art_refs: List[str] = []
            for raw_ref in values.get("--artifact-ref", []) + values.get("--artifact-refs", []):
                for piece in str(raw_ref).split(","):
                    if piece.strip():
                        art_refs.append(piece.strip())

            out = films_message(
                ws,
                from_role=from_role,
                to_role=to_role,
                body=body,
                needs_reply=needs_reply,
                reply_to_message_id=reply_to,
                artifact_refs=art_refs,
                servicing_message_id=servicing,
                expected_version=exp_ver,
                worker_id=worker_id,
                turn_id=turn_id,
            )
            return _emit(out, 0)

        raise DirectorToolError(
            "INVALID_CLI_USAGE",
            f"Unsupported director tool '{tool_name}'. Expected 'context' or 'message'.",
            status_code=400,
        )
    except DirectorToolError as exc:
        return _emit(exc.to_dict(), 1)
    except ValueError as exc:
        return _emit(
            DirectorToolError("INVALID_ARGUMENT", str(exc), status_code=400, extra_secrets=extra_secrets).to_dict(),
            1,
        )
    except Exception as exc:
        return _emit(
            DirectorToolError("DIRECTOR_TOOL_INTERNAL_ERROR", str(exc), status_code=500, extra_secrets=extra_secrets).to_dict(),
            1,
        )
