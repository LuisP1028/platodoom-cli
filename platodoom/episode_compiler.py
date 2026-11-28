"""
platodoom/episode_compiler.py — Local Full-Agentic Prompt Compiler (`agy` + `craft-lookup` MCP),
Optional Warm-Only `qwen3.8-27b` Backend, Level 2 OFF Verbatim Bypass, and Single-Clip Re-Roll.

Zero Colab GPU allocation is required for default local compilation (`agy-local`).
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.channels import (
    ASSET_SUBFOLDER_TO_KIND,
    CANNED_SOUNDSCAPE_SPEECH_SUFFIX,
    CLIP_DURATION_SEC,
    CLIP_FPS,
    CLIP_HEIGHT,
    CLIP_NUM_FRAMES,
    CLIP_WIDTH,
    DEFAULT_EPISODE_CLIPS,
    FAST_MONTAGE_NUM_FRAMES,
    KIND_TO_ASSET_SUBFOLDER,
    KNIGHTCORE_CHANNEL_ID,
    KNIGHTCORE_DEFAULT_AESTHETIC_VIBE,
    KNIGHTCORE_STYLE_BIBLE_VERSION,
    MAX_EPISODE_CLIPS,
    MAX_REFS_PER_CLIP,
    MAX_SPOKEN_WORDS_PER_CLIP,
    MIN_EPISODE_CLIPS,
    SEED_AUTO_ASSET_BINDING_MAP,
    VALID_ASSET_SUBFOLDERS,
    VALID_CLIP_NUM_FRAMES,
    VALID_DIALOGUE_MODES,
    VALID_EPISODE_MODES,
    VALID_MUSIC_MODES,
    build_default_channel_manifest,
    clean_asset_label,
    clip_duration_for_frames,
    count_spoken_words,
    draw_distinct_camera_styles,
    draw_distinct_seeds,
    draw_random_seed,
    format_ref2va_prompt,
    generate_episode_id,
    get_default_knightcore_camera_styles,
    get_knightcore_music_mix_defaults,
    get_knightcore_style_bible,
    get_sticky_render_profile,
    is_ref2va_prompt,
    load_channel_aesthetics_markdown,
    normalize_clip_picture_tokens,
    parse_ref2va_sections,
    resolve_render_profile,
    snap_clip_num_frames,
    strip_canned_soundscape_suffix,
    validate_channel_id,
    validate_episode_manifest,
    validate_picture_tokens,
    validate_ref2va_prompt,
)
from platodoom.films import FilmsError, FilmsValidationError

# ---------------------------------------------------------------------------
# Public Constants, Prompt-Refiner System Prompt & JSON Schemas
# ---------------------------------------------------------------------------
COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b")
DEFAULT_AGY_COMPILER_MODEL: str = "gemini-3.8-flash-low"
FULL_COMPILE_TIMEOUT_SEC: float = 95.0
CLIP_REROLL_TIMEOUT_SEC: float = 55.0

MINIMAX_H3_REF2VA_SYSTEM_PROMPT: str = """You write short, plain-English prompts for MiniMax-H3 Reference-to-Video (ComfyUI `MiniMaxH3ReferenceToVideo`).

You will be given:
- The channel's `aesthetics.md` (look, lighting, motion, physics, and sound character)
- For each clip: one Scenario, one assigned Camera Style, the attached `<Picture 1..K>` reference images, and the Realism LoRA and dialogue settings.

For each clip, write a clean 4-sentence plain-English paragraph (roughly 65–105 words total) with NO section headers, NO bullet lists, and NO markdown:
1. When Realism LoRA is ON, start the prompt directly with `r34l1sm, `. When Realism LoRA is OFF, omit `r34l1sm`.
2. Establish the visual look, natural lighting, and the clip's assigned Camera Style in plain, natural English.
3. Reference every attached image directly by its exact `<Picture 1>` through `<Picture K>` tag. Never invent clothing or armor from filenames — either inspect `image_path` directly or simply refer to each image neutrally (for example, `the figure from <Picture 1>`, `the man from <Picture 2>`, `the launcher from <Picture 3>`).
4. Describe the continuous physical action, rapid frantic movement, heavy motion blur, forceful impact reactions, and raw diegetic environmental and impact sound chronologically in concrete visual terms that embody `aesthetics.md` (never repeat meta-jargon like `double speed` or `ragdoll physics` verbatim). When dialogue is enabled, wrap spoken lines in `<d>[Language] ...</d>`.
"""

REF2VA_PROMPT_REFINER_SYSTEM_PROMPT: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT

_CLIP_ITEM_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clip_index": {"type": "integer", "minimum": 1, "maximum": 8},
        "num_frames": {"type": "integer", "enum": [56, 73, 90, 107, 124]},
        "prompt": {"type": "string"},
    },
    "required": [
        "clip_index",
        "prompt",
    ],
    "additionalProperties": True,
}

EPISODE_COMPILE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "premise_summary": {"type": "string"},
        "craft_lookup_terms": {
            "type": "array",
            "items": {"type": "string"},
        },
        "clips": {
            "type": "array",
            "minItems": MIN_EPISODE_CLIPS,
            "maxItems": MAX_EPISODE_CLIPS,
            "items": _CLIP_ITEM_SCHEMA,
        },
    },
    "required": ["clips"],
    "additionalProperties": True,
}

CLIP_REROLL_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "craft_lookup_terms": {
            "type": "array",
            "items": {"type": "string"},
        },
        "clip": _CLIP_ITEM_SCHEMA,
    },
    "required": ["clip"],
    "additionalProperties": True,
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_agy_binary(env: Optional[Mapping[str, str]] = None) -> Optional[str]:
    eff = env if env is not None else os.environ
    override = str(eff.get("PLATODOOM_AGY_BIN") or "").strip()
    if override:
        if os.path.isfile(override) and os.access(override, os.X_OK):
            return override
        return shutil.which(override, path=eff.get("PATH"))
    found = shutil.which("agy", path=eff.get("PATH"))
    if found:
        return found
    home_local = Path(eff.get("HOME") or str(Path.home())).expanduser() / ".local" / "bin" / "agy"
    if home_local.is_file() and os.access(str(home_local), os.X_OK):
        return str(home_local)
    return None


def _parse_agy_mcp_list_craft_lookup(output: str) -> Tuple[bool, Optional[str]]:
    """Parses `agy mcp list` stdout to verify whether `craft-lookup` is registered and enabled."""
    for raw_line in (output or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if parts and parts[0].lower() == "craft-lookup":
            status = parts[2].lower() if len(parts) >= 3 else ""
            cmd_part = " ".join(parts[3:]) if len(parts) >= 4 else ""
            return (status == "enabled"), (cmd_part or None)
    return False, None


def _resolve_craft_lookup_mcp_cfg(
    *,
    env: Optional[Mapping[str, str]] = None,
    fallback_cmd_str: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    try:
        from platodoom.discovery import discover_workspace_capabilities
        from platodoom.mcp_bridge import _resolve_server_config

        home_dir = Path(env["HOME"]).expanduser() if (env and env.get("HOME")) else None
        caps = discover_workspace_capabilities(Path.cwd(), home_dir=home_dir, include_global=True)
        cfg = _resolve_server_config("craft-lookup", capabilities=caps)
        if isinstance(cfg, dict) and cfg.get("command"):
            return cfg
    except Exception:
        pass

    # Pure-stdlib fallback when optional PyYAML (used by discovery.py) is absent
    home_base = Path(env["HOME"]).expanduser() if (env and env.get("HOME")) else Path.home()
    for cfg_file in (
        home_base / ".gemini" / "config" / "mcp_config.json",
        home_base / ".gemini" / "antigravity" / "mcp_config.json",
    ):
        if cfg_file.is_file():
            try:
                raw = json.loads(cfg_file.read_text(encoding="utf-8"))
                servers = raw.get("mcpServers") if isinstance(raw, dict) else {}
                entry = servers.get("craft-lookup") if isinstance(servers, dict) else None
                if isinstance(entry, dict) and entry.get("command"):
                    return {
                        "name": "craft-lookup",
                        "scope": "user",
                        "transport": "stdio",
                        "command": str(entry["command"]),
                        "args": [str(a) for a in (entry.get("args") or [])],
                        "env": dict(entry.get("env") or {}),
                    }
            except Exception:
                pass

    if fallback_cmd_str:
        tokens = fallback_cmd_str.strip().split()
        if tokens:
            return {
                "name": "craft-lookup",
                "scope": "user",
                "transport": "stdio",
                "command": tokens[0],
                "args": tokens[1:],
                "env": {"PYTHONUNBUFFERED": "1"},
            }
    return None


def _execute_stdio_jsonrpc_pure_stdlib(
    srv_cfg: Dict[str, Any],
    method: str,
    params: Dict[str, Any],
    timeout_sec: float = 5.0,
) -> Dict[str, Any]:
    """Reuses `platodoom.mcp_bridge._execute_stdio_jsonrpc` when available, with pure-stdlib JSON-RPC 2.0 fallback."""
    try:
        from platodoom.mcp_bridge import _execute_stdio_jsonrpc

        return _execute_stdio_jsonrpc(srv_cfg, method, params, timeout_sec=timeout_sec)
    except ImportError:
        pass

    import select

    command = srv_cfg.get("command")
    if not command:
        return {"ok": False, "error": "Missing stdio command for MCP server."}
    args = [str(a) for a in (srv_cfg.get("args") or [])]
    child_env = dict(os.environ)
    for k, v in (srv_cfg.get("env") or {}).items():
        child_env[str(k)] = str(v)

    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "platodoom", "version": "1.0.1"},
        },
    }
    notif = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
    target_req = {"jsonrpc": "2.0", "id": 2, "method": method, "params": params}

    proc: Optional[subprocess.Popen[str]] = None
    try:
        proc = subprocess.Popen(
            [str(command), *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=child_env,
            bufsize=1,
        )
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(init_req) + "\n" + json.dumps(notif) + "\n" + json.dumps(target_req) + "\n")
        proc.stdin.flush()

        deadline = time.monotonic() + max(0.5, float(timeout_sec))
        fd = proc.stdout.fileno()
        buf = ""
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            ready, _, _ = select.select([fd], [], [], min(0.25, remaining))
            if not ready:
                if proc.poll() is not None and not buf:
                    break
                continue
            chunk = os.read(fd, 65536).decode("utf-8", errors="replace")
            if not chunk:
                if proc.poll() is not None:
                    break
                continue
            buf += chunk
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    msg = json.loads(line)
                except Exception:
                    continue
                if isinstance(msg, dict) and msg.get("id") == 2:
                    if msg.get("error"):
                        return {"ok": False, "error": msg["error"]}
                    return {"ok": True, "result": msg.get("result")}
        return {"ok": False, "error": "Timed out waiting for stdio JSON-RPC response."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# Preflight & Warm Endpoint Discovery
# ---------------------------------------------------------------------------
def check_agy_and_craft_lookup_preflight(
    *,
    env: Optional[Mapping[str, str]] = None,
    runner_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Fail-fast preflight verifying:
      1. Local `agy` binary is available and executable.
      2. `craft-lookup` MCP server is enabled in `agy mcp list` AND responds live to JSON-RPC `tools/list`.
    Raises `FilmsError("AGY_UNAVAILABLE", 503)` or `FilmsError("CRAFT_LOOKUP_UNAVAILABLE", 503)`.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    if str(eff_env.get("PLATODOOM_CRAFT_LOOKUP_DISABLED") or "").strip().lower() in ("1", "true", "yes"):
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            "craft-lookup MCP server is disabled or unreachable. Enable `craft-lookup` in `agy mcp list`, "
            "or switch Level 2 OFF (Verbatim) to author 5-second clip prompts directly without MCP compilation.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim"},
        )

    agy_bin = _resolve_agy_binary(eff_env)
    if not agy_bin:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "Headless `agy` CLI binary was not found on PATH. Install/authenticate Antigravity CLI (`agy`), "
            "or switch Level 2 OFF (Verbatim) to write clip prompts directly.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim"},
        )

    # 1. Verify `craft-lookup` is enabled in `agy mcp list`
    run_proc = runner_fn or subprocess.run
    try:
        mcp_list_proc = run_proc(
            [agy_bin, "mcp", "list"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=6.0,
            env=eff_env,
        )
    except subprocess.TimeoutExpired as exc:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "`agy mcp list` timed out after 6s while checking local `craft-lookup` availability.",
            status_code=503,
        ) from exc
    except Exception as exc:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            f"Failed to execute `{agy_bin} mcp list`: {exc}",
            status_code=503,
        ) from exc

    if int(getattr(mcp_list_proc, "returncode", 1)) != 0:
        err_snip = str(getattr(mcp_list_proc, "stderr", "") or getattr(mcp_list_proc, "stdout", "")).strip()[:300]
        raise FilmsError(
            "AGY_UNAVAILABLE",
            f"`agy mcp list` exited with code {mcp_list_proc.returncode}: {err_snip or 'unauthenticated or broken agy CLI'}",
            status_code=503,
        )

    enabled_in_agy, cmd_str = _parse_agy_mcp_list_craft_lookup(str(getattr(mcp_list_proc, "stdout", "") or ""))
    if not enabled_in_agy:
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            "`craft-lookup` MCP server is not enabled in `agy mcp list`. Level 2 compilation requires live "
            "`craft-lookup` cinematography ontology access (never fabricated). Enable `craft-lookup` or switch "
            "Level 2 OFF (Verbatim) to edit clip prompts directly.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim"},
        )

    # 2. Verify live JSON-RPC `tools/list` on `craft-lookup`
    srv_cfg = _resolve_craft_lookup_mcp_cfg(env=eff_env, fallback_cmd_str=cmd_str)
    if not srv_cfg:
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            "`craft-lookup` MCP server configuration could not be resolved locally. Switch Level 2 OFF (Verbatim) "
            "or repair your `craft-lookup` MCP config.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim"},
        )

    if mcp_probe_fn is not None:
        probe_res = mcp_probe_fn(srv_cfg)
    else:
        probe_res = _execute_stdio_jsonrpc_pure_stdlib(srv_cfg, "tools/list", {}, timeout_sec=5.0)

    if not isinstance(probe_res, dict) or not probe_res.get("ok"):
        err_detail = (probe_res or {}).get("error") if isinstance(probe_res, dict) else "no response"
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            f"`craft-lookup` MCP server failed live health probe ({err_detail}). "
            "Switch Level 2 OFF (Verbatim) to author prompts directly without MCP compilation.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim", "probe_error": str(err_detail)},
        )

    tools_raw = ((probe_res.get("result") or {}).get("tools") or []) if isinstance(probe_res.get("result"), dict) else []
    tool_names = [str(t.get("name") or "") for t in tools_raw if isinstance(t, dict) and t.get("name")]
    if not any(t in tool_names for t in ("craft_lookup", "lookup_ontology_term")):
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            f"`craft-lookup` MCP server is reachable but does not expose expected cinematography lookup tools (found: {tool_names}). "
            "Switch Level 2 OFF (Verbatim) to author clips directly.",
            status_code=503,
            details={"suggested_fallback": "level2_off_verbatim", "tools": tool_names},
        )

    return {
        "agy_bin": agy_bin,
        "craft_lookup_ready": True,
        "tools": tool_names,
        "craft_lookup_config": srv_cfg,
    }


def probe_warm_qwen_endpoint(
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout_sec: float = 0.5,
) -> Optional[Dict[str, Any]]:
    """
    Non-blocking (< 1s) check for an already-warm Colab `qwen3.8-27b` endpoint.
    NEVER provisions a cold Colab GPU.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    try:
        from scripts.provision_colab_serving import discover_warm_colab_endpoints

        disc = discover_warm_colab_endpoints(
            repo_dir=Path.cwd(),
            target_model="qwen3.8-27b",
            probe_timeout_sec=min(0.8, max(0.15, float(timeout_sec))),
            env=eff_env,
            allow_leased_switch=False,
        )
        if not isinstance(disc, dict):
            return None
        match_type = str(disc.get("match_type") or "none")
        best = disc.get("best_endpoint") or disc.get("endpoint")
        if match_type == "exact_model_loaded" and isinstance(best, dict) and best.get("endpoint_url"):
            return {
                "endpoint_url": str(best["endpoint_url"]),
                "bearer_token": str(best.get("bearer_token") or best.get("auth_token") or "EMPTY"),
                "model_alias": str(best.get("active_model") or best.get("model") or "qwen3.8-27b"),
                "gpu_tier": best.get("gpu_tier") or best.get("gpu_type"),
                "match_type": match_type,
            }
    except Exception:
        return None
    return None


