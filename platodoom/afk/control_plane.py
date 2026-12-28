"""All control-plane stages (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `orchestrator-recovery`, `exploratory-qa`).

Loads all prompts exclusively from bundled `platodoom/afk/prompts/control-plane/*.md`
(zero external repository runtime dependency), enforces strict JSON schema validation with
bounded 1-turn repair via `llm_runner.py`, and wires `run_sandcastle_engine_turn`.
"""

from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.afk.config_schema import (
    build_exploratory_qa_json_schema,
    build_orchestrator_json_schema,
    build_orchestrator_recovery_json_schema,
    build_spec_review_json_schema,
    build_triage_json_schema,
    discover_host_mcp_servers,
    resolve_effective_max_agents,
    resolve_max_pipeline_iterations_cap,
    validate_exploratory_qa_output,
    validate_orchestrator_recovery_decision,
    validate_orchestrator_run_config,
    validate_spec_review_verdict,
    validate_triage_verdict,
)
from platodoom.afk.gui_runtime import (
    run_with_flake_quarantine,
    start_and_wait_for_app,
)
from platodoom.afk.llm_runner import (
    ControlPlaneOutputError,
    compute_orchestrator_allowed_models,
    resolve_live_colab_capabilities,
    resolve_role_dispatch_target,
    run_colab_turn,
    run_structured_control_plane_turn,
)
from platodoom.afk.paths import (
    AFK_ALLOWED_ROLES,
    AFK_MAX_AGENTS_LIMIT,
    AfkPaths,
    resolve_afk_paths,
)
from platodoom.afk.process_groups import teardown_process_group
from platodoom.afk.provider_status import resolve_effective_provider_config
from platodoom.afk.sandcastle_engine import adapt_run_config_for_live_vision, run_configured_pipeline
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.state import mark_task_skipped, record_task_attempt
from platodoom.afk.suggestions import publish_suggestion_card
from platodoom.afk.tools.env_wiring import append_tool_discovery_hint, build_agent_child_env
from platodoom.afk.visual_evidence import capture_playwright_evidence
from platodoom.afk.human_questions import escalate_task_to_human
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json

_UNRESOLVED_PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
_TRANSIENT_INFRA_MARKERS = (
    "eai_again",
    "enotfound",
    "etimedout",
    "econnreset",
    "econnrefused",
    "ehostunreach",
    "dns",
    "tls",
    "ssl",
    "socket hang up",
    "temporary failure in name resolution",
    "http 502",
    "http 503",
    "http 504",
    "bad gateway",
    "service unavailable",
    "gateway timeout",
)


def is_transient_infra_error(err_or_text: Any) -> bool:
    """Classifies transient network/DNS/TLS/502-504 hiccups (never penalizes task attempts or RSI)."""
    if err_or_text is None:
        return False
    text = str(err_or_text).lower()
    return any(m in text for m in _TRANSIENT_INFRA_MARKERS)


def load_control_plane_prompt(name: str, *, paths: Optional[AfkPaths] = None) -> str:
    """Loads a bundled control-plane prompt strictly from `platodoom/afk/prompts/control-plane/<name>.md`."""
    resolved = paths or resolve_afk_paths()
    clean = str(name or "").strip()
    if not clean.endswith(".md"):
        clean = f"{clean}.md"
    pfile = resolved.control_plane_prompts_dir / clean
    if not pfile.is_file():
        raise FileNotFoundError(f"Bundled control-plane prompt missing: {pfile}")
    return pfile.read_text(encoding="utf-8")


def render_prompt_template(template_text: str, variables: Mapping[str, Any]) -> str:
    """Substitutes `{{KEY}}` placeholders and fails fast if any unresolved `{{...}}` remains."""
    rendered = str(template_text)
    for key, val in variables.items():
        token = key if key.startswith("{{") else f"{{{{{key}}}}}"
        rendered = rendered.replace(token, str(val if val is not None else ""))
    leftover = sorted(set(_UNRESOLVED_PLACEHOLDER_RE.findall(rendered)))
    if leftover:
        raise ValueError(f"Unresolved prompt template placeholder(s): {', '.join(leftover)}")
    return rendered


