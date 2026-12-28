"""Bounded Best-of-N Satisfaction Polish Loop (`1..5` rounds, default `3`) with GC-safe Git checkpoints.

Coordinates:
  Round 1..max_rounds:
    reset worktree to best_checkpoint (Round >= 2)
    -> Sandcastle Engine (Stages 1-4)
    -> Stage A (QUALITY.md immutability + holdout leak + Golden-Test Diff Lock + build/test)
    -> Stage B (live GUI or CLI proof)
    -> Stage C (3-layer read-only Satisfaction Judge)
    -> Promotion Gate (zero holdout regressions -> fewer hard defects -> 2-pass swapped Pairwise)
    -> Immediate early exit on full `PASS` (zero wasted rounds!).
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.blackboard import HarnessBootstrapError, bootstrap_shims
from platodoom.afk.control_plane import (
    run_orchestrator_recovery_stage,
    run_orchestrator_stage,
    run_sandcastle_engine_turn,
)
from platodoom.afk.evaluation_cascade import run_stage_a_fast_gate, run_stage_b_live_capture
from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.afk.git_stacking import commit_has_project_changes
from platodoom.afk.holdout_checklist import (
    append_holdout_regression_checks,
    assert_visible_text_clean_of_holdout,
    load_holdout_checklist,
)
from platodoom.afk.outer_loop_hook import check_agy_quota_reserve
from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.satisfaction_judge import (
    run_order_swapped_pairwise_comparison,
    run_stage_c_satisfaction_judge,
)
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.state import compute_failure_fingerprint
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic
from platodoom.rsi.git_gh import exec_cmd


def resolve_max_polish_rounds(
    *,
    cli_override: Optional[int] = None,
    repo: Optional[Mapping[str, Any]] = None,
    settings: Optional[Mapping[str, Any]] = None,
) -> int:
    """Precedence: CLI `--max-rounds` > `repo.max_polish_rounds` > `settings.satisfaction_loop.max_polish_rounds` > 3."""
    for candidate in (
        cli_override,
        (repo or {}).get("max_polish_rounds"),
        ((settings or {}).get("satisfaction_loop") or {}).get("max_polish_rounds"),
        3,
    ):
        if isinstance(candidate, int) and not isinstance(candidate, bool):
            return max(1, min(5, candidate))
    return 3


def _pin_turn_checkpoint_ref(
    repo_local_path: Path | str,
    turn_id: str,
    leaf: str,
    commit_sha: str,
) -> str:
    """Pins `refs/afk-checkpoints/<turn_id>/<leaf>` to `commit_sha`, failing fast on git ref update error."""
    ref_name = f"refs/afk-checkpoints/{turn_id}/{leaf}"
    res = exec_cmd(
        ["git", "update-ref", ref_name, commit_sha],
        cwd=str(Path(repo_local_path).expanduser().resolve()),
        timeout_sec=10.0,
    )
    if res.get("code") != 0:
        raise RuntimeError(
            f"Failed pinning checkpoint ref '{ref_name}' -> '{commit_sha}': "
            f"{res.get('stderr') or res.get('stdout') or 'unknown git error'}"
        )
    return ref_name


def create_round_checkpoint(
    *,
    repo_local_path: Path | str,
    turn_id: str,
    round_num: int,
    commit_sha: str,
    judge_verdict: Mapping[str, Any],
    stage_a_result: Mapping[str, Any],
    stage_b_result: Mapping[str, Any],
    evidence_dir: str,
) -> Dict[str, Any]:
    """Pins a GC-safe Git ref `refs/afk-checkpoints/<turn_id>/round-<N>` pointing to `commit_sha`."""
    ref_name = _pin_turn_checkpoint_ref(repo_local_path, turn_id, f"round-{round_num}", commit_sha)
    return {
        "round_num": int(round_num),
        "ref_name": ref_name,
        "commit_sha": commit_sha,
        "judge_verdict": dict(judge_verdict),
        "stage_a_result": dict(stage_a_result),
        "stage_b_result": dict(stage_b_result),
        "evidence_dir": evidence_dir,
    }


def cleanup_turn_checkpoints(repo_local_path: Path | str, turn_id: str) -> Dict[str, Any]:
    """Unconditionally removes all `refs/afk-checkpoints/<turn_id>/*` refs for `turn_id`."""
    cwd = str(Path(repo_local_path).expanduser().resolve())
    prefix = f"refs/afk-checkpoints/{turn_id}/"
    res = exec_cmd(["git", "for-each-ref", "--format=%(refname)", prefix], cwd=cwd, timeout_sec=10.0)
    deleted: List[str] = []
    if res.get("code") == 0:
        for ref in str(res.get("stdout") or "").splitlines():
            clean = ref.strip()
            if clean.startswith(prefix):
                exec_cmd(["git", "update-ref", "-d", clean], cwd=cwd, timeout_sec=8.0)
                deleted.append(clean)
    return {"deleted_refs": deleted}


def evaluate_best_of_n_promotion(
    *,
    current_best: Optional[Mapping[str, Any]],
    candidate: Mapping[str, Any],
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    spec_path: Path | str,
    holdout_checklist: Mapping[str, Any],
    holdout_path: Path | str,
    round_dir: Path | str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Strict promotion cascade: reject INSUFFICIENT_EVIDENCE -> zero holdout regressions -> fewer defects -> swapped Pairwise."""
    cand_der = (candidate.get("judge_verdict") or {}).get("derived") or {}
    cand_status = str(cand_der.get("overall_verdict") or "BLOCK")

    # Gate 1: Reject pure INSUFFICIENT_EVIDENCE when we already have a concrete checkpoint
    if current_best is None:
        if cand_status == "INSUFFICIENT_EVIDENCE":
            return {
                "promoted": False,
                "next_best": None,
                "reason": "Candidate verdict is INSUFFICIENT_EVIDENCE (cannot establish verified baseline)",
                "regressed_holdout_ids": [],
                "pairwise_result": None,
            }
        return {
            "promoted": True,
            "next_best": dict(candidate),
            "reason": f"Initial concrete checkpoint accepted (status={cand_status})",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }

    if cand_status == "INSUFFICIENT_EVIDENCE":
        return {
            "promoted": False,
            "next_best": dict(current_best),
            "reason": "Candidate has INSUFFICIENT_EVIDENCE; retaining prior best checkpoint",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }

    best_der = (current_best.get("judge_verdict") or {}).get("derived") or {}
    best_passed_hids = set(best_der.get("passed_holdout_ids") or ())
    cand_passed_hids = set(cand_der.get("passed_holdout_ids") or ())

    # Gate 2a: Zero holdout regressions allowed
    regressed = sorted(best_passed_hids - cand_passed_hids)
    if regressed:
        return {
            "promoted": False,
            "next_best": dict(current_best),
            "reason": f"Rejected candidate due to holdout regression(s): {', '.join(regressed)}",
            "regressed_holdout_ids": regressed,
            "pairwise_result": None,
        }

    # Gate 2b: Deterministic strictly-better comparison
    if cand_der.get("overall_passed") and not best_der.get("overall_passed"):
        return {
            "promoted": True,
            "next_best": dict(candidate),
            "reason": "Candidate achieved full PASS over non-passing incumbent",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }
    cand_defects = int(cand_der.get("hard_defect_count", 999))
    best_defects = int(best_der.get("hard_defect_count", 999))
    if cand_defects < best_defects:
        return {
            "promoted": True,
            "next_best": dict(candidate),
            "reason": f"Candidate reduced hard defects ({best_defects} -> {cand_defects})",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }
    if cand_defects > best_defects:
        return {
            "promoted": False,
            "next_best": dict(current_best),
            "reason": f"Candidate increased hard defects ({best_defects} -> {cand_defects})",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }
    if len(cand_passed_hids) > len(best_passed_hids):
        return {
            "promoted": True,
            "next_best": dict(candidate),
            "reason": f"Candidate passed more hidden holdouts ({len(best_passed_hids)} -> {len(cand_passed_hids)})",
            "regressed_holdout_ids": [],
            "pairwise_result": None,
        }

    # Gate 2c: Tie-breaker via blinded 2-pass order-swapped Pairwise tournament
    pw = run_order_swapped_pairwise_comparison(
        repo=repo,
        worktree_path=worktree_path,
        quality_contract=quality_contract,
        spec_path=spec_path,
        holdout_checklist=holdout_checklist,
        holdout_path=holdout_path,
        current_best=current_best,
        candidate=candidate,
        round_dir=round_dir,
        settings=settings,
        active_session=active_session,
        cancel_event=cancel_event,
        paths=paths,
        env=env,
        logger=logger,
    )
    if pw["promote_candidate"]:
        return {
            "promoted": True,
            "next_best": dict(candidate),
            "reason": pw["decision_reason"],
            "regressed_holdout_ids": [],
            "pairwise_result": pw,
        }
    return {
        "promoted": False,
        "next_best": dict(current_best),
        "reason": pw["decision_reason"],
        "regressed_holdout_ids": [],
        "pairwise_result": pw,
    }


