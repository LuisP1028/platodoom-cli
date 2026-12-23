"""User-agnostic isolated named Cloudflare tunnel provisioning, validation, and supervision.

100% de-personalized:
- Zero hardcoded domains (`zone_domain` must be configured by the operator).
- Zero hardcoded personal tunnel IDs or paths.
- Strictly isolates managed `cloudflared` in its own detached PGID so stopping or restarting
  it NEVER interferes with unrelated host tunnels.
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.config_schema import upsert_settings_tunnel_config
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths
from platodoom.afk.process_groups import (
    ManagedProcessGroup,
    check_port_availability,
    is_process_group_alive,
    spawn_detached_process_group,
    teardown_process_group,
)
from platodoom.afk.state import load_runtime_pgids, update_afk_state
from platodoom.rsi.fs_utils import read_json_safe, write_atomic
from platodoom.rsi.git_gh import exec_cmd

DEFAULT_WEBHOOK_PATH = "/webhooks/github"
DEFAULT_WEBHOOK_LOCAL_PORT = 18790

FORBIDDEN_TUNNEL_NAMES = frozenset(
    {
        "afk",
        "afk-webhooks",
        "afk-webhook",
        "afk-factory",
        "afk-tunnel",
        "webhooks",
        "webhook",
        "github",
        "github-webhooks",
        "github-webhook",
        "factory",
        "factory-webhooks",
        "mobile-workstation",
        "mobile",
        "tunnel",
        "default",
        "prod",
        "staging",
        "dev",
        "api",
        "hook",
        "hooks",
        "bot",
        "rsi",
    }
)

_PREDICTABLE_PREFIX_RE = re.compile(
    r"^(?:afk|webhook|webhooks|github|factory|mobile|tunnel|default|prod|dev|hook|hooks|rsi)(?:[-_.]|$)",
    re.IGNORECASE,
)
_VALID_TUNNEL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{7,62}$")
_VALID_LABEL_RE = re.compile(r"^[a-z0-9]{16,48}$")
_HEX_RE = re.compile(r"^[0-9a-f]+$")
_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
_CF_TARGET_RE = re.compile(
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.cfargotunnel\.com\.?$",
    re.IGNORECASE,
)
_BASE36_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"


class TunnelError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "TUNNEL_ERROR",
        remediation: Optional[str] = None,
        details: Any = None,
    ) -> None:
        full = f"{message}\nRemediation: {remediation}" if remediation else message
        super().__init__(full)
        self.code = code
        self.remediation = remediation
        self.details = details


class TunnelIsolationError(TunnelError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "TUNNEL_ISOLATION_VIOLATION",
        remediation: Optional[str] = None,
        details: Any = None,
    ) -> None:
        super().__init__(message, code=code, remediation=remediation, details=details)


def _int_to_base36(value: int) -> str:
    if value <= 0:
        return "0"
    chars: List[str] = []
    n = value
    while n > 0:
        n, rem = divmod(n, 36)
        chars.append(_BASE36_ALPHABET[rem])
    return "".join(reversed(chars))


def generate_opaque_tunnel_name() -> str:
    """Generates a cryptographically random `t-<20 hex>` tunnel name (80 bits entropy)."""
    return f"t-{secrets.token_hex(10)}"


def generate_opaque_webhook_hostname(zone_domain: str) -> str:
    """Generates a cryptographically random 19-char base36 subdomain (>= 80 bits) under `zone_domain`."""
    clean_zone = str(zone_domain or "").strip().lower().strip(".")
    if not clean_zone or "." not in clean_zone:
        raise TunnelError(
            "Cannot generate webhook hostname without a user-configured tunnel.zone_domain.",
            code="MISSING_ZONE_DOMAIN",
            remediation="Set tunnel.zone_domain (e.g. 'example.com') via `platodoom afk setup`.",
        )
    raw_int = int.from_bytes(secrets.token_bytes(12), "big")
    label = _int_to_base36(raw_int).rjust(19, "0")[:19]
    return f"{label}.{clean_zone}"


def _estimate_slug_entropy_bits(slug: str) -> float:
    clean = str(slug or "").strip().lower()
    if not clean or len(set(clean)) < 5:
        return 0.0
    if _HEX_RE.match(clean):
        return len(clean) * 4.0
    if re.match(r"^[a-z0-9]+$", clean):
        has_alpha = any("a" <= c <= "z" for c in clean)
        has_digit = any("0" <= c <= "9" for c in clean)
        alpha_bits = math.log2(36) if (has_alpha and has_digit) else math.log2(26)
        return len(clean) * alpha_bits
    return 0.0


def validate_tunnel_identifiers(
    *,
    tunnel_name: Optional[str] = None,
    webhook_hostname: Optional[str] = None,
    zone_domain: Optional[str] = None,
    require_name: bool = True,
    require_hostname: bool = True,
) -> Dict[str, Any]:
    """Validates tunnel name (>= 64 bits) and hostname label (>= 80 bits) against predictability."""
    errors: List[str] = []
    clean_zone = str(zone_domain or "").strip().lower().strip(".")

    if require_name or tunnel_name is not None:
        if not isinstance(tunnel_name, str) or not tunnel_name.strip():
            errors.append("tunnel_name must be a non-empty string")
        else:
            cn = tunnel_name.strip().lower()
            if cn in FORBIDDEN_TUNNEL_NAMES or _PREDICTABLE_PREFIX_RE.match(cn):
                errors.append(
                    f"tunnel_name '{tunnel_name}' uses a predictable or forbidden name; use a random opaque slug"
                )
            elif not _VALID_TUNNEL_NAME_RE.match(cn):
                errors.append(f"tunnel_name '{tunnel_name}' must match /^[a-z0-9][a-z0-9-]{{7,62}}$/")
            else:
                core = cn[2:] if cn.startswith("t-") else cn.replace("-", "")
                bits = _estimate_slug_entropy_bits(core)
                if bits < 64.0:
                    errors.append(
                        f"tunnel_name '{tunnel_name}' has insufficient entropy ({bits:.1f} bits < 64 bits)"
                    )

    if require_hostname or webhook_hostname is not None:
        if not clean_zone or "." not in clean_zone:
            errors.append("zone_domain must be a valid domain when validating webhook_hostname")
        elif not isinstance(webhook_hostname, str) or not webhook_hostname.strip():
            errors.append("webhook_hostname must be a non-empty string")
        else:
            ch = webhook_hostname.strip().lower().rstrip(".")
            suffix = f".{clean_zone}"
            if not ch.endswith(suffix):
                errors.append(f"webhook_hostname '{webhook_hostname}' must be a subdomain of '{clean_zone}'")
            else:
                label = ch[: -len(suffix)]
                if not label or "." in label:
                    errors.append(
                        f"webhook_hostname '{webhook_hostname}' must be a single opaque label under '{clean_zone}'"
                    )
                elif label in FORBIDDEN_TUNNEL_NAMES or _PREDICTABLE_PREFIX_RE.match(label):
                    errors.append(
                        f"webhook_hostname label '{label}' is predictable or forbidden; use a CSPRNG label"
                    )
                elif not _VALID_LABEL_RE.match(label):
                    errors.append(
                        f"webhook_hostname label '{label}' must be 16..48 lowercase alphanumeric characters"
                    )
                else:
                    bits = _estimate_slug_entropy_bits(label)
                    if bits < 80.0:
                        errors.append(
                            f"webhook_hostname '{webhook_hostname}' has insufficient entropy ({bits:.1f} bits < 80 bits)"
                        )

    return {"valid": len(errors) == 0, "errors": errors}


def _is_tunnel_deleted(raw: Mapping[str, Any]) -> bool:
    val = raw.get("deleted_at")
    if not val:
        return False
    s = str(val).strip()
    return bool(s) and not s.startswith("0001-01-01")


def list_cloudflared_tunnels(
    *,
    cert_path: Optional[Path | str] = None,
    cloudflared_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> List[Dict[str, Any]]:
    paths = resolve_afk_paths()
    cf_bin = cloudflared_bin or paths.cloudflared_bin or "cloudflared"
    cert = str(Path(cert_path).expanduser().resolve() if cert_path else paths.cloudflared_cert_path)
    res = exec_cmd(
        [cf_bin, "tunnel", "--origincert", cert, "list", "--output", "json"],
        timeout_sec=max(1.0, float(timeout_sec)),
    )
    if res.get("code") != 0:
        raise TunnelError(
            f"Failed listing Cloudflare tunnels via '{cf_bin} tunnel list' (exit {res.get('code')}): "
            f"{str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}",
            code="TUNNEL_LIST_FAILED",
            remediation=f"Verify '{cert}' exists (run 'cloudflared tunnel login' if missing/expired).",
        )
    stdout_text = str(res.get("stdout") or "").strip()
    if not stdout_text or stdout_text == "null":
        return []
    start = stdout_text.find("[")
    end = stdout_text.rfind("]")
    snippet = stdout_text[start : end + 1] if start != -1 and end >= start else stdout_text
    parsed = json.loads(snippet)
    if not isinstance(parsed, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in parsed:
        if isinstance(item, Mapping) and not _is_tunnel_deleted(item):
            out.append(
                {
                    "id": str(item.get("id") or "").strip(),
                    "name": str(item.get("name") or "").strip(),
                    "created_at": item.get("created_at"),
                    "connections": list(item.get("connections") or [])
                    if isinstance(item.get("connections"), list)
                    else [],
                }
            )
    return out


def _inspect_host_cloudflared_processes(
    pids_path: Optional[Path | str] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    ps_res = exec_cmd(["ps", "-axo", "pid=,pgid=,command="], timeout_sec=5.0)
    runtime_entries = load_runtime_pgids(pids_path)
    factory_pgids: Set[int] = {
        int(e["pgid"])
        for e in runtime_entries
        if isinstance(e, Mapping)
        and e.get("kind") == "cloudflared-tunnel"
        and isinstance(e.get("pgid"), int)
    }
    factory_pids: Set[int] = {
        int(e["pid"])
        for e in runtime_entries
        if isinstance(e, Mapping)
        and e.get("kind") == "cloudflared-tunnel"
        and isinstance(e.get("pid"), int)
    }

    factory_procs: List[Dict[str, Any]] = []
    external_procs: List[Dict[str, Any]] = []
    for line in str(ps_res.get("stdout") or "").splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(.+)$", line)
        if not m:
            continue
        pid, pgid, cmd = int(m.group(1)), int(m.group(2)), m.group(3).strip()
        if not re.search(r"\bcloudflared\b", cmd):
            continue
        if "tunnel list" in cmd or "--version" in cmd:
            continue
        entry = {"pid": pid, "pgid": pgid, "command": cmd}
        if pgid in factory_pgids or pid in factory_pids:
            factory_procs.append(entry)
        else:
            external_procs.append(entry)
    return {"factory_processes": factory_procs, "external_processes": external_procs}


def _resolve_cname_best_effort(hostname: str) -> List[str]:
    if not hostname:
        return []
    res = exec_cmd(["dig", "+short", "CNAME", hostname], timeout_sec=4.0)
    if res.get("code") != 0:
        return []
    return [line.strip().rstrip(".") for line in str(res.get("stdout") or "").splitlines() if line.strip()]


def verify_tunnel_isolation(
    *,
    tunnel_name: Optional[str] = None,
    tunnel_id: Optional[str] = None,
    webhook_hostname: Optional[str] = None,
    cert_path: Optional[Path | str] = None,
    cred_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    tunnels_list: Optional[Sequence[Mapping[str, Any]]] = None,
    host_processes: Optional[Mapping[str, List[Dict[str, Any]]]] = None,
    cname_resolver: Optional[Callable[[str], Sequence[str]]] = None,
    cloudflared_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Verifies strict isolation against unmanaged host `cloudflared` processes, foreign connectors, and DNS CNAME collisions."""
    paths = resolve_afk_paths()
    resolved_cred = Path(cred_path).expanduser().resolve() if cred_path else paths.cloudflared_cred_path
    clean_name = str(tunnel_name or "").strip().lower() or None
    clean_id = str(tunnel_id or "").strip().lower() or None
    clean_host = str(webhook_hostname or "").strip().lower().rstrip(".") or None

    proc_info = (
        dict(host_processes)
        if host_processes is not None
        else _inspect_host_cloudflared_processes(pids_path)
    )
    external_procs = list(proc_info.get("external_processes") or [])

    # 1. Check unmanaged external host processes referencing this tunnel_id or tunnel_name
    for proc in external_procs:
        cmd_lower = str(proc.get("command") or "").lower()
        if clean_id and clean_id in cmd_lower:
            raise TunnelIsolationError(
                f"External unmanaged cloudflared process (PID {proc.get('pid')}) already references tunnel ID '{clean_id}'.",
                code="EXTERNAL_PROCESS_COLLISION",
                remediation="Use a dedicated tunnel for PlatoDoom AFK Factory rather than sharing an active external tunnel.",
                details={"external_process": proc},
            )
        if clean_name and re.search(rf"(?:^|\s){re.escape(clean_name)}(?:\s|$)", cmd_lower):
            raise TunnelIsolationError(
                f"External unmanaged cloudflared process (PID {proc.get('pid')}) already references tunnel name '{clean_name}'.",
                code="EXTERNAL_PROCESS_COLLISION",
                remediation="Choose a fresh opaque tunnel name so PlatoDoom AFK Factory remains isolated.",
                details={"external_process": proc},
            )

    # 2. Check active Cloudflare connectors without matching local credential UUID
    tunnels = (
        list(tunnels_list)
        if tunnels_list is not None
        else (
            list_cloudflared_tunnels(cert_path=cert_path, cloudflared_bin=cloudflared_bin)
            if (clean_id or clean_name)
            else []
        )
    )
    local_cred_id: Optional[str] = None
    if resolved_cred.is_file():
        cred_doc = read_json_safe(resolved_cred)
        if isinstance(cred_doc, dict) and isinstance(cred_doc.get("TunnelID"), str):
            local_cred_id = cred_doc["TunnelID"].strip().lower()

    for tun in tunnels:
        tid = str(tun.get("id") or "").strip().lower()
        tname = str(tun.get("name") or "").strip().lower()
        matches_target = (clean_id and tid == clean_id) or (clean_name and tname == clean_name)
        if matches_target:
            conns = tun.get("connections") or []
            if conns and local_cred_id != tid:
                raise TunnelIsolationError(
                    f"Cloudflare tunnel '{tname or tid}' has {len(conns)} active connector(s) not backed by local credentials '{resolved_cred}'.",
                    code="FOREIGN_CONNECTOR_COLLISION",
                    remediation="Provision a new dedicated tunnel or remove stale tunnel_id from settings.json.",
                    details={"tunnel_id": tid, "local_cred_id": local_cred_id},
                )

    # 3. Check DNS CNAME collision pointing to a DIFFERENT tunnel UUID
    if clean_host:
        resolver = cname_resolver or _resolve_cname_best_effort
        cnames = list(resolver(clean_host) or ())
        for target in cnames:
            m = _CF_TARGET_RE.search(str(target))
            if m:
                pointed_uuid = m.group(1).lower()
                if clean_id and pointed_uuid != clean_id:
                    raise TunnelIsolationError(
                        f"Webhook hostname '{clean_host}' CNAME points to a different tunnel UUID '{pointed_uuid}' (expected '{clean_id}').",
                        code="DNS_CNAME_COLLISION",
                        remediation="Rotate webhook_hostname to a fresh opaque label or update DNS routing.",
                        details={"hostname": clean_host, "pointed_uuid": pointed_uuid, "expected_uuid": clean_id},
                    )
                if not clean_id and local_cred_id != pointed_uuid:
                    raise TunnelIsolationError(
                        f"Webhook hostname '{clean_host}' already points to unmanaged tunnel UUID '{pointed_uuid}'.",
                        code="DNS_CNAME_COLLISION",
                        remediation="Choose a fresh opaque webhook hostname.",
                        details={"hostname": clean_host, "pointed_uuid": pointed_uuid},
                    )

    return {
        "isolated": True,
        "external_process_count": len(external_procs),
        "factory_process_count": len(proc_info.get("factory_processes") or []),
        "local_cred_id": local_cred_id,
    }


