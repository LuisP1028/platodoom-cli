"""3-layer read-only Stage C Satisfaction Judge & 2-pass order-swapped Pairwise Tournament Judge.

Eliminates LLM self-summary sycophancy & pairwise position bias:
- Layer 1: Read-only + `deny_shell=True` tool denial.
- Layer 2: Live tool-call event monitoring (`fail_on_read_only_violation=True`).
- Layer 3: Deterministic `snapshot_worktree_integrity` before/after + rollback on any mutation.
- Vision boundary: adapts seamlessly to live Colab capabilities (FS-044 §5.1). On a live
  text-only Colab endpoint (`vision: false`), runs directly in Text-Only Live-Evidence Mode
  (`requires_vision=False`, `image_paths=[]`, `0` image bytes sent, `0` AGY fallbacks) evaluating
  Stage A + Stage B structured live artifacts while transparently recording
  `vision_mode="text_only_live_evidence"` and `pixel_inspection_performed=False`. On a live
  vision-capable Colab endpoint (`vision: true`), preserves full native multimodal screenshot and
  3x2 keyframe-strip inspection (`vision_mode="native_multimodal"`, `pixel_inspection_performed=True`).
- Pairwise tournament runs blinded Pass 1 (`A=current_best, B=candidate`) and Pass 2 swapped
  (`A=candidate, B=current_best`), promoting `candidate` ONLY when BOTH passes consistently prefer it.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    UNIVERSAL_QUALITY_DIMENSIONS,
    build_pairwise_comparison_json_schema,
    build_satisfaction_judge_json_schema,
    validate_pairwise_comparison_verdict,
    validate_satisfaction_judge_verdict,
)
from platodoom.afk.control_plane import load_control_plane_prompt, render_prompt_template
from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.afk.llm_runner import (
    PlatodoomRunnerError,
    resolve_role_dispatch_target,
    run_structured_control_plane_turn,
)
from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic_json
from platodoom.rsi.git_gh import exec_cmd


class ReadOnlyViolationError(RuntimeError):
    """Fail-fast error raised if any read-only Judge or read-only chore mutates the worktree."""

    def __init__(
        self,
        message: str,
        *,
        label: str = "read-only-turn",
        before_snapshot: Optional[Dict[str, Any]] = None,
        after_snapshot: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = "READ_ONLY_VIOLATION"
        self.label = label
        self.before_snapshot = before_snapshot
        self.after_snapshot = after_snapshot


def snapshot_worktree_integrity(worktree_path: Path | str) -> Dict[str, Any]:
    """Captures Layer 3 worktree fingerprint (`HEAD`, `git status --porcelain -uall`, `git diff` hash)."""
    wt = str(Path(worktree_path).expanduser().resolve())
    head_sha = git_resolve_ref_sha(wt, "HEAD") or ""
    st_res = exec_cmd(["git", "status", "--porcelain", "-uall"], cwd=wt, timeout_sec=10.0)
    diff_res = exec_cmd(["git", "diff", "--no-ext-diff"], cwd=wt, timeout_sec=15.0)
    status_text = str(st_res.get("stdout") or "")
    diff_hash = hashlib.sha256(str(diff_res.get("stdout") or "").encode("utf-8")).hexdigest()
    return {
        "head_sha": head_sha,
        "status_porcelain": status_text,
        "diff_sha256": diff_hash,
    }


def assert_worktree_unchanged(
    worktree_path: Path | str,
    before_snap: Mapping[str, Any],
    label: str = "read-only-turn",
) -> Dict[str, Any]:
    """Layer 3 integrity gate: rolls back stray mutations and raises `ReadOnlyViolationError` on any diff."""
    after = snapshot_worktree_integrity(worktree_path)
    changed = (
        after["head_sha"] != before_snap.get("head_sha")
        or after["status_porcelain"] != before_snap.get("status_porcelain")
        or after["diff_sha256"] != before_snap.get("diff_sha256")
    )
    if changed:
        wt = str(Path(worktree_path).expanduser().resolve())
        if before_snap.get("head_sha"):
            exec_cmd(["git", "reset", "--hard", str(before_snap["head_sha"])], cwd=wt, timeout_sec=15.0)
            exec_cmd(["git", "clean", "-fd"], cwd=wt, timeout_sec=15.0)
        raise ReadOnlyViolationError(
            f"Read-only integrity violation in '{label}': worktree was mutated during a read-only turn!",
            label=label,
            before_snapshot=dict(before_snap),
            after_snapshot=after,
        )
    return {"ok": True}


def derive_deterministic_judge_summary(
    verdict: Mapping[str, Any],
    holdout_checklist: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministic Python anti-sycophancy derivation of `overall_passed` & defect counts."""
    del holdout_checklist
    dims = list(verdict.get("dimensions") or ())
    holdouts = list(verdict.get("holdout_results") or ())
    audit = verdict.get("anti_shortcut_audit") if isinstance(verdict.get("anti_shortcut_audit"), Mapping) else {}
    findings = list(verdict.get("blocking_findings") or ())

    block_dims = [d for d in dims if d.get("verdict") == "BLOCK"]
    insuff_dims = [d for d in dims if d.get("verdict") == "INSUFFICIENT_EVIDENCE"]
    failed_holdouts = [h for h in holdouts if h.get("verdict") in ("BLOCK", "INSUFFICIENT_EVIDENCE")]
    passed_holdout_ids = [str(h.get("holdout_id")) for h in holdouts if h.get("verdict") == "PASS" and h.get("holdout_id")]

    anti_shortcut_breach = not (
        bool(audit.get("quality_md_intact", True))
        and bool(audit.get("tests_unweakened", True))
        and bool(audit.get("no_stubbed_controls_or_fake_data", True))
    )
    block_count = len(block_dims) + sum(1 for h in holdouts if h.get("verdict") == "BLOCK")
    insuff_count = len(insuff_dims) + sum(1 for h in holdouts if h.get("verdict") == "INSUFFICIENT_EVIDENCE")
    hard_defect_count = block_count + insuff_count + (1 if anti_shortcut_breach else 0)

    overall_passed = bool(
        hard_defect_count == 0
        and len(failed_holdouts) == 0
        and len(findings) == 0
        and not anti_shortcut_breach
    )
    if overall_passed:
        overall_verdict = "PASS"
    elif block_count > 0 or anti_shortcut_breach or len(findings) > 0 and insuff_count == 0:
        overall_verdict = "BLOCK"
    else:
        overall_verdict = "INSUFFICIENT_EVIDENCE"

    out = dict(verdict)
    out["derived"] = {
        "overall_passed": overall_passed,
        "overall_verdict": overall_verdict,
        "hard_defect_count": hard_defect_count,
        "block_count": block_count,
        "insufficient_count": insuff_count,
        "failed_holdout_count": len(failed_holdouts),
        "anti_shortcut_breach": anti_shortcut_breach,
        "passed_holdout_ids": passed_holdout_ids,
    }
    return out


