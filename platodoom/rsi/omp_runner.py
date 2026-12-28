"""Lazy single-VM text-only Colab Qwen4 endpoint lifecycle and `omp` runner for `platodoom rsi`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import secrets
import threading
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from curation.api_client import (
    normalize_colab_endpoint_url,
    probe_colab_health,
    probe_colab_qwen_endpoint,
    resolve_serving_bearer_token,
)
from platodoom.catalog import resolve_model_profile
from platodoom.leases import acquire_lease as acquire_endpoint_lease
from platodoom.leases import release_lease as release_endpoint_lease
from platodoom.rsi.config import DEFAULT_MODEL_ALIAS, SCORER_BUDGET_DEFAULTS, resolve_rsi_paths
from platodoom.rsi.fs_utils import ensure_dir_cached
from platodoom.rsi.state import (
    clear_provider_cooldown,
    is_cold_boot_circuit_open,
    is_provider_in_cooldown,
    record_provider_cooldown,
)
from scripts.omp_qwen_adapter import run_omp_turn
from scripts.provision_colab_serving import (
    ColabColdBootError,
    TERMINAL_COLD_BOOT_ERROR_CODES,
    classify_colab_cold_boot_error,
    discover_warm_colab_endpoints,
)

_ORIG_RUN_OMP_TURN = run_omp_turn

try:
    from platodoom.session import PlatodoomSession
except ImportError:  # Fallback for pre-alias checkouts
    from platodoom.session import PlatoSession as PlatodoomSession  # type: ignore[no-redef]


_ENDPOINT_DROP_MARKERS = (
    "502",
    "503",
    "504",
    "bad gateway",
    "service unavailable",
    "econnrefused",
    "econnreset",
    "enotfound",
    "etimedout",
    "ehostunreach",
    "connection refused",
    "connection reset",
    "connection aborted",
    "connection error",
    "socket hang up",
    "fetch failed",
    "failed to connect",
    "unable to connect",
    "ngrok",
    "trycloudflare",
    "tunnel",
    "unreachable",
    "network error",
    "dns",
)


_RATE_LIMIT_MARKERS = (
    "429",
    "too many requests",
    "rate_limit_exceeded",
    "rate limit exceeded",
    "rate-limit",
    "resource_exhausted",
)


_COLD_BOOT_COALESCE_LOCK = threading.Lock()


def extract_first_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Extracts the first or fenced valid JSON object from free-form LLM output."""
    if not isinstance(text, str) or not text.strip():
        return None
    import json as _json
    import re as _re

    trimmed = text.strip()
    try:
        parsed = _json.loads(trimmed)
        if isinstance(parsed, dict):
            return parsed
    except _json.JSONDecodeError:
        pass

    for m in _re.finditer(r"```(?:json)?\s*([\s\S]*?)\s*```", trimmed, _re.IGNORECASE):
        body = m.group(1).strip()
        if not body.startswith("{"):
            continue
        try:
            parsed = _json.loads(body)
            if isinstance(parsed, dict):
                return parsed
        except _json.JSONDecodeError:
            continue

    # Balanced top-level brace scanner respecting string escapes
    depth = 0
    in_str = False
    esc = False
    start_idx = -1
    last_valid: Optional[Dict[str, Any]] = None
    for i, ch in enumerate(trimmed):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == "{":
            if depth == 0:
                start_idx = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start_idx != -1:
                    candidate = trimmed[start_idx : i + 1]
                    try:
                        parsed = _json.loads(candidate)
                        if isinstance(parsed, dict):
                            last_valid = parsed
                    except _json.JSONDecodeError:
                        pass
                    start_idx = -1
    return last_valid


class EndpointUnreachableError(RuntimeError):
    """Raised when the Colab Qwen4 endpoint or tunnel is unreachable or drops mid-run."""


