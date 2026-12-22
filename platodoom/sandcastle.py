"""
Active-Model Local-Mac Sandcastle Orchestrator (`platodoom/sandcastle.py`).

Implements FS-019 Pillar 2:
- Launches isolated local-Mac git-worktree Sandcastle pipelines for ANY arbitrary task or spec
  directly from an active PlatoDoom interactive session (`/sandcastle`) or CLI (`platodoom sandcastle`).
- Routes every role flexibly across strictly:
    1. The single currently selected Colab-hosted model (`selected` / `selected:<model>`, default), AND/OR
    2. Local AGY models (`agy:<model>` via `platodoom.rsi.agy_runner`).
- Zero hardcoded legacy `sandcastle-qwen*` aliases, zero external `fine_tune_swarm` paths,
  zero duplicate Colab GPU provisioning, zero GPU/notebook teardown on finish or cancellation,
  and zero secrets leaked into shell env, logs, state files, or worktree commits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from curation.api_client import (
    normalize_colab_endpoint_url,
    probe_colab_qwen_endpoint,
    resolve_serving_bearer_token,
)
from platodoom.catalog import resolve_model_profile
from platodoom.config import atomic_write_json
from platodoom.leases import acquire_lease, release_lease
from platodoom.rsi.agy_runner import AgyExecutionError, run_agy_stream_json
from platodoom.rsi.fs_utils import parse_duration_sec
from platodoom.skills import format_propagated_skill_paths_block, resolve_skill_paths
from scripts.omp_qwen_adapter import (
    OMP_READ_ONLY_AUDIT_TOOLS,
    OMP_WORKTREE_CODING_TOOLS,
    run_omp_turn,
)

DEFAULT_SANDCASTLE_STAGES: Tuple[str, ...] = ("scan", "plan", "implement")
DEFAULT_AGY_MODEL: str = "gemini-4-neon-xhigh"
VALID_SANDCASTLE_FLEETS = frozenset({"selected", "agy", "hybrid"})

_STAGE_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "scan": {
        "role": "codebase-mapper",
        "read_only": True,
        "tools": tuple(OMP_READ_ONLY_AUDIT_TOOLS),
        "artifact_name": "codebase-map.md",
    },
    "plan": {
        "role": "architecture-planner",
        "read_only": True,
        "tools": tuple(OMP_READ_ONLY_AUDIT_TOOLS),
        "artifact_name": "plan.md",
    },
    "implement": {
        "role": "architecture-implementer",
        "read_only": False,
        "tools": tuple(OMP_WORKTREE_CODING_TOOLS),
        "artifact_name": "implementation-notes.md",
    },
    "verify": {
        "role": "verifier",
        "read_only": False,
        "tools": tuple(OMP_WORKTREE_CODING_TOOLS),
        "artifact_name": "verification-report.md",
    },
}

_ROLE_TO_STAGE_ALIAS: Dict[str, str] = {
    "scan": "scan",
    "scanner": "scan",
    "scanners": "scan",
    "codebase-mapper": "scan",
    "mapper": "scan",
    "plan": "plan",
    "planner": "plan",
    "planners": "plan",
    "architecture-planner": "plan",
    "implement": "implement",
    "implementer": "implement",
    "implementers": "implement",
    "architecture-implementer": "implement",
    "coder": "implement",
    "verify": "verify",
    "verifier": "verify",
    "tester": "verify",
    "testers": "verify",
    "validator": "verify",
}

_SECRET_REDACTION_KEYS = frozenset(
    {
        "bearer_token",
        "api_key",
        "token",
        "secret",
        "password",
        "authorization",
        "hf_token",
        "ngrok_authtoken",
        "gemini_api_key",
    }
)
_BEARER_TEXT_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)
_SK_TOKEN_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|hf_[A-Za-z0-9]{16,}|plato-[A-Za-z0-9_-]{12,})\b")


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SandcastleRoleTarget:
    stage: str
    role: str
    backend: str  # "selected" | "agy"
    model: str
    tools: Tuple[str, ...]
    read_only: bool

    def label(self) -> str:
        return f"{self.backend}:{self.model}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "role": self.role,
            "backend": self.backend,
            "model": self.model,
            "tools": list(self.tools),
            "read_only": self.read_only,
            "assignment": self.label(),
        }


@dataclass
class SandcastleOptions:
    task: str = ""
    spec_path: Optional[Path] = None
    workspace_dir: Path = field(default_factory=lambda: Path.cwd().resolve())
    stages: Tuple[str, ...] = DEFAULT_SANDCASTLE_STAGES
    fleet: str = "selected"
    role_overrides: Dict[str, str] = field(default_factory=dict)
    roster_path: Optional[Path] = None
    skill_paths: Tuple[str, ...] = ()
    base_ref: str = "HEAD"
    run_id: Optional[str] = None
    dry_run: bool = False
    per_stage_timeout_sec: Optional[float] = None
    explicit_endpoint: Optional[str] = None
    explicit_model: Optional[str] = None
    help: bool = False


@dataclass
class SandcastleRunResult:
    ok: bool
    cancelled: bool
    run_id: str
    status: str
    branch: str
    worktree_path: str
    report_path: str
    log_dir: str
    role_assignments: Dict[str, str]
    stage_results: List[Dict[str, Any]]
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "cancelled": self.cancelled,
            "run_id": self.run_id,
            "status": self.status,
            "branch": self.branch,
            "worktree_path": self.worktree_path,
            "report_path": self.report_path,
            "log_dir": self.log_dir,
            "role_assignments": dict(self.role_assignments),
            "stage_results": list(self.stage_results),
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Secret Redaction & Utilities
# ---------------------------------------------------------------------------

def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_sandcastle_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"{ts}-{secrets.token_hex(3)}"


def redact_sandcastle_text(text: str, extra_secrets: Sequence[str] = ()) -> str:
    out = str(text or "")
    for sec in extra_secrets:
        s = str(sec or "").strip()
        if len(s) >= 6 and s.upper() != "EMPTY":
            out = out.replace(s, "[REDACTED]")
    out = _BEARER_TEXT_RE.sub(r"\1[REDACTED]", out)
    out = _SK_TOKEN_RE.sub("[REDACTED]", out)
    return out


def _redact_payload(obj: Any, extra_secrets: Sequence[str] = ()) -> Any:
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            if str(k).strip().lower() in _SECRET_REDACTION_KEYS:
                cleaned[k] = "[REDACTED]" if v else v
            else:
                cleaned[k] = _redact_payload(v, extra_secrets)
        return cleaned
    if isinstance(obj, list):
        return [_redact_payload(item, extra_secrets) for item in obj]
    if isinstance(obj, str):
        return redact_sandcastle_text(obj, extra_secrets)
    return obj


def _write_text_0600(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    try:
        os.chmod(str(path), 0o600)
    except OSError:
        pass


def get_sandcastle_help_text() -> str:
    return "\n".join(
        [
            "Usage: platodoom sandcastle <task or spec_path> [options]",
            "       /sandcastle <task or spec_path> [options]  (inside active REPL)",
            "",
            "Launches an isolated local-Mac git-worktree Sandcastle pipeline using the active",
            "Colab-hosted model (default) and/or local AGY models across stages.",
            "",
            "Options:",
            "  --fleet <selected|hybrid|agy>       Default backend fleet (default: selected)",
            "  --role <stage>=<selected|agy:<m>>   Override a stage/role backend (repeatable)",
            "                                      Stages: scan, plan, implement, verify",
            "  --roster <path.json>                JSON roster mapping stages/roles to selected or agy:<model>",
            "  --stages <csv>                      Comma-separated stages (default: scan,plan,implement)",
            "  --verify                            Append the `verify` stage after `implement`",
            "  --skill <name|path>                 Propagate explicit standalone SKILL.md path(s) to workers",
            "  --base-ref <git-ref>                Base git ref for the isolated worktree branch (default: HEAD)",
            "  --run-id <id>                       Explicit run identifier",
            "  --workspace <dir>                   Target local git repository (default: cwd)",
            "  --endpoint <url>                    Explicit OpenAI-compatible Colab /v1 endpoint URL",
            "  --model <alias>                     Explicit selected model alias override",
            "  --timeout <duration>                Optional per-stage timeout (e.g. 15m; default: unlimited)",
            "  --dry-run                           Verify routing, git repo, and endpoints without running agents",
            "  -h, --help                          Print this help message",
        ]
    )


# ---------------------------------------------------------------------------
# Argument Parsing & Role Routing
# ---------------------------------------------------------------------------

def _normalize_stage_name(raw_stage: str) -> str:
    cleaned = str(raw_stage or "").strip().lower()
    mapped = _ROLE_TO_STAGE_ALIAS.get(cleaned)
    if not mapped:
        valid = ", ".join(_STAGE_DEFINITIONS.keys())
        raise ValueError(f"Unknown Sandcastle stage/role '{raw_stage}'. Valid stages: {valid}.")
    return mapped


def parse_sandcastle_args(
    argv: Sequence[str],
    *,
    workspace_dir: Optional[Path | str] = None,
) -> SandcastleOptions:
    base_ws = (
        Path(str(workspace_dir)).expanduser().resolve()
        if workspace_dir is not None and str(workspace_dir).strip()
        else Path.cwd().resolve()
    )
    tokens = list(argv)
    if not tokens:
        return SandcastleOptions(workspace_dir=base_ws, help=True)

    fleet = "selected"
    stages: List[str] = list(DEFAULT_SANDCASTLE_STAGES)
    stages_explicit = False
    add_verify = False
    role_overrides: Dict[str, str] = {}
    roster_path: Optional[Path] = None
    skill_paths: List[str] = []
    base_ref = "HEAD"
    run_id: Optional[str] = None
    dry_run = False
    per_stage_timeout_sec: Optional[float] = None
    explicit_endpoint: Optional[str] = None
    explicit_model: Optional[str] = None
    positionals: List[str] = []

    value_flags = {
        "--fleet",
        "--role",
        "--roster",
        "--stages",
        "--skill",
        "--base-ref",
        "--run-id",
        "--workspace",
        "--endpoint",
        "--model",
        "--timeout",
    }

    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in ("-h", "--help"):
            return SandcastleOptions(workspace_dir=base_ws, help=True)
        if tok == "--":
            positionals.extend(tokens[idx + 1 :])
            break
        if tok == "--dry-run":
            dry_run = True
            idx += 1
            continue
        if tok == "--verify":
            add_verify = True
            idx += 1
            continue

        flag_name = tok
        flag_val: Optional[str] = None
        if "=" in tok and tok.startswith("--"):
            flag_name, flag_val = tok.split("=", 1)
            if flag_name not in value_flags:
                raise ValueError(f"Unknown Sandcastle option '{flag_name}'")
            idx += 1
        elif tok in value_flags:
            if idx + 1 >= len(tokens):
                raise ValueError(f"Option '{tok}' requires a value")
            flag_val = tokens[idx + 1]
            idx += 2
        elif tok.startswith("-"):
            raise ValueError(f"Unknown Sandcastle option '{tok}'")
        else:
            positionals.append(tok)
            idx += 1
            continue

        assert flag_val is not None
        val = flag_val.strip()
        if flag_name == "--fleet":
            low_f = val.lower()
            if low_f not in VALID_SANDCASTLE_FLEETS:
                raise ValueError(
                    f"Invalid --fleet '{val}' (expected one of: {', '.join(sorted(VALID_SANDCASTLE_FLEETS))})"
                )
            fleet = low_f
        elif flag_name == "--role":
            if "=" not in val:
                raise ValueError(
                    f"Invalid --role '{val}'; expected '<stage>=<selected|selected:<model>|agy:<model>>'"
                )
            r_key, r_spec = val.split("=", 1)
            norm_stage = _normalize_stage_name(r_key)
            role_overrides[norm_stage] = r_spec.strip()
        elif flag_name == "--roster":
            roster_path = Path(val).expanduser()
            if not roster_path.is_absolute():
                roster_path = (base_ws / roster_path).resolve()
            else:
                roster_path = roster_path.resolve()
        elif flag_name == "--stages":
            parsed_stages: List[str] = []
            for part in val.split(","):
                p = part.strip()
                if not p:
                    continue
                norm_s = _normalize_stage_name(p)
                if norm_s not in parsed_stages:
                    parsed_stages.append(norm_s)
            if not parsed_stages:
                raise ValueError("--stages must contain at least one valid stage")
            stages = parsed_stages
            stages_explicit = True
        elif flag_name == "--skill":
            if val:
                skill_paths.append(val)
        elif flag_name == "--base-ref":
            if not val:
                raise ValueError("--base-ref must be non-empty")
            base_ref = val
        elif flag_name == "--run-id":
            if not val or not re.match(r"^[A-Za-z0-9._-]+$", val):
                raise ValueError(f"Invalid --run-id '{val}' (allowed: letters, digits, ., _, -)")
            run_id = val
        elif flag_name == "--workspace":
            base_ws = Path(val).expanduser().resolve()
        elif flag_name == "--endpoint":
            explicit_endpoint = val
        elif flag_name == "--model":
            explicit_model = val
        elif flag_name == "--timeout":
            per_stage_timeout_sec = parse_duration_sec(val, allow_zero=True)

    if add_verify and "verify" not in stages:
        stages.append("verify")
    if not stages_explicit and not stages:
        stages = list(DEFAULT_SANDCASTLE_STAGES)

    task_str = " ".join(positionals).strip()
    if not task_str:
        raise ValueError("Missing Sandcastle task description or specification file path.")

    spec_path: Optional[Path] = None
    if len(positionals) == 1:
        cand = Path(positionals[0]).expanduser()
        cand_resolved = cand.resolve() if cand.is_absolute() else (base_ws / cand).resolve()
        if cand_resolved.is_file():
            spec_path = cand_resolved
            task_str = f"Implement specification {cand_resolved.name} ({cand_resolved})"

    return SandcastleOptions(
        task=task_str,
        spec_path=spec_path,
        workspace_dir=base_ws,
        stages=tuple(stages),
        fleet=fleet,
        role_overrides=role_overrides,
        roster_path=roster_path,
        skill_paths=tuple(skill_paths),
        base_ref=base_ref,
        run_id=run_id,
        dry_run=dry_run,
        per_stage_timeout_sec=per_stage_timeout_sec,
        explicit_endpoint=explicit_endpoint,
        explicit_model=explicit_model,
        help=False,
    )


def _parse_model_spec(raw_spec: str, *, active_model: Optional[str]) -> Tuple[str, str]:
    """
    Parses a Sandcastle role model spec strictly into `(backend, model)`:
      - `selected` -> `("selected", active_model or "selected")`
      - `selected:<model>` -> `("selected", <model>)`
      - `agy` -> `("agy", DEFAULT_AGY_MODEL)`
      - `agy:<model>` -> `("agy", <model>)`
    Fails fast on unsupported vendor prefixes.
    """
    spec = str(raw_spec or "").strip()
    if not spec:
        return "selected", (str(active_model or "").strip() or "selected")

    low = spec.lower()
    if low == "selected" or low == "colab":
        return "selected", (str(active_model or "").strip() or "selected")
    if low.startswith("selected:"):
        model_part = spec.split(":", 1)[1].strip()
        return "selected", (model_part or str(active_model or "").strip() or "selected")
    if low.startswith("colab:"):
        model_part = spec.split(":", 1)[1].strip()
        return "selected", (model_part or str(active_model or "").strip() or "selected")
    if low == "agy":
        return "agy", DEFAULT_AGY_MODEL
    if low.startswith("agy:"):
        model_part = spec.split(":", 1)[1].strip()
        if not model_part:
            return "agy", DEFAULT_AGY_MODEL
        return "agy", model_part
    if ":" in spec:
        prefix = spec.split(":", 1)[0].strip()
        raise ValueError(
            f"Unsupported Sandcastle backend prefix '{prefix}:' in '{spec}'. "
            "Supported backends are strictly 'selected' (active Colab model) and 'agy:<model>'."
        )
    raise ValueError(
        f"Ambiguous Sandcastle role model spec '{spec}'. Use 'selected', 'selected:<model>', or 'agy:<model>'."
    )


def _load_roster_overrides(roster_path: Path) -> Tuple[Dict[str, str], Optional[List[str]]]:
    """Loads a JSON roster file compatible with `/select-sandcastle-agents` schemas."""
    if not roster_path.is_file():
        raise FileNotFoundError(f"Sandcastle roster JSON not found: {roster_path}")
    try:
        raw = json.loads(roster_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid Sandcastle roster JSON at {roster_path}: {exc}") from exc

    overrides: Dict[str, str] = {}
    ordered_stages: Optional[List[str]] = None

    if isinstance(raw, dict):
        if isinstance(raw.get("roles"), dict):
            for k, v in raw["roles"].items():
                overrides[_normalize_stage_name(str(k))] = str(v)
        elif isinstance(raw.get("stages"), list):
            ordered_stages = []
            for item in raw["stages"]:
                if isinstance(item, dict):
                    st_raw = str(item.get("stage") or item.get("role") or "").strip()
                    if not st_raw:
                        continue
                    norm_st = _normalize_stage_name(st_raw)
                    if norm_st not in ordered_stages:
                        ordered_stages.append(norm_st)
                    m_spec = str(item.get("model") or item.get("backend") or "selected").strip()
                    overrides[norm_st] = m_spec
        elif isinstance(raw.get("agents"), list):
            ordered_stages = []
            for item in raw["agents"]:
                if isinstance(item, dict):
                    st_raw = str(item.get("stage") or item.get("role") or item.get("name") or "").strip()
                    if not st_raw:
                        continue
                    norm_st = _normalize_stage_name(st_raw)
                    if norm_st not in ordered_stages:
                        ordered_stages.append(norm_st)
                    m_spec = str(item.get("model") or item.get("backend") or "selected").strip()
                    overrides[norm_st] = m_spec
        else:
            for k, v in raw.items():
                if str(k).strip().lower() in _ROLE_TO_STAGE_ALIAS and isinstance(v, str):
                    overrides[_normalize_stage_name(str(k))] = v
    else:
        raise ValueError(f"Sandcastle roster JSON at {roster_path} must be a JSON object.")

    return overrides, ordered_stages


def resolve_role_routing(
    opts: SandcastleOptions,
    *,
    active_model: Optional[str],
) -> List[SandcastleRoleTarget]:
    """Resolves fleet defaults + optional roster JSON + CLI `--role` overrides into stage targets."""
    roster_overrides: Dict[str, str] = {}
    roster_stages: Optional[List[str]] = None
    if opts.roster_path is not None:
        roster_overrides, roster_stages = _load_roster_overrides(opts.roster_path)

    eff_stages = tuple(roster_stages) if (roster_stages and opts.stages == DEFAULT_SANDCASTLE_STAGES) else opts.stages

    targets: List[SandcastleRoleTarget] = []
    for stage in eff_stages:
        stage_def = _STAGE_DEFINITIONS[stage]
        if stage in opts.role_overrides:
            raw_spec = opts.role_overrides[stage]
        elif stage in roster_overrides:
            raw_spec = roster_overrides[stage]
        elif opts.fleet == "agy":
            raw_spec = f"agy:{DEFAULT_AGY_MODEL}"
        elif opts.fleet == "hybrid":
            raw_spec = f"agy:{DEFAULT_AGY_MODEL}" if stage in ("plan", "verify") else "selected"
        else:
            raw_spec = "selected"

        backend, model = _parse_model_spec(raw_spec, active_model=active_model)
        targets.append(
            SandcastleRoleTarget(
                stage=stage,
                role=str(stage_def["role"]),
                backend=backend,
                model=model,
                tools=tuple(stage_def["tools"]),
                read_only=bool(stage_def["read_only"]),
            )
        )
    return targets


# ---------------------------------------------------------------------------
# Active Colab Endpoint Attachment (Zero Secret Exposure in Shell Env)
# ---------------------------------------------------------------------------

def _read_active_session_endpoint_file(env: Mapping[str, str]) -> Optional[Dict[str, Any]]:
    sess_dir_raw = str(env.get("PLATODOOM_ACTIVE_SESSION_DIR") or "").strip()
    if not sess_dir_raw:
        return None
    ep_path = Path(sess_dir_raw).expanduser().resolve() / "endpoint.json"
    if not ep_path.is_file():
        return None
    try:
        data = json.loads(ep_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    if str(data.get("status") or "").strip().lower() == "offline":
        return None
    if not str(data.get("endpoint_url") or "").strip():
        return None
    return data


def _select_served_model_id(
    requested_model: str,
    hf_repo_id: str,
    served_models: Sequence[str],
    model_details: Mapping[str, Any],
) -> Tuple[str, Optional[Dict[str, Any]]]:
    candidates = [str(m).strip() for m in served_models if str(m).strip()]
    if not candidates:
        return (hf_repo_id or requested_model or "selected"), None
    req_low = str(requested_model or "").strip().lower().split("@", 1)[0]
    repo_low = str(hf_repo_id or "").strip().lower()
    for cid in candidates:
        if cid.lower() in (req_low, repo_low):
            rec = model_details.get(cid)
            return cid, (dict(rec) if isinstance(rec, Mapping) else None)
    for cid in candidates:
        rec = model_details.get(cid)
        if isinstance(rec, Mapping) and str(rec.get("root") or "").strip().lower() in (req_low, repo_low):
            return cid, dict(rec)
    first = candidates[0]
    rec = model_details.get(first)
    return first, (dict(rec) if isinstance(rec, Mapping) else None)


def resolve_active_colab_context(
    active_session: Optional[Any] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    explicit_endpoint: Optional[str] = None,
    explicit_model: Optional[str] = None,
    verify_live: bool = True,
) -> Dict[str, Any]:
    """
    Resolves the live Colab endpoint context from:
      1. In-process active `PlatoSession` (when launched from `/sandcastle`),
      2. Explicit `--endpoint` or env (`PLATODOOM_ENDPOINT_URL`, `SANDCASTLE_VLLM_URL`), OR
      3. Local 0600 `Path(PLATODOOM_ACTIVE_SESSION_DIR) / "endpoint.json"` (RC-3 secret hygiene).

    Probes `/v1/models` once (<= 5.0s) to confirm liveness and discover real `served_model_id`
    and `max_model_len`. Fails fast with actionable error if unavailable.
    """
    eff_env = env if env is not None else os.environ

    endpoint_url = ""
    bearer_token: Optional[str] = None
    model_alias = ""
    gpu_tier = ""
    session_max_len: Optional[int] = None
    hf_repo_id = ""
    owner_session_slug: Optional[str] = None

    if active_session is not None:
        endpoint_url = normalize_colab_endpoint_url(str(getattr(active_session, "endpoint_url", None) or ""))
        bearer_token = getattr(active_session, "bearer_token", None)
        model_alias = str(getattr(active_session, "active_model", None) or "").strip()
        gpu_tier = str(getattr(active_session, "gpu_tier", None) or "").strip()
        raw_ml = (
            getattr(active_session, "max_model_len", None)
            or getattr(active_session, "active_context_length", None)
        )
        if isinstance(raw_ml, (int, float)) and int(raw_ml) > 0:
            session_max_len = int(raw_ml)
        hf_repo_id = str(getattr(active_session, "hf_repo_id", None) or "").strip()
        owner_session_slug = str(getattr(active_session, "session_slug", None) or "").strip() or None

    if explicit_endpoint and str(explicit_endpoint).strip():
        endpoint_url = normalize_colab_endpoint_url(str(explicit_endpoint).strip())

    active_ep_record: Optional[Dict[str, Any]] = None
    if not endpoint_url:
        for env_key in ("PLATODOOM_ENDPOINT_URL", "SANDCASTLE_VLLM_URL", "VLLM_API_BASE"):
            val = str(eff_env.get(env_key) or "").strip()
            if val:
                endpoint_url = normalize_colab_endpoint_url(val)
                break

    if not endpoint_url:
        active_ep_record = _read_active_session_endpoint_file(eff_env)
        if active_ep_record:
            endpoint_url = normalize_colab_endpoint_url(str(active_ep_record.get("endpoint_url") or ""))
            bearer_token = str(active_ep_record.get("bearer_token") or active_ep_record.get("api_key") or "") or None
            model_alias = str(
                active_ep_record.get("active_model")
                or active_ep_record.get("model_alias")
                or active_ep_record.get("model")
                or ""
            ).strip()
            gpu_tier = str(active_ep_record.get("gpu_tier") or active_ep_record.get("gpu_type") or "").strip()
            raw_ml = active_ep_record.get("max_model_len") or active_ep_record.get("active_context_length")
            if isinstance(raw_ml, (int, float)) and int(raw_ml) > 0:
                session_max_len = int(raw_ml)
            hf_repo_id = str(active_ep_record.get("hf_repo_id") or "").strip()
            owner_session_slug = str(
                active_ep_record.get("session_slug")
                or eff_env.get("PLATODOOM_ACTIVE_SESSION_SLUG")
                or ""
            ).strip() or None

    if not endpoint_url:
        try:
            from scripts.provision_colab_serving import discover_warm_colab_endpoints

            req_target = (
                str(explicit_model or "").strip()
                or str(eff_env.get("PLATODOOM_ACTIVE_MODEL") or "").strip()
                or "active"
            )
            if req_target.lower().startswith("selected:"):
                req_target = req_target.split(":", 1)[1].strip() or "active"
            warm_res = discover_warm_colab_endpoints(
                repo_dir=Path.cwd(),
                target_model=req_target,
                allow_leased_switch=False,
                probe_timeout_sec=1.2,
                env=dict(eff_env),
            )
            if warm_res.get("match_type") == "exact_model_loaded" and isinstance(warm_res.get("candidate"), dict):
                wc = warm_res["candidate"]
                endpoint_url = normalize_colab_endpoint_url(str(wc.get("endpoint_url") or ""))
                active_ep_record = wc
                bearer_token = str(wc.get("bearer_token") or wc.get("auth_token") or "") or bearer_token
                if not model_alias:
                    res_models = list(wc.get("resident_models") or [])
                    model_alias = str(wc.get("active_model") or (res_models[0] if res_models else "")).strip()
                gpu_tier = str(wc.get("gpu_tier") or gpu_tier or "").strip()
                owner_session_slug = str(wc.get("owner_session_slug") or "").strip() or owner_session_slug
            elif req_target.lower() not in ("", "active", "selected"):
                mm_list = warm_res.get("mismatched_live_endpoints") or warm_res.get("leased_other_endpoints") or []
                if mm_list:
                    first_mm = mm_list[0]
                    raise RuntimeError(
                        f"Colab model mismatch at {first_mm.get('endpoint_url')}: requested '{req_target}', "
                        f"but live warm session serves {first_mm.get('resident_models')} "
                        "(refusing to hijack or switch active warm session)."
                    )
        except RuntimeError:
            raise
        except Exception:
            pass

    if not endpoint_url:
        raise RuntimeError(
            "No active Colab model endpoint is connected for Sandcastle `selected` roles. "
            "Connect/load a model in PlatoDoom CLI first (or pass `--fleet agy` to run AGY-only roles)."
        )

    if explicit_model and str(explicit_model).strip():
        cleaned_em = str(explicit_model).strip()
        if cleaned_em.lower().startswith("selected:"):
            cleaned_em = cleaned_em.split(":", 1)[1].strip()
        if cleaned_em and cleaned_em.lower() != "selected":
            model_alias = cleaned_em

    if not model_alias:
        model_alias = str(
            eff_env.get("PLATODOOM_ACTIVE_MODEL") or eff_env.get("PLATODOOM_MODEL") or ""
        ).strip()
    if not gpu_tier:
        gpu_tier = str(eff_env.get("PLATODOOM_ACTIVE_GPU") or "").strip() or "auto"

    if not bearer_token:
        for tok_key in ("PLATODOOM_TUNNEL_TOKEN", "SANDCASTLE_VLLM_API_KEY", "VLLM_API_KEY"):
            tok_val = str(eff_env.get(tok_key) or "").strip()
            if tok_val and tok_val.upper() != "EMPTY":
                bearer_token = tok_val
                break
    api_key = resolve_serving_bearer_token(
        bearer_token=bearer_token,
        record=active_ep_record,
    )

    served_model_id = model_alias or hf_repo_id or "selected"
    live_model_record: Optional[Dict[str, Any]] = None
    max_model_len = session_max_len or 0

    if verify_live:
        probe = probe_colab_qwen_endpoint(
            endpoint_url,
            api_key=None if api_key in ("", "EMPTY") else api_key,
            bearer_token=None if api_key in ("", "EMPTY") else api_key,
            expected_model=model_alias or None,
            timeout_sec=5.0,
            verify_inference=False,
        )
        if not probe.get("ok"):
            detail = str(probe.get("error") or "unreachable")
            raise RuntimeError(
                f"Active Colab endpoint health probe failed at {endpoint_url}: {detail}. "
                "Reconnect your Colab session before launching Sandcastle."
            )
        served_list = list(probe.get("served_models") or probe.get("models") or [])
        details_map = dict(probe.get("model_details") or {})
        served_model_id, live_model_record = _select_served_model_id(
            model_alias,
            hf_repo_id,
            served_list,
            details_map,
        )
        if not model_alias:
            model_alias = served_model_id
        if isinstance(live_model_record, dict):
            raw_live_len = live_model_record.get("max_model_len")
            if isinstance(raw_live_len, (int, float)) and int(raw_live_len) > 0:
                max_model_len = int(raw_live_len)
            if live_model_record.get("gpu_tier") and gpu_tier in ("", "auto"):
                gpu_tier = str(live_model_record["gpu_tier"]).strip()

    if max_model_len <= 0:
        try:
            prof = resolve_model_profile(model_alias)
            prof_len = prof.get("max_model_len")
            if isinstance(prof_len, (int, float)) and int(prof_len) > 0:
                max_model_len = int(prof_len)
        except ValueError:
            pass
    if max_model_len <= 0:
        max_model_len = 16384

    return {
        "endpoint_url": endpoint_url,
        "api_key": api_key or "EMPTY",
        "model_alias": model_alias or served_model_id,
        "served_model_id": served_model_id,
        "gpu_tier": gpu_tier or "auto",
        "max_model_len": int(max_model_len),
        "live_model_record": live_model_record,
        "owner_session_slug": owner_session_slug,
    }


# ---------------------------------------------------------------------------
# Local Mac Isolated Git Worktree & Blackboard Helpers
# ---------------------------------------------------------------------------

def resolve_git_repo_root(workspace_dir: Path) -> Path:
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=str(workspace_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(
            f"Workspace '{workspace_dir}' is not inside a git repository "
            f"(git rev-parse failed: {proc.stderr.strip() or proc.returncode})."
        )
    return Path(proc.stdout.strip()).resolve()


def _ensure_sandcastle_git_excluded(repo_root: Path) -> None:
    """Ensures `.sandcastle/` is excluded locally so primary working tree stays clean."""
    git_dir_proc = subprocess.run(
        ["git", "rev-parse", "--git-common-dir"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if git_dir_proc.returncode != 0 or not git_dir_proc.stdout.strip():
        return
    git_common = Path(git_dir_proc.stdout.strip())
    if not git_common.is_absolute():
        git_common = (repo_root / git_common).resolve()
    exclude_file = git_common / "info" / "exclude"
    try:
        exclude_file.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude_file.read_text(encoding="utf-8") if exclude_file.is_file() else ""
        entries = {line.strip() for line in existing.splitlines()}
        if ".sandcastle/" not in entries and ".sandcastle" not in entries:
            prefix = "" if (not existing or existing.endswith("\n")) else "\n"
            exclude_file.write_text(f"{existing}{prefix}.sandcastle/\n", encoding="utf-8")
    except OSError:
        pass


def create_sandcastle_worktree(
    repo_root: Path,
    run_id: str,
    base_ref: str = "HEAD",
) -> Tuple[str, Path]:
    """Creates an isolated branch `sandcastle/<run_id>` and local worktree under `.sandcastle/worktrees/`."""
    resolved_root = resolve_git_repo_root(repo_root)
    _ensure_sandcastle_git_excluded(resolved_root)

    branch_name = f"sandcastle/{run_id}"
    worktrees_dir = resolved_root / ".sandcastle" / "worktrees"
    worktrees_dir.mkdir(parents=True, exist_ok=True)
    worktree_path = (worktrees_dir / f"sandcastle-{run_id}").resolve()

    if worktree_path.exists():
        raise RuntimeError(f"Sandcastle worktree path already exists: {worktree_path}")

    proc = subprocess.run(
        ["git", "worktree", "add", "-b", branch_name, str(worktree_path), base_ref],
        cwd=str(resolved_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise RuntimeError(f"Failed to create isolated Sandcastle worktree ({branch_name}): {detail}")

    return branch_name, worktree_path


def append_blackboard_entry(
    blackboard_path: Path,
    entry: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> None:
    """Appends a secret-redacted JSONL coordination record to the run's blackboard."""
    blackboard_path.parent.mkdir(parents=True, exist_ok=True)
    record = dict(entry)
    record.setdefault("timestamp", _utc_now_iso())
    redacted = _redact_payload(record, extra_secrets=extra_secrets)
    line = json.dumps(redacted, ensure_ascii=False) + "\n"
    with open(blackboard_path, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
    try:
        os.chmod(str(blackboard_path), 0o600)
    except OSError:
        pass


def _commit_worktree_artifacts(worktree_path: Path, run_id: str, task: str) -> Optional[str]:
    status_proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(worktree_path),
        capture_output=True,
        text=True,
        check=False,
    )
    if status_proc.returncode != 0 or not status_proc.stdout.strip():
        return None
    subprocess.run(["git", "add", "-A"], cwd=str(worktree_path), capture_output=True, text=True, check=False)
    short_task = " ".join(str(task or "task").split())[:72]
    commit_msg = f"sandcastle({run_id}): {short_task}"
    commit_proc = subprocess.run(
        ["git", "commit", "-m", commit_msg],
        cwd=str(worktree_path),
        capture_output=True,
        text=True,
        check=False,
    )
    if commit_proc.returncode != 0:
        return None
    rev_proc = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=str(worktree_path),
        capture_output=True,
        text=True,
        check=False,
    )
    return rev_proc.stdout.strip() if rev_proc.returncode == 0 else None


