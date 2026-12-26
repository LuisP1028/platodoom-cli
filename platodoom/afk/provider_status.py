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

import re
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
) -> bool:
    """Delegates vision capability checks to `platodoom.catalog.is_vision_capable_model`."""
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

        item = {
            "session_slug": session_slug,
            "model_alias": model_alias or "unknown",
            "gpu_tier": str(sess.get("gpu_tier") or sess.get("gpu") or "unknown"),
            "vision_capable": is_model_vision_capable(model_alias) if model_alias else False,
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