def get_compiler_capabilities(*, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Fast (< 1s) read-only compiler capability status for `GET /api/channels/knightcore`."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    agy_bin = _resolve_agy_binary(eff_env)
    craft_cfg = _resolve_craft_lookup_mcp_cfg(env=eff_env)
    craft_disabled = str(eff_env.get("PLATODOOM_CRAFT_LOOKUP_DISABLED") or "").strip().lower() in ("1", "true", "yes")
    warm_qwen = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.45)

    return {
        "default_backend": "agy-local",
        "backends": {
            "agy-local": {
                "available": bool(agy_bin) and (craft_cfg is not None) and (not craft_disabled),
                "agy_bin_found": bool(agy_bin),
                "craft_lookup_configured": bool(craft_cfg) and (not craft_disabled),
                "requires_colab_gpu": False,
                "label": "agy + craft-lookup (Local · Default)",
            },
            "qwen3.8-27b": {
                "available": warm_qwen is not None,
                "warm_online": warm_qwen is not None,
                "endpoint_url": warm_qwen["endpoint_url"] if warm_qwen else None,
                "gpu_tier": warm_qwen.get("gpu_tier") if warm_qwen else None,
                "requires_colab_gpu": True,
                "cold_provision_allowed": False,
                "label": (
                    "qwen3.8-27b (Warm Colab · Online)"
                    if warm_qwen is not None
                    else "qwen3.8-27b (Warm Colab Only · Offline)"
                ),
            },
        },
    }


# ---------------------------------------------------------------------------
# Headless `agy` Subprocess Runner
# ---------------------------------------------------------------------------
def _extract_json_object_from_text(raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Headless `agy` returned empty stdout.", status_code=502)

    try:
        parsed = json.loads(text)
    except Exception:
        # Attempt fenced JSON extraction if extra banner lines surrounded JSON
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not m:
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Headless `agy` did not return valid JSON output (preview: {text[:240]!r}).",
                status_code=502,
            )
        try:
            parsed = json.loads(m.group(0))
        except Exception as exc:
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Headless `agy` returned unparseable JSON: {exc}",
                status_code=502,
            ) from exc

    if not isinstance(parsed, dict):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Headless `agy` output must be a JSON object.", status_code=502)

    # Unwrap official `agy --output-format json` envelope when present
    if "structured_output" in parsed or ("status" in parsed and "response" in parsed):
        status_str = str(parsed.get("status") or "").upper()
        if status_str and status_str not in ("SUCCESS", "OK"):
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` returned non-success status '{status_str}': {str(parsed.get('error') or parsed.get('response') or '')[:240]}",
                status_code=503,
            )
        so = parsed.get("structured_output")
        if isinstance(so, dict):
            return so
        resp_text = str(parsed.get("response") or "").strip()
        if resp_text:
            try:
                inner = json.loads(resp_text)
                if isinstance(inner, dict):
                    return inner
            except Exception as exc:
                raise FilmsError(
                    "AGY_MALFORMED_OUTPUT",
                    f"Headless `agy` `response` field was not valid JSON: {exc}",
                    status_code=502,
                ) from exc
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Headless `agy` envelope contained neither valid `structured_output` nor JSON `response`.",
            status_code=502,
        )

    return parsed


def _invoke_headless_agy(
    prompt: str,
    *,
    schema: Mapping[str, Any],
    timeout_sec: float,
    env: Optional[Mapping[str, str]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_bin: Optional[str] = None,
    add_dirs: Sequence[str] = (),
) -> Tuple[Dict[str, Any], float]:
    """
    Executes headless `agy` in an isolated temporary directory with strict JSON schema output
    and bounded subprocess timeout. Zero workspace files are modified.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_bin = agy_bin or _resolve_agy_binary(eff_env)
    if not resolved_bin:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "Headless `agy` binary is not installed or not found on PATH.",
            status_code=503,
        )

    t0 = time.perf_counter()
    run_fn = subprocess_fn or subprocess.run
    bounded_timeout = max(5.0, float(timeout_sec))
    print_timeout_int = max(5, int(bounded_timeout))
    effort = str(eff_env.get("PLATODOOM_AGY_COMPILER_EFFORT") or "low").strip() or "low"
    raw_model = eff_env.get("PLATODOOM_AGY_COMPILER_MODEL")
    if raw_model is None:
        model_override = DEFAULT_AGY_COMPILER_MODEL
    elif str(raw_model).strip().lower() in ("", "default", "none"):
        model_override = ""
    else:
        model_override = str(raw_model).strip()

    with tempfile.TemporaryDirectory(prefix="platodoom_agy_compile_") as tmp_dir:
        schema_path = os.path.join(tmp_dir, "episode_schema.json")
        with open(schema_path, "w", encoding="utf-8") as sf:
            json.dump(schema, sf)

        cmd: List[str] = [
            resolved_bin,
            "--output-format", "json",
            "--json-schema", schema_path,
            "--disable-slash-commands",
            "--dangerously-skip-permissions",
            "--effort", effort,
            "--print-timeout", f"{print_timeout_int}s",
        ]
        if model_override:
            cmd.extend(["--model", model_override])
        seen_dirs: set[str] = set()
        for d in (add_dirs or ()):
            d_str = str(d or "").strip()
            if d_str and os.path.isdir(d_str) and d_str not in seen_dirs:
                seen_dirs.add(d_str)
                cmd.extend(["--add-dir", d_str])
        cmd.extend(["--print", prompt])

        try:
            proc = run_fn(
                cmd,
                cwd=tmp_dir,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=bounded_timeout,
                env=eff_env,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raise FilmsError(
                "AGY_TIMEOUT",
                f"Headless `agy` prompt compilation timed out after {bounded_timeout:.0f}s "
                "(retry or switch Level 2 OFF for instant verbatim editing).",
                status_code=504,
                details={"timeout_sec": bounded_timeout, "elapsed_ms": elapsed_ms},
            ) from exc
        except FileNotFoundError as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` binary could not be launched: {exc}",
                status_code=503,
            ) from exc
        except Exception as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Unexpected error running headless `agy`: {exc}",
                status_code=503,
            ) from exc

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    rc = int(getattr(proc, "returncode", 1))
    stdout_str = str(getattr(proc, "stdout", "") or "")
    stderr_str = str(getattr(proc, "stderr", "") or "")
    if rc != 0:
        detail_msg = (stderr_str or stdout_str).strip()[:360]
        if "timeout" in detail_msg.lower() or "timed out" in detail_msg.lower():
            raise FilmsError(
                "AGY_TIMEOUT",
                f"Headless `agy` hit print-timeout ({print_timeout_int}s): {detail_msg}",
                status_code=504,
                details={"returncode": rc, "elapsed_ms": elapsed_ms},
            )
        raise FilmsError(
            "AGY_UNAVAILABLE",
            f"Headless `agy` exited non-zero (code {rc}): {detail_msg or 'check agy login/authentication'}",
            status_code=503,
            details={"returncode": rc, "elapsed_ms": elapsed_ms},
        )

    payload = _extract_json_object_from_text(stdout_str)
    return payload, elapsed_ms


# ---------------------------------------------------------------------------
# Prompt Builders (Grounded in Locked `knightcore` Visual Bible)
# ---------------------------------------------------------------------------
def _normalize_subject_inputs(raw_subjects: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_subjects or [], start=1):
        if not isinstance(item, Mapping):
            continue
        fid = str(item.get("drive_file_id") or item.get("id") or "").strip()
        fname = str(item.get("drive_name") or item.get("name") or f"subject_{idx}.png").strip()
        label = str(item.get("label") or f"Subject {idx}").strip()
        rel = str(item.get("drive_rel_path") or f"PLATODOOM_FILMS_REFS/people/{fname}").strip()
        entry: Dict[str, Any] = {
            "label": label,
            "drive_file_id": fid,
            "drive_name": fname,
            "drive_rel_path": rel,
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "people",
            "kind": "person",
        }
        lp = str(item.get("local_path") or "").strip()
        if lp:
            entry["local_path"] = lp
        out.append(entry)
    return out


