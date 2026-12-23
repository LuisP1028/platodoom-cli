"""Strict fail-fast schema validation and locked atomic upserts for `settings.json` & `repos.json`.

Enforces all FS-026 Part 1 invariants:
- Zero dead legacy keys (`secondary`, `optional_colab_enabled`, `hf_default_model` removed).
- Default provider is `"platodoom-colab"`, default `platodoom_model` is `"active"`,
  default `failover_policy` is `"queue"`.
- `tunnel.zone_domain` defaults to `None` (zero personal domain hardcoding).
- `repos[i].github_slug` is optional (`None` allowed for local-only enrolled repos).
- `repos[i].max_pipeline_iterations` is strictly forbidden (global-only under `satisfaction_loop`).
- Every PlatoDoom model target is validated against `platodoom.catalog.get_merged_model_catalog()`,
  rejecting unknown aliases and non-LLM image/diffusion models fail-fast before writing disk.
"""

from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Set, Tuple
from urllib.parse import urlparse

from platodoom.afk.paths import (
    AFK_DEFAULT_MAX_PIPELINE_ITERATIONS,
    AFK_MAX_AGENTS_LIMIT,
    AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND,
    DEFAULT_FAILOVER_POLICY,
    DEFAULT_PLATODOOM_MODEL,
    DEFAULT_PROVIDER_MODE,
    VALID_FAILOVER_POLICIES,
    VALID_PROVIDER_MODES,
    AfkPaths,
    ensure_afk_layout,
    resolve_afk_paths,
)
from platodoom.afk.provider_status import (
    extract_platodoom_alias,
    is_valid_multi_provider_model_syntax,
    is_valid_platodoom_alias_syntax,
    validate_platodoom_targets_against_catalog,
)
from platodoom.afk.state import with_cross_process_lock
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json

KEBAB_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
GITHUB_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CHORE_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
TELEGRAM_CHAT_ID_RE = re.compile(r"^-?\d+$")
TELEGRAM_USER_ID_RE = re.compile(r"^\d+$")

VALID_MODES: FrozenSet[str] = frozenset({"active", "maintenance", "paused"})
VALID_INTERFACES: FrozenSet[str] = frozenset({"gui", "cli"})
VALID_CHORE_EVENTS: FrozenSet[str] = frozenset({"on_pr_merged", "on_push", "on_deploy_failed"})
VALID_CHORE_MODES: FrozenSet[str] = frozenset({"propose_only", "execute"})
VALID_WEEKDAYS: FrozenSet[str] = frozenset({"sun", "mon", "tue", "wed", "thu", "fri", "sat"})

REPOS_ROOT_KEYS: FrozenSet[str] = frozenset({"version", "repos"})
REPO_ITEM_KEYS: FrozenSet[str] = frozenset(
    {
        "id",
        "local_path",
        "github_slug",
        "mode",
        "default_branch",
        "afk_branch",
        "interface_type",
        "runtime",
        "goals_path",
        "manual_queue_path",
        "specs_dir",
        "quality_path",
        "max_polish_rounds",
        "max_agents",
        "suggestions_enabled",
        "chores",
        "provider",
        "platodoom_model",
    }
)
REPO_RUNTIME_KEYS: FrozenSet[str] = frozenset(
    {
        "start_command",
        "readiness_url",
        "readiness_timeout_seconds",
        "port",
        "supports_ephemeral_port",
        "ephemeral_port_env",
        "live_urls",
        "test_command",
        "verify_commands",
        "server_log_paths",
        "bootstrap",
    }
)
CHORE_KEYS: FrozenSet[str] = frozenset({"id", "instruction", "enabled", "trigger", "mode"})
CHORE_TRIGGER_EVENT_KEYS: FrozenSet[str] = frozenset({"type", "event"})
CHORE_TRIGGER_SCHEDULE_KEYS: FrozenSet[str] = frozenset({"type", "days", "time"})

SETTINGS_ROOT_KEYS: FrozenSet[str] = frozenset(
    {
        "version",
        "scheduling",
        "limits",
        "retention",
        "rsi",
        "providers",
        "github",
        "telegram",
        "satisfaction_loop",
        "tunnel",
        "projects",
        "suggestions",
    }
)
SCHEDULING_KEYS: FrozenSet[str] = frozenset(
    {
        "max_concurrent_heavy_jobs",
        "max_concurrent_stage_agents",
        "poll_interval_seconds",
        "live_url_probe_interval_seconds",
        "exploratory_qa_cadence_hours",
        "exploratory_qa_require_new_commit",
    }
)
LIMITS_KEYS: FrozenSet[str] = frozenset(
    {
        "agy_quota_reserve_percent",
        "max_attempts_per_task",
        "max_runs_per_repo_per_window",
        "window_hours",
        "max_log_delta_bytes",
    }
)
RETENTION_KEYS: FrozenSet[str] = frozenset(
    {
        "min_free_disk_gib",
        "video_retention_days",
        "max_video_dir_gib",
        "cleanup_artifacts_on_pr_merge",
    }
)
RSI_KEYS: FrozenSet[str] = frozenset(
    {
        "failed_run_threshold",
        "max_failure_age_days",
        "trigger_on_human_pr_feedback",
        "trigger_on_failed_or_blocked_turn",
        "post_turn_score_concurrency",
        "improve_dry_run",
    }
)
PROVIDERS_KEYS: FrozenSet[str] = frozenset(
    {
        "default",
        "platodoom_model",
        "failover_policy",
        "allow_cold_boot",
        "colab_endpoint_url",
        "rsi_scorer_model",
        "rsi_improver_model",
        "control_plane_models",
    }
)
CONTROL_PLANE_MODEL_KEYS: FrozenSet[str] = frozenset(
    {
        "triage",
        "spec",
        "spec_reviewer",
        "orchestrator",
        "exploratory_qa",
        "holdout_planner",
        "probe_binder",
        "judge",
        "pairwise_judge",
    }
)
DEFAULT_CONTROL_PLANE_MODELS: Dict[str, str] = {
    "triage": "active",
    "spec": "active",
    "spec_reviewer": "active",
    "orchestrator": "active",
    "exploratory_qa": "active",
    "holdout_planner": "active",
    "probe_binder": "active",
    "judge": "active",
    "pairwise_judge": "active",
}
SATISFACTION_LOOP_KEYS: FrozenSet[str] = frozenset(
    {
        "max_polish_rounds",
        "max_pipeline_iterations",
        "max_agents",
        "stage_b_timeout_seconds",
        "judge_timeout_seconds",
        "pairwise_timeout_seconds",
        "notify_telegram_on_ship",
    }
)
GITHUB_KEYS: FrozenSet[str] = frozenset(
    {"afk_pr_label", "proposal_label", "approval_label", "blocked_label"}
)
TELEGRAM_KEYS: FrozenSet[str] = frozenset(
    {"enabled", "chat_id", "allowed_user_ids", "poll_timeout_seconds", "max_message_chars"}
)
TUNNEL_KEYS: FrozenSet[str] = frozenset(
    {"tunnel_name", "tunnel_id", "webhook_hostname", "webhook_path", "local_port", "zone_domain"}
)
PROJECTS_KEYS: FrozenSet[str] = frozenset({"default_projects_dir", "default_interface_type"})
SUGGESTIONS_KEYS: FrozenSet[str] = frozenset({"max_per_change_batch"})


class SchemaValidationError(ValueError):
    """Fail-fast validation error listing all offending config fields."""

    def __init__(
        self,
        message: str,
        errors: Sequence[str] = (),
        source_path: Optional[Path | str] = None,
    ) -> None:
        self.errors: List[str] = [str(e) for e in errors]
        self.source_path: Optional[str] = str(source_path) if source_path is not None else None
        prefix = f"{message} ({self.source_path})" if self.source_path else message
        full_msg = f"{prefix}:\n- " + "\n- ".join(self.errors) if self.errors else prefix
        super().__init__(full_msg)