def write_cloudflared_ingress_config(
    *,
    tunnel_id: str,
    cred_path: Path | str,
    webhook_hostname: str,
    webhook_path: str = DEFAULT_WEBHOOK_PATH,
    local_port: int = DEFAULT_WEBHOOK_LOCAL_PORT,
    config_path: Optional[Path | str] = None,
) -> Path:
    """Atomically writes `0o600` cloudflared ingress YAML routing strictly `webhook_hostname + webhook_path` -> `127.0.0.1:<port>` + `http_status:404` catch-all."""
    paths = resolve_afk_paths()
    target = Path(config_path).expanduser().resolve() if config_path else paths.cloudflared_config_path
    resolved_cred = Path(cred_path).expanduser().resolve()
    clean_host = str(webhook_hostname).strip().lower()
    clean_path = str(webhook_path or DEFAULT_WEBHOOK_PATH).strip()
    if not clean_path.startswith("/"):
        clean_path = f"/{clean_path}"
    escaped_path = re.escape(clean_path)

    yaml_lines = [
        f"tunnel: {str(tunnel_id).strip()}",
        f"credentials-file: {resolved_cred}",
        "ingress:",
        f"  - hostname: {clean_host}",
        f'    path: "^{escaped_path}$"',
        f"    service: http://127.0.0.1:{int(local_port)}",
        "  - service: http_status:404",
        "",
    ]
    ensure_afk_layout(paths)
    write_atomic(target, "\n".join(yaml_lines), fsync_dir=True, mode=0o600)
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
    return target