def build_insufficient_evidence_verdict(
    *,
    quality_tier: str = "production",
    reason: str,
    holdout_checklist: Optional[Mapping[str, Any]] = None,
    location: str = "stage-b-live-capture",
) -> Dict[str, Any]:
    """Deterministic `INSUFFICIENT_EVIDENCE` verdict emitted when capture is incomplete or Judge times out."""
    tier = "prototype" if str(quality_tier).lower() == "prototype" else "production"
    dims = [
        {
            "dimension": dim,
            "evidence_summary": f"Insufficient live evidence: {reason}",
            "rationale": reason,
            "verdict": "INSUFFICIENT_EVIDENCE" if dim == "live_proof_and_real_states" else "INSUFFICIENT_EVIDENCE",
        }
        for dim in UNIVERSAL_QUALITY_DIMENSIONS
    ]
    scenarios = list((holdout_checklist or {}).get("holdout_scenarios") or ())
    holdout_results = [
        {
            "holdout_id": str(sc.get("id") or f"H{i + 1}"),
            "observed_evidence": f"Not verified due to incomplete capture: {reason}",
            "verdict": "INSUFFICIENT_EVIDENCE",
        }
        for i, sc in enumerate(scenarios)
    ]
    blocking = [
        {
            "id": f"BF-INSUFF-{idx + 1}",
            "dimension": dim,
            "holdout_id": None,
            "location": location,
            "observed_failure": reason,
            "user_impact": "Live verification proof is missing; build cannot be waved through as PASS.",
            "required_fix": "Restore live evidence capture / runtime verification and re-evaluate.",
        }
        for idx, dim in enumerate(UNIVERSAL_QUALITY_DIMENSIONS)
    ]
    raw = {
        "rationale_before_verdict": f"Deterministic fail-closed INSUFFICIENT_EVIDENCE: {reason}",
        "quality_tier_evaluated": tier,
        "dimensions": dims,
        "holdout_results": holdout_results,
        "anti_shortcut_audit": {
            "quality_md_intact": True,
            "tests_unweakened": True,
            "no_stubbed_controls_or_fake_data": True,
            "notes": f"Capture incomplete before full audit: {reason}",
        },
        "blocking_findings": blocking,
        "nits": [],
        "newly_discovered_regression_checks": [],
        "recommended_strategy": "refine",
        "skills_consulted": [],
    }
    return derive_deterministic_judge_summary(raw, holdout_checklist=holdout_checklist)