def _normalize_set_inputs(raw_sets: Sequence[Mapping[str, Any]], channel_id: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_sets or [], start=1):
        if not isinstance(item, Mapping):
            continue
        fid = str(item.get("drive_file_id") or item.get("id") or "").strip()
        fname = str(item.get("drive_name") or item.get("name") or f"set_{idx}.png").strip()
        set_id = str(item.get("set_id") or f"set_{idx}").strip()
        rel = str(item.get("drive_rel_path") or f"PLATODOOM_FILMS/channels/{channel_id}/sets/{fname}").strip()
        entry_s: Dict[str, Any] = {
            "set_id": set_id,
            "label": str(item.get("label") or f"Set {idx}"),
            "drive_file_id": fid,
            "drive_name": fname,
            "drive_rel_path": rel,
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "sets",
            "kind": "set",
        }
        lp_s = str(item.get("local_path") or "").strip()
        if lp_s:
            entry_s["local_path"] = lp_s
        out.append(entry_s)
    return out


def _normalize_music_input(raw_music: Optional[Mapping[str, Any]], channel_id: str) -> Optional[Dict[str, Any]]:
    if not isinstance(raw_music, Mapping):
        return None
    fid = str(raw_music.get("drive_file_id") or raw_music.get("id") or "").strip()
    fname = str(raw_music.get("drive_name") or raw_music.get("name") or "").strip()
    if not fid and not fname:
        return None
    mix_defaults = get_knightcore_music_mix_defaults()
    raw_mix = raw_music.get("mix_config")
    if isinstance(raw_mix, Mapping):
        mix_defaults.update(raw_mix)
    return {
        "drive_file_id": fid,
        "drive_name": fname,
        "drive_rel_path": str(raw_music.get("drive_rel_path") or f"PLATODOOM_FILMS/channels/{channel_id}/music/{fname}"),
        "size_bytes": int(raw_music.get("size_bytes") or 0),
        "mix_config": mix_defaults,
    }


def _normalize_item_inputs(raw_items: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Normalizes physical object references (`assets/{props,weapons,vehicles}`) for Ref2VA binding."""
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_items or [], start=1):
        if not isinstance(item, Mapping):
            continue
        fid = str(item.get("drive_file_id") or item.get("id") or "").strip()
        fname = str(item.get("drive_name") or item.get("name") or f"item_{idx}.png").strip()
        raw_sub = str(item.get("asset_subfolder") or item.get("subfolder") or "").strip().lower()
        raw_kind = str(item.get("kind") or "").strip().lower()
        if raw_sub not in VALID_ASSET_SUBFOLDERS:
            # Infer subfolder from drive_rel_path if present
            rel_low = str(item.get("drive_rel_path") or "").lower().replace("\\", "/")
            inferred_sub = ""
            for cand_sub in VALID_ASSET_SUBFOLDERS:
                if f"/assets/{cand_sub}/" in rel_low or rel_low.startswith(f"assets/{cand_sub}/"):
                    inferred_sub = cand_sub
                    break
            raw_sub = inferred_sub or KIND_TO_ASSET_SUBFOLDER.get(raw_kind, "props")
        kind = raw_kind if raw_kind in ("weapon", "prop", "vehicle") else ASSET_SUBFOLDER_TO_KIND.get(raw_sub, "prop")
        item_id = str(item.get("item_id") or f"item_{idx}").strip()
        asset_label = clean_asset_label(item, fallback_kind=kind)
        rel = str(item.get("drive_rel_path") or f"PLATODOOM_FILMS_REFS/assets/{raw_sub}/{fname}").strip()
        entry_i: Dict[str, Any] = {
            "item_id": item_id,
            "label": str(item.get("label") or asset_label),
            "asset_label": asset_label,
            "kind": kind,
            "asset_subfolder": raw_sub,
            "drive_file_id": fid,
            "drive_name": fname,
            "drive_rel_path": rel,
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "assets",
        }
        lp_i = str(item.get("local_path") or "").strip()
        if lp_i:
            entry_i["local_path"] = lp_i
        out.append(entry_i)
    return out


def _resolve_seed_bound_items(
    *,
    seed: Optional[Mapping[str, Any]],
    premise_text: str,
    available_items: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Resolves physical weapon/prop/vehicle items for a clip's seed/premise:
      1. Explicit `seed.pinned_assets` matched in exact order against `available_items`.
      2. Deterministic `SEED_AUTO_ASSET_BINDING_MAP` matching by `seed.id` or premise keywords.
      3. Returns `[]` cleanly when no uploaded asset matches (text-only fallback, zero error).
    """
    if not available_items:
        return []

    def _match_ref_str(ref_str: str) -> Optional[Dict[str, Any]]:
        key = str(ref_str or "").strip().lower()
        if not key:
            return None
        for it in available_items:
            candidates = {
                str(it.get("drive_file_id") or "").strip().lower(),
                str(it.get("id") or "").strip().lower(),
                str(it.get("item_id") or "").strip().lower(),
                str(it.get("drive_name") or "").strip().lower(),
                str(it.get("drive_rel_path") or "").strip().lower(),
                str(it.get("asset_label") or "").strip().lower(),
                f"{it.get('asset_subfolder', '')}/{it.get('drive_name', '')}".strip("/").lower(),
            }
            if key in candidates:
                return dict(it)
        return None

    # Layer 1: Explicit seed pinned_assets
    if isinstance(seed, Mapping) and isinstance(seed.get("pinned_assets"), (list, tuple)) and seed["pinned_assets"]:
        matched_pinned: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for pin in seed["pinned_assets"]:
            found = _match_ref_str(str(pin))
            if found is not None:
                uid = str(found.get("drive_file_id") or found.get("drive_name") or found.get("item_id"))
                if uid not in seen_ids:
                    seen_ids.add(uid)
                    matched_pinned.append(found)
        if matched_pinned:
            return matched_pinned

    # Layer 2: Deterministic seed-ID / keyword auto-binding against uploaded assets/{props,weapons,vehicles}
    rules: List[Dict[str, Any]] = []
    seed_id = str(seed.get("id") or "").strip() if isinstance(seed, Mapping) else ""
    if seed_id and seed_id in SEED_AUTO_ASSET_BINDING_MAP:
        rules.append(SEED_AUTO_ASSET_BINDING_MAP[seed_id])
    else:
        haystack = f"{seed.get('text', '') if isinstance(seed, Mapping) else ''} {premise_text}".lower()
        for rule in SEED_AUTO_ASSET_BINDING_MAP.values():
            kws = rule.get("keywords") or ()
            if any(re.search(rf"\b{re.escape(kw.replace('_', ' '))}\b|\b{re.escape(kw)}\b", haystack) for kw in kws):
                rules.append(rule)

    matched_auto: List[Dict[str, Any]] = []
    seen_auto: set[str] = set()
    for rule in rules:
        target_sub = str(rule.get("subfolder") or "").strip().lower()
        kws = tuple(str(k).lower() for k in (rule.get("keywords") or ()))
        for it in available_items:
            sub = str(it.get("asset_subfolder") or "").strip().lower()
            stem = os.path.splitext(str(it.get("drive_name") or ""))[0].lower()
            albl = str(it.get("asset_label") or "").lower()
            if target_sub and sub and sub != target_sub:
                continue
            if any((kw in stem or kw.replace("_", " ") in albl) for kw in kws):
                uid = str(it.get("drive_file_id") or it.get("drive_name") or it.get("item_id"))
                if uid not in seen_auto:
                    seen_auto.add(uid)
                    matched_auto.append(dict(it))
                    break
    return matched_auto


def _extract_channel_toggles(
    channel_manifest: Mapping[str, Any],
    request: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, str, str]:
    req = request if isinstance(request, Mapping) else {}
    sb = channel_manifest.get("style_bible") if isinstance(channel_manifest.get("style_bible"), Mapping) else {}

    dm = str(req.get("dialogue_mode") or channel_manifest.get("dialogue_mode") or sb.get("dialogue_mode") or "non_verbal_only").strip().lower()
    if dm not in VALID_DIALOGUE_MODES:
        dm = "non_verbal_only"

    mm = str(req.get("music_mode") or channel_manifest.get("music_mode") or sb.get("music_mode") or "external_bed_only").strip().lower()
    if mm not in VALID_MUSIC_MODES:
        mm = "external_bed_only"

    em_raw = req.get("episode_mode")
    if em_raw is not None and str(em_raw).strip():
        em = str(em_raw).strip().lower()
    elif req.get("multi_scenario") is not None:
        em = "multi_scenario_montage" if bool(req.get("multi_scenario")) else "continuous_narrative"
    else:
        em = str(channel_manifest.get("episode_mode") or sb.get("episode_mode") or "multi_scenario_montage").strip().lower()
    if em not in VALID_EPISODE_MODES:
        em = "multi_scenario_montage"

    return dm, mm, em


def _preassign_clip_references(
    *,
    clip_count: int,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]],
    premise: str,
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
) -> List[List[Dict[str, Any]]]:
    """
    Deterministically assigns compacted `<Picture 1..K>` references for each clip BEFORE calling the LLM,
    so the LLM inspects the exact `<Picture 1..K>` files for that clip and writes all 6 Ref2VA sections natively.
    """
    plan: List[List[Dict[str, Any]]] = []
    subj_list = list(subjects or [])
    set_list = list(sets or [])
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        seed_text = str(sd.get("text") or "") if isinstance(sd, Mapping) else str(premise or "")
        mentioned_nums = sorted(
            {
                int(m.group(1))
                for m in re.finditer(r"\bSubject\s+(\d+)\b|<\s*Subject\s+(\d+)\s*>", seed_text, flags=re.IGNORECASE)
                if m.group(1) or m.group(2)
            }
            | {
                int(m.group(2))
                for m in re.finditer(r"\bSubject\s+(\d+)\b|<\s*Subject\s+(\d+)\s*>", seed_text, flags=re.IGNORECASE)
                if m.group(2)
            }
        )
        chosen_subjs: List[Dict[str, Any]] = []
        if mentioned_nums and subj_list:
            for n in mentioned_nums:
                if 1 <= n <= len(subj_list):
                    s_cand = dict(subj_list[n - 1])
                    if s_cand not in chosen_subjs:
                        chosen_subjs.append(s_cand)
        if not chosen_subjs and subj_list:
            chosen_subjs = [dict(subj_list[(idx - 1) % len(subj_list)])]

        bound_items = _resolve_seed_bound_items(seed=sd, premise_text=seed_text, available_items=items)
        chosen_sets = [dict(set_list[(idx - 1) % len(set_list)])] if set_list else []

        clip_refs: List[Dict[str, Any]] = []
        slot = 1
        for s in chosen_subjs:
            entry = {
                "picture_slot": slot,
                "kind": "person",
                "label": s["label"],
                "drive_file_id": s["drive_file_id"],
                "drive_name": s["drive_name"],
                "category": "people",
                "drive_rel_path": s["drive_rel_path"],
            }
            if s.get("local_path"):
                entry["local_path"] = s["local_path"]
            clip_refs.append(entry)
            slot += 1
        for it in bound_items:
            entry = {
                "picture_slot": slot,
                "kind": it["kind"],
                "label": it.get("label") or it["asset_label"],
                "asset_label": it["asset_label"],
                "asset_subfolder": it["asset_subfolder"],
                "item_id": it["item_id"],
                "drive_file_id": it["drive_file_id"],
                "drive_name": it["drive_name"],
                "category": "assets",
                "drive_rel_path": it["drive_rel_path"],
            }
            if it.get("local_path"):
                entry["local_path"] = it["local_path"]
            clip_refs.append(entry)
            slot += 1
        for st in chosen_sets:
            entry = {
                "picture_slot": slot,
                "kind": "set",
                "label": st.get("label") or st["set_id"],
                "set_id": st["set_id"],
                "drive_file_id": st["drive_file_id"],
                "drive_name": st["drive_name"],
                "category": "sets",
                "drive_rel_path": st["drive_rel_path"],
            }
            if st.get("local_path"):
                entry["local_path"] = st["local_path"]
            clip_refs.append(entry)
            slot += 1
        plan.append(clip_refs[:MAX_REFS_PER_CLIP])
    return plan


