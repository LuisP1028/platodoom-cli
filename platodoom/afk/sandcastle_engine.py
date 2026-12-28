"""Native Python 18-role Sandcastle Inner-Loop Engine (Stages 1-4) with zero idle-timeout kills.

Architectural invariants:
- `IDLE_TIMEOUT_SECONDS = math.inf` (zero idle-timeout aborts, zero `t=0s` aborts, zero 32-bit overflows).
- Strictly enforces the 18-role allowlist & banned roles (`planning-coordinator`, `implementation-coordinator`,
  `verification-coordinator`, `branch-merger`, unit `*-tester`), `max_agents` cap, and global `max_pipeline_iterations`.
- Dispatches parallel stage workers concurrently via `ThreadPoolExecutor` (`peakConcurrent >= 2`, zero 1-at-a-time GPU lock),
  each inside an isolated git worktree coordinated by `BlackboardServer`.
- Never modifies `main`, never commits `.platodoom/` or `.sandcastle/` artifacts, and tears down all
  worktrees, PGIDs, and MCP turn sessions unconditionally in `finally`.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.afk.blackboard import (
    BlackboardServer,
    HarnessBootstrapError,
    bootstrap_shims,
    verify_harness_shims_ready,
)
from platodoom.afk.config_schema import (
    SchemaValidationError,
    validate_orchestrator_run_config,
)
from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.afk.git_stacking import commit_has_project_changes
from platodoom.afk.gui_runtime import cleanup_turn_runtime_processes, with_browser_mutex
from platodoom.afk.llm_runner import resolve_live_colab_capabilities, run_agentic_stage_turn
from platodoom.afk.paths import (
    AFK_DEFAULT_MAX_PIPELINE_ITERATIONS,
    AFK_MAX_AGENTS_LIMIT,
    AFK_STAGE_ROLES,
    VALID_AGY_MODELS,
    AfkPaths,
    resolve_afk_paths,
)
from platodoom.afk.provider_status import resolve_effective_provider_config
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.tools.env_wiring import append_tool_discovery_hint, build_agent_child_env
from platodoom.afk.tools.mcp_session import teardown_turn_sessions
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic
from platodoom.rsi.git_gh import exec_cmd

IDLE_TIMEOUT_SECONDS: float = math.inf
_VISION_ROLES: Set[str] = {"visual-tester", "visual-implementer"}
_READ_ONLY_ROLES: Set[str] = {
    "codebase-mapper",
    "api-schema-mapper",
    "function-mapper",
    "architecture-planner",
    "storage-planner",
    "stack-planner",
    "optimization-planner",
    "visual-planner",
}
_STATUS_PASS_RE = re.compile(r"^\s*(?:\*{0,2})STATUS(?:\*{0,2})\s*:\s*PASS\b", re.IGNORECASE | re.MULTILINE)
_STATUS_FAIL_RE = re.compile(r"^\s*(?:\*{0,2})STATUS(?:\*{0,2})\s*:\s*FAIL\b", re.IGNORECASE | re.MULTILINE)


class EngineConfigError(RuntimeError):
    """Raised on invalid Sandcastle run configuration."""


class AfkInvariantError(RuntimeError):
    """Raised when an AFK inner-loop invariant (banned role, cap, worktree isolation) is breached."""


def validate_run_config(
    raw_config: Mapping[str, Any],
    *,
    prompts_dir: Optional[Path | str] = None,
    repo_dir: Optional[Path | str] = None,
    host_mcp_servers: Optional[Sequence[str] | Set[str]] = None,
    allowed_models: Optional[Sequence[str] | Set[str]] = None,
    provider_mode: str = "platodoom-colab",
    afk_mode: bool = True,
    max_pipeline_iterations_cap: int = AFK_DEFAULT_MAX_PIPELINE_ITERATIONS,
    max_agents_cap: int = AFK_MAX_AGENTS_LIMIT,
    repo_interface_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Validates an Orchestrator JSON RunConfig strictly against AFK role, model, and cap invariants."""
    del provider_mode
    eff_prompts = Path(prompts_dir) if prompts_dir is not None else resolve_afk_paths().role_prompts_dir
    try:
        validated = validate_orchestrator_run_config(
            dict(raw_config),
            afk_mode=afk_mode,
            prompts_dir=eff_prompts,
            allowed_models=allowed_models,
            allowed_mcp_servers=host_mcp_servers,
            repo_interface_type=repo_interface_type,
            max_pipeline_iterations_cap=max_pipeline_iterations_cap,
            max_agents_cap=max_agents_cap,
        )
    except SchemaValidationError as exc:
        if any("FORBIDDEN" in e or "disallowed" in e for e in exc.errors):
            raise AfkInvariantError(str(exc)) from exc
        raise EngineConfigError(str(exc)) from exc

    if repo_dir is not None:
        seed_p = Path(validated["seed_path"])
        if not seed_p.is_absolute():
            seed_p = Path(repo_dir) / seed_p
        if not seed_p.is_file():
            raise EngineConfigError(f"seed_path does not exist or is unreadable: {seed_p}")

    return validated