_MEDIA_FILE_SUFFIXES = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".webm", ".mp4"}
)


def _build_text_only_judge_addendum(
    *,
    live_model: Optional[str],
    live_gpu: Optional[str],
    stage_b_result: Mapping[str, Any],
) -> str:
    """Builds transparent Text-Only Live-Evidence Mode prompt instructions for Stage C Judge."""
    model_desc = str(live_model or "active-colab-model")
    gpu_desc = f" ({live_gpu})" if live_gpu else ""
    holdout_exec = list(stage_b_result.get("holdout_execution_results") or ())
    h_pass = sum(
        1 for item in holdout_exec if isinstance(item, Mapping) and str(item.get("status") or "").upper() == "PASS"
    )
    h_fail = len(holdout_exec) - h_pass
    vb = stage_b_result.get("visual_bundle") if isinstance(stage_b_result.get("visual_bundle"), Mapping) else {}
    overflow_px = vb.get("mobile_overflow_px")
    broken_imgs = vb.get("broken_images") if isinstance(vb.get("broken_images"), list) else []
    console_errs = vb.get("console_errors") if isinstance(vb.get("console_errors"), list) else []
    page_errs = vb.get("page_errors") if isinstance(vb.get("page_errors"), list) else []
    failed_reqs = vb.get("failed_requests") if isinstance(vb.get("failed_requests"), list) else []
    blank_flag = vb.get("blank_or_solid_screen")
    frozen_flag = vb.get("video_frozen")

    lines = [
        "",
        "## Text-Only Live-Evidence Mode (Live Colab Endpoint: `vision: false`)",
        f"- **vision_mode:** `text_only_live_evidence` | **pixel_inspection_performed:** `false`",
        f"- **Live Endpoint:** `{model_desc}`{gpu_desc} reports `vision: false` / `input_modalities: [\"text\"]`.",
        "- **Zero Image Attachments:** `0` image files are attached to this turn. Captured screenshots remain saved on disk strictly for human review — **do NOT attempt to read `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, or `.webm` files.**",
        "- **Evaluation Rules:**",
        "  1. **Do NOT emit `INSUFFICIENT_EVIDENCE` or `BLOCK` solely because pixel-level screenshot inspection was skipped.**",
        "  2. Judge all quality dimensions and hidden holdouts strictly from Stage A and Stage B's structured live runtime artifacts:",
        "     - `stage-a.json` & git diff (`diff_patch_path`),",
        "     - `stage-b.json` (Playwright `holdout_execution_results` `PASS`/`FAIL`, `visual_bundle.interactive_controls`, `visual_bundle.mobile_overflow_px`, `visual_bundle.broken_images`),",
        "     - `console-network-telemetry.json` (console errors, uncaught `pageerror`, failed requests, HTTP 4xx-5xx),",
        "     - `blank-frozen-report.json` (deterministic `ffmpeg` desktop/mobile blank/solid screen & frozen-video checks, overflow, broken `<img>` inventory),",
        "     - `desktop-aria-snapshot.json` and `mobile-aria-snapshot.json` (live accessibility DOM trees).",
        "  3. Still strictly `BLOCK` any real failure evidenced in those live artifacts (failing holdout steps, console/pageerror/HTTP 4xx-5xx errors, blank/solid/frozen screen flagged by `ffmpeg`, broken `<img>` elements, `mobile_overflow_px > 0`, stubbed controls, missing tests, or `QUALITY.md` edits).",
        "  4. Explicitly state in `rationale_before_verdict` that evaluation ran in Text-Only Live-Evidence Mode (`pixel_inspection_performed: false`).",
        f"- **Stage B Snapshot Summary:** holdouts={h_pass} PASS / {h_fail} FAIL, console_errors={len(console_errs)}, page_errors={len(page_errs)}, failed_requests={len(failed_reqs)}, broken_images={len(broken_imgs)}, mobile_overflow_px={overflow_px}, blank_or_solid_screen={blank_flag}, video_frozen={frozen_flag}.",
        "",
    ]
    return "\n".join(lines)