class ControlPlaneModelsDict(dict):
    """JSON-serializable dict storing `control_plane_models` plus `.explicit_roles` metadata."""

    def __init__(
        self,
        initial: Optional[Mapping[str, str]] = None,
        *,
        explicit_roles: Sequence[str] = (),
    ) -> None:
        super().__init__(initial or {})
        self.explicit_roles: FrozenSet[str] = frozenset(str(r) for r in explicit_roles)

    def copy(self) -> "ControlPlaneModelsDict":
        return ControlPlaneModelsDict(dict(self), explicit_roles=self.explicit_roles)

    def __deepcopy__(self, memo: Dict[int, Any]) -> "ControlPlaneModelsDict":
        return ControlPlaneModelsDict(
            copy.deepcopy(dict(self), memo),
            explicit_roles=self.explicit_roles,
        )


def _is_plain_dict(val: Any) -> bool:
    return isinstance(val, dict)


def _is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _is_non_empty_str(val: Any) -> bool:
    return isinstance(val, str) and len(val.strip()) > 0


def _is_str_list(val: Any) -> bool:
    return isinstance(val, list) and all(_is_non_empty_str(x) for x in val)


def _is_valid_http_url(raw: Any) -> bool:
    if not _is_non_empty_str(raw):
        return False
    try:
        parsed = urlparse(str(raw).strip())
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except ValueError:
        return False


def _is_safe_rel_path(raw: str) -> Optional[str]:
    stripped = str(raw or "").strip()
    if not stripped or os.path.isabs(stripped) or stripped.startswith("/"):
        return None
    cleaned = stripped.replace("\\", "/").strip("/")
    if not cleaned:
        return None
    parts = cleaned.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    return cleaned


def _check_unknown_keys(
    obj: Mapping[str, Any],
    allowed: FrozenSet[str],
    prefix: str,
    errors: List[str],
    *,
    forbid_repo_max_pipeline_iterations: bool = False,
) -> None:
    for key in obj.keys():
        if key not in allowed:
            if forbid_repo_max_pipeline_iterations and key == "max_pipeline_iterations":
                errors.append(
                    f"'{prefix}.max_pipeline_iterations' is strictly forbidden in repos.json; "
                    "configure global 'settings.satisfaction_loop.max_pipeline_iterations' (1..3) instead"
                )
            else:
                full = f"{prefix}.{key}" if prefix else str(key)
                errors.append(f"Unknown key '{full}'")


def default_settings_dict(paths: Optional[AfkPaths] = None) -> Dict[str, Any]:
    resolved = paths or resolve_afk_paths()
    return {
        "version": 1,
        "scheduling": {
            "max_concurrent_heavy_jobs": 1,
            "max_concurrent_stage_agents": 3,
            "poll_interval_seconds": None,
            "live_url_probe_interval_seconds": 900,
            "exploratory_qa_cadence_hours": 24,
            "exploratory_qa_require_new_commit": True,
        },
        "limits": {
            "agy_quota_reserve_percent": 15,
            "max_attempts_per_task": None,
            "max_runs_per_repo_per_window": None,
            "window_hours": None,
            "max_log_delta_bytes": 2_097_152,
        },
        "retention": {
            "min_free_disk_gib": 10,
            "video_retention_days": 7,
            "max_video_dir_gib": 4,
            "cleanup_artifacts_on_pr_merge": True,
        },
        "rsi": {
            "failed_run_threshold": 3,
            "max_failure_age_days": 7,
            "trigger_on_human_pr_feedback": True,
            "trigger_on_failed_or_blocked_turn": True,
            "post_turn_score_concurrency": 2,
            "improve_dry_run": False,
        },
        "providers": {
            "default": DEFAULT_PROVIDER_MODE,
            "platodoom_model": DEFAULT_PLATODOOM_MODEL,
            "failover_policy": DEFAULT_FAILOVER_POLICY,
            "allow_cold_boot": True,
            "colab_endpoint_url": None,
            "rsi_scorer_model": None,
            "rsi_improver_model": None,
            "control_plane_models": ControlPlaneModelsDict(
                DEFAULT_CONTROL_PLANE_MODELS,
                explicit_roles=(),
            ),
        },
        "github": {
            "afk_pr_label": "afk-managed",
            "proposal_label": "agent-proposal",
            "approval_label": "afk-approved",
            "blocked_label": "blocked-needs-human",
        },
        "telegram": {
            "enabled": False,
            "chat_id": None,
            "allowed_user_ids": [],
            "poll_timeout_seconds": 25,
            "max_message_chars": 1500,
        },
        "satisfaction_loop": {
            "max_polish_rounds": 3,
            "max_pipeline_iterations": AFK_DEFAULT_MAX_PIPELINE_ITERATIONS,
            "max_agents": None,
            "stage_b_timeout_seconds": 180,
            "judge_timeout_seconds": 240,
            "pairwise_timeout_seconds": 90,
            "notify_telegram_on_ship": True,
        },
        "tunnel": {
            "tunnel_name": None,
            "tunnel_id": None,
            "webhook_hostname": None,
            "webhook_path": "/webhooks/github",
            "local_port": 18790,
            "zone_domain": None,
        },
        "projects": {
            "default_projects_dir": str(resolved.default_projects_dir),
            "default_interface_type": "gui",
        },
        "suggestions": {
            "max_per_change_batch": 3,
        },
    }


def default_repos_dict() -> Dict[str, Any]:
    return {"version": 1, "repos": []}