def _build_episode_compiler_prompt(
    *,
    channel_manifest: Mapping[str, Any],
    clip_count: int,
    premise: str,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    craft_context_note: Optional[str] = None,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_frame_targets: Optional[Sequence[int]] = None,
    fast_cuts: bool = False,
    include_system_prompt: bool = True,
) -> str:
    style_bible = (
        channel_manifest.get("style_bible")
        if isinstance(channel_manifest.get("style_bible"), Mapping)
        else get_knightcore_style_bible()
    )
    cid = str(channel_manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    bible_version = str(style_bible.get("version") or KNIGHTCORE_STYLE_BIBLE_VERSION)
    aesthetics_md = load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest)

    lora_setting = (
        "Realism LoRA ON (`r34l1sm`)"
        if render_profile.get("use_realism_lora")
        else "Realism LoRA OFF (4-step Turbo; omit `r34l1sm`)"
    )
    dialogue_setting = (
        "Dialogue OFF (ambient and physical sound only)"
        if dialogue_mode == "non_verbal_only"
        else "Dialogue ON (`<d>[Language] ...</d>` enabled)"
    )
    music_setting = (
        "External Music Bed (`non_diegetic_music: N/A`)"
        if music_mode == "external_bed_only"
        else "Native Music Allowed"
    )

    def _fmt_ref_line(slot: int, r: Mapping[str, Any]) -> str:
        kind = str(r.get("kind") or "person")
        name = str(r.get("drive_name") or r.get("label") or f"ref_{slot}")
        extra_lbl = f" ({r.get('asset_label')})" if kind in ("weapon", "prop", "vehicle") and r.get("asset_label") else ""
        lp = str(r.get("local_path") or "").strip()
        file_part = f" | image_path: {lp}" if lp else ""
        return f"    - <Picture {slot}>: {kind}{extra_lbl} · {name}{file_part}"

    clip_blocks: List[str] = []
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        scenario_text = (
            str(sd.get("text") or "").strip()
            if isinstance(sd, Mapping) and str(sd.get("text") or "").strip()
            else (premise or f"Episode beat {idx} for {cid}")
        )
        cs = clip_camera_styles[idx - 1] if (clip_camera_styles and idx - 1 < len(clip_camera_styles)) else None
        cam_text = (
            str(cs.get("text") or "").strip()
            if isinstance(cs, Mapping) and str(cs.get("text") or "").strip()
            else ""
        )
        target_f = (
            int(clip_frame_targets[idx - 1])
            if (clip_frame_targets and idx - 1 < len(clip_frame_targets))
            else (FAST_MONTAGE_NUM_FRAMES[(idx - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES)
        )
        target_dur = clip_duration_for_frames(target_f)

        lines = [f"Clip {idx} ({target_f}f / {target_dur:.2f}s @ {CLIP_FPS}fps, {CLIP_WIDTH}x{CLIP_HEIGHT} 16:9):"]
        lines.append(f"- Scenario: {scenario_text}")
        if cam_text:
            lines.append(f"- Camera Style: {cam_text}")
        if clip_refs_plan and idx - 1 < len(clip_refs_plan) and clip_refs_plan[idx - 1]:
            lines.append("- References:")
            for r_i, ref in enumerate(clip_refs_plan[idx - 1], start=1):
                lines.append(_fmt_ref_line(int(ref.get("picture_slot") or r_i), ref))
        clip_blocks.append("\n".join(lines))

    global_refs_section = ""
    if not clip_refs_plan:
        ref_lines: List[str] = []
        slot_cursor = 1
        for s in subjects:
            ref_lines.append(_fmt_ref_line(slot_cursor, s))
            slot_cursor += 1
        for it in items:
            ref_lines.append(_fmt_ref_line(slot_cursor, it))
            slot_cursor += 1
        for st in sets:
            ref_lines.append(_fmt_ref_line(slot_cursor, st))
            slot_cursor += 1
        global_refs_section = "\nAvailable References:\n" + "\n".join(ref_lines) + "\n"

    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""
    clips_section = "\n\n".join(clip_blocks)

    has_local_images = bool(
        clip_refs_plan
        and any(str(r.get("local_path") or "").strip() for grp in clip_refs_plan for r in grp)
    )
    img_instruction = (
        "For every clip, read any provided `image_path` files directly and put the clean 4-sentence plain-English MiniMax-H3 prompt in `prompt` along with `clip_index` and `num_frames`."
        if has_local_images
        else "No local image files are attached in this call — return JSON immediately without searching the filesystem, putting the clean 4-sentence plain-English MiniMax-H3 prompt in `prompt` along with `clip_index` and `num_frames`."
    )

    return f"""{sys_prefix}Channel: `{cid}` (Profile Version: {bible_version} | Mode: {episode_mode})

Channel Aesthetics (channels/{cid}/aesthetics.md):
{aesthetics_md}

Settings: {lora_setting} | {dialogue_setting} | {music_setting}

{clips_section}
{global_refs_section}
Return ONLY valid JSON matching the schema with `{clip_count}` items in `clips`. {img_instruction}
"""


def _build_reroll_compiler_prompt(
    *,
    channel_manifest: Mapping[str, Any],
    draft: Mapping[str, Any],
    target_clip_index: int,
    instruction: str,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    craft_context_note: Optional[str] = None,
    clip_camera_style: Optional[Mapping[str, Any]] = None,
    include_system_prompt: bool = True,
) -> str:
    style_bible = (
        channel_manifest.get("style_bible")
        if isinstance(channel_manifest.get("style_bible"), Mapping)
        else get_knightcore_style_bible()
    )
    cid = str(channel_manifest.get("channel_id") or draft.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    bible_version = str(style_bible.get("version") or KNIGHTCORE_STYLE_BIBLE_VERSION)
    aesthetics_md = load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest, draft)

    target_prev = None
    for clip in draft.get("clips") or []:
        if int(clip.get("clip_index") or 0) == target_clip_index:
            target_prev = clip
            break

    prev_refs = list((target_prev or {}).get("references") or [])
    ref_lines: List[str] = []
    if prev_refs:
        for r_i, ref in enumerate(prev_refs, start=1):
            slot = int(ref.get("picture_slot") or r_i)
            kind = str(ref.get("kind") or "person")
            name = str(ref.get("drive_name") or ref.get("label") or f"ref_{slot}")
            lp = str(ref.get("local_path") or "").strip()
            file_part = f" | image_path: {lp}" if lp else ""
            ref_lines.append(f"  - <Picture {slot}> / <Subject {slot}>: {kind} · {name}{file_part}")
    else:
        slot_cursor = 1
        for s in subjects:
            lp = str(s.get("local_path") or "").strip()
            ref_lines.append(f"  - <Picture {slot_cursor}> / <Subject {slot_cursor}>: person · {s['drive_name']}{(' | image_path: ' + lp) if lp else ''}")
            slot_cursor += 1
        for it in items:
            lp = str(it.get("local_path") or "").strip()
            ref_lines.append(f"  - <Picture {slot_cursor}> / <Subject {slot_cursor}>: {it['kind']} ({it['asset_label']}) · {it['drive_name']}{(' | image_path: ' + lp) if lp else ''}")
            slot_cursor += 1
        for st in sets:
            lp = str(st.get("local_path") or "").strip()
            ref_lines.append(f"  - <Picture {slot_cursor}> / <Subject {slot_cursor}>: set · {st['drive_name']}{(' | image_path: ' + lp) if lp else ''}")
            slot_cursor += 1

    lora_setting = (
        "Realism LoRA ON (`r34l1sm`)"
        if render_profile.get("use_realism_lora")
        else "Realism LoRA OFF (4-step Turbo; omit `r34l1sm`)"
    )
    dialogue_setting = (
        "Dialogue OFF (ambient and physical sound only)"
        if dialogue_mode == "non_verbal_only"
        else "Dialogue ON (`<d>[Language] ...</d>` enabled)"
    )
    music_setting = (
        "External Music Bed (`non_diegetic_music: N/A`)"
        if music_mode == "external_bed_only"
        else "Native Music Allowed"
    )
    cam_line = (
        f"- Camera Style: {clip_camera_style.get('text', '')}\n"
        if isinstance(clip_camera_style, Mapping) and str(clip_camera_style.get("text") or "").strip()
        else ""
    )
    prev_frames = int((target_prev or {}).get("num_frames") or FAST_MONTAGE_NUM_FRAMES[0])
    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""

    return f"""{sys_prefix}Re-rolling Clip {target_clip_index} of `{cid}` (Profile Version: {bible_version} | Mode: {episode_mode}).

Channel Aesthetics (channels/{cid}/aesthetics.md):
{aesthetics_md}

Settings: {lora_setting} | {dialogue_setting} | {music_setting}

Clip {target_clip_index} ({prev_frames}f / {clip_duration_for_frames(prev_frames):.2f}s @ {CLIP_FPS}fps):
- Scenario / Premise: {draft.get('premise') or '(active channel scenario)'}
{cam_line}- Direction: {instruction or 'Write a fresh 4-sentence plain-English MiniMax-H3 prompt matching the Camera Style and aesthetics.md.'}
- References:
{chr(10).join(ref_lines)}

Previous Clip {target_clip_index}:
{json.dumps(target_prev or {}, ensure_ascii=False)}

Return ONLY valid JSON matching the single-clip re-roll schema with `clip.clip_index = {target_clip_index}`, `clip.num_frames`, and the clean 4-sentence plain-English MiniMax-H3 prompt in `clip.prompt`.
"""


# ---------------------------------------------------------------------------
# Clip Hydration & Contract Validation
# ---------------------------------------------------------------------------
_PROMPT_PIC_SLOT_RE = re.compile(r"<\s*Picture\s+(\d+)\s*>", flags=re.IGNORECASE)
_PROMPT_SUBJ_REF_RE = re.compile(r"<\s*Subject\s+(\d+)\s*>|\bSubject\s+(\d+)\b", flags=re.IGNORECASE)
_PROMPT_SET_REF_RE = re.compile(r"<\s*set[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])set_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_PROMPT_ITEM_REF_RE = re.compile(r"<\s*item[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])item_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_DIALOGUE_TAG_BLOCK_RE = re.compile(r"<\s*d\b[^>]*>(.*?)<\s*/\s*d\s*>", flags=re.IGNORECASE | re.DOTALL)
_DIALOGUE_TAG_ANY_RE = re.compile(r"<\s*/?\s*d\b[^>]*>", flags=re.IGNORECASE)


def _strip_dialogue_tags(text: str) -> str:
    cleaned = _DIALOGUE_TAG_BLOCK_RE.sub("", str(text or ""))
    cleaned = _DIALOGUE_TAG_ANY_RE.sub("", cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _assign_clip_references(
    raw_clip: Mapping[str, Any],
    *,
    clip_index: int,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    clip_seed: Optional[Mapping[str, Any]] = None,
    premise_text: str = "",
) -> List[Dict[str, Any]]:
    """
    Compacts a clip's references strictly to the `1..K` (`1 <= K <= 9`) entities participating
    in that clip in deterministic order: `person` -> `weapon`/`prop`/`vehicle` -> `set` (`0` ghost refs).
    """
    # If explicit structured `references` were already provided (e.g. Verbatim mode), preserve & validate them
    if isinstance(raw_clip.get("references"), list) and raw_clip["references"]:
        refs = list(raw_clip["references"])
        if len(refs) > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Clip {clip_index} has {len(refs)} references, exceeding MiniMax-H3 ceiling of {MAX_REFS_PER_CLIP}.",
            )
        return refs

    prompt_str = "\n".join(
        str(raw_clip.get(k) or "")
        for k in ("summary", "detailed_description", "prompt")
        if raw_clip.get(k)
    )
    episode_refs: List[Tuple[str, Mapping[str, Any]]] = (
        [("person", s) for s in subjects]
        + [(str(it.get("kind") or "prop"), it) for it in items]
        + [("set", st) for st in sets]
    )

    subj_by_label = {str(s["label"]).lower(): s for s in subjects}
    subj_by_angle = {f"<{str(s['label']).lower()}>": s for s in subjects}
    subj_by_name = {str(s["drive_name"]).lower(): s for s in subjects}

    item_by_id = {str(it["item_id"]).lower(): it for it in items}
    item_by_fid = {str(it.get("drive_file_id") or "").lower(): it for it in items if it.get("drive_file_id")}
    item_by_name = {str(it["drive_name"]).lower(): it for it in items}
    item_by_label = {str(it.get("asset_label") or it["label"]).lower(): it for it in items}

    set_by_id = {str(s["set_id"]).lower(): s for s in sets}
    set_by_label = {str(s.get("label") or s["set_id"]).lower(): s for s in sets}
    set_by_name = {str(s["drive_name"]).lower(): s for s in sets}

    def _ep_slot_entity(slot_1based: int) -> Optional[Tuple[str, Mapping[str, Any]]]:
        if 1 <= slot_1based <= len(episode_refs):
            return episode_refs[slot_1based - 1]
        return None

    chosen_subjects: List[Mapping[str, Any]] = []
    for raw_lbl in raw_clip.get("subject_labels") or []:
        key = str(raw_lbl or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = subj_by_label.get(clean_key) or subj_by_angle.get(key) or subj_by_name.get(clean_key)
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject|knight)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                pidx = int(pm.group(1))
                if 1 <= pidx <= len(subjects):
                    match = subjects[pidx - 1]
        if match and match not in chosen_subjects:
            chosen_subjects.append(match)

    chosen_items: List[Mapping[str, Any]] = []
    has_explicit_item_ids = (
        ("item_ids" in raw_clip and raw_clip.get("item_ids") is not None)
        or ("asset_ids" in raw_clip and raw_clip.get("asset_ids") is not None)
    )
    raw_item_refs = list(raw_clip.get("item_ids") or []) + list(raw_clip.get("asset_ids") or [])
    for raw_iid in raw_item_refs:
        key = str(raw_iid or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = (
            item_by_id.get(clean_key)
            or item_by_fid.get(clean_key)
            or item_by_name.get(clean_key)
            or item_by_label.get(clean_key)
        )
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                ent = _ep_slot_entity(int(pm.group(1)))
                if ent and ent[0] in ("weapon", "prop", "vehicle"):
                    match = ent[1]
        if match and match not in chosen_items:
            chosen_items.append(match)

    chosen_sets: List[Mapping[str, Any]] = []
    has_explicit_set_ids = "set_ids" in raw_clip and raw_clip.get("set_ids") is not None
    for raw_sid in raw_clip.get("set_ids") or []:
        key = str(raw_sid or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = set_by_id.get(clean_key) or set_by_label.get(clean_key) or set_by_name.get(clean_key)
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                ent = _ep_slot_entity(int(pm.group(1)))
                if ent and ent[0] == "set":
                    match = ent[1]
        if match and match not in chosen_sets:
            chosen_sets.append(match)

    # Inspect `<Picture N>`, `<Subject k>`, `<item_m>`, `<set_m>` mentions in prompt
    prompt_pic_nums = sorted({int(m.group(1)) for m in _PROMPT_PIC_SLOT_RE.finditer(prompt_str)})
    prompt_subj_nums = sorted({int(m.group(1) or m.group(2)) for m in _PROMPT_SUBJ_REF_RE.finditer(prompt_str)})
    all_slot_nums = sorted(set(prompt_pic_nums) | set(prompt_subj_nums))

    if not chosen_subjects and subjects:
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] == "person" and ent[1] not in chosen_subjects:
                chosen_subjects.append(ent[1])
        if not chosen_subjects:
            # Check seed / premise for explicit Subject 1 / Subject 2 count so we don't pad unmentioned cast
            seed_txt = str((clip_seed.get("text") if isinstance(clip_seed, Mapping) else "") or premise_text or "")
            seed_subj_nums = sorted({int(m.group(1) or m.group(2)) for m in _PROMPT_SUBJ_REF_RE.finditer(seed_txt)})
            for s_num in seed_subj_nums:
                if 1 <= s_num <= len(subjects) and subjects[s_num - 1] not in chosen_subjects:
                    chosen_subjects.append(subjects[s_num - 1])
        if not chosen_subjects:
            chosen_subjects = list(subjects[: min(2, len(subjects))])

    if not chosen_items and items:
        for m in _PROMPT_ITEM_REF_RE.finditer(prompt_str):
            inum = int(m.group(1) or m.group(2))
            match = item_by_id.get(f"item_{inum}") or (items[inum - 1] if 1 <= inum <= len(items) else None)
            if match and match not in chosen_items:
                chosen_items.append(match)
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] in ("weapon", "prop", "vehicle") and ent[1] not in chosen_items:
                chosen_items.append(ent[1])
        if not chosen_items and not has_explicit_item_ids:
            seed_bound = _resolve_seed_bound_items(
                seed=clip_seed,
                premise_text=premise_text or prompt_str,
                available_items=items,
            )
            for b in seed_bound:
                if b not in chosen_items:
                    chosen_items.append(b)

    if not chosen_sets and sets:
        for m in _PROMPT_SET_REF_RE.finditer(prompt_str):
            st_num = int(m.group(1) or m.group(2))
            match = set_by_id.get(f"set_{st_num}") or (sets[st_num - 1] if 1 <= st_num <= len(sets) else None)
            if match and match not in chosen_sets:
                chosen_sets.append(match)
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] == "set" and ent[1] not in chosen_sets:
                chosen_sets.append(ent[1])
        if not chosen_sets and not has_explicit_set_ids:
            chosen_sets = [sets[(clip_index - 1) % len(sets)]]

    # Build compacted contiguous 1..K references: person -> weapon/prop/vehicle -> set (0 ghost refs)
    refs_out: List[Dict[str, Any]] = []
    slot = 1
    for s in chosen_subjects:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": "person",
                "label": s["label"],
                "drive_file_id": s["drive_file_id"],
                "drive_name": s["drive_name"],
                "category": "people",
                "drive_rel_path": s["drive_rel_path"],
            }
        )
        slot += 1
    for it in chosen_items:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": it["kind"],
                "label": it.get("label") or it["asset_label"],
                "asset_label": it["asset_label"],
                "asset_subfolder": it["asset_subfolder"],
                "item_id": it["item_id"],
                "drive_file_id": it["drive_file_id"],
                "drive_name": it["drive_name"],
                "category": "assets",
                "drive_rel_path": it["drive_rel_path"],
            }
        )
        slot += 1
    for st in chosen_sets:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": "set",
                "label": st.get("label") or st["set_id"],
                "set_id": st["set_id"],
                "drive_file_id": st["drive_file_id"],
                "drive_name": st["drive_name"],
                "category": "sets",
                "drive_rel_path": st["drive_rel_path"],
            }
        )
        slot += 1

    if len(refs_out) > MAX_REFS_PER_CLIP:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Clip {clip_index} resolved to {len(refs_out)} references, exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}.",
        )
    return refs_out


