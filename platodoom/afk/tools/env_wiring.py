"""Agent child process environment sanitizer, PATH wiring, and discovery prompt hint."""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence

AFK_TOOLS_HINT_MARKER = "platodoom afk tools --help"

AFK_TOOLS_PROMPT_HINT = (
    'Capability CLI: Run `platodoom afk tools --help`, `platodoom afk tools search "<need>"`, '
    "or `platodoom afk tools call <mcp> <tool> '<json>'` (add `--json`) to discover local "
    "skills/CLIs/MCPs and invoke or enable MCP tools on demand."
)

_STRIP_SECRET_KEY_PATTERNS = (
    re.compile(r"^TELEGRAM_BOT_", re.IGNORECASE),
    re.compile(r"(?:^|_)WEBHOOK_SECRET$", re.IGNORECASE),
    re.compile(r"^CLOUDFLARED_", re.IGNORECASE),
    re.compile(r"^TUNNEL_CRED_", re.IGNORECASE),
)

_STRIP_EXACT_SECRET_KEYS = frozenset(
    {
        "TELEGRAM_BOT_TOKEN",
        "AFK_WEBHOOK_SECRET",
        "GITHUB_WEBHOOK_SECRET",
        "PLATODOOM_SERVING_TOKEN",
        "SANDCASTLE_VLLM_API_KEY",
        "COLAB_SERVING_TOKEN",
        "SANDCASTLE_SERVING_BEARER_TOKEN",
    }
)


def resolve_canonical_factory_bin(env: Optional[Mapping[str, str]] = None) -> List[str]:
    """Resolves active `platodoom` CLI binary directory + current Python executable directory."""
    eff_env = env if env is not None else os.environ
    dirs: List[str] = []
    seen = set()

    def _add(p: Optional[Path]) -> None:
        if p is None:
            return
        try:
            s = str(p.expanduser().resolve())
        except OSError:
            s = str(p)
        if s and s not in seen:
            seen.add(s)
            dirs.append(s)

    plato_bin = shutil.which("platodoom", path=eff_env.get("PATH"))
    if plato_bin:
        _add(Path(plato_bin).parent)

    repo_bin = Path(__file__).resolve().parents[3] / "bin"
    if repo_bin.is_dir():
        _add(repo_bin)

    if sys.executable:
        _add(Path(sys.executable).parent)

    return dirs


def build_agent_child_env(
    *,
    base_env: Optional[Mapping[str, str]] = None,
    worktree_root: Optional[Path | str] = None,
    run_dir: Optional[Path | str] = None,
    turn_id: Optional[str] = None,
    turn_state_path: Optional[Path | str] = None,
    owner_pid: Optional[int] = None,
    prepend_paths: Sequence[str] = (),
) -> Dict[str, str]:
    """Builds a secret-sanitized child env with deduplicated `PATH` and `AFK_*` turn context."""
    source = dict(base_env) if base_env is not None else dict(os.environ)
    out: Dict[str, str] = {}

    for key, val in source.items():
        up = str(key).upper()
        if up in _STRIP_EXACT_SECRET_KEYS:
            continue
        if any(pat.search(key) for pat in _STRIP_SECRET_KEY_PATTERNS):
            continue
        out[str(key)] = str(val)

    factory_bins = resolve_canonical_factory_bin(source)
    existing_path = str(source.get("PATH") or "").split(os.pathsep) if source.get("PATH") else []
    ordered = [*(str(p) for p in (prepend_paths or ())), *factory_bins, *existing_path]

    seen_p = set()
    deduped: List[str] = []
    for item in ordered:
        cleaned = item.strip()
        if cleaned and cleaned not in seen_p:
            seen_p.add(cleaned)
            deduped.append(cleaned)
    out["PATH"] = os.pathsep.join(deduped)

    if worktree_root is not None and str(worktree_root).strip():
        out["AFK_WORKTREE_ROOT"] = str(Path(worktree_root).expanduser().resolve())
    if run_dir is not None and str(run_dir).strip():
        resolved_run = Path(run_dir).expanduser().resolve()
        out["AFK_RUN_DIR"] = str(resolved_run)
        if not turn_state_path and not out.get("AFK_TURN_STATE_PATH"):
            out["AFK_TURN_STATE_PATH"] = str(resolved_run / "tools-turn-state.json")
    if isinstance(turn_id, str) and turn_id.strip():
        out["AFK_TURN_ID"] = turn_id.strip()
    if turn_state_path is not None and str(turn_state_path).strip():
        out["AFK_TURN_STATE_PATH"] = str(Path(turn_state_path).expanduser().resolve())
    if isinstance(owner_pid, int) and not isinstance(owner_pid, bool) and owner_pid > 0:
        out["AFK_TURN_OWNER_PID"] = str(owner_pid)

    return out


def append_tool_discovery_hint(prompt: str) -> str:
    """Idempotently appends the <=60-token progressive-disclosure hint to agent prompts."""
    if not isinstance(prompt, str) or not prompt:
        return f"{AFK_TOOLS_PROMPT_HINT}\n"
    if AFK_TOOLS_HINT_MARKER in prompt:
        return prompt
    return f"{prompt.rstrip()}\n\n{AFK_TOOLS_PROMPT_HINT}\n"