def validate_settings_object(
    raw: Any,
    file_path: Optional[Path | str] = None,
    *,
    validate_catalog: bool = True,
    config: Optional[Dict[str, Any]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Validates and normalizes an `AfkSettings` dict in memory. Fails fast with `SchemaValidationError`."""
    resolved = paths or resolve_afk_paths()
    src_path = file_path if file_path is not None else resolved.settings_path
    if not _is_plain_dict(raw):
        raise SchemaValidationError("settings.json root must be a JSON object", [], src_path)

    errors: List[str] = []
    warnings: List[str] = []
    catalog_targets: List[Tuple[str, str, bool]] = []

    _check_unknown_keys(raw, SETTINGS_ROOT_KEYS, "", errors)
    if raw.get("version") != 1:
        errors.append(f"version must be 1 (got {raw.get('version')!r})")

    defaults = default_settings_dict(resolved)

    # scheduling
    sched = raw.get("scheduling")
    norm_sched = dict(defaults["scheduling"])
    if sched is not None:
        if not _is_plain_dict(sched):
            errors.append("scheduling must be an object")
        else:
            _check_unknown_keys(sched, SCHEDULING_KEYS, "scheduling", errors)
            if "max_concurrent_heavy_jobs" in sched:
                val = sched["max_concurrent_heavy_jobs"]
                if not _is_int(val) or val < 1:
                    errors.append("scheduling.max_concurrent_heavy_jobs must be an integer >= 1")
                else:
                    norm_sched["max_concurrent_heavy_jobs"] = val
            if "max_concurrent_stage_agents" in sched:
                val = sched["max_concurrent_stage_agents"]
                if not _is_int(val) or val < 1:
                    errors.append("scheduling.max_concurrent_stage_agents must be an integer >= 1")
                else:
                    norm_sched["max_concurrent_stage_agents"] = val
            if "poll_interval_seconds" in sched:
                val = sched["poll_interval_seconds"]
                if val is not None and (not _is_num(val) or val <= 0):
                    errors.append("scheduling.poll_interval_seconds must be a number > 0 or null")
                else:
                    norm_sched["poll_interval_seconds"] = float(val) if val is not None else None
            if "live_url_probe_interval_seconds" in sched:
                val = sched["live_url_probe_interval_seconds"]
                if not _is_num(val) or val <= 0:
                    errors.append("scheduling.live_url_probe_interval_seconds must be a number > 0")
                else:
                    norm_sched["live_url_probe_interval_seconds"] = val
            if "exploratory_qa_cadence_hours" in sched:
                val = sched["exploratory_qa_cadence_hours"]
                if not _is_num(val) or val <= 0:
                    errors.append("scheduling.exploratory_qa_cadence_hours must be a number > 0")
                else:
                    norm_sched["exploratory_qa_cadence_hours"] = val
            if "exploratory_qa_require_new_commit" in sched:
                val = sched["exploratory_qa_require_new_commit"]
                if not isinstance(val, bool):
                    errors.append("scheduling.exploratory_qa_require_new_commit must be a boolean")
                else:
                    norm_sched["exploratory_qa_require_new_commit"] = val

    # limits
    limits = raw.get("limits")
    norm_limits = dict(defaults["limits"])
    if limits is not None:
        if not _is_plain_dict(limits):
            errors.append("limits must be an object")
        else:
            _check_unknown_keys(limits, LIMITS_KEYS, "limits", errors)
            if "agy_quota_reserve_percent" in limits:
                val = limits["agy_quota_reserve_percent"]
                if not _is_num(val) or val < 0 or val >= 100:
                    errors.append("limits.agy_quota_reserve_percent must be a number in [0, 100)")
                else:
                    norm_limits["agy_quota_reserve_percent"] = val
            if "max_attempts_per_task" in limits:
                val = limits["max_attempts_per_task"]
                if val is not None and (not _is_int(val) or val < 1):
                    errors.append("limits.max_attempts_per_task must be an integer >= 1 or null")
                else:
                    norm_limits["max_attempts_per_task"] = val
            if "max_runs_per_repo_per_window" in limits:
                val = limits["max_runs_per_repo_per_window"]
                if val is not None and (not _is_int(val) or val < 1):
                    errors.append("limits.max_runs_per_repo_per_window must be an integer >= 1 or null")
                else:
                    norm_limits["max_runs_per_repo_per_window"] = val
            if "window_hours" in limits:
                val = limits["window_hours"]
                if val is not None and (not _is_num(val) or val <= 0):
                    errors.append("limits.window_hours must be a number > 0 or null")
                else:
                    norm_limits["window_hours"] = val
            if (
                norm_limits["max_runs_per_repo_per_window"] is not None
                and norm_limits["window_hours"] is None
            ):
                errors.append(
                    "limits.window_hours must be > 0 when limits.max_runs_per_repo_per_window is set"
                )
            if "max_log_delta_bytes" in limits:
                val = limits["max_log_delta_bytes"]
                if not _is_int(val) or val < 65_536:
                    errors.append("limits.max_log_delta_bytes must be an integer >= 65536")
                else:
                    norm_limits["max_log_delta_bytes"] = val

    # retention
    retention = raw.get("retention")
    norm_ret = dict(defaults["retention"])
    if retention is not None:
        if not _is_plain_dict(retention):
            errors.append("retention must be an object")
        else:
            _check_unknown_keys(retention, RETENTION_KEYS, "retention", errors)
            if "min_free_disk_gib" in retention:
                val = retention["min_free_disk_gib"]
                if not _is_num(val) or val <= 0:
                    errors.append("retention.min_free_disk_gib must be a number > 0")
                else:
                    norm_ret["min_free_disk_gib"] = val
            if "video_retention_days" in retention:
                val = retention["video_retention_days"]
                if not _is_num(val) or val < 0:
                    errors.append("retention.video_retention_days must be a number >= 0")
                else:
                    norm_ret["video_retention_days"] = val
            if "max_video_dir_gib" in retention:
                val = retention["max_video_dir_gib"]
                if not _is_num(val) or val <= 0:
                    errors.append("retention.max_video_dir_gib must be a number > 0")
                else:
                    norm_ret["max_video_dir_gib"] = val
            if "cleanup_artifacts_on_pr_merge" in retention:
                val = retention["cleanup_artifacts_on_pr_merge"]
                if not isinstance(val, bool):
                    errors.append("retention.cleanup_artifacts_on_pr_merge must be a boolean")
                else:
                    norm_ret["cleanup_artifacts_on_pr_merge"] = val

    # rsi
    rsi = raw.get("rsi")
    norm_rsi = dict(defaults["rsi"])
    if rsi is not None:
        if not _is_plain_dict(rsi):
            errors.append("rsi must be an object")
        else:
            _check_unknown_keys(rsi, RSI_KEYS, "rsi", errors)
            if "failed_run_threshold" in rsi and rsi["failed_run_threshold"] is not None:
                val = rsi["failed_run_threshold"]
                if not _is_int(val) or val < 1:
                    errors.append("rsi.failed_run_threshold must be an integer >= 1")
                else:
                    norm_rsi["failed_run_threshold"] = val
            if "max_failure_age_days" in rsi and rsi["max_failure_age_days"] is not None:
                val = rsi["max_failure_age_days"]
                if not _is_num(val) or val <= 0:
                    errors.append("rsi.max_failure_age_days must be a number > 0")
                else:
                    norm_rsi["max_failure_age_days"] = val
            if "trigger_on_human_pr_feedback" in rsi:
                val = rsi["trigger_on_human_pr_feedback"]
                if not isinstance(val, bool):
                    errors.append("rsi.trigger_on_human_pr_feedback must be a boolean")
                else:
                    norm_rsi["trigger_on_human_pr_feedback"] = val
            if "trigger_on_failed_or_blocked_turn" in rsi:
                val = rsi["trigger_on_failed_or_blocked_turn"]
                if not isinstance(val, bool):
                    errors.append("rsi.trigger_on_failed_or_blocked_turn must be a boolean")
                else:
                    norm_rsi["trigger_on_failed_or_blocked_turn"] = val
            if "post_turn_score_concurrency" in rsi:
                val = rsi["post_turn_score_concurrency"]
                if not _is_int(val) or val < 1:
                    errors.append("rsi.post_turn_score_concurrency must be an integer >= 1")
                else:
                    norm_rsi["post_turn_score_concurrency"] = val
            if "improve_dry_run" in rsi:
                val = rsi["improve_dry_run"]
                if not isinstance(val, bool):
                    errors.append("rsi.improve_dry_run must be a boolean")
                else:
                    norm_rsi["improve_dry_run"] = val

    # providers (strictly zero dead keys!)
    providers = raw.get("providers")
    norm_providers: Dict[str, Any] = copy.deepcopy(defaults["providers"])
    if providers is not None:
        if not _is_plain_dict(providers):
            errors.append("providers must be an object")
        else:
            _check_unknown_keys(providers, PROVIDERS_KEYS, "providers", errors)
            if "default" in providers:
                val = providers["default"]
                if not isinstance(val, str) or val.strip() not in VALID_PROVIDER_MODES:
                    errors.append(
                        f"providers.default must be one of {sorted(VALID_PROVIDER_MODES)} (got {val!r})"
                    )
                else:
                    norm_providers["default"] = val.strip()
            if "platodoom_model" in providers and providers["platodoom_model"] is not None:
                val = providers["platodoom_model"]
                if not is_valid_platodoom_alias_syntax(val):
                    errors.append(
                        f"providers.platodoom_model ({val!r}) must be 'active' or a valid PlatoDoom LLM alias"
                    )
                else:
                    alias = extract_platodoom_alias(val)
                    norm_alias = "active" if alias.lower() == "active" else alias
                    norm_providers["platodoom_model"] = norm_alias
                    catalog_targets.append(("providers.platodoom_model", norm_alias, False))
            if "failover_policy" in providers and providers["failover_policy"] is not None:
                val = providers["failover_policy"]
                if not isinstance(val, str) or val.strip() not in VALID_FAILOVER_POLICIES:
                    errors.append(
                        f"providers.failover_policy must be one of {sorted(VALID_FAILOVER_POLICIES)} (got {val!r})"
                    )
                else:
                    norm_providers["failover_policy"] = val.strip()
            if "allow_cold_boot" in providers:
                val = providers["allow_cold_boot"]
                if not isinstance(val, bool):
                    errors.append("providers.allow_cold_boot must be a boolean")
                else:
                    norm_providers["allow_cold_boot"] = val
            if "colab_endpoint_url" in providers:
                val = providers["colab_endpoint_url"]
                if val is not None and not _is_valid_http_url(val):
                    errors.append("providers.colab_endpoint_url must be null or a valid http(s) URL")
                else:
                    norm_providers["colab_endpoint_url"] = val.strip() if isinstance(val, str) else None
            for model_field in ("rsi_scorer_model", "rsi_improver_model"):
                if model_field in providers:
                    val = providers[model_field]
                    if val is None:
                        norm_providers[model_field] = None
                    elif not is_valid_multi_provider_model_syntax(val):
                        errors.append(
                            f"providers.{model_field} ({val!r}) must be 'active', a valid AGY model ID, or a PlatoDoom LLM alias"
                        )
                    else:
                        cleaned = val.strip()
                        norm_providers[model_field] = cleaned
                        catalog_targets.append((f"providers.{model_field}", cleaned, True))
            if "control_plane_models" in providers and providers["control_plane_models"] is not None:
                cpm = providers["control_plane_models"]
                if not _is_plain_dict(cpm):
                    errors.append("providers.control_plane_models must be an object")
                else:
                    _check_unknown_keys(
                        cpm, CONTROL_PLANE_MODEL_KEYS, "providers.control_plane_models", errors
                    )
                    merged_cpm = dict(DEFAULT_CONTROL_PLANE_MODELS)
                    explicit_roles: List[str] = []
                    for role, mid in cpm.items():
                        if role not in CONTROL_PLANE_MODEL_KEYS:
                            continue
                        if not is_valid_multi_provider_model_syntax(mid):
                            errors.append(
                                f"providers.control_plane_models.{role} ({mid!r}) must be 'active', a valid AGY model ID, or a PlatoDoom LLM alias"
                            )
                        else:
                            cleaned_mid = str(mid).strip()
                            merged_cpm[role] = cleaned_mid
                            explicit_roles.append(role)
                            catalog_targets.append(
                                (f"providers.control_plane_models.{role}", cleaned_mid, True)
                            )
                    norm_providers["control_plane_models"] = ControlPlaneModelsDict(
                        merged_cpm,
                        explicit_roles=explicit_roles,
                    )

    # github
    github = raw.get("github")
    norm_github = dict(defaults["github"])
    if github is not None:
        if not _is_plain_dict(github):
            errors.append("github must be an object")
        else:
            _check_unknown_keys(github, GITHUB_KEYS, "github", errors)
            for k in GITHUB_KEYS:
                if k in github:
                    if not _is_non_empty_str(github[k]):
                        errors.append(f"github.{k} must be a non-empty string")
                    else:
                        norm_github[k] = github[k].strip()

    # telegram
    tg = raw.get("telegram")
    norm_tg = copy.deepcopy(defaults["telegram"])
    if tg is not None:
        if not _is_plain_dict(tg):
            errors.append("telegram must be an object")
        else:
            _check_unknown_keys(tg, TELEGRAM_KEYS, "telegram", errors)
            if "enabled" in tg:
                if not isinstance(tg["enabled"], bool):
                    errors.append("telegram.enabled must be a boolean")
                else:
                    norm_tg["enabled"] = tg["enabled"]
            if "chat_id" in tg and tg["chat_id"] is not None:
                cid = tg["chat_id"]
                if _is_int(cid):
                    norm_tg["chat_id"] = str(cid)
                elif isinstance(cid, str) and TELEGRAM_CHAT_ID_RE.match(cid.strip()):
                    norm_tg["chat_id"] = cid.strip()
                else:
                    errors.append(f"telegram.chat_id must be a numeric string/int (got {cid!r})")
            elif norm_tg["enabled"]:
                errors.append("telegram.chat_id is required when telegram.enabled is true")

            if "allowed_user_ids" in tg:
                uids = tg["allowed_user_ids"]
                if not isinstance(uids, list):
                    errors.append("telegram.allowed_user_ids must be an array of numeric user IDs")
                else:
                    cleaned_uids: List[str] = []
                    seen_uids: Set[str] = set()
                    for idx, u in enumerate(uids):
                        u_str: Optional[str] = None
                        if _is_int(u) and u >= 0:
                            u_str = str(u)
                        elif isinstance(u, str) and TELEGRAM_USER_ID_RE.match(u.strip()):
                            u_str = u.strip()
                        if not u_str:
                            errors.append(
                                f"telegram.allowed_user_ids[{idx}] must be a numeric user ID (got {u!r})"
                            )
                        elif u_str not in seen_uids:
                            seen_uids.add(u_str)
                            cleaned_uids.append(u_str)
                    norm_tg["allowed_user_ids"] = cleaned_uids

            if "poll_timeout_seconds" in tg:
                val = tg["poll_timeout_seconds"]
                if not _is_int(val) or val < 1 or val > 50:
                    errors.append("telegram.poll_timeout_seconds must be an integer between 1 and 50")
                else:
                    norm_tg["poll_timeout_seconds"] = val
            if "max_message_chars" in tg:
                val = tg["max_message_chars"]
                if not _is_int(val) or val < 500 or val > 4096:
                    errors.append("telegram.max_message_chars must be an integer between 500 and 4096")
                else:
                    norm_tg["max_message_chars"] = val

    # satisfaction_loop
    sat = raw.get("satisfaction_loop")
    norm_sat = dict(defaults["satisfaction_loop"])
    if sat is not None:
        if not _is_plain_dict(sat):
            errors.append("satisfaction_loop must be an object")
        else:
            _check_unknown_keys(sat, SATISFACTION_LOOP_KEYS, "satisfaction_loop", errors)
            if "max_polish_rounds" in sat:
                val = sat["max_polish_rounds"]
                if not _is_int(val) or val < 1 or val > 5:
                    errors.append("satisfaction_loop.max_polish_rounds must be an integer 1..5")
                else:
                    norm_sat["max_polish_rounds"] = val
            if "max_pipeline_iterations" in sat:
                val = sat["max_pipeline_iterations"]
                if not _is_int(val) or val < 1 or val > AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND:
                    errors.append(
                        f"satisfaction_loop.max_pipeline_iterations must be an integer 1..{AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND}"
                    )
                else:
                    norm_sat["max_pipeline_iterations"] = val
            if "max_agents" in sat:
                val = sat["max_agents"]
                if val is not None and (not _is_int(val) or val < 1 or val > AFK_MAX_AGENTS_LIMIT):
                    errors.append(
                        f"satisfaction_loop.max_agents must be null or an integer 1..{AFK_MAX_AGENTS_LIMIT}"
                    )
                else:
                    norm_sat["max_agents"] = val
            if "stage_b_timeout_seconds" in sat:
                val = sat["stage_b_timeout_seconds"]
                if not _is_int(val) or val < 30 or val > 180:
                    errors.append("satisfaction_loop.stage_b_timeout_seconds must be an integer 30..180")
                else:
                    norm_sat["stage_b_timeout_seconds"] = val
            if "judge_timeout_seconds" in sat:
                val = sat["judge_timeout_seconds"]
                if not _is_int(val) or val < 30 or val > 240:
                    errors.append("satisfaction_loop.judge_timeout_seconds must be an integer 30..240")
                else:
                    norm_sat["judge_timeout_seconds"] = val
            if "pairwise_timeout_seconds" in sat:
                val = sat["pairwise_timeout_seconds"]
                if not _is_int(val) or val < 20 or val > 90:
                    errors.append("satisfaction_loop.pairwise_timeout_seconds must be an integer 20..90")
                else:
                    norm_sat["pairwise_timeout_seconds"] = val
            if "notify_telegram_on_ship" in sat:
                val = sat["notify_telegram_on_ship"]
                if not isinstance(val, bool):
                    errors.append("satisfaction_loop.notify_telegram_on_ship must be a boolean")
                else:
                    norm_sat["notify_telegram_on_ship"] = val

    # tunnel (zone_domain defaults to None!)
    tun = raw.get("tunnel")
    norm_tun = dict(defaults["tunnel"])
    if tun is not None:
        if not _is_plain_dict(tun):
            errors.append("tunnel must be an object")
        else:
            _check_unknown_keys(tun, TUNNEL_KEYS, "tunnel", errors)
            for str_k in ("tunnel_name", "tunnel_id"):
                if str_k in tun:
                    val = tun[str_k]
                    if val is not None and not _is_non_empty_str(val):
                        errors.append(f"tunnel.{str_k} must be a non-empty string or null")
                    else:
                        norm_tun[str_k] = val.strip() if isinstance(val, str) else None
            if "webhook_hostname" in tun:
                val = tun["webhook_hostname"]
                if val is not None and not _is_non_empty_str(val):
                    errors.append("tunnel.webhook_hostname must be a non-empty string or null")
                else:
                    norm_tun["webhook_hostname"] = val.strip().lower() if isinstance(val, str) else None
            if "webhook_path" in tun:
                val = tun["webhook_path"]
                if not _is_non_empty_str(val) or not str(val).strip().startswith("/"):
                    errors.append("tunnel.webhook_path must be a non-empty string starting with '/'")
                else:
                    norm_tun["webhook_path"] = str(val).strip()
            if "local_port" in tun:
                val = tun["local_port"]
                if not _is_int(val) or val < 1024 or val > 65535:
                    errors.append("tunnel.local_port must be an integer 1024..65535")
                else:
                    norm_tun["local_port"] = val
            if "zone_domain" in tun:
                val = tun["zone_domain"]
                if val is None:
                    norm_tun["zone_domain"] = None
                elif not _is_non_empty_str(val) or "." not in str(val).strip():
                    errors.append("tunnel.zone_domain must be null or a valid domain string (e.g. 'example.com')")
                else:
                    norm_tun["zone_domain"] = str(val).strip().lower()

    # projects
    proj = raw.get("projects")
    norm_proj = dict(defaults["projects"])
    if proj is not None:
        if not _is_plain_dict(proj):
            errors.append("projects must be an object")
        else:
            _check_unknown_keys(proj, PROJECTS_KEYS, "projects", errors)
            if "default_projects_dir" in proj:
                val = proj["default_projects_dir"]
                if not _is_non_empty_str(val):
                    errors.append("projects.default_projects_dir must be a non-empty path string")
                else:
                    expanded = Path(str(val).strip()).expanduser()
                    if not expanded.is_absolute():
                        errors.append("projects.default_projects_dir must be an absolute path")
                    else:
                        norm_proj["default_projects_dir"] = str(expanded.resolve())
            if "default_interface_type" in proj:
                val = proj["default_interface_type"]
                if val not in VALID_INTERFACES:
                    errors.append("projects.default_interface_type must be 'gui' | 'cli'")
                else:
                    norm_proj["default_interface_type"] = val

    # suggestions
    sug = raw.get("suggestions")
    norm_sug = dict(defaults["suggestions"])
    if sug is not None:
        if not _is_plain_dict(sug):
            errors.append("suggestions must be an object")
        else:
            _check_unknown_keys(sug, SUGGESTIONS_KEYS, "suggestions", errors)
            if "max_per_change_batch" in sug:
                val = sug["max_per_change_batch"]
                if not _is_int(val) or val < 1 or val > 10:
                    errors.append("suggestions.max_per_change_batch must be an integer 1..10")
                else:
                    norm_sug["max_per_change_batch"] = val

    if validate_catalog and catalog_targets:
        errors.extend(validate_platodoom_targets_against_catalog(catalog_targets, config=config))

    if errors:
        raise SchemaValidationError("Invalid settings.json schema", errors, src_path)

    normalized = {
        "version": 1,
        "scheduling": norm_sched,
        "limits": norm_limits,
        "retention": norm_ret,
        "rsi": norm_rsi,
        "providers": norm_providers,
        "github": norm_github,
        "telegram": norm_tg,
        "satisfaction_loop": norm_sat,
        "tunnel": norm_tun,
        "projects": norm_proj,
        "suggestions": norm_sug,
    }
    return {"settings": normalized, "warnings": warnings}


def load_and_validate_settings(
    settings_path: Optional[Path | str] = None,
    *,
    validate_catalog: bool = True,
    create_if_missing: bool = False,
    config: Optional[Dict[str, Any]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    resolved = paths or resolve_afk_paths()
    target = Path(settings_path).expanduser().resolve() if settings_path else resolved.settings_path
    try:
        raw = read_json_safe(target)
    except Exception as exc:
        raise SchemaValidationError(
            "Malformed JSON in AFK settings config",
            [str(exc)],
            target,
        ) from exc

    if raw is None:
        if create_if_missing:
            ensure_afk_layout(resolved)
            default_doc = default_settings_dict(resolved)
            validated = validate_settings_object(
                default_doc,
                target,
                validate_catalog=validate_catalog,
                config=config,
                paths=resolved,
            )
            with with_cross_process_lock(target):
                if not target.exists():
                    write_atomic_json(target, validated["settings"], fsync_dir=True, mode=0o600)
            return validated
        raise SchemaValidationError(
            "Missing AFK settings config file",
            [f"Expected JSON file at '{target}'"],
            target,
        )
    return validate_settings_object(
        raw,
        target,
        validate_catalog=validate_catalog,
        config=config,
        paths=resolved,
    )


def validate_repo_entry(
    raw: Any,
    idx: int,
    seen_ids: Set[str],
    check_paths_exist: bool,
    errors: List[str],
    *,
    validate_catalog: bool = True,
    config: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    prefix = f"repos[{idx}]"
    if not _is_plain_dict(raw):
        errors.append(f"{prefix} must be an object")
        return None

    _check_unknown_keys(
        raw,
        REPO_ITEM_KEYS,
        prefix,
        errors,
        forbid_repo_max_pipeline_iterations=True,
    )

    repo_id = str(raw.get("id") or "").strip() if isinstance(raw.get("id"), str) else ""
    if not KEBAB_ID_RE.match(repo_id):
        errors.append(f"{prefix}.id must be a kebab-case slug (got {raw.get('id')!r})")
    elif repo_id in seen_ids:
        errors.append(f"Duplicate repo id '{repo_id}' at {prefix}.id")
    else:
        seen_ids.add(repo_id)

    local_path = str(raw.get("local_path") or "").strip() if isinstance(raw.get("local_path"), str) else ""
    if not local_path or not os.path.isabs(local_path):
        errors.append(f"{prefix}.local_path must be an absolute path")
    elif check_paths_exist:
        lp = Path(local_path)
        if not lp.exists():
            errors.append(f"{prefix}.local_path does not exist on disk: '{local_path}'")
        elif not (lp / ".git").exists():
            errors.append(f"{prefix}.local_path is not a git checkout (missing .git): '{local_path}'")

    # github_slug is OPTIONAL (None allowed for local-only enrolled repos!)
    raw_slug = raw.get("github_slug")
    github_slug: Optional[str] = None
    if raw_slug is not None and str(raw_slug).strip() != "":
        if not isinstance(raw_slug, str) or not GITHUB_SLUG_RE.match(raw_slug.strip()):
            errors.append(f"{prefix}.github_slug must be null or 'owner/repo' (got {raw_slug!r})")
        else:
            github_slug = raw_slug.strip()

    mode = raw.get("mode")
    if mode not in VALID_MODES:
        errors.append(f"{prefix}.mode must be 'active' | 'maintenance' | 'paused'")

    default_branch = (
        str(raw.get("default_branch") or "").strip()
        if isinstance(raw.get("default_branch"), str)
        else ""
    )
    afk_branch = (
        str(raw.get("afk_branch") or "").strip() if isinstance(raw.get("afk_branch"), str) else ""
    )
    if not default_branch:
        errors.append(f"{prefix}.default_branch must be a non-empty string")
    if not afk_branch:
        errors.append(f"{prefix}.afk_branch must be a non-empty string")
    if default_branch and afk_branch and afk_branch == default_branch:
        errors.append(
            f"{prefix}.afk_branch ('{afk_branch}') MUST NOT equal default_branch ('{default_branch}')"
        )

    interface_type = raw.get("interface_type")
    if interface_type not in VALID_INTERFACES:
        errors.append(f"{prefix}.interface_type must be 'gui' | 'cli'")

    runtime = raw.get("runtime")
    norm_runtime: Dict[str, Any] = {"bootstrap": False, "supports_ephemeral_port": False}
    if not _is_plain_dict(runtime):
        errors.append(f"{prefix}.runtime must be an object")
    else:
        _check_unknown_keys(runtime, REPO_RUNTIME_KEYS, f"{prefix}.runtime", errors)
        if "start_command" in runtime and runtime["start_command"] is not None:
            if not _is_str_list(runtime["start_command"]) or not runtime["start_command"]:
                errors.append(f"{prefix}.runtime.start_command must be a non-empty string[]")
            else:
                norm_runtime["start_command"] = [str(x).strip() for x in runtime["start_command"]]
        if "readiness_url" in runtime and runtime["readiness_url"] is not None:
            if not _is_valid_http_url(runtime["readiness_url"]):
                errors.append(f"{prefix}.runtime.readiness_url must be a valid http(s) URL")
            else:
                norm_runtime["readiness_url"] = str(runtime["readiness_url"]).strip()
        if "readiness_timeout_seconds" in runtime and runtime["readiness_timeout_seconds"] is not None:
            val = runtime["readiness_timeout_seconds"]
            if not _is_num(val) or val <= 0:
                errors.append(f"{prefix}.runtime.readiness_timeout_seconds must be a number > 0")
            else:
                norm_runtime["readiness_timeout_seconds"] = val
        if "port" in runtime and runtime["port"] is not None:
            val = runtime["port"]
            if not _is_int(val) or val < 1024 or val > 65535:
                errors.append(f"{prefix}.runtime.port must be an integer 1024..65535")
            else:
                norm_runtime["port"] = val
        if "supports_ephemeral_port" in runtime:
            if not isinstance(runtime["supports_ephemeral_port"], bool):
                errors.append(f"{prefix}.runtime.supports_ephemeral_port must be a boolean")
            else:
                norm_runtime["supports_ephemeral_port"] = runtime["supports_ephemeral_port"]
        if "ephemeral_port_env" in runtime and runtime["ephemeral_port_env"] is not None:
            if not _is_non_empty_str(runtime["ephemeral_port_env"]):
                errors.append(f"{prefix}.runtime.ephemeral_port_env must be a non-empty string")
            else:
                norm_runtime["ephemeral_port_env"] = str(runtime["ephemeral_port_env"]).strip()
        if "live_urls" in runtime and runtime["live_urls"] is not None:
            if not isinstance(runtime["live_urls"], list) or not all(
                _is_valid_http_url(u) for u in runtime["live_urls"]
            ):
                errors.append(f"{prefix}.runtime.live_urls must be an array of valid http(s) URLs")
            else:
                norm_runtime["live_urls"] = [str(u).strip() for u in runtime["live_urls"]]
        if "test_command" in runtime and runtime["test_command"] is not None:
            if not _is_str_list(runtime["test_command"]) or not runtime["test_command"]:
                errors.append(f"{prefix}.runtime.test_command must be a non-empty string[]")
            else:
                norm_runtime["test_command"] = [str(x).strip() for x in runtime["test_command"]]
        if "verify_commands" in runtime and runtime["verify_commands"] is not None:
            if not isinstance(runtime["verify_commands"], list) or not all(
                _is_str_list(c) and len(c) > 0 for c in runtime["verify_commands"]
            ):
                errors.append(
                    f"{prefix}.runtime.verify_commands must be an array of non-empty string[] commands"
                )
            else:
                norm_runtime["verify_commands"] = [
                    [str(x).strip() for x in c] for c in runtime["verify_commands"]
                ]
        if "server_log_paths" in runtime and runtime["server_log_paths"] is not None:
            if not _is_str_list(runtime["server_log_paths"]):
                errors.append(f"{prefix}.runtime.server_log_paths must be an array of non-empty paths")
            else:
                norm_runtime["server_log_paths"] = [str(p).strip() for p in runtime["server_log_paths"]]
        if "bootstrap" in runtime:
            if not isinstance(runtime["bootstrap"], bool):
                errors.append(f"{prefix}.runtime.bootstrap must be a boolean")
            else:
                norm_runtime["bootstrap"] = runtime["bootstrap"]

        is_bootstrap = bool(norm_runtime.get("bootstrap"))
        if interface_type == "gui":
            has_ready = bool(norm_runtime.get("readiness_url"))
            has_live = bool(norm_runtime.get("live_urls"))
            if not is_bootstrap and not has_ready and not has_live:
                errors.append(
                    f"{prefix} has interface_type='gui' and MUST define runtime.readiness_url and/or "
                    "runtime.live_urls (or set runtime.bootstrap=true)"
                )
            if norm_runtime.get("start_command") and not has_ready:
                errors.append(
                    f"{prefix} defines runtime.start_command for interface_type='gui' and MUST define runtime.readiness_url"
                )
        elif interface_type == "cli":
            has_test = bool(norm_runtime.get("test_command"))
            has_verify = bool(norm_runtime.get("verify_commands"))
            if not is_bootstrap and not has_test and not has_verify:
                errors.append(
                    f"{prefix} has interface_type='cli' and MUST define runtime.test_command and/or "
                    "runtime.verify_commands (or set runtime.bootstrap=true)"
                )

    goals_path = "GOALS.md"
    if "goals_path" in raw and raw["goals_path"] is not None:
        if not _is_non_empty_str(raw["goals_path"]):
            errors.append(f"{prefix}.goals_path must be a non-empty string")
        else:
            goals_path = str(raw["goals_path"]).strip()

    manual_queue_path = "AFK_QUEUE.md"
    if "manual_queue_path" in raw and raw["manual_queue_path"] is not None:
        if not _is_non_empty_str(raw["manual_queue_path"]):
            errors.append(f"{prefix}.manual_queue_path must be a non-empty string")
        else:
            manual_queue_path = str(raw["manual_queue_path"]).strip()

    specs_dir = "specs"
    if "specs_dir" in raw and raw["specs_dir"] is not None:
        safe = _is_safe_rel_path(str(raw["specs_dir"])) if isinstance(raw["specs_dir"], str) else None
        if not safe:
            errors.append(
                f"{prefix}.specs_dir ({raw['specs_dir']!r}) must be a safe relative directory path without '..'"
            )
        else:
            specs_dir = safe

    quality_path = "QUALITY.md"
    if "quality_path" in raw and raw["quality_path"] is not None:
        safe = (
            _is_safe_rel_path(str(raw["quality_path"]))
            if isinstance(raw["quality_path"], str)
            else None
        )
        if not safe:
            errors.append(
                f"{prefix}.quality_path ({raw['quality_path']!r}) must be a safe relative file path without '..'"
            )
        else:
            quality_path = safe

    max_polish_rounds: Optional[int] = None
    if "max_polish_rounds" in raw and raw["max_polish_rounds"] is not None:
        val = raw["max_polish_rounds"]
        if not _is_int(val) or val < 1 or val > 5:
            errors.append(f"{prefix}.max_polish_rounds must be an integer 1..5")
        else:
            max_polish_rounds = val

    max_agents: Optional[int] = None
    if "max_agents" in raw and raw["max_agents"] is not None:
        val = raw["max_agents"]
        if not _is_int(val) or val < 1 or val > AFK_MAX_AGENTS_LIMIT:
            errors.append(f"{prefix}.max_agents must be an integer 1..{AFK_MAX_AGENTS_LIMIT}")
        else:
            max_agents = val

    suggestions_enabled = False
    if "suggestions_enabled" in raw:
        if not isinstance(raw["suggestions_enabled"], bool):
            errors.append(f"{prefix}.suggestions_enabled must be a boolean")
        else:
            suggestions_enabled = raw["suggestions_enabled"]

    repo_provider: Optional[str] = None
    if "provider" in raw and raw["provider"] is not None:
        val = raw["provider"]
        if not isinstance(val, str) or val.strip() not in VALID_PROVIDER_MODES:
            errors.append(
                f"{prefix}.provider must be null or one of {sorted(VALID_PROVIDER_MODES)} (got {val!r})"
            )
        else:
            repo_provider = val.strip()

    repo_model: Optional[str] = None
    if "platodoom_model" in raw and raw["platodoom_model"] is not None:
        val = raw["platodoom_model"]
        if not is_valid_platodoom_alias_syntax(val):
            errors.append(
                f"{prefix}.platodoom_model ({val!r}) must be 'active' or a valid PlatoDoom LLM alias"
            )
        else:
            alias = extract_platodoom_alias(val)
            repo_model = "active" if alias.lower() == "active" else alias
            if validate_catalog:
                errors.extend(
                    validate_platodoom_targets_against_catalog(
                        [(f"{prefix}.platodoom_model", repo_model, False)],
                        config=config,
                    )
                )

    normalized_chores: List[Dict[str, Any]] = []
    if "chores" in raw and raw["chores"] is not None:
        if not isinstance(raw["chores"], list):
            errors.append(f"{prefix}.chores must be an array")
        else:
            seen_chore_ids: Set[str] = set()
            for ci, ch in enumerate(raw["chores"]):
                ch_prefix = f"{prefix}.chores[{ci}]"
                if not _is_plain_dict(ch):
                    errors.append(f"{ch_prefix} must be an object")
                    continue
                _check_unknown_keys(ch, CHORE_KEYS, ch_prefix, errors)
                ch_id = str(ch.get("id") or "").strip() if isinstance(ch.get("id"), str) else ""
                if not KEBAB_ID_RE.match(ch_id):
                    errors.append(f"{ch_prefix}.id must be a kebab-case slug (got {ch.get('id')!r})")
                elif ch_id in seen_chore_ids:
                    errors.append(f"Duplicate chore id '{ch_id}' at {ch_prefix}.id")
                else:
                    seen_chore_ids.add(ch_id)

                instruction = (
                    str(ch.get("instruction") or "").strip()
                    if isinstance(ch.get("instruction"), str)
                    else ""
                )
                if not instruction:
                    errors.append(f"{ch_prefix}.instruction must be a non-empty string")

                ch_enabled = False
                if "enabled" in ch:
                    if not isinstance(ch["enabled"], bool):
                        errors.append(f"{ch_prefix}.enabled must be a boolean")
                    else:
                        ch_enabled = ch["enabled"]

                ch_mode = "propose_only"
                if "mode" in ch:
                    if ch["mode"] not in VALID_CHORE_MODES:
                        errors.append(f"{ch_prefix}.mode must be 'propose_only' | 'execute'")
                    else:
                        ch_mode = ch["mode"]

                norm_trig: Optional[Dict[str, Any]] = None
                trig = ch.get("trigger")
                if not _is_plain_dict(trig):
                    errors.append(f"{ch_prefix}.trigger must be an object")
                elif trig.get("type") == "event":
                    _check_unknown_keys(trig, CHORE_TRIGGER_EVENT_KEYS, f"{ch_prefix}.trigger", errors)
                    if trig.get("event") not in VALID_CHORE_EVENTS:
                        errors.append(
                            f"{ch_prefix}.trigger.event must be one of {sorted(VALID_CHORE_EVENTS)}"
                        )
                    else:
                        norm_trig = {"type": "event", "event": trig["event"]}
                elif trig.get("type") == "schedule":
                    _check_unknown_keys(
                        trig, CHORE_TRIGGER_SCHEDULE_KEYS, f"{ch_prefix}.trigger", errors
                    )
                    days: Any = None
                    if trig.get("days") == "daily":
                        days = "daily"
                    elif isinstance(trig.get("days"), list) and trig["days"]:
                        cleaned_days: List[str] = []
                        seen_days: Set[str] = set()
                        for d in trig["days"]:
                            dl = str(d).strip().lower() if isinstance(d, str) else ""
                            if dl not in VALID_WEEKDAYS:
                                errors.append(
                                    f"{ch_prefix}.trigger.days contains invalid weekday {d!r}"
                                )
                            elif dl not in seen_days:
                                seen_days.add(dl)
                                cleaned_days.append(dl)
                        days = cleaned_days
                    else:
                        errors.append(
                            f"{ch_prefix}.trigger.days must be 'daily' or a non-empty weekday list"
                        )
                    t_str = str(trig.get("time") or "").strip() if isinstance(trig.get("time"), str) else ""
                    if not CHORE_TIME_RE.match(t_str):
                        errors.append(f"{ch_prefix}.trigger.time must match 24h 'HH:MM' (got {trig.get('time')!r})")
                    if days and CHORE_TIME_RE.match(t_str):
                        norm_trig = {"type": "schedule", "days": days, "time": t_str}
                else:
                    errors.append(f"{ch_prefix}.trigger.type must be 'event' | 'schedule'")

                if ch_id and instruction and norm_trig:
                    normalized_chores.append(
                        {
                            "id": ch_id,
                            "instruction": instruction,
                            "enabled": ch_enabled,
                            "trigger": norm_trig,
                            "mode": ch_mode,
                        }
                    )

    entry: Dict[str, Any] = {
        "id": repo_id,
        "local_path": local_path,
        "github_slug": github_slug,
        "mode": mode,
        "default_branch": default_branch,
        "afk_branch": afk_branch,
        "interface_type": interface_type,
        "runtime": norm_runtime,
        "goals_path": goals_path,
        "manual_queue_path": manual_queue_path,
        "specs_dir": specs_dir,
        "quality_path": quality_path,
        "suggestions_enabled": suggestions_enabled,
        "chores": normalized_chores,
    }
    if max_polish_rounds is not None:
        entry["max_polish_rounds"] = max_polish_rounds
    if max_agents is not None:
        entry["max_agents"] = max_agents
    if repo_provider is not None:
        entry["provider"] = repo_provider
    if repo_model is not None:
        entry["platodoom_model"] = repo_model
    return entry


def validate_repos_object(
    raw: Any,
    file_path: Optional[Path | str] = None,
    *,
    check_paths_exist: bool = True,
    validate_catalog: bool = True,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if not _is_plain_dict(raw):
        raise SchemaValidationError("repos.json root must be a JSON object", [], file_path)
    errors: List[str] = []
    _check_unknown_keys(raw, REPOS_ROOT_KEYS, "", errors)
    if raw.get("version") != 1:
        errors.append(f"version must be 1 (got {raw.get('version')!r})")
    if not isinstance(raw.get("repos"), list):
        errors.append("repos must be an array")

    seen_ids: Set[str] = set()
    normalized_repos: List[Dict[str, Any]] = []
    if isinstance(raw.get("repos"), list):
        for idx, item in enumerate(raw["repos"]):
            norm = validate_repo_entry(
                item,
                idx,
                seen_ids,
                check_paths_exist,
                errors,
                validate_catalog=validate_catalog,
                config=config,
            )
            if norm is not None:
                normalized_repos.append(norm)

    if errors:
        raise SchemaValidationError("Invalid repos.json schema", errors, file_path)
    return {"version": 1, "repos": normalized_repos}


def load_and_validate_repos(
    repos_path: Optional[Path | str] = None,
    *,
    check_paths_exist: bool = True,
    validate_catalog: bool = True,
    create_if_missing: bool = False,
    config: Optional[Dict[str, Any]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    resolved = paths or resolve_afk_paths()
    target = Path(repos_path).expanduser().resolve() if repos_path else resolved.repos_path
    try:
        raw = read_json_safe(target)
    except Exception as exc:
        raise SchemaValidationError(
            "Malformed JSON in enrolled repositories config",
            [str(exc)],
            target,
        ) from exc

    if raw is None:
        if create_if_missing:
            ensure_afk_layout(resolved)
            default_doc = default_repos_dict()
            with with_cross_process_lock(target):
                if not target.exists():
                    write_atomic_json(target, default_doc, fsync_dir=True, mode=0o600)
            return default_doc
        raise SchemaValidationError(
            "Missing enrolled repositories config file",
            [f"Expected JSON file at '{target}'"],
            target,
        )
    return validate_repos_object(
        raw,
        target,
        check_paths_exist=check_paths_exist,
        validate_catalog=validate_catalog,
        config=config,
    )


def resolve_max_pipeline_iterations_cap(settings: Optional[Mapping[str, Any]] = None) -> int:
    sat = (
        settings.get("satisfaction_loop")
        if isinstance(settings, Mapping) and isinstance(settings.get("satisfaction_loop"), Mapping)
        else {}
    )
    val = sat.get("max_pipeline_iterations")
    if _is_int(val) and 1 <= val <= AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND:
        return int(val)
    return AFK_DEFAULT_MAX_PIPELINE_ITERATIONS


def resolve_effective_max_agents(
    repo: Optional[Mapping[str, Any]] = None,
    settings: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    repo_cap_raw = repo.get("max_agents") if isinstance(repo, Mapping) else None
    repo_cap = (
        int(repo_cap_raw)
        if _is_int(repo_cap_raw) and 1 <= repo_cap_raw <= AFK_MAX_AGENTS_LIMIT
        else None
    )
    sat = (
        settings.get("satisfaction_loop")
        if isinstance(settings, Mapping) and isinstance(settings.get("satisfaction_loop"), Mapping)
        else {}
    )
    global_cap_raw = sat.get("max_agents")
    global_cap = (
        int(global_cap_raw)
        if _is_int(global_cap_raw) and 1 <= global_cap_raw <= AFK_MAX_AGENTS_LIMIT
        else None
    )

    if repo_cap is not None:
        return {
            "cap": repo_cap,
            "source": f"repo:{repo.get('id', 'unknown')}",
            "repo_cap": repo_cap,
            "global_cap": global_cap,
            "is_capped": repo_cap < AFK_MAX_AGENTS_LIMIT,
        }
    if global_cap is not None:
        return {
            "cap": global_cap,
            "source": "global",
            "repo_cap": None,
            "global_cap": global_cap,
            "is_capped": global_cap < AFK_MAX_AGENTS_LIMIT,
        }
    return {
        "cap": AFK_MAX_AGENTS_LIMIT,
        "source": "default",
        "repo_cap": None,
        "global_cap": None,
        "is_capped": False,
    }


def ensure_default_afk_configs(
    paths: Optional[AfkPaths] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    resolved = ensure_afk_layout(paths or resolve_afk_paths())
    settings_res = load_and_validate_settings(
        resolved.settings_path,
        create_if_missing=True,
        paths=resolved,
    )
    repos_res = load_and_validate_repos(
        resolved.repos_path,
        check_paths_exist=False,
        create_if_missing=True,
        paths=resolved,
    )
    return settings_res["settings"], repos_res


def _mutate_settings_section(
    section_key: str,
    patch: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    *,
    validate_catalog: bool = True,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    if not isinstance(patch, Mapping):
        raise ValueError(f"{section_key} patch must be a mapping")
    resolved = paths or resolve_afk_paths()
    target = Path(settings_path).expanduser().resolve() if settings_path else resolved.settings_path
    with with_cross_process_lock(target):
        raw = read_json_safe(target)
        base = dict(raw) if isinstance(raw, dict) else default_settings_dict(resolved)
        section = dict(base.get(section_key) or {})
        for k, v in patch.items():
            if section_key == "providers" and k == "control_plane_models" and isinstance(v, Mapping):
                cur_cpm = dict(section.get("control_plane_models") or {})
                cur_cpm.update(v)
                section["control_plane_models"] = cur_cpm
            else:
                section[k] = v
        base[section_key] = section
        validated = validate_settings_object(
            base,
            target,
            validate_catalog=validate_catalog,
            paths=resolved,
        )
        write_atomic_json(target, validated["settings"], fsync_dir=True, mode=0o600)
        return validated["settings"]


def upsert_settings_providers_config(
    providers_patch: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    *,
    validate_catalog: bool = True,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    return _mutate_settings_section(
        "providers",
        providers_patch,
        settings_path,
        validate_catalog=validate_catalog,
        paths=paths,
    )


def upsert_settings_satisfaction_loop_config(
    patch: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    return _mutate_settings_section(
        "satisfaction_loop",
        patch,
        settings_path,
        validate_catalog=False,
        paths=paths,
    )


def upsert_settings_tunnel_config(
    tunnel_patch: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    return _mutate_settings_section(
        "tunnel",
        tunnel_patch,
        settings_path,
        validate_catalog=False,
        paths=paths,
    )


def upsert_settings_telegram_config(
    telegram_patch: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    return _mutate_settings_section(
        "telegram",
        telegram_patch,
        settings_path,
        validate_catalog=False,
        paths=paths,
    )


def append_enrolled_repo(
    repo_entry: Mapping[str, Any],
    repos_path: Optional[Path | str] = None,
    *,
    check_paths_exist: bool = True,
    validate_catalog: bool = True,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    resolved = paths or resolve_afk_paths()
    target = Path(repos_path).expanduser().resolve() if repos_path else resolved.repos_path
    with with_cross_process_lock(target):
        raw = read_json_safe(target)
        doc = dict(raw) if isinstance(raw, dict) else default_repos_dict()
        repos_list = list(doc.get("repos") or [])
        repos_list.append(dict(repo_entry))
        doc["version"] = 1
        doc["repos"] = repos_list
        validated = validate_repos_object(
            doc,
            target,
            check_paths_exist=check_paths_exist,
            validate_catalog=validate_catalog,
        )
        write_atomic_json(target, validated, fsync_dir=True, mode=0o600)
        return validated


def update_enrolled_repo(
    repo_id: str,
    mutator: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
    repos_path: Optional[Path | str] = None,
    *,
    check_paths_exist: bool = False,
    validate_catalog: bool = True,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean_id = str(repo_id or "").strip()
    if not clean_id:
        raise ValueError("update_enrolled_repo requires a non-empty repo_id")
    resolved = paths or resolve_afk_paths()
    target = Path(repos_path).expanduser().resolve() if repos_path else resolved.repos_path
    with with_cross_process_lock(target):
        raw = read_json_safe(target)
        if not isinstance(raw, dict) or not isinstance(raw.get("repos"), list):
            raise SchemaValidationError("Missing or corrupt repos.json", [f"Repo '{clean_id}' not found"], target)
        doc = copy.deepcopy(raw)
        found = False
        for i, item in enumerate(doc["repos"]):
            if isinstance(item, dict) and item.get("id") == clean_id:
                draft = copy.deepcopy(item)
                replaced = mutator(draft)
                doc["repos"][i] = dict(replaced) if isinstance(replaced, Mapping) else draft
                found = True
                break
        if not found:
            raise KeyError(f"Enrolled repository '{clean_id}' not found in {target}")
        validated = validate_repos_object(
            doc,
            target,
            check_paths_exist=check_paths_exist,
            validate_catalog=validate_catalog,
        )
        write_atomic_json(target, validated, fsync_dir=True, mode=0o600)
        return validated


def remove_enrolled_repo(
    repo_id: str,
    repos_path: Optional[Path | str] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean_id = str(repo_id or "").strip()
    if not clean_id:
        raise ValueError("remove_enrolled_repo requires a non-empty repo_id")
    resolved = paths or resolve_afk_paths()
    target = Path(repos_path).expanduser().resolve() if repos_path else resolved.repos_path
    with with_cross_process_lock(target):
        raw = read_json_safe(target)
        if not isinstance(raw, dict) or not isinstance(raw.get("repos"), list):
            raise KeyError(f"Enrolled repository '{clean_id}' not found in {target}")
        before = len(raw["repos"])
        kept = [r for r in raw["repos"] if not (isinstance(r, dict) and r.get("id") == clean_id)]
        if len(kept) == before:
            raise KeyError(f"Enrolled repository '{clean_id}' not found in {target}")
        doc = {"version": 1, "repos": kept}
        validated = validate_repos_object(doc, target, check_paths_exist=False, validate_catalog=False)
        write_atomic_json(target, validated, fsync_dir=True, mode=0o600)
        return validated


def discover_host_mcp_servers(
    env: Optional[Mapping[str, str]] = None,
    *,
    cwd: Optional[Path | str] = None,
) -> Set[str]:
    """Lazily queries live host MCP server names without creating a circular import."""
    from platodoom.afk.tools.mcp_catalog import list_live_host_mcp_server_names

    return set(list_live_host_mcp_server_names(cwd=cwd, env=env))
