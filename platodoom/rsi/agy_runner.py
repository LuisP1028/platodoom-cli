"""Local `agy -p --output-format stream-json` runner, quota parser, and transcript archive/cleanup."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from platodoom.rsi.config import RsiPaths, resolve_rsi_paths
from platodoom.rsi.fs_utils import ensure_dir_cached, file_exists

_RESET_IN_RE = re.compile(r"Resets?\s+in\s+((?:\d+h)?(?:\d+m)?(?:\d+s)?)", re.IGNORECASE)
_HOURS_RE = re.compile(r"(\d+)h", re.IGNORECASE)
_MINS_RE = re.compile(r"(\d+)m", re.IGNORECASE)
_SECS_RE = re.compile(r"(\d+)s", re.IGNORECASE)
_QUOTA_TEXT_RE = re.compile(r"RESOURCE_EXHAUSTED|Individual quota reached|\(code 429\)", re.IGNORECASE)
_FENCED_JSON_RE = re.compile(r"^```(?:json)?\s*([\s\S]*?)\s*```$", re.IGNORECASE)
_SANITIZE_SEG_RE = re.compile(r"[^A-Za-z0-9._-]+")

_agy_clean_lock = threading.Lock()

READ_ONLY_DENIED_TOOLS: Tuple[str, ...] = (
    "write_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_to_file",
    "write",
    "edit",
    "apply_patch",
    "delete_file",
)
SHELL_DENIED_TOOLS: Tuple[str, ...] = (
    "run_command",
    "bash",
    "shell",
    "execute_command",
    "terminal",
)


def build_read_only_deny_settings(*, deny_shell: bool = False) -> Dict[str, Any]:
    """Builds AGY tool-denial rules enforcing read-only (and optional shell-free) execution."""
    denied = list(READ_ONLY_DENIED_TOOLS)
    if deny_shell:
        denied.extend(SHELL_DENIED_TOOLS)
    return {"denied_tools": denied, "read_only": True, "deny_shell": bool(deny_shell)}


def build_mcp_deny_settings(
    allowed_servers: Sequence[str],
    all_host_servers: Sequence[str],
) -> Dict[str, Any]:
    """Computes the set of host MCP servers to deny given a per-role allowlist."""
    allow_set = {str(s).strip() for s in (allowed_servers or ()) if str(s).strip()}
    denied = sorted(
        {str(s).strip() for s in (all_host_servers or ()) if str(s).strip() and str(s).strip() not in allow_set}
    )
    return {"allowed_mcp_servers": sorted(allow_set), "denied_mcp_servers": denied}


def prepare_scoped_mcp_workdir(
    work_dir: Path | str,
    allowed_mcp_servers: Sequence[str],
    *,
    raw_host_mcp_configs: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Writes a git-excluded `<work_dir>/.agents/mcp_config.json` (`0o600`) scoped to `allowed_mcp_servers`.

    NEVER mutates `~/.gemini/config/mcp_config.json`. Adds `.agents/` to `.git/info/exclude`
    when `work_dir` is inside a git repo and returns a cleanup callback.
    """
    wd = Path(work_dir).expanduser().resolve()
    ensure_dir_cached(wd)
    agents_dir = wd / ".agents"
    ensure_dir_cached(agents_dir)
    mcp_cfg_path = agents_dir / "mcp_config.json"

    allow_set = {str(s).strip() for s in (allowed_mcp_servers or ()) if str(s).strip()}
    filtered: Dict[str, Any] = {}
    if isinstance(raw_host_mcp_configs, Mapping):
        for name, cfg in raw_host_mcp_configs.items():
            if str(name).strip() in allow_set:
                filtered[str(name).strip()] = cfg

    payload = json.dumps({"mcpServers": filtered}, indent=2, ensure_ascii=False) + "\n"
    mcp_cfg_path.write_text(payload, encoding="utf-8")
    try:
        os.chmod(mcp_cfg_path, 0o600)
    except OSError:
        pass

    # Ensure `.agents/` is excluded from git status without touching tracked .gitignore
    dot_git = wd / ".git"
    git_dir: Optional[Path] = None
    if dot_git.is_dir():
        git_dir = dot_git
    elif dot_git.is_file():
        try:
            raw = dot_git.read_text(encoding="utf-8", errors="replace").strip()
            if raw.lower().startswith("gitdir:"):
                gd = Path(raw.split(":", 1)[1].strip())
                git_dir = gd if gd.is_absolute() else (wd / gd).resolve()
        except OSError:
            git_dir = None
    if git_dir is not None:
        info_dir = git_dir / "info"
        exclude_file = info_dir / "exclude"
        try:
            info_dir.mkdir(parents=True, exist_ok=True)
            existing = exclude_file.read_text(encoding="utf-8") if exclude_file.is_file() else ""
            lines = existing.splitlines()
            if ".agents/" not in lines:
                new_text = (existing.rstrip("\n") + "\n.agents/\n") if existing.strip() else ".agents/\n"
                exclude_file.write_text(new_text, encoding="utf-8")
        except OSError:
            pass

    def _cleanup() -> None:
        try:
            if mcp_cfg_path.is_file():
                mcp_cfg_path.unlink()
            if agents_dir.is_dir() and not any(agents_dir.iterdir()):
                agents_dir.rmdir()
        except OSError:
            pass

    return {
        "mcp_config_path": str(mcp_cfg_path),
        "allowed_servers": sorted(filtered.keys()),
        "cleanup": _cleanup,
    }