class TerminalColdBootError(EndpointUnreachableError):
    """Raised when Colab cold-boot fails with a terminal fault (session quota, vLLM mismatch, or expired auth) or when the circuit breaker is open."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "COLAB_SESSION_LIMIT",
        category: str = "session_quota",
        reason: Optional[str] = None,
        circuit_already_open: bool = False,
        recorded_in_state: bool = False,
    ) -> None:
        super().__init__(str(message))
        self.error_code = str(error_code or "COLAB_SESSION_LIMIT").strip()
        self.code = self.error_code
        self.terminal_cold_boot = True
        self.category = str(category or "session_quota").strip()
        self.reason = str(reason if reason is not None else message)
        self.circuit_already_open = bool(circuit_already_open)
        self.recorded_in_state = bool(recorded_in_state)


class ColabModelMismatchError(EndpointUnreachableError):
    """Raised when an explicit non-'active' model conflicts with a live warm Colab session."""

    def __init__(
        self,
        *,
        requested_model: str,
        served_models: Sequence[str],
        endpoint_url: str,
    ) -> None:
        self.requested_model = str(requested_model or "")
        self.served_models = [str(m) for m in served_models if str(m).strip()]
        self.endpoint_url = str(endpoint_url or "")
        super().__init__(
            f"Colab model mismatch at {self.endpoint_url}: requested '{self.requested_model}', "
            f"but live warm session serves {self.served_models} "
            "(refusing to hijack or switch interactive session)."
        )


class ColabVisionMismatchError(RuntimeError):
    """Raised fail-fast at the omp_runner transport boundary when image/vision payload targets a live vision=false endpoint."""

    def __init__(
        self,
        message: str,
        *,
        requested_model: str = "",
        endpoint_url: str = "",
        input_modalities: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(str(message))
        self.code: str = "COLAB_VISION_MISMATCH"
        self.requested_model: str = str(requested_model or "")
        self.endpoint_url: str = str(endpoint_url or "")
        self.input_modalities: List[str] = [
            str(m).strip().lower() for m in (input_modalities or ("text",)) if str(m).strip()
        ] or ["text"]


def _normalize_input_modalities(raw: Any) -> Optional[List[str]]:
    """Normalizes an `input_modalities` / `input` list into deduplicated lowercase tokens, or None if absent/empty."""
    if not isinstance(raw, (list, tuple)):
        return None
    seen: set[str] = set()
    out: List[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        tok = item.strip().lower()
        if not tok or tok in seen:
            continue
        seen.add(tok)
        out.append(tok)
    return out if out else None


def _parse_live_vision_record(
    rec: Mapping[str, Any],
    *,
    vision_keys: Sequence[str] = ("vision",),
) -> Tuple[Optional[bool], Optional[List[str]]]:
    """Parses live vision capability and input_modalities from a single server/session metadata mapping."""
    mods = _normalize_input_modalities(rec.get("input_modalities") or rec.get("input"))
    for vk in vision_keys:
        val = rec.get(vk)
        if isinstance(val, bool):
            if val is False:
                return False, (mods or ["text"])
            if mods is not None and "image" not in mods:
                # Conservative fail-safe when live server omits "image" from explicit input_modalities
                return False, mods
            return True, (mods or ["text", "image"])
    if mods is not None:
        return ("image" in mods), mods
    modality_str = str(rec.get("modality") or "").strip().lower()
    if modality_str in ("multimodal", "vision", "vlm"):
        return True, ["text", "image"]
    return None, None


def extract_live_endpoint_vision(
    live_model_record: Optional[Mapping[str, Any]] = None,
    *,
    health: Optional[Mapping[str, Any]] = None,
    session_meta: Optional[Any] = None,
) -> Tuple[Optional[bool], Optional[List[str]]]:
    """Authoritative SSOT parser for live Colab endpoint vision capability and input modalities.

    Strict precedence:
      1. Live `/v1/models` model record (`live_model_record`)
      2. Live `/health` payload (`health`)
      3. Live session metadata (`session_meta`: mapping or `PlatodoomSession` object, inspecting ONLY
         live server fields `live_model_record`, `health`, `vision`, `warm_vision_enabled`,
         `input_modalities` — NEVER client-requested `enable_vision`).
      4. `(None, None)` when no authoritative live metadata is present.
    """
    if isinstance(live_model_record, Mapping):
        vis, mods = _parse_live_vision_record(live_model_record, vision_keys=("vision",))
        if vis is not None:
            return vis, mods

    if isinstance(health, Mapping):
        vis, mods = _parse_live_vision_record(health, vision_keys=("vision",))
        if vis is not None:
            return vis, mods

    if session_meta is not None:
        meta_map: Optional[Mapping[str, Any]]
        if isinstance(session_meta, Mapping):
            meta_map = session_meta
        else:
            # Read ONLY live server capability attributes — NEVER client-requested `enable_vision`!
            meta_map = {
                k: getattr(session_meta, k, None)
                for k in ("warm_vision_enabled", "vision", "input_modalities", "live_model_record", "health")
            }

        nested_model = meta_map.get("live_model_record")
        if isinstance(nested_model, Mapping):
            vis, mods = _parse_live_vision_record(nested_model, vision_keys=("vision",))
            if vis is not None:
                return vis, mods

        nested_health = meta_map.get("health")
        if isinstance(nested_health, Mapping):
            vis, mods = _parse_live_vision_record(nested_health, vision_keys=("vision",))
            if vis is not None:
                return vis, mods

        vis, mods = _parse_live_vision_record(meta_map, vision_keys=("vision", "warm_vision_enabled"))
        if vis is not None:
            return vis, mods

    return None, None


@dataclass
class EndpointContext:
    endpoint_url: str
    api_key: str
    model_id: str
    served_model_id: str
    gpu_tier: str
    context_window: int
    live_model_record: Optional[Dict[str, Any]]
    session: Any
    reused_warm: bool
    lease_acquired: bool
    agent_dir: Optional[Path] = None
    borrowed_external_session: bool = False
    borrower_lease_slug: Optional[str] = None
    vision_capable: Optional[bool] = None
    input_modalities: Optional[List[str]] = None
    health_metadata: Optional[Dict[str, Any]] = None

    def resolve_live_vision_capable(self) -> Optional[bool]:
        """Returns authoritative live vision boolean if known, or None when unprobed."""
        if isinstance(self.vision_capable, bool):
            return self.vision_capable
        vis, _ = extract_live_endpoint_vision(
            self.live_model_record,
            health=self.health_metadata,
            session_meta=self.session,
        )
        return vis

    def resolve_live_input_modalities(self) -> Optional[List[str]]:
        """Returns authoritative live input_modalities list if known, or None."""
        if isinstance(self.input_modalities, list) and self.input_modalities:
            return list(self.input_modalities)
        _, mods = extract_live_endpoint_vision(
            self.live_model_record,
            health=self.health_metadata,
            session_meta=self.session,
        )
        return mods


@dataclass
class OmpTurnResult:
    ok: bool
    session_id: Optional[str]
    response: str
    reasoning: Optional[str]
    error: Optional[str]
    tool_events: List[Dict[str, Any]]
    files_modified: List[str]
    steps: int
    is_endpoint_drop: bool
    is_rate_limited: bool = False


def resolve_gpu_concurrency(
    gpu_tier: Optional[str],
    explicit_concurrency: Optional[int],
) -> int:
    """
    Resolves remote Colab `omp` concurrency based on GPU KV/GDN headroom:
    - Honors any explicit positive integer override (`>= 1`).
    - Otherwise auto-scales by physical GPU: `6` on `G4`, `4` on `H100`, and `2` on
      all other serving tiers (`A100-80GB`, `A100`, `L4`, `T4`, `v6e-1`, `v5e-1`, `auto`)
      so server-side continuous batching runs concurrently (`peakConcurrent >= 2`) with zero 1-at-a-time lock.
    """
    if explicit_concurrency is not None:
        val = int(explicit_concurrency)
        if val < 1:
            raise ValueError(f"--concurrency must be >= 1; received {explicit_concurrency}")
        return val

    norm = str(gpu_tier or "").strip().upper()
    if norm == "G4":
        return 6
    if norm == "H100":
        return 4
    return 2


def _normalize_add_dirs(add_dirs: Sequence[Path | str]) -> List[Path]:
    seen: set[str] = set()
    out: List[Path] = []
    for raw in add_dirs:
        if raw is None:
            continue
        raw_str = str(raw).strip()
        if not raw_str:
            continue
        p = Path(raw_str).expanduser().resolve()
        key = str(p)
        if key in seen:
            continue
        if p.exists() and p.is_dir():
            seen.add(key)
            out.append(p)
    return out


def _select_served_model(
    model_alias: str,
    hf_repo_id: str,
    served_models: Sequence[str],
    model_details: Dict[str, Dict[str, Any]],
) -> Tuple[str, Optional[Dict[str, Any]]]:
    candidates = [str(m).strip() for m in served_models if str(m).strip()]
    if not candidates:
        return hf_repo_id or model_alias, None

    alias_low = model_alias.lower().split("@", 1)[0]
    repo_low = (hf_repo_id or "").lower()
    for cid in candidates:
        if cid.lower() in (alias_low, repo_low):
            return cid, model_details.get(cid)
    for cid in candidates:
        rec = model_details.get(cid) or {}
        root = str(rec.get("root") or "").lower()
        if root and root in (alias_low, repo_low):
            return cid, rec
    chosen = candidates[0]
    return chosen, model_details.get(chosen)


def _looks_like_transport_error(error_text: Optional[str]) -> bool:
    low = str(error_text or "").lower()
    if not low:
        return False
    return any(marker in low for marker in _ENDPOINT_DROP_MARKERS)


def _looks_like_rate_limit_error(error_text: Optional[str]) -> bool:
    low = str(error_text or "").lower()
    if not low:
        return False
    return any(marker in low for marker in _RATE_LIMIT_MARKERS)


def _check_model_compatibility(
    requested_alias: str,
    served_models: Sequence[str],
    model_details: Mapping[str, Mapping[str, Any]],
) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """Checks whether `requested_alias` matches a live served model without hijacking.

    Returns `(True, matched_served_id, live_record)` when `requested_alias` is `'active'`/`'selected'`
    or matches a live served model ID / catalog `hf_repo_id` / `root`. Otherwise `(False, None, None)`.
    """
    candidates = [str(m).strip() for m in served_models if str(m).strip()]
    if not candidates:
        return False, None, None

    req_clean = str(requested_alias or "").strip()
    req_low = req_clean.lower()
    if req_low in ("", "active", "selected"):
        first = candidates[0]
        rec = model_details.get(first)
        return True, first, (dict(rec) if isinstance(rec, Mapping) else None)

    alias_base = req_low.split("@", 1)[0]
    accepted = {req_low, alias_base}
    try:
        prof = resolve_model_profile(req_clean)
        if isinstance(prof, Mapping):
            for key in ("alias", "hf_repo_id"):
                val = str(prof.get(key) or "").strip().lower()
                if val:
                    accepted.add(val)
    except ValueError:
        pass

    for cid in candidates:
        if cid.lower() in accepted:
            rec = model_details.get(cid)
            return True, cid, (dict(rec) if isinstance(rec, Mapping) else None)
    for cid in candidates:
        rec = model_details.get(cid)
        if isinstance(rec, Mapping):
            root = str(rec.get("root") or "").strip().lower()
            if root and root in accepted:
                return True, cid, dict(rec)
    return False, None, None


class ColabEndpointManager:
    """
    Thread-safe lazy singleton manager that either borrows an active interactive PlatoDoom
    Colab endpoint (zero duplicate GPU boot, non-destructive borrower lease) or attaches/provisions
    at most 1 standalone Colab VM for the selected model, reusing it across Step 2 and Step 3
    and releasing only RSI's lease on exit.
    """

    def __init__(
        self,
        model_alias: str = DEFAULT_MODEL_ALIAS,
        gpu_tier: Optional[str] = None,
        workspace_dir: Path | str = ".",
        logger: Any = None,
        *,
        agent_dir: Optional[Path | str] = None,
        active_session: Optional[Any] = None,
        attached_endpoint: Optional[Mapping[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        auto_provision: bool = True,
        model_explicit: bool = False,
        enable_vision: bool = False,
        consumer_type: str = "rsi",
    ) -> None:
        raw_alias = str(model_alias or "").strip()
        if raw_alias.lower().startswith("selected:"):
            raw_alias = raw_alias.split(":", 1)[1].strip()
        self.model_alias: str = raw_alias or DEFAULT_MODEL_ALIAS
        self.model_explicit: bool = bool(
            model_explicit
            and self.model_alias.lower() not in ("", "active", "selected")
        )
        self.auto_provision: bool = bool(auto_provision)
        self.enable_vision: bool = bool(enable_vision)
        self.consumer_type: str = str(consumer_type or "rsi").strip() or "rsi"
        self.gpu_tier: Optional[str] = str(gpu_tier).strip() if (gpu_tier and str(gpu_tier).strip()) else None
        self.workspace_dir: Path = Path(workspace_dir).expanduser().resolve()
        self.logger: Any = logger
        self.agent_dir: Optional[Path] = (
            Path(agent_dir).expanduser().resolve() if agent_dir is not None else None
        )
        self.active_session: Optional[Any] = active_session
        self.attached_endpoint: Optional[Dict[str, Any]] = (
            dict(attached_endpoint) if isinstance(attached_endpoint, Mapping) else None
        )
        self.env: Optional[Mapping[str, str]] = env
        self._lock = threading.Lock()
        self._endpoint: Optional[EndpointContext] = None
        self._session: Optional[Any] = None

    @property
    def current_endpoint(self) -> Optional[EndpointContext]:
        with self._lock:
            return self._endpoint

    def _clear_stale_unnotified_outage(self) -> None:
        """Clears stale cooldown/circuit-breaker on standalone warm attach without swallowing an unannounced Telegram recovery."""
        try:
            rsi_paths = resolve_rsi_paths(env=self.env)
            cd = is_provider_in_cooldown("platodoom-colab", paths=rsi_paths)
            if (cd.get("outage_active") or cd.get("in_cooldown") or cd.get("circuit_breaker_tripped")) and not cd.get(
                "telegram_notified_at"
            ):
                clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=rsi_paths)
        except Exception:
            pass

    def invalidate(self) -> None:
        """Releases own borrower lease (never interactive GPU) and evicts cached endpoint/session references."""
        with self._lock:
            ctx = self._endpoint
            session = self._session
            self._endpoint = None
            self._session = None
            if ctx is not None and ctx.borrowed_external_session:
                if ctx.borrower_lease_slug:
                    try:
                        release_endpoint_lease(
                            ctx.endpoint_url,
                            session_slug=ctx.borrower_lease_slug,
                            env=self.env,
                        )
                    except Exception as exc:
                        if self.logger is not None:
                            self.logger.warn(f"[colab] RSI borrower invalidate release_lease() warning: {exc}")
                ctx.lease_acquired = False
                return
            eff_sess = ctx.session if ctx is not None else session
            if eff_sess is not None:
                try:
                    eff_sess.release_lease()
                except Exception as exc:
                    if self.logger is not None:
                        self.logger.warn(f"[colab] invalidate release_lease() returned warning: {exc}")
            if ctx is not None:
                ctx.lease_acquired = False

    def _resolve_context_window(
        self,
        *,
        live_model_record: Optional[Mapping[str, Any]],
        session_max_len: Optional[int],
        profile: Optional[Mapping[str, Any]],
    ) -> int:
        if isinstance(live_model_record, Mapping):
            raw_len = live_model_record.get("max_model_len")
            if isinstance(raw_len, (int, float)) and int(raw_len) > 0:
                return int(raw_len)
        if isinstance(session_max_len, (int, float)) and int(session_max_len) > 0:
            return int(session_max_len)
        if isinstance(profile, Mapping):
            prof_len = profile.get("max_model_len")
            if isinstance(prof_len, (int, float)) and int(prof_len) > 0:
                return int(prof_len)
        return int(SCORER_BUDGET_DEFAULTS["DEFAULT_COLAB_CONTEXT_WINDOW"])

    def _hydrate_live_vision_and_gpu(
        self,
        *,
        norm_url: str,
        api_key: str,
        live_model_record: Optional[Mapping[str, Any]],
        probe: Mapping[str, Any],
        raw_gpu_tier: Optional[str],
        session_meta: Any = None,
    ) -> Tuple[Optional[bool], Optional[List[str]], Optional[Dict[str, Any]], str]:
        """Hydrates authoritative live vision capability, modalities, and truthful GPU tier with <=1 /health fallback."""
        health_meta: Optional[Dict[str, Any]] = (
            dict(probe["health"]) if isinstance(probe.get("health"), Mapping) else None
        )
        vis, mods = extract_live_endpoint_vision(
            live_model_record,
            health=health_meta,
            session_meta=session_meta,
        )
        # Zero-extra-roundtrip optimization: only probe /health when /v1/models + session metadata omit vision info
        if vis is None and health_meta is None and norm_url:
            tok = None if api_key in ("", "EMPTY") else api_key
            try:
                h_res = probe_colab_health(
                    norm_url,
                    api_key=tok,
                    bearer_token=tok,
                    timeout_sec=1.5,
                )
                if isinstance(h_res, Mapping) and (h_res.get("ok") or h_res.get("http_status") == 200):
                    health_meta = dict(h_res)
                    vis, mods = extract_live_endpoint_vision(
                        live_model_record,
                        health=health_meta,
                        session_meta=session_meta,
                    )
            except Exception:
                pass

        # Truthful GPU tier upgrade when initial tier is empty / "auto" / "unknown"
        resolved_gpu = str(raw_gpu_tier or "").strip()
        if not resolved_gpu or resolved_gpu.lower() in ("auto", "unknown"):
            candidates: List[Any] = []
            if isinstance(live_model_record, Mapping):
                candidates.extend(
                    (
                        live_model_record.get("gpu_tier"),
                        live_model_record.get("gpu_type"),
                        live_model_record.get("gpu"),
                    )
                )
            candidates.append(probe.get("gpu_tier"))
            if isinstance(health_meta, Mapping):
                candidates.extend(
                    (
                        health_meta.get("gpu_tier"),
                        health_meta.get("gpu_type"),
                        health_meta.get("gpu"),
                    )
                )
            for cand in candidates:
                if isinstance(cand, str) and cand.strip() and cand.strip().lower() not in ("auto", "unknown"):
                    resolved_gpu = cand.strip()
                    break
        if not resolved_gpu:
            resolved_gpu = "auto"

        return vis, mods, health_meta, resolved_gpu

    def _acquire_borrowed_external_locked(
        self,
        *,
        endpoint_url: str,
        bearer_token: Optional[str],
        model_alias: str,
        gpu_tier: str,
        session_max_len: Optional[int],
        hf_repo_id: str,
        owner_session_slug: Optional[str],
        source_session: Any,
        session_meta: Any = None,
    ) -> EndpointContext:
        norm_url = normalize_colab_endpoint_url(endpoint_url)
        if not norm_url:
            raise EndpointUnreachableError("Attached active session has an empty endpoint_url.")

        api_key = resolve_serving_bearer_token(bearer_token=bearer_token)
        requested_target = self.model_alias if self.model_explicit else model_alias
        is_wildcard = str(requested_target or "").strip().lower() in ("", "active", "selected")
        probe = probe_colab_qwen_endpoint(
            norm_url,
            api_key=None if api_key in ("", "EMPTY") else api_key,
            bearer_token=None if api_key in ("", "EMPTY") else api_key,
            expected_model=None,
            timeout_sec=5.0,
            verify_inference=False,
        )
        if not probe.get("ok"):
            detail = str(probe.get("error") or "unreachable")
            raise EndpointUnreachableError(
                f"Active Colab endpoint probe failed at {norm_url}: {detail}"
            )

        served_list = list(probe.get("served_models") or probe.get("models") or [])
        details_map = dict(probe.get("model_details") or {})
        if not is_wildcard and served_list:
            matched, matched_id, live_model_record = _check_model_compatibility(
                requested_target, served_list, details_map
            )
            if not matched:
                raise ColabModelMismatchError(
                    requested_model=requested_target,
                    served_models=served_list,
                    endpoint_url=norm_url,
                )
            served_model_id = matched_id or served_list[0]
        else:
            _, matched_id, live_model_record = _check_model_compatibility(
                "active", served_list, details_map
            )
            served_model_id = matched_id or hf_repo_id or model_alias or "active"

        eff_model_id = (
            served_model_id
            if str(model_alias or "").strip().lower() in ("", "active", "selected")
            else model_alias
        )
        profile: Optional[Dict[str, Any]] = None
        try:
            profile = resolve_model_profile(eff_model_id)
        except ValueError:
            profile = None
        ctx_window = self._resolve_context_window(
            live_model_record=live_model_record,
            session_max_len=session_max_len,
            profile=profile,
        )

        eff_sess_meta = session_meta if session_meta is not None else (
            source_session if source_session is not None else self.attached_endpoint
        )
        live_vis, live_mods, health_meta, resolved_gpu_tier = self._hydrate_live_vision_and_gpu(
            norm_url=norm_url,
            api_key=api_key or "EMPTY",
            live_model_record=live_model_record,
            probe=probe,
            raw_gpu_tier=gpu_tier,
            session_meta=eff_sess_meta,
        )

        borrower_slug = f"platodoom-{self.consumer_type}-{secrets.token_hex(4)}"
        lease_ok = False
        try:
            lease_res = acquire_endpoint_lease(
                norm_url,
                session_slug=borrower_slug,
                role="borrower",
                consumer_type=self.consumer_type,
                model_alias=eff_model_id,
                gpu_tier=resolved_gpu_tier,
                daemon_session_slug=owner_session_slug,
                workspace_dir=self.workspace_dir,
                env=self.env,
            )
            lease_ok = bool(lease_res.get("ok", True))
        except Exception as exc:
            if self.logger is not None:
                self.logger.warn(f"[colab] RSI borrower lease acquisition warning: {exc}")

        eff_agent_dir = self.agent_dir
        if eff_agent_dir is not None:
            ensure_dir_cached(eff_agent_dir)

        ctx = EndpointContext(
            endpoint_url=norm_url,
            api_key=api_key or "EMPTY",
            model_id=eff_model_id,
            served_model_id=served_model_id,
            gpu_tier=resolved_gpu_tier,
            context_window=ctx_window,
            live_model_record=dict(live_model_record) if isinstance(live_model_record, dict) else None,
            session=source_session,
            reused_warm=True,
            lease_acquired=lease_ok,
            agent_dir=eff_agent_dir,
            borrowed_external_session=True,
            borrower_lease_slug=borrower_slug,
            vision_capable=live_vis,
            input_modalities=live_mods,
            health_metadata=health_meta,
        )
        self._endpoint = ctx
        self._clear_stale_unnotified_outage()
        if self.logger is not None:
            self.logger.info(
                f"[colab] Borrowed active Colab endpoint (non-destructive): url={ctx.endpoint_url}, "
                f"model={ctx.model_id}, served_model={ctx.served_model_id}, gpu={ctx.gpu_tier}, "
                f"vision={ctx.vision_capable}, context_window={ctx.context_window}, lease={borrower_slug}"
            )
        return ctx

    def acquire(self, cancel_event: Optional[threading.Event] = None) -> EndpointContext:
        """Borrows an active interactive Colab endpoint if supplied, else attaches/boots 1 standalone VM."""
        with self._lock:
            if self._endpoint is not None:
                return self._endpoint
            if cancel_event is not None and cancel_event.is_set():
                raise EndpointUnreachableError("Run cancelled before acquiring Colab endpoint.")

            # Path 1: Borrow an already-connected interactive PlatoSession directly (zero duplicate GPU boot)
            if self.active_session is not None:
                sess_ep = str(getattr(self.active_session, "endpoint_url", None) or "").strip()
                if not sess_ep:
                    raise EndpointUnreachableError(
                        "Active PlatoDoom session has no connected Colab endpoint. "
                        "Select/boot a model first before running in-session RSI."
                    )
                sess_model = str(
                    getattr(self.active_session, "active_model", None) or self.model_alias
                ).strip()
                sess_gpu = str(
                    getattr(self.active_session, "gpu_tier", None) or self.gpu_tier or "auto"
                ).strip()
                sess_max_len = (
                    getattr(self.active_session, "max_model_len", None)
                    or getattr(self.active_session, "active_context_length", None)
                )
                return self._acquire_borrowed_external_locked(
                    endpoint_url=sess_ep,
                    bearer_token=getattr(self.active_session, "bearer_token", None),
                    model_alias=sess_model,
                    gpu_tier=sess_gpu,
                    session_max_len=int(sess_max_len) if isinstance(sess_max_len, (int, float)) else None,
                    hf_repo_id=str(getattr(self.active_session, "hf_repo_id", None) or ""),
                    owner_session_slug=str(getattr(self.active_session, "session_slug", None) or "") or None,
                    source_session=self.active_session,
                )

            # Path 2: Borrow an explicitly attached endpoint payload (e.g., PLATODOOM_ACTIVE_SESSION_DIR/endpoint.json)
            if isinstance(self.attached_endpoint, dict) and str(self.attached_endpoint.get("endpoint_url") or "").strip():
                att = self.attached_endpoint
                att_model = str(
                    att.get("active_model") or att.get("model_alias") or att.get("model") or self.model_alias
                ).strip()
                att_gpu = str(att.get("gpu_tier") or att.get("gpu_type") or self.gpu_tier or "auto").strip()
                att_max_len = att.get("max_model_len") or att.get("active_context_length")
                return self._acquire_borrowed_external_locked(
                    endpoint_url=str(att.get("endpoint_url") or ""),
                    bearer_token=str(att.get("bearer_token") or att.get("api_key") or "") or None,
                    model_alias=att_model,
                    gpu_tier=att_gpu,
                    session_max_len=int(att_max_len) if isinstance(att_max_len, (int, float)) else None,
                    hf_repo_id=str(att.get("hf_repo_id") or ""),
                    owner_session_slug=str(att.get("session_slug") or att.get("owner_session_slug") or "") or None,
                    source_session=None,
                )

            # Path 3: Standalone RSI lifecycle — warm-GPU borrow FIRST (never hijack/switch)
            warm_res = discover_warm_colab_endpoints(
                repo_dir=self.workspace_dir,
                target_model=self.model_alias,
                required_gpu_tier=self.gpu_tier,
                allow_leased_switch=False,
                probe_timeout_sec=1.2,
                env=dict(self.env) if self.env is not None else None,
            )
            warm_match = warm_res.get("match_type")
            warm_cand = warm_res.get("candidate")
            if warm_match == "exact_model_loaded" and isinstance(warm_cand, dict) and warm_cand.get("endpoint_url"):
                w_models = list(warm_cand.get("resident_models") or [])
                w_model = str(
                    warm_cand.get("active_model")
                    or (w_models[0] if w_models else self.model_alias)
                ).strip()
                w_gpu = str(
                    warm_cand.get("gpu_tier") or warm_cand.get("gpu_type") or self.gpu_tier or "auto"
                ).strip()
                w_max_len = warm_cand.get("max_model_len") or warm_cand.get("active_context_length")
                return self._acquire_borrowed_external_locked(
                    endpoint_url=str(warm_cand["endpoint_url"]),
                    bearer_token=str(warm_cand.get("bearer_token") or warm_cand.get("auth_token") or "") or None,
                    model_alias=w_model if not self.model_explicit else self.model_alias,
                    gpu_tier=w_gpu,
                    session_max_len=int(w_max_len) if isinstance(w_max_len, (int, float)) else None,
                    hf_repo_id=str(warm_cand.get("hf_repo_id") or ""),
                    owner_session_slug=str(
                        warm_cand.get("owner_session_slug") or warm_cand.get("session_slug") or ""
                    ) or None,
                    source_session=None,
                    session_meta=warm_cand,
                )

            mismatched_live = warm_res.get("mismatched_live_endpoints") or []
            leased_others = warm_res.get("leased_other_endpoints") or []
            if (mismatched_live or leased_others) and (
                not self.auto_provision or leased_others or self.model_explicit
            ):
                first_mm = (leased_others or mismatched_live)[0]
                raise ColabModelMismatchError(
                    requested_model=self.model_alias,
                    served_models=list(first_mm.get("resident_models") or []),
                    endpoint_url=str(first_mm.get("endpoint_url") or ""),
                )

            if not self.auto_provision:
                raise EndpointUnreachableError(
                    f"Colab warm-only mode: no compatible warm Colab GPU session is online "
                    f"for '{self.model_alias}' (0 notebooks booted)."
                )

            if cancel_event is not None and cancel_event.is_set():
                raise EndpointUnreachableError("Run cancelled before booting Colab GPU.")

            provision_model = (
                self.model_alias
                if self.model_alias.lower() not in ("", "active", "selected")
                else "qwen3.8-27b"
            )
            # Serialize ONLY cold-boot VM provisioning across parallel managers/threads
            with _COLD_BOOT_COALESCE_LOCK:
                # Re-check warm endpoints inside the coalescing lock so parallel threads reuse a newly booted VM
                recheck_warm = discover_warm_colab_endpoints(
                    repo_dir=self.workspace_dir,
                    target_model=self.model_alias,
                    required_gpu_tier=self.gpu_tier,
                    allow_leased_switch=False,
                    probe_timeout_sec=1.2,
                    env=dict(self.env) if self.env is not None else None,
                )
                rc_cand = recheck_warm.get("candidate")
                if (
                    recheck_warm.get("match_type") == "exact_model_loaded"
                    and isinstance(rc_cand, dict)
                    and rc_cand.get("endpoint_url")
                ):
                    w_models = list(rc_cand.get("resident_models") or [])
                    w_model = str(
                        rc_cand.get("active_model")
                        or (w_models[0] if w_models else self.model_alias)
                    ).strip()
                    w_gpu = str(
                        rc_cand.get("gpu_tier") or rc_cand.get("gpu_type") or self.gpu_tier or "auto"
                    ).strip()
                    w_max_len = rc_cand.get("max_model_len") or rc_cand.get("active_context_length")
                    return self._acquire_borrowed_external_locked(
                        endpoint_url=str(rc_cand["endpoint_url"]),
                        bearer_token=str(rc_cand.get("bearer_token") or rc_cand.get("auth_token") or "") or None,
                        model_alias=w_model if not self.model_explicit else self.model_alias,
                        gpu_tier=w_gpu,
                        session_max_len=int(w_max_len) if isinstance(w_max_len, (int, float)) else None,
                        hf_repo_id=str(rc_cand.get("hf_repo_id") or ""),
                        owner_session_slug=str(
                            rc_cand.get("owner_session_slug") or rc_cand.get("session_slug") or ""
                        ) or None,
                        source_session=None,
                        session_meta=rc_cand,
                    )

                session = PlatodoomSession(
                    model_alias=provision_model,
                    access_mode="workspace-write",
                    workspace_dir=self.workspace_dir,
                    gpu_tier=self.gpu_tier,
                    enable_vision=self.enable_vision,
                    session_type=self.consumer_type,
                    env=dict(self.env) if self.env is not None else None,
                )
                self._session = session

                reused_warm = False
                try:
                    attached = session.try_attach_warm_endpoint(
                        target_model=provision_model,
                        allow_inplace_switch=False,
                    )
                except TypeError:
                    attached = session.try_attach_warm_endpoint(target_model=provision_model)
                if attached and getattr(session, "endpoint_url", None):
                    reused_warm = True
                    if self.logger is not None:
                        self.logger.info(
                            f"[colab] Attached to warm endpoint {session.endpoint_url} "
                            f"(model={provision_model}, gpu={getattr(session, 'gpu_tier', None) or self.gpu_tier or 'auto'})"
                        )
                else:
                    if cancel_event is not None and cancel_event.is_set():
                        raise EndpointUnreachableError("Run cancelled before booting Colab GPU.")
                    rsi_paths = resolve_rsi_paths(env=self.env)
                    cb_state = is_cold_boot_circuit_open("platodoom-colab", paths=rsi_paths)
                    if cb_state.get("open"):
                        cb_code = str(cb_state.get("reason_code") or "COLAB_SESSION_LIMIT")
                        cb_reason = str(
                            cb_state.get("reason")
                            or "Waiting for warm Colab session or /resume (cold-boot circuit breaker open)"
                        )
                        raise TerminalColdBootError(
                            f"Colab cold-boot circuit breaker is open ({cb_code}): {cb_reason}",
                            error_code=cb_code,
                            category="circuit_open",
                            reason=cb_reason,
                            circuit_already_open=True,
                            recorded_in_state=True,
                        )
                    if self.logger is not None:
                        self.logger.info(
                            f"[colab] No compatible warm GPU found; provisioning 1 "
                            f"Colab VM for '{provision_model}' (gpu={self.gpu_tier or 'auto'}, vision={'on' if self.enable_vision else 'off'})..."
                        )
                    try:
                        session.ensure_endpoint(auto_provision=True, headless_launch=True)
                    except EndpointUnreachableError:
                        raise
                    except ColabColdBootError as cb_exc:
                        err_code = str(cb_exc.error_code or "COLAB_PROVISIONING_ERROR").strip()
                        detail = str(cb_exc.reason or cb_exc)
                        is_term = bool(cb_exc.terminal_cold_boot) or (
                            err_code.upper() in TERMINAL_COLD_BOOT_ERROR_CODES
                        )
                        if is_term:
                            record_provider_cooldown(
                                "platodoom-colab",
                                reason=err_code,
                                reason_code=err_code,
                                reason_detail=detail,
                                terminal_cold_boot=True,
                                paths=rsi_paths,
                            )
                            raise TerminalColdBootError(
                                detail,
                                error_code=err_code,
                                category=cb_exc.category or "terminal",
                                reason=detail,
                                circuit_already_open=False,
                                recorded_in_state=True,
                            ) from cb_exc
                        raise EndpointUnreachableError(detail) from cb_exc
                    except Exception as boot_exc:
                        cls = classify_colab_cold_boot_error(
                            str(boot_exc),
                            explicit_error_code=getattr(boot_exc, "error_code", None),
                        )
                        err_code = str(cls.get("error_code") or "COLAB_PROVISIONING_ERROR").strip()
                        is_term = bool(cls.get("terminal_cold_boot")) or (
                            err_code.upper() in TERMINAL_COLD_BOOT_ERROR_CODES
                        )
                        if is_term:
                            record_provider_cooldown(
                                "platodoom-colab",
                                reason=err_code,
                                reason_code=err_code,
                                reason_detail=str(boot_exc),
                                terminal_cold_boot=True,
                                paths=rsi_paths,
                            )
                            raise TerminalColdBootError(
                                str(boot_exc),
                                error_code=err_code,
                                category=str(cls.get("category") or "terminal"),
                                reason=str(boot_exc),
                                circuit_already_open=False,
                                recorded_in_state=True,
                            ) from boot_exc
                        raise EndpointUnreachableError(str(boot_exc)) from boot_exc

            endpoint_url = normalize_colab_endpoint_url(str(getattr(session, "endpoint_url", None) or ""))
            if not endpoint_url:
                raise EndpointUnreachableError(
                    f"Colab session provisioning returned empty endpoint_url for '{self.model_alias}'."
                )

            bearer = getattr(session, "bearer_token", None)
            api_key = resolve_serving_bearer_token(bearer_token=bearer)
            resolved_gpu = str(getattr(session, "gpu_tier", None) or self.gpu_tier or "H100")

            # Single /models probe at run/stage acquisition time (eliminates per-scorer roundtrips)
            probe = probe_colab_qwen_endpoint(
                endpoint_url,
                api_key=None if api_key in ("", "EMPTY") else api_key,
                bearer_token=None if api_key in ("", "EMPTY") else api_key,
                expected_model=self.model_alias,
                timeout_sec=5.0,
                verify_inference=False,
            )
            if not probe.get("ok"):
                try:
                    session.release_lease()
                except Exception:
                    pass
                detail = str(probe.get("error") or "unreachable")
                raise EndpointUnreachableError(
                    f"Colab endpoint probe failed at {endpoint_url}: {detail}"
                )

            served_list = list(probe.get("served_models") or probe.get("models") or [])
            details_map = dict(probe.get("model_details") or {})
            profile: Optional[Dict[str, Any]] = None
            try:
                profile = resolve_model_profile(self.model_alias)
            except ValueError:
                profile = None
            hf_repo_id = str(
                getattr(session, "hf_repo_id", None)
                or (profile.get("hf_repo_id") if profile else None)
                or self.model_alias
            )
            served_model_id, live_model_record = _select_served_model(
                self.model_alias,
                hf_repo_id,
                served_list,
                details_map,
            )

            sess_max_len = (
                getattr(session, "max_model_len", None)
                or getattr(session, "active_context_length", None)
            )
            ctx_window = self._resolve_context_window(
                live_model_record=live_model_record,
                session_max_len=int(sess_max_len) if isinstance(sess_max_len, (int, float)) else None,
                profile=profile,
            )

            eff_agent_dir = self.agent_dir
            if eff_agent_dir is not None:
                ensure_dir_cached(eff_agent_dir)

            live_vis, live_mods, health_meta, resolved_gpu_tier = self._hydrate_live_vision_and_gpu(
                norm_url=endpoint_url,
                api_key=api_key or "EMPTY",
                live_model_record=live_model_record,
                probe=probe,
                raw_gpu_tier=resolved_gpu,
                session_meta=session,
            )

            ctx = EndpointContext(
                endpoint_url=endpoint_url,
                api_key=api_key or "EMPTY",
                model_id=self.model_alias,
                served_model_id=served_model_id,
                gpu_tier=resolved_gpu_tier,
                context_window=ctx_window,
                live_model_record=dict(live_model_record) if isinstance(live_model_record, dict) else None,
                session=session,
                reused_warm=reused_warm,
                lease_acquired=True,
                agent_dir=eff_agent_dir,
                borrowed_external_session=False,
                borrower_lease_slug=None,
                vision_capable=live_vis,
                input_modalities=live_mods,
                health_metadata=health_meta,
            )
            self._endpoint = ctx
            self._clear_stale_unnotified_outage()
            if self.logger is not None:
                self.logger.info(
                    f"[colab] Endpoint ready: url={ctx.endpoint_url}, model={ctx.model_id}, "
                    f"served_model={ctx.served_model_id}, gpu={ctx.gpu_tier}, "
                    f"vision={ctx.vision_capable}, context_window={ctx.context_window}, reused_warm={ctx.reused_warm}"
                )
            return ctx

    def probe_alive(self, timeout_sec: float = 3.0) -> bool:
        """Probes `/models` on the acquired endpoint to detect dropped tunnels or dead Colab VMs."""
        ctx = self.current_endpoint
        if ctx is None:
            return False
        probe = probe_colab_qwen_endpoint(
            ctx.endpoint_url,
            api_key=None if ctx.api_key in ("", "EMPTY") else ctx.api_key,
            bearer_token=None if ctx.api_key in ("", "EMPTY") else ctx.api_key,
            timeout_sec=min(max(float(timeout_sec), 0.2), 5.0),
            verify_inference=False,
        )
        return bool(probe.get("ok"))

    def release(self) -> None:
        """Releases ONLY RSI's own lease; never tears down a borrowed interactive notebook/GPU."""
        with self._lock:
            ctx = self._endpoint
            if ctx is not None and ctx.borrowed_external_session:
                if ctx.borrower_lease_slug:
                    try:
                        release_endpoint_lease(
                            ctx.endpoint_url,
                            session_slug=ctx.borrower_lease_slug,
                            env=self.env,
                        )
                    except Exception as exc:
                        if self.logger is not None:
                            self.logger.warn(f"[colab] RSI borrower release_lease() warning: {exc}")
                ctx.lease_acquired = False
                return

            session = ctx.session if ctx is not None else self._session
            if session is not None:
                try:
                    session.release_lease()
                except Exception as exc:
                    if self.logger is not None:
                        self.logger.warn(f"[colab] release_lease() returned warning: {exc}")
            if ctx is not None:
                ctx.lease_acquired = False


