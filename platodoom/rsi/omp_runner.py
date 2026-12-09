"""Lazy single-VM text-only Colab Qwen4 endpoint lifecycle and `omp` runner for `platodoom rsi`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from curation.api_client import (
    normalize_colab_endpoint_url,
    probe_colab_qwen_endpoint,
    resolve_serving_bearer_token,
)
from platodoom.catalog import resolve_model_profile
from platodoom.rsi.fs_utils import ensure_dir_cached
from scripts.omp_qwen_adapter import run_omp_turn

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


class EndpointUnreachableError(RuntimeError):
    """Raised when the Colab Qwen4 endpoint or tunnel is unreachable or drops mid-run."""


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


def resolve_gpu_concurrency(
    gpu_tier: Optional[str],
    explicit_concurrency: Optional[int],
) -> int:
    """
    Resolves remote Colab `omp` concurrency based on GPU KV/GDN headroom:
    - Honors any explicit positive integer override (`>= 1`).
    - Otherwise auto-scales by physical GPU: `6` on `G4` (96 GB, nvfp4 KV),
      `4` on `H100` (80 GB, nvfp4 KV), and `2` on `A100-80GB` (80 GB, bf16 KV).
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
    if norm in ("A100-80GB", "A100_80GB"):
        return 2
    return 1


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