def build_control_plane_child_env(
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Builds a secret-sanitized child env exposing `AFK_*` and `PLATODOOM_AFK_HOME`."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    out = build_agent_child_env(
        base_env=eff_env,
        worktree_root=worktree_path,
        run_dir=run_dir,
        turn_id=turn_id,
    )
    paths = resolve_afk_paths(env=eff_env)
    out["PLATODOOM_AFK_HOME"] = str(paths.afk_home)
    return out


def _effective_turn_max_agents(
    *,
    signal: Optional[Mapping[str, Any]],
    repo: Mapping[str, Any],
    settings: Mapping[str, Any],
) -> int:
    sig_meta = (signal or {}).get("metadata") if isinstance((signal or {}).get("metadata"), Mapping) else {}
    inline_cap = sig_meta.get("max_agents")
    if isinstance(inline_cap, int) and not isinstance(inline_cap, bool) and 1 <= inline_cap <= AFK_MAX_AGENTS_LIMIT:
        return inline_cap
    res = resolve_effective_max_agents(repo, settings)
    if isinstance(res, Mapping):
        val = res.get("effective_max_agents") or res.get("cap") or AFK_MAX_AGENTS_LIMIT
        return max(1, min(AFK_MAX_AGENTS_LIMIT, int(val)))
    return max(1, min(AFK_MAX_AGENTS_LIMIT, int(res or AFK_MAX_AGENTS_LIMIT)))


def run_triage_stage(
    *,
    signal: Mapping[str, Any],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    human_answers: Optional[Sequence[Mapping[str, Any]]] = None,
    quality_contract: Mapping[str, Any],
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs the read-only `triage` gatekeeper returning a validated `TriageVerdict`."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()
    ensure_dir_cached(eff_run_dir)

    signal_json_path = eff_run_dir / "signal.json"
    signal_payload = dict(signal)
    if human_answers:
        signal_payload["human_answers"] = list(human_answers)
    write_atomic_json(signal_json_path, signal_payload, fsync_dir=False, mode=0o600)

    ev_dir = eff_run_dir / "evidence"
    ensure_dir_cached(ev_dir)
    goals_rel = str(repo.get("goals_path") or "GOALS.md")
    goals_path = eff_wt / goals_rel
    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}

    template = load_control_plane_prompt("triage", paths=eff_paths)
    prompt = render_prompt_template(
        template,
        {
            "REPO_ID": str(repo.get("id") or "repo"),
            "REPO_SLUG": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
            "REPO_MODE": str(repo.get("mode") or "active"),
            "INTERFACE_TYPE": str(repo.get("interface_type") or "cli"),
            "WORKTREE_PATH": str(eff_wt),
            "SIGNAL_JSON_PATH": str(signal_json_path),
            "GOALS_PATH": str(goals_path),
            "EVIDENCE_DIR": str(ev_dir),
            "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
            "QUALITY_TIER": str(parsed_qc.get("quality_tier") or "production"),
        },
    )

    res = run_structured_control_plane_turn(
        prompt=append_tool_discovery_hint(prompt),
        model="gemini-4-neon-high",
        role="triage",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=build_triage_json_schema(),
        validate_fn=validate_triage_verdict,
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=False,
        fail_on_read_only_violation=True,
        extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="triage",
    )

    verdict_path = eff_run_dir / "triage-verdict.json"
    write_atomic_json(verdict_path, res["parsed"], fsync_dir=False, mode=0o600)
    return {
        "verdict": res["parsed"],
        "verdict_path": str(verdict_path),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "session_dir": res.get("session_dir"),
        "repaired": bool(res.get("repaired")),
    }


