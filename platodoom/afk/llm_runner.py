"""Unified multi-provider LLM runner (`platodoom-colab`, `hybrid`, `agy`) for PlatoDoom AFK Factory.

Enforces all FS-026 Part 2 invariants:
- Single Source of Truth catalog checks via `platodoom.catalog` & `platodoom.afk.provider_status`.
- Pure `"agy"` mode short-circuits with `0 ms` Colab probing and `0` Colab boots.
- Warm-GPU borrowing (`<= 2s`, `0` duplicate boots, `0` hijacks, `0` interactive teardowns) and
  cold-boot coalescing via `platodoom.rsi.omp_runner.ColabEndpointManager`.
- Zero idle timeout on Colab inference (`PI_OPENAI_STREAM_IDLE_TIMEOUT_MS=0`, socket `timeout=None`,
  cancelled strictly via explicit `threading.Event`).
- Live endpoint capability truthfulness (`vision`, `input_modalities` from `/v1/models` and
  `/health`) strictly overriding static catalog assumptions, with zero-fallback text-only GUI
  completion (`0` AGY/external fallback calls) and a defense-in-depth transport-boundary
  `COLAB_VISION_MISMATCH` guard before any image bytes leave the process.
- Strict secret-canary check before any outbound prompt or disk write (`0o600` session transcripts
  preserving `100%` verbatim redacted CoT for FS-023/FS-011 outer-loop RSI).
"""

from __future__ import annotations

import datetime as _dt
import glob as _glob
import http.client
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.afk.config_schema import SchemaValidationError
from platodoom.afk.paths import (
    DEFAULT_FAILOVER_POLICY,
    DEFAULT_PLATODOOM_MODEL,
    DEFAULT_PROVIDER_MODE,
    VALID_AGY_MODELS,
    resolve_afk_paths,
)
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    extract_platodoom_alias,
    is_model_vision_capable,
    is_pure_agy_configuration,
    resolve_effective_provider_config,
)
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.tools.mcp_catalog import read_raw_host_mcp_configs
from platodoom.afk.tools.redact import redact_text
from platodoom.rsi.agy_runner import (
    READ_ONLY_DENIED_TOOLS,
    SHELL_DENIED_TOOLS,
    AgyExecutionError,
    prepare_scoped_mcp_workdir,
    run_agy_stream_json,
)
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json
from platodoom.rsi.omp_runner import (
    ColabEndpointManager,
    ColabModelMismatchError,
    ColabVisionMismatchError,
    EndpointContext,
    EndpointUnreachableError,
    extract_first_json_object,
    extract_live_endpoint_vision,
    run_omp_rsi_turn,
)
from platodoom.rsi.secret_guard import assert_no_unredacted_secrets, redact_secrets_strict
from scripts.omp_qwen_adapter import OMP_READ_ONLY_AUDIT_TOOLS, OMP_WORKTREE_CODING_TOOLS

_CONTEXT_OVERFLOW_MARKERS = (
    "context_length_exceeded",
    "context length exceeded",
    "maximum context length",
    "exceeds the maximum context",
    "context window exceeded",
    "too many tokens",
    "prompt is too long",
    "input is too long",
)

_RATE_LIMIT_MARKERS = (
    "429",
    "too many requests",
    "rate_limit_exceeded",
    "rate limit exceeded",
    "resource_exhausted",
)

_UNAVAILABLE_MARKERS = (
    "502",
    "503",
    "504",
    "connection refused",
    "connection reset",
    "connection aborted",
    "timed out",
    "unreachable",
    "bad gateway",
    "service unavailable",
    "econnrefused",
    "econnreset",
    "socket",
    "tunnel",
)

_SHARED_MGR_LOCK = threading.Lock()
_SHARED_ENDPOINT_MANAGERS: Dict[Tuple[str, str, bool, str], ColabEndpointManager] = {}


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ControlPlaneOutputError(RuntimeError):
    """Raised when a control-plane LLM fails structured JSON schema validation even after repair."""

    def __init__(
        self,
        message: str,
        *,
        conversation_id: Optional[str] = None,
        cause: Optional[BaseException] = None,
    ) -> None:
        super().__init__(redact_text(message))
        self.conversation_id = conversation_id
        self.cause = cause


