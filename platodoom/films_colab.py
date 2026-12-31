"""
Google Colab Notebook Staging & Automated Execution for PLATODOOM // FILMS (GCS-Backed).

Bridges the `platodoom films` localhost Studio UI with the tracked, single-purpose
MiniMax-H3 Direct Studio Colab notebooks WITHOUT mutating tracked `.ipynb` files:
  - 100% of references, manifests, renders, posters, and feeds live on the GCS Single Source
    of Truth (`gs://<bucket>/`) with ZERO Google Drive mounts or Drive media storage.
  - `open_tab` uploads ONLY the lightweight (~116 KiB) parameter-stamped `.ipynb` launcher
    shell to Google Drive (`PLATODOOM_COLAB_LAUNCHERS/`, `application/vnd.google.colaboratory`)
    so clicking **Open in Colab ↗** lands directly in the pre-populated notebook
    (`https://colab.research.google.com/drive/<file_id>`), ready for `Runtime -> Run all`.

  Ref2VA Episode Channels:
  - `turbo_8step`      -> `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (default)
  - `base_20step`      -> `notebooks/MiniMax_H3_Episode_Engine.ipynb` (20-step stock base, `simple`, zero LoRA)
  - `base_30step`      -> `notebooks/MiniMax_H3_Episode_Engine.ipynb` (30-step stock base, zero LoRA)
  - `realism_30step`   -> `notebooks/MiniMax_H3_Episode_Engine.ipynb` (non-talking realism only)

  Character Swap (Video-to-Video) Channels:
  - `swap_turbo_8step` -> `notebooks/MiniMax_H3_Character_Swap.ipynb`
  - `swap_hero_30step` -> `notebooks/MiniMax_H3_Character_Swap.ipynb`

Supports both operator launch modes:
  1. `open_tab`: publishes/verifies `episode.json` or `swap_job.json` in GCS, stamps
     `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`/`JOB_ID` `@param` fields
     in memory, writes a `0o600` local `.ipynb` + GCS backup copy, syncs the `.ipynb`
     launcher shell to Google Drive, and returns the real
     `https://colab.research.google.com/drive/<file_id>` URL + 1-click download URL
     (failing fast with `DRIVE_AUTH_REQUIRED` if Drive write permission is missing/expired —
     never opening a blank `#create=true` notebook).
  2. `autorun`: stages the notebook (zero Drive API calls), launches an isolated Chromium/Brave
     Selenium session, uploads the stamped local `.ipynb` directly into Google Colab, triggers
     `Run All`, auto-confirms only Colab trust warnings (`Run anyway`), and streams live cell
     progress back to Studio.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import errno
import fcntl
import inspect
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.channels import (
    CHANNEL_KIND_CHARACTER_SWAP,
    CHANNEL_KIND_REF2VA,
    ChannelGCSStore,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_RENDER_PROFILE_ID,
    REF_IMAGE_MAX_EDGE_PX,
    assert_pure_native_video_audio,
    build_expected_summary_task_tags,
    compute_visual_slot_layout,
    get_channel_kind,
    get_sticky_render_profile,
    resolve_aspect_ratio_dimensions,
    resolve_render_profile,
    validate_channel_id,
    validate_episode_manifest,
)
from platodoom.visual_styles import validate_ref_image_max_edge_px
from platodoom.character_swap import (
    CHARACTER_SWAP_BACKING_NOTEBOOK,
    CHARACTER_SWAP_NOTEBOOK_NAME,
    resolve_character_swap_profile,
)
from platodoom.films import FilmsError, FilmsValidationError

DEFAULT_GCS_PROJECT_ID: str = "986841091516"
DRIVE_COLAB_LAUNCHERS_FOLDER_NAME: str = "PLATODOOM_COLAB_LAUNCHERS"
DRIVE_NOTEBOOK_MIME_TYPE: str = "application/vnd.google.colaboratory"
DRIVE_API_BASE: str = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_API_BASE: str = "https://www.googleapis.com/upload/drive/v3"
GOOGLE_OAUTH_TOKEN_URI: str = "https://oauth2.googleapis.com/token"
DRIVE_WRITE_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/drive.file",
        "https://www.googleapis.com/auth/drive",
    }
)

DIRECT_STUDIO_ACTIVE_PATH: str = "direct_studio/session/active.json"
DIRECT_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")


def parse_direct_studio_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]:
    """
    Extracts the structured JSON payload from `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:<json>`
    emitted by a Direct Studio Notebook immediately before `runtime.unassign()`.
    """
    if not combined_output:
        return None
    matches = DIRECT_STUDIO_RECEIPT_SENTINEL_RE.findall(combined_output)
    for raw_json in reversed(matches):
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def _acquire_films_gpu_lock(
    *,
    owner_entrypoint: str,
    notebook_name: str,
    launch_mode: str,
    phase: str,
    channel_id: Optional[str] = None,
    target_id: Optional[str] = None,
    session_id: Optional[str] = None,
    remote_state_ref: Optional[str] = None,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
    ignore_vllm_endpoint_url: Optional[str] = None,
    adopt_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    select_target_fn: Optional[Callable[[Optional[Dict[str, Any]]], Optional[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """
    Acquires the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`platodoom.leases`),
    translating `ColabGPUBusyError` into HTTP 409 `FilmsError("COLAB_GPU_BUSY")`.
    """
    from platodoom.leases import ColabGPUBusyError, acquire_colab_gpu_lock

    try:
        return acquire_colab_gpu_lock(
            owner_entrypoint=owner_entrypoint,
            notebook_name=notebook_name,
            launch_mode=launch_mode,
            phase=phase,
            channel_id=channel_id,
            target_id=target_id,
            session_id=session_id,
            remote_state_ref=remote_state_ref,
            gcs=gcs,
            env=env,
            config=config,
            ignore_local_lock_paths=ignore_local_lock_paths,
            ignore_vllm_endpoint_url=ignore_vllm_endpoint_url,
            adopt_session_id=adopt_session_id,
            health_probe_fn=health_probe_fn,
            select_target_fn=select_target_fn,
        )
    except ColabGPUBusyError as exc:
        raise FilmsError(
            "COLAB_GPU_BUSY",
            exc.message,
            status_code=409,
            details=exc.details,
        ) from exc


def _release_films_gpu_lock(
    session_id: Optional[str],
    *,
    pre_boot_abort: bool = False,
    terminal_verified: bool = False,
    reason: str = "",
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
) -> Optional[Dict[str, Any]]:
    if not session_id:
        return None
    from platodoom.leases import release_colab_gpu_lock

    try:
        return release_colab_gpu_lock(
            str(session_id),
            pre_boot_abort=pre_boot_abort,
            terminal_verified=terminal_verified,
            reason=reason,
            gcs=gcs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
            ignore_local_lock_paths=ignore_local_lock_paths,
        )
    except Exception:
        return None


def _heartbeat_films_gpu_lock(
    session_id: Optional[str],
    *,
    remote_state_ref: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> None:
    if not session_id:
        return
    from platodoom.leases import heartbeat_colab_gpu_lock

    try:
        heartbeat_colab_gpu_lock(str(session_id), remote_state_ref=remote_state_ref, env=env)
    except Exception:
        pass
DRIVE_TOKEN_REFRESH_MARGIN_SECONDS: float = 60.0

_DRIVE_FOLDER_LOCK = threading.Lock()
_DRIVE_FOLDER_CACHE: Dict[Tuple[str, str, str, str], str] = {}
_DRIVE_AUTH_FAILURE_LOCK = threading.Lock()
_DRIVE_AUTH_FAILURE_CACHE: Dict[Tuple[str, int], str] = {}

# ---------------------------------------------------------------------------
# JavaScript helpers for Colab cell hydration & trust dialog auto-click
# (Zero Google Drive mount dialogs — GCS headless I/O only)
# ---------------------------------------------------------------------------
COLAB_CELL_COUNT_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
const cells = nb && typeof nb.getCells === "function" ? nb.getCells() : [];
const codeCells = cells.filter(c => c.getType && c.getType() === "code");
return {
    hasNotebook: Boolean(nb),
    totalCells: cells.length,
    codeCells: codeCells.length,
    url: String(window.location.href || ""),
    title: String(document.title || "")
};
"""

COLAB_AUTO_CONFIRM_DIALOGS_JS = """
function findAndClickButton(rootNode, maxDepth = 10, depth = 0) {
    if (!rootNode || depth > maxDepth) return null;
    try {
        const candidates = rootNode.querySelectorAll
            ? Array.from(rootNode.querySelectorAll("button, mwc-button, md-text-button, md-filled-button, paper-button, [role='button']"))
            : [];
        for (const el of candidates) {
            const txt = String(el.innerText || el.textContent || el.getAttribute("aria-label") || "").trim().toLowerCase();
            if (txt === "run anyway" || txt === "ok" || txt === "grant access") {
                if (txt === "ok") {
                    const host = el.closest && el.closest("colab-dialog, mwc-dialog, md-dialog, [role='dialog']");
                    const hostTxt = String((host && (host.innerText || host.textContent)) || "").toLowerCase();
                    if (!/not authored by google|warning|permit this notebook/i.test(hostTxt)) {
                        continue;
                    }
                } else if (txt === "grant access") {
                    const host = el.closest && el.closest("colab-dialog, mwc-dialog, md-dialog, [role='dialog']");
                    const hostTxt = String((host && (host.innerText || host.textContent)) || "").toLowerCase();
                    if (hostTxt && !/secret|platodoom_gcs|hf_token|access/i.test(hostTxt)) {
                        continue;
                    }
                }
                el.click();
                return txt;
            }
        }
        const allNodes = rootNode.querySelectorAll ? Array.from(rootNode.querySelectorAll("*")) : [];
        for (const node of allNodes) {
            if (node && node.shadowRoot) {
                const hit = findAndClickButton(node.shadowRoot, maxDepth, depth + 1);
                if (hit) return hit;
            }
        }
    } catch (e) {}
    return null;
}
return findAndClickButton(document, 10);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_platodoom_home(env: Optional[Mapping[str, str]] = None) -> Path:
    eff = env if env is not None else os.environ
    raw = str(eff.get("PLATODOOM_HOME") or "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.cwd() / ".platodoom").resolve()


def _resolve_home_dir_for_colab(env: Optional[Mapping[str, str]] = None) -> Path:
    eff = env if env is not None else os.environ
    raw = str(eff.get("HOME") or "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return Path.home().resolve()


def _expand_user_path_for_colab(raw_path: str, env: Optional[Mapping[str, str]] = None) -> Path:
    raw = str(raw_path or "").strip()
    if raw.startswith("~/"):
        return (_resolve_home_dir_for_colab(env) / raw[2:]).resolve()
    return Path(raw).expanduser().resolve()


def _parse_token_scopes(record: Mapping[str, Any]) -> set[str]:
    scopes: set[str] = set()
    raw_list = record.get("scopes")
    if isinstance(raw_list, (list, tuple, set)):
        for item in raw_list:
            s = str(item or "").strip()
            if s:
                scopes.add(s)
    raw_str = record.get("scope")
    if isinstance(raw_str, str) and raw_str.strip():
        for part in raw_str.strip().split():
            if part:
                scopes.add(part)
    return scopes


def _has_drive_write_scope(record: Mapping[str, Any]) -> bool:
    return bool(_parse_token_scopes(record) & DRIVE_WRITE_SCOPES)


def _parse_token_expiry_epoch(record: Mapping[str, Any]) -> float:
    raw_num = record.get("expires_at")
    if raw_num is not None:
        try:
            return float(raw_num)
        except (TypeError, ValueError):
            pass
    raw_iso = str(record.get("expiry") or "").strip()
    if raw_iso:
        try:
            iso = raw_iso[:-1] + "+00:00" if raw_iso.endswith("Z") else raw_iso
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except Exception:
            pass
    return 0.0


def _atomic_write_json_0600_colab(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.parent / f".{path.name}.{secrets.token_hex(6)}.tmp"
    encoded = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    try:
        tmp_path.write_text(encoded, encoding="utf-8")
        try:
            os.chmod(str(tmp_path), 0o600)
        except OSError:
            pass
        os.replace(str(tmp_path), str(path))
        try:
            os.chmod(str(path), 0o600)
        except OSError:
            pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _load_local_platodoom_config(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    home = _resolve_platodoom_home(env)
    cfg_path = home / "config.json"
    if cfg_path.is_file():
        try:
            disk_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(disk_cfg, dict):
                merged.update(disk_cfg)
        except Exception:
            pass
    if isinstance(config, Mapping):
        for k, v in config.items():
            if isinstance(v, Mapping) and isinstance(merged.get(k), dict):
                combined = dict(merged[k])
                combined.update(v)
                merged[k] = combined
            else:
                merged[k] = copy.deepcopy(v)
    return merged


def _collect_drive_token_candidates(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> list[Tuple[str, Path]]:
    """
    Returns ordered `(source_label, token_path)` candidates for Google Drive notebook-shell sync.
    Respects `env` isolation: when a custom `env` omits `HOME` (e.g. isolated unit tests),
    the host's default `~/.mcp-colab/token.json` is not implicitly consulted unless explicitly
    configured inside `config` or `<PLATODOOM_HOME>/config.json`.
    """
    eff = env if env is not None else os.environ
    plato_home = _resolve_platodoom_home(eff)
    cfg = _load_local_platodoom_config(config=config, env=eff)
    auth_cfg = cfg.get("auth") if isinstance(cfg.get("auth"), Mapping) else {}

    raw_candidates: list[Tuple[str, Path]] = []
    env_tok = str(eff.get("PLATODOOM_COLAB_DRIVE_TOKEN_PATH") or "").strip()
    if env_tok:
        raw_candidates.append(("env_token", _expand_user_path_for_colab(env_tok, eff)))

    raw_candidates.append(("films_oauth", (plato_home / "films_google_token.json").resolve()))

    cfg_tok_raw = str(auth_cfg.get("google_token_path") or "").strip()
    if cfg_tok_raw:
        raw_candidates.append(("config_google_token", _expand_user_path_for_colab(cfg_tok_raw, eff)))
    elif env is None or bool(str(eff.get("HOME") or "").strip()):
        raw_candidates.append(("mcp_colab_token", (_resolve_home_dir_for_colab(eff) / ".mcp-colab" / "token.json").resolve()))

    deduped: list[Tuple[str, Path]] = []
    seen: set[str] = set()
    for label, p in raw_candidates:
        key = str(p)
        if key in seen:
            continue
        seen.add(key)
        deduped.append((label, p))
    return deduped


def _resolve_oauth_client_for_token(
    token_record: Mapping[str, Any],
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[str, str, str]:
    """Resolves `(client_id, client_secret, token_uri)` for refreshing a Drive OAuth token."""
    eff = env if env is not None else os.environ
    client_id = str(token_record.get("client_id") or token_record.get("oauth_client_id") or "").strip()
    client_secret = str(token_record.get("client_secret") or "").strip()
    token_uri = str(token_record.get("token_uri") or GOOGLE_OAUTH_TOKEN_URI).strip() or GOOGLE_OAUTH_TOKEN_URI
    if client_id and client_secret:
        return client_id, client_secret, token_uri

    # Check FilmsAuthManager 4-tier OAuth client config (env -> config.films -> ~/.mcp-colab/credentials.json)
    try:
        from platodoom.films import FilmsAuthManager

        mgr = FilmsAuthManager(
            config=dict(config) if isinstance(config, Mapping) else None,
            env=dict(eff) if env is not None else None,
        )
        resolved = mgr.resolve_oauth_client_config()
        if resolved.get("configured"):
            client_id = client_id or str(resolved.get("client_id") or "").strip()
            client_secret = client_secret or str(resolved.get("client_secret") or "").strip()
            if token_uri == GOOGLE_OAUTH_TOKEN_URI and resolved.get("token_uri"):
                token_uri = str(resolved["token_uri"]).strip()
    except Exception:
        pass

    return client_id, client_secret, token_uri


def _record_drive_token_failure(token_path: Path, message: str) -> None:
    try:
        mtime_ns = int(token_path.stat().st_mtime_ns)
    except OSError:
        mtime_ns = 0
    with _DRIVE_AUTH_FAILURE_LOCK:
        _DRIVE_AUTH_FAILURE_CACHE[(str(token_path), mtime_ns)] = str(message)


def _lookup_drive_token_failure(token_path: Path) -> Optional[str]:
    try:
        mtime_ns = int(token_path.stat().st_mtime_ns)
    except OSError:
        return None
    with _DRIVE_AUTH_FAILURE_LOCK:
        return _DRIVE_AUTH_FAILURE_CACHE.get((str(token_path), mtime_ns))


def _clear_drive_token_failure(token_path: Path) -> None:
    prefix = str(token_path)
    with _DRIVE_AUTH_FAILURE_LOCK:
        for key in [k for k in _DRIVE_AUTH_FAILURE_CACHE if k[0] == prefix]:
            _DRIVE_AUTH_FAILURE_CACHE.pop(key, None)


def inspect_colab_drive_auth_status(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Fast, zero-network inspection of whether a write-capable Google Drive OAuth token
    (`drive.file` or `drive`) is available for 1-click Colab notebook-shell sync.
    """
    eff = env if env is not None else os.environ
    oauth_client_configured = False
    try:
        from platodoom.films import FilmsAuthManager

        mgr = FilmsAuthManager(
            config=dict(config) if isinstance(config, Mapping) else None,
            env=dict(eff) if env is not None else None,
        )
        oauth_client_configured = bool(mgr.resolve_oauth_client_config().get("configured"))
    except Exception:
        oauth_client_configured = False

    candidates = _collect_drive_token_candidates(config=config, env=env)
    reasons: list[str] = []
    now = time.time()

    for source_label, tok_path in candidates:
        if not tok_path.is_file():
            continue
        try:
            raw = json.loads(tok_path.read_text(encoding="utf-8"))
        except Exception:
            reasons.append(f"{tok_path.name}: unreadable JSON")
            continue
        if not isinstance(raw, dict):
            continue

        cached_err = _lookup_drive_token_failure(tok_path)
        if cached_err:
            reasons.append(f"{tok_path.name}: {cached_err}")
            continue

        if not _has_drive_write_scope(raw):
            found_scopes = ", ".join(sorted(_parse_token_scopes(raw))) or "none"
            reasons.append(f"{tok_path.name}: read-only scope ({found_scopes}); needs drive.file")
            continue

        access_tok = str(raw.get("access_token") or raw.get("token") or "").strip()
        refresh_tok = str(raw.get("refresh_token") or "").strip()
        exp_epoch = _parse_token_expiry_epoch(raw)
        is_fresh = bool(access_tok) and exp_epoch > (now + DRIVE_TOKEN_REFRESH_MARGIN_SECONDS)

        if not is_fresh and not refresh_tok:
            reasons.append(f"{tok_path.name}: expired without refresh_token")
            continue

        account = str(raw.get("user_email") or raw.get("account") or "").strip()
        return {
            "ready": True,
            "source": source_label,
            "token_path": str(tok_path),
            "account": account or None,
            "scopes": sorted(_parse_token_scopes(raw)),
            "oauth_client_configured": oauth_client_configured,
            "reason": None,
        }

    reason_text = "; ".join(reasons) if reasons else "No Google Drive write token found"
    return {
        "ready": False,
        "source": None,
        "token_path": None,
        "account": None,
        "scopes": [],
        "oauth_client_configured": oauth_client_configured,
        "reason": reason_text,
    }


def _resolve_drive_write_access_token(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    http_opener: Optional[Callable[..., Any]] = None,
    force_refresh: bool = False,
) -> Tuple[str, str, Optional[str], Path, bool]:
    """
    Resolves a valid write-scoped (`drive.file` or `drive`) Google OAuth access token,
    refreshing proactively when expired and persisting refreshed tokens atomically (`0o600`).

    Returns `(access_token, source_label, account_email, token_path, was_refreshed)`.
    Fails fast with `FilmsError("DRIVE_AUTH_REQUIRED", ..., status_code=401)` if no valid
    write-scoped token can be obtained.
    """
    opener = http_opener or urllib.request.urlopen
    candidates = _collect_drive_token_candidates(config=config, env=env)
    reasons: list[str] = []
    now = time.time()

    for source_label, tok_path in candidates:
        if not tok_path.is_file():
            continue
        try:
            raw = json.loads(tok_path.read_text(encoding="utf-8"))
        except Exception as exc:
            reasons.append(f"{tok_path.name}: failed to read JSON ({exc})")
            continue
        if not isinstance(raw, dict):
            reasons.append(f"{tok_path.name}: invalid JSON object")
            continue

        if not _has_drive_write_scope(raw):
            found_scopes = ", ".join(sorted(_parse_token_scopes(raw))) or "none"
            reasons.append(
                f"{tok_path.name} only grants {found_scopes} (needs Google Drive drive.file write permission)"
            )
            continue

        access_tok = str(raw.get("access_token") or raw.get("token") or "").strip()
        refresh_tok = str(raw.get("refresh_token") or "").strip()
        exp_epoch = _parse_token_expiry_epoch(raw)
        account = str(raw.get("user_email") or raw.get("account") or "").strip() or None

        if not force_refresh and access_tok and exp_epoch > (now + DRIVE_TOKEN_REFRESH_MARGIN_SECONDS):
            _clear_drive_token_failure(tok_path)
            return access_tok, source_label, account, tok_path, False

        if not refresh_tok:
            msg = "access token expired and no refresh_token is stored"
            _record_drive_token_failure(tok_path, msg)
            reasons.append(f"{tok_path.name}: {msg}")
            continue

        client_id, client_secret, token_uri = _resolve_oauth_client_for_token(raw, config=config, env=env)
        if not client_id:
            msg = "OAuth client_id missing for refresh"
            _record_drive_token_failure(tok_path, msg)
            reasons.append(f"{tok_path.name}: {msg}")
            continue

        form_fields: Dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_tok,
            "client_id": client_id,
        }
        if client_secret:
            form_fields["client_secret"] = client_secret

        req = urllib.request.Request(
            token_uri,
            data=urllib.parse.urlencode(form_fields).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            method="POST",
        )
        try:
            with opener(req, timeout=15.0) as resp:
                resp_body = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
        except urllib.error.HTTPError as http_err:
            err_text = ""
            try:
                err_text = http_err.read().decode("utf-8", errors="replace")
            except Exception:
                err_text = str(http_err)
            finally:
                try:
                    http_err.close()
                except Exception:
                    pass
            try:
                err_json = json.loads(err_text) if err_text.strip() else {}
            except Exception:
                err_json = {}
            err_code = str(err_json.get("error") or f"http_{http_err.code}").strip()
            err_desc = str(err_json.get("error_description") or err_text[:200]).strip()
            msg = f"{err_code}: {err_desc}" if err_desc else err_code
            _record_drive_token_failure(tok_path, msg)
            reasons.append(f"{tok_path.name}: {msg}")
            continue
        except Exception as exc:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Could not reach Google OAuth token endpoint while syncing Colab notebook: {exc}",
                status_code=502,
                details={"token_source": source_label, "error": str(exc)},
            ) from exc

        new_access = str(resp_body.get("access_token") or "").strip()
        if not new_access:
            msg = "OAuth refresh response did not include access_token"
            _record_drive_token_failure(tok_path, msg)
            reasons.append(f"{tok_path.name}: {msg}")
            continue

        # Verify Google did not downgrade scopes on refresh
        if resp_body.get("scope") and not _has_drive_write_scope({"scope": resp_body["scope"]}):
            msg = f"refreshed token lacks Drive write scope ({resp_body['scope']})"
            _record_drive_token_failure(tok_path, msg)
            reasons.append(f"{tok_path.name}: {msg}")
            continue

        expires_in = max(60, int(resp_body.get("expires_in") or 3600))
        new_exp = time.time() + expires_in
        updated = dict(raw)
        if "token" in raw and "access_token" not in raw:
            updated["token"] = new_access
            updated["expiry"] = datetime.fromtimestamp(new_exp, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        else:
            updated["access_token"] = new_access
            updated["expires_in"] = expires_in
            updated["expires_at"] = new_exp
            updated["refreshed_at"] = time.time()
        if resp_body.get("refresh_token"):
            updated["refresh_token"] = str(resp_body["refresh_token"])
        if resp_body.get("scope") and "scope" in updated:
            updated["scope"] = str(resp_body["scope"])

        try:
            _atomic_write_json_0600_colab(tok_path, updated)
        except OSError:
            pass
        _clear_drive_token_failure(tok_path)
        return new_access, source_label, account, tok_path, True

    detail_str = " | ".join(reasons) if reasons else "No Google Drive OAuth token found."
    raise FilmsError(
        "DRIVE_AUTH_REQUIRED",
        "Google Drive sign-in is required to open pre-filled notebooks in Colab. "
        "Click 'Connect Google Drive for Colab' in Studio (one-time) and try again.",
        status_code=401,
        details={
            "auth_action": "google_drive_connect",
            "reasons": reasons,
            "diagnostic": detail_str,
        },
    )


def _drive_json_request(
    opener: Callable[..., Any],
    method: str,
    url: str,
    access_token: str,
    *,
    data: Optional[bytes] = None,
    content_type: Optional[str] = None,
    timeout: float = 25.0,
) -> Dict[str, Any]:
    headers: Dict[str, str] = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with opener(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def _escape_drive_q_value(val: str) -> str:
    return str(val).replace("\\", "\\\\").replace("'", "\\'")


def _build_drive_launcher_filename(notebook_name: str, scope_key: str, target_id: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(notebook_name or "notebook.ipynb").stem).strip("_") or "notebook"
    safe_scope = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(scope_key or "channel")).strip("_") or "channel"
    safe_target = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(target_id or "run")).strip("_") or "run"
    return f"{stem}__{safe_scope}__{safe_target}.ipynb"


def _ensure_drive_launchers_folder(
    opener: Callable[..., Any],
    access_token: str,
    *,
    folder_name: str,
    cache_key: Tuple[str, str, str, str],
    drive_api_base: str,
    force_refresh: bool = False,
) -> str:
    with _DRIVE_FOLDER_LOCK:
        if not force_refresh and cache_key in _DRIVE_FOLDER_CACHE:
            return _DRIVE_FOLDER_CACHE[cache_key]

    esc_folder = _escape_drive_q_value(folder_name)
    q = (
        f"name = '{esc_folder}' and mimeType = 'application/vnd.google-apps.folder' "
        "and 'root' in parents and trashed = false"
    )
    list_url = (
        f"{drive_api_base}/files?"
        f"q={urllib.parse.quote(q, safe='')}&fields=files(id,name)&orderBy=modifiedTime%20desc&pageSize=5"
    )
    listed = _drive_json_request(opener, "GET", list_url, access_token)
    files = listed.get("files") if isinstance(listed.get("files"), list) else []
    folder_id = ""
    for item in files:
        if isinstance(item, Mapping) and str(item.get("id") or "").strip():
            folder_id = str(item["id"]).strip()
            break

    if not folder_id:
        create_meta = json.dumps(
            {
                "name": folder_name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": ["root"],
            }
        ).encode("utf-8")
        created = _drive_json_request(
            opener,
            "POST",
            f"{drive_api_base}/files?fields=id,name",
            access_token,
            data=create_meta,
            content_type="application/json; charset=UTF-8",
        )
        folder_id = str(created.get("id") or "").strip()
        if not folder_id:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Google Drive did not return a folder ID when creating '{folder_name}'.",
                status_code=502,
            )

    with _DRIVE_FOLDER_LOCK:
        _DRIVE_FOLDER_CACHE[cache_key] = folder_id
    return folder_id