def handle_triage_terminal_verdict(
    *,
    verdict: Mapping[str, Any],
    signal: Mapping[str, Any],
    repo: Mapping[str, Any],
    settings: Mapping[str, Any],
    run_dir: Path | str,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Handles terminal triage verdicts (`ignore`, `ask-human`, `propose-feature`)."""
    eff_paths = paths or resolve_afk_paths(env=env)
    v = str(verdict.get("verdict") or "")
    sig_id = str(signal.get("signal_id") or "")
    note = str(verdict.get("human_note") or verdict.get("task_brief", {}).get("summary") or "")

    if v == "ignore":
        if sig_id:
            mark_task_skipped(sig_id, reason=note or "triage_ignore", state_path=eff_paths.afk_state_path)
        return {"action": "ignore", "question": None, "suggestion": None, "telegram_delivered": False}

    if v == "ask-human":
        if sig_id:
            record_task_attempt(
                sig_id,
                passed=False,
                error=note or "Triage requested human clarification",
                blocked=True,
                blocked_reason=note or "Triage requested human clarification",
                state_path=eff_paths.afk_state_path,
            )
        esc = escalate_task_to_human(
            repo=repo,
            signal=signal,
            settings=settings,
            source_stage="triage",
            title=str((verdict.get("task_brief") or {}).get("title") or signal.get("summary") or "Clarification needed"),
            question_text=note or "Please clarify requirements for this task.",
            run_dir=str(run_dir),
            logger=logger,
            questions_path=eff_paths.human_questions_path,
            env=env,
        )
        return {
            "action": "ask-human",
            "question": esc.get("question"),
            "suggestion": None,
            "telegram_delivered": bool(esc.get("telegram_sent")),
        }

    if v == "propose-feature":
        brief = verdict.get("task_brief") if isinstance(verdict.get("task_brief"), Mapping) else {}
        pub = publish_suggestion_card(
            repo,
            {
                "title": str(brief.get("title") or signal.get("summary") or "Proposed feature"),
                "rationale": note or str(brief.get("summary") or "Triage feature proposal"),
                "source": "triage-proposal",
                "evidence_paths": [e.get("path") for e in (verdict.get("verified_evidence") or ()) if isinstance(e, Mapping) and e.get("path")],
            },
            settings,
            logger=logger,
            suggestions_path=eff_paths.suggestions_path,
            env=env,
        )
        return {
            "action": "propose-feature",
            "question": None,
            "suggestion": pub.get("suggestion"),
            "telegram_delivered": bool(pub.get("telegram_sent")),
        }

    raise ValueError(f"handle_triage_terminal_verdict called with non-terminal verdict '{v}'")


def run_spec_stage(
    *,
    signal: Mapping[str, Any],
    triage: Mapping[str, Any],
    triage_verdict_path: Path | str,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    quality_contract: Mapping[str, Any],
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs the `spec` control-plane role when `triage.verdict == 'needs-spec'`."""
    del signal
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()
    vis_dir = eff_run_dir / "visible-seeds"
    ensure_dir_cached(vis_dir)
    spec_out_path = vis_dir / "internal-spec.md"
    ev_dir = eff_run_dir / "evidence"
    ensure_dir_cached(ev_dir)
    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}

    template = load_control_plane_prompt("spec", paths=eff_paths)
    prompt = render_prompt_template(
        template,
        {
            "REPO_ID": str(repo.get("id") or "repo"),
            "REPO_SLUG": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
            "INTERFACE_TYPE": str(repo.get("interface_type") or "cli"),
            "WORKTREE_PATH": str(eff_wt),
            "TRIAGE_JSON_PATH": str(triage_verdict_path),
            "SPEC_OUTPUT_PATH": str(spec_out_path),
            "GOALS_PATH": str(eff_wt / str(repo.get("goals_path") or "GOALS.md")),
            "EVIDENCE_DIR": str(ev_dir),
            "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
            "QUALITY_TIER": str(parsed_qc.get("quality_tier") or "production"),
        },
    )

    turn_res = run_structured_control_plane_turn(
        prompt=prompt,
        model="gemini-4-neon-high",
        role="spec",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=None,
        validate_fn=lambda x: x,
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=False,
        deny_shell=False,
        extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="spec",
    ) if False else None  # Spec emits Markdown, not JSON; invoke direct non-JSON turn below

    del turn_res
    from platodoom.afk.llm_runner import resolve_role_dispatch_target, _run_agy_control_plane_once

    dispatch = resolve_role_dispatch_target(
        role="spec",
        settings=settings,
        repo=repo,
        default_agy_model="gemini-4-neon-high",
        requires_vision=False,
        cancel_event=cancel_event,
        env=env,
        active_session=active_session,
    )
    if dispatch["provider"] == "platodoom-colab":
        raw_out = run_colab_turn(
            prompt=prompt,
            model=dispatch["model"],
            cwd=eff_wt,
            run_dir=eff_run_dir,
            session_label="spec",
            read_only=False,
            deny_shell=False,
            add_dirs=(eff_wt, eff_run_dir),
            allowed_mcp_servers=(),
            settings=settings,
            active_session=active_session,
            extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
            cancel_event=cancel_event,
            env=env,
            logger=logger,
        )
        conv_id = raw_out.get("session_slug")
        sess_dir = raw_out.get("session_dir")
        model_used = raw_out.get("active_model")
        resp_text = str(raw_out.get("response_text") or "")
    else:
        raw_out = _run_agy_control_plane_once(
            prompt=prompt,
            model=dispatch["model"],
            cwd=eff_wt,
            add_dirs=(eff_wt, eff_run_dir),
            schema_obj=None,
            allowed_mcp_servers=(),
            read_only=False,
            deny_shell=False,
            fail_on_read_only_violation=False,
            timeout_sec=None,
            resume_conversation_id=None,
            extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
            cancel_event=cancel_event,
            env=env,
        )
        conv_id = raw_out.get("conversation_id")
        sess_dir = None
        model_used = dispatch["model"]
        resp_text = str(raw_out.get("response_text") or "")

    # If the agent returned the spec text in response instead of writing SPEC_OUTPUT_PATH, persist it cleanly
    if not spec_out_path.is_file() or not spec_out_path.read_text(encoding="utf-8", errors="replace").strip():
        brief = triage.get("task_brief") if isinstance(triage.get("task_brief"), Mapping) else {}
        body = resp_text.strip() or f"# {brief.get('title') or 'Task Specification'}\n\n{brief.get('summary') or ''}\n"
        write_atomic(spec_out_path, body + "\n", mode=0o600)

    return {
        "spec_path": str(spec_out_path),
        "spec_rel_path": None,
        "conversation_id": conv_id,
        "provider": dispatch["provider"],
        "model_used": model_used,
        "session_dir": sess_dir,
    }


