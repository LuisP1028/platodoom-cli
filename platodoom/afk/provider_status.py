"""Live model-catalog validation, effective provider resolution, and zero-subprocess Colab status.

Enforces two critical FS-026 invariants:
1. Every configured PlatoDoom LLM target is validated against the live
   `platodoom.catalog.get_merged_model_catalog()` in memory (0 network I/O),
   failing fast on unknown aliases AND non-LLM image/diffusion models
   (`modality == "image"` or `model_type == "diffusion_image"`).
2. In pure `"agy"` mode, `collect_live_colab_status_summary()` short-circuits
   immediately returning `None` with strictly `0` calls to `platodoom.swarm` or
   `platodoom.leases` (`0 ms` Colab probing).
"""

from __future__ import annotations

import os
import re
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.afk.paths import (
    DEFAULT_FAILOVER_POLICY,
    DEFAULT_PLATODOOM_MODEL,
    DEFAULT_PROVIDER_MODE,
    VALID_AGY_MODELS,
    VALID_FAILOVER_POLICIES,
    VALID_PROVIDER_MODES,
)
from platodoom.catalog import get_merged_model_catalog, is_vision_capable_model
from platodoom.rsi.omp_runner import extract_live_endpoint_vision

_PLATODOOM_ALIAS_SYNTAX_RE = re.compile(r"^(?:platodoom:)?[A-Za-z0-9][A-Za-z0-9._:@/-]{0,127}$")
_MULTI_PROVIDER_FIELD_PREFIXES: Tuple[str, ...] = (
    "providers.rsi_scorer_model",
    "providers.rsi_improver_model",
    "providers.control_plane_models.",
)


def extract_platodoom_alias(raw: Any) -> str:
    """Strips an optional leading `platodoom:` prefix and trims surrounding whitespace."""
    if not isinstance(raw, str):
        return ""
    cleaned = raw.strip()
    if cleaned.lower().startswith("platodoom:"):
        return cleaned[len("platodoom:") :].strip()
    return cleaned


def is_valid_platodoom_alias_syntax(raw: Any) -> bool:
    """Validates non-empty syntax for `'active'` or a PlatoDoom model alias."""
    if not isinstance(raw, str):
        return False
    cleaned = raw.strip()
    if not cleaned:
        return False
    if cleaned.lower() == "active":
        return True
    return bool(_PLATODOOM_ALIAS_SYNTAX_RE.match(cleaned))


def is_valid_multi_provider_model_syntax(raw: Any) -> bool:
    """Validates a model selector that may be `'active'`, a verified AGY model ID, or a PlatoDoom alias."""
    if not isinstance(raw, str):
        return False
    cleaned = raw.strip()
    if not cleaned:
        return False
    if cleaned.lower() == "active":
        return True
    if cleaned in VALID_AGY_MODELS:
        return True
    return is_valid_platodoom_alias_syntax(cleaned)


def is_diffusion_or_non_llm_profile(profile: Mapping[str, Any]) -> bool:
    """Returns True when a catalog entry is an image/diffusion model rather than a chat/text/VLM LLM."""
    if not isinstance(profile, Mapping):
        return False
    modality = str(profile.get("modality") or "").strip().lower()
    model_type = str(profile.get("model_type") or "").strip().lower()
    return modality == "image" or model_type == "diffusion_image"


def _strip_quant_suffix(alias: str) -> str:
    if "@" in alias:
        return alias.split("@", 1)[0].strip()
    return alias.strip()