def sync_notebook_shell_to_drive(
    nb_bytes: bytes,
    *,
    drive_filename: str,
    folder_name: str = DRIVE_COLAB_LAUNCHERS_FOLDER_NAME,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    http_opener: Optional[Callable[..., Any]] = None,
    drive_api_base: Optional[str] = None,
    drive_upload_api_base: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Uploads ONLY the lightweight (~116 KiB) parameter-stamped `.ipynb` launcher shell to
    `My Drive/<folder_name>/<drive_filename>` with native `application/vnd.google.colaboratory`
    MIME type and returns a real `https://colab.research.google.com/drive/<file_id>` URL.

    Idempotently replaces the existing file when re-launching the same episode/job/worker
    while giving distinct runs separate Drive file IDs so concurrent Colab tabs never collide
    on auto-save. Fails fast on missing/expired Drive write auth or upload errors (zero silent
    fallback to `#create=true`).
    """
    if not nb_bytes:
        raise FilmsError("NOTEBOOK_EMPTY", "Refusing to sync empty notebook bytes to Google Drive.", status_code=500)
    clean_name = Path(str(drive_filename or "").strip()).name
    if not clean_name or not clean_name.endswith(".ipynb"):
        raise FilmsValidationError("INVALID_NOTEBOOK_NAME", f"Invalid Drive notebook filename '{drive_filename}'.")

    opener = http_opener or urllib.request.urlopen
    eff = env if env is not None else os.environ
    api_base = str(drive_api_base or eff.get("PLATODOOM_FILMS_DRIVE_API_BASE") or DRIVE_API_BASE).rstrip("/")
    upload_base = str(
        drive_upload_api_base or eff.get("PLATODOOM_FILMS_DRIVE_UPLOAD_API_BASE") or DRIVE_UPLOAD_API_BASE
    ).rstrip("/")

    access_token, token_source, account_email, tok_path, was_refreshed = _resolve_drive_write_access_token(
        config=config,
        env=env,
        http_opener=opener,
        force_refresh=False,
    )

    def _upload_with_token(tok: str, src: str, acct: Optional[str], *, force_folder_lookup: bool = False) -> Dict[str, Any]:
        cache_key = (src, str(acct or ""), api_base, folder_name)
        folder_id = _ensure_drive_launchers_folder(
            opener,
            tok,
            folder_name=folder_name,
            cache_key=cache_key,
            drive_api_base=api_base,
            force_refresh=force_folder_lookup,
        )

        esc_name = _escape_drive_q_value(clean_name)
        esc_parent = _escape_drive_q_value(folder_id)
        q = f"name = '{esc_name}' and '{esc_parent}' in parents and trashed = false"
        fields = "id,name,size,mimeType,modifiedTime,webViewLink"
        search_url = (
            f"{api_base}/files?q={urllib.parse.quote(q, safe='')}"
            f"&fields={urllib.parse.quote(f'files({fields})', safe='(),')}"
            "&orderBy=modifiedTime%20desc&pageSize=5"
        )
        found = _drive_json_request(opener, "GET", search_url, tok)
        existing_files = found.get("files") if isinstance(found.get("files"), list) else []
        existing_id = ""
        for item in existing_files:
            if isinstance(item, Mapping) and str(item.get("id") or "").strip():
                existing_id = str(item["id"]).strip()
                break

        if existing_id:
            patch_url = (
                f"{upload_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                f"?uploadType=media&fields={urllib.parse.quote(fields, safe='(),')}"
            )
            uploaded = _drive_json_request(
                opener,
                "PATCH",
                patch_url,
                tok,
                data=nb_bytes,
                content_type="application/ipynb+json",
                timeout=30.0,
            )
            mode = "replace"
        else:
            boundary = f"platodoom_colab_nb_{secrets.token_hex(12)}"
            meta_bytes = json.dumps(
                {
                    "name": clean_name,
                    "parents": [folder_id],
                    "mimeType": DRIVE_NOTEBOOK_MIME_TYPE,
                }
            ).encode("utf-8")
            body = (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8")
                + meta_bytes
                + f"\r\n--{boundary}\r\nContent-Type: application/ipynb+json\r\n\r\n".encode("utf-8")
                + nb_bytes
                + f"\r\n--{boundary}--\r\n".encode("utf-8")
            )
            create_url = (
                f"{upload_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields, safe='(),')}"
            )
            uploaded = _drive_json_request(
                opener,
                "POST",
                create_url,
                tok,
                data=body,
                content_type=f"multipart/related; boundary={boundary}",
                timeout=30.0,
            )
            mode = "create"

        file_id = str(uploaded.get("id") or "").strip()
        if not file_id:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Google Drive upload for '{clean_name}' did not return a file ID.",
                status_code=502,
            )
        try:
            reported_size = int(uploaded.get("size") or len(nb_bytes))
        except (TypeError, ValueError):
            reported_size = len(nb_bytes)
        if reported_size <= 0:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Google Drive reported 0 bytes after uploading '{clean_name}'.",
                status_code=502,
            )

        return {
            "file_id": file_id,
            "name": str(uploaded.get("name") or clean_name),
            "folder_id": folder_id,
            "folder_name": folder_name,
            "size_bytes": reported_size,
            "mime_type": str(uploaded.get("mimeType") or DRIVE_NOTEBOOK_MIME_TYPE),
            "modified_time": str(uploaded.get("modifiedTime") or ""),
            "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{file_id}/view"),
            "colab_url": f"https://colab.research.google.com/drive/{file_id}",
            "mode": mode,
            "token_source": src,
            "account": acct,
        }

    force_folder_lookup = False
    for attempt in range(2):
        try:
            return _upload_with_token(
                access_token,
                token_source,
                account_email,
                force_folder_lookup=force_folder_lookup,
            )
        except urllib.error.HTTPError as http_err:
            err_body = ""
            try:
                err_body = http_err.read().decode("utf-8", errors="replace")
            except Exception:
                err_body = str(http_err)
            finally:
                try:
                    http_err.close()
                except Exception:
                    pass

            if http_err.code == 401 and attempt == 0 and not was_refreshed:
                access_token, token_source, account_email, tok_path, was_refreshed = _resolve_drive_write_access_token(
                    config=config,
                    env=env,
                    http_opener=opener,
                    force_refresh=True,
                )
                continue

            if http_err.code == 404 and attempt == 0:
                with _DRIVE_FOLDER_LOCK:
                    _DRIVE_FOLDER_CACHE.pop((token_source, str(account_email or ""), api_base, folder_name), None)
                force_folder_lookup = True
                continue

            if http_err.code == 401 or (
                http_err.code == 403
                and any(
                    tok in err_body.lower()
                    for tok in ("insufficientpermissions", "insufficient permission", "autherror", "invalid credentials")
                )
            ):
                _record_drive_token_failure(tok_path, f"HTTP {http_err.code}: {err_body[:160]}")
                raise FilmsError(
                    "DRIVE_AUTH_REQUIRED",
                    "Google Drive rejected notebook upload due to expired or insufficient permissions. "
                    "Click 'Connect Google Drive for Colab' in Studio to reconnect.",
                    status_code=401,
                    details={
                        "auth_action": "google_drive_connect",
                        "http_status": int(http_err.code),
                        "drive_error": err_body[:300],
                    },
                ) from http_err

            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Failed to sync Colab notebook '{clean_name}' to Google Drive (HTTP {http_err.code}): {err_body[:240]}",
                status_code=502,
                details={
                    "http_status": int(http_err.code),
                    "drive_error": err_body[:300],
                },
            ) from http_err
        except FilmsError:
            raise
        except Exception as exc:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Failed to sync Colab notebook '{clean_name}' to Google Drive: {exc}",
                status_code=502,
                details={"error": str(exc)},
            ) from exc

    raise FilmsError(
        "DRIVE_NOTEBOOK_SYNC_FAILED",
        f"Failed to sync Colab notebook '{clean_name}' to Google Drive after retry.",
        status_code=502,
    )


def _resolve_notebook_template_path(
    backing_notebook: str,
    *,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    rel = str(backing_notebook or "").strip().lstrip("/")
    if not rel:
        raise FilmsError("NOTEBOOK_NOT_FOUND", "Render profile did not specify a backing notebook path.", status_code=500)

    eff = env if env is not None else os.environ
    candidates = []
    if repo_dir:
        candidates.append(Path(repo_dir).expanduser().resolve() / rel)
    rt_root = str(eff.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
    if rt_root:
        candidates.append(Path(rt_root).expanduser().resolve() / rel)
    pkg_parent = Path(__file__).resolve().parent.parent
    candidates.append(pkg_parent / rel)
    candidates.append(Path.cwd().resolve() / rel)

    seen = set()
    for cand in candidates:
        key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        if cand.is_file():
            return cand

    raise FilmsError(
        "NOTEBOOK_NOT_FOUND",
        f"Tracked Colab notebook template '{rel}' was not found in runtime or workspace directories.",
        status_code=500,
        details={"backing_notebook": rel, "searched": [str(c) for c in candidates]},
    )


def _stamp_param_line(line: str, name: str, py_literal: str) -> Tuple[str, bool]:
    """
    Replaces `<NAME> = <old_val>  #@param ...` while preserving indentation,
    the trailing `#@param ...` annotation, and line ending.
    """
    pattern = re.compile(
        rf"^(\s*{re.escape(name)}\s*=\s*)(.+?)(\s*#@param\b.*?)(\r?\n?)$"
    )
    m = pattern.match(line)
    if not m:
        return line, False
    return f"{m.group(1)}{py_literal}{m.group(3)}{m.group(4)}", True


def _assert_notebook_has_no_hardcoded_secrets(nb_obj: Mapping[str, Any], notebook_name: str) -> None:
    """Fail-fast guard ensuring zero hardcoded HF / Google / GCP service-account secrets appear inside a staged notebook."""
    raw = json.dumps(nb_obj, ensure_ascii=False)
    cell_chunks: list[str] = []
    for cell in (nb_obj.get("cells") or []):
        if isinstance(cell, Mapping):
            src = cell.get("source")
            if isinstance(src, str):
                cell_chunks.append(src)
            elif isinstance(src, list):
                cell_chunks.append("".join(str(x) for x in src))
    searchable_texts = (raw, "\n".join(cell_chunks))
    patterns = (
        r"\bhf_[A-Za-z0-9]{20,}\b",
        r"\bAIzaSy[A-Za-z0-9_-]{20,}\b",
        r"\bya29\.[A-Za-z0-9._-]{25,}\b",
        r"-----BEGIN\s+(?:RSA\s+|EC\s+|OPENSSH\s+|ENCRYPTED\s+)?PRIVATE\s+KEY-----",
        r'\\?"private_key\\?"\s*:\s*\\?"-----BEGIN',
        r'\\?"client_secret\\?"\s*:\s*\\?"[^"\\]+',
    )
    for text in searchable_texts:
        for pat in patterns:
            if re.search(pat, text):
                raise FilmsError(
                    "NOTEBOOK_SECRET_LEAK",
                    f"Refusing to stage '{notebook_name}': detected hardcoded secret token or credential pattern.",
                    status_code=500,
                )


def _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb_obj: Mapping[str, Any], notebook_name: str) -> None:
    """
    Fail-fast FS-047 Part 3 guard ensuring zero legacy Seed-VC v1.0 wrapper, v1.0 checkpoints,
    or hardcoded singing-mode `f0_condition=True` exist in any staged episode/batch notebook.
    """
    raw = json.dumps(nb_obj, ensure_ascii=False)
    cell_chunks: list[str] = []
    for cell in (nb_obj.get("cells") or []):
        if isinstance(cell, Mapping):
            src = cell.get("source")
            if isinstance(src, str):
                cell_chunks.append(src)
            elif isinstance(src, list):
                cell_chunks.append("".join(str(x) for x in src))
    searchable_texts = (raw, "\n".join(cell_chunks))
    forbidden_patterns: Tuple[Tuple[str, str], ...] = (
        ("billwuhao/ComfyUI_Seed-VC", r"billwuhao/ComfyUI_Seed-VC"),
        ("ComfyUI_Seed-VC", r"ComfyUI_Seed-VC"),
        ("DiT_seed_v2_uvit_whisper_", r"DiT_seed_v2_uvit_whisper_"),
        ("SeedVCRun", r"\bSeedVCRun\b"),
        ("f0_condition=True", r"""(?:\bf0_condition\s*=\s*True\b|["']f0_condition["']\s*:\s*True\b)"""),
    )
    for text in searchable_texts:
        for label, pat in forbidden_patterns:
            if re.search(pat, text):
                raise FilmsError(
                    "LEGACY_SEED_VC_V1_DETECTED",
                    f"Refusing to stage '{notebook_name}': detected forbidden legacy Seed-VC v1.0 / "
                    f"singing-mode artifact ({label}). Episode notebooks must run authentic Plachtaa/seed-vc v2.0 "
                    "in speech mode (f0_condition=False).",
                    status_code=500,
                    details={"notebook_name": notebook_name, "matched_artifact": label},
                )


def _validate_episode_pure_native_audio(manifest: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Fail-fast FS-050 §3.4 pure-native video audio validator across an episode manifest.
    Rejects retired video voice modes (`voice_swap`, `precision_override`, `legacy_timbre`),
    non-empty `voice_swap`, `voice_references`, `voice_refs`, `assets.voices`, locked
    `dialogue_track` payloads, and `<Audio N>` prompt tokens with HTTP 400 `RETIRED_VOICE_MODE`.
    """
    if isinstance(manifest, Mapping):
        top_assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}
        assert_pure_native_video_audio(
            voice_mode=manifest.get("voice_mode"),
            voice_swap=manifest.get("voice_swap"),
            voice_references=manifest.get("voice_references"),
            voice_refs=manifest.get("voice_refs"),
            voices=top_assets.get("voices") if isinstance(top_assets, Mapping) else manifest.get("voices"),
            dialogue_track=manifest.get("dialogue_track"),
        )

    clip_count = 0
    clips = manifest.get("clips") if isinstance(manifest, Mapping) else None
    if isinstance(clips, (list, tuple)):
        for idx, clip in enumerate(clips, start=1):
            if not isinstance(clip, Mapping):
                continue
            clip_count += 1
            try:
                c_idx = int(clip.get("clip_index") or idx)
            except (TypeError, ValueError):
                c_idx = idx
            clip_assets = clip.get("assets") if isinstance(clip.get("assets"), Mapping) else {}
            assert_pure_native_video_audio(
                voice_mode=clip.get("voice_mode"),
                voice_swap=clip.get("voice_swap"),
                voice_references=clip.get("voice_references"),
                voice_refs=clip.get("voice_refs"),
                voices=clip_assets.get("voices") if isinstance(clip_assets, Mapping) else clip.get("voices"),
                dialogue_track=clip.get("dialogue_track"),
                prompt_texts=(clip.get("prompt"), clip.get("situation")),
                clip_index=c_idx,
            )

    return {
        "voice_mode": "native",
        "voice_modes_summary": {"native": clip_count},
    }


def build_configured_episode_notebook_dict(
    *,
    channel_id: str,
    episode_id: str,
    gcs_bucket: str = "",
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    render_profile: Any = None,
    reroll_clip: int = 0,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    studio_root_name: Optional[str] = None,
    refs_root_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], str, str]:
    """
    Loads the tracked notebook matching `render_profile` (`realism_30step` or `turbo_8step`)
    into memory and stamps the exact GCS/episode `@param` values without mutating disk files.

    Returns `(notebook_dict, resolved_profile, notebook_filename, template_path_str)`.
    """
    _ = (studio_root_name, refs_root_name)
    cid = validate_channel_id(channel_id)
    ep_id = str(episode_id or "").strip()
    if not ep_id:
        raise FilmsValidationError("MISSING_EPISODE_ID", "episode_id is required to configure a Colab notebook.")
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage a Colab episode notebook.",
            status_code=400,
        )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID
    ar_info = resolve_aspect_ratio_dimensions(aspect_ratio or DEFAULT_ASPECT_RATIO, strict=False)

    if isinstance(render_profile, Mapping):
        resolved_profile = resolve_render_profile(
            profile_id=render_profile.get("profile_id") or render_profile.get("render_profile_id"),
            workflow_mode=render_profile.get("workflow_mode"),
            use_realism_lora=render_profile.get("use_realism_lora"),
            realism_lora_strength=render_profile.get("realism_lora_strength"),
            steps=render_profile.get("steps"),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    elif isinstance(render_profile, str) and render_profile.strip():
        resolved_profile = resolve_render_profile(
            render_profile.strip(),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    else:
        resolved_profile = get_sticky_render_profile(cid, env=env)
        if str(resolved_profile.get("channel_kind") or CHANNEL_KIND_REF2VA) != CHANNEL_KIND_REF2VA:
            raise FilmsValidationError(
                "CHANNEL_KIND_MISMATCH",
                f"Channel '{cid}' is not a Ref2VA Episode channel and cannot build an episode notebook.",
                status_code=400,
            )

    backing_nb = str(resolved_profile.get("backing_notebook") or "").strip()
    nb_name = str(resolved_profile.get("notebook_name") or Path(backing_nb).name).strip()
    template_path = _resolve_notebook_template_path(backing_nb, repo_dir=repo_dir, env=env)

    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse tracked notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    try:
        reroll_int = max(0, int(reroll_clip or 0))
    except (TypeError, ValueError):
        reroll_int = 0

    steps_int = int(resolved_profile.get("steps") or (8 if resolved_profile["profile_id"] == "turbo_8step" else 30))
    wf_mode = str(resolved_profile.get("workflow_mode") or "").strip().lower()
    use_realism_lora = (
        False
        if wf_mode in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora")
        else bool(resolved_profile.get("use_realism_lora", True))
    )
    raw_strength = resolved_profile.get("realism_lora_strength")
    realism_strength = (
        0.0
        if not use_realism_lora
        else (float(raw_strength) if raw_strength is not None else 0.75)
    )
    strength_lit = (
        "0"
        if not use_realism_lora
        else (f"{realism_strength:.2f}".rstrip("0").rstrip(".") if "." in f"{realism_strength:.2f}" else str(realism_strength))
    )

    scheduler_str = str(
        resolved_profile.get("scheduler")
        or ("simple" if not use_realism_lora else "beta")
    ).strip().lower()
    if scheduler_str not in ("simple", "beta"):
        scheduler_str = "simple" if not use_realism_lora else "beta"

    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "CHANNEL_ID": json.dumps(cid),
        "EPISODE_ID": json.dumps(ep_id),
        "USE_REALISM_LORA": "True" if use_realism_lora else "False",
        "REROLL_CLIP": str(reroll_int),
        "PRODUCTION_STEPS": str(steps_int),
        "STEPS": str(steps_int),
        "SCHEDULER": json.dumps(scheduler_str),
        "REALISM_LORA_STRENGTH": strength_lit,
        "DRAFT_RESOLUTION": json.dumps(ar_info["draft_resolution"]),
        "ASPECT_RATIO": json.dumps(ar_info["aspect_ratio"]),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)

        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {"GCS_BUCKET", "GCS_PROJECT_ID", "CHANNEL_ID", "EPISODE_ID"}
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked notebook '{nb_name}' is missing expected GCS @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)
    nb.setdefault("metadata", {}).setdefault("colab", {})["name"] = nb_name
    return nb, resolved_profile, nb_name, str(template_path)


def resolve_staged_local_notebook_path(
    channel_id: str,
    target_id: str,
    notebook_name: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Resolves the canonical `0o600` local staged `.ipynb` path under `<PLATODOOM_HOME>/colab_staged/`."""
    home = _resolve_platodoom_home(env=env)
    safe_cid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(channel_id or "channel"))
    safe_tid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(target_id or "episode"))
    safe_nb = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(notebook_name or "episode.ipynb").name)
    return (home / "colab_staged" / safe_cid / safe_tid / safe_nb).resolve()


def write_local_configured_episode_notebook(
    notebook_obj: Mapping[str, Any],
    *,
    channel_id: str,
    episode_id: str,
    notebook_name: str,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Writes a 0o600 local copy of the configured `.ipynb` for direct Colab upload / 1-click download."""
    out_path = resolve_staged_local_notebook_path(
        channel_id,
        episode_id,
        notebook_name,
        env=env,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(out_path.parent), 0o700)
    except OSError:
        pass

    payload = json.dumps(notebook_obj, indent=1, ensure_ascii=False)
    out_path.write_text(payload, encoding="utf-8")
    try:
        os.chmod(str(out_path), 0o600)
    except OSError:
        pass
    return out_path


def _align_manifest_for_target_profile(
    manifest: Mapping[str, Any],
    target_profile: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Aligns a draft episode manifest's `render_profile` and Realism trigger word (`r34l1sm`)
    with the explicitly selected target render profile before publishing to GCS.
    Enforces pure native MiniMax-H3 video audio (`assert_pure_native_video_audio`).
    """
    aligned = copy.deepcopy(dict(manifest))
    _validate_episode_pure_native_audio(aligned)
    aligned["render_profile"] = dict(target_profile)
    wf_mode = str(target_profile.get("workflow_mode") or "").strip().lower()
    use_realism = (
        False
        if wf_mode in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora")
        else bool(target_profile.get("use_realism_lora", True))
    )
    clips = aligned.get("clips")
    if isinstance(clips, list):
        for clip in clips:
            if not isinstance(clip, dict):
                continue
            prompt = str(clip.get("prompt") or "")
            has_dialogue_turns = isinstance(clip.get("dialogue_turns"), (list, tuple)) and len(clip["dialogue_turns"]) > 0
            clip_is_talking = (
                str(clip.get("dialogue_mode") or "").strip().lower() == "dialogue_allowed"
                or has_dialogue_turns
                or bool(re.search(r"<d\b[^>]*>", prompt, flags=re.IGNORECASE))
            )
            if not prompt:
                continue
            clip_use_realism = False if clip_is_talking else use_realism
            clip_layout = compute_visual_slot_layout(clip.get("references") or ())
            expected_tags = build_expected_summary_task_tags(
                chain_from_previous=bool(clip.get("chain_from_previous", False)),
                has_normal_references=clip_layout["subject_count"] > 0,
                has_keyframes=bool(clip_layout["keyframe_slots_set"]),
                has_voices=False,
            )
            ref_prefix = "[" + " + ".join(expected_tags) + "]"
            if not clip_use_realism:
                clip["prompt"] = re.sub(r"\br34l1sm\b[\.,:]*[ \t]*", "", prompt, flags=re.IGNORECASE).strip()
            else:
                if not re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
                    if re.search(r"(?im)^summary:\s*$", prompt):
                        def _inject_summary_trigger(match: re.Match[str]) -> str:
                            hdr = match.group(1)
                            existing_bracket = (match.group(2) or "").strip()
                            bracket = existing_bracket or ref_prefix
                            return f"{hdr}{bracket} r34l1sm "

                        clip["prompt"] = re.sub(
                            r"(?im)(^summary:\s*\n)(\[[^\]]*\][ \t]*)?",
                            _inject_summary_trigger,
                            prompt,
                            count=1,
                        )
                    else:
                        clip["prompt"] = f"{ref_prefix} r34l1sm {prompt}"
    return aligned


def stage_episode_colab_notebook(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    episode_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    reroll_clip: int = 0,
    publish_first: bool = True,
    sync_to_drive: bool = False,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Publishes (if launching from a draft) or verifies an existing GCS episode,
    configures the matching tracked `.ipynb` in memory with `GCS_BUCKET`/`GCS_PROJECT_ID`,
    writes a `0o600` local `.ipynb` copy + GCS backup object, idempotently syncs
    `studio_assets/platodoom_logo.png`, and when `sync_to_drive=True` uploads ONLY the
    lightweight `.ipynb` launcher shell to Google Drive to return a real
    `https://colab.research.google.com/drive/<file_id>` URL.
    """
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    if get_channel_kind(cid, env=eff_env) == CHANNEL_KIND_CHARACTER_SWAP:
        raise FilmsValidationError(
            "CHANNEL_KIND_MISMATCH",
            f"Channel '{cid}' is a Character Swap channel. Use stage_swap_colab_notebook / Character Swap launch.",
            status_code=400,
        )
    gcs = store._gcs()
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)

    published_now = False
    publish_result: Optional[Dict[str, Any]] = None

    explicit_profile: Optional[Dict[str, Any]] = None
    if isinstance(render_profile, Mapping):
        explicit_profile = resolve_render_profile(
            profile_id=render_profile.get("profile_id") or render_profile.get("render_profile_id"),
            workflow_mode=render_profile.get("workflow_mode"),
            use_realism_lora=render_profile.get("use_realism_lora"),
            realism_lora_strength=render_profile.get("realism_lora_strength"),
            steps=render_profile.get("steps"),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )
    elif isinstance(render_profile, str) and render_profile.strip():
        explicit_profile = resolve_render_profile(
            render_profile.strip(),
            channel_kind=CHANNEL_KIND_REF2VA,
            strict=True,
        )

    ep_id = str(episode_id or "").strip()
    ep_folder_link = ""
    manifest_object_path = ""
    aspect_ratio = DEFAULT_ASPECT_RATIO
    effective_profile: Optional[Dict[str, Any]] = explicit_profile
    staged_episode_doc: Optional[Mapping[str, Any]] = None

    if isinstance(manifest, Mapping) and manifest:
        prepared_manifest = copy.deepcopy(dict(manifest))
        prepared_manifest["channel_id"] = cid
        if effective_profile is None and isinstance(prepared_manifest.get("render_profile"), Mapping):
            rp = prepared_manifest["render_profile"]
            effective_profile = resolve_render_profile(
                profile_id=rp.get("profile_id") or rp.get("render_profile_id"),
                workflow_mode=rp.get("workflow_mode"),
                use_realism_lora=rp.get("use_realism_lora"),
                realism_lora_strength=rp.get("realism_lora_strength"),
                steps=rp.get("steps"),
                strict=True,
            )
        if effective_profile is None:
            effective_profile = get_sticky_render_profile(cid, env=eff_env)
        prepared_manifest = _align_manifest_for_target_profile(prepared_manifest, effective_profile)
        staged_episode_doc = prepared_manifest
        vs = prepared_manifest.get("video_spec") if isinstance(prepared_manifest.get("video_spec"), Mapping) else {}
        aspect_ratio = str(vs.get("aspect_ratio") or prepared_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)

        if publish_first:
            publish_result = store.publish_episode_manifest(cid, prepared_manifest)
            published_now = True
            ep_id = str(publish_result["episode_id"])
            ep_folder_link = str(publish_result.get("episode_folder_link") or "")
            manifest_object_path = str(publish_result.get("object_path") or "")
            ep_obj = publish_result.get("episode") if isinstance(publish_result.get("episode"), Mapping) else {}
            if ep_obj:
                staged_episode_doc = ep_obj
            aspect_ratio = str(ep_obj.get("aspect_ratio") or aspect_ratio)
        else:
            ep_id = str(ep_id or prepared_manifest.get("episode_id") or "").strip()

    if not manifest_object_path:
        if not ep_id:
            raise FilmsValidationError(
                "MISSING_EPISODE_ID",
                "Select an episode or compile a draft before launching Google Colab.",
                status_code=400,
            )
        manifest_object_path = f"channels/{cid}/episodes/{ep_id}/episode.json"
        loaded_ep, _ = gcs.get_json(manifest_object_path, default=None)
        if not isinstance(loaded_ep, Mapping):
            raise FilmsError(
                "EPISODE_NOT_FOUND",
                f"Episode '{ep_id}' was not found in GCS at gs://{gcs_bucket}/{manifest_object_path}. Publish it first.",
                status_code=404,
            )
        _validate_episode_pure_native_audio(loaded_ep)
        store.validate_episode_assets_on_gcs(loaded_ep)
        staged_episode_doc = loaded_ep
        ep_folder_link = store.gcs_console_prefix_url(f"channels/{cid}/episodes/{ep_id}/") or ""
        vs = loaded_ep.get("video_spec") if isinstance(loaded_ep.get("video_spec"), Mapping) else {}
        aspect_ratio = str(vs.get("aspect_ratio") or loaded_ep.get("aspect_ratio") or DEFAULT_ASPECT_RATIO)
        if effective_profile is None:
            rp = loaded_ep.get("render_profile") if isinstance(loaded_ep, Mapping) else None
            if isinstance(rp, Mapping):
                effective_profile = resolve_render_profile(
                    profile_id=rp.get("profile_id") or rp.get("render_profile_id"),
                    workflow_mode=rp.get("workflow_mode"),
                    use_realism_lora=rp.get("use_realism_lora"),
                    realism_lora_strength=rp.get("realism_lora_strength"),
                    steps=rp.get("steps"),
                    strict=False,
                )

    if effective_profile is None:
        effective_profile = get_sticky_render_profile(cid, env=eff_env)

    nb_dict, resolved_profile, nb_name, template_path = build_configured_episode_notebook_dict(
        channel_id=cid,
        episode_id=ep_id,
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        aspect_ratio=aspect_ratio,
        render_profile=effective_profile,
        reroll_clip=reroll_clip,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_episode_notebook(
        nb_dict,
        channel_id=cid,
        episode_id=ep_id,
        notebook_name=nb_name,
        env=eff_env,
    )
    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    gcs_nb_path = f"channels/{cid}/episodes/{ep_id}/{nb_name}"
    uploaded_nb = gcs.put_bytes(
        gcs_nb_path,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    watermark_logo_synced = False
    watermark_logo_sync_error: Optional[str] = None
    try:
        wm_sync = store.sync_watermark_logo_to_gcs(repo_dir=repo_dir, env=eff_env)
        watermark_logo_synced = bool(wm_sync.get("synced"))
    except Exception as exc:
        watermark_logo_sync_error = str(exc)
        print(
            f"[platodoom] Warning: failed to sync watermark logo to GCS studio_assets/platodoom_logo.png: {exc}",
            file=sys.stderr,
        )

    download_url = (
        f"/api/channels/{urllib.parse.quote(cid, safe='')}"
        f"/notebooks/{urllib.parse.quote(ep_id, safe='')}"
        f"/{urllib.parse.quote(nb_name, safe='')}"
    )

    gcs_nb_uri = str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{gcs_nb_path}")
    colab_url = ""
    drive_file_id: Optional[str] = None
    drive_folder_name: Optional[str] = None
    drive_notebook_name: Optional[str] = None
    drive_sync_mode = "skipped"

    if sync_to_drive:
        drive_filename = _build_drive_launcher_filename(nb_name, cid, ep_id)
        sync_callable = drive_sync_fn or sync_notebook_shell_to_drive
        try:
            drive_res = sync_callable(
                nb_bytes,
                drive_filename=drive_filename,
                config=config,
                env=eff_env,
            )
        except FilmsError as exc:
            merged_details = dict(exc.details) if isinstance(exc.details, Mapping) else {}
            merged_details.update(
                {
                    "channel_id": cid,
                    "episode_id": ep_id,
                    "published": published_now,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                    "episode_folder_link": ep_folder_link,
                }
            )
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=merged_details) from exc
        colab_url = str((drive_res or {}).get("colab_url") or "").strip()
        if not colab_url or "#create=true" in colab_url:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Drive notebook sync for '{drive_filename}' did not return a valid Colab URL.",
                status_code=502,
                details={"download_url": download_url, "episode_id": ep_id, "notebook_name": nb_name},
            )
        drive_file_id = str((drive_res or {}).get("file_id") or "").strip() or None
        drive_folder_name = str((drive_res or {}).get("folder_name") or DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        drive_notebook_name = str((drive_res or {}).get("name") or drive_filename)
        drive_sync_mode = str((drive_res or {}).get("mode") or "create")

    staging_voice_summary = _validate_episode_pure_native_audio(staged_episode_doc or {})
    voice_modes_summary = staging_voice_summary["voice_modes_summary"]
    raw_ref_cap = (
        staged_episode_doc.get("ref_image_max_edge_px")
        if isinstance(staged_episode_doc, Mapping)
        else None
    )
    eff_ref_image_max_edge_px = validate_ref_image_max_edge_px(
        raw_ref_cap,
        default=REF_IMAGE_MAX_EDGE_PX,
    )

    return {
        "ok": True,
        "storage_backend": "gcs",
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "aspect_ratio": aspect_ratio,
        "channel_id": cid,
        "episode_id": ep_id,
        "published": published_now,
        "publish_result": publish_result,
        "render_profile": resolved_profile,
        "notebook_name": nb_name,
        "backing_notebook": resolved_profile["backing_notebook"],
        "template_path": template_path,
        "gcs_notebook_object_path": gcs_nb_path,
        "gcs_notebook_uri": gcs_nb_uri,
        "colab_url": colab_url,
        "drive_file_id": drive_file_id,
        "drive_folder_name": drive_folder_name,
        "drive_notebook_name": drive_notebook_name,
        "drive_sync_mode": drive_sync_mode,
        "download_url": download_url,
        "web_view_link": store.gcs_console_object_url(gcs_nb_path),
        "episode_folder_link": ep_folder_link,
        "manifest_object_path": manifest_object_path,
        "local_notebook_path": str(local_nb_path),
        "reroll_clip": int(reroll_clip or 0),
        "watermark_logo_synced": watermark_logo_synced,
        "watermark_logo_sync_error": watermark_logo_sync_error,
        "voice_mode": "native",
        "voice_modes_summary": voice_modes_summary,
        "ref_image_max_edge_px": eff_ref_image_max_edge_px,
    }


def build_configured_swap_notebook_dict(
    *,
    channel_id: str,
    job_id: str,
    gcs_bucket: str = "",
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    studio_root_name: Optional[str] = None,
    refs_root_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], str, str]:
    """
    Loads the dedicated tracked `notebooks/MiniMax_H3_Character_Swap.ipynb` template into memory
    and stamps the exact GCS + Character Swap `@param` fields without mutating disk files.

    Returns `(notebook_dict, resolved_profile, notebook_filename, template_path_str)`.
    """
    _ = (studio_root_name, refs_root_name)
    cid = validate_channel_id(channel_id)
    jid = str(job_id or "").strip()
    if not jid:
        raise FilmsValidationError("MISSING_JOB_ID", "job_id is required to configure the Character Swap Colab notebook.")
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage the Character Swap Colab notebook.",
            status_code=400,
        )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID

    if isinstance(render_profile, Mapping):
        resolved_profile = resolve_character_swap_profile(render_profile, strict=True)
    elif isinstance(render_profile, str) and render_profile.strip():
        resolved_profile = resolve_character_swap_profile(render_profile.strip(), strict=True)
    else:
        sticky = get_sticky_render_profile(cid, env=env)
        resolved_profile = resolve_character_swap_profile(sticky, strict=True)

    prec = str(precision or "auto").strip().lower()
    if prec not in ("auto", "int8_convrot", "fp8_scaled", "bf16"):
        raise FilmsValidationError(
            "INVALID_PRECISION",
            f"Unsupported precision '{precision}'. Allowed: auto, int8_convrot, fp8_scaled, bf16.",
            status_code=400,
        )

    try:
        hero_steps_int = max(0, int(hero_steps_override or 0))
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "INVALID_HERO_STEPS",
            f"hero_steps_override must be an integer >= 0 (got {hero_steps_override!r}).",
            status_code=400,
        ) from exc

    template_path = _resolve_notebook_template_path(
        CHARACTER_SWAP_BACKING_NOTEBOOK,
        repo_dir=repo_dir,
        env=env,
    )
    nb_name = CHARACTER_SWAP_NOTEBOOK_NAME

    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse Character Swap notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Character Swap notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "CHANNEL_ID": json.dumps(cid),
        "JOB_ID": json.dumps(jid),
        "PRECISION": json.dumps(prec),
        "HERO_STEPS_OVERRIDE": str(hero_steps_int),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)

        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {"GCS_BUCKET", "GCS_PROJECT_ID", "CHANNEL_ID", "JOB_ID"}
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked notebook '{nb_name}' is missing expected GCS @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)
    nb.setdefault("metadata", {}).setdefault("colab", {})["name"] = nb_name
    return nb, resolved_profile, nb_name, str(template_path)


def stage_swap_colab_notebook(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    job_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    publish_first: bool = True,
    sync_to_drive: bool = False,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Publishes or verifies a GCS Character Swap job (`channels/<cid>/jobs/<job_id>/swap_job.json`),
    stamps `MiniMax_H3_Character_Swap.ipynb` with `GCS_BUCKET`/`GCS_PROJECT_ID`/`JOB_ID`,
    writes a `0o600` local `.ipynb` + GCS channel copy, syncs the canonical
    `studio_assets/platodoom_logo.png`, and when `sync_to_drive=True` uploads ONLY the
    lightweight `.ipynb` launcher shell to Google Drive to return a real
    `https://colab.research.google.com/drive/<file_id>` URL.
    """
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    if get_channel_kind(cid, env=eff_env) != CHANNEL_KIND_CHARACTER_SWAP:
        raise FilmsValidationError(
            "CHANNEL_KIND_MISMATCH",
            f"Channel '{cid}' is not a Character Swap channel.",
            status_code=400,
        )

    gcs = store._gcs()
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)

    published_now = False
    publish_result: Optional[Dict[str, Any]] = None

    explicit_profile: Optional[Dict[str, Any]] = None
    if isinstance(render_profile, Mapping):
        explicit_profile = resolve_character_swap_profile(render_profile, strict=True)
    elif isinstance(render_profile, str) and render_profile.strip():
        explicit_profile = resolve_character_swap_profile(render_profile.strip(), strict=True)

    jid = str(job_id or "").strip()
    job_folder_link = ""
    manifest_object_path = ""
    execution_mode = "full_swap"
    effective_profile: Optional[Dict[str, Any]] = explicit_profile

    if isinstance(manifest, Mapping) and manifest:
        prepared_manifest = copy.deepcopy(dict(manifest))
        prepared_manifest["channel_id"] = cid
        if jid and not str(prepared_manifest.get("job_id") or "").strip():
            prepared_manifest["job_id"] = jid
        if effective_profile is None and prepared_manifest.get("render_profile") is not None:
            effective_profile = resolve_character_swap_profile(prepared_manifest.get("render_profile"), strict=True)
        if effective_profile is None:
            effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)
        prepared_manifest["render_profile"] = dict(effective_profile)

        if publish_first:
            publish_result = store.publish_swap_job_manifest(cid, prepared_manifest)
            published_now = True
            jid = str(publish_result["job_id"])
            job_folder_link = str(publish_result.get("job_folder_link") or "")
            manifest_object_path = str(publish_result.get("object_path") or "")
            execution_mode = str((publish_result.get("job") or {}).get("execution_mode") or "full_swap")
        else:
            jid = str(jid or prepared_manifest.get("job_id") or "").strip()
            execution_mode = str(prepared_manifest.get("execution_mode") or "full_swap")

    if not manifest_object_path:
        if not jid:
            raise FilmsValidationError(
                "MISSING_JOB_ID",
                "Select a Character Swap job or bind <Video 1> and <Picture 1> before launching Google Colab.",
                status_code=400,
            )
        loaded_job, _job_prefix, job_folder_link = store.read_swap_job_manifest(cid, jid)
        store.validate_swap_job_assets_on_gcs(loaded_job)
        manifest_object_path = f"channels/{cid}/jobs/{jid}/swap_job.json"
        execution_mode = str(loaded_job.get("execution_mode") or "full_swap")
        if effective_profile is None:
            if loaded_job.get("render_profile") is not None:
                effective_profile = resolve_character_swap_profile(loaded_job.get("render_profile"), strict=True)
            else:
                effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)

    if effective_profile is None:
        effective_profile = resolve_character_swap_profile(get_sticky_render_profile(cid, env=eff_env), strict=True)

    nb_dict, resolved_profile, nb_name, template_path = build_configured_swap_notebook_dict(
        channel_id=cid,
        job_id=jid,
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        render_profile=effective_profile,
        precision=precision,
        hero_steps_override=hero_steps_override,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_episode_notebook(
        nb_dict,
        channel_id=cid,
        episode_id=jid,
        notebook_name=nb_name,
        env=eff_env,
    )
    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    gcs_nb_path = f"channels/{cid}/{nb_name}"
    uploaded_nb = gcs.put_bytes(
        gcs_nb_path,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    watermark_logo_synced = False
    watermark_logo_sync_error: Optional[str] = None
    try:
        wm_sync = store.sync_watermark_logo_to_gcs(repo_dir=repo_dir, env=eff_env)
        watermark_logo_synced = bool(wm_sync.get("synced"))
    except Exception as exc:
        watermark_logo_sync_error = str(exc)
        print(
            f"[platodoom] Warning: failed to sync watermark logo to GCS studio_assets/platodoom_logo.png: {exc}",
            file=sys.stderr,
        )

    download_url = (
        f"/api/channels/{urllib.parse.quote(cid, safe='')}"
        f"/notebooks/{urllib.parse.quote(jid, safe='')}"
        f"/{urllib.parse.quote(nb_name, safe='')}"
    )

    gcs_nb_uri = str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{gcs_nb_path}")
    colab_url = ""
    drive_file_id: Optional[str] = None
    drive_folder_name: Optional[str] = None
    drive_notebook_name: Optional[str] = None
    drive_sync_mode = "skipped"

    if sync_to_drive:
        drive_filename = _build_drive_launcher_filename(nb_name, cid, jid)
        sync_callable = drive_sync_fn or sync_notebook_shell_to_drive
        try:
            drive_res = sync_callable(
                nb_bytes,
                drive_filename=drive_filename,
                config=config,
                env=eff_env,
            )
        except FilmsError as exc:
            merged_details = dict(exc.details) if isinstance(exc.details, Mapping) else {}
            merged_details.update(
                {
                    "channel_id": cid,
                    "job_id": jid,
                    "episode_id": jid,
                    "published": published_now,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                    "job_folder_link": job_folder_link,
                }
            )
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=merged_details) from exc
        colab_url = str((drive_res or {}).get("colab_url") or "").strip()
        if not colab_url or "#create=true" in colab_url:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Drive notebook sync for '{drive_filename}' did not return a valid Colab URL.",
                status_code=502,
                details={"download_url": download_url, "job_id": jid, "notebook_name": nb_name},
            )
        drive_file_id = str((drive_res or {}).get("file_id") or "").strip() or None
        drive_folder_name = str((drive_res or {}).get("folder_name") or DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        drive_notebook_name = str((drive_res or {}).get("name") or drive_filename)
        drive_sync_mode = str((drive_res or {}).get("mode") or "create")

    return {
        "ok": True,
        "storage_backend": "gcs",
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "job_id": jid,
        "episode_id": jid,
        "execution_mode": execution_mode,
        "published": published_now,
        "publish_result": publish_result,
        "render_profile": resolved_profile,
        "notebook_name": nb_name,
        "backing_notebook": resolved_profile["backing_notebook"],
        "template_path": template_path,
        "gcs_notebook_object_path": gcs_nb_path,
        "gcs_notebook_uri": gcs_nb_uri,
        "colab_url": colab_url,
        "drive_file_id": drive_file_id,
        "drive_folder_name": drive_folder_name,
        "drive_notebook_name": drive_notebook_name,
        "drive_sync_mode": drive_sync_mode,
        "download_url": download_url,
        "web_view_link": store.gcs_console_object_url(gcs_nb_path),
        "job_folder_link": job_folder_link,
        "episode_folder_link": job_folder_link,
        "manifest_object_path": manifest_object_path,
        "local_notebook_path": str(local_nb_path),
        "watermark_logo_synced": watermark_logo_synced,
        "watermark_logo_sync_error": watermark_logo_sync_error,
    }


# ---------------------------------------------------------------------------
# Per-Run Cancelable Selenium Auto-Run Manager
# ---------------------------------------------------------------------------
_AUTORUN_LOCK = threading.Lock()
_ACTIVE_CANCEL_EVENT: Optional[threading.Event] = None
_ACTIVE_WORKER_THREAD: Optional[threading.Thread] = None
_AUTORUN_STATE: Dict[str, Any] = {
    "run_id": "",
    "active": False,
    "state": "idle",
    "mode": "",
    "channel_id": "",
    "channel_kind": "",
    "episode_id": "",
    "job_id": "",
    "execution_mode": "",
    "profile_id": DEFAULT_RENDER_PROFILE_ID,
    "profile_label": "",
    "notebook_name": "",
    "colab_url": "",
    "download_url": "",
    "episode_folder_link": "",
    "job_folder_link": "",
    "cell_current": 0,
    "cell_total": 0,
    "kernel_state": "",
    "message": "Idle",
    "error": None,
    "output_tail": "",
    "started_at": "",
    "updated_at": "",
    "finished_at": "",
}


def get_episode_colab_autorun_status() -> Dict[str, Any]:
    with _AUTORUN_LOCK:
        return dict(_AUTORUN_STATE)


def _update_autorun_state(run_id: str, **updates: Any) -> bool:
    with _AUTORUN_LOCK:
        if run_id and _AUTORUN_STATE.get("run_id") != run_id:
            return False
        _AUTORUN_STATE.update(updates)
        _AUTORUN_STATE["updated_at"] = _utc_now_iso()
        return True


def stop_episode_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]:
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD
    with _AUTORUN_LOCK:
        ev = _ACTIVE_CANCEL_EVENT
        worker = _ACTIVE_WORKER_THREAD
        if ev is not None:
            ev.set()
        if _AUTORUN_STATE.get("active"):
            _AUTORUN_STATE["state"] = "stopping"
            _AUTORUN_STATE["message"] = "Stopping Colab auto-run and closing browser session..."
            _AUTORUN_STATE["updated_at"] = _utc_now_iso()
    if wait_sec > 0 and worker is not None and worker.is_alive():
        worker.join(timeout=float(wait_sec))
    return get_episode_colab_autorun_status()