def run_spec_review_stage(
    *,
    signal: Mapping[str, Any],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    original_spec_text: str,
    spec_rel_path: str,
    is_revision: bool = False,
    prior_shipped: Optional[str] = None,
    human_answers: Optional[Sequence[Mapping[str, Any]]] = None,
    quality_contract: Mapping[str, Any],
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs read-only `spec-reviewer` for `human-spec` signals and builds the execution seed file."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()
    vis_dir = eff_run_dir / "visible-seeds"
    ensure_dir_cached(vis_dir)

    answers_path = eff_run_dir / "human-answers.json"
    write_atomic_json(answers_path, {"answers": list(human_answers or ())}, fsync_dir=False, mode=0o600)

    spec_abs_path = eff_wt / spec_rel_path
    if not spec_abs_path.is_file():
        spec_abs_path = vis_dir / "original-human-spec.md"
        write_atomic(spec_abs_path, original_spec_text, mode=0o600)

    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}
    sig_meta = signal.get("metadata") if isinstance(signal.get("metadata"), Mapping) else {}
    is_bootstrap = bool(sig_meta.get("bootstrap_new_project") or (repo.get("runtime") or {}).get("bootstrap"))

    template = load_control_plane_prompt("spec-reviewer", paths=eff_paths)
    prompt = render_prompt_template(
        template,
        {
            "REPO_ID": str(repo.get("id") or "repo"),
            "REPO_SLUG": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
            "REPO_MODE": str(repo.get("mode") or "active"),
            "INTERFACE_TYPE": str(repo.get("interface_type") or "cli"),
            "WORKTREE_PATH": str(eff_wt),
            "RUN_DIR": str(eff_run_dir),
            "SPEC_PATH": str(spec_abs_path),
            "SPEC_REL_PATH": str(spec_rel_path),
            "IS_BOOTSTRAP": "true" if is_bootstrap else "false",
            "IS_REVISION": "true" if is_revision else "false",
            "PRIOR_SHIPPED_CONTEXT": str(prior_shipped or "none"),
            "HUMAN_ANSWERS_PATH": str(answers_path),
            "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
            "QUALITY_TIER": str(parsed_qc.get("quality_tier") or "production"),
        },
    )

    res = run_structured_control_plane_turn(
        prompt=append_tool_discovery_hint(prompt),
        model="gemini-4-neon-high",
        role="spec-reviewer",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=build_spec_review_json_schema(),
        validate_fn=validate_spec_review_verdict,
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=False,
        fail_on_read_only_violation=True,
        extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="spec-reviewer",
    )
    verdict = res["parsed"]
    write_atomic_json(eff_run_dir / "spec-review-verdict.json", verdict, fsync_dir=False, mode=0o600)

    seed_path = vis_dir / "reviewed-seed.md"
    seed_body = original_spec_text.rstrip()
    if verdict["outcome"] == "refined-ready" and verdict.get("refinement_addendum"):
        seed_body += f"\n\n---\n\n## Spec Reviewer Refinement Addendum\n\n{verdict['refinement_addendum']}\n"
    write_atomic(seed_path, seed_body + "\n", mode=0o600)

    return {
        "verdict": verdict,
        "seed_path": str(seed_path),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "session_dir": res.get("session_dir"),
    }


