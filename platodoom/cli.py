#!/usr/bin/env python3
"""
Global CLI Entrypoint & Subcommand Dispatcher for platodoom.
Document ID: platodoom_cli_859_v1
Governing Standards: platodoom specification (FR-1, FR-2, FR-3, FR-4, AC-1..4),
visual_taste_direction_859_v1, LANGUAGE.md, RULE[user_global]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
from typing import Any, Dict, List, Optional

PLATODOOM_VERSION = "1.7.0"


def fast_non_hanging_exit(exit_code: int = 0) -> None:
    """
    Flushes stdout/stderr, cleans up ephemeral `.tok`/overlay artifacts and tracked child processes,
    and terminates immediately via os._exit(exit_code) to prevent Py_FinalizeEx hangs (<= 1.0s budget).
    Guards optional teardown imports via `sys.modules` so fast-path CLI invocations never eagerly
    import heavy modules (`platodoom.films`, `platodoom.repl`, `scripts.omp_qwen_adapter`) on exit.
    """
    if "scripts.omp_qwen_adapter" in sys.modules:
        try:
            from scripts.omp_qwen_adapter import cleanup_ephemeral_runtime_artifacts

            cleanup_ephemeral_runtime_artifacts()
        except Exception:
            pass
    if "platodoom.films" in sys.modules:
        try:
            from platodoom.films import stop_films_server

            stop_films_server()
        except Exception:
            pass
    if "platodoom.repl" in sys.modules:
        try:
            from platodoom.repl import emit_terminal_goodbye

            emit_terminal_goodbye(force=False)
        except Exception:
            pass
    try:
        sys.stdout.flush()
    except Exception:
        pass
    try:
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(int(exit_code))


def is_interactive_approval_tty(
    *,
    non_interactive: bool = False,
    as_json: bool = False,
    is_oneshot: bool = False,
) -> bool:
    """
    Deterministic TTY gate preventing stdin hangs on non-interactive or redirected one-shot `-p`
    invocations (`ERR-20-03A`).
    """
    if non_interactive or as_json:
        return False
    try:
        if not bool(sys.stdin.isatty()):
            return False
        if is_oneshot:
            return bool(sys.stdout.isatty()) and bool(sys.stderr.isatty())
        return True
    except Exception:
        return False


def _atomic_write_json_mode(target_path: Path, data: Dict[str, Any], mode: int = 0o600) -> Path:
    target_path = Path(target_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=f".{os.getpid()}.tmp",
        dir=str(target_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, mode)
        except OSError:
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(target_path))
        try:
            os.chmod(str(target_path), mode)
        except OSError:
            pass
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return target_path


def _resolve_platodoom_home(env: Optional[Dict[str, str]] = None) -> Path:
    eff = env if env is not None else os.environ
    raw = eff.get("PLATODOOM_CONFIG_DIR") or eff.get("PLATODOOM_HOME")
    if raw and raw.strip():
        return Path(raw.strip()).expanduser().resolve()
    return (Path.home() / ".platodoom").resolve()


def _cmd_models(
    as_json: bool = False,
    tier_filter: Optional[str] = None,
    show_stacks: bool = False,
) -> int:
    """
    Lists curated model catalog across all 8 Colab GPU/TPU hardware tiers and 14 priority Qwen/DeepSeek models.
    Lists all open-source HuggingFace catalog models (with `qwen3.8-27b` as default [1])
    and Solo/Multi-Model Stack presets across Colab GPU/TPU hardware tiers.
    """
    from platodoom.catalog import (
        GPU_TIER_SPECS,
        PRIORITY_TEXT_MODELS,
        get_merged_model_catalog,
        get_stack_presets_for_tier,
        normalize_hardware_tier,
    )
    from platodoom.config import resolve_platodoom_config

    cfg = resolve_platodoom_config()
    catalog = get_merged_model_catalog(cfg)
    norm_tier = normalize_hardware_tier(tier_filter) if tier_filter else None

    ordered_keys = [k for k in PRIORITY_TEXT_MODELS if k in catalog] + [
        k for k in catalog if k not in PRIORITY_TEXT_MODELS
    ]
    if norm_tier:
        display_keys = [
            k
            for k in ordered_keys
            if norm_tier in (catalog[k].get("supported_hardware_tiers") or catalog[k].get("compatible_gpus") or [])
        ]
    else:
        display_keys = ordered_keys

    default_model = cfg.get("default_model", "qwen3.8-27b")

    if as_json:
        models_list = [catalog[k] for k in display_keys]
        priority_models_list = [catalog[k] for k in PRIORITY_TEXT_MODELS if k in catalog]
        if norm_tier:
            stack_presets_out = {norm_tier: get_stack_presets_for_tier(norm_tier, cfg)}
        else:
            stack_presets_out = {tier: get_stack_presets_for_tier(tier, cfg) for tier in GPU_TIER_SPECS}
        payload: Dict[str, Any] = {
            "ok": True,
            "default_model": default_model,
            "filtered_tier": norm_tier,
            "hardware_tiers": {k: dict(v) for k, v in GPU_TIER_SPECS.items()},
            "priority_models": priority_models_list,
            "stack_presets": stack_presets_out,
            "models": models_list,
            "catalog": catalog,
        }
        print(json.dumps(payload, indent=2))
        return 0

    from platodoom.repl import get_model_selection_aliases, render_hardware_stack_table, render_startup_model_table

    if not show_stacks:
        menu_keys = get_model_selection_aliases(catalog)
        if norm_tier:
            allowed_tier_keys = set(display_keys)
            menu_keys = [k for k in menu_keys if k in allowed_tier_keys]
        for line in render_startup_model_table(catalog, default_model=default_model, ordered_aliases=menu_keys):
            print(line)
    if show_stacks or norm_tier:
        for line in render_hardware_stack_table(tier_filter=norm_tier):
            print(line)
    return 0


_CONFIG_SECRET_FIELD_NAMES = frozenset(
    {
        "hf_token",
        "ngrok_authtoken",
        "ngrok_token",
        "bearer_token",
        "auth_token",
        "api_key",
        "tunnel_token",
        "password",
        "secret",
        "client_secret",
        "oauth_client_secret",
        "gemini_api_key",
        "access_token",
        "refresh_token",
    }
)


def _redact_config_for_display(obj: Any, *, key_name: Optional[str] = None) -> Any:
    """Masks sensitive credential values before printing config output to stdout."""
    try:
        from platodoom.onboarding import mask_secret_preview
    except ImportError:
        def mask_secret_preview(secret: Optional[str]) -> str:
            raw = str(secret or "").strip()
            if not raw:
                return "<not set>"
            return "***" if len(raw) <= 8 else f"{raw[:4]}...{raw[-4:]}"

    if isinstance(obj, dict):
        return {k: _redact_config_for_display(v, key_name=str(k)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_config_for_display(v) for v in obj]
    if key_name and key_name.strip().lower() in _CONFIG_SECRET_FIELD_NAMES and obj is not None and str(obj).strip():
        return mask_secret_preview(str(obj))
    return obj


def _cmd_config(action: str, key_path: Optional[str], value_raw: Optional[str], as_json: bool = False) -> int:
    from platodoom.config import (
        get_user_config_value,
        resolve_platodoom_config,
        resolve_user_config_path,
        set_user_config_value,
    )

    if action == "path":
        cfg_file = resolve_user_config_path()
        if as_json:
            print(json.dumps({"ok": True, "path": str(cfg_file)}, indent=2))
        else:
            print(str(cfg_file))
        return 0

    if action == "set":
        if not key_path:
            err_msg = "`platodoom config set <key> <value>` requires a key."
            if as_json:
                print(json.dumps({"ok": False, "exit_code": 1, "error": err_msg}, indent=2))
            else:
                print(f"ERROR: {err_msg}", file=sys.stderr)
            return 1
        parsed_val: Any = value_raw
        if isinstance(value_raw, str):
            try:
                parsed_val = json.loads(value_raw)
            except Exception:
                parsed_val = value_raw
        updated = set_user_config_value(key_path, parsed_val)
        leaf_key = key_path.split(".")[-1]
        safe_val = _redact_config_for_display(parsed_val, key_name=leaf_key)
        safe_cfg = _redact_config_for_display(updated)
        if as_json:
            print(json.dumps({"ok": True, "key": key_path, "value": safe_val, "config": safe_cfg}, indent=2))
        else:
            print(f"Updated ~/.platodoom/config.json: {key_path} = {json.dumps(safe_val)}")
        return 0

    if action == "get" and key_path:
        val = get_user_config_value(key_path)
        leaf_key = key_path.split(".")[-1]
        safe_val = _redact_config_for_display(val, key_name=leaf_key)
        if as_json:
            print(json.dumps({"ok": True, "key": key_path, "value": safe_val}, indent=2))
        else:
            print(json.dumps(safe_val, indent=2) if isinstance(safe_val, (dict, list)) else str(safe_val))
        return 0

    full_cfg = _redact_config_for_display(resolve_platodoom_config())
    print(json.dumps(full_cfg, indent=2))
    return 0


def _cmd_init(model_alias: Optional[str], access_mode: Optional[str], as_json: bool = False) -> int:
    from platodoom.config import init_project_config, load_user_config, save_user_config

    cwd = Path.cwd().resolve()
    overrides: Dict[str, Any] = {
        "model": model_alias or "qwen3.8-27b",
        "gpu": "auto",
        "engine": "auto",
        "access": access_mode or "confirm-writes",
        "workspace_roots": ["."],
        "skill_paths": [".platodoom/skills", ".agents/skills"],
        "mcp_config_paths": [".platodoom/mcp.json"],
    }
    user_cfg = load_user_config()
    user_cfg_path = save_user_config(user_cfg)
    proj_cfg_path = init_project_config(cwd, overrides=overrides)

    payload = {
        "ok": True,
        "user_config_path": str(user_cfg_path),
        "project_config_path": str(proj_cfg_path),
        "project_config": overrides,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Initialized platodoom configuration:\n  User profile:    {user_cfg_path} (0600)\n  Project config:  {proj_cfg_path} (0644)")
    return 0


def _cmd_sessions(as_json: bool = False) -> int:
    """Lists saved conversations and live GPU sessions with ownership/borrower lease visibility."""
    sessions: List[Dict[str, Any]] = []
    by_slug: Dict[str, Dict[str, Any]] = {}
    try:
        from platodoom.session import list_saved_sessions

        for s in list_saved_sessions():
            if isinstance(s, dict):
                slug = str(s.get("session_slug") or s.get("session_id") or "")
                item = dict(s)
                if slug:
                    by_slug[slug] = item
                sessions.append(item)
    except Exception:
        sess_root = _resolve_platodoom_home() / "sessions"
        if sess_root.is_dir():
            for ep_file in sorted(sess_root.glob("*/endpoint.json")):
                try:
                    data = json.loads(ep_file.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        slug = str(data.get("session_slug") or ep_file.parent.name)
                        by_slug[slug] = data
                        sessions.append(data)
                except Exception:
                    continue

    try:
        from platodoom.swarm import list_active_sessions

        for active_s in list_active_sessions(include_dir_swarms=True):
            if not isinstance(active_s, dict):
                continue
            a_slug = str(active_s.get("session_slug") or "")
            if not a_slug or "-sub-" in a_slug:
                continue
            if a_slug in by_slug:
                target = by_slug[a_slug]
                for lk in (
                    "gpu_role",
                    "role",
                    "owner_session_slug",
                    "active_borrowers",
                    "active_borrower_count",
                    "active_lease_count",
                    "lease_status",
                    "daemon_alive",
                    "liveness_status",
                    "launch_mode",
                    "ownership_mode",
                    "manual_launch",
                    "endpoint_url",
                    "status",
                ):
                    if lk in active_s and active_s[lk] is not None:
                        target[lk] = active_s[lk]
            else:
                by_slug[a_slug] = dict(active_s)
                sessions.append(by_slug[a_slug])
    except Exception:
        pass

    # Enrich any remaining records directly from the lease registry
    try:
        from platodoom.leases import list_all_endpoint_leases, normalize_lease_endpoint_url

        all_leases = list_all_endpoint_leases()
        for entry in sessions:
            ep_raw = str(entry.get("endpoint_url") or "").strip()
            norm_ep = normalize_lease_endpoint_url(ep_raw) if ep_raw else ""
            l_info = all_leases.get(norm_ep) if norm_ep else None
            if isinstance(l_info, dict):
                s_slug = str(entry.get("session_slug") or "")
                owner_s = l_info.get("owner_session_slug")
                entry.setdefault("owner_session_slug", owner_s)
                if not entry.get("gpu_role"):
                    if owner_s and s_slug == owner_s:
                        entry["gpu_role"] = "owner"
                    elif any(str(b.get("session_slug") or "") == s_slug for b in (l_info.get("active_leases") or [])):
                        entry["gpu_role"] = "borrower"
                entry.setdefault("role", entry.get("gpu_role"))
                entry.setdefault("active_borrowers", list(l_info.get("active_borrowers") or []))
                entry.setdefault("active_borrower_count", int(l_info.get("active_borrower_count") or 0))
                entry.setdefault("lease_status", str(l_info.get("status") or "active"))
                if l_info.get("launch_mode") and not entry.get("launch_mode"):
                    entry["launch_mode"] = l_info.get("launch_mode")
                    entry.setdefault(
                        "ownership_mode",
                        "manual_colab" if l_info.get("launch_mode") == "manual" else "background_colab",
                    )
    except Exception:
        pass

    try:
        from platodoom.security import sanitize_record_for_display

        sessions = [
            sanitize_record_for_display(entry) if isinstance(entry, dict) else entry
            for entry in sessions
        ]
    except Exception:
        pass

    if as_json:
        print(json.dumps({"ok": True, "count": len(sessions), "sessions": sessions}, indent=2))
        return 0

    from platodoom.repl import format_sessions_table

    if sessions:
        print(format_sessions_table(sessions))
    else:
        print("No saved conversations found in ~/.platodoom/sessions/.")
    return 0


def _cmd_swarm(
    allocations: List[str],
    dry_run: bool = False,
    as_json: bool = False,
    models_agents: Optional[str] = None,
    gpu_tier: Optional[str] = None,
    endpoint_url: Optional[str] = None,
    prompt: Optional[str] = None,
    use_cache: bool = True,
    force_refresh: bool = False,
    no_colab: bool = False,
) -> int:
    if models_agents:
        from platodoom.catalog import resolve_multi_model_agent_allocation
        from platodoom.config import resolve_platodoom_config
        from platodoom.swarm import run_single_gpu_multi_model_agents

        cfg = resolve_platodoom_config()
        eff_gpu = gpu_tier or "auto"
        if dry_run or (not endpoint_url and prompt is None and no_colab):
            plan = resolve_multi_model_agent_allocation(models_agents, gpu_tier=eff_gpu, config=cfg)
            payload = {
                "ok": True,
                "dry_run": bool(dry_run),
                "mode": "single_gpu_multi_model_agents",
                "gpu_tier": plan["hardware_tier"],
                "vram_gb": plan["vram_gb"],
                "configured_models": [m["alias"] for m in plan["all_models"]],
                "loaded_models": [m["alias"] for m in plan["active_models"]],
                "inactive_unloaded_models": [m["alias"] for m in plan["inactive_models"]],
                "agent_counts": plan["agent_counts"],
                "vram_allocated_by_model": plan["vram_allocated_by_model"],
                "total_agents": plan["total_agents"],
                "allocation": plan,
            }
            if as_json:
                print(json.dumps(payload, indent=2))
            else:
                print(
                    f"Single-GPU Multi-Model Plan (GPU 1: {plan['hardware_tier']} {plan['vram_gb']} GB, "
                    f"active={len(plan['active_models'])}, inactive={len(plan['inactive_models'])}, "
                    f"total_agents={plan['total_agents']}):"
                )
                for m in plan["all_models"]:
                    state_lbl = "LOADED" if m["agent_count"] > 0 else "UNLOADED (0 GB VRAM)"
                    print(
                        f"  - {m['spec']}: agents={m['agent_count']} [{state_lbl}] vram={m['vram_gb']} GB"
                    )
            return 0

        prompts_arg = {
            m["alias"]: [f"{prompt} (agent {i + 1}/{m['agent_count']})" for i in range(m["agent_count"])]
            if (prompt and m["agent_count"] > 1)
            else ([prompt] * m["agent_count"] if prompt else [f"Execute task for {m['alias']} agent {i + 1}." for i in range(m["agent_count"])])
            for m in resolve_multi_model_agent_allocation(models_agents, gpu_tier=eff_gpu, config=cfg)["active_models"]
        }
        res_multi = run_single_gpu_multi_model_agents(
            model_allocations=models_agents,
            prompts_by_model_or_agent=prompts_arg,
            gpu_tier=eff_gpu,
            endpoint_url=endpoint_url,
            workspace_dir=Path.cwd(),
            use_cache=use_cache,
            force_refresh=force_refresh,
            auto_provision=not no_colab and not endpoint_url,
            config=cfg,
        )
        if as_json:
            print(json.dumps(res_multi, indent=2))
        else:
            print(
                f"Executed {res_multi.get('total_agents', 0)} parallel agents across "
                f"{len(res_multi.get('loaded_models', []))} loaded models on GPU 1 ({res_multi.get('gpu_tier')}):"
            )
            for item in res_multi.get("agent_results", []):
                print(
                    f"  - [{item.get('model_alias')}#{item.get('agent_index')}] "
                    f"batch_size={item.get('observed_batch_size')} cache_hit={item.get('cache_hit')} "
                    f"ok={item.get('ok')}"
                )
        return 0 if res_multi.get("ok", False) else 1

    from platodoom.swarm import allocate_directory_swarm

    res = allocate_directory_swarm(allocations=allocations, dry_run=dry_run)

    if as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Swarm Allocation ({len(res.get('allocations', []))} directories):")
        for item in res.get("allocations", []):
            print(
                f"  - {item.get('dir_slug')}: dir={item.get('project_root')} "
                f"agents={item.get('agent_count')} gpu={item.get('gpu_tier')} "
                f"model={item.get('model_alias')} status={item.get('status')}"
            )
        if res.get("overflow_warning"):
            print(f"WARNING: {res['overflow_warning']}")
    return 0


def _cmd_cache_model(
    alias_or_hf_id: str,
    storage_uri: Optional[str] = None,
    local_source_dir: Optional[str] = None,
    dry_run: bool = False,
    as_json: bool = False,
    engine: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
) -> int:
    from platodoom.cache_model import cache_model_to_cloud

    res = cache_model_to_cloud(
        alias_or_hf_id=alias_or_hf_id,
        storage_uri=storage_uri,
        dry_run=dry_run,
        local_source_dir=local_source_dir,
        engine=engine or "auto",
        gguf_repo_id=gguf_repo_id,
        gguf_file=gguf_file,
    )

    if as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Cached model '{alias_or_hf_id}' -> {res.get('storage_uri')} (verified={res.get('manifest_verified', True)})")
    return 0


def _cmd_auth(
    sub_action: Optional[str] = None,
    as_json: bool = False,
    non_interactive: bool = False,
) -> int:
    """Manages Google Colab browser login, HuggingFace token, and tunnel settings."""
    from platodoom.onboarding import (
        format_auth_status,
        get_auth_status,
        reset_onboarding_state,
        run_interactive_onboarding,
    )

    action = (sub_action or "").strip().lower()
    if action == "reset":
        res = reset_onboarding_state()
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Reset onboarding status in {res['config_path']}. Run `platodoom auth` or launch `platodoom` to set up credentials.")
        return 0

    if action == "status" or as_json or non_interactive or not sys.stdin.isatty():
        status = get_auth_status(include_github=True)
        if as_json:
            print(json.dumps(status, indent=2))
        else:
            print(format_auth_status(status))
        return 0

    try:
        run_interactive_onboarding(force=True)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130
    except EOFError:
        return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="platodoom",
        description="platodoom: Standalone Open-Source Colab GPU AI Coding, Reasoning & Multi-Directory Swarm CLI",
    )
    parser.add_argument("-v", "--version", action="store_true", help="Print platodoom version and exit")
    parser.add_argument("-m", "--model", "--default-model", dest="model", type=str, default=None, help="Model alias or HuggingFace repo ID (14 priority Qwen/DeepSeek aliases or custom repo)")
    parser.add_argument("--non-interactive", action="store_true", help="Run non-interactively (for `platodoom init` / scripted invocations)")
    parser.add_argument("-p", "--prompt", type=str, default=None, help="Execute a non-interactive one-shot prompt and exit")
    parser.add_argument("-g", "--gpu", type=str, default=None, help="Target Colab GPU/TPU tier (auto, G4, H100, A100-80GB, A100, v6e-1, L4, T4, v5e-1)")
    parser.add_argument(
        "--engine",
        type=str,
        choices=("auto", "vllm", "llama.cpp", "gguf"),
        default=None,
        help="Serving engine preference (auto, vllm, llama.cpp, gguf; default: auto)",
    )
    parser.add_argument(
        "--gguf-repo",
        dest="gguf_repo_id",
        type=str,
        default=None,
        help="Explicit HuggingFace GGUF repository ID for llama.cpp serving",
    )
    parser.add_argument(
        "--gguf-file",
        dest="gguf_file",
        type=str,
        default=None,
        help="Explicit GGUF filename or glob pattern (e.g. '*Q4_K_M*.gguf')",
    )
    parser.add_argument(
        "--max-model-len",
        dest="max_model_len",
        type=int,
        default=None,
        help="Optional explicit context length override (default: native engine auto-sizing)",
    )
    parser.add_argument("--stack", type=str, default=None, help="Solo or co-resident multi-model stack preset (solo, recommended, best-balanced, max-quality, speed-stack, premium, heavy-agent, light-multi, ...)")
    parser.add_argument("--tier", type=str, default=None, help="Filter `platodoom models` output to a specific Colab hardware tier")
    parser.add_argument("--stacks", action="store_true", help="Display 8-tier Colab Solo (x=1) and Multi-Model Stack (x=2..3) presets")
    parser.add_argument("--storage-uri", type=str, default=None, help="Cloud weight cache URI (gs://<bucket>/<prefix> or gdrive://...)")
    parser.add_argument("--backend", type=str, default=None, help="Inference backend (colab, hf-api, custom-url)")
    parser.add_argument("--endpoint", "--endpoint-url", dest="endpoint", type=str, default=None, help="Explicit OpenAI-compatible /v1 endpoint URL")
    parser.add_argument("--no-colab", "--warm-only", dest="no_colab", action="store_true", help="Disable automated Colab notebook provisioning (warm-only: borrow compatible active warm GPU if online, never boot a new notebook)")
    colab_launch_group = parser.add_mutually_exclusive_group()
    colab_launch_group.add_argument(
        "--colab-launch",
        dest="colab_launch_mode",
        choices=("ask", "manual", "background"),
        default=None,
        help="Colab notebook launch mode when provisioning a new runtime: ask (default interactive prompt), manual (browser), or background (headless Selenium)",
    )
    colab_launch_group.add_argument(
        "--manual-colab",
        dest="colab_launch_mode",
        action="store_const",
        const="manual",
        help="Shortcut for --colab-launch manual (prepare notebook for manual browser launch in Google Colab)",
    )
    colab_launch_group.add_argument(
        "--background-colab",
        dest="colab_launch_mode",
        action="store_const",
        const="background",
        help="Shortcut for --colab-launch background (launch headlessly via Selenium)",
    )
    parser.add_argument("--new-gpu", "--dedicated-gpu", dest="new_gpu", action="store_true", help="Skip warm GPU adoption/switching and provision a brand-new isolated GPU session")
    parser.add_argument("--force-switch", dest="force_switch", action="store_true", help="Explicitly override active-lease model switch protection")
    vision_group = parser.add_mutually_exclusive_group()
    vision_group.add_argument(
        "--vision",
        dest="enable_vision",
        action="store_true",
        default=None,
        help="Explicitly enable multimodal Vision (VLM) mode on Colab vLLM",
    )
    vision_group.add_argument(
        "--no-vision",
        dest="enable_vision",
        action="store_false",
        help="Explicitly disable multimodal Vision (force text-only --language-model-only)",
    )
    parser.add_argument(
        "-i",
        "--image",
        dest="images",
        action="append",
        default=[],
        help="Attach local image file(s) to the prompt (repeatable; also accepts @path/to/image positional refs)",
    )
    parser.add_argument("--access", type=str, default=None, help="Operator access mode (read-only, confirm-writes, workspace-write, full-access)")
    parser.add_argument("--plan", action="store_true", help="Start session in Plan Mode (read-only architectural investigation)")
    parser.add_argument("--build", action="store_true", help="Start session in Build Mode (confirm-writes file modification)")
    parser.add_argument("--resume", nargs="?", const="__PICK__", default=None, help="Resume an existing conversation by index or session_slug, or prompt with an interactive selector")
    parser.add_argument("--yolo", "--full-access", dest="yolo", action="store_true", help="Shortcut for --access full-access")
    parser.add_argument("--attach", type=str, default=None, help="Attach to an existing warm session_slug or dir_slug")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    parser.add_argument("--allocate", action="append", default=[], help="Swarm allocation tuple <dir>:<agents>:<gpu>[:<model>]")
    parser.add_argument(
        "--models-agents",
        "--multi-model-agents",
        dest="models_agents",
        type=str,
        default=None,
        help="Single-GPU multi-model & multi-agent allocation CSV (e.g. 'qwen-9b@Q4:2,r1-7b@Q4:3,qwen-4b@Q4:0')",
    )
    parser.add_argument("--no-cache", action="store_true", help="Disable local-disk response cache lookup/write for this invocation")
    parser.add_argument("--force-refresh", action="store_true", help="Bypass cached completions and overwrite local cache from live inference")
    parser.add_argument("--dry-run", action="store_true", help="Validate without provisioning cloud resources")
    parser.add_argument("--local-source-dir", type=str, default=None, help="Optional local model directory for cache-model")
    parser.add_argument("--port", type=int, default=0, help="Explicit loopback port for `platodoom films` (default: 0 = automatic ephemeral port)")
    parser.add_argument("--no-open", action="store_true", help="Do not automatically open the system browser for `platodoom films`")
    parser.add_argument("positional", nargs="*", help="Subcommand (auth, skills, sandcastle, rsi, afk, films, web-api, batch, models, config, init, sessions, history, swarm, cache-model, standby, watchdog) and arguments")
    return parser


_PIPELINE_WATCHDOG_FLAGS = (
    "--pipeline",
    "--run-id",
    "--auto-resume",
    "--tmux-daemon",
    "--install-cron",
)


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(argv if argv is not None else sys.argv[1:])
    if (
        len(raw_argv) >= 2
        and raw_argv[0].lower() == "films"
        and raw_argv[1].lower() in ("context", "message")
    ):
        from platodoom.director_tools import run_director_tool_cli

        return run_director_tool_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "skills":
        from platodoom.skills import run_skills_cli

        return run_skills_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "sandcastle":
        from platodoom.sandcastle import run_sandcastle_cli

        return run_sandcastle_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "rsi":
        from platodoom.rsi.cli import run_rsi_cli

        return run_rsi_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "afk":
        from platodoom.afk.cli import run_afk_cli

        return run_afk_cli(raw_argv[1:])

    if len(raw_argv) >= 2 and raw_argv[0].lower() == "auth" and raw_argv[1].lower() in ("telegram", "github", "afk"):
        from platodoom.afk.onboarding import run_auth_afk_cli

        return run_auth_afk_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "standby":
        from platodoom.standby import main as standby_main

        return standby_main(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() == "films":
        from platodoom.films import run_films_cli

        return run_films_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() in ("web-api", "web_api"):
        from platodoom.web_api import run_web_api_cli

        return run_web_api_cli(raw_argv[1:])

    if raw_argv and raw_argv[0].lower() in ("batch", "batch-run"):
        from platodoom.batch_orchestrator import run_batch_cli

        tail = list(raw_argv[1:])
        if raw_argv[0].lower() == "batch-run" and (not tail or tail[0].startswith("-")):
            tail = ["run", *tail]
        return run_batch_cli(tail)

    if raw_argv and raw_argv[0].lower() == "watchdog":
        rest_args = raw_argv[1:]
        is_pipeline_mode = any(
            any(arg == flag or arg.startswith(f"{flag}=") for flag in _PIPELINE_WATCHDOG_FLAGS)
            for arg in rest_args
        )
        if is_pipeline_mode:
            filtered = [a for a in rest_args if a != "--pipeline"]
            from scripts.overnight_pipeline_watchdog import main as pipeline_watchdog_main

            return pipeline_watchdog_main(filtered)

        from platodoom.standby import main as standby_main

        return standby_main([a for a in rest_args if a != "--standby"])

    parser = build_arg_parser()
    norm_argv: List[str] = []
    idx = 0
    while idx < len(raw_argv):
        tok = raw_argv[idx]
        if tok == "--":
            norm_argv.extend(raw_argv[idx:])
            break
        if tok in ("-p", "--prompt") and idx + 1 < len(raw_argv):
            norm_argv.append(f"--prompt={raw_argv[idx + 1]}")
            idx += 2
            continue
        norm_argv.append(tok)
        idx += 1
    args = parser.parse_args(norm_argv)

    if args.version:
        try:
            from platodoom.bundle import get_runtime_version_info

            ver_info = get_runtime_version_info()
        except Exception:
            ver_info = {
                "version": PLATODOOM_VERSION,
                "bundle_digest": None,
                "runtime_root": str(Path(__file__).resolve().parent.parent),
                "global_template_dir": "/opt/homebrew/share/platodoom/runtime",
                "global_template_digest": None,
                "global_template_stale": False,
            }
        if args.json:
            print(json.dumps({"name": "platodoom", **ver_info}, indent=2))
        else:
            digest_lbl = ver_info.get("bundle_digest") or "unknown"
            print(
                f"platodoom v{ver_info.get('version', PLATODOOM_VERSION)} "
                f"(runtime: {digest_lbl}, root: {ver_info.get('runtime_root')})"
            )
            if ver_info.get("global_template_stale") and ver_info.get("global_template_digest"):
                print(
                    f"[platodoom] Warning: global runtime template ({ver_info.get('global_template_dir')}, "
                    f"digest {ver_info.get('global_template_digest')}) differs from active runtime ({digest_lbl}). "
                    "Run 'python3 -m platodoom.bundle --install-global --force' to sync.",
                    file=sys.stderr,
                )
        return 0

    try:
        from scripts.omp_qwen_adapter import sweep_orphaned_ephemeral_token_files

        sweep_orphaned_ephemeral_token_files()
    except Exception:
        pass

    pos = list(args.positional or [])
    subcmd = pos[0].lower() if pos else ""

    if subcmd == "auth":
        auth_action = pos[1].lower() if len(pos) > 1 else None
        return _cmd_auth(
            sub_action=auth_action,
            as_json=args.json,
            non_interactive=bool(args.non_interactive),
        )

    if subcmd == "films":
        from platodoom.films import run_films_cli

        return run_films_cli(
            pos[1:],
            port=int(args.port or 0),
            no_open=bool(args.no_open),
            as_json=bool(args.json),
        )

    if subcmd in ("web-api", "web_api"):
        from platodoom.web_api import run_web_api_cli

        web_argv = list(pos[1:])
        if args.port and "--port" not in web_argv:
            web_argv.extend(["--port", str(args.port)])
        if args.json and "--json" not in web_argv:
            web_argv.append("--json")
        return run_web_api_cli(web_argv)

    if subcmd in ("batch", "batch-run"):
        from platodoom.batch_orchestrator import run_batch_cli

        batch_argv = list(pos[1:])
        if subcmd == "batch-run" and not batch_argv:
            batch_argv = ["run"]
        if args.dry_run and "--dry-run" not in batch_argv:
            batch_argv.append("--dry-run")
        if args.json and "--json" not in batch_argv:
            batch_argv.append("--json")
        return run_batch_cli(batch_argv)

    if subcmd == "models":
        return _cmd_models(as_json=args.json, tier_filter=args.tier, show_stacks=args.stacks)

    if subcmd in ("sessions", "history"):
        return _cmd_sessions(as_json=args.json)

    if subcmd == "config":
        raw_sub = pos[1].lower() if len(pos) > 1 else "list"
        if raw_sub == "set":
            key_arg = pos[2] if len(pos) > 2 else None
            val_arg = pos[3] if len(pos) > 3 else None
            return _cmd_config("set", key_arg, val_arg, as_json=args.json)
        if raw_sub in ("list", "all"):
            return _cmd_config("list", None, None, as_json=args.json)
        if raw_sub == "path":
            return _cmd_config("path", None, None, as_json=args.json)
        if raw_sub == "get":
            key_arg = pos[2] if len(pos) > 2 else None
            return _cmd_config("get", key_arg, None, as_json=args.json)
        return _cmd_config("get", pos[1] if len(pos) > 1 else None, None, as_json=args.json)

    if subcmd == "init":
        eff_access = "full-access" if args.yolo else args.access
        return _cmd_init(args.model, eff_access, as_json=args.json)

    if subcmd == "swarm":
        allocs = list(args.allocate or []) + pos[1:]
        return _cmd_swarm(
            allocs,
            dry_run=args.dry_run,
            as_json=args.json,
            models_agents=args.models_agents,
            gpu_tier=args.gpu,
            endpoint_url=args.endpoint,
            prompt=args.prompt,
            use_cache=not bool(args.no_cache),
            force_refresh=bool(args.force_refresh),
            no_colab=bool(args.no_colab),
        )

    if subcmd == "cache-model":
        target_model = pos[1] if len(pos) > 1 else (args.model or "qwen3.8-27b")
        return _cmd_cache_model(
            target_model,
            storage_uri=args.storage_uri,
            local_source_dir=args.local_source_dir,
            dry_run=args.dry_run,
            as_json=args.json,
            engine=args.engine,
            gguf_repo_id=args.gguf_repo_id,
            gguf_file=args.gguf_file,
        )

    # Interactive REPL or Non-Interactive One-Shot Mode (-p / --prompt)
    from platodoom.catalog import (
        VISION_CAPABLE_MODEL_ALIASES,
        is_vision_capable_model,
        verify_vram_compatibility,
    )
    from platodoom.repl import (
        begin_interactive_terminal_session,
        emit_terminal_goodbye,
        prompt_colab_launch_mode,
        prompt_preboot_vision_choice,
        prompt_startup_model_and_access,
        prompt_startup_model_choice,
        run_interactive_repl,
        run_manual_colab_launch_flow,
        should_prompt_colab_launch_mode,
        should_prompt_preboot_vision,
        should_prompt_startup_model,
    )
    from platodoom.session import PlatoSession, WarmVisionMismatchError, _resolve_config
    from platodoom.vision import (
        VisionError,
        normalize_image_file,
        parse_at_mentions,
        unescape_terminal_path,
    )

    cli_overrides: Dict[str, Any] = {}
    if args.model:
        cli_overrides["default_model"] = args.model
    if args.gpu:
        cli_overrides["default_gpu"] = args.gpu
    if args.engine:
        cli_overrides["default_engine"] = args.engine
    if args.gguf_repo_id:
        cli_overrides["gguf_repo_id"] = args.gguf_repo_id
    if args.gguf_file:
        cli_overrides["gguf_file"] = args.gguf_file
    if args.max_model_len is not None:
        cli_overrides["max_model_len"] = int(args.max_model_len)
    if args.stack:
        cli_overrides["default_stack"] = args.stack
    if args.backend:
        cli_overrides["default_backend"] = args.backend
    if args.colab_launch_mode is not None:
        cli_overrides["colab_launch_mode"] = args.colab_launch_mode
    if args.yolo:
        cli_overrides["default_access"] = "full-access"
    elif args.plan:
        cli_overrides["default_access"] = "read-only"
    elif args.build:
        cli_overrides["default_access"] = "confirm-writes"
    elif args.access:
        cli_overrides["default_access"] = args.access

    cfg = _resolve_config(cli_overrides=cli_overrides)

    # Handle interactive resume picker (human-filtered, named titles, zero raw slugs)
    target_resume: Optional[str | int] = None
    if args.resume == "__PICK__":
        extra_roots: List[Path] = []
        if str(os.environ.get("PLATODOOM_HOME_IS_WORKSPACE") or "").strip() == "1":
            try:
                from platodoom.config import resolve_sessions_root_dir, resolve_user_platodoom_home

                u_sess = (resolve_user_platodoom_home() / "sessions").resolve()
                if u_sess.is_dir() and u_sess != resolve_sessions_root_dir().resolve():
                    extra_roots = [u_sess]
            except Exception:
                pass
        scan_warnings: List[Dict[str, str]] = []
        try:
            from platodoom.session import list_saved_sessions

            saved = list_saved_sessions(
                human_only=True,
                extra_sessions_roots=extra_roots,
                warnings_out=scan_warnings,
            )
        except Exception:
            saved = []

        if not saved:
            if args.json:
                print(json.dumps({"ok": False, "error": "No saved conversations found"}, indent=2))
            else:
                print("No saved conversations found.")
            return 0

        from platodoom.repl import format_resume_picker
        from platodoom.terminal_ui import is_interactive_tty, run_interactive_resume_picker

        if args.json:
            print(json.dumps({"ok": True, "sessions": saved, "warnings": scan_warnings}, indent=2))
            return 0

        if args.prompt is None:
            begin_interactive_terminal_session(emit_banner=True)
        for warn in scan_warnings:
            print(f"[warning] Skipped corrupt saved session {warn.get('slug')}: {warn.get('error')}", file=sys.stderr)

        if is_interactive_tty() and not args.non_interactive:
            picked = run_interactive_resume_picker(saved, page_size=10)
            if picked is None:
                print("Resume cancelled.")
                return 0
            target_resume = str(picked.get("session_slug") or picked.get("session_id") or "")
        else:
            print(format_resume_picker(saved))
            try:
                r_pick = input(f"\nResume conversation [1-{len(saved)}, title, 'latest', or Enter/q to cancel]: ").strip()
            except KeyboardInterrupt:
                emit_terminal_goodbye(force=True)
                return 130
            except EOFError:
                emit_terminal_goodbye(force=True)
                return 0
            if not r_pick or r_pick.lower() in ("q", "quit", "cancel", "\x1b") or "\x1b" in r_pick:
                print("Resume cancelled.")
                return 0
            # Resolve exact session slug from the human-filtered list so numeric picks match 1-to-1
            if r_pick.isdigit():
                pick_idx = int(r_pick)
                matched = next((s for s in saved if int(s.get("index") or 0) == pick_idx), None)
                target_resume = matched["session_slug"] if matched else r_pick
            elif r_pick.lower() in ("latest", "last", "recent"):
                target_resume = saved[0]["session_slug"]
            else:
                target_resume = r_pick
    elif args.resume:
        target_resume = args.resume

    # Resolve workflow_mode and access_mode
    workflow_mode: Optional[str] = None
    if args.plan:
        workflow_mode = "plan"
        selected_access = "read-only"
    elif args.build:
        workflow_mode = "build"
        selected_access = "full-access" if args.yolo else (args.access or "confirm-writes")
    elif args.yolo:
        selected_access = "full-access"
    elif args.access:
        selected_access = args.access
        if selected_access == "read-only":
            workflow_mode = "plan"
    else:
        selected_access = "full-access" if args.yolo else (args.access or str(cfg.get("default_access") or "confirm-writes"))

    selected_model = args.model or str(cfg.get("default_model") or "qwen3.8-27b")
    model_explicit = bool(
        args.model and str(args.model).strip().lower() not in ("", "active", "selected")
    )
    if selected_model.strip().lower() in ("active", "selected"):
        selected_model = str(cfg.get("default_model") or "qwen3.8-27b")
    if workflow_mode is None:
        workflow_mode = "plan" if selected_access == "read-only" else "build"

    if args.prompt is None and not args.json:
        if (
            not args.non_interactive
            and not args.no_colab
            and not args.endpoint
            and cfg.get("colab_launch_mode") != "manual"
            and sys.stdin.isatty()
        ):
            from platodoom.onboarding import (
                run_interactive_onboarding,
                should_run_first_run_onboarding,
            )

            if should_run_first_run_onboarding(cfg):
                begin_interactive_terminal_session(emit_banner=True)
                try:
                    run_interactive_onboarding(cfg, force=False)
                    cfg = _resolve_config(cli_overrides=cli_overrides)
                except KeyboardInterrupt:
                    emit_terminal_goodbye(force=True)
                    return 130
                except EOFError:
                    emit_terminal_goodbye(force=True)
                    return 0
        begin_interactive_terminal_session(emit_banner=False)

    is_oneshot = args.prompt is not None
    # Collect explicit -i/--image flags + positional @<path> references (FS-025 §3.2)
    cli_image_specs: List[str] = [str(x) for x in (args.images or []) if str(x).strip()]
    for tok in (pos or []):
        t_str = str(tok or "").strip()
        if t_str.startswith("@") and len(t_str) > 1:
            cli_image_specs.append(t_str[1:])

    # Parse any @image mentions embedded inside -p/--prompt
    prompt_parsed_media = parse_at_mentions(args.prompt, Path.cwd()) if (args.prompt and not args.prompt.strip().startswith("/")) else None
    if prompt_parsed_media is not None and prompt_parsed_media.rejected_errors:
        err_msg = " ; ".join(prompt_parsed_media.rejected_errors)
        if args.json:
            print(json.dumps({"ok": False, "error": err_msg}, indent=2))
        else:
            print(f"[platodoom error] {err_msg}", file=sys.stderr)
        return 1
    if prompt_parsed_media is not None and prompt_parsed_media.image_paths:
        for mp in prompt_parsed_media.image_paths:
            mp_str = str(mp)
            if mp_str not in cli_image_specs:
                cli_image_specs.append(mp_str)

    # Pre-boot < 1.0 s local Vision compatibility gate (FS-025 §3.5 / §3.6).
    # When bare interactive startup will prompt the user to pick a model first, defer this
    # check until after model selection so we validate the model the user actually chooses.
    will_prompt_model_at_startup = (
        args.prompt is None
        and should_prompt_startup_model(
            model_explicit=model_explicit,
            is_tty=bool(sys.stdin.isatty()),
            non_interactive=bool(args.non_interactive),
            as_json=bool(args.json),
            dry_run=bool(args.dry_run),
            no_colab=bool(args.no_colab),
            has_explicit_endpoint=bool(args.endpoint),
            warm_attached=False,
            has_resume_target=bool(target_resume),
            backend=str(cfg.get("default_backend", "colab")),
        )
    )
    if (args.enable_vision is True or cli_image_specs) and not will_prompt_model_at_startup:
        if not is_vision_capable_model(selected_model, config=cfg):
            vis_list = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
            err_msg = (
                f"Model '{selected_model}' is text-only and does not support multimodal Vision or image attachments. "
                f"Vision-capable catalog models: {vis_list}."
            )
            if args.json:
                print(json.dumps({"ok": False, "code": "vision_unsupported_model", "error": err_msg}, indent=2))
            else:
                print(f"[platodoom error] {err_msg}", file=sys.stderr)
            return 1
        if (
            args.enable_vision is True
            and not args.endpoint
            and not args.no_colab
            and str(cfg.get("default_backend", "colab")).lower() == "colab"
            and (
                (args.gpu and str(args.gpu).strip().lower() != "auto")
                or (args.engine and str(args.engine).strip().lower() != "auto")
                or bool(args.gguf_repo_id)
                or bool(args.gguf_file)
            )
        ):
            target_tier_check = (
                args.gpu if (args.gpu and str(args.gpu).strip().lower() != "auto") else None
            )
            vcheck = verify_vram_compatibility(
                selected_model,
                target_tier_check or "A100",
                config=cfg,
                active_gpu_tier=target_tier_check,
                engine_preference=args.engine or cfg.get("default_engine") or "auto",
                gguf_repo_id=args.gguf_repo_id or cfg.get("gguf_repo_id"),
                gguf_file=args.gguf_file or cfg.get("gguf_file"),
                enable_vision=True,
            )
            if not vcheck.get("compatible", False):
                err_msg = str(vcheck.get("diagnostic") or f"Vision configuration incompatible for '{selected_model}'.")
                if args.json:
                    print(json.dumps({"ok": False, "code": vcheck.get("code") or "incompatible_vision", "error": err_msg}, indent=2))
                else:
                    print(f"[platodoom error] {err_msg}", file=sys.stderr)
                return 1

    # Validate & normalize CLI image attachments locally in < 100 ms before booting any GPU
    cli_attachments: List[Any] = []
    if cli_image_specs:
        vis_cfg_cli = cfg.get("vision") if isinstance(cfg.get("vision"), dict) else {}
        cli_detail = str(vis_cfg_cli.get("default_detail_tier") or "medium")
        cli_max_imgs = max(1, int(vis_cfg_cli.get("max_images_per_turn") or 6))
        if len(cli_image_specs) > cli_max_imgs:
            err_msg = f"Too many images supplied ({len(cli_image_specs)} > max {cli_max_imgs} per turn)."
            if args.json:
                print(json.dumps({"ok": False, "error": err_msg}, indent=2))
            else:
                print(f"[platodoom error] {err_msg}", file=sys.stderr)
            return 1
        for raw_img_spec in cli_image_specs:
            try:
                unesc = unescape_terminal_path(raw_img_spec)
                p_img = Path(unesc).expanduser()
                if not p_img.is_absolute():
                    p_img = Path.cwd() / p_img
                att = normalize_image_file(p_img, detail_tier=cli_detail, source_kind="cli")
                cli_attachments.append(att)
            except VisionError as exc:
                err_msg = str(exc)
                if args.json:
                    print(json.dumps({"ok": False, "error": err_msg}, indent=2))
                else:
                    print(f"[platodoom error] {err_msg}", file=sys.stderr)
                return 1

    session_kwargs: Dict[str, Any] = {
        "model_alias": selected_model,
        "access_mode": selected_access,
        "workspace_dir": Path.cwd(),
        "attach_slug": args.attach,
        "config": cfg,
        "endpoint_url": args.endpoint,
        "gpu_tier": args.gpu if (args.gpu and args.gpu.lower() != "auto") else None,
        "engine_preference": args.engine or cfg.get("default_engine"),
        "gguf_repo_id": args.gguf_repo_id or cfg.get("gguf_repo_id"),
        "gguf_file": args.gguf_file or cfg.get("gguf_file"),
        "max_model_len": args.max_model_len if args.max_model_len is not None else cfg.get("max_model_len"),
        "colab_launch_mode": cfg.get("colab_launch_mode"),
        "stack_preset": args.stack or cfg.get("default_stack"),
        "auto_attach_warm": bool(not args.endpoint and not args.new_gpu),
        "sync_standby": True,
        "no_colab": bool(args.no_colab),
        "model_explicit": model_explicit,
        "new_gpu": bool(args.new_gpu),
        "force_switch": bool(args.force_switch),
        "enable_vision": args.enable_vision,
        "consumer_type": "oneshot" if is_oneshot else "cli",
    }
    if is_oneshot:
        session_kwargs["auto_name_conversation"] = False
    if workflow_mode:
        session_kwargs["workflow_mode"] = workflow_mode
    if target_resume:
        session_kwargs["resume_target"] = target_resume

    try:
        session = PlatoSession(**session_kwargs)
    except WarmVisionMismatchError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"[platodoom error] {exc}", file=sys.stderr)
        return 1
    if args.models_agents:
        session.configure_multi_model_agents(
            args.models_agents,
            gpu_tier=args.gpu if (args.gpu and args.gpu.lower() != "auto") else None,
            stack_preset=args.stack or cfg.get("default_stack"),
        )
    if (
        not args.endpoint
        and not args.new_gpu
        and session.endpoint_url is None
        and (model_explicit or not getattr(session, "_startup_warm_probe_attempted", False))
        and str(cfg.get("default_backend", "colab")).lower() == "colab"
        and not (args.prompt and args.prompt.strip().startswith("/"))
    ):
        try:
            session.try_attach_warm_endpoint(
                None if not model_explicit else session.active_model,
                allow_inplace_switch=bool(not args.no_colab),
                probe_timeout_sec=0.65,
                force_switch=bool(args.force_switch) if not args.no_colab else False,
            )
        except WarmVisionMismatchError as exc:
            if args.json:
                print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            else:
                print(f"[platodoom error] {exc}", file=sys.stderr)
            return 1

    if session.endpoint_url is not None and args.enable_vision is True and session.warm_vision_enabled is False:
        err_msg = (
            f"Vision mode was explicitly requested (--vision), but warm GPU endpoint {session.endpoint_url} "
            f"is running text-only (vision=False / --language-model-only) for '{session.active_model}'. "
            "Use `--new-gpu --vision` to boot a fresh multimodal GPU or reload the model with vision enabled."
        )
        if args.json:
            print(json.dumps({"ok": False, "error": err_msg}, indent=2))
        else:
            print(f"[platodoom error] {err_msg}", file=sys.stderr)
        return 1

    # Interactive startup model selection FIRST (when no --model was passed and no warm GPU attached)
    # so Manual / Background Colab launches NEVER hardcode default_model behind the user's back.
    if (
        args.prompt is None
        and session.endpoint_url is None
        and should_prompt_startup_model(
            model_explicit=model_explicit,
            is_tty=bool(sys.stdin.isatty()),
            non_interactive=bool(args.non_interactive),
            as_json=bool(args.json),
            dry_run=bool(args.dry_run),
            no_colab=bool(args.no_colab),
            has_explicit_endpoint=bool(args.endpoint),
            warm_attached=False,
            has_resume_target=bool(target_resume),
            backend=str(cfg.get("default_backend", "colab")),
        )
    ):
        try:
            chosen_model = prompt_startup_model_choice(
                config=cfg,
                default_model=session.active_model,
            )
        except KeyboardInterrupt:
            session.endpoint_url = None
            session.save_state()
            emit_terminal_goodbye(force=True)
            return 130
        except EOFError:
            session.endpoint_url = None
            session.save_state()
            print("Model selection cancelled (0 browser or daemon processes spawned).")
            emit_terminal_goodbye(force=True)
            return 0
        if not chosen_model:
            session.endpoint_url = None
            session.save_state()
            print("Model selection cancelled (0 browser or daemon processes spawned).")
            emit_terminal_goodbye(force=True)
            return 0
        explicit_gpu_arg = args.gpu if (args.gpu and str(args.gpu).strip().lower() != "auto") else None
        session.apply_preboot_model_selection(chosen_model, explicit_gpu=explicit_gpu_arg)
        model_explicit = True
        if args.enable_vision is True or cli_image_specs:
            if not is_vision_capable_model(session.active_model, config=cfg):
                vis_list = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
                err_msg = (
                    f"Model '{session.active_model}' is text-only and does not support multimodal Vision or image attachments. "
                    f"Vision-capable catalog models: {vis_list}."
                )
                print(f"[platodoom error] {err_msg}", file=sys.stderr)
                return 1
            if (
                args.enable_vision is True
                and (
                    (args.gpu and str(args.gpu).strip().lower() != "auto")
                    or (args.engine and str(args.engine).strip().lower() != "auto")
                    or bool(args.gguf_repo_id)
                    or bool(args.gguf_file)
                )
            ):
                target_tier_check = explicit_gpu_arg or session.gpu_tier
                vcheck = verify_vram_compatibility(
                    session.active_model,
                    target_tier_check,
                    config=cfg,
                    active_gpu_tier=target_tier_check,
                    engine_preference=session.engine_preference,
                    gguf_repo_id=session.gguf_repo_id,
                    gguf_file=session.gguf_file,
                    enable_vision=True,
                )
                if not vcheck.get("compatible", False):
                    err_msg = str(vcheck.get("diagnostic") or f"Vision configuration incompatible for '{session.active_model}'.")
                    print(f"[platodoom error] {err_msg}", file=sys.stderr)
                    return 1

    # Interactive TTY startup Vision? [y/N]: prompt when no warm GPU is attached and no --vision/--no-vision flag was passed (FS-025 §3.1.1 / V-1)
    if (
        args.prompt is None
        and session.endpoint_url is None
        and args.enable_vision is None
        and should_prompt_preboot_vision(
            model_alias=session.active_model,
            explicit_vision=args.enable_vision,
            is_tty=bool(sys.stdin.isatty()),
            non_interactive=bool(args.non_interactive),
            as_json=bool(args.json),
            dry_run=bool(args.dry_run),
            no_colab=bool(args.no_colab),
            has_explicit_endpoint=bool(args.endpoint),
            warm_attached=False,
            config=cfg,
        )
    ):
        try:
            chosen_vis = prompt_preboot_vision_choice(model_alias=session.active_model)
        except KeyboardInterrupt:
            emit_terminal_goodbye(force=True)
            return 130
        except EOFError:
            emit_terminal_goodbye(force=True)
            return 0
        session.enable_vision = bool(chosen_vis)
        if chosen_vis and (
            (args.gpu and str(args.gpu).strip().lower() != "auto")
            or (args.engine and str(args.engine).strip().lower() != "auto")
            or bool(args.gguf_repo_id)
            or bool(args.gguf_file)
        ):
            target_tier_check = args.gpu if (args.gpu and str(args.gpu).strip().lower() != "auto") else session.gpu_tier
            vcheck = verify_vram_compatibility(
                session.active_model,
                target_tier_check,
                config=cfg,
                active_gpu_tier=target_tier_check,
                engine_preference=session.engine_preference,
                gguf_repo_id=session.gguf_repo_id,
                gguf_file=session.gguf_file,
                enable_vision=True,
            )
            if not vcheck.get("compatible", False):
                err_msg = str(vcheck.get("diagnostic") or f"Vision configuration incompatible for '{session.active_model}'.")
                print(f"[platodoom error] {err_msg}", file=sys.stderr)
                return 1

    # FS-032 Part 1 (§2.1–§2.3): Deterministic Startup Colab Launch Mode Selection (Manual vs. Background)
    needs_new_colab_runtime = (
        session.endpoint_url is None
        and not args.endpoint
        and not args.no_colab
        and not args.dry_run
        and str(cfg.get("default_backend", "colab")).lower() == "colab"
    )
    is_interactive_cli = (
        args.prompt is None
        and not args.non_interactive
        and not args.json
        and bool(sys.stdin.isatty())
    )
    if needs_new_colab_runtime:
        if is_interactive_cli:
            if should_prompt_colab_launch_mode(
                launch_mode=session.colab_launch_mode,
                is_tty=True,
                non_interactive=bool(args.non_interactive),
                as_json=bool(args.json),
                dry_run=bool(args.dry_run),
                no_colab=bool(args.no_colab),
                has_explicit_endpoint=bool(args.endpoint),
                warm_attached=False,
                backend=str(cfg.get("default_backend", "colab")),
            ):
                try:
                    chosen_launch = prompt_colab_launch_mode(
                        model_alias=session.active_model,
                        gpu_tier=session.gpu_tier,
                        engine_preference=session.engine_preference,
                    )
                except KeyboardInterrupt:
                    session.endpoint_url = None
                    session.save_state()
                    emit_terminal_goodbye(force=True)
                    return 130
                except EOFError:
                    session.endpoint_url = None
                    session.save_state()
                    print("Colab launch cancelled (0 browser or daemon processes spawned).")
                    emit_terminal_goodbye(force=True)
                    return 0
                if not chosen_launch:
                    session.endpoint_url = None
                    session.save_state()
                    print("Colab launch cancelled (0 browser or daemon processes spawned).")
                    emit_terminal_goodbye(force=True)
                    return 0
                session.colab_launch_mode = chosen_launch

            if session.colab_launch_mode == "manual":
                handoff_res = run_manual_colab_launch_flow(session)
                if handoff_res.get("cancelled"):
                    emit_terminal_goodbye(force=True)
                    return 130 if handoff_res.get("cancel_reason") == "ctrl_c" else 0
        else:
            # Non-interactive invocation (-p, --non-interactive, --json, or non-TTY stdin): NEVER block on TTY prompt
            if session.colab_launch_mode == "ask":
                session.colab_launch_mode = "background"
            elif session.colab_launch_mode == "manual" and args.prompt is None:
                err_manual_ni = (
                    "Manual Colab launch mode was explicitly requested in a non-interactive environment "
                    "with no live endpoint URL. Launch your Colab notebook manually, leave Cell 6 running "
                    "(optionally enable Colab Pro+ Runtime → Background execution for long AFK runs), and pass "
                    "`--endpoint <https-tunnel-url>` (or use `--background-colab` for automated headless launch)."
                )
                if args.json:
                    print(json.dumps({"ok": False, "code": "manual_colab_requires_endpoint", "error": err_manual_ni}, indent=2))
                else:
                    print(f"[platodoom error] {err_manual_ni}", file=sys.stderr)
                return 1

    # Non-interactive / one-shot Vision-OFF image guardrail (< 1.0 s fail-fast; zero silent image drops, FS-025 §3.5 / V-8)
    if cli_attachments:
        if args.prompt is not None or args.non_interactive or args.json or not sys.stdin.isatty():
            eff_vis_cli, _ = session.get_effective_vision_state()
            if not eff_vis_cli:
                err_msg = (
                    f"Image attachment(s) supplied while Vision is OFF (text-only) for '{session.active_model}'. "
                    f"Re-run with `--vision` (or enable Vision interactively via `/vision on`)."
                )
                if args.json:
                    print(json.dumps({"ok": False, "code": "vision_disabled", "error": err_msg}, indent=2))
                else:
                    print(f"[platodoom error] {err_msg}", file=sys.stderr)
                return 1
        else:
            session.pending_attachments.extend(cli_attachments)

    # One-shot command execution (always releases its lease on completion without terminating warm GPUs)
    if args.prompt is not None:
        if args.json and callable(getattr(session, "set_lifecycle_notice_mode", None)):
            try:
                session.set_lifecycle_notice_mode(defer_stderr=True)
            except Exception:
                pass
        import signal as _signal
        import threading as _threading

        prev_oneshot_sigs: Dict[int, Any] = {}
        if _threading.current_thread() is _threading.main_thread():
            def _oneshot_signal_handler(signum: int, _frame: Any) -> None:
                try:
                    if callable(getattr(session, "close_omp_rpc_session", None)):
                        session.close_omp_rpc_session()
                except Exception:
                    pass
                try:
                    if callable(getattr(session, "release_lease", None)):
                        session.release_lease()
                except Exception:
                    pass
                fast_non_hanging_exit(128 + int(signum))

            for _sig_name in ("SIGTERM", "SIGHUP"):
                _sig_num = getattr(_signal, _sig_name, None)
                if _sig_num is not None:
                    try:
                        prev_oneshot_sigs[_sig_num] = _signal.getsignal(_sig_num)
                        _signal.signal(_sig_num, _oneshot_signal_handler)
                    except Exception:
                        pass
        try:
            prompt_to_execute = args.prompt
            if prompt_to_execute.strip().startswith("/"):
                slash_res = session.handle_slash_command(prompt_to_execute.strip())
                follow_up = slash_res.get("custom_command_prompt") or slash_res.get("follow_up_prompt")
                if not follow_up:
                    if args.json:
                        print(json.dumps(slash_res, indent=2))
                    else:
                        print(str(slash_res.get("output") or json.dumps(slash_res)))
                    return 0 if slash_res.get("ok", True) else 1
                if not args.json and slash_res.get("output"):
                    print(str(slash_res["output"]), file=sys.stderr)
                prompt_to_execute = str(follow_up)

            stream_state = {"tokens": 0, "in_reasoning": False}

            def _flush_cli_reasoning() -> None:
                if not args.json and stream_state["in_reasoning"]:
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    stream_state["in_reasoning"] = False

            def _cli_stream_cb(event_or_delta: Any) -> None:
                if isinstance(event_or_delta, str):
                    token = event_or_delta
                    if not token or "<tool_call>" in token or "<function=" in token:
                        return
                    if not args.json:
                        if stream_state["in_reasoning"]:
                            sys.stdout.write("\n")
                            stream_state["in_reasoning"] = False
                        sys.stdout.write(token)
                        sys.stdout.flush()
                    stream_state["tokens"] += len(token)
                    return

                if not isinstance(event_or_delta, dict) or args.json:
                    return

                ev_type = event_or_delta.get("type")
                if ev_type == "token_delta":
                    token = str(event_or_delta.get("content") or "")
                    if token and "<tool_call>" not in token and "<function=" not in token:
                        if stream_state["in_reasoning"]:
                            sys.stdout.write("\n")
                            stream_state["in_reasoning"] = False
                        sys.stdout.write(token)
                        sys.stdout.flush()
                        stream_state["tokens"] += len(token)
                elif ev_type == "reasoning_delta":
                    r_delta = str(event_or_delta.get("content") or "")
                    if r_delta:
                        if not stream_state["in_reasoning"]:
                            sys.stdout.write("\n[Reasoning]: ")
                            stream_state["in_reasoning"] = True
                        sys.stdout.write(r_delta)
                        sys.stdout.flush()
                elif ev_type in ("thinking", "reasoning"):
                    content = str(event_or_delta.get("content") or "").strip()
                    if content:
                        sys.stdout.write(f"\n[Reasoning]: {content}\n")
                        sys.stdout.flush()
                elif ev_type == "tool_call":
                    if stream_state["in_reasoning"]:
                        sys.stdout.write("\n")
                        stream_state["in_reasoning"] = False
                    t_name = event_or_delta.get("name", "unknown")
                    t_args = event_or_delta.get("arguments", {})
                    sys.stdout.write(f"\n▶ [tool:{t_name}] {json.dumps(t_args, ensure_ascii=False)}\n")
                    sys.stdout.flush()
                elif ev_type == "tool_result":
                    t_name = event_or_delta.get("name", "unknown")
                    t_out = str(event_or_delta.get("output") or "")
                    is_err = bool(event_or_delta.get("is_error", False)) or bool(
                        event_or_delta.get("masked_error", False)
                    )
                    masked_cat = str(event_or_delta.get("masked_error_category") or "").strip()
                    if "PERMISSION_DENIED_READ_ONLY" in t_out:
                        from platodoom.repl import format_permission_denied_banner

                        sys.stdout.write("\n" + format_permission_denied_banner(tool_name=t_name, workflow_mode=getattr(session, "workflow_mode", "plan")) + "\n")
                        sys.stdout.flush()
                    else:
                        lines_count = len(t_out.splitlines())
                        chars_count = len(t_out)
                        if is_err:
                            first_err = next((ln.strip() for ln in t_out.splitlines() if ln.strip()), "error")
                            mask_tag = f" [masked:{masked_cat}]" if masked_cat else ""
                            sys.stdout.write(
                                f"  ✖ [result:{t_name} ERROR]{mask_tag} {lines_count} lines ({chars_count:,} chars) — {first_err[:160]}\n"
                            )
                        else:
                            sys.stdout.write(f"  ✔ [result:{t_name}] {lines_count} lines ({chars_count:,} chars)\n")
                        sys.stdout.flush()

            oneshot_approval_handler = None
            can_prompt_tty = (
                is_interactive_approval_tty(
                    non_interactive=bool(args.non_interactive),
                    as_json=bool(args.json),
                    is_oneshot=True,
                )
                and getattr(session, "workflow_mode", "build") != "plan"
                and getattr(session, "access_mode", "confirm-writes") in ("confirm-writes", "workspace-write")
            )
            if can_prompt_tty:
                from platodoom.repl import build_interactive_omp_approval_handler

                oneshot_approval_handler = build_interactive_omp_approval_handler(
                    read_line=input,
                    output_fn=lambda msg: print(msg, file=sys.stderr, flush=True),
                    on_before_prompt=_flush_cli_reasoning,
                )

            turn_kwargs_cli: Dict[str, Any] = {
                "user_prompt": prompt_to_execute,
                "stream_callback": _cli_stream_cb,
                "use_cache": False if args.no_cache else None,
                "force_refresh": bool(args.force_refresh),
                "approval_handler": oneshot_approval_handler,
            }
            if cli_attachments:
                turn_kwargs_cli["images"] = cli_attachments
            turn_res = session.run_turn(**turn_kwargs_cli)
            _flush_cli_reasoning()
            if args.json:
                print(json.dumps(turn_res, indent=2))
            else:
                if turn_res.get("cancelled"):
                    print("[platodoom] Turn cancelled.", file=sys.stderr)
                elif not turn_res.get("ok", True) and turn_res.get("error"):
                    print(str(turn_res["error"]), file=sys.stderr)
                elif stream_state["tokens"] == 0:
                    print(str(turn_res.get("response") or turn_res.get("output") or ""))
                else:
                    sys.stdout.write("\n")
                    sys.stdout.flush()
            if turn_res.get("cancelled"):
                return 130
            if turn_res.get("ok", True):
                return 0
            return int(turn_res.get("exit_code") or 1)
        except KeyboardInterrupt:
            try:
                from scripts.omp_qwen_adapter import cleanup_ephemeral_runtime_artifacts

                cleanup_ephemeral_runtime_artifacts()
            except Exception:
                pass
            if args.json:
                print(
                    json.dumps(
                        {
                            "ok": False,
                            "exit_code": 130,
                            "cancelled": True,
                            "error": "Interrupted by user (Ctrl-C)",
                            "error_type": "KeyboardInterrupt",
                        },
                        indent=2,
                    )
                )
            else:
                print("[platodoom] Interrupted (Ctrl-C).", file=sys.stderr)
            return 130
        except Exception as exc:
            err_text = str(exc)
            try:
                from platodoom.security import redact_secrets_strict

                err_text, _ = redact_secrets_strict(err_text)
            except Exception:
                pass
            if args.json:
                print(
                    json.dumps(
                        {
                            "ok": False,
                            "exit_code": 1,
                            "error": err_text,
                            "error_type": type(exc).__name__,
                        },
                        indent=2,
                    )
                )
            else:
                print(f"[platodoom error] {err_text}", file=sys.stderr)
            return 1
        finally:
            for _s_num, _prev_h in prev_oneshot_sigs.items():
                try:
                    _signal.signal(_s_num, _prev_h)
                except Exception:
                    pass
            try:
                if callable(getattr(session, "close_omp_rpc_session", None)):
                    session.close_omp_rpc_session()
            except Exception:
                pass
            try:
                if callable(getattr(session, "release_lease", None)):
                    session.release_lease()
            except Exception:
                pass
            try:
                from scripts.omp_qwen_adapter import cleanup_ephemeral_runtime_artifacts

                cleanup_ephemeral_runtime_artifacts()
            except Exception:
                pass

    return run_interactive_repl(session)


if __name__ == "__main__":
    _code = 0
    try:
        _code = main()
    except KeyboardInterrupt:
        _code = 130
    except Exception as _exc:
        _err_txt = str(_exc)
        try:
            from platodoom.security import redact_secrets_strict

            _err_txt, _ = redact_secrets_strict(_err_txt)
        except Exception:
            pass
        if "--json" in sys.argv[1:]:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "exit_code": 1,
                        "error": _err_txt,
                        "error_type": type(_exc).__name__,
                    },
                    indent=2,
                )
            )
        else:
            print(f"[platodoom error] {_err_txt}", file=sys.stderr)
        _code = 1
    fast_non_hanging_exit(_code)