def _remap_episode_slots_to_clip_slots(
    text: str,
    *,
    clip_refs: Sequence[Mapping[str, Any]],
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    target_tag: Optional[str] = None,
) -> str:
    """
    Remaps episode-level `<Picture N>` / `<Subject N>` slots (from `subjects + items + sets`)
    to compacted clip-level `1..K` slots in a single pass so zero ghost slots or stale indices remain.
    When `target_tag="Picture"`, rewrites both `<Subject N>` and `<Picture N>` directly to `<Picture {slot}>`.
    """
    if not text or not clip_refs:
        return text

    def _ref_key(r: Mapping[str, Any]) -> Tuple[str, str, str]:
        return (
            str(r.get("kind") or "").lower(),
            str(r.get("drive_file_id") or "").lower(),
            str(r.get("drive_name") or "").lower(),
        )

    episode_slots: Dict[Tuple[str, str, str], int] = {}
    ep_idx = 1
    for s in subjects:
        episode_slots[("person", str(s.get("drive_file_id") or "").lower(), str(s.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1
    for it in items:
        episode_slots[(str(it.get("kind") or "prop").lower(), str(it.get("drive_file_id") or "").lower(), str(it.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1
    for st in sets:
        episode_slots[("set", str(st.get("drive_file_id") or "").lower(), str(st.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1

    ep_to_clip: Dict[int, int] = {}
    for clip_pos, cref in enumerate(clip_refs, start=1):
        cslot = int(cref.get("picture_slot") or clip_pos)
        old_ep = episode_slots.get(_ref_key(cref))
        if old_ep is not None:
            ep_to_clip[old_ep] = cslot

    if not target_tag and (not ep_to_clip or all(k == v for k, v in ep_to_clip.items())):
        return text

    ref_count = len(clip_refs)

    def _sub_tok(m: re.Match[str]) -> str:
        tag = target_tag or m.group(1)
        num = int(m.group(2))
        if num in ep_to_clip:
            return f"<{tag} {ep_to_clip[num]}>"
        if 1 <= num <= ref_count:
            return f"<{tag} {num}>"
        return m.group(0)

    return re.sub(r"<\s*(Subject|Picture)\s+(\d+)\s*>", _sub_tok, text, flags=re.IGNORECASE)


def _enforce_realism_trigger_in_prompt(prompt: str, render_profile: Mapping[str, Any]) -> str:
    text = str(prompt or "").strip()
    if not text:
        return text
    if not render_profile.get("use_realism_lora"):
        cleaned = re.sub(r"\br34l1sm\b[\.,:\s]*", "", text, flags=re.IGNORECASE).strip()
        return cleaned or text
    return text


def _build_clip_ref2va_prompt(
    rc: Mapping[str, Any],
    *,
    refs: Sequence[Mapping[str, Any]],
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    render_profile: Mapping[str, Any],
    dialogue_mode: str,
    music_mode: str,
) -> Tuple[str, str, str, int]:
    """
    Preserves the LLM-written MiniMax-H3 prompt verbatim (stock ComfyUI plain-English
    4-sentence `<Picture 1..K>` format by default, with leading `r34l1sm, ` when Realism LoRA
    is ON; also preserves legacy 6-section `Ref2VA` prompts verbatim when supplied).
    Applies technical-only guards: slot normalization, 0 out-of-range/ghost slots, Turbo
    `r34l1sm` hygiene, and channel `dialogue_mode`.
    """
    raw_prompt = str(rc.get("prompt") or "").strip()
    raw_desc = str(rc.get("detailed_description") or "").strip()
    wf = str((render_profile or {}).get("workflow_mode") or "").strip().lower()
    use_realism = False if wf == "draft_turbo_4step" else bool((render_profile or {}).get("use_realism_lora", True))

    # Optional compatibility path: caller explicitly provided a 6-section Ref2VA prompt -> preserve verbatim
    if raw_prompt and is_ref2va_prompt(raw_prompt):
        sec = parse_ref2va_sections(raw_prompt)
        if not use_realism:
            for k in list(sec.keys()):
                sec[k] = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sec[k], flags=re.IGNORECASE).strip()
        if str(music_mode or "external_bed_only").strip().lower() == "external_bed_only":
            sec["non_diegetic_music"] = "N/A"
        if dialogue_mode == "non_verbal_only":
            for k in ("summary", "detailed_description", "overall_soundscape"):
                sec[k] = _strip_dialogue_tags(sec[k])
            spoken = ""
            words = 0
        else:
            raw_spoken = str(rc.get("spoken_dialogue") or "").strip()
            if not raw_spoken:
                d_matches = [m.strip() for m in _DIALOGUE_TAG_BLOCK_RE.findall(sec["detailed_description"]) if m.strip()]
                raw_spoken = " ".join(d_matches)
            spoken = raw_spoken
            words = count_spoken_words(spoken)
        sec["overall_soundscape"] = strip_canned_soundscape_suffix(sec["overall_soundscape"]) or sec["overall_soundscape"]

        assembled = (
            "subject_definitions:\n" + sec["subject_definitions"]
            + "\n\nsummary:\n" + sec["summary"]
            + "\n\nretention_analysis:\n" + sec["retention_analysis"]
            + "\n\ndetailed_description:\n" + sec["detailed_description"]
            + "\n\noverall_soundscape:\n" + sec["overall_soundscape"]
            + "\n\nnon_diegetic_music:\n" + sec["non_diegetic_music"]
        )
        validated_sec = validate_ref2va_prompt(
            assembled,
            refs,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
        )
        return assembled, validated_sec["overall_soundscape"], spoken, words

    # Default path: clean plain-English ComfyUI stock MiniMax-H3 R2V prompt (zero 6-section bloat)
    plain = raw_prompt or raw_desc
    if not plain:
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Compiler returned an empty prompt for clip.",
            status_code=502,
        )

    plain = _remap_episode_slots_to_clip_slots(
        plain,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        target_tag="Picture",
    )
    plain = normalize_clip_picture_tokens(plain, refs)

    if dialogue_mode == "non_verbal_only":
        plain = _strip_dialogue_tags(plain)
        spoken = ""
        words = 0
    else:
        raw_spoken = str(rc.get("spoken_dialogue") or "").strip()
        if not raw_spoken:
            d_matches = [m.strip() for m in _DIALOGUE_TAG_BLOCK_RE.findall(plain) if m.strip()]
            raw_spoken = " ".join(d_matches)
        spoken = raw_spoken
        words = count_spoken_words(spoken)

    # Strip any stray mid-prompt `r34l1sm` tokens and place cleanly at char 0 iff Realism LoRA is ON
    plain_no_trigger = re.sub(r"\br34l1sm\b[\.,:\s]*", "", plain, flags=re.IGNORECASE).strip()
    plain_no_trigger = re.sub(r"^[,\.;:\s]+", "", plain_no_trigger).strip()
    if use_realism:
        plain = f"r34l1sm, {plain_no_trigger}" if plain_no_trigger else "r34l1sm"
    else:
        plain = plain_no_trigger

    # Guarantee 0 ghost references: every attached <Picture 1..K> appears in the prompt
    missing_slots: List[int] = []
    for idx, ref in enumerate(refs, start=1):
        slot = int(ref.get("picture_slot") or idx)
        if not re.search(rf"<\s*Picture\s+{slot}\s*>", plain, flags=re.IGNORECASE):
            missing_slots.append(slot)
    if missing_slots:
        tags = ", ".join(f"<Picture {s}>" for s in missing_slots)
        plain = f"{plain.rstrip('. ')} featuring {tags}."

    if (
        str(music_mode or "external_bed_only").strip().lower() == "native_music_allowed"
        and str(rc.get("non_diegetic_music") or "").strip()
        and str(rc.get("non_diegetic_music") or "").strip().upper() != "N/A"
    ):
        music_note = str(rc.get("non_diegetic_music") or "").strip()
        if music_note.lower() not in plain.lower():
            plain = f"{plain.rstrip('. ')}. {music_note}"

    validate_picture_tokens(plain, len(refs))
    sfx_out = strip_canned_soundscape_suffix(str(rc.get("sfx_notes") or rc.get("overall_soundscape") or ""))
    return plain, sfx_out, spoken, words


def _validate_and_hydrate_compiled_clips(
    raw_payload: Mapping[str, Any],
    *,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    expected_clip_count: int,
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    episode_id: Optional[str] = None,
    premise: str = "",
    music: Optional[Mapping[str, Any]] = None,
    backend: str = "agy-local",
    latency_ms: float = 0.0,
    level2_enabled: bool = True,
    require_craft_terms: bool = False,
    fast_cuts: bool = False,
    default_num_frames: int = CLIP_NUM_FRAMES,
    dialogue_mode: str = "non_verbal_only",
    music_mode: str = "external_bed_only",
    episode_mode: str = "multi_scenario_montage",
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
) -> Dict[str, Any]:
    """
    Validates raw compiler JSON output, compacts per-clip `1..K` references (`0` ghost refs),
    formats every clip into canonical 6-section `Ref2VA` prose (zero word/shot caps, zero
    `CRAFT_LOOKUP_UNAVAILABLE` failure on empty `craft_lookup_terms`), and runs
    `validate_episode_manifest(..., strict_profile=True)`.
    """
    if not isinstance(raw_payload, Mapping):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Compiled episode payload must be a JSON object.", status_code=502)

    raw_clips = raw_payload.get("clips")
    if not isinstance(raw_clips, list):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Compiled episode payload missing 'clips' array.", status_code=502)
    if len(raw_clips) != int(expected_clip_count):
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            f"Compiler returned {len(raw_clips)} clips but {expected_clip_count} were requested.",
            status_code=502,
            details={"expected_clip_count": expected_clip_count, "actual_clip_count": len(raw_clips)},
        )

    top_terms: List[str] = []
    for t in raw_payload.get("craft_lookup_terms") or []:
        ts = str(t or "").strip()
        if ts and ts not in top_terms:
            top_terms.append(ts)

    hydrated_clips: List[Dict[str, Any]] = []
    used_items_by_key: Dict[str, Dict[str, Any]] = {}
    for idx, rc in enumerate(raw_clips, start=1):
        if not isinstance(rc, Mapping):
            raise FilmsError("AGY_MALFORMED_OUTPUT", f"Compiled clip #{idx} is not a JSON object.", status_code=502)
        if not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Compiler returned an empty prompt for clip {idx}.",
                status_code=502,
            )

        clip_terms: List[str] = []
        for t in rc.get("craft_lookup_terms") or []:
            ts = str(t or "").strip()
            if ts and ts not in clip_terms:
                clip_terms.append(ts)
            if ts and ts not in top_terms:
                top_terms.append(ts)

        c_seed = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        c_premise = str(c_seed.get("text") or "") if isinstance(c_seed, Mapping) else premise

        planned_refs = (
            [
                {k: v for k, v in dict(r).items() if k != "local_path"}
                for r in clip_refs_plan[idx - 1]
            ]
            if (clip_refs_plan and idx - 1 < len(clip_refs_plan) and clip_refs_plan[idx - 1])
            else None
        )
        has_explicit_override = bool(
            rc.get("subject_labels") or rc.get("item_ids") or rc.get("asset_ids") or rc.get("set_ids") or rc.get("references")
        )
        # When `clip_refs_plan` pre-assigned exact `<Picture 1..K>` slots for the LLM, preserve them
        # unless a legacy mock caller explicitly supplied override arrays without a pre-planned match.
        if planned_refs and not has_explicit_override:
            refs = planned_refs
        else:
            refs = _assign_clip_references(
                rc,
                clip_index=idx,
                subjects=subjects,
                sets=sets,
                items=items,
                clip_seed=c_seed,
                premise_text=c_premise,
            )
        if not refs:
            raise FilmsValidationError(
                "MISSING_ASSET",
                f"Clip {idx} has no assigned <Picture 1..K> reference image. Select at least one reference from people/ or assets/.",
                status_code=400,
            )

        for r in refs:
            if r.get("kind") in ("weapon", "prop", "vehicle"):
                ukey = str(r.get("drive_file_id") or r.get("drive_name") or r.get("item_id"))
                used_items_by_key[ukey] = dict(r)

        prompt_text, soundscape_out, spoken, words = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
        )

        raw_seed = rc.get("seed")
        try:
            seed_val = int(raw_seed) if raw_seed is not None and int(raw_seed) > 0 else secrets.randbelow(2**31 - 1) + 1
        except (TypeError, ValueError):
            seed_val = secrets.randbelow(2**31 - 1) + 1

        fallback_frames = (
            (56 if (idx % 2 == 1) else 73)
            if fast_cuts
            else snap_clip_num_frames(default_num_frames, default=CLIP_NUM_FRAMES)
        )
        raw_c_frames = rc.get("num_frames")
        if raw_c_frames is not None and not isinstance(raw_c_frames, bool):
            c_frames = snap_clip_num_frames(raw_c_frames, default=fallback_frames)
        else:
            c_frames = fallback_frames
        c_dur = clip_duration_for_frames(c_frames)

        c_cam_style = (
            clip_camera_styles[idx - 1]
            if (clip_camera_styles and idx - 1 < len(clip_camera_styles) and isinstance(clip_camera_styles[idx - 1], Mapping))
            else None
        )
        clip_entry: Dict[str, Any] = {
            "clip_index": idx,
            "beat_role": str(rc.get("beat_role") or f"clip_{idx}").strip(),
            "shot_scale": str(rc.get("shot_scale") or "").strip(),
            "camera_motion": str(rc.get("camera_motion") or "").strip(),
            "sfx_notes": soundscape_out,
            "craft_lookup_terms": clip_terms,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "seed": seed_val,
            "prompt": prompt_text,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
        }
        if c_cam_style:
            clip_entry["camera_style_id"] = str(c_cam_style.get("id") or "")
            clip_entry["camera_style_label"] = str(c_cam_style.get("label") or "")
        hydrated_clips.append(clip_entry)

    manifest_items = list(used_items_by_key.values()) if used_items_by_key else []
    manifest: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": episode_id or generate_episode_id(channel_id),
        "channel_id": channel_id,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "created_at": _utc_now_iso(),
        "premise": premise or str(raw_payload.get("premise_summary") or "").strip(),
        "clip_count": int(expected_clip_count),
        "video_spec": {
            "width": CLIP_WIDTH,
            "height": CLIP_HEIGHT,
            "fps": CLIP_FPS,
            "num_frames": CLIP_NUM_FRAMES,
            "clip_duration_sec": CLIP_DURATION_SEC,
            "export_profile": "mp4_hq",
            "video_crf": 14.0,
        },
        "render_profile": dict(render_profile),
        "assets": {
            "subjects": list(subjects),
            "items": manifest_items,
            "sets": list(sets),
            "music": dict(music) if isinstance(music, Mapping) else None,
        },
        "clips": hydrated_clips,
        "compiler_telemetry": {
            "level2_enabled": bool(level2_enabled),
            "backend": backend,
            "craft_lookup_terms": top_terms,
            "latency_ms": round(float(latency_ms), 2),
            "reroll_history": [],
        },
    }
    return validate_episode_manifest(manifest, strict_profile=True)


# ---------------------------------------------------------------------------
# Level 2 OFF Verbatim Pass-Through (< 200 ms, 0 agy / 0 craft-lookup / 0 LLM)
# ---------------------------------------------------------------------------
def compile_verbatim_episode(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Zero-LLM / zero-agy / zero-MCP verbatim clip builder (< 200 ms).
    Wraps operator-authored clip prompts into canonical 6-section `Ref2VA` format
    binding compacted `person`, `weapon`/`prop`/`vehicle`, and `set` references.
    """
    t0 = time.perf_counter()
    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)

    raw_rp = request.get("render_profile")
    if isinstance(raw_rp, Mapping):
        render_profile = resolve_render_profile(
            profile_id=raw_rp.get("profile_id") or raw_rp.get("render_profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            strict=True,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        render_profile = resolve_render_profile(raw_rp.strip(), strict=True)
    else:
        render_profile = get_sticky_render_profile(cid, env=env)

    raw_clips = request.get("clips")
    if isinstance(raw_clips, list) and len(raw_clips) > 0:
        clip_count = int(request.get("clip_count") or len(raw_clips))
        if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
            )
        if len(raw_clips) != clip_count:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Expected {clip_count} verbatim clips; received {len(raw_clips)}.",
            )
        prepared_clips = list(raw_clips)
    else:
        clip_count = int(request.get("clip_count") or DEFAULT_EPISODE_CLIPS)
        if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
            )
        bound_items = _resolve_seed_bound_items(seed=None, premise_text=premise, available_items=items)
        subj_slots = [f"<Subject {i}>" for i in range(1, min(len(subjects), 2) + 1)]
        subjs_tag = " and ".join(subj_slots) if subj_slots else "<Subject 1>"
        item_offset = len(subj_slots)
        item_suffix = (
            " with " + " and ".join(f"<Subject {item_offset + idx}>" for idx in range(1, len(bound_items) + 1))
            if bound_items
            else ""
        )
        set_slot_idx = item_offset + len(bound_items) + 1
        set_suffix = f" inside <Subject {set_slot_idx}>" if sets else ""
        prepared_clips = []
        for idx in range(1, clip_count + 1):
            role = f"Clip {idx}"
            base_desc = (
                f"[Shot 1] Verbatim Clip {idx}: {subjs_tag}{item_suffix}{set_suffix}, "
                f"{premise or 'candid handheld physical scene in a modern everyday setting'}."
            )
            prepared_clips.append(
                {
                    "clip_index": idx,
                    "beat_role": role,
                    "detailed_description": base_desc,
                    "overall_soundscape": "Natural ambient room tone and physical impact sounds matching the visible action.",
                    "spoken_dialogue": "",
                    "subject_labels": [s["label"] for s in subjects[: min(len(subjects), 2)]],
                    "item_ids": [it["item_id"] for it in bound_items],
                    "set_ids": [sets[(idx - 1) % len(sets)]["set_id"]] if sets else [],
                    "craft_lookup_terms": [],
                }
            )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    req_default_frames = (
        snap_clip_num_frames(request.get("num_frames"), default=CLIP_NUM_FRAMES)
        if request.get("num_frames") is not None
        else CLIP_NUM_FRAMES
    )
    return _validate_and_hydrate_compiled_clips(
        {"clips": prepared_clips, "craft_lookup_terms": []},
        subjects=subjects,
        sets=sets,
        items=items,
        render_profile=render_profile,
        expected_clip_count=clip_count,
        channel_id=cid,
        episode_id=request.get("episode_id"),
        premise=premise,
        music=music,
        backend="verbatim",
        latency_ms=elapsed_ms,
        level2_enabled=False,
        require_craft_terms=False,
        default_num_frames=req_default_frames,
        dialogue_mode=dialogue_mode,
        music_mode=music_mode,
        episode_mode=episode_mode,
    )


# ---------------------------------------------------------------------------
# Optional Warm-Only `qwen3.8-27b` Compiler Execution (Spec 880 Lease Safe)
# ---------------------------------------------------------------------------
def _query_craft_lookup_for_qwen(
    question: str,
    *,
    env: Optional[Mapping[str, str]] = None,
    mcp_call_fn: Optional[Callable[[Dict[str, Any], str, Dict[str, Any]], Dict[str, Any]]] = None,
) -> Tuple[str, List[str]]:
    eff_env = dict(env) if env is not None else dict(os.environ)
    if str(eff_env.get("PLATODOOM_CRAFT_LOOKUP_DISABLED") or "").strip().lower() in ("1", "true", "yes"):
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            "`craft-lookup` MCP is disabled. Switch Level 2 OFF (Verbatim) or enable `craft-lookup`.",
            status_code=503,
        )
    srv_cfg = _resolve_craft_lookup_mcp_cfg(env=eff_env)
    if mcp_call_fn is not None:
        res = mcp_call_fn(
            srv_cfg or {"name": "craft-lookup", "transport": "stdio"},
            "tools/call",
            {"name": "craft_lookup", "arguments": {"question": question, "top_k": 5}},
        )
    else:
        if not srv_cfg:
            raise FilmsError(
                "CRAFT_LOOKUP_UNAVAILABLE",
                "`craft-lookup` MCP config not found locally. Switch Level 2 OFF (Verbatim) or configure `craft-lookup`.",
                status_code=503,
            )
        res = _execute_stdio_jsonrpc_pure_stdlib(
            srv_cfg,
            "tools/call",
            {"name": "craft_lookup", "arguments": {"question": question, "top_k": 5}},
            timeout_sec=8.0,
        )
    if not isinstance(res, dict) or not res.get("ok"):
        raise FilmsError(
            "CRAFT_LOOKUP_UNAVAILABLE",
            f"`craft-lookup` MCP query failed ({(res or {}).get('error')}). Switch Level 2 OFF (Verbatim) to bypass MCP.",
            status_code=503,
        )

    result_obj = res.get("result") or {}
    content_blocks = result_obj.get("content") if isinstance(result_obj, dict) else []
    text_parts: List[str] = []
    if isinstance(content_blocks, list):
        for blk in content_blocks:
            if isinstance(blk, dict) and blk.get("text"):
                text_parts.append(str(blk["text"]))
    raw_chunk = "\n".join(text_parts).strip() or json.dumps(result_obj, ensure_ascii=False)
    # Extract ontology term tokens from returned chunk
    found_terms = re.findall(r"[A-Za-z][A-Za-z0-9_/-]{2,}:[A-Za-z0-9 _|-]{2,40}", raw_chunk)
    dedup_terms: List[str] = []
    for t in found_terms:
        clean = t.strip().rstrip(".,;:")
        if clean and clean not in dedup_terms:
            dedup_terms.append(clean)
        if len(dedup_terms) >= 8:
            break
    if not dedup_terms:
        dedup_terms = ["craft-lookup:handheld", "craft-lookup:direct-flash"]
    return raw_chunk[:4000], dedup_terms


def _compile_via_warm_qwen(
    *,
    prompt: str,
    craft_question: str,
    env: Optional[Mapping[str, str]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_call_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)

    warm = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65) if qwen_client_fn is None else {
        "endpoint_url": "http://127.0.0.1:8000/v1",
        "bearer_token": "EMPTY",
        "model_alias": "qwen3.8-27b",
        "gpu_tier": "A100",
    }
    if warm is None:
        raise FilmsError(
            "WARM_QWEN_UNAVAILABLE",
            "No warm Colab `qwen3.8-27b` GPU endpoint is currently online. "
            "Use the default local `agy-local` compiler (zero Colab GPU) or start a warm Colab serving session first.",
            status_code=503,
            details={"suggested_backend": "agy-local"},
        )

    # Lazy import Spec 880 lease helpers to prevent circular import with platodoom.films
    from platodoom.films import acquire_films_llm_lease, release_films_llm_lease

    lease_slug = f"films-compile-{os.getpid()}-{secrets.token_hex(3)}"
    endpoint_url = str(warm["endpoint_url"])
    acquire_films_llm_lease(
        endpoint_url,
        model_alias=str(warm.get("model_alias") or "qwen3.8-27b"),
        gpu_tier=warm.get("gpu_tier"),
        role="borrower",
        session_slug=lease_slug,
        env=eff_env,
    )
    try:
        if craft_question:
            craft_text, craft_terms = _query_craft_lookup_for_qwen(
                craft_question, env=eff_env, mcp_call_fn=mcp_call_fn
            )
            concise_terms_block = ", ".join(craft_terms) if craft_terms else craft_text[:600]
            enriched_prompt = f"{prompt}\n\nCRAFT-LOOKUP ONTOLOGY TERMS:\n{concise_terms_block}\n"
        else:
            craft_terms = []
            enriched_prompt = prompt
        messages = [
            {
                "role": "system",
                "content": MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
            },
            {"role": "user", "content": enriched_prompt},
        ]
        if qwen_client_fn is not None:
            raw_resp = qwen_client_fn(messages=messages, warm_endpoint=warm, craft_terms=craft_terms)
            if isinstance(raw_resp, dict):
                payload = raw_resp
            else:
                payload = _extract_json_object_from_text(str(raw_resp))
        else:
            from curation.api_client import ColabClient

            client = ColabClient(
                base_url=endpoint_url,
                api_key=str(warm.get("bearer_token") or "EMPTY"),
                timeout=40,
                max_retries=1,
            )
            resp = client.chat_completion(
                messages=messages,
                role_or_model=str(warm.get("model_alias") or "qwen3.8-27b"),
                temperature=0.2,
                max_tokens=3072,
                enable_thinking=False,
            )
            content = ""
            if isinstance(resp, dict):
                choices = resp.get("choices") or []
                content = str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""
            else:
                choices = getattr(resp, "choices", None) or []
                if choices:
                    msg = getattr(choices[0], "message", None)
                    content = str(getattr(msg, "content", "") or "")
            payload = _extract_json_object_from_text(content)

        if not payload.get("craft_lookup_terms"):
            payload["craft_lookup_terms"] = craft_terms
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return payload, elapsed_ms
    finally:
        release_films_llm_lease(endpoint_url, session_slug=lease_slug, env=eff_env)


# ---------------------------------------------------------------------------
# Public Compilation & Single-Clip Re-Roll Entrypoints
# ---------------------------------------------------------------------------
def compile_episode_prompts(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a `3..8` clip episode draft for any valid channel:
      - `level2_enabled=False`: Verbatim pass-through (`< 200 ms`, `0` agy/MCP/LLM calls).
      - `backend="agy-local"` (default): Preflights `agy` + live `craft-lookup` MCP, invokes headless `agy`
        with `REF2VA_PROMPT_REFINER_SYSTEM_PROMPT` (NO 1,800-char Python `craft-lookup` dump).
      - `backend="qwen3.8-27b"` (optional): Warm-only Colab GPU path with Spec 880 lease protection.
    """
    level2_enabled = bool(request.get("level2_enabled", True))
    if not level2_enabled:
        return compile_verbatim_episode(request, channel_manifest=channel_manifest, env=env)

    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    backend = str(request.get("backend") or "agy-local").strip().lower()
    if backend not in COMPILER_BACKENDS:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler backend '{backend}'. Choose one of: {', '.join(COMPILER_BACKENDS)}.",
        )

    try:
        clip_count = int(request.get("clip_count") or DEFAULT_EPISODE_CLIPS)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}.",
        ) from exc
    if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
        )

    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    raw_rp = request.get("render_profile")
    if isinstance(raw_rp, Mapping):
        render_profile = resolve_render_profile(
            profile_id=raw_rp.get("profile_id") or raw_rp.get("render_profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            strict=True,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        render_profile = resolve_render_profile(raw_rp.strip(), strict=True)
    else:
        render_profile = get_sticky_render_profile(cid, env=env)

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    eff_manifest["dialogue_mode"] = dialogue_mode
    eff_manifest["music_mode"] = music_mode
    eff_manifest["episode_mode"] = episode_mode

    raw_clip_seeds = request.get("clip_seeds")
    explicit_multi = request.get("multi_scenario")
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        multi_scenario = True
    elif explicit_multi is not None:
        multi_scenario = bool(explicit_multi)
    elif episode_mode == "continuous_narrative":
        multi_scenario = False
    else:
        multi_scenario = not bool(premise)

    fast_cuts = bool(request.get("fast_cuts", False)) or multi_scenario
    clip_seeds: Optional[List[Dict[str, Any]]] = None
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        clip_seeds = [
            dict(s) if isinstance(s, Mapping) else {"id": f"seed_{i + 1}", "text": str(s)}
            for i, s in enumerate(raw_clip_seeds)
        ]
    elif multi_scenario:
        sb = eff_manifest.get("seed_bank")
        if isinstance(sb, list) and len(sb) > 0:
            clip_seeds = draw_distinct_seeds(sb, clip_count)
        elif explicit_multi is True:
            clip_seeds = draw_distinct_seeds(sb or [], clip_count)
    elif not premise:
        sb = eff_manifest.get("seed_bank")
        if isinstance(sb, list) and len(sb) > 0:
            drawn = draw_random_seed(sb)
            premise = str(drawn["seed"]["text"]).strip()

    if clip_seeds:
        full_joined = " | ".join(
            f"[{i + 1}] {s.get('id', f'seed_{i + 1}')}: {str(s.get('text', '')).strip()}"
            for i, s in enumerate(clip_seeds)
        )
        if not premise or explicit_multi is True:
            premise = full_joined

    raw_cam_bank = eff_manifest.get("camera_styles")
    if not isinstance(raw_cam_bank, list) and cid == KNIGHTCORE_CHANNEL_ID:
        raw_cam_bank = get_default_knightcore_camera_styles()
    clip_camera_styles = draw_distinct_camera_styles(raw_cam_bank or [], clip_count)

    clip_refs_plan = _preassign_clip_references(
        clip_count=clip_count,
        clip_seeds=clip_seeds,
        premise=premise,
        subjects=subjects,
        items=items,
        sets=sets,
    )
    clip_frame_targets = [
        FAST_MONTAGE_NUM_FRAMES[(i - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES
        for i in range(1, clip_count + 1)
    ]

    prompt_text = _build_episode_compiler_prompt(
        channel_manifest=eff_manifest,
        clip_count=clip_count,
        premise=premise,
        subjects=subjects,
        sets=sets,
        items=items,
        render_profile=render_profile,
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
        clip_frame_targets=clip_frame_targets,
        fast_cuts=fast_cuts,
        include_system_prompt=(backend == "agy-local"),
    )

    ref_dirs: List[str] = []
    for grp in clip_refs_plan:
        for r in grp:
            lp = str(r.get("local_path") or "").strip()
            if lp and os.path.isfile(lp):
                parent_d = os.path.dirname(os.path.abspath(lp))
                if parent_d not in ref_dirs:
                    ref_dirs.append(parent_d)

    if backend == "agy-local":
        if agy_runner_fn is not None:
            t0 = time.perf_counter()
            raw_out = agy_runner_fn(
                prompt=prompt_text,
                schema=EPISODE_COMPILE_JSON_SCHEMA,
                timeout_sec=FULL_COMPILE_TIMEOUT_SEC,
                mode="compile",
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raw_payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
        else:
            agy_bin = _resolve_agy_binary(env)
            if not agy_bin:
                raise FilmsError(
                    "AGY_UNAVAILABLE",
                    "Headless `agy` binary is not installed or not found on PATH.",
                    status_code=503,
                )
            raw_payload, elapsed_ms = _invoke_headless_agy(
                prompt_text,
                schema=EPISODE_COMPILE_JSON_SCHEMA,
                timeout_sec=FULL_COMPILE_TIMEOUT_SEC,
                env=env,
                agy_bin=agy_bin,
                add_dirs=ref_dirs,
            )
    else:
        raw_payload, elapsed_ms = _compile_via_warm_qwen(
            prompt=prompt_text,
            craft_question="",
            env=env,
            qwen_client_fn=qwen_client_fn,
            mcp_call_fn=mcp_probe_fn,
        )

    return _validate_and_hydrate_compiled_clips(
        raw_payload,
        subjects=[{k: v for k, v in s.items() if k != "local_path"} for s in subjects],
        sets=[{k: v for k, v in s.items() if k != "local_path"} for s in sets],
        items=[{k: v for k, v in it.items() if k != "local_path"} for it in items],
        render_profile=render_profile,
        expected_clip_count=clip_count,
        channel_id=cid,
        episode_id=request.get("episode_id"),
        premise=premise,
        music=music,
        backend=backend,
        latency_ms=elapsed_ms,
        level2_enabled=True,
        require_craft_terms=False,
        fast_cuts=fast_cuts,
        dialogue_mode=dialogue_mode,
        music_mode=music_mode,
        episode_mode=episode_mode,
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
    )


def reroll_single_clip(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Re-rolls ONLY `clip_index` (`1..N`) inside an existing draft episode manifest,
    preserving all other clips (`1..k-1`, `k+1..N`) byte-for-byte intact and recording
    the re-roll in `compiler_telemetry.reroll_history`.
    """
    raw_draft = request.get("draft") or request.get("episode")
    if not isinstance(raw_draft, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "Re-roll requires an existing 'draft' episode manifest.")

    validated_draft = validate_episode_manifest(raw_draft, strict_profile=True)
    clip_count = int(validated_draft["clip_count"])
    try:
        target_idx = int(request.get("clip_index") or request.get("target_clip_index") or 0)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError("CLIP_LIMIT_EXCEEDED", "clip_index must be an integer within 1..N.") from exc
    if target_idx < 1 or target_idx > clip_count:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"target clip_index ({target_idx}) is out of range 1..{clip_count}.",
        )

    cid = validated_draft["channel_id"]
    render_profile = validated_draft["render_profile"]
    subjects = _normalize_subject_inputs((validated_draft.get("assets") or {}).get("subjects") or [])
    items = _normalize_item_inputs(
        request.get("items") or (validated_draft.get("assets") or {}).get("items") or []
    )
    sets = _normalize_set_inputs((validated_draft.get("assets") or {}).get("sets") or [], cid)
    instruction = str(request.get("instruction") or "").strip()
    level2_enabled = bool(request.get("level2_enabled", (validated_draft.get("compiler_telemetry") or {}).get("level2_enabled", True)))
    backend = str(request.get("backend") or (validated_draft.get("compiler_telemetry") or {}).get("backend") or "agy-local").strip().lower()
    if backend == "verbatim":
        level2_enabled = False

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, validated_draft)

    updated_draft = copy.deepcopy(validated_draft)
    existing_clip = updated_draft["clips"][target_idx - 1]
    t0 = time.perf_counter()

    if not level2_enabled:
        new_seed = secrets.randbelow(2**31 - 1) + 1
        if new_seed == existing_clip["seed"]:
            new_seed = (new_seed % (2**31 - 2)) + 1
        raw_new_prompt = str(request.get("prompt") or existing_clip["prompt"]).strip()
        raw_req_frames = request.get("num_frames")
        c_frames = (
            snap_clip_num_frames(raw_req_frames, default=int(existing_clip.get("num_frames") or CLIP_NUM_FRAMES))
            if raw_req_frames is not None and not isinstance(raw_req_frames, bool)
            else snap_clip_num_frames(existing_clip.get("num_frames"), default=CLIP_NUM_FRAMES)
        )
        new_clip = copy.deepcopy(existing_clip)
        hydrated_prompt, soundscape_out, new_spoken, words = _build_clip_ref2va_prompt(
            {
                "prompt": raw_new_prompt,
                "sfx_notes": request.get("sfx_notes") or existing_clip.get("sfx_notes") or "",
                "spoken_dialogue": request.get("spoken_dialogue") or existing_clip.get("spoken_dialogue") or "",
            },
            refs=new_clip["references"],
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
        )
        new_clip["prompt"] = hydrated_prompt
        new_clip["sfx_notes"] = soundscape_out
        new_clip["spoken_dialogue"] = new_spoken
        new_clip["spoken_word_count"] = words
        new_clip["num_frames"] = c_frames
        new_clip["duration_sec"] = clip_duration_for_frames(c_frames)
        new_clip["seed"] = new_seed
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        used_backend = "verbatim"
        new_terms: List[str] = []
    else:
        if backend not in COMPILER_BACKENDS:
            backend = "agy-local"
        eff_manifest["dialogue_mode"] = dialogue_mode
        eff_manifest["music_mode"] = music_mode
        eff_manifest["episode_mode"] = episode_mode
        raw_cam_bank = eff_manifest.get("camera_styles")
        if not isinstance(raw_cam_bank, list) and cid == KNIGHTCORE_CHANNEL_ID:
            raw_cam_bank = get_default_knightcore_camera_styles()
        prev_cam_id = str(existing_clip.get("camera_style_id") or "").strip()
        drawn_reroll_cams = draw_distinct_camera_styles(
            raw_cam_bank or [],
            1,
            avoid_style_ids=[prev_cam_id] if prev_cam_id else (),
        )
        reroll_cam_style = drawn_reroll_cams[0] if drawn_reroll_cams else None
        reroll_prompt = _build_reroll_compiler_prompt(
            channel_manifest=eff_manifest,
            draft=validated_draft,
            target_clip_index=target_idx,
            instruction=instruction,
            subjects=subjects,
            sets=sets,
            items=items,
            render_profile=render_profile,
            clip_camera_style=reroll_cam_style,
            include_system_prompt=(backend == "agy-local"),
        )
        if backend == "agy-local":
            if agy_runner_fn is not None:
                raw_out = agy_runner_fn(
                    prompt=reroll_prompt,
                    schema=CLIP_REROLL_JSON_SCHEMA,
                    timeout_sec=CLIP_REROLL_TIMEOUT_SEC,
                    mode="reroll",
                    clip_index=target_idx,
                )
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                raw_payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
            else:
                agy_bin = _resolve_agy_binary(env)
                if not agy_bin:
                    raise FilmsError(
                        "AGY_UNAVAILABLE",
                        "Headless `agy` binary is not installed or not found on PATH.",
                        status_code=503,
                    )
                reroll_ref_dirs = [
                    os.path.dirname(os.path.abspath(str(r.get("local_path"))))
                    for r in (list(existing_clip.get("references") or []) + list(subjects) + list(items) + list(sets))
                    if str(r.get("local_path") or "").strip() and os.path.isfile(str(r.get("local_path")))
                ]
                raw_payload, elapsed_ms = _invoke_headless_agy(
                    reroll_prompt,
                    schema=CLIP_REROLL_JSON_SCHEMA,
                    timeout_sec=CLIP_REROLL_TIMEOUT_SEC,
                    env=env,
                    agy_bin=agy_bin,
                    add_dirs=reroll_ref_dirs,
                )
        else:
            draft_premise = str(validated_draft.get("premise") or "").strip()
            reroll_craft_q = " ".join(
                part
                for part in (
                    "cinematography camera motion lighting acoustics",
                    draft_premise,
                    instruction,
                )
                if part
            ).strip()
            raw_payload, elapsed_ms = _compile_via_warm_qwen(
                prompt=reroll_prompt,
                craft_question=reroll_craft_q,
                env=env,
                qwen_client_fn=qwen_client_fn,
                mcp_call_fn=mcp_probe_fn,
            )

        rc = raw_payload.get("clip") if isinstance(raw_payload.get("clip"), Mapping) else raw_payload
        if not isinstance(rc, Mapping) or not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Single-clip re-roll for clip {target_idx} returned an empty or malformed clip object.",
                status_code=502,
            )
        new_terms = [
            str(t).strip()
            for t in (list(raw_payload.get("craft_lookup_terms") or []) + list(rc.get("craft_lookup_terms") or []))
            if str(t).strip()
        ]
        new_terms = list(dict.fromkeys(new_terms))

        refs = (
            _assign_clip_references(
                rc,
                clip_index=target_idx,
                subjects=subjects,
                sets=sets,
                items=items,
                premise_text=str(validated_draft.get("premise") or ""),
            )
            if (rc.get("subject_labels") or rc.get("item_ids") or rc.get("asset_ids") or rc.get("set_ids") or rc.get("references"))
            else copy.deepcopy(existing_clip["references"])
        )
        hydrated_prompt, soundscape_out, spoken, words = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
        )

        new_seed = secrets.randbelow(2**31 - 1) + 1
        if new_seed == existing_clip["seed"]:
            new_seed = (new_seed % (2**31 - 2)) + 1

        existing_frames = snap_clip_num_frames(existing_clip.get("num_frames"), default=CLIP_NUM_FRAMES)
        raw_reroll_frames = rc.get("num_frames") if rc.get("num_frames") is not None else request.get("num_frames")
        c_frames = (
            snap_clip_num_frames(raw_reroll_frames, default=existing_frames)
            if raw_reroll_frames is not None and not isinstance(raw_reroll_frames, bool)
            else existing_frames
        )
        c_dur = clip_duration_for_frames(c_frames)

        new_clip = {
            "clip_index": target_idx,
            "beat_role": str(rc.get("beat_role") or existing_clip["beat_role"]).strip(),
            "shot_scale": str(rc.get("shot_scale") or existing_clip.get("shot_scale") or "").strip(),
            "camera_motion": str(rc.get("camera_motion") or existing_clip.get("camera_motion") or "").strip(),
            "sfx_notes": soundscape_out,
            "craft_lookup_terms": new_terms,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "seed": new_seed,
            "prompt": hydrated_prompt,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
        }
        used_backend = backend

    # Replace ONLY clips[target_idx - 1], preserving every other clip verbatim!
    updated_draft["clips"][target_idx - 1] = new_clip
    tel = updated_draft.setdefault("compiler_telemetry", {})
    existing_terms = list(tel.get("craft_lookup_terms") or [])
    for t in new_terms:
        if t not in existing_terms:
            existing_terms.append(t)
    tel["craft_lookup_terms"] = existing_terms
    reroll_hist = list(tel.get("reroll_history") or [])
    reroll_hist.append(
        {
            "clip_index": target_idx,
            "backend": used_backend,
            "latency_ms": elapsed_ms,
            "craft_lookup_terms": new_terms,
            "previous_seed": existing_clip["seed"],
            "new_seed": new_clip["seed"],
            "timestamp": _utc_now_iso(),
        }
    )
    tel["reroll_history"] = reroll_hist

    final_draft = validate_episode_manifest(updated_draft, strict_profile=True)
    return {
        "ok": True,
        "clip_index": target_idx,
        "clip": final_draft["clips"][target_idx - 1],
        "draft": final_draft,
        "latency_ms": elapsed_ms,
        "backend": used_backend,
    }