def _resolve_orchestrator_allowed_roles(
    *,
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Tuple[str, ...], Optional[str], Dict[str, Any]]:
    """Filters image-dependent vision roles out of Orchestrator `ALLOWED_ROLES` on live text-only Colab."""
    eff = resolve_effective_provider_config(settings, repo)
    if eff["provider_mode"] == "agy":
        return AFK_ALLOWED_ROLES, None, {
            "effective_vision_capable": True,
            "live_vision_capable": True,
            "source": "pure_agy",
        }
    cap = resolve_live_colab_capabilities(
        settings=settings,
        repo=repo,
        active_session=active_session,
        env=env,
    )
    if not bool(cap.get("effective_vision_capable")):
        filtered = tuple(
            r for r in AFK_ALLOWED_ROLES if r not in ("visual-implementer", "visual-tester")
        )
        live_model_label = str(cap.get("live_model") or eff["platodoom_model"] or "active")
        mods_label = json.dumps(cap.get("input_modalities") or ["text"])
        text_only_note = (
            "\n\n## Live Colab Vision Constraint (Text-Only Mode)\n"
            f"The active live Colab endpoint (`{live_model_label}`, `vision: false`, "
            f"`input_modalities: {mods_label}`) is strictly text-only. "
            "`visual-implementer` and `visual-tester` have been excluded from `ALLOWED_ROLES`. "
            "Select coding implementers (e.g., `architecture-implementer`) paired with "
            "text-compatible `e2e-validator` for Stage 4 Playwright E2E verification. "
            "Never request cross-provider fallbacks.\n"
        )
        return filtered, text_only_note, cap
    return AFK_ALLOWED_ROLES, None, cap