def build_round_feedback_seed(
    *,
    round_num: int,
    strategy: str,
    base_seed_path: Path | str,
    visible_checklist_path: Path | str,
    quality_contract: Mapping[str, Any],
    prior_verdict: Optional[Mapping[str, Any]],
    prior_stage_a_error: Optional[str],
    run_dir: Path | str,
    holdout_path: Path | str,
    paths: Optional[AfkPaths] = None,
) -> Path:
    """Builds the next polish round's visible seed preserving base spec verbatim & zero holdout path leaks."""
    vis_dir = Path(run_dir).expanduser().resolve() / "visible-seeds"
    ensure_dir_cached(vis_dir)
    base_text = Path(base_seed_path).read_text(encoding="utf-8", errors="replace").rstrip()
    vis_text = Path(visible_checklist_path).read_text(encoding="utf-8", errors="replace").rstrip() if Path(visible_checklist_path).is_file() else ""

    critique_lines = [
        base_text,
        "",
        "---",
        f"## Satisfaction Polish Round {round_num} Remediation Brief (Strategy: {strategy})",
        "",
        f"> REMINDER: `{quality_contract.get('quality_rel_path', 'QUALITY.md')}` is strictly read-only. NEVER edit it.",
        "",
    ]
    if prior_stage_a_error:
        critique_lines.extend(["### Stage A Build/Test Failure to Fix", prior_stage_a_error[:3000], ""])
    if prior_verdict:
        findings = prior_verdict.get("blocking_findings") or []
        if findings:
            critique_lines.append("### Blocking Findings to Resolve Completely")
            for f in findings:
                critique_lines.append(
                    f"- **[{f.get('id')}] ({f.get('dimension')})** at `{f.get('location')}`: "
                    f"{f.get('observed_failure')} | Impact: {f.get('user_impact')} | Required fix: {f.get('required_fix')}"
                )
            critique_lines.append("")
    if vis_text:
        critique_lines.extend(["### Visible Acceptance Goals", vis_text, ""])

    body = "\n".join(critique_lines)
    assert_visible_text_clean_of_holdout(body, holdout_path, paths=paths)
    out_path = vis_dir / f"round-{round_num}-polish-seed.md"
    write_atomic(out_path, body, mode=0o600)
    return out_path