def ensure_dedicated_tunnel_provisioned(
    *,
    settings: Mapping[str, Any],
    settings_path: Optional[Path | str] = None,
    cert_path: Optional[Path | str] = None,
    cred_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    cloudflared_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Provisions or validates a dedicated opaque Cloudflare tunnel when `zone_domain` is configured."""
    paths = resolve_afk_paths()
    tun = dict(settings.get("tunnel") or {}) if isinstance(settings, Mapping) else {}
    zone_domain = tun.get("zone_domain")
    if not isinstance(zone_domain, str) or not zone_domain.strip():
        raise TunnelError(
            "tunnel.zone_domain is not configured; named Cloudflare tunnel provisioning skipped.",
            code="UNCONFIGURED_TUNNEL",
            remediation="Run `platodoom afk setup` to configure a Cloudflare zone domain, or operate in Telegram+local-watchers mode.",
        )

    cf_bin = cloudflared_bin or paths.cloudflared_bin
    if not cf_bin:
        raise TunnelError(
            "cloudflared binary not found on PATH.",
            code="CLOUDFLARED_NOT_FOUND",
            remediation="Install cloudflared (`brew install cloudflared`) or operate without GitHub webhooks.",
        )

    cert = Path(cert_path).expanduser().resolve() if cert_path else paths.cloudflared_cert_path
    cred = Path(cred_path).expanduser().resolve() if cred_path else paths.cloudflared_cred_path
    if not cert.is_file():
        raise TunnelError(
            f"Missing Cloudflare origin cert at '{cert}'.",
            code="CLOUDFLARED_CERT_MISSING",
            remediation="Run `cloudflared tunnel login` to authorize your Cloudflare zone.",
        )

    tunnel_name = tun.get("tunnel_name") or generate_opaque_tunnel_name()
    webhook_hostname = tun.get("webhook_hostname") or generate_opaque_webhook_hostname(zone_domain)
    val = validate_tunnel_identifiers(
        tunnel_name=tunnel_name,
        webhook_hostname=webhook_hostname,
        zone_domain=zone_domain,
    )
    if not val["valid"]:
        raise TunnelError("Invalid tunnel identifiers: " + "; ".join(val["errors"]), code="INVALID_TUNNEL_ID")

    tunnels = list_cloudflared_tunnels(cert_path=cert, cloudflared_bin=cf_bin)
    tunnel_id = tun.get("tunnel_id")

    verify_tunnel_isolation(
        tunnel_name=tunnel_name,
        tunnel_id=tunnel_id,
        webhook_hostname=webhook_hostname,
        cert_path=cert,
        cred_path=cred,
        pids_path=pids_path,
        tunnels_list=tunnels,
        cloudflared_bin=cf_bin,
    )

    if not tunnel_id or not cred.is_file():
        res = exec_cmd(
            [
                cf_bin,
                "tunnel",
                "--origincert",
                str(cert),
                "create",
                "--credentials-file",
                str(cred),
                tunnel_name,
            ],
            timeout_sec=20.0,
        )
        if res.get("code") != 0:
            raise TunnelError(
                f"cloudflared tunnel create '{tunnel_name}' failed: {str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}",
                code="TUNNEL_CREATE_FAILED",
            )
        try:
            os.chmod(cred, 0o600)
        except OSError:
            pass
        cred_doc = read_json_safe(cred)
        if isinstance(cred_doc, dict) and isinstance(cred_doc.get("TunnelID"), str):
            tunnel_id = cred_doc["TunnelID"].strip()

    if not tunnel_id or not _UUID_RE.match(str(tunnel_id)):
        raise TunnelError("Unable to resolve valid TunnelID UUID after provisioning.", code="INVALID_TUNNEL_UUID")

    updated = upsert_settings_tunnel_config(
        {
            "tunnel_name": tunnel_name,
            "tunnel_id": tunnel_id,
            "webhook_hostname": webhook_hostname,
            "zone_domain": zone_domain,
        },
        settings_path=settings_path,
        paths=paths,
    )
    return dict(updated.get("tunnel") or {})


def ensure_tunnel_dns_route(
    *,
    tunnel_name: str,
    tunnel_id: str,
    webhook_hostname: str,
    cert_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    cloudflared_bin: Optional[str] = None,
) -> Dict[str, Any]:
    paths = resolve_afk_paths()
    cf_bin = cloudflared_bin or paths.cloudflared_bin or "cloudflared"
    cert = str(Path(cert_path).expanduser().resolve() if cert_path else paths.cloudflared_cert_path)
    res = exec_cmd(
        [cf_bin, "tunnel", "--origincert", cert, "route", "dns", "--overwrite-dns", tunnel_name, webhook_hostname],
        timeout_sec=20.0,
    )
    if res.get("code") != 0:
        raise TunnelError(
            f"cloudflared route dns failed for {webhook_hostname}: {str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}",
            code="TUNNEL_DNS_ROUTE_FAILED",
        )
    route_record = {
        "tunnel_name": tunnel_name,
        "tunnel_id": tunnel_id,
        "webhook_hostname": webhook_hostname,
    }
    update_afk_state(lambda d: d.__setitem__("tunnel_dns_route", route_record), state_path=state_path)
    return route_record


class TunnelSupervisor:
    """Supervises a single isolated `cloudflared` tunnel process strictly within its own PGID."""

    def __init__(
        self,
        *,
        tunnel_config: Mapping[str, Any],
        cred_path: Optional[Path | str] = None,
        config_path: Optional[Path | str] = None,
        log_path: Optional[Path | str] = None,
        pids_path: Optional[Path | str] = None,
        cloudflared_bin: Optional[str] = None,
        metrics_port: int = 0,
        logger: Any = None,
    ) -> None:
        self.paths = resolve_afk_paths()
        self.tunnel_config = dict(tunnel_config or {})
        self.cred_path = Path(cred_path).expanduser().resolve() if cred_path else self.paths.cloudflared_cred_path
        self.config_path = Path(config_path).expanduser().resolve() if config_path else self.paths.cloudflared_config_path
        self.log_path = Path(log_path).expanduser().resolve() if log_path else (self.paths.logs_dir / "cloudflared-tunnel.log")
        self.pids_path = Path(pids_path).expanduser().resolve() if pids_path else self.paths.afk_runtime_pids_path
        self.cloudflared_bin = cloudflared_bin or self.paths.cloudflared_bin
        self.metrics_port = int(metrics_port)
        self._logger = logger

        self._lock = threading.Lock()
        self._handle: Optional[ManagedProcessGroup] = None
        self._status = "stopped"
        self._last_error: Optional[str] = None
        self._reconnect_count = 0

    def is_configured(self) -> bool:
        return bool(
            self.tunnel_config.get("zone_domain")
            and self.tunnel_config.get("webhook_hostname")
            and self.tunnel_config.get("tunnel_id")
        )

    def _pick_metrics_port(self) -> int:
        if self.metrics_port > 0:
            return self.metrics_port
        for cand in range(49152, 49250):
            if check_port_availability(cand, "127.0.0.1"):
                return cand
        return 49152

    def _probe_ready(self, port: int, timeout_sec: float = 1.0) -> bool:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=timeout_sec) as resp:
                return int(getattr(resp, "status", 0)) == 200
        except Exception:
            return False

    def start(self, *, ready_timeout_sec: float = 10.0) -> Dict[str, Any]:
        with self._lock:
            if not self.is_configured():
                self._status = "unconfigured"
                return self.get_status()
            if not self.cloudflared_bin:
                self._status = "unconfigured"
                self._last_error = "cloudflared binary not found"
                return self.get_status()
            if self._handle is not None and is_process_group_alive(self._handle.pgid):
                return self.get_status()

            write_cloudflared_ingress_config(
                tunnel_id=str(self.tunnel_config["tunnel_id"]),
                cred_path=self.cred_path,
                webhook_hostname=str(self.tunnel_config["webhook_hostname"]),
                webhook_path=str(self.tunnel_config.get("webhook_path") or DEFAULT_WEBHOOK_PATH),
                local_port=int(self.tunnel_config.get("local_port") or DEFAULT_WEBHOOK_LOCAL_PORT),
                config_path=self.config_path,
            )

            m_port = self._pick_metrics_port()
            self.metrics_port = m_port
            ensure_afk_layout(self.paths)
            log_fh = open(self.log_path, "a", encoding="utf-8")
            try:
                os.chmod(self.log_path, 0o600)
            except OSError:
                pass
            cmd = [
                self.cloudflared_bin,
                "tunnel",
                "--no-autoupdate",
                "--metrics",
                f"127.0.0.1:{m_port}",
                "--config",
                str(self.config_path),
                "run",
                str(self.tunnel_config["tunnel_id"]),
            ]
            try:
                self._handle = spawn_detached_process_group(
                    cmd,
                    stdout=log_fh,
                    stderr=log_fh,
                    label=f"cloudflared:{self.tunnel_config.get('tunnel_name') or self.tunnel_config['tunnel_id']}",
                    kind="cloudflared-tunnel",
                    port=m_port,
                    pids_path=self.pids_path,
                )
            finally:
                log_fh.close()

            self._status = "starting"
            deadline = time.monotonic() + max(0.2, float(ready_timeout_sec))
            while time.monotonic() < deadline:
                if self._handle.proc.poll() is not None:
                    self._status = "exited"
                    self._last_error = f"cloudflared exited early with code {self._handle.proc.returncode}"
                    break
                if self._probe_ready(m_port, timeout_sec=0.5):
                    self._status = "ready"
                    self._last_error = None
                    break
                time.sleep(0.2)
            else:
                if is_process_group_alive(self._handle.pgid):
                    self._status = "running_unready"
            return self.get_status()

    def verify_or_reconnect(self, *, max_backoff_sec: float = 4.0) -> Dict[str, Any]:
        if not self.is_configured():
            self._status = "unconfigured"
            return self.get_status()
        with self._lock:
            alive = self._handle is not None and is_process_group_alive(self._handle.pgid)
            ready = alive and (self.metrics_port > 0 and self._probe_ready(self.metrics_port, timeout_sec=1.0))
        if ready:
            self._status = "ready"
            return self.get_status()
        self.stop(grace_sec=3.0)
        self._reconnect_count += 1
        time.sleep(min(max_backoff_sec, 0.5 * (2 ** min(self._reconnect_count - 1, 3))))
        return self.start()

    def stop(self, *, grace_sec: float = 5.0) -> Dict[str, Any]:
        with self._lock:
            handle = self._handle
            self._handle = None
        if handle is None:
            self._status = "stopped" if self.is_configured() else "unconfigured"
            return {"stopped": True, "pgid": None, "elapsed_ms": 0}
        res = teardown_process_group(handle, grace_sec=grace_sec, pids_path=self.pids_path)
        self._status = "stopped"
        return {"stopped": res["terminated"], **res}

    def get_status(self) -> Dict[str, Any]:
        handle = self._handle
        alive = handle is not None and is_process_group_alive(handle.pgid)
        return {
            "configured": self.is_configured(),
            "status": self._status if (alive or not self.is_configured()) else "stopped",
            "pid": handle.pid if handle else None,
            "pgid": handle.pgid if handle else None,
            "alive": alive,
            "webhook_hostname": self.tunnel_config.get("webhook_hostname"),
            "webhook_path": self.tunnel_config.get("webhook_path") or DEFAULT_WEBHOOK_PATH,
            "local_port": self.tunnel_config.get("local_port") or DEFAULT_WEBHOOK_LOCAL_PORT,
            "metrics_port": self.metrics_port or None,
            "reconnect_count": self._reconnect_count,
            "last_error": self._last_error,
        }