# ---------------------------------------------------------------------------
# Stage Prompt Builder & Execution
# ---------------------------------------------------------------------------

def _build_stage_prompt(
    target: SandcastleRoleTarget,
    *,
    run_id: str,
    task: str,
    spec_path: Optional[Path],
    worktree_path: Path,
    prior_artifacts: Mapping[str, str],
    propagated_skills_block: str,
) -> str:
    artifact_name = _STAGE_DEFINITIONS[target.stage]["artifact_name"]
    stage_artifact_path = worktree_path / "wayfinder" / run_id / artifact_name

    sections: List[str] = [
        f"# Sandcastle Stage: {target.stage.upper()} (Role: {target.role})",
        f"- Run ID: `{run_id}`",
        f"- Isolated Worktree: `{worktree_path}`",
        f"- Assigned Backend/Model: `{target.label()}`",
        "",
        "## Mandatory Engineering Invariants",
        "- Adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) if present in the repository.",
        "- Practice first-principles root-cause architectural ownership, fail-fast execution (never swallow exceptions or insert silent fallbacks), and verify against real runtime execution.",
    ]

    if propagated_skills_block:
        sections.extend(["", propagated_skills_block])

    sections.extend(["", "## Task", task])
    if spec_path is not None and spec_path.is_file():
        sections.append(f"- Authoritative Specification File: `{spec_path}` (read directly from disk as needed)")

    if prior_artifacts:
        sections.append("\n## Prior Stage Artifacts (in this worktree)")
        for st_name, art_path in prior_artifacts.items():
            sections.append(f"- `{st_name}`: `{art_path}`")

    if target.stage == "scan":
        sections.extend(
            [
                "",
                "## Stage Objective (Read-Only Scan)",
                "Inspect the repository in this worktree and map the relevant files, entrypoints, callers, schemas, and invariants needed for the task.",
                "Do NOT modify repository source files during Scan. Return a concise, concrete Markdown codebase map.",
            ]
        )
    elif target.stage == "plan":
        sections.extend(
            [
                "",
                "## Stage Objective (Read-Only Architecture & Plan)",
                "Produce an unambiguous, root-cause implementation plan specifying exact files, signatures, dataflow, edge cases, and verification steps.",
                "Do NOT modify repository source files during Plan. Return a structured Markdown architectural plan.",
            ]
        )
    elif target.stage == "implement":
        sections.extend(
            [
                "",
                "## Stage Objective (Implementation in Isolated Worktree)",
                "Implement the task cleanly in this isolated worktree, run targeted local verification tests/checks, and summarize every file edited and verification result.",
            ]
        )
    elif target.stage == "verify":
        sections.extend(
            [
                "",
                "## Stage Objective (Verification & Regression Audit)",
                "Verify the implementation in this worktree against all task requirements and real runtime checks. Report exact pass/fail outputs and any remaining `{errors}`.",
            ]
        )

    sections.append(f"\n(Stage summary artifact will be persisted at `{stage_artifact_path}`.)")
    return "\n".join(sections)