def _import_provision_colab_helpers() -> Any:
    try:
        from scripts import provision_colab_serving as pcs
        return pcs
    except Exception:
        runtime_root = str(os.environ.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
        pkg_root = str(Path(__file__).resolve().parent.parent)
        for cand in (runtime_root, pkg_root):
            if cand and cand not in sys.path:
                sys.path.insert(0, cand)
        from scripts import provision_colab_serving as pcs
        return pcs


def _preflight_autorun_environment() -> Tuple[Any, str]:
    """
    Verifies Selenium, local Chromium/Brave binary, and Colab browser login profile
    synchronously BEFORE spawning the background Auto-Run worker so setup issues
    fail fast with clear HTTP 503 messages.
    """
    try:
        import selenium  # noqa: F401
    except ImportError as exc:
        raise FilmsError(
            "SELENIUM_UNAVAILABLE",
            (
                "Python 'selenium' package is not installed in this runtime. "
                "Install selenium (`pip install selenium`) or click 'Open in Colab ↗' to run in your regular browser."
            ),
            status_code=503,
        ) from exc

    pcs = _import_provision_colab_helpers()
    detected_browser = pcs._detect_chromium_browser_binary()
    if not detected_browser:
        raise FilmsError(
            "BROWSER_UNAVAILABLE",
            (
                "No Chromium/Brave/Chrome browser binary was found for Colab Auto-Run. "
                "Click 'Open in Colab ↗' to launch in your regular browser."
            ),
            status_code=503,
        )

    if not pcs._has_colab_auth_mock_profile():
        raise FilmsError(
            "COLAB_BROWSER_AUTH_REQUIRED",
            (
                "No saved Google Colab browser login profile was found (~/.mcp-colab/chrome_profiles/colab_auth_mock). "
                "Run `platodoom auth` to sign into Google Colab for Auto-Run, or click 'Open in Colab ↗' to run in your regular browser."
            ),
            status_code=503,
        )

    return pcs, str(detected_browser)


def _run_selenium_colab_episode_worker(
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    max_runtime_sec: float = 5400.0,
    gpu_session_id: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    boot_tracker: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Background worker that opens the staged notebook in Brave/Chrome via Selenium,
    waits for Colab cells to hydrate (falling back to local `.ipynb` upload if
    Drive URL access is mismatched), triggers `Run All`, auto-confirms Drive mount
    prompts, and streams cell execution progress until `PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON`
    receipt completion, cell completion, error, or cancellation.
    """
    driver = None
    final_state = "failed"
    observed_receipt: Optional[Dict[str, Any]] = None
    receipt_first_seen_mono: Optional[float] = None
    boot_triggered = False
    eff_gpu_sid = gpu_session_id or (str(staged.get("gpu_lock_session_id") or "").strip() or None)
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService

        pcs = _import_provision_colab_helpers()
        cid = str(staged.get("channel_id") or "knightcore")
        colab_url = str(staged.get("colab_url") or "")
        local_nb = Path(str(staged.get("local_notebook_path") or ""))
        nb_name = str(staged.get("notebook_name") or "episode.ipynb")

        _update_autorun_state(
            run_id,
            state="launching",
            message=f"Starting Brave/Chrome session for {nb_name}...",
        )

        project_root = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        profile_dir = pcs._sync_headless_browser_profile(project_root, session_slug=f"films_{cid}")

        options = webdriver.ChromeOptions()
        detected_browser = pcs._detect_chromium_browser_binary()
        if detected_browser:
            options.binary_location = detected_browser
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,960")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        cd_bin = pcs._resolve_chromedriver_executable()
        if cd_bin:
            driver = webdriver.Chrome(service=ChromeService(executable_path=cd_bin), options=options)
        else:
            driver = webdriver.Chrome(options=options)

        if cancel_event.is_set():
            final_state = "stopped"
            return {"ok": False, "state": "stopped", "receipt": observed_receipt, "boot_triggered": boot_triggered}

        _update_autorun_state(
            run_id,
            state="opening",
            message=f"Uploading stamped {nb_name} directly into Google Colab (zero Drive OAuth)...",
        )
        if not local_nb.is_file():
            raise RuntimeError(f"Locally staged notebook '{local_nb}' is missing.")

        code_cell_count = 0
        uploaded_ok = bool(pcs._upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=30.0))
        if uploaded_ok:
            hydrate_deadline = time.time() + 25.0
            while time.time() < hydrate_deadline:
                if cancel_event.is_set():
                    final_state = "stopped"
                    return {"ok": False, "state": "stopped", "receipt": observed_receipt, "boot_triggered": boot_triggered}
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url:
                    raise RuntimeError(
                        "Google Colab redirected to sign-in (accounts.google.com). "
                        "Run `platodoom auth` to refresh your Colab browser session, or use 'Open in Colab ↗'."
                    )
                try:
                    info = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                    code_cell_count = int(info.get("codeCells") or 0)
                    if code_cell_count >= 3:
                        cur_u = str(info.get("url") or cur_url)
                        if cur_u:
                            _update_autorun_state(run_id, colab_url=cur_u)
                        break
                except Exception:
                    pass
                cancel_event.wait(1.0)

        if code_cell_count < 3:
            raise RuntimeError(
                f"Colab did not finish loading '{nb_name}' code cells (detected {code_cell_count} code cells). "
                "Verify your Colab login (`platodoom auth`) or click 'Open in Colab ↗' to upload manually."
            )

        _update_autorun_state(
            run_id,
            state="triggering",
            cell_total=code_cell_count,
            message=f"Loaded {code_cell_count} code cells in {nb_name}. Triggering Run All...",
        )

        # Trigger Run All with verified boolean return (up to 3 attempts)
        triggered = False
        for attempt in range(1, 4):
            if cancel_event.is_set():
                final_state = "stopped"
                return {"ok": False, "state": "stopped", "receipt": observed_receipt, "boot_triggered": boot_triggered}
            try:
                res = driver.execute_script(pcs.COLAB_RUN_ALL_JS)
                if bool(res):
                    triggered = True
                    break
            except Exception:
                pass
            cancel_event.wait(2.0)

        if not triggered:
            raise RuntimeError(
                f"Opened '{nb_name}' in Colab, but Run All could not be triggered automatically. "
                "Click 'Open in Colab ↗' or trigger Runtime -> Run all in Colab."
            )

        boot_triggered = True
        if isinstance(boot_tracker, dict):
            boot_tracker["boot_triggered"] = True

        run_started_mono = time.time()
        last_keepalive_mono = run_started_mono
        _update_autorun_state(
            run_id,
            state="running",
            cell_current=1,
            cell_total=code_cell_count,
            message=f"Run All triggered on {nb_name} (Cell 1/{code_cell_count})...",
        )

        # Monitor live execution until completion, failure, cancellation, or max runtime
        while time.time() - run_started_mono < float(max_runtime_sec):
            if cancel_event.wait(2.5):
                final_state = "stopped"
                return {"ok": False, "state": "stopped", "receipt": observed_receipt, "boot_triggered": boot_triggered}

            # Auto-click Colab "Run anyway" trust dialogs in Shadow DOM (zero Drive mount dialogs)
            try:
                clicked = driver.execute_script(COLAB_AUTO_CONFIRM_DIALOGS_JS)
                if clicked:
                    _update_autorun_state(
                        run_id,
                        message=f"Auto-confirmed Colab dialog ('{clicked}')...",
                    )
            except Exception:
                pass

            try:
                dom = driver.execute_script(pcs.COLAB_DOM_INSPECT_JS) or {}
            except Exception as exc:
                if observed_receipt is not None:
                    break
                raise RuntimeError(f"Lost connection to Colab browser window: {exc}") from exc

            kernel_state = str(dom.get("kernelState") or "")
            active_idx = int(dom.get("activeIdx") if dom.get("activeIdx") is not None else -1)
            completed_count = int(dom.get("completedCount") or 0)
            cell_errors = [str(e) for e in (dom.get("cellErrors") or []) if str(e).strip()]
            dialog_errors = [str(e) for e in (dom.get("dialogErrors") or []) if str(e).strip()]
            outage_banners = [str(e) for e in (dom.get("outageBanners") or []) if str(e).strip()]
            session_limit_dialogs = [str(e) for e in (dom.get("sessionLimitDialogs") or []) if str(e).strip()]
            combined_out = str(dom.get("combinedOutput") or "")
            output_tail = combined_out[-1600:] if combined_out else ""

            # 1. Receipt-First Check BEFORE evaluating dialogErrors (`runtime.unassign()` disconnect modal)
            parsed_receipt = parse_direct_studio_receipt_from_output(combined_out)
            if parsed_receipt is not None:
                observed_receipt = parsed_receipt
                if isinstance(boot_tracker, dict):
                    boot_tracker["receipt"] = dict(observed_receipt)
                if receipt_first_seen_mono is None:
                    receipt_first_seen_mono = time.time()
                disconnected_after_receipt = bool(dialog_errors) or (
                    kernel_state.lower() in ("disconnected", "not connected", "idle", "")
                    and (time.time() - receipt_first_seen_mono >= 3.0)
                )
                if bool(observed_receipt.get("unassign_invoked")) or disconnected_after_receipt:
                    final_state = "completed"
                    done_msg = (
                        f"Direct Studio run completed ({nb_name}; receipt verified, "
                        f"unassign_invoked={bool(observed_receipt.get('unassign_invoked'))})."
                    )
                    _update_autorun_state(
                        run_id,
                        active=False,
                        state="completed",
                        cell_current=code_cell_count,
                        cell_total=code_cell_count,
                        kernel_state=kernel_state,
                        output_tail=output_tail,
                        receipt=dict(observed_receipt),
                        error=None,
                        message=done_msg,
                        finished_at=_utc_now_iso(),
                    )
                    return {
                        "ok": True,
                        "state": "completed",
                        "receipt": dict(observed_receipt),
                        "boot_triggered": boot_triggered,
                    }

            try:
                cinfo = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                detected_total = int(cinfo.get("codeCells") or 0)
                if detected_total >= 3:
                    code_cell_count = detected_total
            except Exception:
                pass

            if observed_receipt is None:
                if cell_errors:
                    raise RuntimeError(f"Colab notebook error: {cell_errors[0]}")
                if session_limit_dialogs:
                    raise RuntimeError(f"Colab session limit reached: {session_limit_dialogs[0][:240]}")
                if outage_banners:
                    raise RuntimeError(f"Colab runtime provisioning error: {outage_banners[0][:240]}")
                if dialog_errors:
                    raise RuntimeError(f"Colab runtime error: {dialog_errors[0][:240]}")

            elapsed = time.time() - run_started_mono
            if (
                elapsed >= 15.0
                and code_cell_count >= 3
                and completed_count >= code_cell_count
                and active_idx == -1
            ):
                final_state = "completed"
                if str(staged.get("channel_kind") or "") == CHANNEL_KIND_CHARACTER_SWAP:
                    exec_mode = str(staged.get("execution_mode") or "full_swap")
                    done_msg = (
                        f"Colab SAM Mask Preview completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Mask preview saved to GCS."
                        if exec_mode == "mask_preview_only"
                        else f"Colab Character Swap completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Swapped video, web proxy, poster & feed catalog saved to GCS."
                    )
                else:
                    done_msg = (
                        f"Colab render completed ({code_cell_count}/{code_cell_count} cells)! "
                        "Videos saved to GCS & published to feed catalog."
                    )
                _update_autorun_state(
                    run_id,
                    active=False,
                    state="completed",
                    cell_current=code_cell_count,
                    cell_total=code_cell_count,
                    kernel_state=kernel_state,
                    output_tail=output_tail,
                    error=None,
                    message=done_msg,
                    finished_at=_utc_now_iso(),
                )
                return {
                    "ok": True,
                    "state": "completed",
                    "receipt": observed_receipt,
                    "boot_triggered": boot_triggered,
                }

            display_cell = (active_idx + 1) if active_idx >= 0 else max(1, min(completed_count + 1, code_cell_count))
            k_suffix = f" | kernel: {kernel_state}" if kernel_state else ""
            status_msg = (
                f"Running Cell {display_cell}/{code_cell_count} "
                f"({completed_count} done{k_suffix})..."
            )

            _update_autorun_state(
                run_id,
                state="running",
                cell_current=display_cell,
                cell_total=code_cell_count,
                kernel_state=kernel_state,
                output_tail=output_tail,
                message=status_msg,
            )

            if time.time() - last_keepalive_mono >= 20.0:
                try:
                    driver.execute_script(pcs.COLAB_KEEPALIVE_PING_JS)
                except Exception:
                    pass
                _heartbeat_films_gpu_lock(eff_gpu_sid, remote_state_ref=DIRECT_STUDIO_ACTIVE_PATH, env=env)
                last_keepalive_mono = time.time()

        if observed_receipt is not None:
            final_state = "completed"
            _update_autorun_state(
                run_id,
                active=False,
                state="completed",
                receipt=dict(observed_receipt),
                error=None,
                message=f"Direct Studio run completed ({nb_name}; receipt verified).",
                finished_at=_utc_now_iso(),
            )
            return {
                "ok": True,
                "state": "completed",
                "receipt": dict(observed_receipt),
                "boot_triggered": boot_triggered,
            }

        raise RuntimeError(
            f"Colab Auto-Run exceeded the {int(max_runtime_sec // 60)}-minute monitor timeout. "
            "Check GCS or open the Colab URL directly to inspect progress."
        )

    except Exception as exc:
        final_state = "failed"
        _update_autorun_state(
            run_id,
            active=False,
            state="failed",
            error=str(exc),
            message=f"Auto-Run failed: {exc}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "state": "failed",
            "error": str(exc),
            "receipt": observed_receipt,
            "boot_triggered": boot_triggered,
        }
    finally:
        if driver is not None:
            if final_state == "failed":
                try:
                    driver.execute_script(pcs.COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
            try:
                driver.quit()
            except Exception:
                pass
        if final_state == "stopped":
            _update_autorun_state(
                run_id,
                active=False,
                state="stopped",
                error=None,
                message="Colab Auto-Run stopped by operator.",
                finished_at=_utc_now_iso(),
            )


def launch_episode_on_colab(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    mode: str = "open_tab",
    episode_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    reroll_clip: int = 0,
    publish_first: bool = True,
    headless: bool = False,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    adopt_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY` HTTP 409)
    BEFORE any preflight, staging, Drive sync, or browser boot (zero silent preemption),
    then stages and launches the configured Direct Studio Episode notebook in `open_tab`
    or `autorun` mode.
    """
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    gcs = store._gcs()

    # Resolve expected notebook name upfront (0 GCS/Drive calls) for Plane 4 metadata
    est_nb_name = "MiniMax_H3_Prompt_Lab_Turbo8.ipynb"
    try:
        rp_src = render_profile
        if rp_src is None and isinstance(manifest, Mapping):
            rp_src = manifest.get("render_profile")
        if isinstance(rp_src, Mapping):
            est_rp = resolve_render_profile(
                profile_id=rp_src.get("profile_id") or rp_src.get("render_profile_id"),
                workflow_mode=rp_src.get("workflow_mode"),
                channel_kind=CHANNEL_KIND_REF2VA,
                strict=False,
            )
            est_nb_name = str(est_rp.get("notebook_name") or est_nb_name)
        elif isinstance(rp_src, str) and rp_src.strip():
            est_rp = resolve_render_profile(rp_src.strip(), channel_kind=CHANNEL_KIND_REF2VA, strict=False)
            est_nb_name = str(est_rp.get("notebook_name") or est_nb_name)
        else:
            est_nb_name = str(get_sticky_render_profile(cid, env=eff_env).get("notebook_name") or est_nb_name)
    except Exception:
        pass

    target_ep_hint = str(episode_id or (manifest.get("episode_id") if isinstance(manifest, Mapping) else "") or "").strip() or None

    # Mandatory 4-Plane 1-GPU Exclusivity Lock BEFORE preflight, staging, Drive sync, or browser boot!
    gpu_lock_res = _acquire_films_gpu_lock(
        owner_entrypoint="launch_episode_on_colab",
        notebook_name=est_nb_name,
        launch_mode=eff_mode,
        phase="direct_episode",
        channel_id=cid,
        target_id=target_ep_hint,
        remote_state_ref=DIRECT_STUDIO_ACTIVE_PATH,
        gcs=gcs,
        env=eff_env,
        config=config,
        adopt_session_id=adopt_gpu_session_id,
        health_probe_fn=health_probe_fn,
    )
    gpu_session_id = str(gpu_lock_res["session_id"])

    try:
        # Pre-flight Auto-Run dependencies AFTER 4-Plane Lock, BEFORE staging if running real Selenium worker
        if eff_mode == "autorun" and worker_fn is None:
            _preflight_autorun_environment()

        staged = stage_episode_colab_notebook(
            store,
            cid,
            episode_id=episode_id,
            manifest=manifest,
            render_profile=render_profile,
            reroll_clip=reroll_clip,
            publish_first=publish_first,
            sync_to_drive=(eff_mode == "open_tab"),
            drive_sync_fn=drive_sync_fn,
            config=config,
            repo_dir=repo_dir,
            env=eff_env,
        )
    except Exception:
        if not gpu_lock_res.get("adopted"):
            _release_films_gpu_lock(
                gpu_session_id,
                pre_boot_abort=True,
                reason="launch_episode_pre_boot_abort",
                env=eff_env,
            )
        raise

    staged["gpu_lock_session_id"] = gpu_session_id
    rp = staged["render_profile"]
    rp_label = str(rp.get("display_label") or rp.get("short_label") or rp.get("profile_id") or "")
    now_iso = _utc_now_iso()

    if eff_mode == "open_tab":
        with _AUTORUN_LOCK:
            if not _AUTORUN_STATE.get("active"):
                _AUTORUN_STATE.update(
                    {
                        "run_id": f"tab_{secrets.token_hex(4)}",
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "channel_id": staged["channel_id"],
                        "channel_kind": CHANNEL_KIND_REF2VA,
                        "episode_id": staged["episode_id"],
                        "job_id": "",
                        "execution_mode": "",
                        "profile_id": rp["profile_id"],
                        "profile_label": rp_label,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged.get("download_url", ""),
                        "episode_folder_link": staged["episode_folder_link"],
                        "job_folder_link": "",
                        "cell_current": 0,
                        "cell_total": 0,
                        "kernel_state": "",
                        "message": (
                            f"Synced {staged['notebook_name']} ({rp_label}) for {staged['episode_id']} to Google Drive. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "output_tail": "",
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "gpu_lock_session_id": gpu_session_id,
            "staged": staged,
            "colab_url": staged["colab_url"],
            "drive_file_id": staged.get("drive_file_id"),
            "download_url": staged.get("download_url", ""),
            "episode_id": staged["episode_id"],
            "notebook_name": staged["notebook_name"],
            "render_profile": rp,
            "autorun": get_episode_colab_autorun_status(),
        }

    run_id = f"run_{secrets.token_hex(6)}"
    cancel_event = threading.Event()
    is_real_worker = worker_fn is None
    target_fn = worker_fn if worker_fn is not None else _run_selenium_colab_episode_worker
    boot_tracker: Dict[str, Any] = {"boot_triggered": False, "receipt": None}

    def _run_episode_worker_with_lock() -> None:
        res: Any = None
        try:
            call_kwargs: Dict[str, Any] = {"headless": bool(headless), "repo_dir": repo_dir}
            if is_real_worker:
                call_kwargs.update(
                    {
                        "gpu_session_id": gpu_session_id,
                        "env": eff_env,
                        "boot_tracker": boot_tracker,
                    }
                )
            res = target_fn(run_id, cancel_event, staged, **call_kwargs)
        except Exception as exc:
            _update_autorun_state(
                run_id,
                active=False,
                state="failed",
                error=str(exc),
                message=f"Auto-Run failed: {exc}",
                finished_at=_utc_now_iso(),
            )
        finally:
            if not gpu_lock_res.get("adopted"):
                rec_out = (
                    res.get("receipt")
                    if isinstance(res, Mapping) and isinstance(res.get("receipt"), Mapping)
                    else boot_tracker.get("receipt")
                )
                term_ok = bool(isinstance(rec_out, Mapping) and rec_out.get("unassign_invoked") is True)
                pre_abort = bool(is_real_worker and not boot_tracker.get("boot_triggered"))
                _release_films_gpu_lock(
                    gpu_session_id,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason="launch_episode_worker_exit",
                    gcs=gcs,
                    env=eff_env,
                    config=config,
                    health_probe_fn=health_probe_fn,
                )

    with _AUTORUN_LOCK:
        _ACTIVE_CANCEL_EVENT = cancel_event
        _AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "channel_id": staged["channel_id"],
                "channel_kind": CHANNEL_KIND_REF2VA,
                "episode_id": staged["episode_id"],
                "job_id": "",
                "execution_mode": "",
                "profile_id": rp["profile_id"],
                "profile_label": rp_label,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged.get("download_url", ""),
                "episode_folder_link": staged["episode_folder_link"],
                "job_folder_link": "",
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']} ({rp_label}) for {staged['episode_id']}. Launching Colab Auto-Run...",
                "error": None,
                "output_tail": "",
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )
        worker = threading.Thread(
            target=_run_episode_worker_with_lock,
            name=f"films-colab-{run_id}",
            daemon=True,
        )
        _ACTIVE_WORKER_THREAD = worker
        worker.start()

    return {
        "ok": True,
        "mode": "autorun",
        "gpu_lock_session_id": gpu_session_id,
        "staged": staged,
        "colab_url": staged["colab_url"],
        "download_url": staged.get("download_url", ""),
        "episode_id": staged["episode_id"],
        "notebook_name": staged["notebook_name"],
        "render_profile": rp,
        "autorun": get_episode_colab_autorun_status(),
    }


def launch_swap_on_colab(
    store: ChannelGCSStore,
    channel_id: str,
    *,
    mode: str = "open_tab",
    job_id: Optional[str] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    render_profile: Any = None,
    precision: str = "auto",
    hero_steps_override: int = 0,
    publish_first: bool = True,
    headless: bool = False,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    adopt_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY` HTTP 409)
    BEFORE any preflight, staging, Drive sync, or browser boot (zero silent preemption),
    then stages and launches `MiniMax_H3_Character_Swap.ipynb` in `open_tab` or `autorun` mode.
    """
    global _ACTIVE_CANCEL_EVENT, _ACTIVE_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else store._eff_env()
    gcs = store._gcs()
    target_job_hint = str(job_id or (manifest.get("job_id") if isinstance(manifest, Mapping) else "") or "").strip() or None

    # Mandatory 4-Plane 1-GPU Exclusivity Lock BEFORE preflight, staging, Drive sync, or browser boot!
    gpu_lock_res = _acquire_films_gpu_lock(
        owner_entrypoint="launch_swap_on_colab",
        notebook_name=CHARACTER_SWAP_NOTEBOOK_NAME,
        launch_mode=eff_mode,
        phase="direct_swap",
        channel_id=cid,
        target_id=target_job_hint,
        remote_state_ref=DIRECT_STUDIO_ACTIVE_PATH,
        gcs=gcs,
        env=eff_env,
        config=config,
        adopt_session_id=adopt_gpu_session_id,
        health_probe_fn=health_probe_fn,
    )
    gpu_session_id = str(gpu_lock_res["session_id"])

    try:
        if eff_mode == "autorun" and worker_fn is None:
            _preflight_autorun_environment()

        staged = stage_swap_colab_notebook(
            store,
            cid,
            job_id=job_id,
            manifest=manifest,
            render_profile=render_profile,
            precision=precision,
            hero_steps_override=hero_steps_override,
            publish_first=publish_first,
            sync_to_drive=(eff_mode == "open_tab"),
            drive_sync_fn=drive_sync_fn,
            config=config,
            repo_dir=repo_dir,
            env=eff_env,
        )
    except Exception:
        if not gpu_lock_res.get("adopted"):
            _release_films_gpu_lock(
                gpu_session_id,
                pre_boot_abort=True,
                reason="launch_swap_pre_boot_abort",
                env=eff_env,
            )
        raise

    staged["gpu_lock_session_id"] = gpu_session_id
    rp = staged["render_profile"]
    rp_label = str(rp.get("display_label") or rp.get("short_label") or rp.get("profile_id") or "")
    exec_mode = str(staged.get("execution_mode") or "full_swap")
    exec_tag = "Mask Preview Only" if exec_mode == "mask_preview_only" else rp_label
    now_iso = _utc_now_iso()

    if eff_mode == "open_tab":
        with _AUTORUN_LOCK:
            if not _AUTORUN_STATE.get("active"):
                _AUTORUN_STATE.update(
                    {
                        "run_id": f"tab_{secrets.token_hex(4)}",
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "channel_id": staged["channel_id"],
                        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                        "episode_id": staged["job_id"],
                        "job_id": staged["job_id"],
                        "execution_mode": exec_mode,
                        "profile_id": rp["profile_id"],
                        "profile_label": rp_label,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged.get("download_url", ""),
                        "episode_folder_link": staged["job_folder_link"],
                        "job_folder_link": staged["job_folder_link"],
                        "cell_current": 0,
                        "cell_total": 0,
                        "kernel_state": "",
                        "message": (
                            f"Synced {staged['notebook_name']} ({exec_tag}) for {staged['job_id']} to Google Drive. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "output_tail": "",
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "gpu_lock_session_id": gpu_session_id,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "staged": staged,
            "colab_url": staged["colab_url"],
            "drive_file_id": staged.get("drive_file_id"),
            "download_url": staged.get("download_url", ""),
            "job_id": staged["job_id"],
            "episode_id": staged["job_id"],
            "execution_mode": exec_mode,
            "notebook_name": staged["notebook_name"],
            "render_profile": rp,
            "autorun": get_episode_colab_autorun_status(),
        }

    run_id = f"run_{secrets.token_hex(6)}"
    cancel_event = threading.Event()
    is_real_worker = worker_fn is None
    target_fn = worker_fn if worker_fn is not None else _run_selenium_colab_episode_worker
    boot_tracker: Dict[str, Any] = {"boot_triggered": False, "receipt": None}

    def _run_swap_worker_with_lock() -> None:
        res: Any = None
        try:
            call_kwargs: Dict[str, Any] = {
                "headless": bool(headless),
                "repo_dir": repo_dir,
                "max_runtime_sec": 5400.0,
            }
            if is_real_worker:
                call_kwargs.update(
                    {
                        "gpu_session_id": gpu_session_id,
                        "env": eff_env,
                        "boot_tracker": boot_tracker,
                    }
                )
            res = target_fn(run_id, cancel_event, staged, **call_kwargs)
        except Exception as exc:
            _update_autorun_state(
                run_id,
                active=False,
                state="failed",
                error=str(exc),
                message=f"Auto-Run failed: {exc}",
                finished_at=_utc_now_iso(),
            )
        finally:
            if not gpu_lock_res.get("adopted"):
                rec_out = (
                    res.get("receipt")
                    if isinstance(res, Mapping) and isinstance(res.get("receipt"), Mapping)
                    else boot_tracker.get("receipt")
                )
                term_ok = bool(isinstance(rec_out, Mapping) and rec_out.get("unassign_invoked") is True)
                pre_abort = bool(is_real_worker and not boot_tracker.get("boot_triggered"))
                _release_films_gpu_lock(
                    gpu_session_id,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason="launch_swap_worker_exit",
                    gcs=gcs,
                    env=eff_env,
                    config=config,
                    health_probe_fn=health_probe_fn,
                )

    with _AUTORUN_LOCK:
        _ACTIVE_CANCEL_EVENT = cancel_event
        _AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "channel_id": staged["channel_id"],
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "episode_id": staged["job_id"],
                "job_id": staged["job_id"],
                "execution_mode": exec_mode,
                "profile_id": rp["profile_id"],
                "profile_label": rp_label,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged.get("download_url", ""),
                "episode_folder_link": staged["job_folder_link"],
                "job_folder_link": staged["job_folder_link"],
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']} ({exec_tag}) for {staged['job_id']}. Launching Colab Auto-Run...",
                "error": None,
                "output_tail": "",
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )
        worker = threading.Thread(
            target=_run_swap_worker_with_lock,
            name=f"films-colab-swap-{run_id}",
            daemon=True,
        )
        _ACTIVE_WORKER_THREAD = worker
        worker.start()

    return {
        "ok": True,
        "mode": "autorun",
        "gpu_lock_session_id": gpu_session_id,
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "staged": staged,
        "colab_url": staged["colab_url"],
        "download_url": staged.get("download_url", ""),
        "job_id": staged["job_id"],
        "episode_id": staged["job_id"],
        "execution_mode": exec_mode,
        "notebook_name": staged["notebook_name"],
        "render_profile": rp,
        "autorun": get_episode_colab_autorun_status(),
    }


# ---------------------------------------------------------------------------
# Dedicated Warm FIFO Batch Notebook Staging, Receipt-First Selenium Monitor
# & Smart Conditional Launcher (Strictly Isolated from Direct Studio Runs)
# ---------------------------------------------------------------------------
EPISODE_BATCH_NOTEBOOK_NAME: str = "MiniMax_H3_Episode_Batch.ipynb"
EPISODE_BATCH_BACKING_NOTEBOOK: str = "notebooks/MiniMax_H3_Episode_Batch.ipynb"
CHARACTER_SWAP_BATCH_NOTEBOOK_NAME: str = "MiniMax_H3_Character_Swap_Batch.ipynb"
CHARACTER_SWAP_BATCH_BACKING_NOTEBOOK: str = "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"
VALID_BATCH_QUEUE_KINDS: Tuple[str, ...] = ("episodes", "swap")

DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 45.0
MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 30.0
MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 60.0
DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS: int = 3
BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE: str = "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"
SUPERVISOR_ACTIVE_STATES: frozenset[str] = frozenset(
    {"LAUNCHING_SESSION", "DRAINING_ACTIVE", "COOLDOWN"}
)

BATCH_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_BATCH_RECEIPT_JSON:(\{[^\r\n]+\})")

_BATCH_LAUNCH_MUTEX = threading.Lock()
_BATCH_AUTORUN_LOCK = threading.Lock()
_BATCH_CANCEL_EVENTS: Dict[str, threading.Event] = {}
_BATCH_COOLDOWN_WAKE_EVENTS: Dict[str, threading.Event] = {}
_BATCH_WORKER_THREADS: Dict[str, threading.Thread] = {}
_BATCH_SUPERVISOR_TIMERS: Dict[str, Dict[str, float]] = {
    "episodes": {"session_started_mono": 0.0, "cooldown_deadline_mono": 0.0},
    "swap": {"session_started_mono": 0.0, "cooldown_deadline_mono": 0.0},
}
_BATCH_SEQUENCE_CANCEL_EVENT: Optional[threading.Event] = None
_BATCH_SEQUENCE_THREAD: Optional[threading.Thread] = None


def _new_batch_worker_slot(queue_kind: str) -> Dict[str, Any]:
    nb_name = (
        EPISODE_BATCH_NOTEBOOK_NAME
        if queue_kind == "episodes"
        else CHARACTER_SWAP_BATCH_NOTEBOOK_NAME
    )
    return {
        "run_id": "",
        "queue_kind": queue_kind,
        "worker_id": "",
        "active": False,
        "state": "idle",
        "supervisor_state": "IDLE",
        "auto_continue": False,
        "session_number": 0,
        "session_started_at": "",
        "session_elapsed_sec": 0.0,
        "session_soft_limit_sec": 36000,
        "episodes_completed_this_run": 0,
        "cumulative_episodes_completed": 0,
        "clips_rendered_this_run": 0,
        "cumulative_clips_rendered": 0,
        "consecutive_zero_progress": 0,
        "max_zero_progress_sessions": DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS,
        "circuit_open": False,
        "circuit_breaker_open": False,
        "circuit_reason": None,
        "circuit_breaker_code": None,
        "last_failures": [],
        "last_failure_causes": [],
        "cooldown_sec": DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC,
        "cooldown_remaining_sec": 0.0,
        "next_launch_at": "",
        "active_channel_id": None,
        "active_episode_id": None,
        "active_clip_index": 0,
        "active_clip_total": 0,
        "sessions_history": [],
        "mode": "",
        "notebook_name": nb_name,
        "colab_url": "",
        "download_url": "",
        "preload_turbo_lora": False,
        "cell_current": 0,
        "cell_total": 0,
        "kernel_state": "",
        "message": "Idle",
        "error": None,
        "error_code": None,
        "output_tail": "",
        "receipt": None,
        "started_at": "",
        "updated_at": "",
        "finished_at": "",
    }


_BATCH_AUTORUN_STATE: Dict[str, Any] = {
    "active": False,
    "state": "idle",
    "supervisor_state": "IDLE",
    "auto_continue": False,
    "session_number": 0,
    "session_started_at": "",
    "session_elapsed_sec": 0.0,
    "session_soft_limit_sec": 36000,
    "episodes_completed_this_run": 0,
    "cumulative_episodes_completed": 0,
    "clips_rendered_this_run": 0,
    "cumulative_clips_rendered": 0,
    "consecutive_zero_progress": 0,
    "max_zero_progress_sessions": DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS,
    "circuit_open": False,
    "circuit_breaker_open": False,
    "circuit_reason": None,
    "circuit_breaker_code": None,
    "last_failures": [],
    "last_failure_causes": [],
    "cooldown_sec": DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC,
    "cooldown_remaining_sec": 0.0,
    "next_launch_at": "",
    "active_channel_id": None,
    "active_episode_id": None,
    "active_clip_index": 0,
    "active_clip_total": 0,
    "sessions_history": [],
    "mode": "",
    "noop": False,
    "message": "Idle — click Open Batch in Colab or Auto-Run Batch to drain waiting FIFO queues.",
    "last_demand_ms": 0.0,
    "updated_at": "",
    "workers": {
        "episodes": _new_batch_worker_slot("episodes"),
        "swap": _new_batch_worker_slot("swap"),
    },
}


def _resolve_batch_colab_settings(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    eff_env = env if env is not None else os.environ
    resolved_cfg: Mapping[str, Any] = {}
    if isinstance(config, Mapping):
        resolved_cfg = config
    else:
        try:
            from platodoom.config import resolve_platodoom_config

            resolved_cfg = resolve_platodoom_config(env=eff_env)
        except Exception:
            resolved_cfg = {}

    colab_cfg = resolved_cfg.get("colab") if isinstance(resolved_cfg.get("colab"), Mapping) else {}
    batch_cfg = resolved_cfg.get("batch") if isinstance(resolved_cfg.get("batch"), Mapping) else {}

    def _int_opt(env_key: str, cfg_val: Any, default: int, minimum: int = 1) -> int:
        raw = str(eff_env.get(env_key) or "").strip()
        val = raw if raw else cfg_val
        try:
            return max(minimum, int(val))
        except (TypeError, ValueError):
            return default

    def _float_opt(env_key: str, cfg_val: Any, default: float, minimum: float = 0.5) -> float:
        raw = str(eff_env.get(env_key) or "").strip()
        val = raw if raw else cfg_val
        try:
            return max(minimum, float(val))
        except (TypeError, ValueError):
            return default

    raw_cd = _float_opt(
        "PLATODOOM_BATCH_AUTOCONTINUE_COOLDOWN_SEC",
        batch_cfg.get("auto_continue_cooldown_sec", DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC),
        DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC,
        minimum=MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC,
    )
    clamped_cd = min(MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC, max(MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC, raw_cd))

    return {
        "lease_ttl_sec": _int_opt(
            "PLATODOOM_BATCH_LEASE_TTL_SEC",
            batch_cfg.get("lease_ttl_sec", batch_cfg.get("stale_lease_sec", 900)),
            900,
            minimum=60,
        ),
        "heartbeat_interval_sec": _int_opt(
            "PLATODOOM_BATCH_HEARTBEAT_INTERVAL_SEC",
            batch_cfg.get("heartbeat_interval_sec", 60),
            60,
            minimum=5,
        ),
        "session_soft_limit_sec": _int_opt(
            "PLATODOOM_BATCH_SESSION_SOFT_LIMIT_SEC",
            batch_cfg.get("session_soft_limit_sec", 36000),
            36000,
            minimum=60,
        ),
        "nvme_min_free_gb": _float_opt(
            "PLATODOOM_BATCH_NVME_MIN_FREE_GB",
            batch_cfg.get("nvme_min_free_gb", 15.0),
            15.0,
            minimum=1.0,
        ),
        "max_concurrent_sessions": 1,
        "keepalive_interval_sec": _float_opt(
            "PLATODOOM_COLAB_KEEPALIVE_SEC",
            colab_cfg.get("keepalive_interval_sec", 20.0),
            20.0,
            minimum=5.0,
        ),
        "auto_continue_cooldown_sec": round(clamped_cd, 3),
        "auto_continue_max_zero_progress_sessions": _int_opt(
            "PLATODOOM_BATCH_MAX_ZERO_PROGRESS_SESSIONS",
            batch_cfg.get("auto_continue_max_zero_progress_sessions", DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS),
            DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS,
            minimum=1,
        ),
    }


def resolve_autocontinue_cooldown_sec(
    cooldown_sec: Optional[float] = None,
    *,
    settings: Optional[Mapping[str, Any]] = None,
    allow_short_for_test: bool = False,
) -> float:
    """
    Validates and resolves the bounded Auto-Continue inter-session cooldown (`30–60 s`,
    default `45.0 s`). Fails fast with `INVALID_COOLDOWN_SEC` on out-of-range explicit values.
    """
    if cooldown_sec is None:
        raw_default = (
            settings.get("auto_continue_cooldown_sec", DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC)
            if isinstance(settings, Mapping)
            else DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC
        )
        try:
            val = float(raw_default)
        except (TypeError, ValueError):
            val = DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC
        return round(min(MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC, max(MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC, val)), 3)

    try:
        val = float(cooldown_sec)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "INVALID_COOLDOWN_SEC",
            f"Invalid Auto-Continue cooldown_sec {cooldown_sec!r}; expected a number between 30 and 60 seconds.",
            status_code=400,
        ) from exc

    if val < 0.0 or val > MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC:
        raise FilmsValidationError(
            "INVALID_COOLDOWN_SEC",
            f"Auto-Continue cooldown_sec must be <= {MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC:.0f}s and >= 0s; got {val}.",
            status_code=400,
        )
    if (not allow_short_for_test) and val < MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC:
        raise FilmsValidationError(
            "INVALID_COOLDOWN_SEC",
            (
                f"Auto-Continue cooldown_sec must be between {MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC:.0f} and "
                f"{MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC:.0f} seconds; got {val}."
            ),
            status_code=400,
        )
    return round(val, 3)


def _resolve_batch_supervisor_lock_path(
    queue_kind: str,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    qkind = str(queue_kind or "episodes").strip().lower()
    lock_dir = _resolve_platodoom_home(env=env) / "locks"
    return (lock_dir / f"batch_supervisor_{qkind}.lock").resolve()


def _acquire_batch_supervisor_flock(
    queue_kind: str,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[int]:
    """
    Non-blocking exclusive POSIX advisory lock at `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock`
    (`0o600` file, `0o700` dir) guaranteeing `<= 1` active supervisor per queue across local processes.
    """
    qkind = str(queue_kind or "episodes").strip().lower()
    lock_path = _resolve_batch_supervisor_lock_path(qkind, env=env)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(lock_path.parent), 0o700)
    except OSError:
        pass

    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, OSError) as exc:
        err_no = getattr(exc, "errno", None)
        try:
            os.close(fd)
        except OSError:
            pass
        if isinstance(exc, BlockingIOError) or err_no in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
            return None
        raise

    payload = json.dumps({"pid": os.getpid(), "queue_kind": qkind, "started_at": _utc_now_iso()}) + "\n"
    try:
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, payload.encode("utf-8"))
        os.fsync(fd)
    except OSError:
        pass
    return fd


def _release_batch_supervisor_flock(fd: Optional[int]) -> None:
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def _recompute_aggregate_batch_state_locked() -> None:
    workers = _BATCH_AUTORUN_STATE["workers"]
    ep_w = workers["episodes"]
    sw_w = workers["swap"]
    any_active = bool(ep_w.get("active") or sw_w.get("active"))
    _BATCH_AUTORUN_STATE["active"] = any_active
    _BATCH_AUTORUN_STATE["updated_at"] = _utc_now_iso()

    # Choose primary slot for single-valued telemetry (active episodes > active swap > non-idle episodes > non-idle swap > episodes)
    if ep_w.get("active"):
        primary = ep_w
    elif sw_w.get("active"):
        primary = sw_w
    elif str(ep_w.get("supervisor_state") or "IDLE") != "IDLE":
        primary = ep_w
    elif str(sw_w.get("supervisor_state") or "IDLE") != "IDLE":
        primary = sw_w
    else:
        primary = ep_w

    sv_states = [
        str(ep_w.get("supervisor_state") or "IDLE"),
        str(sw_w.get("supervisor_state") or "IDLE"),
    ]
    if any_active:
        if "DRAINING_ACTIVE" in sv_states:
            agg_sv = "DRAINING_ACTIVE"
        elif "LAUNCHING_SESSION" in sv_states:
            agg_sv = "LAUNCHING_SESSION"
        elif "COOLDOWN" in sv_states:
            agg_sv = "COOLDOWN"
        else:
            agg_sv = str(primary.get("supervisor_state") or "DRAINING_ACTIVE")
    else:
        agg_sv = "IDLE"
        for cand in ("HALTED_CIRCUIT_OPEN", "STOPPED_BY_USER", "PAUSED_BACKLOG_REMAINING", "COMPLETED_EMPTY"):
            if cand in sv_states:
                agg_sv = cand
                break

    ep_eps = int(ep_w.get("episodes_completed_this_run") or 0)
    sw_eps = int(sw_w.get("episodes_completed_this_run") or 0)
    total_eps = ep_eps + sw_eps
    ep_clips = int(ep_w.get("clips_rendered_this_run") or 0)
    sw_clips = int(sw_w.get("clips_rendered_this_run") or 0)
    total_clips = ep_clips + sw_clips

    circuit_slot = (
        ep_w
        if ep_w.get("circuit_open")
        else (sw_w if sw_w.get("circuit_open") else primary)
    )
    circuit_open = bool(ep_w.get("circuit_open") or sw_w.get("circuit_open"))
    circuit_reason = circuit_slot.get("circuit_reason") if circuit_open else None
    circuit_code = (
        circuit_slot.get("circuit_breaker_code") or BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE
        if circuit_open
        else None
    )
    failures_list = list(circuit_slot.get("last_failures") or [])

    _BATCH_AUTORUN_STATE["supervisor_state"] = agg_sv
    _BATCH_AUTORUN_STATE["auto_continue"] = bool(ep_w.get("auto_continue") or sw_w.get("auto_continue"))
    _BATCH_AUTORUN_STATE["session_number"] = int(primary.get("session_number") or 0)
    _BATCH_AUTORUN_STATE["session_started_at"] = str(primary.get("session_started_at") or "")
    _BATCH_AUTORUN_STATE["session_elapsed_sec"] = float(primary.get("session_elapsed_sec") or 0.0)
    _BATCH_AUTORUN_STATE["session_soft_limit_sec"] = int(primary.get("session_soft_limit_sec") or 36000)
    _BATCH_AUTORUN_STATE["episodes_completed_this_run"] = total_eps
    _BATCH_AUTORUN_STATE["cumulative_episodes_completed"] = total_eps
    _BATCH_AUTORUN_STATE["clips_rendered_this_run"] = total_clips
    _BATCH_AUTORUN_STATE["cumulative_clips_rendered"] = total_clips
    _BATCH_AUTORUN_STATE["consecutive_zero_progress"] = max(
        int(ep_w.get("consecutive_zero_progress") or 0),
        int(sw_w.get("consecutive_zero_progress") or 0),
    )
    _BATCH_AUTORUN_STATE["max_zero_progress_sessions"] = int(
        primary.get("max_zero_progress_sessions") or DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS
    )
    _BATCH_AUTORUN_STATE["circuit_open"] = circuit_open
    _BATCH_AUTORUN_STATE["circuit_breaker_open"] = circuit_open
    _BATCH_AUTORUN_STATE["circuit_reason"] = circuit_reason
    _BATCH_AUTORUN_STATE["circuit_breaker_code"] = circuit_code
    _BATCH_AUTORUN_STATE["last_failures"] = failures_list
    _BATCH_AUTORUN_STATE["last_failure_causes"] = list(failures_list)
    _BATCH_AUTORUN_STATE["cooldown_sec"] = float(primary.get("cooldown_sec") or DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC)
    _BATCH_AUTORUN_STATE["cooldown_remaining_sec"] = float(primary.get("cooldown_remaining_sec") or 0.0)
    _BATCH_AUTORUN_STATE["next_launch_at"] = str(primary.get("next_launch_at") or "")
    _BATCH_AUTORUN_STATE["active_channel_id"] = primary.get("active_channel_id")
    _BATCH_AUTORUN_STATE["active_episode_id"] = primary.get("active_episode_id")
    _BATCH_AUTORUN_STATE["active_clip_index"] = int(primary.get("active_clip_index") or 0)
    _BATCH_AUTORUN_STATE["active_clip_total"] = int(primary.get("active_clip_total") or 0)
    _BATCH_AUTORUN_STATE["sessions_history"] = list(primary.get("sessions_history") or [])

    if any_active:
        active_labels = []
        for qk in ("episodes", "swap"):
            w = workers[qk]
            if w.get("active"):
                active_labels.append(f"{qk}: {w.get('message') or w.get('state')}")
        _BATCH_AUTORUN_STATE["state"] = "running"
        _BATCH_AUTORUN_STATE["noop"] = False
        _BATCH_AUTORUN_STATE["message"] = " | ".join(active_labels)
    else:
        states = {str(ep_w.get("state") or "idle"), str(sw_w.get("state") or "idle")}
        if "failed" in states:
            _BATCH_AUTORUN_STATE["state"] = "failed"
            errs = [
                f"{qk}: {workers[qk].get('error') or workers[qk].get('message')}"
                for qk in ("episodes", "swap")
                if workers[qk].get("state") == "failed"
            ]
            if errs:
                _BATCH_AUTORUN_STATE["message"] = " | ".join(errs)
        elif "completed" in states:
            _BATCH_AUTORUN_STATE["state"] = "completed"
            done_msgs = [
                f"{qk}: {workers[qk].get('message')}"
                for qk in ("episodes", "swap")
                if workers[qk].get("state") == "completed"
            ]
            if done_msgs:
                _BATCH_AUTORUN_STATE["message"] = " | ".join(done_msgs)
        elif "stopped" in states:
            _BATCH_AUTORUN_STATE["state"] = "stopped"
            stop_msgs = [
                f"{qk}: {workers[qk].get('message')}"
                for qk in ("episodes", "swap")
                if workers[qk].get("state") == "stopped"
            ]
            if stop_msgs:
                _BATCH_AUTORUN_STATE["message"] = " | ".join(stop_msgs)
        elif "opened" in states:
            _BATCH_AUTORUN_STATE["state"] = "opened"
        else:
            _BATCH_AUTORUN_STATE["state"] = "idle"


def get_batch_colab_autorun_status(*, gcs: Optional[Any] = None) -> Dict[str, Any]:
    """
    Returns a deep snapshot of the batch Auto-Run supervisor status.
    Computes live monotonic `session_elapsed_sec` and `cooldown_remaining_sec` ONLY while
    actively draining or cooling down so consecutive idle snapshots stay strictly static (`==`).
    When optional `gcs` is supplied, overlays live active episode/clip progress from GCS (`0` `get_json` reads).
    """
    with _BATCH_AUTORUN_LOCK:
        snap = copy.deepcopy(_BATCH_AUTORUN_STATE)
        now_mono = time.monotonic()
        workers = snap.get("workers") if isinstance(snap.get("workers"), dict) else {}
        primary_qk: Optional[str] = None
        for qk in ("episodes", "swap"):
            slot = workers.get(qk)
            if not isinstance(slot, dict):
                continue
            sv_st = str(slot.get("supervisor_state") or "IDLE")
            timers = _BATCH_SUPERVISOR_TIMERS.get(qk) or {}
            if sv_st in ("LAUNCHING_SESSION", "DRAINING_ACTIVE"):
                if primary_qk is None:
                    primary_qk = qk
                start_m = float(timers.get("session_started_mono") or 0.0)
                if start_m > 0.0:
                    slot["session_elapsed_sec"] = round(max(0.0, now_mono - start_m), 2)
                slot["cooldown_remaining_sec"] = 0.0
            elif sv_st == "COOLDOWN":
                if primary_qk is None:
                    primary_qk = qk
                dl_m = float(timers.get("cooldown_deadline_mono") or 0.0)
                if dl_m > 0.0:
                    slot["cooldown_remaining_sec"] = round(max(0.0, dl_m - now_mono), 2)
        if primary_qk is not None and primary_qk in workers:
            p_slot = workers[primary_qk]
            snap["session_elapsed_sec"] = float(p_slot.get("session_elapsed_sec") or 0.0)
            snap["cooldown_remaining_sec"] = float(p_slot.get("cooldown_remaining_sec") or 0.0)

    if gcs is not None:
        try:
            from platodoom.batch_queue import snapshot_queue_progress

            q_snap = snapshot_queue_progress(gcs, "episodes")
            act = q_snap.get("active_job")
            if isinstance(act, Mapping):
                ep_slot = snap.get("workers", {}).get("episodes")
                if isinstance(ep_slot, dict):
                    ep_slot["active_channel_id"] = act.get("channel_id") or None
                    ep_slot["active_episode_id"] = act.get("episode_id") or None
                    ep_slot["active_clip_index"] = int(act.get("active_clip_index") or 0)
                    ep_slot["active_clip_total"] = int(act.get("clip_count") or 0)
                snap["active_channel_id"] = act.get("channel_id") or None
                snap["active_episode_id"] = act.get("episode_id") or None
                snap["active_clip_index"] = int(act.get("active_clip_index") or 0)
                snap["active_clip_total"] = int(act.get("clip_count") or 0)
                if not snap.get("active"):
                    snap["remote_active_job"] = dict(act)
        except Exception:
            pass

    return snap


def set_batch_colab_auto_continue(
    enabled: bool,
    *,
    queue_kind: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Atomically arms or disarms continuous multi-session Auto-Continue on targeted queue slot(s).
    Disarming while in `COOLDOWN` immediately wakes the supervisor to exit cleanly into
    `PAUSED_BACKLOG_REMAINING` with `0` further Colab launches.
    """
    target_kinds: Tuple[str, ...]
    if queue_kind and str(queue_kind).strip().lower() not in ("all", "*"):
        qk_norm = str(queue_kind).strip().lower()
        if qk_norm not in VALID_BATCH_QUEUE_KINDS:
            raise FilmsValidationError(
                "INVALID_QUEUE_KIND",
                f"Unsupported queue_kind '{queue_kind}'. Expected 'episodes', 'swap', or 'all'.",
                status_code=400,
            )
        target_kinds = (qk_norm,)
    else:
        target_kinds = VALID_BATCH_QUEUE_KINDS

    flag = bool(enabled)
    with _BATCH_AUTORUN_LOCK:
        for qk in target_kinds:
            slot = _BATCH_AUTORUN_STATE["workers"].get(qk)
            if isinstance(slot, dict):
                slot["auto_continue"] = flag
                slot["updated_at"] = _utc_now_iso()
            if not flag:
                wake_ev = _BATCH_COOLDOWN_WAKE_EVENTS.get(qk)
                if wake_ev is not None:
                    wake_ev.set()
        _recompute_aggregate_batch_state_locked()

    return get_batch_colab_autorun_status()


def _update_batch_worker_state(queue_kind: str, run_id: str, **updates: Any) -> bool:
    with _BATCH_AUTORUN_LOCK:
        slot = _BATCH_AUTORUN_STATE["workers"].get(queue_kind)
        if not isinstance(slot, dict):
            return False
        if run_id and slot.get("run_id") and slot.get("run_id") != run_id:
            return False
        slot.update(updates)
        # Keep mirrored aliases in strict lockstep whenever either side updates
        if "episodes_completed_this_run" in updates:
            slot["cumulative_episodes_completed"] = int(updates["episodes_completed_this_run"])
        elif "cumulative_episodes_completed" in updates:
            slot["episodes_completed_this_run"] = int(updates["cumulative_episodes_completed"])
        if "clips_rendered_this_run" in updates:
            slot["cumulative_clips_rendered"] = int(updates["clips_rendered_this_run"])
        elif "cumulative_clips_rendered" in updates:
            slot["clips_rendered_this_run"] = int(updates["cumulative_clips_rendered"])
        if "circuit_open" in updates:
            slot["circuit_breaker_open"] = bool(updates["circuit_open"])
        elif "circuit_breaker_open" in updates:
            slot["circuit_open"] = bool(updates["circuit_breaker_open"])
        if "last_failures" in updates:
            slot["last_failure_causes"] = list(updates["last_failures"])
        elif "last_failure_causes" in updates:
            slot["last_failures"] = list(updates["last_failure_causes"])
        slot["updated_at"] = _utc_now_iso()
        _recompute_aggregate_batch_state_locked()
        return True


def stop_batch_colab_autorun(
    *,
    queue_kind: Optional[str] = None,
    wait_sec: float = 0.0,
) -> Dict[str, Any]:
    """
    Immediately disarms Auto-Continue, signals cancellation (waking any `COOLDOWN` sleep in
    `< 50 ms`), prevents all further Colab launches, and leaves GCS checkpoints & queued jobs intact.
    """
    target_kinds: Tuple[str, ...]
    if queue_kind and str(queue_kind).strip().lower() in VALID_BATCH_QUEUE_KINDS:
        target_kinds = (str(queue_kind).strip().lower(),)
    else:
        target_kinds = VALID_BATCH_QUEUE_KINDS

    threads_to_join = []
    with _BATCH_AUTORUN_LOCK:
        if len(target_kinds) == 2 and _BATCH_SEQUENCE_CANCEL_EVENT is not None:
            _BATCH_SEQUENCE_CANCEL_EVENT.set()
            if _BATCH_SEQUENCE_THREAD is not None:
                threads_to_join.append(_BATCH_SEQUENCE_THREAD)
        for qk in target_kinds:
            ev = _BATCH_CANCEL_EVENTS.get(qk)
            wake_ev = _BATCH_COOLDOWN_WAKE_EVENTS.get(qk)
            th = _BATCH_WORKER_THREADS.get(qk)
            if ev is not None:
                ev.set()
            if wake_ev is not None:
                wake_ev.set()
            if th is not None:
                threads_to_join.append(th)
            slot = _BATCH_AUTORUN_STATE["workers"].get(qk)
            if isinstance(slot, dict):
                slot["auto_continue"] = False
                if slot.get("active"):
                    slot["state"] = "stopping"
                    slot["message"] = f"Stopping {qk} batch Auto-Run and disarming Auto-Continue..."
                    slot["updated_at"] = _utc_now_iso()
        _recompute_aggregate_batch_state_locked()

    if wait_sec > 0:
        deadline = time.time() + float(wait_sec)
        for th in threads_to_join:
            rem = max(0.0, deadline - time.time())
            if rem > 0 and th.is_alive():
                th.join(timeout=rem)

    return get_batch_colab_autorun_status()


def build_configured_batch_notebook_dict(
    *,
    queue_kind: str,
    gcs_bucket: str,
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    worker_id: str,
    preload_turbo_lora: bool = False,
    lease_ttl_sec: int = 900,
    heartbeat_interval_sec: int = 60,
    session_soft_limit_sec: int = 36000,
    nvme_min_free_gb: float = 15.0,
    precision: str = "auto",
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Dict[str, Any], str, str]:
    """
    Loads the dedicated warm FIFO Batch Colab notebook (`MiniMax_H3_Episode_Batch.ipynb`
    or `MiniMax_H3_Character_Swap_Batch.ipynb`) and stamps operational `@param` fields
    without mutating tracked disk templates or embedding credentials.

    Returns `(notebook_dict, notebook_filename, template_path_str)`.
    """
    qkind = str(queue_kind or "").strip().lower()
    if qkind not in VALID_BATCH_QUEUE_KINDS:
        raise FilmsValidationError(
            "INVALID_QUEUE_KIND",
            f"Unsupported batch queue_kind '{queue_kind}'. Expected 'episodes' or 'swap'.",
            status_code=400,
        )
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage a FIFO Batch Colab notebook.",
            status_code=400,
        )
    wid = str(worker_id or "").strip()
    if not wid:
        raise FilmsValidationError(
            "MISSING_WORKER_ID",
            "worker_id is required to configure a FIFO Batch Colab notebook.",
            status_code=400,
        )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID
    prec = str(precision or "auto").strip().lower()
    if prec not in ("auto", "int8_convrot", "fp8_scaled", "bf16", "w6a8"):
        raise FilmsValidationError(
            "INVALID_PRECISION",
            f"Unsupported precision '{precision}'. Allowed: auto, int8_convrot, fp8_scaled, bf16, w6a8.",
            status_code=400,
        )

    backing_nb = (
        EPISODE_BATCH_BACKING_NOTEBOOK
        if qkind == "episodes"
        else CHARACTER_SWAP_BATCH_BACKING_NOTEBOOK
    )
    nb_name = (
        EPISODE_BATCH_NOTEBOOK_NAME
        if qkind == "episodes"
        else CHARACTER_SWAP_BATCH_NOTEBOOK_NAME
    )
    template_path = _resolve_notebook_template_path(backing_nb, repo_dir=repo_dir, env=env)

    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse tracked batch notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Batch notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    nvme_gb = max(1.0, float(nvme_min_free_gb))
    nvme_lit = f"{nvme_gb:.1f}"

    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "WORKER_ID": json.dumps(wid),
        "PRELOAD_TURBO_LORA": "True" if bool(preload_turbo_lora) else "False",
        "LEASE_TTL_SEC": str(max(60, int(lease_ttl_sec))),
        "HEARTBEAT_INTERVAL_SEC": str(max(5, int(heartbeat_interval_sec))),
        "SESSION_SOFT_LIMIT_SEC": str(max(60, int(session_soft_limit_sec))),
        "NVME_MIN_FREE_GB": nvme_lit,
        "PRECISION": json.dumps(prec),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)

        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {
        "GCS_BUCKET",
        "GCS_PROJECT_ID",
        "WORKER_ID",
        "PRELOAD_TURBO_LORA",
        "LEASE_TTL_SEC",
        "HEARTBEAT_INTERVAL_SEC",
        "SESSION_SOFT_LIMIT_SEC",
        "NVME_MIN_FREE_GB",
        "PRECISION",
    }
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked batch notebook '{nb_name}' is missing expected @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    if qkind == "episodes":
        _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)
    meta = nb.setdefault("metadata", {})
    meta.setdefault("accelerator", "GPU")
    colab_meta = meta.setdefault("colab", {})
    colab_meta["name"] = nb_name
    colab_meta["gpuType"] = str(colab_meta.get("gpuType") or "A100")
    colab_meta["machine_shape"] = str(colab_meta.get("machine_shape") or "hm")
    return nb, nb_name, str(template_path)


def resolve_staged_batch_notebook_path(
    queue_kind: str,
    worker_id: str,
    notebook_name: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Resolves the canonical `0o600` local staged `.ipynb` path under `<PLATODOOM_HOME>/staged_notebooks/`."""
    home = _resolve_platodoom_home(env=env)
    safe_q = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(queue_kind or "episodes"))
    safe_w = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(worker_id or "worker"))
    safe_nb = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(notebook_name or "batch.ipynb").name)
    return (home / "staged_notebooks" / f"batch_{safe_q}_{safe_w}" / safe_nb).resolve()


def _write_local_configured_batch_notebook(
    notebook_obj: Mapping[str, Any],
    *,
    queue_kind: str,
    worker_id: str,
    notebook_name: str,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    out_path = resolve_staged_batch_notebook_path(
        queue_kind,
        worker_id,
        notebook_name,
        env=env,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(out_path.parent.parent), 0o700)
        os.chmod(str(out_path.parent), 0o700)
    except OSError:
        pass

    payload = json.dumps(notebook_obj, indent=1, ensure_ascii=False)
    tmp_path = out_path.parent / f".{out_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(out_path))
        try:
            os.chmod(str(out_path), 0o600)
        except OSError:
            pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return out_path


def stage_batch_colab_notebook(
    store: ChannelGCSStore,
    queue_kind: str,
    *,
    preload_turbo_lora: bool = False,
    worker_id: Optional[str] = None,
    lease_ttl_sec: Optional[int] = None,
    heartbeat_interval_sec: Optional[int] = None,
    session_soft_limit_sec: Optional[int] = None,
    nvme_min_free_gb: Optional[float] = None,
    precision: str = "auto",
    sync_to_drive: bool = False,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Stages `MiniMax_H3_Episode_Batch.ipynb` or `MiniMax_H3_Character_Swap_Batch.ipynb`
    for FIFO queue draining with `0o600` local permissions, zero hardcoded secrets,
    and idempotent `studio_assets/platodoom_logo.png` synchronization.
    """
    qkind = str(queue_kind or "").strip().lower()
    if qkind not in VALID_BATCH_QUEUE_KINDS:
        raise FilmsValidationError(
            "INVALID_QUEUE_KIND",
            f"Unsupported batch queue_kind '{queue_kind}'. Expected 'episodes' or 'swap'.",
            status_code=400,
        )
    eff_env = dict(env) if env is not None else store._eff_env()
    settings = _resolve_batch_colab_settings(config=config, env=eff_env)

    gcs = store._gcs()
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)

    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    wid = str(worker_id or "").strip() or f"w_{qkind[:2]}_{ts_slug}_{secrets.token_hex(3)}"

    eff_lease_ttl = int(lease_ttl_sec if lease_ttl_sec is not None else settings["lease_ttl_sec"])
    eff_hb_sec = int(
        heartbeat_interval_sec if heartbeat_interval_sec is not None else settings["heartbeat_interval_sec"]
    )
    eff_soft_sec = int(
        session_soft_limit_sec if session_soft_limit_sec is not None else settings["session_soft_limit_sec"]
    )
    eff_nvme_gb = float(nvme_min_free_gb if nvme_min_free_gb is not None else settings["nvme_min_free_gb"])

    nb_dict, nb_name, template_path = build_configured_batch_notebook_dict(
        queue_kind=qkind,
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        worker_id=wid,
        preload_turbo_lora=bool(preload_turbo_lora),
        lease_ttl_sec=eff_lease_ttl,
        heartbeat_interval_sec=eff_hb_sec,
        session_soft_limit_sec=eff_soft_sec,
        nvme_min_free_gb=eff_nvme_gb,
        precision=precision,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = _write_local_configured_batch_notebook(
        nb_dict,
        queue_kind=qkind,
        worker_id=wid,
        notebook_name=nb_name,
        env=eff_env,
    )

    # Stored under `queue/<qkind>/staged/` so `delimiter="/"` hot queue scans ignore it cleanly.
    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    gcs_nb_path = f"queue/{qkind}/staged/{wid}/{nb_name}"
    uploaded_nb = gcs.put_bytes(
        gcs_nb_path,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    watermark_logo_synced = False
    watermark_logo_sync_error: Optional[str] = None
    try:
        wm_sync = store.sync_watermark_logo_to_gcs(repo_dir=repo_dir, env=eff_env)
        watermark_logo_synced = bool(wm_sync.get("synced"))
    except Exception as exc:
        watermark_logo_sync_error = str(exc)
        print(
            f"[platodoom] Warning: failed to sync watermark logo to GCS studio_assets/platodoom_logo.png: {exc}",
            file=sys.stderr,
        )

    download_url = (
        f"/api/batch/notebooks/{urllib.parse.quote(qkind, safe='')}"
        f"/{urllib.parse.quote(wid, safe='')}"
        f"/{urllib.parse.quote(nb_name, safe='')}"
    )
    backing_nb = (
        EPISODE_BATCH_BACKING_NOTEBOOK
        if qkind == "episodes"
        else CHARACTER_SWAP_BATCH_BACKING_NOTEBOOK
    )

    gcs_nb_uri = str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{gcs_nb_path}")
    colab_url = ""
    drive_file_id: Optional[str] = None
    drive_folder_name: Optional[str] = None
    drive_notebook_name: Optional[str] = None
    drive_sync_mode = "skipped"

    if sync_to_drive:
        drive_filename = _build_drive_launcher_filename(nb_name, qkind, wid)
        sync_callable = drive_sync_fn or sync_notebook_shell_to_drive
        try:
            drive_res = sync_callable(
                nb_bytes,
                drive_filename=drive_filename,
                config=config,
                env=eff_env,
            )
        except FilmsError as exc:
            merged_details = dict(exc.details) if isinstance(exc.details, Mapping) else {}
            merged_details.update(
                {
                    "queue_kind": qkind,
                    "worker_id": wid,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                }
            )
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=merged_details) from exc
        colab_url = str((drive_res or {}).get("colab_url") or "").strip()
        if not colab_url or "#create=true" in colab_url:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Drive notebook sync for '{drive_filename}' did not return a valid Colab URL.",
                status_code=502,
                details={"download_url": download_url, "queue_kind": qkind, "worker_id": wid, "notebook_name": nb_name},
            )
        drive_file_id = str((drive_res or {}).get("file_id") or "").strip() or None
        drive_folder_name = str((drive_res or {}).get("folder_name") or DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        drive_notebook_name = str((drive_res or {}).get("name") or drive_filename)
        drive_sync_mode = str((drive_res or {}).get("mode") or "create")

    return {
        "ok": True,
        "storage_backend": "gcs",
        "queue_kind": qkind,
        "worker_id": wid,
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "preload_turbo_lora": bool(preload_turbo_lora),
        "lease_ttl_sec": eff_lease_ttl,
        "heartbeat_interval_sec": eff_hb_sec,
        "session_soft_limit_sec": eff_soft_sec,
        "nvme_min_free_gb": eff_nvme_gb,
        "precision": precision,
        "notebook_name": nb_name,
        "backing_notebook": backing_nb,
        "template_path": template_path,
        "local_notebook_path": str(local_nb_path),
        "gcs_notebook_object_path": gcs_nb_path,
        "gcs_notebook_uri": gcs_nb_uri,
        "colab_url": colab_url,
        "drive_file_id": drive_file_id,
        "drive_folder_name": drive_folder_name,
        "drive_notebook_name": drive_notebook_name,
        "drive_sync_mode": drive_sync_mode,
        "download_url": download_url,
        "web_view_link": store.gcs_console_object_url(gcs_nb_path),
        "watermark_logo_synced": watermark_logo_synced,
        "watermark_logo_sync_error": watermark_logo_sync_error,
    }


def parse_batch_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]:
    """
    Extracts the structured JSON payload from `PLATODOOM_BATCH_RECEIPT_JSON:<json>`
    emitted by a FIFO Batch Notebook immediately before `runtime.unassign()`.
    """
    if not combined_output:
        return None
    matches = BATCH_RECEIPT_SENTINEL_RE.findall(combined_output)
    for raw_json in reversed(matches):
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def run_selenium_colab_batch_worker(
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool = True,
    repo_dir: Optional[Path | str] = None,
    max_runtime_sec: float = 39600.0,
    keepalive_interval_sec: float = 20.0,
    state_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    manage_slot_lifecycle: bool = True,
) -> Dict[str, Any]:
    """
    Executes a staged FIFO Batch Notebook inside an isolated per-queue Chromium/Brave
    Selenium session (`films_batch_<queue_kind>`) and monitors until `runtime.unassign()`
    receipt completion, session error, or operator cancellation.

    When invoked by the continuous Auto-Continue supervisor (`manage_slot_lifecycle=False`),
    only live progress telemetry (`cell_current`, `cell_total`, `kernel_state`, `output_tail`,
    `colab_url`, `receipt`, `message`) is streamed while the supervisor exclusively owns
    `active`, `state`, `supervisor_state`, and `finished_at` (eliminating inter-session flicker).

    Root-Cause Unassign Handling:
      Checks `combinedOutput` for `PLATODOOM_BATCH_RECEIPT_JSON:<json>` BEFORE evaluating
      `dialogErrors` so Colab's `"Runtime disconnected"` modal triggered by
      `google.colab.runtime.unassign()` is recognized deterministically as clean zero-idle
      completion (`state="completed"`).
    """
    driver = None
    qkind = str(staged.get("queue_kind") or "episodes").strip().lower()
    worker_id = str(staged.get("worker_id") or "")
    nb_name = str(staged.get("notebook_name") or EPISODE_BATCH_NOTEBOOK_NAME)
    local_nb = Path(str(staged.get("local_notebook_path") or ""))
    started_iso = _utc_now_iso()
    run_started_mono = time.time()
    observed_receipt: Optional[Dict[str, Any]] = None
    receipt_first_seen_mono: Optional[float] = None
    last_output_tail = ""
    last_colab_url = str(staged.get("colab_url") or "")
    final_state = "failed"
    _lifecycle_keys = frozenset({"active", "state", "finished_at", "supervisor_state", "auto_continue"})

    def _emit_state(**fields: Any) -> None:
        slot_fields = (
            fields
            if manage_slot_lifecycle
            else {k: v for k, v in fields.items() if k not in _lifecycle_keys}
        )
        if slot_fields:
            _update_batch_worker_state(qkind, run_id, **slot_fields)
        try:
            snap_dir = Path.home() / ".platodoom" / "logs" / "batch_runs"
            snap_dir.mkdir(parents=True, exist_ok=True)
            snap_path = snap_dir / f"live_{qkind}.json"
            with _BATCH_AUTORUN_LOCK:
                cur_slot = dict(_BATCH_AUTORUN_STATE["workers"].get(qkind) or {})
            snap_payload = {
                "run_id": run_id,
                "queue_kind": qkind,
                "worker_id": worker_id,
                "notebook_name": nb_name,
                "colab_url": last_colab_url or cur_slot.get("colab_url") or "",
                "state": fields.get("state") or cur_slot.get("state") or "",
                "cell_current": fields.get("cell_current", cur_slot.get("cell_current")),
                "cell_total": fields.get("cell_total", cur_slot.get("cell_total")),
                "kernel_state": fields.get("kernel_state", cur_slot.get("kernel_state")),
                "message": fields.get("message", cur_slot.get("message")),
                "output_tail": fields.get("output_tail", last_output_tail),
                "updated_at": _utc_now_iso(),
            }
            tmp_snap = snap_dir / f".live_{qkind}.{os.getpid()}.tmp"
            tmp_snap.write_text(json.dumps(snap_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(str(tmp_snap), str(snap_path))
        except Exception:
            pass
        if callable(state_callback):
            try:
                state_callback({"run_id": run_id, "queue_kind": qkind, "worker_id": worker_id, **fields})
            except Exception:
                pass

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService

        pcs = _import_provision_colab_helpers()
        _emit_state(
            active=True,
            state="launching",
            worker_id=worker_id,
            notebook_name=nb_name,
            message=f"Starting isolated Brave/Chrome session for {nb_name} ({qkind})...",
            started_at=started_iso,
        )

        project_root = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        # Distinct session_slug per queue prevents Chrome SingletonLock collisions across parallel queues & studio runs
        profile_dir = pcs._sync_headless_browser_profile(project_root, session_slug=f"films_batch_{qkind}")

        options = webdriver.ChromeOptions()
        detected_browser = pcs._detect_chromium_browser_binary()
        if detected_browser:
            options.binary_location = detected_browser
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,960")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        cd_bin = pcs._resolve_chromedriver_executable()
        if cd_bin:
            driver = webdriver.Chrome(service=ChromeService(executable_path=cd_bin), options=options)
        else:
            driver = webdriver.Chrome(options=options)

        if cancel_event.is_set():
            final_state = "stopped"
            return {
                "ok": False,
                "run_id": run_id,
                "queue_kind": qkind,
                "worker_id": worker_id,
                "notebook_name": nb_name,
                "state": "stopped",
                "error_code": "CANCELLED",
                "error": "Batch worker cancelled before notebook upload.",
                "receipt": None,
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        if not local_nb.is_file():
            raise FilmsError(
                "STAGED_NOTEBOOK_MISSING",
                f"Locally staged batch notebook '{local_nb}' is missing.",
                status_code=500,
            )

        _emit_state(
            state="opening",
            message=f"Uploading stamped {nb_name} into Google Colab (zero Drive OAuth)...",
        )

        code_cell_count = 0
        uploaded_ok = bool(pcs._upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=35.0))
        if uploaded_ok:
            hydrate_deadline = time.time() + 30.0
            while time.time() < hydrate_deadline:
                if cancel_event.is_set():
                    final_state = "stopped"
                    return {
                        "ok": False,
                        "run_id": run_id,
                        "queue_kind": qkind,
                        "worker_id": worker_id,
                        "notebook_name": nb_name,
                        "state": "stopped",
                        "error_code": "CANCELLED",
                        "error": "Batch worker stopped during notebook hydration.",
                        "receipt": None,
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                        status_code=503,
                    )
                try:
                    info = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                    code_cell_count = int(info.get("codeCells") or 0)
                    if code_cell_count >= 3:
                        cur_u = str(info.get("url") or cur_url)
                        if cur_u:
                            last_colab_url = cur_u
                            _emit_state(colab_url=cur_u)
                        break
                except Exception:
                    pass
                cancel_event.wait(1.0)

        if code_cell_count < 3:
            cur_url = ""
            try:
                cur_url = str(driver.current_url or "")
            except Exception:
                pass
            if "accounts.google.com" in cur_url:
                raise FilmsError(
                    "COLAB_AUTH_EXPIRED",
                    "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                    status_code=503,
                )
            raise FilmsError(
                "COLAB_HYDRATION_FAILED",
                f"Colab did not finish loading '{nb_name}' code cells (detected {code_cell_count} code cells). Verify Colab login via `platodoom auth`.",
                status_code=503,
            )

        _emit_state(
            state="triggering",
            cell_total=code_cell_count,
            message=f"Loaded {code_cell_count} code cells in {nb_name}. Triggering Run All...",
        )

        triggered = False
        for _attempt in range(1, 4):
            if cancel_event.is_set():
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "queue_kind": qkind,
                    "worker_id": worker_id,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Batch worker stopped while triggering Run All.",
                    "receipt": None,
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }
            try:
                if bool(driver.execute_script(pcs.COLAB_RUN_ALL_JS)):
                    triggered = True
                    break
            except Exception:
                pass
            cancel_event.wait(2.0)

        if not triggered:
            raise FilmsError(
                "COLAB_RUN_ALL_FAILED",
                f"Opened '{nb_name}' in Colab, but Run All could not be triggered automatically.",
                status_code=502,
            )

        exec_started_mono = time.time()
        last_keepalive_mono = exec_started_mono
        eff_keepalive = max(5.0, float(keepalive_interval_sec or 20.0))

        _emit_state(
            state="running",
            cell_current=1,
            cell_total=code_cell_count,
            message=f"Draining '{qkind}' FIFO queue on {nb_name} (Cell 1/{code_cell_count})...",
        )

        while time.time() - exec_started_mono < float(max_runtime_sec):
            if cancel_event.wait(2.5):
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "queue_kind": qkind,
                    "worker_id": worker_id,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Batch worker stopped by operator.",
                    "receipt": observed_receipt,
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }

            try:
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url and observed_receipt is None:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab session redirected to accounts.google.com mid-run. Run `platodoom auth`.",
                        status_code=503,
                    )
            except FilmsError:
                raise
            except Exception:
                if observed_receipt is not None:
                    break

            try:
                clicked = driver.execute_script(COLAB_AUTO_CONFIRM_DIALOGS_JS)
                if clicked:
                    _emit_state(message=f"Auto-confirmed Colab trust dialog ('{clicked}')...")
            except Exception:
                pass

            try:
                dom = driver.execute_script(pcs.COLAB_DOM_INSPECT_JS) or {}
            except Exception as exc:
                if observed_receipt is not None:
                    # `runtime.unassign()` tore down the frontend context after emitting the receipt
                    break
                raise FilmsError(
                    "COLAB_BROWSER_DISCONNECTED",
                    f"Lost connection to Colab browser window: {exc}",
                    status_code=502,
                ) from exc

            kernel_state = str(dom.get("kernelState") or "")
            active_idx = int(dom.get("activeIdx") if dom.get("activeIdx") is not None else -1)
            completed_count = int(dom.get("completedCount") or 0)
            cell_errors = [str(e) for e in (dom.get("cellErrors") or []) if str(e).strip()]
            dialog_errors = [str(e) for e in (dom.get("dialogErrors") or []) if str(e).strip()]
            outage_banners = [str(e) for e in (dom.get("outageBanners") or []) if str(e).strip()]
            session_limit_dialogs = [str(e) for e in (dom.get("sessionLimitDialogs") or []) if str(e).strip()]
            combined_out = str(dom.get("combinedOutput") or "")
            if combined_out:
                last_output_tail = combined_out[-2000:]

            try:
                cinfo = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                detected_total = int(cinfo.get("codeCells") or 0)
                if detected_total >= 3:
                    code_cell_count = detected_total
            except Exception:
                pass

            # 1. Receipt-First Unassign Check (MUST run BEFORE dialogErrors check!)
            parsed_receipt = parse_batch_receipt_from_output(combined_out)
            if parsed_receipt is not None:
                observed_receipt = parsed_receipt
                if receipt_first_seen_mono is None:
                    receipt_first_seen_mono = time.time()

            if observed_receipt is not None:
                disconnected_signal = (
                    kernel_state.lower() in ("disconnected", "dead", "not_connected")
                    or any("disconnected" in d.lower() for d in dialog_errors)
                    or (completed_count >= code_cell_count and active_idx == -1)
                    or (
                        bool(observed_receipt.get("unassign_invoked"))
                        and receipt_first_seen_mono is not None
                        and (time.time() - receipt_first_seen_mono) >= 3.0
                    )
                )
                if disconnected_signal:
                    final_state = "completed"
                    jobs_done = int(observed_receipt.get("jobs_completed") or 0)
                    jobs_failed = int(observed_receipt.get("jobs_failed") or 0)
                    stop_reason = str(observed_receipt.get("stop_reason") or "queue_empty")
                    done_msg = (
                        f"Batch '{qkind}' completed ({jobs_done} rendered, {jobs_failed} failed, "
                        f"stop={stop_reason}; runtime.unassign() verified)."
                    )
                    _emit_state(
                        active=False,
                        state="completed",
                        cell_current=code_cell_count,
                        cell_total=code_cell_count,
                        kernel_state=kernel_state or "disconnected",
                        output_tail=last_output_tail,
                        receipt=observed_receipt,
                        error=None,
                        error_code=None,
                        message=done_msg,
                        finished_at=_utc_now_iso(),
                    )
                    return {
                        "ok": True,
                        "run_id": run_id,
                        "queue_kind": qkind,
                        "worker_id": worker_id,
                        "notebook_name": nb_name,
                        "colab_url": last_colab_url,
                        "state": "completed",
                        "error_code": None,
                        "error": None,
                        "receipt": observed_receipt,
                        "output_tail": last_output_tail,
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }

            # 2. Genuine Pre-Receipt Error Classification
            if cell_errors:
                raise FilmsError(
                    "COLAB_CELL_ERROR",
                    f"Colab batch notebook cell error ({nb_name}): {cell_errors[0][:360]}",
                    status_code=502,
                )
            if session_limit_dialogs:
                raise FilmsError(
                    "COLAB_SESSION_LIMIT",
                    f"Colab session limit reached while running {nb_name}: {session_limit_dialogs[0][:280]}",
                    status_code=503,
                )
            if outage_banners:
                raise FilmsError(
                    "COLAB_RUNTIME_OUTAGE",
                    f"Colab GPU provisioning outage ({nb_name}): {outage_banners[0][:280]}",
                    status_code=503,
                )
            if dialog_errors:
                raise FilmsError(
                    "COLAB_RUNTIME_ERROR",
                    f"Colab runtime error ({nb_name}): {dialog_errors[0][:280]}",
                    status_code=502,
                )

            elapsed = time.time() - exec_started_mono
            if (
                elapsed >= 15.0
                and code_cell_count >= 3
                and completed_count >= code_cell_count
                and active_idx == -1
            ):
                final_state = "completed"
                done_msg = (
                    f"Batch '{qkind}' finished all {code_cell_count}/{code_cell_count} cells on {nb_name}."
                )
                _emit_state(
                    active=False,
                    state="completed",
                    cell_current=code_cell_count,
                    cell_total=code_cell_count,
                    kernel_state=kernel_state,
                    output_tail=last_output_tail,
                    receipt=observed_receipt,
                    error=None,
                    error_code=None,
                    message=done_msg,
                    finished_at=_utc_now_iso(),
                )
                return {
                    "ok": True,
                    "run_id": run_id,
                    "queue_kind": qkind,
                    "worker_id": worker_id,
                    "notebook_name": nb_name,
                    "colab_url": last_colab_url,
                    "state": "completed",
                    "error_code": None,
                    "error": None,
                    "receipt": observed_receipt,
                    "output_tail": last_output_tail,
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }

            display_cell = (active_idx + 1) if active_idx >= 0 else max(1, min(completed_count + 1, code_cell_count))
            k_suffix = f" | kernel: {kernel_state}" if kernel_state else ""
            _emit_state(
                state="running",
                cell_current=display_cell,
                cell_total=code_cell_count,
                kernel_state=kernel_state,
                output_tail=last_output_tail,
                message=f"Draining '{qkind}' queue — Cell {display_cell}/{code_cell_count} ({completed_count} done{k_suffix})...",
            )

            if time.time() - last_keepalive_mono >= eff_keepalive:
                try:
                    driver.execute_script(pcs.COLAB_KEEPALIVE_PING_JS)
                except Exception:
                    pass
                _heartbeat_films_gpu_lock(
                    str(staged.get("gpu_lock_session_id") or "").strip() or None,
                    remote_state_ref=f"queue/{qkind}/",
                )
                last_keepalive_mono = time.time()

        # If we broke out after already capturing a receipt right as unassign tore down the tab:
        if observed_receipt is not None:
            final_state = "completed"
            done_msg = f"Batch '{qkind}' completed with verified unassign receipt."
            _emit_state(
                active=False,
                state="completed",
                output_tail=last_output_tail,
                receipt=observed_receipt,
                error=None,
                error_code=None,
                message=done_msg,
                finished_at=_utc_now_iso(),
            )
            return {
                "ok": True,
                "run_id": run_id,
                "queue_kind": qkind,
                "worker_id": worker_id,
                "notebook_name": nb_name,
                "colab_url": last_colab_url,
                "state": "completed",
                "error_code": None,
                "error": None,
                "receipt": observed_receipt,
                "output_tail": last_output_tail,
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        raise FilmsError(
            "COLAB_MONITOR_TIMEOUT",
            f"Colab Batch Auto-Run ({nb_name}) exceeded the {int(max_runtime_sec // 60)}-minute monitor ceiling.",
            status_code=504,
        )

    except FilmsError as exc:
        final_state = "failed"
        _emit_state(
            active=False,
            state="failed",
            error=exc.message,
            error_code=exc.code,
            output_tail=last_output_tail,
            message=f"Batch Auto-Run failed ({exc.code}): {exc.message}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "queue_kind": qkind,
            "worker_id": worker_id,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": exc.code,
            "error": exc.message,
            "receipt": observed_receipt,
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    except Exception as exc:
        final_state = "failed"
        err_str = str(exc)
        _emit_state(
            active=False,
            state="failed",
            error=err_str,
            error_code="COLAB_WORKER_EXCEPTION",
            output_tail=last_output_tail,
            message=f"Batch Auto-Run failed: {err_str}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "queue_kind": qkind,
            "worker_id": worker_id,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": "COLAB_WORKER_EXCEPTION",
            "error": err_str,
            "receipt": observed_receipt,
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    finally:
        if driver is not None:
            if final_state == "failed":
                try:
                    driver.execute_script(pcs.COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
            try:
                driver.quit()
            except Exception:
                pass
        if final_state == "stopped" and manage_slot_lifecycle:
            _emit_state(
                active=False,
                state="stopped",
                error=None,
                error_code="CANCELLED",
                message=f"Batch '{qkind}' Auto-Run stopped by operator.",
                finished_at=_utc_now_iso(),
            )


def _queue_requires_turbo_preload(queue_kind: str, queue_demand_info: Mapping[str, Any]) -> bool:
    raw_profiles = queue_demand_info.get("required_profiles") or []
    profiles = {str(p).strip().lower() for p in raw_profiles if str(p).strip()}
    if queue_kind == "episodes":
        return bool({"turbo_8step", "draft_turbo_8step"} & profiles)
    return "swap_turbo_8step" in profiles


def _queue_requires_realism_preload(queue_kind: str, queue_demand_info: Mapping[str, Any]) -> bool:
    if queue_kind != "episodes":
        return False
    raw_profiles = queue_demand_info.get("required_profiles") or []
    profiles = {str(p).strip().lower() for p in raw_profiles if str(p).strip()}
    return any(p in ("realism_30step", "final_30step_realism", "final_30step", "realism") for p in profiles)


def _wait_cooldown_interruptible(
    cooldown_sec: float,
    cancel_event: threading.Event,
    wake_event: threading.Event,
    cooldown_wait_fn: Optional[Callable[..., Any]] = None,
) -> None:
    """
    Waits `cooldown_sec` while waking in `< 50 ms` on either operator Stop (`cancel_event`)
    or Auto-Continue disarm (`wake_event`). Supports deterministic test injection via `cooldown_wait_fn`.
    """
    if callable(cooldown_wait_fn):
        try:
            sig = inspect.signature(cooldown_wait_fn)
            pos_params = [
                p
                for p in sig.parameters.values()
                if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
            has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
            if has_varargs or len(pos_params) >= 3:
                cooldown_wait_fn(cooldown_sec, cancel_event, wake_event)
            elif len(pos_params) == 2:
                cooldown_wait_fn(cooldown_sec, cancel_event)
            else:
                cooldown_wait_fn(cooldown_sec)
        except (TypeError, ValueError):
            cooldown_wait_fn(cooldown_sec, cancel_event)
        return

    deadline = time.monotonic() + max(0.0, float(cooldown_sec))
    while True:
        if cancel_event.is_set() or wake_event.is_set():
            return
        rem = deadline - time.monotonic()
        if rem <= 0.0:
            return
        cancel_event.wait(min(0.05, rem))


def _invoke_batch_worker_runner(
    target_runner: Callable[..., Any],
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool,
    repo_dir: Optional[Path | str],
    max_runtime_sec: float,
    keepalive_interval_sec: float,
    state_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "headless": bool(headless),
        "repo_dir": repo_dir,
        "max_runtime_sec": float(max_runtime_sec),
        "keepalive_interval_sec": float(keepalive_interval_sec),
    }
    try:
        sig = inspect.signature(target_runner)
        params = sig.parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        if has_varkw or "manage_slot_lifecycle" in params:
            kwargs["manage_slot_lifecycle"] = False
        if state_callback is not None and (has_varkw or "state_callback" in params):
            kwargs["state_callback"] = state_callback
    except (TypeError, ValueError):
        pass

    res = target_runner(run_id, cancel_event, staged, **kwargs)
    if isinstance(res, Mapping):
        return dict(res)
    return {"ok": True, "state": "completed", "receipt": None}


def _run_single_queue_supervisor(
    *,
    store: ChannelGCSStore,
    gcs: Any,
    qk: str,
    run_id: str,
    cancel_event: threading.Event,
    wake_event: threading.Event,
    initial_staged: Optional[Dict[str, Any]],
    lock_fd: Optional[int],
    target_runner: Callable[..., Any],
    headless: bool,
    repo_dir: Optional[Path | str],
    config: Optional[Mapping[str, Any]],
    env: Optional[Mapping[str, str]],
    settings: Mapping[str, Any],
    eff_cooldown_sec: float,
    eff_max_zero: int,
    cooldown_wait_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    initial_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> None:
    """
    Deterministic multi-session Auto-Continue supervisor state machine for a single batch queue:
      `LAUNCHING_SESSION` -> `DRAINING_ACTIVE` -> (release Plane 4 lock -> reclaim dead worker
      + stale leases -> GCS progress delta) -> `COMPLETED_EMPTY` / `PAUSED_BACKLOG_REMAINING` /
      `STOPPED_BY_USER` / `HALTED_CIRCUIT_OPEN` (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`) /
      `COOLDOWN` -> (re-verify & re-acquire 4-Plane Lock) -> next session.
    """
    from platodoom.batch_queue import (
        compute_progress_delta,
        inspect_queues_demand,
        reclaim_jobs_for_dead_worker,
        reclaim_or_fail_expired_leases,
        snapshot_queue_progress,
    )

    max_runtime_sec = float(settings["session_soft_limit_sec"]) + 3600.0
    keepalive_sec = float(settings["keepalive_interval_sec"])
    sup_lock_path = _resolve_batch_supervisor_lock_path(qk, env=env)
    cur_gpu_sid: Optional[str] = str(initial_gpu_session_id).strip() if initial_gpu_session_id else None

    session_number = 1
    cur_staged: Optional[Dict[str, Any]] = dict(initial_staged) if isinstance(initial_staged, Mapping) else None
    cumulative_eps = 0
    cumulative_clips = 0
    zero_progress_streak = 0
    last_failures: List[Dict[str, Any]] = []
    sessions_history: List[Dict[str, Any]] = []

    def _read_live_auto_continue() -> bool:
        with _BATCH_AUTORUN_LOCK:
            slot = _BATCH_AUTORUN_STATE["workers"].get(qk)
            if isinstance(slot, dict) and slot.get("run_id") == run_id:
                return bool(slot.get("auto_continue", False))
            return False

    def _clear_timers() -> None:
        with _BATCH_AUTORUN_LOCK:
            timers = _BATCH_SUPERVISOR_TIMERS.get(qk)
            if isinstance(timers, dict):
                timers["session_started_mono"] = 0.0
                timers["cooldown_deadline_mono"] = 0.0

    def _finalize_stopped(
        *,
        sess_elapsed: float = 0.0,
        receipt: Optional[Mapping[str, Any]] = None,
        msg: Optional[str] = None,
    ) -> None:
        _clear_timers()
        _update_batch_worker_state(
            qk,
            run_id,
            active=False,
            state="stopped",
            supervisor_state="STOPPED_BY_USER",
            auto_continue=False,
            session_number=session_number,
            session_elapsed_sec=sess_elapsed,
            episodes_completed_this_run=cumulative_eps,
            clips_rendered_this_run=cumulative_clips,
            consecutive_zero_progress=zero_progress_streak,
            last_failures=list(last_failures),
            sessions_history=list(sessions_history),
            cooldown_remaining_sec=0.0,
            next_launch_at="",
            active_channel_id=None,
            active_episode_id=None,
            active_clip_index=0,
            active_clip_total=0,
            receipt=dict(receipt) if isinstance(receipt, Mapping) else receipt,
            error=None,
            error_code="CANCELLED",
            message=msg or f"Batch '{qk}' runner stopped by operator (checkpoints & queued episodes preserved).",
            finished_at=_utc_now_iso(),
        )

    def _finalize_circuit_open(
        *,
        sess_elapsed: float,
        receipt: Optional[Mapping[str, Any]] = None,
    ) -> None:
        _clear_timers()
        causes_summary = "; ".join(
            f"Session #{f['session_number']} ({f['error_code']}): {f['error']}" for f in last_failures
        )
        reason = (
            f"{BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE}: Halted after {zero_progress_streak} consecutive "
            f"zero-progress sessions — {causes_summary}"
        )
        _update_batch_worker_state(
            qk,
            run_id,
            active=False,
            state="failed",
            supervisor_state="HALTED_CIRCUIT_OPEN",
            auto_continue=False,
            session_number=session_number,
            session_elapsed_sec=sess_elapsed,
            episodes_completed_this_run=cumulative_eps,
            clips_rendered_this_run=cumulative_clips,
            consecutive_zero_progress=zero_progress_streak,
            circuit_open=True,
            circuit_breaker_open=True,
            circuit_breaker_code=BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE,
            circuit_reason=reason,
            last_failures=list(last_failures),
            sessions_history=list(sessions_history),
            cooldown_remaining_sec=0.0,
            next_launch_at="",
            active_channel_id=None,
            active_episode_id=None,
            active_clip_index=0,
            active_clip_total=0,
            receipt=dict(receipt) if isinstance(receipt, Mapping) else receipt,
            error_code=BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE,
            error=reason,
            message=reason,
            finished_at=_utc_now_iso(),
        )

    try:
        while True:
            if cancel_event.is_set():
                _finalize_stopped()
                return

            # For Session >= 2 (or sequential Queue 2), re-verify 4-Plane Lock & stage fresh notebook
            if cur_staged is None:
                _update_batch_worker_state(
                    qk,
                    run_id,
                    active=True,
                    state="launching",
                    supervisor_state="LAUNCHING_SESSION",
                    session_number=session_number,
                    cooldown_remaining_sec=0.0,
                    next_launch_at="",
                    message=f"Re-verifying 4-Plane GPU Lock & staging '{qk}' Session #{session_number}...",
                )
                try:
                    pre_demand = inspect_queues_demand(gcs)
                    pre_q_info = pre_demand.get(qk) if isinstance(pre_demand.get(qk), Mapping) else {}
                    if int(pre_q_info.get("eligible_gpu_count") or 0) <= 0:
                        _clear_timers()
                        _update_batch_worker_state(
                            qk,
                            run_id,
                            active=False,
                            state="completed",
                            supervisor_state="COMPLETED_EMPTY",
                            session_number=max(0, session_number - 1),
                            episodes_completed_this_run=cumulative_eps,
                            clips_rendered_this_run=cumulative_clips,
                            consecutive_zero_progress=0,
                            sessions_history=list(sessions_history),
                            cooldown_remaining_sec=0.0,
                            next_launch_at="",
                            error=None,
                            error_code=None,
                            message=f"Batch '{qk}' backlog drained cleanly ({cumulative_eps} episode(s) completed).",
                            finished_at=_utc_now_iso(),
                        )
                        return
                    if not cur_gpu_sid:
                        nb_for_qk = (
                            EPISODE_BATCH_NOTEBOOK_NAME
                            if qk == "episodes"
                            else CHARACTER_SWAP_BATCH_NOTEBOOK_NAME
                        )
                        reacq = _acquire_films_gpu_lock(
                            owner_entrypoint="launch_conditional_batch_on_colab",
                            notebook_name=nb_for_qk,
                            launch_mode="autorun",
                            phase="batch_render",
                            target_id=f"{qk}_s{session_number}",
                            remote_state_ref=f"queue/{qk}/",
                            gcs=gcs,
                            env=env,
                            config=config,
                            ignore_local_lock_paths=(sup_lock_path,),
                            health_probe_fn=health_probe_fn,
                        )
                        cur_gpu_sid = str(reacq["session_id"])
                    preload_turbo = _queue_requires_turbo_preload(qk, pre_q_info)
                    cur_staged = stage_batch_colab_notebook(
                        store,
                        qk,
                        preload_turbo_lora=preload_turbo,
                        sync_to_drive=False,
                        drive_sync_fn=drive_sync_fn,
                        config=config,
                        repo_dir=repo_dir,
                        env=env,
                    )
                    cur_staged["gpu_lock_session_id"] = cur_gpu_sid
                except Exception as stage_exc:
                    if isinstance(stage_exc, FilmsError) and stage_exc.code == "COLAB_GPU_BUSY":
                        _clear_timers()
                        _update_batch_worker_state(
                            qk,
                            run_id,
                            active=False,
                            state="failed",
                            supervisor_state="PAUSED_BACKLOG_REMAINING",
                            auto_continue=False,
                            session_number=session_number,
                            episodes_completed_this_run=cumulative_eps,
                            clips_rendered_this_run=cumulative_clips,
                            consecutive_zero_progress=zero_progress_streak,
                            last_failures=list(last_failures),
                            sessions_history=list(sessions_history),
                            cooldown_remaining_sec=0.0,
                            next_launch_at="",
                            error_code="COLAB_GPU_BUSY",
                            error=stage_exc.message,
                            message=f"Halted Session #{session_number} ({stage_exc.code}): {stage_exc.message}",
                            finished_at=_utc_now_iso(),
                        )
                        return
                    if cur_gpu_sid:
                        _release_films_gpu_lock(
                            cur_gpu_sid,
                            pre_boot_abort=True,
                            reason=f"batch_{qk}_session_{session_number}_stage_failed",
                            env=env,
                        )
                        cur_gpu_sid = None
                    if cancel_event.is_set():
                        _finalize_stopped()
                        return
                    s_code = str(getattr(stage_exc, "code", None) or "NOTEBOOK_STAGE_FAILED")
                    s_msg = str(stage_exc)
                    zero_progress_streak += 1
                    fail_entry = {
                        "session_number": session_number,
                        "worker_id": "",
                        "error_code": s_code,
                        "error": s_msg[:400],
                        "stop_reason": "staging_error",
                        "finished_at": _utc_now_iso(),
                    }
                    last_failures = (last_failures + [fail_entry])[-3:]
                    sessions_history = (
                        sessions_history
                        + [
                            {
                                "session_number": session_number,
                                "worker_id": "",
                                "ok": False,
                                "stop_reason": "staging_error",
                                "error_code": s_code,
                                "error": s_msg[:400],
                                "episodes_completed_delta": 0,
                                "clip_checkpoints_advanced_delta": 0,
                                "made_progress": False,
                                "elapsed_sec": 0.0,
                                "finished_at": fail_entry["finished_at"],
                            }
                        ]
                    )[-20:]
                    live_ac = _read_live_auto_continue()
                    if not live_ac:
                        _clear_timers()
                        _update_batch_worker_state(
                            qk,
                            run_id,
                            active=False,
                            state="failed",
                            supervisor_state="PAUSED_BACKLOG_REMAINING",
                            auto_continue=False,
                            session_number=session_number,
                            consecutive_zero_progress=zero_progress_streak,
                            last_failures=list(last_failures),
                            sessions_history=list(sessions_history),
                            error_code=s_code,
                            error=s_msg,
                            message=f"Session #{session_number} staging failed ({s_code}): {s_msg}",
                            finished_at=_utc_now_iso(),
                        )
                        return
                    if zero_progress_streak >= eff_max_zero:
                        _finalize_circuit_open(sess_elapsed=0.0, receipt=None)
                        return
                    # Cooldown before retrying staging
                    wake_event.clear()
                    next_iso = datetime.fromtimestamp(
                        time.time() + eff_cooldown_sec, tz=timezone.utc
                    ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
                    with _BATCH_AUTORUN_LOCK:
                        _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0
                        _BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = time.monotonic() + eff_cooldown_sec
                    _update_batch_worker_state(
                        qk,
                        run_id,
                        active=True,
                        state="cooldown",
                        supervisor_state="COOLDOWN",
                        session_number=session_number,
                        consecutive_zero_progress=zero_progress_streak,
                        last_failures=list(last_failures),
                        sessions_history=list(sessions_history),
                        cooldown_sec=eff_cooldown_sec,
                        cooldown_remaining_sec=round(eff_cooldown_sec, 2),
                        next_launch_at=next_iso,
                        message=f"Staging failed ({s_code}); cooling down {eff_cooldown_sec:.0f}s before retry...",
                    )
                    _wait_cooldown_interruptible(eff_cooldown_sec, cancel_event, wake_event, cooldown_wait_fn)
                    _clear_timers()
                    if cancel_event.is_set():
                        _finalize_stopped()
                        return
                    if not _read_live_auto_continue():
                        _update_batch_worker_state(
                            qk,
                            run_id,
                            active=False,
                            state="failed",
                            supervisor_state="PAUSED_BACKLOG_REMAINING",
                            auto_continue=False,
                            cooldown_remaining_sec=0.0,
                            next_launch_at="",
                            error_code=s_code,
                            error=s_msg,
                            message=f"Auto-Continue disarmed during cooldown after staging error ({s_code}).",
                            finished_at=_utc_now_iso(),
                        )
                        return
                    session_number += 1
                    cur_staged = None
                    continue

            if cur_gpu_sid:
                cur_staged["gpu_lock_session_id"] = cur_gpu_sid

            # Capture pre-session GCS progress snapshot
            try:
                before_snap = snapshot_queue_progress(gcs, qk)
            except Exception:
                before_snap = {
                    "completed_ids": set(),
                    "clips_done_by_job": {},
                    "eligible_gpu_count": 0,
                    "active_leased_count": 0,
                    "active_job": None,
                }

            sess_start_mono = time.monotonic()
            sess_started_iso = _utc_now_iso()
            with _BATCH_AUTORUN_LOCK:
                _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = sess_start_mono
                _BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = 0.0

            act_before = before_snap.get("active_job") if isinstance(before_snap.get("active_job"), Mapping) else None
            _update_batch_worker_state(
                qk,
                run_id,
                active=True,
                state="running",
                supervisor_state="DRAINING_ACTIVE",
                session_number=session_number,
                worker_id=str(cur_staged.get("worker_id") or ""),
                notebook_name=str(cur_staged.get("notebook_name") or ""),
                colab_url=str(cur_staged.get("colab_url") or ""),
                download_url=str(cur_staged.get("download_url") or ""),
                preload_turbo_lora=bool(cur_staged.get("preload_turbo_lora", False)),
                session_started_at=sess_started_iso,
                session_elapsed_sec=0.0,
                cooldown_remaining_sec=0.0,
                next_launch_at="",
                active_channel_id=(act_before.get("channel_id") if act_before else None),
                active_episode_id=(act_before.get("episode_id") if act_before else None),
                active_clip_index=int(act_before.get("active_clip_index") or 0) if act_before else 0,
                active_clip_total=int(act_before.get("clip_count") or 0) if act_before else 0,
                error=None,
                error_code=None,
                message=f"Draining '{qk}' backlog — Session #{session_number} ({cur_staged.get('notebook_name')})...",
            )

            last_gcs_poll = {"mono": 0.0}

            def _on_worker_state(_ev: Dict[str, Any]) -> None:
                now_m = time.monotonic()
                if (now_m - last_gcs_poll["mono"]) < 2.0:
                    return
                last_gcs_poll["mono"] = now_m
                _heartbeat_films_gpu_lock(cur_gpu_sid, remote_state_ref=f"queue/{qk}/", env=env)
                try:
                    live_snap = snapshot_queue_progress(gcs, qk)
                    act_live = live_snap.get("active_job")
                    if isinstance(act_live, Mapping):
                        _update_batch_worker_state(
                            qk,
                            run_id,
                            active_channel_id=act_live.get("channel_id") or None,
                            active_episode_id=act_live.get("episode_id") or None,
                            active_clip_index=int(act_live.get("active_clip_index") or 0),
                            active_clip_total=int(act_live.get("clip_count") or 0),
                        )
                except Exception:
                    pass

            try:
                res = _invoke_batch_worker_runner(
                    target_runner,
                    run_id,
                    cancel_event,
                    cur_staged,
                    headless=headless,
                    repo_dir=repo_dir,
                    max_runtime_sec=max_runtime_sec,
                    keepalive_interval_sec=keepalive_sec,
                    state_callback=_on_worker_state,
                )
            except Exception as worker_exc:
                res = {
                    "ok": False,
                    "state": "failed",
                    "error_code": str(getattr(worker_exc, "code", None) or "COLAB_WORKER_EXCEPTION"),
                    "error": str(worker_exc),
                    "receipt": None,
                }

            sess_elapsed = round(max(0.0, time.monotonic() - sess_start_mono), 2)
            with _BATCH_AUTORUN_LOCK:
                _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0

            ok_flag = bool(res.get("ok", True))
            receipt = res.get("receipt") if isinstance(res.get("receipt"), Mapping) else None
            err_code = str(res.get("error_code") or "").strip() or None
            err_msg = str(res.get("error") or "").strip() or None
            stop_reason = (
                str(receipt.get("stop_reason") or "").strip()
                if isinstance(receipt, Mapping)
                else (str(res.get("stop_reason") or "").strip() or (err_code or ""))
            )

            # Release Plane 4 BEFORE cooldown or exit (fenced by session_id; probes remote planes if not terminal_verified)
            if cur_gpu_sid:
                term_ok = bool(isinstance(receipt, Mapping) and receipt.get("unassign_invoked") is True)
                pre_abort = bool(res.get("pre_boot_abort", False))
                _release_films_gpu_lock(
                    cur_gpu_sid,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason=f"batch_{qk}_session_{session_number}_done",
                    gcs=gcs,
                    env=env,
                    config=config,
                    health_probe_fn=health_probe_fn,
                    ignore_local_lock_paths=(sup_lock_path,),
                )
                cur_gpu_sid = None

            # 1. Operator Stop takes immediate precedence (0 further launches)
            if cancel_event.is_set() or str(res.get("state") or "").lower() == "stopped":
                _finalize_stopped(sess_elapsed=sess_elapsed, receipt=receipt)
                return

            # 2. Abnormal exit -> immediately reclaim dead worker's exact unexpired lease (Trap T-01 / EC-07)
            if (not ok_flag) or (receipt is None):
                try:
                    reclaim_jobs_for_dead_worker(
                        gcs,
                        str(cur_staged.get("worker_id") or ""),
                        queue_kind=qk,
                    )
                except Exception:
                    pass
            try:
                reclaim_or_fail_expired_leases(gcs)
            except Exception:
                pass

            # 3. Post-session GCS progress snapshot & demand re-check
            after_snap = snapshot_queue_progress(gcs, qk)
            demand_post = inspect_queues_demand(gcs)
            q_post = demand_post.get(qk) if isinstance(demand_post.get(qk), Mapping) else {}
            eligible_remaining = int(q_post.get("eligible_gpu_count") or 0)
            delta = compute_progress_delta(before_snap, after_snap, receipt=receipt)

            cumulative_eps += int(delta["episodes_completed_delta"])
            cumulative_clips += int(delta["clip_checkpoints_advanced_delta"])
            sess_finished_iso = _utc_now_iso()
            sessions_history = (
                sessions_history
                + [
                    {
                        "session_number": session_number,
                        "worker_id": str(cur_staged.get("worker_id") or ""),
                        "ok": ok_flag,
                        "stop_reason": stop_reason,
                        "error_code": err_code,
                        "error": err_msg,
                        "episodes_completed_delta": int(delta["episodes_completed_delta"]),
                        "clip_checkpoints_advanced_delta": int(delta["clip_checkpoints_advanced_delta"]),
                        "made_progress": bool(delta["made_progress"]),
                        "elapsed_sec": sess_elapsed,
                        "finished_at": sess_finished_iso,
                    }
                ]
            )[-20:]

            live_ac = _read_live_auto_continue()

            # 4. Truth Table: Empty queue -> COMPLETED_EMPTY (0 further launches)
            if eligible_remaining <= 0:
                if ok_flag or delta["made_progress"]:
                    zero_progress_streak = 0
                final_legacy = "completed" if (ok_flag or cumulative_eps > 0 or delta["made_progress"]) else "failed"
                done_msg = (
                    str(res.get("message"))
                    if (session_number == 1 and res.get("message") and final_legacy == "completed")
                    else (
                        f"Batch '{qk}' backlog drained cleanly across {session_number} session(s) "
                        f"({cumulative_eps} episode(s), {cumulative_clips} clip checkpoint(s))."
                        if final_legacy == "completed"
                        else f"Batch '{qk}' exited with error ({err_code or 'FAILED'}): {err_msg or 'unknown error'}"
                    )
                )
                _clear_timers()
                _update_batch_worker_state(
                    qk,
                    run_id,
                    active=False,
                    state=final_legacy,
                    supervisor_state="COMPLETED_EMPTY",
                    session_number=session_number,
                    session_elapsed_sec=sess_elapsed,
                    episodes_completed_this_run=cumulative_eps,
                    clips_rendered_this_run=cumulative_clips,
                    consecutive_zero_progress=zero_progress_streak,
                    last_failures=list(last_failures),
                    sessions_history=list(sessions_history),
                    cooldown_remaining_sec=0.0,
                    next_launch_at="",
                    active_channel_id=None,
                    active_episode_id=None,
                    active_clip_index=0,
                    active_clip_total=0,
                    receipt=dict(receipt) if isinstance(receipt, Mapping) else None,
                    error=(None if final_legacy == "completed" else err_msg),
                    error_code=(None if final_legacy == "completed" else err_code),
                    message=done_msg,
                    finished_at=sess_finished_iso,
                )
                return

            # 5. Truth Table: Remaining backlog with Auto-Continue OFF -> PAUSED_BACKLOG_REMAINING
            if not live_ac:
                final_legacy = "completed" if ok_flag else "failed"
                pause_msg = (
                    f"Session #{session_number} completed; {eligible_remaining} episode(s) remain queued (Auto-Continue OFF)."
                    if ok_flag
                    else f"Session #{session_number} failed ({err_code or 'FAILED'}): {err_msg or 'worker error'} ({eligible_remaining} remaining)."
                )
                _clear_timers()
                _update_batch_worker_state(
                    qk,
                    run_id,
                    active=False,
                    state=final_legacy,
                    supervisor_state="PAUSED_BACKLOG_REMAINING",
                    auto_continue=False,
                    session_number=session_number,
                    session_elapsed_sec=sess_elapsed,
                    episodes_completed_this_run=cumulative_eps,
                    clips_rendered_this_run=cumulative_clips,
                    consecutive_zero_progress=zero_progress_streak,
                    last_failures=list(last_failures),
                    sessions_history=list(sessions_history),
                    cooldown_remaining_sec=0.0,
                    next_launch_at="",
                    active_channel_id=None,
                    active_episode_id=None,
                    active_clip_index=0,
                    active_clip_total=0,
                    receipt=dict(receipt) if isinstance(receipt, Mapping) else None,
                    error=(None if ok_flag else err_msg),
                    error_code=(None if ok_flag else err_code),
                    message=pause_msg,
                    finished_at=sess_finished_iso,
                )
                return

            # 6. Truth Table: Remaining backlog with Auto-Continue ON -> progress delta + 3-strike circuit breaker
            if delta["made_progress"]:
                zero_progress_streak = 0
            else:
                zero_progress_streak += 1
                fail_entry = {
                    "session_number": session_number,
                    "worker_id": str(cur_staged.get("worker_id") or ""),
                    "error_code": err_code or "ZERO_PROGRESS_SESSION",
                    "error": (
                        err_msg
                        or f"Session #{session_number} exited with 0 episodes completed and 0 clip checkpoints advanced (stop_reason={stop_reason or 'unknown'})."
                    )[:400],
                    "stop_reason": stop_reason,
                    "finished_at": sess_finished_iso,
                }
                last_failures = (last_failures + [fail_entry])[-3:]
                if zero_progress_streak >= eff_max_zero:
                    _finalize_circuit_open(sess_elapsed=sess_elapsed, receipt=receipt)
                    return

            # 7. Enter COOLDOWN (30-60s) before Session #(N+1)
            wake_event.clear()
            next_launch_iso = datetime.fromtimestamp(
                time.time() + eff_cooldown_sec, tz=timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            with _BATCH_AUTORUN_LOCK:
                _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0
                _BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = time.monotonic() + eff_cooldown_sec

            _update_batch_worker_state(
                qk,
                run_id,
                active=True,
                state="cooldown",
                supervisor_state="COOLDOWN",
                session_number=session_number,
                session_elapsed_sec=sess_elapsed,
                episodes_completed_this_run=cumulative_eps,
                clips_rendered_this_run=cumulative_clips,
                consecutive_zero_progress=zero_progress_streak,
                last_failures=list(last_failures),
                sessions_history=list(sessions_history),
                cooldown_sec=eff_cooldown_sec,
                cooldown_remaining_sec=round(eff_cooldown_sec, 2),
                next_launch_at=next_launch_iso,
                active_channel_id=None,
                active_episode_id=None,
                active_clip_index=0,
                active_clip_total=0,
                receipt=dict(receipt) if isinstance(receipt, Mapping) else None,
                error=None,
                error_code=None,
                message=(
                    f"Cooling down {eff_cooldown_sec:.0f}s before Session #{session_number + 1} "
                    f"({eligible_remaining} episode(s) remaining)..."
                ),
            )

            _wait_cooldown_interruptible(eff_cooldown_sec, cancel_event, wake_event, cooldown_wait_fn)
            _clear_timers()

            if cancel_event.is_set():
                _finalize_stopped(sess_elapsed=sess_elapsed, receipt=receipt)
                return

            if not _read_live_auto_continue():
                _update_batch_worker_state(
                    qk,
                    run_id,
                    active=False,
                    state=("completed" if ok_flag else "failed"),
                    supervisor_state="PAUSED_BACKLOG_REMAINING",
                    auto_continue=False,
                    session_number=session_number,
                    session_elapsed_sec=sess_elapsed,
                    episodes_completed_this_run=cumulative_eps,
                    clips_rendered_this_run=cumulative_clips,
                    consecutive_zero_progress=zero_progress_streak,
                    last_failures=list(last_failures),
                    sessions_history=list(sessions_history),
                    cooldown_remaining_sec=0.0,
                    next_launch_at="",
                    message=(
                        f"Auto-Continue disarmed during cooldown; paused cleanly with "
                        f"{eligible_remaining} queued episode(s)."
                    ),
                    finished_at=_utc_now_iso(),
                )
                return

            # Post-cooldown empty check (in case operator cancelled remaining jobs during cooldown)
            try:
                reclaim_or_fail_expired_leases(gcs)
            except Exception:
                pass
            demand_after_cd = inspect_queues_demand(gcs)
            rem_after_cd = int(((demand_after_cd.get(qk) or {}).get("eligible_gpu_count")) or 0)
            if rem_after_cd <= 0:
                _update_batch_worker_state(
                    qk,
                    run_id,
                    active=False,
                    state="completed",
                    supervisor_state="COMPLETED_EMPTY",
                    session_number=session_number,
                    session_elapsed_sec=sess_elapsed,
                    episodes_completed_this_run=cumulative_eps,
                    clips_rendered_this_run=cumulative_clips,
                    consecutive_zero_progress=0,
                    last_failures=list(last_failures),
                    sessions_history=list(sessions_history),
                    cooldown_remaining_sec=0.0,
                    next_launch_at="",
                    error=None,
                    error_code=None,
                    message=f"Batch '{qk}' backlog became empty during cooldown — 0 wasted boots.",
                    finished_at=_utc_now_iso(),
                )
                return

            session_number += 1
            cur_staged = None
    finally:
        _clear_timers()
        if cur_gpu_sid:
            _release_films_gpu_lock(
                cur_gpu_sid,
                pre_boot_abort=False,
                terminal_verified=False,
                reason=f"batch_{qk}_supervisor_exit",
                gcs=gcs,
                env=env,
                config=config,
                health_probe_fn=health_probe_fn,
                ignore_local_lock_paths=(sup_lock_path,),
            )
            cur_gpu_sid = None
        _release_batch_supervisor_flock(lock_fd)


def launch_conditional_batch_on_colab(
    store: ChannelGCSStore,
    *,
    mode: str = "autorun",
    queue_filter: Optional[str] = None,
    headless: bool = False,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    auto_continue: bool = False,
    cooldown_sec: Optional[float] = None,
    max_zero_progress_sessions: Optional[int] = None,
    cooldown_wait_fn: Optional[Callable[..., Any]] = None,
    adopt_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Smart Conditional Batch Launcher for `platodoom films` ("Open Batch in Colab ↗" / "Auto-Run Batch ▶").

    1. Atomically checks ALL 4 GPU Exclusivity Planes (`platodoom/leases.py`) under
       `colab_gpu_session.lock` BEFORE staging, Drive syncing, or booting a browser —
       failing fast with `FilmsError("COLAB_GPU_BUSY", status_code=409)` whenever ANY
       plane (Plane 1 GCS active.json, Plane 2 active leases/local batch locks, Plane 3
       live vLLM `/health`, Plane 4 local GPU lock) is busy (zero silent preemption,
       zero `already_running` masking).
    2. Reuses Plane 2's `inspect_queues_demand(gcs, queue_scope="all")` result (`0`
       duplicate GCS calls): if zero eligible GPU jobs exist across all clear planes,
       returns `noop=True` without writing Plane 4 or launching a GPU.
    3. Strictly enforces `max_concurrent_sessions = 1` sequential FIFO draining ordered by
       `(earliest_queued_at, 0 if queue == "episodes" else 1)`, releasing Plane 4 before
       `30–60 s` cooldowns and re-verifying + re-acquiring Plane 4 before Session `N+1`.
    """
    global _BATCH_SEQUENCE_CANCEL_EVENT, _BATCH_SEQUENCE_THREAD

    eff_mode = str(mode or "autorun").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported batch Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    qfilter = str(queue_filter or "all").strip().lower()
    if qfilter in ("", "both"):
        qfilter = "all"
    if qfilter not in ("all", "episodes", "swap"):
        raise FilmsValidationError(
            "INVALID_QUEUE_KIND",
            f"Unsupported queue_filter '{queue_filter}'. Expected 'all', 'episodes', or 'swap'.",
            status_code=400,
        )

    eff_env = dict(env) if env is not None else store._eff_env()
    settings = _resolve_batch_colab_settings(config=config, env=eff_env)
    eff_cooldown_sec = resolve_autocontinue_cooldown_sec(
        cooldown_sec,
        settings=settings,
        allow_short_for_test=False,
    )
    eff_max_zero = (
        max(1, int(max_zero_progress_sessions))
        if max_zero_progress_sessions is not None
        else int(settings["auto_continue_max_zero_progress_sessions"])
    )

    gcs = store._gcs()
    gcs.require_bucket()
    candidate_kinds: Tuple[str, ...] = ("episodes", "swap") if qfilter == "all" else (qfilter,)

    with _BATCH_LAUNCH_MUTEX:
        def _select_fifo_batch_target(demand_obj: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
            if not isinstance(demand_obj, Mapping):
                return None
            eligible: List[Tuple[str, Mapping[str, Any]]] = []
            for qk_cand in candidate_kinds:
                q_info = demand_obj.get(qk_cand) if isinstance(demand_obj.get(qk_cand), Mapping) else {}
                if int(q_info.get("eligible_gpu_count") or 0) > 0:
                    eligible.append((qk_cand, q_info))
            if not eligible:
                return None
            eligible.sort(
                key=lambda pair: (
                    str(pair[1].get("earliest_queued_at") or "9999-12-31T23:59:59Z"),
                    0 if pair[0] == "episodes" else 1,
                )
            )
            first_qk = eligible[0][0]
            first_nb = (
                EPISODE_BATCH_NOTEBOOK_NAME
                if first_qk == "episodes"
                else CHARACTER_SWAP_BATCH_NOTEBOOK_NAME
            )
            return {
                "notebook_name": first_nb,
                "target_id": first_qk,
                "remote_state_ref": f"queue/{first_qk}/",
                "phase": "batch_render",
                "eligible_targets": eligible,
            }

        gpu_lock_res = _acquire_films_gpu_lock(
            owner_entrypoint="launch_conditional_batch_on_colab",
            notebook_name=EPISODE_BATCH_NOTEBOOK_NAME,
            launch_mode=eff_mode,
            phase="batch_render",
            target_id=qfilter,
            remote_state_ref=f"queue/{qfilter}/",
            gcs=gcs,
            env=eff_env,
            config=config,
            adopt_session_id=adopt_gpu_session_id,
            health_probe_fn=health_probe_fn,
            select_target_fn=_select_fifo_batch_target,
        )

        demand = gpu_lock_res.get("demand")
        if not isinstance(demand, Mapping):
            from platodoom.batch_queue import inspect_queues_demand

            demand = inspect_queues_demand(gcs, queue_scope="all")

        if gpu_lock_res.get("noop") or not gpu_lock_res.get("acquired"):
            noop_msg = (
                "Both batch queues are empty — no Colab GPU launched"
                if qfilter == "all"
                else f"Batch queue '{qfilter}' is empty — no Colab GPU launched"
            )
            with _BATCH_AUTORUN_LOCK:
                _BATCH_AUTORUN_STATE["noop"] = True
                _BATCH_AUTORUN_STATE["last_demand_ms"] = float(demand.get("elapsed_ms") or 0.0)
                if not _BATCH_AUTORUN_STATE.get("active"):
                    _BATCH_AUTORUN_STATE["state"] = "idle"
                    _BATCH_AUTORUN_STATE["message"] = noop_msg
                    _BATCH_AUTORUN_STATE["updated_at"] = _utc_now_iso()
            return {
                "ok": True,
                "mode": eff_mode,
                "noop": True,
                "already_running": False,
                "remote_active": False,
                "launched": [],
                "staged": [],
                "demand": demand,
                "message": noop_msg,
                "batch_autorun": get_batch_colab_autorun_status(gcs=None),
            }

        gpu_lock_sid = str(gpu_lock_res["session_id"])
        selected_meta = gpu_lock_res.get("selected") if isinstance(gpu_lock_res.get("selected"), Mapping) else {}
        eligible_targets: List[Tuple[str, Mapping[str, Any]]] = list(selected_meta.get("eligible_targets") or [])
        if not eligible_targets:
            for qk_cand in candidate_kinds:
                q_info = demand.get(qk_cand) if isinstance(demand.get(qk_cand), Mapping) else {}
                if int(q_info.get("eligible_gpu_count") or 0) > 0:
                    eligible_targets.append((qk_cand, q_info))
            eligible_targets.sort(
                key=lambda pair: (
                    str(pair[1].get("earliest_queued_at") or "9999-12-31T23:59:59Z"),
                    0 if pair[0] == "episodes" else 1,
                )
            )

        # In open_tab mode strictly launch the single highest-priority FIFO queue (1-GPU exclusivity)
        if eff_mode == "open_tab" and len(eligible_targets) > 1:
            eligible_targets = [eligible_targets[0]]

        first_qk, first_q_info = eligible_targets[0]
        first_sup_fd: Optional[int] = None
        staged_list: List[Dict[str, Any]] = []

        try:
            if eff_mode == "autorun" and worker_fn is None:
                _preflight_autorun_environment()

            if eff_mode == "autorun":
                first_sup_fd = _acquire_batch_supervisor_flock(first_qk, env=eff_env)
                if first_sup_fd is None:
                    raise FilmsError(
                        "COLAB_GPU_BUSY",
                        f"COLAB_GPU_BUSY (plane2_batch_queue): Local batch supervisor lock for '{first_qk}' is already held.",
                        status_code=409,
                        details={
                            "blocking_plane": "plane2_batch_queue",
                            "holder": {"queue_kind": first_qk, "lock_path": str(_resolve_batch_supervisor_lock_path(first_qk, env=eff_env))},
                            "remediation": f"Wait for the active '{first_qk}' batch supervisor to finish before starting another.",
                        },
                    )

            for idx, (qk_item, q_info) in enumerate(eligible_targets):
                preload_turbo = _queue_requires_turbo_preload(qk_item, q_info)
                staged_item = stage_batch_colab_notebook(
                    store,
                    qk_item,
                    preload_turbo_lora=preload_turbo,
                    sync_to_drive=(eff_mode == "open_tab"),
                    drive_sync_fn=drive_sync_fn,
                    config=config,
                    repo_dir=repo_dir,
                    env=eff_env,
                )
                if idx == 0:
                    staged_item["gpu_lock_session_id"] = gpu_lock_sid
                staged_list.append(staged_item)
        except Exception:
            _release_batch_supervisor_flock(first_sup_fd)
            if not gpu_lock_res.get("adopted"):
                _release_films_gpu_lock(
                    gpu_lock_sid,
                    pre_boot_abort=True,
                    reason="launch_conditional_batch_pre_boot_abort",
                    env=eff_env,
                )
            raise

        launched_kinds = [s["queue_kind"] for s in staged_list]
        now_iso = _utc_now_iso()

        if eff_mode == "open_tab":
            with _BATCH_AUTORUN_LOCK:
                _BATCH_AUTORUN_STATE["noop"] = False
                _BATCH_AUTORUN_STATE["mode"] = "open_tab"
                _BATCH_AUTORUN_STATE["last_demand_ms"] = float(demand.get("elapsed_ms") or 0.0)
                for st_item in staged_list:
                    qk = st_item["queue_kind"]
                    slot = _BATCH_AUTORUN_STATE["workers"][qk]
                    if not slot.get("active"):
                        slot.update(
                            {
                                "run_id": f"btab_{secrets.token_hex(4)}",
                                "worker_id": st_item["worker_id"],
                                "active": False,
                                "state": "opened",
                                "mode": "open_tab",
                                "notebook_name": st_item["notebook_name"],
                                "colab_url": st_item["colab_url"],
                                "download_url": st_item["download_url"],
                                "preload_turbo_lora": st_item["preload_turbo_lora"],
                                "message": (
                                    f"Synced {st_item['notebook_name']} for '{qk}' queue to Google Drive. "
                                    "Opened in Colab — click Runtime -> Run all."
                                ),
                                "error": None,
                                "error_code": None,
                                "started_at": now_iso,
                                "updated_at": now_iso,
                                "finished_at": now_iso,
                            }
                        )
                _recompute_aggregate_batch_state_locked()

            nb_names = ", ".join(s["notebook_name"] for s in staged_list)
            return {
                "ok": True,
                "mode": "open_tab",
                "gpu_lock_session_id": gpu_lock_sid,
                "noop": False,
                "already_running": False,
                "launched": launched_kinds,
                "staged": staged_list,
                "colab_url": staged_list[0]["colab_url"],
                "download_url": staged_list[0]["download_url"],
                "demand": demand,
                "message": f"Synced {nb_names} to Google Drive for FIFO queue: {', '.join(launched_kinds)}.",
                "batch_autorun": get_batch_colab_autorun_status(),
            }

        target_runner = worker_fn if worker_fn is not None else run_selenium_colab_batch_worker
        soft_limit_sec = int(settings["session_soft_limit_sec"])

        def _init_slot_dict(
            r_id: str,
            st_item: Mapping[str, Any],
            *,
            state_str: str,
            msg: str,
        ) -> Dict[str, Any]:
            return {
                "run_id": r_id,
                "worker_id": st_item["worker_id"],
                "active": True,
                "state": state_str,
                "supervisor_state": "LAUNCHING_SESSION",
                "auto_continue": bool(auto_continue),
                "session_number": 1,
                "session_started_at": "",
                "session_elapsed_sec": 0.0,
                "session_soft_limit_sec": soft_limit_sec,
                "episodes_completed_this_run": 0,
                "cumulative_episodes_completed": 0,
                "clips_rendered_this_run": 0,
                "cumulative_clips_rendered": 0,
                "consecutive_zero_progress": 0,
                "max_zero_progress_sessions": eff_max_zero,
                "circuit_open": False,
                "circuit_breaker_open": False,
                "circuit_reason": None,
                "circuit_breaker_code": None,
                "last_failures": [],
                "last_failure_causes": [],
                "cooldown_sec": eff_cooldown_sec,
                "cooldown_remaining_sec": 0.0,
                "next_launch_at": "",
                "active_channel_id": None,
                "active_episode_id": None,
                "active_clip_index": 0,
                "active_clip_total": 0,
                "sessions_history": [],
                "mode": "autorun",
                "notebook_name": st_item["notebook_name"],
                "colab_url": st_item["colab_url"],
                "download_url": st_item["download_url"],
                "preload_turbo_lora": st_item["preload_turbo_lora"],
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": msg,
                "error": None,
                "error_code": None,
                "output_tail": "",
                "receipt": None,
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }

        # Strict 1-GPU Exclusivity (`max_concurrent_sessions = 1`): always sequential FIFO!
        if len(staged_list) >= 2:
            seq_cancel = threading.Event()
            run_specs = []
            with _BATCH_AUTORUN_LOCK:
                _BATCH_AUTORUN_STATE["noop"] = False
                _BATCH_AUTORUN_STATE["mode"] = "autorun"
                _BATCH_AUTORUN_STATE["last_demand_ms"] = float(demand.get("elapsed_ms") or 0.0)
                _BATCH_SEQUENCE_CANCEL_EVENT = seq_cancel
                for idx, st_item in enumerate(staged_list):
                    qk = st_item["queue_kind"]
                    r_id = f"brun_{qk[:2]}_{secrets.token_hex(5)}"
                    q_ev = threading.Event()
                    w_ev = threading.Event()
                    _BATCH_CANCEL_EVENTS[qk] = q_ev
                    _BATCH_COOLDOWN_WAKE_EVENTS[qk] = w_ev
                    _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0
                    _BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = 0.0
                    slot = _BATCH_AUTORUN_STATE["workers"][qk]
                    slot.update(
                        _init_slot_dict(
                            r_id,
                            st_item,
                            state_str=("launching" if idx == 0 else "queued_local"),
                            msg=(
                                f"Launching {st_item['notebook_name']}..."
                                if idx == 0
                                else f"Queued sequentially behind '{first_qk}' (1-GPU exclusivity)..."
                            ),
                        )
                    )
                    run_specs.append((idx, r_id, q_ev, w_ev, st_item))
                _recompute_aggregate_batch_state_locked()

            def _run_sequential_pair() -> None:
                for idx, r_id, q_ev, w_ev, st_item in run_specs:
                    qk_item = str(st_item["queue_kind"])
                    if seq_cancel.is_set() or q_ev.is_set():
                        if idx == 0:
                            _release_batch_supervisor_flock(first_sup_fd)
                            if not gpu_lock_res.get("adopted"):
                                _release_films_gpu_lock(
                                    gpu_lock_sid,
                                    pre_boot_abort=True,
                                    reason="sequential_batch_cancelled_before_start",
                                    env=eff_env,
                                )
                        _update_batch_worker_state(
                            qk_item,
                            r_id,
                            active=False,
                            state="stopped",
                            supervisor_state="STOPPED_BY_USER",
                            auto_continue=False,
                            error=None,
                            error_code="CANCELLED",
                            message="Sequential batch launch cancelled before start.",
                            finished_at=_utc_now_iso(),
                        )
                        continue
                    if idx == 0:
                        _run_single_queue_supervisor(
                            store=store,
                            gcs=gcs,
                            qk=qk_item,
                            run_id=r_id,
                            cancel_event=q_ev,
                            wake_event=w_ev,
                            initial_staged=st_item,
                            lock_fd=first_sup_fd,
                            target_runner=target_runner,
                            headless=headless,
                            repo_dir=repo_dir,
                            config=config,
                            env=eff_env,
                            settings=settings,
                            eff_cooldown_sec=eff_cooldown_sec,
                            eff_max_zero=eff_max_zero,
                            cooldown_wait_fn=cooldown_wait_fn,
                            drive_sync_fn=drive_sync_fn,
                            initial_gpu_session_id=(None if gpu_lock_res.get("adopted") else gpu_lock_sid),
                            health_probe_fn=health_probe_fn,
                        )
                    else:
                        q2_fd = _acquire_batch_supervisor_flock(qk_item, env=eff_env)
                        if q2_fd is None:
                            _update_batch_worker_state(
                                qk_item,
                                r_id,
                                active=False,
                                state="failed",
                                supervisor_state="PAUSED_BACKLOG_REMAINING",
                                auto_continue=False,
                                error_code="COLAB_GPU_BUSY",
                                error=f"Local supervisor lock for '{qk_item}' is already held.",
                                message=f"Skipped sequential '{qk_item}' (COLAB_GPU_BUSY).",
                                finished_at=_utc_now_iso(),
                            )
                            continue
                        _run_single_queue_supervisor(
                            store=store,
                            gcs=gcs,
                            qk=qk_item,
                            run_id=r_id,
                            cancel_event=q_ev,
                            wake_event=w_ev,
                            initial_staged=None,
                            lock_fd=q2_fd,
                            target_runner=target_runner,
                            headless=headless,
                            repo_dir=repo_dir,
                            config=config,
                            env=eff_env,
                            settings=settings,
                            eff_cooldown_sec=eff_cooldown_sec,
                            eff_max_zero=eff_max_zero,
                            cooldown_wait_fn=cooldown_wait_fn,
                            drive_sync_fn=drive_sync_fn,
                            initial_gpu_session_id=None,
                            health_probe_fn=health_probe_fn,
                        )

            seq_thread = threading.Thread(
                target=_run_sequential_pair,
                name="films-batch-seq-coordinator",
                daemon=True,
            )
            with _BATCH_AUTORUN_LOCK:
                _BATCH_SEQUENCE_THREAD = seq_thread
            seq_thread.start()
            exec_plan = "sequential"
        else:
            st_item = staged_list[0]
            qk = st_item["queue_kind"]
            r_id = f"brun_{qk[:2]}_{secrets.token_hex(5)}"
            q_ev = threading.Event()
            w_ev = threading.Event()
            with _BATCH_AUTORUN_LOCK:
                _BATCH_AUTORUN_STATE["noop"] = False
                _BATCH_AUTORUN_STATE["mode"] = "autorun"
                _BATCH_AUTORUN_STATE["last_demand_ms"] = float(demand.get("elapsed_ms") or 0.0)
                _BATCH_CANCEL_EVENTS[qk] = q_ev
                _BATCH_COOLDOWN_WAKE_EVENTS[qk] = w_ev
                _BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0
                _BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = 0.0
                slot = _BATCH_AUTORUN_STATE["workers"][qk]
                slot.update(
                    _init_slot_dict(
                        r_id,
                        st_item,
                        state_str="launching",
                        msg=f"Staged {st_item['notebook_name']}. Launching Colab Batch Auto-Run...",
                    )
                )
                w_thread = threading.Thread(
                    target=_run_single_queue_supervisor,
                    kwargs={
                        "store": store,
                        "gcs": gcs,
                        "qk": qk,
                        "run_id": r_id,
                        "cancel_event": q_ev,
                        "wake_event": w_ev,
                        "initial_staged": st_item,
                        "lock_fd": first_sup_fd,
                        "target_runner": target_runner,
                        "headless": headless,
                        "repo_dir": repo_dir,
                        "config": config,
                        "env": eff_env,
                        "settings": settings,
                        "eff_cooldown_sec": eff_cooldown_sec,
                        "eff_max_zero": eff_max_zero,
                        "cooldown_wait_fn": cooldown_wait_fn,
                        "drive_sync_fn": drive_sync_fn,
                        "initial_gpu_session_id": (None if gpu_lock_res.get("adopted") else gpu_lock_sid),
                        "health_probe_fn": health_probe_fn,
                    },
                    name=f"films-batch-{qk}-{r_id}",
                    daemon=True,
                )
                _BATCH_WORKER_THREADS[qk] = w_thread
                _recompute_aggregate_batch_state_locked()

            w_thread.start()
            exec_plan = "single"

        nb_names = ", ".join(s["notebook_name"] for s in staged_list)
        return {
            "ok": True,
            "mode": "autorun",
            "gpu_lock_session_id": gpu_lock_sid,
            "noop": False,
            "already_running": False,
            "auto_continue": bool(auto_continue),
            "cooldown_sec": eff_cooldown_sec,
            "execution_plan": exec_plan,
            "launched": launched_kinds,
            "staged": staged_list,
            "colab_url": staged_list[0]["colab_url"],
            "download_url": staged_list[0]["download_url"],
            "demand": demand,
            "message": f"Started Colab Batch Auto-Run ({nb_names}) for queue(s): {', '.join(launched_kinds)}.",
            "batch_autorun": get_batch_colab_autorun_status(),
        }


# ---------------------------------------------------------------------------
# FS-037 Part 1: Strictly Isolated `Qwen/Qwen-Image-2.1` Image Studio Staging
# & Live Worker Auto-Run (`films_image_studio` — ZERO shared MiniMax state!)
# ---------------------------------------------------------------------------
IMAGE_STUDIO_NOTEBOOK_NAME: str = "Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_BACKING_NOTEBOOK: str = "notebooks/Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_BROWSER_PROFILE_SLUG: str = "films_image_studio"
IMAGE_STUDIO_GCS_LAUNCHER_PATH: str = "image_studio/launchers/Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")

DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 30
MIN_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 5
MAX_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 180
DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 28800
MIN_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 60
MAX_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 86400
VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS: Tuple[str, ...] = ("bf16", "int8_convrot", "auto")
DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION: str = "bf16"

_IMAGE_STUDIO_AUTORUN_LOCK = threading.Lock()
_IMAGE_STUDIO_CANCEL_EVENT: Optional[threading.Event] = None
_IMAGE_STUDIO_WORKER_THREAD: Optional[threading.Thread] = None
_IMAGE_STUDIO_AUTORUN_STATE: Dict[str, Any] = {
    "run_id": "",
    "session_id": "",
    "active": False,
    "state": "idle",
    "mode": "",
    "precision": DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION,
    "notebook_name": IMAGE_STUDIO_NOTEBOOK_NAME,
    "colab_url": "",
    "download_url": "",
    "idle_timeout_min": DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    "session_soft_limit_sec": DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
    "cell_current": 0,
    "cell_total": 0,
    "kernel_state": "",
    "message": "Idle — click Boot & Open in Colab or Boot & Auto-Run to start Qwen-Image-2.1.",
    "error": None,
    "error_code": None,
    "output_tail": "",
    "receipt": None,
    "stop_reason": None,
    "started_at": "",
    "updated_at": "",
    "finished_at": "",
}


def generate_image_studio_session_id() -> str:
    """Generates a unique, UTC-sortable Image Studio worker session ID."""
    return f"img_sess_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def validate_image_studio_session_params(
    *,
    idle_timeout_min: Any = DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: Any = DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
) -> Tuple[int, int]:
    """Fail-fast validation for Image Studio idle timeout (5..180 min) and soft limit (60..86400 s)."""
    eff_idle = DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN if idle_timeout_min is None else idle_timeout_min
    if (
        isinstance(eff_idle, bool)
        or not isinstance(eff_idle, int)
        or eff_idle < MIN_IMAGE_STUDIO_IDLE_TIMEOUT_MIN
        or eff_idle > MAX_IMAGE_STUDIO_IDLE_TIMEOUT_MIN
    ):
        raise FilmsValidationError(
            "INVALID_IDLE_TIMEOUT",
            f"idle_timeout_min must be an integer in [{MIN_IMAGE_STUDIO_IDLE_TIMEOUT_MIN}, {MAX_IMAGE_STUDIO_IDLE_TIMEOUT_MIN}] (got {idle_timeout_min!r}).",
            status_code=400,
        )

    eff_soft = DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC if session_soft_limit_sec is None else session_soft_limit_sec
    if (
        isinstance(eff_soft, bool)
        or not isinstance(eff_soft, int)
        or eff_soft < MIN_IMAGE_STUDIO_SOFT_LIMIT_SEC
        or eff_soft > MAX_IMAGE_STUDIO_SOFT_LIMIT_SEC
    ):
        raise FilmsValidationError(
            "INVALID_SESSION_SOFT_LIMIT",
            f"session_soft_limit_sec must be an integer in [{MIN_IMAGE_STUDIO_SOFT_LIMIT_SEC}, {MAX_IMAGE_STUDIO_SOFT_LIMIT_SEC}] (got {session_soft_limit_sec!r}).",
            status_code=400,
        )

    return int(eff_idle), int(eff_soft)


def validate_image_studio_weight_precision(
    precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION,
) -> str:
    """
    Fail-fast validation for Image Studio ComfyUI weight precision (`'bf16'`, `'int8_convrot'`, `'auto'`).
    Defaults `None` to `'bf16'`; raises HTTP 400 (`INVALID_WEIGHT_PRECISION`) otherwise.
    """
    if precision is None:
        return DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION
    if not isinstance(precision, str):
        raise FilmsValidationError(
            "INVALID_WEIGHT_PRECISION",
            f"precision must be a string in {VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS} (got {precision!r}).",
            status_code=400,
        )
    norm = precision.strip().lower()
    if norm not in VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS:
        raise FilmsValidationError(
            "INVALID_WEIGHT_PRECISION",
            f"Unsupported weight precision '{precision}'. Expected one of {VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS}.",
            status_code=400,
        )
    return norm


def build_configured_image_studio_notebook_dict(
    *,
    gcs_bucket: str,
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    session_id: str,
    idle_timeout_min: int = DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
    precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Dict[str, Any], str, str]:
    """
    Loads tracked `notebooks/Qwen_Image_2_1_Studio.ipynb` into memory, stamps all
    6 `@param` fields (including `WEIGHT_PRECISION`) without mutating disk files,
    runs the secret leak guard, and preserves `colab.gpuType="A100"` &
    `colab.machine_shape="hm"`.
    """
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            "A configured GCS bucket is required to stage Qwen_Image_2_1_Studio.ipynb.",
            status_code=400,
        )
    sid = str(session_id or "").strip()
    if not sid:
        raise FilmsValidationError(
            "MISSING_SESSION_ID",
            "session_id is required to configure Qwen_Image_2_1_Studio.ipynb.",
            status_code=400,
        )
    idle_min, soft_sec = validate_image_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
    )
    eff_precision = validate_image_studio_weight_precision(precision)
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID

    nb_name = IMAGE_STUDIO_NOTEBOOK_NAME
    template_path = _resolve_notebook_template_path(
        IMAGE_STUDIO_BACKING_NOTEBOOK,
        repo_dir=repo_dir,
        env=env,
    )
    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse tracked notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "SESSION_ID": json.dumps(sid),
        "IDLE_TIMEOUT_MIN": str(idle_min),
        "SESSION_SOFT_LIMIT_SEC": str(soft_sec),
        "WEIGHT_PRECISION": json.dumps(eff_precision),
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)
        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {
        "GCS_BUCKET",
        "GCS_PROJECT_ID",
        "SESSION_ID",
        "IDLE_TIMEOUT_MIN",
        "SESSION_SOFT_LIMIT_SEC",
        "WEIGHT_PRECISION",
    }
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked Image Studio notebook '{nb_name}' is missing expected @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    if qkind == "episodes":
        _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)
    meta = nb.setdefault("metadata", {})
    meta.setdefault("accelerator", "GPU")
    colab_meta = meta.setdefault("colab", {})
    colab_meta["name"] = nb_name
    colab_meta["gpuType"] = str(colab_meta.get("gpuType") or "A100")
    colab_meta["machine_shape"] = str(colab_meta.get("machine_shape") or "hm")
    return nb, nb_name, str(template_path)