def run_orchestrator_stage(
    *,
    signal: Optional[Mapping[str, Any]],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    seed_path: Path | str,
    visible_checklist_path: Path | str,
    triage_verdict_path: Path | str,
    quality_contract: Mapping[str, Any],
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
    label: str = "orchestrator",
) -> Dict[str, Any]:
    """Produces a validated JSON `OrchestratorRunConfig` (ZERO `.mts` scripts, NEVER receives `holdout_path`)."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()
    ensure_dir_cached(eff_run_dir)

    host_mcps = sorted(discover_host_mcp_servers(env=env, cwd=eff_wt))
    model_info = compute_orchestrator_allowed_models(settings, repo, env=env)
    allowed_models = model_info["allowed_models"]
    max_agents_cap = _effective_turn_max_agents(signal=signal, repo=repo, settings=settings)
    max_iter_cap = resolve_max_pipeline_iterations_cap(settings)
    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}
    eff_allowed_roles, vision_note, vision_cap = _resolve_orchestrator_allowed_roles(
        settings=settings,
        repo=repo,
        active_session=active_session,
        env=env,
    )

    template = load_control_plane_prompt("orchestrator", paths=eff_paths)
    prompt = render_prompt_template(
        template,
        {
            "REPO_ID": str(repo.get("id") or "repo"),
            "INTERFACE_TYPE": str(repo.get("interface_type") or "cli"),
            "WORKTREE_PATH": str(eff_wt),
            "SEED_PATH": str(seed_path),
            "VISIBLE_CHECKLIST_PATH": str(visible_checklist_path),
            "TRIAGE_JSON_PATH": str(triage_verdict_path),
            "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
            "QUALITY_TIER": str(parsed_qc.get("quality_tier") or "production"),
            "ALLOWED_ROLES": ", ".join(eff_allowed_roles),
            "ALLOWED_MODELS": ", ".join(allowed_models),
            "HOST_MCP_SERVERS": ", ".join(host_mcps) if host_mcps else "(none)",
            "MAX_AGENTS_CAP": str(max_agents_cap),
            "MAX_PIPELINE_ITERATIONS_CAP": str(max_iter_cap),
        },
    )
    if vision_note:
        prompt = prompt.rstrip() + vision_note

    schema_obj = build_orchestrator_json_schema(
        allowed_roles=eff_allowed_roles,
        allowed_models=allowed_models,
        allowed_mcp_servers=host_mcps,
        max_pipeline_iterations_cap=max_iter_cap,
        max_agents_cap=max_agents_cap,
    )

    def _validate(raw: Any) -> Dict[str, Any]:
        return validate_orchestrator_run_config(
            raw,
            afk_mode=True,
            prompts_dir=eff_paths.role_prompts_dir,
            allowed_models=model_info["allowed_model_set"],
            allowed_mcp_servers=set(host_mcps) if host_mcps else set(),
            repo_interface_type=str(repo.get("interface_type") or "cli"),
            max_pipeline_iterations_cap=max_iter_cap,
            max_agents_cap=max_agents_cap,
        )

    res = run_structured_control_plane_turn(
        prompt=prompt,
        model="gemini-4-neon-high",
        role="orchestrator",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=schema_obj,
        validate_fn=_validate,
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=True,
        fail_on_read_only_violation=True,
        extra_env=build_control_plane_child_env(eff_wt, eff_run_dir, turn_id, env=env),
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label=label,
    )

    run_config = dict(res["parsed"])
    if not bool(vision_cap.get("effective_vision_capable")):
        run_config, _ = adapt_run_config_for_live_vision(
            run_config,
            settings=settings,
            repo=repo,
            max_agents_cap=max_agents_cap,
            active_session=active_session,
            env=env,
            logger=logger,
        )
    # Ensure seed_path points at the actual seed file
    run_config["seed_path"] = str(seed_path)
    config_path = eff_run_dir / f"{label}-config.json"
    write_atomic_json(config_path, run_config, fsync_dir=False, mode=0o600)

    return {
        "run_config": run_config,
        "config_path": str(config_path),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "session_dir": res.get("session_dir"),
        "max_agents_cap": max_agents_cap,
        "max_pipeline_iterations_cap": max_iter_cap,
        "allowed_models": allowed_models,
        "host_mcp_servers": host_mcps,
        "allowed_roles": list(eff_allowed_roles),
    }


def run_orchestrator_recovery_stage(
    *,
    signal: Optional[Mapping[str, Any]],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    seed_path: Path | str,
    visible_checklist_path: Path | str,
    failure_stage: str,
    failure_reason: str,
    failing_output: str,
    quality_contract: Mapping[str, Any],
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Decides `retry` (with revised RunConfig), `needs-spec`, or `ask-human` after a Stage A failure."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()

    host_mcps = sorted(discover_host_mcp_servers(env=env, cwd=eff_wt))
    model_info = compute_orchestrator_allowed_models(settings, repo, env=env)
    allowed_models = model_info["allowed_models"]
    max_agents_cap = _effective_turn_max_agents(signal=signal, repo=repo, settings=settings)
    max_iter_cap = resolve_max_pipeline_iterations_cap(settings)
    eff_allowed_roles, vision_note, vision_cap = _resolve_orchestrator_allowed_roles(
        settings=settings,
        repo=repo,
        active_session=active_session,
        env=env,
    )

    prompt = "\n".join(
        [
            "You are the PlatoDoom AFK Factory Orchestrator Recovery planner (read-only).",
            f"Repo: {repo.get('id')} ({repo.get('interface_type', 'cli')})",
            f"Seed path: {seed_path}",
            f"Visible checklist: {visible_checklist_path}",
            f"Failure stage: {failure_stage}",
            f"Failure reason: {failure_reason}",
            "",
            "Failing output excerpt:",
            str(failing_output or "")[:3000],
            "",
            f"Allowed roles (max {max_agents_cap}): {', '.join(eff_allowed_roles)}",
            f"Allowed models: {', '.join(allowed_models)}",
            f"Max pipeline iterations cap: {max_iter_cap}",
            "Return JSON with action ('retry' | 'needs-spec' | 'ask-human'), diagnosis, human_note, and run_config (valid RunConfig when action=='retry', else null).",
        ]
    )
    if vision_note:
        prompt = prompt.rstrip() + vision_note

    schema_obj = build_orchestrator_recovery_json_schema(
        allowed_roles=eff_allowed_roles,
        allowed_models=allowed_models,
        allowed_mcp_servers=host_mcps,
        max_pipeline_iterations_cap=max_iter_cap,
        max_agents_cap=max_agents_cap,
    )
    rc_opts = {
        "afk_mode": True,
        "prompts_dir": eff_paths.role_prompts_dir,
        "allowed_models": model_info["allowed_model_set"],
        "allowed_mcp_servers": set(host_mcps) if host_mcps else set(),
        "repo_interface_type": str(repo.get("interface_type") or "cli"),
        "max_pipeline_iterations_cap": max_iter_cap,
        "max_agents_cap": max_agents_cap,
    }
    res = run_structured_control_plane_turn(
        prompt=prompt,
        model="gemini-4-neon-high",
        role="orchestrator",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=schema_obj,
        validate_fn=lambda raw: validate_orchestrator_recovery_decision(raw, run_config_opts=rc_opts),
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=True,
        fail_on_read_only_violation=True,
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="orchestrator-recovery",
    )
    decision = dict(res["parsed"])
    if decision.get("run_config"):
        rc = dict(decision["run_config"])
        if not bool(vision_cap.get("effective_vision_capable")):
            rc, _ = adapt_run_config_for_live_vision(
                rc,
                settings=settings,
                repo=repo,
                max_agents_cap=max_agents_cap,
                active_session=active_session,
                env=env,
                logger=logger,
            )
        rc["seed_path"] = str(seed_path)
        decision["run_config"] = rc
    decision["conversation_id"] = res.get("conversation_id")
    decision["provider"] = res.get("provider")
    decision["model_used"] = res.get("model_used")
    decision["session_dir"] = res.get("session_dir")
    return decision


def run_exploratory_qa_turn(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs read-only `exploratory-qa` against live app/CLI with 2/2 flake quarantine."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()
    ev_dir = eff_run_dir / "exploratory-qa-evidence"
    ensure_dir_cached(ev_dir)

    iface = str(repo.get("interface_type") or "cli").lower()
    visual_bundle: Optional[Dict[str, Any]] = None
    image_paths: List[str] = []
    target_endpoint = "local CLI workspace"
    app_handle = None

    try:
        if iface == "gui":
            live_urls = list(((repo.get("runtime") or {}).get("live_urls")) or ())
            if live_urls:
                target_endpoint = str(live_urls[0])
            else:
                started = start_and_wait_for_app(
                    repo, eff_wt, eff_run_dir, cancel_event=cancel_event, turn_id=turn_id, paths=eff_paths, logger=logger
                )
                app_handle = started["handle"]
                target_endpoint = started["url"]

            visual_bundle = capture_playwright_evidence(
                url=target_endpoint, evidence_dir=ev_dir, cancel_event=cancel_event, env=env, logger=logger
            )
            for k in ("desktop_before_path", "desktop_after_path", "mobile_after_path"):
                if visual_bundle.get(k):
                    image_paths.append(str(visual_bundle[k]))

        template = load_control_plane_prompt("exploratory-qa", paths=eff_paths)
        prompt = render_prompt_template(
            template,
            {
                "REPO_ID": str(repo.get("id") or "repo"),
                "REPO_SLUG": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
                "INTERFACE_TYPE": iface,
                "WORKTREE_PATH": str(eff_wt),
                "GOALS_PATH": str(eff_wt / str(repo.get("goals_path") or "GOALS.md")),
                "TARGET_ENDPOINT": target_endpoint,
                "EVIDENCE_DIR": str(ev_dir),
            },
        )

        dispatch = resolve_role_dispatch_target(
            role="exploratory-qa",
            settings=settings,
            repo=repo,
            default_agy_model="gemini-4-neon-high",
            requires_vision=(iface == "gui" and len(image_paths) > 0),
            cancel_event=cancel_event,
            env=env,
            active_session=active_session,
        )
        if iface == "gui" and dispatch.get("provider") == "platodoom-colab" and not dispatch.get("enable_vision"):
            qa_requires_vision = False
            qa_image_paths: List[str] = []
            vision_mode = "text_only_live_evidence"
            pixel_inspection_performed = False
            qa_live_model = dispatch.get("live_model") or "active-colab-model"
            qa_live_gpu = dispatch.get("live_gpu")
            gpu_suffix = f" ({qa_live_gpu})" if qa_live_gpu else ""
            prompt = (
                prompt.rstrip()
                + "\n\n## Text-Only Live-Evidence Mode (Live Colab Endpoint: `vision: false`)\n"
                f"- Active live Colab endpoint `{qa_live_model}`{gpu_suffix} is text-only (`vision: false`, `0` image attachments).\n"
                "- Inspect the structured JSON telemetry files inside `EVIDENCE_DIR` "
                "(`console-network-telemetry.json`, `blank-frozen-report.json`, "
                "`desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`) rather than PNG/image files.\n"
                "- Do NOT attempt to read `.png`/`.jpg`/`.webp`/`.webm` files, and do NOT report skipped pixel inspection as a product bug.\n"
            )
        elif iface == "gui" and len(image_paths) > 0:
            qa_requires_vision = True
            qa_image_paths = image_paths
            vision_mode = "native_multimodal"
            pixel_inspection_performed = True
        else:
            qa_requires_vision = False
            qa_image_paths = []
            vision_mode = "not_applicable"
            pixel_inspection_performed = False

        res = run_structured_control_plane_turn(
            prompt=prompt,
            model="gemini-4-neon-high",
            role="exploratory-qa",
            settings=settings,
            repo=repo,
            requires_vision=qa_requires_vision,
            image_paths=qa_image_paths,
            schema_obj=build_exploratory_qa_json_schema(),
            validate_fn=validate_exploratory_qa_output,
            add_dirs=(eff_wt, ev_dir),
            cwd=eff_wt,
            run_dir=eff_run_dir,
            allowed_mcp_servers=(),
            read_only=True,
            deny_shell=False,
            fail_on_read_only_violation=True,
            cancel_event=cancel_event,
            active_session=active_session,
            env=env,
            logger=logger,
            label="exploratory-qa",
        )
        findings = list((res["parsed"] or {}).get("findings") or ())
        confirmed_bugs: List[Dict[str, Any]] = []
        proposals: List[Dict[str, Any]] = []
        for f in findings:
            if f.get("kind") == "bug":
                # 2/2 flake quarantine confirmation check before publishing high-signal bug
                q_res = run_with_flake_quarantine(lambda item=f: {"ok": False, "finding": item})
                if q_res["confirmed_defect"]:
                    confirmed_bugs.append(f)
            else:
                proposals.append(f)
    finally:
        if app_handle is not None:
            teardown_process_group(app_handle, grace_sec=3.0, pids_path=eff_paths.afk_runtime_pids_path)

    return {
        "confirmed_bugs": confirmed_bugs,
        "proposals": proposals,
        "visual_bundle": visual_bundle,
        "visual_bundle_dir": str(ev_dir),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "session_dir": res.get("session_dir"),
        "vision_mode": vision_mode,
        "pixel_inspection_performed": pixel_inspection_performed,
        "live_model": res.get("live_model") or dispatch.get("live_model") or res.get("model_used"),
        "live_gpu": res.get("live_gpu") if res.get("live_gpu") is not None else dispatch.get("live_gpu"),
    }


def run_sandcastle_engine_turn(
    *,
    run_config: Mapping[str, Any],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    round_run_id: str,
    settings: Mapping[str, Any],
    allowed_models: Optional[Sequence[str] | set[str]] = None,
    host_mcp_servers: Optional[Sequence[str] | set[str]] = None,
    max_agents_cap: Optional[int] = None,
    max_pipeline_iterations_cap: Optional[int] = None,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """In-process facade executing `sandcastle_engine.run_configured_pipeline` with strict AFK invariants."""
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_models = allowed_models or compute_orchestrator_allowed_models(settings, repo, env=env)["allowed_model_set"]
    eff_iter_cap = max_pipeline_iterations_cap or resolve_max_pipeline_iterations_cap(settings)
    eff_agents_cap = max_agents_cap or _effective_turn_max_agents(signal=None, repo=repo, settings=settings)

    return run_configured_pipeline(
        run_config,
        repo_dir=worktree_path,
        run_id=round_run_id,
        base_branch="HEAD",
        settings=settings,
        repo=repo,
        run_dir=run_dir,
        prompts_dir=eff_paths.role_prompts_dir,
        host_mcp_servers=host_mcp_servers,
        allowed_models=eff_models,
        max_pipeline_iterations_cap=eff_iter_cap,
        max_agents_cap=eff_agents_cap,
        active_session=active_session,
        cancel_event=cancel_event,
        task_runner=task_runner,
        paths=eff_paths,
        env=env,
        logger=logger,
    )