def execute_sandcastle_stage(
    target: SandcastleRoleTarget,
    *,
    prompt: str,
    worktree_path: Path,
    run_dir: Path,
    log_path: Path,
    colab_ctx: Optional[Mapping[str, Any]],
    skill_paths_block: str,
    cancel_event: Optional[threading.Event],
    timeout_sec: Optional[float],
    extra_secrets: Sequence[str] = (),
) -> Dict[str, Any]:
    """
    Executes one Sandcastle stage locally on Mac, routing inference strictly to:
      - `selected`: active Colab endpoint via `scripts/omp_qwen_adapter.py:run_omp_turn(no_skills=True)`
      - `agy`: local `agy` CLI via `platodoom/rsi/agy_runner.py:run_agy_stream_json()`
    """
    t0 = time.monotonic()
    if cancel_event is not None and cancel_event.is_set():
        return {
            "ok": False,
            "cancelled": True,
            "stage": target.stage,
            "role": target.role,
            "backend": target.backend,
            "model": target.model,
            "response": "",
            "error": "Cancelled before stage start",
            "duration_sec": 0.0,
            "artifact_path": "",
            "log_path": str(log_path),
            "endpoint_dropped": False,
        }

    ok = False
    cancelled = False
    response_text = ""
    error_text: Optional[str] = None
    endpoint_dropped = False
    files_modified: List[str] = []

    if target.backend == "selected":
        if not colab_ctx or not str(colab_ctx.get("endpoint_url") or "").strip():
            error_text = "Missing active Colab endpoint context for `selected` role."
        else:
            stage_session_dir = run_dir / "omp-sessions" / target.stage
            stage_agent_dir = run_dir / "omp-agent"
            stage_session_dir.mkdir(parents=True, exist_ok=True)
            stage_agent_dir.mkdir(parents=True, exist_ok=True)

            append_prompt = (
                f"Sandcastle Stage Contract: stage={target.stage}, role={target.role}, read_only={target.read_only}."
            )
            if skill_paths_block:
                append_prompt = f"{append_prompt}\n\n{skill_paths_block}"

            res = run_omp_turn(
                prompt=prompt,
                cwd=worktree_path,
                endpoint_url=str(colab_ctx["endpoint_url"]),
                api_key=str(colab_ctx.get("api_key") or "EMPTY"),
                model_id=str(colab_ctx.get("served_model_id") or target.model),
                context_window=int(colab_ctx.get("max_model_len") or 16384),
                no_session=False,
                session_dir=stage_session_dir,
                tools=list(target.tools),
                auto_approve=True,
                agent_dir=stage_agent_dir,
                verify_endpoint=False,
                gpu_tier=str(colab_ctx.get("gpu_tier") or "auto"),
                live_model_record=colab_ctx.get("live_model_record"),
                enable_preflight_offload=False,
                enable_completion_closeout=False,
                no_skills=True,
                no_rules=False,
                no_lsp=True,
                max_time_sec=timeout_sec,
                cancel_event=cancel_event,
                append_system_prompt=append_prompt,
            )
            ok = bool(res.get("ok"))
            response_text = str(res.get("response") or "")
            error_text = str(res.get("error")).strip() if res.get("error") else None
            files_modified = list(res.get("files_modified") or [])
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                ok = False
                error_text = error_text or "Cancelled by user interrupt"
            elif not ok:
                # Re-probe /v1/models once to classify mid-run Colab tunnel drops fail-fast
                api_key_val = str(colab_ctx.get("api_key") or "")
                probe = probe_colab_qwen_endpoint(
                    str(colab_ctx["endpoint_url"]),
                    api_key=None if api_key_val in ("", "EMPTY") else api_key_val,
                    bearer_token=None if api_key_val in ("", "EMPTY") else api_key_val,
                    timeout_sec=3.0,
                    verify_inference=False,
                )
                if not probe.get("ok"):
                    endpoint_dropped = True
                    error_text = (
                        f"Active Colab endpoint dropped mid-stage ({colab_ctx['endpoint_url']}): "
                        f"{error_text or probe.get('error') or 'unreachable'}"
                    )

    elif target.backend == "agy":
        try:
            agy_res = run_agy_stream_json(
                prompt=prompt,
                model=target.model,
                cwd=worktree_path,
                timeout_sec=timeout_sec,
                cancel_event=cancel_event,
            )
            ok = True
            response_text = str(getattr(agy_res, "response_text", None) or getattr(agy_res, "response", "") or "")
        except AgyExecutionError as exc:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
            if exc.is_quota_exhausted:
                reset_note = f" (reset: {exc.reset_text})" if exc.reset_text else ""
                error_text = f"AGY quota exhausted (429) for model '{target.model}'{reset_note}: {exc}"
            else:
                error_text = f"AGY execution failed for model '{target.model}': {exc}"
        except Exception as exc:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
            error_text = f"AGY stage error for model '{target.model}': {exc}"
    else:
        error_text = f"Unsupported Sandcastle backend '{target.backend}'"

    duration_sec = round(time.monotonic() - t0, 2)

    # Persist stage log (secret-redacted, 0600)
    log_lines = [
        f"stage={target.stage} role={target.role} backend={target.backend} model={target.model}",
        f"ok={ok} cancelled={cancelled} endpoint_dropped={endpoint_dropped} duration_sec={duration_sec}",
    ]
    if error_text:
        log_lines.append(f"error={error_text}")
    if files_modified:
        log_lines.append(f"files_modified={json.dumps(files_modified)}")
    log_lines.append("--- RESPONSE ---")
    log_lines.append(response_text)
    _write_text_0600(log_path, redact_sandcastle_text("\n".join(log_lines) + "\n", extra_secrets=extra_secrets))

    # Persist stage markdown artifact inside the isolated worktree
    artifact_name = _STAGE_DEFINITIONS[target.stage]["artifact_name"]
    artifact_path = worktree_path / "wayfinder" / run_dir.name / artifact_name
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_content = redact_sandcastle_text(
        f"# Sandcastle {target.stage.title()} Artifact ({target.role} — `{target.label()}`)\n\n"
        + (response_text.strip() if response_text.strip() else f"_No text response returned. Error: {error_text or 'none'}_")
        + "\n",
        extra_secrets=extra_secrets,
    )
    artifact_path.write_text(artifact_content, encoding="utf-8")

    return {
        "ok": ok,
        "cancelled": cancelled,
        "stage": target.stage,
        "role": target.role,
        "backend": target.backend,
        "model": target.model,
        "assignment": target.label(),
        "response": response_text,
        "error": redact_sandcastle_text(error_text, extra_secrets=extra_secrets) if error_text else None,
        "duration_sec": duration_sec,
        "artifact_path": str(artifact_path),
        "log_path": str(log_path),
        "files_modified": files_modified,
        "endpoint_dropped": endpoint_dropped,
    }