def run_omp_rsi_turn(
    *,
    endpoint: EndpointContext,
    prompt: str,
    cwd: Path | str,
    add_dirs: Sequence[Path | str],
    session_dir: Path | str,
    tools: Sequence[str],
    max_time_sec: Optional[float] = None,
    resume_session_id: Optional[str] = None,
    continue_session: bool = False,
    cancel_event: Optional[threading.Event] = None,
    endpoint_mgr: Optional[ColabEndpointManager] = None,
    agent_dir: Optional[Path | str] = None,
    on_session_id: Optional[Callable[[str], None]] = None,
    vision: bool = False,
    images: Optional[Sequence[Mapping[str, Any]]] = None,
    base_env: Optional[Mapping[str, str]] = None,
    mcp_servers: Optional[Sequence[str]] = None,
    no_extensions: bool = True,
    append_system_prompt: Optional[str] = None,
) -> OmpTurnResult:
    """
    Executes one isolated RSI turn via `scripts/omp_qwen_adapter.py:run_omp_turn()`.
    Enforces ambient isolation, zero Turn-0 offload, zero redundant `/models` probes,
    and re-probes `/models` ONLY on failure to classify endpoint/tunnel drops cleanly.
    """
    if cancel_event is not None and cancel_event.is_set():
        return OmpTurnResult(
            ok=False,
            session_id=resume_session_id,
            response="",
            reasoning=None,
            error="Run cancelled before omp turn dispatch",
            tool_events=[],
            files_modified=[],
            steps=0,
            is_endpoint_drop=False,
        )

    # Defense-in-depth fail-fast guard BEFORE HTTP or omp dispatch
    if (bool(images) or bool(vision)) and endpoint.resolve_live_vision_capable() is False:
        live_mods = endpoint.resolve_live_input_modalities() or ["text"]
        raise ColabVisionMismatchError(
            f"Live Colab endpoint {endpoint.endpoint_url} serving '{endpoint.served_model_id or endpoint.model_id}' "
            f"reports vision=false (input_modalities={live_mods}); "
            "refusing to transmit image/vision payload (0 image bytes sent).",
            requested_model=endpoint.served_model_id or endpoint.model_id,
            endpoint_url=endpoint.endpoint_url,
            input_modalities=live_mods,
        )

    eff_cwd = Path(cwd).expanduser().resolve()
    ensure_dir_cached(eff_cwd)
    eff_session_dir = Path(session_dir).expanduser().resolve()
    ensure_dir_cached(eff_session_dir)
    clean_add_dirs = _normalize_add_dirs(add_dirs)

    eff_agent_dir: Optional[Path] = None
    if agent_dir is not None:
        eff_agent_dir = Path(agent_dir).expanduser().resolve()
        ensure_dir_cached(eff_agent_dir)
    else:
        # Per-worker isolated `.omp-agent` dir eliminates parallel lock contention when concurrency >= 2
        eff_agent_dir = eff_session_dir / ".omp-agent"
        ensure_dir_cached(eff_agent_dir)

    eff_max_time = (
        float(max_time_sec)
        if (max_time_sec is not None and float(max_time_sec) > 0)
        else None
    )

    import os as _os
    import shutil as _shutil

    eff_env = (
        dict(base_env)
        if base_env is not None
        else (
            dict(endpoint_mgr.env)
            if (endpoint_mgr is not None and isinstance(getattr(endpoint_mgr, "env", None), Mapping))
            else dict(_os.environ)
        )
    )
    transport_pref = str(eff_env.get("PLATODOOM_AFK_COLAB_TRANSPORT") or "auto").strip().lower()
    use_http_fallback = (
        run_omp_turn is _ORIG_RUN_OMP_TURN
        and (
            transport_pref == "http"
            or (transport_pref != "omp" and _shutil.which("omp", path=eff_env.get("PATH")) is None)
        )
    )

    if use_http_fallback:
        import json as _json
        import urllib.error as _uerr
        import urllib.request as _ureq

        sid_out = resume_session_id or f"rsi-http-{secrets.token_hex(4)}"
        if on_session_id is not None:
            on_session_id(sid_out)

        url = f"{endpoint.endpoint_url.rstrip('/')}/chat/completions"
        messages: List[Dict[str, Any]] = []
        if append_system_prompt:
            messages.append({"role": "system", "content": str(append_system_prompt)})
        messages.append({"role": "user", "content": prompt})
        body_bytes = _json.dumps(
            {
                "model": endpoint.served_model_id or endpoint.model_id,
                "messages": messages,
                "temperature": 0.0,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if endpoint.api_key and endpoint.api_key != "EMPTY":
            headers["Authorization"] = f"Bearer {endpoint.api_key}"
        req = _ureq.Request(url, data=body_bytes, headers=headers, method="POST")

        ok_http = False
        resp_text = ""
        reasoning_text: Optional[str] = None
        err_text: Optional[str] = None
        try:
            with _ureq.urlopen(req, timeout=eff_max_time) as resp:
                raw_resp = resp.read().decode("utf-8", errors="replace")
            parsed = _json.loads(raw_resp)
            choices = parsed.get("choices") if isinstance(parsed, dict) else None
            if isinstance(choices, list) and choices:
                msg = choices[0].get("message") if isinstance(choices[0], dict) else {}
                if isinstance(msg, dict):
                    content_val = msg.get("content")
                    resp_text = content_val if isinstance(content_val, str) else _json.dumps(content_val)
                    r_val = msg.get("reasoning_content") or msg.get("reasoning")
                    if isinstance(r_val, str) and r_val.strip():
                        reasoning_text = r_val.strip()
                    ok_http = True
            if not ok_http:
                err_text = "Colab HTTP endpoint returned empty choices[]"
        except _uerr.HTTPError as exc:
            try:
                err_body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                err_body = str(exc)
            err_text = f"HTTP {exc.code}: {err_body[:400]}"
        except Exception as exc:
            err_text = str(exc)

        res = {
            "ok": ok_http,
            "session_id": sid_out,
            "response": resp_text,
            "reasoning": reasoning_text,
            "error": err_text,
            "tool_events": [],
            "files_modified": [],
            "steps": 1 if ok_http else 0,
            "exit_code": 0 if ok_http else 1,
        }
    else:
        res = run_omp_turn(
            prompt=prompt,
            cwd=eff_cwd,
            endpoint_url=endpoint.endpoint_url,
            api_key=endpoint.api_key,
            model_id=endpoint.served_model_id or endpoint.model_id,
            context_window=endpoint.context_window,
            no_session=False,
            session_dir=eff_session_dir,
            continue_session=bool(continue_session and not resume_session_id),
            resume_session=resume_session_id,
            tools=list(tools),
            auto_approve=True,
            agent_dir=eff_agent_dir,
            verify_endpoint=False,
            gpu_tier=endpoint.gpu_tier,
            live_model_record=endpoint.live_model_record,
            vision=bool(vision),
            images=list(images) if images else None,
            mcp_servers=list(mcp_servers) if mcp_servers is not None else None,
            disable_mcp=(mcp_servers is not None and len(mcp_servers) == 0),
            enable_preflight_offload=False,
            enable_completion_closeout=False,
            add_dirs=clean_add_dirs,
            no_skills=True,
            no_rules=True,
            no_context_files=True,
            no_extensions=bool(no_extensions),
            no_lsp=True,
            max_time_sec=eff_max_time,
            cancel_event=cancel_event,
            base_env=dict(base_env) if base_env is not None else None,
            append_system_prompt=append_system_prompt,
        )

    ok = bool(res.get("ok"))
    session_id_raw = res.get("session_id")
    session_id = str(session_id_raw).strip() if session_id_raw else resume_session_id
    if session_id and on_session_id is not None:
        on_session_id(session_id)
    response = str(res.get("response") or "")
    reasoning = res.get("reasoning") if isinstance(res.get("reasoning"), str) else None
    error = str(res.get("error")).strip() if res.get("error") else None
    tool_events = list(res.get("tool_events") or [])
    files_modified = list(res.get("files_modified") or [])
    steps = int(res.get("steps") or 0)

    is_rate_limited = bool(not ok and _looks_like_rate_limit_error(error))

    exit_code = int(res.get("exit_code") or 0)
    if not ok and not is_rate_limited and exit_code != 2 and not (cancel_event is not None and cancel_event.is_set()):
        should_probe = _looks_like_transport_error(error) or (not tool_events and not response.strip())
        if should_probe:
            alive = (
                endpoint_mgr.probe_alive(timeout_sec=3.0)
                if endpoint_mgr is not None
                else bool(
                    probe_colab_qwen_endpoint(
                        endpoint.endpoint_url,
                        api_key=None if endpoint.api_key in ("", "EMPTY") else endpoint.api_key,
                        bearer_token=None if endpoint.api_key in ("", "EMPTY") else endpoint.api_key,
                        timeout_sec=3.0,
                        verify_inference=False,
                    ).get("ok")
                )
            )
            if not alive:
                raise EndpointUnreachableError(
                    f"Colab endpoint {endpoint.endpoint_url} became unreachable mid-turn: "
                    f"{error or 'probe failed'}"
                )

    return OmpTurnResult(
        ok=ok,
        session_id=session_id,
        response=response,
        reasoning=reasoning,
        error=error,
        tool_events=tool_events,
        files_modified=files_modified,
        steps=steps,
        is_endpoint_drop=False,
        is_rate_limited=is_rate_limited,
    )