def resolve_staged_image_studio_notebook_path(
    filename: str = IMAGE_STUDIO_NOTEBOOK_NAME,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """
    Strictly validates `filename` (no path separators, `..`, or control chars; must end in `.ipynb`)
    and returns `(<PLATODOOM_HOME> / "staged_notebooks" / "image_studio" / filename).resolve()`.
    """
    if not isinstance(filename, str):
        raise FilmsValidationError("INVALID_FILENAME", "Notebook filename must be a string.", status_code=400)
    clean = filename.strip()
    if (
        not clean
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in clean)
        or not clean.lower().endswith(".ipynb")
    ):
        raise FilmsValidationError(
            "INVALID_FILENAME",
            f"Invalid staged Image Studio notebook filename '{filename}'.",
            status_code=400,
        )
    home = _resolve_platodoom_home(env=env)
    return (home / "staged_notebooks" / "image_studio" / clean).resolve()


def write_local_configured_image_studio_notebook(
    notebook_obj: Mapping[str, Any],
    *,
    filename: str = IMAGE_STUDIO_NOTEBOOK_NAME,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Atomically writes the stamped Image Studio `.ipynb` locally with `0o600` permissions."""
    out_path = resolve_staged_image_studio_notebook_path(filename, env=env)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(out_path.parent.parent), 0o700)
        os.chmod(str(out_path.parent), 0o700)
    except OSError:
        pass

    payload = json.dumps(notebook_obj, indent=1, ensure_ascii=False)
    tmp_path = out_path.parent / f".{out_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(out_path))
        try:
            os.chmod(str(out_path), 0o600)
        except OSError:
            pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return out_path


def stage_image_studio_colab_notebook(
    gcs: Any,
    *,
    session_id: Optional[str] = None,
    idle_timeout_min: int = DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
    precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION,
    sync_to_drive: bool = False,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Stages `Qwen_Image_2_1_Studio.ipynb` locally (`0o600`) and to GCS
    (`image_studio/launchers/Qwen_Image_2_1_Studio.ipynb`). When `sync_to_drive=True`
    (`open_tab`), syncs ONLY the lightweight `.ipynb` shell to Google Drive
    `PLATODOOM_COLAB_LAUNCHERS/` and fails fast with `DRIVE_AUTH_REQUIRED` (HTTP 401)
    if Drive write scope is absent (never returning `#create=true`).
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)
    idle_min, soft_sec = validate_image_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
    )
    eff_precision = validate_image_studio_weight_precision(precision)
    sid = str(session_id or "").strip() or generate_image_studio_session_id()

    nb_dict, nb_name, template_path = build_configured_image_studio_notebook_dict(
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        session_id=sid,
        idle_timeout_min=idle_min,
        session_soft_limit_sec=soft_sec,
        precision=eff_precision,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_image_studio_notebook(
        nb_dict,
        filename=nb_name,
        env=eff_env,
    )

    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    uploaded_nb = gcs.put_bytes(
        IMAGE_STUDIO_GCS_LAUNCHER_PATH,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    download_url = f"/api/image-studio/notebook/{urllib.parse.quote(nb_name, safe='')}"
    gcs_nb_uri = str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{IMAGE_STUDIO_GCS_LAUNCHER_PATH}")

    colab_url = ""
    drive_file_id: Optional[str] = None
    drive_folder_name: Optional[str] = None
    drive_notebook_name: Optional[str] = None
    drive_sync_mode = "skipped"

    if sync_to_drive:
        drive_filename = _build_drive_launcher_filename(nb_name, "image_studio", sid)
        sync_callable = drive_sync_fn or sync_notebook_shell_to_drive
        try:
            drive_res = sync_callable(
                nb_bytes,
                drive_filename=drive_filename,
                config=config,
                env=eff_env,
            )
        except FilmsError as exc:
            merged_details = dict(exc.details) if isinstance(exc.details, Mapping) else {}
            merged_details.update(
                {
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                }
            )
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=merged_details) from exc

        colab_url = str((drive_res or {}).get("colab_url") or "").strip()
        if not colab_url or "#create=true" in colab_url:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Drive notebook sync for '{drive_filename}' did not return a valid Colab URL.",
                status_code=502,
                details={
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                },
            )
        drive_file_id = str((drive_res or {}).get("file_id") or "").strip() or None
        drive_folder_name = str((drive_res or {}).get("folder_name") or DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        drive_notebook_name = str((drive_res or {}).get("name") or drive_filename)
        drive_sync_mode = str((drive_res or {}).get("mode") or "create")

    return {
        "ok": True,
        "storage_backend": "gcs",
        "session_id": sid,
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "idle_timeout_min": idle_min,
        "session_soft_limit_sec": soft_sec,
        "precision": eff_precision,
        "notebook_name": nb_name,
        "backing_notebook": IMAGE_STUDIO_BACKING_NOTEBOOK,
        "template_path": template_path,
        "local_notebook_path": str(local_nb_path),
        "gcs_notebook_object_path": IMAGE_STUDIO_GCS_LAUNCHER_PATH,
        "gcs_notebook_uri": gcs_nb_uri,
        "colab_url": colab_url,
        "drive_file_id": drive_file_id,
        "drive_folder_name": drive_folder_name,
        "drive_notebook_name": drive_notebook_name,
        "drive_sync_mode": drive_sync_mode,
        "download_url": download_url,
    }


def parse_image_studio_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]:
    """
    Extracts the latest structured JSON payload from `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>`
    emitted by `Qwen_Image_2_1_Studio.ipynb` immediately prior to `runtime.unassign()`.
    """
    if not combined_output:
        return None
    matches = IMAGE_STUDIO_RECEIPT_SENTINEL_RE.findall(combined_output)
    for raw_json in reversed(matches):
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def get_image_studio_colab_autorun_status() -> Dict[str, Any]:
    """Returns a thread-safe deep copy of the isolated Image Studio Auto-Run state."""
    with _IMAGE_STUDIO_AUTORUN_LOCK:
        return copy.deepcopy(_IMAGE_STUDIO_AUTORUN_STATE)


def _update_image_studio_autorun_state(run_id: str, **updates: Any) -> bool:
    """Updates `_IMAGE_STUDIO_AUTORUN_STATE` strictly iff `run_id` still matches."""
    with _IMAGE_STUDIO_AUTORUN_LOCK:
        if run_id and _IMAGE_STUDIO_AUTORUN_STATE.get("run_id") != run_id:
            return False
        _IMAGE_STUDIO_AUTORUN_STATE.update(updates)
        _IMAGE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()
        return True


def stop_image_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]:
    """
    Signals cancellation strictly to the isolated Image Studio Auto-Run worker thread.
    NEVER touches MiniMax `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`.
    """
    global _IMAGE_STUDIO_CANCEL_EVENT, _IMAGE_STUDIO_WORKER_THREAD

    with _IMAGE_STUDIO_AUTORUN_LOCK:
        ev = _IMAGE_STUDIO_CANCEL_EVENT
        worker = _IMAGE_STUDIO_WORKER_THREAD
        if ev is not None:
            ev.set()
        if _IMAGE_STUDIO_AUTORUN_STATE.get("active"):
            _IMAGE_STUDIO_AUTORUN_STATE["state"] = "stopping"
            _IMAGE_STUDIO_AUTORUN_STATE["message"] = "Stopping Image Studio Colab Auto-Run browser..."
            _IMAGE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()

    if wait_sec > 0 and worker is not None and worker.is_alive() and worker is not threading.current_thread():
        worker.join(timeout=float(wait_sec))

    return get_image_studio_colab_autorun_status()


def _run_selenium_colab_image_studio_worker(
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    max_runtime_sec: float = 30600.0,
    keepalive_interval_sec: float = 20.0,
    poll_interval_sec: float = 2.5,
    receipt_grace_sec: float = 3.0,
    state_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Executes staged `Qwen_Image_2_1_Studio.ipynb` in a dedicated Selenium profile
    (`session_slug="films_image_studio"`) completely isolated from MiniMax-H3 runs.

    Receipt-First Unassign Handling:
      Calls `parse_image_studio_receipt_from_output(combinedOutput)` BEFORE checking
      `dialogErrors` or browser disconnects so `google.colab.runtime.unassign()`
      transitions cleanly to `state="offline"`, `error=None`, `ok=True`.
    """
    driver = None
    sid = str(staged.get("session_id") or "")
    nb_name = str(staged.get("notebook_name") or IMAGE_STUDIO_NOTEBOOK_NAME)
    local_nb = Path(str(staged.get("local_notebook_path") or ""))
    started_iso = _utc_now_iso()
    run_started_mono = time.time()
    observed_receipt: Optional[Dict[str, Any]] = None
    receipt_first_seen_mono: Optional[float] = None
    last_output_tail = ""
    last_colab_url = str(staged.get("colab_url") or "")
    final_state = "failed"
    eff_poll = max(0.01, float(poll_interval_sec))

    def _emit_state(**fields: Any) -> None:
        _update_image_studio_autorun_state(run_id, **fields)
        if callable(state_callback):
            try:
                state_callback({"run_id": run_id, "session_id": sid, **fields})
            except Exception:
                pass

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService

        pcs = _import_provision_colab_helpers()
        _emit_state(
            active=True,
            state="launching",
            session_id=sid,
            notebook_name=nb_name,
            message=f"Starting isolated Brave/Chrome session ({IMAGE_STUDIO_BROWSER_PROFILE_SLUG}) for {nb_name}...",
            started_at=started_iso,
        )

        project_root = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        profile_dir = pcs._sync_headless_browser_profile(
            project_root,
            session_slug=IMAGE_STUDIO_BROWSER_PROFILE_SLUG,
        )

        options = webdriver.ChromeOptions()
        detected_browser = pcs._detect_chromium_browser_binary()
        if detected_browser:
            options.binary_location = detected_browser
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,960")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        cd_bin = pcs._resolve_chromedriver_executable()
        if cd_bin:
            driver = webdriver.Chrome(service=ChromeService(executable_path=cd_bin), options=options)
        else:
            driver = webdriver.Chrome(options=options)

        if cancel_event.is_set():
            final_state = "stopped"
            return {
                "ok": False,
                "run_id": run_id,
                "session_id": sid,
                "notebook_name": nb_name,
                "state": "stopped",
                "error_code": "CANCELLED",
                "error": "Image Studio Auto-Run cancelled before notebook upload.",
                "receipt": None,
                "stop_reason": "cancelled",
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        if not local_nb.is_file():
            raise FilmsError(
                "STAGED_NOTEBOOK_MISSING",
                f"Locally staged Image Studio notebook '{local_nb}' is missing.",
                status_code=500,
            )

        _emit_state(
            state="opening",
            message=f"Uploading stamped {nb_name} into Google Colab (zero Drive OAuth)...",
        )

        code_cell_count = 0
        uploaded_ok = bool(pcs._upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=35.0))
        if uploaded_ok:
            hydrate_deadline = time.time() + 30.0
            while time.time() < hydrate_deadline:
                if cancel_event.is_set():
                    final_state = "stopped"
                    return {
                        "ok": False,
                        "run_id": run_id,
                        "session_id": sid,
                        "notebook_name": nb_name,
                        "state": "stopped",
                        "error_code": "CANCELLED",
                        "error": "Image Studio Auto-Run stopped during notebook hydration.",
                        "receipt": None,
                        "stop_reason": "cancelled",
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                        status_code=503,
                    )
                try:
                    info = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                    code_cell_count = int(info.get("codeCells") or 0)
                    if code_cell_count >= 4:
                        cur_u = str(info.get("url") or cur_url)
                        if cur_u:
                            last_colab_url = cur_u
                            _emit_state(colab_url=cur_u)
                        break
                except Exception:
                    pass
                cancel_event.wait(min(1.0, eff_poll))

        if code_cell_count < 4:
            cur_url = ""
            try:
                cur_url = str(driver.current_url or "")
            except Exception:
                pass
            if "accounts.google.com" in cur_url:
                raise FilmsError(
                    "COLAB_AUTH_EXPIRED",
                    "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                    status_code=503,
                )
            raise FilmsError(
                "COLAB_HYDRATION_FAILED",
                f"Colab did not finish loading '{nb_name}' code cells (detected {code_cell_count} of 4 code cells). Verify Colab login via `platodoom auth`.",
                status_code=503,
            )

        _emit_state(
            state="triggering",
            cell_total=code_cell_count,
            message=f"Loaded {code_cell_count} code cells in {nb_name}. Triggering Run All...",
        )

        triggered = False
        for _attempt in range(1, 4):
            if cancel_event.is_set():
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Image Studio Auto-Run stopped while triggering Run All.",
                    "receipt": None,
                    "stop_reason": "cancelled",
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }
            try:
                if bool(driver.execute_script(pcs.COLAB_RUN_ALL_JS)):
                    triggered = True
                    break
            except Exception:
                pass
            cancel_event.wait(min(2.0, eff_poll))

        if not triggered:
            raise FilmsError(
                "COLAB_RUN_ALL_FAILED",
                f"Opened '{nb_name}' in Colab, but Run All could not be triggered automatically.",
                status_code=502,
            )

        exec_started_mono = time.time()
        last_keepalive_mono = exec_started_mono
        eff_keepalive = max(5.0, float(keepalive_interval_sec or 20.0))

        _emit_state(
            state="running",
            cell_current=1,
            cell_total=code_cell_count,
            message=f"Running {nb_name} live Qwen/Qwen-Image-2.1 worker (Cell 1/{code_cell_count})...",
        )

        while time.time() - exec_started_mono < float(max_runtime_sec):
            if cancel_event.wait(eff_poll):
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Image Studio Auto-Run browser stopped by operator.",
                    "receipt": observed_receipt,
                    "stop_reason": "cancelled",
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }

            try:
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url and observed_receipt is None:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab session redirected to accounts.google.com mid-run. Run `platodoom auth`.",
                        status_code=503,
                    )
            except FilmsError:
                raise
            except Exception:
                if observed_receipt is not None:
                    break

            try:
                clicked = driver.execute_script(COLAB_AUTO_CONFIRM_DIALOGS_JS)
                if clicked:
                    _emit_state(message=f"Auto-confirmed Colab trust dialog ('{clicked}')...")
            except Exception:
                pass

            try:
                dom = driver.execute_script(pcs.COLAB_DOM_INSPECT_JS) or {}
            except Exception as exc:
                if observed_receipt is not None:
                    break
                raise FilmsError(
                    "COLAB_BROWSER_DISCONNECTED",
                    f"Lost connection to Colab browser window: {exc}",
                    status_code=502,
                ) from exc

            kernel_state = str(dom.get("kernelState") or "")
            active_idx = int(dom.get("activeIdx") if dom.get("activeIdx") is not None else -1)
            completed_count = int(dom.get("completedCount") or 0)
            cell_errors = [str(e) for e in (dom.get("cellErrors") or []) if str(e).strip()]
            dialog_errors = [str(e) for e in (dom.get("dialogErrors") or []) if str(e).strip()]
            outage_banners = [str(e) for e in (dom.get("outageBanners") or []) if str(e).strip()]
            session_limit_dialogs = [str(e) for e in (dom.get("sessionLimitDialogs") or []) if str(e).strip()]
            combined_out = str(dom.get("combinedOutput") or "")
            if combined_out:
                last_output_tail = combined_out[-2000:]

            try:
                cinfo = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                detected_total = int(cinfo.get("codeCells") or 0)
                if detected_total >= 4:
                    code_cell_count = detected_total
            except Exception:
                pass

            # 1. Receipt-First Unassign Check (MUST run BEFORE dialogErrors check!)
            parsed_receipt = parse_image_studio_receipt_from_output(combined_out)
            if parsed_receipt is not None:
                observed_receipt = parsed_receipt
                if receipt_first_seen_mono is None:
                    receipt_first_seen_mono = time.time()

            if observed_receipt is not None:
                disconnected_signal = (
                    kernel_state.lower() in ("disconnected", "dead", "not_connected")
                    or any("disconnected" in d.lower() for d in dialog_errors)
                    or (completed_count >= code_cell_count and active_idx == -1)
                    or (
                        bool(observed_receipt.get("unassign_invoked"))
                        and receipt_first_seen_mono is not None
                        and (time.time() - receipt_first_seen_mono) >= float(receipt_grace_sec)
                    )
                )
                if disconnected_signal:
                    final_state = "offline"
                    stop_r = str(observed_receipt.get("stop_reason") or "user_shutdown")
                    jobs_done = int(observed_receipt.get("jobs_completed") or 0)
                    done_msg = (
                        f"Image Studio worker shut down cleanly (stop={stop_r}, "
                        f"jobs_completed={jobs_done}; runtime.unassign() verified)."
                    )
                    _emit_state(
                        active=False,
                        state="offline",
                        cell_current=code_cell_count,
                        cell_total=code_cell_count,
                        kernel_state=kernel_state or "disconnected",
                        output_tail=last_output_tail,
                        receipt=observed_receipt,
                        stop_reason=stop_r,
                        error=None,
                        error_code=None,
                        message=done_msg,
                        finished_at=_utc_now_iso(),
                    )
                    return {
                        "ok": True,
                        "run_id": run_id,
                        "session_id": sid,
                        "notebook_name": nb_name,
                        "colab_url": last_colab_url,
                        "state": "offline",
                        "error_code": None,
                        "error": None,
                        "receipt": observed_receipt,
                        "stop_reason": stop_r,
                        "output_tail": last_output_tail,
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }

            # 2. Pre-Receipt Genuine Error Classification
            if cell_errors:
                raise FilmsError(
                    "COLAB_CELL_ERROR",
                    f"Colab Image Studio cell error ({nb_name}): {cell_errors[0][:360]}",
                    status_code=502,
                )
            if session_limit_dialogs:
                raise FilmsError(
                    "COLAB_SESSION_LIMIT",
                    f"Colab session limit reached while running {nb_name}: {session_limit_dialogs[0][:280]}",
                    status_code=503,
                )
            if outage_banners:
                raise FilmsError(
                    "COLAB_RUNTIME_OUTAGE",
                    f"Colab GPU provisioning outage ({nb_name}): {outage_banners[0][:280]}",
                    status_code=503,
                )
            if dialog_errors:
                raise FilmsError(
                    "COLAB_RUNTIME_ERROR",
                    f"Colab runtime error ({nb_name}): {dialog_errors[0][:280]}",
                    status_code=502,
                )

            display_cell = (active_idx + 1) if active_idx >= 0 else max(1, min(completed_count + 1, code_cell_count))
            k_suffix = f" | kernel: {kernel_state}" if kernel_state else ""
            _emit_state(
                state="running",
                cell_current=display_cell,
                cell_total=code_cell_count,
                kernel_state=kernel_state,
                output_tail=last_output_tail,
                message=f"Image Studio live worker — Cell {display_cell}/{code_cell_count} ({completed_count} done{k_suffix})...",
            )

            if time.time() - last_keepalive_mono >= eff_keepalive:
                try:
                    driver.execute_script(pcs.COLAB_KEEPALIVE_PING_JS)
                except Exception:
                    pass
                _heartbeat_films_gpu_lock(
                    str(staged.get("gpu_lock_session_id") or "").strip() or None,
                    remote_state_ref="image_studio/session/active.json",
                )
                last_keepalive_mono = time.time()

        if observed_receipt is not None:
            final_state = "offline"
            stop_r = str(observed_receipt.get("stop_reason") or "user_shutdown")
            done_msg = f"Image Studio worker shut down cleanly (stop={stop_r}; receipt verified)."
            _emit_state(
                active=False,
                state="offline",
                output_tail=last_output_tail,
                receipt=observed_receipt,
                stop_reason=stop_r,
                error=None,
                error_code=None,
                message=done_msg,
                finished_at=_utc_now_iso(),
            )
            return {
                "ok": True,
                "run_id": run_id,
                "session_id": sid,
                "notebook_name": nb_name,
                "colab_url": last_colab_url,
                "state": "offline",
                "error_code": None,
                "error": None,
                "receipt": observed_receipt,
                "stop_reason": stop_r,
                "output_tail": last_output_tail,
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        raise FilmsError(
            "COLAB_MONITOR_TIMEOUT",
            f"Image Studio Auto-Run ({nb_name}) exceeded the {int(max_runtime_sec // 60)}-minute monitor ceiling.",
            status_code=504,
        )

    except FilmsError as exc:
        final_state = "failed"
        _emit_state(
            active=False,
            state="failed",
            error=exc.message,
            error_code=exc.code,
            output_tail=last_output_tail,
            message=f"Image Studio Auto-Run failed ({exc.code}): {exc.message}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "session_id": sid,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": exc.code,
            "error": exc.message,
            "receipt": observed_receipt,
            "stop_reason": "error",
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    except Exception as exc:
        final_state = "failed"
        err_str = str(exc)
        _emit_state(
            active=False,
            state="failed",
            error=err_str,
            error_code="COLAB_WORKER_EXCEPTION",
            output_tail=last_output_tail,
            message=f"Image Studio Auto-Run failed: {err_str}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "session_id": sid,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": "COLAB_WORKER_EXCEPTION",
            "error": err_str,
            "receipt": observed_receipt,
            "stop_reason": "error",
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    finally:
        if driver is not None:
            if final_state == "failed":
                try:
                    driver.execute_script(pcs.COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
            try:
                driver.quit()
            except Exception:
                pass
        if final_state == "stopped":
            _emit_state(
                active=False,
                state="stopped",
                error=None,
                error_code="CANCELLED",
                stop_reason="cancelled",
                message="Image Studio Auto-Run stopped by operator.",
                finished_at=_utc_now_iso(),
            )


def launch_image_studio_on_colab(
    gcs: Any,
    *,
    mode: str = "open_tab",
    session_id: Optional[str] = None,
    idle_timeout_min: int = DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
    precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION,
    headless: bool = False,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    adopt_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY` HTTP 409)
    BEFORE preflight, staging, Drive sync, or browser boot (zero silent preemption), then
    stages and launches `Qwen_Image_2_1_Studio.ipynb` in `open_tab` or `autorun` mode.
    """
    global _IMAGE_STUDIO_CANCEL_EVENT, _IMAGE_STUDIO_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Image Studio Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    idle_min, soft_sec = validate_image_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
    )
    eff_precision = validate_image_studio_weight_precision(precision)
    gcs.require_bucket()
    eff_env = dict(env) if env is not None else None

    # Mandatory 4-Plane 1-GPU Exclusivity Lock BEFORE preflight, staging, Drive sync, or browser boot!
    gpu_lock_res = _acquire_films_gpu_lock(
        owner_entrypoint="launch_image_studio_on_colab",
        notebook_name=IMAGE_STUDIO_NOTEBOOK_NAME,
        launch_mode=eff_mode,
        phase="image_studio",
        target_id=str(session_id).strip() if session_id else None,
        remote_state_ref="image_studio/session/active.json",
        gcs=gcs,
        env=eff_env,
        config=config,
        adopt_session_id=adopt_gpu_session_id,
        health_probe_fn=health_probe_fn,
    )
    gpu_session_id = str(gpu_lock_res["session_id"])

    try:
        if eff_mode == "autorun" and worker_fn is None:
            _preflight_autorun_environment()

        staged = stage_image_studio_colab_notebook(
            gcs,
            session_id=session_id,
            idle_timeout_min=idle_min,
            session_soft_limit_sec=soft_sec,
            precision=eff_precision,
            sync_to_drive=(eff_mode == "open_tab"),
            drive_sync_fn=drive_sync_fn,
            config=config,
            repo_dir=repo_dir,
            env=eff_env,
        )
    except Exception:
        if not gpu_lock_res.get("adopted"):
            _release_films_gpu_lock(
                gpu_session_id,
                pre_boot_abort=True,
                reason="launch_image_studio_pre_boot_abort",
                env=eff_env,
            )
        raise

    staged["gpu_lock_session_id"] = gpu_session_id
    now_iso = _utc_now_iso()
    sid = str(staged["session_id"])

    if eff_mode == "open_tab":
        with _IMAGE_STUDIO_AUTORUN_LOCK:
            if not _IMAGE_STUDIO_AUTORUN_STATE.get("active"):
                _IMAGE_STUDIO_AUTORUN_STATE.update(
                    {
                        "run_id": f"imgtab_{secrets.token_hex(4)}",
                        "session_id": sid,
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "precision": eff_precision,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged["download_url"],
                        "idle_timeout_min": idle_min,
                        "session_soft_limit_sec": soft_sec,
                        "message": (
                            f"Synced {staged['notebook_name']} (session {sid}) to Google Drive. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "error_code": None,
                        "receipt": None,
                        "stop_reason": None,
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "gpu_lock_session_id": gpu_session_id,
            **staged,
            "message": (
                f"Synced {staged['notebook_name']} to Google Drive for session {sid}. "
                "Click Runtime -> Run all in Colab."
            ),
            "autorun": get_image_studio_colab_autorun_status(),
        }

    run_id = f"imgrun_{secrets.token_hex(5)}"
    cancel_ev = threading.Event()
    max_runtime_sec = float(soft_sec) + 1800.0
    is_real_worker = worker_fn is None
    target_runner = worker_fn if worker_fn is not None else _run_selenium_colab_image_studio_worker

    with _IMAGE_STUDIO_AUTORUN_LOCK:
        _IMAGE_STUDIO_CANCEL_EVENT = cancel_ev
        _IMAGE_STUDIO_AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "session_id": sid,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "precision": eff_precision,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged["download_url"],
                "idle_timeout_min": idle_min,
                "session_soft_limit_sec": soft_sec,
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']}. Launching isolated Image Studio Colab Auto-Run...",
                "error": None,
                "error_code": None,
                "output_tail": "",
                "receipt": None,
                "stop_reason": None,
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )

    def _invoke_worker() -> None:
        res: Any = None
        try:
            res = target_runner(
                run_id,
                cancel_ev,
                staged,
                headless=bool(headless),
                repo_dir=repo_dir,
                max_runtime_sec=max_runtime_sec,
                keepalive_interval_sec=20.0,
            )
        except Exception as exc:
            _update_image_studio_autorun_state(
                run_id,
                active=False,
                state="failed",
                error=str(exc),
                error_code="COLAB_WORKER_EXCEPTION",
                stop_reason="error",
                message=f"Image Studio Auto-Run failed: {exc}",
                finished_at=_utc_now_iso(),
            )
            return
        finally:
            if not gpu_lock_res.get("adopted"):
                rec_out = res.get("receipt") if isinstance(res, Mapping) else None
                term_ok = bool(isinstance(rec_out, Mapping) and rec_out.get("unassign_invoked") is True)
                pre_abort = bool(is_real_worker and isinstance(res, Mapping) and res.get("pre_boot_abort") is True)
                _release_films_gpu_lock(
                    gpu_session_id,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason="launch_image_studio_worker_exit",
                    gcs=gcs,
                    env=eff_env,
                    config=config,
                    health_probe_fn=health_probe_fn,
                )

        with _IMAGE_STUDIO_AUTORUN_LOCK:
            if _IMAGE_STUDIO_AUTORUN_STATE.get("run_id") == run_id and _IMAGE_STUDIO_AUTORUN_STATE.get("active"):
                ok_flag = True if not isinstance(res, Mapping) else bool(res.get("ok", True))
                res_state = (
                    str(res.get("state") or ("offline" if ok_flag else "failed"))
                    if isinstance(res, Mapping)
                    else ("offline" if ok_flag else "failed")
                )
                _IMAGE_STUDIO_AUTORUN_STATE["active"] = False
                _IMAGE_STUDIO_AUTORUN_STATE["state"] = res_state
                if isinstance(res, Mapping):
                    if res.get("receipt") is not None:
                        _IMAGE_STUDIO_AUTORUN_STATE["receipt"] = res.get("receipt")
                    if res.get("stop_reason") is not None:
                        _IMAGE_STUDIO_AUTORUN_STATE["stop_reason"] = res.get("stop_reason")
                    if res.get("error"):
                        _IMAGE_STUDIO_AUTORUN_STATE["error"] = str(res["error"])
                    if res.get("error_code"):
                        _IMAGE_STUDIO_AUTORUN_STATE["error_code"] = str(res["error_code"])
                    _IMAGE_STUDIO_AUTORUN_STATE["message"] = str(
                        res.get("message")
                        or ("Image Studio worker completed cleanly." if ok_flag else f"Image Studio worker failed: {res.get('error')}")
                    )
                else:
                    _IMAGE_STUDIO_AUTORUN_STATE["message"] = "Image Studio worker completed cleanly."
                _IMAGE_STUDIO_AUTORUN_STATE["finished_at"] = _utc_now_iso()
                _IMAGE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()

    worker_thread = threading.Thread(
        target=_invoke_worker,
        name=f"films-image-studio-{run_id}",
        daemon=True,
    )
    with _IMAGE_STUDIO_AUTORUN_LOCK:
        _IMAGE_STUDIO_WORKER_THREAD = worker_thread
    worker_thread.start()

    return {
        "ok": True,
        "mode": "autorun",
        "gpu_lock_session_id": gpu_session_id,
        "run_id": run_id,
        **staged,
        "message": f"Started isolated Image Studio Colab Auto-Run ({staged['notebook_name']}, session {sid}).",
        "autorun": get_image_studio_colab_autorun_status(),
    }


# ---------------------------------------------------------------------------
# FS-041 Part 1: Strictly Isolated `VoxCPM2` + `Qwen3-TTS` Voice Studio Staging
# & Live Worker Auto-Run (`films_voice_studio` — ZERO shared MiniMax/Image state!)
# ---------------------------------------------------------------------------
VOICE_STUDIO_NOTEBOOK_NAME: str = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"
VOICE_STUDIO_BACKING_NOTEBOOK: str = "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"
VOICE_STUDIO_BROWSER_PROFILE_SLUG: str = "films_voice_studio"
VOICE_STUDIO_GCS_LAUNCHER_PATH: str = "voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"
VOICE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")

DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN: int = 30
MIN_VOICE_STUDIO_IDLE_TIMEOUT_MIN: int = 5
MAX_VOICE_STUDIO_IDLE_TIMEOUT_MIN: int = 180
DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC: int = 28800
MIN_VOICE_STUDIO_SOFT_LIMIT_SEC: int = 60
MAX_VOICE_STUDIO_SOFT_LIMIT_SEC: int = 86400
DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING: bool = False
DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE: bool = True

_VOICE_STUDIO_AUTORUN_LOCK = threading.Lock()
_VOICE_STUDIO_CANCEL_EVENT: Optional[threading.Event] = None
_VOICE_STUDIO_WORKER_THREAD: Optional[threading.Thread] = None
_VOICE_STUDIO_AUTORUN_STATE: Dict[str, Any] = {
    "run_id": "",
    "session_id": "",
    "active": False,
    "state": "idle",
    "mode": "",
    "enable_lora_training": DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING,
    "voxcpm_optimize": DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE,
    "notebook_name": VOICE_STUDIO_NOTEBOOK_NAME,
    "colab_url": "",
    "download_url": "",
    "idle_timeout_min": DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN,
    "session_soft_limit_sec": DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC,
    "cell_current": 0,
    "cell_total": 0,
    "kernel_state": "",
    "message": "Idle — click Boot & Open in Colab or Boot & Auto-Run to start VoxCPM2 + Qwen3-TTS Voice Studio.",
    "error": None,
    "error_code": None,
    "output_tail": "",
    "receipt": None,
    "stop_reason": None,
    "started_at": "",
    "updated_at": "",
    "finished_at": "",
}


def generate_voice_studio_session_id() -> str:
    """Generates a unique, UTC-sortable Voice Studio worker session ID."""
    return f"voc_sess_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def validate_voice_studio_session_params(
    *,
    idle_timeout_min: Any = DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: Any = DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC,
    enable_lora_training: Any = DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING,
    voxcpm_optimize: Any = DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE,
) -> Tuple[int, int, bool, bool]:
    """
    Fail-fast validation for Voice Studio idle timeout (`5..180` min),
    session soft limit (`60..86400` s), `enable_lora_training` bool,
    and `voxcpm_optimize` bool.
    """
    eff_idle = DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN if idle_timeout_min is None else idle_timeout_min
    if (
        isinstance(eff_idle, bool)
        or not isinstance(eff_idle, int)
        or eff_idle < MIN_VOICE_STUDIO_IDLE_TIMEOUT_MIN
        or eff_idle > MAX_VOICE_STUDIO_IDLE_TIMEOUT_MIN
    ):
        raise FilmsValidationError(
            "INVALID_IDLE_TIMEOUT",
            f"idle_timeout_min must be an integer in [{MIN_VOICE_STUDIO_IDLE_TIMEOUT_MIN}, {MAX_VOICE_STUDIO_IDLE_TIMEOUT_MIN}] (got {idle_timeout_min!r}).",
            status_code=400,
        )

    eff_soft = DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC if session_soft_limit_sec is None else session_soft_limit_sec
    if (
        isinstance(eff_soft, bool)
        or not isinstance(eff_soft, int)
        or eff_soft < MIN_VOICE_STUDIO_SOFT_LIMIT_SEC
        or eff_soft > MAX_VOICE_STUDIO_SOFT_LIMIT_SEC
    ):
        raise FilmsValidationError(
            "INVALID_SESSION_SOFT_LIMIT",
            f"session_soft_limit_sec must be an integer in [{MIN_VOICE_STUDIO_SOFT_LIMIT_SEC}, {MAX_VOICE_STUDIO_SOFT_LIMIT_SEC}] (got {session_soft_limit_sec!r}).",
            status_code=400,
        )

    eff_lora = DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING if enable_lora_training is None else enable_lora_training
    if not isinstance(eff_lora, bool):
        raise FilmsValidationError(
            "INVALID_LORA_FLAG",
            f"enable_lora_training must be a boolean (got {enable_lora_training!r}).",
            status_code=400,
        )

    eff_opt = DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE if voxcpm_optimize is None else voxcpm_optimize
    if not isinstance(eff_opt, bool):
        raise FilmsValidationError(
            "INVALID_VOXCPM_OPTIMIZE",
            f"voxcpm_optimize must be a boolean (got {voxcpm_optimize!r}).",
            status_code=400,
        )

    return int(eff_idle), int(eff_soft), bool(eff_lora), bool(eff_opt)


def build_configured_voice_studio_notebook_dict(
    *,
    gcs_bucket: str,
    gcs_project_id: str = DEFAULT_GCS_PROJECT_ID,
    session_id: str,
    idle_timeout_min: int = DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC,
    enable_lora_training: bool = DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING,
    voxcpm_optimize: bool = DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Dict[str, Any], str, str]:
    """
    Loads tracked `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` into memory,
    stamps all 6 required `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`,
    `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`)
    plus optional `VOXCPM_OPTIMIZE` if present without mutating disk files,
    enforces `_assert_notebook_has_no_hardcoded_secrets()`, and defaults
    `colab.gpuType` to `"L4"` (FS-041 §2.1 recommended default).
    """
    bucket = str(gcs_bucket or "").strip()
    if not bucket:
        raise FilmsValidationError(
            "GCS_NOT_CONFIGURED",
            f"A configured GCS bucket is required to stage {VOICE_STUDIO_NOTEBOOK_NAME}.",
            status_code=400,
        )
    sid = str(session_id or "").strip()
    if not sid:
        raise FilmsValidationError(
            "MISSING_SESSION_ID",
            f"session_id is required to configure {VOICE_STUDIO_NOTEBOOK_NAME}.",
            status_code=400,
        )
    idle_min, soft_sec, eff_lora, eff_opt = validate_voice_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
        enable_lora_training=enable_lora_training,
        voxcpm_optimize=voxcpm_optimize,
    )
    project_id = str(gcs_project_id or DEFAULT_GCS_PROJECT_ID).strip() or DEFAULT_GCS_PROJECT_ID

    nb_name = VOICE_STUDIO_NOTEBOOK_NAME
    template_path = _resolve_notebook_template_path(
        VOICE_STUDIO_BACKING_NOTEBOOK,
        repo_dir=repo_dir,
        env=env,
    )
    try:
        raw_nb = json.loads(template_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FilmsError(
            "NOTEBOOK_PARSE_ERROR",
            f"Failed to parse tracked notebook template {template_path.name}: {exc}",
            status_code=500,
        ) from exc

    if not isinstance(raw_nb, dict) or not isinstance(raw_nb.get("cells"), list):
        raise FilmsError(
            "NOTEBOOK_INVALID",
            f"Notebook template {template_path.name} is missing a valid 'cells' array.",
            status_code=500,
        )

    nb = copy.deepcopy(raw_nb)
    replacements: Dict[str, str] = {
        "GCS_BUCKET": json.dumps(bucket),
        "GCS_PROJECT_ID": json.dumps(project_id),
        "SESSION_ID": json.dumps(sid),
        "IDLE_TIMEOUT_MIN": str(idle_min),
        "SESSION_SOFT_LIMIT_SEC": str(soft_sec),
        "ENABLE_LORA_TRAINING": "True" if eff_lora else "False",
        "VOXCPM_OPTIMIZE": "True" if eff_opt else "False",
    }

    stamped_keys: set[str] = set()
    for cell in nb.get("cells") or []:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source")
        if isinstance(src, str):
            lines = src.splitlines(keepends=True)
            as_str = True
        elif isinstance(src, list):
            lines = list(src)
            as_str = False
        else:
            continue

        new_lines = []
        for line in lines:
            updated = str(line)
            if "#@param" in updated:
                for key, py_lit in replacements.items():
                    cand, matched = _stamp_param_line(updated, key, py_lit)
                    if matched:
                        updated = cand
                        stamped_keys.add(key)
                        break
            new_lines.append(updated)
        cell["source"] = "".join(new_lines) if as_str else new_lines

    required_keys = {
        "GCS_BUCKET",
        "GCS_PROJECT_ID",
        "SESSION_ID",
        "IDLE_TIMEOUT_MIN",
        "SESSION_SOFT_LIMIT_SEC",
        "ENABLE_LORA_TRAINING",
    }
    missing_keys = sorted(required_keys - stamped_keys)
    if missing_keys:
        raise FilmsError(
            "NOTEBOOK_STAMP_FAILED",
            f"Tracked Voice Studio notebook '{nb_name}' is missing expected @param field(s): {', '.join(missing_keys)}.",
            status_code=500,
        )

    _assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
    if qkind == "episodes":
        _assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)
    meta = nb.setdefault("metadata", {})
    meta.setdefault("accelerator", "GPU")
    colab_meta = meta.setdefault("colab", {})
    colab_meta["name"] = nb_name
    colab_meta["gpuType"] = str(colab_meta.get("gpuType") or "L4")
    return nb, nb_name, str(template_path)


def resolve_staged_voice_studio_notebook_path(
    filename: str = VOICE_STUDIO_NOTEBOOK_NAME,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """
    Strictly validates `filename` (no path separators, `..`, or control chars; must end in `.ipynb`)
    and returns `(<PLATODOOM_HOME> / "staged_notebooks" / "voice_studio" / filename).resolve()`.
    """
    if not isinstance(filename, str):
        raise FilmsValidationError("INVALID_FILENAME", "Notebook filename must be a string.", status_code=400)
    clean = filename.strip()
    if (
        not clean
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in clean)
        or not clean.lower().endswith(".ipynb")
    ):
        raise FilmsValidationError(
            "INVALID_FILENAME",
            f"Invalid staged Voice Studio notebook filename '{filename}'.",
            status_code=400,
        )
    home = _resolve_platodoom_home(env=env)
    return (home / "staged_notebooks" / "voice_studio" / clean).resolve()


def write_local_configured_voice_studio_notebook(
    notebook_obj: Mapping[str, Any],
    *,
    filename: str = VOICE_STUDIO_NOTEBOOK_NAME,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Atomically writes the stamped Voice Studio `.ipynb` locally with `0o600` permissions."""
    out_path = resolve_staged_voice_studio_notebook_path(filename, env=env)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(out_path.parent.parent), 0o700)
        os.chmod(str(out_path.parent), 0o700)
    except OSError:
        pass

    payload = json.dumps(notebook_obj, indent=1, ensure_ascii=False)
    tmp_path = out_path.parent / f".{out_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(out_path))
        try:
            os.chmod(str(out_path), 0o600)
        except OSError:
            pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return out_path


def stage_voice_studio_colab_notebook(
    gcs: Any,
    *,
    session_id: Optional[str] = None,
    idle_timeout_min: int = DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC,
    enable_lora_training: bool = DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING,
    voxcpm_optimize: bool = DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE,
    sync_to_drive: bool = False,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Stages `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` locally (`0o600`) and to GCS
    (`voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`). When `sync_to_drive=True`
    (`open_tab`), syncs ONLY the lightweight `.ipynb` shell to Google Drive
    `PLATODOOM_COLAB_LAUNCHERS/` and fails fast with `DRIVE_AUTH_REQUIRED` (HTTP 401)
    if Drive write scope is absent (never returning `#create=true`).
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    gcs_bucket = gcs.require_bucket()
    gcs_project_id = str(getattr(gcs, "project_id", DEFAULT_GCS_PROJECT_ID) or DEFAULT_GCS_PROJECT_ID)
    idle_min, soft_sec, eff_lora, eff_opt = validate_voice_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
        enable_lora_training=enable_lora_training,
        voxcpm_optimize=voxcpm_optimize,
    )
    sid = str(session_id or "").strip() or generate_voice_studio_session_id()

    nb_dict, nb_name, template_path = build_configured_voice_studio_notebook_dict(
        gcs_bucket=gcs_bucket,
        gcs_project_id=gcs_project_id,
        session_id=sid,
        idle_timeout_min=idle_min,
        session_soft_limit_sec=soft_sec,
        enable_lora_training=eff_lora,
        voxcpm_optimize=eff_opt,
        repo_dir=repo_dir,
        env=eff_env,
    )

    local_nb_path = write_local_configured_voice_studio_notebook(
        nb_dict,
        filename=nb_name,
        env=eff_env,
    )

    nb_bytes = json.dumps(nb_dict, indent=1, ensure_ascii=False).encode("utf-8")
    uploaded_nb = gcs.put_bytes(
        VOICE_STUDIO_GCS_LAUNCHER_PATH,
        nb_bytes,
        content_type="application/x-ipynb+json",
        conflict_policy="replace",
    )

    download_url = f"/api/voice-studio/notebook/{urllib.parse.quote(nb_name, safe='')}"
    gcs_nb_uri = str(uploaded_nb.get("gcs_uri") or f"gs://{gcs_bucket}/{VOICE_STUDIO_GCS_LAUNCHER_PATH}")

    colab_url = ""
    drive_file_id: Optional[str] = None
    drive_folder_name: Optional[str] = None
    drive_notebook_name: Optional[str] = None
    drive_sync_mode = "skipped"

    if sync_to_drive:
        drive_filename = _build_drive_launcher_filename(nb_name, "voice_studio", sid)
        sync_callable = drive_sync_fn or sync_notebook_shell_to_drive
        try:
            drive_res = sync_callable(
                nb_bytes,
                drive_filename=drive_filename,
                config=config,
                env=eff_env,
            )
        except FilmsError as exc:
            merged_details = dict(exc.details) if isinstance(exc.details, Mapping) else {}
            merged_details.update(
                {
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                }
            )
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=merged_details) from exc

        colab_url = str((drive_res or {}).get("colab_url") or "").strip()
        if not colab_url or "#create=true" in colab_url:
            raise FilmsError(
                "DRIVE_NOTEBOOK_SYNC_FAILED",
                f"Drive notebook sync for '{drive_filename}' did not return a valid Colab URL.",
                status_code=502,
                details={
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "download_url": download_url,
                    "local_notebook_path": str(local_nb_path),
                    "gcs_notebook_uri": gcs_nb_uri,
                },
            )
        drive_file_id = str((drive_res or {}).get("file_id") or "").strip() or None
        drive_folder_name = str((drive_res or {}).get("folder_name") or DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        drive_notebook_name = str((drive_res or {}).get("name") or drive_filename)
        drive_sync_mode = str((drive_res or {}).get("mode") or "create")

    return {
        "ok": True,
        "storage_backend": "gcs",
        "session_id": sid,
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "idle_timeout_min": idle_min,
        "session_soft_limit_sec": soft_sec,
        "enable_lora_training": eff_lora,
        "voxcpm_optimize": eff_opt,
        "notebook_name": nb_name,
        "backing_notebook": VOICE_STUDIO_BACKING_NOTEBOOK,
        "template_path": template_path,
        "local_notebook_path": str(local_nb_path),
        "gcs_notebook_object_path": VOICE_STUDIO_GCS_LAUNCHER_PATH,
        "gcs_notebook_uri": gcs_nb_uri,
        "colab_url": colab_url,
        "drive_file_id": drive_file_id,
        "drive_folder_name": drive_folder_name,
        "drive_notebook_name": drive_notebook_name,
        "drive_sync_mode": drive_sync_mode,
        "download_url": download_url,
    }


def parse_voice_studio_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]:
    """
    Extracts the latest structured JSON payload from `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<json>`
    emitted by `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` immediately prior to `runtime.unassign()`.
    """
    if not combined_output:
        return None
    matches = VOICE_STUDIO_RECEIPT_SENTINEL_RE.findall(combined_output)
    for raw_json in reversed(matches):
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def get_voice_studio_colab_autorun_status() -> Dict[str, Any]:
    """Returns a thread-safe deep copy of the isolated Voice Studio Auto-Run state."""
    with _VOICE_STUDIO_AUTORUN_LOCK:
        return copy.deepcopy(_VOICE_STUDIO_AUTORUN_STATE)


def _update_voice_studio_autorun_state(run_id: str, **updates: Any) -> bool:
    """Updates `_VOICE_STUDIO_AUTORUN_STATE` strictly iff `run_id` still matches."""
    with _VOICE_STUDIO_AUTORUN_LOCK:
        if run_id and _VOICE_STUDIO_AUTORUN_STATE.get("run_id") != run_id:
            return False
        _VOICE_STUDIO_AUTORUN_STATE.update(updates)
        _VOICE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()
        return True


def stop_voice_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]:
    """
    Signals cancellation strictly to the isolated Voice Studio Auto-Run worker thread.
    NEVER touches MiniMax `_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, or `_IMAGE_STUDIO_AUTORUN_STATE`.
    """
    global _VOICE_STUDIO_CANCEL_EVENT, _VOICE_STUDIO_WORKER_THREAD

    with _VOICE_STUDIO_AUTORUN_LOCK:
        ev = _VOICE_STUDIO_CANCEL_EVENT
        worker = _VOICE_STUDIO_WORKER_THREAD
        if ev is not None:
            ev.set()
        if _VOICE_STUDIO_AUTORUN_STATE.get("active"):
            _VOICE_STUDIO_AUTORUN_STATE["state"] = "stopping"
            _VOICE_STUDIO_AUTORUN_STATE["message"] = "Stopping Voice Studio Colab Auto-Run browser..."
            _VOICE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()

    if wait_sec > 0 and worker is not None and worker.is_alive() and worker is not threading.current_thread():
        worker.join(timeout=float(wait_sec))

    return get_voice_studio_colab_autorun_status()


def _run_selenium_colab_voice_studio_worker(
    run_id: str,
    cancel_event: threading.Event,
    staged: Mapping[str, Any],
    *,
    headless: bool = False,
    repo_dir: Optional[Path | str] = None,
    max_runtime_sec: float = 30600.0,
    keepalive_interval_sec: float = 20.0,
    poll_interval_sec: float = 2.5,
    receipt_grace_sec: float = 3.0,
    state_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Executes staged `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in a dedicated Selenium profile
    (`session_slug="films_voice_studio"`) completely isolated from MiniMax-H3 and Image Studio runs.

    Receipt-First Unassign Handling:
      Calls `parse_voice_studio_receipt_from_output(combinedOutput)` BEFORE checking
      `dialogErrors` or browser disconnects so `google.colab.runtime.unassign()`
      transitions cleanly to `state="offline"`, `error=None`, `ok=True`.
    """
    driver = None
    sid = str(staged.get("session_id") or "")
    nb_name = str(staged.get("notebook_name") or VOICE_STUDIO_NOTEBOOK_NAME)
    local_nb = Path(str(staged.get("local_notebook_path") or ""))
    started_iso = _utc_now_iso()
    run_started_mono = time.time()
    observed_receipt: Optional[Dict[str, Any]] = None
    receipt_first_seen_mono: Optional[float] = None
    last_output_tail = ""
    last_colab_url = str(staged.get("colab_url") or "")
    final_state = "failed"
    eff_poll = max(0.01, float(poll_interval_sec))

    def _emit_state(**fields: Any) -> None:
        _update_voice_studio_autorun_state(run_id, **fields)
        if callable(state_callback):
            try:
                state_callback({"run_id": run_id, "session_id": sid, **fields})
            except Exception:
                pass

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService

        pcs = _import_provision_colab_helpers()
        _emit_state(
            active=True,
            state="launching",
            session_id=sid,
            notebook_name=nb_name,
            message=f"Starting isolated Brave/Chrome session ({VOICE_STUDIO_BROWSER_PROFILE_SLUG}) for {nb_name}...",
            started_at=started_iso,
        )

        project_root = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        profile_dir = pcs._sync_headless_browser_profile(
            project_root,
            session_slug=VOICE_STUDIO_BROWSER_PROFILE_SLUG,
        )

        options = webdriver.ChromeOptions()
        detected_browser = pcs._detect_chromium_browser_binary()
        if detected_browser:
            options.binary_location = detected_browser
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,960")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        cd_bin = pcs._resolve_chromedriver_executable()
        if cd_bin:
            driver = webdriver.Chrome(service=ChromeService(executable_path=cd_bin), options=options)
        else:
            driver = webdriver.Chrome(options=options)

        if cancel_event.is_set():
            final_state = "stopped"
            return {
                "ok": False,
                "run_id": run_id,
                "session_id": sid,
                "notebook_name": nb_name,
                "state": "stopped",
                "error_code": "CANCELLED",
                "error": "Voice Studio Auto-Run cancelled before notebook upload.",
                "receipt": None,
                "stop_reason": "cancelled",
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        if not local_nb.is_file():
            raise FilmsError(
                "STAGED_NOTEBOOK_MISSING",
                f"Locally staged Voice Studio notebook '{local_nb}' is missing.",
                status_code=500,
            )

        _emit_state(
            state="opening",
            message=f"Uploading stamped {nb_name} into Google Colab (zero Drive OAuth)...",
        )

        code_cell_count = 0
        uploaded_ok = bool(pcs._upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=35.0))
        if uploaded_ok:
            hydrate_deadline = time.time() + 30.0
            while time.time() < hydrate_deadline:
                if cancel_event.is_set():
                    final_state = "stopped"
                    return {
                        "ok": False,
                        "run_id": run_id,
                        "session_id": sid,
                        "notebook_name": nb_name,
                        "state": "stopped",
                        "error_code": "CANCELLED",
                        "error": "Voice Studio Auto-Run stopped during notebook hydration.",
                        "receipt": None,
                        "stop_reason": "cancelled",
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                        status_code=503,
                    )
                try:
                    info = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                    code_cell_count = int(info.get("codeCells") or 0)
                    if code_cell_count >= 2:
                        cur_u = str(info.get("url") or cur_url)
                        if cur_u:
                            last_colab_url = cur_u
                            _emit_state(colab_url=cur_u)
                        break
                except Exception:
                    pass
                cancel_event.wait(min(1.0, eff_poll))

        if code_cell_count < 2:
            cur_url = ""
            try:
                cur_url = str(driver.current_url or "")
            except Exception:
                pass
            if "accounts.google.com" in cur_url:
                raise FilmsError(
                    "COLAB_AUTH_EXPIRED",
                    "Google Colab redirected to sign-in (accounts.google.com). Run `platodoom auth` to refresh your Colab browser session.",
                    status_code=503,
                )
            raise FilmsError(
                "COLAB_HYDRATION_FAILED",
                f"Colab did not finish loading '{nb_name}' code cells (detected {code_cell_count} code cells). Verify Colab login via `platodoom auth`.",
                status_code=503,
            )

        _emit_state(
            state="triggering",
            cell_total=code_cell_count,
            message=f"Loaded {code_cell_count} code cells in {nb_name}. Triggering Run All...",
        )

        triggered = False
        for _attempt in range(1, 4):
            if cancel_event.is_set():
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Voice Studio Auto-Run stopped while triggering Run All.",
                    "receipt": None,
                    "stop_reason": "cancelled",
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }
            try:
                if bool(driver.execute_script(pcs.COLAB_RUN_ALL_JS)):
                    triggered = True
                    break
            except Exception:
                pass
            cancel_event.wait(min(2.0, eff_poll))

        if not triggered:
            raise FilmsError(
                "COLAB_RUN_ALL_FAILED",
                f"Opened '{nb_name}' in Colab, but Run All could not be triggered automatically.",
                status_code=502,
            )

        exec_started_mono = time.time()
        last_keepalive_mono = exec_started_mono
        eff_keepalive = max(5.0, float(keepalive_interval_sec or 20.0))

        _emit_state(
            state="running",
            cell_current=1,
            cell_total=code_cell_count,
            message=f"Running {nb_name} live VoxCPM2 + Qwen3-TTS worker (Cell 1/{code_cell_count})...",
        )

        while time.time() - exec_started_mono < float(max_runtime_sec):
            if cancel_event.wait(eff_poll):
                final_state = "stopped"
                return {
                    "ok": False,
                    "run_id": run_id,
                    "session_id": sid,
                    "notebook_name": nb_name,
                    "state": "stopped",
                    "error_code": "CANCELLED",
                    "error": "Voice Studio Auto-Run browser stopped by operator.",
                    "receipt": observed_receipt,
                    "stop_reason": "cancelled",
                    "elapsed_sec": round(time.time() - run_started_mono, 2),
                }

            try:
                cur_url = str(driver.current_url or "")
                if "accounts.google.com" in cur_url and observed_receipt is None:
                    raise FilmsError(
                        "COLAB_AUTH_EXPIRED",
                        "Google Colab session redirected to accounts.google.com mid-run. Run `platodoom auth`.",
                        status_code=503,
                    )
            except FilmsError:
                raise
            except Exception:
                if observed_receipt is not None:
                    break

            try:
                clicked = driver.execute_script(COLAB_AUTO_CONFIRM_DIALOGS_JS)
                if clicked:
                    _emit_state(message=f"Auto-confirmed Colab trust dialog ('{clicked}')...")
            except Exception:
                pass

            try:
                dom = driver.execute_script(pcs.COLAB_DOM_INSPECT_JS) or {}
            except Exception as exc:
                if observed_receipt is not None:
                    break
                raise FilmsError(
                    "COLAB_BROWSER_DISCONNECTED",
                    f"Lost connection to Colab browser window: {exc}",
                    status_code=502,
                ) from exc

            kernel_state = str(dom.get("kernelState") or "")
            active_idx = int(dom.get("activeIdx") if dom.get("activeIdx") is not None else -1)
            completed_count = int(dom.get("completedCount") or 0)
            cell_errors = [str(e) for e in (dom.get("cellErrors") or []) if str(e).strip()]
            dialog_errors = [str(e) for e in (dom.get("dialogErrors") or []) if str(e).strip()]
            outage_banners = [str(e) for e in (dom.get("outageBanners") or []) if str(e).strip()]
            session_limit_dialogs = [str(e) for e in (dom.get("sessionLimitDialogs") or []) if str(e).strip()]
            combined_out = str(dom.get("combinedOutput") or "")
            if combined_out:
                last_output_tail = combined_out[-2000:]

            try:
                cinfo = driver.execute_script(COLAB_CELL_COUNT_JS) or {}
                detected_total = int(cinfo.get("codeCells") or 0)
                if detected_total >= 2:
                    code_cell_count = detected_total
            except Exception:
                pass

            # 1. Receipt-First Unassign Check (MUST run BEFORE dialogErrors check!)
            parsed_receipt = parse_voice_studio_receipt_from_output(combined_out)
            if parsed_receipt is not None:
                observed_receipt = parsed_receipt
                if receipt_first_seen_mono is None:
                    receipt_first_seen_mono = time.time()

            if observed_receipt is not None:
                disconnected_signal = (
                    kernel_state.lower() in ("disconnected", "dead", "not_connected")
                    or any("disconnected" in d.lower() for d in dialog_errors)
                    or (completed_count >= code_cell_count and active_idx == -1)
                    or (
                        bool(observed_receipt.get("unassign_invoked"))
                        and receipt_first_seen_mono is not None
                        and (time.time() - receipt_first_seen_mono) >= float(receipt_grace_sec)
                    )
                )
                if disconnected_signal:
                    final_state = "offline"
                    stop_r = str(observed_receipt.get("stop_reason") or "user_shutdown")
                    jobs_done = int(observed_receipt.get("jobs_completed") or 0)
                    done_msg = (
                        f"Voice Studio worker shut down cleanly (stop={stop_r}, "
                        f"jobs_completed={jobs_done}; runtime.unassign() verified)."
                    )
                    _emit_state(
                        active=False,
                        state="offline",
                        cell_current=code_cell_count,
                        cell_total=code_cell_count,
                        kernel_state=kernel_state or "disconnected",
                        output_tail=last_output_tail,
                        receipt=observed_receipt,
                        stop_reason=stop_r,
                        error=None,
                        error_code=None,
                        message=done_msg,
                        finished_at=_utc_now_iso(),
                    )
                    return {
                        "ok": True,
                        "run_id": run_id,
                        "session_id": sid,
                        "notebook_name": nb_name,
                        "colab_url": last_colab_url,
                        "state": "offline",
                        "error_code": None,
                        "error": None,
                        "receipt": observed_receipt,
                        "stop_reason": stop_r,
                        "output_tail": last_output_tail,
                        "elapsed_sec": round(time.time() - run_started_mono, 2),
                    }

            # 2. Pre-Receipt Genuine Error Classification
            if cell_errors:
                raise FilmsError(
                    "COLAB_CELL_ERROR",
                    f"Colab Voice Studio cell error ({nb_name}): {cell_errors[0][:360]}",
                    status_code=502,
                )
            if session_limit_dialogs:
                raise FilmsError(
                    "COLAB_SESSION_LIMIT",
                    f"Colab session limit reached while running {nb_name}: {session_limit_dialogs[0][:280]}",
                    status_code=503,
                )
            if outage_banners:
                raise FilmsError(
                    "COLAB_RUNTIME_OUTAGE",
                    f"Colab GPU provisioning outage ({nb_name}): {outage_banners[0][:280]}",
                    status_code=503,
                )
            if dialog_errors:
                raise FilmsError(
                    "COLAB_RUNTIME_ERROR",
                    f"Colab runtime error ({nb_name}): {dialog_errors[0][:280]}",
                    status_code=502,
                )

            display_cell = (active_idx + 1) if active_idx >= 0 else max(1, min(completed_count + 1, code_cell_count))
            k_suffix = f" | kernel: {kernel_state}" if kernel_state else ""
            _emit_state(
                state="running",
                cell_current=display_cell,
                cell_total=code_cell_count,
                kernel_state=kernel_state,
                output_tail=last_output_tail,
                message=f"Voice Studio live worker — Cell {display_cell}/{code_cell_count} ({completed_count} done{k_suffix})...",
            )

            if time.time() - last_keepalive_mono >= eff_keepalive:
                try:
                    driver.execute_script(pcs.COLAB_KEEPALIVE_PING_JS)
                except Exception:
                    pass
                _heartbeat_films_gpu_lock(
                    str(staged.get("gpu_lock_session_id") or "").strip() or None,
                    remote_state_ref="voice_studio/session/active.json",
                )
                last_keepalive_mono = time.time()

        if observed_receipt is not None:
            final_state = "offline"
            stop_r = str(observed_receipt.get("stop_reason") or "user_shutdown")
            done_msg = f"Voice Studio worker shut down cleanly (stop={stop_r}; receipt verified)."
            _emit_state(
                active=False,
                state="offline",
                output_tail=last_output_tail,
                receipt=observed_receipt,
                stop_reason=stop_r,
                error=None,
                error_code=None,
                message=done_msg,
                finished_at=_utc_now_iso(),
            )
            return {
                "ok": True,
                "run_id": run_id,
                "session_id": sid,
                "notebook_name": nb_name,
                "colab_url": last_colab_url,
                "state": "offline",
                "error_code": None,
                "error": None,
                "receipt": observed_receipt,
                "stop_reason": stop_r,
                "output_tail": last_output_tail,
                "elapsed_sec": round(time.time() - run_started_mono, 2),
            }

        raise FilmsError(
            "COLAB_MONITOR_TIMEOUT",
            f"Voice Studio Auto-Run ({nb_name}) exceeded the {int(max_runtime_sec // 60)}-minute monitor ceiling.",
            status_code=504,
        )

    except FilmsError as exc:
        final_state = "failed"
        _emit_state(
            active=False,
            state="failed",
            error=exc.message,
            error_code=exc.code,
            output_tail=last_output_tail,
            message=f"Voice Studio Auto-Run failed ({exc.code}): {exc.message}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "session_id": sid,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": exc.code,
            "error": exc.message,
            "receipt": observed_receipt,
            "stop_reason": "error",
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    except Exception as exc:
        final_state = "failed"
        err_str = str(exc)
        _emit_state(
            active=False,
            state="failed",
            error=err_str,
            error_code="COLAB_WORKER_EXCEPTION",
            output_tail=last_output_tail,
            message=f"Voice Studio Auto-Run failed: {err_str}",
            finished_at=_utc_now_iso(),
        )
        return {
            "ok": False,
            "run_id": run_id,
            "session_id": sid,
            "notebook_name": nb_name,
            "colab_url": last_colab_url,
            "state": "failed",
            "error_code": "COLAB_WORKER_EXCEPTION",
            "error": err_str,
            "receipt": observed_receipt,
            "stop_reason": "error",
            "output_tail": last_output_tail,
            "elapsed_sec": round(time.time() - run_started_mono, 2),
        }
    finally:
        if driver is not None:
            if final_state == "failed":
                try:
                    driver.execute_script(pcs.COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
            try:
                driver.quit()
            except Exception:
                pass
        if final_state == "stopped":
            _emit_state(
                active=False,
                state="stopped",
                error=None,
                error_code="CANCELLED",
                stop_reason="cancelled",
                message="Voice Studio Auto-Run stopped by operator.",
                finished_at=_utc_now_iso(),
            )


def launch_voice_studio_on_colab(
    gcs: Any,
    *,
    mode: str = "open_tab",
    session_id: Optional[str] = None,
    idle_timeout_min: int = DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN,
    session_soft_limit_sec: int = DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC,
    enable_lora_training: bool = DEFAULT_VOICE_STUDIO_ENABLE_LORA_TRAINING,
    voxcpm_optimize: bool = DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE,
    headless: bool = False,
    config: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    worker_fn: Optional[Callable[..., Any]] = None,
    drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    adopt_gpu_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY` HTTP 409)
    BEFORE preflight, staging, Drive sync, or browser boot (zero silent preemption), then
    stages and launches `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in `open_tab` or `autorun` mode.
    """
    global _VOICE_STUDIO_CANCEL_EVENT, _VOICE_STUDIO_WORKER_THREAD

    eff_mode = str(mode or "open_tab").strip().lower()
    if eff_mode not in ("open_tab", "autorun"):
        raise FilmsValidationError(
            "INVALID_COLAB_MODE",
            f"Unsupported Voice Studio Colab launch mode '{mode}'. Use 'open_tab' or 'autorun'.",
            status_code=400,
        )

    idle_min, soft_sec, eff_lora, eff_opt = validate_voice_studio_session_params(
        idle_timeout_min=idle_timeout_min,
        session_soft_limit_sec=session_soft_limit_sec,
        enable_lora_training=enable_lora_training,
        voxcpm_optimize=voxcpm_optimize,
    )
    gcs.require_bucket()
    eff_env = dict(env) if env is not None else None

    # Mandatory 4-Plane 1-GPU Exclusivity Lock BEFORE preflight, staging, Drive sync, or browser boot!
    gpu_lock_res = _acquire_films_gpu_lock(
        owner_entrypoint="launch_voice_studio_on_colab",
        notebook_name=VOICE_STUDIO_NOTEBOOK_NAME,
        launch_mode=eff_mode,
        phase="voice_studio",
        target_id=str(session_id).strip() if session_id else None,
        remote_state_ref="voice_studio/session/active.json",
        gcs=gcs,
        env=eff_env,
        config=config,
        adopt_session_id=adopt_gpu_session_id,
        health_probe_fn=health_probe_fn,
    )
    gpu_session_id = str(gpu_lock_res["session_id"])

    try:
        if eff_mode == "autorun" and worker_fn is None:
            _preflight_autorun_environment()

        staged = stage_voice_studio_colab_notebook(
            gcs,
            session_id=session_id,
            idle_timeout_min=idle_min,
            session_soft_limit_sec=soft_sec,
            enable_lora_training=eff_lora,
            voxcpm_optimize=eff_opt,
            sync_to_drive=(eff_mode == "open_tab"),
            drive_sync_fn=drive_sync_fn,
            config=config,
            repo_dir=repo_dir,
            env=eff_env,
        )
    except Exception:
        if not gpu_lock_res.get("adopted"):
            _release_films_gpu_lock(
                gpu_session_id,
                pre_boot_abort=True,
                reason="launch_voice_studio_pre_boot_abort",
                env=eff_env,
            )
        raise

    staged["gpu_lock_session_id"] = gpu_session_id
    now_iso = _utc_now_iso()
    sid = str(staged["session_id"])

    if eff_mode == "open_tab":
        with _VOICE_STUDIO_AUTORUN_LOCK:
            if not _VOICE_STUDIO_AUTORUN_STATE.get("active"):
                _VOICE_STUDIO_AUTORUN_STATE.update(
                    {
                        "run_id": f"voctab_{secrets.token_hex(4)}",
                        "session_id": sid,
                        "active": False,
                        "state": "opened",
                        "mode": "open_tab",
                        "enable_lora_training": eff_lora,
                        "voxcpm_optimize": eff_opt,
                        "notebook_name": staged["notebook_name"],
                        "colab_url": staged["colab_url"],
                        "download_url": staged["download_url"],
                        "idle_timeout_min": idle_min,
                        "session_soft_limit_sec": soft_sec,
                        "message": (
                            f"Synced {staged['notebook_name']} (session {sid}) to Google Drive. "
                            "Opened in Colab — click Runtime -> Run all."
                        ),
                        "error": None,
                        "error_code": None,
                        "receipt": None,
                        "stop_reason": None,
                        "started_at": now_iso,
                        "updated_at": now_iso,
                        "finished_at": now_iso,
                    }
                )
        return {
            "ok": True,
            "mode": "open_tab",
            "gpu_lock_session_id": gpu_session_id,
            **staged,
            "message": (
                f"Synced {staged['notebook_name']} to Google Drive for session {sid}. "
                "Click Runtime -> Run all in Colab."
            ),
            "autorun": get_voice_studio_colab_autorun_status(),
        }

    run_id = f"vocrun_{secrets.token_hex(5)}"
    cancel_ev = threading.Event()
    max_runtime_sec = float(soft_sec) + 1800.0
    is_real_worker = worker_fn is None
    target_runner = worker_fn if worker_fn is not None else _run_selenium_colab_voice_studio_worker

    with _VOICE_STUDIO_AUTORUN_LOCK:
        _VOICE_STUDIO_CANCEL_EVENT = cancel_ev
        _VOICE_STUDIO_AUTORUN_STATE.update(
            {
                "run_id": run_id,
                "session_id": sid,
                "active": True,
                "state": "launching",
                "mode": "autorun",
                "enable_lora_training": eff_lora,
                "voxcpm_optimize": eff_opt,
                "notebook_name": staged["notebook_name"],
                "colab_url": staged["colab_url"],
                "download_url": staged["download_url"],
                "idle_timeout_min": idle_min,
                "session_soft_limit_sec": soft_sec,
                "cell_current": 0,
                "cell_total": 0,
                "kernel_state": "",
                "message": f"Staged {staged['notebook_name']}. Launching isolated Voice Studio Colab Auto-Run...",
                "error": None,
                "error_code": None,
                "output_tail": "",
                "receipt": None,
                "stop_reason": None,
                "started_at": now_iso,
                "updated_at": now_iso,
                "finished_at": "",
            }
        )

    def _invoke_worker() -> None:
        res: Any = None
        try:
            res = target_runner(
                run_id,
                cancel_ev,
                staged,
                headless=bool(headless),
                repo_dir=repo_dir,
                max_runtime_sec=max_runtime_sec,
                keepalive_interval_sec=20.0,
            )
        except Exception as exc:
            _update_voice_studio_autorun_state(
                run_id,
                active=False,
                state="failed",
                error=str(exc),
                error_code="COLAB_WORKER_EXCEPTION",
                stop_reason="error",
                message=f"Voice Studio Auto-Run failed: {exc}",
                finished_at=_utc_now_iso(),
            )
            return
        finally:
            if not gpu_lock_res.get("adopted"):
                rec_out = res.get("receipt") if isinstance(res, Mapping) else None
                term_ok = bool(isinstance(rec_out, Mapping) and rec_out.get("unassign_invoked") is True)
                pre_abort = bool(is_real_worker and isinstance(res, Mapping) and res.get("pre_boot_abort") is True)
                _release_films_gpu_lock(
                    gpu_session_id,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason="launch_voice_studio_worker_exit",
                    gcs=gcs,
                    env=eff_env,
                    config=config,
                    health_probe_fn=health_probe_fn,
                )

        with _VOICE_STUDIO_AUTORUN_LOCK:
            if _VOICE_STUDIO_AUTORUN_STATE.get("run_id") == run_id and _VOICE_STUDIO_AUTORUN_STATE.get("active"):
                ok_flag = True if not isinstance(res, Mapping) else bool(res.get("ok", True))
                res_state = (
                    str(res.get("state") or ("offline" if ok_flag else "failed"))
                    if isinstance(res, Mapping)
                    else ("offline" if ok_flag else "failed")
                )
                _VOICE_STUDIO_AUTORUN_STATE["active"] = False
                _VOICE_STUDIO_AUTORUN_STATE["state"] = res_state
                if isinstance(res, Mapping):
                    if res.get("receipt") is not None:
                        _VOICE_STUDIO_AUTORUN_STATE["receipt"] = res.get("receipt")
                    if res.get("stop_reason") is not None:
                        _VOICE_STUDIO_AUTORUN_STATE["stop_reason"] = res.get("stop_reason")
                    if res.get("error"):
                        _VOICE_STUDIO_AUTORUN_STATE["error"] = str(res["error"])
                    if res.get("error_code"):
                        _VOICE_STUDIO_AUTORUN_STATE["error_code"] = str(res["error_code"])
                    _VOICE_STUDIO_AUTORUN_STATE["message"] = str(
                        res.get("message")
                        or ("Voice Studio worker completed cleanly." if ok_flag else f"Voice Studio worker failed: {res.get('error')}")
                    )
                else:
                    _VOICE_STUDIO_AUTORUN_STATE["message"] = "Voice Studio worker completed cleanly."
                _VOICE_STUDIO_AUTORUN_STATE["finished_at"] = _utc_now_iso()
                _VOICE_STUDIO_AUTORUN_STATE["updated_at"] = _utc_now_iso()

    worker_thread = threading.Thread(
        target=_invoke_worker,
        name=f"films-voice-studio-{run_id}",
        daemon=True,
    )
    with _VOICE_STUDIO_AUTORUN_LOCK:
        _VOICE_STUDIO_WORKER_THREAD = worker_thread
    worker_thread.start()

    return {
        "ok": True,
        "mode": "autorun",
        "gpu_lock_session_id": gpu_session_id,
        "run_id": run_id,
        **staged,
        "message": f"Started isolated Voice Studio Colab Auto-Run ({staged['notebook_name']}, session {sid}).",
        "autorun": get_voice_studio_colab_autorun_status(),
    }


