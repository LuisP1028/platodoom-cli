"""Native Python Sandcastle Blackboard HTTP server, atomic ledger, and CLI shim.

Implements the exact 8-endpoint Blackboard protocol (`finding`, `request`, `claim`,
`reply`, `read`, `wait-request`, `wait-scanners`, `done`) with `409 FILE_CLAIM_CONFLICT`,
`409 TARGET_DISABLED_UNFULFILLABLE`, and `409 REJECTED_OBLIGATIONS`, crash-safe NDJSON
append log, debounced atomic `0o600` JSON snapshot, and `.sandcastle/bin/blackboard` CLI shim.
"""

from __future__ import annotations

import datetime as _dt
import http.client
import json
import os
import shlex
import stat
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.afk.local_watchers import resolve_git_dirs
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json

REQUIRED_SHIM_NAMES: Tuple[str, ...] = ("blackboard", "context-manifest")
REQUIRED_SHIM_MODE: int = (
    stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH
)
_SHIM_BOOTSTRAP_LOCK = threading.RLock()


class HarnessBootstrapError(RuntimeError):
    """Fail-fast typed infrastructure error when Sandcastle harness shims cannot be materialized or verified."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "HARNESS_BOOTSTRAP_ERROR",
        repo_dir: Optional[str] = None,
        missing_or_invalid: Sequence[str] = (),
    ) -> None:
        eff_code = str(code or "HARNESS_BOOTSTRAP_ERROR").strip() or "HARNESS_BOOTSTRAP_ERROR"
        clean_msg = str(message or "").strip()
        if eff_code not in clean_msg:
            clean_msg = f"[{eff_code}] {clean_msg}" if clean_msg else f"[{eff_code}] Harness bootstrap failed"
        super().__init__(clean_msg)
        self.code: str = eff_code
        self.repo_dir: Optional[str] = str(repo_dir) if repo_dir is not None else None
        self.missing_or_invalid: List[str] = [str(item) for item in (missing_or_invalid or ())]


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class _BlackboardHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class BlackboardServer:
    """Thread-safe local HTTP Blackboard coordinating parallel Sandcastle stage agents."""

    def __init__(
        self,
        *,
        run_id: str,
        participants: Sequence[str],
        conditional_agents: Sequence[str] = (),
        log_dir: Path | str,
        on_wake_conditional: Optional[Callable[[str], None]] = None,
        stage_name: str = "stage",
    ) -> None:
        self.run_id = str(run_id).strip()
        self.stage_name = str(stage_name or "stage").strip()
        self.participants: List[str] = list(dict.fromkeys(str(p).strip() for p in participants if str(p).strip()))
        self.conditional_agents: Set[str] = {str(c).strip() for c in conditional_agents if str(c).strip()}
        self.log_dir = Path(log_dir).expanduser().resolve()
        ensure_dir_cached(self.log_dir)
        self.events_path = self.log_dir / f"{self.run_id}-{self.stage_name}-events.ndjson"
        self.snapshot_path = self.log_dir / f"{self.run_id}-{self.stage_name}-blackboard.json"
        self._on_wake_conditional = on_wake_conditional

        self._cond = threading.Condition(threading.RLock())
        self._seq: int = 0
        self._entries: List[Dict[str, Any]] = []
        self._requests: Dict[str, Dict[str, Any]] = {}
        self._file_claims: Dict[str, str] = {}  # normalized scope -> owner agent
        self._agent_last_read: Dict[str, int] = {p: 0 for p in self.participants}
        self._agent_status: Dict[str, str] = {
            p: ("dormant" if p in self.conditional_agents else "active") for p in self.participants
        }
        self._woken_conditionals: Set[str] = set()
        self._closed = False
        self._server: Optional[_BlackboardHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.url: str = ""
        self.port: int = 0

    def start(self) -> str:
        if self._server is not None:
            return self.url
        board = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, payload: Mapping[str, Any]) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _read_json_body(self) -> Dict[str, Any]:
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                    return parsed if isinstance(parsed, dict) else {}
                except json.JSONDecodeError:
                    return {}

            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlsplit(self.path)
                qs = urllib.parse.parse_qs(parsed.query)
                agent = str((qs.get("agent") or [""])[0]).strip()
                if parsed.path == "/api/read":
                    since = int((qs.get("since") or ["0"])[0] or "0")
                    wait = str((qs.get("wait") or ["0"])[0]).lower() in ("1", "true", "yes")
                    timeout = float((qs.get("timeout") or ["15"])[0] or "15")
                    status, body = board.handle_read(agent=agent, since=since, wait=wait, timeout_sec=timeout)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/wait-request":
                    timeout = float((qs.get("timeout") or ["30"])[0] or "30")
                    status, body = board.handle_wait_request(agent=agent, timeout_sec=timeout)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/wait-scanners":
                    timeout = float((qs.get("timeout") or ["30"])[0] or "30")
                    status, body = board.handle_wait_scanners(agent=agent, timeout_sec=timeout)
                    self._send_json(status, body)
                    return
                self._send_json(404, {"error": f"Unknown endpoint {parsed.path}"})

            def do_POST(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlsplit(self.path)
                payload = self._read_json_body()
                if parsed.path == "/api/finding":
                    status, body = board.handle_finding(payload)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/request":
                    status, body = board.handle_request(payload)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/claim":
                    status, body = board.handle_claim(payload)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/reply":
                    status, body = board.handle_reply(payload)
                    self._send_json(status, body)
                    return
                if parsed.path == "/api/done":
                    status, body = board.handle_done(payload)
                    self._send_json(status, body)
                    return
                self._send_json(404, {"error": f"Unknown endpoint {parsed.path}"})

        self._server = _BlackboardHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = int(self._server.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}"
        self._persist_snapshot_locked()
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.1},
            name=f"platodoom-blackboard-{self.run_id[:12]}",
            daemon=True,
        )
        self._thread.start()
        return self.url

    def stop(self) -> None:
        with self._cond:
            self._closed = True
            self._persist_snapshot_locked()
            self._cond.notify_all()
        srv = self._server
        self._server = None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass
        t = self._thread
        self._thread = None
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=2.0)

    def mark_agent_finished(self, agent: str, status: str = "done") -> None:
        with self._cond:
            self._agent_status[agent] = status
            self._persist_snapshot_locked()
            self._cond.notify_all()

    def _append_entry_locked(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        self._seq += 1
        rec = {
            "seq": self._seq,
            "timestamp": _utc_now_iso(),
            **entry,
        }
        self._entries.append(rec)
        try:
            ensure_dir_cached(self.log_dir)
            with open(self.events_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            try:
                os.chmod(self.events_path, 0o600)
            except OSError:
                pass
        except OSError:
            pass
        self._persist_snapshot_locked()
        self._cond.notify_all()
        return rec

    def _persist_snapshot_locked(self) -> None:
        snapshot = {
            "version": 1,
            "run_id": self.run_id,
            "stage": self.stage_name,
            "updated_at": _utc_now_iso(),
            "last_seq": self._seq,
            "participants": list(self.participants),
            "peers": dict(self._agent_status),
            "file_claims": dict(self._file_claims),
            "requests": list(self._requests.values()),
            "entries": list(self._entries),
        }
        try:
            write_atomic_json(self.snapshot_path, snapshot, fsync_dir=False, mode=0o600)
        except OSError:
            pass

    def _open_requests_for_locked(self, agent: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for req in self._requests.values():
            if req.get("status") in ("open", "claimed") and req.get("target") in (agent, "all"):
                if req.get("sender") != agent:
                    out.append(dict(req))
        return out

    def _unread_delta_locked(self, agent: str, since: Optional[int] = None) -> List[Dict[str, Any]]:
        cursor = self._agent_last_read.get(agent, 0) if since is None else max(0, int(since))
        return [dict(e) for e in self._entries if int(e["seq"]) > cursor]

    def _envelope_locked(self, *, agent: str, status: str, message: str = "", published: Optional[Dict[str, Any]] = None, since: Optional[int] = None) -> Dict[str, Any]:
        delta = self._unread_delta_locked(agent, since=since)
        if agent:
            self._agent_last_read[agent] = self._seq
        return {
            "run_id": self.run_id,
            "agent": agent,
            "last_seq": self._seq,
            "status": status,
            "message": message,
            "peers": dict(self._agent_status),
            "published": published,
            "requests_targeting_you": self._open_requests_for_locked(agent) if agent else [],
            "delta": delta,
        }

    def handle_finding(self, payload: Mapping[str, Any]) -> Tuple[int, Dict[str, Any]]:
        agent = str(payload.get("agent") or "unknown").strip()
        text = str(payload.get("message") or payload.get("text") or "").strip()
        if not text:
            return 400, {"error": "finding message is required"}
        with self._cond:
            if agent and agent not in self._agent_status:
                self._agent_status[agent] = "active"
            pub = self._append_entry_locked(
                {"type": "finding", "sender": agent, "target": "all", "body": text}
            )
            return 200, self._envelope_locked(agent=agent, status="PUBLISHED_FINDING", published=pub)

    def handle_request(self, payload: Mapping[str, Any]) -> Tuple[int, Dict[str, Any]]:
        agent = str(payload.get("agent") or "unknown").strip()
        target = str(payload.get("target") or "").strip()
        text = str(payload.get("message") or payload.get("text") or "").strip()
        if not target or not text:
            return 400, {"error": "request requires target and message"}

        wake_target: Optional[str] = None
        with self._cond:
            if target != "all" and target not in self._agent_status:
                return 409, {
                    "code": "TARGET_DISABLED_UNFULFILLABLE",
                    "error": f"Target agent '{target}' is disabled or not part of this stage ({sorted(self._agent_status.keys())}).",
                    "peers": dict(self._agent_status),
                }
            req_id = f"req-{len(self._requests) + 1}"
            req_rec = {
                "request_id": req_id,
                "sender": agent,
                "target": target,
                "body": text,
                "status": "open",
                "claimed_by": None,
                "reply": None,
                "created_at": _utc_now_iso(),
            }
            self._requests[req_id] = req_rec
            pub = self._append_entry_locked(
                {
                    "type": "request",
                    "request_id": req_id,
                    "sender": agent,
                    "target": target,
                    "body": text,
                }
            )
            if target in self.conditional_agents and target not in self._woken_conditionals:
                self._woken_conditionals.add(target)
                self._agent_status[target] = "active"
                wake_target = target
            env = self._envelope_locked(
                agent=agent,
                status="PUBLISHED_REQUEST",
                message=f"Created request {req_id} -> {target}",
                published=pub,
            )
            env["request_id"] = req_id

        if wake_target and callable(self._on_wake_conditional):
            try:
                self._on_wake_conditional(wake_target)
            except Exception:
                pass
        return 200, env

    def handle_claim(self, payload: Mapping[str, Any]) -> Tuple[int, Dict[str, Any]]:
        agent = str(payload.get("agent") or "unknown").strip()
        scope_or_req = str(payload.get("scope") or payload.get("request_id") or payload.get("target") or "").strip()
        if not scope_or_req:
            return 400, {"error": "claim requires scope or request_id"}

        with self._cond:
            # 1. Request claim
            if scope_or_req in self._requests:
                req = self._requests[scope_or_req]
                if req.get("status") == "replied":
                    return 409, {"code": "REQUEST_ALREADY_CLOSED", "error": f"Request {scope_or_req} is already replied."}
                if req.get("claimed_by") and req["claimed_by"] != agent:
                    return 409, {
                        "code": "REQUEST_ALREADY_CLAIMED",
                        "error": f"Request {scope_or_req} already claimed by {req['claimed_by']}",
                    }
                req["status"] = "claimed"
                req["claimed_by"] = agent
                pub = self._append_entry_locked(
                    {"type": "claim", "sender": agent, "target": req["sender"], "request_id": scope_or_req, "body": f"Claimed {scope_or_req}"}
                )
                return 200, self._envelope_locked(agent=agent, status="CLAIMED_REQUEST", published=pub)

            # 2. Exclusive file/scope claim (supports comma-separated scopes)
            items = [s.strip().strip("/") for s in scope_or_req.split(",") if s.strip()]
            conflicts: List[str] = []
            for item in items:
                owner = self._file_claims.get(item)
                if owner and owner != agent:
                    conflicts.append(f"{item} (owned by {owner})")
            if conflicts:
                return 409, {
                    "code": "FILE_CLAIM_CONFLICT",
                    "error": f"File/scope claim conflict: {', '.join(conflicts)}",
                    "conflicts": conflicts,
                    "file_claims": dict(self._file_claims),
                }
            for item in items:
                self._file_claims[item] = agent
            pub = self._append_entry_locked(
                {"type": "claim", "sender": agent, "target": "all", "body": scope_or_req}
            )
            return 200, self._envelope_locked(
                agent=agent,
                status="CLAIMED_SCOPE",
                message=f"Claimed scope '{scope_or_req}'.",
                published=pub,
            )

    def handle_reply(self, payload: Mapping[str, Any]) -> Tuple[int, Dict[str, Any]]:
        agent = str(payload.get("agent") or "unknown").strip()
        req_id = str(payload.get("request_id") or "").strip()
        text = str(payload.get("message") or payload.get("text") or "").strip()
        if not req_id or not text:
            return 400, {"error": "reply requires request_id and message"}
        with self._cond:
            req = self._requests.get(req_id)
            if req is None:
                return 404, {"error": f"Unknown request_id '{req_id}'"}
            req["status"] = "replied"
            req["reply"] = text
            req["replied_by"] = agent
            req["replied_at"] = _utc_now_iso()
            pub = self._append_entry_locked(
                {
                    "type": "reply",
                    "request_id": req_id,
                    "sender": agent,
                    "target": req["sender"],
                    "body": text,
                }
            )
            return 200, self._envelope_locked(agent=agent, status="REPLIED_REQUEST", published=pub)

    def handle_read(
        self,
        *,
        agent: str,
        since: int = 0,
        wait: bool = False,
        timeout_sec: float = 15.0,
    ) -> Tuple[int, Dict[str, Any]]:
        with self._cond:
            if wait and self._seq <= since and not self._closed:
                deadline = time.monotonic() + max(0.1, min(float(timeout_sec), 60.0))
                while self._seq <= since and not self._closed:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    self._cond.wait(timeout=rem)
            return 200, self._envelope_locked(agent=agent, status=f"READ_SINCE_{since}", since=since)

    def handle_wait_request(self, *, agent: str, timeout_sec: float = 30.0) -> Tuple[int, Dict[str, Any]]:
        with self._cond:
            deadline = time.monotonic() + max(0.1, min(float(timeout_sec), 60.0))
            while not self._closed:
                reqs = self._open_requests_for_locked(agent)
                if reqs:
                    return 200, self._envelope_locked(agent=agent, status="REQUEST_RECEIVED")
                other_active = any(
                    st == "active" for p, st in self._agent_status.items() if p != agent
                )
                if not other_active:
                    return 200, self._envelope_locked(agent=agent, status="ALL_PEERS_DONE")
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return 200, self._envelope_locked(agent=agent, status="WAIT_TIMEOUT")
                self._cond.wait(timeout=rem)
            return 200, self._envelope_locked(agent=agent, status="BOARD_CLOSED")

    def handle_wait_scanners(self, *, agent: str, timeout_sec: float = 30.0) -> Tuple[int, Dict[str, Any]]:
        with self._cond:
            deadline = time.monotonic() + max(0.1, min(float(timeout_sec), 60.0))
            while not self._closed:
                other_active = any(
                    st == "active" for p, st in self._agent_status.items() if p != agent
                )
                if not other_active:
                    return 200, self._envelope_locked(agent=agent, status="SCANNERS_DONE")
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return 200, self._envelope_locked(agent=agent, status="WAIT_TIMEOUT")
                self._cond.wait(timeout=rem)
            return 200, self._envelope_locked(agent=agent, status="BOARD_CLOSED")

    def handle_done(self, payload: Mapping[str, Any]) -> Tuple[int, Dict[str, Any]]:
        agent = str(payload.get("agent") or "unknown").strip()
        force = bool(payload.get("force", False))
        with self._cond:
            open_reqs = self._open_requests_for_locked(agent)
            last_read = self._agent_last_read.get(agent, 0)
            unread_peer = [
                e for e in self._entries if int(e["seq"]) > last_read and e.get("sender") != agent
            ]
            if not force and (open_reqs or unread_peer):
                reasons: List[str] = []
                if open_reqs:
                    reasons.append(f"{len(open_reqs)} open request(s) targeting {agent}")
                if unread_peer:
                    reasons.append(f"{len(unread_peer)} unread peer blackboard entry/entries since seq #{last_read}")
                # Update cursor so a subsequent retry after handling can succeed
                env = self._envelope_locked(
                    agent=agent,
                    status="REJECTED_OBLIGATIONS",
                    message=f"Cannot finish yet: {'; '.join(reasons)}",
                )
                env["code"] = "REJECTED_OBLIGATIONS"
                return 409, env

            self._agent_status[agent] = "done"
            pub = self._append_entry_locked({"type": "done", "sender": agent, "target": "all", "body": f"{agent} finished"})
            return 200, self._envelope_locked(agent=agent, status="DONE_ACCEPTED", published=pub)


def _ensure_sandcastle_git_excluded(root: Path) -> Optional[Path]:
    """Ensures `.sandcastle/` is excluded in `<common_dir>/info/exclude` (works for main repos AND linked worktrees)."""
    git_dirs = resolve_git_dirs(root)
    if git_dirs is None:
        return None
    _git_dir, common_dir = git_dirs
    exclude_file = common_dir / "info" / "exclude"
    try:
        existing = exclude_file.read_text(encoding="utf-8", errors="replace") if exclude_file.is_file() else ""
        lines = [ln.strip() for ln in existing.splitlines()]
        if ".sandcastle/" not in lines:
            ensure_dir_cached(exclude_file.parent)
            new_text = (existing.rstrip("\n") + "\n.sandcastle/\n") if existing.strip() else ".sandcastle/\n"
            write_atomic(exclude_file, new_text, fsync_dir=False)
    except OSError as exc:
        raise HarnessBootstrapError(
            f"Failed updating git exclude file '{exclude_file}' for '.sandcastle/': {exc}",
            code="HARNESS_BOOTSTRAP_ERROR",
            repo_dir=str(root),
            missing_or_invalid=[str(exclude_file)],
        ) from exc
    return exclude_file


def verify_harness_shims_ready(repo_dir: Path | str) -> Dict[str, Path]:
    """Pure read-only physical disk check asserting all required `0o755` executable shims exist under `.sandcastle/bin/`."""
    root = Path(repo_dir).expanduser().resolve()
    bin_dir = root / ".sandcastle" / "bin"
    problems: List[str] = []

    if not root.is_dir():
        problems.append(f"repo_dir missing or not a directory: {root}")
    elif not bin_dir.is_dir():
        problems.append(f"shim bin directory missing or not a directory: {bin_dir}")
    else:
        for name in REQUIRED_SHIM_NAMES:
            shim = bin_dir / name
            try:
                st = shim.stat()
            except OSError as exc:
                problems.append(f"{name}: missing or unreadable ({exc})")
                continue
            if not stat.S_ISREG(st.st_mode):
                problems.append(f"{name}: not a regular file")
                continue
            if st.st_size <= 0:
                problems.append(f"{name}: empty file (0 bytes)")
                continue
            mode = stat.S_IMODE(st.st_mode)
            if (mode & REQUIRED_SHIM_MODE) != REQUIRED_SHIM_MODE or not os.access(shim, os.X_OK | os.R_OK):
                problems.append(f"{name}: invalid mode {oct(mode)} or non-executable (expected 0o755)")
                continue
            try:
                with open(shim, "rb") as fh:
                    head = fh.read(2)
            except OSError as exc:
                problems.append(f"{name}: unreadable ({exc})")
                continue
            if head != b"#!":
                problems.append(f"{name}: missing '#!' shebang header")

    if problems:
        raise HarnessBootstrapError(
            f"Harness shims not ready under '{bin_dir}': {'; '.join(problems)}",
            code="HARNESS_BOOTSTRAP_ERROR",
            repo_dir=str(root),
            missing_or_invalid=problems,
        )

    return {
        "shim_bin_dir": bin_dir,
        "blackboard_shim": bin_dir / "blackboard",
        "context_manifest_shim": bin_dir / "context-manifest",
    }


def bootstrap_shims(repo_dir: Path | str) -> Dict[str, Path]:
    """Atomically writes `0o755` `.sandcastle/bin/{blackboard,context-manifest}` shims, updates `<common_dir>/info/exclude`, and verifies disk readiness."""
    with _SHIM_BOOTSTRAP_LOCK:
        root = Path(repo_dir).expanduser().resolve()
        if not root.is_dir():
            raise HarnessBootstrapError(
                f"Cannot bootstrap harness shims: repo_dir does not exist or is not a directory: {root}",
                code="HARNESS_BOOTSTRAP_ERROR",
                repo_dir=str(root),
                missing_or_invalid=[str(root)],
            )
        bin_dir = root / ".sandcastle" / "bin"
        try:
            ensure_dir_cached(bin_dir)
        except OSError as exc:
            raise HarnessBootstrapError(
                f"Failed creating shim directory '{bin_dir}': {exc}",
                code="HARNESS_BOOTSTRAP_ERROR",
                repo_dir=str(root),
                missing_or_invalid=[str(bin_dir)],
            ) from exc

        py_exe = sys.executable or "python3"
        shim_specs = (
            (
                "blackboard",
                f"#!/bin/sh\nexec {shlex.quote(py_exe)} -m platodoom.afk.blackboard \"$@\"\n",
            ),
            (
                "context-manifest",
                "#!/bin/sh\necho \"context-manifest ready\"\n",
            ),
        )
        for name, content in shim_specs:
            shim_path = bin_dir / name
            try:
                write_atomic(shim_path, content, fsync_dir=False, mode=REQUIRED_SHIM_MODE)
                os.chmod(shim_path, REQUIRED_SHIM_MODE)
            except OSError as exc:
                raise HarnessBootstrapError(
                    f"Failed materializing harness shim '{shim_path}': {exc}",
                    code="HARNESS_BOOTSTRAP_ERROR",
                    repo_dir=str(root),
                    missing_or_invalid=[str(shim_path)],
                ) from exc

        _ensure_sandcastle_git_excluded(root)
        return verify_harness_shims_ready(root)


def _http_call(base_url: str, method: str, path: str, body: Optional[Mapping[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
    parsed = urllib.parse.urlsplit(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 80
    conn = http.client.HTTPConnection(host, port, timeout=65.0)
    try:
        headers = {"Accept": "application/json"}
        data: Optional[bytes] = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        try:
            obj = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            obj = {"raw": raw}
        return resp.status, obj if isinstance(obj, dict) else {"data": obj}
    finally:
        conn.close()


def _format_cli_envelope(resp: Mapping[str, Any]) -> str:
    lines = [
        f"=== BLACKBOARD [run_id={resp.get('run_id', '?')} | agent={resp.get('agent', '?')} | last_seq={resp.get('last_seq', 0)}] ===",
        f"STATUS: {resp.get('status') or resp.get('code') or 'OK'}",
    ]
    peers = resp.get("peers")
    if isinstance(peers, Mapping):
        peer_str = ", ".join(f"{k}={v}" for k, v in sorted(peers.items()))
        lines.append(f"PEERS: {peer_str}")
    if resp.get("message"):
        lines.append(f"MESSAGE: {resp['message']}")
    if resp.get("error"):
        lines.append(f"ERROR: {resp['error']}")
    reqs = resp.get("requests_targeting_you")
    if isinstance(reqs, list):
        lines.append(f"REQUESTS TARGETING YOU ({len(reqs)}):")
        if not reqs:
            lines.append("  (none)")
        else:
            for r in reqs:
                lines.append(f"  [{r.get('request_id')}] {r.get('sender')} -> {r.get('target')}: {r.get('body')}")
    delta = resp.get("delta")
    if isinstance(delta, list):
        lines.append(f"LEDGER DELTA ({len(delta)}):")
        if not delta:
            lines.append("  (none)")
        else:
            for e in delta:
                lines.append(
                    f"  [seq=#{e.get('seq')}] [{e.get('timestamp')}] {e.get('sender')} -> {e.get('target')} (type={e.get('type')}): {e.get('body')}"
                )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(argv) if argv is not None else list(sys.argv[1:])
    base_url = os.environ.get("BLACKBOARD_URL", "").strip()
    agent = os.environ.get("BLACKBOARD_AGENT", "agent").strip()
    if not base_url:
        sys.stderr.write("BLACKBOARD_URL is not set\n")
        return 2
    if not args:
        sys.stderr.write("Usage: blackboard <read|post-finding|post-request|claim|reply|done|wait-request|wait-scanners> [...]\n")
        return 2

    cmd = args[0].strip().lower()
    rest = args[1:]

    if cmd == "read":
        since = 0
        wait = False
        timeout = 15.0
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "--since" and i + 1 < len(rest):
                since = int(rest[i + 1])
                i += 2
            elif tok == "--wait":
                wait = True
                i += 1
            elif tok == "--timeout" and i + 1 < len(rest):
                timeout = float(rest[i + 1])
                i += 2
            else:
                i += 1
        qs = urllib.parse.urlencode({"agent": agent, "since": since, "wait": "1" if wait else "0", "timeout": timeout})
        code, body = _http_call(base_url, "GET", f"/api/read?{qs}")
    elif cmd == "post-finding":
        msg = " ".join(rest).strip()
        code, body = _http_call(base_url, "POST", "/api/finding", {"agent": agent, "message": msg})
    elif cmd == "post-request":
        if len(rest) < 2:
            sys.stderr.write("Usage: blackboard post-request <target> <message>\n")
            return 2
        code, body = _http_call(base_url, "POST", "/api/request", {"agent": agent, "target": rest[0], "message": " ".join(rest[1:])})
    elif cmd == "claim":
        scope = " ".join(rest).strip()
        code, body = _http_call(base_url, "POST", "/api/claim", {"agent": agent, "scope": scope})
    elif cmd == "reply":
        if len(rest) < 2:
            sys.stderr.write("Usage: blackboard reply <request-id> <message>\n")
            return 2
        code, body = _http_call(base_url, "POST", "/api/reply", {"agent": agent, "request_id": rest[0], "message": " ".join(rest[1:])})
    elif cmd == "done":
        force = "--force" in rest
        code, body = _http_call(base_url, "POST", "/api/done", {"agent": agent, "force": force})
    elif cmd == "wait-request":
        timeout = 30.0
        if "--timeout" in rest:
            idx = rest.index("--timeout")
            if idx + 1 < len(rest):
                timeout = float(rest[idx + 1])
        qs = urllib.parse.urlencode({"agent": agent, "timeout": timeout})
        code, body = _http_call(base_url, "GET", f"/api/wait-request?{qs}")
    elif cmd == "wait-scanners":
        timeout = 30.0
        if "--timeout" in rest:
            idx = rest.index("--timeout")
            if idx + 1 < len(rest):
                timeout = float(rest[idx + 1])
        qs = urllib.parse.urlencode({"agent": agent, "timeout": timeout})
        code, body = _http_call(base_url, "GET", f"/api/wait-scanners?{qs}")
    else:
        sys.stderr.write(f"Unknown blackboard subcommand: {cmd}\n")
        return 2

    sys.stdout.write(_format_cli_envelope(body) + "\n")
    return 0 if 200 <= code < 300 else 1


if __name__ == "__main__":
    raise SystemExit(main())