class PlatodoomRunnerError(RuntimeError):
    """Typed fail-fast error classifying Colab/AGY execution, mismatch, vision, quota, and guardrail failures."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "PLATODOOM_EXEC_ERROR",
        is_colab_unavailable: bool = False,
        is_model_mismatch: bool = False,
        is_vision_mismatch: bool = False,
        is_context_too_large: bool = False,
        is_quota_exhausted: bool = False,
        requested_model: Optional[str] = None,
        served_models: Optional[Sequence[str]] = None,
        session_slug: Optional[str] = None,
        session_dir: Optional[str] = None,
        reset_at_iso: Optional[str] = None,
        mcp_violations: Optional[Sequence[str]] = None,
        read_only_violations: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(redact_text(message))
        self.code = str(code or "PLATODOOM_EXEC_ERROR")
        self.is_colab_unavailable = bool(is_colab_unavailable)
        self.is_model_mismatch = bool(is_model_mismatch)
        self.is_vision_mismatch = bool(is_vision_mismatch)
        self.is_context_too_large = bool(is_context_too_large)
        self.is_quota_exhausted = bool(is_quota_exhausted)
        self.requested_model = requested_model
        self.served_models = [str(m) for m in (served_models or ()) if str(m).strip()]
        self.session_slug = session_slug
        self.session_dir = session_dir
        self.reset_at_iso = reset_at_iso
        self.mcp_violations = list(mcp_violations or ())
        self.read_only_violations = list(read_only_violations or ())


def extract_json_from_response(text: str) -> Optional[Dict[str, Any]]:
    """Extracts the primary/last valid JSON object from direct JSON, fenced blocks, or prose."""
    return extract_first_json_object(text)


def _looks_like_context_overflow(text: str) -> bool:
    low = str(text or "").lower()
    return any(m in low for m in _CONTEXT_OVERFLOW_MARKERS)


def _looks_like_rate_limit(text: str) -> bool:
    low = str(text or "").lower()
    return any(m in low for m in _RATE_LIMIT_MARKERS)


def _looks_like_unavailable(text: str) -> bool:
    low = str(text or "").lower()
    return any(m in low for m in _UNAVAILABLE_MARKERS)


def get_shared_colab_endpoint_manager(
    *,
    model_alias: str,
    workspace_dir: Path | str,
    settings: Optional[Mapping[str, Any]] = None,
    active_session: Any = None,
    enable_vision: bool = False,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> ColabEndpointManager:
    """Returns a shared process-wide `ColabEndpointManager` for warm borrowing & cold-boot coalescing."""
    eff_env = env if env is not None else os.environ
    providers = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    allow_cold_boot = bool(providers.get("allow_cold_boot", True))
    endpoint_override = (
        str(providers.get("colab_endpoint_url") or eff_env.get("PLATODOOM_AFK_COLAB_ENDPOINT_URL") or "").strip()
    )
    bearer_override = str(
        eff_env.get("PLATODOOM_AFK_COLAB_API_KEY") or eff_env.get("PLATODOOM_COLAB_API_KEY") or ""
    ).strip() or None

    clean_alias = extract_platodoom_alias(model_alias) or DEFAULT_PLATODOOM_MODEL
    model_explicit = clean_alias.lower() not in ("", "active", "selected")
    env_home = str(resolve_afk_paths(env=eff_env).afk_home)
    sess_id = str(id(active_session)) if active_session is not None else ""
    key = (clean_alias.lower(), f"{endpoint_override}|{sess_id}", bool(enable_vision), env_home)

    with _SHARED_MGR_LOCK:
        existing = _SHARED_ENDPOINT_MANAGERS.get(key)
        if existing is not None:
            existing.auto_provision = allow_cold_boot
            if active_session is not None:
                existing.active_session = active_session
            return existing

        attached_endpoint: Optional[Dict[str, Any]] = None
        if endpoint_override:
            attached_endpoint = {
                "endpoint_url": endpoint_override,
                "bearer_token": bearer_override,
                "active_model": clean_alias,
                "gpu_tier": "auto",
            }
        mgr = ColabEndpointManager(
            model_alias=clean_alias,
            workspace_dir=Path(workspace_dir).expanduser().resolve(),
            logger=logger,
            active_session=active_session,
            attached_endpoint=attached_endpoint,
            env=dict(eff_env),
            auto_provision=allow_cold_boot,
            model_explicit=model_explicit,
            enable_vision=bool(enable_vision),
            consumer_type="afk",
        )
        _SHARED_ENDPOINT_MANAGERS[key] = mgr
        return mgr


def release_shared_colab_endpoint_managers() -> None:
    """Releases ONLY AFK borrower leases; never unassigns or tears down borrowed interactive GPUs."""
    with _SHARED_MGR_LOCK:
        mgrs = list(_SHARED_ENDPOINT_MANAGERS.values())
        _SHARED_ENDPOINT_MANAGERS.clear()
    for mgr in mgrs:
        try:
            mgr.release()
        except Exception:
            pass


def _clean_gpu_tier(raw: Any) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() in ("auto", "unknown"):
        return None
    return cleaned


def _select_live_model_record_from_probe(
    probe: Mapping[str, Any],
    target_alias: str,
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    served = [str(m).strip() for m in (probe.get("served_models") or probe.get("models") or ()) if str(m).strip()]
    details = probe.get("model_details") if isinstance(probe.get("model_details"), Mapping) else {}
    clean_target = extract_platodoom_alias(target_alias).lower()

    if clean_target and clean_target not in ("active", "selected"):
        accepted = {clean_target, clean_target.split("@", 1)[0]}
        try:
            from platodoom.catalog import resolve_model_profile

            prof = resolve_model_profile(clean_target)
            if isinstance(prof, Mapping):
                for k in ("alias", "hf_repo_id"):
                    v = str(prof.get(k) or "").strip().lower()
                    if v:
                        accepted.add(v)
        except Exception:
            pass
        for cid in served:
            rec = details.get(cid)
            if cid.lower() in accepted:
                return cid, (dict(rec) if isinstance(rec, Mapping) else None)
            if isinstance(rec, Mapping):
                root = str(rec.get("root") or "").strip().lower()
                if root and root in accepted:
                    return cid, dict(rec)

    if served:
        cid0 = served[0]
        rec0 = details.get(cid0)
        return cid0, (dict(rec0) if isinstance(rec0, Mapping) else None)
    for cid, rec in details.items():
        if isinstance(rec, Mapping):
            return str(cid), dict(rec)
    return None, None


def _probe_endpoint_live_capabilities(
    raw_url: str,
    bearer_token: Optional[str],
    target_alias: str,
    deadline: float,
) -> Optional[Dict[str, Any]]:
    """Bounded passive HTTP probe (`/v1/models`, plus at most 1 `/health` fallback if vision omitted)."""
    rem = max(0.0, deadline - time.monotonic())
    if rem < 0.1 or not str(raw_url or "").strip():
        return None
    try:
        from curation.api_client import (
            normalize_colab_endpoint_url,
            probe_colab_health,
            probe_colab_qwen_endpoint,
        )

        norm_url = normalize_colab_endpoint_url(str(raw_url))
        if not norm_url:
            return None
        probe = probe_colab_qwen_endpoint(
            norm_url,
            api_key=bearer_token,
            bearer_token=bearer_token,
            timeout_sec=min(1.5, rem),
            verify_inference=False,
            fetch_health=False,
        )
        if not probe.get("ok"):
            return None

        matched_id, matched_rec = _select_live_model_record_from_probe(probe, target_alias)
        health_meta: Optional[Dict[str, Any]] = (
            dict(probe["health"]) if isinstance(probe.get("health"), Mapping) else None
        )
        live_vis, live_mods = extract_live_endpoint_vision(matched_rec, health=health_meta)
        source = "live_models"

        if live_vis is None:
            rem2 = max(0.0, deadline - time.monotonic())
            if rem2 >= 0.2:
                try:
                    h_res = probe_colab_health(
                        norm_url,
                        api_key=bearer_token,
                        bearer_token=bearer_token,
                        timeout_sec=min(0.6, rem2),
                    )
                    if isinstance(h_res, Mapping) and (h_res.get("ok") or h_res.get("http_status") == 200):
                        health_meta = dict(h_res)
                        live_vis, live_mods = extract_live_endpoint_vision(
                            matched_rec, health=health_meta
                        )
                        if live_vis is not None:
                            source = "live_health"
                except Exception:
                    pass

        live_gpu: Optional[str] = None
        for cand_gpu in (
            (matched_rec or {}).get("gpu_tier"),
            (matched_rec or {}).get("gpu_type"),
            (matched_rec or {}).get("gpu"),
            probe.get("gpu_tier"),
            (health_meta or {}).get("gpu_tier"),
            (health_meta or {}).get("gpu_type"),
            (health_meta or {}).get("gpu"),
        ):
            cleaned_gpu = _clean_gpu_tier(cand_gpu)
            if cleaned_gpu:
                live_gpu = cleaned_gpu
                break

        raw_live_model = matched_id or (
            target_alias if target_alias.lower() not in ("", "active", "selected") else None
        )
        live_model = extract_platodoom_alias(raw_live_model) if raw_live_model else None
        if live_vis is not None:
            eff_vis = bool(live_vis)
        else:
            eff_vis = is_model_vision_capable(live_model or target_alias or "")
        eff_mods = list(live_mods) if live_mods is not None else (["text", "image"] if eff_vis else ["text"])

        return {
            "has_live_endpoint": True,
            "endpoint_url": norm_url,
            "live_model": live_model,
            "live_gpu": live_gpu,
            "live_vision_capable": live_vis,
            "effective_vision_capable": eff_vis,
            "input_modalities": eff_mods,
            "live_model_record": dict(matched_rec) if isinstance(matched_rec, Mapping) else None,
            "source": source,
        }
    except Exception:
        return None


def resolve_live_colab_capabilities(
    *,
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
    active_session: Any = None,
    model_alias: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    allow_network_probe: bool = True,
) -> Dict[str, Any]:
    """Authoritative cached resolver for live Colab vision, modalities, model, and GPU tier.

    Enforces <= 2.0 s hard probe deadline, 0 extra roundtrips when cached on `EndpointContext`
    or live session metadata, and 0 ms short-circuit in pure `"agy"` mode.
    """
    eff = resolve_effective_provider_config(settings, repo)
    if eff["provider_mode"] == "agy":
        return {
            "has_live_endpoint": False,
            "endpoint_url": None,
            "live_model": None,
            "live_gpu": None,
            "live_vision_capable": None,
            "effective_vision_capable": True,
            "input_modalities": ["text", "image"],
            "live_model_record": None,
            "source": "pure_agy",
        }

    eff_env = env if env is not None else os.environ
    providers = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    endpoint_override = str(
        providers.get("colab_endpoint_url")
        or eff_env.get("PLATODOOM_AFK_COLAB_ENDPOINT_URL")
        or ""
    ).strip()
    bearer_override = str(
        eff_env.get("PLATODOOM_AFK_COLAB_API_KEY")
        or eff_env.get("PLATODOOM_COLAB_API_KEY")
        or ""
    ).strip() or None
    env_home = str(resolve_afk_paths(env=eff_env).afk_home)
    sess_id = str(id(active_session)) if active_session is not None else ""
    target_alias = extract_platodoom_alias(model_alias or eff["platodoom_model"]) or DEFAULT_PLATODOOM_MODEL
    target_low = target_alias.lower()
    expected_ep_sess = f"{endpoint_override}|{sess_id}"
    deadline = time.monotonic() + 1.8

    # Priority 1: Cached EndpointContext in _SHARED_ENDPOINT_MANAGERS (0 roundtrips, < 0.1 ms)
    with _SHARED_MGR_LOCK:
        cached_candidates = list(_SHARED_ENDPOINT_MANAGERS.items())
    for (key_alias, key_ep_sess, _key_vis, key_env_home), mgr in cached_candidates:
        if key_ep_sess != expected_ep_sess or key_env_home != env_home:
            continue
        ep = mgr.current_endpoint
        if ep is None:
            continue
        served_low = (ep.served_model_id or "").strip().lower()
        model_low = (ep.model_id or "").strip().lower()
        if not (
            target_low in ("", "active", "selected")
            or key_alias == target_low
            or served_low == target_low
            or model_low == target_low
        ):
            continue
        live_vis = ep.resolve_live_vision_capable()
        live_mods = ep.resolve_live_input_modalities()
        if isinstance(live_vis, bool):
            return {
                "has_live_endpoint": True,
                "endpoint_url": ep.endpoint_url,
                "live_model": ep.served_model_id or ep.model_id,
                "live_gpu": _clean_gpu_tier(ep.gpu_tier),
                "live_vision_capable": live_vis,
                "effective_vision_capable": live_vis,
                "input_modalities": (
                    list(live_mods)
                    if live_mods is not None
                    else (["text", "image"] if live_vis else ["text"])
                ),
                "live_model_record": (
                    dict(ep.live_model_record) if isinstance(ep.live_model_record, Mapping) else None
                ),
                "source": "cached_endpoint",
            }

    # Priority 2: In-memory active_session (0 roundtrips when populated; <= 1.5 s probe otherwise)
    if active_session is not None:
        sess_url = str(getattr(active_session, "endpoint_url", None) or "").strip() or None
        sess_model_raw = str(getattr(active_session, "active_model", None) or "").strip()
        sess_model = (
            extract_platodoom_alias(sess_model_raw)
            if sess_model_raw and sess_model_raw.lower() not in ("active", "selected")
            else None
        )
        sess_gpu = _clean_gpu_tier(getattr(active_session, "gpu_tier", None))
        live_vis, live_mods = extract_live_endpoint_vision(session_meta=active_session)
        if isinstance(live_vis, bool):
            sess_rec = getattr(active_session, "live_model_record", None)
            return {
                "has_live_endpoint": bool(sess_url),
                "endpoint_url": sess_url,
                "live_model": sess_model,
                "live_gpu": sess_gpu,
                "live_vision_capable": live_vis,
                "effective_vision_capable": live_vis,
                "input_modalities": (
                    list(live_mods)
                    if live_mods is not None
                    else (["text", "image"] if live_vis else ["text"])
                ),
                "live_model_record": dict(sess_rec) if isinstance(sess_rec, Mapping) else None,
                "source": "active_session",
            }
        if sess_url and allow_network_probe:
            probed = _probe_endpoint_live_capabilities(
                sess_url,
                getattr(active_session, "bearer_token", None),
                target_alias,
                deadline,
            )
            if probed is not None:
                if not probed.get("live_gpu") and sess_gpu:
                    probed["live_gpu"] = sess_gpu
                if not probed.get("live_model") and sess_model:
                    probed["live_model"] = sess_model
                return probed

    # Priority 3: Explicit colab_endpoint_url / PLATODOOM_AFK_COLAB_ENDPOINT_URL
    if endpoint_override and allow_network_probe:
        probed = _probe_endpoint_live_capabilities(
            endpoint_override,
            bearer_override,
            target_alias,
            deadline,
        )
        if probed is not None:
            return probed

    # Priority 4: Local warm registry (0 network calls when disk summary has vision_source=="live")
    live_summary = collect_live_colab_status_summary(settings, [repo] if repo else (), env=eff_env)
    if isinstance(live_summary, Mapping):
        alive_list = [s for s in (live_summary.get("alive_sessions") or ()) if isinstance(s, Mapping)]
        matched_sess: Optional[Mapping[str, Any]] = None
        if target_low in ("", "active", "selected"):
            matched_sess = alive_list[0] if alive_list else None
        else:
            for s in alive_list:
                sm = extract_platodoom_alias(str(s.get("model_alias") or "")).lower()
                if sm and (sm == target_low or sm.split("@", 1)[0] == target_low.split("@", 1)[0]):
                    matched_sess = s
                    break
        if matched_sess is not None:
            sm_clean = extract_platodoom_alias(str(matched_sess.get("model_alias") or "")) or None
            if sm_clean and sm_clean.lower() in ("unknown", "active", "selected"):
                sm_clean = None
            s_gpu = _clean_gpu_tier(matched_sess.get("gpu_tier"))
            s_url = str(matched_sess.get("endpoint_url") or "").strip() or None
            if matched_sess.get("vision_source") == "live":
                s_vis = bool(matched_sess.get("vision_capable"))
                s_mods = matched_sess.get("input_modalities")
                return {
                    "has_live_endpoint": True,
                    "endpoint_url": s_url,
                    "live_model": sm_clean,
                    "live_gpu": s_gpu,
                    "live_vision_capable": s_vis,
                    "effective_vision_capable": s_vis,
                    "input_modalities": (
                        list(s_mods)
                        if isinstance(s_mods, list) and s_mods
                        else (["text", "image"] if s_vis else ["text"])
                    ),
                    "live_model_record": None,
                    "source": "warm_registry",
                }
            if s_url and allow_network_probe:
                probed = _probe_endpoint_live_capabilities(
                    s_url,
                    bearer_override,
                    target_alias,
                    deadline,
                )
                if probed is not None:
                    if not probed.get("live_gpu") and s_gpu:
                        probed["live_gpu"] = s_gpu
                    if not probed.get("live_model") and sm_clean:
                        probed["live_model"] = sm_clean
                    return probed

    # Priority 5: Static catalog fallback ONLY when no live endpoint metadata exists
    cat_vis = is_model_vision_capable(target_alias)
    return {
        "has_live_endpoint": False,
        "endpoint_url": None,
        "live_model": None if target_low in ("", "active", "selected") else target_alias,
        "live_gpu": None,
        "live_vision_capable": None,
        "effective_vision_capable": bool(cat_vis),
        "input_modalities": ["text", "image"] if cat_vis else ["text"],
        "live_model_record": None,
        "source": "catalog",
    }


def _probe_live_model_for_active(
    *,
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]],
    active_session: Any,
    env: Optional[Mapping[str, str]],
) -> Optional[str]:
    """Resolves the actual served model alias when configured model is `'active'` without booting Colab."""
    cap = resolve_live_colab_capabilities(
        settings=settings,
        repo=repo,
        active_session=active_session,
        model_alias="active",
        env=env,
        allow_network_probe=True,
    )
    return cap.get("live_model")


def resolve_role_dispatch_target(
    *,
    role: str,
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
    default_agy_model: str = "gemini-4-neon-high",
    requires_vision: bool = False,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    active_session: Any = None,
) -> Dict[str, Any]:
    """Resolves provider (`platodoom-colab` | `agy`), model, and live vision mode for a role.

    FS-044 §5.1 Zero-Fallback Contract:
    - Pure `"agy"` short-circuits with `0 ms` Colab probing.
    - Explicit `"hybrid"` AGY role overrides in `settings.providers.control_plane_models` stay on AGY.
    - For ALL roles targeting `platodoom-colab` (in BOTH `platodoom-colab` AND `hybrid` modes):
      when `requires_vision=True` and the live Colab endpoint is text-only (`vision: false` /
      `"image"` absent from `input_modalities`), NEVER fall back to AGY and NEVER raise
      `COLAB_VISION_MISMATCH`. Stay on `platodoom-colab` with `enable_vision=False`,
      `vision_mode="text_only_live_evidence"`, and `pixel_inspection_performed=False`.
    """
    throw_if_operational_interruption(cancel_event)
    eff = resolve_effective_provider_config(settings, repo)
    mode = eff["provider_mode"]
    colab_model = eff["platodoom_model"]

    providers_cfg = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    cp_models = providers_cfg.get("control_plane_models") if isinstance(providers_cfg.get("control_plane_models"), Mapping) else {}
    role_override_raw = cp_models.get(role) or cp_models.get(role.replace("-", "_"))
    role_override = str(role_override_raw).strip() if isinstance(role_override_raw, str) and role_override_raw.strip() else None

    agy_fallback_model = (
        role_override
        if (role_override and role_override in VALID_AGY_MODELS)
        else (default_agy_model if default_agy_model in VALID_AGY_MODELS else "gemini-4-neon-high")
    )

    # Pure AGY mode: zero Colab probing
    if mode == "agy":
        return {
            "provider": "agy",
            "model": agy_fallback_model,
            "target_id": agy_fallback_model,
            "enable_vision": bool(requires_vision),
            "live_vision_capable": True,
            "vision_mode": "native_multimodal" if requires_vision else "not_applicable",
            "pixel_inspection_performed": bool(requires_vision),
            "live_model": agy_fallback_model,
            "live_gpu": None,
            "input_modalities": ["text", "image"],
            "vision_source": "pure_agy",
            "routed_from": None,
            "route_reason": None,
            "effective_provider": eff,
        }

    # Hybrid mode: honor explicit user-pinned AGY control-plane model overrides (NOT a vision fallback)
    if mode == "hybrid" and role_override and not role_override.lower().startswith("platodoom:") and role_override in VALID_AGY_MODELS:
        return {
            "provider": "agy",
            "model": role_override,
            "target_id": role_override,
            "enable_vision": bool(requires_vision),
            "live_vision_capable": True,
            "vision_mode": "native_multimodal" if requires_vision else "not_applicable",
            "pixel_inspection_performed": bool(requires_vision),
            "live_model": role_override,
            "live_gpu": None,
            "input_modalities": ["text", "image"],
            "vision_source": "hybrid_role_override",
            "routed_from": None,
            "route_reason": "hybrid_role_override",
            "effective_provider": eff,
        }

    chosen_colab_model = (
        extract_platodoom_alias(role_override)
        if (role_override and role_override.lower().startswith("platodoom:"))
        else colab_model
    ) or DEFAULT_PLATODOOM_MODEL

    cap = resolve_live_colab_capabilities(
        settings=settings,
        repo=repo,
        active_session=active_session,
        model_alias=chosen_colab_model,
        env=env,
        allow_network_probe=bool(requires_vision),
    )
    live_model = cap.get("live_model") or (
        None if chosen_colab_model.lower() in ("", "active", "selected") else chosen_colab_model
    )
    live_gpu = cap.get("live_gpu")
    live_vis = cap.get("live_vision_capable")
    vision_ok = bool(cap.get("effective_vision_capable"))
    input_mods = list(cap.get("input_modalities") or (["text", "image"] if vision_ok else ["text"]))
    vision_source = cap.get("source")
    target_id = f"platodoom:{chosen_colab_model}" if chosen_colab_model != "active" else "active"

    if requires_vision:
        if not vision_ok:
            # FS-044 §5.1 #2: Stay on platodoom-colab in Text-Only Live-Evidence Mode (0 AGY calls, 0 halts)
            return {
                "provider": "platodoom-colab",
                "model": chosen_colab_model,
                "target_id": target_id,
                "enable_vision": False,
                "live_vision_capable": False,
                "vision_mode": "text_only_live_evidence",
                "pixel_inspection_performed": False,
                "live_model": live_model,
                "live_gpu": live_gpu,
                "input_modalities": input_mods,
                "vision_source": vision_source,
                "routed_from": None,
                "route_reason": "text_only_live_evidence",
                "effective_provider": eff,
            }
        return {
            "provider": "platodoom-colab",
            "model": chosen_colab_model,
            "target_id": target_id,
            "enable_vision": True,
            "live_vision_capable": True,
            "vision_mode": "native_multimodal",
            "pixel_inspection_performed": True,
            "live_model": live_model,
            "live_gpu": live_gpu,
            "input_modalities": input_mods,
            "vision_source": vision_source,
            "routed_from": None,
            "route_reason": None,
            "effective_provider": eff,
        }

    return {
        "provider": "platodoom-colab",
        "model": chosen_colab_model,
        "target_id": target_id,
        "enable_vision": False,
        "live_vision_capable": live_vis,
        "vision_mode": "not_applicable",
        "pixel_inspection_performed": False,
        "live_model": live_model,
        "live_gpu": live_gpu,
        "input_modalities": input_mods,
        "vision_source": vision_source,
        "routed_from": None,
        "route_reason": None,
        "effective_provider": eff,
    }


def compute_orchestrator_allowed_models(
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Computes legal model IDs the Orchestrator may assign in `stage_models`."""
    del env
    eff = resolve_effective_provider_config(settings, repo)
    mode = eff["provider_mode"]
    colab_m = eff["platodoom_model"] or DEFAULT_PLATODOOM_MODEL
    colab_targets = ["active", f"platodoom:{colab_m}"] if colab_m != "active" else ["active", "platodoom:active"]
    if colab_m != "active" and colab_m not in colab_targets:
        colab_targets.append(colab_m)

    agy_targets = sorted(VALID_AGY_MODELS)
    if mode == "agy":
        allowed = agy_targets
        default_stage = "gemini-4-neon-high"
    elif mode == "hybrid":
        allowed = list(dict.fromkeys([*colab_targets, *agy_targets]))
        default_stage = f"platodoom:{colab_m}" if colab_m != "active" else "active"
    else:
        allowed = list(dict.fromkeys(colab_targets))
        default_stage = f"platodoom:{colab_m}" if colab_m != "active" else "active"

    return {
        "allowed_models": allowed,
        "allowed_model_set": set(allowed),
        "default_stage_model": default_stage,
        "provider_mode": mode,
    }


