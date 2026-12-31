#!/usr/bin/env python3
"""
Automated Per-Directory Colab Dual-Engine Serving Provisioning & Activity-Based Headless Keep-Alive Manager
(`vLLM` + `llama.cpp` GGUF).
Document ID: provision_colab_serving_fs015_v2
Governing Standards: functional_specification_015.md, LANGUAGE.md, RULE[user_global]
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import fcntl
import hashlib
import inspect
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*quota project.*")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation.api_client import (
    DEFAULT_GPU_ROUTING_FILENAME,
    MAX_MODEL_LEN,
    MAX_NUM_BATCHED_TOKENS,
    MAX_PARALLEL_AGENTS,
    UNIFIED_MODEL_ALIAS,
    normalize_colab_endpoint_url,
    probe_colab_health as _api_probe_colab_health,
    probe_colab_qwen_endpoint as _api_probe_colab_qwen_endpoint,
    register_colab_qwen_endpoint as _api_register_colab_qwen_endpoint,
    resolve_colab_endpoint_registry_paths as _api_resolve_colab_endpoint_registry_paths,
    resolve_expected_model_identifiers,
    resolve_serving_bearer_token,
    route_gpu_for_model_count,
    route_gpu_for_multi_model_agents,
)
from platodoom.leases import (
    ColabGPUBusyError,
    acquire_colab_gpu_lock,
    acquire_lease,
    heartbeat_colab_gpu_lock,
    inspect_colab_gpu_lock,
    inspect_endpoint_leases,
    is_pid_alive as _leases_is_pid_alive,
    list_all_endpoint_leases,
    mark_endpoint_forced_offline,
    migrate_endpoint_leases,
    register_vllm_endpoint_presence,
    release_colab_gpu_lock,
    release_lease,
    transfer_colab_gpu_lock_owner,
    try_claim_idle_gpu_for_switch,
)

try:
    from curation.api_client import (
        atomic_write_json,
        compute_dir_slug,
        resolve_directory_sandcastle_dir,
        resolve_project_root,
    )
except ImportError:

    def resolve_project_root(path: Optional[Path | str] = None) -> Path:
        """Unwraps .sandcastle/worktrees/<branch> or trailing /.sandcastle to canonical <project_root> (FR-3.1)."""
        raw = Path(path).expanduser().resolve() if path is not None else Path.cwd().resolve()
        if raw.is_file():
            raw = raw.parent
        parts = raw.parts
        for i in range(len(parts) - 1):
            if parts[i] == ".sandcastle" and parts[i + 1] == "worktrees":
                if i > 0:
                    return Path(*parts[:i]).resolve()
        if raw.name == ".sandcastle":
            return raw.parent.resolve()
        for parent in raw.parents:
            if parent.name == ".sandcastle":
                return parent.parent.resolve()
        return raw

    def compute_dir_slug(path: Optional[Path | str] = None) -> str:
        """Computes deterministic <repo_basename>-<sha1_8_of_project_root> (Section 2.0.2, FR-3.1)."""
        project_root = resolve_project_root(path)
        base = re.sub(r"[^a-zA-Z0-9]+", "-", project_root.name).strip("-").lower() or "repo"
        digest = hashlib.sha1(str(project_root).encode("utf-8")).hexdigest()[:8]
        return f"{base}-{digest}"

    def resolve_directory_sandcastle_dir(path: Optional[Path | str] = None) -> Path:
        """Returns <project_root>/.sandcastle for storing per-directory registry, routing, lock, and PID files."""
        return resolve_project_root(path) / ".sandcastle"

    def atomic_write_json(target_path: Path, data: Dict[str, Any], mode: Optional[int] = None) -> None:
        """Atomically writes JSON payload via same-directory temporary file, fsync, and os.replace."""
        target_path = Path(target_path).expanduser().resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        effective_mode = mode
        if effective_mode is None:
            has_secret = bool(data.get("bearer_token") or data.get("auth_token") or data.get("api_key"))
            if has_secret or target_path.name in ("config.json", "endpoint.json"):
                effective_mode = 0o600
            else:
                effective_mode = 0o644
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{target_path.name}.",
            suffix=f".{os.getpid()}.tmp",
            dir=str(target_path.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            try:
                os.fchmod(fd, effective_mode)
            except OSError:
                pass
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(tmp_path), str(target_path))
            try:
                os.chmod(str(target_path), effective_mode)
            except OSError:
                pass
        except Exception:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            raise


def _resolve_platodoom_home() -> Path:
    """Resolves ~/.platodoom (or PLATODOOM_CONFIG_DIR / PLATODOOM_HOME override)."""
    raw = os.environ.get("PLATODOOM_CONFIG_DIR") or os.environ.get("PLATODOOM_HOME")
    if raw and raw.strip():
        return Path(raw.strip()).expanduser().resolve()
    return (Path.home() / ".platodoom").resolve()


def resolve_platodoom_session_dir(session_slug: str) -> Path:
    """Returns ~/.platodoom/sessions/<session_slug> with 0700 owner-only permissions (FR-2.1.2)."""
    slug = str(session_slug).strip()
    sdir = _resolve_platodoom_home() / "sessions" / slug
    sdir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(sdir), 0o700)
    except OSError:
        pass
    return sdir


def _resolve_configured_gcs_bucket_and_project(repo_dir: Optional[Path | str] = None) -> Tuple[Optional[str], Optional[str]]:
    """Dynamically resolves optional GCS bucket and project ID without hardcoded personal identifiers (FR-1.2, AC-1)."""
    env_bucket = (
        os.environ.get("PLATODOOM_GCS_BUCKET")
        or os.environ.get("GCS_BUCKET_NAME")
        or ""
    ).strip()
    env_project = (
        os.environ.get("PLATODOOM_GCS_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or ""
    ).strip()
    storage_uri = (os.environ.get("PLATODOOM_STORAGE_URI") or "").strip()
    if not env_bucket and storage_uri.startswith("gs://"):
        without_scheme = storage_uri[len("gs://") :]
        env_bucket = without_scheme.split("/", 1)[0].strip()

    cfg_path = _resolve_platodoom_home() / "config.json"
    if (not env_bucket or not env_project) and cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            storage_cfg = cfg.get("storage") if isinstance(cfg, dict) else {}
            if isinstance(storage_cfg, dict):
                if not env_bucket and storage_cfg.get("gcs_bucket"):
                    env_bucket = str(storage_cfg["gcs_bucket"]).strip()
                if not env_project and storage_cfg.get("gcs_project_id"):
                    env_project = str(storage_cfg["gcs_project_id"]).strip()
        except Exception:
            pass

    return (env_bucket or None), (env_project or None)


def _strip_endpoint_secrets_for_remote_sync(record: Dict[str, Any]) -> Dict[str, Any]:
    """Strips bearer_token, auth_token, api_key, hf_token, and tunnel_token before any remote GCS upload (FR-5.4)."""
    sanitized = dict(record)
    for secret_key in ("bearer_token", "auth_token", "api_key", "tunnel_token", "hf_token", "token"):
        sanitized.pop(secret_key, None)
    sanitized["auth_required"] = True
    return sanitized


strip_secrets_for_remote_sync = _strip_endpoint_secrets_for_remote_sync


GCS_BUCKET_NAME = _resolve_configured_gcs_bucket_and_project()[0] or ""
GCS_ENDPOINT_BLOB = "endpoints/colab_qwen_endpoint.json"
MCP_COLAB_TOKEN_PATH = Path.home() / ".mcp-colab" / "token.json"
MCP_COLAB_CREDS_PATH = Path.home() / ".mcp-colab" / "credentials.json"
_GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
_GOOGLE_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
_GOOGLE_DRIVE_UPLOAD_BASE_URL = "https://www.googleapis.com/upload/drive/v3/files"
SERVE_NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"

# JavaScript snippets for headless Colab notebook control & activity-based monitoring (FR-1, FR-2, FR-7.2)
COLAB_RUN_ALL_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
if (nb) {
    nb.isSoleAuthored = async () => true;
    nb.hasTrustedNotebookContext = async () => true;
    nb.confirmCodeExecution = async () => true;
    if (typeof nb.clearAllOutputs === "function") {
        try { nb.clearAllOutputs(); } catch (e) {}
    }
    if (typeof nb.runAll === "function") {
        nb.runAll();
        return true;
    }
}
const btn = document.querySelector("[command=runall]");
if (btn) {
    btn.click();
    return true;
}
return false;
"""

COLAB_DOM_INSPECT_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
const k = nb && typeof nb.getKernel === "function" ? nb.getKernel() : null;
const kernelState = k && typeof k.getState === "function" ? String(k.getState()) : "";
const cells = nb && typeof nb.getCells === "function" ? nb.getCells() : [];
const codeCells = cells.filter(c => c.getType && c.getType() === "code");
let activeIdx = -1;
let completedCount = 0;
const cellTexts = [];
const cellErrors = [];
codeCells.forEach((c, idx) => {
    const el = typeof c.getElement === "function" ? c.getElement() : null;
    const isRunning = (typeof c.isRunning === "function" && c.isRunning()) ||
        (typeof c.isBusy === "function" && c.isBusy()) ||
        Boolean(el && el.classList && el.classList.contains("running"));
    if (isRunning && activeIdx === -1) {
        activeIdx = idx;
    }
    const m = c.getModel && c.getModel();
    if (m && typeof m.toJson === "function") {
        const j = m.toJson();
        const outs = Array.isArray(j.outputs) ? j.outputs : [];
        if (outs.length > 0 && !isRunning) {
            completedCount = Math.max(completedCount, idx + 1);
        }
        outs.forEach(o => {
            if (o.output_type === "error") {
                cellErrors.push(`Cell ${idx + 1}: ${o.ename || "Error"}: ${o.evalue || ""}`);
            }
            if (o.text) {
                cellTexts.push(Array.isArray(o.text) ? o.text.join("") : String(o.text));
            }
        });
    }
});

// Recursive Shadow-DOM Traversal for Colab Outages, Session-Limit Modals & GPU Dialogs (FR-7.2)
function collectShadowDialogs(rootNode, maxDepth = 10, depth = 0) {
    if (!rootNode || depth > maxDepth) return [];
    const results = [];
    const selectors = "colab-sessions-dialog, colab-dialog, mwc-dialog, md-dialog, [role='dialog'], [role='alert'], .modal-dialog, .colab-butterbar, colab-status-bar";
    try {
        const matched = rootNode.querySelectorAll ? Array.from(rootNode.querySelectorAll(selectors)) : [];
        for (const el of matched) {
            const txt = String(el.innerText || el.textContent || "").trim();
            if (txt) results.push(txt);
            if (el.shadowRoot) {
                const shadowTxt = String(el.shadowRoot.innerText || el.shadowRoot.textContent || "").trim();
                if (shadowTxt) results.push(shadowTxt);
            }
        }
        const allNodes = rootNode.querySelectorAll ? Array.from(rootNode.querySelectorAll("*")) : [];
        for (const node of allNodes) {
            if (node && node.shadowRoot) {
                results.push(...collectShadowDialogs(node.shadowRoot, maxDepth, depth + 1));
            }
        }
    } catch (e) {}
    return results;
}

const allShadowTexts = collectShadowDialogs(document, 10);
const dialogErrors = allShadowTexts.filter(t =>
    /cannot connect to gpu|too many active sessions|too many sessions|terminate an existing session|manage sessions|experiencing issues provisioning runtimes|out of compute units|usage limit|runtime disconnected|runtime died/i.test(t)
);
const outageBanners = allShadowTexts.filter(t =>
    /experiencing issues provisioning runtimes|service unavailable|provisioning outage/i.test(t)
);
const sessionLimitDialogs = allShadowTexts.filter(t =>
    /too many active sessions|too many sessions|terminate an existing session|manage sessions|terminate other sessions/i.test(t)
);

return {
    kernelState,
    activeIdx,
    completedCount,
    cellErrors,
    dialogErrors,
    outageBanners,
    sessionLimitDialogs,
    combinedOutput: cellTexts.join("\\n")
};
"""

COLAB_KEEPALIVE_PING_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
const k = nb && typeof nb.getKernel === "function" ? nb.getKernel() : null;
const kernelState = k && typeof k.getState === "function" ? String(k.getState()) : "";
return { kernelState, url: window.location.href };
"""

COLAB_RERUN_CELL5_JS = """
const nb = window.colab && window.colab.global && window.colab.global.notebook;
if (!nb || typeof nb.getCells !== "function") return false;
const codeCells = nb.getCells().filter(c => c.getType && c.getType() === "code");
const cell5 = codeCells[4];
const cell6 = codeCells[5];
const k = typeof nb.getKernel === "function" ? nb.getKernel() : (nb.kernel || null);
if (cell6) {
    const el6 = typeof cell6.getElement === "function" ? cell6.getElement() : null;
    const c6Running = (typeof cell6.isRunning === "function" && cell6.isRunning()) ||
        (typeof cell6.isBusy === "function" && cell6.isBusy()) ||
        Boolean(el6 && el6.classList && el6.classList.contains("running"));
    if (c6Running && k && typeof k.interrupt === "function") {
        try { k.interrupt(); } catch (e) {}
    }
}
if (cell5 && typeof cell5.run === "function") {
    cell5.run();
    if (cell6 && typeof cell6.run === "function") {
        cell6.run();
    }
    return true;
}
return false;
"""

COLAB_DISCONNECT_RUNTIME_JS = """
try {
  if (window.colab && window.colab.global && window.colab.global.notebook && window.colab.global.notebook.kernel) {
    var k = window.colab.global.notebook.kernel;
    if (typeof k.disconnect === 'function') { k.disconnect(); return true; }
    if (typeof k.terminate === 'function') { k.terminate(); return true; }
  }
  var btns = Array.from(document.querySelectorAll('button, mwc-button, colab-toolbar-button'));
  var btn = btns.find(function(b) {
    var t = (b.innerText || b.getAttribute('aria-label') || '').toLowerCase();
    return t.indexOf('disconnect and delete runtime') !== -1 || t.indexOf('terminate session') !== -1;
  });
  if (btn) { btn.click(); return true; }
} catch (e) {}
return false;
"""

COLAB_STAGE_LABELS: List[str] = [
    "Stage 0: Allocating Google Colab GPU VM",
    "Cell 1/6: Bootstrapping catalog snapshot & base utilities",
    "Cell 2/6: Measuring GPU/RAM/disk, routing engine & provisioning active runtime",
    "Cell 3/6: Staging verified single-format checkpoint (Drive / HuggingFace Hub)",
    "Cell 4/6: Booting Port-8000 Dual-Engine Supervisor (vLLM / llama.cpp)",
    "Cell 5/6: Opening public HTTPS tunnel & publishing redacted endpoint metadata",
    "Cell 6/6: Verifying end-to-end readiness & running active serving supervision loop",
]

COLAB_COLD_BOOT_ERROR_SESSION_LIMIT = "COLAB_SESSION_LIMIT"
COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE = "COLAB_VLLM_INCOMPATIBLE"
COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED = "COLAB_AUTH_EXPIRED"
TERMINAL_COLD_BOOT_ERROR_CODES: FrozenSet[str] = frozenset({
    COLAB_COLD_BOOT_ERROR_SESSION_LIMIT,
    COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE,
    COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
})


class ColabColdBootError(RuntimeError):
    """Structured Colab cold-boot / provisioning exception with canonical error_code and terminal_cold_boot flag."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "COLAB_PROVISIONING_ERROR",
        terminal_cold_boot: bool = False,
        reason: Optional[str] = None,
        stage: Optional[str] = None,
        category: str = "transient",
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        super().__init__(str(message))
        self.error_code = str(error_code or "COLAB_PROVISIONING_ERROR").strip()
        self.terminal_cold_boot = bool(terminal_cold_boot)
        self.reason = str(reason if reason is not None else message)
        self.stage = str(stage).strip() if stage else None
        self.category = str(category or "transient").strip()
        self.details: Dict[str, Any] = dict(details) if isinstance(details, Mapping) else {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_code": self.error_code,
            "terminal_cold_boot": self.terminal_cold_boot,
            "category": self.category,
            "stage": self.stage,
            "reason": self.reason,
            **({"details": dict(self.details)} if self.details else {}),
        }


def classify_colab_cold_boot_error(
    reason: str = "",
    *,
    dialog_errors: Optional[Sequence[str]] = None,
    session_limit_dialogs: Optional[Sequence[str]] = None,
    fatal_unassign: Optional[Mapping[str, Any]] = None,
    current_url: Optional[str] = None,
    explicit_error_code: Optional[str] = None,
) -> Dict[str, Any]:
    """Classifies Colab cold-boot / provisioning faults into canonical error_code + terminal_cold_boot metadata."""
    exp_raw = str(explicit_error_code or "").strip()
    exp_up = exp_raw.upper()
    if exp_up == "UNSUPPORTED_VLLM_AUTO_CONTEXT" or exp_up == COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE:
        return {
            "error_code": COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE,
            "terminal_cold_boot": True,
            "category": "engine_incompatible",
            "matched_signal": f"explicit:{exp_raw}",
        }
    if exp_up == COLAB_COLD_BOOT_ERROR_SESSION_LIMIT:
        return {
            "error_code": COLAB_COLD_BOOT_ERROR_SESSION_LIMIT,
            "terminal_cold_boot": True,
            "category": "session_quota",
            "matched_signal": f"explicit:{exp_raw}",
        }
    if exp_up == COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED:
        return {
            "error_code": COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
            "terminal_cold_boot": True,
            "category": "auth_expired",
            "matched_signal": f"explicit:{exp_raw}",
        }

    parts: List[str] = []
    if reason:
        parts.append(str(reason))
    if isinstance(fatal_unassign, Mapping):
        for fk in ("error_code", "reason", "stage"):
            fv = fatal_unassign.get(fk)
            if fv:
                parts.append(str(fv))
    if dialog_errors:
        parts.extend(str(x) for x in dialog_errors if x)
    if session_limit_dialogs:
        parts.extend(str(x) for x in session_limit_dialogs if x)
    if current_url:
        parts.append(str(current_url))
    low_all = " | ".join(parts).lower()

    fatal_err_code = (
        str(fatal_unassign.get("error_code") or "").strip().lower()
        if isinstance(fatal_unassign, Mapping)
        else ""
    )

    # 1. Incompatible vLLM binary lacking native --max-model-len auto / -1
    if (
        fatal_err_code in ("unsupported_vllm_auto_context", "colab_vllm_incompatible")
        or "unsupported_vllm_auto_context" in low_all
        or "colab_vllm_incompatible" in low_all
        or "does not support native automatic context-length sizing" in low_all
        or (
            ("max-model-len" in low_all or "max_model_len" in low_all)
            and any(tok in low_all for tok in ("auto", "-1"))
            and any(tok in low_all for tok in ("invalid", "unrecognized", "not support", "unsupported", "rejected", "incompatible", "error"))
        )
    ):
        return {
            "error_code": COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE,
            "terminal_cold_boot": True,
            "category": "engine_incompatible",
            "matched_signal": "unsupported_vllm_auto_context",
        }

    # 2. Account-level Colab session / compute-unit quota exhaustion
    if session_limit_dialogs and any(str(x).strip() for x in session_limit_dialogs):
        return {
            "error_code": COLAB_COLD_BOOT_ERROR_SESSION_LIMIT,
            "terminal_cold_boot": True,
            "category": "session_quota",
            "matched_signal": "session_limit_dialogs",
        }
    session_limit_tokens = (
        "too many sessions",
        "too many active sessions",
        "terminate an existing session",
        "terminate other sessions",
        "manage sessions",
        "out of compute units",
        "usage limit",
        "colab_session_limit",
    )
    for tok in session_limit_tokens:
        if tok in low_all:
            return {
                "error_code": COLAB_COLD_BOOT_ERROR_SESSION_LIMIT,
                "terminal_cold_boot": True,
                "category": "session_quota",
                "matched_signal": tok,
            }

    # 3. Expired / missing interactive Google Colab authentication
    auth_expired_tokens = (
        "accounts.google.com",
        "requires google sign-in",
        "google colab authentication is not configured",
        "invalid_grant",
        "browser upload did not load notebook cells",
        "colab_auth_expired",
    )
    for tok in auth_expired_tokens:
        if tok in low_all:
            return {
                "error_code": COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                "terminal_cold_boot": True,
                "category": "auth_expired",
                "matched_signal": tok,
            }

    # 4. Non-terminal structured categories
    if exp_up:
        cat_map = {
            "COLAB_AUTH_MISMATCH": "auth_mismatch",
            "COLAB_RUNTIME_OUTAGE": "runtime_outage",
            "COLAB_CELL_ERROR": "cell_error",
        }
        return {
            "error_code": exp_up,
            "terminal_cold_boot": False,
            "category": cat_map.get(exp_up, "transient"),
            "matched_signal": f"explicit:{exp_raw}",
        }

    if "authentication mismatch" in low_all or "http 401 unauthorized" in low_all:
        return {
            "error_code": "COLAB_AUTH_MISMATCH",
            "terminal_cold_boot": False,
            "category": "auth_mismatch",
            "matched_signal": "auth_mismatch",
        }

    outage_tokens = (
        "cannot connect to gpu",
        "experiencing issues provisioning runtimes",
        "service unavailable",
        "provisioning outage",
        "runtime disconnected",
        "runtime died",
    )
    for tok in outage_tokens:
        if tok in low_all:
            return {
                "error_code": "COLAB_RUNTIME_OUTAGE",
                "terminal_cold_boot": False,
                "category": "runtime_outage",
                "matched_signal": tok,
            }

    if fatal_unassign is not None or "cell execution error" in low_all or "fatal rejection in " in low_all:
        return {
            "error_code": "COLAB_CELL_ERROR",
            "terminal_cold_boot": False,
            "category": "cell_error",
            "matched_signal": "cell_error",
        }

    return {
        "error_code": "COLAB_PROVISIONING_ERROR",
        "terminal_cold_boot": False,
        "category": "transient",
        "matched_signal": "default",
    }

DEFAULT_GCS_PROJECT_ID = ""
DEFAULT_GCS_BUCKET_NAME = ""
CANONICAL_GDRIVE_MODELS_DIR = "/content/drive/MyDrive/platodoom_models"

try:
    from platodoom.catalog import (
        GPU_TIER_SPECS as _SSOT_GPU_TIER_SPECS,
        export_colab_catalog_payload as _export_ssot_colab_payload,
        normalize_hardware_tier as _normalize_ssot_tier,
        resolve_hardware_stack as _resolve_ssot_stack,
        resolve_multi_model_agent_allocation as _resolve_ssot_multi_model_agents,
    )
except ImportError:
    _SSOT_GPU_TIER_SPECS = {}
    _export_ssot_colab_payload = None
    _normalize_ssot_tier = None
    _resolve_ssot_stack = None
    _resolve_ssot_multi_model_agents = None

DEFAULT_VLLM_VENV_DIR: str = "/opt/vllm-venv"
DEFAULT_VLLM_BIN: str = "/opt/vllm-venv/bin/vllm"
DEFAULT_VLLM_SPEC: str = "vllm==0.35.0"
QWEN4_VLLM_VENV_DIR: str = "/opt/vllm-qwen4-venv"
QWEN4_VLLM_BIN: str = "/opt/vllm-qwen4-venv/bin/vllm"
QWEN4_VLLM_SENTINEL_PATH: str = "/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json"
QWEN4_VLLM_WHEEL_INDEX_URL: str = "https://wheels.vllm.ai/nightly"
LLAMA_CPP_INSTALL_DIR: str = "/opt/llama-cpp"
LLAMA_CPP_SERVER_BIN: str = "/opt/llama-cpp/bin/llama-server"
LLAMA_CPP_SENTINEL_PATH: str = "/opt/llama-cpp/.platodoom_llama_cpp_ready.json"
LLAMA_CPP_MIN_RELEASE_TAG: str = "b5420"

try:
    from platodoom.catalog import (
        QWEN4_RUNTIME_PACKAGES as _SSOT_QWEN4_RUNTIME_PACKAGES,
        QWEN4_VLLM_WHEEL_SPEC as _SSOT_QWEN4_VLLM_WHEEL_SPEC,
        is_qwen4_model as _ssot_is_qwen4_model,
    )
    QWEN4_VLLM_WHEEL_SPEC: str = _SSOT_QWEN4_VLLM_WHEEL_SPEC
    QWEN4_RUNTIME_PACKAGES: Tuple[str, ...] = tuple(_SSOT_QWEN4_RUNTIME_PACKAGES)
except ImportError:
    _ssot_is_qwen4_model = None
    QWEN4_VLLM_WHEEL_SPEC = (
        "https://wheels.vllm.ai/54d590dfea08569e5b366ac52fa78aea37015697/"
        "vllm-0.35.0rc1.dev448%2Bg54d590dfe-cp38-abi3-manylinux_2_28_x86_64.whl"
    )
    QWEN4_RUNTIME_PACKAGES = (
        "transformers>=5.25.0,<5.26.0",
        "tiktoken",
        "ninja",
        "pillow",
        "hf_transfer",
        "fastsafetensors",
    )

def _get_ssot_catalog_payload(
    config: Optional[Mapping[str, Any]] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Returns the sole declarative Colab catalog payload from `platodoom.catalog.export_colab_catalog_payload()`."""
    if isinstance(catalog_payload, Mapping):
        payload = dict(catalog_payload)
        if "gpu_tier_specs" not in payload and isinstance(payload.get("hardware_tiers"), Mapping):
            payload["gpu_tier_specs"] = dict(payload["hardware_tiers"])
        elif "hardware_tiers" not in payload and isinstance(payload.get("gpu_tier_specs"), Mapping):
            payload["hardware_tiers"] = dict(payload["gpu_tier_specs"])
        return payload

    if not callable(_export_ssot_colab_payload):
        raise RuntimeError(
            "platodoom.catalog.export_colab_catalog_payload() is unavailable — refusing to synthesize shadow catalog."
        )
    try:
        exported = _export_ssot_colab_payload(config=config)
    except TypeError:
        exported = _export_ssot_colab_payload()
    if not isinstance(exported, Mapping) or not isinstance(exported.get("models"), Mapping):
        raise RuntimeError(
            "platodoom.catalog.export_colab_catalog_payload() returned an invalid schema payload."
        )
    return dict(exported)


def _resolve_gdrive_models_dir(config: Optional[Mapping[str, Any]] = None) -> str:
    """Resolves the canonical Google Drive model cache root (`/content/drive/MyDrive/platodoom_models`)."""
    env_dir = str(os.environ.get("PLATODOOM_GDRIVE_MODELS_DIR") or "").strip()
    if env_dir:
        return env_dir
    if isinstance(config, Mapping):
        storage_cfg = config.get("storage")
        if isinstance(storage_cfg, Mapping):
            cfg_dir = str(storage_cfg.get("gdrive_models_dir") or "").strip()
            if cfg_dir:
                return cfg_dir
    try:
        from platodoom.config import resolve_platodoom_config

        cfg = resolve_platodoom_config()
        cfg_dir = str(((cfg.get("storage") or {}) if isinstance(cfg, Mapping) else {}).get("gdrive_models_dir") or "").strip()
        if cfg_dir:
            return cfg_dir
    except Exception:
        pass
    return CANONICAL_GDRIVE_MODELS_DIR


def _normalize_engine_preference(raw_engine: Optional[str]) -> str:
    """Normalizes `--engine` preference to `'auto'`, `'vllm'`, or `'llama.cpp'`; raises on invalid values."""
    cleaned = str(raw_engine or "auto").strip().lower()
    if not cleaned or cleaned == "auto":
        return "auto"
    if cleaned == "vllm":
        return "vllm"
    if cleaned in ("llama.cpp", "llama_cpp", "llama-cpp", "llamacpp", "gguf"):
        return "llama.cpp"
    raise ValueError(f"Unsupported serving engine preference {raw_engine!r}; expected 'auto', 'vllm', or 'llama.cpp'.")


def _requires_qwen4_vllm_engine(
    model_alias: Optional[str] = None,
    stack_models: Optional[Any] = None,
) -> bool:
    """Returns True iff the primary model or any active model in stack_models belongs to the Qwen4 family."""
    def _is_q4(item: Any) -> bool:
        if item is None:
            return False
        if callable(_ssot_is_qwen4_model):
            try:
                if _ssot_is_qwen4_model(item):
                    return True
            except Exception:
                pass
        if isinstance(item, Mapping):
            raw = str(item.get("alias") or item.get("model_alias") or item.get("model") or item.get("hf_repo_id") or "")
            mt = str(item.get("model_type") or "").lower()
            if mt in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
                return True
        else:
            raw = str(item or "")
        low = raw.split("@", 1)[0].strip().lower()
        return any(tok in low for tok in ("qwen4", "cyber-frost-35b", "cyberfrost-35b"))

    if _is_q4(model_alias):
        return True
    parsed_stack = stack_models
    if isinstance(stack_models, str) and stack_models.strip():
        try:
            parsed_stack = json.loads(stack_models)
        except Exception:
            parsed_stack = [stack_models]
    if isinstance(parsed_stack, (list, tuple)):
        for entry in parsed_stack:
            if isinstance(entry, Mapping):
                ag = entry.get("agent_count")
                if ag is not None and int(ag) <= 0:
                    continue
            if _is_q4(entry):
                return True
    return False


class ColabStageLabelMap(dict):
    """Hybrid dict + sequence of dynamic Colab stage labels supporting both key and index lookups."""

    def __init__(self, mapping: Dict[str, str], ordered: List[str]) -> None:
        super().__init__(mapping)
        self._ordered = list(ordered)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, (int, slice)):
            return self._ordered[key]
        return super().__getitem__(key)

    def as_list(self) -> List[str]:
        return list(self._ordered)


def get_colab_stage_labels(
    model_alias: Optional[str] = None,
    gpu_tier: Optional[str] = None,
    engine_preference: Optional[str] = None,
    precision_tier: Optional[str] = None,
) -> ColabStageLabelMap:
    """Returns dynamic Cell 1-6 progress descriptions reflecting the selected model, active engine, and GPU tier."""
    raw_model = str(model_alias or UNIFIED_MODEL_ALIAS).strip() or UNIFIED_MODEL_ALIAS
    effective_model = raw_model.split("@", 1)[0].strip() or UNIFIED_MODEL_ALIAS
    catalog_snap = _get_ssot_catalog_payload()
    model_entry = (catalog_snap.get("models") or {}).get(effective_model)
    model_entry = dict(model_entry) if isinstance(model_entry, Mapping) else {}
    effective_gpu = str(gpu_tier or model_entry.get("preferred_gpu") or "T4").strip() or "T4"
    norm_engine = "auto"
    if engine_preference:
        try:
            norm_engine = _normalize_engine_preference(engine_preference)
        except ValueError:
            norm_engine = str(engine_preference).strip().lower()

    pvars = model_entry.get("precision_variants") if isinstance(model_entry.get("precision_variants"), Mapping) else {}
    prec_key = str(precision_tier or "").strip().upper()
    if prec_key and prec_key in pvars and isinstance(pvars[prec_key], Mapping) and pvars[prec_key].get("hf_repo_id"):
        repo_label = str(pvars[prec_key]["hf_repo_id"])
    else:
        repo_label = str(model_entry.get("quantized_hf_repo_id") or model_entry.get("hf_repo_id") or raw_model)
    if norm_engine == "llama.cpp":
        cell2_label = f"Cell 2/6: Verifying {effective_gpu} GPU/RAM/disk & provisioning on-demand CUDA llama.cpp (llama-server)"
        cell3_label = f"Cell 3/6: Staging target GGUF artifact for {raw_model} (Drive / HuggingFace Hub)"
        cell4_label = f"Cell 4/6: Booting Port-8000 Supervisor & native llama.cpp (--fit on) engine for {raw_model} on {effective_gpu}"
    elif _requires_qwen4_vllm_engine(effective_model) and norm_engine != "llama.cpp":
        cell2_label = (
            f"Cell 2/6: Verifying {effective_gpu} GPU/RAM/disk & provisioning active Qwen4 engine "
            "(/opt/vllm-qwen4-venv or CUDA llama.cpp)"
        )
        cell3_label = f"Cell 3/6: Staging single-format checkpoint for {raw_model} ({repo_label}) from Drive / HuggingFace Hub"
        cell4_label = f"Cell 4/6: Booting Port-8000 Dual-Engine Supervisor for {raw_model} on {effective_gpu}"
    else:
        cell2_label = f"Cell 2/6: Verifying {effective_gpu} GPU/RAM/disk, routing engine & provisioning active runtime"
        cell3_label = f"Cell 3/6: Staging {raw_model} ({repo_label}) single-format weights from Drive / HuggingFace Hub"
        cell4_label = f"Cell 4/6: Booting Port-8000 Dual-Engine Supervisor (vLLM / llama.cpp) for {raw_model} on {effective_gpu}"

    cell1_label = "Cell 1/6: Bootstrapping SSOT catalog snapshot & lightweight host utilities"
    ordered = [
        f"Stage 0: Allocating Google Colab {effective_gpu} GPU VM for {raw_model}",
        cell1_label,
        cell2_label,
        cell3_label,
        cell4_label,
        "Cell 5/6: Opening public HTTPS tunnel & publishing redacted per-directory endpoint metadata",
        f"Cell 6/6: Verifying {raw_model} readiness & running active serving supervision loop",
    ]
    mapping = {
        "stage_0": ordered[0],
        "cell_1": ordered[1],
        "cell_2": ordered[2],
        "cell_3": ordered[3],
        "cell_4": ordered[4],
        "cell_5": ordered[5],
        "cell_6": ordered[6],
        "model_alias": raw_model,
        "gpu_tier": effective_gpu,
        "engine": norm_engine,
        "source": str(model_entry.get("source") or "hf_hub"),
    }
    return ColabStageLabelMap(mapping, ordered)


class DirectoryLockPaths(tuple):
    """Hybrid 3-tuple (lock_path, pid_path, mirror_pid_path) that also supports dict-style key lookup."""

    def __new__(cls, lock_path: Path, pid_path: Path, mirror_pid_path: Path, meta: Dict[str, Any]):
        instance = super().__new__(cls, (lock_path, pid_path, mirror_pid_path))
        instance._meta = meta
        return instance

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str):
            return self._meta[key]
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        return self._meta.get(key, default)

    def keys(self):
        return self._meta.keys()

    def items(self):
        return self._meta.items()

    def values(self):
        return self._meta.values()

    def __contains__(self, item: Any) -> bool:
        if isinstance(item, str):
            return item in self._meta
        return super().__contains__(item)


def resolve_colab_endpoint_registry_paths(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
) -> List[Path]:
    """Resolves per-directory or interactive-session endpoint registry paths without cross-directory pollution (FR-2.1.2, FR-3.1, FR-3.2)."""
    if session_slug and str(session_slug).strip():
        slug = str(session_slug).strip()
        sdir = resolve_platodoom_session_dir(slug)
        return [sdir / "endpoint.json"]

    if repo_dir is None and include_global:
        return _api_resolve_colab_endpoint_registry_paths(repo_dir=None, include_global=True)

    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    paths: List[Path] = [
        project_root / ".sandcastle" / "colab_qwen_endpoint.json",
        Path.home() / ".sandcastle" / "daemons" / dir_slug / "colab_qwen_endpoint.json",
    ]
    if (project_root / "multi-stage-blackboard-pipeline.mts").is_file() and not (
        project_root / ".sandcastle" / "multi-stage-blackboard-pipeline.mts"
    ).is_file():
        paths.append(project_root / "colab_qwen_endpoint.json")
    if include_global:
        paths.append(Path.home() / ".sandcastle" / "colab_qwen_endpoint.json")

    deduped: List[Path] = []
    seen: set[str] = set()
    for p in paths:
        resolved_str = str(p.resolve()) if p.exists() else str(p)
        if resolved_str not in seen:
            seen.add(resolved_str)
            deduped.append(p)
    return deduped


def _extract_live_probe_model_metadata(
    probe: Optional[Mapping[str, Any]],
    target_model: Optional[str] = None,
) -> Dict[str, Any]:
    """Extracts authoritative live `/v1/models` fields so `.sandcastle/colab_qwen_endpoint.json` matches server truth (Spec 874 §4.5)."""
    if not isinstance(probe, Mapping):
        return {}
    details_map = probe.get("model_details")
    served_list = [str(m) for m in (probe.get("served_models") or probe.get("models") or []) if str(m).strip()]
    out: Dict[str, Any] = {}
    if served_list:
        out["served_models"] = served_list
        out["resident_models"] = list(served_list)

    if not isinstance(details_map, Mapping) or not details_map:
        return out

    clean_target = str(target_model or "").strip().split("@", 1)[0].strip()
    matched_id: Optional[str] = None
    matched_rec: Optional[Mapping[str, Any]] = None

    if clean_target:
        if clean_target in details_map and isinstance(details_map[clean_target], Mapping):
            matched_id = clean_target
            matched_rec = details_map[clean_target]
        else:
            accepted = resolve_expected_model_identifiers(clean_target)
            for mid, rec in details_map.items():
                if not isinstance(rec, Mapping):
                    continue
                mid_s = str(mid).strip()
                root_s = str(rec.get("root") or "").strip().lower()
                if mid_s.lower() in accepted or (root_s and root_s in accepted):
                    matched_id = mid_s
                    matched_rec = rec
                    break

    if matched_rec is None:
        if len(details_map) == 1:
            only_k, only_v = next(iter(details_map.items()))
            if isinstance(only_v, Mapping):
                matched_id = str(only_k).strip()
                matched_rec = only_v
        elif served_list and served_list[0] in details_map and isinstance(details_map[served_list[0]], Mapping):
            matched_id = served_list[0]
            matched_rec = details_map[served_list[0]]

    if not isinstance(matched_rec, Mapping):
        return out

    if matched_id:
        out["active_model"] = matched_id
        out["model"] = matched_id

    for len_key in ("active_context_length", "max_model_len", "context_length", "contextWindow"):
        val = matched_rec.get(len_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and int(val) > 0:
            out["active_context_length"] = int(val)
            out["max_model_len"] = int(val)
            break

    max_out = matched_rec.get("max_output_tokens")
    if isinstance(max_out, (int, float)) and not isinstance(max_out, bool) and int(max_out) > 0:
        out["max_output_tokens"] = int(max_out)

    for str_key in ("engine", "backend", "checkpoint_id", "memory_placement", "gpu_tier", "compute_capability"):
        val = matched_rec.get(str_key) or probe.get(str_key)
        if val is not None and str(val).strip():
            out[str_key] = str(val).strip()
    if "engine" in out and "backend" not in out:
        out["backend"] = out["engine"]
    elif "backend" in out and "engine" not in out:
        out["engine"] = out["backend"]
    if "gpu_tier" in out:
        out["gpu_type"] = out["gpu_tier"]
        out["colab_gpu_type"] = "A100" if out["gpu_tier"] == "A100-80GB" else out["gpu_tier"]

    for num_key in ("vram_total_gib", "vram_free_gib", "host_ram_total_gib", "host_ram_available_gib"):
        val = matched_rec.get(num_key) if matched_rec.get(num_key) is not None else probe.get(num_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and float(val) >= 0:
            out[num_key] = round(float(val), 2)
    if "vram_total_gib" in out:
        out["vram_gb"] = out["vram_total_gib"]
        out["vram_total_gb"] = out["vram_total_gib"]

    raw_seqs = matched_rec.get("max_num_seqs")
    raw_batch = matched_rec.get("max_batch_size")
    eff_seqs = (
        int(raw_seqs)
        if isinstance(raw_seqs, (int, float)) and not isinstance(raw_seqs, bool) and int(raw_seqs) > 0
        else (
            int(raw_batch)
            if isinstance(raw_batch, (int, float)) and not isinstance(raw_batch, bool) and int(raw_batch) > 0
            else None
        )
    )
    if eff_seqs is not None:
        out["max_num_seqs"] = eff_seqs
        out["max_batch_size"] = int(raw_batch) if isinstance(raw_batch, (int, float)) and not isinstance(raw_batch, bool) and int(raw_batch) > 0 else eff_seqs

    raw_prec = str(matched_rec.get("precision") or matched_rec.get("precision_tier") or "").strip().upper()
    if raw_prec:
        out["precision"] = raw_prec
        out["precision_tier"] = raw_prec

    if isinstance(matched_rec.get("reasoning"), bool):
        out["reasoning"] = bool(matched_rec["reasoning"])

    if isinstance(matched_rec.get("vision"), bool):
        out["vision"] = bool(matched_rec["vision"])
    in_mods = matched_rec.get("input_modalities") or matched_rec.get("input")
    if isinstance(in_mods, list) and in_mods:
        out["input_modalities"] = [str(m) for m in in_mods if str(m).strip()]
        if "vision" not in out:
            out["vision"] = "image" in [m.lower() for m in out["input_modalities"]]
    else:
        h_map = probe.get("health") if isinstance(probe.get("health"), Mapping) else {}
        h_mods = h_map.get("input_modalities") if isinstance(h_map, Mapping) else None
        if isinstance(h_mods, list) and h_mods:
            out["input_modalities"] = [str(m) for m in h_mods if str(m).strip()]
            if "vision" not in out:
                out["vision"] = "image" in [m.lower() for m in out["input_modalities"]]
        elif "vision" in out:
            out["input_modalities"] = ["text", "image"] if out["vision"] else ["text"]

    return out


def register_colab_qwen_endpoint(
    endpoint_url: str,
    metadata: Optional[Dict[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """Persists the live HTTPS Colab endpoint URL and per-directory or interactive-session metadata atomically (FR-2.1.2, FR-3.2)."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_epoch = time.time()

    enriched_meta: Dict[str, Any] = {
        "dir_slug": dir_slug,
        "session_slug": effective_slug,
        "session_type": "interactive" if (session_slug and str(session_slug).strip().startswith("platodoom-chat-")) else "pipeline",
        "project_root": str(project_root),
        "offline_reason": None,
        "error_code": None,
        "terminal_cold_boot": False,
        "checked_at": now_iso,
        "updated_at": now_iso,
        "updated_at_epoch": now_epoch,
        "heartbeat_epoch": now_epoch,
    }
    if metadata:
        enriched_meta.update(metadata)
    enriched_meta["dir_slug"] = dir_slug
    enriched_meta["session_slug"] = effective_slug
    enriched_meta["project_root"] = str(project_root)

    base_url = normalize_colab_endpoint_url(endpoint_url)
    if not base_url:
        raise ValueError("Cannot register an empty Colab endpoint URL.")

    record: Dict[str, Any] = {
        "endpoint_url": base_url,
        "chat_completions_url": f"{base_url}/chat/completions",
        "models_url": f"{base_url}/models",
        "model": str(enriched_meta.get("active_model") or enriched_meta.get("model") or UNIFIED_MODEL_ALIAS),
        "max_parallel_agents": None,
        "max_num_seqs": None,
        "max_model_len": None,
        "max_num_batched_tokens": None,
        "status": "Online",
        **enriched_meta,
    }
    record["endpoint_url"] = base_url

    has_secret = bool(record.get("bearer_token") or record.get("auth_token") or (session_slug and str(session_slug).strip()))
    file_mode = 0o600 if has_secret else None

    written_paths: List[str] = []
    for reg_path in resolve_colab_endpoint_registry_paths(
        project_root, include_global=include_global, session_slug=session_slug
    ):
        try:
            sig = inspect.signature(atomic_write_json)
            if "mode" in sig.parameters:
                atomic_write_json(reg_path, record, mode=file_mode)
            else:
                atomic_write_json(reg_path, record)
                if file_mode is not None:
                    try:
                        os.chmod(str(reg_path), file_mode)
                    except OSError:
                        pass
            written_paths.append(str(reg_path))
        except Exception:
            continue

    record["registry_paths"] = written_paths
    return record


def probe_colab_qwen_endpoint(
    endpoint_url: str,
    api_key: Optional[str] = None,
    timeout_sec: float = 5.0,
    verify_inference: bool = False,
    verify_vision_inference: bool = False,
    inference_timeout_sec: Optional[float] = None,
    expected_model: Optional[str] = None,
    bearer_token: Optional[str] = None,
    dns_retry_window_sec: float = 0.0,
    dns_retry_interval_sec: float = 1.5,
    allow_local_loopback_fallback: bool = False,
    local_loopback_url: str = "http://127.0.0.1:8000/v1",
    fetch_health: bool = False,
    _sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """Probes GET /v1/models (<= 5s per request), strictly validates `expected_model` when supplied,
    honors PLATODOOM_TUNNEL_TOKEN + SANDCASTLE_VLLM_API_KEY, and optionally retries transient tunnel DNS propagation delays.
    """
    sig = inspect.signature(_api_probe_colab_qwen_endpoint)
    if "verify_inference" in sig.parameters:
        forward_kwargs: Dict[str, Any] = {
            "api_key": api_key,
            "timeout_sec": timeout_sec,
            "verify_inference": verify_inference,
            "verify_vision_inference": verify_vision_inference,
            "inference_timeout_sec": inference_timeout_sec,
            "expected_model": expected_model,
            "bearer_token": bearer_token,
            "dns_retry_window_sec": dns_retry_window_sec,
            "dns_retry_interval_sec": dns_retry_interval_sec,
            "allow_local_loopback_fallback": allow_local_loopback_fallback,
            "local_loopback_url": local_loopback_url,
            "fetch_health": fetch_health,
            "_sleep_fn": _sleep_fn,
        }
        if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
            forward_kwargs = {k: v for k, v in forward_kwargs.items() if k in sig.parameters}
        res = _api_probe_colab_qwen_endpoint(endpoint_url, **forward_kwargs)
        res.setdefault("online", bool(res.get("ok", False)))
        res.setdefault("ok", bool(res.get("online", False)))
        return res

    eff_key = (
        bearer_token
        or api_key
        or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or os.environ.get("VLLM_API_KEY")
    )
    base_res = _api_probe_colab_qwen_endpoint(endpoint_url, api_key=eff_key, timeout_sec=timeout_sec)
    is_online = bool(base_res.get("online", base_res.get("ok", False)))
    base_res["online"] = is_online
    base_res["ok"] = is_online
    if not is_online:
        base_res["inference_verified"] = False
        return base_res

    if not verify_inference:
        base_res.setdefault("inference_verified", False)
        return base_res

    base_url = normalize_colab_endpoint_url(endpoint_url)
    token = eff_key or "EMPTY"
    served_models = base_res.get("models") or []
    target_model = served_models[0] if served_models else UNIFIED_MODEL_ALIAS
    live_engine = str(base_res.get("engine") or "").strip().lower()
    live_placement = str(base_res.get("memory_placement") or "").strip().lower()
    if not live_engine and isinstance(base_res.get("model_details"), Mapping):
        for _md in base_res["model_details"].values():
            if isinstance(_md, Mapping):
                live_engine = str(_md.get("engine") or _md.get("backend") or "").strip().lower()
                live_placement = str(_md.get("memory_placement") or live_placement).strip().lower()
                if live_engine:
                    break
    eff_inf_timeout: Optional[float] = (
        max(2.0, float(inference_timeout_sec)) if inference_timeout_sec is not None else None
    )
    warmup_payload = {
        "model": target_model,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 16,
        "temperature": 0.0,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(warmup_payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "ngrok-skip-browser-warning": "true",
            "User-Agent": "Sandcastle-Colab-Probe/1.0",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=eff_inf_timeout) as resp:
            inf_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if resp.status != 200:
                return {
                    **base_res,
                    "online": False,
                    "ok": False,
                    "inference_verified": False,
                    "error": f"Inference warm-up HTTP {resp.status}",
                }
            body = json.loads(resp.read().decode("utf-8"))
            choices = body.get("choices") or []
            if not choices or not isinstance(choices[0], dict):
                return {
                    **base_res,
                    "online": False,
                    "ok": False,
                    "inference_verified": False,
                    "error": "Inference warm-up returned empty choices",
                }
            return {
                **base_res,
                "online": True,
                "ok": True,
                "inference_verified": True,
                "inference_latency_ms": inf_latency_ms,
                "error": None,
            }
    except Exception as exc:
        return {
            **base_res,
            "online": False,
            "ok": False,
            "inference_verified": False,
            "error": f"Inference warm-up probe failed: {exc}",
        }


def is_pid_alive(pid: Optional[int]) -> bool:
    """Checks whether a local OS process PID is alive (and not a defunct zombie) without sending a termination signal (FR-3.2)."""
    return _leases_is_pid_alive(pid)


def resolve_directory_lock_paths(
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> DirectoryLockPaths:
    """Returns (lock_path, pid_path, mirror_pid_path) for <project_root> or interactive <session_slug>."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    if session_slug and str(session_slug).strip():
        slug = str(session_slug).strip()
        sdir = resolve_platodoom_session_dir(slug)
        lock_path = sdir / "keepalive.lock"
        pid_path = sdir / "keepalive.pid"
        mirror_pid_path = sdir / "colab_keepalive.pid"
        log_path = sdir / "keepalive_daemon.log"
        meta = {
            "project_root": project_root,
            "dir_slug": dir_slug,
            "session_slug": slug,
            "sandcastle_dir": sdir,
            "daemon_home_dir": sdir,
            "lock_path": lock_path,
            "pid_path": pid_path,
            "mirror_pid_path": mirror_pid_path,
            "log_path": log_path,
        }
        return DirectoryLockPaths(lock_path, pid_path, mirror_pid_path, meta)

    sc_dir = project_root / ".sandcastle"
    sc_dir.mkdir(parents=True, exist_ok=True)
    daemon_home_dir = Path.home() / ".sandcastle" / "daemons" / dir_slug
    daemon_home_dir.mkdir(parents=True, exist_ok=True)
    lock_path = sc_dir / "colab_keepalive.lock"
    pid_path = sc_dir / "colab_keepalive.pid"
    mirror_pid_path = daemon_home_dir / "colab_keepalive.pid"
    log_path = sc_dir / "colab_keepalive_daemon.log"
    meta = {
        "project_root": project_root,
        "dir_slug": dir_slug,
        "session_slug": dir_slug,
        "sandcastle_dir": sc_dir,
        "daemon_home_dir": daemon_home_dir,
        "lock_path": lock_path,
        "pid_path": pid_path,
        "mirror_pid_path": mirror_pid_path,
        "log_path": log_path,
    }
    return DirectoryLockPaths(lock_path, pid_path, mirror_pid_path, meta)


resolve_directory_lock_and_pid_paths = resolve_directory_lock_paths


def try_acquire_directory_lock(
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> Optional[int]:
    """Acquires non-blocking exclusive advisory lock (LOCK_EX | LOCK_NB) on the directory or interactive session lockfile."""
    if repo_dir is not None and str(repo_dir).endswith(".lock") and not session_slug:
        lock_path = Path(repo_dir).expanduser().resolve()
        lock_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        lock_path, _, _ = resolve_directory_lock_paths(repo_dir, session_slug=session_slug)

    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("utf-8"))
        os.fsync(fd)
        return fd
    except (BlockingIOError, OSError):
        os.close(fd)
        return None


def release_directory_lock(
    lock_fd: Optional[int],
    lock_path: Optional[Path | str] = None,
) -> None:
    """Releases and closes an acquired per-directory advisory lock file descriptor, unlinking lock_path if provided."""
    if lock_fd is None:
        return
    if lock_path is not None:
        try:
            Path(lock_path).unlink(missing_ok=True)
        except OSError:
            pass
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(lock_fd)
    except OSError:
        pass


_PROTECTED_CHROME_PROFILE_NAMES = frozenset(
    {
        "colab_auth_mock",
        "minimax",
        "character_swap",
        "headless_default",
    }
)


def _cleanup_headless_chrome_profile(
    profile_dir: Path | str,
    *,
    profiles_root: Optional[Path] = None,
) -> bool:
    """
    Safely deletes a transient `headless_<slug>` Chrome profile directory (`ERR-20-09` #5).
    Strictly restricted to direct `headless_*` children of `~/.mcp-colab/chrome_profiles/`
    (never touching `colab_auth_mock`, `minimax`, `character_swap`, or `headless_default`).
    """
    try:
        root = (
            Path(profiles_root).expanduser().resolve()
            if profiles_root is not None
            else (Path.home() / ".mcp-colab" / "chrome_profiles").resolve()
        )
        p = Path(profile_dir).expanduser().resolve()
    except OSError:
        return False
    name_l = p.name.lower()
    if (
        p.parent != root
        or not p.name.startswith("headless_")
        or p.name == "headless_"
        or name_l in _PROTECTED_CHROME_PROFILE_NAMES
        or "minimax" in name_l
        or "character_swap" in name_l
    ):
        return False
    if not p.exists():
        return False
    shutil.rmtree(p, ignore_errors=True)
    return not p.exists()


def _sweep_stale_headless_profiles(
    profiles_root: Optional[Path] = None,
    *,
    exclude_slug: Optional[str] = None,
) -> int:
    """
    Opportunistically reclaims orphaned `headless_<slug>` Chrome profile directories that have no
    active Chrome/Brave process holding them (`ERR-20-09` #5).
    """
    try:
        root = (
            Path(profiles_root).expanduser().resolve()
            if profiles_root is not None
            else (Path.home() / ".mcp-colab" / "chrome_profiles").resolve()
        )
    except OSError:
        return 0
    if not root.is_dir():
        return 0

    exclude_name = f"headless_{exclude_slug.strip()}" if (exclude_slug and str(exclude_slug).strip()) else None
    running_cmdlines = ""
    try:
        ps_out = subprocess.run(
            ["ps", "-ax", "-o", "command="],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if ps_out.returncode == 0:
            running_cmdlines = ps_out.stdout or ""
    except Exception:
        running_cmdlines = ""

    cleaned = 0
    try:
        entries = list(root.iterdir())
    except OSError:
        return 0
    for entry in entries:
        try:
            if not entry.is_dir() or entry.is_symlink():
                continue
            if not entry.name.startswith("headless_") or entry.name == "headless_":
                continue
            if entry.name.lower() in _PROTECTED_CHROME_PROFILE_NAMES:
                continue
            if exclude_name and entry.name == exclude_name:
                continue
            if _is_chromium_profile_singleton_alive(entry):
                continue
            resolved_str = str(entry.resolve())
            if running_cmdlines and (resolved_str in running_cmdlines or f"--user-data-dir={entry}" in running_cmdlines):
                continue
            if _cleanup_headless_chrome_profile(entry, profiles_root=root):
                cleaned += 1
        except Exception:
            continue
    return cleaned


def write_directory_daemon_pid_record(
    repo_dir: Optional[Path | str] = None,
    gpu_profile: Optional[Dict[str, Any]] = None,
    started_at: Optional[str] = None,
    *,
    pid: Optional[int] = None,
    endpoint_url: str = "",
    gpu_tier: str = "",
    colab_url: Optional[str] = None,
    status: str = "Provisioning",
    session_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """Writes PID & GPU tier metadata atomically to <project_root>/.sandcastle/colab_keepalive.pid (or session dir)."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    lock_path, pid_path, mirror_pid_path = resolve_directory_lock_paths(project_root, session_slug=session_slug)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    resolved_gpu_type = gpu_tier or (gpu_profile or {}).get("gpu_type", "T4")
    resolved_colab_gpu = (gpu_profile or {}).get("colab_gpu_type", resolved_gpu_type)
    rec: Dict[str, Any] = {
        "pid": int(pid) if pid is not None else os.getpid(),
        "dir_slug": dir_slug,
        "session_slug": effective_slug,
        "project_root": str(project_root),
        "gpu_type": resolved_gpu_type,
        "colab_gpu_type": resolved_colab_gpu,
        "colab_notebook_url": colab_url or "",
        "endpoint_url": endpoint_url,
        "status": status,
        "started_at": started_at or now_iso,
        "updated_at": now_iso,
        "updated_at_epoch": time.time(),
    }
    for p in (pid_path, mirror_pid_path):
        try:
            atomic_write_json(p, rec)
        except Exception:
            pass
    return rec


write_directory_daemon_pid = write_directory_daemon_pid_record


def read_directory_daemon_pid_record(
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Reads the directory's or session's keepalive.pid record if present and annotates PID liveness."""
    project_root = resolve_project_root(repo_dir)
    lock_path, pid_path, mirror_pid_path = resolve_directory_lock_paths(project_root, session_slug=session_slug)
    for p in (pid_path, mirror_pid_path):
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("pid"), int):
                    data["alive"] = is_pid_alive(int(data["pid"]))
                    return data
            except Exception:
                continue
    if lock_path.is_file():
        try:
            raw_pid = lock_path.read_text(encoding="utf-8").strip()
            if raw_pid.isdigit():
                pid_val = int(raw_pid)
                return {
                    "pid": pid_val,
                    "dir_slug": compute_dir_slug(project_root),
                    "session_slug": str(session_slug).strip() if session_slug else compute_dir_slug(project_root),
                    "project_root": str(project_root),
                    "alive": is_pid_alive(pid_val),
                }
        except Exception:
            pass
    return None


read_directory_daemon_pid = read_directory_daemon_pid_record


def is_directory_daemon_alive(
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> bool:
    """Checks whether a live Keep-Alive Daemon holds the directory/session lock or has an active PID."""
    project_root = resolve_project_root(repo_dir)
    pid_rec = read_directory_daemon_pid_record(project_root, session_slug=session_slug)
    if pid_rec and str(pid_rec.get("status") or "") not in ("Offline", "Failed", "Error") and is_pid_alive(pid_rec.get("pid")):
        return True
    lock_path, _, _ = resolve_directory_lock_paths(project_root, session_slug=session_slug)
    if not lock_path.is_file():
        return False
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except (BlockingIOError, OSError):
        return True
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def is_manual_launch_record(
    record: Optional[Mapping[str, Any]],
    lease_info: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Returns True iff `record` or its active lease explicitly marks Manual Colab ownership."""
    if isinstance(record, Mapping):
        if record.get("unattended") is True or record.get("orphaned") is True:
            return False
        lm = str(
            record.get("launch_mode") or record.get("endpoint_launch_mode") or ""
        ).strip().lower()
        om = str(record.get("ownership_mode") or "").strip().lower()
        if lm == "manual" or om == "manual_colab" or record.get("manual_launch") is True:
            if isinstance(lease_info, Mapping) and str(lease_info.get("status") or "").strip().lower() == "offline":
                return False
            return True
    if isinstance(lease_info, Mapping):
        if str(lease_info.get("status") or "").strip().lower() != "offline":
            lease_lm = str(lease_info.get("launch_mode") or "").strip().lower()
            if lease_lm == "manual":
                return True
    return False


def is_endpoint_daemon_verified(
    record: Optional[Dict[str, Any]],
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> bool:
    """
    Enforces FR-7.1 (No Unattended Tunnel Adoption) with FS-032 Manual Colab exemption:
    - Rejects explicitly unattended/orphaned records unconditionally.
    - Accepts verified Manual Colab endpoints (explicitly marked `launch_mode="manual"` /
      `ownership_mode="manual_colab"` / `manual_launch=True` or backed by an active manual lease)
      without requiring a local Selenium Keep-Alive Daemon PID.
    - For background/unmarked endpoints, requires a verified live local Keep-Alive Daemon PID
      (or active directory/session lock or live borrower owner lease).
    """
    if isinstance(record, dict) and (record.get("unattended") is True or record.get("orphaned") is True):
        return False

    lease_info: Optional[Dict[str, Any]] = None
    if isinstance(record, dict):
        ep_url_for_lease = str(record.get("endpoint_url") or "").strip()
        if ep_url_for_lease:
            try:
                lease_info = inspect_endpoint_leases(
                    ep_url_for_lease,
                    viewer_session_slug=session_slug,
                    env=env,
                )
            except Exception:
                lease_info = None
        if is_manual_launch_record(record, lease_info):
            return True

    if is_directory_daemon_alive(repo_dir, session_slug=session_slug):
        return True
    if not isinstance(record, dict):
        return False
    for pid_key in ("owned_daemon_pid", "daemon_pid"):
        raw_pid = record.get(pid_key)
        if isinstance(raw_pid, int) and is_pid_alive(raw_pid):
            return True
    if str(record.get("gpu_role") or "").strip().lower() == "borrower":
        adopted_pid = record.get("adopted_daemon_pid")
        if isinstance(adopted_pid, int) and is_pid_alive(adopted_pid):
            return True
        if isinstance(lease_info, dict):
            owner_dpid = lease_info.get("owner_daemon_pid")
            if isinstance(owner_dpid, int) and is_pid_alive(owner_dpid):
                return True
            if lease_info.get("owner_alive"):
                return True
    return False


_SAFE_DAEMON_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FORBIDDEN_DAEMON_SLUG_SUBSTRS: Tuple[str, ...] = (
    "minimax",
    "character_swap",
    "colab_auth_mock",
)


def _request_remote_colab_shutdown(
    endpoint_url: str,
    *,
    bearer_token: Optional[str] = None,
    reason: str = "owner_shutdown",
    unassign_runtime: bool = True,
    timeout_sec: float = 6.0,
) -> Dict[str, Any]:
    """Requests authenticated remote engine termination & `google.colab.runtime.unassign()` via `POST /v1/internal/shutdown`."""
    norm_ep = normalize_colab_endpoint_url(endpoint_url)
    if not norm_ep:
        return {"ok": False, "attempted": False, "error": "Empty endpoint URL"}
    origin = norm_ep[:-3] if norm_ep.endswith("/v1") else norm_ep
    url = f"{origin}/v1/internal/shutdown"
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
        "User-Agent": "Platodoom-Shutdown/1.0",
    }
    tok = str(bearer_token or "").strip()
    if tok and tok != "EMPTY":
        headers["Authorization"] = f"Bearer {tok}"
    body_bytes = json.dumps({"unassign_runtime": bool(unassign_runtime), "reason": str(reason)}).encode("utf-8")
    req = urllib.request.Request(url, data=body_bytes, headers=headers, method="POST")
    bounded_timeout = min(max(float(timeout_sec), 1.0), 8.0)
    try:
        with urllib.request.urlopen(req, timeout=bounded_timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else {}
            return {
                "ok": bool(resp.status == 200 and (not isinstance(parsed, dict) or parsed.get("ok", True))),
                "attempted": True,
                "http_status": int(resp.status),
                "response": parsed if isinstance(parsed, dict) else {"raw": raw[:240]},
                "error": None,
            }
    except urllib.error.HTTPError as herr:
        err_body = ""
        try:
            err_body = herr.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = str(herr)
        return {
            "ok": False,
            "attempted": True,
            "http_status": int(herr.code),
            "response": None,
            "error": f"HTTP {herr.code}: {err_body[:240]}",
        }
    except Exception as exc:
        return {
            "ok": False,
            "attempted": True,
            "http_status": None,
            "response": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _build_optional_gcs_store_for_4plane_lock(
    repo_dir: Optional[Path | str] = None,
    *,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Any]:
    """
    Resolves an optional `FilmsGCSStore` for 4-Plane Lock remote GCS checks (Planes 1–2)
    ONLY when a GCS bucket is configured AND local credentials exist on disk / ADC.
    Never fails offline/vLLM-only callers (Planes 2 local flocks + Plane 3 + Plane 4 always run).
    """
    if gcs is not None:
        return gcs
    try:
        bucket, project_id = _resolve_configured_gcs_bucket_and_project(repo_dir)
    except Exception:
        return None
    if not bucket:
        return None
    eff_env = dict(env) if env is not None else dict(os.environ)
    cred_candidates: List[Path] = []
    raw_gac = str(eff_env.get("GOOGLE_APPLICATION_CREDENTIALS") or "").strip()
    if raw_gac:
        cred_candidates.append(Path(raw_gac).expanduser())
    cred_candidates.append(Path.home() / ".config" / "gcloud" / "application_default_credentials.json")
    cred_candidates.append(Path.home() / ".platodoom" / "films" / "gcs_credentials.json")
    if not any(p.is_file() for p in cred_candidates):
        return None
    try:
        from platodoom.gcs_storage import FilmsGCSStore

        return FilmsGCSStore(bucket=bucket, project_id=project_id, env=eff_env)
    except Exception:
        return None


def _acquire_vllm_gpu_lock(
    *,
    launch_mode: str,
    effective_slug: str,
    model_alias: Optional[str] = None,
    repo_dir: Optional[Path | str] = None,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    adopt_session_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock before cold vLLM GPU provisioning."""
    eff_gcs = _build_optional_gcs_store_for_4plane_lock(repo_dir=repo_dir, gcs=gcs, env=env)
    return acquire_colab_gpu_lock(
        owner_entrypoint="provision_colab_serving",
        notebook_name="serve_sandcastle_vllm.ipynb",
        launch_mode=launch_mode,
        phase="vllm_serving",
        target_id=effective_slug,
        remote_state_ref=f"vllm:{effective_slug}",
        gcs=eff_gcs,
        env=env,
        adopt_session_id=adopt_session_id,
        health_probe_fn=health_probe_fn,
    )


def terminate_directory_daemon(
    repo_dir: Optional[Path | str] = None,
    timeout_sec: float = 5.0,
    session_slug: Optional[str] = None,
    daemon_pid_override: Optional[int] = None,
    skip_remote_shutdown: bool = False,
    unassign_timeout_sec: float = 6.0,
) -> Dict[str, Any]:
    """Cleanly stops owned remote Colab runtime (`POST /v1/internal/shutdown` -> `runtime.unassign()`)
    and terminates ONLY the target directory's or interactive session's Keep-Alive Daemon PID and headless_<slug> browser.
    Total teardown is bounded strictly `<= 15.0s`.
    """
    t_start = time.perf_counter()
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    if session_slug is not None:
        effective_slug = str(session_slug).strip()
        if not effective_slug:
            raise ValueError("Cannot terminate daemon with an empty session_slug.")
    else:
        effective_slug = str(dir_slug or "").strip()
        if not effective_slug:
            raise ValueError("Cannot terminate daemon with an empty effective_slug.")

    if not _SAFE_DAEMON_SLUG_RE.fullmatch(effective_slug):
        raise ValueError(
            f"Refusing to terminate daemon for unsafe session_slug {effective_slug!r}: "
            "must match [A-Za-z0-9][A-Za-z0-9._-]* with no wildcards or path separators."
        )
    slug_lower = effective_slug.lower()
    if any(bad in slug_lower for bad in _FORBIDDEN_DAEMON_SLUG_SUBSTRS):
        raise ValueError(
            f"Refusing to terminate non-serving or protected profile target {effective_slug!r}."
        )

    lock_path, pid_path, mirror_pid_path = resolve_directory_lock_paths(project_root, session_slug=session_slug)

    rec = read_directory_daemon_pid_record(project_root, session_slug=session_slug)
    reg = read_registered_endpoint(project_root, include_global=False, session_slug=session_slug) or {}
    reg_is_borrower = str(reg.get("gpu_role") or "").strip().lower() == "borrower"

    remote_shutdown: Dict[str, Any] = {"ok": False, "attempted": False, "skipped": True}
    reg_ep_url = str(reg.get("endpoint_url") or (rec or {}).get("endpoint_url") or "").strip()
    if not skip_remote_shutdown and not reg_is_borrower and reg_ep_url:
        reg_tok = (
            reg.get("bearer_token")
            or reg.get("auth_token")
            or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
            or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        )
        remote_shutdown = _request_remote_colab_shutdown(
            reg_ep_url,
            bearer_token=str(reg_tok) if reg_tok else None,
            reason=f"Owner daemon shutdown for {effective_slug}",
            unassign_runtime=True,
            timeout_sec=min(max(float(unassign_timeout_sec), 1.0), 6.0),
        )

    pid: Optional[int] = None
    if isinstance(daemon_pid_override, int) and not isinstance(daemon_pid_override, bool) and daemon_pid_override > 1:
        pid = int(daemon_pid_override)
    elif rec and isinstance(rec.get("pid"), int):
        pid = int(rec["pid"])
    elif isinstance(reg.get("owned_daemon_pid"), int):
        pid = int(reg["owned_daemon_pid"])
    elif not reg_is_borrower and isinstance(reg.get("daemon_pid"), int):
        pid = int(reg["daemon_pid"])

    remaining_budget = max(1.0, 13.5 - (time.perf_counter() - t_start))
    local_wait = min(max(float(timeout_sec), 1.0), remaining_budget)
    terminated = False
    if pid and pid != os.getpid() and is_pid_alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
            deadline = time.time() + local_wait
            while time.time() < deadline and is_pid_alive(pid):
                time.sleep(0.15)
            if is_pid_alive(pid):
                os.kill(pid, signal.SIGKILL)
            terminated = True
        except Exception:
            pass

    profiles_root = (Path.home() / ".mcp-colab" / "chrome_profiles").resolve()
    profile_dir = (profiles_root / f"headless_{effective_slug}").resolve()
    if (
        profile_dir.parent == profiles_root
        and profile_dir.name == f"headless_{effective_slug}"
        and profile_dir.name != "headless_"
        and "minimax" not in str(profile_dir).lower()
    ):
        try:
            subprocess.run(
                ["pkill", "-f", str(profile_dir)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        except Exception:
            pass
        if profile_dir.exists():
            time.sleep(0.25)
            _cleanup_headless_chrome_profile(profile_dir, profiles_root=profiles_root)

    for p in (pid_path, mirror_pid_path):
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass

    if lock_path.exists() and (not pid or not is_pid_alive(pid)):
        try:
            _lfd = os.open(str(lock_path), os.O_RDWR)
            try:
                fcntl.flock(_lfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                release_directory_lock(_lfd, lock_path=lock_path)
            except (BlockingIOError, OSError):
                try:
                    os.close(_lfd)
                except OSError:
                    pass
        except OSError:
            pass

    mark_endpoint_offline(
        repo_dir=project_root,
        reason=f"Keep-Alive Daemon stopped for {effective_slug}.",
        include_global=False,
        session_slug=session_slug,
    )
    try:
        cur_gpu_lock = inspect_colab_gpu_lock()
        if isinstance(cur_gpu_lock, Mapping) and str(cur_gpu_lock.get("phase") or "").strip().lower() == "vllm_serving":
            lock_target = str(cur_gpu_lock.get("target_id") or "").strip()
            lock_pid = cur_gpu_lock.get("owner_pid")
            lock_ref = str(cur_gpu_lock.get("remote_state_ref") or "").strip()
            if (
                lock_target == effective_slug
                or (pid is not None and lock_pid == pid)
                or lock_ref == f"vllm:{effective_slug}"
                or (reg_ep_url and lock_ref == reg_ep_url)
            ):
                release_colab_gpu_lock(
                    str(cur_gpu_lock.get("session_id") or ""),
                    terminal_verified=bool(remote_shutdown.get("ok")),
                    reason=f"terminate_directory_daemon:{effective_slug}",
                )
    except Exception:
        pass
    return {
        "ok": True,
        "terminated": terminated,
        "pid": pid,
        "dir_slug": dir_slug,
        "session_slug": effective_slug,
        "project_root": str(project_root),
        "remote_shutdown": remote_shutdown,
    }


def _detect_chromium_browser_binary() -> Optional[str]:
    """Cross-platform lookup for Brave / Google Chrome / Chromium binary."""
    env_bin = str(os.environ.get("PLATODOOM_BROWSER_BIN") or "").strip()
    if env_bin and os.path.exists(env_bin):
        return env_bin

    candidates: List[str] = [
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for cmd_name in ("brave-browser", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(cmd_name)
        if found:
            candidates.append(found)
    for base_env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base_dir = os.environ.get(base_env)
        if base_dir:
            candidates.extend(
                [
                    str(Path(base_dir) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"),
                    str(Path(base_dir) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                ]
            )
    for cand in candidates:
        if cand and os.path.exists(cand):
            return cand
    return None


def _find_selenium_python_executable() -> str:
    """Returns a Python interpreter path guaranteed to have `selenium` installed."""
    candidates = [
        sys.executable,
        str(Path.home() / ".platodoom" / "venv" / "bin" / "python3"),
        str(Path.home() / ".platodoom" / "venv" / "Scripts" / "python.exe"),
        "/opt/anaconda3/bin/python",
        str(REPO_ROOT / ".sandcastle" / "bin" / "python3"),
    ]
    for cand in candidates:
        if not cand or not Path(cand).is_file():
            continue
        if cand == sys.executable:
            try:
                import selenium  # noqa: F401
                return str(Path(cand).resolve())
            except ImportError:
                continue
        try:
            res = subprocess.run(
                [cand, "-c", "import selenium"],
                capture_output=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                return str(Path(cand).resolve())
        except Exception:
            continue
    return sys.executable


def _resolve_chromedriver_executable() -> Optional[str]:
    """Resolves cached user chromedriver binary dynamically via Path.home(), webdriver_manager, or Selenium Manager."""
    wdm_root = Path.home() / ".wdm" / "drivers" / "chromedriver"
    if wdm_root.is_dir():
        for cand in sorted(wdm_root.glob("**/chromedriver*"), reverse=True):
            if cand.is_file() and os.access(str(cand), os.X_OK) and not cand.name.endswith(".txt"):
                return str(cand)
    sys_chromedriver = shutil.which("chromedriver")
    if sys_chromedriver and os.access(sys_chromedriver, os.X_OK):
        return str(sys_chromedriver)
    try:
        from webdriver_manager.chrome import ChromeDriverManager

        return str(ChromeDriverManager().install())
    except Exception:
        return None


def read_gpu_routing_profile(
    repo_dir: Optional[Path | str] = None,
    num_models: Optional[int] = None,
    peak_stage_models: Optional[int] = None,
    gpu_override: Optional[str] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Any] = None,
    model_allocations: Optional[Any] = None,
    engine_preference: Optional[str] = None,
    enable_vision: Optional[bool] = None,
) -> Dict[str, Any]:
    """Reads persisted `<project_root>/.sandcastle/colab_gpu_routing.json` (only for multi-agent pipeline runs)
    or computes the exact GPU/TPU routing profile for interactive `platodoom` sessions across all 8 hardware tiers.
    """
    project_root = resolve_project_root(repo_dir)
    alloc_input = model_allocations if model_allocations is not None else agent_counts
    if alloc_input is not None:
        return dict(
            route_gpu_for_multi_model_agents(
                alloc_input,
                gpu_override=gpu_override or "auto",
                repo_dir=project_root,
                engine_preference=engine_preference,
                enable_vision=bool(enable_vision),
            )
        )

    is_interactive_session = bool(
        (session_slug and str(session_slug).strip())
        or (gpu_override and str(gpu_override).strip())
        or (model_alias and str(model_alias).strip())
        or (stack_preset and str(stack_preset).strip())
        or stack_models
    )

    if num_models is not None or is_interactive_session:
        raw_ovr = str(gpu_override or "").strip()
        explicit_override: Optional[str] = None
        if raw_ovr and raw_ovr.lower() not in ("auto", "none"):
            explicit_override = (
                _normalize_ssot_tier(raw_ovr, allow_auto=False) if callable(_normalize_ssot_tier) else raw_ovr
            )

        effective_num_models = num_models if num_models is not None else 1
        effective_peak_models = peak_stage_models if peak_stage_models is not None else 1
        route_kwargs: Dict[str, Any] = {
            "num_models": effective_num_models,
            "peak_stage_models": effective_peak_models,
            "gpu_override": explicit_override,
            "repo_dir": project_root,
        }
        if model_alias and str(model_alias).strip():
            route_kwargs["model_alias"] = str(model_alias).strip()
        if stack_preset:
            route_kwargs["stack_preset"] = stack_preset
        if stack_models:
            route_kwargs["stack_models"] = list(stack_models)
        if engine_preference is not None:
            route_kwargs["engine_preference"] = engine_preference
        if enable_vision is not None:
            route_kwargs["enable_vision"] = bool(enable_vision)
        profile = dict(route_gpu_for_model_count(**route_kwargs))
        if session_slug or (num_models is None and is_interactive_session):
            _tier_specs_map = _get_ssot_catalog_payload().get("gpu_tier_specs") or {}
            _resolved_gpu_key = str(profile.get("gpu_type") or explicit_override or "T4")
            _ssot_tier_spec = _tier_specs_map.get(_resolved_gpu_key) or {}
            tier_seqs = int(profile.get("max_num_seqs") or _ssot_tier_spec.get("max_num_seqs") or 32)
            profile["max_num_seqs"] = tier_seqs
            profile["maxNumSeqs"] = tier_seqs
            profile["max_parallel_agents"] = tier_seqs
            profile["maxParallelAgents"] = tier_seqs
            slot_cnt = len(profile.get("stack_models") or []) or 1
            profile["total_qwen_models"] = slot_cnt
            profile["totalQwenModels"] = slot_cnt
            profile["peak_stage_qwen_models"] = slot_cnt
            profile["peakStageQwenModels"] = slot_cnt
            if explicit_override:
                profile["override_mode"] = explicit_override
                profile["overrideMode"] = explicit_override
        return profile

    for reg_path in resolve_colab_endpoint_registry_paths(
        project_root, include_global=False, session_slug=session_slug
    ):
        routing_path = reg_path.parent / DEFAULT_GPU_ROUTING_FILENAME
        if routing_path.is_file():
            try:
                data = json.loads(routing_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    n_val = data.get("totalQwenModels", data.get("total_qwen_models", data.get("totalPlatodoomModels")))
                    peak_val = data.get("peakStageQwenModels", data.get("peak_stage_qwen_models"))
                    override_val = data.get("overrideMode", data.get("override_mode"))
                    persisted_counts = data.get("agentCounts", data.get("agent_counts"))
                    persisted_model = data.get("modelAlias", data.get("model_alias", data.get("model")))
                    persisted_preset = data.get("stackPreset", data.get("stack_preset"))
                    persisted_stack = data.get("stackModels", data.get("stack_models"))
                    if isinstance(persisted_counts, dict):
                        active_cnts = {str(k): int(v) for k, v in persisted_counts.items() if int(v or 0) > 0}
                        if len(active_cnts) >= 2:
                            return dict(
                                route_gpu_for_multi_model_agents(
                                    active_cnts,
                                    gpu_override=str(override_val or "auto"),
                                    repo_dir=project_root,
                                )
                            )
                        if len(active_cnts) == 1 and not persisted_model:
                            persisted_model = next(iter(active_cnts.keys()))
                    if n_val is not None:
                        return route_gpu_for_model_count(
                            num_models=int(n_val),
                            peak_stage_models=int(peak_val) if peak_val is not None else None,
                            gpu_override=str(override_val) if override_val else None,
                            repo_dir=project_root,
                            model_alias=str(persisted_model) if persisted_model else None,
                            stack_preset=str(persisted_preset) if persisted_preset else None,
                            stack_models=persisted_stack if isinstance(persisted_stack, list) else None,
                        )
            except Exception:
                continue

    return route_gpu_for_model_count(num_models=12, peak_stage_models=7)


def read_registered_endpoint(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Reads the active endpoint record from environment variables or per-directory / interactive-session local registry files."""
    env_url = (
        os.environ.get("PLATODOOM_ENDPOINT_URL")
        or os.environ.get("SANDCASTLE_VLLM_URL")
        or os.environ.get("VLLM_API_BASE")
        or ""
    )
    if env_url.strip():
        project_root = resolve_project_root(repo_dir)
        dir_slug = compute_dir_slug(project_root)
        return {
            "endpoint_url": normalize_colab_endpoint_url(env_url),
            "model": str(os.environ.get("PLATODOOM_MODEL") or "").strip(),
            "status": "Online",
            "dir_slug": dir_slug,
            "session_slug": str(session_slug).strip() if session_slug else dir_slug,
            "project_root": str(project_root),
            "max_parallel_agents": None,
            "max_model_len": None,
            "daemon_pid": os.getpid(),
            "bearer_token": os.environ.get("PLATODOOM_TUNNEL_TOKEN") or os.environ.get("SANDCASTLE_VLLM_API_KEY"),
            "source": "env",
        }

    project_root = resolve_project_root(repo_dir)
    for reg_path in resolve_colab_endpoint_registry_paths(
        project_root, include_global=include_global, session_slug=session_slug
    ):
        if reg_path.is_file():
            try:
                data = json.loads(reg_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data["registry_path"] = str(reg_path)
                    return data
            except Exception:
                continue
    return None


def update_registry_status(
    status: str,
    message: str,
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    extra: Optional[Dict[str, Any]] = None,
    session_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """Atomically writes explicit status, heartbeat epoch, and diagnostic message to per-directory or session registry files."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_epoch = time.time()
    targets = list(
        resolve_colab_endpoint_registry_paths(
            project_root, include_global=include_global, session_slug=session_slug
        )
    )

    merged_record: Dict[str, Any] = {}
    for reg_path in targets:
        try:
            data: Dict[str, Any] = {}
            if reg_path.is_file():
                try:
                    loaded = json.loads(reg_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        data = loaded
                except Exception:
                    data = {}
            data["status"] = status
            data["message"] = message
            data["dir_slug"] = dir_slug
            data["session_slug"] = effective_slug
            data["project_root"] = str(project_root)
            data["checked_at"] = now_iso
            data["updated_at"] = now_iso
            data["updated_at_epoch"] = now_epoch
            data["heartbeat_epoch"] = now_epoch
            if status != "Offline":
                data["offline_reason"] = None
                data["error_code"] = None
                data["terminal_cold_boot"] = False
            if extra:
                data.update(extra)
            atomic_write_json(reg_path, data)
            if not merged_record:
                merged_record = data
        except Exception:
            continue
    return merged_record


def mark_endpoint_offline(
    repo_dir: Optional[Path | str] = None,
    reason: str = "stale_tunnel",
    include_global: bool = False,
    colab_notebook_url: Optional[str] = None,
    session_slug: Optional[str] = None,
    error_code: Optional[str] = None,
    terminal_cold_boot: Optional[bool] = None,
) -> Dict[str, Any]:
    """Marks a stale or failed tunnel URL as Offline in the per-directory or interactive-session endpoint registry."""
    cls_info = classify_colab_cold_boot_error(
        reason=str(reason or ""),
        explicit_error_code=error_code,
    )
    eff_error_code = str(error_code).strip() if (error_code and str(error_code).strip()) else str(cls_info["error_code"])
    eff_terminal = (
        bool(terminal_cold_boot)
        if terminal_cold_boot is not None
        else bool(cls_info["terminal_cold_boot"])
    )
    extra: Dict[str, Any] = {
        "offline_reason": reason,
        "error_code": eff_error_code,
        "terminal_cold_boot": eff_terminal,
        "daemon_pid": None,
    }
    if colab_notebook_url:
        extra["colab_notebook_url"] = colab_notebook_url
    return update_registry_status(
        status="Offline",
        message=reason,
        repo_dir=repo_dir,
        include_global=include_global,
        extra=extra,
        session_slug=session_slug,
    )


def fetch_gcs_published_endpoint(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Checks optional configured gs://<user-bucket>/endpoints/colab_qwen_endpoint_<slug>.json when GCS is configured."""
    bucket_name, project_id = _resolve_configured_gcs_bucket_and_project(repo_dir)
    effective_bucket = bucket_name or GCS_BUCKET_NAME
    if not effective_bucket:
        return None
    try:
        from google.cloud import storage

        dir_slug = compute_dir_slug(repo_dir) if repo_dir is not None else None
        effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
        client = storage.Client(project=project_id) if project_id else storage.Client()
        bucket = client.bucket(effective_bucket)
        blob_candidates: List[str] = []
        if effective_slug:
            blob_candidates.append(f"endpoints/colab_qwen_endpoint_{effective_slug}.json")
        if include_global or not effective_slug:
            blob_candidates.append(GCS_ENDPOINT_BLOB)

        for blob_name in blob_candidates:
            blob = bucket.blob(blob_name)
            if not blob.exists(timeout=5):
                continue
            raw = blob.download_as_text(encoding="utf-8", timeout=5)
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and parsed.get("endpoint_url"):
                if (
                    effective_slug
                    and parsed.get("dir_slug")
                    and parsed.get("dir_slug") != effective_slug
                    and parsed.get("session_slug") != effective_slug
                    and not include_global
                ):
                    continue
                parsed["source"] = "gcs"
                return parsed
    except Exception:
        return None
    return None


def publish_endpoint_to_gcs(
    record: Dict[str, Any],
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> bool:
    """Publishes sanitized endpoint metadata to optional user GCS bucket with bearer_token stripped (FR-5.4)."""
    bucket_name, project_id = _resolve_configured_gcs_bucket_and_project(repo_dir)
    effective_bucket = bucket_name or GCS_BUCKET_NAME
    if not effective_bucket:
        return False
    try:
        from google.cloud import storage

        sanitized = _strip_endpoint_secrets_for_remote_sync(record)
        dir_slug = compute_dir_slug(repo_dir) if repo_dir is not None else sanitized.get("dir_slug")
        effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else (dir_slug or "default")
        client = storage.Client(project=project_id) if project_id else storage.Client()
        bucket = client.bucket(effective_bucket)
        blob = bucket.blob(f"endpoints/colab_qwen_endpoint_{effective_slug}.json")
        blob.upload_from_string(
            json.dumps(sanitized, indent=2, sort_keys=True) + "\n",
            content_type="application/json",
            timeout=10,
        )
        return True
    except Exception:
        return False


LAST_DRIVE_AUTH_ERROR: Optional[str] = None
LAST_DRIVE_SYNC_ERROR: Optional[str] = None


def get_last_drive_sync_error() -> Optional[str]:
    """Returns the most recent actionable Google Drive OAuth or sync failure diagnostic."""
    return LAST_DRIVE_SYNC_ERROR or LAST_DRIVE_AUTH_ERROR


def _get_valid_drive_access_token(
    raise_on_error: bool = False,
    *,
    timeout_sec: float = 10.0,
) -> Optional[str]:
    """Reads and refreshes Google OAuth token from ~/.mcp-colab/token.json atomically if available."""
    global LAST_DRIVE_AUTH_ERROR
    if not MCP_COLAB_TOKEN_PATH.is_file():
        LAST_DRIVE_AUTH_ERROR = f"FileNotFoundError: Google OAuth token file missing at {MCP_COLAB_TOKEN_PATH}"
        if raise_on_error:
            raise FileNotFoundError(LAST_DRIVE_AUTH_ERROR)
        return None
    try:
        tok_data = json.loads(MCP_COLAB_TOKEN_PATH.read_text(encoding="utf-8"))
        refresh_token = tok_data.get("refresh_token")
        client_id = tok_data.get("client_id")
        client_secret = tok_data.get("client_secret")
        if not (refresh_token and client_id and client_secret) and MCP_COLAB_CREDS_PATH.is_file():
            creds_raw = json.loads(MCP_COLAB_CREDS_PATH.read_text(encoding="utf-8"))
            installed = creds_raw.get("installed") or creds_raw.get("web") or {}
            client_id = client_id or installed.get("client_id")
            client_secret = client_secret or installed.get("client_secret")

        if refresh_token and client_id and client_secret:
            form = urllib.parse.urlencode(
                {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                _GOOGLE_OAUTH_TOKEN_URL,
                data=form,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=max(0.2, float(timeout_sec))) as resp:
                refreshed = json.loads(resp.read().decode("utf-8"))
                if refreshed.get("access_token"):
                    tok_data["token"] = refreshed["access_token"]
                    atomic_write_json(MCP_COLAB_TOKEN_PATH, tok_data)
                    LAST_DRIVE_AUTH_ERROR = None
                    return str(refreshed["access_token"])
        token_val = str(tok_data.get("token") or "") or None
        if token_val:
            LAST_DRIVE_AUTH_ERROR = None
        else:
            LAST_DRIVE_AUTH_ERROR = f"ValueError: Empty OAuth access_token in {MCP_COLAB_TOKEN_PATH} and no refresh credentials available"
            if raise_on_error:
                raise ValueError(LAST_DRIVE_AUTH_ERROR)
        return token_val
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = str(http_err)
        LAST_DRIVE_AUTH_ERROR = (
            f"HTTPError {http_err.code} refreshing Google OAuth token from {_GOOGLE_OAUTH_TOKEN_URL}: {err_body[:300]}"
        )
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_AUTH_ERROR) from http_err
        return None
    except Exception as exc:
        LAST_DRIVE_AUTH_ERROR = f"{type(exc).__name__} refreshing Google OAuth token from {MCP_COLAB_TOKEN_PATH}: {exc}"
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_AUTH_ERROR) from exc
        return None


def _build_cell3_dual_source_code(effective_slug: str, adc_b64: str) -> str:
    """Builds the thin FS-015 Cell 3 single-format checkpoint stager.
    Consumes `PLATODOOM_CATALOG_PAYLOAD` and Cell 2's `ACTIVE_ENGINE` / `ACTIVE_ARTIFACT`
    with zero embedded catalog dumps, zero legacy math, canonical `/content/drive/MyDrive/platodoom_models`
    dual-layout lookup (`<safe_repo_slug>` + `<model_alias_slug>`), disk-margin eviction, and active unassign on error.
    """
    adc_setup = ""
    if adc_b64:
        adc_setup = (
            "import base64\n"
            "_adc_file = Path('/tmp/sandcastle_gcloud_adc.json')\n"
            f"_adc_file.write_bytes(base64.b64decode('{adc_b64}'))\n"
            "try:\n"
            "    os.chmod(str(_adc_file), 0o600)\n"
            "except OSError:\n"
            "    pass\n"
            "os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = str(_adc_file)\n"
        )

    return (
        "# Cell 3: Single-Format Checkpoint Staging (Canonical Drive Cache + HuggingFace Hub / Optional GCS)\n"
        "import concurrent.futures\n"
        "import fnmatch\n"
        "import json\n"
        "import os\n"
        "import re\n"
        "import shutil\n"
        "import sys\n"
        "import time\n"
        "from pathlib import Path\n"
        f"os.environ['SANDCASTLE_DIR_SLUG'] = {json.dumps(effective_slug)}\n"
        "os.environ['SANDCASTLE_HEADLESS_SERVING'] = '1'\n"
        + adc_setup
        + "\n"
        f"PROJECT_ID = os.environ.get('PLATODOOM_GCS_PROJECT', {json.dumps(DEFAULT_GCS_PROJECT_ID)})\n"
        f"BUCKET_NAME = os.environ.get('PLATODOOM_GCS_BUCKET', {json.dumps(DEFAULT_GCS_BUCKET_NAME)})\n"
        f"GDRIVE_MODELS_DIR = os.environ.get('PLATODOOM_GDRIVE_MODELS_DIR', {json.dumps(CANONICAL_GDRIVE_MODELS_DIR)}).strip() or {json.dumps(CANONICAL_GDRIVE_MODELS_DIR)}\n"
        "DISK_SAFETY_MARGIN_GIB = 15.0\n"
        "_GGUF_SHARD_RE = re.compile(r'^(.*)-(\\d{5})-of-(\\d{5})\\.gguf$', re.IGNORECASE)\n"
        "\n"
        "def _c3_fail(reason: str) -> None:\n"
        "    fn = globals().get('_colab_fail_and_unassign')\n"
        "    if callable(fn):\n"
        "        fn('cell3', reason)\n"
        "    raise RuntimeError(f'[cell3] {reason}')\n"
        "\n"
        "def _c3_load_catalog() -> dict:\n"
        "    cat = globals().get('PLATODOOM_CATALOG_PAYLOAD')\n"
        "    if isinstance(cat, dict) and isinstance(cat.get('models'), dict):\n"
        "        return cat\n"
        "    p = Path(os.environ.get('PLATODOOM_CATALOG_PAYLOAD_PATH', '/tmp/platodoom_catalog.json'))\n"
        "    if p.is_file():\n"
        "        return json.loads(p.read_text(encoding='utf-8'))\n"
        "    return {'models': {}}\n"
        "\n"
        "def get_authenticated_gcs_client(project_id: str = PROJECT_ID):\n"
        "    import google.auth\n"
        "    from google.cloud import storage\n"
        "    if 'google.colab' in sys.modules and not os.environ.get('GOOGLE_APPLICATION_CREDENTIALS'):\n"
        "        from google.colab import auth\n"
        "        auth.authenticate_user()\n"
        "    credentials, _ = google.auth.default(quota_project_id=project_id)\n"
        "    return storage.Client(project=project_id, credentials=credentials)\n"
        "\n"
        "def download_merged_model_parallel(\n"
        "    local_model_dir: Path | str,\n"
        "    project_id: str = PROJECT_ID,\n"
        "    bucket_name: str = BUCKET_NAME,\n"
        "    gcs_prefix: str = 'models/',\n"
        "    max_workers: int = 16,\n"
        ") -> str:\n"
        "    target_dir = Path(local_model_dir)\n"
        "    target_dir.mkdir(parents=True, exist_ok=True)\n"
        "    if _verify_colab_checkpoint_fast(target_dir, engine='vllm'):\n"
        "        return str(target_dir)\n"
        "    t_dl = time.perf_counter()\n"
        "    client = get_authenticated_gcs_client(project_id)\n"
        "    bucket = client.bucket(bucket_name)\n"
        "    blobs = [b for b in bucket.list_blobs(prefix=gcs_prefix) if not b.name.endswith('/')]\n"
        "    if not blobs:\n"
        "        raise RuntimeError(f'No model files found under gs://{bucket_name}/{gcs_prefix}')\n"
        "    def _download_blob(blob):\n"
        "        rel_path = os.path.relpath(blob.name, gcs_prefix.rstrip('/'))\n"
        "        local_file = target_dir / rel_path\n"
        "        local_file.parent.mkdir(parents=True, exist_ok=True)\n"
        "        if local_file.exists() and blob.size and local_file.stat().st_size == blob.size:\n"
        "            return rel_path\n"
        "        blob.download_to_filename(str(local_file))\n"
        "        return rel_path\n"
        "    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:\n"
        "        downloaded = list(pool.map(_download_blob, blobs))\n"
        "    print(f'Downloaded {len(downloaded)} files from GCS to {target_dir} in {time.perf_counter() - t_dl:.1f}s.')\n"
        "    return str(target_dir)\n"
        "\n"
        "def _c3_resolve_gguf_entry(ckpt_dir: Path, *, gguf_file: str = '', gguf_pattern: str = '', mmproj_file: str = '') -> tuple:\n"
        "    if not ckpt_dir.is_dir():\n"
        "        return None, None\n"
        "    all_ggufs = sorted([p for p in ckpt_dir.rglob('*.gguf') if p.is_file() and p.stat().st_size > 0])\n"
        "    if not all_ggufs:\n"
        "        return None, None\n"
        "    mmproj_path = None\n"
        "    if mmproj_file:\n"
        "        for cand in all_ggufs:\n"
        "            if cand.name.lower() == Path(mmproj_file).name.lower() or fnmatch.fnmatch(cand.name.lower(), mmproj_file.lower()):\n"
        "                mmproj_path = cand\n"
        "                break\n"
        "    if mmproj_path is None:\n"
        "        for cand in all_ggufs:\n"
        "            if 'mmproj' in cand.name.lower():\n"
        "                mmproj_path = cand\n"
        "                break\n"
        "    model_ggufs = [p for p in all_ggufs if 'mmproj' not in p.name.lower()]\n"
        "    if not model_ggufs:\n"
        "        return None, mmproj_path\n"
        "    matched = []\n"
        "    if gguf_file:\n"
        "        for p in model_ggufs:\n"
        "            rel = str(p.relative_to(ckpt_dir)).replace('\\\\', '/')\n"
        "            if p.name.lower() == Path(gguf_file).name.lower() or rel.lower() == gguf_file.lower() or fnmatch.fnmatch(p.name.lower(), gguf_file.lower()):\n"
        "                matched.append(p)\n"
        "    elif gguf_pattern:\n"
        "        for p in model_ggufs:\n"
        "            rel = str(p.relative_to(ckpt_dir)).replace('\\\\', '/')\n"
        "            if fnmatch.fnmatch(rel.lower(), gguf_pattern.lower()) or fnmatch.fnmatch(p.name.lower(), Path(gguf_pattern).name.lower()):\n"
        "                matched.append(p)\n"
        "    else:\n"
        "        matched = list(model_ggufs)\n"
        "    if not matched:\n"
        "        return None, mmproj_path\n"
        "    first = sorted(matched)[0]\n"
        "    m = _GGUF_SHARD_RE.match(first.name)\n"
        "    if m:\n"
        "        prefix, total = m.group(1), int(m.group(3))\n"
        "        for idx in range(1, total + 1):\n"
        "            shard = first.parent / f'{prefix}-{idx:05d}-of-{total:05d}.gguf'\n"
        "            if not shard.is_file() or shard.stat().st_size <= 0:\n"
        "                return None, mmproj_path\n"
        "        first = first.parent / f'{prefix}-00001-of-{total:05d}.gguf'\n"
        "    return first, mmproj_path\n"
        "\n"
        "def _verify_colab_checkpoint_fast(ckpt_dir: Path, *, engine: str = 'vllm', gguf_file: str = '', gguf_pattern: str = '', mmproj_file: str = '', require_vision: bool = False) -> bool:\n"
        "    if not ckpt_dir.is_dir():\n"
        "        return False\n"
        "    if engine == 'llama.cpp':\n"
        "        entry, mm_entry = _c3_resolve_gguf_entry(ckpt_dir, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "        if entry is None:\n"
        "            return False\n"
        "        if require_vision and mm_entry is None:\n"
        "            return False\n"
        "        return True\n"
        "    if (ckpt_dir / 'model_index.json').is_file() and (ckpt_dir / 'model_index.json').stat().st_size > 0:\n"
        "        return any(p.is_file() and p.stat().st_size > 0 for p in ckpt_dir.rglob('*.safetensors'))\n"
        "    if not (ckpt_dir / 'config.json').is_file() or (ckpt_dir / 'config.json').stat().st_size == 0:\n"
        "        return False\n"
        "    if require_vision:\n"
        "        pp = ckpt_dir / 'preprocessor_config.json'\n"
        "        if not pp.is_file() or pp.stat().st_size == 0:\n"
        "            return False\n"
        "    idx_file = ckpt_dir / 'model.safetensors.index.json'\n"
        "    if idx_file.is_file():\n"
        "        try:\n"
        "            wmap = json.loads(idx_file.read_text(encoding='utf-8')).get('weight_map') or {}\n"
        "            return bool(wmap) and all((ckpt_dir / str(s)).is_file() and (ckpt_dir / str(s)).stat().st_size > 0 for s in set(wmap.values()))\n"
        "        except Exception:\n"
        "            return False\n"
        "    return any(p.is_file() and p.stat().st_size > 0 for p in ckpt_dir.glob('*.safetensors'))\n"
        "\n"
        "def _c3_ensure_disk_margin(base_dir: Path, keep_name: str, required_disk_gib: float) -> None:\n"
        "    base_dir.mkdir(parents=True, exist_ok=True)\n"
        "    need = float(required_disk_gib) + DISK_SAFETY_MARGIN_GIB\n"
        "    free_gib = shutil.disk_usage(str(base_dir)).free / (1024 ** 3)\n"
        "    if free_gib >= need:\n"
        "        return\n"
        "    victims = sorted(\n"
        "        [p for p in base_dir.iterdir() if p.is_dir() and p.name != keep_name],\n"
        "        key=lambda p: p.stat().st_mtime,\n"
        "    )\n"
        "    for v in victims:\n"
        "        shutil.rmtree(v, ignore_errors=True)\n"
        "        free_gib = shutil.disk_usage(str(base_dir)).free / (1024 ** 3)\n"
        "        if free_gib >= need:\n"
        "            return\n"
        "    if free_gib < need:\n"
        "        _c3_fail(f'Insufficient disk space in {base_dir}: free={free_gib:.1f} GiB < required={required_disk_gib:.1f} GiB + {DISK_SAFETY_MARGIN_GIB:.0f} GiB margin.')\n"
        "\n"
        "def download_model_for_colab_cell3(\n"
        "    model_alias: str,\n"
        "    vram_gb: float = 16.0,\n"
        "    base_dir: str = '/content/models',\n"
        "    snapshot_download_fn=None,\n"
        "    hf_repo_id_override: str = '',\n"
        "    storage_uri: str = '',\n"
        "    model_source: str = '',\n"
        "    precision: str = '',\n"
        "    engine: str = '',\n"
        "    gguf_file: str = '',\n"
        "    gguf_pattern: str = '',\n"
        "    mmproj_file: str = '',\n"
        "    disk_gib: float = 0.0,\n"
        "    enable_vision: object = None,\n"
        ") -> str:\n"
        "    if snapshot_download_fn is None:\n"
        "        from huggingface_hub import snapshot_download as snapshot_download_fn\n"
        "    eff_engine = str(engine or globals().get('ACTIVE_ENGINE') or os.environ.get('PLATODOOM_ACTIVE_ENGINE') or 'vllm').strip().lower()\n"
        "    if eff_engine == 'gguf':\n"
        "        eff_engine = 'llama.cpp'\n"
        "    if enable_vision is None:\n"
        "        want_vis = str(os.environ.get('SANDCASTLE_VLLM_ENABLE_VISION') or os.environ.get('SANDCASTLE_VLLM_ENABLE_VLM') or '').strip().lower() in ('1', 'true', 'yes', 'on')\n"
        "    else:\n"
        "        want_vis = bool(enable_vision)\n"
        "    clean_alias = str(model_alias or '').split('@', 1)[0].strip()\n"
        "    cand_local = Path(hf_repo_id_override or clean_alias)\n"
        "    if cand_local.is_file() and cand_local.suffix.lower() == '.gguf':\n"
        "        if want_vis:\n"
        "            _, _sib_mm = _c3_resolve_gguf_entry(cand_local.parent, gguf_file=cand_local.name, mmproj_file=mmproj_file)\n"
        "            if _sib_mm is not None:\n"
        "                globals()['ACTIVE_MMPROJ_PATH'] = str(_sib_mm)\n"
        "                os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(_sib_mm)\n"
        "        return str(cand_local.resolve())\n"
        "    if cand_local.is_dir() and _verify_colab_checkpoint_fast(cand_local, engine=eff_engine, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file, require_vision=want_vis):\n"
        "        if eff_engine == 'llama.cpp':\n"
        "            gg_entry, mm_entry = _c3_resolve_gguf_entry(cand_local, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "            if mm_entry is not None:\n"
        "                globals()['ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "                os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "            if gg_entry is not None:\n"
        "                return str(gg_entry.resolve())\n"
        "        return str(cand_local.resolve())\n"
        "    cat_models = (_c3_load_catalog().get('models') or {})\n"
        "    entry = dict(cat_models.get(clean_alias) or {})\n"
        "    target_repo = str(hf_repo_id_override or entry.get('hf_repo_id') or clean_alias).strip()\n"
        "    safe_repo_slug = target_repo.replace('/', '--')\n"
        "    alias_slug = clean_alias.replace('/', '--')\n"
        "    base_path = Path(base_dir)\n"
        "    local_dir = base_path / safe_repo_slug\n"
        "    hf_token = os.environ.get('PLATODOOM_HF_TOKEN') or os.environ.get('HF_TOKEN') or None\n"
        "    # Canonical Google Drive dual-layout probe: <gdrive_dir>/<safe_repo_slug> AND <gdrive_dir>/<model_alias_slug>\n"
        "    gdrive_root = Path(GDRIVE_MODELS_DIR)\n"
        "    drive_text_only_gguf = None\n"
        "    for drive_cand in (gdrive_root / safe_repo_slug, gdrive_root / alias_slug):\n"
        "        if _verify_colab_checkpoint_fast(drive_cand, engine=eff_engine, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file, require_vision=want_vis):\n"
        "            print(f\"Reusing verified Google Drive checkpoint for '{clean_alias}' at {drive_cand} (engine={eff_engine}, vision={want_vis}).\")\n"
        "            if eff_engine == 'llama.cpp':\n"
        "                gg_entry, mm_entry = _c3_resolve_gguf_entry(drive_cand, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "                if mm_entry is not None:\n"
        "                    globals()['ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "                    os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "                if gg_entry is not None:\n"
        "                    return str(gg_entry)\n"
        "            return str(drive_cand)\n"
        "        if want_vis and eff_engine == 'llama.cpp' and drive_text_only_gguf is None:\n"
        "            if _verify_colab_checkpoint_fast(drive_cand, engine='llama.cpp', gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file, require_vision=False):\n"
        "                gg_drv, _ = _c3_resolve_gguf_entry(drive_cand, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "                if gg_drv is not None:\n"
        "                    drive_text_only_gguf = gg_drv\n"
        "    # Text-only Drive cache -> Vision-ON fast upgrade: fetch ONLY missing mmproj into local_dir without redownloading 20+ GiB GGUF\n"
        "    if drive_text_only_gguf is not None and want_vis and eff_engine == 'llama.cpp':\n"
        "        local_dir.mkdir(parents=True, exist_ok=True)\n"
        "        mm_pats = [mmproj_file, f'**/{Path(mmproj_file).name}'] if mmproj_file else ['*mmproj*.gguf', '**/*mmproj*.gguf']\n"
        "        print(f\"Google Drive holds text-only GGUF ({drive_text_only_gguf}) without mmproj; fetching missing projector ({mm_pats}) into {local_dir}...\")\n"
        "        snapshot_download_fn(\n"
        "            repo_id=target_repo,\n"
        "            local_dir=str(local_dir),\n"
        "            token=hf_token,\n"
        "            allow_patterns=mm_pats,\n"
        "            ignore_patterns=['*.safetensors', '*.safetensors.index.json', '*.bin', 'original/*'],\n"
        "            max_workers=4,\n"
        "        )\n"
        "        _, fetched_mm = _c3_resolve_gguf_entry(local_dir, mmproj_file=mmproj_file)\n"
        "        if fetched_mm is None:\n"
        "            raise RuntimeError(f'Vision requested for llama.cpp but required mmproj projector ({mmproj_file or \"*mmproj*.gguf\"}) was not found after upgrade fetch into {local_dir}')\n"
        "        globals()['ACTIVE_MMPROJ_PATH'] = str(fetched_mm)\n"
        "        os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(fetched_mm)\n"
        "        return str(drive_text_only_gguf)\n"
        "    if _verify_colab_checkpoint_fast(local_dir, engine=eff_engine, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file, require_vision=want_vis):\n"
        "        print(f\"Reusing verified local checkpoint for '{clean_alias}' at {local_dir} (engine={eff_engine}, vision={want_vis}).\")\n"
        "        if eff_engine == 'llama.cpp':\n"
        "            gg_entry, mm_entry = _c3_resolve_gguf_entry(local_dir, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "            if mm_entry is not None:\n"
        "                globals()['ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "                os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "            if gg_entry is not None:\n"
        "                return str(gg_entry)\n"
        "        return str(local_dir)\n"
        "    if float(disk_gib or 0.0) > 0:\n"
        "        _c3_ensure_disk_margin(base_path, safe_repo_slug, float(disk_gib))\n"
        "    local_dir.mkdir(parents=True, exist_ok=True)\n"
        "    if (storage_uri and storage_uri.startswith('gs://')) or model_source == 'gcs':\n"
        "        b_name, _, g_pref = (storage_uri[5:].partition('/') if storage_uri.startswith('gs://') else (BUCKET_NAME, '/', 'models/'))\n"
        "        out_dir = download_merged_model_parallel(local_dir, project_id=PROJECT_ID, bucket_name=b_name, gcs_prefix=g_pref)\n"
        "        if not _verify_colab_checkpoint_fast(Path(out_dir), engine=eff_engine, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file, require_vision=want_vis):\n"
        "            raise RuntimeError(f'GCS checkpoint verification failed at {out_dir} (vision={want_vis})')\n"
        "        return str(out_dir)\n"
        "    if eff_engine == 'llama.cpp':\n"
        "        allow_pats = ['config.json', 'tokenizer*.json']\n"
        "        if gguf_file:\n"
        "            allow_pats.append(gguf_file)\n"
        "            allow_pats.append(f'**/{Path(gguf_file).name}')\n"
        "        elif gguf_pattern:\n"
        "            allow_pats.append(gguf_pattern)\n"
        "        else:\n"
        "            allow_pats.append('*.gguf')\n"
        "            allow_pats.append('gguf/*.gguf')\n"
        "        if want_vis:\n"
        "            if mmproj_file:\n"
        "                allow_pats.append(mmproj_file)\n"
        "                allow_pats.append(f'**/{Path(mmproj_file).name}')\n"
        "            else:\n"
        "                allow_pats.extend(['*mmproj*.gguf', '**/*mmproj*.gguf'])\n"
        "        ignore_pats = ['*.safetensors', '*.safetensors.index.json', '*.bin', 'original/*', '*.msgpack', '*.h5', '*.pth', 'consolidated*']\n"
        "        print(f\"Downloading GGUF artifact for '{clean_alias}' ({target_repo}, allow={allow_pats}, vision={want_vis}) into {local_dir}...\")\n"
        "        snapshot_download_fn(\n"
        "            repo_id=target_repo,\n"
        "            local_dir=str(local_dir),\n"
        "            token=hf_token,\n"
        "            allow_patterns=allow_pats,\n"
        "            ignore_patterns=ignore_pats,\n"
        "            max_workers=12,\n"
        "        )\n"
        "        gg_entry, mm_entry = _c3_resolve_gguf_entry(local_dir, gguf_file=gguf_file, gguf_pattern=gguf_pattern, mmproj_file=mmproj_file)\n"
        "        if gg_entry is None:\n"
        "            raise RuntimeError(f'Downloaded GGUF checkpoint verification failed in {local_dir} (missing file or shard for pattern={gguf_file or gguf_pattern})')\n"
        "        if want_vis and mm_entry is None:\n"
        "            raise RuntimeError(f'Vision requested for llama.cpp but required mmproj projector ({mmproj_file or \"*mmproj*.gguf\"}) was not found in {local_dir}')\n"
        "        if mm_entry is not None:\n"
        "            globals()['ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "            os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = str(mm_entry)\n"
        "        return str(gg_entry)\n"
        "    ignore_pats = ['*.gguf', 'gguf/*', '*.bin', 'original/*', '*.msgpack', '*.h5', '*.pth', 'consolidated*']\n"
        "    print(f\"Downloading safetensors checkpoint for '{clean_alias}' ({target_repo}, vision={want_vis}) into {local_dir}...\")\n"
        "    snapshot_download_fn(\n"
        "        repo_id=target_repo,\n"
        "        local_dir=str(local_dir),\n"
        "        token=hf_token,\n"
        "        ignore_patterns=ignore_pats,\n"
        "        max_workers=12,\n"
        "    )\n"
        "    if not _verify_colab_checkpoint_fast(local_dir, engine=eff_engine, require_vision=want_vis):\n"
        "        raise RuntimeError(f'Downloaded safetensors checkpoint verification failed at {local_dir} (vision={want_vis}; check preprocessor_config.json)')\n"
        "    return str(local_dir)\n"
        "\n"
        "SELECTED_MODEL_ALIAS = os.environ.get('PLATODOOM_MODEL', 'qwen3.8-27b').strip() or 'qwen3.8-27b'\n"
        "LOCAL_MODEL_STACK_DIRS = {}\n"
        "SKIPPED_ZERO_AGENT_MODELS = []\n"
        "STAGED_STACK_MODELS = []\n"
        "STAGED_AGENT_COUNTS = {}\n"
        "ACTIVE_MODEL_ALIAS = SELECTED_MODEL_ALIAS.split('@', 1)[0]\n"
        "ACTIVE_CHECKPOINT_PATH = ''\n"
        "ACTIVE_MMPROJ_PATH = os.environ.get('PLATODOOM_ACTIVE_MMPROJ_PATH', '')\n"
        "INITIAL_SERVED_REPO = SELECTED_MODEL_ALIAS\n"
        "if 'google.colab' in sys.modules or os.environ.get('COLAB_GPU') or os.environ.get('COLAB_TPU_ADDR'):\n"
        "    try:\n"
        "        _detected_vram = float(globals().get('vram_gb', 16.0))\n"
        "        _active_eng = str(globals().get('ACTIVE_ENGINE') or os.environ.get('PLATODOOM_ACTIVE_ENGINE') or 'vllm').strip()\n"
        "        _active_art = globals().get('ACTIVE_ARTIFACT')\n"
        "        if not isinstance(_active_art, dict):\n"
        "            _raw_art = os.environ.get('PLATODOOM_ACTIVE_ARTIFACT_JSON', '').strip()\n"
        "            _active_art = json.loads(_raw_art) if _raw_art else {}\n"
        "        _cache_base = os.environ.get('PLATODOOM_MODEL_CACHE_DIR', '/content/models')\n"
        "        _raw_stack_json = os.environ.get('PLATODOOM_MODEL_STACK', '').strip()\n"
        "        _raw_agent_counts = os.environ.get('PLATODOOM_AGENT_COUNTS', '').strip()\n"
        "        _agent_counts_map = json.loads(_raw_agent_counts) if _raw_agent_counts else {}\n"
        "        STAGED_AGENT_COUNTS = dict(_agent_counts_map)\n"
        "        if _raw_stack_json:\n"
        "            for _slot_item in json.loads(_raw_stack_json):\n"
        "                _s_alias = str(_slot_item.get('alias') or _slot_item.get('model_alias') or SELECTED_MODEL_ALIAS)\n"
        "                _s_agents = _slot_item.get('agent_count', _agent_counts_map.get(_s_alias))\n"
        "                if _s_agents is not None and int(_s_agents) <= 0:\n"
        "                    SKIPPED_ZERO_AGENT_MODELS.append(_s_alias)\n"
        "                    STAGED_STACK_MODELS.append({'alias': _s_alias, 'agent_count': 0})\n"
        "                    continue\n"
        "                _s_prec = str(_slot_item.get('precision') or '')\n"
        "                _s_repo = str(_slot_item.get('hf_repo_id') or '')\n"
        "                _s_eng = str(_slot_item.get('engine') or _active_eng)\n"
        "                _s_gguf_file = str(_slot_item.get('gguf_file') or _slot_item.get('gguf_filename') or '')\n"
        "                _s_gguf_pat = str(_slot_item.get('gguf_pattern') or '')\n"
        "                _s_mmproj = str(_slot_item.get('mmproj_file') or _slot_item.get('mmproj_filename') or '')\n"
        "                _s_vis = _slot_item.get('enable_vision') if 'enable_vision' in _slot_item else _slot_item.get('vision')\n"
        "                _prev_mm = os.environ.get('PLATODOOM_ACTIVE_MMPROJ_PATH', '')\n"
        "                _dl_path = download_model_for_colab_cell3(\n"
        "                    _s_alias,\n"
        "                    vram_gb=_detected_vram,\n"
        "                    base_dir=_cache_base,\n"
        "                    hf_repo_id_override=_s_repo,\n"
        "                    precision=_s_prec,\n"
        "                    engine=_s_eng,\n"
        "                    gguf_file=_s_gguf_file,\n"
        "                    gguf_pattern=_s_gguf_pat,\n"
        "                    mmproj_file=_s_mmproj,\n"
        "                    disk_gib=float(_slot_item.get('disk_gib') or 0.0),\n"
        "                    enable_vision=_s_vis,\n"
        "                )\n"
        "                _resolved_s_mm = os.environ.get('PLATODOOM_ACTIVE_MMPROJ_PATH', '') if (_s_eng == 'llama.cpp') else ''\n"
        "                if _prev_mm and not _resolved_s_mm:\n"
        "                    os.environ['PLATODOOM_ACTIVE_MMPROJ_PATH'] = _prev_mm\n"
        "                LOCAL_MODEL_STACK_DIRS[_s_alias] = _dl_path\n"
        "                _staged_item = {\n"
        "                    'alias': _s_alias,\n"
        "                    'hf_repo_id': _dl_path,\n"
        "                    'precision': _s_prec or None,\n"
        "                    'engine': _s_eng,\n"
        "                    'agent_count': int(_s_agents) if _s_agents is not None else 1,\n"
        "                }\n"
        "                if _s_vis is not None:\n"
        "                    _staged_item['enable_vision'] = bool(_s_vis)\n"
        "                if _resolved_s_mm or _s_mmproj:\n"
        "                    _staged_item['mmproj_file'] = _resolved_s_mm or _s_mmproj\n"
        "                STAGED_STACK_MODELS.append(_staged_item)\n"
        "            if LOCAL_MODEL_STACK_DIRS:\n"
        "                _first_alias = next(iter(LOCAL_MODEL_STACK_DIRS), ACTIVE_MODEL_ALIAS)\n"
        "                ACTIVE_MODEL_ALIAS = _first_alias\n"
        "                ACTIVE_CHECKPOINT_PATH = str(LOCAL_MODEL_STACK_DIRS[_first_alias])\n"
        "                LOCAL_MODEL_DIR = Path(ACTIVE_CHECKPOINT_PATH)\n"
        "                INITIAL_SERVED_REPO = ACTIVE_CHECKPOINT_PATH\n"
        "        else:\n"
        "            ACTIVE_CHECKPOINT_PATH = download_model_for_colab_cell3(\n"
        "                ACTIVE_MODEL_ALIAS,\n"
        "                vram_gb=_detected_vram,\n"
        "                base_dir=_cache_base,\n"
        "                hf_repo_id_override=str(_active_art.get('hf_repo_id') or ''),\n"
        "                precision=str(_active_art.get('precision') or _active_art.get('variant') or ''),\n"
        "                engine=_active_eng,\n"
        "                gguf_file=str(_active_art.get('gguf_filename') or os.environ.get('PLATODOOM_GGUF_FILE') or ''),\n"
        "                gguf_pattern=str(_active_art.get('gguf_pattern') or ''),\n"
        "                mmproj_file=str(_active_art.get('mmproj_filename') or ''),\n"
        "                disk_gib=float(_active_art.get('disk_gib') or 0.0),\n"
        "            )\n"
        "            LOCAL_MODEL_DIR = Path(ACTIVE_CHECKPOINT_PATH)\n"
        "            LOCAL_MODEL_STACK_DIRS[ACTIVE_MODEL_ALIAS] = ACTIVE_CHECKPOINT_PATH\n"
        "            INITIAL_SERVED_REPO = ACTIVE_CHECKPOINT_PATH\n"
        "        os.environ['PLATODOOM_ACTIVE_CHECKPOINT_PATH'] = ACTIVE_CHECKPOINT_PATH\n"
        "        print(f'Cell 3 staging verified: model={ACTIVE_MODEL_ALIAS} engine={_active_eng} path={ACTIVE_CHECKPOINT_PATH}')\n"
        "    except Exception as _c3_err:\n"
        "        _c3_fail(str(_c3_err))\n"
        "MODEL_PATH = ACTIVE_CHECKPOINT_PATH or (str(LOCAL_MODEL_DIR) if 'LOCAL_MODEL_DIR' in globals() else '')\n"
    )


def _build_cell1_setup_code(
    effective_slug: str,
    effective_model: str,
    resolved_gpu_tier: str,
    routed_mem_gb: float,
    max_seqs: int,
    effective_stack_preset: Optional[str] = None,
    stack_json_env: str = "",
    agent_counts_json_env: str = "",
    effective_bearer: str = "",
    enable_vision: Optional[bool] = None,
    *,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    gdrive_models_dir: Optional[str] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> List[str]:
    """Builds lightweight FS-015 Cell 1 bootstrap:
    - Injects the sole declarative `PLATODOOM_CATALOG_PAYLOAD` JSON snapshot and writes `/tmp/platodoom_catalog.json`.
    - Defines `_colab_fail_and_unassign(stage, reason)` for active billing protection on fatal rejection.
    - Installs ONLY lightweight base host utilities (`uv`, `huggingface_hub[hf_transfer]`, `hf_transfer`, `requests`, `pyngrok`).
    - Defers heavy engine provisioning (`vLLM` vs `vLLM-Qwen4` vs CUDA `llama.cpp`) strictly to Cell 2 after hardware measurement (`0s` unused engine overhead).
    """
    ssot_payload = _get_ssot_catalog_payload(catalog_payload=catalog_payload)
    payload_json_literal = json.dumps(json.dumps(ssot_payload, ensure_ascii=False, separators=(",", ":")))
    norm_engine = _normalize_engine_preference(engine_preference)
    eff_gdrive_dir = str(gdrive_models_dir or _resolve_gdrive_models_dir()).strip() or CANONICAL_GDRIVE_MODELS_DIR
    q4_rt = ssot_payload.get("qwen4_runtime") if isinstance(ssot_payload.get("qwen4_runtime"), Mapping) else {}
    pinned_wheel = str(os.environ.get("PLATODOOM_QWEN4_VLLM_WHEEL") or q4_rt.get("wheel_spec") or QWEN4_VLLM_WHEEL_SPEC)
    wheel_index = str(os.environ.get("PLATODOOM_QWEN4_VLLM_INDEX") or q4_rt.get("wheel_index_url") or QWEN4_VLLM_WHEEL_INDEX_URL)

    lines: List[str] = [
        "# Cell 1: Lightweight Bootstrap, SSOT Catalog Snapshot & Active Runtime Unassign Helper\n",
        "import json, os, subprocess, sys, time\n",
        "from pathlib import Path\n",
        f"os.environ['SANDCASTLE_DIR_SLUG'] = {json.dumps(effective_slug)}\n",
        "os.environ['SANDCASTLE_HEADLESS_SERVING'] = '1'\n",
        "os.environ['HF_HUB_ENABLE_HF_TRANSFER'] = '1'\n",
        "os.environ['HF_XET_HIGH_PERFORMANCE'] = '1'\n",
        "os.environ['VLLM_CACHE_ROOT'] = '/content/.cache/vllm'\n",
        "os.environ['TORCHINDUCTOR_CACHE_DIR'] = '/content/.cache/inductor'\n",
        "os.environ['FLASHINFER_WORKSPACE_BASE'] = '/content/.cache/flashinfer'\n",
        "os.environ['PLATODOOM_MODEL_CACHE_DIR'] = '/content/models'\n",
        f"os.environ['PLATODOOM_GDRIVE_MODELS_DIR'] = {json.dumps(eff_gdrive_dir)}\n",
        "os.environ['PLATODOOM_CATALOG_PAYLOAD_PATH'] = '/tmp/platodoom_catalog.json'\n",
        f"os.environ['PLATODOOM_VLLM_STANDARD_VENV'] = {json.dumps(DEFAULT_VLLM_VENV_DIR)}\n",
        f"os.environ['PLATODOOM_QWEN4_VENV'] = {json.dumps(QWEN4_VLLM_VENV_DIR)}\n",
        f"os.environ['PLATODOOM_QWEN4_VLLM_WHEEL'] = {json.dumps(pinned_wheel)}\n",
        f"os.environ['PLATODOOM_QWEN4_VLLM_INDEX'] = {json.dumps(wheel_index)}\n",
        f"os.environ['PLATODOOM_LLAMA_CPP_DIR'] = {json.dumps(LLAMA_CPP_INSTALL_DIR)}\n",
        "os.environ.setdefault('MAX_JOBS', '8')\n",
        f"os.environ['PLATODOOM_MODEL'] = {json.dumps(effective_model)}\n",
        f"os.environ['PLATODOOM_GPU'] = {json.dumps(resolved_gpu_tier)}\n",
        f"os.environ['PLATODOOM_ENGINE'] = {json.dumps(norm_engine)}\n",
        f"os.environ['PLATODOOM_EXPECTED_MEMORY_GB'] = {json.dumps(str(routed_mem_gb))}\n",
    ]
    if max_seqs and int(max_seqs) > 0:
        lines.append(f"os.environ['SANDCASTLE_MAX_PARALLEL_AGENTS'] = {json.dumps(str(int(max_seqs)))}\n")
    if gguf_repo_id:
        lines.append(f"os.environ['PLATODOOM_GGUF_REPO'] = {json.dumps(str(gguf_repo_id).strip())}\n")
    if gguf_file:
        lines.append(f"os.environ['PLATODOOM_GGUF_FILE'] = {json.dumps(str(gguf_file).strip())}\n")
    if max_model_len is not None and int(max_model_len) > 0:
        lines.append(f"os.environ['PLATODOOM_MAX_MODEL_LEN'] = {json.dumps(str(int(max_model_len)))}\n")
    if enable_vision is not None:
        lines.append(f"os.environ['SANDCASTLE_VLLM_ENABLE_VISION'] = {'1' if enable_vision else '0'!r}\n")
    if effective_stack_preset:
        lines.append(f"os.environ['PLATODOOM_STACK'] = {json.dumps(str(effective_stack_preset))}\n")
    if stack_json_env:
        lines.append(f"os.environ['PLATODOOM_MODEL_STACK'] = {json.dumps(stack_json_env)}\n")
    if agent_counts_json_env:
        lines.append(f"os.environ['PLATODOOM_AGENT_COUNTS'] = {json.dumps(agent_counts_json_env)}\n")
    if effective_bearer:
        lines.append(f"os.environ['PLATODOOM_TUNNEL_TOKEN'] = {json.dumps(effective_bearer)}\n")
        lines.append(f"os.environ['SANDCASTLE_VLLM_API_KEY'] = {json.dumps(effective_bearer)}\n")

    lines.extend(
        [
            f"_PLATODOOM_CATALOG_JSON_STR = {payload_json_literal}\n",
            "PLATODOOM_CATALOG_PAYLOAD = json.loads(_PLATODOOM_CATALOG_JSON_STR)\n",
            "Path('/tmp/platodoom_catalog.json').write_text(_PLATODOOM_CATALOG_JSON_STR, encoding='utf-8')\n",
            "def _colab_fail_and_unassign(stage: str, reason: str, error_code: str = '') -> None:\n",
            "    unassign_invoked = False\n",
            "    _ec = str(error_code or '').strip()\n",
            "    try:\n",
            "        from google.colab import runtime as _colab_rt\n",
            "        _fp = {'stage': str(stage), 'reason': str(reason), 'unassign_invoked': True}\n",
            "        if _ec:\n",
            "            _fp['error_code'] = _ec\n",
            "        print('PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:' + json.dumps(_fp), flush=True)\n",
            "        sys.stdout.flush()\n",
            "        sys.stderr.flush()\n",
            "        time.sleep(0.5)\n",
            "        _colab_rt.unassign()\n",
            "        unassign_invoked = True\n",
            "    except Exception:\n",
            "        if not unassign_invoked:\n",
            "            _fp = {'stage': str(stage), 'reason': str(reason), 'unassign_invoked': False}\n",
            "            if _ec:\n",
            "                _fp['error_code'] = _ec\n",
            "            print('PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:' + json.dumps(_fp), flush=True)\n",
            "            sys.stdout.flush()\n",
            "    raise RuntimeError(f'[{stage}] {reason}')\n",
            "def _pip_install(*pip_args):\n",
            "    proc = subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', *pip_args], capture_output=True, text=True)\n",
            "    if proc.returncode != 0:\n",
            "        tail = ((proc.stdout or '') + '\\n' + (proc.stderr or '')).strip()[-1600:]\n",
            "        raise RuntimeError(f'pip install failed (exit {proc.returncode}) for {pip_args}:\\n{tail}')\n",
            "def _run_checked(cmd, env=None):\n",
            "    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)\n",
            "    if proc.returncode != 0:\n",
            "        tail = ((proc.stdout or '') + '\\n' + (proc.stderr or '')).strip()[-1600:]\n",
            "        raise RuntimeError(f'Command failed (exit {proc.returncode}) for {cmd}:\\n{tail}')\n",
            "    return (proc.stdout or '').strip()\n",
            "t0 = time.perf_counter()\n",
            "if 'google.colab' in sys.modules or os.environ.get('COLAB_GPU') or os.environ.get('COLAB_TPU_ADDR'):\n",
            "    try:\n",
            "        for _d in ('/content/models', '/content/.cache/vllm', '/content/.cache/inductor', '/content/.cache/flashinfer'):\n",
            "            os.makedirs(_d, exist_ok=True)\n",
            "        _base_host_pkgs = ['uv', 'huggingface_hub[hf_transfer]', 'hf_transfer', 'requests', 'pyngrok']\n",
            "        if str(os.environ.get('PLATODOOM_GCS_BUCKET') or '').strip():\n",
            "            _base_host_pkgs.append('google-cloud-storage')\n",
            "        _pip_install(*_base_host_pkgs)\n",
            "    except Exception as _c1_err:\n",
            "        _colab_fail_and_unassign('cell1', str(_c1_err))\n",
            "print(f'Cell 1 bootstrap & SSOT catalog snapshot ready in {time.perf_counter() - t0:.1f}s (engine_pref={os.environ.get(\"PLATODOOM_ENGINE\", \"auto\")}).')\n",
        ]
    )
    return lines


def _is_ngrok_endpoint_url(raw_url: str) -> bool:
    host = (urllib.parse.urlparse(str(raw_url or "").strip()).hostname or "").strip().lower()
    return "ngrok" in host


def _resolve_tunnel_provider_for_launch(
    *,
    config: Optional[Mapping[str, Any]] = None,
    exclude_session_slug: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """
    Resolves whether a new Colab session should use `"ngrok"` or `"cloudflared"`.
    Honors explicit `PLATODOOM_FORCE_CLOUDFLARED` / `config.auth.tunnel_provider`, AND inspects
    live `platodoom.leases` + daemon registries so a second concurrent session NEVER hijacks
    a single-domain free-tier ngrok hostname already held by another active warm GPU session.
    """
    eff_env: Mapping[str, str] = env if env is not None else os.environ
    if str(eff_env.get("PLATODOOM_FORCE_CLOUDFLARED") or "").strip().lower() in ("1", "true", "yes"):
        return "cloudflared"

    cfg_provider = str(eff_env.get("PLATODOOM_TUNNEL_PROVIDER") or "").strip().lower()
    if not cfg_provider:
        if isinstance(config, Mapping):
            auth_cfg = config.get("auth") if isinstance(config.get("auth"), Mapping) else {}
            cfg_provider = str(auth_cfg.get("tunnel_provider") or "").strip().lower()
        else:
            try:
                from platodoom.config import resolve_platodoom_config

                resolved_cfg = resolve_platodoom_config(env=dict(eff_env))
                auth_cfg = resolved_cfg.get("auth") if isinstance(resolved_cfg.get("auth"), Mapping) else {}
                cfg_provider = str(auth_cfg.get("tunnel_provider") or "").strip().lower()
            except Exception:
                cfg_provider = ""

    if cfg_provider == "cloudflared":
        return "cloudflared"

    excl = str(exclude_session_slug or "").strip()

    # Check active lease registry for any other live session holding an *.ngrok* tunnel
    try:
        all_leases = list_all_endpoint_leases(env=eff_env)
        for ep_url, info in all_leases.items():
            if not isinstance(info, Mapping):
                continue
            status_low = str(info.get("status") or "active").strip().lower()
            if status_low in ("offline", "rotated", "corrupt"):
                continue
            if not _is_ngrok_endpoint_url(ep_url):
                continue
            owner_slug = str(info.get("owner_session_slug") or "").strip()
            daemon_slug = str(info.get("daemon_session_slug") or "").strip()
            owner_daemon_pid = info.get("owner_daemon_pid")
            active_leases = info.get("active_leases") if isinstance(info.get("active_leases"), list) else []
            has_other_lease = any(
                isinstance(le, Mapping) and str(le.get("session_slug") or "").strip() != excl
                for le in active_leases
            )
            daemon_alive = bool(
                isinstance(owner_daemon_pid, int)
                and not isinstance(owner_daemon_pid, bool)
                and _leases_is_pid_alive(owner_daemon_pid)
            )
            is_other_daemon = daemon_alive and (not excl or (owner_slug != excl and daemon_slug != excl))
            if has_other_lease or is_other_daemon:
                return "cloudflared"
    except Exception:
        pass

    # Check live daemon endpoint registries under ~/.sandcastle/daemons/*/colab_qwen_endpoint.json
    try:
        daemons_root = Path.home() / ".sandcastle" / "daemons"
        if daemons_root.is_dir():
            for ep_file in sorted(daemons_root.glob("*/colab_qwen_endpoint.json")):
                try:
                    rec = json.loads(ep_file.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(rec, dict):
                    continue
                st_low = str(rec.get("status") or "").strip().lower()
                if st_low not in ("online", "provisioning", "recovering"):
                    continue
                rec_url = str(rec.get("endpoint_url") or "")
                if not _is_ngrok_endpoint_url(rec_url):
                    continue
                rec_slug = str(rec.get("session_slug") or rec.get("dir_slug") or "").strip()
                if excl and rec_slug == excl:
                    continue
                dpid = rec.get("daemon_pid")
                if isinstance(dpid, int) and not isinstance(dpid, bool) and _leases_is_pid_alive(dpid):
                    return "cloudflared"
    except Exception:
        pass

    return "ngrok"


def _build_cell5_tunnel_code(env_bootstrap: str = "") -> str:
    """Builds Cell 5 tunnel & GCS endpoint publication reading live Port-8000 `/health` & `/v1/models` truth."""
    body = """# Cell 5: Public Tunnel Setup (ngrok / cloudflared) & Live Port-8000 Metadata Publication
import json
import os
import re
import subprocess
import time
import requests

def _c5_fail(reason: str) -> None:
    fn = globals().get("_colab_fail_and_unassign")
    if callable(fn):
        fn("cell5", reason)
    raise RuntimeError(f"[cell5] {reason}")

_force_cloudflared = (
    os.environ.get("PLATODOOM_FORCE_CLOUDFLARED", "").strip().lower() in ("1", "true", "yes")
    or os.environ.get("PLATODOOM_TUNNEL_PROVIDER", "").strip().lower() == "cloudflared"
)
public_url = ""
_tunnel_provider = ""
ngrok_err = None

if not _force_cloudflared:
    try:
        from pyngrok import ngrok
        ngrok_token = os.environ.get("NGROK_AUTHTOKEN", "").strip()
        if not ngrok_token:
            try:
                from google.colab import userdata
                ngrok_token = (userdata.get("NGROK_AUTHTOKEN") or "").strip()
                if ngrok_token:
                    os.environ["NGROK_AUTHTOKEN"] = ngrok_token
            except Exception:
                ngrok_token = ""
        if ngrok_token:
            ngrok.set_auth_token(ngrok_token)
        tunnel = ngrok.connect(8000)
        public_url = tunnel.public_url.rstrip("/")
        _tunnel_provider = "ngrok"
    except Exception as _ng_err:
        ngrok_err = _ng_err
        print(f"ngrok tunnel failed ({_ng_err}); falling back to Cloudflare Quick Tunnel (cloudflared)...")
else:
    print("Tunnel isolation active (PLATODOOM_FORCE_CLOUDFLARED=1): launching dedicated Cloudflare Quick Tunnel (cloudflared)...")

if not public_url:
    try:
        import hashlib as _cf_hashlib
        _cf_url = "https://github.com/cloudflare/cloudflared/releases/download/2026.11.1/cloudflared-linux-amd64"
        _cf_sha256 = "97bb3b02d23a5980fc9c15a1a270e692da1923f103f920d5b16d4931d5ab55e7"
        _cf_bin = "/usr/local/bin/cloudflared"
        _need_download = True
        if os.path.isfile(_cf_bin):
            try:
                if _cf_hashlib.sha256(open(_cf_bin, "rb").read()).hexdigest() == _cf_sha256:
                    _need_download = False
            except Exception:
                _need_download = True
        if _need_download:
            subprocess.run(["wget", "-q", _cf_url, "-O", _cf_bin], check=True)
            _cf_digest = _cf_hashlib.sha256(open(_cf_bin, "rb").read()).hexdigest()
            if _cf_digest != _cf_sha256:
                os.unlink(_cf_bin)
                raise RuntimeError(f"FATAL: cloudflared SHA-256 mismatch (got {_cf_digest}, expected {_cf_sha256})")
            subprocess.run(["chmod", "755", _cf_bin], check=True)
        _prev_cf = globals().get("cf_proc")
        if _prev_cf is not None and hasattr(_prev_cf, "poll") and _prev_cf.poll() is None:
            try:
                _prev_cf.terminate()
                _prev_cf.wait(timeout=3)
            except Exception:
                try:
                    _prev_cf.kill()
                except Exception:
                    pass
        cf_log_path = "/tmp/sandcastle_cloudflared.log"
        cf_log_file = open(cf_log_path, "w+")
        cf_proc = subprocess.Popen([_cf_bin, "tunnel", "--url", "http://127.0.0.1:8000"], stdout=cf_log_file, stderr=subprocess.STDOUT, text=True)
        for _ in range(60):
            try:
                with open(cf_log_path, "r") as _f:
                    _cf_txt = _f.read()
                m = re.search(r"(https://[a-zA-Z0-9-]+\\.trycloudflare\\.com)", _cf_txt)
                if m:
                    public_url = m.group(1)
                    _tunnel_provider = "cloudflared"
                    break
            except Exception:
                pass
            time.sleep(0.5)
    except Exception as cf_err:
        _c5_fail(f"Failed to establish public HTTPS tunnel: ngrok={ngrok_err}; cloudflared={cf_err}")

if not public_url:
    _c5_fail("Failed to establish public HTTPS tunnel to port 8000.")

_c5_engine_obj = globals().get("_engine")
if _c5_engine_obj is not None and callable(getattr(_c5_engine_obj, "set_tunnel_state", None)):
    _c5_probe_fn = None
    if _tunnel_provider == "cloudflared" and globals().get("cf_proc") is not None:
        _cf_ref = globals()["cf_proc"]
        _c5_probe_fn = lambda _p=_cf_ref: (_p.poll() is None)
    elif _tunnel_provider == "ngrok":
        def _c5_ngrok_probe(_u=public_url):
            try:
                from pyngrok import ngrok as _ng_chk
                return any(str(getattr(t, "public_url", "") or "").rstrip("/") == _u for t in (_ng_chk.get_tunnels() or []))
            except Exception:
                return False
        _c5_probe_fn = _c5_ngrok_probe
    try:
        _c5_engine_obj.set_tunnel_state(
            public_url=public_url,
            provider=_tunnel_provider or "tunnel",
            probe_fn=_c5_probe_fn,
        )
    except Exception:
        pass

DIR_SLUG = os.environ.get("SANDCASTLE_DIR_SLUG", "").strip()
_c5_bearer_token = (
    os.environ.get("PLATODOOM_TUNNEL_TOKEN")
    or os.environ.get("SANDCASTLE_VLLM_API_KEY")
    or str(globals().get("expected_token") or "")
).strip()
_c5_headers = {"Accept": "application/json"}
if _c5_bearer_token and _c5_bearer_token != "EMPTY":
    _c5_headers["Authorization"] = f"Bearer {_c5_bearer_token}"

_live_health = {}
_live_model_rec = {}
try:
    _r_h = requests.get("http://127.0.0.1:8000/health", headers=_c5_headers, timeout=5)
    if _r_h.status_code == 200:
        _live_health = _r_h.json() or {}
except Exception:
    _live_health = {}
try:
    _r_m = requests.get("http://127.0.0.1:8000/v1/models", headers=_c5_headers, timeout=5)
    if _r_m.status_code == 200:
        _m_list = (_r_m.json() or {}).get("data") or []
        if _m_list and isinstance(_m_list[0], dict):
            _live_model_rec = _m_list[0]
except Exception:
    _live_model_rec = {}

_c5_active_model = str(
    _live_health.get("model")
    or _live_model_rec.get("id")
    or globals().get("ACTIVE_MODEL_ALIAS")
    or globals().get("SELECTED_MODEL_ALIAS")
    or os.environ.get("PLATODOOM_MODEL", "qwen3.8-27b")
)
_c5_engine = str(
    _live_health.get("engine")
    or _live_model_rec.get("engine")
    or globals().get("ACTIVE_ENGINE")
    or os.environ.get("PLATODOOM_ACTIVE_ENGINE")
    or "vllm"
)
_c5_placement = str(
    _live_health.get("memory_placement")
    or _live_model_rec.get("memory_placement")
    or globals().get("MEMORY_PLACEMENT")
    or "gpu_resident"
)
_c5_ctx = int(
    _live_health.get("active_context_length")
    or _live_model_rec.get("active_context_length")
    or _live_health.get("max_model_len")
    or _live_model_rec.get("max_model_len")
    or 0
)
_c5_gpu_tier = str(
    _live_health.get("gpu_tier")
    or _live_model_rec.get("gpu_tier")
    or globals().get("detected_tier")
    or os.environ.get("PLATODOOM_GPU", "T4")
)
_c5_vram = round(float(_live_health.get("vram_total_gib") or globals().get("vram_gb", 16.0)), 2)
_c5_free_vram = round(float(_live_health.get("vram_free_gib") or globals().get("free_vram_gb", _c5_vram)), 2)
_c5_ram_total = round(float(_live_health.get("host_ram_total_gib") or globals().get("host_ram_total_gib", 0.0)), 2)
_c5_ram_avail = round(float(_live_health.get("host_ram_available_gib") or globals().get("host_ram_avail_gib", 0.0)), 2)
_c5_sm = str(_live_health.get("compute_capability") or _live_model_rec.get("compute_capability") or globals().get("_sm_label") or "")
_c5_prec = str(_live_model_rec.get("precision") or globals().get("SELECTED_MODEL_PRECISION") or "AUTO").strip().upper()
_c5_project_id = str(globals().get("PROJECT_ID") or os.environ.get("PLATODOOM_GCS_PROJECT", ""))
_c5_bucket_name = str(globals().get("BUCKET_NAME") or os.environ.get("PLATODOOM_GCS_BUCKET", ""))

endpoint_meta = {
    "endpoint_url": f"{public_url}/v1",
    "chat_completions_url": f"{public_url}/v1/chat/completions",
    "model": _c5_active_model,
    "active_model": _c5_active_model,
    "engine": _c5_engine,
    "backend": _c5_engine,
    "checkpoint_id": str(_live_health.get("checkpoint_id") or _live_model_rec.get("checkpoint_id") or globals().get("ACTIVE_CHECKPOINT_PATH") or ""),
    "memory_placement": _c5_placement,
    "gpu_name": str(_live_health.get("accelerator_name") or globals().get("gpu_name", "NVIDIA GPU")),
    "gpu_type": _c5_gpu_tier,
    "gpu_tier": _c5_gpu_tier,
    "compute_capability": _c5_sm,
    "vram_gb": _c5_vram,
    "vram_total_gib": _c5_vram,
    "free_vram_gb": _c5_free_vram,
    "vram_free_gib": _c5_free_vram,
    "host_ram_total_gib": _c5_ram_total,
    "host_ram_available_gib": _c5_ram_avail,
    "precision_tier": _c5_prec,
    "vision": bool(_live_health.get("vision", _live_model_rec.get("vision", False))),
    "input_modalities": (
        list(_live_health.get("input_modalities"))
        if isinstance(_live_health.get("input_modalities"), list) and _live_health.get("input_modalities")
        else (["text", "image"] if bool(_live_health.get("vision", _live_model_rec.get("vision", False))) else ["text"])
    ),
    "tunnel_provider": _tunnel_provider or None,
    "status": "Online",
    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "project_id": _c5_project_id,
}
if _c5_ctx > 0:
    endpoint_meta["active_context_length"] = _c5_ctx
    endpoint_meta["max_model_len"] = _c5_ctx
if _c5_bearer_token and _c5_bearer_token != "EMPTY":
    endpoint_meta["auth_required"] = True
if DIR_SLUG:
    endpoint_meta["dir_slug"] = DIR_SLUG

# Redact authentication secrets prior to uploading endpoint metadata to remote GCS
_REDACTED_SECRET_KEYS = ("bearer_token", "api_key", "token", "authorization", "Authorization")
gcs_endpoint_meta = {k: v for k, v in endpoint_meta.items() if k not in _REDACTED_SECRET_KEYS}

if _c5_bucket_name:
    try:
        gcs_client = get_authenticated_gcs_client(_c5_project_id)
        gcs_bucket = gcs_client.bucket(_c5_bucket_name)
        gcs_blob = gcs_bucket.blob("endpoints/colab_qwen_endpoint.json")
        gcs_blob.upload_from_string(json.dumps(gcs_endpoint_meta, indent=2), content_type="application/json")
        if DIR_SLUG:
            dir_blob = gcs_bucket.blob(f"endpoints/colab_qwen_endpoint_{DIR_SLUG}.json")
            dir_blob.upload_from_string(json.dumps(gcs_endpoint_meta, indent=2), content_type="application/json")
    except Exception as sync_err:
        print(f"Note: Could not publish endpoint to GCS ({sync_err})")

print("\\n" + "=" * 60)
print(f"PLATODOOM DUAL-ENGINE PUBLIC ENDPOINT ({_c5_engine}): {public_url}/v1/chat/completions")
print("SANDCASTLE_COLAB_ENDPOINT_JSON:" + json.dumps(endpoint_meta))
print("=" * 60 + "\\n")
"""
    return env_bootstrap + body


def _build_cell4_unified_server_code(env_bootstrap: str) -> str:
    """Single-sources Colab Cell 4 directly from `curation.colab_server.get_cell4_supervisor_source`."""
    from curation.colab_server import get_cell4_supervisor_source

    return (
        "# Cell 4: Port-8000 Dual-Engine Supervisor (vLLM + llama.cpp GGUF) & Proxy\n"
        + get_cell4_supervisor_source(env_bootstrap=env_bootstrap)
    )


def _build_cell6_verification_code(
    env_bootstrap: str,
    c6_warmup_marker: str = "# FS-015 dual-engine readiness verification\n",
) -> str:
    """Builds Cell 6 readiness verification + immediate `PLATODOOM_COLAB_READY_JSON` flush + active foreground serving-supervision loop."""
    body = """# Cell 6: End-to-End Verification, Immediate Readiness Sentinel & Foreground Serving-Supervision Loop
import concurrent.futures
import inspect
import json
import os
import socket
import sys
import time
import requests

def _c6_fail(reason: str, error_code: str = "") -> None:
    fn = globals().get("_colab_fail_and_unassign")
    if callable(fn):
        _accepts_ec = False
        if error_code:
            try:
                _params = inspect.signature(fn).parameters
                _accepts_ec = (
                    "error_code" in _params
                    or len(_params) >= 3
                    or any(p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD) for p in _params.values())
                )
            except Exception:
                _accepts_ec = False
        if _accepts_ec:
            fn("cell6", reason, error_code=error_code)
        else:
            fn("cell6", reason)
    raise RuntimeError(f"[cell6] {reason}")

loopback_base = str(os.environ.get("PLATODOOM_CELL6_LOOPBACK_URL") or "http://127.0.0.1:8000/v1").rstrip("/")
if not loopback_base.endswith("/v1"):
    loopback_base = f"{loopback_base}/v1"
loopback_origin = loopback_base[:-3] if loopback_base.endswith("/v1") else loopback_base

base = str(globals().get("public_url") or os.environ.get("PLATODOOM_ENDPOINT_URL") or os.environ.get("SANDCASTLE_VLLM_URL") or loopback_base).rstrip("/")
if not base.endswith("/v1"):
    base = f"{base}/v1"
api_key = (
    os.environ.get("PLATODOOM_TUNNEL_TOKEN")
    or os.environ.get("SANDCASTLE_VLLM_API_KEY")
    or str(globals().get("expected_token") or "")
).strip()
expected_model = str(
    globals().get("ACTIVE_MODEL_ALIAS")
    or os.environ.get("PLATODOOM_MODEL")
    or globals().get("SELECTED_MODEL_ALIAS")
    or "qwen3.8-27b"
).strip().split("@", 1)[0]
HEADLESS_SERVING = os.environ.get("SANDCASTLE_HEADLESS_SERVING", "1") == "1"

headers = {
    "Content-Type": "application/json",
    "ngrok-skip-browser-warning": "true",
    "User-Agent": "Platodoom-Cell6-Readiness/2.0",
}
if api_key:
    headers["Authorization"] = f"Bearer {api_key}"

def _is_dns_err(exc: BaseException) -> bool:
    cur = exc
    seen = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, socket.gaierror):
            return True
        msg = str(cur).lower()
        if any(tok in msg for tok in (
            "name or service not known",
            "temporary failure in name resolution",
            "nodename nor servname provided",
            "failed to resolve",
            "getaddrinfo failed",
        )):
            return True
        cur = getattr(cur, "__cause__", None) or getattr(cur, "__context__", None)
    return False

_is_tunnel_dns_err = _is_dns_err

def _make_probe_png_data_url() -> str:
    import base64 as _b64, struct as _st, zlib as _zl
    w, h = 32, 32
    row = bytes([0]) + bytes([0, 128, 255]) * w
    raw = row * h
    def _chunk(tag: bytes, data: bytes) -> bytes:
        return _st.pack("!I", len(data)) + tag + data + _st.pack("!I", _zl.crc32(tag + data) & 0xFFFFFFFF)
    sig = bytes([137, 80, 78, 71, 13, 10, 26, 10])
    png = sig + _chunk(b"IHDR", _st.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)) + _chunk(b"IDAT", _zl.compress(raw)) + _chunk(b"IEND", b"")
    return "data:image/png;base64," + _b64.b64encode(png).decode("ascii")

def _is_tunnel_gateway_timeout_response(resp) -> bool:
    code = int(getattr(resp, "status_code", 0) or 0)
    if code == 524:
        return True
    if code == 503:
        try:
            body_txt = str(resp.text or "")
        except Exception:
            body_txt = ""
        if "ERR_NGROK_3004" in body_txt:
            return True
    return False

def _post_chat_readiness(target_base: str, payload: dict):
    is_public_target = (
        target_base.rstrip("/") != loopback_base.rstrip("/")
        and "127.0.0.1" not in target_base
        and "localhost" not in target_base
    )
    if os.environ.get("PLATODOOM_CELL6_FORCE_PUBLIC_TARGET") == "1" and target_base.rstrip("/") != loopback_base.rstrip("/"):
        is_public_target = True
    resp = requests.post(
        f"{target_base}/chat/completions",
        headers=headers,
        json=payload,
        timeout=(10, None),
    )
    if resp.status_code == 401:
        raise RuntimeError(f"HTTP 401 Unauthorized probing {target_base}/chat/completions")
    if is_public_target and _is_tunnel_gateway_timeout_response(resp):
        try:
            r_local_health = requests.get(f"{loopback_origin}/health", headers=headers, timeout=10)
            local_ok = int(r_local_health.status_code) == 200
        except Exception:
            local_ok = False
        if local_ok:
            print(
                f"External tunnel gateway returned HTTP {resp.status_code} while local {loopback_origin}/health is 200 OK; "
                f"completing readiness chat probe directly against {loopback_base}/chat/completions..."
            )
            resp = requests.post(
                f"{loopback_base}/chat/completions",
                headers=headers,
                json=payload,
                timeout=(10, None),
            )
            if resp.status_code == 401:
                raise RuntimeError(f"HTTP 401 Unauthorized probing {loopback_base}/chat/completions")
    resp.raise_for_status()
    return resp

def _probe_base_once(target_base: str) -> dict:
    import json as _c6_json
    origin = target_base[:-3] if target_base.endswith("/v1") else target_base
    r_health = requests.get(f"{origin}/health", headers=headers, timeout=10)
    r_health.raise_for_status()
    health_data = r_health.json() or {}
    active_engine = str(health_data.get("engine") or globals().get("ACTIVE_ENGINE") or "vllm")
    active_placement = str(health_data.get("memory_placement") or globals().get("MEMORY_PLACEMENT") or "gpu_resident")
    active_gpu_tier = str(health_data.get("gpu_tier") or globals().get("detected_tier") or os.environ.get("PLATODOOM_GPU") or "T4")

    r_mod = requests.get(f"{target_base}/models", headers=headers, timeout=10)
    if r_mod.status_code == 401:
        raise RuntimeError(f"HTTP 401 Unauthorized probing {target_base}/models")
    r_mod.raise_for_status()
    m_data = r_mod.json().get("data", [])
    served_ids = [str(m.get("id", "")) for m in m_data if isinstance(m, dict)]
    served_roots = [str(m.get("root", "")) for m in m_data if isinstance(m, dict)]
    vision_by_id = {str(m.get("id", "")): bool(m.get("vision", False)) for m in m_data if isinstance(m, dict)}
    raw_stack = os.environ.get("PLATODOOM_MODEL_STACK", "").strip()
    if raw_stack:
        req_models = [
            str(s.get("alias") or s.get("model_alias") or "").split("@", 1)[0]
            for s in _c6_json.loads(raw_stack)
            if isinstance(s, dict) and int(s.get("agent_count", 1)) > 0
        ]
        for req_m in req_models:
            if req_m and req_m not in served_ids and req_m not in served_roots:
                raise RuntimeError(f"Expected co-resident model '{req_m}' not loaded on {target_base}; active={served_ids}")
    elif expected_model and expected_model not in served_ids and expected_model not in served_roots:
        raise RuntimeError(f"Expected model '{expected_model}' not physically loaded on {target_base}; active={served_ids}")
    want_vision = str(os.environ.get("SANDCASTLE_VLLM_ENABLE_VISION") or os.environ.get("SANDCASTLE_VLLM_ENABLE_VLM") or "").strip().lower() in ("1", "true", "yes", "on")
    active_vision = bool(vision_by_id.get(expected_model, any(vision_by_id.values())))
    if want_vision and not active_vision:
        raise RuntimeError(f"Vision mode was explicitly requested, but {target_base}/models reports vision={vision_by_id}")
    r_chat = _post_chat_readiness(
        target_base,
        {
            "model": expected_model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "temperature": 0.0,
            "max_tokens": 16,
            "chat_template_kwargs": {"enable_thinking": False},
        },
    )
    content = r_chat.json()["choices"][0]["message"].get("content", "")
    vision_sample = None
    if active_vision:
        r_vis = _post_chat_readiness(
            target_base,
            {
                "model": expected_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Reply with OK if you can see this image."},
                            {"type": "image_url", "image_url": {"url": _make_probe_png_data_url()}},
                        ],
                    }
                ],
                "temperature": 0.0,
                "max_tokens": 16,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        vision_sample = str(r_vis.json()["choices"][0]["message"].get("content", ""))[:80]
    return {
        "ok": True,
        "base": target_base,
        "engine": active_engine,
        "gpu_tier": active_gpu_tier,
        "memory_placement": active_placement,
        "active_context_length": health_data.get("active_context_length"),
        "models": served_ids,
        "vision": vision_by_id,
        "active_vision": active_vision,
        "input_modalities": ["text", "image"] if active_vision else ["text"],
        "sample": str(content)[:80],
        **({"vision_sample": vision_sample} if vision_sample is not None else {}),
    }

try:
    if HEADLESS_SERVING:
        print(f"Running readiness check for headless serving (model={expected_model})...")
        t0 = time.perf_counter()
        verified_info = None
        last_dns_exc = None
        for attempt in range(13):
            try:
                verified_info = _probe_base_once(base)
                break
            except requests.exceptions.RequestException as exc:
                if _is_dns_err(exc) and attempt < 12:
                    last_dns_exc = exc
                    time.sleep(2.0)
                    continue
                if _is_dns_err(exc):
                    last_dns_exc = exc
                    break
                raise
        if verified_info is None and last_dns_exc is not None and "127.0.0.1" not in base and "localhost" not in base:
            print(f"Tunnel hostname DNS still propagating ({last_dns_exc}); verifying loopback {loopback_base}...")
            verified_info = _probe_base_once(loopback_base)
        dt = time.perf_counter() - t0
        print(f"Headless readiness verified in {dt:.2f}s: {verified_info}", flush=True)
    else:
        verified_info = _probe_base_once(base)
        print(f"Interactive readiness verified: {verified_info}", flush=True)
except Exception as _c6_err:
    _c6_fail(str(_c6_err))

# Phase 1.5: Immediately flush machine-readable readiness sentinel BEFORE entering active supervision loop
_c6_single_shot = str(os.environ.get("PLATODOOM_CELL6_SINGLE_SHOT") or "").strip().lower() in ("1", "true", "yes", "on")
_c6_keepalive_env = str(os.environ.get("PLATODOOM_CELL6_KEEPALIVE_LOOP") or "").strip().lower()
_c6_in_colab = bool("google.colab" in sys.modules or os.environ.get("COLAB_GPU") or os.environ.get("COLAB_TPU_ADDR"))
_c6_in_kernel_srv = bool(globals().get("_engine") is not None or globals().get("http_srv") is not None)
if _c6_single_shot or _c6_keepalive_env in ("0", "false", "no", "off"):
    _should_run_monitor_loop = False
elif _c6_keepalive_env in ("1", "true", "yes", "on"):
    _should_run_monitor_loop = True
else:
    _should_run_monitor_loop = bool(_c6_in_colab or _c6_in_kernel_srv)

_c6_pub_origin = str(globals().get("public_url") or (base[:-3] if base.endswith("/v1") else base)).rstrip("/")
_c6_ep_url = f"{_c6_pub_origin}/v1" if not _c6_pub_origin.endswith("/v1") else _c6_pub_origin
_c6_vis_map = verified_info.get("vision") if isinstance(verified_info.get("vision"), dict) else {}
_c6_primary_vision = bool(verified_info.get("active_vision", _c6_vis_map.get(expected_model, any(_c6_vis_map.values()))))
_c6_modalities = list(verified_info.get("input_modalities") or (["text", "image"] if _c6_primary_vision else ["text"]))
_c6_now_epoch = time.time()
_c6_ready_payload = {
    "ok": True,
    "endpoint_url": _c6_ep_url,
    "public_url": _c6_pub_origin,
    "verified_base": str(verified_info.get("base") or base),
    "model": expected_model,
    "models": list(verified_info.get("models") or ([expected_model] if expected_model else [])),
    "engine": str(verified_info.get("engine") or globals().get("ACTIVE_ENGINE") or "vllm"),
    "gpu_tier": str(verified_info.get("gpu_tier") or globals().get("detected_tier") or os.environ.get("PLATODOOM_GPU") or "T4"),
    "active_context_length": verified_info.get("active_context_length"),
    "memory_placement": str(verified_info.get("memory_placement") or globals().get("MEMORY_PLACEMENT") or "gpu_resident"),
    "vision": _c6_primary_vision,
    "input_modalities": _c6_modalities,
    "verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_c6_now_epoch)),
    "verified_epoch": round(_c6_now_epoch, 3),
    "monitor_loop_starting": bool(_should_run_monitor_loop),
}
print(
    "PLATODOOM_COLAB_READY_JSON:" + json.dumps(_c6_ready_payload, separators=(",", ":")),
    flush=True,
)
sys.stdout.flush()

# Phase 2: Sanctioned Foreground Serving-Supervision Loop (keeps Colab kernel legitimately active; O(1) DOM output)
cell6_monitor_state = {
    "started_at": time.time(),
    "ticks": 0,
    "emitted_lines": 0,
    "display_handle_updates": 0,
    "recent_lines": [],
    "exit_reason": None,
    "last_health": None,
    "last_diagnostic": None,
    "unassign_invoked": False,
}

if _should_run_monitor_loop:
    _mon_interval_sec = max(0.05, float(os.environ.get("PLATODOOM_CELL6_MONITOR_INTERVAL_SEC") or "25.0"))
    _hb_log_interval_sec = max(0.05, float(os.environ.get("PLATODOOM_CELL6_HEARTBEAT_LOG_INTERVAL_SEC") or "90.0"))
    _raw_max_idle_env = os.environ.get("PLATODOOM_CELL6_MAX_IDLE_SEC")
    _max_idle_sec = max(
        0.0,
        float(_raw_max_idle_env.strip() if (_raw_max_idle_env is not None and _raw_max_idle_env.strip()) else "1800.0"),
    )
    _fail_threshold = max(1, int(os.environ.get("PLATODOOM_CELL6_FAILURE_THRESHOLD") or "3"))
    _max_output_lines = max(1, int(os.environ.get("PLATODOOM_CELL6_MAX_OUTPUT_LINES") or "24"))

    _disp_ctx = {
        "handle": None,
        "init_attempted": False,
        "last_emit_ts": 0.0,
        "last_state_sig": None,
    }
    _consecutive_failures = 0

    def _c6_emit_status(line: str, *, force: bool = False, state_sig=None) -> None:
        now_s = time.time()
        changed = state_sig is not None and state_sig != _disp_ctx["last_state_sig"]
        if not force and not changed and _disp_ctx["last_emit_ts"] > 0.0 and (now_s - _disp_ctx["last_emit_ts"]) < _hb_log_interval_sec:
            return
        _disp_ctx["last_emit_ts"] = now_s
        if state_sig is not None:
            _disp_ctx["last_state_sig"] = state_sig
        rec_lines = cell6_monitor_state["recent_lines"]
        rec_lines.append(line)
        if len(rec_lines) > _max_output_lines:
            del rec_lines[:-_max_output_lines]

        if not _disp_ctx["init_attempted"]:
            _disp_ctx["init_attempted"] = True
            try:
                import IPython.display as _ipy_disp_mod
                _disp_fn = getattr(_ipy_disp_mod, "display", None)
                _pretty_cls = getattr(_ipy_disp_mod, "Pretty", None)
                if callable(_disp_fn):
                    _payload_obj = _pretty_cls(line) if callable(_pretty_cls) else line
                    _cand_h = _disp_fn(_payload_obj, display_id=True)
                    if _cand_h is not None and callable(getattr(_cand_h, "update", None)):
                        _disp_ctx["handle"] = (_cand_h, _pretty_cls)
                        cell6_monitor_state["emitted_lines"] += 1
                        return
            except Exception:
                _disp_ctx["handle"] = None

        if _disp_ctx["handle"] is not None:
            _h_obj, _p_cls = _disp_ctx["handle"]
            try:
                _h_obj.update(_p_cls(line) if callable(_p_cls) else line)
                cell6_monitor_state["display_handle_updates"] += 1
                return
            except Exception:
                _disp_ctx["handle"] = None

        if cell6_monitor_state["emitted_lines"] < _max_output_lines:
            print(line, flush=True)
            cell6_monitor_state["emitted_lines"] += 1

    def _c6_trigger_unassign(_u_reason: str, *, _emit_fatal: bool) -> bool:
        _inv = globals().get("_invoke_colab_runtime_unassign")
        if callable(_inv):
            try:
                _inv(reason=_u_reason, stage="cell6_monitor", emit_fatal=_emit_fatal)
            except Exception:
                pass
            return True
        if _emit_fatal:
            _f_fn = globals().get("_colab_fail_and_unassign")
            if callable(_f_fn):
                try:
                    _f_fn("cell6_monitor", _u_reason)
                except RuntimeError:
                    pass
                return True
        try:
            from google.colab import runtime as _c6_rt
            if hasattr(_c6_rt, "unassign"):
                print(
                    "PLATODOOM_COLAB_SHUTDOWN_JSON:" + json.dumps({"ok": True, "reason": _u_reason, "unassign_invoked": True}, separators=(",", ":")),
                    flush=True,
                )
                sys.stdout.flush()
                _c6_rt.unassign()
                return True
        except Exception:
            pass
        return False

    def _c6_collect_backend_diag(_health_dict: dict, _fallback_exc: str = "") -> str:
        _ex = str((_health_dict or {}).get("last_error_excerpt") or "").strip()
        if _ex:
            return _ex[:1200]
        _c_slots = (_health_dict or {}).get("crashed_slots") or []
        if isinstance(_c_slots, list) and _c_slots:
            _last_c = _c_slots[-1]
            if isinstance(_last_c, dict) and _last_c.get("diagnostic_excerpt"):
                return str(_last_c["diagnostic_excerpt"])[:1200]
        _eng_ref = globals().get("_engine")
        if _eng_ref is not None:
            _ex2 = str(getattr(_eng_ref, "_last_error_excerpt", None) or getattr(_eng_ref, "last_switch_error", None) or "").strip()
            if _ex2:
                return _ex2[:1200]
            _lmods = getattr(_eng_ref, "loaded_models", None) or {}
            for _sl in _lmods.values():
                _vs = getattr(_sl, "vllm_slot", None)
                _lp = getattr(_vs, "log_path", None) if _vs is not None else None
                if _lp and os.path.isfile(str(_lp)):
                    try:
                        with open(str(_lp), "r", encoding="utf-8", errors="replace") as _lf:
                            _lf.seek(0, os.SEEK_END)
                            _sz = _lf.tell()
                            _lf.seek(max(0, _sz - 4096), os.SEEK_SET)
                            _tail = _lf.read().strip()
                            if _tail:
                                return _tail[-1200:]
                    except Exception:
                        pass
        return _fallback_exc[:1200] or "local Port-8000 supervisor unreachable"

    def _c6_wait_interruptible(_dur: float) -> bool:
        _deadline = time.monotonic() + float(_dur)
        while True:
            _eng_ref = globals().get("_engine")
            if _eng_ref is not None:
                if bool(getattr(_eng_ref, "_shutdown_requested", False)):
                    return True
                _ev = getattr(_eng_ref, "_shutdown_event", None)
                if _ev is not None and callable(getattr(_ev, "is_set", None)) and _ev.is_set():
                    return True
            _rem = _deadline - time.monotonic()
            if _rem <= 0.0:
                return False
            _step = min(0.5, _rem)
            if _eng_ref is not None:
                _ev = getattr(_eng_ref, "_shutdown_event", None)
                if _ev is not None and callable(getattr(_ev, "wait", None)):
                    if _ev.wait(timeout=_step):
                        return True
                    continue
            time.sleep(_step)

    try:
        while True:
            _eng_ref = globals().get("_engine")
            if _eng_ref is not None and (
                bool(getattr(_eng_ref, "_shutdown_requested", False))
                or (
                    getattr(_eng_ref, "_shutdown_event", None) is not None
                    and callable(getattr(_eng_ref._shutdown_event, "is_set", None))
                    and _eng_ref._shutdown_event.is_set()
                )
            ):
                _sd_reason = str(getattr(_eng_ref, "_shutdown_reason", None) or "owner_shutdown")
                cell6_monitor_state["exit_reason"] = "remote_shutdown"
                print(f"[Cell 6 Monitor] Remote shutdown requested ({_sd_reason}); exiting cleanly.", flush=True)
                break

            cell6_monitor_state["ticks"] += 1
            _h_code = 0
            _h_data = {}
            _h_err = ""
            try:
                _r_mon = requests.get(f"{loopback_origin}/health", headers=headers, timeout=5.0)
                _h_code = int(_r_mon.status_code)
                try:
                    _parsed_h = _r_mon.json()
                    if isinstance(_parsed_h, dict):
                        _h_data = _parsed_h
                except Exception:
                    _h_data = {}
            except requests.exceptions.RequestException as _req_exc:
                _h_err = str(_req_exc)

            cell6_monitor_state["last_health"] = dict(_h_data) if _h_data else None
            _h_status = str(_h_data.get("status") or "").strip().lower()

            # Check remote shutdown signaled via /health or in-kernel engine
            if (
                bool(_h_data.get("shutdown_requested"))
                or _h_status == "shutting_down"
                or (_eng_ref is not None and bool(getattr(_eng_ref, "_shutdown_requested", False)))
            ):
                _sd_reason = str(
                    _h_data.get("shutdown_reason")
                    or (getattr(_eng_ref, "_shutdown_reason", None) if _eng_ref is not None else None)
                    or "owner_shutdown"
                )
                cell6_monitor_state["exit_reason"] = "remote_shutdown"
                print(f"[Cell 6 Monitor] Remote shutdown requested ({_sd_reason}); exiting cleanly.", flush=True)
                break

            # Permanent backend crash reported directly by supervisor -> exit immediately
            if _h_status == "crashed":
                _diag_tail = _c6_collect_backend_diag(_h_data, _h_err)
                cell6_monitor_state["exit_reason"] = "backend_dead"
                cell6_monitor_state["last_diagnostic"] = _diag_tail
                print(f"[Cell 6 Monitor] Backing engine crashed permanently: {_diag_tail}", flush=True)
                if HEADLESS_SERVING or str(os.environ.get("PLATODOOM_CELL6_UNASSIGN_ON_BACKEND_DEATH") or "").strip().lower() in ("1", "true", "yes", "on"):
                    cell6_monitor_state["unassign_invoked"] = _c6_trigger_unassign(
                        f"cell6_backend_dead: {_diag_tail}",
                        _emit_fatal=True,
                    )
                break

            if _h_code == 200 or _h_status == "switching":
                _consecutive_failures = 0
                _tot_inf = int(
                    _h_data.get("total_inference_requests")
                    if _h_data.get("total_inference_requests") is not None
                    else (_h_data.get("total_requests_served") or 0)
                )
                _inflight_now = int(_h_data.get("inflight_requests") or _h_data.get("active_request_count") or 0)
                _leases_now = int(_h_data.get("active_lease_count") or 0)
                _raw_idle_inf = _h_data.get("idle_inference_seconds")
                if isinstance(_raw_idle_inf, (int, float)):
                    _idle_inf_now = max(0.0, float(_raw_idle_inf))
                else:
                    _last_inf_ts = _h_data.get("last_inference_activity_at")
                    _ref_ts = (
                        float(_last_inf_ts)
                        if isinstance(_last_inf_ts, (int, float))
                        else float(_h_data.get("server_started_at") or cell6_monitor_state["started_at"])
                    )
                    _idle_inf_now = 0.0 if _inflight_now > 0 else max(0.0, time.time() - _ref_ts)

                _tun_alive = _h_data.get("tunnel_alive")
                if _tun_alive is None and globals().get("cf_proc") is not None:
                    try:
                        _tun_alive = globals()["cf_proc"].poll() is None
                    except Exception:
                        _tun_alive = None
                _tun_txt = "up" if _tun_alive is True else ("down" if _tun_alive is False else "ok")
                _backend_up = bool(_h_data.get("backend_alive", _h_code == 200))
                _line = (
                    f"[Cell 6 Monitor] status={_h_status or 'ok'} "
                    f"backend={'up' if _backend_up else 'switching'} "
                    f"tunnel={_tun_txt} reqs={_tot_inf} inflight={_inflight_now} "
                    f"idle={_idle_inf_now:.0f}s"
                )
                _c6_emit_status(_line, force=(cell6_monitor_state["ticks"] == 1), state_sig=(_h_status or "ok", _backend_up, _tun_txt))

                # Operator-configurable max idle-traffic ceiling (default 1800.0s / 30 min; set 0.0 to opt out)
                if _max_idle_sec > 0.0 and _inflight_now == 0 and _leases_now == 0 and _idle_inf_now >= _max_idle_sec:
                    cell6_monitor_state["exit_reason"] = "idle_ceiling_exceeded"
                    _idle_msg = (
                        f"idle_ceiling_exceeded ({_idle_inf_now:.1f}s >= {_max_idle_sec:.1f}s "
                        f"with 0 active requests and 0 active leases)"
                    )
                    print(f"[Cell 6 Monitor] {_idle_msg}; shutting down and releasing runtime cleanly.", flush=True)
                    if _eng_ref is not None and callable(getattr(_eng_ref, "close", None)):
                        try:
                            _eng_ref.close()
                        except Exception:
                            pass
                    cell6_monitor_state["unassign_invoked"] = _c6_trigger_unassign(_idle_msg, _emit_fatal=False)
                    break
            else:
                _consecutive_failures += 1
                _diag_tail = _c6_collect_backend_diag(_h_data, _h_err or f"HTTP {_h_code}")
                _c6_emit_status(
                    f"[Cell 6 Monitor] health_warn failures={_consecutive_failures}/{_fail_threshold} detail={_diag_tail[:160]}",
                    force=True,
                    state_sig=("warn", _consecutive_failures),
                )
                if _consecutive_failures >= _fail_threshold:
                    cell6_monitor_state["exit_reason"] = "backend_dead"
                    cell6_monitor_state["last_diagnostic"] = _diag_tail
                    print(
                        f"[Cell 6 Monitor] Local supervisor failed {_consecutive_failures} consecutive /health probes: {_diag_tail}",
                        flush=True,
                    )
                    if HEADLESS_SERVING or str(os.environ.get("PLATODOOM_CELL6_UNASSIGN_ON_BACKEND_DEATH") or "").strip().lower() in ("1", "true", "yes", "on"):
                        cell6_monitor_state["unassign_invoked"] = _c6_trigger_unassign(
                            f"cell6_backend_dead: {_diag_tail}",
                            _emit_fatal=True,
                        )
                    break

            if _c6_wait_interruptible(_mon_interval_sec):
                _eng_after = globals().get("_engine")
                _sd_reason = str(getattr(_eng_after, "_shutdown_reason", None) or "owner_shutdown")
                cell6_monitor_state["exit_reason"] = "remote_shutdown"
                print(f"[Cell 6 Monitor] Remote shutdown requested ({_sd_reason}); exiting cleanly.", flush=True)
                break
    except KeyboardInterrupt:
        cell6_monitor_state["exit_reason"] = "keyboard_interrupt"
        print("[Cell 6 Monitor] Stopped cleanly by operator (KeyboardInterrupt).", flush=True)
"""
    return env_bootstrap + c6_warmup_marker + body


def _build_cell2_hardware_code(env_bootstrap: str, expected_tier: str, expected_mem_gb: float) -> str:
    """Builds FS-015 Cell 2:
    - Measures real GPU VRAM/cc/tier (`A100` vs `A100-80GB` vs `H100` vs `G4`), `/proc/meminfo` host RAM, and `/content` free disk.
    - Executes the zero-math Dual-Engine Router (Rule 1/2/3) against `PLATODOOM_CATALOG_PAYLOAD`.
    - Provisions strictly the chosen runtime on demand (`0s` unused engine overhead).
    - Emits structured `Detected GPU:` sentinel (`tier/sm/precision/ram/disk/engine/placement`).
    - Invokes `_colab_fail_and_unassign('cell2', ...)` immediately on physical incompatibility.
    """
    return (
        env_bootstrap
        + "# Cell 2: Hardware Measurement, Zero-Math Dual-Engine Router & On-Demand Single-Engine Provisioning\n"
        "import importlib, importlib.metadata, importlib.util, inspect, json, os, platform, re, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile\n"
        "from pathlib import Path\n"
        "import torch\n"
        f"_expected_tier = os.environ.get('PLATODOOM_GPU', {json.dumps(expected_tier)})\n"
        "DISK_SAFETY_MARGIN_GIB = 15.0\n"
        "\n"
        "def _c2_fail(reason: str, error_code: str = '') -> None:\n"
        "    fn = globals().get('_colab_fail_and_unassign')\n"
        "    if callable(fn):\n"
        "        _accepts_ec = False\n"
        "        if error_code:\n"
        "            try:\n"
        "                _p = inspect.signature(fn).parameters\n"
        "                _accepts_ec = ('error_code' in _p or len(_p) >= 3 or any(x.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD) for x in _p.values()))\n"
        "            except Exception:\n"
        "                _accepts_ec = False\n"
        "        if _accepts_ec:\n"
        "            fn('cell2', reason, error_code=error_code)\n"
        "        else:\n"
        "            fn('cell2', reason)\n"
        "    raise RuntimeError(f'[cell2] {reason}')\n"
        "\n"
        "def _c2_probe_vllm_auto_context(vllm_bin_path: str) -> tuple:\n"
        "    try:\n"
        "        _pr = subprocess.run([vllm_bin_path, 'serve', '--help'], capture_output=True, text=True, timeout=25.0)\n"
        "        _ht = ((_pr.stdout or '') + '\\n' + (_pr.stderr or '')).strip()\n"
        "        if _pr.returncode != 0 and not _ht:\n"
        "            return False, None, f'vllm serve --help exited with code {_pr.returncode}'\n"
        "        _mm = re.search(r'--max-model-len\\b(.*?)(?=\\n\\s+--[a-zA-Z0-9]|\\Z)', _ht, re.DOTALL)\n"
        "        if _mm:\n"
        "            _ms = _mm.group(1)\n"
        "            if re.search(r'''(?:^|[\\s\"'`(=,/])auto(?:[\\s\"'`),./;]|$)''', _ms, re.IGNORECASE):\n"
        "                return True, 'auto', None\n"
        "            if re.search(r'''(?:^|[\\s\"'`(=,/])-1(?:[\\s\"'`),./;]|$)''', _ms):\n"
        "                return True, '-1', None\n"
        "        return False, None, None\n"
        "    except Exception as _pe:\n"
        "        return False, None, str(_pe)\n"
        "\n"
        "def _c2_load_catalog() -> dict:\n"
        "    cat = globals().get('PLATODOOM_CATALOG_PAYLOAD')\n"
        "    if isinstance(cat, dict) and isinstance(cat.get('models'), dict):\n"
        "        return cat\n"
        "    p = Path(os.environ.get('PLATODOOM_CATALOG_PAYLOAD_PATH', '/tmp/platodoom_catalog.json'))\n"
        "    if p.is_file():\n"
        "        data = json.loads(p.read_text(encoding='utf-8'))\n"
        "        globals()['PLATODOOM_CATALOG_PAYLOAD'] = data\n"
        "        return data\n"
        "    return {'models': {}, 'gpu_tier_specs': {}, 'qwen4_model_aliases': []}\n"
        "\n"
        "def _c2_read_host_ram_gib() -> tuple:\n"
        "    tot = avail = mem_free = buffers = cached = 0.0\n"
        "    try:\n"
        "        with open('/proc/meminfo', 'r', encoding='utf-8') as _mf:\n"
        "            for line in _mf:\n"
        "                if line.startswith('MemTotal:'):\n"
        "                    tot = float(line.split()[1]) / (1024.0 * 1024.0)\n"
        "                elif line.startswith('MemAvailable:'):\n"
        "                    avail = float(line.split()[1]) / (1024.0 * 1024.0)\n"
        "                elif line.startswith('MemFree:'):\n"
        "                    mem_free = float(line.split()[1]) / (1024.0 * 1024.0)\n"
        "                elif line.startswith('Buffers:'):\n"
        "                    buffers = float(line.split()[1]) / (1024.0 * 1024.0)\n"
        "                elif line.startswith('Cached:'):\n"
        "                    cached = float(line.split()[1]) / (1024.0 * 1024.0)\n"
        "    except Exception:\n"
        "        pass\n"
        "    if avail <= 0 and (mem_free + buffers + cached) > 0:\n"
        "        avail = mem_free + buffers + cached\n"
        "    return round(tot, 2), round(avail, 2)\n"
        "\n"
        "def _c2_classify_gpu_tier(gpu_name_s: str, vram_gib_val: float, cc_pair: tuple) -> str:\n"
        "    up = str(gpu_name_s or '').upper()\n"
        "    major = int(cc_pair[0]) if isinstance(cc_pair, (tuple, list)) and len(cc_pair) >= 1 else 0\n"
        "    if vram_gib_val >= 85.0 or major >= 10 or 'BLACKWELL' in up or 'RTX PRO 6000' in up or 'B200' in up:\n"
        "        return 'G4'\n"
        "    if vram_gib_val >= 70.0:\n"
        "        return 'H100' if (major >= 9 or 'H100' in up or 'HOPPER' in up) else 'A100-80GB'\n"
        "    if vram_gib_val >= 35.0:\n"
        "        return 'A100'\n"
        "    if vram_gib_val >= 20.0:\n"
        "        return 'L4'\n"
        "    return 'T4'\n"
        "\n"
        "IS_TPU_RUNTIME = False\n"
        "if torch.cuda.is_available():\n"
        "    gpu_name = torch.cuda.get_device_name(0)\n"
        "    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)\n"
        "    try:\n"
        "        free_vram_gb = torch.cuda.mem_get_info(0)[0] / (1024 ** 3)\n"
        "    except Exception:\n"
        "        free_vram_gb = vram_gb\n"
        "    compute_capability = torch.cuda.get_device_capability(0)\n"
        "    COMPUTE_DTYPE = torch.float16 if compute_capability < (8, 0) else torch.bfloat16\n"
        "    accelerator_kind = 'GPU'\n"
        "    memory_type = 'VRAM'\n"
        "    _sm_label = f'sm_{compute_capability[0]}{compute_capability[1]}'\n"
        "    detected_tier = _c2_classify_gpu_tier(gpu_name, vram_gb, compute_capability)\n"
        "else:\n"
        "    IS_TPU_RUNTIME = True\n"
        "    accelerator_kind = 'TPU'\n"
        "    memory_type = 'HBM'\n"
        "    gpu_name = f'Google Cloud TPU {_expected_tier}'\n"
        "    compute_capability = (0, 0)\n"
        "    _sm_label = 'tpu'\n"
        "    COMPUTE_DTYPE = torch.bfloat16\n"
        f"    vram_gb = float(os.environ.get('PLATODOOM_EXPECTED_MEMORY_GB', {json.dumps(str(expected_mem_gb))}))\n"
        "    free_vram_gb = vram_gb\n"
        "    try:\n"
        "        import torch_xla.core.xla_model as xm\n"
        "        mem_info = xm.get_memory_info(xm.xla_device())\n"
        "        if isinstance(mem_info, dict) and mem_info.get('bytes_limit'):\n"
        "            vram_gb = float(mem_info['bytes_limit']) / (1024 ** 3)\n"
        "            free_vram_gb = vram_gb\n"
        "    except Exception:\n"
        "        pass\n"
        "    detected_tier = 'v6e-1' if vram_gb >= 24.0 else 'v5e-1'\n"
        "\n"
        "host_ram_total_gib, host_ram_avail_gib = _c2_read_host_ram_gib()\n"
        "try:\n"
        "    disk_free_gib = round(shutil.disk_usage('/content').free / (1024 ** 3), 2)\n"
        "except Exception:\n"
        "    disk_free_gib = round(shutil.disk_usage('.').free / (1024 ** 3), 2)\n"
        "\n"
        "_c2_cat = _c2_load_catalog()\n"
        "_c2_models = _c2_cat.get('models') or {}\n"
        "_c2_q4_aliases = set(_c2_cat.get('qwen4_model_aliases') or [])\n"
        "_c2_raw_model = (os.environ.get('PLATODOOM_MODEL', 'qwen3.8-27b') or 'qwen3.8-27b').strip()\n"
        "_c2_target_model, _c2_req_prec = (_c2_raw_model.split('@', 1)[0].strip(), _c2_raw_model.split('@', 1)[1].strip().upper()) if '@' in _c2_raw_model else (_c2_raw_model, '')\n"
        "_c2_eng_pref = (os.environ.get('PLATODOOM_ENGINE', 'auto') or 'auto').strip().lower()\n"
        "if _c2_eng_pref == 'gguf':\n"
        "    _c2_eng_pref = 'llama.cpp'\n"
        "_c2_gguf_repo = (os.environ.get('PLATODOOM_GGUF_REPO') or '').strip()\n"
        "_c2_gguf_file = (os.environ.get('PLATODOOM_GGUF_FILE') or '').strip()\n"
        "_c2_entry = dict(_c2_models.get(_c2_target_model) or {})\n"
        "_c2_is_q4 = (_c2_target_model in _c2_q4_aliases) or any(tok in _c2_target_model.lower() for tok in ('qwen4', 'cyber-frost-35b', 'cyberfrost-35b'))\n"
        "_c2_engram_offload = str(os.environ.get('PLATODOOM_ENGRAM_DISK_OFFLOAD') or '').strip().lower() in ('1', 'true', 'yes')\n"
        "\n"
        "_c2_enable_vision = str(os.environ.get('SANDCASTLE_VLLM_ENABLE_VISION') or os.environ.get('SANDCASTLE_VLLM_ENABLE_VLM') or '').strip().lower() in ('1', 'true', 'yes', 'on')\n"
        "VLLM_UTIL = float(_c2_cat.get('vllm_default_gpu_memory_utilization') or 0.90)\n"
        "_c2_ram_cap = host_ram_total_gib if host_ram_total_gib > 0 else host_ram_avail_gib\n"
        "\n"
        "def _c2_var_gpu_w(v: dict) -> float:\n"
        "    return float(v.get('gpu_weights_gib') if v.get('gpu_weights_gib') is not None else (v.get('weights_gb') or 0.0))\n"
        "def _c2_var_resident_gpu_w(v: dict) -> float:\n"
        "    bw = _c2_var_gpu_w(v)\n"
        "    mw = float(v.get('mtp_weights_gib') or 0.0) if bool(v.get('has_mtp')) else 0.0\n"
        "    vw = float(v.get('vision_weights_gib') or 0.0) if _c2_enable_vision else 0.0\n"
        "    return bw + mw + vw\n"
        "def _c2_var_ple_ram(v: dict) -> float:\n"
        "    return float(v.get('ple_host_ram_gib') or 0.0)\n"
        "def _c2_var_disk(v: dict) -> float:\n"
        "    return float(v.get('disk_gib') if v.get('disk_gib') is not None else (_c2_var_gpu_w(v) + _c2_var_ple_ram(v)))\n"
        "\n"
        "def _c2_vllm_fits(v: dict, explicit_vllm_pin: bool = False) -> tuple:\n"
        "    gw = _c2_var_gpu_w(v)\n"
        "    rw = _c2_var_resident_gpu_w(v)\n"
        "    if explicit_vllm_pin:\n"
        "        if gw > 0 and gw >= vram_gb:\n"
        "            return False, f'gpu_weights_gib={gw:.2f} >= vram={vram_gb:.2f}'\n"
        "    else:\n"
        "        vram_pool = vram_gb * VLLM_UTIL\n"
        "        if rw > 0 and rw >= vram_pool:\n"
        "            return False, f'resident_gpu_weights_gib={rw:.2f} >= vllm_pool={vram_pool:.2f} ({VLLM_UTIL:.2f} * {vram_gb:.2f})'\n"
        "    ple = _c2_var_ple_ram(v)\n"
        "    if ple > 0 and _c2_ram_cap > 0 and ple >= _c2_ram_cap and not _c2_engram_offload:\n"
        "        return False, f'ple_host_ram_gib={ple:.2f} >= host_ram={_c2_ram_cap:.2f}'\n"
        "    dg = _c2_var_disk(v)\n"
        "    if dg > 0 and disk_free_gib > 0 and (dg + DISK_SAFETY_MARGIN_GIB) > disk_free_gib:\n"
        "        return False, f'disk_gib={dg:.2f} + {DISK_SAFETY_MARGIN_GIB:.0f} > disk_free={disk_free_gib:.2f}'\n"
        "    return True, ''\n"
        "\n"
        "def _c2_gguf_fits(g: dict) -> tuple:\n"
        "    if _c2_enable_vision and not str(g.get('mmproj_filename') or '').strip():\n"
        "        return False, 'missing mmproj*.gguf multimodal projector (mmproj_filename=None) required for Vision'\n"
        "    tot_g = float(g.get('estimated_total_gib') or g.get('disk_gib') or 0.0)\n"
        "    dg = float(g.get('disk_gib') or tot_g)\n"
        "    combined_cap = vram_gb + (_c2_ram_cap if _c2_ram_cap > 0 else 0.0)\n"
        "    if tot_g > 0 and tot_g > combined_cap + 1e-6:\n"
        "        return False, f'estimated_total_gib={tot_g:.2f} > physical_vram+ram={combined_cap:.2f}'\n"
        "    if dg > 0 and disk_free_gib > 0 and (dg + DISK_SAFETY_MARGIN_GIB) > disk_free_gib:\n"
        "        return False, f'disk_gib={dg:.2f} + {DISK_SAFETY_MARGIN_GIB:.0f} > disk_free={disk_free_gib:.2f}'\n"
        "    return True, ''\n"
        "\n"
        "ACTIVE_ENGINE = 'vllm'\n"
        "ACTIVE_ARTIFACT = {}\n"
        "MEMORY_PLACEMENT = 'gpu_resident'\n"
        "SELECTED_MODEL_PRECISION = _c2_req_prec or 'AUTO'\n"
        "_c2_select_gguf_fn = None\n"
        "_c2_stack_raw = os.environ.get('PLATODOOM_MODEL_STACK', '').strip()\n"
        "_c2_stack_items = [s for s in json.loads(_c2_stack_raw) if isinstance(s, dict) and int(s.get('agent_count', 1)) > 0] if _c2_stack_raw else []\n"
        "if _c2_entry.get('modality') == 'image':\n"
        "    ACTIVE_ENGINE = 'diffusion'\n"
        "    ACTIVE_ARTIFACT = {'engine': 'diffusion', 'hf_repo_id': _c2_entry.get('hf_repo_id', _c2_target_model), 'precision': _c2_req_prec or 'BF16', 'is_qwen4': False}\n"
        "elif IS_TPU_RUNTIME:\n"
        "    if _c2_is_q4 or _c2_entry.get('cuda_only'):\n"
        "        _c2_fail(f\"Model '{_c2_target_model}' requires an NVIDIA CUDA GPU; Colab TPU ({detected_tier}) is unsupported.\")\n"
        "    ACTIVE_ENGINE = 'tpu'\n"
        "    MEMORY_PLACEMENT = 'tpu_hbm'\n"
        "    ACTIVE_ARTIFACT = {'engine': 'tpu', 'hf_repo_id': _c2_entry.get('hf_repo_id', _c2_target_model), 'precision': 'BF16', 'is_qwen4': False}\n"
        "elif len(_c2_stack_items) >= 2:\n"
        "    _s_items = _c2_stack_items\n"
        "    if len(_s_items) > 3:\n"
        "        _c2_fail(f'Co-resident stack exceeds maximum 3 slots (got {len(_s_items)}).')\n"
        "    _tot_w = 0.0\n"
        "    for _si in _s_items:\n"
        "        _sa = str(_si.get('alias') or _si.get('model_alias') or '').split('@', 1)[0]\n"
        "        _se = _c2_models.get(_sa) or {}\n"
        "        _sp = str(_si.get('precision') or '').upper()\n"
        "        _pv = (_se.get('precision_variants') or {}).get(_sp) or {}\n"
        "        _tot_w += float(_si.get('gpu_weights_gib') or _si.get('weights_gb') or _c2_var_gpu_w(_pv) or _se.get('weights_gb') or 4.0)\n"
        "    if _tot_w >= (vram_gb * VLLM_UTIL):\n"
        "        _c2_fail(f'Active model stack weight sum {_tot_w:.2f} GiB >= {detected_tier} vLLM pool ({vram_gb * VLLM_UTIL:.2f} GiB).')\n"
        "    ACTIVE_ENGINE = 'vllm'\n"
        "    _any_q4 = any((str(s.get('alias') or '').split('@', 1)[0] in _c2_q4_aliases) or ('qwen4' in str(s.get('alias') or '').lower()) for s in _s_items)\n"
        "    ACTIVE_ARTIFACT = {'engine': 'vllm', 'hf_repo_id': str(_s_items[0].get('hf_repo_id') or _c2_target_model), 'precision': str(_s_items[0].get('precision') or 'AUTO'), 'is_qwen4': _any_q4}\n"
        "else:\n"
        "    if _c2_enable_vision and _c2_entry.get('modality', 'text') != 'image':\n"
        "        _c2_vis_ok = _c2_entry.get('supports_vision')\n"
        "        if _c2_vis_ok is None:\n"
        "            _c2_vis_ok = _c2_entry.get('vision_capable')\n"
        "        if _c2_vis_ok is None:\n"
        "            _c2_vis_ok = bool(_c2_is_q4 or _c2_entry.get('is_qwen35_family'))\n"
        "        if not bool(_c2_vis_ok):\n"
        "            _c2_fail(f\"Model '{_c2_target_model}' is text-only and does not support Vision mode (SANDCASTLE_VLLM_ENABLE_VISION=1).\")\n"
        "    _variants = _c2_entry.get('precision_variants') if isinstance(_c2_entry.get('precision_variants'), dict) else {}\n"
        "    _ggufs = _c2_entry.get('gguf_artifacts') if isinstance(_c2_entry.get('gguf_artifacts'), list) else []\n"
        "    _def_by_gpu = _c2_entry.get('default_precision_by_gpu') if isinstance(_c2_entry.get('default_precision_by_gpu'), dict) else {}\n"
        "    def _select_gguf():\n"
        "        if _c2_gguf_repo or _c2_gguf_file:\n"
        "            cand = {'variant': _c2_req_prec or 'CUSTOM_GGUF', 'hf_repo_id': _c2_gguf_repo or _c2_entry.get('hf_repo_id', _c2_target_model), 'filename': _c2_gguf_file, 'pattern': '' if _c2_gguf_file else '*.gguf', 'disk_gib': 0.0, 'estimated_total_gib': 0.0}\n"
        "            ok, why = _c2_gguf_fits(cand)\n"
        "            return (cand, '') if ok else (None, why)\n"
        "        cands = list(_ggufs)\n"
        "        if _c2_req_prec:\n"
        "            cands = [g for g in _ggufs if str(g.get('variant', '')).upper() == _c2_req_prec or _c2_req_prec in str(g.get('pattern', '')).upper() or _c2_req_prec in str(g.get('filename', '')).upper()]\n"
        "        cands.sort(key=lambda g: (1 if 'gguf/' in str(g.get('pattern', '')).lower() else 0, float(g.get('disk_gib') or 999.0)))\n"
        "        reasons = []\n"
        "        for g in cands:\n"
        "            ok, why = _c2_gguf_fits(g)\n"
        "            if ok:\n"
        "                return g, ''\n"
        "            reasons.append(f\"{g.get('variant')}: {why}\")\n"
        "        return None, ('; '.join(reasons) or 'no declarative GGUF artifacts available')\n"
        "    _c2_select_gguf_fn = _select_gguf\n"
        "    def _select_vllm(allow_online: bool = True, explicit_vllm_pin: bool = False):\n"
        "        if not _variants:\n"
        "            if '/' in _c2_target_model:\n"
        "                return ('AUTO', {'hf_repo_id': _c2_target_model, 'gpu_weights_gib': 0.0, 'ple_host_ram_gib': 0.0, 'disk_gib': 0.0}), ''\n"
        "            return None, 'no declarative vLLM precision_variants'\n"
        "        order = []\n"
        "        if _c2_req_prec:\n"
        "            if _c2_req_prec in _variants:\n"
        "                order = [_c2_req_prec]\n"
        "            else:\n"
        "                return None, f'requested precision {_c2_req_prec} not in {list(_variants.keys())}'\n"
        "        else:\n"
        "            pref_p = str(_def_by_gpu.get(detected_tier) or '').upper()\n"
        "            if pref_p and pref_p in _variants:\n"
        "                order.append(pref_p)\n"
        "            for pk in ('FP8', 'NVFP4', 'Q4', 'BF16', 'FP16', 'MXFP4_ONLINE', 'FP8_ONLINE'):\n"
        "                if pk in _variants and pk not in order:\n"
        "                    order.append(pk)\n"
        "            for pk in _variants:\n"
        "                if pk not in order:\n"
        "                    order.append(pk)\n"
        "        reasons = []\n"
        "        for pk in order:\n"
        "            v = _variants[pk]\n"
        "            if (not allow_online) and v.get('online_quantization') and not _c2_req_prec:\n"
        "                continue\n"
        "            ok, why = _c2_vllm_fits(v, explicit_vllm_pin=explicit_vllm_pin)\n"
        "            if ok:\n"
        "                return (pk, v), ''\n"
        "            reasons.append(f'{pk}: {why}')\n"
        "        return None, '; '.join(reasons)\n"
        "\n"
        "    if _c2_eng_pref == 'llama.cpp' or _c2_gguf_repo or _c2_gguf_file:\n"
        "        g_pick, g_why = _select_gguf()\n"
        "        if g_pick is None:\n"
        "            _c2_fail(f\"Explicit llama.cpp/GGUF selection failed for '{_c2_target_model}' on {detected_tier} (vram={vram_gb:.1f} GiB, host_ram={_c2_ram_cap:.1f} GiB, disk_free={disk_free_gib:.1f} GiB): {g_why}\")\n"
        "        ACTIVE_ENGINE = 'llama.cpp'\n"
        "        SELECTED_MODEL_PRECISION = str(g_pick.get('variant') or 'GGUF')\n"
        "        _g_tot = float(g_pick.get('estimated_total_gib') or g_pick.get('disk_gib') or 0.0)\n"
        "        MEMORY_PLACEMENT = 'hybrid_gpu_cpu_offload' if (_c2_is_q4 or _c2_entry.get('ple_offload') or _g_tot <= 0 or vram_gb <= 0 or _g_tot >= vram_gb) else 'gpu_resident'\n"
        "        ACTIVE_ARTIFACT = {'engine': 'llama.cpp', 'hf_repo_id': str(g_pick.get('hf_repo_id') or ''), 'variant': SELECTED_MODEL_PRECISION, 'precision': SELECTED_MODEL_PRECISION, 'gguf_filename': str(g_pick.get('filename') or ''), 'gguf_pattern': str(g_pick.get('pattern') or ''), 'mmproj_filename': str(g_pick.get('mmproj_filename') or ''), 'disk_gib': float(g_pick.get('disk_gib') or 0.0), 'estimated_total_gib': _g_tot, 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "    elif _c2_eng_pref == 'vllm':\n"
        "        v_pick, v_why = _select_vllm(allow_online=True, explicit_vllm_pin=bool(_c2_req_prec))\n"
        "        if v_pick is None:\n"
        "            _c2_fail(f\"Explicit vLLM selection failed for '{_c2_target_model}' on {detected_tier} (vram={vram_gb:.1f} GiB, host_ram={_c2_ram_cap:.1f} GiB, disk_free={disk_free_gib:.1f} GiB): {v_why}\")\n"
        "        pk, pv = v_pick\n"
        "        ACTIVE_ENGINE = 'vllm'\n"
        "        SELECTED_MODEL_PRECISION = pk\n"
        "        MEMORY_PLACEMENT = 'gpu_with_cpu_ple_offload' if (_c2_entry.get('ple_offload') or _c2_var_ple_ram(pv) > 0) else 'gpu_resident'\n"
        "        ACTIVE_ARTIFACT = {'engine': 'vllm', 'hf_repo_id': str(pv.get('hf_repo_id') or _c2_entry.get('hf_repo_id') or _c2_target_model), 'precision': pk, 'gpu_weights_gib': _c2_var_gpu_w(pv), 'ple_host_ram_gib': _c2_var_ple_ram(pv), 'disk_gib': _c2_var_disk(pv), 'online_quantization': pv.get('online_quantization'), 'online_quantization_config': pv.get('online_quantization_config'), 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "    else:\n"
        "        v_pick, v_why = _select_vllm(allow_online=bool(_c2_req_prec))\n"
        "        if v_pick is not None:\n"
        "            pk, pv = v_pick\n"
        "            ACTIVE_ENGINE = 'vllm'\n"
        "            SELECTED_MODEL_PRECISION = pk\n"
        "            MEMORY_PLACEMENT = 'gpu_with_cpu_ple_offload' if (_c2_entry.get('ple_offload') or _c2_var_ple_ram(pv) > 0) else 'gpu_resident'\n"
        "            ACTIVE_ARTIFACT = {'engine': 'vllm', 'hf_repo_id': str(pv.get('hf_repo_id') or _c2_entry.get('hf_repo_id') or _c2_target_model), 'precision': pk, 'gpu_weights_gib': _c2_var_gpu_w(pv), 'ple_host_ram_gib': _c2_var_ple_ram(pv), 'disk_gib': _c2_var_disk(pv), 'online_quantization': pv.get('online_quantization'), 'online_quantization_config': pv.get('online_quantization_config'), 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "        else:\n"
        "            _req_is_vllm_prec = bool(_c2_req_prec and _c2_req_prec in _variants)\n"
        "            g_pick, g_why = (None, f'explicit vLLM precision {_c2_req_prec} cannot silently swap to GGUF') if _req_is_vllm_prec else _select_gguf()\n"
        "            if g_pick is not None:\n"
        "                ACTIVE_ENGINE = 'llama.cpp'\n"
        "                SELECTED_MODEL_PRECISION = str(g_pick.get('variant') or 'GGUF')\n"
        "                _g_tot = float(g_pick.get('estimated_total_gib') or g_pick.get('disk_gib') or 0.0)\n"
        "                MEMORY_PLACEMENT = 'hybrid_gpu_cpu_offload' if (_c2_is_q4 or _c2_entry.get('ple_offload') or _g_tot <= 0 or vram_gb <= 0 or _g_tot >= vram_gb) else 'gpu_resident'\n"
        "                ACTIVE_ARTIFACT = {'engine': 'llama.cpp', 'hf_repo_id': str(g_pick.get('hf_repo_id') or ''), 'variant': SELECTED_MODEL_PRECISION, 'precision': SELECTED_MODEL_PRECISION, 'gguf_filename': str(g_pick.get('filename') or ''), 'gguf_pattern': str(g_pick.get('pattern') or ''), 'mmproj_filename': str(g_pick.get('mmproj_filename') or ''), 'disk_gib': float(g_pick.get('disk_gib') or 0.0), 'estimated_total_gib': _g_tot, 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "            else:\n"
        "                v_onl, v_onl_why = (None, v_why) if _c2_req_prec else _select_vllm(allow_online=True)\n"
        "                if v_onl is not None:\n"
        "                    pk, pv = v_onl\n"
        "                    ACTIVE_ENGINE = 'vllm'\n"
        "                    SELECTED_MODEL_PRECISION = pk\n"
        "                    MEMORY_PLACEMENT = 'gpu_with_cpu_ple_offload' if (_c2_entry.get('ple_offload') or _c2_var_ple_ram(pv) > 0) else 'gpu_resident'\n"
        "                    ACTIVE_ARTIFACT = {'engine': 'vllm', 'hf_repo_id': str(pv.get('hf_repo_id') or _c2_entry.get('hf_repo_id') or _c2_target_model), 'precision': pk, 'gpu_weights_gib': _c2_var_gpu_w(pv), 'ple_host_ram_gib': _c2_var_ple_ram(pv), 'disk_gib': _c2_var_disk(pv), 'online_quantization': pv.get('online_quantization'), 'online_quantization_config': pv.get('online_quantization_config'), 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "                else:\n"
        "                    _c2_fail(f\"Model '{_c2_target_model}' cannot physically fit on {detected_tier} (vram={vram_gb:.1f} GiB, host_ram={_c2_ram_cap:.1f} GiB, disk_free={disk_free_gib:.1f} GiB). vLLM: {v_why}; llama.cpp: {g_why}.\")\n"
        "\n"
        "os.environ['PLATODOOM_ACTIVE_ENGINE'] = ACTIVE_ENGINE\n"
        "os.environ['PLATODOOM_ACTIVE_ARTIFACT_JSON'] = json.dumps(ACTIVE_ARTIFACT)\n"
        "\n"
        "# On-Demand Single-Engine Provisioning (strictly 0s overhead for unused engines)\n"
        "if 'google.colab' in sys.modules or os.environ.get('COLAB_GPU') or os.environ.get('COLAB_TPU_ADDR'):\n"
        "    try:\n"
        "        _t_eng = time.perf_counter()\n"
        "        _run_chk = globals()['_run_checked']\n"
        "        _pip_inst = globals()['_pip_install']\n"
        "        if ACTIVE_ENGINE == 'vllm' and ACTIVE_ARTIFACT.get('is_qwen4'):\n"
        "            _q4_rt = _c2_cat.get('qwen4_runtime') or {}\n"
        "            _q4_venv = os.environ.get('PLATODOOM_QWEN4_VENV') or _q4_rt.get('venv_dir') or '/opt/vllm-qwen4-venv'\n"
        "            _q4_py = os.path.join(_q4_venv, 'bin', 'python')\n"
        "            _q4_bin = os.path.join(_q4_venv, 'bin', 'vllm')\n"
        "            _q4_sentinel = os.path.join(_q4_venv, '.platodoom_qwen4_ready.json')\n"
        "            _q4_wheel = os.environ.get('PLATODOOM_QWEN4_VLLM_WHEEL') or _q4_rt.get('wheel_spec') or ''\n"
        "            _q4_index = os.environ.get('PLATODOOM_QWEN4_VLLM_INDEX') or _q4_rt.get('wheel_index_url') or 'https://wheels.vllm.ai/nightly'\n"
        "            _q4_pkgs = list(_q4_rt.get('runtime_packages') or ['transformers>=5.25.0,<5.26.0', 'tiktoken', 'ninja', 'pillow', 'hf_transfer', 'fastsafetensors'])\n"
        "            _q4_ok = False\n"
        "            if os.path.isfile(_q4_sentinel) and os.path.isfile(_q4_bin) and os.path.isfile(_q4_py):\n"
        "                try:\n"
        "                    _sd = json.loads(Path(_q4_sentinel).read_text(encoding='utf-8'))\n"
        "                    _q4_ok = bool(_sd.get('wheel_spec') == _q4_wheel and _sd.get('kernels_verified') is True)\n"
        "                except Exception:\n"
        "                    _q4_ok = False\n"
        "            if not _q4_ok:\n"
        "                if not os.path.isfile(_q4_py):\n"
        "                    _run_chk(['uv', 'venv', '--python', '3.12', '--seed', _q4_venv])\n"
        "                _run_chk(['uv', 'pip', 'install', '--python', _q4_py, '--torch-backend=auto', '--index-strategy', 'unsafe-best-match', '--prerelease=allow', '--extra-index-url', _q4_index, _q4_wheel, *_q4_pkgs, 'pip', 'packaging'])\n"
        "                _fi_dl = '\\n'.join(['import importlib.metadata, importlib.util, os, subprocess, sys, torch', 'from packaging.version import Version', 'from vllm.utils.flashinfer import has_flashinfer_jit_cache_wheels', \"if importlib.util.find_spec('flashinfer') is None: sys.exit(0)\", \"env = {**os.environ, 'FLASHINFER_DISABLE_VERSION_CHECK': '1'}\", \"cmd = [sys.executable, '-m', 'flashinfer', 'download-kernels', '--mode', 'minimal'] if has_flashinfer_jit_cache_wheels() else [sys.executable, '-m', 'flashinfer', 'install-cubin-wheel']\", 'sys.exit(subprocess.run(cmd, env=env, check=False).returncode)'])\n"
        "                _run_chk([_q4_py, '-c', _fi_dl])\n"
        "                _gate = _run_chk([_q4_py, '-c', \"import vllm, transformers, tiktoken, vllm.models.qwen4_exp, vllm.parser.qwen4; print(f'QWEN4_VLLM_READY vllm={vllm.__version__} transformers={transformers.__version__}')\"])\n"
        "                Path(_q4_sentinel).write_text(json.dumps({'wheel_spec': _q4_wheel, 'kernels_verified': True, 'verified_out': _gate, 'ts': time.time()}), encoding='utf-8')\n"
        "            os.environ['PLATODOOM_VLLM_BIN'] = _q4_bin\n"
        "            os.environ['PATH'] = os.path.join(_q4_venv, 'bin') + os.pathsep + os.environ.get('PATH', '')\n"
        "            print(f'Provisioned isolated Qwen4 vLLM runtime ({_q4_bin}) in {time.perf_counter() - _t_eng:.1f}s.')\n"
        "        elif ACTIVE_ENGINE == 'vllm':\n"
        "            _std_rt = _c2_cat.get('vllm_standard_runtime') or {}\n"
        "            _v_venv = os.environ.get('PLATODOOM_VLLM_STANDARD_VENV') or _std_rt.get('venv_dir') or '/opt/vllm-venv'\n"
        "            _v_py = os.path.join(_v_venv, 'bin', 'python')\n"
        "            _v_bin = os.path.join(_v_venv, 'bin', 'vllm')\n"
        "            _v_spec = _std_rt.get('vllm_spec') or 'vllm==0.35.0'\n"
        "            _v_pkgs = list(_std_rt.get('runtime_packages') or ['ninja', 'pillow', 'hf_transfer', 'fastsafetensors'])\n"
        "            _v_sentinel = os.path.join(_v_venv, '.platodoom_vllm_ready.json')\n"
        "            _raw_mml = str(os.environ.get('PLATODOOM_MAX_MODEL_LEN') or '').strip()\n"
        "            _need_auto_ctx = not (_raw_mml.isdigit() and int(_raw_mml) > 0)\n"
        "            _v_ok = False\n"
        "            if os.path.isfile(_v_sentinel) and os.path.isfile(_v_bin) and os.path.isfile(_v_py):\n"
        "                try:\n"
        "                    _vsd = json.loads(Path(_v_sentinel).read_text(encoding='utf-8'))\n"
        "                    _spec_match = bool(isinstance(_vsd, dict) and str(_vsd.get('vllm_spec') or '').strip() == str(_v_spec).strip())\n"
        "                    if _spec_match:\n"
        "                        _v_ok = (not _need_auto_ctx) or bool(_vsd.get('supports_max_model_len_auto') is True and str(_vsd.get('max_model_len_auto_token') or '').strip() in ('auto', '-1'))\n"
        "                except Exception:\n"
        "                    _v_ok = False\n"
        "            if not _v_ok:\n"
        "                if not os.path.isfile(_v_py):\n"
        "                    _run_chk(['uv', 'venv', '--python', '3.12', _v_venv])\n"
        "                _run_chk(['uv', 'pip', 'install', '--python', _v_py, '--torch-backend=auto', _v_spec, *_v_pkgs])\n"
        "                _v_auto_ok, _v_auto_tok, _v_probe_err = _c2_probe_vllm_auto_context(_v_bin)\n"
        "                if _need_auto_ctx and not _v_auto_ok:\n"
        "                    _upg_spec = str(os.environ.get('PLATODOOM_VLLM_AUTO_CONTEXT_UPGRADE_SPEC') or _std_rt.get('auto_context_upgrade_spec') or '').strip()\n"
        "                    if _upg_spec:\n"
        "                        _upg_idx = str(os.environ.get('PLATODOOM_VLLM_AUTO_CONTEXT_INDEX_URL') or _std_rt.get('auto_context_index_url') or '').strip()\n"
        "                        _upg_cmd = ['uv', 'pip', 'install', '--python', _v_py, '--torch-backend=auto']\n"
        "                        if _upg_idx:\n"
        "                            _upg_cmd.extend(['--index-strategy', 'unsafe-best-match', '--prerelease=allow', '--extra-index-url', _upg_idx])\n"
        "                        _upg_cmd.append(_upg_spec)\n"
        "                        _run_chk(_upg_cmd)\n"
        "                        _v_auto_ok, _v_auto_tok, _v_probe_err = _c2_probe_vllm_auto_context(_v_bin)\n"
        "                if _need_auto_ctx and not _v_auto_ok:\n"
        "                    Path(_v_sentinel).unlink(missing_ok=True)\n"
        "                    _g_alt = None\n"
        "                    if _c2_eng_pref == 'auto' and not _c2_req_prec and len(_c2_stack_items) < 2 and callable(_c2_select_gguf_fn):\n"
        "                        _g_alt, _g_alt_why = _c2_select_gguf_fn()\n"
        "                    if _g_alt is not None:\n"
        "                        ACTIVE_ENGINE = 'llama.cpp'\n"
        "                        SELECTED_MODEL_PRECISION = str(_g_alt.get('variant') or 'GGUF')\n"
        "                        _g_tot = float(_g_alt.get('estimated_total_gib') or _g_alt.get('disk_gib') or 0.0)\n"
        "                        MEMORY_PLACEMENT = 'hybrid_gpu_cpu_offload' if (_c2_is_q4 or _c2_entry.get('ple_offload') or _g_tot <= 0 or vram_gb <= 0 or _g_tot >= vram_gb) else 'gpu_resident'\n"
        "                        ACTIVE_ARTIFACT = {'engine': 'llama.cpp', 'hf_repo_id': str(_g_alt.get('hf_repo_id') or ''), 'variant': SELECTED_MODEL_PRECISION, 'precision': SELECTED_MODEL_PRECISION, 'gguf_filename': str(_g_alt.get('filename') or ''), 'gguf_pattern': str(_g_alt.get('pattern') or ''), 'mmproj_filename': str(_g_alt.get('mmproj_filename') or ''), 'disk_gib': float(_g_alt.get('disk_gib') or 0.0), 'estimated_total_gib': _g_tot, 'memory_placement': MEMORY_PLACEMENT, 'is_qwen4': _c2_is_q4}\n"
        "                        os.environ['PLATODOOM_ACTIVE_ENGINE'] = ACTIVE_ENGINE\n"
        "                        os.environ['PLATODOOM_ACTIVE_ARTIFACT_JSON'] = json.dumps(ACTIVE_ARTIFACT)\n"
        "                        print(f'Standard vLLM ({_v_spec}) lacks native --max-model-len auto/-1; aligning to CUDA llama.cpp ({SELECTED_MODEL_PRECISION}) in Cell 2 before Cell 3 weight staging.', flush=True)\n"
        "                    else:\n"
        "                        _c2_fail(f\"unsupported_vllm_auto_context: Installed standard vLLM binary '{_v_bin}' ({_v_spec}) does not support native automatic context-length sizing (--max-model-len auto / -1; probe_error={_v_probe_err}); aborting before Cell 3 weight staging.\", error_code='unsupported_vllm_auto_context')\n"
        "                if ACTIVE_ENGINE == 'vllm':\n"
        "                    _run_chk([_v_bin, 'download-kernels'])\n"
        "                    Path(_v_sentinel).write_text(json.dumps({'vllm_spec': _v_spec, 'supports_max_model_len_auto': bool(_v_auto_ok), 'max_model_len_auto_token': _v_auto_tok, 'probed': True, 'ts': time.time()}), encoding='utf-8')\n"
        "            if ACTIVE_ENGINE == 'vllm':\n"
        "                os.environ['PLATODOOM_VLLM_BIN'] = _v_bin\n"
        "                os.environ['PATH'] = os.path.join(_v_venv, 'bin') + os.pathsep + os.environ.get('PATH', '')\n"
        "                print(f'Provisioned isolated standard vLLM runtime ({_v_bin}) in {time.perf_counter() - _t_eng:.1f}s.')\n"
        "        if ACTIVE_ENGINE == 'llama.cpp':\n"
        "            _lc_dir = Path(os.environ.get('PLATODOOM_LLAMA_CPP_DIR') or '/opt/llama-cpp')\n"
        "            _lc_bin = _lc_dir / 'bin' / 'llama-server'\n"
        "            _lc_sentinel = _lc_dir / '.platodoom_llama_cpp_ready.json'\n"
        "            _lc_env = {**os.environ, 'LD_LIBRARY_PATH': f'{_lc_dir}/lib:{_lc_dir}/bin:' + os.environ.get('LD_LIBRARY_PATH', '')}\n"
        "            _lc_ready = False\n"
        "            if _lc_sentinel.is_file() and _lc_bin.is_file() and os.access(str(_lc_bin), os.X_OK):\n"
        "                try:\n"
        "                    _lsd = json.loads(_lc_sentinel.read_text(encoding='utf-8'))\n"
        "                    _lc_ready = bool(isinstance(_lsd, dict) and _lsd.get('cuda_verified') is True)\n"
        "                except Exception:\n"
        "                    _lc_ready = False\n"
        "            if not _lc_ready:\n"
        "                _lc_dir.mkdir(parents=True, exist_ok=True)\n"
        "                (_lc_dir / 'bin').mkdir(parents=True, exist_ok=True)\n"
        "                (_lc_dir / 'lib').mkdir(parents=True, exist_ok=True)\n"
        "                _installed = False\n"
        "                _ver_out = ''\n"
        "                _dev_out = ''\n"
        "                _rel_tag = 'unknown'\n"
        "                _cu_ver = str(getattr(torch.version, 'cuda', None) or '12.4').strip()\n"
        "                _cu_maj = _cu_ver.split('.', 1)[0] if '.' in _cu_ver else '12'\n"
        "                def _extract_lc_arc(_arc_p, _libs_only=False):\n"
        "                    _ext_dir = _lc_dir / '_extract'\n"
        "                    shutil.rmtree(_ext_dir, ignore_errors=True)\n"
        "                    _ext_dir.mkdir(parents=True, exist_ok=True)\n"
        "                    try:\n"
        "                        if str(_arc_p).endswith('.zip'):\n"
        "                            with zipfile.ZipFile(_arc_p) as _zf:\n"
        "                                _zf.extractall(_ext_dir)\n"
        "                        else:\n"
        "                            with tarfile.open(_arc_p) as _tf:\n"
        "                                _tf.extractall(_ext_dir)\n"
        "                        for _so in _ext_dir.rglob('*.so*'):\n"
        "                            if _so.is_file() or _so.is_symlink():\n"
        "                                _dst = _lc_dir / 'lib' / _so.name\n"
        "                                if _dst.exists() or _dst.is_symlink():\n"
        "                                    _dst.unlink()\n"
        "                                shutil.copy2(_so, _dst, follow_symlinks=True)\n"
        "                        if not _libs_only:\n"
        "                            for _cand_bin in _ext_dir.rglob('llama-server'):\n"
        "                                if _cand_bin.is_file():\n"
        "                                    shutil.copy2(_cand_bin, _lc_bin)\n"
        "                                    os.chmod(str(_lc_bin), 0o755)\n"
        "                                    break\n"
        "                    finally:\n"
        "                        shutil.rmtree(_ext_dir, ignore_errors=True)\n"
        "                def _verify_lc_bin():\n"
        "                    _pv = subprocess.run([str(_lc_bin), '--version'], capture_output=True, text=True, env=_lc_env)\n"
        "                    _vo = ((_pv.stdout or '') + '\\n' + (_pv.stderr or '')).strip()\n"
        "                    if _pv.returncode != 0:\n"
        "                        return False, _vo, ''\n"
        "                    _pd = subprocess.run([str(_lc_bin), '--list-devices'], capture_output=True, text=True, env=_lc_env)\n"
        "                    _do = ((_pd.stdout or '') + '\\n' + (_pd.stderr or '')).strip()\n"
        "                    if _pd.returncode != 0 or ('cuda' not in _do.lower() and 'nvidia' not in _do.lower()):\n"
        "                        return False, _vo, _do\n"
        "                    return True, _vo, _do\n"
        "                try:\n"
        "                    _req = urllib.request.Request('https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10', headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'Platodoom-Colab/2.0'})\n"
        "                    with urllib.request.urlopen(_req, timeout=15) as _resp:\n"
        "                        _rels = json.loads(_resp.read().decode('utf-8'))\n"
        "                    for _rel in (_rels if isinstance(_rels, list) else []):\n"
        "                        if not isinstance(_rel, dict) or _rel.get('draft'):\n"
        "                            continue\n"
        "                        _assets = _rel.get('assets') or []\n"
        "                        _cudarts = {str(a.get('name', '')).lower(): str(a.get('browser_download_url') or '') for a in _assets if str(a.get('name', '')).lower().startswith('cudart-') and 'ubuntu' in str(a.get('name', '')).lower() and 'x64' in str(a.get('name', '')).lower()}\n"
        "                        _cuda_bins = [\n"
        "                            a for a in _assets\n"
        "                            if str(a.get('name', '')).lower().startswith('llama-')\n"
        "                            and 'ubuntu' in str(a.get('name', '')).lower()\n"
        "                            and 'x64' in str(a.get('name', '')).lower()\n"
        "                            and ('cuda' in str(a.get('name', '')).lower() or 'cu12' in str(a.get('name', '')).lower() or 'cu13' in str(a.get('name', '')).lower())\n"
        "                            and not any(b in str(a.get('name', '')).lower() for b in ('rocm', 'sycl', 'vulkan', 'openvino', 'arm64', 's390x'))\n"
        "                            and str(a.get('name', '')).lower().endswith(('.tar.gz', '.tgz', '.zip'))\n"
        "                        ]\n"
        "                        if not _cuda_bins:\n"
        "                            continue\n"
        "                        _rel_tag = str(_rel.get('tag_name') or 'prebuilt-cuda')\n"
        "                        _cuda_bins.sort(key=lambda a: (0 if f'cuda-{_cu_ver}' in str(a.get('name', '')).lower() else (1 if f'cuda-{_cu_maj}.' in str(a.get('name', '')).lower() or f'cu{_cu_maj}' in str(a.get('name', '')).lower() else 2), str(a.get('name', '')).lower()))\n"
        "                        for _ba in _cuda_bins:\n"
        "                            _bname = str(_ba.get('name') or '')\n"
        "                            _arch_path = _lc_dir / _bname\n"
        "                            try:\n"
        "                                urllib.request.urlretrieve(_ba['browser_download_url'], str(_arch_path))\n"
        "                                _extract_lc_arc(_arch_path, _libs_only=False)\n"
        "                            finally:\n"
        "                                _arch_path.unlink(missing_ok=True)\n"
        "                            if not _lc_bin.is_file():\n"
        "                                continue\n"
        "                            _ok_lc, _vo_chk, _do_chk = _verify_lc_bin()\n"
        "                            if not _ok_lc:\n"
        "                                _comp_url = _cudarts.get('cudart-' + _bname.lower())\n"
        "                                if _comp_url:\n"
        "                                    _c_path = _lc_dir / ('cudart-' + _bname)\n"
        "                                    try:\n"
        "                                        print(f'Staging companion CUDA runtime libs for {_bname}...', flush=True)\n"
        "                                        urllib.request.urlretrieve(_comp_url, str(_c_path))\n"
        "                                        _extract_lc_arc(_c_path, _libs_only=True)\n"
        "                                    finally:\n"
        "                                        _c_path.unlink(missing_ok=True)\n"
        "                                    _ok_lc, _vo_chk, _do_chk = _verify_lc_bin()\n"
        "                            if _ok_lc:\n"
        "                                _ver_out = _vo_chk\n"
        "                                _dev_out = _do_chk\n"
        "                                _installed = True\n"
        "                                break\n"
        "                        # Stop after evaluating strictly the latest release publishing CUDA tarballs (no runaway 10-release loop)\n"
        "                        break\n"
        "                except Exception as _dl_err:\n"
        "                    print(f'Prebuilt CUDA llama.cpp fetch skipped ({_dl_err}); falling back to minimal CUDA cmake build...', flush=True)\n"
        "                if not _installed:\n"
        "                    _src_dir = _lc_dir / 'src'\n"
        "                    if not _src_dir.is_dir():\n"
        "                        _run_chk(['git', 'clone', '--depth', '1', 'https://github.com/ggml-org/llama.cpp.git', str(_src_dir)])\n"
        "                    _bld_dir = _src_dir / 'build'\n"
        "                    _arch_num = f'{compute_capability[0]}{compute_capability[1]}' if compute_capability[0] >= 7 else '80'\n"
        "                    _run_chk(['cmake', '-S', str(_src_dir), '-B', str(_bld_dir), '-DGGML_CUDA=ON', '-DLLAMA_BUILD_SERVER=ON', '-DLLAMA_BUILD_TESTS=OFF', '-DLLAMA_BUILD_EXAMPLES=OFF', f'-DCMAKE_CUDA_ARCHITECTURES={_arch_num}'])\n"
        "                    _run_chk(['cmake', '--build', str(_bld_dir), '--target', 'llama-server', '-j', '8'])\n"
        "                    for _so in _bld_dir.rglob('*.so*'):\n"
        "                        if _so.is_file():\n"
        "                            shutil.copy2(_so, _lc_dir / 'lib' / _so.name)\n"
        "                    _built = next((p for p in _bld_dir.rglob('llama-server') if p.is_file()), None)\n"
        "                    if _built is None:\n"
        "                        raise RuntimeError('CUDA cmake build completed without producing llama-server binary')\n"
        "                    shutil.copy2(_built, _lc_bin)\n"
        "                    os.chmod(str(_lc_bin), 0o755)\n"
        "                    _ok_lc, _ver_out, _dev_out = _verify_lc_bin()\n"
        "                    _rel_tag = f'source-cuda-sm{_arch_num}'\n"
        "                    if not _ok_lc:\n"
        "                        raise RuntimeError(f'llama-server CUDA verification failed after build (refusing silent CPU-only execution): {_dev_out or _ver_out}')\n"
        "                if 'cuda' not in _dev_out.lower() and 'nvidia' not in _dev_out.lower():\n"
        "                    raise RuntimeError(f'llama-server --list-devices reported no CUDA GPU (refusing silent CPU-only execution): {_dev_out}')\n"
        "                _lc_sentinel.write_text(json.dumps({'server_bin': str(_lc_bin), 'release_tag': _rel_tag, 'cuda_version': _cu_ver, 'version_output': _ver_out[:500], 'devices_output': _dev_out[:500], 'cuda_verified': True, 'ts': time.time()}), encoding='utf-8')\n"
        "            os.environ['PLATODOOM_LLAMA_SERVER_BIN'] = str(_lc_bin)\n"
        "            os.environ['LD_LIBRARY_PATH'] = _lc_env['LD_LIBRARY_PATH']\n"
        "            print(f'Provisioned CUDA llama.cpp runtime ({_lc_bin}) in {time.perf_counter() - _t_eng:.1f}s.')\n"
        "        elif ACTIVE_ENGINE not in ('vllm', 'llama.cpp'):\n"
        "            _tpu_pkgs = list(_c2_cat.get('tpu_safe_serving_packages') or ['accelerate>=0.34.0', 'transformers>=4.49.0', 'diffusers', 'sentencepiece'])\n"
        "            _c_args = []\n"
        "            try:\n"
        "                _tv = importlib.metadata.version('torch')\n"
        "                Path('/tmp/colab_torch_constraint.txt').write_text(f'torch=={_tv}\\n', encoding='utf-8')\n"
        "                _c_args = ['-c', '/tmp/colab_torch_constraint.txt']\n"
        "            except Exception:\n"
        "                pass\n"
        "            _pip_inst(*_c_args, *_tpu_pkgs)\n"
        "    except RuntimeError as _eng_rt:\n"
        "        if str(_eng_rt).startswith('[cell2] '):\n"
        "            raise\n"
        "        _c2_fail(f'Engine provisioning failed ({ACTIVE_ENGINE}): {_eng_rt}')\n"
        "    except Exception as _eng_err:\n"
        "        _c2_fail(f'Engine provisioning failed ({ACTIVE_ENGINE}): {_eng_err}')\n"
        "\n"
        "print(\n"
        "    f'Detected {accelerator_kind}: {gpu_name} '\n"
        "    f'({vram_gb:.2f} GiB {memory_type}, free={free_vram_gb:.2f} GiB, '\n"
        "    f'tier={detected_tier}, sm={_sm_label}, precision={SELECTED_MODEL_PRECISION}, '\n"
        "    f'ram={host_ram_total_gib:.1f}GB, disk={disk_free_gib:.1f}GB, '\n"
        "    f'engine={ACTIVE_ENGINE}, placement={MEMORY_PLACEMENT})'\n"
        ")\n"
    )


def _resolve_local_hf_token() -> str:
    """Resolves HuggingFace token from env vars or saved `.platodoom/config.json` (`0600`)."""
    for env_key in ("PLATODOOM_HF_TOKEN", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        val = str(os.environ.get(env_key) or "").strip()
        if val:
            return val
    try:
        from platodoom.config import resolve_platodoom_config

        cfg = resolve_platodoom_config()
        tok = str((cfg.get("auth") or {}).get("hf_token") or "").strip()
        if tok:
            return tok
    except Exception:
        pass
    return ""


def _resolve_local_ngrok_authtoken() -> str:
    """Resolves NGROK_AUTHTOKEN from env, `.platodoom/config.json`, local ngrok.yml config, or shell rc files."""
    env_tok = str(os.environ.get("NGROK_AUTHTOKEN") or "").strip()
    if env_tok:
        return env_tok
    try:
        from platodoom.config import resolve_platodoom_config

        cfg = resolve_platodoom_config()
        auth_cfg = cfg.get("auth") or {}
        cfg_tok = str(auth_cfg.get("ngrok_authtoken") or "").strip()
        if cfg_tok:
            return cfg_tok
    except Exception:
        pass
    home = Path.home()
    for yml_path in (
        home / "Library" / "Application Support" / "ngrok" / "ngrok.yml",
        home / ".config" / "ngrok" / "ngrok.yml",
        home / ".ngrok2" / "ngrok.yml",
    ):
        if yml_path.is_file():
            try:
                m = re.search(
                    r"^\s*authtoken\s*:\s*['\"]?([^\s'\"]+)['\"]?",
                    yml_path.read_text(encoding="utf-8", errors="ignore"),
                    re.MULTILINE,
                )
                if m and m.group(1).strip():
                    return m.group(1).strip()
            except OSError:
                pass
    for rc_path in (home / ".zshrc", home / ".zprofile", home / ".bash_profile", home / ".bashrc"):
        if rc_path.is_file():
            try:
                m = re.search(
                    r"^\s*(?:export\s+)?NGROK_AUTHTOKEN\s*=\s*['\"]?([^\s'\"#]+)['\"]?",
                    rc_path.read_text(encoding="utf-8", errors="ignore"),
                    re.MULTILINE,
                )
                if m and m.group(1).strip():
                    return m.group(1).strip()
            except OSError:
                pass
    return ""


def _build_headless_drive_notebook_bytes(
    gpu_profile: Optional[Dict[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    notebook_path: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    gpu_override: Optional[str] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
    include_local_secrets: bool = True,
) -> bytes:
    """
    Constructs the per-directory or interactive session runtime notebook payload
    (`serve_sandcastle_vllm_<dir_slug>.ipynb` or `serve_platodoom_<session_slug>.ipynb`)
    purely in memory across all 8 Colab GPU/TPU hardware tiers (NEVER mutating `notebooks/serve_sandcastle_vllm.ipynb` on disk).
    When `include_local_secrets=False`, suppresses all local tokens/ADC and forces deterministic `tunnel_provider='ngrok'`.
    """
    nb_file = Path(notebook_path) if notebook_path else SERVE_NOTEBOOK_PATH
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    effective_model = str(model_alias or UNIFIED_MODEL_ALIAS).strip() or UNIFIED_MODEL_ALIAS
    norm_engine = _normalize_engine_preference(engine_preference)
    eff_gguf_repo = str(gguf_repo_id or "").strip() or None
    eff_gguf_file = str(gguf_file or "").strip() or None
    eff_max_model_len = int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else None
    eff_gdrive_dir = _resolve_gdrive_models_dir() if include_local_secrets else CANONICAL_GDRIVE_MODELS_DIR
    ssot_snap = _get_ssot_catalog_payload(catalog_payload=catalog_payload)
    target_name = (
        f"serve_platodoom_{effective_slug}.ipynb"
        if (session_slug and str(session_slug).strip())
        else f"serve_sandcastle_vllm_{dir_slug}.ipynb"
    )

    resolved_profile = dict(gpu_profile) if isinstance(gpu_profile, dict) else None
    if resolved_profile is None or gpu_override or stack_preset or stack_models or agent_counts is not None or model_allocations is not None:
        try:
            computed_profile = read_gpu_routing_profile(
                repo_dir=project_root,
                gpu_override=gpu_override,
                session_slug=session_slug,
                model_alias=effective_model,
                stack_preset=stack_preset,
                stack_models=list(stack_models) if stack_models else None,
                agent_counts=agent_counts,
                model_allocations=model_allocations,
                engine_preference=norm_engine,
                enable_vision=enable_vision,
            )
        except ValueError:
            if gpu_override and not stack_preset and not stack_models and agent_counts is None and model_allocations is None:
                computed_profile = read_gpu_routing_profile(
                    repo_dir=project_root,
                    num_models=1,
                    peak_stage_models=1,
                    gpu_override=gpu_override,
                    session_slug=session_slug,
                )
            else:
                raise
        if resolved_profile is None:
            resolved_profile = computed_profile
        else:
            resolved_profile.update(computed_profile)

    _base_model_key = effective_model.split("@", 1)[0].strip()
    _cat_model_entry = (ssot_snap.get("models") or {}).get(_base_model_key) or {}
    raw_tier_candidate = str(
        gpu_override
        or (resolved_profile or {}).get("gpu_type")
        or (resolved_profile or {}).get("colab_gpu_type")
        or (_cat_model_entry.get("preferred_gpu") if isinstance(_cat_model_entry, Mapping) else None)
        or "T4"
    ).strip()
    if callable(_normalize_ssot_tier) and raw_tier_candidate and raw_tier_candidate not in ("auto", "None"):
        resolved_gpu_tier = _normalize_ssot_tier(raw_tier_candidate, allow_auto=False)
    else:
        resolved_gpu_tier = raw_tier_candidate if raw_tier_candidate in ("G4", "H100", "A100-80GB", "A100", "v6e-1", "L4", "T4", "v5e-1") else "T4"

    is_tpu_tier = resolved_gpu_tier in ("v6e-1", "v5e-1")
    colab_gpu_type = "A100" if resolved_gpu_tier == "A100-80GB" else resolved_gpu_tier

    # Resolve optional co-resident stack (x = 1..3) and selective n_i > 0 residency when explicitly requested
    resolved_stack_models: Optional[List[Dict[str, Any]]] = None
    resolved_inactive_models: List[Dict[str, Any]] = []
    resolved_agent_counts: Optional[Dict[str, int]] = (
        dict(agent_counts) if isinstance(agent_counts, Mapping) else (resolved_profile or {}).get("agent_counts")
    )
    profile_preset = (resolved_profile or {}).get("stack_preset")
    effective_stack_preset = stack_preset or (
        profile_preset if profile_preset and str(profile_preset).strip().lower() != "solo" else None
    )
    raw_stack_models = stack_models or (resolved_profile or {}).get("stack_models")
    if (model_allocations is not None or agent_counts is not None) and callable(_resolve_ssot_multi_model_agents):
        alloc_input = model_allocations
        if alloc_input is None:
            if raw_stack_models:
                alloc_input = [
                    {**(dict(m) if isinstance(m, Mapping) else {"model": str(m)}), "agent_count": int((agent_counts or {}).get((m.get("alias") if isinstance(m, Mapping) else str(m).split("@", 1)[0]), 1))}
                    for m in raw_stack_models
                ]
            else:
                alloc_input = dict(agent_counts or {})
        alloc_res = _resolve_ssot_multi_model_agents(
            alloc_input,
            gpu_tier=resolved_gpu_tier,
            engine_preference=norm_engine,
            enable_vision=bool(enable_vision is True),
        )
        resolved_stack_models = [dict(m) for m in alloc_res["active_models"]]
        resolved_inactive_models = [dict(m) for m in alloc_res["inactive_models"]]
        resolved_agent_counts = dict(alloc_res["agent_counts"])
        if resolved_stack_models and not model_alias:
            effective_model = str(resolved_stack_models[0]["alias"])
    elif (effective_stack_preset or raw_stack_models) and callable(_resolve_ssot_stack):
        stack_info = _resolve_ssot_stack(
            resolved_gpu_tier,
            stack_preset=str(effective_stack_preset) if effective_stack_preset else None,
            model_alias=effective_model if model_alias else None,
            stack_models=list(raw_stack_models) if raw_stack_models else None,
            engine_preference=norm_engine,
            enable_vision=bool(enable_vision is True),
        )
        resolved_stack_models = [dict(m) for m in stack_info["models"]]
        effective_stack_preset = stack_info.get("stack_preset") or effective_stack_preset
        if resolved_stack_models and not model_alias:
            effective_model = str(resolved_stack_models[0]["alias"])

    tier_spec = (ssot_snap.get("gpu_tier_specs") or {}).get(resolved_gpu_tier, {})
    routed_mem_gb = float((resolved_profile or {}).get("vram_gb") or tier_spec.get("usable_vram_gib") or tier_spec.get("nominal_vram_gb") or 16.0)
    default_tier_seqs = int(tier_spec.get("max_num_seqs") or (4 if is_tpu_tier else 32))
    max_seqs = int((resolved_profile or {}).get("max_num_seqs") or default_tier_seqs)

    nb_obj = json.loads(nb_file.read_text(encoding="utf-8"))
    nb_obj.setdefault("metadata", {})
    colab_meta = dict(nb_obj["metadata"].get("colab") or {})
    colab_meta["name"] = target_name
    colab_meta["dir_slug"] = effective_slug
    colab_meta["model_alias"] = effective_model
    colab_meta["hardware_tier"] = resolved_gpu_tier
    colab_meta["engine_preference"] = norm_engine
    if eff_gguf_repo:
        colab_meta["gguf_repo_id"] = eff_gguf_repo
    if eff_gguf_file:
        colab_meta["gguf_file"] = eff_gguf_file
    if eff_max_model_len is not None:
        colab_meta["max_model_len"] = eff_max_model_len
    if session_slug:
        colab_meta["session_slug"] = effective_slug

    if is_tpu_tier:
        nb_obj["metadata"]["accelerator"] = "TPU"
        colab_meta.pop("gpuType", None)
        colab_meta["tpuType"] = resolved_gpu_tier
        colab_meta["machine_shape"] = "hm"
    else:
        nb_obj["metadata"]["accelerator"] = "GPU"
        colab_meta.pop("tpuType", None)
        colab_meta["gpuType"] = colab_gpu_type
        colab_meta["machine_shape"] = (resolved_profile or {}).get("colab_machine_shape", "hm")

    if resolved_profile:
        colab_meta.update(
            {
                "routed_gpu_label": resolved_profile.get("gpu_label", ""),
                "routed_vram_gb": resolved_profile.get("vram_gb", int(round(routed_mem_gb))),
                "routed_system_ram_gb": resolved_profile.get("system_ram_gb", 25.5),
                "routed_max_num_seqs": max_seqs,
                "routed_qwen_model_count": len(resolved_stack_models) if resolved_stack_models is not None else resolved_profile.get("total_qwen_models", 1),
            }
        )
    else:
        colab_meta["routed_max_num_seqs"] = max_seqs

    if effective_stack_preset:
        colab_meta["stack_preset"] = str(effective_stack_preset)
    if resolved_stack_models:
        colab_meta["stack_models"] = resolved_stack_models
    if resolved_inactive_models:
        colab_meta["inactive_models"] = resolved_inactive_models
    if resolved_agent_counts:
        colab_meta["agent_counts"] = resolved_agent_counts

    nb_obj["metadata"]["colab"] = colab_meta

    # Only forward local GCP Application Default Credentials when explicitly opted in AND GCS storage is requested.
    adc_b64 = ""
    if include_local_secrets:
        _gcs_bucket_active = bool(str(os.environ.get("PLATODOOM_GCS_BUCKET") or "").strip())
        _forward_adc_opt_in = str(os.environ.get("PLATODOOM_FORWARD_GCLOUD_ADC") or "").strip().lower() in ("1", "true", "yes")
        if _forward_adc_opt_in and (_gcs_bucket_active or effective_model == "qwen3.8-27b"):
            adc_path = Path.home() / ".config" / "gcloud" / "application_default_credentials.json"
            if adc_path.is_file():
                try:
                    adc_b64 = base64.b64encode(adc_path.read_bytes()).decode("ascii")
                except Exception:
                    adc_b64 = ""

    if include_local_secrets:
        effective_bearer = str(
            bearer_token
            or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
            or os.environ.get("SANDCASTLE_VLLM_API_KEY")
            or ""
        ).strip()
    else:
        effective_bearer = str(bearer_token or "").strip()

    all_configured_for_env = (list(resolved_stack_models or []) + list(resolved_inactive_models or [])) if resolved_inactive_models else resolved_stack_models
    is_multi_model_stack = bool(
        all_configured_for_env
        and (len(all_configured_for_env) >= 2 or bool(resolved_inactive_models) or bool(effective_stack_preset))
    )
    stack_json_env = json.dumps(all_configured_for_env) if is_multi_model_stack else ""
    agent_counts_json_env = json.dumps(resolved_agent_counts) if (is_multi_model_stack and resolved_agent_counts) else ""

    extra_env_lines = (
        f"_sc_os.environ['PLATODOOM_MODEL'] = {json.dumps(effective_model)}\n"
        f"_sc_os.environ['PLATODOOM_GPU'] = {json.dumps(resolved_gpu_tier)}\n"
        f"_sc_os.environ['PLATODOOM_ENGINE'] = {json.dumps(norm_engine)}\n"
        f"_sc_os.environ['PLATODOOM_EXPECTED_MEMORY_GB'] = {json.dumps(str(routed_mem_gb))}\n"
        f"_sc_os.environ['PLATODOOM_GDRIVE_MODELS_DIR'] = {json.dumps(eff_gdrive_dir)}\n"
        f"_sc_os.environ['HF_HUB_ENABLE_HF_TRANSFER'] = '1'\n"
    )
    if eff_gguf_repo:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_GGUF_REPO'] = {json.dumps(eff_gguf_repo)}\n"
    if eff_gguf_file:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_GGUF_FILE'] = {json.dumps(eff_gguf_file)}\n"
    if eff_max_model_len is not None:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_MAX_MODEL_LEN'] = {json.dumps(str(eff_max_model_len))}\n"
    if enable_vision is not None:
        extra_env_lines += f"_sc_os.environ['SANDCASTLE_VLLM_ENABLE_VISION'] = {'1' if enable_vision else '0'!r}\n"
    if effective_stack_preset:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_STACK'] = {json.dumps(str(effective_stack_preset))}\n"
    if stack_json_env:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_MODEL_STACK'] = {json.dumps(stack_json_env)}\n"
    if agent_counts_json_env:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_AGENT_COUNTS'] = {json.dumps(agent_counts_json_env)}\n"
    if effective_bearer:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_TUNNEL_TOKEN'] = {json.dumps(effective_bearer)}\n"
        extra_env_lines += f"_sc_os.environ['SANDCASTLE_VLLM_API_KEY'] = {json.dumps(effective_bearer)}\n"
    effective_hf_token = _resolve_local_hf_token() if include_local_secrets else ""
    if effective_hf_token:
        extra_env_lines += f"_sc_os.environ['PLATODOOM_HF_TOKEN'] = {json.dumps(effective_hf_token)}\n"
        extra_env_lines += f"_sc_os.environ['HF_TOKEN'] = {json.dumps(effective_hf_token)}\n"
    tunnel_provider = _resolve_tunnel_provider_for_launch(exclude_session_slug=effective_slug) if include_local_secrets else "ngrok"
    extra_env_lines += f"_sc_os.environ['PLATODOOM_TUNNEL_PROVIDER'] = {json.dumps(tunnel_provider)}\n"
    if tunnel_provider == "cloudflared":
        extra_env_lines += "_sc_os.environ['PLATODOOM_FORCE_CLOUDFLARED'] = '1'\n"
    elif include_local_secrets:
        effective_ngrok_token = _resolve_local_ngrok_authtoken()
        if effective_ngrok_token:
            extra_env_lines += f"_sc_os.environ['NGROK_AUTHTOKEN'] = {json.dumps(effective_ngrok_token)}\n"
    if include_local_secrets:
        _gcs_bucket_cfg, _gcs_project_cfg = _resolve_configured_gcs_bucket_and_project(project_root)
        if _gcs_bucket_cfg:
            extra_env_lines += f"_sc_os.environ['PLATODOOM_GCS_BUCKET'] = {json.dumps(_gcs_bucket_cfg)}\n"
            if _gcs_project_cfg:
                extra_env_lines += f"_sc_os.environ['PLATODOOM_GCS_PROJECT'] = {json.dumps(_gcs_project_cfg)}\n"

    env_bootstrap = (
        f"import os as _sc_os\n"
        f"_sc_os.environ['SANDCASTLE_DIR_SLUG'] = {json.dumps(effective_slug)}\n"
        f"_sc_os.environ['SANDCASTLE_HEADLESS_SERVING'] = '1'\n"
        + extra_env_lines
    )
    c6_warmup_marker = "# FS-015 dual-engine readiness verification\n"

    for cell in nb_obj.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        src_list = cell.get("source", [])
        src_text = "".join(src_list) if isinstance(src_list, list) else str(src_list)
        if "# Cell 1:" in src_text:
            cell["source"] = _build_cell1_setup_code(
                effective_slug=effective_slug,
                effective_model=effective_model,
                resolved_gpu_tier=resolved_gpu_tier,
                routed_mem_gb=routed_mem_gb,
                max_seqs=max_seqs,
                effective_stack_preset=str(effective_stack_preset) if effective_stack_preset else None,
                stack_json_env=stack_json_env,
                agent_counts_json_env=agent_counts_json_env,
                effective_bearer=effective_bearer,
                enable_vision=enable_vision,
                engine_preference=norm_engine,
                gguf_repo_id=eff_gguf_repo,
                gguf_file=eff_gguf_file,
                max_model_len=eff_max_model_len,
                gdrive_models_dir=eff_gdrive_dir,
                catalog_payload=ssot_snap,
            )
        elif "# Cell 2:" in src_text:
            cell["source"] = _build_cell2_hardware_code(env_bootstrap=env_bootstrap, expected_tier=resolved_gpu_tier, expected_mem_gb=routed_mem_gb).splitlines(keepends=True)
        elif "# Cell 3:" in src_text:
            cell["source"] = _build_cell3_dual_source_code(effective_slug=effective_slug, adc_b64=adc_b64).splitlines(keepends=True)
        elif "# Cell 4:" in src_text or "_batch_worker" in src_text or "BatchedQwen35ServingEngine" in src_text:
            cell["source"] = _build_cell4_unified_server_code(env_bootstrap=env_bootstrap).splitlines(keepends=True)
        elif "SANDCASTLE_COLAB_ENDPOINT_JSON" in src_text or "# Cell 5:" in src_text:
            cell["source"] = _build_cell5_tunnel_code(env_bootstrap=env_bootstrap).splitlines(keepends=True)
        elif "# Cell 6:" in src_text:
            cell["source"] = _build_cell6_verification_code(env_bootstrap=env_bootstrap, c6_warmup_marker=c6_warmup_marker).splitlines(keepends=True)

    return (json.dumps(nb_obj, indent=2) + "\n").encode("utf-8")


def render_checked_in_serve_notebook_bytes(
    notebook_path: Optional[Path | str] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> bytes:
    """Deterministically synthesizes the secret-free canonical `notebooks/serve_sandcastle_vllm.ipynb` artifact
    from live Cell 1..6 generators (`curation/colab_server.py` + `scripts/provision_colab_serving.py` + SSOT catalog).
    """
    return _build_headless_drive_notebook_bytes(
        repo_dir=REPO_ROOT,
        notebook_path=notebook_path,
        session_slug="default",
        model_alias="qwen3.8-27b",
        gpu_override="A100",
        enable_vision=False,
        bearer_token="",
        engine_preference="auto",
        catalog_payload=catalog_payload,
        include_local_secrets=False,
    )


def sync_serve_notebook_to_google_drive(
    gpu_profile: Optional[Dict[str, Any] | Path | str] = None,
    repo_dir: Optional[Path | str] = None,
    gpu_tier: Optional[str] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    gpu_override: Optional[str] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    enable_vision: Optional[bool] = None,
    raise_on_error: bool = False,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    timeout_budget_sec: Optional[float] = None,
    prebuilt_notebook_bytes: Optional[bytes] = None,
) -> Optional[str]:
    """Uploads or updates `serve_sandcastle_vllm_<dir_slug>.ipynb` or `serve_platodoom_<session_slug>.ipynb` on Google Drive."""
    global LAST_DRIVE_SYNC_ERROR
    deadline: Optional[float] = (
        time.monotonic() + max(0.5, float(timeout_budget_sec))
        if timeout_budget_sec is not None
        else None
    )

    def _remaining_timeout(default_sec: float) -> float:
        if deadline is None:
            return default_sec
        rem = deadline - time.monotonic()
        if rem <= 0.05:
            raise TimeoutError(
                f"Google Drive sync exceeded bounded budget ({float(timeout_budget_sec):.1f}s)"
            )
        return min(default_sec, rem)

    notebook_path = SERVE_NOTEBOOK_PATH
    resolved_profile: Optional[Dict[str, Any]] = None
    effective_gpu = str(gpu_override or gpu_tier or "").strip() or None

    if isinstance(gpu_profile, (Path, str)):
        cand_path = Path(gpu_profile)
        if cand_path.suffix == ".ipynb" or cand_path.is_file():
            notebook_path = cand_path
        elif repo_dir is None:
            repo_dir = cand_path
    elif isinstance(gpu_profile, dict):
        resolved_profile = dict(gpu_profile)

    project_root = resolve_project_root(repo_dir)
    if resolved_profile is None and not (model_alias or stack_preset or stack_models or agent_counts is not None or model_allocations is not None):
        ep_json = project_root / ".sandcastle" / "colab_qwen_endpoint.json"
        if ep_json.is_file():
            try:
                ep_data = json.loads(ep_json.read_text(encoding="utf-8"))
                if isinstance(ep_data, Mapping):
                    if not model_alias and ep_data.get("model"):
                        model_alias = str(ep_data["model"]).strip()
                    if not effective_gpu and ep_data.get("colab_gpu_type"):
                        effective_gpu = str(ep_data["colab_gpu_type"]).strip()
            except Exception:
                pass
    if resolved_profile is None and (effective_gpu or session_slug or model_alias or stack_preset or stack_models or agent_counts is not None or model_allocations is not None):
        resolved_profile = read_gpu_routing_profile(
            repo_dir=project_root,
            gpu_override=effective_gpu,
            session_slug=session_slug,
            model_alias=model_alias,
            stack_preset=stack_preset,
            stack_models=list(stack_models) if stack_models else None,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
        )
    elif effective_gpu and resolved_profile is not None:
        resolved_profile["gpu_type"] = effective_gpu
        resolved_profile["colab_gpu_type"] = "A100" if effective_gpu == "A100-80GB" else effective_gpu
        resolved_profile["override_mode"] = effective_gpu

    if prebuilt_notebook_bytes is None and not notebook_path.is_file():
        LAST_DRIVE_SYNC_ERROR = f"FileNotFoundError: Colab serving notebook template missing at {notebook_path}"
        if raise_on_error:
            raise FileNotFoundError(LAST_DRIVE_SYNC_ERROR)
        return None

    try:
        tok_timeout = _remaining_timeout(10.0)
    except TimeoutError as exc:
        LAST_DRIVE_SYNC_ERROR = str(exc)
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_SYNC_ERROR) from exc
        return None

    access_token = (
        _get_valid_drive_access_token(raise_on_error=True, timeout_sec=tok_timeout)
        if raise_on_error
        else _get_valid_drive_access_token(timeout_sec=tok_timeout)
    )
    if not access_token:
        LAST_DRIVE_SYNC_ERROR = LAST_DRIVE_AUTH_ERROR or f"PermissionError: Unable to obtain valid Google Drive OAuth token from {MCP_COLAB_TOKEN_PATH}"
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_SYNC_ERROR)
        return None

    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    target_name = (
        f"serve_platodoom_{effective_slug}.ipynb"
        if (session_slug and str(session_slug).strip())
        else f"serve_sandcastle_vllm_{dir_slug}.ipynb"
    )
    headers = {"Authorization": f"Bearer {access_token}"}
    if prebuilt_notebook_bytes is not None:
        nb_bytes = bytes(prebuilt_notebook_bytes)
    else:
        nb_bytes = _build_headless_drive_notebook_bytes(
            gpu_profile=resolved_profile,
            repo_dir=project_root,
            notebook_path=notebook_path,
            session_slug=session_slug,
            model_alias=model_alias,
            bearer_token=bearer_token,
            gpu_override=effective_gpu,
            stack_preset=stack_preset,
            stack_models=stack_models,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
            enable_vision=enable_vision,
            engine_preference=engine_preference,
            gguf_repo_id=gguf_repo_id,
            gguf_file=gguf_file,
            max_model_len=max_model_len,
        )

    try:
        q = urllib.parse.quote(f"name = '{target_name}' and trashed = false")
        search_url = f"{_GOOGLE_DRIVE_FILES_URL}?q={q}&fields=files(id,name)&pageSize=5"
        req = urllib.request.Request(search_url, headers=headers, method="GET")
        existing_id: Optional[str] = None
        with urllib.request.urlopen(req, timeout=_remaining_timeout(10.0)) as resp:
            files = json.loads(resp.read().decode("utf-8")).get("files", [])
            if files:
                existing_id = str(files[0]["id"])

        if existing_id:
            upload_url = f"{_GOOGLE_DRIVE_UPLOAD_BASE_URL}/{existing_id}?uploadType=media"
            up_req = urllib.request.Request(
                upload_url,
                data=nb_bytes,
                headers={**headers, "Content-Type": "application/ipynb+json"},
                method="PATCH",
            )
            with urllib.request.urlopen(up_req, timeout=_remaining_timeout(20.0)) as resp:
                _ = resp.read()
            LAST_DRIVE_SYNC_ERROR = None
            return f"https://colab.research.google.com/drive/{existing_id}"
        else:
            boundary = "===sandcastle_colab_nb_boundary==="
            meta_part = json.dumps(
                {
                    "name": target_name,
                    "mimeType": "application/vnd.google.colaboratory",
                }
            ).encode("utf-8")
            body = (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8")
                + meta_part
                + f"\r\n--{boundary}\r\nContent-Type: application/ipynb+json\r\n\r\n".encode("utf-8")
                + nb_bytes
                + f"\r\n--{boundary}--\r\n".encode("utf-8")
            )
            create_url = f"{_GOOGLE_DRIVE_UPLOAD_BASE_URL}?uploadType=multipart&fields=id"
            cr_req = urllib.request.Request(
                create_url,
                data=body,
                headers={
                    **headers,
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
                method="POST",
            )
            with urllib.request.urlopen(cr_req, timeout=_remaining_timeout(20.0)) as resp:
                created = json.loads(resp.read().decode("utf-8"))
                file_id = str(created["id"])
                LAST_DRIVE_SYNC_ERROR = None
                return f"https://colab.research.google.com/drive/{file_id}"
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = str(http_err)
        LAST_DRIVE_SYNC_ERROR = f"HTTPError {http_err.code} syncing '{target_name}' to Google Drive: {err_body[:300]}"
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_SYNC_ERROR) from http_err
        return None
    except Exception as exc:
        LAST_DRIVE_SYNC_ERROR = f"{type(exc).__name__} syncing '{target_name}' to Google Drive: {exc}"
        if raise_on_error:
            raise RuntimeError(LAST_DRIVE_SYNC_ERROR) from exc
        return None


_COLAB_AUTH_SQLITE_DBS: Tuple[str, ...] = (
    "Cookies",
    "Device Bound Sessions",
    "Trust Tokens",
)
_COLAB_AUTH_DEFAULT_AUX_FILES: Tuple[str, ...] = (
    "Preferences",
    "Secure Preferences",
    "Network Persistent State",
)
_SQLITE_HEADER_MAGIC: bytes = b"SQLite format 3\x00"
_SQLITE_SIDECAR_SUFFIXES: Tuple[str, ...] = ("-journal", "-wal", "-shm")
_GOOGLE_ROTATING_AUTH_COOKIE_NAMES: FrozenSet[str] = frozenset(
    {
        "__Secure-1PSIDTS",
        "__Secure-3PSIDTS",
        "__Secure-1PSIDRTS",
        "__Secure-3PSIDRTS",
        "SIDCC",
        "__Secure-1PSIDCC",
        "__Secure-3PSIDCC",
    }
)
_GOOGLE_PSIDTS_COOKIE_NAMES: FrozenSet[str] = frozenset(
    {
        "__Secure-1PSIDTS",
        "__Secure-3PSIDTS",
        "__Secure-1PSIDRTS",
        "__Secure-3PSIDRTS",
    }
)


@contextmanager
def _colab_auth_profile_lock(profiles_root: Path, *, exclusive: bool = False):
    """Advisory lock coordinating concurrent reads/write-backs on `colab_auth_mock`."""
    profiles_root.mkdir(parents=True, exist_ok=True)
    lock_path = profiles_root / ".colab_auth_mock.lock"
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            os.chmod(str(lock_path), 0o600)
        except OSError:
            pass
        fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass


def _is_sqlite_file(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return fh.read(16) == _SQLITE_HEADER_MAGIC
    except OSError:
        return False


def _remove_sqlite_sidecars(db_path: Path) -> None:
    for suffix in _SQLITE_SIDECAR_SUFFIXES:
        sidecar = db_path.parent / f"{db_path.name}{suffix}"
        if sidecar.exists() or sidecar.is_symlink():
            try:
                sidecar.unlink()
            except OSError:
                pass


def _copy_sqlite_db_atomically(src: Path, dst: Path) -> None:
    """
    Copies a SQLite database into `dst` atomically via SQLite's online backup API,
    consolidating any active WAL/journal frames and eliminating stale sidecars.
    Falls back to atomic file copy ONLY for non-SQLite placeholder files in unit tests.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.", suffix=".tmp", dir=str(dst.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        if _is_sqlite_file(src):
            src_con: Optional[sqlite3.Connection] = None
            dst_con: Optional[sqlite3.Connection] = None
            try:
                try:
                    src_con = sqlite3.connect(str(src), timeout=5.0)
                except sqlite3.OperationalError:
                    src_con = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=5.0)
                dst_con = sqlite3.connect(str(tmp_path), timeout=5.0)
                src_con.backup(dst_con)
                dst_con.commit()
            finally:
                if dst_con is not None:
                    dst_con.close()
                if src_con is not None:
                    src_con.close()
        else:
            shutil.copy2(src, tmp_path)
        try:
            os.chmod(str(tmp_path), 0o600)
        except OSError:
            pass
        _remove_sqlite_sidecars(dst)
        os.replace(str(tmp_path), str(dst))
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _copy_file_atomically(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.", suffix=".tmp", dir=str(dst.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        shutil.copy2(src, tmp_path)
        try:
            os.chmod(str(tmp_path), 0o600)
        except OSError:
            pass
        os.replace(str(tmp_path), str(dst))
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _is_chromium_profile_singleton_alive(profile_dir: Path) -> bool:
    """Returns True when Chrome/Brave's SingletonLock points to a currently live local PID."""
    lock_link = profile_dir / "SingletonLock"
    if not lock_link.is_symlink():
        return False
    try:
        target = os.readlink(str(lock_link))
    except OSError:
        return False
    parts = target.rsplit("-", 1)
    if len(parts) != 2 or not parts[1].isdigit():
        return False
    try:
        return bool(_leases_is_pid_alive(int(parts[1])))
    except Exception:
        return False


def _inspect_google_cookie_state(cookies_db: Path) -> Optional[Dict[str, Any]]:
    """Reads Google auth cookie freshness metadata (timestamps/names only, never values)."""
    if not cookies_db.is_file() or not _is_sqlite_file(cookies_db):
        return None
    con: Optional[sqlite3.Connection] = None
    try:
        try:
            con = sqlite3.connect(str(cookies_db), timeout=5.0)
        except sqlite3.OperationalError:
            con = sqlite3.connect(f"file:{cookies_db}?mode=ro", uri=True, timeout=5.0)
        rows = con.execute(
            "SELECT host_key, name, last_update_utc FROM cookies WHERE host_key LIKE '%google.com'"
        ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        if con is not None:
            con.close()

    has_sid = False
    has_psid = False
    psidts_names: set[str] = set()
    psidts_max_update_utc = 0
    rotating_max_update_utc = 0
    for host_key, name, last_update_utc in rows:
        host = str(host_key or "").lower()
        cname = str(name or "")
        lu = int(last_update_utc or 0)
        if host.endswith("google.com"):
            if cname == "SID":
                has_sid = True
            elif cname in ("__Secure-1PSID", "__Secure-3PSID"):
                has_psid = True
            if cname in _GOOGLE_PSIDTS_COOKIE_NAMES:
                psidts_names.add(cname)
                if lu > psidts_max_update_utc:
                    psidts_max_update_utc = lu
            if cname in _GOOGLE_ROTATING_AUTH_COOKIE_NAMES:
                if lu > rotating_max_update_utc:
                    rotating_max_update_utc = lu

    return {
        "has_sid": has_sid,
        "has_psid": has_psid,
        "psidts_names": psidts_names,
        "psidts_max_update_utc": psidts_max_update_utc,
        "rotating_max_update_utc": rotating_max_update_utc,
    }


def _inspect_dbsc_state(dbsc_db: Path) -> Optional[Dict[str, Any]]:
    """Reads Google Device Bound Sessions table presence/row count (never raw key blobs)."""
    if not dbsc_db.is_file() or not _is_sqlite_file(dbsc_db):
        return None
    con: Optional[sqlite3.Connection] = None
    try:
        try:
            con = sqlite3.connect(str(dbsc_db), timeout=5.0)
        except sqlite3.OperationalError:
            con = sqlite3.connect(f"file:{dbsc_db}?mode=ro", uri=True, timeout=5.0)
        rows = con.execute("SELECT key, length(proto) FROM dbsc_session_tbl").fetchall()
    except sqlite3.Error:
        return None
    finally:
        if con is not None:
            con.close()

    valid_keys = {str(k) for k, blob_len in rows if k and int(blob_len or 0) > 0}
    has_google = any("google.com" in k.lower() for k in valid_keys)
    return {
        "row_count": len(valid_keys),
        "keys": valid_keys,
        "has_google": has_google,
    }


def _persist_headless_browser_auth_state(
    headless_profile_dir: Path | str,
    *,
    profiles_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Safely writes rotated Google auth cookies and Device Bound Sessions state from an
    authenticated `headless_<slug>` profile back into canonical `colab_auth_mock`.

    Invariants:
      - Never overwrites `colab_auth_mock` with unauthenticated/logged-out cookies.
      - Never regresses fresher rotating Google cookies (`__Secure-*PSIDTS`/`SIDCC`) backward.
      - Never downgrades or wipes non-empty `Device Bound Sessions` rows.
      - Coordinates concurrent headless sessions with an exclusive advisory lock and atomic rename.
    """
    headless_dir = Path(headless_profile_dir).resolve()
    cand_default = headless_dir / "Default"
    cand_cookies_path = cand_default / "Cookies"
    if not cand_cookies_path.is_file():
        return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "no_headless_cookies"}

    eff_profiles_root = (
        Path(profiles_root).resolve()
        if profiles_root is not None
        else (Path.home() / ".mcp-colab" / "chrome_profiles").resolve()
    )
    auth_dir = (eff_profiles_root / "colab_auth_mock").resolve()
    if headless_dir == auth_dir:
        return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "same_profile"}
    auth_default = auth_dir / "Default"
    canon_cookies_path = auth_default / "Cookies"
    if not canon_cookies_path.is_file():
        return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "no_canonical_profile"}
    if _is_chromium_profile_singleton_alive(auth_dir):
        return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "canonical_profile_busy"}

    with _colab_auth_profile_lock(eff_profiles_root, exclusive=True):
        if _is_chromium_profile_singleton_alive(auth_dir):
            return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "canonical_profile_busy"}

        cand_cookies = _inspect_google_cookie_state(cand_cookies_path)
        if not cand_cookies or not (cand_cookies["has_sid"] and cand_cookies["has_psid"]):
            return {"updated": False, "cookies_updated": False, "dbsc_updated": False, "reason": "candidate_unauthenticated"}

        canon_cookies = _inspect_google_cookie_state(canon_cookies_path)
        should_update_cookies = False
        if canon_cookies is None or not (canon_cookies["has_sid"] and canon_cookies["has_psid"]):
            should_update_cookies = True
        else:
            cand_psidts_ts = int(cand_cookies["psidts_max_update_utc"])
            canon_psidts_ts = int(canon_cookies["psidts_max_update_utc"])
            cand_rot_ts = int(cand_cookies["rotating_max_update_utc"])
            canon_rot_ts = int(canon_cookies["rotating_max_update_utc"])
            if cand_psidts_ts > canon_psidts_ts:
                should_update_cookies = True
            elif (
                len(cand_cookies["psidts_names"]) > len(canon_cookies["psidts_names"])
                and cand_psidts_ts >= canon_psidts_ts
            ):
                should_update_cookies = True
            elif cand_rot_ts > canon_rot_ts and cand_psidts_ts >= canon_psidts_ts:
                should_update_cookies = True

        cookies_updated = False
        if should_update_cookies:
            _copy_sqlite_db_atomically(cand_cookies_path, canon_cookies_path)
            cookies_updated = True
            cand_trust = cand_default / "Trust Tokens"
            if cand_trust.is_file() and _is_sqlite_file(cand_trust):
                try:
                    _copy_sqlite_db_atomically(cand_trust, auth_default / "Trust Tokens")
                except sqlite3.Error:
                    pass

        cand_dbsc_path = cand_default / "Device Bound Sessions"
        canon_dbsc_path = auth_default / "Device Bound Sessions"
        cand_dbsc = _inspect_dbsc_state(cand_dbsc_path)
        canon_dbsc = _inspect_dbsc_state(canon_dbsc_path)
        dbsc_updated = False
        if cand_dbsc is not None and cand_dbsc["row_count"] > 0:
            canon_rows = int(canon_dbsc["row_count"]) if canon_dbsc is not None else 0
            canon_has_google = bool(canon_dbsc["has_google"]) if canon_dbsc is not None else False
            preserves_google = (not canon_has_google) or bool(cand_dbsc["has_google"])
            if preserves_google and cand_dbsc["row_count"] >= canon_rows:
                cand_newer = (
                    canon_dbsc is None
                    or canon_rows == 0
                    or cookies_updated
                    or (
                        canon_dbsc_path.is_file()
                        and cand_dbsc_path.stat().st_mtime > canon_dbsc_path.stat().st_mtime
                    )
                )
                if cand_newer:
                    _copy_sqlite_db_atomically(cand_dbsc_path, canon_dbsc_path)
                    dbsc_updated = True

        return {
            "updated": bool(cookies_updated or dbsc_updated),
            "cookies_updated": cookies_updated,
            "dbsc_updated": dbsc_updated,
            "reason": "synced" if (cookies_updated or dbsc_updated) else "already_fresh",
        }


def _sync_headless_browser_profile(
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
) -> Path:
    """
    Prepares an isolated `~/.mcp-colab/chrome_profiles/headless_<slug>` directory (FR-2.1.2, FR-3.2, FR-3.3).
    Copies Google cookies, Device Bound Sessions (DBSC), Trust Tokens, and browser state
    atomically from `colab_auth_mock` so headless Chrome/Brave can rotate bound Google cookies
    without redirecting to `accounts.google.com`.
    Never touches `headless_default` and never runs a global `pkill` across directories.
    """
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    mcp_root = Path.home() / ".mcp-colab"
    profiles_root = mcp_root / "chrome_profiles"
    try:
        _sweep_stale_headless_profiles(profiles_root, exclude_slug=effective_slug)
    except Exception:
        pass
    headless_profile_dir = profiles_root / f"headless_{effective_slug}"
    default_subdir = headless_profile_dir / "Default"
    default_subdir.mkdir(parents=True, exist_ok=True)
    for priv_dir in (mcp_root, profiles_root, headless_profile_dir, default_subdir):
        try:
            os.chmod(str(priv_dir), 0o700)
        except OSError:
            pass

    for lock_name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        lock_file = headless_profile_dir / lock_name
        if lock_file.exists() or lock_file.is_symlink():
            try:
                lock_file.unlink()
            except Exception:
                pass

    # Strictly use the dedicated `platodoom auth` browser profile; NEVER copy the user's personal Chrome/Brave cookies.
    colab_auth_mock = profiles_root / "colab_auth_mock"
    if (colab_auth_mock / "Default" / "Cookies").is_file():
        with _colab_auth_profile_lock(profiles_root, exclusive=False):
            src_ls = colab_auth_mock / "Local State"
            if src_ls.is_file():
                _copy_file_atomically(src_ls, headless_profile_dir / "Local State")

            for db_name in _COLAB_AUTH_SQLITE_DBS:
                fsrc = colab_auth_mock / "Default" / db_name
                if fsrc.is_file():
                    _copy_sqlite_db_atomically(fsrc, default_subdir / db_name)

            for fname in _COLAB_AUTH_DEFAULT_AUX_FILES:
                fsrc = colab_auth_mock / "Default" / fname
                if fsrc.is_file():
                    _copy_file_atomically(fsrc, default_subdir / fname)

    return headless_profile_dir


def _has_colab_auth_mock_profile() -> bool:
    mock_cookies = Path.home() / ".mcp-colab" / "chrome_profiles" / "colab_auth_mock" / "Default" / "Cookies"
    return mock_cookies.is_file()


def interactive_colab_login(timeout_sec: float = 180.0) -> Dict[str, Any]:
    """
    Opens a visible browser window using --use-mock-keychain so the user can sign
    into Google Colab once into ~/.mcp-colab/chrome_profiles/colab_auth_mock,
    bypassing macOS Keychain ACL blocks in headless Chrome/Brave sessions.
    """
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService

    mcp_root = Path.home() / ".mcp-colab"
    profiles_root = mcp_root / "chrome_profiles"
    auth_dir = profiles_root / "colab_auth_mock"
    (auth_dir / "Default").mkdir(parents=True, exist_ok=True)
    for priv_dir in (mcp_root, profiles_root, auth_dir, auth_dir / "Default"):
        try:
            os.chmod(str(priv_dir), 0o700)
        except OSError:
            pass
    for lock_name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        lock_file = auth_dir / lock_name
        if lock_file.exists() or lock_file.is_symlink():
            try:
                lock_file.unlink()
            except Exception:
                pass

    options = webdriver.ChromeOptions()
    detected_browser = _detect_chromium_browser_binary()
    if detected_browser:
        options.binary_location = detected_browser

    options.add_argument("--use-mock-keychain")
    options.add_argument("--password-store=basic")
    options.add_argument(f"--user-data-dir={auth_dir}")
    options.add_argument("--profile-directory=Default")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])

    cd_bin = _resolve_chromedriver_executable()
    driver = webdriver.Chrome(
        service=ChromeService(cd_bin) if cd_bin else ChromeService(),
        options=options,
    )
    try:
        driver.get("https://accounts.google.com/ServiceLogin?continue=https://colab.research.google.com/")
        deadline = time.time() + max(30.0, float(timeout_sec))
        while time.time() < deadline:
            try:
                _ = driver.window_handles
                cur_url = str(driver.current_url or "")
                cookies = driver.execute_cdp_cmd("Network.getAllCookies", {}).get("cookies", [])
                has_sid = any(
                    "google.com" in str(c.get("domain", "")) and c.get("name") == "SID" and c.get("value")
                    for c in cookies
                )
                if has_sid and "colab.research.google.com" in cur_url and "accounts.google.com" not in cur_url:
                    time.sleep(2.0)
                    return {"ok": True, "profile": str(auth_dir), "message": "Google Colab session saved to colab_auth_mock."}
            except Exception as exc:
                msg = str(exc).lower()
                if "no such window" in msg or "invalid session" in msg or "disconnected" in msg:
                    return {"ok": False, "error": f"Browser window closed before sign-in completed: {exc}"}
            time.sleep(1.5)
        return {"ok": False, "error": "Timed out waiting for Google Colab sign-in."}
    finally:
        try:
            driver.quit()
        except Exception:
            pass


def _serialize_models_agents_cli_arg(
    model_allocations: Optional[Any] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    stack_models: Optional[List[Any]] = None,
) -> Optional[str]:
    if isinstance(model_allocations, str) and model_allocations.strip():
        return model_allocations.strip()
    if isinstance(model_allocations, (dict, list)) and model_allocations:
        return json.dumps(model_allocations)
    if isinstance(agent_counts, Mapping) and agent_counts:
        return json.dumps({str(k): int(v) for k, v in agent_counts.items()})
    if isinstance(stack_models, list) and len(stack_models) >= 2:
        return json.dumps(stack_models)
    return None


def _parse_models_agents_cli_arg(raw: Optional[str]) -> Optional[Any]:
    cleaned = str(raw or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("{") or cleaned.startswith("["):
        return json.loads(cleaned)
    return cleaned


def spawn_directory_keepalive_daemon(
    repo_dir: Optional[Path | str] = None,
    gpu_profile: Optional[Dict[str, Any]] = None,
    idle_ttl_sec: float = 3600.0,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    gpu_override: Optional[str] = None,
    max_parallel_agents: Optional[int] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    gpu_lock_session_id: Optional[str] = None,
) -> int:
    """Spawns the persistent per-directory or interactive-session Keep-Alive Daemon in a detached session and returns its PID."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug

    # Mandatory 4-Plane 1-GPU Exclusivity Lock BEFORE spawning detached daemon (atomic Parent->Daemon PID transfer)
    gpu_lock_res = _acquire_vllm_gpu_lock(
        launch_mode="autorun",
        effective_slug=effective_slug,
        model_alias=model_alias,
        repo_dir=project_root,
        gcs=gcs,
        env=env,
        adopt_session_id=gpu_lock_session_id,
        health_probe_fn=health_probe_fn,
    )
    gpu_lock_sid = str(gpu_lock_res["session_id"])
    effective_gpu = str(
        gpu_override
        or (gpu_profile or {}).get("override_mode")
        or (gpu_profile or {}).get("colab_gpu_type")
        or (gpu_profile or {}).get("gpu_type")
        or ""
    ).strip()
    if effective_gpu in ("auto", "None"):
        effective_gpu = ""

    norm_engine = _normalize_engine_preference(engine_preference) if engine_preference else None
    py_bin = _find_selenium_python_executable()
    cmd = [
        py_bin,
        str(Path(__file__).resolve()),
        "--keepalive-daemon",
        f"--repo-dir={project_root}",
        f"--idle-ttl-sec={float(idle_ttl_sec)}",
    ]
    if session_slug:
        cmd.append(f"--session-slug={effective_slug}")
    if model_alias:
        cmd.append(f"--model-alias={model_alias}")
    if norm_engine and norm_engine != "auto":
        cmd.append(f"--engine={norm_engine}")
    if gguf_repo_id:
        cmd.append(f"--gguf-repo={str(gguf_repo_id).strip()}")
    if gguf_file:
        cmd.append(f"--gguf-file={str(gguf_file).strip()}")
    if max_model_len is not None and int(max_model_len) > 0:
        cmd.append(f"--max-model-len={int(max_model_len)}")
    eff_stack_preset = stack_preset or (gpu_profile or {}).get("stack_preset")
    if eff_stack_preset and str(eff_stack_preset).strip().lower() != "solo":
        cmd.append(f"--stack-preset={eff_stack_preset}")
    serialized_alloc = _serialize_models_agents_cli_arg(
        model_allocations=model_allocations,
        agent_counts=agent_counts or (gpu_profile or {}).get("agent_counts"),
        stack_models=stack_models or (gpu_profile or {}).get("stack_models"),
    )
    if serialized_alloc:
        cmd.append(f"--models-agents={serialized_alloc}")
    if gpu_profile:
        cmd.append(f"--num-models={gpu_profile.get('total_qwen_models', 1)}")
        cmd.append(f"--peak-stage-models={gpu_profile.get('peak_stage_qwen_models', 1)}")
    if effective_gpu:
        cmd.append(f"--gpu-override={effective_gpu}")
    if enable_vision is True:
        cmd.append("--vision")
    elif enable_vision is False:
        cmd.append("--no-vision")

    gpu_label = (gpu_profile or {}).get("gpu_label", f"NVIDIA {effective_gpu}" if effective_gpu else "NVIDIA GPU")
    lock_meta = resolve_directory_lock_paths(project_root, session_slug=session_slug)
    log_path = Path(lock_meta["log_path"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    effective_bearer = str(
        bearer_token
        or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or ""
    ).strip() or None
    daemon_env = dict(os.environ)
    if enable_vision is not None:
        daemon_env["SANDCASTLE_VLLM_ENABLE_VISION"] = "1" if enable_vision else "0"
    if norm_engine:
        daemon_env["PLATODOOM_ENGINE"] = norm_engine
    if gguf_repo_id:
        daemon_env["PLATODOOM_GGUF_REPO"] = str(gguf_repo_id).strip()
    if gguf_file:
        daemon_env["PLATODOOM_GGUF_FILE"] = str(gguf_file).strip()
    if max_model_len is not None and int(max_model_len) > 0:
        daemon_env["PLATODOOM_MAX_MODEL_LEN"] = str(int(max_model_len))
    if effective_bearer:
        daemon_env["PLATODOOM_TUNNEL_TOKEN"] = effective_bearer
        daemon_env["SANDCASTLE_VLLM_API_KEY"] = effective_bearer
    if max_parallel_agents is not None:
        daemon_env["SANDCASTLE_MAX_PARALLEL_AGENTS"] = str(int(max_parallel_agents))
    daemon_env["PLATODOOM_GPU_LOCK_SESSION_ID"] = gpu_lock_sid
    try:
        with log_path.open("a", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(
                cmd,
                cwd=str(REPO_ROOT),
                env=daemon_env,
                stdout=log_fh,
                stderr=log_fh,
                start_new_session=True,
            )
    except Exception:
        if not gpu_lock_res.get("adopted"):
            release_colab_gpu_lock(
                gpu_lock_sid,
                pre_boot_abort=True,
                reason="spawn_keepalive_daemon_popen_failed",
                env=env,
            )
        raise
    try:
        transfer_colab_gpu_lock_owner(
            gpu_lock_sid,
            expected_owner_pid=os.getpid(),
            new_owner_pid=int(proc.pid),
            env=env,
        )
    except Exception:
        pass
    if callable(getattr(proc, "wait", None)):
        threading.Thread(target=proc.wait, name=f"reap-colab-daemon-{proc.pid}", daemon=True).start()
    update_registry_status(
        status="Provisioning",
        message=f"Spawning per-directory Colab Keep-Alive Daemon for {effective_slug} ({gpu_label})...",
        repo_dir=project_root,
        include_global=False,
        session_slug=session_slug,
        extra={
            "daemon_pid": int(proc.pid),
            "offline_reason": None,
            "gpu_name": gpu_label,
            "gpu_type": (gpu_profile or {}).get("gpu_type", effective_gpu or "T4"),
            "colab_gpu_type": (gpu_profile or {}).get("colab_gpu_type", effective_gpu or "T4"),
            **({"bearer_token": effective_bearer} if effective_bearer else {}),
            **({"active_model": model_alias} if model_alias else {}),
        },
    )
    write_directory_daemon_pid_record(
        repo_dir=project_root,
        gpu_profile=gpu_profile,
        pid=int(proc.pid),
        status="Provisioning",
        session_slug=session_slug,
    )
    return int(proc.pid)


def wait_for_directory_daemon_endpoint(
    repo_dir: Optional[Path | str] = None,
    gpu_profile: Optional[Dict[str, Any]] = None,
    verify_inference: bool = True,
    poll_interval_sec: float = 2.0,
    dead_daemon_timeout_sec: float = 30.0,
    stall_timeout_sec: Optional[float] = None,
    max_wait_sec: Optional[float] = None,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Follower wait loop (FR-2.2, FR-2.3, FR-3.4):
    Polls `<project_root>/.sandcastle/colab_qwen_endpoint.json` (or `~/.platodoom/sessions/<session_slug>/endpoint.json`)
    every 2.0s with ZERO hardcoded wall-clock cutoff.
    """
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    effective_dead_timeout = float(stall_timeout_sec if stall_timeout_sec is not None else dead_daemon_timeout_sec)
    started_wait = time.time()
    spawn_grace_until = started_wait + 10.0
    last_message = ""

    while True:
        if max_wait_sec is not None and max_wait_sec > 0 and (time.time() - started_wait) > float(max_wait_sec):
            raise TimeoutError(f"Follower wait exceeded explicit max_wait_sec={max_wait_sec}s for {effective_slug}")

        rec = read_registered_endpoint(project_root, include_global=False, session_slug=session_slug) or {}
        status = str(rec.get("status") or "")
        msg = str(rec.get("message") or "")
        if msg and msg != last_message:
            last_message = msg
            if progress_callback is not None:
                try:
                    progress_callback(rec)
                except Exception:
                    pass
            else:
                print(f"[colab-preflight][{effective_slug}] {status}: {msg}", file=sys.stderr, flush=True)

        # 1. Check if Online and verified
        if status == "Online" and rec.get("endpoint_url"):
            ep_url = str(rec["endpoint_url"])
            tok = (
                bearer_token
                or rec.get("bearer_token")
                or rec.get("auth_token")
                or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
                or os.environ.get("SANDCASTLE_VLLM_API_KEY")
            )
            probe = probe_colab_qwen_endpoint(
                ep_url,
                api_key=str(tok) if tok else None,
                bearer_token=str(tok) if tok else None,
                expected_model=model_alias,
                timeout_sec=5.0,
                verify_inference=verify_inference,
                dns_retry_window_sec=0.0,
            )
            if probe["online"]:
                return rec

        # 2. Deterministic Fail-Fast if daemon marked status == Offline / Failed / Error
        if status in ("Offline", "Failed", "Error") and time.time() > spawn_grace_until:
            reason = str(rec.get("offline_reason") or rec.get("message") or "Colab provisioning failed fast.")
            explicit_ec = str(rec.get("error_code") or "").strip() or None
            cls_info = classify_colab_cold_boot_error(reason=reason, explicit_error_code=explicit_ec)
            is_term = (
                bool(rec.get("terminal_cold_boot"))
                if isinstance(rec.get("terminal_cold_boot"), bool)
                else bool(cls_info["terminal_cold_boot"])
            )
            raise ColabColdBootError(
                f"Colab provisioning failed for {project_root}: {reason}",
                error_code=str(explicit_ec or cls_info["error_code"]),
                terminal_cold_boot=is_term,
                reason=reason,
                category=str(cls_info["category"]),
            )

        # 3. Check daemon PID liveness & heartbeat freshness (<= 30.0s dead-daemon detection window)
        pid_rec = read_directory_daemon_pid_record(project_root, session_slug=session_slug)
        daemon_pid = (
            int(pid_rec["pid"])
            if pid_rec and isinstance(pid_rec.get("pid"), int)
            else (int(rec["daemon_pid"]) if isinstance(rec.get("daemon_pid"), int) else None)
        )
        pid_alive = is_pid_alive(daemon_pid) or is_directory_daemon_alive(project_root, session_slug=session_slug)

        heartbeat_age_sec = 0.0
        hb_epoch = rec.get("heartbeat_epoch") or rec.get("updated_at_epoch") or (pid_rec or {}).get("updated_at_epoch")
        if isinstance(hb_epoch, (int, float)) and hb_epoch > 0:
            heartbeat_age_sec = max(0.0, time.time() - float(hb_epoch))
        else:
            updated_at_str = str(rec.get("updated_at") or (pid_rec or {}).get("updated_at") or "")
            if updated_at_str:
                try:
                    dt = datetime.fromisoformat(updated_at_str.replace("Z", "+00:00"))
                    heartbeat_age_sec = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
                except Exception:
                    heartbeat_age_sec = 0.0

        if not pid_alive and heartbeat_age_sec > effective_dead_timeout and time.time() > spawn_grace_until:
            reason = (
                f"Per-directory Colab Keep-Alive Daemon (pid={daemon_pid}) terminated unexpectedly "
                f"and heartbeat stalled for {heartbeat_age_sec:.1f}s (> {effective_dead_timeout:.0f}s)."
            )
            mark_endpoint_offline(project_root, reason=reason, include_global=False, session_slug=session_slug)
            raise RuntimeError(reason)

        time.sleep(max(0.2, float(poll_interval_sec)))


def parse_fatal_unassign_sentinel(combined_output: str) -> Optional[Dict[str, Any]]:
    """Extracts the latest `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{...}` sentinel from Colab DOM stdout."""
    if not combined_output or "PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:" not in combined_output:
        return None
    matches = re.findall(r"PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:(\{[^\n]*\})", combined_output)
    for raw in reversed(matches):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def parse_readiness_sentinel(combined_output: str) -> Optional[Dict[str, Any]]:
    """Extracts the latest `PLATODOOM_COLAB_READY_JSON:{...}` sentinel from Cell 6 DOM stdout."""
    if not combined_output or "PLATODOOM_COLAB_READY_JSON:" not in combined_output:
        return None
    matches = re.findall(r"PLATODOOM_COLAB_READY_JSON:(\{[^\n]*\})", combined_output)
    for raw in reversed(matches):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and parsed.get("ok") is True:
                return parsed
        except Exception:
            continue
    return None


def parse_detected_colab_accelerator(combined_output: str) -> Optional[Dict[str, Any]]:
    """Parses Cell 2's live `Detected GPU:` / `Detected TPU:` output including `ram`, `disk`, `engine`, and `placement`."""
    if not combined_output or "Detected " not in combined_output:
        return None
    det_pat = re.compile(
        r"Detected\s+(GPU|TPU):\s+([^\(\n]+?)\s*\("
        r"([0-9]+(?:\.[0-9]+)?)\s*(?:GiB|GB)\s+(VRAM|HBM)"
        r"(?:,\s*free=([0-9]+(?:\.[0-9]+)?)\s*(?:GiB|GB))?"
        r"(.*?)\)(?=\s*(?:\||$))"
        r"(?:\s*\|\s*max_num_seqs=(\d+))?"
        r"(?:\s*\|\s*max_model_len=(\d+))?",
        re.MULTILINE,
    )
    matches = list(det_pat.finditer(combined_output))
    if not matches:
        return None
    m = matches[-1]
    accel_kind = m.group(1).strip()
    dev_name = m.group(2).strip()
    vram_val = float(m.group(3))
    mem_type = m.group(4).strip()
    free_val = float(m.group(5)) if m.group(5) is not None else vram_val
    attrs_raw = m.group(6) or ""
    max_seqs_val = int(m.group(7)) if m.group(7) else None
    max_len_val = int(m.group(8)) if m.group(8) else None

    tier_m = re.search(r"tier=([A-Za-z0-9\-]+)", attrs_raw)
    prec_m = re.search(r"precision=([A-Za-z0-9_]+)", attrs_raw)
    sm_tag_m = re.search(r"sm=sm_(\d+)", attrs_raw)
    sm_tup_m = re.search(r"sm=\(\s*(\d+)\s*,\s*(\d+)\s*\)", attrs_raw)
    ram_m = re.search(r"ram=([0-9]+(?:\.[0-9]+)?)\s*(?:GiB|GB)", attrs_raw)
    disk_m = re.search(r"disk=([0-9]+(?:\.[0-9]+)?)\s*(?:GiB|GB)", attrs_raw)
    eng_m = re.search(r"engine=([A-Za-z0-9._-]+)", attrs_raw)
    place_m = re.search(r"placement=([A-Za-z0-9_-]+)", attrs_raw)

    cc_tuple = (0, 0)
    sm_label = "tpu" if accel_kind == "TPU" else ""
    if sm_tup_m:
        cc_tuple = (int(sm_tup_m.group(1)), int(sm_tup_m.group(2)))
        sm_label = f"sm_{cc_tuple[0]}{cc_tuple[1]}" if cc_tuple[0] > 0 else ("tpu" if accel_kind == "TPU" else "")
    elif sm_tag_m:
        raw_digits = sm_tag_m.group(1)
        sm_label = f"sm_{raw_digits}"
        if len(raw_digits) >= 3:
            cc_tuple = (int(raw_digits[:-1]), int(raw_digits[-1]))
        elif len(raw_digits) == 2:
            cc_tuple = (int(raw_digits[0]), int(raw_digits[1]))

    if tier_m:
        resolved_tier = tier_m.group(1).strip()
    elif accel_kind == "TPU":
        resolved_tier = "v6e-1" if vram_val >= 24.0 else "v5e-1"
    else:
        name_up = dev_name.upper()
        if vram_val >= 85.0 or (cc_tuple >= (10, 0) and vram_val >= 85.0) or ("BLACKWELL" in name_up and vram_val >= 85.0):
            resolved_tier = "G4"
        elif vram_val >= 70.0:
            resolved_tier = "H100" if (cc_tuple >= (9, 0) or "H100" in name_up) else "A100-80GB"
        elif vram_val >= 35.0:
            resolved_tier = "A100"
        elif vram_val >= 20.0:
            resolved_tier = "L4"
        else:
            resolved_tier = "T4"

    if accel_kind == "GPU" and sm_label:
        human_label = f"{dev_name} ({vram_val:.1f} GiB {mem_type} · {sm_label} · {resolved_tier})"
    else:
        human_label = f"{dev_name} ({vram_val:.1f} GiB {mem_type} · {resolved_tier})"

    return {
        "accelerator_kind": accel_kind,
        "gpu_name": dev_name,
        "gpu_label": human_label,
        "gpu_type": resolved_tier,
        "gpu_tier": resolved_tier,
        "colab_gpu_type": "A100" if resolved_tier == "A100-80GB" else resolved_tier,
        "vram_gb": round(vram_val, 2),
        "vram_total_gib": round(vram_val, 2),
        "free_vram_gb": round(free_val, 2),
        "vram_free_gib": round(free_val, 2),
        "compute_capability": cc_tuple,
        "sm_label": sm_label,
        "precision_tier": prec_m.group(1).strip().upper() if prec_m else None,
        "host_ram_total_gib": round(float(ram_m.group(1)), 2) if ram_m else None,
        "disk_free_gib": round(float(disk_m.group(1)), 2) if disk_m else None,
        "engine": eng_m.group(1).strip() if eng_m else None,
        "memory_placement": place_m.group(1).strip() if place_m else None,
        "max_num_seqs": max_seqs_val,
        "max_model_len": max_len_val,
    }


def _write_ephemeral_local_notebook(
    gpu_profile: Optional[Dict[str, Any]] = None,
    *,
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    gpu_override: Optional[str] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    prebuilt_notebook_bytes: Optional[bytes] = None,
) -> Optional[Path]:
    """
    Atomically writes the generated runtime `.ipynb` notebook with owner-only `0o600`
    permissions (`mkstemp` + `fchmod(0o600)` + `fsync` + `os.replace`) to the session
    directory so manual/single-browser-login users can open or upload directly into Colab
    without requiring a Google Drive API OAuth `token.json`.
    """
    project_root = resolve_project_root(repo_dir)
    if prebuilt_notebook_bytes is None and not SERVE_NOTEBOOK_PATH.is_file():
        return None
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    if prebuilt_notebook_bytes is not None:
        nb_bytes = bytes(prebuilt_notebook_bytes)
    else:
        nb_bytes = _build_headless_drive_notebook_bytes(
            gpu_profile=gpu_profile,
            repo_dir=project_root,
            notebook_path=SERVE_NOTEBOOK_PATH,
            session_slug=session_slug,
            model_alias=model_alias,
            bearer_token=bearer_token,
            gpu_override=gpu_override,
            stack_preset=stack_preset,
            stack_models=stack_models,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
            enable_vision=enable_vision,
            engine_preference=engine_preference,
            gguf_repo_id=gguf_repo_id,
            gguf_file=gguf_file,
            max_model_len=max_model_len,
        )
    lock_meta = resolve_directory_lock_paths(project_root, session_slug=session_slug)
    out_dir = Path(lock_meta["sandcastle_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    nb_file = out_dir / f"serve_platodoom_{effective_slug}.ipynb"
    fd, tmp_path = tempfile.mkstemp(
        dir=str(out_dir),
        prefix=f".{nb_file.name}.",
        suffix=".tmp",
    )
    try:
        os.fchmod(fd, 0o600)
        view = memoryview(nb_bytes)
        written = 0
        while written < len(nb_bytes):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, str(nb_file))
    except Exception:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    return nb_file


def prepare_manual_colab_notebook(
    *,
    repo_dir: Optional[Path | str] = None,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    gpu_override: Optional[str] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    attempt_drive_sync: bool = True,
    drive_timeout_budget_sec: float = 10.0,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    FS-032 Part 1 State 1 orchestrator for Manual Colab launch (gated by 4-Plane 1-GPU Lock):
    0. Enforces the Cross-Process 4-Plane 1-GPU Exclusivity Lock (`launch_mode="open_tab"`)
       BEFORE synthesizing local `.ipynb` or syncing to Google Drive (`COLAB_GPU_BUSY`).
    1. Mints a session-scoped `sk-plato-<64hex>` bearer token if none was supplied.
    2. Synthesizes the complete 7-cell `.ipynb` payload ONCE in memory.
    3. Atomically writes the local `0o600` `.ipynb` FIRST (`<= 2.0 s` budget).
    4. Optionally attempts bounded (`<= 10.0 s`) Google Drive sync without ever failing on
       missing, expired, or revoked (`invalid_grant`) Drive OAuth credentials.
    """
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    effective_model = str(model_alias or UNIFIED_MODEL_ALIAS).strip() or UNIFIED_MODEL_ALIAS
    norm_engine = _normalize_engine_preference(engine_preference)
    eff_max_len = int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else None
    eff_token = str(bearer_token or "").strip() or f"sk-plato-{secrets.token_hex(32)}"

    gpu_lock_res = _acquire_vllm_gpu_lock(
        launch_mode="open_tab",
        effective_slug=effective_slug,
        model_alias=effective_model,
        repo_dir=project_root,
        gcs=gcs,
        env=env,
        health_probe_fn=health_probe_fn,
    )
    gpu_lock_sid = str(gpu_lock_res["session_id"])

    try:
        try:
            gpu_profile = read_gpu_routing_profile(
                repo_dir=project_root,
                gpu_override=gpu_override,
                session_slug=effective_slug,
                model_alias=effective_model,
                stack_preset=stack_preset,
                stack_models=list(stack_models) if stack_models else None,
                agent_counts=agent_counts,
                model_allocations=model_allocations,
                engine_preference=norm_engine,
                enable_vision=enable_vision,
            )
        except ValueError:
            if gpu_override and not stack_preset and not stack_models and agent_counts is None and model_allocations is None:
                gpu_profile = read_gpu_routing_profile(
                    repo_dir=project_root,
                    num_models=1,
                    peak_stage_models=1,
                    gpu_override=gpu_override,
                    session_slug=effective_slug,
                )
            else:
                raise
        resolved_gpu_tier = str(
            gpu_override
            or (gpu_profile or {}).get("gpu_type")
            or (gpu_profile or {}).get("colab_gpu_type")
            or "T4"
        ).strip()

        t_local0 = time.perf_counter()
        nb_bytes = _build_headless_drive_notebook_bytes(
            gpu_profile=gpu_profile,
            repo_dir=project_root,
            notebook_path=SERVE_NOTEBOOK_PATH,
            session_slug=effective_slug,
            model_alias=effective_model,
            bearer_token=eff_token,
            gpu_override=gpu_override,
            stack_preset=stack_preset,
            stack_models=stack_models,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
            enable_vision=enable_vision,
            engine_preference=norm_engine,
            gguf_repo_id=gguf_repo_id,
            gguf_file=gguf_file,
            max_model_len=eff_max_len,
            include_local_secrets=True,
        )
        local_nb_path = _write_ephemeral_local_notebook(
            gpu_profile=gpu_profile,
            repo_dir=project_root,
            session_slug=effective_slug,
            model_alias=effective_model,
            bearer_token=eff_token,
            gpu_override=gpu_override,
            stack_preset=stack_preset,
            stack_models=stack_models,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
            enable_vision=enable_vision,
            engine_preference=norm_engine,
            gguf_repo_id=gguf_repo_id,
            gguf_file=gguf_file,
            max_model_len=eff_max_len,
            prebuilt_notebook_bytes=nb_bytes,
        )
        local_write_ms = round((time.perf_counter() - t_local0) * 1000.0, 2)
        if local_nb_path is None:
            raise FileNotFoundError(
                f"Colab serving notebook template missing at {SERVE_NOTEBOOK_PATH}; cannot prepare manual notebook."
            )

        colab_url: Optional[str] = None
        drive_error: Optional[str] = None
        drive_sync_ms = 0.0
        if attempt_drive_sync:
            t_drv0 = time.perf_counter()
            try:
                colab_url = sync_serve_notebook_to_google_drive(
                    gpu_profile=gpu_profile,
                    repo_dir=project_root,
                    session_slug=effective_slug,
                    model_alias=effective_model,
                    bearer_token=eff_token,
                    gpu_override=gpu_override,
                    stack_preset=stack_preset,
                    stack_models=stack_models,
                    agent_counts=agent_counts,
                    model_allocations=model_allocations,
                    enable_vision=enable_vision,
                    raise_on_error=False,
                    engine_preference=norm_engine,
                    gguf_repo_id=gguf_repo_id,
                    gguf_file=gguf_file,
                    max_model_len=eff_max_len,
                    timeout_budget_sec=float(drive_timeout_budget_sec),
                    prebuilt_notebook_bytes=nb_bytes,
                )
                if not colab_url:
                    drive_error = get_last_drive_sync_error() or "Google Drive OAuth credentials unavailable"
            except Exception as exc:
                colab_url = None
                drive_error = f"{type(exc).__name__}: {exc}"
            drive_sync_ms = round((time.perf_counter() - t_drv0) * 1000.0, 2)
    except Exception:
        release_colab_gpu_lock(
            gpu_lock_sid,
            pre_boot_abort=True,
            reason="prepare_manual_colab_notebook_failed",
            env=env,
        )
        raise

    gcs_bucket, _gcs_project = _resolve_configured_gcs_bucket_and_project(project_root)
    return {
        "ok": True,
        "gpu_lock_session_id": gpu_lock_sid,
        "session_slug": effective_slug,
        "model_alias": effective_model,
        "gpu_tier": resolved_gpu_tier,
        "engine_preference": norm_engine,
        "enable_vision": enable_vision,
        "max_model_len": eff_max_len,
        "bearer_token": eff_token,
        "local_notebook_path": str(local_nb_path),
        "local_write_ms": local_write_ms,
        "colab_url": colab_url,
        "drive_synced": bool(colab_url),
        "drive_error": drive_error,
        "drive_sync_ms": drive_sync_ms,
        "gcs_discovery_enabled": bool(gcs_bucket),
        "gcs_bucket": gcs_bucket,
    }


def _upload_local_notebook_in_colab_browser(driver: Any, local_notebook_path: Path, timeout_sec: float = 25.0) -> bool:
    """
    Uploads a local `.ipynb` file into an authenticated Google Colab browser session
    via Colab's Material 3 landing page (`Upload notebook` -> `<input id="upload-notebook" type="file">`)
    with Shadow DOM traversal and File-menu fallback, without needing Drive OAuth `token.json`.
    """
    try:
        from selenium.webdriver.common.by import By

        css_selector_by = By.CSS_SELECTOR
    except ImportError:
        css_selector_by = "css selector"

    driver.get("https://colab.research.google.com/")
    time.sleep(3.5)
    if "accounts.google.com" in str(driver.current_url):
        return False

    # Pierces Shadow DOM (Colab's Material 3 web components live inside shadow roots) to click "Upload notebook"
    open_upload_js = """
    const deepFind = (root, pred, out = []) => {
        if (!root) return out;
        const els = root.querySelectorAll ? root.querySelectorAll('*') : [];
        for (const el of els) {
            if (pred(el)) out.push(el);
            if (el.shadowRoot) deepFind(el.shadowRoot, pred, out);
        }
        return out;
    };
    const existingInput = deepFind(document, (el) => el.tagName === 'INPUT' && el.type === 'file')[0];
    if (existingInput) return 'already-open';

    const buttonTags = new Set([
        'MD-OUTLINED-BUTTON', 'MD-FILLED-BUTTON', 'MD-TEXT-BUTTON', 'MD-ELEVATED-BUTTON',
        'MD-PRIMARY-TAB', 'MD-SECONDARY-TAB', 'PAPER-TAB', 'BUTTON', 'A', 'DIV'
    ]);
    const candidates = deepFind(document, (el) => {
        const tag = (el.tagName || '').toUpperCase();
        if (!buttonTags.has(tag)) return false;
        const txt = (el.textContent || '').replace(/\\s+/g, ' ').trim().toLowerCase();
        const aria = ((el.getAttribute && el.getAttribute('aria-label')) || '').trim().toLowerCase();
        const id = (el.id || '').toLowerCase();
        const cmd = ((el.getAttribute && el.getAttribute('command')) || '').toLowerCase();
        if (id === 'upload-tab' || cmd === 'import-notebook' || cmd === 'upload-notebook') return true;
        if (tag !== 'DIV' && (txt === 'upload' || txt.includes('upload notebook') || aria.includes('upload notebook'))) return true;
        if (tag === 'DIV' && (txt === 'upload' || txt === 'upload notebook')) return true;
        return false;
    });
    // Prefer Material 3 homepage button / explicit tab / command over generic containers
    const preferred =
        candidates.find((el) => ['MD-OUTLINED-BUTTON', 'MD-FILLED-BUTTON', 'MD-TEXT-BUTTON'].includes((el.tagName || '').toUpperCase())) ||
        candidates.find((el) => ['MD-PRIMARY-TAB', 'MD-SECONDARY-TAB', 'PAPER-TAB', 'BUTTON'].includes((el.tagName || '').toUpperCase())) ||
        candidates.find((el) => el.id === 'upload-tab' || (el.getAttribute && ['import-notebook', 'upload-notebook'].includes((el.getAttribute('command') || '').toLowerCase()))) ||
        candidates[0];
    if (preferred) {
        preferred.click();
        return 'clicked:' + preferred.tagName;
    }

    const nb = window.colab && window.colab.global && window.colab.global.notebook;
    if (nb && typeof nb.openUploadDialog === 'function') {
        nb.openUploadDialog();
        return 'nb-dialog';
    }
    return '';
    """

    find_file_input_js = """
    const deepFind = (root, pred, out = []) => {
        if (!root) return out;
        const els = root.querySelectorAll ? root.querySelectorAll('*') : [];
        for (const el of els) {
            if (pred(el)) out.push(el);
            if (el.shadowRoot) deepFind(el.shadowRoot, pred, out);
        }
        return out;
    };
    const inputs = deepFind(document, (el) => el.tagName === 'INPUT' && el.type === 'file');
    return (
        inputs.find((el) => el.id === 'upload-notebook') ||
        inputs.find((el) => String(el.accept || '').toLowerCase().includes('.ipynb')) ||
        inputs[0] ||
        null
    );
    """

    deadline = time.time() + max(12.0, float(timeout_sec))
    uploaded = False
    while time.time() < deadline:
        if "accounts.google.com" in str(driver.current_url):
            return False
        file_input = None
        try:
            file_inputs = driver.find_elements(css_selector_by, "input#upload-notebook[type='file'], input[type='file']")
            if file_inputs:
                file_input = file_inputs[0]
        except Exception:
            file_input = None
        if file_input is None:
            try:
                file_input = driver.execute_script(find_file_input_js)
            except Exception:
                file_input = None
        if file_input is not None:
            file_input.send_keys(str(Path(local_notebook_path).resolve()))
            uploaded = True
            break
        try:
            driver.execute_script(open_upload_js)
        except Exception:
            pass
        time.sleep(1.0)

    if not uploaded:
        return False

    # Wait until Colab finishes loading the uploaded cells
    cells_deadline = time.time() + 25.0
    while time.time() < cells_deadline:
        try:
            count = driver.execute_script(
                "const nb = window.colab && window.colab.global && window.colab.global.notebook; "
                "return nb && typeof nb.getCells === 'function' ? nb.getCells().length : 0;"
            )
            if int(count or 0) >= 3:
                return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


def run_headless_colab_session(
    colab_url: str,
    gpu_profile: Optional[Dict[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    wait_for_tunnel_sec: float = 0.0,
    keep_alive_after_online_sec: float = 0.0,
    keep_alive: bool = False,
    idle_ttl_sec: float = 3600.0,
    verify_inference: bool = True,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    local_notebook_path: Optional[Path | str] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    gpu_lock_session_id: Optional[str] = None,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Executes `colab_url` in an isolated headless background browser (`headless_<slug>`),
    triggers `window.colab.global.notebook.runAll()`, streams live cell progress every 2-3s,
    verifies end-to-end readiness (`GET /v1/models` + `POST /v1/chat/completions`), and when
    `keep_alive=True`, keeps the browser tab open in a 15-30s heartbeat & tunnel recovery loop.
    """
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    served_model_label = str(model_alias or UNIFIED_MODEL_ALIAS)
    effective_bearer = str(
        bearer_token
        or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or ""
    ).strip() or None

    # Defect 5a remediation: if current python lacks selenium, spawn daemon with selenium python & wait as follower
    try:
        import selenium  # noqa: F401
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService
    except ImportError:
        selenium_py = _find_selenium_python_executable()
        if Path(selenium_py).resolve() != Path(sys.executable).resolve():
            spawn_directory_keepalive_daemon(
                repo_dir=project_root,
                gpu_profile=gpu_profile,
                idle_ttl_sec=idle_ttl_sec,
                session_slug=session_slug,
                model_alias=model_alias,
                bearer_token=effective_bearer,
                enable_vision=enable_vision,
                engine_preference=engine_preference,
                gguf_repo_id=gguf_repo_id,
                gguf_file=gguf_file,
                max_model_len=max_model_len,
            )
            return wait_for_directory_daemon_endpoint(
                repo_dir=project_root,
                gpu_profile=gpu_profile,
                verify_inference=verify_inference,
                session_slug=session_slug,
                model_alias=model_alias,
                bearer_token=effective_bearer,
            )
        mark_endpoint_offline(
            repo_dir=project_root,
            reason="Python selenium package is not installed in any available interpreter.",
            include_global=include_global,
            colab_notebook_url=colab_url,
            session_slug=session_slug,
        )
        raise RuntimeError("Python selenium package is not installed in any available interpreter.")

    lock_fd = try_acquire_directory_lock(project_root, session_slug=session_slug)
    if lock_fd is None:
        # Another live daemon already holds the lock for this directory/session; attach as follower
        return wait_for_directory_daemon_endpoint(
            repo_dir=project_root,
            gpu_profile=gpu_profile,
            verify_inference=verify_inference,
            session_slug=session_slug,
            model_alias=model_alias,
            bearer_token=effective_bearer,
        )

    adopt_sid = str(gpu_lock_session_id or os.environ.get("PLATODOOM_GPU_LOCK_SESSION_ID") or "").strip() or None
    try:
        gpu_lock_res = _acquire_vllm_gpu_lock(
            launch_mode="autorun",
            effective_slug=effective_slug,
            model_alias=model_alias,
            repo_dir=project_root,
            gcs=gcs,
            env=env,
            adopt_session_id=adopt_sid,
            health_probe_fn=health_probe_fn,
        )
    except Exception:
        release_directory_lock(lock_fd)
        raise
    gpu_lock_sid: str = str(gpu_lock_res["session_id"])
    gpu_lock_released: bool = False

    started_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    write_directory_daemon_pid_record(
        repo_dir=project_root,
        gpu_profile=gpu_profile,
        started_at=started_iso,
        pid=os.getpid(),
        colab_url=colab_url,
        status="Provisioning",
        session_slug=session_slug,
    )

    effective_gpu_profile: Optional[Dict[str, Any]] = dict(gpu_profile) if isinstance(gpu_profile, dict) else None
    gpu_label = (effective_gpu_profile or {}).get("gpu_label", "NVIDIA GPU")
    gpu_extra: Dict[str, Any] = {
        "colab_notebook_url": colab_url,
        "daemon_pid": os.getpid(),
        "dir_slug": dir_slug,
        "session_slug": effective_slug,
        "project_root": str(project_root),
    }
    if effective_bearer:
        gpu_extra["bearer_token"] = str(effective_bearer)
    if model_alias:
        gpu_extra["active_model"] = str(model_alias)
    if effective_gpu_profile:
        gpu_extra.update(
            {
                "gpu_name": effective_gpu_profile.get("gpu_label", gpu_label),
                "gpu_type": effective_gpu_profile.get("gpu_type", "T4"),
                "colab_gpu_type": effective_gpu_profile.get("colab_gpu_type", "T4"),
                "vram_gb": effective_gpu_profile.get("vram_gb", 16),
                "system_ram_gb": effective_gpu_profile.get("system_ram_gb", 25.5),
                "precision_tier": effective_gpu_profile.get("precision_tier", "Q4"),
                "load_in_4bit": effective_gpu_profile.get("load_in_4bit", True),
                "max_num_seqs": effective_gpu_profile.get("max_num_seqs", 32),
                "routed_qwen_models": effective_gpu_profile.get("total_qwen_models", 1),
                "peak_stage_qwen_models": effective_gpu_profile.get("peak_stage_qwen_models", 1),
            }
        )

    profile_dir = _sync_headless_browser_profile(project_root, session_slug=session_slug)

    options = webdriver.ChromeOptions()
    detected_browser = _detect_chromium_browser_binary()
    if detected_browser:
        options.binary_location = detected_browser

    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument("--profile-directory=Default")
    options.add_argument("--disable-blink-features=AutomationControlled")
    if _has_colab_auth_mock_profile():
        options.add_argument("--use-mock-keychain")
        options.add_argument("--password-store=basic")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
    else:
        options.add_experimental_option(
            "excludeSwitches",
            ["use-mock-keychain", "password-store", "enable-automation"],
        )

    dynamic_labels = get_colab_stage_labels(
        model_alias=served_model_label,
        gpu_tier=(gpu_profile or {}).get("colab_gpu_type") or (gpu_profile or {}).get("gpu_type"),
        engine_preference=engine_preference,
    )

    update_registry_status(
        status="Provisioning",
        message=f"Headless Colab ({gpu_label}): {dynamic_labels[0]}...",
        repo_dir=project_root,
        include_global=include_global,
        session_slug=session_slug,
        extra={**gpu_extra, "stage": dynamic_labels[0]},
    )

    stop_requested = {"flag": False}

    def _handle_sigterm(_signum: int, _frame: Any) -> None:
        stop_requested["flag"] = True

    prev_sigterm = signal.getsignal(signal.SIGTERM)
    prev_sigint = signal.getsignal(signal.SIGINT)
    try:
        signal.signal(signal.SIGTERM, _handle_sigterm)
        signal.signal(signal.SIGINT, _handle_sigterm)
    except ValueError:
        pass

    driver = None
    registered_rec: Optional[Dict[str, Any]] = None
    authenticated_colab_observed = False
    try:
        cd_bin = _resolve_chromedriver_executable()
        driver = webdriver.Chrome(
            service=ChromeService(cd_bin) if cd_bin else ChromeService(),
            options=options,
        )
        driver.set_page_load_timeout(45)
        if hasattr(driver, "set_script_timeout"):
            driver.set_script_timeout(35.0)
        def _fail_cold_boot(
            reason: str,
            *,
            dialog_errors: Optional[Sequence[str]] = None,
            session_limit_dialogs: Optional[Sequence[str]] = None,
            fatal_unassign: Optional[Mapping[str, Any]] = None,
            current_url: Optional[str] = None,
            explicit_error_code: Optional[str] = None,
            stage: Optional[str] = None,
        ) -> None:
            cls_info = classify_colab_cold_boot_error(
                reason=reason,
                dialog_errors=dialog_errors,
                session_limit_dialogs=session_limit_dialogs,
                fatal_unassign=fatal_unassign,
                current_url=current_url,
                explicit_error_code=explicit_error_code,
            )
            mark_endpoint_offline(
                repo_dir=project_root,
                reason=reason,
                include_global=include_global,
                colab_notebook_url=colab_url,
                session_slug=session_slug,
                error_code=str(cls_info["error_code"]),
                terminal_cold_boot=bool(cls_info["terminal_cold_boot"]),
            )
            raise ColabColdBootError(
                reason,
                error_code=str(cls_info["error_code"]),
                terminal_cold_boot=bool(cls_info["terminal_cold_boot"]),
                reason=reason,
                stage=stage,
                category=str(cls_info["category"]),
                details={"matched_signal": cls_info["matched_signal"]},
            )

        if local_notebook_path and not str(colab_url or "").strip():
            ok_upload = _upload_local_notebook_in_colab_browser(driver, Path(local_notebook_path))
            if "accounts.google.com" in str(driver.current_url):
                _fail_cold_boot(
                    "Headless Colab session requires Google sign-in. "
                    "Run 'platodoom auth' (or '/auth' inside platodoom) once to sign into Google Colab in your browser.",
                    current_url=str(driver.current_url),
                    explicit_error_code=COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                    stage="auth",
                )
            if not ok_upload:
                _fail_cold_boot(
                    "Headless Colab browser upload did not load notebook cells. "
                    "Run 'platodoom auth' to verify your Google Colab sign-in session.",
                    current_url=str(driver.current_url),
                    explicit_error_code=COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                    stage="upload",
                )
            colab_url = str(driver.current_url or colab_url)
        else:
            driver.get(colab_url)
            time.sleep(6.0)

        if "accounts.google.com" in str(driver.current_url):
            _fail_cold_boot(
                "Headless Colab session requires Google sign-in. "
                "Run 'platodoom auth' (or '/auth' inside platodoom) once to sign into Google Colab in your browser.",
                current_url=str(driver.current_url),
                explicit_error_code=COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                stage="auth",
            )

        authenticated_colab_observed = True
        last_auth_persist_ts = time.time()
        try:
            _persist_headless_browser_auth_state(profile_dir)
        except Exception as persist_exc:
            print(
                f"[colab-auth] Non-fatal early cookie write-back skipped: {persist_exc}",
                file=sys.stderr,
            )

        driver.execute_script(COLAB_RUN_ALL_JS)

        update_registry_status(
            status="Provisioning",
            message=f"Headless Colab GPU session connected ({gpu_label}) — executing serving cells...",
            repo_dir=project_root,
            include_global=include_global,
            session_slug=session_slug,
            extra=gpu_extra,
        )

        registered_rec: Optional[Dict[str, Any]] = None
        auth_mismatch_count = 0
        cell_labels = dynamic_labels[1:]
        lock_meta = resolve_directory_lock_paths(project_root, session_slug=session_slug)
        session_log_path = Path(lock_meta["sandcastle_dir"]) / "colab_headless_session.log"
        session_log_path.parent.mkdir(parents=True, exist_ok=True)

        # Activity-Based Provisioning Loop (FR-2.1, FR-2.2: zero fixed wall-clock countdown)
        while not stop_requested["flag"]:
            time.sleep(2.5)

            if "accounts.google.com" in str(driver.current_url):
                authenticated_colab_observed = False
                _fail_cold_boot(
                    "Headless Colab session redirected to accounts.google.com during provisioning.",
                    current_url=str(driver.current_url),
                    explicit_error_code=COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                    stage="auth",
                )

            try:
                nb_state = driver.execute_script(COLAB_DOM_INSPECT_JS)
            except Exception:
                nb_state = {}

            combined_out = str((nb_state or {}).get("combinedOutput") or "")
            active_idx = int((nb_state or {}).get("activeIdx", -1))
            completed_count = int((nb_state or {}).get("completedCount", 0))
            kernel_state = str((nb_state or {}).get("kernelState") or "")
            cell_errors = list((nb_state or {}).get("cellErrors") or [])
            dialog_errors = list((nb_state or {}).get("dialogErrors") or [])
            outage_banners = list((nb_state or {}).get("outageBanners") or [])
            session_limit_dialogs = list((nb_state or {}).get("sessionLimitDialogs") or [])
            for extra_dlg in outage_banners + session_limit_dialogs:
                if extra_dlg and extra_dlg not in dialog_errors:
                    dialog_errors.append(extra_dlg)

            # Re-anchor live hardware telemetry & stage banners to the actual physical accelerator detected in Cell 2
            detected_hw = parse_detected_colab_accelerator(combined_out)
            if detected_hw is not None:
                gpu_label = str(detected_hw["gpu_label"])
                gpu_extra["gpu_name"] = detected_hw["gpu_name"]
                gpu_extra["gpu_type"] = detected_hw["gpu_type"]
                gpu_extra["gpu_tier"] = detected_hw["gpu_tier"]
                gpu_extra["colab_gpu_type"] = detected_hw["colab_gpu_type"]
                gpu_extra["vram_gb"] = detected_hw["vram_gb"]
                gpu_extra["vram_total_gib"] = detected_hw["vram_total_gib"]
                gpu_extra["free_vram_gb"] = detected_hw["free_vram_gb"]
                if detected_hw.get("sm_label"):
                    gpu_extra["compute_capability"] = detected_hw["sm_label"]
                if detected_hw.get("precision_tier"):
                    gpu_extra["precision_tier"] = detected_hw["precision_tier"]
                if detected_hw.get("host_ram_total_gib") is not None:
                    gpu_extra["host_ram_total_gib"] = detected_hw["host_ram_total_gib"]
                if detected_hw.get("disk_free_gib") is not None:
                    gpu_extra["disk_free_gib"] = detected_hw["disk_free_gib"]
                if detected_hw.get("engine"):
                    gpu_extra["engine"] = detected_hw["engine"]
                if detected_hw.get("memory_placement"):
                    gpu_extra["memory_placement"] = detected_hw["memory_placement"]
                if detected_hw.get("max_num_seqs"):
                    gpu_extra["max_num_seqs"] = detected_hw["max_num_seqs"]
                if detected_hw.get("max_model_len"):
                    gpu_extra["max_model_len"] = detected_hw["max_model_len"]
                dynamic_labels = get_colab_stage_labels(
                    model_alias=served_model_label,
                    gpu_tier=detected_hw["gpu_type"],
                    engine_preference=detected_hw.get("engine") or engine_preference,
                    precision_tier=detected_hw.get("precision_tier"),
                )
                cell_labels = dynamic_labels[1:]
                if effective_gpu_profile is None:
                    effective_gpu_profile = {}
                effective_gpu_profile["gpu_label"] = gpu_label
                effective_gpu_profile["gpu_type"] = detected_hw["gpu_type"]
                effective_gpu_profile["colab_gpu_type"] = detected_hw["colab_gpu_type"]
                effective_gpu_profile["vram_gb"] = detected_hw["vram_gb"]

            try:
                with session_log_path.open("a", encoding="utf-8") as lf:
                    lf.write(
                        f"[{time.strftime('%H:%M:%S')}] slug={effective_slug} kernel={kernel_state} active={active_idx} "
                        f"completed={completed_count} dialog_errors={dialog_errors} cell_errors={cell_errors} "
                        f"out_tail={combined_out[-180:].replace(chr(10), ' | ')}\n"
                    )
            except Exception:
                pass

            # Fail-Fast Condition 0 (FS-015): Parse PLATODOOM_COLAB_FATAL_UNASSIGN_JSON BEFORE dialog_errors
            # so a self-triggered "Runtime disconnected" dialog NEVER masks the causal root error.
            fatal_unassign = parse_fatal_unassign_sentinel(combined_out)
            if fatal_unassign is not None:
                f_stage = str(fatal_unassign.get("stage") or "colab")
                f_reason = str(fatal_unassign.get("reason") or "Fatal startup rejection")
                f_unassigned = bool(fatal_unassign.get("unassign_invoked", False))
                f_code = str(fatal_unassign.get("error_code") or "").strip() or None
                reason = (
                    f"Headless Colab fatal rejection in {f_stage} ({gpu_label}): {f_reason} "
                    f"(runtime_unassign={f_unassigned})"
                )
                _fail_cold_boot(
                    reason,
                    fatal_unassign=fatal_unassign,
                    explicit_error_code=f_code,
                    stage=f_stage,
                )

            # Fail-Fast Condition 1: Colab GPU Backend / Quota / Session Limit / Outage Dialog (FR-2.3, FR-7.2)
            if dialog_errors:
                err_summary = "; ".join(dialog_errors)
                reason = f"Colab GPU backend / quota dialog error ({gpu_label}): {err_summary}"
                _fail_cold_boot(
                    reason,
                    dialog_errors=dialog_errors,
                    session_limit_dialogs=session_limit_dialogs,
                    stage="dialog",
                )

            # Fail-Fast Condition 2: Cell Execution Exception (FR-2.3) — proactively release billed VM via frontend disconnect
            if cell_errors:
                err_summary = "; ".join(cell_errors)
                try:
                    driver.execute_script(COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
                reason = f"Headless Colab cell execution error ({gpu_label}): {err_summary}"
                _fail_cold_boot(
                    reason,
                    stage="cell",
                )

            auth_mismatch_bumped_this_tick = False

            # Candidate Tunnel Discovery 0 (FS-044 P-03): Non-blocking Cell 6 PLATODOOM_COLAB_READY_JSON sentinel
            # Transitions immediately to Online without waiting for Cell 6's foreground supervision loop to finish.
            ready_sentinel = parse_readiness_sentinel(combined_out)
            if ready_sentinel is not None:
                try:
                    cand_ready_url = str(ready_sentinel.get("endpoint_url") or ready_sentinel.get("verified_base") or "").strip()
                    if not cand_ready_url:
                        ep_fallback = re.findall(r"SANDCASTLE_COLAB_ENDPOINT_JSON:(\{[^\n]*\})", combined_out)
                        if ep_fallback:
                            cand_ready_url = str(json.loads(ep_fallback[-1]).get("endpoint_url") or "").strip()
                    if cand_ready_url:
                        cand_ready_tok = effective_bearer
                        pr_ready = probe_colab_qwen_endpoint(
                            cand_ready_url,
                            api_key=str(cand_ready_tok) if cand_ready_tok else None,
                            bearer_token=str(cand_ready_tok) if cand_ready_tok else None,
                            expected_model=model_alias,
                            timeout_sec=5.0,
                            verify_inference=verify_inference,
                            dns_retry_window_sec=25.0,
                            fetch_health=True,
                        )
                        if pr_ready["online"]:
                            sentinel_meta = {
                                k: v for k, v in ready_sentinel.items()
                                if k in ("model", "models", "engine", "gpu_tier", "active_context_length", "memory_placement", "vision", "input_modalities")
                                and v is not None
                            }
                            registered_rec = register_colab_qwen_endpoint(
                                cand_ready_url,
                                metadata={
                                    **gpu_extra,
                                    **sentinel_meta,
                                    **({"bearer_token": str(cand_ready_tok)} if cand_ready_tok else {}),
                                    "cell6_ready_sentinel": True,
                                    "daemon_pid": os.getpid(),
                                    "latency_ms": pr_ready["latency_ms"],
                                    "inference_verified": bool(pr_ready.get("inference_verified", True)),
                                    "served_models": pr_ready["models"],
                                    "colab_notebook_url": colab_url,
                                    "message": f"Connected via Headless Colab ({pr_ready['latency_ms']}ms) — Serving {served_model_label} on {gpu_label}",
                                    **_extract_live_probe_model_metadata(pr_ready, model_alias),
                                },
                                repo_dir=project_root,
                                include_global=include_global,
                                session_slug=session_slug,
                            )
                            break
                        elif pr_ready.get("auth_error"):
                            auth_mismatch_count += 1
                            auth_mismatch_bumped_this_tick = True
                            if auth_mismatch_count >= 3:
                                try:
                                    driver.execute_script(COLAB_DISCONNECT_RUNTIME_JS)
                                except Exception:
                                    pass
                                _fail_cold_boot(
                                    f"Colab tunnel authentication mismatch (HTTP 401 Unauthorized) for {cand_ready_url}: "
                                    "Colab Cell 4 expected a different bearer token than the local keep-alive daemon.",
                                    explicit_error_code="COLAB_AUTH_MISMATCH",
                                    stage="cell6",
                                )
                except RuntimeError:
                    raise
                except Exception as ready_exc:
                    try:
                        with session_log_path.open("a", encoding="utf-8") as lf:
                            lf.write(
                                f"[{time.strftime('%H:%M:%S')}] slug={effective_slug} ready_sentinel_discovery_error={ready_exc}\n"
                            )
                    except Exception:
                        pass

            # Candidate Tunnel Discovery 1: DOM stdout SANDCASTLE_COLAB_ENDPOINT_JSON
            json_matches = re.findall(r"SANDCASTLE_COLAB_ENDPOINT_JSON:(\{[^\n]*\})", combined_out)
            if json_matches:
                try:
                    meta = json.loads(json_matches[-1])
                    cand_url = str(meta.get("endpoint_url", ""))
                    cand_tok = effective_bearer or meta.get("bearer_token") or meta.get("auth_token")
                    if cand_url:
                        pr = probe_colab_qwen_endpoint(
                            cand_url,
                            api_key=str(cand_tok) if cand_tok else None,
                            bearer_token=str(cand_tok) if cand_tok else None,
                            expected_model=model_alias,
                            timeout_sec=5.0,
                            verify_inference=verify_inference,
                            dns_retry_window_sec=25.0,
                            fetch_health=True,
                        )
                        if pr["online"]:
                            registered_rec = register_colab_qwen_endpoint(
                                cand_url,
                                metadata={
                                    **gpu_extra,
                                    **meta,
                                    **({"bearer_token": str(cand_tok)} if cand_tok else {}),
                                    "daemon_pid": os.getpid(),
                                    "latency_ms": pr["latency_ms"],
                                    "inference_verified": bool(pr.get("inference_verified", True)),
                                    "served_models": pr["models"],
                                    "colab_notebook_url": colab_url,
                                    "message": f"Connected via Headless Colab ({pr['latency_ms']}ms) — Serving {served_model_label} on {gpu_label}",
                                    **_extract_live_probe_model_metadata(pr, model_alias),
                                },
                                repo_dir=project_root,
                                include_global=include_global,
                                session_slug=session_slug,
                            )
                            break
                        else:
                            try:
                                with session_log_path.open("a", encoding="utf-8") as lf:
                                    lf.write(
                                        f"[{time.strftime('%H:%M:%S')}] slug={effective_slug} tunnel_probe_not_online "
                                        f"url={cand_url} status={pr.get('status_code')} auth_error={pr.get('auth_error')} "
                                        f"error={pr.get('error')}\n"
                                    )
                            except Exception:
                                pass
                            if (
                                pr.get("auth_error")
                                and not auth_mismatch_bumped_this_tick
                                and (completed_count >= 5 or active_idx >= 5 or ready_sentinel is not None)
                            ):
                                auth_mismatch_count += 1
                                if auth_mismatch_count >= 3:
                                    try:
                                        driver.execute_script(COLAB_DISCONNECT_RUNTIME_JS)
                                    except Exception:
                                        pass
                                    _fail_cold_boot(
                                        f"Colab tunnel authentication mismatch (HTTP 401 Unauthorized) for {cand_url}: "
                                        "Colab Cell 4 expected a different bearer token than the local keep-alive daemon.",
                                        explicit_error_code="COLAB_AUTH_MISMATCH",
                                        stage="cell6",
                                    )
                except RuntimeError:
                    raise
                except Exception as probe_exc:
                    try:
                        with session_log_path.open("a", encoding="utf-8") as lf:
                            lf.write(
                                f"[{time.strftime('%H:%M:%S')}] slug={effective_slug} tunnel_discovery_error={probe_exc}\n"
                            )
                    except Exception:
                        pass

            # Candidate Tunnel Discovery 2: Per-directory GCS blob
            cand_gcs = fetch_gcs_published_endpoint(project_root, include_global=include_global, session_slug=session_slug)
            if cand_gcs and cand_gcs.get("endpoint_url"):
                gcs_tok = effective_bearer or cand_gcs.get("bearer_token") or cand_gcs.get("auth_token")
                p_gcs = probe_colab_qwen_endpoint(
                    str(cand_gcs["endpoint_url"]),
                    api_key=str(gcs_tok) if gcs_tok else None,
                    bearer_token=str(gcs_tok) if gcs_tok else None,
                    expected_model=model_alias,
                    timeout_sec=5.0,
                    verify_inference=verify_inference,
                    dns_retry_window_sec=25.0,
                )
                if p_gcs["online"]:
                    registered_rec = register_colab_qwen_endpoint(
                        str(cand_gcs["endpoint_url"]),
                        metadata={
                            **gpu_extra,
                            **cand_gcs,
                            "daemon_pid": os.getpid(),
                            "latency_ms": p_gcs["latency_ms"],
                            "inference_verified": bool(p_gcs.get("inference_verified", True)),
                            "served_models": p_gcs["models"],
                            "colab_notebook_url": colab_url,
                            "message": f"Connected via Headless Colab ({p_gcs['latency_ms']}ms) — Serving {served_model_label} on {gpu_label}",
                            **_extract_live_probe_model_metadata(p_gcs, model_alias),
                        },
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
                    break

            # Candidate Tunnel Discovery 3: Per-directory local registry
            cand_local = read_registered_endpoint(project_root, include_global=include_global, session_slug=session_slug)
            if cand_local and cand_local.get("endpoint_url") and cand_local.get("status") == "Online":
                loc_tok = effective_bearer or cand_local.get("bearer_token") or cand_local.get("auth_token")
                p_loc = probe_colab_qwen_endpoint(
                    str(cand_local["endpoint_url"]),
                    api_key=str(loc_tok) if loc_tok else None,
                    bearer_token=str(loc_tok) if loc_tok else None,
                    expected_model=model_alias,
                    timeout_sec=5.0,
                    verify_inference=verify_inference,
                    dns_retry_window_sec=25.0,
                )
                if p_loc["online"]:
                    registered_rec = register_colab_qwen_endpoint(
                        str(cand_local["endpoint_url"]),
                        metadata={
                            **gpu_extra,
                            "daemon_pid": os.getpid(),
                            "latency_ms": p_loc["latency_ms"],
                            "inference_verified": bool(p_loc.get("inference_verified", True)),
                            "served_models": p_loc["models"],
                            "colab_notebook_url": colab_url,
                            "message": f"Connected via Headless Colab ({p_loc['latency_ms']}ms) — Serving {served_model_label} on {gpu_label}",
                            **_extract_live_probe_model_metadata(p_loc, model_alias),
                        },
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
                    break

            if 0 <= active_idx < len(cell_labels):
                stage_desc = cell_labels[active_idx]
            elif 0 < completed_count < len(cell_labels):
                stage_desc = cell_labels[completed_count]
            elif kernel_state in ("connecting", ""):
                stage_desc = dynamic_labels[0]
            else:
                stage_desc = f"Executing Colab GPU cells (kernel={kernel_state})"

            update_registry_status(
                status="Provisioning",
                message=f"Headless Colab ({gpu_label}): {stage_desc}...",
                repo_dir=project_root,
                include_global=include_global,
                session_slug=session_slug,
                extra={**gpu_extra, "stage": stage_desc, "daemon_pid": os.getpid()},
            )
            write_directory_daemon_pid_record(
                repo_dir=project_root,
                gpu_profile=effective_gpu_profile,
                started_at=started_iso,
                pid=os.getpid(),
                colab_url=colab_url,
                status="Provisioning",
                session_slug=session_slug,
            )

        # Phase B: Continuous Keep-Alive Heartbeat & Automatic Cell 5 Tunnel Recovery Loop (FR-1.1, FR-1.2, FR-1.3)
        should_hold_tab = bool(keep_alive or keep_alive_after_online_sec > 0)
        if registered_rec and str(registered_rec.get("endpoint_url") or "").strip():
            _reg_ep_url = str(registered_rec["endpoint_url"]).strip()
            try:
                register_vllm_endpoint_presence(
                    _reg_ep_url,
                    session_slug=effective_slug,
                    model_alias=str(model_alias or registered_rec.get("active_model") or UNIFIED_MODEL_ALIAS),
                    gpu_tier=str((effective_gpu_profile or {}).get("gpu_type") or registered_rec.get("gpu_type") or "") or None,
                    launch_mode="background" if should_hold_tab else "oneshot",
                    daemon_pid=os.getpid() if should_hold_tab else None,
                    workspace_dir=project_root,
                    env=env,
                )
            except Exception:
                pass
        if registered_rec and should_hold_tab and not stop_requested["flag"]:
            ep_url = str(registered_rec.get("endpoint_url", ""))
            write_directory_daemon_pid_record(
                repo_dir=project_root,
                gpu_profile=effective_gpu_profile,
                started_at=started_iso,
                pid=os.getpid(),
                endpoint_url=ep_url,
                colab_url=colab_url,
                status="Online",
                session_slug=session_slug,
            )
            explicit_duration = not keep_alive and keep_alive_after_online_sec > 0
            ka_duration = float(keep_alive_after_online_sec) if explicit_duration else float(idle_ttl_sec)
            eff_idle_ttl = max(0.05, ka_duration) if explicit_duration else max(15.0, ka_duration)
            ka_deadline = time.time() + eff_idle_ttl
            hb_interval = min(15.0, max(0.05, ka_duration / 2.0)) if explicit_duration else 15.0
            consecutive_probe_failures = 0
            tracked_model_alias = str(model_alias or UNIFIED_MODEL_ALIAS)
            tracked_served_label = served_model_label
            last_activity_ts = time.time()
            last_seen_total_requests = -1
            last_seen_health_activity_epoch = 0.0

            def _keepalive_should_continue() -> bool:
                if stop_requested["flag"]:
                    return False
                if explicit_duration:
                    return time.time() < ka_deadline
                if (time.time() - last_activity_ts) < eff_idle_ttl:
                    return True
                # Final safety check before idle expiry: never tear down while active leases exist!
                try:
                    fin_lease = inspect_endpoint_leases(ep_url)
                    if int(fin_lease.get("active_lease_count") or 0) > 0:
                        return True
                except Exception:
                    pass
                return False

            def _commit_rotated_endpoint(
                cand_url: str,
                meta_payload: Mapping[str, Any],
                probe_res: Mapping[str, Any],
            ) -> None:
                nonlocal ep_url, consecutive_probe_failures, registered_rec, tracked_model_alias, tracked_served_label, last_activity_ts
                old_ep_url = ep_url
                ep_url = str(cand_url)
                consecutive_probe_failures = 0
                live_models = list(probe_res.get("models") or [])
                if live_models:
                    tracked_model_alias = str(live_models[0])
                    tracked_served_label = ", ".join(live_models)
                try:
                    mig_res = migrate_endpoint_leases(
                        old_ep_url,
                        ep_url,
                        actor_session_slug=str(session_slug or "keepalive"),
                    )
                    if int(mig_res.get("migrated_count") or 0) > 0:
                        last_activity_ts = time.time()
                except Exception:
                    pass
                registered_rec = register_colab_qwen_endpoint(
                    ep_url,
                    metadata={
                        **gpu_extra,
                        **dict(meta_payload),
                        "daemon_pid": os.getpid(),
                        "latency_ms": probe_res.get("latency_ms", 0.0),
                        "inference_verified": True,
                        "served_models": live_models,
                        "colab_notebook_url": colab_url,
                        "message": f"Connected via Headless Colab ({probe_res.get('latency_ms', 0.0)}ms) — Serving {tracked_served_label} on {gpu_label}",
                        **_extract_live_probe_model_metadata(dict(probe_res), tracked_model_alias),
                    },
                    repo_dir=project_root,
                    include_global=include_global,
                    session_slug=session_slug,
                )
                write_directory_daemon_pid_record(
                    repo_dir=project_root,
                    gpu_profile=effective_gpu_profile,
                    started_at=started_iso,
                    pid=os.getpid(),
                    endpoint_url=ep_url,
                    colab_url=colab_url,
                    status="Online",
                    session_slug=session_slug,
                )

            while _keepalive_should_continue():
                time.sleep(hb_interval)
                if stop_requested["flag"]:
                    break

                if (
                    authenticated_colab_observed
                    and (time.time() - last_auth_persist_ts) >= 300.0
                    and "accounts.google.com" not in str(getattr(driver, "current_url", "") or "")
                ):
                    last_auth_persist_ts = time.time()
                    try:
                        _persist_headless_browser_auth_state(profile_dir)
                    except Exception as persist_exc:
                        print(
                            f"[colab-auth] Non-fatal periodic cookie write-back skipped: {persist_exc}",
                            file=sys.stderr,
                        )

                # Activity-renewed sliding idle TTL: active leases keep warm GPU alive indefinitely.
                if not explicit_duration:
                    try:
                        lease_snap = inspect_endpoint_leases(ep_url)
                        if int(lease_snap.get("active_lease_count") or 0) > 0:
                            last_activity_ts = time.time()
                    except Exception:
                        pass

                try:
                    heartbeat_colab_gpu_lock(gpu_lock_sid, remote_state_ref=ep_url, env=env)
                except Exception:
                    pass

                try:
                    ping_state = driver.execute_script(COLAB_KEEPALIVE_PING_JS) or {}
                    dom_state = driver.execute_script(COLAB_DOM_INSPECT_JS) or {}
                except Exception:
                    ping_state = {}
                    dom_state = {}

                kernel_state = str(dom_state.get("kernelState") or ping_state.get("kernelState") or "")
                pr = probe_colab_qwen_endpoint(
                    ep_url,
                    api_key=effective_bearer,
                    bearer_token=effective_bearer,
                    expected_model=None,
                    timeout_sec=5.0,
                    verify_inference=False,
                    dns_retry_window_sec=0.0,
                    fetch_health=True,
                )
                health_dict = pr.get("health") if isinstance(pr.get("health"), dict) else {}
                ep_state = str(pr.get("endpoint_state") or "").strip().lower()

                if pr["online"]:
                    consecutive_probe_failures = 0
                    live_models = list(pr.get("models") or [])
                    if live_models:
                        tracked_model_alias = str(live_models[0])
                        tracked_served_label = ", ".join(live_models)

                    if not explicit_duration and health_dict:
                        inflight_now = int(health_dict.get("inflight_requests") or 0)
                        tot_reqs_now = int(
                            health_dict.get("total_inference_requests")
                            if health_dict.get("total_inference_requests") is not None
                            else (health_dict.get("total_requests_served") or 0)
                        )
                        raw_inf_act = health_dict.get("last_inference_activity_at")
                        act_epoch_now = float(
                            raw_inf_act
                            if isinstance(raw_inf_act, (int, float))
                            else (health_dict.get("last_activity_epoch") or 0.0)
                        )
                        if inflight_now > 0:
                            last_activity_ts = time.time()
                        elif last_seen_total_requests >= 0 and tot_reqs_now > last_seen_total_requests:
                            last_activity_ts = time.time()
                        elif last_seen_health_activity_epoch > 0.0 and act_epoch_now > last_seen_health_activity_epoch:
                            last_activity_ts = time.time()
                        last_seen_total_requests = max(last_seen_total_requests, tot_reqs_now)
                        last_seen_health_activity_epoch = max(last_seen_health_activity_epoch, act_epoch_now)

                    registered_rec = register_colab_qwen_endpoint(
                        ep_url,
                        metadata={
                            **gpu_extra,
                            "daemon_pid": os.getpid(),
                            "latency_ms": pr["latency_ms"],
                            "inference_verified": True,
                            "served_models": live_models,
                            "colab_notebook_url": colab_url,
                            "message": f"Connected via Headless Colab ({pr['latency_ms']}ms) — Serving {tracked_served_label} on {gpu_label}",
                            **_extract_live_probe_model_metadata(pr, tracked_model_alias),
                        },
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
                    write_directory_daemon_pid_record(
                        repo_dir=project_root,
                        gpu_profile=effective_gpu_profile,
                        started_at=started_iso,
                        pid=os.getpid(),
                        endpoint_url=ep_url,
                        colab_url=colab_url,
                        status="Online",
                        session_slug=session_slug,
                    )
                    continue

                # Tolerate active model switches and in-flight inference saturation without incrementing failures
                if ep_state == "switching" or str(health_dict.get("status") or "").strip().lower() == "switching":
                    last_activity_ts = time.time()
                    consecutive_probe_failures = 0
                    continue
                if int(health_dict.get("inflight_requests") or 0) > 0:
                    last_activity_ts = time.time()
                    consecutive_probe_failures = 0
                    continue

                # Backing engine crashed or unloaded while Port-8000 supervisor & tunnel are alive ->
                # NEVER trigger bogus Cell 5 tunnel teardown; surface real diagnostic truthfully.
                if ep_state in ("engine_crashed", "engine_unloaded"):
                    diag_text = str(pr.get("diagnostic_excerpt") or pr.get("error") or ep_state)
                    update_registry_status(
                        status="Degraded" if ep_state == "engine_unloaded" else "Crashed",
                        message=f"Colab supervisor reachable but {ep_state}: {diag_text}",
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                        extra={
                            **gpu_extra,
                            "endpoint_url": ep_url,
                            "endpoint_state": ep_state,
                            "diagnostic_excerpt": diag_text,
                            "daemon_pid": os.getpid(),
                            "colab_notebook_url": colab_url,
                        },
                    )
                    continue

                if kernel_state in ("dead", "disconnected"):
                    mark_endpoint_offline(
                        repo_dir=project_root,
                        reason=f"Colab GPU kernel disconnected while serving ({kernel_state}).",
                        include_global=include_global,
                        colab_notebook_url=colab_url,
                        session_slug=session_slug,
                    )
                    break

                # Before counting a tunnel failure, double-check /health in case /v1/models timed out under load.
                if not health_dict:
                    try:
                        h_chk = _api_probe_colab_health(
                            ep_url,
                            bearer_token=effective_bearer,
                            api_key=effective_bearer,
                            timeout_sec=5.0,
                        )
                        h_st = str(h_chk.get("status") or "").strip().lower()
                        if h_chk.get("ok") or h_st == "switching" or int(h_chk.get("inflight_requests") or 0) > 0:
                            last_activity_ts = time.time()
                            consecutive_probe_failures = 0
                            continue
                    except Exception:
                        pass

                consecutive_probe_failures += 1

                # Confirmed sustained non-busy tunnel failure (>= 3 consecutive ticks) while kernel alive -> re-run Cell 5
                if consecutive_probe_failures >= 3:
                    update_registry_status(
                        status="Recovering",
                        message="Re-establishing public HTTPS tunnel (Cell 5)...",
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                        extra={**gpu_extra, "endpoint_url": ep_url, "daemon_pid": os.getpid()},
                    )
                    write_directory_daemon_pid_record(
                        repo_dir=project_root,
                        gpu_profile=effective_gpu_profile,
                        started_at=started_iso,
                        pid=os.getpid(),
                        endpoint_url=ep_url,
                        colab_url=colab_url,
                        status="Recovering",
                        session_slug=session_slug,
                    )
                    try:
                        driver.execute_script(COLAB_RERUN_CELL5_JS)
                    except Exception:
                        pass
                    for _ in range(20):
                        if stop_requested["flag"]:
                            break
                        time.sleep(2.5)
                        try:
                            recov_dom = driver.execute_script(COLAB_DOM_INSPECT_JS) or {}
                        except Exception:
                            recov_dom = {}
                        recov_out = str(recov_dom.get("combinedOutput") or "")
                        cand_matches = re.findall(r"SANDCASTLE_COLAB_ENDPOINT_JSON:(\{.*\})", recov_out)
                        if cand_matches:
                            try:
                                meta_new = json.loads(cand_matches[-1])
                                cand_dom = str(meta_new.get("endpoint_url", ""))
                                if cand_dom:
                                    pr_dom = probe_colab_qwen_endpoint(
                                        cand_dom,
                                        api_key=effective_bearer,
                                        bearer_token=effective_bearer,
                                        expected_model=None,
                                        timeout_sec=5.0,
                                        verify_inference=False,
                                        dns_retry_window_sec=25.0,
                                        fetch_health=True,
                                    )
                                    if pr_dom["online"]:
                                        _commit_rotated_endpoint(cand_dom, meta_new, pr_dom)
                                        break
                            except Exception:
                                pass
                        cand_gcs = fetch_gcs_published_endpoint(
                            project_root, include_global=include_global, session_slug=session_slug
                        )
                        if cand_gcs and cand_gcs.get("endpoint_url"):
                            cand_new = str(cand_gcs["endpoint_url"])
                            pr_new = probe_colab_qwen_endpoint(
                                cand_new,
                                api_key=effective_bearer,
                                bearer_token=effective_bearer,
                                expected_model=None,
                                timeout_sec=5.0,
                                verify_inference=False,
                                dns_retry_window_sec=25.0,
                                fetch_health=True,
                            )
                            if pr_new["online"]:
                                _commit_rotated_endpoint(cand_new, cand_gcs, pr_new)
                                break

        # Active runtime release when Keep-Alive exits due to SIGTERM or idle TTL expiry (FS-015)
        idle_ttl_expired = bool(keep_alive and registered_rec and not stop_requested["flag"])
        if (stop_requested["flag"] or idle_ttl_expired) and (registered_rec or driver is not None):
            unassign_reason = "idle_ttl_expired" if idle_ttl_expired else "daemon_sigterm"
            remote_ok = False
            if isinstance(registered_rec, dict) and registered_rec.get("endpoint_url"):
                rem_res = _request_remote_colab_shutdown(
                    str(registered_rec["endpoint_url"]),
                    bearer_token=effective_bearer,
                    reason=unassign_reason,
                    unassign_runtime=True,
                    timeout_sec=6.0,
                )
                remote_ok = bool(rem_res.get("ok"))
            if not remote_ok and driver is not None:
                try:
                    driver.execute_script(COLAB_DISCONNECT_RUNTIME_JS)
                except Exception:
                    pass
            mark_endpoint_offline(
                repo_dir=project_root,
                reason=f"Colab runtime unassigned ({unassign_reason}).",
                include_global=include_global,
                colab_notebook_url=colab_url,
                session_slug=session_slug,
            )
            try:
                release_colab_gpu_lock(
                    gpu_lock_sid,
                    terminal_verified=bool(remote_ok),
                    reason=unassign_reason,
                    gcs=_build_optional_gcs_store_for_4plane_lock(repo_dir=project_root, gcs=gcs, env=env),
                    env=env,
                )
                gpu_lock_released = True
            except Exception:
                pass
        elif registered_rec and not should_hold_tab and not gpu_lock_released:
            # One-shot headless boot returns without keeping a local keepalive daemon alive.
            # Live endpoint tracking is now authoritatively owned by Plane 3 (`leases/` + live `/health`),
            # so release the transient boot lock from Plane 4 to prevent permanent same-PID self-deadlock
            # once the remote vLLM server eventually shuts down.
            try:
                release_colab_gpu_lock(
                    gpu_lock_sid,
                    terminal_verified=True,
                    reason="oneshot_boot_handed_off_to_plane3",
                    env=env,
                )
                gpu_lock_released = True
            except Exception:
                pass

        return registered_rec
    finally:
        try:
            signal.signal(signal.SIGTERM, prev_sigterm)
            signal.signal(signal.SIGINT, prev_sigint)
        except Exception:
            pass
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        if authenticated_colab_observed:
            try:
                _persist_headless_browser_auth_state(profile_dir)
            except Exception as persist_exc:
                print(
                    f"[colab-auth] Warning: failed to persist rotated Colab cookies back to colab_auth_mock: {persist_exc}",
                    file=sys.stderr,
                )
        try:
            _cleanup_headless_chrome_profile(profile_dir)
        except Exception:
            pass
        _fin_lock_path: Optional[Path] = None
        try:
            _fin_lock_path, _fin_pid_path, _fin_mirror_pid_path = resolve_directory_lock_paths(
                project_root, session_slug=session_slug
            )
            if registered_rec is None:
                for _p_clean in (_fin_pid_path, _fin_mirror_pid_path):
                    if _p_clean.is_file():
                        _p_clean.unlink(missing_ok=True)
        except Exception:
            pass
        if local_notebook_path:
            try:
                Path(local_notebook_path).unlink(missing_ok=True)
            except OSError:
                pass
        if not gpu_lock_released and registered_rec is None:
            try:
                release_colab_gpu_lock(
                    gpu_lock_sid,
                    pre_boot_abort=True,
                    reason="headless_pre_boot_abort",
                    env=env,
                )
            except Exception:
                pass
        release_directory_lock(lock_fd, lock_path=_fin_lock_path)


_DEFAULT_RUN_HEADLESS_COLAB_SESSION = run_headless_colab_session


def _is_ephemeral_temp_path(path: Path) -> bool:
    """Returns True when `path` resides inside the OS ephemeral temp root (e.g. pytest `tmp_path`)."""
    try:
        resolved = path.expanduser().resolve()
        tmp_roots = {
            Path(tempfile.gettempdir()).expanduser().resolve(),
            Path("/tmp").resolve(),
        }
        return any(resolved == root or root in resolved.parents for root in tmp_roots)
    except Exception:
        return False


def resolve_cross_registry_candidate_paths(
    repo_dir: Optional[Path | str] = None,
    exclude_session_slug: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
) -> List[Tuple[str, Path]]:
    """
    Enumerates read-only local endpoint registry candidates in priority order (`Spec 866 §3.1.1`):
    1. `<platodoom_home>/standby/endpoint.json`
    2. `<project_root>/.sandcastle/colab_qwen_endpoint.json` (and legacy `colab_endpoint.json`)
    3. `~/.sandcastle/daemons/<dir_slug>/colab_qwen_endpoint.json` (when not in an isolated `PLATODOOM_HOME` test)
    4. `<platodoom_home>/sessions/*/endpoint.json` (sorted by mtime descending, excluding `exclude_session_slug`)

    Never mutates `resolve_colab_endpoint_registry_paths` write targets (`len(chat_paths) == 1` preserved).
    """
    eff_env = env if env is not None else os.environ
    custom_home = eff_env.get("PLATODOOM_CONFIG_DIR") or eff_env.get("PLATODOOM_HOME")
    has_isolated_home = bool(custom_home and str(custom_home).strip())
    platodoom_home = (
        Path(str(custom_home).strip()).expanduser().resolve()
        if has_isolated_home
        else _resolve_platodoom_home()
    )

    is_workspace_home = str(eff_env.get("PLATODOOM_HOME_IS_WORKSPACE") or "").strip() == "1"
    explicit_user_home = str(eff_env.get("PLATODOOM_USER_HOME") or "").strip()
    extra_user_home: Optional[Path] = None
    if explicit_user_home:
        cand_uh = Path(explicit_user_home).expanduser().resolve()
        if cand_uh != platodoom_home:
            extra_user_home = cand_uh
    elif is_workspace_home:
        home_override = str(eff_env.get("HOME") or "").strip()
        cand_uh = ((Path(home_override).expanduser() if home_override else Path.home()) / ".platodoom").resolve()
        if cand_uh != platodoom_home:
            extra_user_home = cand_uh

    project_root = resolve_project_root(repo_dir) if repo_dir is not None else Path.cwd().resolve()
    if repo_dir is None:
        project_root = resolve_project_root(project_root)

    # Guard legacy pytest tests that did not isolate PLATODOOM_HOME/HOME from leaking host ~/.platodoom state,
    # while allowing real CLI/SDK sessions (and workspace-scoped runs) to discover both <ws>/.platodoom & ~/.platodoom.
    in_unisolated_pytest = (
        "PYTEST_CURRENT_TEST" in eff_env
        and not has_isolated_home
        and not _is_ephemeral_temp_path(platodoom_home)
    )
    allow_global_platodoom_scan = not in_unisolated_pytest

    scan_homes: List[Path] = []
    if allow_global_platodoom_scan:
        scan_homes.append(platodoom_home)
    if extra_user_home is not None:
        in_unisolated_user_pytest = (
            "PYTEST_CURRENT_TEST" in eff_env
            and not explicit_user_home
            and not _is_ephemeral_temp_path(extra_user_home)
        )
        if not in_unisolated_user_pytest and extra_user_home not in scan_homes:
            scan_homes.append(extra_user_home)

    candidates: List[Tuple[str, Path]] = []
    excluded = str(exclude_session_slug or "").strip()
    for sh in scan_homes:
        candidates.append(("standby", sh / "standby" / "endpoint.json"))
        active_ep_dir = sh / "active_endpoints"
        if active_ep_dir.is_dir():
            ae_files: List[Tuple[float, Path]] = []
            try:
                for ep_file in active_ep_dir.glob("*.json"):
                    if not ep_file.is_file():
                        continue
                    if excluded and ep_file.stem == excluded:
                        continue
                    try:
                        mtime = ep_file.stat().st_mtime
                    except OSError:
                        mtime = 0.0
                    ae_files.append((mtime, ep_file))
            except OSError:
                pass
            ae_files.sort(key=lambda item: item[0], reverse=True)
            for _, ep_file in ae_files[:16]:
                candidates.append(("active_endpoint", ep_file))
        leases_dir = sh / "leases"
        if leases_dir.is_dir():
            lease_ep_candidates: List[Tuple[float, Path]] = []
            try:
                for lfp in leases_dir.glob("*.json"):
                    if ".corrupt." in lfp.name or not lfp.is_file():
                        continue
                    try:
                        lrec = json.loads(lfp.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    if not isinstance(lrec, dict):
                        continue
                    if str(lrec.get("status") or "active").strip().lower() == "offline":
                        continue
                    owner_ws = str(lrec.get("owner_workspace_dir") or "").strip()
                    owner_slug = str(lrec.get("owner_session_slug") or "").strip()
                    if owner_ws and owner_slug and (not excluded or owner_slug != excluded):
                        ws_ep = Path(owner_ws).expanduser() / ".platodoom" / "sessions" / owner_slug / "endpoint.json"
                        if ws_ep.is_file():
                            try:
                                l_ts = float(lrec.get("updated_at_epoch") or ws_ep.stat().st_mtime)
                            except (TypeError, ValueError, OSError):
                                l_ts = 0.0
                            lease_ep_candidates.append((l_ts, ws_ep))
            except OSError:
                pass
            lease_ep_candidates.sort(key=lambda item: item[0], reverse=True)
            for _, ws_ep in lease_ep_candidates:
                candidates.append(("active_endpoint", ws_ep))

    candidates.append(("workspace", project_root / ".sandcastle" / "colab_qwen_endpoint.json"))
    candidates.append(("workspace", project_root / ".sandcastle" / "colab_endpoint.json"))

    if allow_global_platodoom_scan and not has_isolated_home:
        dir_slug = compute_dir_slug(project_root)
        candidates.append(
            ("daemon_mirror", Path.home() / ".sandcastle" / "daemons" / dir_slug / "colab_qwen_endpoint.json")
        )

    for sh in scan_homes:
        sessions_root = sh / "sessions"
        has_authoritative_standby = (sh / "standby" / "endpoint.json").is_file()
        if sessions_root.is_dir():
            session_files: List[Tuple[float, Path]] = []
            try:
                for child in sessions_root.iterdir():
                    if not child.is_dir():
                        continue
                    if excluded and child.name == excluded:
                        continue
                    if has_authoritative_standby and child.name == "platodoom-standby":
                        continue
                    ep_file = child / "endpoint.json"
                    if not ep_file.is_file():
                        ep_file = child / "colab_endpoint.json"
                    if ep_file.is_file():
                        try:
                            mtime = ep_file.stat().st_mtime
                        except OSError:
                            mtime = 0.0
                        session_files.append((mtime, ep_file))
            except OSError:
                pass
            session_files.sort(key=lambda item: item[0], reverse=True)
            for _, ep_file in session_files[:32]:
                candidates.append(("session", ep_file))

    deduped: List[Tuple[str, Path]] = []
    seen_paths: set[str] = set()
    seen_inodes: set[Tuple[int, int]] = set()
    for source_kind, cand_path in candidates:
        inode_key: Optional[Tuple[int, int]] = None
        try:
            if cand_path.exists():
                st_info = os.stat(cand_path)
                inode_key = (st_info.st_dev, st_info.st_ino)
                key = str(cand_path.resolve())
            else:
                key = str(cand_path)
        except OSError:
            key = str(cand_path)
        if inode_key is not None and inode_key in seen_inodes:
            continue
        if key not in seen_paths:
            seen_paths.add(key)
            if inode_key is not None:
                seen_inodes.add(inode_key)
            deduped.append((source_kind, cand_path))
    return deduped


def _extract_candidate_hardware_info(
    record: Dict[str, Any],
    health_payload: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], float]:
    """Extracts reconciled physical `(gpu_tier, usable_vram_gb)` across standby, workspace, session, and live probe records."""
    from platodoom.catalog import reconcile_physical_gpu_tier

    raw_tier = (
        ((health_payload or {}).get("gpu_tier") if isinstance(health_payload, Mapping) else None)
        or record.get("gpu_tier")
        or record.get("gpu_type")
        or record.get("colab_gpu_type")
        or record.get("colab_tpu_type")
    )

    vram_val: Optional[float] = None
    for cand_v in (
        (health_payload or {}).get("vram_total_gib") if isinstance(health_payload, Mapping) else None,
        (health_payload or {}).get("vram_total_gb") if isinstance(health_payload, Mapping) else None,
        (health_payload or {}).get("total_vram_gb") if isinstance(health_payload, Mapping) else None,
        record.get("vram_total_gib"),
        record.get("vram_total_gb"),
        record.get("usable_vram_gb"),
        record.get("vram_gb"),
    ):
        if cand_v is not None:
            try:
                fv = float(cand_v)
                if fv > 0:
                    vram_val = fv
                    break
            except (TypeError, ValueError):
                continue

    accel_name = str(
        ((health_payload or {}).get("accelerator_name") if isinstance(health_payload, Mapping) else "")
        or record.get("accelerator_name")
        or record.get("gpu_name")
        or ""
    ).strip() or None
    cc_str = str(
        ((health_payload or {}).get("compute_capability") if isinstance(health_payload, Mapping) else "")
        or record.get("compute_capability")
        or ""
    ).strip() or None

    raw_tier_clean = str(raw_tier).strip() if (raw_tier and str(raw_tier).strip().lower() not in ("", "none", "auto")) else None
    norm_tier, resolved_vram = reconcile_physical_gpu_tier(
        raw_tier_clean,
        vram_total_gib=vram_val,
        compute_capability=cc_str,
        accelerator_name=accel_name,
    )
    return norm_tier, float(resolved_vram)


def _probe_endpoint_health_metadata(
    endpoint_url: str,
    bearer_token: Optional[str] = None,
    timeout_sec: float = 0.65,
) -> Optional[Dict[str, Any]]:
    """Queries `GET <origin>/health` with bounded timeout to inspect `total_vram_gb` & `resident_models`."""
    norm_ep = normalize_colab_endpoint_url(endpoint_url)
    if not norm_ep:
        return None
    origin = norm_ep[:-3] if norm_ep.endswith("/v1") else norm_ep
    headers: Dict[str, str] = {
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
        "User-Agent": "Platodoom-WarmDiscovery/1.0",
    }
    if bearer_token and bearer_token != "EMPTY":
        headers["Authorization"] = f"Bearer {bearer_token}"
    req = urllib.request.Request(f"{origin}/health", headers=headers, method="GET")
    strict_timeout = min(max(float(timeout_sec), 0.2), 2.0)
    try:
        with urllib.request.urlopen(req, timeout=strict_timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else None
            return parsed if isinstance(parsed, dict) else None
    except urllib.error.HTTPError as herr:
        try:
            raw = herr.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else None
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    except Exception:
        return None


def _satisfies_explicit_tier_floor(
    candidate_tier: Optional[str],
    candidate_vram_gb: float,
    required_gpu_tier: Optional[str],
) -> bool:
    """Ensures an explicit `--gpu` tier request is never downgraded onto smaller warm hardware."""
    if not required_gpu_tier or str(required_gpu_tier).strip().lower() in ("", "auto", "none"):
        return True
    req_raw = str(required_gpu_tier).strip()
    norm_req = req_raw
    if callable(_normalize_ssot_tier):
        try:
            norm_req = _normalize_ssot_tier(req_raw, allow_auto=False)
        except ValueError:
            norm_req = req_raw
    if candidate_tier and candidate_tier == norm_req:
        return True
    if isinstance(_SSOT_GPU_TIER_SPECS, dict) and norm_req in _SSOT_GPU_TIER_SPECS:
        req_usable = float(_SSOT_GPU_TIER_SPECS[norm_req].get("usable_vram_gb", _SSOT_GPU_TIER_SPECS[norm_req]["vram_gb"]))
        return float(candidate_vram_gb) + 0.25 >= req_usable
    return candidate_tier == norm_req


def discover_warm_colab_endpoints(
    repo_dir: Optional[Path | str] = None,
    target_model: Optional[str] = None,
    *,
    exclude_session_slug: Optional[str] = None,
    required_gpu_tier: Optional[str] = None,
    stack_models: Optional[List[Dict[str, Any]]] = None,
    probe_timeout_sec: float = 0.65,
    config: Optional[Dict[str, Any]] = None,
    allowed_tiers: Optional[FrozenSet[str]] = None,
    env: Optional[Dict[str, str]] = None,
    allow_leased_switch: bool = False,
    engine_preference: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Concurrently scans and probes all local endpoint registries (`standby`, `.sandcastle`, `sessions/*`)
    to reconnect in `< 1.0 s` while respecting active endpoint leases so busy GPUs are never hijacked.

    Returns a dictionary with `match_type` in:
    - `"exact_model_loaded"`: Live endpoint already holds `target_model` (or `stack_models`) in memory.
    - `"compatible_warm_switch"`: Live idle endpoint (0 other live leases, or `allow_leased_switch=True`)
      holds another model on hardware with sufficient VRAM for `target_model`.
    - `"none"`: No compatible unleased warm Colab accelerator is reachable.
    """
    t0 = time.perf_counter()
    cand_paths = resolve_cross_registry_candidate_paths(
        repo_dir=repo_dir,
        exclude_session_slug=exclude_session_slug,
        env=env,
    )

    source_rank = {"standby": 0, "active_endpoint": 1, "workspace": 2, "daemon_mirror": 3, "session": 4}
    by_url: Dict[str, Dict[str, Any]] = {}

    for order_idx, (source_kind, path) in enumerate(cand_paths):
        if not path.is_file():
            continue
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(loaded, dict):
            continue

        raw_url = str(loaded.get("endpoint_url") or "").strip()
        if not raw_url:
            continue
        status_lower = str(loaded.get("status") or "").strip().lower()
        if status_lower in ("offline", "terminated", "failed", "error"):
            continue
        if loaded.get("failure_state") == "MANUAL_REBOOT_REQUIRED":
            continue

        norm_url = normalize_colab_endpoint_url(raw_url)
        if not norm_url:
            continue

        try:
            explicit_hb = float(loaded.get("heartbeat_epoch") or loaded.get("updated_at_epoch") or 0.0)
        except (TypeError, ValueError):
            explicit_hb = 0.0
        try:
            file_mtime = float(path.stat().st_mtime)
        except OSError:
            file_mtime = 0.0
        src_rank = source_rank.get(source_kind, 9)
        tok = str(loaded.get("bearer_token") or loaded.get("auth_token") or "").strip()
        freshness_key = (explicit_hb, file_mtime, 1 if tok else 0, -src_rank)
        priority_key = (-explicit_hb, src_rank, -file_mtime, order_idx)

        def _backfill_missing_fields(primary: Dict[str, Any], secondary: Mapping[str, Any]) -> None:
            sec_tok = str(secondary.get("bearer_token") or secondary.get("auth_token") or "").strip()
            if sec_tok and not str(primary.get("bearer_token") or primary.get("auth_token") or "").strip():
                primary["bearer_token"] = sec_tok
            if not (primary.get("gpu_tier") or primary.get("gpu_type") or primary.get("colab_gpu_type")):
                for gk in ("gpu_tier", "gpu_type", "colab_gpu_type", "vram_total_gb", "vram_gb"):
                    if secondary.get(gk) is not None:
                        primary[gk] = secondary[gk]
            for lm_k in ("launch_mode", "endpoint_launch_mode", "ownership_mode", "manual_launch"):
                if secondary.get(lm_k) is not None and primary.get(lm_k) is None:
                    primary[lm_k] = secondary[lm_k]

        entry = by_url.get(norm_url)
        if entry is None:
            merged = dict(loaded)
            merged["endpoint_url"] = norm_url
            merged["_registry_source"] = source_kind
            merged["_registry_path"] = str(path)
            merged["_freshness_key"] = freshness_key
            merged["_priority_key"] = priority_key
            by_url[norm_url] = merged
        else:
            prev_freshness = entry.get("_freshness_key") or (0.0, 0.0, 0, -9)
            if freshness_key > prev_freshness:
                # Newer session sharing a reused tunnel URL MUST supersede stale token/model/GPU metadata.
                merged = dict(loaded)
                merged["endpoint_url"] = norm_url
                merged["_registry_source"] = source_kind
                merged["_registry_path"] = str(path)
                merged["_freshness_key"] = freshness_key
                merged["_priority_key"] = min(priority_key, entry.get("_priority_key", priority_key))
                _backfill_missing_fields(merged, entry)
                by_url[norm_url] = merged
            else:
                _backfill_missing_fields(entry, loaded)

    if not by_url:
        return {
            "match_type": "none",
            "candidate": None,
            "record": None,
            "probe": None,
            "probed_count": 0,
            "incompatible_live_endpoints": [],
            "leased_other_endpoints": [],
            "mismatched_live_endpoints": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    ordered_candidates = sorted(by_url.values(), key=lambda c: c["_priority_key"])[:8]
    is_active_model_wildcard = (
        not stack_models
        and isinstance(target_model, str)
        and target_model.strip().lower() in ("active", "selected")
    )
    expected_probe_target: Any = (
        [str(m.get("alias")) for m in stack_models if isinstance(m, dict) and m.get("alias")]
        if stack_models
        else (None if is_active_model_wildcard else target_model)
    )
    bounded_timeout = min(max(float(probe_timeout_sec), 0.2), 3.5)

    def _probe_one(cand: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        tok_resolved = resolve_serving_bearer_token(record=cand)
        eff_tok = None if tok_resolved == "EMPTY" else tok_resolved
        pr = probe_colab_qwen_endpoint(
            cand["endpoint_url"],
            api_key=eff_tok,
            bearer_token=eff_tok,
            timeout_sec=bounded_timeout,
            verify_inference=False,
            expected_model=expected_probe_target,
        )
        return cand, pr

    mismatch_hits: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    exact_candidates: List[Tuple[Any, Dict[str, Any], Dict[str, Any]]] = []

    def _extract_probe_hw_map(pr_obj: Mapping[str, Any]) -> Dict[str, Any]:
        hw_out: Dict[str, Any] = {}
        md = pr_obj.get("model_details") if isinstance(pr_obj.get("model_details"), Mapping) else {}
        first_md = next((v for v in md.values() if isinstance(v, Mapping)), None)
        health_sub = pr_obj.get("health") if isinstance(pr_obj.get("health"), Mapping) else None
        for src in (health_sub, pr_obj, first_md):
            if not isinstance(src, Mapping):
                continue
            for hk in ("gpu_tier", "accelerator_name", "compute_capability", "engine", "memory_placement", "checkpoint_id", "active_context_length", "host_ram_total_gib", "host_ram_available_gib"):
                if src.get(hk) is not None and hk not in hw_out:
                    hw_out[hk] = src[hk]
            for vk in ("vram_total_gib", "vram_total_gb", "total_vram_gb"):
                vv = src.get(vk)
                if isinstance(vv, (int, float)) and not isinstance(vv, bool) and float(vv) > 0 and "vram_total_gib" not in hw_out:
                    hw_out["vram_total_gib"] = float(vv)
                    hw_out["vram_total_gb"] = float(vv)
        return hw_out

    def _maybe_enrich_health_for_generic_tier(
        cand_rec: Mapping[str, Any],
        probe_hw: Dict[str, Any],
        eff_tok: Optional[str],
        need_hw_for_filter: bool,
    ) -> Dict[str, Any]:
        merged = dict(probe_hw)
        has_measured_vram = any(
            isinstance(src.get(vk), (int, float)) and not isinstance(src.get(vk), bool) and float(src.get(vk)) > 0
            for src in (merged, cand_rec)
            for vk in ("vram_total_gib", "vram_total_gb", "total_vram_gb")
        )
        raw_t = str(
            merged.get("gpu_tier")
            or cand_rec.get("gpu_tier")
            or cand_rec.get("gpu_type")
            or cand_rec.get("colab_gpu_type")
            or ""
        ).strip().upper()
        needs_a100_disambig = (raw_t == "A100") and not has_measured_vram
        has_disk_hw = bool(
            cand_rec.get("gpu_tier")
            or cand_rec.get("gpu_type")
            or cand_rec.get("colab_gpu_type")
            or cand_rec.get("vram_total_gb")
            or cand_rec.get("vram_gb")
            or merged.get("gpu_tier")
            or has_measured_vram
        )
        if needs_a100_disambig or (not has_disk_hw and need_hw_for_filter):
            health_meta = _probe_endpoint_health_metadata(
                str(cand_rec["endpoint_url"]),
                eff_tok,
                timeout_sec=bounded_timeout,
            )
            if isinstance(health_meta, Mapping):
                for hk, hv in health_meta.items():
                    if hv is not None:
                        merged[hk] = hv
        return merged

    top_priority_url = ordered_candidates[0]["endpoint_url"] if ordered_candidates else None
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(ordered_candidates)))
    future_map = {executor.submit(_probe_one, cand): cand for cand in ordered_candidates}
    try:
        for fut in concurrent.futures.as_completed(future_map):
            try:
                cand, pr = fut.result()
            except Exception:
                continue

            if pr.get("online"):
                lease_info = inspect_endpoint_leases(
                    cand["endpoint_url"],
                    viewer_session_slug=exclude_session_slug,
                    env=env,
                )
                if str(lease_info.get("status") or "").lower() == "offline":
                    continue
                tok_resolved = resolve_serving_bearer_token(record=cand)
                eff_tok = None if tok_resolved == "EMPTY" else tok_resolved
                probe_hw = _extract_probe_hw_map(pr)
                merged_hw = _maybe_enrich_health_for_generic_tier(
                    cand,
                    probe_hw,
                    eff_tok,
                    need_hw_for_filter=(allowed_tiers is not None or required_gpu_tier is not None),
                )
                cand_tier, cand_vram = _extract_candidate_hardware_info(cand, merged_hw)
                if allowed_tiers is not None and (cand_tier not in allowed_tiers):
                    continue
                if not _satisfies_explicit_tier_floor(cand_tier, cand_vram, required_gpu_tier):
                    continue
                enriched = dict(cand)
                if eff_tok:
                    enriched["bearer_token"] = eff_tok
                if cand_tier:
                    enriched["gpu_tier"] = cand_tier
                enriched["vram_total_gb"] = cand_vram
                enriched["vram_total_gib"] = cand_vram
                enriched["resident_models"] = list(pr.get("models") or [])
                enriched.update(_extract_live_probe_model_metadata(pr, target_model))
                # Ensure reconciled physical tier/VRAM are never clobbered back to generic labels
                if cand_tier:
                    enriched["gpu_tier"] = cand_tier
                enriched["vram_total_gb"] = cand_vram
                enriched["vram_total_gib"] = cand_vram
                for hk in ("engine", "checkpoint_id", "memory_placement", "active_context_length", "host_ram_total_gib", "compute_capability", "accelerator_name"):
                    if merged_hw.get(hk) is not None:
                        enriched[hk] = merged_hw[hk]
                enriched["_lease_info"] = lease_info
                enriched["owner_session_slug"] = (
                    lease_info.get("owner_session_slug")
                    or cand.get("owner_session_slug")
                    or cand.get("session_slug")
                )
                exact_lm = (
                    str(
                        lease_info.get("launch_mode")
                        or cand.get("launch_mode")
                        or cand.get("endpoint_launch_mode")
                        or ("manual" if is_manual_launch_record(cand, lease_info) else "")
                    )
                    .strip()
                    .lower()
                    or None
                )
                if exact_lm:
                    enriched["launch_mode"] = exact_lm
                    enriched["endpoint_launch_mode"] = exact_lm
                    enriched["ownership_mode"] = (
                        "manual_colab"
                        if exact_lm == "manual"
                        else ("background_colab" if exact_lm == "background" else exact_lm)
                    )
                    enriched["manual_launch"] = exact_lm == "manual"
                exact_candidates.append((cand["_priority_key"], enriched, pr))
                # Early-exit immediately ONLY when the rank-0 highest-priority candidate succeeds
                if cand["endpoint_url"] == top_priority_url:
                    executor.shutdown(wait=False, cancel_futures=True)
                    return {
                        "match_type": "exact_model_loaded",
                        "candidate": enriched,
                        "record": enriched,
                        "probe": pr,
                        "probed_count": len(ordered_candidates),
                        "incompatible_live_endpoints": [],
                        "leased_other_endpoints": [],
                        "mismatched_live_endpoints": [],
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
                continue

            if (
                (pr.get("model_mismatch") or (pr.get("alive") and bool(pr.get("models"))))
                and not pr.get("auth_error")
                and not pr.get("unauthorized")
            ):
                mismatch_hits.append((cand, pr))
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    if exact_candidates:
        exact_candidates.sort(key=lambda item: item[0])
        _, best_exact, best_exact_pr = exact_candidates[0]
        return {
            "match_type": "exact_model_loaded",
            "candidate": best_exact,
            "record": best_exact,
            "probe": best_exact_pr,
            "probed_count": len(ordered_candidates),
            "incompatible_live_endpoints": [],
            "leased_other_endpoints": [],
            "mismatched_live_endpoints": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    # Evaluate live model-mismatch endpoints for in-place switch compatibility (only unleased idle GPUs unless allow_leased_switch)
    compatible_switches: List[Tuple[Tuple[float, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]] = []
    incompatible_live: List[Dict[str, Any]] = []
    leased_other_endpoints: List[Dict[str, Any]] = []
    mismatched_live_endpoints: List[Dict[str, Any]] = []

    if mismatch_hits:
        from platodoom.catalog import verify_stack_vram_compatibility, verify_vram_compatibility

        for cand, pr in mismatch_hits:
            lease_info = inspect_endpoint_leases(
                cand["endpoint_url"],
                viewer_session_slug=exclude_session_slug,
                env=env,
            )
            if str(lease_info.get("status") or "").lower() == "offline":
                continue

            tok_resolved = resolve_serving_bearer_token(record=cand)
            eff_tok = None if tok_resolved == "EMPTY" else tok_resolved
            probe_hw = _extract_probe_hw_map(pr)
            merged_hw = _maybe_enrich_health_for_generic_tier(
                cand,
                probe_hw,
                eff_tok,
                need_hw_for_filter=True,
            )
            cand_tier, cand_vram = _extract_candidate_hardware_info(cand, merged_hw)

            other_leases = lease_info.get("other_active_leases") or []
            mismatch_summary = {
                "endpoint_url": cand["endpoint_url"],
                "gpu_tier": cand_tier,
                "vram_total_gb": cand_vram,
                "resident_models": list(pr.get("models") or []),
                "owner_session_slug": (
                    lease_info.get("owner_session_slug")
                    or cand.get("owner_session_slug")
                    or cand.get("session_slug")
                ),
                "active_leases": other_leases,
            }
            mismatched_live_endpoints.append(mismatch_summary)
            if (len(other_leases) > 0 or lease_info.get("corrupt")) and not allow_leased_switch:
                leased_entry = {
                    "endpoint_url": cand["endpoint_url"],
                    "gpu_tier": cand_tier,
                    "vram_total_gb": cand_vram,
                    "resident_models": list(pr.get("models") or []),
                    "owner_session_slug": (
                        lease_info.get("owner_session_slug")
                        or cand.get("owner_session_slug")
                        or cand.get("session_slug")
                    ),
                    "active_leases": other_leases,
                    "corrupt": bool(lease_info.get("corrupt")),
                    "reason": "corrupt_lease_state" if lease_info.get("corrupt") else "leased_by_other_session",
                }
                leased_other_endpoints.append(leased_entry)
                incompatible_live.append(leased_entry)
                continue

            if allowed_tiers is not None and (cand_tier not in allowed_tiers):
                incompatible_live.append({"endpoint_url": cand["endpoint_url"], "gpu_tier": cand_tier, "reason": "tier_not_allowed"})
                continue
            if not _satisfies_explicit_tier_floor(cand_tier, cand_vram, required_gpu_tier):
                incompatible_live.append({"endpoint_url": cand["endpoint_url"], "gpu_tier": cand_tier, "reason": "below_explicit_gpu_floor"})
                continue

            if stack_models:
                compat = verify_stack_vram_compatibility(
                    stack_models,
                    cand_tier or cand_vram,
                    config=config,
                    engine_preference=(_normalize_engine_preference(engine_preference) if engine_preference else "auto"),
                )
            else:
                vram_check_kwargs: Dict[str, Any] = {
                    "available_vram_gb": cand_vram,
                    "active_gpu_tier": cand_tier,
                    "config": config,
                }
                vc_sig = inspect.signature(verify_vram_compatibility)
                if engine_preference and "engine_preference" in vc_sig.parameters:
                    vram_check_kwargs["engine_preference"] = _normalize_engine_preference(engine_preference)
                if merged_hw.get("host_ram_available_gib") is not None and "host_ram_avail_gib" in vc_sig.parameters:
                    vram_check_kwargs["host_ram_avail_gib"] = float(merged_hw["host_ram_available_gib"])
                compat = verify_vram_compatibility(
                    str(target_model or UNIFIED_MODEL_ALIAS),
                    **vram_check_kwargs,
                )

            if compat.get("compatible"):
                enriched = dict(cand)
                if eff_tok:
                    enriched["bearer_token"] = eff_tok
                resolved_tier = cand_tier or str(compat.get("inferred_gpu_tier") or "T4")
                enriched.update(_extract_live_probe_model_metadata(pr, target_model))
                enriched["gpu_tier"] = resolved_tier
                enriched["vram_total_gb"] = cand_vram
                enriched["vram_total_gib"] = cand_vram
                enriched["resident_models"] = list(pr.get("models") or [])
                for hk in ("engine", "checkpoint_id", "memory_placement", "active_context_length", "host_ram_total_gib", "compute_capability", "accelerator_name"):
                    if merged_hw.get(hk) is not None:
                        enriched[hk] = merged_hw[hk]
                enriched["_lease_info"] = lease_info
                enriched["owner_session_slug"] = (
                    lease_info.get("owner_session_slug")
                    or cand.get("owner_session_slug")
                    or cand.get("session_slug")
                )
                sw_lm = (
                    str(
                        lease_info.get("launch_mode")
                        or cand.get("launch_mode")
                        or cand.get("endpoint_launch_mode")
                        or ("manual" if is_manual_launch_record(cand, lease_info) else "")
                    )
                    .strip()
                    .lower()
                    or None
                )
                if sw_lm:
                    enriched["launch_mode"] = sw_lm
                    enriched["endpoint_launch_mode"] = sw_lm
                    enriched["ownership_mode"] = (
                        "manual_colab"
                        if sw_lm == "manual"
                        else ("background_colab" if sw_lm == "background" else sw_lm)
                    )
                    enriched["manual_launch"] = sw_lm == "manual"
                # Prefer tightest fitting warm GPU tier first so large GPUs aren't evicted when T4 fits, then registry priority
                rank_key = (float(cand_vram), cand["_priority_key"])
                compatible_switches.append((rank_key, enriched, compat, pr))
            else:
                incompatible_live.append(
                    {
                        "endpoint_url": cand["endpoint_url"],
                        "gpu_tier": cand_tier,
                        "vram_total_gb": cand_vram,
                        "diagnostic": compat.get("diagnostic"),
                    }
                )

    if compatible_switches:
        compatible_switches.sort(key=lambda item: item[0])
        _, best_cand, best_compat, best_probe = compatible_switches[0]
        return {
            "match_type": "compatible_warm_switch",
            "candidate": best_cand,
            "record": best_cand,
            "vram_check": best_compat,
            "probe": best_probe,
            "probed_count": len(ordered_candidates),
            "incompatible_live_endpoints": incompatible_live,
            "leased_other_endpoints": leased_other_endpoints,
            "mismatched_live_endpoints": mismatched_live_endpoints,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    return {
        "match_type": "none",
        "candidate": None,
        "record": None,
        "probe": None,
        "probed_count": len(ordered_candidates),
        "incompatible_live_endpoints": incompatible_live,
        "leased_other_endpoints": leased_other_endpoints,
        "mismatched_live_endpoints": mismatched_live_endpoints,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def _maybe_sync_standby_small_endpoint(
    record: Optional[Dict[str, Any]],
    project_root: Optional[Path] = None,
    force_sync: bool = False,
) -> None:
    """
    Syncs live small-tier (`T4` / `v5e-1`) endpoints to `<platodoom_home>/standby/endpoint.json`
    so restarting `platodoom` heals `MANUAL_REBOOT_REQUIRED` (`Spec 866 §1`, `§3.2.3`).
    Skips unisolated pytest `tmp_path` calls so mock unit tests never touch `~/.platodoom`.
    """
    if not isinstance(record, dict) or not record.get("endpoint_url"):
        return
    has_isolated_home = bool(
        (os.environ.get("PLATODOOM_CONFIG_DIR") or "").strip()
        or (os.environ.get("PLATODOOM_HOME") or "").strip()
    )
    if not force_sync and not has_isolated_home:
        plato_home = _resolve_platodoom_home()
        if "PYTEST_CURRENT_TEST" in os.environ and not _is_ephemeral_temp_path(plato_home):
            return
        standby_ep = plato_home / "standby" / "endpoint.json"
        if not standby_ep.is_file():
            return
    try:
        from platodoom.standby import sync_standby_from_live_small_endpoint

        sync_standby_from_live_small_endpoint(record)
    except Exception:
        pass


def _is_handshake_timeout_exception(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    reason = getattr(exc, "reason", None)
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return True
    return "timed out" in str(exc).lower()


def _make_record_daemon_alive_predicate(record: Optional[Mapping[str, Any]]) -> Optional[Callable[[], Optional[bool]]]:
    """Returns a live daemon PID check ONLY if `record` tracks an explicitly alive local daemon PID."""
    if not isinstance(record, Mapping):
        return None
    for key in ("owned_daemon_pid", "daemon_pid", "adopted_daemon_pid"):
        raw_pid = record.get(key)
        if isinstance(raw_pid, int) and not isinstance(raw_pid, bool) and raw_pid > 1 and is_pid_alive(raw_pid):
            return lambda _pid=raw_pid: is_pid_alive(_pid)
    return None


def _poll_remote_switch_status(
    base_v1: str,
    headers: Mapping[str, str],
    *,
    target_label: str,
    expected_models: Optional[Sequence[str]] = None,
    poll_interval_sec: float = 2.0,
    max_consecutive_unreachable: int = 10,
    daemon_alive_fn: Optional[Callable[[], Optional[bool]]] = None,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Tuple[bool, str]:
    """Polls `GET {base_v1}/internal/switch-status` (falling back to `/health` + `/v1/models`) until terminal
    `succeeded` / `failed` or confirmed endpoint/daemon loss — with ZERO hardcoded wall-clock countdown deadline.
    """
    norm_base = str(base_v1).strip().rstrip("/")
    if not norm_base.endswith("/v1"):
        norm_base = f"{norm_base}/v1"
    server_root = norm_base[:-3]
    status_url = f"{norm_base}/internal/switch-status"
    health_url = f"{server_root}/health"
    poll_headers = {k: v for k, v in (headers or {}).items() if k.lower() != "content-type"}
    poll_headers.setdefault("Accept", "application/json")
    poll_headers.setdefault("ngrok-skip-browser-warning", "true")

    bearer_tok: Optional[str] = None
    for hk, hv in poll_headers.items():
        if hk.lower() == "authorization" and str(hv).lower().startswith("bearer "):
            bearer_tok = str(hv)[7:].strip() or None
            break

    eff_interval = max(0.05, float(poll_interval_sec))
    eff_max_unreachable = max(1, int(max_consecutive_unreachable))
    consecutive_unreachable = 0
    idle_mismatch_count = 0
    last_stage: Optional[str] = None
    last_report_mono = 0.0

    def _sleep_step() -> Optional[Tuple[bool, str]]:
        if cancel_event is not None:
            if cancel_event.wait(eff_interval):
                return False, f"Switch to '{target_label}' cancelled by operator."
        else:
            time.sleep(eff_interval)
        return None

    while True:
        if cancel_event is not None and cancel_event.is_set():
            return False, f"Switch to '{target_label}' cancelled by operator."

        use_health_fallback = False
        try:
            preq = urllib.request.Request(status_url, headers=poll_headers, method="GET")
            with urllib.request.urlopen(preq, timeout=10.0) as presp:
                pdata = json.loads(presp.read().decode("utf-8", errors="replace") or "{}")
            if isinstance(pdata, dict):
                consecutive_unreachable = 0
                j_st = str(pdata.get("status") or "").strip().lower()
                cur_stage = str(pdata.get("stage") or j_st or "")
                now_mono = time.monotonic()
                if callable(progress_callback) and (cur_stage != last_stage or (now_mono - last_report_mono) >= 10.0):
                    try:
                        progress_callback(pdata)
                    except Exception:
                        pass
                    last_stage = cur_stage
                    last_report_mono = now_mono

                if j_st == "succeeded":
                    res_obj = pdata.get("result") if isinstance(pdata.get("result"), dict) else {}
                    if res_obj.get("ok") is False:
                        return False, str(
                            res_obj.get("diagnostic") or res_obj.get("error") or f"async switch to '{target_label}' returned ok=False"
                        )
                    return True, ""
                if j_st == "failed":
                    res_obj = pdata.get("result") if isinstance(pdata.get("result"), dict) else {}
                    return False, str(
                        res_obj.get("diagnostic")
                        or res_obj.get("error")
                        or pdata.get("diagnostic")
                        or pdata.get("error")
                        or f"async switch to '{target_label}' failed"
                    )
                if j_st == "running":
                    idle_mismatch_count = 0
                    cancelled = _sleep_step()
                    if cancelled is not None:
                        return cancelled
                    continue
                use_health_fallback = True
            else:
                use_health_fallback = True
        except urllib.error.HTTPError as http_err:
            if http_err.code in (401, 403):
                return False, f"HTTP {http_err.code} Unauthorized polling /v1/internal/switch-status for '{target_label}'."
            if http_err.code == 404:
                use_health_fallback = True
            else:
                if callable(daemon_alive_fn) and daemon_alive_fn() is False:
                    return False, f"Remote Colab daemon terminated mid-switch to '{target_label}' (HTTP {http_err.code})."
                consecutive_unreachable += 1
                if consecutive_unreachable >= eff_max_unreachable:
                    return (
                        False,
                        f"Remote endpoint unreachable for {consecutive_unreachable} consecutive switch-status polls "
                        f"(HTTP {http_err.code}) while switching to '{target_label}'.",
                    )
                cancelled = _sleep_step()
                if cancelled is not None:
                    return cancelled
                continue
        except KeyboardInterrupt:
            raise
        except Exception as exc:
            if callable(daemon_alive_fn) and daemon_alive_fn() is False:
                return False, f"Remote Colab daemon terminated mid-switch to '{target_label}' ({type(exc).__name__}: {exc})."
            consecutive_unreachable += 1
            if consecutive_unreachable >= eff_max_unreachable:
                return (
                    False,
                    f"Remote endpoint unreachable for {consecutive_unreachable} consecutive switch-status polls "
                    f"({type(exc).__name__}: {exc}) while switching to '{target_label}'.",
                )
            cancelled = _sleep_step()
            if cancelled is not None:
                return cancelled
            continue

        if use_health_fallback:
            hdata: Optional[Dict[str, Any]] = None
            health_err_desc = ""
            try:
                hreq = urllib.request.Request(health_url, headers=poll_headers, method="GET")
                with urllib.request.urlopen(hreq, timeout=5.0) as hresp:
                    raw_h = hresp.read().decode("utf-8", errors="replace")
                    parsed_h = json.loads(raw_h) if raw_h.strip() else {}
                    if isinstance(parsed_h, dict):
                        hdata = parsed_h
            except urllib.error.HTTPError as herr:
                if herr.code in (401, 403):
                    return False, f"HTTP {herr.code} Unauthorized probing /health for '{target_label}'."
                try:
                    raw_h = herr.read().decode("utf-8", errors="replace")
                    parsed_h = json.loads(raw_h) if raw_h.strip() else {}
                    if isinstance(parsed_h, dict) and herr.code == 503 and parsed_h.get("status"):
                        hdata = parsed_h
                    else:
                        health_err_desc = f"HTTP {herr.code}"
                except Exception:
                    health_err_desc = f"HTTP {herr.code}"
            except KeyboardInterrupt:
                raise
            except Exception as hexc:
                health_err_desc = f"{type(hexc).__name__}: {hexc}"

            if hdata is None:
                if callable(daemon_alive_fn) and daemon_alive_fn() is False:
                    return False, f"Remote Colab daemon terminated mid-switch to '{target_label}' ({health_err_desc})."
                consecutive_unreachable += 1
                if consecutive_unreachable >= eff_max_unreachable:
                    return (
                        False,
                        f"Remote endpoint unreachable for {consecutive_unreachable} consecutive polls "
                        f"({health_err_desc}) while switching to '{target_label}'.",
                    )
                cancelled = _sleep_step()
                if cancelled is not None:
                    return cancelled
                continue

            consecutive_unreachable = 0
            h_status = str(hdata.get("status") or "").strip().lower()
            last_err = hdata.get("last_switch_error") or hdata.get("last_error_excerpt")
            if h_status == "switching":
                idle_mismatch_count = 0
                cancelled = _sleep_step()
                if cancelled is not None:
                    return cancelled
                continue
            if h_status == "crashed" or (h_status == "unloaded" and last_err):
                return False, f"Remote switch to '{target_label}' failed ({h_status}): {last_err or 'engine crashed/unloaded'}"

            expected_arg: Any = list(expected_models) if expected_models else target_label
            probe = probe_colab_qwen_endpoint(
                norm_base,
                api_key=bearer_tok,
                bearer_token=bearer_tok,
                timeout_sec=5.0,
                verify_inference=False,
                expected_model=expected_arg,
            )
            if probe.get("online"):
                return True, ""
            if probe.get("auth_error"):
                return False, f"HTTP 401 Unauthorized probing /v1/models after switch to '{target_label}'."
            idle_mismatch_count += 1
            if idle_mismatch_count >= 3:
                return (
                    False,
                    f"Remote switch status is idle and expected target '{target_label}' is not loaded on {norm_base} "
                    f"(served={probe.get('models')}, error={probe.get('error')}).",
                )
            cancelled = _sleep_step()
            if cancelled is not None:
                return cancelled


def _attempt_inplace_endpoint_model_switch(
    endpoint_url: str,
    target_model: str,
    bearer_token: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    available_vram_gb: Optional[float] = None,
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    *,
    poll_interval_sec: float = 2.0,
    max_consecutive_unreachable: int = 10,
    daemon_alive_fn: Optional[Callable[[], Optional[bool]]] = None,
) -> Tuple[bool, str]:
    """Attempts an in-place physical model or cross-engine switch via tunnel-safe async `POST /v1/internal/switch-model` + live `/v1/internal/switch-status` polling (zero wall-clock countdown)."""
    base_v1 = str(endpoint_url).strip().rstrip("/")
    if not base_v1.endswith("/v1"):
        base_v1 = f"{base_v1}/v1"
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
    }
    if bearer_token and bearer_token != "EMPTY":
        headers["Authorization"] = f"Bearer {bearer_token}"

    req_body: Dict[str, Any] = {"model_alias": target_model}
    if enable_vision is not None:
        req_body["enable_vision"] = bool(enable_vision)
    if engine_preference:
        req_body["engine_preference"] = _normalize_engine_preference(engine_preference)
    if gguf_repo_id:
        req_body["gguf_repo_id"] = str(gguf_repo_id).strip()
    if gguf_file:
        req_body["gguf_file"] = str(gguf_file).strip()
    if max_model_len is not None and int(max_model_len) > 0:
        req_body["max_model_len"] = int(max_model_len)
    try:
        from platodoom.catalog import resolve_model_profile, verify_vram_compatibility

        prof = resolve_model_profile(target_model, config=config)
        req_body.update(
            {
                "hf_repo_id": prof.get("hf_repo_id", target_model),
                "source": str(prof.get("source") or "hf_hub"),
                "storage_uri": prof.get("storage_uri"),
                "gcs_bucket": prof.get("gcs_bucket"),
                "gcs_prefix": prof.get("gcs_prefix"),
                "fallback_hf_repo_id": prof.get("fallback_hf_repo_id"),
            }
        )
        if available_vram_gb is not None:
            vcheck = verify_vram_compatibility(
                target_model,
                float(available_vram_gb),
                config=config,
                engine_preference=engine_preference,
                gguf_repo_id=gguf_repo_id,
                gguf_file=gguf_file,
                enable_vision=bool(enable_vision is True),
            )
            if vcheck.get("selected_precision"):
                req_body["precision"] = vcheck["selected_precision"]
            if vcheck.get("resolved_checkpoint_repo_id"):
                req_body["hf_repo_id"] = str(vcheck["resolved_checkpoint_repo_id"])
            elif vcheck.get("selected_repo"):
                req_body["hf_repo_id"] = str(vcheck["selected_repo"])
        elif "@" in str(target_model):
            from platodoom.catalog import resolve_model_precision_variant
            vinfo = resolve_model_precision_variant(target_model, config=config)
            if vinfo.get("precision"):
                req_body["precision"] = str(vinfo["precision"])
            if vinfo.get("hf_repo_id"):
                req_body["hf_repo_id"] = str(vinfo["hf_repo_id"])
    except Exception:
        pass

    req_body["async"] = True
    payload = json.dumps(req_body).encode("utf-8")
    req = urllib.request.Request(f"{base_v1}/internal/switch-model", data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30.0) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            body = json.loads(raw) if raw.strip() else {}
            if isinstance(body, dict) and (getattr(resp, "status", 200) == 202 or body.get("accepted") is True):
                return _poll_remote_switch_status(
                    base_v1,
                    headers,
                    target_label=str(target_model),
                    poll_interval_sec=poll_interval_sec,
                    max_consecutive_unreachable=max_consecutive_unreachable,
                    daemon_alive_fn=daemon_alive_fn,
                )
            if isinstance(body, dict) and body.get("ok") is False:
                return False, str(body.get("diagnostic") or body.get("reason") or body.get("error") or "switch_model returned ok=False")
            return True, ""
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = str(http_err)
        if http_err.code == 524 or (http_err.code == 503 and "ERR_NGROK_3004" in err_body):
            return _poll_remote_switch_status(
                base_v1,
                headers,
                target_label=str(target_model),
                poll_interval_sec=poll_interval_sec,
                max_consecutive_unreachable=max_consecutive_unreachable,
                daemon_alive_fn=daemon_alive_fn,
            )
        return False, f"HTTP {http_err.code}: {err_body[:240]}"
    except Exception as exc:
        if _is_handshake_timeout_exception(exc):
            return _poll_remote_switch_status(
                base_v1,
                headers,
                target_label=str(target_model),
                poll_interval_sec=poll_interval_sec,
                max_consecutive_unreachable=max_consecutive_unreachable,
                daemon_alive_fn=daemon_alive_fn,
            )
        return False, f"{type(exc).__name__}: {exc}"


def _attempt_inplace_endpoint_stack_load(
    endpoint_url: str,
    models: List[Dict[str, Any]],
    stack_preset: Optional[str] = None,
    bearer_token: Optional[str] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    enable_vision: Optional[bool] = None,
    *,
    poll_interval_sec: float = 2.0,
    max_consecutive_unreachable: int = 10,
    daemon_alive_fn: Optional[Callable[[], Optional[bool]]] = None,
) -> Tuple[bool, str]:
    """Attempts an in-place co-resident stack load via tunnel-safe async `POST /v1/internal/load-stack` + live `/v1/internal/switch-status` polling (zero wall-clock countdown)."""
    base_v1 = str(endpoint_url).strip().rstrip("/")
    if not base_v1.endswith("/v1"):
        base_v1 = f"{base_v1}/v1"
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
    }
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    req_obj: Dict[str, Any] = {"models": models, "stack_preset": stack_preset, "async": True}
    if agent_counts is not None:
        req_obj["agent_counts"] = dict(agent_counts)
    if enable_vision is not None:
        req_obj["enable_vision"] = bool(enable_vision)

    expected_models: List[str] = []
    for item in models or []:
        if isinstance(item, Mapping):
            raw_a = str(item.get("alias") or item.get("model_alias") or item.get("model") or "").split("@", 1)[0].strip()
            ag = int(item.get("agent_count", (agent_counts or {}).get(raw_a, 1)))
            if raw_a and ag > 0:
                expected_models.append(raw_a)
        else:
            raw_a = str(item).split("@", 1)[0].strip()
            ag = int((agent_counts or {}).get(raw_a, 1))
            if raw_a and ag > 0:
                expected_models.append(raw_a)
    target_label = ",".join(expected_models) if expected_models else str(stack_preset or "stack")

    payload = json.dumps(req_obj).encode("utf-8")
    req = urllib.request.Request(f"{base_v1}/internal/load-stack", data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30.0) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            body = json.loads(raw) if raw.strip() else {}
            if isinstance(body, dict) and (getattr(resp, "status", 200) == 202 or body.get("accepted") is True):
                return _poll_remote_switch_status(
                    base_v1,
                    headers,
                    target_label=target_label,
                    expected_models=expected_models or None,
                    poll_interval_sec=poll_interval_sec,
                    max_consecutive_unreachable=max_consecutive_unreachable,
                    daemon_alive_fn=daemon_alive_fn,
                )
            if isinstance(body, dict) and body.get("ok") is False:
                return False, str(body.get("diagnostic") or body.get("error") or "load_model_stack returned ok=False")
            return True, ""
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = str(http_err)
        if http_err.code == 524 or (http_err.code == 503 and "ERR_NGROK_3004" in err_body):
            return _poll_remote_switch_status(
                base_v1,
                headers,
                target_label=target_label,
                expected_models=expected_models or None,
                poll_interval_sec=poll_interval_sec,
                max_consecutive_unreachable=max_consecutive_unreachable,
                daemon_alive_fn=daemon_alive_fn,
            )
        return False, f"HTTP {http_err.code}: {err_body[:240]}"
    except Exception as exc:
        if _is_handshake_timeout_exception(exc):
            return _poll_remote_switch_status(
                base_v1,
                headers,
                target_label=target_label,
                expected_models=expected_models or None,
                poll_interval_sec=poll_interval_sec,
                max_consecutive_unreachable=max_consecutive_unreachable,
                daemon_alive_fn=daemon_alive_fn,
            )
        return False, f"{type(exc).__name__}: {exc}"


def ensure_colab_serving_endpoint(
    repo_dir: Optional[Path | str] = None,
    explicit_url: Optional[str] = None,
    timeout_sec: float = 5.0,
    auto_provision: bool = True,
    include_global: bool = False,
    open_browser: bool = False,
    headless_launch: bool = False,
    wait_for_tunnel_sec: float = 0.0,
    gpu_profile: Optional[Dict[str, Any]] = None,
    verify_inference: bool = False,
    session_slug: Optional[str] = None,
    model_alias: Optional[str] = None,
    bearer_token: Optional[str] = None,
    verify_daemon_liveness: bool = True,
    gpu_override: Optional[str] = None,
    max_parallel_agents: Optional[int] = None,
    stack_preset: Optional[str] = None,
    stack_models: Optional[List[Any]] = None,
    allow_cross_registry_warm: bool = True,
    explicit_gpu_requested: bool = False,
    storage_uri: Optional[str] = None,
    force_reprovision: bool = False,
    sync_standby: bool = False,
    max_wait_sec: Optional[float] = None,
    agent_counts: Optional[Mapping[str, int]] = None,
    model_allocations: Optional[Any] = None,
    new_gpu: bool = False,
    force_switch: bool = False,
    consumer_type: str = "cli",
    enable_vision: Optional[bool] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    max_model_len: Optional[int] = None,
    launch_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Discovers and verifies a per-directory or interactive-session Colab serving endpoint or provisions one via Keep-Alive Daemon."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    effective_slug = str(session_slug).strip() if (session_slug and str(session_slug).strip()) else dir_slug
    target_model = str(model_alias or UNIFIED_MODEL_ALIAS)
    requested_launch_mode = str(launch_mode or "").strip().lower() or None
    effective_bearer = str(
        bearer_token
        or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or ""
    ).strip() or None

    def _register_owner_lease_for_record(rec: Dict[str, Any]) -> Dict[str, Any]:
        ep_u = str(rec.get("endpoint_url") or "").strip()
        if not ep_u:
            return rec
        rec_is_manual = is_manual_launch_record(rec) or (requested_launch_mode == "manual")
        d_pid = None if rec_is_manual else (rec.get("owned_daemon_pid") or rec.get("daemon_pid"))
        eff_dpid = int(d_pid) if (isinstance(d_pid, int) and not isinstance(d_pid, bool) and d_pid > 1) else None
        eff_lm = (
            "manual"
            if rec_is_manual
            else (
                str(rec.get("launch_mode") or requested_launch_mode or ("background" if eff_dpid else "")).strip().lower()
                or None
            )
        )
        eff_tier = str(
            rec.get("gpu_tier")
            or rec.get("gpu_type")
            or rec.get("colab_gpu_type")
            or (gpu_profile or {}).get("gpu_type")
            or ""
        ).strip() or None
        try:
            acquire_lease(
                ep_u,
                session_slug=effective_slug,
                role="owner",
                consumer_type=consumer_type,
                consumer_pid=os.getpid(),
                model_alias=str(rec.get("active_model") or rec.get("model") or target_model),
                gpu_tier=eff_tier,
                daemon_pid=eff_dpid,
                daemon_session_slug=effective_slug,
                launch_mode=eff_lm,
                workspace_dir=project_root,
            )
        except Exception:
            pass
        enriched = dict(rec)
        enriched["gpu_role"] = "owner"
        enriched["owner_session_slug"] = effective_slug
        enriched["owner_pid"] = os.getpid()
        enriched["owned_daemon_pid"] = eff_dpid
        if rec_is_manual:
            enriched["daemon_pid"] = None
        enriched["daemon_session_slug"] = effective_slug
        if eff_lm:
            enriched["launch_mode"] = eff_lm
            enriched["endpoint_launch_mode"] = eff_lm
            enriched["ownership_mode"] = (
                "manual_colab" if eff_lm == "manual" else ("background_colab" if eff_lm == "background" else eff_lm)
            )
            enriched["manual_launch"] = eff_lm == "manual"
        return enriched

    if gpu_profile is None and (gpu_override or session_slug or model_alias or stack_preset or stack_models or agent_counts is not None or model_allocations is not None):
        gpu_profile = read_gpu_routing_profile(
            repo_dir=project_root,
            gpu_override=gpu_override,
            session_slug=session_slug,
            model_alias=model_alias,
            stack_preset=stack_preset,
            stack_models=list(stack_models) if stack_models else None,
            agent_counts=agent_counts,
            model_allocations=model_allocations,
            engine_preference=engine_preference,
            enable_vision=enable_vision,
        )
    elif gpu_profile is not None and gpu_override:
        gpu_profile = dict(gpu_profile)
        gpu_profile["gpu_type"] = gpu_override
        gpu_profile["colab_gpu_type"] = "A100" if gpu_override == "A100-80GB" else gpu_override
        gpu_profile["override_mode"] = gpu_override

    resolved_stack_specs: Optional[List[Dict[str, Any]]] = None
    resolved_all_specs: Optional[List[Dict[str, Any]]] = None
    resolved_ag_counts: Optional[Dict[str, int]] = dict(agent_counts) if isinstance(agent_counts, Mapping) else (gpu_profile or {}).get("agent_counts")
    prof_preset = (gpu_profile or {}).get("stack_preset")
    eff_stack_preset = stack_preset or (
        prof_preset if prof_preset and str(prof_preset).strip().lower() != "solo" else None
    )
    raw_stack_models = stack_models or (gpu_profile or {}).get("stack_models")
    if (model_allocations is not None or agent_counts is not None) and callable(_resolve_ssot_multi_model_agents):
        tier_for_stack = str(
            gpu_override
            or (gpu_profile or {}).get("gpu_type")
            or (gpu_profile or {}).get("colab_gpu_type")
            or "auto"
        )
        alloc_input = model_allocations if model_allocations is not None else (
            [{**(dict(m) if isinstance(m, Mapping) else {"model": str(m)}), "agent_count": int((agent_counts or {}).get((m.get("alias") if isinstance(m, Mapping) else str(m).split("@", 1)[0]), 1))} for m in raw_stack_models]
            if raw_stack_models else dict(agent_counts or {})
        )
        alloc_res = _resolve_ssot_multi_model_agents(
            alloc_input,
            gpu_tier=tier_for_stack,
            engine_preference=engine_preference or "auto",
            enable_vision=bool(enable_vision),
        )
        resolved_stack_specs = [dict(m) for m in alloc_res["active_models"]]
        resolved_all_specs = [dict(m) for m in alloc_res["all_models"]]
        resolved_ag_counts = dict(alloc_res["agent_counts"])
        if resolved_stack_specs and not model_alias:
            target_model = str(resolved_stack_specs[0]["alias"])
    elif (eff_stack_preset or raw_stack_models) and callable(_resolve_ssot_stack):
        tier_for_stack = str(
            gpu_override
            or (gpu_profile or {}).get("gpu_type")
            or (gpu_profile or {}).get("colab_gpu_type")
            or "T4"
        )
        stk_res = _resolve_ssot_stack(
            tier_for_stack,
            stack_preset=str(eff_stack_preset) if eff_stack_preset else None,
            model_alias=model_alias,
            stack_models=list(raw_stack_models) if raw_stack_models else None,
            engine_preference=engine_preference or "auto",
            enable_vision=bool(enable_vision),
        )
        resolved_stack_specs = [dict(m) for m in stk_res["models"]]
        resolved_all_specs = resolved_stack_specs
        eff_stack_preset = stk_res.get("stack_preset") or eff_stack_preset

    probe_expected_model: Any = [m["alias"] for m in resolved_stack_specs] if resolved_stack_specs else model_alias

    if gpu_profile is not None and max_parallel_agents is not None:
        gpu_profile = dict(gpu_profile)
        gpu_profile["max_num_seqs"] = int(max_parallel_agents)
        gpu_profile["maxNumSeqs"] = int(max_parallel_agents)
        gpu_profile["max_parallel_agents"] = int(max_parallel_agents)
        gpu_profile["maxParallelAgents"] = int(max_parallel_agents)

    effective_gpu_override = str(
        gpu_override
        or (gpu_profile or {}).get("override_mode")
        or (gpu_profile or {}).get("colab_gpu_type")
        or ""
    ).strip() or None
    if effective_gpu_override in ("auto", "None"):
        effective_gpu_override = None

    # Guard n=0 (None / Cloud API Only): never provision a Colab GPU when 0 Qwen models are active
    if (
        not explicit_url
        and gpu_profile
        and int(gpu_profile.get("total_qwen_models", 1)) == 0
        and str(gpu_profile.get("colab_gpu_type", "")) in ("", "None")
    ):
        msg = "n=0 active Qwen models assigned — all enabled tasks route through Cloud APIs; no Colab GPU required."
        mark_endpoint_offline(repo_dir=project_root, reason=msg, include_global=include_global, session_slug=session_slug)
        raise RuntimeError(msg)

    if explicit_url:
        probe = probe_colab_qwen_endpoint(
            explicit_url,
            api_key=effective_bearer,
            bearer_token=effective_bearer,
            expected_model=probe_expected_model,
            timeout_sec=timeout_sec,
            verify_inference=verify_inference,
        )
        if not probe["online"] and probe_expected_model and probe.get("model_mismatch"):
            if resolved_stack_specs is not None:
                sw_ok, sw_err = _attempt_inplace_endpoint_stack_load(
                    explicit_url,
                    resolved_all_specs or resolved_stack_specs,
                    stack_preset=eff_stack_preset,
                    bearer_token=effective_bearer,
                    agent_counts=resolved_ag_counts,
                    enable_vision=enable_vision,
                )
            else:
                sw_ok, sw_err = _attempt_inplace_endpoint_model_switch(
                    explicit_url,
                    str(model_alias),
                    bearer_token=effective_bearer,
                    enable_vision=enable_vision,
                    engine_preference=engine_preference,
                    gguf_repo_id=gguf_repo_id,
                    gguf_file=gguf_file,
                    max_model_len=max_model_len,
                )
            if sw_ok:
                probe = probe_colab_qwen_endpoint(
                    explicit_url,
                    api_key=effective_bearer,
                    bearer_token=effective_bearer,
                    expected_model=probe_expected_model,
                    timeout_sec=timeout_sec,
                    verify_inference=verify_inference,
                )
            else:
                probe["error"] = f"{probe.get('error')}; in-place switch failed: {sw_err}"
        if probe["online"]:
            return register_colab_qwen_endpoint(
                explicit_url,
                metadata={
                    "latency_ms": probe["latency_ms"],
                    "inference_verified": bool(probe.get("inference_verified", verify_inference)),
                    "served_models": probe["models"],
                    "daemon_pid": os.getpid(),
                    **({"bearer_token": effective_bearer} if effective_bearer else {}),
                    **({"active_model": model_alias} if model_alias else {}),
                    **({"stack_preset": eff_stack_preset} if eff_stack_preset else {}),
                    **_extract_live_probe_model_metadata(probe, model_alias),
                },
                repo_dir=project_root,
                include_global=include_global,
                session_slug=session_slug,
            )
        mark_endpoint_offline(
            repo_dir=project_root,
            reason=f"Explicit Colab endpoint {explicit_url} failed health check: {probe.get('error')}",
            include_global=include_global,
            session_slug=session_slug,
        )
        raise RuntimeError(
            f"Explicit Colab endpoint {explicit_url} failed health check: {probe.get('error')}"
        )

    # 1. Check local per-directory / session registry (bypassed completely when new_gpu=True)
    existing = (
        None
        if (force_reprovision or new_gpu)
        else read_registered_endpoint(project_root, include_global=include_global, session_slug=session_slug)
    )
    requested_gpu_type = str((gpu_profile or {}).get("colab_gpu_type") or "")
    existing_gpu_type = str((existing or {}).get("colab_gpu_type") or (existing or {}).get("gpu_type") or "")
    tier_mismatch = bool(
        headless_launch
        and requested_gpu_type
        and requested_gpu_type not in ("", "None")
        and existing_gpu_type
        and existing_gpu_type not in ("", "None")
        and requested_gpu_type != existing_gpu_type
    )
    if tier_mismatch:
        existing_is_borrower = str((existing or {}).get("gpu_role") or "").strip().lower() == "borrower"
        if not existing_is_borrower:
            existing_ep_u = str((existing or {}).get("endpoint_url") or "").strip()
            existing_leases = (
                inspect_endpoint_leases(existing_ep_u, viewer_session_slug=effective_slug)
                if existing_ep_u
                else {}
            )
            if not (existing_leases.get("other_active_leases") or []) and not is_manual_launch_record(existing, existing_leases):
                terminate_directory_daemon(project_root, session_slug=session_slug)
        existing = None

    unattended_rejection_reason: Optional[str] = None
    existing_was_unreachable: bool = False

    if existing and existing.get("endpoint_url"):
        cand_url = str(existing["endpoint_url"])
        cand_lease_info = inspect_endpoint_leases(cand_url, viewer_session_slug=effective_slug)
        if str(cand_lease_info.get("status") or "").lower() == "offline":
            existing_was_unreachable = True
            existing = None
        else:
            # Prefer the discovered record's platodoom-managed bearer_token so a freshly generated
            # random token from a borrowing session never overwrites the warm server's auth token.
            tok = existing.get("bearer_token") or existing.get("auth_token") or effective_bearer
            probe = probe_colab_qwen_endpoint(
                cand_url,
                api_key=str(tok) if tok else None,
                bearer_token=str(tok) if tok else None,
                expected_model=probe_expected_model,
                timeout_sec=min(timeout_sec, 5.0),
                verify_inference=verify_inference,
            )
            if (
                not probe.get("online")
                and (probe.get("auth_error") or probe.get("unauthorized"))
                and effective_bearer
                and str(effective_bearer) != str(tok)
            ):
                tok = effective_bearer
                probe = probe_colab_qwen_endpoint(
                    cand_url,
                    api_key=str(tok),
                    bearer_token=str(tok),
                    expected_model=probe_expected_model,
                    timeout_sec=min(timeout_sec, 5.0),
                    verify_inference=verify_inference,
                )
            daemon_ok = (not verify_daemon_liveness) or (existing.get("source") == "env") or is_endpoint_daemon_verified(
                existing, project_root, session_slug=session_slug
            )
            if not probe["online"] and probe_expected_model and probe.get("model_mismatch") and daemon_ok:
                other_active = cand_lease_info.get("other_active_leases") or []
                if (len(other_active) > 0 or cand_lease_info.get("corrupt")) and not force_switch:
                    holders_txt = ", ".join(
                        str(e.get("session_slug") or e.get("lease_id") or "unknown") for e in other_active
                    ) or "corrupt lease state"
                    print(
                        f"[platodoom] Existing endpoint {cand_url} is actively leased by {holders_txt}; "
                        f"refusing in-place model switch to '{target_model}' and provisioning an isolated GPU.",
                        file=sys.stderr,
                    )
                    if not auto_provision:
                        unattended_rejection_reason = (
                            f"Active endpoint {cand_url} is actively leased by {holders_txt}; "
                            f"refusing in-place model switch to '{probe_expected_model}'."
                        )
                    else:
                        existing = None
                else:
                    existing_daemon_alive_fn = _make_record_daemon_alive_predicate(existing)
                    if resolved_stack_specs is not None:
                        sw_ok, sw_err = _attempt_inplace_endpoint_stack_load(
                            cand_url,
                            resolved_all_specs or resolved_stack_specs,
                            stack_preset=eff_stack_preset,
                            bearer_token=str(tok) if tok else None,
                            agent_counts=resolved_ag_counts,
                            enable_vision=enable_vision,
                            daemon_alive_fn=existing_daemon_alive_fn,
                        )
                    else:
                        sw_ok, sw_err = _attempt_inplace_endpoint_model_switch(
                            cand_url,
                            str(model_alias),
                            bearer_token=str(tok) if tok else None,
                            enable_vision=enable_vision,
                            engine_preference=engine_preference,
                            gguf_repo_id=gguf_repo_id,
                            gguf_file=gguf_file,
                            max_model_len=max_model_len,
                            daemon_alive_fn=existing_daemon_alive_fn,
                        )
                    if sw_ok:
                        probe = probe_colab_qwen_endpoint(
                            cand_url,
                            api_key=str(tok) if tok else None,
                            bearer_token=str(tok) if tok else None,
                            expected_model=probe_expected_model,
                            timeout_sec=min(timeout_sec, 5.0),
                            verify_inference=verify_inference,
                        )
                    else:
                        if auto_provision:
                            if str(existing.get("gpu_role") or "").strip().lower() != "borrower" and not is_manual_launch_record(existing, cand_lease_info):
                                terminate_directory_daemon(project_root, session_slug=session_slug)
                        else:
                            unattended_rejection_reason = (
                                f"Active endpoint {cand_url} is serving {probe.get('models')} instead of '{probe_expected_model}', "
                                f"and in-place switch failed ({sw_err})."
                            )
            if existing is not None and probe["online"]:
                # Enforce FR-7.1: Never adopt an unattended tunnel URL without a verified live daemon_pid
                if daemon_ok:
                    record = register_colab_qwen_endpoint(
                        cand_url,
                        metadata={
                            **(existing if isinstance(existing, dict) else {}),
                            "latency_ms": probe["latency_ms"],
                            "inference_verified": bool(probe.get("inference_verified", True)),
                            "served_models": probe["models"],
                            **({"active_model": model_alias} if model_alias else {}),
                            "message": f"Connected ({probe['latency_ms']}ms) — Serving {target_model}",
                            **_extract_live_probe_model_metadata(probe, target_model),
                        },
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
                    _maybe_sync_standby_small_endpoint(record, project_root=project_root, force_sync=sync_standby)
                    return record
                else:
                    unattended_rejection_reason = (
                        f"Unattended tunnel rejected (FR-7.1): endpoint {cand_url} has no verified live Keep-Alive Daemon PID."
                    )
                    mark_endpoint_offline(
                        repo_dir=project_root,
                        reason=unattended_rejection_reason,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
            elif existing is not None and not is_directory_daemon_alive(project_root, session_slug=session_slug):
                existing_was_unreachable = bool(not probe.get("model_mismatch") and unattended_rejection_reason is None)
                mark_endpoint_offline(
                    repo_dir=project_root,
                    reason=str(unattended_rejection_reason or probe.get("error") or "unreachable"),
                    include_global=include_global,
                    session_slug=session_slug,
                )

    # 1b. Cross-Registry Warm Endpoint Discovery (< 1.0 s exact attach & safe idle switch; bypassed when new_gpu=True)
    if (
        (not existing or not str(existing.get("endpoint_url") or "").strip() or existing_was_unreachable)
        and not force_reprovision
        and not new_gpu
        and unattended_rejection_reason is None
        and allow_cross_registry_warm
    ):
        warm_res = discover_warm_colab_endpoints(
            repo_dir=project_root,
            target_model=target_model,
            exclude_session_slug=session_slug,
            required_gpu_tier=(gpu_override if explicit_gpu_requested else None),
            stack_models=resolved_stack_specs,
            probe_timeout_sec=min(3.5, max(0.5, float(timeout_sec))),
            allow_leased_switch=force_switch,
            engine_preference=engine_preference,
        )
        warm_match = warm_res.get("match_type")
        warm_cand = warm_res.get("candidate")
        warm_probe = warm_res.get("probe") or {}
        leased_others = warm_res.get("leased_other_endpoints") or []
        mismatched_live = warm_res.get("mismatched_live_endpoints") or []
        if leased_others and warm_match == "none":
            first_l = leased_others[0]
            l_models = ", ".join(first_l.get("resident_models") or ["unknown"])
            l_holders = ", ".join(
                str(e.get("session_slug") or e.get("lease_id") or "unknown")
                for e in (first_l.get("active_leases") or [])
            ) or str(first_l.get("owner_session_slug") or "active session")
            print(
                f"[platodoom] Existing warm GPU ({l_models} on {first_l.get('gpu_tier') or 'GPU'}) is actively leased "
                f"by {l_holders}; leaving it untouched (requested '{target_model}').",
                file=sys.stderr,
            )
            if not auto_provision:
                unattended_rejection_reason = (
                    f"Warm endpoint {first_l.get('endpoint_url')} is actively serving {first_l.get('resident_models')} "
                    f"instead of requested '{target_model}' (leased by {l_holders}; refusing to switch or hijack)."
                )
        elif mismatched_live and warm_match == "none" and not auto_provision:
            first_m = mismatched_live[0]
            unattended_rejection_reason = (
                f"Warm endpoint {first_m.get('endpoint_url')} is currently serving {first_m.get('resident_models')} "
                f"instead of requested '{target_model}' (refusing to switch in warm-only mode)."
            )

        if warm_match == "exact_model_loaded" and isinstance(warm_cand, dict) and warm_cand.get("endpoint_url"):
            adopted_url = str(warm_cand["endpoint_url"])
            adopted_tok = resolve_serving_bearer_token(record=warm_cand)
            eff_adopted_tok = adopted_tok if adopted_tok != "EMPTY" else effective_bearer
            lease_meta = warm_cand.get("_lease_info") if isinstance(warm_cand.get("_lease_info"), dict) else {}
            owner_slug = (
                lease_meta.get("owner_session_slug")
                or warm_cand.get("owner_session_slug")
                or warm_cand.get("session_slug")
            )
            raw_cand_pid = lease_meta.get("owner_daemon_pid") or warm_cand.get("owned_daemon_pid") or warm_cand.get("daemon_pid")
            adopted_live_pid = (
                int(raw_cand_pid)
                if isinstance(raw_cand_pid, int) and is_pid_alive(raw_cand_pid)
                else None
            )
            adopted_tier = str(
                warm_cand.get("gpu_tier")
                or warm_cand.get("gpu_type")
                or warm_cand.get("colab_gpu_type")
                or effective_gpu_override
                or "T4"
            )
            lease_acq = acquire_lease(
                adopted_url,
                session_slug=effective_slug,
                role="borrower",
                consumer_type=consumer_type,
                consumer_pid=os.getpid(),
                model_alias=target_model,
                gpu_tier=adopted_tier,
            )
            if lease_acq.get("ok"):
                adopted_lm = (
                    str(
                        lease_meta.get("launch_mode")
                        or warm_cand.get("launch_mode")
                        or warm_cand.get("endpoint_launch_mode")
                        or ("manual" if is_manual_launch_record(warm_cand, lease_meta) else ("background" if adopted_live_pid else ""))
                    )
                    .strip()
                    .lower()
                    or None
                )
                adopted_rec = register_colab_qwen_endpoint(
                    adopted_url,
                    metadata={
                        "latency_ms": warm_probe.get("latency_ms", 0.0),
                        "inference_verified": bool(warm_probe.get("inference_verified", False)),
                        "served_models": warm_probe.get("models") or warm_cand.get("resident_models") or [target_model],
                        "resident_models": warm_probe.get("models") or warm_cand.get("resident_models") or [target_model],
                        "gpu_role": "borrower",
                        "owner_session_slug": owner_slug,
                        "daemon_session_slug": lease_meta.get("daemon_session_slug") or owner_slug,
                        "owned_daemon_pid": None,
                        "daemon_pid": None,
                        "adopted_daemon_pid": adopted_live_pid,
                        **({"launch_mode": adopted_lm, "endpoint_launch_mode": adopted_lm, "ownership_mode": ("manual_colab" if adopted_lm == "manual" else ("background_colab" if adopted_lm == "background" else adopted_lm)), "manual_launch": adopted_lm == "manual"} if adopted_lm else {}),
                        "gpu_tier": adopted_tier,
                        "gpu_type": adopted_tier,
                        "colab_gpu_type": adopted_tier,
                        "vram_total_gb": warm_cand.get("vram_total_gb", 15.8),
                        "adopted_from_registry": warm_cand.get("_registry_source"),
                        "warm_attached": True,
                        **({"bearer_token": eff_adopted_tok} if eff_adopted_tok else {}),
                        "active_model": target_model,
                        **({"stack_preset": eff_stack_preset} if eff_stack_preset else {}),
                        "message": f"Warm-attached as borrower ({warm_probe.get('latency_ms', 0.0)}ms) — Serving {target_model}",
                        **_extract_live_probe_model_metadata(warm_probe, target_model),
                    },
                    repo_dir=project_root,
                    include_global=include_global,
                    session_slug=session_slug,
                )
                _maybe_sync_standby_small_endpoint(adopted_rec, project_root=project_root, force_sync=sync_standby)
                return adopted_rec

        if warm_match == "compatible_warm_switch" and isinstance(warm_cand, dict) and warm_cand.get("endpoint_url") and not auto_provision and not force_switch:
            served_m = list(warm_probe.get("models") or warm_cand.get("resident_models") or [])
            unattended_rejection_reason = (
                f"Warm endpoint {warm_cand.get('endpoint_url')} is currently serving {served_m} "
                f"instead of requested '{target_model}' (warm-only / auto-provisioning disabled; refusing to switch or hijack)."
            )
        elif warm_match == "compatible_warm_switch" and isinstance(warm_cand, dict) and warm_cand.get("endpoint_url"):
            adopted_url = str(warm_cand["endpoint_url"])
            adopted_tok = resolve_serving_bearer_token(record=warm_cand)
            eff_adopted_tok = adopted_tok if adopted_tok != "EMPTY" else effective_bearer
            cand_vram = warm_cand.get("vram_total_gb")
            adopted_tier = str(
                warm_cand.get("gpu_tier")
                or warm_cand.get("gpu_type")
                or warm_cand.get("colab_gpu_type")
                or effective_gpu_override
                or "T4"
            )
            claim_ok = True
            claimed_by_us = False
            claim_role = "borrower"
            claim_owner_slug = (
                (warm_cand.get("_lease_info") or {}).get("owner_session_slug")
                or warm_cand.get("owner_session_slug")
                or warm_cand.get("session_slug")
            )
            if not force_switch:
                claim_res = try_claim_idle_gpu_for_switch(
                    adopted_url,
                    claimant_session_slug=effective_slug,
                    target_model=target_model,
                    consumer_type=consumer_type,
                    consumer_pid=os.getpid(),
                    gpu_tier=adopted_tier,
                )
                claim_ok = bool(claim_res.get("claimed"))
                claimed_by_us = claim_ok
                if claim_ok:
                    claim_role = str(claim_res.get("role") or "borrower")
                    claim_owner_slug = claim_res.get("owner_session_slug") or claim_owner_slug
                else:
                    print(
                        f"[platodoom] Warm GPU {adopted_url} was claimed by another active session "
                        f"({claim_res.get('reason')}); leaving it untouched and provisioning an isolated GPU for '{target_model}'.",
                        file=sys.stderr,
                    )

            if claim_ok:
                warm_daemon_alive_fn = _make_record_daemon_alive_predicate(warm_cand)
                if resolved_stack_specs is not None:
                    sw_ok, _sw_err = _attempt_inplace_endpoint_stack_load(
                        adopted_url,
                        resolved_all_specs or resolved_stack_specs,
                        stack_preset=eff_stack_preset,
                        bearer_token=eff_adopted_tok,
                        agent_counts=resolved_ag_counts,
                        enable_vision=enable_vision,
                        daemon_alive_fn=warm_daemon_alive_fn,
                    )
                else:
                    sw_ok, _sw_err = _attempt_inplace_endpoint_model_switch(
                        adopted_url,
                        target_model,
                        bearer_token=eff_adopted_tok,
                        available_vram_gb=float(cand_vram) if cand_vram is not None else None,
                        enable_vision=enable_vision,
                        engine_preference=engine_preference,
                        gguf_repo_id=gguf_repo_id,
                        gguf_file=gguf_file,
                        max_model_len=max_model_len,
                        daemon_alive_fn=warm_daemon_alive_fn,
                    )
                post_sw_online = False
                post_sw_probe: Dict[str, Any] = {}
                if sw_ok:
                    post_sw_probe = probe_colab_qwen_endpoint(
                        adopted_url,
                        api_key=eff_adopted_tok,
                        bearer_token=eff_adopted_tok,
                        expected_model=probe_expected_model,
                        timeout_sec=min(timeout_sec, 5.0),
                        verify_inference=verify_inference,
                    )
                    post_sw_online = bool(post_sw_probe.get("online"))
                if post_sw_online:
                    if not claimed_by_us:
                        acquire_lease(
                            adopted_url,
                            session_slug=effective_slug,
                            role=claim_role,
                            consumer_type=consumer_type,
                            consumer_pid=os.getpid(),
                            model_alias=target_model,
                            gpu_tier=adopted_tier,
                        )
                    lease_meta = warm_cand.get("_lease_info") if isinstance(warm_cand.get("_lease_info"), dict) else {}
                    raw_cand_pid = lease_meta.get("owner_daemon_pid") or warm_cand.get("owned_daemon_pid") or warm_cand.get("daemon_pid")
                    adopted_live_pid = (
                        int(raw_cand_pid)
                        if isinstance(raw_cand_pid, int) and is_pid_alive(raw_cand_pid)
                        else None
                    )
                    sw_adopted_lm = (
                        str(
                            lease_meta.get("launch_mode")
                            or warm_cand.get("launch_mode")
                            or warm_cand.get("endpoint_launch_mode")
                            or ("manual" if is_manual_launch_record(warm_cand, lease_meta) else ("background" if adopted_live_pid else ""))
                        )
                        .strip()
                        .lower()
                        or None
                    )
                    switched_rec = register_colab_qwen_endpoint(
                        adopted_url,
                        metadata={
                            "latency_ms": post_sw_probe.get("latency_ms", 0.0),
                            "inference_verified": bool(post_sw_probe.get("inference_verified", False)),
                            "served_models": post_sw_probe.get("models") or [target_model],
                            "resident_models": post_sw_probe.get("models") or [target_model],
                            "gpu_role": claim_role,
                            "owner_session_slug": claim_owner_slug,
                            "daemon_session_slug": lease_meta.get("daemon_session_slug") or claim_owner_slug,
                            "owned_daemon_pid": None,
                            "daemon_pid": None,
                            "adopted_daemon_pid": adopted_live_pid,
                            **({"launch_mode": sw_adopted_lm, "endpoint_launch_mode": sw_adopted_lm, "ownership_mode": ("manual_colab" if sw_adopted_lm == "manual" else ("background_colab" if sw_adopted_lm == "background" else sw_adopted_lm)), "manual_launch": sw_adopted_lm == "manual"} if sw_adopted_lm else {}),
                            "gpu_tier": adopted_tier,
                            "gpu_type": adopted_tier,
                            "colab_gpu_type": adopted_tier,
                            "vram_total_gb": cand_vram if cand_vram is not None else 15.8,
                            "adopted_from_registry": warm_cand.get("_registry_source"),
                            "warm_attached": True,
                            "warm_switched": True,
                            **({"bearer_token": eff_adopted_tok} if eff_adopted_tok else {}),
                            "active_model": target_model,
                            **({"stack_preset": eff_stack_preset} if eff_stack_preset else {}),
                            "message": f"Warm in-place switched ({post_sw_probe.get('latency_ms', 0.0)}ms) — Serving {target_model}",
                            **_extract_live_probe_model_metadata(post_sw_probe, target_model),
                        },
                        repo_dir=project_root,
                        include_global=include_global,
                        session_slug=session_slug,
                    )
                    _maybe_sync_standby_small_endpoint(switched_rec, project_root=project_root, force_sync=sync_standby)
                    return switched_rec
                elif claimed_by_us:
                    release_lease(adopted_url, session_slug=effective_slug)

    # 2. Check per-directory GCS endpoint registry (bypassed when new_gpu=True)
    gcs_rec = (
        None
        if new_gpu
        else fetch_gcs_published_endpoint(project_root, include_global=include_global, session_slug=session_slug)
    )
    if gcs_rec and gcs_rec.get("endpoint_url") and not tier_mismatch:
        gcs_url = str(gcs_rec["endpoint_url"])
        tok = effective_bearer or gcs_rec.get("bearer_token") or gcs_rec.get("auth_token")
        probe = probe_colab_qwen_endpoint(
            gcs_url,
            api_key=str(tok) if tok else None,
            bearer_token=str(tok) if tok else None,
            expected_model=probe_expected_model,
            timeout_sec=min(timeout_sec, 5.0),
            verify_inference=verify_inference,
        )
        if probe["online"]:
            eff_gcs_rec = dict(gcs_rec)
            if requested_launch_mode == "manual":
                eff_gcs_rec.update(
                    {
                        "launch_mode": "manual",
                        "endpoint_launch_mode": "manual",
                        "ownership_mode": "manual_colab",
                        "manual_launch": True,
                        "daemon_pid": None,
                        "owned_daemon_pid": None,
                    }
                )
            daemon_ok = (not verify_daemon_liveness) or is_endpoint_daemon_verified(
                eff_gcs_rec, project_root, session_slug=session_slug
            )
            if daemon_ok:
                reg_gcs = register_colab_qwen_endpoint(
                    gcs_url,
                    metadata={
                        **eff_gcs_rec,
                        "latency_ms": probe["latency_ms"],
                        "inference_verified": bool(probe.get("inference_verified", True)),
                        "served_models": probe["models"],
                        **({"active_model": model_alias} if model_alias else {}),
                        "message": f"Connected via GCS Auto-Discovery ({probe['latency_ms']}ms) — Serving {target_model}",
                        **_extract_live_probe_model_metadata(probe, target_model),
                    },
                    repo_dir=project_root,
                    include_global=include_global,
                    session_slug=session_slug,
                )
                if requested_launch_mode == "manual":
                    reg_gcs = _register_owner_lease_for_record(reg_gcs)
                return reg_gcs
            else:
                unattended_rejection_reason = (
                    f"Unattended tunnel rejected (FR-7.1): GCS endpoint {gcs_url} has no verified live Keep-Alive Daemon PID."
                )
                mark_endpoint_offline(
                    repo_dir=project_root,
                    reason=unattended_rejection_reason,
                    include_global=include_global,
                    session_slug=session_slug,
                )

    if not auto_provision:
        default_msg = (
            f"No healthy Colab GPU endpoint is active for '{target_model}' "
            f"(warm-only / auto-provisioning disabled; 0 notebooks booted)."
        )
        reason_msg = unattended_rejection_reason or default_msg
        mark_endpoint_offline(
            repo_dir=project_root,
            reason=reason_msg,
            include_global=include_global,
            session_slug=session_slug,
        )
        extra_detail = f" {unattended_rejection_reason}" if unattended_rejection_reason else ""
        raise RuntimeError(
            f"{default_msg}{extra_detail} "
            "Set SANDCASTLE_VLLM_URL or run `python3 scripts/provision_colab_serving.py --ensure-serving`."
        )

    # 3. Custom provision command if set (parsed via shlex without shell=True)
    custom_provision_cmd = os.environ.get("SANDCASTLE_COLAB_PROVISION_CMD", "").strip()
    if custom_provision_cmd:
        cmd_argv = shlex.split(custom_provision_cmd)
        if not cmd_argv:
            raise ValueError("SANDCASTLE_COLAB_PROVISION_CMD is empty after parsing.")
        proc = subprocess.run(
            cmd_argv,
            shell=False,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        match = re.search(r"SANDCASTLE_COLAB_ENDPOINT_JSON:(\{.*\})", combined)
        if match:
            meta = json.loads(match.group(1))
            url = str(meta.get("endpoint_url", ""))
            cmd_tok = effective_bearer or meta.get("bearer_token") or meta.get("auth_token")
            probe = probe_colab_qwen_endpoint(
                url,
                api_key=str(cmd_tok) if cmd_tok else None,
                bearer_token=str(cmd_tok) if cmd_tok else None,
                expected_model=probe_expected_model,
                timeout_sec=5.0,
                verify_inference=verify_inference,
                dns_retry_window_sec=25.0,
            )
            if probe["online"]:
                meta.setdefault("daemon_pid", os.getpid())
                reg_rec = register_colab_qwen_endpoint(
                    url,
                    metadata={
                        **meta,
                        "gpu_role": "owner",
                        "owner_session_slug": effective_slug,
                        "owner_pid": os.getpid(),
                        "owned_daemon_pid": meta.get("daemon_pid"),
                        "daemon_session_slug": effective_slug,
                        **_extract_live_probe_model_metadata(probe, target_model),
                    },
                    repo_dir=project_root,
                    include_global=include_global,
                    session_slug=session_slug,
                )
                reg_rec = _register_owner_lease_for_record(reg_rec)
                _maybe_sync_standby_small_endpoint(reg_rec, project_root=project_root, force_sync=sync_standby)
                return reg_rec

        url_match = re.search(r"(https?://[^\s\"']+/v1)", combined)
        if url_match:
            url = url_match.group(1)
            probe = probe_colab_qwen_endpoint(
                url,
                api_key=effective_bearer,
                bearer_token=effective_bearer,
                expected_model=probe_expected_model,
                timeout_sec=5.0,
                verify_inference=verify_inference,
                dns_retry_window_sec=25.0,
            )
            if probe["online"]:
                reg_rec = register_colab_qwen_endpoint(
                    url,
                    metadata={
                        "daemon_pid": os.getpid(),
                        "owned_daemon_pid": os.getpid(),
                        "gpu_role": "owner",
                        "owner_session_slug": effective_slug,
                        "owner_pid": os.getpid(),
                        "daemon_session_slug": effective_slug,
                        **({"gpu_tier": effective_gpu_override} if effective_gpu_override else {}),
                        **({"active_model": target_model} if target_model else {}),
                        **({"bearer_token": effective_bearer} if effective_bearer else {}),
                        **_extract_live_probe_model_metadata(probe, target_model),
                    },
                    repo_dir=project_root,
                    include_global=include_global,
                    session_slug=session_slug,
                )
                reg_rec = _register_owner_lease_for_record(reg_rec)
                _maybe_sync_standby_small_endpoint(reg_rec, project_root=project_root, force_sync=sync_standby)
                return reg_rec

    # 4. If a live Keep-Alive Daemon is already running for this directory/session, attach as follower (FR-3.4)
    if not new_gpu and is_directory_daemon_alive(project_root, session_slug=session_slug):
        waited_rec = wait_for_directory_daemon_endpoint(
            repo_dir=project_root,
            gpu_profile=gpu_profile,
            verify_inference=verify_inference,
            max_wait_sec=max_wait_sec,
            session_slug=session_slug,
            model_alias=model_alias,
            bearer_token=effective_bearer,
        )
        waited_rec = _register_owner_lease_for_record(waited_rec)
        _maybe_sync_standby_small_endpoint(waited_rec, project_root=project_root, force_sync=sync_standby)
        return waited_rec

    # 5. Launch per-directory Headless Keep-Alive Daemon (or run in-process if monkeypatched in unit tests)
    # Ensure a shared local-to-Colab bearer token ALWAYS exists prior to notebook synthesis so Colab Cell 4
    # never mints a remote-only secret that causes HTTP 401 loops when probing the public tunnel.
    if not effective_bearer:
        effective_bearer = f"sk-plato-{secrets.token_hex(32)}"
    colab_url: Optional[str] = None
    should_headless = headless_launch or open_browser or wait_for_tunnel_sec > 0
    if should_headless and os.environ.get("SANDCASTLE_DISABLE_BROWSER") != "1":
        if run_headless_colab_session is not _DEFAULT_RUN_HEADLESS_COLAB_SESSION or os.environ.get("SANDCASTLE_IN_PROCESS_HEADLESS") == "1":
            inproc_gpu_lock_res = _acquire_vllm_gpu_lock(
                launch_mode="autorun",
                effective_slug=effective_slug,
                model_alias=model_alias,
                repo_dir=project_root,
            )
            inproc_gpu_sid = str(inproc_gpu_lock_res["session_id"])
            headless_rec: Optional[Dict[str, Any]] = None
            try:
                colab_url = sync_serve_notebook_to_google_drive(
                    gpu_profile,
                    repo_dir=project_root,
                    session_slug=session_slug,
                    model_alias=model_alias,
                    bearer_token=effective_bearer,
                    gpu_override=effective_gpu_override,
                    stack_preset=eff_stack_preset,
                    stack_models=resolved_all_specs or resolved_stack_specs,
                    agent_counts=resolved_ag_counts,
                    model_allocations=model_allocations,
                    enable_vision=enable_vision,
                    engine_preference=engine_preference,
                    gguf_repo_id=gguf_repo_id,
                    gguf_file=gguf_file,
                    max_model_len=max_model_len,
                )
                local_nb_fallback: Optional[Path] = None
                if not colab_url and _has_colab_auth_mock_profile():
                    local_nb_fallback = _write_ephemeral_local_notebook(
                        gpu_profile=gpu_profile,
                        repo_dir=project_root,
                        session_slug=session_slug,
                        model_alias=model_alias,
                        bearer_token=effective_bearer,
                        gpu_override=effective_gpu_override,
                        stack_preset=eff_stack_preset,
                        stack_models=resolved_all_specs or resolved_stack_specs,
                        agent_counts=resolved_ag_counts,
                        model_allocations=model_allocations,
                        enable_vision=enable_vision,
                        engine_preference=engine_preference,
                        gguf_repo_id=gguf_repo_id,
                        gguf_file=gguf_file,
                        max_model_len=max_model_len,
                    )
                if colab_url or local_nb_fallback is not None:
                    headless_kwargs: Dict[str, Any] = {
                        "colab_url": colab_url or "",
                        "gpu_profile": gpu_profile,
                        "repo_dir": project_root,
                        "include_global": include_global,
                        "keep_alive": False,
                        "verify_inference": verify_inference,
                        "session_slug": session_slug,
                        "model_alias": model_alias,
                        "bearer_token": effective_bearer,
                    }
                    if local_nb_fallback is not None and not colab_url:
                        headless_kwargs["local_notebook_path"] = local_nb_fallback
                    try:
                        h_params = inspect.signature(run_headless_colab_session).parameters
                        if "gpu_lock_session_id" in h_params or any(
                            p.kind == inspect.Parameter.VAR_KEYWORD for p in h_params.values()
                        ):
                            headless_kwargs["gpu_lock_session_id"] = inproc_gpu_sid
                    except (TypeError, ValueError):
                        pass
                    headless_rec = run_headless_colab_session(**headless_kwargs)
            except Exception:
                release_colab_gpu_lock(
                    inproc_gpu_sid,
                    pre_boot_abort=True,
                    reason="ensure_colab_inproc_headless_failed",
                )
                raise
            if headless_rec and headless_rec.get("endpoint_url"):
                headless_rec = _register_owner_lease_for_record(headless_rec)
                enriched_headless = {
                    **(gpu_profile or {}),
                    **headless_rec,
                    "active_model": headless_rec.get("active_model") or headless_rec.get("model") or target_model,
                    **({"bearer_token": headless_rec.get("bearer_token") or effective_bearer} if (headless_rec.get("bearer_token") or effective_bearer) else {}),
                }
                _maybe_sync_standby_small_endpoint(enriched_headless, project_root=project_root, force_sync=sync_standby)
                return headless_rec
            release_colab_gpu_lock(
                inproc_gpu_sid,
                pre_boot_abort=True,
                reason="ensure_colab_inproc_no_endpoint",
            )
        else:
            spawned_pid = spawn_directory_keepalive_daemon(
                repo_dir=project_root,
                gpu_profile=gpu_profile,
                session_slug=session_slug,
                model_alias=model_alias,
                bearer_token=effective_bearer,
                gpu_override=effective_gpu_override,
                max_parallel_agents=max_parallel_agents,
                stack_preset=eff_stack_preset,
                stack_models=resolved_all_specs or resolved_stack_specs,
                agent_counts=resolved_ag_counts,
                model_allocations=model_allocations,
                enable_vision=enable_vision,
                engine_preference=engine_preference,
                gguf_repo_id=gguf_repo_id,
                gguf_file=gguf_file,
                max_model_len=max_model_len,
            )
            waited_rec = wait_for_directory_daemon_endpoint(
                repo_dir=project_root,
                gpu_profile=gpu_profile,
                verify_inference=verify_inference,
                max_wait_sec=max_wait_sec,
                session_slug=session_slug,
                model_alias=model_alias,
                bearer_token=effective_bearer,
            )
            if isinstance(waited_rec, dict) and not waited_rec.get("owned_daemon_pid"):
                waited_rec["owned_daemon_pid"] = waited_rec.get("daemon_pid") or spawned_pid
            waited_rec = _register_owner_lease_for_record(waited_rec)
            _maybe_sync_standby_small_endpoint(waited_rec, project_root=project_root, force_sync=sync_standby)
            return waited_rec

    gpu_label = (gpu_profile or {}).get("gpu_label", "NVIDIA GPU")
    current_reg = read_registered_endpoint(project_root, include_global=include_global, session_slug=session_slug) or {}
    existing_err = str(current_reg.get("offline_reason") or "")
    if existing_err.startswith(("Headless Colab", "Colab GPU backend", "Unattended tunnel rejected")):
        fail_msg = existing_err
    elif unattended_rejection_reason:
        fail_msg = unattended_rejection_reason
    else:
        fail_msg = (
            f"No live Colab tunnel detected yet for {effective_slug} ({gpu_label}). "
            "Click 'Launch / Verify Colab GPU' to start headless Colab provisioning or paste a live tunnel URL."
        )
    existing_err_code = str(current_reg.get("error_code") or "").strip() or None
    cls_fail = classify_colab_cold_boot_error(
        reason=fail_msg,
        explicit_error_code=existing_err_code,
    )
    eff_fail_code = str(existing_err_code or cls_fail["error_code"])
    eff_fail_term = (
        bool(current_reg.get("terminal_cold_boot"))
        if isinstance(current_reg.get("terminal_cold_boot"), bool)
        else bool(cls_fail["terminal_cold_boot"])
    )
    mark_endpoint_offline(
        repo_dir=project_root,
        reason=fail_msg,
        include_global=include_global,
        colab_notebook_url=colab_url,
        session_slug=session_slug,
        error_code=eff_fail_code,
        terminal_cold_boot=eff_fail_term,
    )
    raise ColabColdBootError(
        f"Automated Colab GPU pre-flight check failed for {project_root}: no reachable endpoint serving '{target_model}'. "
        f"{fail_msg}",
        error_code=eff_fail_code,
        terminal_cold_boot=eff_fail_term,
        reason=fail_msg,
        category=str(cls_fail["category"]),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage Per-Directory Colab GPU Serving & Keep-Alive Daemon for platodoom / sandcastle")
    parser.add_argument("--register-url", type=str, default="", help="Register and verify a live Colab endpoint URL")
    parser.add_argument("--probe", action="store_true", help="Probe the currently registered Colab endpoint")
    parser.add_argument("--ensure-serving", "--auto-provision", dest="ensure_serving", action="store_true", help="Verify or provision the Colab GPU serving endpoint")
    parser.add_argument("--headless-launch", action="store_true", help="Sync notebook to Google Drive and execute headlessly via Keep-Alive Daemon")
    parser.add_argument("--open-browser", action="store_true", help="Deprecated alias for --headless-launch (never opens a visible window)")
    parser.add_argument("--keepalive-daemon", action="store_true", help="Run persistent per-directory headless browser Keep-Alive Daemon")
    parser.add_argument("--stop-daemon", "--shutdown-daemon", dest="stop_daemon", action="store_true", help="Terminate the target directory's Keep-Alive Daemon")
    parser.add_argument("--colab-login", action="store_true", help="Open a visible browser once to save a headless-safe Google Colab session (bypasses macOS Keychain ACL)")
    parser.add_argument("--verify-warmup", "--verify-inference", dest="verify_warmup", action="store_true", help="Verify live POST /v1/chat/completions warm-up inference")
    parser.add_argument("--idle-ttl-sec", type=float, default=3600.0, help="Keep-Alive Daemon idle TTL in seconds")
    parser.add_argument("--wait-seconds", type=float, default=0.0, help="Legacy compatibility flag (ignored in favor of activity-based waiting)")
    parser.add_argument("--route-gpu", action="store_true", help="Print the routed GPU hardware profile for model count n")
    parser.add_argument("--num-models", "--n-colab-agents", dest="num_models", type=int, default=None, help="Number of agents (n_dir) assigned to model")
    parser.add_argument("--peak-stage-models", "--n-peak-stage", dest="peak_stage_models", type=int, default=None, help="Peak concurrent Qwen agents in any single stage (n_peak_dir)")
    parser.add_argument("--gpu-override", "--gpu-tier", dest="gpu_override", type=str, default=None, help="Manual hardware tier override (G4, H100, A100-80GB, A100, v6e-1, L4, T4, v5e-1)")
    parser.add_argument("--stack-preset", "--stack", dest="stack_preset", type=str, default=None, help="Solo or multi-model co-resident stack preset (e.g. solo, best-balanced, recommended, light-multi)")
    parser.add_argument("--models-agents", "--agent-counts", "--stack-models", dest="models_agents", type=str, default=None, help="Multi-model co-resident allocation spec ('alias1:n1,alias2:n2' or JSON object)")
    parser.add_argument("--session-slug", type=str, default=None, help="Isolated interactive session slug (platodoom-chat-<id>)")
    parser.add_argument("--model-alias", type=str, default=None, help="Model alias to serve from the 14-model Qwen & DeepSeek catalog")
    parser.add_argument("--vision", dest="enable_vision", action="store_true", default=None, help="Explicitly enable multimodal Vision (VLM) mode on Colab serving (fail fast if unsupported)")
    parser.add_argument("--no-vision", dest="enable_vision", action="store_false", help="Explicitly disable multimodal Vision (force --language-model-only)")
    parser.add_argument("--engine", "--engine-preference", dest="engine_preference", type=str, default=None, help="Serving engine preference: auto | vllm | llama.cpp | gguf")
    parser.add_argument("--gguf-repo", dest="gguf_repo_id", type=str, default=None, help="Explicit HuggingFace GGUF repository ID for llama.cpp serving")
    parser.add_argument("--gguf-file", dest="gguf_file", type=str, default=None, help="Explicit GGUF filename or glob pattern for llama.cpp serving")
    parser.add_argument("--max-model-len", dest="max_model_len", type=int, default=None, help="Optional explicit context length override (default: native engine auto-sizing)")
    parser.add_argument("--sync-notebook", action="store_true", help="Sync the updated serving notebook to Google Drive and print its Colab URL")
    parser.add_argument("--switch-model", action="store_true", help="Hot-swap the currently registered live Colab server to --model-alias (and optional --vision / --no-vision)")
    parser.add_argument("--new-gpu", "--dedicated-gpu", dest="new_gpu", action="store_true", help="Bypass warm GPU reuse/switching and provision a dedicated isolated GPU")
    parser.add_argument("--force-switch", dest="force_switch", action="store_true", help="Explicitly override active-lease switch protection")
    parser.add_argument("--repo-dir", type=str, default=str(REPO_ROOT), help="Target repository directory")
    args, _unknown = parser.parse_known_args()

    project_root = resolve_project_root(args.repo_dir)
    dir_slug = compute_dir_slug(project_root)
    session_slug = args.session_slug
    cli_token = (
        os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or ""
    ).strip() or None

    try:
        if args.colab_login:
            res = interactive_colab_login()
            print(json.dumps(res))
            return 0 if res.get("ok") else 1

        if args.stop_daemon:
            res = terminate_directory_daemon(project_root, session_slug=session_slug)
            print(json.dumps(res))
            return 0

        parsed_models_agents = _parse_models_agents_cli_arg(args.models_agents)
        parsed_agent_counts = parsed_models_agents if isinstance(parsed_models_agents, dict) else None

        gpu_profile = read_gpu_routing_profile(
            repo_dir=project_root,
            num_models=args.num_models,
            peak_stage_models=args.peak_stage_models,
            gpu_override=args.gpu_override,
            session_slug=session_slug,
            model_alias=args.model_alias,
            stack_preset=args.stack_preset,
            agent_counts=parsed_agent_counts,
            model_allocations=parsed_models_agents,
            engine_preference=args.engine_preference,
            enable_vision=args.enable_vision,
        )
        cli_expected_model: Any = (
            gpu_profile.get("loaded_models")
            or gpu_profile.get("active_models")
            or args.model_alias
            or gpu_profile.get("model_alias")
            or gpu_profile.get("model")
        )
        if isinstance(cli_expected_model, list) and len(cli_expected_model) == 1:
            cli_expected_model = cli_expected_model[0]

        if args.route_gpu:
            print(json.dumps({"ok": True, "dir_slug": dir_slug, "session_slug": session_slug or dir_slug, "project_root": str(project_root), "gpu_routing": gpu_profile}))
            return 0

        if args.sync_notebook:
            sync_slug = str(session_slug or dir_slug)
            sync_lock_res = _acquire_vllm_gpu_lock(
                launch_mode="open_tab",
                effective_slug=sync_slug,
                model_alias=args.model_alias or (cli_expected_model if isinstance(cli_expected_model, str) else None),
                repo_dir=project_root,
            )
            sync_lock_sid = str(sync_lock_res["session_id"])
            try:
                colab_url = sync_serve_notebook_to_google_drive(
                    gpu_profile,
                    repo_dir=project_root,
                    session_slug=session_slug,
                    model_alias=args.model_alias or (cli_expected_model if isinstance(cli_expected_model, str) else None),
                    bearer_token=cli_token,
                    gpu_override=args.gpu_override,
                    stack_preset=args.stack_preset,
                    stack_models=gpu_profile.get("stack_models") if isinstance(gpu_profile.get("stack_models"), list) else None,
                    agent_counts=parsed_agent_counts or (gpu_profile.get("agent_counts") if isinstance(gpu_profile.get("agent_counts"), dict) else None),
                    model_allocations=parsed_models_agents,
                    enable_vision=args.enable_vision,
                    engine_preference=args.engine_preference,
                    gguf_repo_id=args.gguf_repo_id,
                    gguf_file=args.gguf_file,
                    max_model_len=args.max_model_len,
                    raise_on_error=True,
                )
            except Exception:
                release_colab_gpu_lock(
                    sync_lock_sid,
                    pre_boot_abort=True,
                    reason="cli_sync_notebook_failed",
                )
                raise
            print(json.dumps({"ok": True, "gpu_lock_session_id": sync_lock_sid, "colab_url": colab_url, "enable_vision": args.enable_vision, "engine_preference": args.engine_preference, "gpu_routing": gpu_profile}))
            return 0

        if args.switch_model:
            existing = read_registered_endpoint(project_root, include_global=False, session_slug=session_slug)
            target_url = str(args.register_url or (existing or {}).get("endpoint_url") or "").strip()
            if not target_url:
                print(json.dumps({"ok": False, "error": "No endpoint registered; pass --register-url=<URL> or register an endpoint first."}), file=sys.stderr)
                return 1
            sw_tok = cli_token or (existing or {}).get("bearer_token") or (existing or {}).get("auth_token")
            sw_model = str(args.model_alias or (cli_expected_model if isinstance(cli_expected_model, str) else "") or (existing or {}).get("active_model") or UNIFIED_MODEL_ALIAS).strip()
            sw_ok, sw_err = _attempt_inplace_endpoint_model_switch(
                target_url,
                sw_model,
                bearer_token=str(sw_tok) if sw_tok else None,
                enable_vision=args.enable_vision,
                engine_preference=args.engine_preference,
                gguf_repo_id=args.gguf_repo_id,
                gguf_file=args.gguf_file,
                max_model_len=args.max_model_len,
            )
            if not sw_ok:
                print(json.dumps({"ok": False, "error": sw_err, "endpoint_url": target_url, "model_alias": sw_model, "enable_vision": args.enable_vision}), file=sys.stderr)
                return 1
            probe = probe_colab_qwen_endpoint(
                target_url,
                api_key=str(sw_tok) if sw_tok else None,
                bearer_token=str(sw_tok) if sw_tok else None,
                expected_model=sw_model,
                timeout_sec=10.0,
                verify_inference=args.verify_warmup,
            )
            if not probe["online"]:
                print(json.dumps({"ok": False, "error": probe.get("error"), "probe": probe}), file=sys.stderr)
                return 1
            live_meta = _extract_live_probe_model_metadata(probe, sw_model)
            if args.enable_vision is True and live_meta.get("vision") is not True:
                print(
                    json.dumps({
                        "ok": False,
                        "error": f"Vision mode was requested (--vision), but live /v1/models reports vision={live_meta.get('vision')}. Restart Colab with the updated vision-enabled notebook.",
                        "live_meta": live_meta,
                    }),
                    file=sys.stderr,
                )
                return 1
            rec = register_colab_qwen_endpoint(
                target_url,
                metadata={
                    **(existing if isinstance(existing, dict) else {}),
                    "latency_ms": probe["latency_ms"],
                    "inference_verified": bool(probe.get("inference_verified", args.verify_warmup)),
                    "served_models": probe["models"],
                    "active_model": sw_model,
                    **live_meta,
                },
                repo_dir=project_root,
                include_global=False,
                session_slug=session_slug,
            )
            print(json.dumps({"ok": True, "endpoint": rec, "live_meta": live_meta}))
            return 0

        if args.register_url:
            probe = probe_colab_qwen_endpoint(
                args.register_url,
                api_key=cli_token,
                bearer_token=cli_token,
                expected_model=args.model_alias or cli_expected_model,
                timeout_sec=5.0,
                verify_inference=args.verify_warmup,
                dns_retry_window_sec=25.0,
            )
            if not probe["online"]:
                mark_endpoint_offline(
                    repo_dir=project_root,
                    reason=f"Endpoint {args.register_url} unreachable: {probe.get('error')}",
                    include_global=False,
                    session_slug=session_slug,
                )
                print(json.dumps({"ok": False, "error": probe.get("error"), "probe": probe}), file=sys.stderr)
                return 1
            eff_active_label = args.model_alias or (
                ", ".join(cli_expected_model)
                if isinstance(cli_expected_model, list)
                else str(cli_expected_model or (probe.get("models") or [UNIFIED_MODEL_ALIAS])[0])
            )
            live_reg_meta = _extract_live_probe_model_metadata(probe, eff_active_label)
            if args.enable_vision is True and live_reg_meta.get("vision") is not True:
                err_msg = (
                    f"Vision mode was explicitly required (--vision), but {args.register_url}/v1/models "
                    f"reports vision={live_reg_meta.get('vision')} (input_modalities={live_reg_meta.get('input_modalities')})."
                )
                print(json.dumps({"ok": False, "error": err_msg, "live_meta": live_reg_meta}), file=sys.stderr)
                return 1
            rec = register_colab_qwen_endpoint(
                args.register_url,
                metadata={
                    "daemon_pid": os.getpid(),
                    "latency_ms": probe["latency_ms"],
                    "inference_verified": bool(probe.get("inference_verified", args.verify_warmup)),
                    "served_models": probe["models"],
                    "gpu_name": gpu_profile["gpu_label"],
                    "gpu_type": gpu_profile["gpu_type"],
                    "colab_gpu_type": gpu_profile["colab_gpu_type"],
                    "vram_gb": gpu_profile["vram_gb"],
                    "system_ram_gb": gpu_profile["system_ram_gb"],
                    "precision_tier": gpu_profile["precision_tier"],
                    "max_num_seqs": gpu_profile["max_num_seqs"],
                    "routed_qwen_models": gpu_profile["total_qwen_models"],
                    "peak_stage_qwen_models": gpu_profile["peak_stage_qwen_models"],
                    **({"bearer_token": cli_token} if cli_token else {}),
                    **({"active_model": eff_active_label} if eff_active_label else {}),
                    **live_reg_meta,
                    "message": f"Connected ({probe['latency_ms']}ms) — Serving {eff_active_label} on {gpu_profile['gpu_label']}",
                },
                repo_dir=project_root,
                include_global=False,
                session_slug=session_slug,
            )
            print(json.dumps({"ok": True, "endpoint": rec, "gpu_routing": gpu_profile}))
            return 0

        if args.probe:
            existing = read_registered_endpoint(project_root, include_global=False, session_slug=session_slug)
            if not existing or not existing.get("endpoint_url"):
                print(json.dumps({"ok": False, "online": False, "error": "No endpoint registered", "gpu_routing": gpu_profile}))
                return 1
            probe_tok = cli_token or existing.get("bearer_token") or existing.get("auth_token")
            probe = probe_colab_qwen_endpoint(
                str(existing["endpoint_url"]),
                api_key=str(probe_tok) if probe_tok else None,
                bearer_token=str(probe_tok) if probe_tok else None,
                expected_model=args.model_alias or cli_expected_model,
                timeout_sec=5.0,
                verify_inference=args.verify_warmup,
            )
            if not probe["online"] and not is_directory_daemon_alive(project_root, session_slug=session_slug):
                mark_endpoint_offline(
                    project_root,
                    reason=str(probe.get("error") or "offline"),
                    include_global=False,
                    session_slug=session_slug,
                )
            print(json.dumps({"ok": probe["online"], "gpu_routing": gpu_profile, **probe}))
            return 0 if probe["online"] else 1

        if args.keepalive_daemon:
            if not cli_token:
                cli_token = f"sk-plato-{secrets.token_hex(32)}"
            daemon_slug = str(session_slug or dir_slug)
            daemon_adopt_sid = str(os.environ.get("PLATODOOM_GPU_LOCK_SESSION_ID") or "").strip() or None
            daemon_lock_res = _acquire_vllm_gpu_lock(
                launch_mode="autorun",
                effective_slug=daemon_slug,
                model_alias=args.model_alias,
                repo_dir=project_root,
                adopt_session_id=daemon_adopt_sid,
            )
            daemon_lock_sid = str(daemon_lock_res["session_id"])
            try:
                colab_url = sync_serve_notebook_to_google_drive(
                    gpu_profile,
                    repo_dir=project_root,
                    session_slug=session_slug,
                    model_alias=args.model_alias,
                    bearer_token=cli_token,
                    gpu_override=args.gpu_override,
                    stack_preset=args.stack_preset,
                    stack_models=gpu_profile.get("stack_models") if isinstance(gpu_profile.get("stack_models"), list) else None,
                    agent_counts=parsed_agent_counts or (gpu_profile.get("agent_counts") if isinstance(gpu_profile.get("agent_counts"), dict) else None),
                    model_allocations=parsed_models_agents,
                    enable_vision=args.enable_vision,
                    engine_preference=args.engine_preference,
                    gguf_repo_id=args.gguf_repo_id,
                    gguf_file=args.gguf_file,
                    max_model_len=args.max_model_len,
                )
                local_nb_path: Optional[Path] = None
                if not colab_url and _has_colab_auth_mock_profile():
                    local_nb_path = _write_ephemeral_local_notebook(
                        gpu_profile=gpu_profile,
                        repo_dir=project_root,
                        session_slug=session_slug,
                        model_alias=args.model_alias,
                        bearer_token=cli_token,
                        gpu_override=args.gpu_override,
                        stack_preset=args.stack_preset,
                        stack_models=gpu_profile.get("stack_models") if isinstance(gpu_profile.get("stack_models"), list) else None,
                        agent_counts=parsed_agent_counts or (gpu_profile.get("agent_counts") if isinstance(gpu_profile.get("agent_counts"), dict) else None),
                        model_allocations=parsed_models_agents,
                        enable_vision=args.enable_vision,
                        engine_preference=args.engine_preference,
                        gguf_repo_id=args.gguf_repo_id,
                        gguf_file=args.gguf_file,
                        max_model_len=args.max_model_len,
                    )
            except Exception:
                release_colab_gpu_lock(
                    daemon_lock_sid,
                    pre_boot_abort=True,
                    reason="cli_keepalive_daemon_sync_failed",
                )
                raise
            if not colab_url and local_nb_path is None:
                release_colab_gpu_lock(
                    daemon_lock_sid,
                    pre_boot_abort=True,
                    reason="cli_keepalive_daemon_auth_missing",
                )
                reason = (
                    "Google Colab authentication is not configured yet. "
                    "Run 'platodoom auth' (or '/auth' inside platodoom) to sign into Google Colab in your browser."
                )
                if LAST_DRIVE_SYNC_ERROR:
                    reason = f"{reason} ({LAST_DRIVE_SYNC_ERROR})"
                cls_auth = classify_colab_cold_boot_error(
                    reason=reason,
                    explicit_error_code=COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
                )
                mark_endpoint_offline(
                    project_root,
                    reason=reason,
                    include_global=False,
                    session_slug=session_slug,
                    error_code=str(cls_auth["error_code"]),
                    terminal_cold_boot=bool(cls_auth["terminal_cold_boot"]),
                )
                print(
                    json.dumps({
                        "ok": False,
                        "error": reason,
                        "error_code": str(cls_auth["error_code"]),
                        "terminal_cold_boot": bool(cls_auth["terminal_cold_boot"]),
                    }),
                    file=sys.stderr,
                )
                return 1
            rec = run_headless_colab_session(
                colab_url=colab_url or "",
                gpu_profile=gpu_profile,
                repo_dir=project_root,
                include_global=False,
                keep_alive=True,
                idle_ttl_sec=args.idle_ttl_sec,
                verify_inference=True,
                session_slug=session_slug,
                model_alias=args.model_alias,
                bearer_token=cli_token,
                local_notebook_path=local_nb_path,
                enable_vision=args.enable_vision,
                engine_preference=args.engine_preference,
                gguf_repo_id=args.gguf_repo_id,
                gguf_file=args.gguf_file,
                max_model_len=args.max_model_len,
                gpu_lock_session_id=daemon_lock_sid,
            )
            print(json.dumps({"ok": bool(rec), "endpoint": rec, "gpu_routing": gpu_profile}))
            return 0 if rec else 1

        rec = ensure_colab_serving_endpoint(
            repo_dir=project_root,
            auto_provision=True,
            include_global=False,
            open_browser=args.open_browser,
            headless_launch=args.headless_launch or args.ensure_serving,
            gpu_profile=gpu_profile,
            verify_inference=args.verify_warmup,
            session_slug=session_slug,
            model_alias=args.model_alias,
            bearer_token=cli_token,
            gpu_override=args.gpu_override,
            stack_preset=args.stack_preset,
            stack_models=gpu_profile.get("stack_models") if isinstance(gpu_profile.get("stack_models"), list) else None,
            agent_counts=parsed_agent_counts or (gpu_profile.get("agent_counts") if isinstance(gpu_profile.get("agent_counts"), dict) else None),
            model_allocations=parsed_models_agents,
            new_gpu=bool(args.new_gpu),
            force_switch=bool(args.force_switch),
            enable_vision=args.enable_vision,
            engine_preference=args.engine_preference,
            gguf_repo_id=args.gguf_repo_id,
            gguf_file=args.gguf_file,
            max_model_len=args.max_model_len,
        )
        print(json.dumps({"ok": True, "endpoint": rec, "gpu_routing": gpu_profile}))
        return 0
    except ColabGPUBusyError as busy_exc:
        print(
            json.dumps({
                "ok": False,
                "error": str(busy_exc),
                "error_code": "COLAB_GPU_BUSY",
                "blocking_plane": busy_exc.blocking_plane,
                "holder": busy_exc.holder,
                "remediation": busy_exc.remediation,
            }),
            file=sys.stderr,
        )
        return 4
    except ColabColdBootError as cbe:
        print(
            json.dumps({
                "ok": False,
                "error": str(cbe),
                "error_code": cbe.error_code,
                "terminal_cold_boot": cbe.terminal_cold_boot,
                "category": cbe.category,
            }),
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        cls_exc = classify_colab_cold_boot_error(str(exc))
        print(
            json.dumps({
                "ok": False,
                "error": str(exc),
                "error_code": str(cls_exc["error_code"]),
                "terminal_cold_boot": bool(cls_exc["terminal_cold_boot"]),
            }),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