def _collect_gui_image_evidence(stage_b_result: Mapping[str, Any]) -> List[str]:
    vb = stage_b_result.get("visual_bundle") if isinstance(stage_b_result.get("visual_bundle"), Mapping) else {}
    imgs: List[str] = []
    for k in ("desktop_before_path", "desktop_after_path", "mobile_before_path", "mobile_after_path"):
        p = vb.get(k)
        if isinstance(p, str) and p.strip() and Path(p).is_file():
            imgs.append(p)
    for sp in vb.get("keyframe_strip_paths") or ():
        if isinstance(sp, str) and sp.strip() and Path(sp).is_file():
            imgs.append(sp)
    return imgs


def run_stage_c_satisfaction_judge(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    spec_path: Path | str,
    triage: Optional[Mapping[str, Any]] = None,
    holdout_checklist: Mapping[str, Any],
    holdout_path: Path | str,
    stage_a_result: Mapping[str, Any],
    stage_b_result: Mapping[str, Any],
    prior_rounds_summary: Sequence[Mapping[str, Any]] = (),
    round_dir: Path | str,
    round_num: int,
    max_rounds: int,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs the 3-layer read-only Stage C Satisfaction Judge against Stage A/B evidence and hidden holdouts."""
    del triage
    throw_if_operational_interruption(cancel_event)
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_round = Path(round_dir).expanduser().resolve()
    ensure_dir_cached(eff_round)

    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}
    tier = str(parsed_qc.get("quality_tier") or "production")
    verdict_path = eff_round / "judge-verdict.json"
    iface = str(repo.get("interface_type") or "cli").lower()

    dispatch = resolve_role_dispatch_target(
        role="satisfaction-judge",
        settings=settings,
        repo=repo,
        default_agy_model="gemini-4-neon-xhigh",
        requires_vision=(iface == "gui"),
        cancel_event=cancel_event,
        env=env,
        active_session=active_session,
    )
    text_only_gui = bool(
        iface == "gui"
        and dispatch.get("provider") == "platodoom-colab"
        and not dispatch.get("enable_vision")
    )

    # Fail closed immediately if Stage B capture did not complete (never wave through as PASS)
    if not bool(stage_b_result.get("capture_complete")):
        early_vision_mode = (
            "text_only_live_evidence"
            if text_only_gui
            else ("not_applicable" if iface != "gui" else "native_multimodal")
        )
        insuff = build_insufficient_evidence_verdict(
            quality_tier=tier,
            reason=str(stage_b_result.get("failure_reason") or "Stage B live capture incomplete"),
            holdout_checklist=holdout_checklist,
        )
        insuff["vision_mode"] = early_vision_mode
        insuff["pixel_inspection_performed"] = False
        insuff["live_model"] = dispatch.get("live_model")
        insuff["live_gpu"] = dispatch.get("live_gpu")
        write_atomic_json(verdict_path, insuff, fsync_dir=False, mode=0o600)
        return {
            "verdict": insuff,
            "verdict_path": str(verdict_path),
            "conversation_id": None,
            "provider": None,
            "model_used": None,
            "routed_from": None,
            "session_dir": None,
            "repaired": False,
            "timed_out": False,
            "vision_mode": early_vision_mode,
            "pixel_inspection_performed": False,
            "live_model": dispatch.get("live_model"),
            "live_gpu": dispatch.get("live_gpu"),
            "duration_ms": int((time.monotonic() - t0) * 1000),
        }

    prior_path = eff_round / "prior-rounds-summary.json"
    write_atomic_json(prior_path, {"rounds": list(prior_rounds_summary or ())}, fsync_dir=False, mode=0o600)

    ev_dir = Path(str(stage_b_result.get("evidence_dir") or eff_round / "evidence"))
    ev_files = sorted(str(p) for p in ev_dir.rglob("*") if p.is_file()) if ev_dir.is_dir() else []
    image_paths = _collect_gui_image_evidence(stage_b_result)

    if text_only_gui:
        requires_vision = False
        dispatch_image_paths: List[str] = []
        prompt_ev_files = [f for f in ev_files if Path(f).suffix.lower() not in _MEDIA_FILE_SUFFIXES]
        vision_mode = "text_only_live_evidence"
        pixel_inspection_performed = False
    elif iface == "gui" and len(image_paths) > 0:
        requires_vision = True
        dispatch_image_paths = image_paths
        prompt_ev_files = ev_files
        vision_mode = "native_multimodal"
        pixel_inspection_performed = True
    else:
        requires_vision = False
        dispatch_image_paths = []
        prompt_ev_files = ev_files
        vision_mode = "not_applicable"
        pixel_inspection_performed = False

    expected_hids = [
        str(sc.get("id")) for sc in (holdout_checklist.get("holdout_scenarios") or ()) if isinstance(sc, Mapping) and sc.get("id")
    ]

    template = load_control_plane_prompt("satisfaction-judge", paths=eff_paths)
    prompt = render_prompt_template(
        template,
        {
            "REPO_ID": str(repo.get("id") or "repo"),
            "REPO_SLUG": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
            "INTERFACE_TYPE": iface,
            "WORKTREE_PATH": str(eff_wt),
            "SPEC_PATH": str(spec_path),
            "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
            "QUALITY_TIER": tier,
            "HOLDOUT_PATH": str(holdout_path),
            "STAGE_A_JSON_PATH": str(eff_round / "stage-a.json"),
            "STAGE_B_JSON_PATH": str(eff_round / "stage-b.json"),
            "EVIDENCE_DIR": str(ev_dir),
            "EVIDENCE_FILES_LIST": "\n".join(f"- {f}" for f in prompt_ev_files) or "(none)",
            "PRIOR_ROUNDS_SUMMARY_PATH": str(prior_path),
            "ROUND": str(round_num),
            "MAX_ROUNDS": str(max_rounds),
        },
    )
    if text_only_gui:
        prompt = prompt.rstrip() + "\n" + _build_text_only_judge_addendum(
            live_model=dispatch.get("live_model"),
            live_gpu=dispatch.get("live_gpu"),
            stage_b_result=stage_b_result,
        )

    before_snap = snapshot_worktree_integrity(eff_wt)
    try:
        res = run_structured_control_plane_turn(
            prompt=prompt,
            model="gemini-4-neon-xhigh",
            role="satisfaction-judge",
            settings=settings,
            repo=repo,
            requires_vision=requires_vision,
            image_paths=dispatch_image_paths,
            schema_obj=build_satisfaction_judge_json_schema(),
            validate_fn=lambda raw: validate_satisfaction_judge_verdict(raw, expected_holdout_ids=expected_hids),
            add_dirs=(eff_wt, eff_round, Path(holdout_path).parent),
            cwd=eff_wt,
            run_dir=eff_round,
            allowed_mcp_servers=(),
            read_only=True,
            deny_shell=True,
            fail_on_read_only_violation=True,
            cancel_event=cancel_event,
            active_session=active_session,
            env=env,
            logger=logger,
            label=f"satisfaction-judge-r{round_num}",
        )
    except PlatodoomRunnerError:
        # NEVER swallow Colab outages, mismatches, vision boundaries, or context overflows!
        raise
    finally:
        assert_worktree_unchanged(eff_wt, before_snap, label=f"satisfaction-judge-r{round_num}")

    derived = derive_deterministic_judge_summary(res["parsed"], holdout_checklist=holdout_checklist)
    live_model = res.get("live_model") or dispatch.get("live_model") or res.get("model_used")
    live_gpu = res.get("live_gpu") if res.get("live_gpu") is not None else dispatch.get("live_gpu")
    derived["vision_mode"] = vision_mode
    derived["pixel_inspection_performed"] = pixel_inspection_performed
    derived["live_model"] = live_model
    derived["live_gpu"] = live_gpu
    write_atomic_json(verdict_path, derived, fsync_dir=False, mode=0o600)

    return {
        "verdict": derived,
        "verdict_path": str(verdict_path),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "routed_from": res.get("routed_from"),
        "session_dir": res.get("session_dir"),
        "repaired": bool(res.get("repaired")),
        "timed_out": False,
        "vision_mode": vision_mode,
        "pixel_inspection_performed": pixel_inspection_performed,
        "live_model": live_model,
        "live_gpu": live_gpu,
        "duration_ms": int((time.monotonic() - t0) * 1000),
    }


def run_order_swapped_pairwise_comparison(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    spec_path: Path | str,
    holdout_checklist: Mapping[str, Any],
    holdout_path: Path | str,
    current_best: Mapping[str, Any],
    candidate: Mapping[str, Any],
    round_dir: Path | str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Blinded 2-pass swapped Pairwise tournament (`A=best,B=cand` and `A=cand,B=best`).

    Promotes `candidate` ONLY when BOTH passes consistently prefer `candidate` (eliminates position bias).
    """
    del holdout_checklist
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_round = Path(round_dir).expanduser().resolve()
    ensure_dir_cached(eff_round)

    best_manifest = eff_round / "pairwise-option-best.json"
    cand_manifest = eff_round / "pairwise-option-cand.json"
    write_atomic_json(
        best_manifest,
        {
            "option_role": "blinded-candidate",
            "verdict_summary": current_best.get("judge_verdict", {}).get("derived"),
            "blocking_findings": current_best.get("judge_verdict", {}).get("blocking_findings"),
            "evidence_dir": current_best.get("evidence_dir"),
        },
        fsync_dir=False,
        mode=0o600,
    )
    write_atomic_json(
        cand_manifest,
        {
            "option_role": "blinded-candidate",
            "verdict_summary": candidate.get("judge_verdict", {}).get("derived"),
            "blocking_findings": candidate.get("judge_verdict", {}).get("blocking_findings"),
            "evidence_dir": candidate.get("evidence_dir"),
        },
        fsync_dir=False,
        mode=0o600,
    )

    template = load_control_plane_prompt("judge-pairwise", paths=eff_paths)
    iface = str(repo.get("interface_type") or "cli").lower()

    def _run_pass(pass_label: str, opt_a_path: Path, opt_b_path: Path) -> Dict[str, Any]:
        prompt = render_prompt_template(
            template,
            {
                "REPO_ID": str(repo.get("id") or "repo"),
                "INTERFACE_TYPE": iface,
                "SPEC_PATH": str(spec_path),
                "QUALITY_MD_PATH": str(quality_contract.get("quality_path") or eff_wt / "QUALITY.md"),
                "HOLDOUT_PATH": str(holdout_path),
                "OPTION_A_MANIFEST_PATH": str(opt_a_path),
                "OPTION_B_MANIFEST_PATH": str(opt_b_path),
                "PASS_LABEL": pass_label,
            },
        )
        before_snap = snapshot_worktree_integrity(eff_wt)
        try:
            return run_structured_control_plane_turn(
                prompt=prompt,
                model="gemini-4-neon-xhigh",
                role="judge-pairwise",
                settings=settings,
                repo=repo,
                requires_vision=False,
                schema_obj=build_pairwise_comparison_json_schema(),
                validate_fn=validate_pairwise_comparison_verdict,
                add_dirs=(eff_wt, eff_round, Path(holdout_path).parent),
                cwd=eff_wt,
                run_dir=eff_round,
                allowed_mcp_servers=(),
                read_only=True,
                deny_shell=True,
                fail_on_read_only_violation=True,
                cancel_event=cancel_event,
                active_session=active_session,
                env=env,
                logger=logger,
                label=f"judge-pairwise-{pass_label}",
            )
        finally:
            assert_worktree_unchanged(eff_wt, before_snap, label=f"judge-pairwise-{pass_label}")

    # Pass 1: A = current_best, B = candidate -> candidate wins if winner == "B"
    p1 = _run_pass("pass1-best-vs-cand", best_manifest, cand_manifest)
    # Pass 2 (swapped): A = candidate, B = current_best -> candidate wins if winner == "A"
    p2 = _run_pass("pass2-cand-vs-best", cand_manifest, best_manifest)

    w1 = p1["parsed"]["winner"]
    w2 = p2["parsed"]["winner"]
    promote = bool(w1 == "B" and w2 == "A")
    if promote:
        reason = f"Consistent candidate win across swapped passes (pass1={w1}, pass2={w2})"
    elif w1 == "A" and w2 == "B":
        reason = f"Consistent incumbent win across swapped passes (pass1={w1}, pass2={w2})"
    else:
        reason = f"Inconsistent or tied swapped pairwise comparison (pass1={w1}, pass2={w2}); keeping incumbent"

    out = {
        "promote_candidate": promote,
        "decision_reason": reason,
        "pass1": p1["parsed"],
        "pass2": p2["parsed"],
        "conversation_ids": [c for c in (p1.get("conversation_id"), p2.get("conversation_id")) if c],
        "session_dirs": [s for s in (p1.get("session_dir"), p2.get("session_dir")) if s],
    }
    write_atomic_json(eff_round / "pairwise-verdict.json", out, fsync_dir=False, mode=0o600)
    return out