class ColabEndpointManager:
    """
    Thread-safe lazy singleton manager that attaches to an existing warm Qwen4 endpoint or
    provisions at most 1 text-only (`enable_vision=False`) Colab Qwen4 GPU VM per run,
    reusing it across Step 2 and Step 3 and releasing only this run's lease on exit.
    """

    def __init__(
        self,
        model_alias: str,
        gpu_tier: Optional[str],
        workspace_dir: Path | str,
        logger: Any = None,
        *,
        agent_dir: Optional[Path | str] = None,
    ) -> None:
        self.model_alias: str = str(model_alias or "qwen4-35b-official").strip()
        self.gpu_tier: Optional[str] = str(gpu_tier).strip() if (gpu_tier and str(gpu_tier).strip()) else None
        self.workspace_dir: Path = Path(workspace_dir).expanduser().resolve()
        self.logger: Any = logger
        self.agent_dir: Optional[Path] = (
            Path(agent_dir).expanduser().resolve() if agent_dir is not None else None
        )
        self._lock = threading.Lock()
        self._endpoint: Optional[EndpointContext] = None
        self._session: Optional[Any] = None

    @property
    def current_endpoint(self) -> Optional[EndpointContext]:
        with self._lock:
            return self._endpoint

    def acquire(self, cancel_event: Optional[threading.Event] = None) -> EndpointContext:
        """Lazily attaches to a warm compatible GPU or boots 1 text-only Qwen4 VM once per run."""
        with self._lock:
            if self._endpoint is not None:
                return self._endpoint
            if cancel_event is not None and cancel_event.is_set():
                raise EndpointUnreachableError("Run cancelled before acquiring Colab Qwen4 endpoint.")

            session = PlatodoomSession(
                model_alias=self.model_alias,
                access_mode="workspace-write",
                workspace_dir=self.workspace_dir,
                gpu_tier=self.gpu_tier,
                enable_vision=False,
                session_type="rsi",
            )
            self._session = session

            reused_warm = False
            attached = session.try_attach_warm_endpoint(target_model=self.model_alias)
            if attached and getattr(session, "endpoint_url", None):
                reused_warm = True
                if self.logger is not None:
                    self.logger.info(
                        f"[colab] Attached to warm Qwen4 endpoint {session.endpoint_url} "
                        f"(gpu={getattr(session, 'gpu_tier', None) or self.gpu_tier or 'auto'}, vision=off)"
                    )
            else:
                if cancel_event is not None and cancel_event.is_set():
                    raise EndpointUnreachableError("Run cancelled before booting Colab Qwen4 GPU.")
                if self.logger is not None:
                    self.logger.info(
                        f"[colab] No compatible warm Qwen4 GPU found; provisioning 1 text-only "
                        f"Colab VM for '{self.model_alias}' (gpu={self.gpu_tier or 'auto'}, vision=off)..."
                    )
                session.ensure_endpoint(auto_provision=True, headless_launch=True)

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
                    f"Colab Qwen4 endpoint probe failed at {endpoint_url}: {detail}"
                )

            served_list = list(probe.get("served_models") or probe.get("models") or [])
            details_map = dict(probe.get("model_details") or {})
            profile = resolve_model_profile(self.model_alias)
            hf_repo_id = str(getattr(session, "hf_repo_id", None) or profile.get("hf_repo_id") or self.model_alias)
            served_model_id, live_model_record = _select_served_model(
                self.model_alias,
                hf_repo_id,
                served_list,
                details_map,
            )

            ctx_window = 0
            if isinstance(live_model_record, dict):
                raw_len = live_model_record.get("max_model_len")
                if isinstance(raw_len, (int, float)) and int(raw_len) > 0:
                    ctx_window = int(raw_len)
            if ctx_window <= 0:
                prof_len = profile.get("max_model_len")
                ctx_window = int(prof_len) if isinstance(prof_len, (int, float)) and int(prof_len) > 0 else 1048576

            eff_agent_dir = self.agent_dir
            if eff_agent_dir is not None:
                ensure_dir_cached(eff_agent_dir)

            ctx = EndpointContext(
                endpoint_url=endpoint_url,
                api_key=api_key or "EMPTY",
                model_id=self.model_alias,
                served_model_id=served_model_id,
                gpu_tier=resolved_gpu,
                context_window=ctx_window,
                live_model_record=dict(live_model_record) if isinstance(live_model_record, dict) else None,
                session=session,
                reused_warm=reused_warm,
                lease_acquired=True,
                agent_dir=eff_agent_dir,
            )
            self._endpoint = ctx
            if self.logger is not None:
                self.logger.info(
                    f"[colab] Qwen4 endpoint ready: url={ctx.endpoint_url}, served_model={ctx.served_model_id}, "
                    f"gpu={ctx.gpu_tier}, context_window={ctx.context_window}, reused_warm={ctx.reused_warm}"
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
        """Releases ONLY this run's lease; keeps the warm Colab Qwen4 GPU VM alive."""
        with self._lock:
            ctx = self._endpoint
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

    eff_cwd = Path(cwd).expanduser().resolve()
    ensure_dir_cached(eff_cwd)
    eff_session_dir = Path(session_dir).expanduser().resolve()
    ensure_dir_cached(eff_session_dir)
    clean_add_dirs = _normalize_add_dirs(add_dirs)

    eff_agent_dir: Optional[Path] = None
    if agent_dir is not None:
        eff_agent_dir = Path(agent_dir).expanduser().resolve()
        ensure_dir_cached(eff_agent_dir)
    elif endpoint.agent_dir is not None:
        eff_agent_dir = endpoint.agent_dir
        ensure_dir_cached(eff_agent_dir)

    eff_max_time = (
        float(max_time_sec)
        if (max_time_sec is not None and float(max_time_sec) > 0)
        else None
    )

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
        vision=False,
        enable_preflight_offload=False,
        enable_completion_closeout=False,
        add_dirs=clean_add_dirs,
        no_skills=True,
        no_rules=True,
        no_context_files=True,
        no_extensions=True,
        no_lsp=True,
        max_time_sec=eff_max_time,
        cancel_event=cancel_event,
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

    exit_code = int(res.get("exit_code") or 0)
    if not ok and exit_code != 2 and not (cancel_event is not None and cancel_event.is_set()):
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
                    f"Colab Qwen4 endpoint {endpoint.endpoint_url} became unreachable mid-turn: "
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
    )