# =========================================================================
# Direct Stdlib OpenAI `/v1/chat/completions` Transport (Zero Idle Timeout)
# =========================================================================


def _prepare_normalized_images(
    image_paths: Sequence[Path | str],
    *,
    detail_tier: str = "medium",
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Normalizes local raster screenshots via `platodoom.vision.normalize_image_file`.

    Returns `(openai_image_parts, omp_rpc_images)`.
    """
    from platodoom.vision import normalize_image_file

    openai_parts: List[Dict[str, Any]] = []
    rpc_images: List[Dict[str, Any]] = []
    for raw_p in image_paths or ():
        p = Path(str(raw_p)).expanduser()
        if not p.is_file():
            continue
        att = normalize_image_file(p, detail_tier=detail_tier)
        openai_parts.append(
            {
                "type": "image_url",
                "image_url": {"url": att.to_data_url(), "detail": detail_tier},
            }
        )
        rpc_images.append(att.to_rpc_image())
    return openai_parts, rpc_images


def _build_http_tools_spec(*, read_only: bool, deny_shell: bool) -> List[Dict[str, Any]]:
    tools: List[Dict[str, Any]] = [
        {
            "type": "function",
            "function": {
                "name": "read",
                "description": "Read a file inside the workspace.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "glob",
                "description": "Find files matching a glob pattern inside the workspace.",
                "parameters": {
                    "type": "object",
                    "properties": {"pattern": {"type": "string"}},
                    "required": ["pattern"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "grep",
                "description": "Search text in files inside the workspace.",
                "parameters": {
                    "type": "object",
                    "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}},
                    "required": ["pattern"],
                },
            },
        },
    ]
    if not read_only:
        tools.extend(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "write",
                        "description": "Write or overwrite a file relative to the workspace.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "content": {"type": "string"},
                            },
                            "required": ["path", "content"],
                        },
                    },
                },
                {
                    "type": "function",
                    "function": {
                        "name": "edit",
                        "description": "Replace exact text inside a file in the workspace.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "old_text": {"type": "string"},
                                "new_text": {"type": "string"},
                            },
                            "required": ["path", "old_text", "new_text"],
                        },
                    },
                },
            ]
        )
    if not deny_shell:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "bash",
                    "description": "Execute a shell command in the workspace.",
                    "parameters": {
                        "type": "object",
                        "properties": {"command": {"type": "string"}},
                        "required": ["command"],
                    },
                },
            }
        )
    return tools


def _safe_resolve_under(base_dir: Path, raw_path: str, allowed_read_dirs: Sequence[Path] = ()) -> Path:
    p = Path(raw_path).expanduser()
    cand = p.resolve() if p.is_absolute() else (base_dir / p).resolve()
    base_real = os.path.realpath(base_dir)
    cand_real = os.path.realpath(cand)
    if cand_real == base_real or cand_real.startswith(f"{base_real}{os.sep}"):
        return Path(cand_real)
    for extra in allowed_read_dirs:
        ex_real = os.path.realpath(extra)
        if cand_real == ex_real or cand_real.startswith(f"{ex_real}{os.sep}"):
            return Path(cand_real)
    raise PermissionError(f"Path '{raw_path}' escapes allowed workspace '{base_dir}'")


def _execute_http_tool_call(
    *,
    name: str,
    raw_args: Any,
    cwd: Path,
    add_dirs: Sequence[Path],
    read_only: bool,
    deny_shell: bool,
    extra_env: Mapping[str, str],
) -> Tuple[str, Optional[str]]:
    """Executes one local tool call for the direct HTTP transport. Returns `(output, ro_violation)`."""
    if isinstance(raw_args, str):
        try:
            args = json.loads(raw_args) if raw_args.strip() else {}
        except json.JSONDecodeError:
            args = {}
    elif isinstance(raw_args, Mapping):
        args = dict(raw_args)
    else:
        args = {}

    if read_only and name in READ_ONLY_DENIED_TOOLS:
        return f"ERROR: tool '{name}' denied in read-only mode", name
    if deny_shell and name in SHELL_DENIED_TOOLS:
        return f"ERROR: tool '{name}' denied when deny_shell=True", name

    try:
        if name in ("read", "read_file"):
            raw_p = str(args.get("path") or args.get("Path") or "")
            target = _safe_resolve_under(cwd, raw_p, allowed_read_dirs=add_dirs)
            text = target.read_text(encoding="utf-8", errors="replace")
            return text[:64000], None

        if name == "glob":
            pat = str(args.get("pattern") or "*")
            matches = sorted(_glob.glob(str(cwd / pat), recursive=True))[:200]
            rel_matches = [os.path.relpath(m, cwd) for m in matches]
            return "\n".join(rel_matches) or "(no matches)", None

        if name == "grep":
            pat = str(args.get("pattern") or "")
            sub = str(args.get("path") or ".")
            target = _safe_resolve_under(cwd, sub, allowed_read_dirs=add_dirs)
            rx = re.compile(pat)
            hits: List[str] = []
            files = [target] if target.is_file() else sorted(target.rglob("*"))
            for fp in files:
                if not fp.is_file() or fp.stat().st_size > 512 * 1024:
                    continue
                try:
                    for idx, ln in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
                        if rx.search(ln):
                            hits.append(f"{fp}:{idx}: {ln[:200]}")
                            if len(hits) >= 100:
                                break
                except OSError:
                    continue
                if len(hits) >= 100:
                    break
            return "\n".join(hits) or "(no matches)", None

        if name in ("write", "write_file"):
            raw_p = str(args.get("path") or args.get("Path") or "")
            content = str(args.get("content") if args.get("content") is not None else args.get("Content", ""))
            target = _safe_resolve_under(cwd, raw_p)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Wrote {len(content)} bytes to {target}", None

        if name in ("edit", "edit_file"):
            raw_p = str(args.get("path") or args.get("Path") or "")
            old_t = str(args.get("old_text") if args.get("old_text") is not None else args.get("Target", ""))
            new_t = str(args.get("new_text") if args.get("new_text") is not None else args.get("Replacement", ""))
            target = _safe_resolve_under(cwd, raw_p)
            existing = target.read_text(encoding="utf-8")
            if old_t not in existing:
                return f"ERROR: target text not found in {target}", None
            target.write_text(existing.replace(old_t, new_t), encoding="utf-8")
            return f"Edited {target}", None

        if name in ("bash", "run_command"):
            cmd = str(args.get("command") or args.get("CommandLine") or "")
            child_env = dict(os.environ)
            child_env.update({str(k): str(v) for k, v in extra_env.items()})
            proc = subprocess.run(
                ["/bin/sh", "-c", cmd],
                cwd=str(cwd),
                env=child_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120.0,
                check=False,
            )
            combined = f"exit_code={proc.returncode}\n{proc.stdout}\n{proc.stderr}".strip()
            return combined[:32000], None

        return f"ERROR: unknown tool '{name}'", None
    except Exception as exc:
        return f"ERROR: {exc}", None


def _post_openai_chat_completion(
    *,
    endpoint_url: str,
    api_key: str,
    payload: Mapping[str, Any],
    cancel_event: Optional[threading.Event] = None,
) -> Tuple[int, str]:
    """Performs one POST `<endpoint_url>/chat/completions` with ZERO read/idle timeout.

    Connect timeout is 10s; read timeout is `None` (survives arbitrarily long Colab cold boots
    or slow reasoning) while remaining immediately cancellable via `cancel_event`.
    """
    throw_if_operational_interruption(cancel_event)
    base = endpoint_url.rstrip("/")
    target_url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
    parsed = urllib.parse.urlsplit(target_url)
    scheme = parsed.scheme.lower() or "http"
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if scheme == "https" else 80)
    req_path = parsed.path or "/v1/chat/completions"
    if parsed.query:
        req_path = f"{req_path}?{parsed.query}"

    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Content-Length": str(len(body_bytes)),
    }
    if api_key and api_key != "EMPTY":
        headers["Authorization"] = f"Bearer {api_key}"

    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(host, port, timeout=10.0)
    done_ev = threading.Event()
    cancelled = False

    def _cancel_watcher() -> None:
        nonlocal cancelled
        while not done_ev.is_set():
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                try:
                    sock = getattr(conn, "sock", None)
                    if sock is not None:
                        sock.close()
                except OSError:
                    pass
                try:
                    conn.close()
                except OSError:
                    pass
                return
            done_ev.wait(timeout=0.05)

    watcher = threading.Thread(target=_cancel_watcher, daemon=True) if cancel_event is not None else None
    if watcher is not None:
        watcher.start()

    try:
        conn.connect()
        # Disable read/idle timeout completely once connected (zero idle-timeout killer!)
        if getattr(conn, "sock", None) is not None:
            conn.sock.settimeout(None)
        conn.request("POST", req_path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        return int(resp.status), raw
    except OSError as exc:
        if cancelled or (cancel_event is not None and cancel_event.is_set()):
            throw_if_operational_interruption(cancel_event, exc)
        raise PlatodoomRunnerError(
            f"Colab OpenAI endpoint transport error at {target_url}: {exc}",
            code="COLAB_UNAVAILABLE",
            is_colab_unavailable=True,
        ) from exc
    finally:
        done_ev.set()
        try:
            conn.close()
        except OSError:
            pass
        if watcher is not None:
            watcher.join(timeout=1.0)


def _persist_http_session_artifacts(
    *,
    session_dir: Path,
    session_slug: str,
    model_id: str,
    cwd: Path,
    role_label: str,
    transcript_rows: Sequence[Mapping[str, Any]],
) -> None:
    """Persists native `0o600` `session.json` + `transcript.jsonl` preserving 100% verbatim CoT."""
    ensure_dir_cached(session_dir)
    try:
        os.chmod(session_dir, 0o700)
    except OSError:
        pass
    now_iso = _utc_now_iso()
    session_meta = {
        "version": 1,
        "session_slug": session_slug,
        "session_id": session_slug,
        "session_type": "afk",
        "source": "platodoom-afk",
        "agent_role": role_label,
        "title": f"AFK {role_label} ({session_slug})",
        "active_model": model_id,
        "workspace_dir": str(cwd),
        "created_at": now_iso,
        "updated_at": now_iso,
        "updated_at_epoch": time.time(),
    }
    write_atomic_json(session_dir / "session.json", session_meta, fsync_dir=False, mode=0o600)

    lines: List[str] = []
    for row in transcript_rows:
        raw_line = json.dumps(row, ensure_ascii=False)
        scrubbed, _ = redact_secrets_strict(raw_line)
        assert_no_unredacted_secrets(scrubbed, artifact_label=f"afk_transcript:{session_slug}")
        lines.append(scrubbed)
    write_atomic(session_dir / "transcript.jsonl", "\n".join(lines) + "\n", mode=0o600)


def _assert_live_endpoint_supports_images(
    endpoint: EndpointContext,
    *,
    session_slug: Optional[str] = None,
    session_dir: Optional[Path | str] = None,
) -> None:
    """Defense-in-depth transport guard refusing image transmission to a live text-only endpoint (0 bytes sent)."""
    live_vis = endpoint.resolve_live_vision_capable()
    live_model = endpoint.served_model_id or endpoint.model_id
    live_mods = endpoint.resolve_live_input_modalities() or ["text"]
    if live_vis is False:
        raise PlatodoomRunnerError(
            f"Vision capability mismatch on live Colab endpoint {endpoint.endpoint_url}: served model "
            f"'{live_model}' reports vision=false (input_modalities={live_mods}); "
            "refusing to transmit image bytes (0 image bytes sent).",
            code="COLAB_VISION_MISMATCH",
            is_vision_mismatch=True,
            requested_model=live_model,
            served_models=[live_model],
            session_slug=session_slug,
            session_dir=str(session_dir) if session_dir else None,
        )
    if (
        live_vis is None
        and not is_model_vision_capable(live_model)
        and not is_model_vision_capable(endpoint.model_id)
    ):
        raise PlatodoomRunnerError(
            f"Vision capability mismatch on live Colab endpoint: served model '{live_model}' "
            "is not vision-capable in platodoom.catalog (0 broken image payloads sent).",
            code="COLAB_VISION_MISMATCH",
            is_vision_mismatch=True,
            requested_model=live_model,
            served_models=[live_model],
            session_slug=session_slug,
            session_dir=str(session_dir) if session_dir else None,
        )


def _run_colab_via_http(
    *,
    endpoint: EndpointContext,
    prompt: str,
    cwd: Path,
    add_dirs: Sequence[Path],
    session_dir: Path,
    session_slug: str,
    role_label: str,
    read_only: bool,
    deny_shell: bool,
    enable_vision: bool,
    image_paths: Sequence[Path | str],
    extra_env: Mapping[str, str],
    resume_messages: Optional[List[Dict[str, Any]]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    """Executes one Colab turn (including optional tool_calls loop) directly against OpenAI `/v1`."""
    if enable_vision and image_paths:
        _assert_live_endpoint_supports_images(
            endpoint,
            session_slug=session_slug,
            session_dir=session_dir,
        )
    user_content: Any = prompt
    if enable_vision and image_paths:
        openai_imgs, _ = _prepare_normalized_images(image_paths)
        if openai_imgs:
            user_content = [{"type": "text", "text": prompt}, *openai_imgs]

    messages: List[Dict[str, Any]] = list(resume_messages or [])
    messages.append({"role": "user", "content": user_content})

    transcript_rows: List[Dict[str, Any]] = [
        {
            "event": "user_message",
            "role": "user",
            "content": prompt,
            "timestamp": _utc_now_iso(),
        }
    ]
    tools_spec = _build_http_tools_spec(read_only=read_only, deny_shell=deny_shell)
    ro_violations: List[str] = []
    reasoning_parts: List[str] = []
    final_text = ""

    max_tool_steps = 32
    for step_idx in range(max_tool_steps):
        throw_if_operational_interruption(cancel_event)
        payload: Dict[str, Any] = {
            "model": endpoint.served_model_id or endpoint.model_id,
            "messages": messages,
            "temperature": 0.0,
        }
        if tools_spec:
            payload["tools"] = tools_spec

        status, raw_body = _post_openai_chat_completion(
            endpoint_url=endpoint.endpoint_url,
            api_key=endpoint.api_key,
            payload=payload,
            cancel_event=cancel_event,
        )
        if status == 429 or _looks_like_rate_limit(raw_body):
            raise PlatodoomRunnerError(
                f"Colab endpoint returned HTTP {status} rate limit: {raw_body[:300]}",
                code="COLAB_RATE_LIMIT",
                is_quota_exhausted=True,
                session_slug=session_slug,
                session_dir=str(session_dir),
            )
        if status == 400 and _looks_like_context_overflow(raw_body):
            raise PlatodoomRunnerError(
                f"Colab context window exceeded (HTTP 400): {raw_body[:300]}",
                code="COLAB_CONTEXT_OVERFLOW",
                is_context_too_large=True,
                session_slug=session_slug,
                session_dir=str(session_dir),
            )
        if status in (502, 503, 504) or (status >= 500 and _looks_like_unavailable(raw_body)):
            raise PlatodoomRunnerError(
                f"Colab endpoint unavailable (HTTP {status}): {raw_body[:300]}",
                code="COLAB_UNAVAILABLE",
                is_colab_unavailable=True,
                session_slug=session_slug,
                session_dir=str(session_dir),
            )
        if status < 200 or status >= 300:
            if _looks_like_context_overflow(raw_body):
                raise PlatodoomRunnerError(
                    f"Colab context overflow (HTTP {status}): {raw_body[:300]}",
                    code="COLAB_CONTEXT_OVERFLOW",
                    is_context_too_large=True,
                    session_slug=session_slug,
                    session_dir=str(session_dir),
                )
            raise PlatodoomRunnerError(
                f"Colab endpoint error (HTTP {status}): {raw_body[:400]}",
                code="PLATODOOM_EXEC_ERROR",
                is_colab_unavailable=(status >= 500),
                session_slug=session_slug,
                session_dir=str(session_dir),
            )

        try:
            data = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise PlatodoomRunnerError(
                f"Colab endpoint returned invalid JSON: {exc}",
                code="PLATODOOM_EXEC_ERROR",
                session_slug=session_slug,
                session_dir=str(session_dir),
            ) from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not isinstance(choices, list) or not choices:
            raise PlatodoomRunnerError(
                "Colab endpoint returned empty choices[]",
                code="PLATODOOM_EXEC_ERROR",
                session_slug=session_slug,
                session_dir=str(session_dir),
            )
        msg = choices[0].get("message") if isinstance(choices[0], dict) else {}
        if not isinstance(msg, dict):
            msg = {}

        content_raw = msg.get("content")
        content_str = content_raw if isinstance(content_raw, str) else (json.dumps(content_raw) if content_raw is not None else "")
        reasoning_str = str(msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
        if reasoning_str:
            reasoning_parts.append(reasoning_str)

        tool_calls = msg.get("tool_calls") if isinstance(msg.get("tool_calls"), list) else []
        assistant_row: Dict[str, Any] = {
            "event": "assistant_message",
            "role": "assistant",
            "step_index": step_idx,
            "model": endpoint.served_model_id or endpoint.model_id,
            "content": content_str,
            "timestamp": _utc_now_iso(),
        }
        if reasoning_str:
            assistant_row["reasoning_content"] = reasoning_str
        if tool_calls:
            assistant_row["tool_calls"] = [
                {
                    "id": tc.get("id"),
                    "name": (tc.get("function") or {}).get("name"),
                    "args": (tc.get("function") or {}).get("arguments"),
                }
                for tc in tool_calls
                if isinstance(tc, dict)
            ]
        transcript_rows.append(assistant_row)

        if not tool_calls:
            final_text = content_str
            messages.append({"role": "assistant", "content": content_str})
            break

        messages.append(msg)
        for tc in tool_calls:
            if not isinstance(tc, dict):
                continue
            fn_obj = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            tname = str(fn_obj.get("name") or "").strip()
            targs = fn_obj.get("arguments")
            tc_id = str(tc.get("id") or f"call_{step_idx}")
            out_str, ro_viol = _execute_http_tool_call(
                name=tname,
                raw_args=targs,
                cwd=cwd,
                add_dirs=add_dirs,
                read_only=read_only,
                deny_shell=deny_shell,
                extra_env=extra_env,
            )
            if ro_viol:
                ro_violations.append(ro_viol)
            messages.append({"role": "tool", "tool_call_id": tc_id, "name": tname, "content": out_str})
            transcript_rows.append(
                {
                    "event": "tool_event",
                    "tool": tname,
                    "call_id": tc_id,
                    "arguments": targs,
                    "output": out_str[:8000],
                    "is_error": bool(ro_viol),
                    "timestamp": _utc_now_iso(),
                }
            )
        final_text = content_str

    _persist_http_session_artifacts(
        session_dir=session_dir,
        session_slug=session_slug,
        model_id=endpoint.served_model_id or endpoint.model_id,
        cwd=cwd,
        role_label=role_label,
        transcript_rows=transcript_rows,
    )
    # Persist resume message state for 1-turn structured JSON repair
    try:
        write_atomic_json(session_dir / ".resume-messages.json", {"messages": messages}, fsync_dir=False, mode=0o600)
    except OSError:
        pass

    return {
        "ok": True,
        "response_text": final_text,
        "reasoning": "\n\n".join(reasoning_parts) if reasoning_parts else None,
        "session_slug": session_slug,
        "session_dir": str(session_dir),
        "active_model": endpoint.served_model_id or endpoint.model_id,
        "live_model": endpoint.served_model_id or endpoint.model_id,
        "live_gpu": _clean_gpu_tier(endpoint.gpu_tier),
        "live_vision_capable": endpoint.resolve_live_vision_capable(),
        "read_only_violations": ro_violations,
        "mcp_violations": [],
    }


def _select_colab_transport(env: Mapping[str, str]) -> str:
    explicit = str(env.get("PLATODOOM_AFK_COLAB_TRANSPORT") or "auto").strip().lower()
    if explicit in ("http", "omp"):
        return explicit
    omp_bin = shutil.which("omp", path=env.get("PATH"))
    return "omp" if omp_bin else "http"


def run_colab_turn(
    *,
    prompt: str,
    model: str,
    cwd: Path | str,
    run_dir: Path | str,
    session_label: str = "afk-turn",
    read_only: bool = True,
    deny_shell: bool = False,
    enable_vision: bool = False,
    image_paths: Sequence[Path | str] = (),
    add_dirs: Sequence[Path | str] = (),
    allowed_mcp_servers: Optional[Sequence[str]] = None,
    resume_session_id: Optional[str] = None,
    settings: Optional[Mapping[str, Any]] = None,
    active_session: Any = None,
    extra_env: Optional[Mapping[str, str]] = None,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes one Colab turn via `omp` (primary) or direct stdlib OpenAI `/v1` HTTP transport."""
    throw_if_operational_interruption(cancel_event)
    assert_no_unredacted_secrets(prompt, artifact_label=f"outbound_colab_prompt:{session_label}")

    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_cwd = Path(cwd).expanduser().resolve()
    eff_run_dir = Path(run_dir).expanduser().resolve()
    sessions_root = eff_run_dir / "platodoom-sessions"
    ensure_dir_cached(sessions_root)

    safe_label = re.sub(r"[^A-Za-z0-9._-]+", "-", str(session_label or "turn")).strip("-")[:48] or "turn"
    if resume_session_id and (sessions_root / resume_session_id).is_dir():
        session_slug = resume_session_id
    else:
        session_slug = f"{safe_label}-{secrets.token_hex(4)}"
    session_dir = sessions_root / session_slug
    ensure_dir_cached(session_dir)

    mgr = get_shared_colab_endpoint_manager(
        model_alias=model,
        workspace_dir=eff_cwd,
        settings=settings,
        active_session=active_session,
        enable_vision=enable_vision,
        env=eff_env,
        logger=logger,
    )
    try:
        endpoint = mgr.acquire(cancel_event=cancel_event)
    except ColabModelMismatchError as exc:
        raise PlatodoomRunnerError(
            str(exc),
            code="COLAB_MODEL_MISMATCH",
            is_model_mismatch=True,
            requested_model=exc.requested_model,
            served_models=exc.served_models,
            session_slug=session_slug,
            session_dir=str(session_dir),
        ) from exc
    except EndpointUnreachableError as exc:
        raise PlatodoomRunnerError(
            str(exc),
            code="COLAB_UNAVAILABLE",
            is_colab_unavailable=True,
            requested_model=model,
            session_slug=session_slug,
            session_dir=str(session_dir),
        ) from exc

    # Defense-in-depth post-acquire live vision boundary verification BEFORE image encoding or transport
    if enable_vision and image_paths:
        _assert_live_endpoint_supports_images(
            endpoint,
            session_slug=session_slug,
            session_dir=session_dir,
        )

    transport = _select_colab_transport(eff_env)
    merged_extra_env = dict(extra_env or {})
    # Complete idle-timeout removal in `omp`
    merged_extra_env["PI_OPENAI_STREAM_IDLE_TIMEOUT_MS"] = "0"
    merged_extra_env["PI_STREAM_IDLE_TIMEOUT_MS"] = "0"

    if transport == "http":
        resume_msgs: Optional[List[Dict[str, Any]]] = None
        resume_file = session_dir / ".resume-messages.json"
        if resume_session_id and resume_file.is_file():
            try:
                loaded = json.loads(resume_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("messages"), list):
                    resume_msgs = loaded["messages"]
            except Exception:
                resume_msgs = None
        norm_add_dirs = [Path(d).expanduser().resolve() for d in (add_dirs or ()) if str(d).strip()]
        return _run_colab_via_http(
            endpoint=endpoint,
            prompt=prompt,
            cwd=eff_cwd,
            add_dirs=norm_add_dirs,
            session_dir=session_dir,
            session_slug=session_slug,
            role_label=session_label,
            read_only=read_only,
            deny_shell=deny_shell,
            enable_vision=enable_vision,
            image_paths=image_paths,
            extra_env=merged_extra_env,
            resume_messages=resume_msgs,
            cancel_event=cancel_event,
        )

    # Primary `omp` harness transport
    tools_to_use = list(OMP_READ_ONLY_AUDIT_TOOLS if read_only else OMP_WORKTREE_CODING_TOOLS)
    if deny_shell:
        tools_to_use = [t for t in tools_to_use if t not in SHELL_DENIED_TOOLS]

    rpc_images: Optional[List[Dict[str, Any]]] = None
    if enable_vision and image_paths:
        _, rpc_images = _prepare_normalized_images(image_paths)

    omp_base_env = dict(eff_env)
    omp_base_env.update(merged_extra_env)

    try:
        omp_res = run_omp_rsi_turn(
            endpoint=endpoint,
            prompt=prompt,
            cwd=eff_cwd,
            add_dirs=list(add_dirs or ()),
            session_dir=session_dir,
            tools=tools_to_use,
            max_time_sec=None,  # Zero idle/wall-clock killer on slow Colab boots
            resume_session_id=resume_session_id,
            cancel_event=cancel_event,
            endpoint_mgr=mgr,
            agent_dir=session_dir / ".omp-agent",
            vision=bool(enable_vision and rpc_images),
            images=rpc_images,
            base_env=omp_base_env,
            mcp_servers=list(allowed_mcp_servers) if allowed_mcp_servers is not None else [],
        )
    except ColabVisionMismatchError as exc:
        raise PlatodoomRunnerError(
            str(exc),
            code="COLAB_VISION_MISMATCH",
            is_vision_mismatch=True,
            requested_model=exc.requested_model or model,
            served_models=[exc.requested_model] if exc.requested_model else [],
            session_slug=session_slug,
            session_dir=str(session_dir),
        ) from exc
    except EndpointUnreachableError as exc:
        raise PlatodoomRunnerError(
            str(exc),
            code="COLAB_UNAVAILABLE",
            is_colab_unavailable=True,
            requested_model=model,
            session_slug=session_slug,
            session_dir=str(session_dir),
        ) from exc

    # Ensure session.json metadata exists for O(k) FS-023 post-turn extraction
    sess_meta_path = session_dir / "session.json"
    if not sess_meta_path.is_file():
        write_atomic_json(
            sess_meta_path,
            {
                "version": 1,
                "session_slug": session_slug,
                "session_id": omp_res.session_id or session_slug,
                "session_type": "afk",
                "source": "platodoom-afk",
                "agent_role": session_label,
                "active_model": endpoint.served_model_id or endpoint.model_id,
                "workspace_dir": str(eff_cwd),
                "created_at": _utc_now_iso(),
                "updated_at": _utc_now_iso(),
                "updated_at_epoch": time.time(),
            },
            fsync_dir=False,
            mode=0o600,
        )

    if not omp_res.ok:
        err_text = str(omp_res.error or "omp turn failed")
        if omp_res.is_rate_limited or _looks_like_rate_limit(err_text):
            raise PlatodoomRunnerError(
                err_text,
                code="COLAB_RATE_LIMIT",
                is_quota_exhausted=True,
                session_slug=omp_res.session_id or session_slug,
                session_dir=str(session_dir),
            )
        if _looks_like_context_overflow(err_text):
            raise PlatodoomRunnerError(
                err_text,
                code="COLAB_CONTEXT_OVERFLOW",
                is_context_too_large=True,
                session_slug=omp_res.session_id or session_slug,
                session_dir=str(session_dir),
            )
        if omp_res.is_endpoint_drop or _looks_like_unavailable(err_text):
            raise PlatodoomRunnerError(
                err_text,
                code="COLAB_UNAVAILABLE",
                is_colab_unavailable=True,
                session_slug=omp_res.session_id or session_slug,
                session_dir=str(session_dir),
            )
        raise PlatodoomRunnerError(
            err_text,
            code="PLATODOOM_EXEC_ERROR",
            session_slug=omp_res.session_id or session_slug,
            session_dir=str(session_dir),
        )

    ro_violations = [
        str(ev.get("tool_name") or ev.get("name") or "")
        for ev in (omp_res.tool_events or ())
        if isinstance(ev, Mapping)
        and (
            (read_only and str(ev.get("tool_name") or ev.get("name") or "") in READ_ONLY_DENIED_TOOLS)
            or (deny_shell and str(ev.get("tool_name") or ev.get("name") or "") in SHELL_DENIED_TOOLS)
        )
    ]

    return {
        "ok": True,
        "response_text": omp_res.response,
        "reasoning": omp_res.reasoning,
        "session_slug": omp_res.session_id or session_slug,
        "session_dir": str(session_dir),
        "active_model": endpoint.served_model_id or endpoint.model_id,
        "live_model": endpoint.served_model_id or endpoint.model_id,
        "live_gpu": _clean_gpu_tier(endpoint.gpu_tier),
        "live_vision_capable": endpoint.resolve_live_vision_capable(),
        "read_only_violations": ro_violations,
        "mcp_violations": [],
    }


def _run_agy_control_plane_once(
    *,
    prompt: str,
    model: str,
    cwd: Path | str,
    add_dirs: Sequence[Path | str],
    schema_obj: Optional[Dict[str, Any]],
    allowed_mcp_servers: Optional[Sequence[str]],
    read_only: bool,
    deny_shell: bool,
    fail_on_read_only_violation: bool,
    timeout_sec: Optional[float],
    resume_conversation_id: Optional[str],
    extra_env: Optional[Mapping[str, str]],
    cancel_event: Optional[threading.Event],
    env: Optional[Mapping[str, str]],
) -> Dict[str, Any]:
    assert_no_unredacted_secrets(prompt, artifact_label="outbound_agy_prompt")
    eff_cwd = Path(cwd).expanduser().resolve()
    mcp_cleanup: Optional[Callable[[], None]] = None
    try:
        if allowed_mcp_servers is not None:
            raw_host = read_raw_host_mcp_configs(cwd=eff_cwd, env=env)
            scoped = prepare_scoped_mcp_workdir(
                eff_cwd, allowed_mcp_servers, raw_host_mcp_configs=raw_host
            )
            mcp_cleanup = scoped.get("cleanup")

        child_env = dict(env or os.environ)
        if extra_env:
            child_env.update({str(k): str(v) for k, v in extra_env.items()})

        res = run_agy_stream_json(
            prompt=prompt,
            model=model,
            json_schema=schema_obj,
            add_dirs=list(add_dirs or ()),
            cwd=eff_cwd,
            timeout_sec=timeout_sec,
            resume_conversation_id=resume_conversation_id,
            cancel_event=cancel_event,
            read_only=read_only,
            deny_shell=deny_shell,
            allowed_mcp_servers=allowed_mcp_servers,
            fail_on_read_only_violation=fail_on_read_only_violation,
            fail_on_mcp_violation=bool(allowed_mcp_servers is not None),
            env=child_env,
        )
        return {
            "response_text": res.response_text,
            "structured_output": res.structured_output,
            "conversation_id": res.conversation_id,
            "read_only_violations": list(res.read_only_violations),
            "mcp_violations": list(res.mcp_violations),
        }
    except AgyExecutionError as exc:
        if exc.read_only_violations:
            raise PlatodoomRunnerError(
                str(exc),
                code="READ_ONLY_VIOLATION",
                read_only_violations=exc.read_only_violations,
            ) from exc
        if exc.mcp_violations:
            raise PlatodoomRunnerError(
                str(exc),
                code="MCP_ALLOWLIST_VIOLATION",
                mcp_violations=exc.mcp_violations,
            ) from exc
        raise
    finally:
        if callable(mcp_cleanup):
            mcp_cleanup()


def run_structured_control_plane_turn(
    *,
    prompt: str,
    model: str = "gemini-4-neon-high",
    role: str = "control-plane",
    settings: Optional[Mapping[str, Any]] = None,
    repo: Optional[Mapping[str, Any]] = None,
    requires_vision: bool = False,
    image_paths: Sequence[Path | str] = (),
    schema_obj: Optional[Dict[str, Any]] = None,
    validate_fn: Optional[Callable[[Any], Any]] = None,
    add_dirs: Sequence[Path | str] = (),
    cwd: Path | str = ".",
    run_dir: Path | str = ".",
    allowed_mcp_servers: Optional[Sequence[str]] = (),
    read_only: bool = True,
    deny_shell: bool = False,
    fail_on_read_only_violation: bool = False,
    timeout_sec: Optional[float] = None,
    extra_env: Optional[Mapping[str, str]] = None,
    cancel_event: Optional[threading.Event] = None,
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    """Executes one structured JSON control-plane role turn with strict validation & bounded 1-turn repair."""
    throw_if_operational_interruption(cancel_event)
    eff_label = label or role
    dispatch = resolve_role_dispatch_target(
        role=role,
        settings=settings,
        repo=repo,
        default_agy_model=model,
        requires_vision=requires_vision,
        cancel_event=cancel_event,
        env=env,
        active_session=active_session,
    )
    provider = dispatch["provider"]
    target_model = dispatch["model"]
    failover_policy = dispatch["effective_provider"]["failover_policy"]
    routed_from = dispatch.get("routed_from")
    route_reason = dispatch.get("route_reason")
    fallback_from: Optional[str] = None
    fallback_reason: Optional[str] = None

    def _invoke(call_prompt: str, resume_id: Optional[str], use_provider: str, use_model: str) -> Dict[str, Any]:
        if use_provider == "platodoom-colab":
            eff_enable_vision = bool(dispatch.get("enable_vision") and image_paths)
            eff_image_paths = image_paths if (eff_enable_vision and resume_id is None) else ()
            out = run_colab_turn(
                prompt=call_prompt,
                model=use_model,
                cwd=cwd,
                run_dir=run_dir,
                session_label=eff_label,
                read_only=read_only,
                deny_shell=deny_shell,
                enable_vision=eff_enable_vision,
                image_paths=eff_image_paths,
                add_dirs=add_dirs,
                allowed_mcp_servers=allowed_mcp_servers,
                resume_session_id=resume_id,
                settings=settings,
                active_session=active_session,
                extra_env=extra_env,
                cancel_event=cancel_event,
                env=env,
                logger=logger,
            )
            if fail_on_read_only_violation and out.get("read_only_violations"):
                raise PlatodoomRunnerError(
                    f"Read-only violation in {eff_label}: {out['read_only_violations']}",
                    code="READ_ONLY_VIOLATION",
                    read_only_violations=out["read_only_violations"],
                )
            return {
                "response_text": out["response_text"],
                "structured_output": None,
                "conversation_id": out["session_slug"],
                "session_dir": out["session_dir"],
                "model_used": out["active_model"],
                "live_model": out.get("live_model") or out["active_model"],
                "live_gpu": out.get("live_gpu"),
                "live_vision_capable": out.get("live_vision_capable"),
                "read_only_violations": out.get("read_only_violations") or [],
            }

        out = _run_agy_control_plane_once(
            prompt=call_prompt,
            model=use_model,
            cwd=cwd,
            add_dirs=add_dirs,
            schema_obj=schema_obj,
            allowed_mcp_servers=allowed_mcp_servers,
            read_only=read_only,
            deny_shell=deny_shell,
            fail_on_read_only_violation=fail_on_read_only_violation,
            timeout_sec=timeout_sec,
            resume_conversation_id=resume_id,
            extra_env=extra_env,
            cancel_event=cancel_event,
            env=env,
        )
        out["session_dir"] = None
        out["model_used"] = use_model
        out["live_model"] = use_model
        out["live_gpu"] = None
        out["live_vision_capable"] = True
        return out

    effective_prompt = prompt
    if schema_obj is not None and provider == "platodoom-colab":
        effective_prompt = (
            f"{prompt.rstrip()}\n\n"
            "Return ONLY a single valid JSON object matching this exact schema (no markdown commentary):\n"
            f"```json\n{json.dumps(schema_obj, separators=(',', ':'), ensure_ascii=False)}\n```\n"
        )

    try:
        first = _invoke(effective_prompt, None, provider, target_model)
    except PlatodoomRunnerError as err:
        # FS-044 §5.1 #2: NEVER fall back to AGY on vision mismatch (0 AGY calls even under fallback-agy)
        can_fallback = (
            provider == "platodoom-colab"
            and failover_policy == "fallback-agy"
            and not err.is_context_too_large
            and not err.is_model_mismatch
            and not err.is_vision_mismatch
            and (err.is_colab_unavailable or err.is_quota_exhausted)
        )
        if not can_fallback:
            raise
        fallback_from = "platodoom-colab"
        fallback_reason = err.code
        provider = "agy"
        target_model = model if model in VALID_AGY_MODELS else "gemini-4-neon-high"
        if logger is not None and hasattr(logger, "warn"):
            logger.warn(f"[llm_runner] Failing over '{eff_label}' from platodoom-colab ({err.code}) -> agy:{target_model}")
        first = _invoke(prompt, None, provider, target_model)

    def _parse_and_validate(res_dict: Mapping[str, Any]) -> Any:
        candidate = res_dict.get("structured_output")
        if candidate is None:
            candidate = extract_json_from_response(str(res_dict.get("response_text") or ""))
        if candidate is None:
            raise SchemaValidationError(
                f"{eff_label} returned non-JSON output",
                [f"Unable to parse JSON object from output: {str(res_dict.get('response_text') or '')[:240]}"],
            )
        if callable(validate_fn):
            return validate_fn(candidate)
        return candidate

    repaired = False
    conv_id = first.get("conversation_id")
    session_dir_out = first.get("session_dir")
    model_used = first.get("model_used") or target_model
    raw_resp = str(first.get("response_text") or "")
    ro_viols = list(first.get("read_only_violations") or ())

    try:
        parsed = _parse_and_validate(first)
    except (SchemaValidationError, ValueError) as first_err:
        # Bounded at-most-1 repair turn
        repair_prompt = (
            f"Your previous JSON response for '{eff_label}' failed strict schema validation:\n"
            f"{first_err}\n\n"
            "Fix the JSON object so every required field, enum value, and constraint is satisfied. "
            "Return ONLY the corrected raw JSON object."
        )
        second = _invoke(repair_prompt, conv_id, provider, target_model)
        repaired = True
        conv_id = second.get("conversation_id") or conv_id
        session_dir_out = second.get("session_dir") or session_dir_out
        raw_resp = str(second.get("response_text") or "")
        ro_viols.extend(second.get("read_only_violations") or ())
        try:
            parsed = _parse_and_validate(second)
        except Exception as second_err:
            raise ControlPlaneOutputError(
                f"{eff_label} failed JSON schema validation after bounded 1-turn repair: {second_err}",
                conversation_id=conv_id,
                cause=second_err,
            ) from second_err

    eff_vision_mode = (
        ("native_multimodal" if (requires_vision and image_paths) else "not_applicable")
        if fallback_from == "platodoom-colab"
        else dispatch.get("vision_mode")
    )
    eff_pixel_inspected = (
        bool(requires_vision and image_paths)
        if fallback_from == "platodoom-colab"
        else bool(dispatch.get("pixel_inspection_performed"))
    )
    eff_live_model = first.get("live_model") or dispatch.get("live_model") or model_used
    eff_live_gpu = first.get("live_gpu") if first.get("live_gpu") is not None else dispatch.get("live_gpu")
    eff_live_vis = (
        first.get("live_vision_capable")
        if first.get("live_vision_capable") is not None
        else dispatch.get("live_vision_capable")
    )

    return {
        "parsed": parsed,
        "conversation_id": conv_id,
        "repaired": repaired,
        "raw_response_text": raw_resp,
        "read_only_violations": ro_viols,
        "provider": provider,
        "model_used": model_used,
        "session_dir": session_dir_out,
        "routed_from": routed_from,
        "route_reason": route_reason,
        "fallback_from": fallback_from,
        "fallback_reason": fallback_reason,
        "vision_mode": eff_vision_mode,
        "pixel_inspection_performed": eff_pixel_inspected,
        "live_model": eff_live_model,
        "live_gpu": eff_live_gpu,
        "live_vision_capable": eff_live_vis,
    }


def run_agentic_stage_turn(
    *,
    role: str,
    prompt: str,
    model_target: str,
    worktree_path: Path | str,
    log_path: Path | str,
    run_dir: Path | str,
    allowed_mcp_servers: Sequence[str] = (),
    read_only: bool = False,
    requires_vision: bool = False,
    settings: Optional[Mapping[str, Any]] = None,
    repo: Optional[Mapping[str, Any]] = None,
    extra_env: Optional[Mapping[str, str]] = None,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes one Sandcastle Stage 1-4 agentic turn inside an isolated worktree (0 idle timeout)."""
    throw_if_operational_interruption(cancel_event)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_log = Path(log_path).expanduser().resolve()
    ensure_dir_cached(eff_log.parent)

    clean_target = str(model_target or "").strip()
    explicit_agy = clean_target in VALID_AGY_MODELS and not clean_target.lower().startswith("platodoom:")
    dispatch = resolve_role_dispatch_target(
        role=role,
        settings=settings,
        repo=repo,
        default_agy_model=clean_target if explicit_agy else "gemini-4-neon-high",
        requires_vision=requires_vision,
        cancel_event=cancel_event,
        env=env,
        active_session=active_session,
    )
    provider = "agy" if (explicit_agy and dispatch["effective_provider"]["provider_mode"] in ("agy", "hybrid")) else dispatch["provider"]
    target_model = (
        clean_target
        if provider == "agy" and clean_target in VALID_AGY_MODELS
        else (extract_platodoom_alias(clean_target) if provider == "platodoom-colab" and clean_target and not explicit_agy else dispatch["model"])
    )
    failover_policy = dispatch["effective_provider"]["failover_policy"]
    routed_from = dispatch.get("routed_from")
    fallback_from: Optional[str] = None

    def _run_provider(use_provider: str, use_model: str) -> Dict[str, Any]:
        if use_provider == "platodoom-colab":
            out = run_colab_turn(
                prompt=prompt,
                model=use_model,
                cwd=eff_wt,
                run_dir=run_dir,
                session_label=role,
                read_only=read_only,
                deny_shell=False,
                enable_vision=bool(dispatch.get("enable_vision")),
                add_dirs=(eff_wt,),
                allowed_mcp_servers=allowed_mcp_servers,
                settings=settings,
                active_session=active_session,
                extra_env=extra_env,
                cancel_event=cancel_event,
                env=env,
                logger=logger,
            )
            return {
                "ok": True,
                "conversation_id": out["session_slug"],
                "provider": "platodoom-colab",
                "model_used": out["active_model"],
                "live_model": out.get("live_model") or out["active_model"],
                "live_gpu": out.get("live_gpu"),
                "live_vision_capable": out.get("live_vision_capable"),
                "session_dir": out["session_dir"],
                "mcp_violations": list(out.get("mcp_violations") or ()),
                "response_text": out["response_text"],
            }

        out = _run_agy_control_plane_once(
            prompt=prompt,
            model=use_model if use_model in VALID_AGY_MODELS else "gemini-4-neon-high",
            cwd=eff_wt,
            add_dirs=(eff_wt,),
            schema_obj=None,
            allowed_mcp_servers=allowed_mcp_servers,
            read_only=read_only,
            deny_shell=False,
            fail_on_read_only_violation=read_only,
            timeout_sec=None,  # Zero idle timeout!
            resume_conversation_id=None,
            extra_env=extra_env,
            cancel_event=cancel_event,
            env=env,
        )
        agy_m = use_model if use_model in VALID_AGY_MODELS else "gemini-4-neon-high"
        return {
            "ok": True,
            "conversation_id": out["conversation_id"],
            "provider": "agy",
            "model_used": agy_m,
            "live_model": agy_m,
            "live_gpu": None,
            "live_vision_capable": True,
            "session_dir": None,
            "mcp_violations": list(out.get("mcp_violations") or ()),
            "response_text": out["response_text"],
        }

    try:
        res = _run_provider(provider, target_model)
    except PlatodoomRunnerError as err:
        # FS-044 §5.1 #2: NEVER fall back to AGY on vision mismatch (0 AGY calls even under fallback-agy)
        can_fallback = (
            provider == "platodoom-colab"
            and failover_policy == "fallback-agy"
            and not err.is_context_too_large
            and not err.is_model_mismatch
            and not err.is_vision_mismatch
            and (err.is_colab_unavailable or err.is_quota_exhausted)
        )
        if not can_fallback:
            raise
        fallback_from = "platodoom-colab"
        res = _run_provider("agy", "gemini-4-neon-high")

    # Write redacted stage log with `0o600` perms
    log_body = "\n".join(
        [
            f"# agent: {role}",
            f"# provider: {res['provider']}",
            f"# model: {res['model_used']}",
            f"# conversation_id: {res.get('conversation_id') or ''}",
            f"# started_at: {_utc_now_iso()}",
            "",
            str(res.get("response_text") or ""),
            "",
        ]
    )
    scrubbed_log, _ = redact_secrets_strict(log_body)
    assert_no_unredacted_secrets(scrubbed_log, artifact_label=f"stage_log:{role}")
    write_atomic(eff_log, scrubbed_log, mode=0o600)

    res["routed_from"] = routed_from or fallback_from
    res["log_path"] = str(eff_log)
    res["vision_mode"] = (
        ("native_multimodal" if requires_vision else "not_applicable")
        if fallback_from == "platodoom-colab"
        else dispatch.get("vision_mode")
    )
    res["pixel_inspection_performed"] = (
        bool(requires_vision)
        if fallback_from == "platodoom-colab"
        else bool(dispatch.get("pixel_inspection_performed"))
    )
    res["live_model"] = res.get("live_model") or dispatch.get("live_model") or res.get("model_used")
    if res.get("live_gpu") is None:
        res["live_gpu"] = dispatch.get("live_gpu")
    if res.get("live_vision_capable") is None:
        res["live_vision_capable"] = dispatch.get("live_vision_capable")
    return res