def query_agy_usage_json(
    *,
    timeout_sec: float = 8.0,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Queries `agy usage --json` and normalizes quota bucket remaining fractions cleanly."""
    if cancel_event is not None and cancel_event.is_set():
        return None
    eff_paths = paths if paths is not None else resolve_rsi_paths(env=env)
    agy_exe = str(eff_paths.agy_bin)
    if not (os.path.isfile(agy_exe) or shutil.which(agy_exe, path=(env or os.environ).get("PATH"))):
        return None
    try:
        proc = subprocess.run(
            [agy_exe, "usage", "--json"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1.0, float(timeout_sec)),
            env=dict(env) if env is not None else None,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    raw_out = str(proc.stdout or "").strip()
    if not raw_out:
        return None
    try:
        parsed = json.loads(raw_out)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None

    # Normalize buckets -> by_quota_bucket
    buckets_raw = parsed.get("buckets") or parsed.get("models") or parsed.get("quotas") or []
    by_bucket: Dict[str, Dict[str, Any]] = {}
    if isinstance(parsed.get("by_quota_bucket"), dict):
        by_bucket = dict(parsed["by_quota_bucket"])
    elif isinstance(buckets_raw, list):
        for b in buckets_raw:
            if not isinstance(b, dict):
                continue
            model_name = str(b.get("model") or b.get("name") or b.get("bucket") or "gemini")
            bkey = infer_quota_bucket(model_name, "agy")
            frac = b.get("remaining_fraction")
            if frac is None and isinstance(b.get("remaining_percent"), (int, float)):
                frac = float(b["remaining_percent"]) / 100.0
            frac_f = float(frac) if isinstance(frac, (int, float)) else 1.0
            reset_iso = b.get("reset_at_iso") or b.get("reset_at") or b.get("resets_at")
            entry = by_bucket.setdefault(
                bkey,
                {
                    "min_remaining_fraction": frac_f,
                    "exhausted": frac_f <= 0.0,
                    "reset_at_iso": reset_iso if isinstance(reset_iso, str) else None,
                    "buckets": [],
                },
            )
            entry["min_remaining_fraction"] = min(float(entry["min_remaining_fraction"]), frac_f)
            entry["exhausted"] = entry["min_remaining_fraction"] <= 0.0
            if not entry.get("reset_at_iso") and isinstance(reset_iso, str):
                entry["reset_at_iso"] = reset_iso
            entry["buckets"].append(b)
    return {
        "queried_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "by_quota_bucket": by_bucket,
        "raw": parsed,
    }


class AgyExecutionError(RuntimeError):
    """Raised when an `agy -p` stream-json invocation fails, aborts, or hits 429 quota."""

    def __init__(
        self,
        message: str,
        *,
        conversation_id: Optional[str] = None,
        exit_code: Optional[int] = None,
        is_quota_exhausted: bool = False,
        quota_bucket: str = "agy-gemini",
        reset_text: Optional[str] = None,
        reset_wait_sec: Optional[float] = None,
        reset_at_iso: Optional[str] = None,
        agy_error: Optional[Dict[str, Any]] = None,
        read_only_violations: Optional[Sequence[str]] = None,
        mcp_violations: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(message)
        self.conversation_id: Optional[str] = conversation_id
        self.exit_code: Optional[int] = exit_code
        self.is_quota_exhausted: bool = bool(is_quota_exhausted)
        self.quota_bucket: str = quota_bucket
        self.reset_text: Optional[str] = reset_text
        self.reset_wait_sec: Optional[float] = reset_wait_sec
        self.reset_at_iso: Optional[str] = reset_at_iso
        self.agy_error: Optional[Dict[str, Any]] = agy_error
        self.read_only_violations: List[str] = list(read_only_violations or ())
        self.mcp_violations: List[str] = list(mcp_violations or ())


@dataclass
class AgyTurnResult:
    conversation_id: Optional[str]
    status: str
    response_text: str
    structured_output: Any
    duration_seconds: Optional[float]
    usage: Optional[Dict[str, Any]]
    read_only_violations: Tuple[str, ...] = ()
    mcp_violations: Tuple[str, ...] = ()


def _normalize_add_dirs(add_dirs: Sequence[Path | str]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for raw in add_dirs:
        if raw is None:
            continue
        raw_str = str(raw).strip()
        if not raw_str:
            continue
        abs_path = Path(raw_str).expanduser().resolve()
        key = str(abs_path)
        if key in seen:
            continue
        if abs_path.exists():
            seen.add(key)
            out.append(key)
    return out


def infer_quota_bucket(model: str, provider: str = "agy") -> str:
    """Maps (provider, model) into independent quota circuit-breaker buckets."""
    if provider == "hf-api":
        return "hf-api"
    if provider == "gemini-api":
        return "gemini-api"
    if provider == "omp":
        return "colab-omp"
    lower = str(model or "").lower()
    if "claude" in lower or "gpt" in lower:
        return "claude-gpt"
    return "agy-gemini"


def parse_quota_reset_info(text: str) -> Tuple[Optional[str], Optional[float], Optional[str]]:
    """Parses `Resets in 2h15m30s` strings into `(reset_text, reset_wait_sec, reset_at_iso)`."""
    if not isinstance(text, str) or not text:
        return None, None, None
    match = _RESET_IN_RE.search(text)
    if not match or not match.group(1):
        return None, None, None

    reset_text = match.group(1)
    h_m = _HOURS_RE.search(reset_text)
    m_m = _MINS_RE.search(reset_text)
    s_m = _SECS_RE.search(reset_text)
    total_sec = (
        (int(h_m.group(1)) * 3600 if h_m else 0)
        + (int(m_m.group(1)) * 60 if m_m else 0)
        + (int(s_m.group(1)) if s_m else 0)
    )
    if total_sec <= 0:
        return reset_text, None, None

    reset_dt = datetime.now(timezone.utc) + timedelta(seconds=total_sec)
    reset_at_iso = reset_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return reset_text, float(total_sec), reset_at_iso


def _parse_agy_error_json(lines: Sequence[str], stderr_buf: str) -> Optional[Dict[str, Any]]:
    candidates: List[str] = list(lines)
    if stderr_buf:
        for ln in stderr_buf.splitlines():
            trimmed = ln.strip()
            if trimmed.startswith("AGY_ERROR:"):
                candidates.append(trimmed)

    for ln in reversed(candidates):
        if not ln.startswith("AGY_ERROR:"):
            continue
        raw_json = ln[len("AGY_ERROR:") :].strip()
        if not raw_json.startswith("{"):
            continue
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    return None


def _terminate_process_gracefully(proc: subprocess.Popen[str]) -> None:
    """Terminates the child process and its entire POSIX process group cleanly (0 zombie/orphan children)."""
    if proc.poll() is not None:
        return
    pgid: Optional[int] = None
    if os.name == "posix" and hasattr(os, "getpgid") and hasattr(os, "killpg"):
        try:
            pgid = os.getpgid(proc.pid)
        except OSError:
            pgid = None

    try:
        if pgid is not None and pgid > 0:
            os.killpg(pgid, signal.SIGTERM)
        else:
            proc.terminate()
    except OSError:
        try:
            if proc.poll() is None:
                proc.terminate()
        except OSError:
            return

    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.05)

    try:
        if pgid is not None and pgid > 0:
            os.killpg(pgid, signal.SIGKILL)
        if proc.poll() is None:
            proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=2.0)
    except Exception:
        pass


def run_agy_stream_json(
    *,
    prompt: str,
    model: str,
    json_schema: Optional[Union[str, Dict[str, Any]]] = None,
    add_dirs: Sequence[Path | str] = (),
    cwd: Optional[Path | str] = None,
    timeout_sec: Optional[float] = None,
    resume_conversation_id: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
    on_conversation_id: Optional[Callable[[str], None]] = None,
    paths: Optional[RsiPaths] = None,
    read_only: bool = False,
    deny_shell: bool = False,
    allowed_mcp_servers: Optional[Sequence[str]] = None,
    fail_on_read_only_violation: bool = False,
    fail_on_mcp_violation: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> AgyTurnResult:
    """
    Executes one headless `agy -p --output-format stream-json` turn, immediately reporting
    `conversation_id` via `on_conversation_id`, parsing NDJSON output, and classifying 429 quota errors.
    """
    if not isinstance(prompt, str) or not prompt:
        raise ValueError("run_agy_stream_json requires a non-empty prompt")
    if not isinstance(model, str) or not model:
        raise ValueError("run_agy_stream_json requires a non-empty model ID")
    if cancel_event is not None and cancel_event.is_set():
        raise AgyExecutionError(
            "Global run aborted before agy invocation",
            quota_bucket=infer_quota_bucket(model, "agy"),
        )

    eff_paths = paths if paths is not None else resolve_rsi_paths()
    eff_cwd = Path(cwd).expanduser().resolve() if cwd is not None else eff_paths.rsi_home
    ensure_dir_cached(eff_cwd)

    has_timeout = timeout_sec is not None and float(timeout_sec) > 0
    print_timeout_arg = f"{max(10, int(float(timeout_sec)) - 10)}s" if has_timeout else "0s"
    clean_add_dirs = _normalize_add_dirs(add_dirs)

    args: List[str] = [str(eff_paths.agy_bin), "-p", prompt]
    resume_id_clean = str(resume_conversation_id).strip() if resume_conversation_id else ""
    if resume_id_clean:
        args.extend(["--resume", resume_id_clean])
    args.extend(["--model", model, "--output-format", "stream-json"])
    if json_schema is not None:
        schema_str = json_schema if isinstance(json_schema, str) else json.dumps(json_schema)
        args.extend(["--json-schema", schema_str])
    args.extend(["--print-timeout", print_timeout_arg])
    for d in clean_add_dirs:
        args.extend(["--add-dir", d])
    args.extend(["--disable-slash-commands", "--dangerously-skip-permissions"])

    child_env = dict(os.environ)
    if env is not None:
        child_env.update({str(k): str(v) for k, v in env.items()})
    if read_only:
        child_env["AGY_READ_ONLY"] = "1"
    if deny_shell:
        child_env["AGY_DENY_SHELL"] = "1"

    denied_tools_set = set(READ_ONLY_DENIED_TOOLS) if read_only else set()
    if deny_shell:
        denied_tools_set.update(SHELL_DENIED_TOOLS)
    allowed_mcp_set = (
        {str(s).strip() for s in allowed_mcp_servers if str(s).strip()}
        if allowed_mcp_servers is not None
        else None
    )

    proc = subprocess.Popen(
        args,
        cwd=str(eff_cwd),
        env=child_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        start_new_session=(os.name == "posix"),
    )
    assert proc.stdout is not None
    assert proc.stderr is not None

    stderr_parts: List[str] = []

    def _drain_stderr() -> None:
        total = 0
        try:
            for chunk in iter(lambda: proc.stderr.read(4096), ""):  # type: ignore[union-attr]
                if total < 32768:
                    stderr_parts.append(chunk)
                    total += len(chunk)
        except OSError:
            pass

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    done_event = threading.Event()
    abort_reason: List[str] = []

    def _watchdog() -> None:
        deadline = time.monotonic() + float(timeout_sec) if has_timeout else None
        while not done_event.is_set():
            if cancel_event is not None and cancel_event.is_set():
                abort_reason.append("agy execution aborted by cancel signal")
                _terminate_process_gracefully(proc)
                return
            if deadline is not None and time.monotonic() >= deadline:
                abort_reason.append(f"agy call timed out after {timeout_sec}s (model={model})")
                _terminate_process_gracefully(proc)
                return
            done_event.wait(timeout=0.1)

    watchdog_thread: Optional[threading.Thread] = None
    if has_timeout or cancel_event is not None:
        watchdog_thread = threading.Thread(target=_watchdog, daemon=True)
        watchdog_thread.start()

    conversation_id: Optional[str] = resume_id_clean or None
    result_payload: Optional[Dict[str, Any]] = None
    streamed_deltas: List[str] = []
    agy_error_lines: List[str] = []
    ro_violations: List[str] = []
    mcp_violations: List[str] = []

    try:
        for raw_line in proc.stdout:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("AGY_ERROR:") or line.startswith("[agy]"):
                agy_error_lines.append(line)
                continue
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(ev, dict):
                continue

            step_update = ev.get("step_update") if isinstance(ev.get("step_update"), dict) else None
            ev_result = ev.get("result") if isinstance(ev.get("result"), dict) else None

            candidate_id: Optional[str] = None
            if isinstance(ev.get("conversation_id"), str) and ev["conversation_id"].strip():
                candidate_id = ev["conversation_id"].strip()
            elif step_update and isinstance(step_update.get("conversation_id"), str) and step_update["conversation_id"].strip():
                candidate_id = step_update["conversation_id"].strip()
            elif ev_result and isinstance(ev_result.get("conversation_id"), str) and ev_result["conversation_id"].strip():
                candidate_id = ev_result["conversation_id"].strip()

            if candidate_id and not conversation_id:
                conversation_id = candidate_id
                if on_conversation_id is not None:
                    on_conversation_id(conversation_id)

            if ev.get("event") == "step_update" and step_update is not None:
                if step_update.get("step_type") == "agent_response" and isinstance(step_update.get("text_delta"), str):
                    streamed_deltas.append(step_update["text_delta"])
                # Layer 2 live tool-call enforcement
                tool_name = str(
                    step_update.get("tool_name")
                    or (step_update.get("tool_call") or {}).get("name")
                    or ""
                ).strip()
                if tool_name:
                    if tool_name in denied_tools_set:
                        ro_violations.append(tool_name)
                        if fail_on_read_only_violation:
                            abort_reason.append(f"Read-only/deny-shell violation: disallowed tool '{tool_name}'")
                            _terminate_process_gracefully(proc)
                            break
                    if allowed_mcp_set is not None and (tool_name == "call_mcp_tool" or tool_name.startswith("mcp__")):
                        srv = str(
                            step_update.get("server_name")
                            or ((step_update.get("tool_call") or {}).get("args") or {}).get("ServerName")
                            or (tool_name.split("__")[1] if tool_name.startswith("mcp__") and "__" in tool_name[5:] else "")
                        ).strip()
                        if srv and srv not in allowed_mcp_set:
                            mcp_violations.append(f"{srv}:{tool_name}")
                            if fail_on_mcp_violation:
                                abort_reason.append(f"MCP allowlist violation: server '{srv}' not in {sorted(allowed_mcp_set)}")
                                _terminate_process_gracefully(proc)
                                break
            elif ev.get("event") == "result" and ev_result is not None:
                result_payload = ev_result
    finally:
        done_event.set()
        try:
            proc.stdout.close()
        except OSError:
            pass
        exit_code = proc.wait()
        stderr_thread.join(timeout=5.0)
        try:
            proc.stderr.close()
        except OSError:
            pass
        if watchdog_thread is not None:
            watchdog_thread.join(timeout=2.0)

    stderr_buf = "".join(stderr_parts)

    if abort_reason:
        raise AgyExecutionError(
            abort_reason[0],
            conversation_id=conversation_id,
            exit_code=exit_code,
            is_quota_exhausted=False,
            quota_bucket=infer_quota_bucket(model, "agy"),
            read_only_violations=ro_violations,
            mcp_violations=mcp_violations,
        )

    raw_status = (
        str(result_payload.get("status"))
        if (result_payload and result_payload.get("status"))
        else ("SUCCESS" if exit_code == 0 else "ERROR")
    )
    response_text = (
        str(result_payload["response"])
        if (result_payload and isinstance(result_payload.get("response"), str))
        else "".join(streamed_deltas)
    )

    if exit_code != 0 or raw_status == "ERROR":
        detail_parts: List[str] = []
        if result_payload and result_payload.get("error"):
            detail_parts.append(str(result_payload["error"]))
        if result_payload and result_payload.get("finished_reason"):
            detail_parts.append(f"finished_reason={result_payload['finished_reason']}")
        detail_parts.extend(agy_error_lines)
        if stderr_buf.strip():
            detail_parts.append(stderr_buf.strip())
        combined_detail = " | ".join(detail_parts) or "unknown error"

        agy_error = _parse_agy_error_json(agy_error_lines, stderr_buf)
        is_quota_exhausted = bool(
            (agy_error and agy_error.get("status") == "RESOURCE_EXHAUSTED")
            or (agy_error and agy_error.get("error_code") == 429)
            or _QUOTA_TEXT_RE.search(combined_detail)
        )
        reset_source = (
            str(agy_error.get("short_error"))
            if (agy_error and agy_error.get("short_error"))
            else combined_detail
        )
        reset_text, reset_wait_sec, reset_at_iso = parse_quota_reset_info(reset_source)

        raise AgyExecutionError(
            f"agy execution failed (code={exit_code}, model={model}): {combined_detail}",
            conversation_id=conversation_id,
            exit_code=exit_code,
            is_quota_exhausted=is_quota_exhausted,
            quota_bucket=infer_quota_bucket(model, "agy"),
            reset_text=reset_text,
            reset_wait_sec=reset_wait_sec,
            reset_at_iso=reset_at_iso,
            agy_error=agy_error,
        )

    structured_output: Any = (
        result_payload.get("structured_output")
        if (result_payload and "structured_output" in result_payload)
        else None
    )
    if structured_output is None and json_schema is not None and response_text.strip():
        trimmed = response_text.strip()
        fence_match = _FENCED_JSON_RE.match(trimmed)
        candidate_json = fence_match.group(1).strip() if fence_match else trimmed
        try:
            structured_output = json.loads(candidate_json)
        except json.JSONDecodeError:
            structured_output = None

    duration_sec = (
        float(result_payload["duration_seconds"])
        if (result_payload and isinstance(result_payload.get("duration_seconds"), (int, float)))
        else None
    )
    usage = (
        dict(result_payload["usage"])
        if (result_payload and isinstance(result_payload.get("usage"), dict))
        else None
    )

    return AgyTurnResult(
        conversation_id=conversation_id,
        status="SUCCESS",
        response_text=response_text,
        structured_output=structured_output,
        duration_seconds=duration_sec,
        usage=usage,
        read_only_violations=tuple(ro_violations),
        mcp_violations=tuple(mcp_violations),
    )


def _sanitize_archive_segment(raw: str) -> str:
    cleaned = _SANITIZE_SEG_RE.sub("_", str(raw or "unknown")).strip("_")
    return (cleaned or "unknown")[:120]


def archive_and_clean_rsi_conversation(
    *,
    conversation_id: str,
    run_id: str,
    label: str = "rsi",
    logger: Any = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """
    Copies an RSI-spawned Antigravity conversation's native transcript files into
    `~/.rsi/runs/<RUN_ID>/internal-transcripts/<label>__<conversation_id>/` and deletes
    the conversation via `agy conversations clean --yes <id>` plus removes `brain/<id>/`.
    """
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        return {"archived": False, "cleaned": False, "dest_dir": None}

    eff_paths = paths if paths is not None else resolve_rsi_paths()
    clean_id = conversation_id.strip()
    logs_base = eff_paths.brain_dir / clean_id / ".system_generated" / "logs"
    src_transcript = logs_base / "transcript.jsonl"
    src_full = logs_base / "transcript_full.jsonl"

    has_transcript = file_exists(src_transcript)
    has_full = file_exists(src_full)

    archived = False
    dest_dir_str: Optional[str] = None

    if run_id and (has_transcript or has_full):
        dest_dir = (
            eff_paths.runs_dir
            / run_id
            / "internal-transcripts"
            / f"{_sanitize_archive_segment(label)}__{clean_id}"
        )
        dest_dir_str = str(dest_dir)
        try:
            ensure_dir_cached(dest_dir)
            if has_transcript:
                shutil.copy2(src_transcript, dest_dir / "transcript.jsonl")
            if has_full:
                shutil.copy2(src_full, dest_dir / "transcript_full.jsonl")
            archived = True
        except OSError as exc:
            if logger is not None:
                logger.warn(
                    f"[archive] Failed archiving RSI conversation {clean_id} to {dest_dir}; "
                    f"keeping original in Antigravity: {exc}"
                )
            return {"archived": False, "cleaned": False, "dest_dir": dest_dir_str}

    # Serialize `agy conversations clean --yes <id>` across threads
    with _agy_clean_lock:
        try:
            proc = subprocess.run(
                [str(eff_paths.agy_bin), "conversations", "clean", "--yes", clean_id],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            cleaned = proc.returncode == 0
            detail = " | ".join(
                p for p in ((proc.stderr or "").strip(), (proc.stdout or "").strip()) if p
            )
        except OSError as exc:
            cleaned = False
            detail = str(exc)

    if not cleaned:
        if logger is not None:
            logger.warn(f"[archive] agy conversations clean failed for {clean_id}: {detail}")
    elif "/" not in clean_id and "\\" not in clean_id and ".." not in clean_id:
        brain_conv_dir = eff_paths.brain_dir / clean_id
        shutil.rmtree(brain_conv_dir, ignore_errors=True)

    return {"archived": archived, "cleaned": cleaned, "dest_dir": dest_dir_str}