def build_satisfaction_summary(
    *,
    best_checkpoint: Optional[Mapping[str, Any]],
    total_rounds_run: int,
    promotion_history: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    if best_checkpoint is None:
        return {
            "final_status": "BLOCK",
            "winning_round": 0,
            "total_rounds_run": total_rounds_run,
            "dimension_breakdown": {},
            "holdout_summary": {"passed": 0, "failed": 0, "total": 0},
            "evidence_paths": [],
            "verdict_path": None,
            "vision_mode": None,
            "pixel_inspection_performed": None,
            "live_model": None,
            "live_gpu": None,
            "promotion_history": list(promotion_history),
        }
    verdict = best_checkpoint.get("judge_verdict") or {}
    derived = verdict.get("derived") or {}
    dim_map = {str(d.get("dimension")): str(d.get("verdict")) for d in (verdict.get("dimensions") or ()) if isinstance(d, Mapping)}
    h_res = verdict.get("holdout_results") or []
    h_pass = sum(1 for h in h_res if h.get("verdict") == "PASS")
    h_fail = len(h_res) - h_pass
    raw_pixel = verdict.get("pixel_inspection_performed")
    return {
        "final_status": str(derived.get("overall_verdict") or ("PASS" if derived.get("overall_passed") else "BLOCK")),
        "overall_passed": bool(derived.get("overall_passed")),
        "winning_round": int(best_checkpoint.get("round_num") or 1),
        "total_rounds_run": int(total_rounds_run),
        "dimension_breakdown": dim_map,
        "holdout_summary": {"passed": h_pass, "failed": h_fail, "total": len(h_res)},
        "evidence_dir": best_checkpoint.get("evidence_dir"),
        "verdict_path": best_checkpoint.get("verdict_path"),
        "vision_mode": verdict.get("vision_mode"),
        "pixel_inspection_performed": bool(raw_pixel) if isinstance(raw_pixel, bool) else None,
        "live_model": verdict.get("live_model"),
        "live_gpu": verdict.get("live_gpu"),
        "promotion_history": list(promotion_history),
    }


def run_satisfaction_polish_loop(
    *,
    repo: Mapping[str, Any],
    signal: Mapping[str, Any],
    triage: Optional[Mapping[str, Any]],
    triage_verdict_path: Path | str,
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    base_seed_path: Path | str,
    visible_checklist_path: Path | str,
    holdout_path: Path | str,
    initial_orchestrator: Mapping[str, Any],
    run_dir: Path | str,
    turn_id: str,
    max_polish_rounds: Optional[int] = None,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes bounded Best-of-N polish rounds with immediate early exit on full `PASS`."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_run_dir = Path(run_dir).expanduser().resolve()
    repo_local_path = Path(str(repo["local_path"])).expanduser().resolve()
    anchor_sha = str(quality_contract.get("quality_anchor_sha") or git_resolve_ref_sha(eff_wt, "HEAD") or "")
    max_rounds = resolve_max_polish_rounds(cli_override=max_polish_rounds, repo=repo, settings=settings)

    best_checkpoint: Optional[Dict[str, Any]] = None
    latest_verified_commit_sha: Optional[str] = None
    rounds_meta: List[Dict[str, Any]] = []
    promotion_history: List[Dict[str, Any]] = []
    judge_conv_ids: List[str] = []
    pairwise_conv_ids: List[str] = []
    all_log_paths: List[str] = []
    all_bb_paths: List[str] = []
    all_agent_conv_ids: List[str] = []
    all_plato_session_dirs: List[str] = []
    all_provider_attr: List[Dict[str, Any]] = []
    turn_run_ids: List[str] = []
    seen_failure_fps: Set[str] = set()

    current_run_config = dict(initial_orchestrator["run_config"])
    allowed_models = initial_orchestrator.get("allowed_models")
    host_mcps = initial_orchestrator.get("host_mcp_servers")
    max_agents_cap = initial_orchestrator.get("max_agents_cap")
    max_iter_cap = initial_orchestrator.get("max_pipeline_iterations_cap")

    last_failure: Optional[str] = None
    escalation_note: Optional[str] = None
    quota_exhausted_hit = False
    final_loop_status = "blocked"

    for r_num in range(1, max_rounds + 1):
        throw_if_operational_interruption(cancel_event)
        round_run_id = f"{turn_id}-r{r_num}"
        turn_run_ids.append(round_run_id)
        round_dir = eff_run_dir / "rounds" / f"round-{r_num}"
        ensure_dir_cached(round_dir)

        if r_num >= 2:
            # Mid-loop quota check before spending another round
            q_chk = check_agy_quota_reserve(settings, repo=repo, cancel_event=cancel_event, paths=eff_paths, env=env)
            if q_chk["reserve_reached"]:
                quota_exhausted_hit = True
                break
            reset_target = best_checkpoint["commit_sha"] if best_checkpoint is not None else anchor_sha
            if reset_target:
                rst = exec_cmd(["git", "reset", "--hard", reset_target], cwd=str(eff_wt), timeout_sec=15.0)
                if rst.get("code") != 0:
                    raise HarnessBootstrapError(
                        f"Round {r_num} worktree git reset --hard '{reset_target}' failed: "
                        f"{rst.get('stderr') or rst.get('stdout') or 'unknown error'}",
                        code="HARNESS_BOOTSTRAP_ERROR",
                        repo_dir=str(eff_wt),
                        missing_or_invalid=[f"git reset --hard {reset_target}"],
                    )
                cln = exec_cmd(["git", "clean", "-fd"], cwd=str(eff_wt), timeout_sec=15.0)
                if cln.get("code") != 0:
                    raise HarnessBootstrapError(
                        f"Round {r_num} worktree git clean -fd failed: "
                        f"{cln.get('stderr') or cln.get('stdout') or 'unknown error'}",
                        code="HARNESS_BOOTSTRAP_ERROR",
                        repo_dir=str(eff_wt),
                        missing_or_invalid=["git clean -fd"],
                    )
            # Re-materialize & physically verify 0o755 shims + <common_dir>/info/exclude before Round N >= 2 dispatch
            bootstrap_shims(eff_wt)

        holdout_doc = load_holdout_checklist(holdout_path)

        # 1. Sandcastle Inner-Loop Engine
        eng_res = run_sandcastle_engine_turn(
            run_config=current_run_config,
            repo=repo,
            worktree_path=eff_wt,
            run_dir=round_dir,
            round_run_id=round_run_id,
            settings=settings,
            allowed_models=allowed_models,
            host_mcp_servers=host_mcps,
            max_agents_cap=max_agents_cap,
            max_pipeline_iterations_cap=max_iter_cap,
            active_session=active_session,
            cancel_event=cancel_event,
            task_runner=task_runner,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        all_log_paths.extend(eng_res.get("log_paths") or ())
        all_bb_paths.extend(eng_res.get("blackboard_log_paths") or ())
        all_agent_conv_ids.extend(eng_res.get("agent_conversation_ids") or ())
        all_plato_session_dirs.extend(eng_res.get("platodoom_session_dirs") or ())
        all_provider_attr.extend(eng_res.get("provider_attribution") or ())

        # Pin post-engine implementation checkpoint BEFORE Stage A or any Round R+1 reset can overwrite eff_wt
        post_eng_sha = git_resolve_ref_sha(eff_wt, "HEAD") or ""
        if post_eng_sha and commit_has_project_changes(
            repo_local_path,
            anchor_sha or None,
            post_eng_sha,
            turn_id=turn_id,
            turn_run_ids=turn_run_ids,
        ):
            _pin_turn_checkpoint_ref(repo_local_path, turn_id, f"round-{r_num}-impl", post_eng_sha)
            latest_verified_commit_sha = post_eng_sha

        # 2. Stage A Deterministic Fast Gate
        stage_a = run_stage_a_fast_gate(
            repo=repo,
            worktree_path=eff_wt,
            quality_contract=quality_contract,
            holdout_path=holdout_path,
            holdout_id=holdout_doc.get("holdout_id"),
            engine_res=eng_res,
            triage=triage,
            run_dir=eff_run_dir,
            round_dir=round_dir,
            round_run_id=round_run_id,
            turn_run_ids=turn_run_ids,
            cancel_event=cancel_event,
            paths=eff_paths,
            logger=logger,
        )
        if not stage_a["passed"]:
            last_failure = str(stage_a.get("failure_reason") or "Stage A failed")
            fp = compute_failure_fingerprint(str(stage_a.get("failure_stage") or "stage_a"), last_failure)
            rounds_meta.append({"round": r_num, "stage_a_passed": False, "failure_reason": last_failure})
            if fp in seen_failure_fps:
                escalation_note = f"Repeated identical Stage A failure across rounds: {last_failure}"
                break
            seen_failure_fps.add(fp)
            if r_num < max_rounds:
                next_seed = build_round_feedback_seed(
                    round_num=r_num + 1,
                    strategy="refine",
                    base_seed_path=base_seed_path,
                    visible_checklist_path=visible_checklist_path,
                    quality_contract=quality_contract,
                    prior_verdict=None,
                    prior_stage_a_error=f"{last_failure}\n{stage_a.get('failing_output') or ''}",
                    run_dir=eff_run_dir,
                    holdout_path=holdout_path,
                    paths=eff_paths,
                )
                rec = run_orchestrator_recovery_stage(
                    signal=signal,
                    repo=repo,
                    worktree_path=eff_wt,
                    run_dir=round_dir,
                    turn_id=turn_id,
                    seed_path=next_seed,
                    visible_checklist_path=visible_checklist_path,
                    failure_stage=str(stage_a.get("failure_stage") or "stage_a"),
                    failure_reason=last_failure,
                    failing_output=str(stage_a.get("failing_output") or ""),
                    quality_contract=quality_contract,
                    settings=settings,
                    active_session=active_session,
                    cancel_event=cancel_event,
                    paths=eff_paths,
                    env=env,
                    logger=logger,
                )
                if rec.get("session_dir"):
                    all_plato_session_dirs.append(str(rec["session_dir"]))
                if rec["action"] == "retry" and rec.get("run_config"):
                    current_run_config = rec["run_config"]
                    continue
                escalation_note = rec.get("human_note") or rec.get("diagnosis") or last_failure
                break
            continue

        # Pin verified Stage A checkpoint BEFORE Stage B / Stage C execute
        stage_a_sha = str(stage_a.get("head_sha") or post_eng_sha or "").strip()
        if stage_a_sha and commit_has_project_changes(
            repo_local_path,
            anchor_sha or None,
            stage_a_sha,
            turn_id=turn_id,
            turn_run_ids=turn_run_ids,
        ):
            _pin_turn_checkpoint_ref(repo_local_path, turn_id, f"round-{r_num}-stage-a", stage_a_sha)
            latest_verified_commit_sha = stage_a_sha

        # 3. Stage B Live Runtime Capture
        stage_b = run_stage_b_live_capture(
            repo=repo,
            worktree_path=eff_wt,
            quality_contract=quality_contract,
            holdout_checklist=holdout_doc,
            stage_a_result=stage_a,
            round_dir=round_dir,
            round_run_id=round_run_id,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            paths=eff_paths,
            env=env,
            logger=logger,
        )

        # 4. Stage C Independent Read-Only Satisfaction Judge
        stage_c = run_stage_c_satisfaction_judge(
            repo=repo,
            worktree_path=eff_wt,
            quality_contract=quality_contract,
            spec_path=base_seed_path,
            triage=triage,
            holdout_checklist=holdout_doc,
            holdout_path=holdout_path,
            stage_a_result=stage_a,
            stage_b_result=stage_b,
            prior_rounds_summary=rounds_meta,
            round_dir=round_dir,
            round_num=r_num,
            max_rounds=max_rounds,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        verdict = stage_c["verdict"]
        if stage_c.get("conversation_id"):
            judge_conv_ids.append(str(stage_c["conversation_id"]))
        if stage_c.get("session_dir"):
            all_plato_session_dirs.append(str(stage_c["session_dir"]))
        if stage_c.get("provider"):
            all_provider_attr.append(
                {
                    "stage": f"satisfaction-judge-r{r_num}",
                    "role": "satisfaction-judge",
                    "provider": stage_c.get("provider"),
                    "model_used": stage_c.get("model_used"),
                    "routed_from": stage_c.get("routed_from"),
                }
            )

        # Append any Judge-discovered regression checks for subsequent rounds
        if verdict.get("newly_discovered_regression_checks"):
            append_holdout_regression_checks(
                holdout_path, verdict["newly_discovered_regression_checks"], r_num
            )

        cand_ckpt = create_round_checkpoint(
            repo_local_path=repo_local_path,
            turn_id=turn_id,
            round_num=r_num,
            commit_sha=stage_a["head_sha"],
            judge_verdict=verdict,
            stage_a_result=stage_a,
            stage_b_result=stage_b,
            evidence_dir=str(stage_b.get("evidence_dir") or ""),
        )
        cand_ckpt["verdict_path"] = stage_c["verdict_path"]

        # 5. Best-of-N Promotion Gate
        promo = evaluate_best_of_n_promotion(
            current_best=best_checkpoint,
            candidate=cand_ckpt,
            repo=repo,
            worktree_path=eff_wt,
            quality_contract=quality_contract,
            spec_path=base_seed_path,
            holdout_checklist=holdout_doc,
            holdout_path=holdout_path,
            round_dir=round_dir,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        if promo.get("pairwise_result"):
            pw = promo["pairwise_result"]
            pairwise_conv_ids.extend(pw.get("conversation_ids") or ())
            all_plato_session_dirs.extend(pw.get("session_dirs") or ())
        best_checkpoint = promo["next_best"]
        promotion_history.append(
            {
                "round": r_num,
                "promoted": promo["promoted"],
                "reason": promo["reason"],
                "verdict": (verdict.get("derived") or {}).get("overall_verdict"),
            }
        )
        rounds_meta.append(
            {
                "round": r_num,
                "stage_a_passed": True,
                "stage_b_complete": bool(stage_b.get("capture_complete")),
                "overall_verdict": (verdict.get("derived") or {}).get("overall_verdict"),
                "promoted": promo["promoted"],
            }
        )

        # Immediate early exit on full PASS (zero wasted polish rounds!)
        if (verdict.get("derived") or {}).get("overall_passed"):
            final_loop_status = "passed"
            break

        last_failure = "; ".join(
            f"{bf.get('location')}: {bf.get('observed_failure')}"
            for bf in (verdict.get("blocking_findings") or ())[:3]
        ) or f"Judge verdict={(verdict.get('derived') or {}).get('overall_verdict')}"

        if r_num < max_rounds:
            next_seed = build_round_feedback_seed(
                round_num=r_num + 1,
                strategy=str(verdict.get("recommended_strategy") or "refine"),
                base_seed_path=base_seed_path,
                visible_checklist_path=visible_checklist_path,
                quality_contract=quality_contract,
                prior_verdict=verdict,
                prior_stage_a_error=None,
                run_dir=eff_run_dir,
                holdout_path=holdout_path,
                paths=eff_paths,
            )
            re_orch = run_orchestrator_stage(
                signal=signal,
                repo=repo,
                worktree_path=eff_wt,
                run_dir=round_dir,
                turn_id=turn_id,
                seed_path=next_seed,
                visible_checklist_path=visible_checklist_path,
                triage_verdict_path=triage_verdict_path,
                quality_contract=quality_contract,
                settings=settings,
                active_session=active_session,
                cancel_event=cancel_event,
                paths=eff_paths,
                env=env,
                logger=logger,
                label=f"orchestrator-r{r_num + 1}",
            )
            current_run_config = re_orch["run_config"]
            if re_orch.get("session_dir"):
                all_plato_session_dirs.append(str(re_orch["session_dir"]))

    sat_summary = build_satisfaction_summary(
        best_checkpoint=best_checkpoint,
        total_rounds_run=len(rounds_meta),
        promotion_history=promotion_history,
    )
    if final_loop_status != "passed" and best_checkpoint is not None:
        if (best_checkpoint.get("judge_verdict") or {}).get("derived", {}).get("overall_passed"):
            final_loop_status = "passed"
        else:
            final_loop_status = "best_effort_blocked"

    return {
        "status": final_loop_status,
        "best_checkpoint": best_checkpoint,
        "latest_verified_commit_sha": (
            best_checkpoint["commit_sha"] if best_checkpoint is not None else latest_verified_commit_sha
        ),
        "total_rounds_run": len(rounds_meta),
        "rounds": rounds_meta,
        "judge_conversation_ids": judge_conv_ids,
        "pairwise_conversation_ids": pairwise_conv_ids,
        "log_paths": all_log_paths,
        "blackboard_log_paths": all_bb_paths,
        "agent_conversation_ids": all_agent_conv_ids,
        "platodoom_session_dirs": all_plato_session_dirs,
        "provider_attribution": all_provider_attr,
        "turn_run_ids": turn_run_ids,
        "satisfaction_summary": sat_summary,
        "last_failure": last_failure,
        "escalation_note": escalation_note,
        "quota_exhausted_hit": quota_exhausted_hit,
    }