def validate_platodoom_targets_against_catalog(
    targets: Sequence[Tuple[Any, ...]],
    *,
    config: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Validates `(field_path, raw_alias)` (or 3-tuple with `allow_agy: bool`) against live catalog.

    Loads `get_merged_model_catalog(config)` at most once (zero network I/O). Rejects unknown
    aliases and non-LLM diffusion/image models fail-fast with descriptive error strings.
    """
    if not targets:
        return []

    catalog = get_merged_model_catalog(config=config)
    catalog_lower: Dict[str, Tuple[str, Dict[str, Any]]] = {
        k.lower(): (k, v) for k, v in catalog.items() if isinstance(v, Mapping)
    }

    errors: List[str] = []
    for entry in targets:
        if len(entry) >= 3:
            field_path, raw_val, allow_agy = str(entry[0]), entry[1], bool(entry[2])
        else:
            field_path, raw_val = str(entry[0]), entry[1]
            allow_agy = field_path.startswith(_MULTI_PROVIDER_FIELD_PREFIXES)

        if raw_val is None:
            continue
        raw_str = str(raw_val).strip()
        if not raw_str:
            errors.append(f"{field_path} must be a non-empty model alias")
            continue

        if raw_str.lower() == "active":
            continue

        explicit_platodoom = raw_str.lower().startswith("platodoom:")
        if allow_agy and not explicit_platodoom and raw_str in VALID_AGY_MODELS:
            continue

        alias = extract_platodoom_alias(raw_str)
        if alias.lower() == "active":
            continue

        base_alias = _strip_quant_suffix(alias)
        match = catalog_lower.get(alias.lower()) or catalog_lower.get(base_alias.lower())
        if match is None:
            sample_llms = sorted(
                k for k, prof in catalog.items() if not is_diffusion_or_non_llm_profile(prof)
            )[:6]
            errors.append(
                f"{field_path} ('{raw_str}') is not a known LLM alias in the live PlatoDoom model catalog "
                f"(valid examples: 'active', {', '.join(sample_llms)})"
            )
            continue

        canonical_alias, profile = match
        if is_diffusion_or_non_llm_profile(profile):
            errors.append(
                f"{field_path} ('{canonical_alias}') is a non-LLM image/diffusion model "
                f"(modality={profile.get('modality')!r}, model_type={profile.get('model_type')!r}) "
                "and cannot be used as an AFK factory LLM target"
            )

    return errors


def is_model_vision_capable(
    model_alias: str,
    *,
    config: Optional[Dict[str, Any]] = None,
    live_model_record: Optional[Mapping[str, Any]] = None,
    health: Optional[Mapping[str, Any]] = None,
    live_metadata: Optional[Any] = None,
) -> bool:
    """Checks vision capability prioritizing live endpoint metadata over static catalog assumptions.

    When any live metadata (`live_model_record`, `health`, or `live_metadata`) carries an
    authoritative boolean (`vision`, `warm_vision_enabled`, or `input_modalities`), that live
    server value ALWAYS overrides `platodoom.catalog.is_vision_capable_model`.
    """
    if live_model_record is not None or health is not None or live_metadata is not None:
        live_vis, _ = extract_live_endpoint_vision(
            live_model_record,
            health=health,
            session_meta=live_metadata,
        )
        if isinstance(live_vis, bool):
            return live_vis
    cleaned = extract_platodoom_alias(model_alias)
    if not cleaned or cleaned.lower() == "active":
        return False
    return bool(is_vision_capable_model(cleaned, config=config))


def resolve_effective_provider_config(
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves effective provider policy with precedence: `repo override > settings.providers > defaults`."""
    providers = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    global_mode = str(providers.get("default") or DEFAULT_PROVIDER_MODE).strip()
    if global_mode not in VALID_PROVIDER_MODES:
        global_mode = DEFAULT_PROVIDER_MODE

    global_model = str(providers.get("platodoom_model") or DEFAULT_PLATODOOM_MODEL).strip() or DEFAULT_PLATODOOM_MODEL
    failover = str(providers.get("failover_policy") or DEFAULT_FAILOVER_POLICY).strip()
    if failover not in VALID_FAILOVER_POLICIES:
        failover = DEFAULT_FAILOVER_POLICY

    allow_cold_boot = bool(providers.get("allow_cold_boot", True))
    colab_endpoint_url = (
        str(providers.get("colab_endpoint_url")).strip()
        if isinstance(providers.get("colab_endpoint_url"), str)
        and str(providers.get("colab_endpoint_url")).strip()
        else None
    )

    repo_mode_raw = repo.get("provider") if isinstance(repo, Mapping) else None
    repo_mode = str(repo_mode_raw).strip() if isinstance(repo_mode_raw, str) and repo_mode_raw.strip() else None
    if repo_mode in VALID_PROVIDER_MODES:
        effective_mode = repo_mode
        provider_source = f"repo:{repo.get('id', 'unknown')}"
    else:
        effective_mode = global_mode
        provider_source = "global"

    repo_model_raw = repo.get("platodoom_model") if isinstance(repo, Mapping) else None
    repo_model = (
        extract_platodoom_alias(repo_model_raw)
        if isinstance(repo_model_raw, str) and repo_model_raw.strip()
        else None
    )
    if repo_model:
        effective_model = "active" if repo_model.lower() == "active" else repo_model
        model_source = f"repo:{repo.get('id', 'unknown')}"
    else:
        effective_model = "active" if global_model.lower() == "active" else extract_platodoom_alias(global_model)
        model_source = "global"

    return {
        "provider_mode": effective_mode,
        "platodoom_model": effective_model,
        "failover_policy": failover,
        "allow_cold_boot": allow_cold_boot,
        "colab_endpoint_url": colab_endpoint_url,
        "provider_source": provider_source,
        "model_source": model_source,
    }


def is_pure_agy_configuration(
    settings: Optional[Mapping[str, Any]],
    repos: Sequence[Mapping[str, Any]] = (),
) -> bool:
    """Returns True iff global default is `'agy'` and no non-paused repo overrides to Colab/hybrid."""
    providers = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    global_mode = str(providers.get("default") or DEFAULT_PROVIDER_MODE).strip()
    if global_mode != "agy":
        return False
    for repo in repos or ():
        if not isinstance(repo, Mapping):
            continue
        if str(repo.get("mode") or "").strip() == "paused":
            continue
        repo_provider = repo.get("provider")
        if repo_provider is not None and str(repo_provider).strip() not in ("", "agy"):
            return False
    return True


def collect_live_colab_status_summary(
    settings: Optional[Mapping[str, Any]],
    repos: Sequence[Mapping[str, Any]] = (),
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Returns a fast in-process summary of warm PlatoDoom Colab sessions without spawning subprocesses.

    Strictly short-circuits and returns `None` (0 calls to `platodoom.swarm` or `platodoom.leases`)
    when the effective configuration is pure `"agy"`.
    """
    if is_pure_agy_configuration(settings, repos):
        return None

    from platodoom import leases as plato_leases

    leases_map = plato_leases.list_all_endpoint_leases(env=env)
    raw_sessions: List[Dict[str, Any]] = []
    try:
        from platodoom import swarm as plato_swarm

        try:
            raw_sessions = list(
                plato_swarm.list_active_sessions(probe_live=False, redact_secrets=True, env=env) or ()
            )
        except TypeError:
            raw_sessions = list(
                plato_swarm.list_active_sessions(probe_live=False, redact_secrets=True) or ()
            )
    except ImportError:
        # Bare stdlib environment without optional curation/pydantic deps: inspect session JSONs directly
        import json
        from platodoom.config import resolve_sessions_root_dir, resolve_user_platodoom_home

        eff_env_dict = dict(env) if env is not None else None
        sess_root = resolve_sessions_root_dir(env=eff_env_dict)
        if sess_root.is_dir():
            for ep_file in sorted(sess_root.glob("*/endpoint.json")):
                try:
                    rec = json.loads(ep_file.read_text(encoding="utf-8"))
                    if isinstance(rec, dict):
                        raw_sessions.append(rec)
                except Exception:
                    continue
        user_home = resolve_user_platodoom_home(env=eff_env_dict)
        active_ep_dir = user_home / "active_endpoints"
        if active_ep_dir.is_dir():
            for ep_file in sorted(active_ep_dir.glob("*.json")):
                try:
                    rec = json.loads(ep_file.read_text(encoding="utf-8"))
                    if isinstance(rec, dict):
                        raw_sessions.append(rec)
                except Exception:
                    continue

    _DEAD_STATUSES = frozenset(
        {"offline", "stale_daemon_dead", "error", "failed", "terminated", "provisioning", "recovering"}
    )
    _DEAD_LIVENESS = frozenset({"offline", "stale_daemon_dead", "manual_reboot_required"})

    # Deduplicate by normalized endpoint URL so 1 live GPU endpoint never counts multiple old chat slugs.
    by_endpoint: Dict[str, Tuple[Tuple[int, int, float], Dict[str, Any]]] = {}
    url_less_sessions: List[Dict[str, Any]] = []

    for sess in raw_sessions or ():
        if not isinstance(sess, Mapping):
            continue
        raw_url = str(sess.get("endpoint_url") or sess.get("url") or "").strip()
        endpoint_url = plato_leases.normalize_lease_endpoint_url(raw_url) if raw_url else ""
        lease_info = leases_map.get(endpoint_url) if endpoint_url else None
        if lease_info is None and raw_url:
            lease_info = leases_map.get(raw_url)

        model_alias = str(
            sess.get("model_alias") or sess.get("model") or sess.get("served_model_name") or ""
        ).strip()
        status_val = str(sess.get("status") or ("alive" if sess.get("alive") else "unknown")).strip().lower()
        liveness_val = str(sess.get("liveness_status") or "").strip().lower()

        if status_val in _DEAD_STATUSES or status_val.startswith("offline") or liveness_val in _DEAD_LIVENESS:
            continue
        if isinstance(lease_info, Mapping) and str(lease_info.get("status") or "active").strip().lower() == "offline":
            continue

        lease_active_count = 0
        if isinstance(lease_info, Mapping):
            lease_active_count = int(
                lease_info.get("active_lease_count")
                or len(lease_info.get("active_leases") or ())
                or 0
            )
        sess_lease_count = int(sess.get("active_lease_count") or 0)
        eff_lease_count = max(lease_active_count, sess_lease_count)

        is_alive = bool(sess.get("alive"))
        if not is_alive and endpoint_url:
            if status_val in ("alive", "running", "ready", "warm", "active"):
                is_alive = liveness_val != "unattended" or bool(sess.get("daemon_alive")) or eff_lease_count > 0
            elif status_val == "online":
                # Manual or daemon-backed Colab sessions persist status="Online"; verify live daemon or active lease
                # so stale historical chats reusing an old static tunnel URL are never counted as warm.
                is_alive = bool(sess.get("daemon_alive")) or eff_lease_count > 0
        if not is_alive:
            continue

        borrower_count = 0
        owner_slug = str(sess.get("owner_session_slug") or "").strip()
        if isinstance(lease_info, Mapping):
            borrower_count = int(lease_info.get("active_borrower_count") or len(lease_info.get("borrowers") or ()))
            owner_slug = str(lease_info.get("owner_session_slug") or owner_slug).strip()
        session_slug = str(sess.get("session_slug") or sess.get("slug") or "").strip()

        live_rec = sess.get("live_model_record") if isinstance(sess.get("live_model_record"), Mapping) else None
        live_health = sess.get("health") if isinstance(sess.get("health"), Mapping) else None
        live_vis, live_mods = extract_live_endpoint_vision(
            live_rec,
            health=live_health,
            session_meta=sess,
        )
        if isinstance(live_vis, bool):
            eff_vision = live_vis
            vision_source = "live"
        else:
            eff_vision = is_model_vision_capable(model_alias) if model_alias else False
            vision_source = "catalog"
        eff_mods = list(live_mods) if live_mods is not None else (["text", "image"] if eff_vision else ["text"])

        item = {
            "session_slug": session_slug,
            "model_alias": model_alias or "unknown",
            "gpu_tier": str(sess.get("gpu_tier") or sess.get("gpu") or "unknown"),
            "vision_capable": eff_vision,
            "input_modalities": eff_mods,
            "vision_source": vision_source,
            "endpoint_url": endpoint_url or None,
            "status": status_val,
            "gpu_role": str(sess.get("gpu_role") or "primary"),
            "active_borrower_count": borrower_count,
        }
        if not endpoint_url:
            url_less_sessions.append(item)
            continue

        is_owner = 1 if (owner_slug and session_slug and owner_slug == session_slug) else 0
        hb_epoch = float(sess.get("heartbeat_epoch") or sess.get("updated_at_epoch") or 0.0)
        rank = (is_owner, eff_lease_count, hb_epoch)
        prev = by_endpoint.get(endpoint_url)
        if prev is None or rank > prev[0]:
            by_endpoint[endpoint_url] = (rank, item)

    alive_sessions: List[Dict[str, Any]] = [entry[1] for entry in by_endpoint.values()] + url_less_sessions

    return {
        "active_session_count": len(alive_sessions),
        "alive_sessions": alive_sessions,
        "lease_count": len(leases_map),
        "warm_available": len(alive_sessions) > 0,
    }


def _extract_probe_gpu_tier(
    probe_res: Mapping[str, Any],
    fallback_gpu: Optional[str] = None,
) -> Optional[str]:
    health = probe_res.get("health") if isinstance(probe_res.get("health"), Mapping) else {}
    for key in ("gpu_tier", "gpu_type", "gpu", "hardware_tier", "accelerator"):
        val = health.get(key)
        if isinstance(val, str) and val.strip() and val.strip().lower() not in ("unknown", "auto"):
            return val.strip()
    if isinstance(fallback_gpu, str) and fallback_gpu.strip() and fallback_gpu.strip().lower() not in ("unknown", "auto"):
        return fallback_gpu.strip()
    return None


def _extract_probe_model_alias(
    probe_res: Mapping[str, Any],
    fallback_model: Optional[str] = None,
) -> Optional[str]:
    served = [str(m).strip() for m in (probe_res.get("served_models") or probe_res.get("models") or ()) if str(m).strip()]
    if served:
        return extract_platodoom_alias(served[0]) or served[0]
    health = probe_res.get("health") if isinstance(probe_res.get("health"), Mapping) else {}
    for key in ("active_model", "model_alias", "model", "served_model_name"):
        val = health.get(key)
        if isinstance(val, str) and val.strip() and val.strip().lower() not in ("unknown", "active"):
            return extract_platodoom_alias(val) or val.strip()
    if isinstance(fallback_model, str) and fallback_model.strip() and fallback_model.strip().lower() not in ("unknown", "active"):
        return extract_platodoom_alias(fallback_model) or fallback_model.strip()
    return None


def _extract_probe_live_vision(
    probe_res: Mapping[str, Any],
    *,
    preferred_model: Optional[str] = None,
    session_meta: Any = None,
) -> Tuple[Optional[bool], Optional[List[str]], Optional[Dict[str, Any]]]:
    """Extracts matched live model record, vision boolean, and input_modalities from a probe response."""
    details = probe_res.get("model_details") if isinstance(probe_res.get("model_details"), Mapping) else {}
    served = [str(m).strip() for m in (probe_res.get("served_models") or probe_res.get("models") or ()) if str(m).strip()]
    matched_rec: Optional[Dict[str, Any]] = None
    pref_clean = extract_platodoom_alias(preferred_model or "").lower()
    if pref_clean and pref_clean not in ("active", "selected"):
        for mid, rec in details.items():
            if not isinstance(rec, Mapping):
                continue
            if str(mid).strip().lower() == pref_clean or str(rec.get("root") or "").strip().lower() == pref_clean:
                matched_rec = dict(rec)
                break
    if matched_rec is None and served:
        rec0 = details.get(served[0])
        if isinstance(rec0, Mapping):
            matched_rec = dict(rec0)
    if matched_rec is None and details:
        first_rec = next((v for v in details.values() if isinstance(v, Mapping)), None)
        if first_rec is not None:
            matched_rec = dict(first_rec)

    health = probe_res.get("health") if isinstance(probe_res.get("health"), Mapping) else None
    vis, mods = extract_live_endpoint_vision(matched_rec, health=health, session_meta=session_meta)
    return vis, mods, matched_rec


def probe_warm_colab_recovery(
    settings: Optional[Mapping[str, Any]],
    repos: Sequence[Mapping[str, Any]] = (),
    *,
    active_session: Any = None,
    timeout_sec: float = 1.2,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Bounded (`<= 1.5 s`), strictly passive HTTP probe for a live warm Colab session.

    Guarantees:
    - Pure `"agy"` configuration short-circuits immediately (`0 ms`, `0` network/swarm/lease calls).
    - Zero cold boots, zero worktrees, zero run folders, `verify_inference=False`.
    """
    if is_pure_agy_configuration(settings, repos):
        return {
            "available": False,
            "skipped_pure_agy": True,
            "source": None,
            "endpoint_url": None,
            "model_alias": None,
            "gpu_tier": None,
            "vision": None,
            "input_modalities": None,
            "live_model_record": None,
            "elapsed_ms": 0.0,
        }

    t0 = time.perf_counter()
    budget_sec = min(max(float(timeout_sec), 0.2), 1.4)
    deadline = time.monotonic() + budget_sec
    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_prov = resolve_effective_provider_config(settings)

    def _remaining() -> float:
        return max(0.0, deadline - time.monotonic())

    from curation.api_client import normalize_colab_endpoint_url, probe_colab_qwen_endpoint

    # (A) Active interactive PlatoSession
    if active_session is not None:
        sess_url = normalize_colab_endpoint_url(str(getattr(active_session, "endpoint_url", None) or ""))
        rem = _remaining()
        if sess_url and rem >= 0.15:
            bearer = getattr(active_session, "bearer_token", None)
            try:
                probe = probe_colab_qwen_endpoint(
                    sess_url,
                    api_key=bearer,
                    bearer_token=bearer,
                    timeout_sec=min(0.6, rem),
                    verify_inference=False,
                    fetch_health=True,
                )
            except Exception:
                probe = {"ok": False}
            if probe.get("ok"):
                m_alias = _extract_probe_model_alias(
                    probe, getattr(active_session, "active_model", None)
                )
                live_vis, live_mods, live_rec = _extract_probe_live_vision(
                    probe, preferred_model=m_alias, session_meta=active_session
                )
                return {
                    "available": True,
                    "skipped_pure_agy": False,
                    "source": "active_session",
                    "endpoint_url": sess_url,
                    "model_alias": m_alias,
                    "gpu_tier": _extract_probe_gpu_tier(
                        probe, getattr(active_session, "gpu_tier", None)
                    ),
                    "vision": live_vis,
                    "input_modalities": live_mods,
                    "live_model_record": live_rec,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

    # (B) Explicitly configured Colab endpoint URL (settings.providers.colab_endpoint_url or env)
    cfg_url_raw = (
        eff_prov.get("colab_endpoint_url")
        or eff_env.get("PLATODOOM_AFK_COLAB_ENDPOINT_URL")
        or ""
    )
    cfg_url = normalize_colab_endpoint_url(str(cfg_url_raw))
    rem = _remaining()
    if cfg_url and rem >= 0.15:
        bearer = str(
            eff_env.get("PLATODOOM_AFK_COLAB_API_KEY")
            or eff_env.get("PLATODOOM_COLAB_API_KEY")
            or ""
        ).strip() or None
        try:
            probe = probe_colab_qwen_endpoint(
                cfg_url,
                api_key=bearer,
                bearer_token=bearer,
                timeout_sec=min(0.6, rem),
                verify_inference=False,
                fetch_health=True,
            )
        except Exception:
            probe = {"ok": False}
        if probe.get("ok"):
            m_alias = _extract_probe_model_alias(probe, eff_prov.get("platodoom_model"))
            live_vis, live_mods, live_rec = _extract_probe_live_vision(
                probe, preferred_model=m_alias
            )
            return {
                "available": True,
                "skipped_pure_agy": False,
                "source": "configured_endpoint",
                "endpoint_url": cfg_url,
                "model_alias": m_alias,
                "gpu_tier": _extract_probe_gpu_tier(probe, None),
                "vision": live_vis,
                "input_modalities": live_mods,
                "live_model_record": live_rec,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

    # (C) Local cross-registry warm endpoint discovery (strictly passive HTTP probes, no cold boot)
    rem = _remaining()
    if rem >= 0.15:
        try:
            from scripts.provision_colab_serving import discover_warm_colab_endpoints

            warm_res = discover_warm_colab_endpoints(
                target_model=eff_prov["platodoom_model"],
                allow_leased_switch=False,
                probe_timeout_sec=min(0.65, rem),
                env=eff_env,
            )
            cand = warm_res.get("candidate") if isinstance(warm_res, Mapping) else None
            if (
                isinstance(warm_res, Mapping)
                and warm_res.get("match_type") == "exact_model_loaded"
                and isinstance(cand, Mapping)
                and cand.get("endpoint_url")
            ):
                res_models = list(cand.get("resident_models") or ())
                cand_model = str(
                    cand.get("active_model")
                    or (res_models[0] if res_models else "")
                    or eff_prov.get("platodoom_model")
                    or ""
                ).strip()
                cand_gpu = str(cand.get("gpu_tier") or cand.get("gpu_type") or "").strip() or None
                if cand_gpu and cand_gpu.lower() in ("unknown", "auto"):
                    cand_gpu = None
                cand_rec = (
                    dict(cand["live_model_record"])
                    if isinstance(cand.get("live_model_record"), Mapping)
                    else None
                )
                cand_health = cand.get("health") if isinstance(cand.get("health"), Mapping) else None
                live_vis, live_mods = extract_live_endpoint_vision(
                    cand_rec,
                    health=cand_health,
                    session_meta=cand,
                )
                return {
                    "available": True,
                    "skipped_pure_agy": False,
                    "source": "warm_registry",
                    "endpoint_url": normalize_colab_endpoint_url(str(cand["endpoint_url"])),
                    "model_alias": extract_platodoom_alias(cand_model) or cand_model or None,
                    "gpu_tier": cand_gpu,
                    "vision": live_vis,
                    "input_modalities": live_mods,
                    "live_model_record": cand_rec,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
        except Exception:
            pass

    return {
        "available": False,
        "skipped_pure_agy": False,
        "source": None,
        "endpoint_url": None,
        "model_alias": None,
        "gpu_tier": None,
        "vision": None,
        "input_modalities": None,
        "live_model_record": None,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def is_repo_blocked_by_provider_outage(
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
    *,
    rsi_paths: Any = None,
    now_epoch: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Evaluates strictly provider-scoped outage/cooldown/circuit-breaker gating for a repo (or global settings)."""
    from platodoom.rsi.config import resolve_rsi_paths
    from platodoom.rsi.state import is_provider_in_cooldown

    eff = resolve_effective_provider_config(settings, repo)
    mode = eff["provider_mode"]
    failover = eff["failover_policy"]
    eff_rsi = rsi_paths if rsi_paths is not None else resolve_rsi_paths(env=env)

    def _pack(provider_key: str, cd: Mapping[str, Any], blocked: bool) -> Dict[str, Any]:
        return {
            "blocked": bool(blocked),
            "provider": provider_key,
            "in_cooldown": bool(cd.get("in_cooldown")),
            "circuit_breaker_tripped": bool(cd.get("circuit_breaker_tripped")),
            "outage_active": bool(cd.get("outage_active")),
            "reason_code": cd.get("reason_code") or cd.get("reason"),
            "reason_detail": cd.get("reason_detail"),
            "next_retry_at": cd.get("next_retry_at") or cd.get("reset_at_iso"),
            "wait_sec": float(cd.get("wait_sec") or 0.0),
            "cooldown": dict(cd),
        }

    if mode == "platodoom-colab":
        colab_cd = is_provider_in_cooldown("platodoom-colab", now_epoch=now_epoch, paths=eff_rsi)
        if failover == "fallback-agy":
            if colab_cd["blocked"]:
                agy_cd = is_provider_in_cooldown("agy-gemini", now_epoch=now_epoch, paths=eff_rsi)
                if agy_cd["blocked"]:
                    return _pack("platodoom-colab", colab_cd, True)
            return _pack("platodoom-colab", colab_cd, False)
        return _pack("platodoom-colab", colab_cd, bool(colab_cd["blocked"]))

    # "hybrid" or "agy": NEVER blocked by `platodoom-colab`; only gated by `agy-gemini` cooldown
    agy_cd = is_provider_in_cooldown("agy-gemini", now_epoch=now_epoch, paths=eff_rsi)
    return _pack("agy-gemini", agy_cd, bool(agy_cd["blocked"]))


def list_waiting_repos_for_provider(
    settings: Optional[Mapping[str, Any]],
    repos: Sequence[Mapping[str, Any]],
    provider_key: str = "platodoom-colab",
    *,
    include_repo_id: Optional[str] = None,
) -> List[str]:
    """Returns sorted unique IDs of non-paused enrolled repos waiting on `provider_key`."""
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"
    waiting: set[str] = set()
    for repo in repos or ():
        if not isinstance(repo, Mapping):
            continue
        rid = str(repo.get("id") or "").strip()
        if not rid or str(repo.get("mode") or "").strip() == "paused":
            continue
        eff = resolve_effective_provider_config(settings, repo)
        mode = eff["provider_mode"]
        if pk == "platodoom-colab":
            if mode == "platodoom-colab" and eff["failover_policy"] != "fallback-agy":
                waiting.add(rid)
        elif pk == "agy-gemini":
            if mode in ("agy", "hybrid"):
                waiting.add(rid)
    if include_repo_id and str(include_repo_id).strip():
        waiting.add(str(include_repo_id).strip())
    return sorted(waiting)