# ---------------------------------------------------------------------------
# Top-Level Sandcastle Orchestrator
# ---------------------------------------------------------------------------

def _verify_agy_cli_available(env: Optional[Mapping[str, str]] = None) -> str:
    agy_bin = str((env or os.environ).get("AGY_BIN") or "agy").strip() or "agy"
    try:
        proc = subprocess.run(
            [agy_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"AGY CLI binary '{agy_bin}' not found on PATH for requested `agy:` Sandcastle role."
        ) from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise RuntimeError(f"AGY CLI preflight check (`{agy_bin} --version`) failed: {detail}")
    return ((proc.stdout or proc.stderr).strip().splitlines() or ["unknown"])[0]


def run_sandcastle(
    opts: SandcastleOptions,
    *,
    active_session: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    cancel_event: Optional[threading.Event] = None,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> SandcastleRunResult:
    """
    Runs a complete local-Mac isolated-worktree Sandcastle pipeline borrowing the active Colab
    endpoint non-destructively (zero duplicate GPU boot, zero teardown on finish/cancel).
    """
    eff_env = env if env is not None else os.environ
    run_id = opts.run_id or generate_sandcastle_run_id()
    eff_cancel = cancel_event if cancel_event is not None else threading.Event()

    def _emit_progress(event: Dict[str, Any]) -> None:
        if progress_callback is not None:
            try:
                progress_callback(dict(event))
            except Exception:
                pass

    # 1. Verify git repository root locally on Mac
    repo_root = resolve_git_repo_root(opts.workspace_dir)

    # 2. Resolve propagated standalone skill paths (if any)
    resolved_skills = resolve_skill_paths(opts.skill_paths, env=eff_env) if opts.skill_paths else []
    skill_paths_block = format_propagated_skill_paths_block(resolved_skills)

    # 3. Pre-inspect active model name for routing display
    prelim_active_model = (
        opts.explicit_model
        or (str(getattr(active_session, "active_model", None) or "").strip() if active_session is not None else "")
        or str(eff_env.get("PLATODOOM_ACTIVE_MODEL") or eff_env.get("PLATODOOM_MODEL") or "").strip()
        or None
    )
    prelim_targets = resolve_role_routing(opts, active_model=prelim_active_model)
    uses_selected = any(t.backend == "selected" for t in prelim_targets)
    uses_agy = any(t.backend == "agy" for t in prelim_targets)

    # 4. Preflight backends fail-fast BEFORE creating any worktree
    colab_ctx: Optional[Dict[str, Any]] = None
    extra_secrets: List[str] = []
    if uses_selected:
        colab_ctx = resolve_active_colab_context(
            active_session=active_session,
            env=eff_env,
            explicit_endpoint=opts.explicit_endpoint,
            explicit_model=opts.explicit_model,
            verify_live=True,
        )
        api_key_str = str(colab_ctx.get("api_key") or "")
        if api_key_str and api_key_str.upper() != "EMPTY":
            extra_secrets.append(api_key_str)
    if uses_agy:
        _verify_agy_cli_available(env=eff_env)

    # Finalize targets with resolved active model alias
    final_active_model = (colab_ctx or {}).get("model_alias") or prelim_active_model
    targets = resolve_role_routing(opts, active_model=final_active_model)
    role_assignments = {t.stage: t.label() for t in targets}

    run_dir = repo_root / ".sandcastle" / "runs" / run_id
    log_dir = repo_root / ".sandcastle" / "logs"

    if opts.dry_run:
        _emit_progress(
            {
                "event": "dry_run",
                "run_id": run_id,
                "task": opts.task,
                "repo_root": str(repo_root),
                "role_assignments": role_assignments,
                "colab_endpoint": (colab_ctx or {}).get("endpoint_url"),
            }
        )
        return SandcastleRunResult(
            ok=True,
            cancelled=False,
            run_id=run_id,
            status="dry_run",
            branch=f"sandcastle/{run_id}",
            worktree_path=str(repo_root / ".sandcastle" / "worktrees" / f"sandcastle-{run_id}"),
            report_path="",
            log_dir=str(log_dir),
            role_assignments=role_assignments,
            stage_results=[],
            error=None,
        )

    # 5. Acquire isolated borrower lease when reusing active Colab endpoint
    borrower_slug = f"sandcastle-{run_id}"
    lease_acquired = False
    if uses_selected and colab_ctx is not None:
        try:
            l_res = acquire_lease(
                str(colab_ctx["endpoint_url"]),
                session_slug=borrower_slug,
                role="borrower",
                consumer_type="sandcastle",
                model_alias=str(colab_ctx["model_alias"]),
                gpu_tier=str(colab_ctx.get("gpu_tier") or "auto"),
                daemon_session_slug=colab_ctx.get("owner_session_slug"),
                workspace_dir=repo_root,
                env=eff_env,
            )
            lease_acquired = bool(l_res.get("ok", True))
        except Exception:
            lease_acquired = False

    started_at = _utc_now_iso()
    branch_name = f"sandcastle/{run_id}"
    worktree_path: Optional[Path] = None
    stage_results: List[Dict[str, Any]] = []
    prior_artifacts: Dict[str, str] = {}
    blackboard_path = run_dir / "blackboard.jsonl"
    state_path = run_dir / "state.json"
    report_path = ""
    run_status = "running"
    run_error: Optional[str] = None
    seq_counter = 0

    def _persist_state(status_val: str, err_val: Optional[str] = None, completed: bool = False) -> None:
        state_obj = {
            "run_id": run_id,
            "task": opts.task,
            "spec_path": str(opts.spec_path) if opts.spec_path else None,
            "repo_root": str(repo_root),
            "base_ref": opts.base_ref,
            "branch": branch_name,
            "worktree_path": str(worktree_path) if worktree_path else "",
            "status": status_val,
            "role_assignments": role_assignments,
            "skills": resolved_skills,
            "stages": [
                {k: v for k, v in sr.items() if k != "response"}
                for sr in stage_results
            ],
            "started_at": started_at,
            "updated_at": _utc_now_iso(),
            "completed_at": _utc_now_iso() if completed else None,
            "report_path": report_path,
            "log_dir": str(log_dir),
            "colab_endpoint": (colab_ctx or {}).get("endpoint_url"),
            "colab_model": (colab_ctx or {}).get("model_alias"),
            "colab_gpu": (colab_ctx or {}).get("gpu_tier"),
            "error": err_val,
        }
        atomic_write_json(state_path, _redact_payload(state_obj, extra_secrets=extra_secrets), mode=0o600)

    try:
        # 6. Create isolated local Mac git worktree
        branch_name, worktree_path = create_sandcastle_worktree(repo_root, run_id, base_ref=opts.base_ref)
        run_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)

        _persist_state("running")
        seq_counter += 1
        append_blackboard_entry(
            blackboard_path,
            {
                "seq": seq_counter,
                "stage": "init",
                "role": "coordinator",
                "kind": "run_started",
                "content": f"Started Sandcastle run {run_id} on branch {branch_name}",
                "role_assignments": role_assignments,
                "artifact_path": str(worktree_path),
            },
            extra_secrets=extra_secrets,
        )
        _emit_progress(
            {
                "event": "run_started",
                "run_id": run_id,
                "task": opts.task,
                "branch": branch_name,
                "worktree_path": str(worktree_path),
                "role_assignments": role_assignments,
            }
        )

        # 7. Sequential stage execution (scan -> plan -> implement [-> verify])
        for target in targets:
            if eff_cancel.is_set():
                run_status = "cancelled"
                run_error = "Sandcastle run cancelled by user."
                break

            _emit_progress(
                {
                    "event": "stage_started",
                    "run_id": run_id,
                    "stage": target.stage,
                    "role": target.role,
                    "assignment": target.label(),
                }
            )
            prompt = _build_stage_prompt(
                target,
                run_id=run_id,
                task=opts.task,
                spec_path=opts.spec_path,
                worktree_path=worktree_path,
                prior_artifacts=prior_artifacts,
                propagated_skills_block=skill_paths_block,
            )
            stage_log = log_dir / f"sandcastle-{run_id}-{target.stage}.log"
            sr = execute_sandcastle_stage(
                target,
                prompt=prompt,
                worktree_path=worktree_path,
                run_dir=run_dir,
                log_path=stage_log,
                colab_ctx=colab_ctx,
                skill_paths_block=skill_paths_block,
                cancel_event=eff_cancel,
                timeout_sec=opts.per_stage_timeout_sec,
                extra_secrets=extra_secrets,
            )
            stage_results.append(sr)
            if sr.get("artifact_path"):
                prior_artifacts[target.stage] = str(sr["artifact_path"])

            seq_counter += 1
            append_blackboard_entry(
                blackboard_path,
                {
                    "seq": seq_counter,
                    "stage": target.stage,
                    "role": target.role,
                    "kind": "stage_completed" if sr["ok"] else ("stage_cancelled" if sr["cancelled"] else "stage_failed"),
                    "content": sr.get("error") or f"Completed {target.stage} in {sr['duration_sec']}s",
                    "artifact_path": sr.get("artifact_path") or "",
                },
                extra_secrets=extra_secrets,
            )

            _emit_progress(
                {
                    "event": "stage_finished",
                    "run_id": run_id,
                    "stage": target.stage,
                    "role": target.role,
                    "assignment": target.label(),
                    "ok": sr["ok"],
                    "cancelled": sr["cancelled"],
                    "duration_sec": sr["duration_sec"],
                    "error": sr.get("error"),
                    "artifact_path": sr.get("artifact_path"),
                }
            )
            _persist_state("running")

            if sr["cancelled"]:
                run_status = "cancelled"
                run_error = sr.get("error") or "Cancelled by user."
                break
            if not sr["ok"]:
                run_status = "failed"
                run_error = sr.get("error") or f"Stage '{target.stage}' failed."
                break

        if run_status == "running":
            run_status = "completed"

        # 8. Persist summary report inside worktree and commit isolated branch artifacts
        summary_file = worktree_path / "wayfinder" / run_id / "summary.md"
        summary_file.parent.mkdir(parents=True, exist_ok=True)
        summary_lines = [
            f"# Sandcastle Run Summary — `{run_id}`",
            "",
            f"- **Status:** `{run_status}`",
            f"- **Task:** {opts.task}",
            f"- **Isolated Branch:** `{branch_name}`",
            f"- **Isolated Worktree:** `{worktree_path}`",
            f"- **Role Assignments:** `{json.dumps(role_assignments)}`",
            "",
            "## Stages",
        ]
        for sr in stage_results:
            st_lbl = "OK" if sr["ok"] else ("CANCELLED" if sr["cancelled"] else "FAILED")
            summary_lines.append(
                f"- **{sr['stage']}** (`{sr['role']}`, `{sr['assignment']}`): {st_lbl} "
                f"({sr['duration_sec']}s) — artifact: `{sr['artifact_path']}`"
            )
            if sr.get("error"):
                summary_lines.append(f"  - Error: {sr['error']}")
        if run_error:
            summary_lines.extend(["", f"## Failure / Cancellation Detail", run_error])

        summary_file.write_text(
            redact_sandcastle_text("\n".join(summary_lines) + "\n", extra_secrets=extra_secrets),
            encoding="utf-8",
        )
        report_path = str(summary_file)
        commit_sha = _commit_worktree_artifacts(worktree_path, run_id, opts.task)

        _persist_state(run_status, err_val=run_error, completed=True)
        _emit_progress(
            {
                "event": "run_finished",
                "run_id": run_id,
                "status": run_status,
                "branch": branch_name,
                "worktree_path": str(worktree_path),
                "report_path": report_path,
                "commit_sha": commit_sha,
                "error": run_error,
            }
        )

        return SandcastleRunResult(
            ok=(run_status == "completed"),
            cancelled=(run_status == "cancelled"),
            run_id=run_id,
            status=run_status,
            branch=branch_name,
            worktree_path=str(worktree_path),
            report_path=report_path,
            log_dir=str(log_dir),
            role_assignments=role_assignments,
            stage_results=stage_results,
            error=run_error,
        )
    except Exception as exc:
        err_msg = redact_sandcastle_text(str(exc), extra_secrets=extra_secrets)
        if worktree_path is not None:
            try:
                _persist_state("failed", err_val=err_msg, completed=True)
            except Exception:
                pass
        return SandcastleRunResult(
            ok=False,
            cancelled=eff_cancel.is_set(),
            run_id=run_id,
            status="cancelled" if eff_cancel.is_set() else "failed",
            branch=branch_name,
            worktree_path=str(worktree_path) if worktree_path else "",
            report_path=report_path,
            log_dir=str(log_dir),
            role_assignments=role_assignments,
            stage_results=stage_results,
            error=err_msg,
        )
    finally:
        # ALWAYS release ONLY the Sandcastle borrower lease — NEVER tear down active Colab notebook/GPU!
        if lease_acquired and colab_ctx is not None and colab_ctx.get("endpoint_url"):
            try:
                release_lease(
                    str(colab_ctx["endpoint_url"]),
                    session_slug=borrower_slug,
                    env=eff_env,
                )
            except Exception:
                pass


# ---------------------------------------------------------------------------
# CLI / REPL Runner
# ---------------------------------------------------------------------------

def run_sandcastle_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    active_session: Optional[Any] = None,
    output_fn: Optional[Callable[[str], None]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """CLI & REPL entrypoint for `platodoom sandcastle` and `/sandcastle`."""
    def _emit(line: str) -> None:
        if output_fn is not None:
            output_fn(line)
        else:
            print(line, flush=True)

    raw_args = list(argv if argv is not None else sys.argv[1:])
    ws_override = getattr(active_session, "workspace_dir", None) if active_session is not None else None
    try:
        opts = parse_sandcastle_args(raw_args, workspace_dir=ws_override)
    except ValueError as exc:
        _emit(f"[sandcastle] Argument error: {exc}\n\n{get_sandcastle_help_text()}")
        return 2

    if opts.help:
        _emit(get_sandcastle_help_text())
        return 0

    cancel_event = threading.Event()
    prev_signals: Dict[int, Any] = {}
    if threading.current_thread() is threading.main_thread():
        def _on_cancel_signal(signum: int, _frame: Any) -> None:
            if not cancel_event.is_set():
                sig_label = "SIGTERM" if signum == getattr(signal, "SIGTERM", -1) else "Ctrl+C"
                _emit(f"\n[sandcastle] Interrupt received ({sig_label}); stopping active workers cleanly...")
                cancel_event.set()

        for sig_name in ("SIGINT", "SIGTERM"):
            sig_num = getattr(signal, sig_name, None)
            if sig_num is not None:
                try:
                    prev_signals[sig_num] = signal.signal(sig_num, _on_cancel_signal)
                except (ValueError, OSError):
                    pass

    def _progress_cb(ev: Dict[str, Any]) -> None:
        kind = ev.get("event")
        if kind == "dry_run":
            _emit(f"[sandcastle] Dry-run OK (run_id={ev['run_id']})")
            _emit(f"  Task:  {ev['task']}")
            _emit(f"  Roles: {', '.join(f'{k}={v}' for k, v in (ev.get('role_assignments') or {}).items())}")
            if ev.get("colab_endpoint"):
                _emit(f"  Colab: {ev['colab_endpoint']} (reusing active endpoint)")
        elif kind == "run_started":
            _emit(f"[sandcastle] Launched run {ev['run_id']}")
            _emit(f"  Task:     {ev['task']}")
            _emit(f"  Branch:   {ev['branch']}")
            _emit(f"  Worktree: {ev['worktree_path']}")
            _emit(f"  Roles:    {', '.join(f'{k}={v}' for k, v in (ev.get('role_assignments') or {}).items())}")
        elif kind == "stage_started":
            _emit(f"[sandcastle] Stage '{ev['stage']}' ({ev['role']}) -> {ev['assignment']} ...")
        elif kind == "stage_finished":
            status_lbl = "OK" if ev.get("ok") else ("CANCELLED" if ev.get("cancelled") else "FAILED")
            err_tail = f" | error: {ev['error']}" if ev.get("error") else ""
            _emit(
                f"[sandcastle] Stage '{ev['stage']}' {status_lbl} "
                f"({ev.get('duration_sec', 0)}s, {ev.get('assignment')}){err_tail}"
            )
        elif kind == "run_finished":
            _emit(f"[sandcastle] Finished run {ev['run_id']} — status={ev['status']}")
            _emit(f"  Branch:   {ev['branch']}")
            _emit(f"  Worktree: {ev['worktree_path']}")
            if ev.get("report_path"):
                _emit(f"  Report:   {ev['report_path']}")
            if ev.get("error"):
                _emit(f"  Detail:   {ev['error']}")

    try:
        res = run_sandcastle(
            opts,
            active_session=active_session,
            env=env,
            cancel_event=cancel_event,
            progress_callback=_progress_cb,
        )
        if not res.ok and res.error and not res.stage_results:
            _emit(f"[sandcastle] Failed ({res.run_id}): {res.error}")
        if res.cancelled:
            return 130
        return 0 if res.ok else 1
    except Exception as exc:
        _emit(f"[sandcastle] Error: {exc}")
        return 1
    finally:
        for sig_num, prev_handler in prev_signals.items():
            try:
                signal.signal(sig_num, prev_handler)
            except (ValueError, OSError):
                pass


if __name__ == "__main__":
    raise SystemExit(run_sandcastle_cli())