def adapt_run_config_for_live_vision(
    validated_config: Mapping[str, Any],
    *,
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    max_agents_cap: int = AFK_MAX_AGENTS_LIMIT,
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Adapts a validated `OrchestratorRunConfig` for live text-only Colab endpoints (FS-044 §5.1 #2).

    - Pure `"agy"` short-circuits in `0 ms` with zero mutations.
    - Live vision-capable Colab (`effective_vision_capable == True`) returns unchanged.
    - Live text-only Colab (`effective_vision_capable == False`) strips `visual-implementer` and
      `visual-tester`, substituting `architecture-implementer` (when Stage 3 becomes empty) and
      `e2e-validator` (when Stage 4 lacks `e2e-validator`), strictly honoring `max_agents_cap` and
      preserving disjoint ownership notes with `0` AGY/external fallbacks.
    """
    eff = resolve_effective_provider_config(settings, repo)
    if eff["provider_mode"] == "agy":
        return dict(validated_config), {
            "live_vision_capable": True,
            "effective_vision_capable": True,
            "adapted_vision_roles": [],
            "substituted_roles": {},
            "vision_source": "pure_agy",
        }

    cap = resolve_live_colab_capabilities(
        settings=settings,
        repo=repo,
        active_session=active_session,
        env=env,
    )
    if bool(cap.get("effective_vision_capable")):
        return dict(validated_config), {
            "live_vision_capable": cap.get("live_vision_capable"),
            "effective_vision_capable": True,
            "adapted_vision_roles": [],
            "substituted_roles": {},
            "vision_source": str(cap.get("source") or "live"),
        }

    enabled: List[str] = list(validated_config.get("enabled_agents") or ())
    stage_models: Dict[str, str] = dict(validated_config.get("stage_models") or {})
    stage_mcps: Dict[str, List[str]] = {
        str(k): list(v or ())
        for k, v in (validated_config.get("stage_mcp_allowlist") or {}).items()
    }
    notes: Dict[str, str] = {
        str(k): str(v)
        for k, v in (validated_config.get("disjoint_file_ownership_notes") or {}).items()
    }

    colab_m = eff["platodoom_model"]
    default_stage_model = f"platodoom:{colab_m}" if colab_m != "active" else "active"
    removed_roles: List[str] = []
    substituted: Dict[str, str] = {}
    stage3_roles = set(AFK_STAGE_ROLES[3])

    def _colab_stage_model(prev_model: Optional[str]) -> str:
        cand = str(prev_model or "").strip()
        if cand and cand not in VALID_AGY_MODELS:
            return cand
        return default_stage_model

    def _merge_note(target_role: str, extra_note: str) -> None:
        clean = str(extra_note or "").strip()
        if not clean:
            return
        existing = str(notes.get(target_role) or "").strip()
        if existing:
            if clean not in existing:
                notes[target_role] = f"{existing} | {clean}"
        else:
            notes[target_role] = clean

    if "visual-implementer" in enabled:
        vi_model = stage_models.pop("visual-implementer", None)
        stage_mcps.pop("visual-implementer", None)
        vi_note = notes.pop("visual-implementer", "")
        enabled = [r for r in enabled if r != "visual-implementer"]
        removed_roles.append("visual-implementer")

        has_stage3 = any(r in stage3_roles for r in enabled)
        if not has_stage3 and len(enabled) < max(1, int(max_agents_cap)):
            enabled.append("architecture-implementer")
            stage_models["architecture-implementer"] = _colab_stage_model(vi_model)
            stage_mcps["architecture-implementer"] = []
            _merge_note("architecture-implementer", vi_note)
            substituted["visual-implementer"] = "architecture-implementer"
        elif "architecture-implementer" in enabled:
            _merge_note("architecture-implementer", vi_note)

    if "visual-tester" in enabled:
        vt_model = stage_models.pop("visual-tester", None)
        vt_mcps = list(stage_mcps.pop("visual-tester", []) or ())
        vt_note = notes.pop("visual-tester", "")
        enabled = [r for r in enabled if r != "visual-tester"]
        removed_roles.append("visual-tester")

        if "e2e-validator" not in enabled and len(enabled) < max(1, int(max_agents_cap)):
            enabled.append("e2e-validator")
            stage_models["e2e-validator"] = _colab_stage_model(vt_model)
            stage_mcps["e2e-validator"] = vt_mcps[:2]
            _merge_note("e2e-validator", vt_note)
            substituted["visual-tester"] = "e2e-validator"
        elif "e2e-validator" in enabled:
            _merge_note("e2e-validator", vt_note)

    adapted = dict(validated_config)
    adapted["enabled_agents"] = enabled
    adapted["stage_models"] = stage_models
    adapted["stage_mcp_allowlist"] = stage_mcps
    adapted["disjoint_file_ownership_notes"] = notes

    if removed_roles and logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[sandcastle] Live Colab endpoint is text-only (source={cap.get('source')}); "
            f"adapted vision roles removed={removed_roles}, substituted={substituted}"
        )

    return adapted, {
        "live_vision_capable": cap.get("live_vision_capable"),
        "effective_vision_capable": False,
        "adapted_vision_roles": removed_roles,
        "substituted_roles": substituted,
        "vision_source": str(cap.get("source") or "live"),
    }


def _sanitize_branch_dir(branch: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(branch)).strip("-")[:90] or "wt"


def ensure_worktree(branch: str, repo_dir: Path | str, base_ref: str) -> Path:
    """Creates an isolated git worktree for `branch` under `<repo_dir>/.sandcastle/worktrees/<branch>`."""
    root = Path(repo_dir).expanduser().resolve()
    wt_dir = root / ".sandcastle" / "worktrees" / _sanitize_branch_dir(branch)
    if wt_dir.exists():
        exec_cmd(["git", "worktree", "remove", "--force", str(wt_dir)], cwd=str(root), timeout_sec=15.0)
        shutil.rmtree(wt_dir, ignore_errors=True)
    ensure_dir_cached(wt_dir.parent)
    exec_cmd(["git", "branch", "-D", branch], cwd=str(root), timeout_sec=8.0)

    res = exec_cmd(["git", "worktree", "add", "-b", branch, str(wt_dir), base_ref], cwd=str(root), timeout_sec=25.0)
    if res.get("code") != 0:
        raise AfkInvariantError(
            f"Failed creating stage worktree '{branch}' from '{base_ref}': {res.get('stderr') or res.get('stdout')}"
        )
    for k, v in (("user.name", "PlatoDoom AFK Factory"), ("user.email", "afk-factory@local.invalid")):
        chk = exec_cmd(["git", "config", "--get", k], cwd=str(wt_dir), timeout_sec=5.0)
        if chk.get("code") != 0 or not str(chk.get("stdout") or "").strip():
            exec_cmd(["git", "config", k, v], cwd=str(wt_dir), timeout_sec=5.0)
    return wt_dir


def teardown_worktree(branch: str, wt_dir: Path | str, repo_dir: Path | str, *, delete_branch: bool = True) -> None:
    root = Path(repo_dir).expanduser().resolve()
    wt = Path(wt_dir).expanduser().resolve()
    exec_cmd(["git", "worktree", "remove", "--force", str(wt)], cwd=str(root), timeout_sec=15.0)
    if wt.exists():
        shutil.rmtree(wt, ignore_errors=True)
    if delete_branch and branch.startswith("agent/"):
        exec_cmd(["git", "branch", "-D", branch], cwd=str(root), timeout_sec=8.0)


def _clean_transient_dirs_in_worktree(wt_dir: Path) -> None:
    for bad_dir in (".agents", ".playwright-mcp", ".sandcastle", ".platodoom"):
        p = wt_dir / bad_dir
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)


def commit_leftovers(wt_dir: Path | str, role: str, run_id: str) -> bool:
    """Cleans transient directories and commits any remaining legitimate agent changes in `wt_dir`."""
    wt = Path(wt_dir).expanduser().resolve()
    _clean_transient_dirs_in_worktree(wt)
    st = exec_cmd(["git", "status", "--porcelain"], cwd=str(wt), timeout_sec=10.0)
    if not str(st.get("stdout") or "").strip():
        return False
    exec_cmd(["git", "add", "-A"], cwd=str(wt), timeout_sec=15.0)
    # Never commit transient/secret metadata
    for bad in (".agents", ".playwright-mcp", ".sandcastle", ".platodoom"):
        exec_cmd(["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", bad], cwd=str(wt), timeout_sec=8.0)
    st2 = exec_cmd(["git", "diff", "--cached", "--name-only"], cwd=str(wt), timeout_sec=10.0)
    if not str(st2.get("stdout") or "").strip():
        return False
    cm = exec_cmd(
        ["git", "commit", "-m", f"sandcastle({run_id}): {role} outputs"],
        cwd=str(wt),
        timeout_sec=20.0,
    )
    return cm.get("code") == 0


def merge_into(target_wt: Path | str, source_branch: str, *, role: str) -> Dict[str, Any]:
    """Merges `source_branch` into `target_wt` cleanly with retry and deterministic conflict reporting."""
    wt = Path(target_wt).expanduser().resolve()
    res = exec_cmd(
        ["git", "merge", "--no-ff", "--no-edit", "-m", f"Merge branch '{source_branch}' ({role})", source_branch],
        cwd=str(wt),
        timeout_sec=25.0,
    )
    if res.get("code") == 0:
        return {"ok": True, "conflicts": []}

    # Attempt clean resolution if conflict is strictly in wayfinder/handoff artifacts, else report
    diff_u = exec_cmd(["git", "diff", "--name-only", "--diff-filter=U"], cwd=str(wt), timeout_sec=8.0)
    conflicts = [ln.strip() for ln in str(diff_u.get("stdout") or "").splitlines() if ln.strip()]
    if conflicts and all(c.startswith(("wayfinder/", "handoff/")) for c in conflicts):
        for c in conflicts:
            exec_cmd(["git", "checkout", "--theirs", "--", c], cwd=str(wt), timeout_sec=8.0)
            exec_cmd(["git", "add", "--", c], cwd=str(wt), timeout_sec=8.0)
        cm = exec_cmd(["git", "commit", "--no-edit"], cwd=str(wt), timeout_sec=15.0)
        if cm.get("code") == 0:
            return {"ok": True, "conflicts": []}

    exec_cmd(["git", "merge", "--abort"], cwd=str(wt), timeout_sec=10.0)
    return {"ok": False, "conflicts": conflicts, "stderr": str(res.get("stderr") or res.get("stdout") or "")[:600]}


def assert_stage_manifest(worktree_dir: Path | str, manifest_rel_path: str) -> List[str]:
    """Reads `handoff/<run_id>/<role>.txt` if present and returns listed output paths."""
    mf = Path(worktree_dir).expanduser().resolve() / manifest_rel_path
    if not mf.is_file():
        return []
    return [ln.strip() for ln in mf.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]


def sync_relative_files_between_worktrees(
    src_wt: Path | str,
    dst_wt: Path | str,
    rel_paths: Sequence[str],
) -> None:
    src_root = Path(src_wt).expanduser().resolve()
    dst_root = Path(dst_wt).expanduser().resolve()
    for rel in rel_paths:
        s = src_root / rel
        if s.is_file():
            d = dst_root / rel
            ensure_dir_cached(d.parent)
            try:
                shutil.copy2(s, d)
            except OSError:
                pass


def ensure_synthesized_stage_bridge(
    stage_num: int,
    run_id: str,
    seed_path: Path | str,
    plan_wt: Path | str,
    ownership_notes: Optional[Mapping[str, str]] = None,
) -> None:
    """Synthesizes downstream stage bridge files whenever optional discovery/planner roles are omitted."""
    wt = Path(plan_wt).expanduser().resolve()
    wf_dir = wt / "wayfinder" / run_id
    ensure_dir_cached(wf_dir)

    if stage_num == 1:
        refined = wf_dir / "refined-specification.md"
        if not refined.is_file():
            src_seed = Path(seed_path)
            if not src_seed.is_absolute():
                src_seed = wt / src_seed
            seed_body = src_seed.read_text(encoding="utf-8", errors="replace") if src_seed.is_file() else ""
            write_atomic(
                refined,
                f"# Synthesized Refined Specification ({run_id})\n\n{seed_body}\n",
                mode=0o644,
            )
    elif stage_num == 2:
        bp = wf_dir / "implementation-blueprint.md"
        if not bp.is_file():
            notes_lines = [
                f"- **{k}**: {v}" for k, v in (ownership_notes or {}).items()
            ]
            body = "\n".join(
                [
                    f"# Implementation Blueprint ({run_id})",
                    "",
                    "## Disjoint File Ownership",
                    *(notes_lines or ["- Follow refined specification cleanly."]),
                    "",
                ]
            )
            write_atomic(bp, body, mode=0o644)
    commit_leftovers(wt, f"stage{stage_num}-bridge", run_id)


def parse_validation_verdict(report_path: Path | str) -> Dict[str, Any]:
    """Fail-closed validation parser: returns `passed=True` ONLY when explicit `STATUS: PASS` is present."""
    rp = Path(report_path)
    if not rp.is_file():
        return {"passed": False, "status": "MISSING", "summary": f"Missing validation report at {rp}"}
    text = rp.read_text(encoding="utf-8", errors="replace")
    if _STATUS_FAIL_RE.search(text):
        return {"passed": False, "status": "FAIL", "summary": text[:1000]}
    if _STATUS_PASS_RE.search(text):
        return {"passed": True, "status": "PASS", "summary": text[:1000]}
    return {
        "passed": False,
        "status": "FAIL",
        "summary": f"Validation report lacked explicit 'STATUS: PASS': {text[:500]}",
    }


def _render_role_prompt(
    role: str,
    *,
    prompts_dir: Path,
    branch: str,
    run_id: str,
    seed_path: str,
    ownership_note: str = "",
) -> str:
    pfile = prompts_dir / f"{role}.md"
    if not pfile.is_file():
        raise EngineConfigError(f"Bundled Sandcastle role prompt missing: {pfile}")
    body = pfile.read_text(encoding="utf-8")
    rendered = (
        body.replace("{{BRANCH}}", branch)
        .replace("{{RUN_ID}}", run_id)
        .replace("{{SEED_PATH}}", seed_path)
    )
    if ownership_note:
        rendered += f"\n\n## Disjoint File Ownership Assignment\n{ownership_note}\n"
    return append_tool_discovery_hint(rendered)


def _resolve_checkpoint_turn_id(
    repo_dir: Path,
    explicit_turn_id: Optional[str] = None,
) -> Optional[str]:
    """Resolves the enclosing AFK turn ID from an explicit override or `afk-turn/<turn_id>` branch name."""
    if isinstance(explicit_turn_id, str) and explicit_turn_id.strip():
        return explicit_turn_id.strip()
    res = exec_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(repo_dir), timeout_sec=8.0)
    if res.get("code") == 0:
        branch = str(res.get("stdout") or "").strip()
        if branch.startswith("afk-turn/"):
            extracted = branch[len("afk-turn/") :].strip()
            if extracted:
                return extracted
    return None


def _pin_inner_stage_checkpoint(
    *,
    repo_dir: Path,
    plan_wt: Path,
    turn_id: Optional[str],
    base_sha: str,
    round_run_id: str,
    iter_idx: int,
    stage_num: int,
    iter_run_id: str,
) -> Optional[str]:
    """Pins a GC-safe inner-loop checkpoint ref after Stage 3/4 merges into `plan_wt`."""
    if not turn_id or stage_num not in (3, 4):
        return None
    commit_leftovers(plan_wt, f"stage{stage_num}-checkpoint", iter_run_id)
    plan_sha = git_resolve_ref_sha(plan_wt, "HEAD")
    if not plan_sha:
        return None
    if not commit_has_project_changes(
        repo_dir,
        base_sha or None,
        plan_sha,
        turn_id=turn_id,
        turn_run_ids=(round_run_id, iter_run_id),
    ):
        return None
    ref_name = f"refs/afk-checkpoints/{turn_id}/inner-{round_run_id}-i{iter_idx}-s{stage_num}"
    upd = exec_cmd(["git", "update-ref", ref_name, plan_sha], cwd=str(repo_dir), timeout_sec=10.0)
    return plan_sha if upd.get("code") == 0 else None


def _execute_stage_roles(
    *,
    stage_num: int,
    stage_name: str,
    roles: Sequence[str],
    run_config: Mapping[str, Any],
    plan_wt: Path,
    plan_branch: str,
    repo_dir: Path,
    run_id: str,
    run_dir: Path,
    prompts_dir: Path,
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    max_concurrent: int,
    active_session: Any,
    cancel_event: Optional[threading.Event],
    task_runner: Optional[Callable[..., Dict[str, Any]]],
    env: Optional[Mapping[str, str]],
    logger: Any,
    live_vision_capable: bool = True,
) -> Dict[str, Any]:
    if not roles:
        return {
            "log_paths": [],
            "blackboard_paths": [],
            "conversation_ids": [],
            "mcp_violations": [],
            "platodoom_session_dirs": [],
            "provider_attribution": [],
            "merge_conflicts": [],
        }

    bb_dir = run_dir / "blackboards"
    logs_dir = run_dir / "sandcastle-logs"
    ensure_dir_cached(bb_dir)
    ensure_dir_cached(logs_dir)

    # Materialize & postcondition-verify shims BEFORE starting BlackboardServer or creating role worktrees
    # so any HarnessBootstrapError leaks 0 server threads, 0 sockets, and 0 orphan worktrees.
    shims = bootstrap_shims(repo_dir)
    shim_bin = str(shims["shim_bin_dir"])

    board = BlackboardServer(
        run_id=run_id,
        participants=roles,
        log_dir=bb_dir,
        stage_name=stage_name,
    )

    eff_workers = max(1, min(int(max_concurrent), len(roles)))
    if stage_num == 4 and run_config.get("verification_profile") == "gui":
        eff_workers = min(2, eff_workers)

    stage_models = run_config.get("stage_models") or {}
    stage_mcps = run_config.get("stage_mcp_allowlist") or {}
    ownership_notes = run_config.get("disjoint_file_ownership_notes") or {}
    seed_path = str(run_config["seed_path"])

    role_branches: List[tuple[str, str, Path]] = []
    results_lock = threading.Lock()
    log_paths: List[str] = []
    conv_ids: List[str] = []
    mcp_viols: List[str] = []
    session_dirs: List[str] = []
    attribution: List[Dict[str, Any]] = []
    merge_conflicts: List[str] = []
    bb_url = ""

    def _run_one(item: tuple[str, str, Path]) -> Dict[str, Any]:
        role, bname, wt = item
        throw_if_operational_interruption(cancel_event)
        prompt = _render_role_prompt(
            role,
            prompts_dir=prompts_dir,
            branch=bname,
            run_id=run_id,
            seed_path=seed_path,
            ownership_note=str(ownership_notes.get(role) or ""),
        )
        base_child_env = build_agent_child_env(
            base_env=env,
            worktree_root=wt,
            run_dir=run_dir,
            turn_id=run_id,
            prepend_paths=(shim_bin,),
        )
        base_child_env["BLACKBOARD_URL"] = bb_url
        base_child_env["BLACKBOARD_AGENT"] = role

        log_path = logs_dir / f"{run_id}-{role}.log"
        requires_vision = bool(
            role in _VISION_ROLES
            and run_config.get("verification_profile") == "gui"
            and live_vision_capable
        )
        read_only = False  # Stage 1/2 still write wayfinder/ and handoff/ inside their own worktree
        model_target = str(stage_models.get(role) or "active")
        allowed_mcps = list(stage_mcps.get(role) or ())

        def _invoke() -> Dict[str, Any]:
            if callable(task_runner):
                return task_runner(
                    role=role,
                    prompt=prompt,
                    model_target=model_target,
                    worktree_path=wt,
                    log_path=log_path,
                    run_dir=run_dir,
                    allowed_mcp_servers=allowed_mcps,
                    read_only=read_only,
                    requires_vision=requires_vision,
                    settings=settings,
                    repo=repo,
                    extra_env=base_child_env,
                    active_session=active_session,
                    cancel_event=cancel_event,
                    env=env,
                    logger=logger,
                )
            return run_agentic_stage_turn(
                role=role,
                prompt=prompt,
                model_target=model_target,
                worktree_path=wt,
                log_path=log_path,
                run_dir=run_dir,
                allowed_mcp_servers=allowed_mcps,
                read_only=read_only,
                requires_vision=requires_vision,
                settings=settings,
                repo=repo,
                extra_env=base_child_env,
                active_session=active_session,
                cancel_event=cancel_event,
                env=env,
                logger=logger,
            )

        try:
            # Pre-dispatch physical readiness gate immediately before invoking any stage agent.
            try:
                verify_harness_shims_ready(repo_dir)
            except HarnessBootstrapError:
                bootstrap_shims(repo_dir)

            if role == "visual-tester":
                with with_browser_mutex():
                    res = _invoke()
            else:
                res = _invoke()
        finally:
            board.mark_agent_finished(role, "done")

        commit_leftovers(wt, role, run_id)
        with results_lock:
            log_paths.append(str(res.get("log_path") or log_path))
            if res.get("conversation_id"):
                conv_ids.append(str(res["conversation_id"]))
            mcp_viols.extend(res.get("mcp_violations") or ())
            if res.get("session_dir"):
                session_dirs.append(str(res["session_dir"]))
            attribution.append(
                {
                    "stage": stage_name,
                    "role": role,
                    "provider": res.get("provider"),
                    "model_used": res.get("model_used"),
                    "routed_from": res.get("routed_from"),
                }
            )
        return res

    try:
        bb_url = board.start()
        for role in roles:
            bname = f"agent/{role}-{run_id}"
            wt = ensure_worktree(bname, repo_dir, plan_branch)
            role_branches.append((role, bname, wt))

        with ThreadPoolExecutor(max_workers=eff_workers) as pool:
            futs = [pool.submit(_run_one, item) for item in role_branches]
            for f in as_completed(futs):
                f.result()

        # Deterministically merge finished agent branches into `plan_wt`
        for role, bname, wt in role_branches:
            m_res = merge_into(plan_wt, bname, role=role)
            if not m_res["ok"]:
                merge_conflicts.extend(m_res.get("conflicts") or [bname])
                if logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[sandcastle] Merge conflict integrating {bname}: {m_res.get('stderr')}")
    finally:
        board.stop()
        for _role, bname, wt in role_branches:
            teardown_worktree(bname, wt, repo_dir, delete_branch=True)

    return {
        "log_paths": log_paths,
        "blackboard_paths": [str(board.snapshot_path)],
        "events_paths": [str(board.events_path)],
        "conversation_ids": conv_ids,
        "mcp_violations": mcp_viols,
        "platodoom_session_dirs": session_dirs,
        "provider_attribution": attribution,
        "merge_conflicts": merge_conflicts,
    }


def run_configured_pipeline(
    run_config: Mapping[str, Any],
    *,
    repo_dir: Path | str,
    run_id: str,
    base_branch: str = "HEAD",
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    run_dir: Path | str,
    prompts_dir: Optional[Path | str] = None,
    host_mcp_servers: Optional[Sequence[str] | Set[str]] = None,
    allowed_models: Optional[Sequence[str] | Set[str]] = None,
    max_pipeline_iterations_cap: int = AFK_DEFAULT_MAX_PIPELINE_ITERATIONS,
    max_agents_cap: int = AFK_MAX_AGENTS_LIMIT,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Optional[Callable[..., Dict[str, Any]]] = None,
    checkpoint_turn_id: Optional[str] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes the full 4-stage Sandcastle inner-loop pipeline (`Stages 1->2->3->4`, zero idle timeout)."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_prompts = Path(prompts_dir) if prompts_dir is not None else eff_paths.role_prompts_dir
    eff_repo_dir = Path(repo_dir).expanduser().resolve()
    eff_run_dir = Path(run_dir).expanduser().resolve()
    ensure_dir_cached(eff_run_dir)
    eff_turn_id = _resolve_checkpoint_turn_id(eff_repo_dir, checkpoint_turn_id)
    pipeline_base_sha = git_resolve_ref_sha(eff_repo_dir, base_branch) or ""

    validated = validate_run_config(
        run_config,
        prompts_dir=eff_prompts,
        repo_dir=eff_repo_dir,
        host_mcp_servers=host_mcp_servers,
        allowed_models=allowed_models,
        afk_mode=True,
        max_pipeline_iterations_cap=max_pipeline_iterations_cap,
        max_agents_cap=max_agents_cap,
        repo_interface_type=str(repo.get("interface_type") or "") or None,
    )
    validated, vision_ctx = adapt_run_config_for_live_vision(
        validated,
        settings=settings,
        repo=repo,
        max_agents_cap=max_agents_cap,
        active_session=active_session,
        env=env,
        logger=logger,
    )

    sched = settings.get("scheduling") if isinstance(settings.get("scheduling"), Mapping) else {}
    max_concurrent = max(1, int(sched.get("max_concurrent_stage_agents") or 4))
    enabled_set = set(validated["enabled_agents"])

    stage_buckets = {
        1: [r for r in AFK_STAGE_ROLES[1] if r in enabled_set],
        2: [r for r in AFK_STAGE_ROLES[2] if r in enabled_set],
        3: [r for r in AFK_STAGE_ROLES[3] if r in enabled_set],
        4: [r for r in AFK_STAGE_ROLES[4] if r in enabled_set],
    }

    plan_branch = f"agent/plan-{run_id}"
    plan_wt = ensure_worktree(plan_branch, eff_repo_dir, base_branch)

    all_logs: List[str] = []
    all_bbs: List[str] = []
    all_conv_ids: List[str] = []
    all_mcp_viols: List[str] = []
    all_sess_dirs: List[str] = []
    all_attribution: List[Dict[str, Any]] = []
    validation_verdict: Dict[str, Any] = {"passed": False, "status": "MISSING", "summary": ""}
    iterations_run = 0
    max_iters = int(validated["max_pipeline_iterations"])
    plan_merge_res: Dict[str, Any] = {"ok": False, "conflicts": []}
    merged_head_sha: Optional[str] = None

    try:
        for iter_idx in range(1, max_iters + 1):
            throw_if_operational_interruption(cancel_event)
            iterations_run = iter_idx
            iter_run_id = run_id if iter_idx == 1 else f"{run_id}-iter{iter_idx}"

            for stage_num, stage_name in (
                (1, "discovery"),
                (2, "planning"),
                (3, "implementation"),
                (4, "verification"),
            ):
                stage_roles = stage_buckets[stage_num]
                if stage_roles:
                    s_res = _execute_stage_roles(
                        stage_num=stage_num,
                        stage_name=stage_name,
                        roles=stage_roles,
                        run_config=validated,
                        plan_wt=plan_wt,
                        plan_branch=plan_branch,
                        repo_dir=eff_repo_dir,
                        run_id=iter_run_id,
                        run_dir=eff_run_dir,
                        prompts_dir=eff_prompts,
                        settings=settings,
                        repo=repo,
                        max_concurrent=max_concurrent,
                        active_session=active_session,
                        cancel_event=cancel_event,
                        task_runner=task_runner,
                        env=env,
                        logger=logger,
                        live_vision_capable=bool(vision_ctx["effective_vision_capable"]),
                    )
                    all_logs.extend(s_res["log_paths"])
                    all_bbs.extend(s_res["blackboard_paths"])
                    all_conv_ids.extend(s_res["conversation_ids"])
                    all_mcp_viols.extend(s_res["mcp_violations"])
                    all_sess_dirs.extend(s_res["platodoom_session_dirs"])
                    all_attribution.extend(s_res["provider_attribution"])

                    if stage_num in (3, 4):
                        _pin_inner_stage_checkpoint(
                            repo_dir=eff_repo_dir,
                            plan_wt=plan_wt,
                            turn_id=eff_turn_id,
                            base_sha=pipeline_base_sha,
                            round_run_id=run_id,
                            iter_idx=iter_idx,
                            stage_num=stage_num,
                            iter_run_id=iter_run_id,
                        )

                if stage_num in (1, 2):
                    ensure_synthesized_stage_bridge(
                        stage_num,
                        iter_run_id,
                        validated["seed_path"],
                        plan_wt,
                        validated.get("disjoint_file_ownership_notes"),
                    )

            val_report = plan_wt / "wayfinder" / iter_run_id / "validation-report.md"
            validation_verdict = parse_validation_verdict(val_report)
            if validation_verdict["passed"]:
                break

        # Fast-forward / copy plan branch commits back into `eff_repo_dir` (which is the isolated turn worktree!)
        commit_leftovers(plan_wt, "plan-final", run_id)
        plan_merge_res = merge_into(eff_repo_dir, plan_branch, role="plan-branch")
        merged_head_sha = git_resolve_ref_sha(eff_repo_dir, "HEAD")
    finally:
        teardown_worktree(plan_branch, plan_wt, eff_repo_dir, delete_branch=True)
        try:
            teardown_turn_sessions(
                turn_state_path=eff_run_dir / "tools-turn-state.json",
                pids_path=eff_paths.afk_runtime_pids_path,
            )
        except Exception:
            pass
        try:
            cleanup_turn_runtime_processes(run_id, paths=eff_paths)
        except Exception:
            pass

    return {
        "run_id": run_id,
        "plan_branch": plan_branch,
        "plan_merge_ok": bool(plan_merge_res.get("ok")),
        "merged_head_sha": merged_head_sha,
        "validation_passed": bool(validation_verdict["passed"]),
        "validation_status": str(validation_verdict["status"]),
        "validation_summary": str(validation_verdict["summary"]),
        "iterations_run": iterations_run,
        "log_paths": all_logs,
        "blackboard_log_paths": all_bbs,
        "agent_conversation_ids": all_conv_ids,
        "mcp_violations": all_mcp_viols,
        "platodoom_session_dirs": all_sess_dirs,
        "provider_attribution": all_attribution,
        "remediation_spec_path": None,
        "live_vision_capable": vision_ctx["live_vision_capable"],
        "effective_vision_capable": vision_ctx["effective_vision_capable"],
        "adapted_vision_roles": vision_ctx["adapted_vision_roles"],
        "substituted_vision_roles": vision_ctx["substituted_roles"],
    }
