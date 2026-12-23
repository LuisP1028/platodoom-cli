"""Deterministic per-round Evaluation Cascade: Stage A fast gate, Stage B live proof & inline `probe-binder`.

Stage A (`0` LLM, `0` browser, `< 200 MiB`):
  1. `verify_quality_contract_immutable` (`QUALITY.md` SHA-256 + git status)
  2. `assert_no_holdout_leak_in_worktree`
  3. Stage 4 `engine_res.validation_passed` check
  4. Diff vs `quality_anchor_sha` + Golden-Test Diff Lock (`platodoom.rsi.diff_gen.inspect_golden_test_mutations`)
  5. `run_stage_a_fast_commands`

Stage B (Live Proof, `<= stage_b_timeout_seconds`, 1-browser mutex):
  - Verifies build freshness (`HEAD == stage_a.head_sha`)
  - GUI: boots app -> `capture_multi_viewport_evidence` -> optional read-only `probe-binder` -> guaranteed `-pgid` teardown
  - CLI: `run_cli_live_probes` -> optional read-only `probe-binder` (`0` Chromium launches)
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    build_probe_binding_json_schema,
    validate_probe_binding_plan,
)
from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.afk.git_stacking import is_factory_scratch_path
from platodoom.afk.gui_runtime import (
    run_cli_live_probes,
    run_stage_a_fast_commands,
    start_and_wait_for_app,
)
from platodoom.afk.holdout_checklist import (
    assert_no_holdout_leak_in_worktree,
)
from platodoom.afk.llm_runner import run_structured_control_plane_turn
from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.process_groups import teardown_process_group
from platodoom.afk.quality_contract import (
    QualityContractTamperedError,
    verify_quality_contract_immutable,
)
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.visual_evidence import capture_multi_viewport_evidence
from platodoom.rsi.diff_gen import inspect_golden_test_mutations
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json
from platodoom.rsi.git_gh import exec_cmd


def run_stage_a_fast_gate(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    holdout_path: Path | str,
    holdout_id: Optional[str] = None,
    engine_res: Mapping[str, Any],
    triage: Optional[Mapping[str, Any]] = None,
    run_dir: Path | str,
    round_dir: Path | str,
    round_run_id: str,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes Stage A deterministic checks (`0` LLM, `0` browser) and persists `round_dir/stage-a.json`."""
    del run_dir
    throw_if_operational_interruption(cancel_event)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_round = Path(round_dir).expanduser().resolve()
    ensure_dir_cached(eff_round)
    eff_paths = paths or resolve_afk_paths()
    anchor_sha = str(quality_contract.get("quality_anchor_sha") or "")
    head_sha = git_resolve_ref_sha(eff_wt, "HEAD") or ""

    def _finish(result: Dict[str, Any]) -> Dict[str, Any]:
        write_atomic_json(eff_round / "stage-a.json", result, fsync_dir=False, mode=0o600)
        return result

    # 1. Operator-owned QUALITY.md immutability check
    try:
        verify_quality_contract_immutable(
            eff_wt,
            str(quality_contract.get("sha256") or ""),
            str(quality_contract.get("quality_rel_path") or "QUALITY.md"),
        )
    except QualityContractTamperedError as exc:
        return _finish(
            {
                "passed": False,
                "head_sha": head_sha,
                "changed_project_files": [],
                "diff_patch_path": None,
                "golden_test_report": {"eroded": False, "violations": []},
                "commands_result": None,
                "build_completed_at_ms": int(time.time() * 1000),
                "failure_stage": "quality_md_immutability",
                "failure_reason": str(exc),
                "failing_output": str(exc),
            }
        )

    # 2. Hidden holdout leak scan
    leak = assert_no_holdout_leak_in_worktree(
        eff_wt,
        holdout_path=holdout_path,
        holdout_id=holdout_id,
        base_sha=anchor_sha or None,
        paths=eff_paths,
    )
    if not leak["ok"]:
        return _finish(
            {
                "passed": False,
                "head_sha": head_sha,
                "changed_project_files": [],
                "diff_patch_path": None,
                "golden_test_report": {"eroded": False, "violations": []},
                "commands_result": None,
                "build_completed_at_ms": int(time.time() * 1000),
                "failure_stage": "holdout_leak_check",
                "failure_reason": leak["reason"],
                "failing_output": str(leak["leaking_paths"]),
            }
        )

    # 3. Stage 4 Sandcastle validation gate (fail-closed)
    if not bool(engine_res.get("validation_passed")):
        return _finish(
            {
                "passed": False,
                "head_sha": head_sha,
                "changed_project_files": [],
                "diff_patch_path": None,
                "golden_test_report": {"eroded": False, "violations": []},
                "commands_result": None,
                "build_completed_at_ms": int(time.time() * 1000),
                "failure_stage": "stage4_validation",
                "failure_reason": f"Stage 4 validation did not pass (status={engine_res.get('validation_status')})",
                "failing_output": str(engine_res.get("validation_summary") or "")[:4000],
            }
        )

    # 4. Compute diff vs quality_anchor_sha + Golden-Test Diff Lock
    diff_range = f"{anchor_sha}..HEAD" if anchor_sha else "HEAD~1..HEAD"
    names_res = exec_cmd(["git", "diff", "--name-only", diff_range], cwd=str(eff_wt), timeout_sec=15.0)
    all_changed = [ln.strip() for ln in str(names_res.get("stdout") or "").splitlines() if ln.strip()]
    changed_project_files = [
        f
        for f in all_changed
        if not is_factory_scratch_path(
            f, turn_run_ids=[*turn_run_ids, round_run_id], internal_spec_rel_paths=internal_spec_rel_paths
        )
    ]

    patch_res = exec_cmd(["git", "diff", "--no-ext-diff", diff_range], cwd=str(eff_wt), timeout_sec=20.0)
    patch_text = str(patch_res.get("stdout") or "")
    diff_patch_path = eff_round / "round-diff.patch"
    write_atomic(diff_patch_path, patch_text, mode=0o600)

    golden = inspect_golden_test_mutations(patch_text)
    allow_tm = bool((triage or {}).get("allow_test_modification"))
    if golden["eroded"] and not allow_tm:
        return _finish(
            {
                "passed": False,
                "head_sha": head_sha,
                "changed_project_files": changed_project_files,
                "diff_patch_path": str(diff_patch_path),
                "golden_test_report": golden,
                "commands_result": None,
                "build_completed_at_ms": int(time.time() * 1000),
                "failure_stage": "golden_test_diff_lock",
                "failure_reason": f"Golden-Test Diff Lock blocked test erosion: {'; '.join(golden['violations'])}",
                "failing_output": "\n".join(golden["violations"]),
            }
        )

    # 5. Deterministic build/check/lint/unit commands
    cmd_res = run_stage_a_fast_commands(
        repo=repo,
        worktree_path=eff_wt,
        quality_contract=quality_contract,
        run_dir=eff_round,
        turn_id=round_run_id,
        cancel_event=cancel_event,
        paths=eff_paths,
        logger=logger,
    )

    return _finish(
        {
            "passed": bool(cmd_res["passed"]),
            "head_sha": head_sha,
            "changed_project_files": changed_project_files,
            "diff_patch_path": str(diff_patch_path),
            "golden_test_report": golden,
            "commands_result": cmd_res,
            "build_completed_at_ms": cmd_res["build_completed_at_ms"],
            "failure_stage": cmd_res["failure_stage"],
            "failure_reason": cmd_res["failure_reason"],
            "failing_output": cmd_res["failing_output"],
        }
    )


def bind_unmatched_holdout_probes(
    *,
    repo: Mapping[str, Any],
    holdout_checklist: Mapping[str, Any],
    unmatched_scenarios: Sequence[Mapping[str, Any]],
    live_surface_snapshot: Mapping[str, Any],
    round_dir: Path | str,
    round_run_id: str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Inline read-only `probe-binder` role binding unmatched holdout intents to live DOM/CLI surfaces."""
    del holdout_checklist, round_run_id
    if not unmatched_scenarios:
        return {"bindings": [], "conversation_id": None}

    throw_if_operational_interruption(cancel_event)
    eff_round = Path(round_dir).expanduser().resolve()
    ensure_dir_cached(eff_round)
    iface = str(repo.get("interface_type") or "cli").lower()

    prompt = "\n".join(
        [
            "You are the PlatoDoom AFK Factory `probe-binder` role (strictly read-only).",
            f"Target repo: {repo.get('id')} (interface_type={iface})",
            "Map each unmatched holdout scenario onto concrete executable `gui_steps` or `cli_commands`",
            "using ONLY controls / CLI flags actually observed in the live surface snapshot below.",
            "NEVER weaken expected outcomes. Mark `executable=false` with a clear `reason` if a scenario cannot be executed.",
            "",
            "### Unmatched Holdout Scenarios",
            f"```json\n{json.dumps(list(unmatched_scenarios), indent=2, ensure_ascii=False)}\n```",
            "",
            "### Observed Live Surface Snapshot",
            f"```json\n{json.dumps(dict(live_surface_snapshot), indent=2, ensure_ascii=False)[:12000]}\n```",
        ]
    )

    res = run_structured_control_plane_turn(
        prompt=prompt,
        model="gemini-4-neon-high",
        role="probe-binder",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=build_probe_binding_json_schema(),
        validate_fn=validate_probe_binding_plan,
        add_dirs=(eff_round,),
        cwd=eff_round,
        run_dir=eff_round,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=True,
        fail_on_read_only_violation=True,
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="probe-binder",
    )
    parsed = res["parsed"]
    write_atomic_json(eff_round / "probe-bindings.json", parsed, fsync_dir=False, mode=0o600)
    return {
        "bindings": list(parsed.get("bindings") or ()),
        "conversation_id": res.get("conversation_id"),
        "provider": res.get("provider"),
        "model_used": res.get("model_used"),
        "session_dir": res.get("session_dir"),
    }


def execute_gui_holdout_steps(
    page: Any,
    scenarios: Sequence[Mapping[str, Any]],
    *,
    capture_screenshot_fn: Optional[Callable[[str], Any]] = None,
    cancel_event: Optional[threading.Event] = None,
    logger: Any = None,
) -> List[Dict[str, Any]]:
    """Safely executes the 12 declarative `GUI_STEP_ACTIONS` against a live Playwright `page`."""
    outcomes: List[Dict[str, Any]] = []
    for sc in scenarios or ():
        throw_if_operational_interruption(cancel_event)
        hid = str(sc.get("id") or "H?")
        probe = sc.get("probe") if isinstance(sc.get("probe"), Mapping) else {}
        steps = probe.get("gui_steps") if isinstance(probe.get("gui_steps"), list) else []
        passed = True
        observed_notes: List[str] = []
        err_msg: Optional[str] = None
        shot_path: Optional[str] = None

        for s_idx, step in enumerate(steps):
            action = str(step.get("action") or "")
            role = step.get("role")
            name = step.get("name")
            target = step.get("target")
            value = step.get("value")
            try:
                if action == "goto":
                    page.goto(str(target or value or "/"), wait_until="networkidle", timeout=15000)
                elif action == "click_role":
                    loc = page.get_by_role(str(role or "button"), name=name) if name else page.get_by_role(str(role or "button")).first
                    loc.click(timeout=5000)
                elif action == "fill_label":
                    page.get_by_label(str(target or name or "")).fill(str(value or ""), timeout=5000)
                elif action == "fill_placeholder":
                    page.get_by_placeholder(str(target or name or "")).fill(str(value or ""), timeout=5000)
                elif action == "type":
                    page.keyboard.type(str(value or ""))
                elif action == "press":
                    page.keyboard.press(str(value or "Enter"))
                elif action == "select_option":
                    page.locator(str(target or "select")).first.select_option(str(value or ""), timeout=5000)
                elif action == "assert_visible_text":
                    loc = page.get_by_text(str(value or target or "")).first
                    loc.wait_for(state="visible", timeout=5000)
                elif action == "assert_not_visible":
                    loc = page.get_by_text(str(value or target or "")).first
                    if loc.is_visible():
                        raise AssertionError(f"Expected text '{value or target}' not to be visible")
                elif action == "reload":
                    page.reload(wait_until="networkidle", timeout=15000)
                elif action == "wait_settle":
                    ms = int(value) if (isinstance(value, str) and value.isdigit()) else 300
                    page.wait_for_timeout(min(ms, 5000))
                elif action == "screenshot":
                    fname = f"holdout-{hid}-step{s_idx + 1}.png"
                    if callable(capture_screenshot_fn):
                        capture_screenshot_fn(fname)
                        shot_path = fname
                observed_notes.append(f"step[{s_idx}] {action}: ok")
            except Exception as exc:
                passed = False
                err_msg = f"step[{s_idx}] {action} failed: {exc}"
                observed_notes.append(err_msg)
                if logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[stage-b] GUI holdout {hid} failed: {err_msg}")
                break

        outcomes.append(
            {
                "holdout_id": hid,
                "status": "PASS" if passed else "FAIL",
                "observed": "; ".join(observed_notes) or "no steps",
                "screenshot_path": shot_path,
                "error": err_msg,
            }
        )
    return outcomes


def run_stage_b_live_capture(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Mapping[str, Any],
    holdout_checklist: Mapping[str, Any],
    stage_a_result: Mapping[str, Any],
    round_dir: Path | str,
    round_run_id: str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes Stage B live runtime proof (`gui` or `cli`) with unconditional PGID/port teardown."""
    del quality_contract
    throw_if_operational_interruption(cancel_event)
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_wt = Path(worktree_path).expanduser().resolve()
    eff_round = Path(round_dir).expanduser().resolve()
    ev_dir = eff_round / "evidence"
    vid_dir = eff_round / "videos"
    ensure_dir_cached(ev_dir)
    ensure_dir_cached(vid_dir)

    def _finish(result: Dict[str, Any]) -> Dict[str, Any]:
        result["duration_ms"] = int((time.monotonic() - t0) * 1000)
        write_atomic_json(eff_round / "stage-b.json", result, fsync_dir=False, mode=0o600)
        return result

    # Verify build freshness: HEAD must match Stage A's verified SHA
    cur_sha = git_resolve_ref_sha(eff_wt, "HEAD") or ""
    expected_sha = str(stage_a_result.get("head_sha") or "")
    if expected_sha and cur_sha != expected_sha:
        return _finish(
            {
                "capture_complete": False,
                "evidence_dir": str(ev_dir),
                "visual_bundle": None,
                "cli_probe_results": None,
                "holdout_execution_results": [],
                "binder_conversation_id": None,
                "failure_reason": f"Build freshness violation: worktree HEAD ({cur_sha[:10]}) != Stage A SHA ({expected_sha[:10]})",
            }
        )

    iface = str(repo.get("interface_type") or "cli").lower()
    scenarios = list(holdout_checklist.get("holdout_scenarios") or ())
    binder_conv_id: Optional[str] = None

    if iface == "cli":
        cli_res = run_cli_live_probes(
            repo=repo,
            worktree_path=eff_wt,
            holdout_scenarios=scenarios,
            round_dir=eff_round,
            turn_id=round_run_id,
            cancel_event=cancel_event,
            paths=eff_paths,
            logger=logger,
        )
        all_results = list(cli_res["results"])
        unmatched = list(cli_res["unmatched_scenarios"])
        if unmatched and cli_res.get("cli_help_output"):
            try:
                bound = bind_unmatched_holdout_probes(
                    repo=repo,
                    holdout_checklist=holdout_checklist,
                    unmatched_scenarios=unmatched,
                    live_surface_snapshot={"cli_help_output": cli_res["cli_help_output"]},
                    round_dir=eff_round,
                    round_run_id=round_run_id,
                    settings=settings,
                    active_session=active_session,
                    cancel_event=cancel_event,
                    env=env,
                    logger=logger,
                )
                binder_conv_id = bound.get("conversation_id")
                bound_scenarios = []
                for b in bound.get("bindings") or ():
                    if b.get("executable") and b.get("cli_commands"):
                        bound_scenarios.append(
                            {
                                "id": b["holdout_id"],
                                "title": f"Bound CLI probe {b['holdout_id']}",
                                "applicable_surfaces": ["cli"],
                                "probe": {"kind": "cli_commands", "gui_steps": [], "cli_commands": b["cli_commands"]},
                            }
                        )
                if bound_scenarios:
                    re_res = run_cli_live_probes(
                        repo=repo,
                        worktree_path=eff_wt,
                        holdout_scenarios=bound_scenarios,
                        round_dir=eff_round,
                        turn_id=f"{round_run_id}-bound",
                        cancel_event=cancel_event,
                        paths=eff_paths,
                        logger=logger,
                    )
                    all_results.extend(re_res["results"])
            except Exception as exc:
                if logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[stage-b] probe-binder CLI warning: {exc}")

        return _finish(
            {
                "capture_complete": True,
                "evidence_dir": str(ev_dir),
                "visual_bundle": None,
                "cli_probe_results": {**cli_res, "results": all_results},
                "holdout_execution_results": all_results,
                "binder_conversation_id": binder_conv_id,
                "failure_reason": None,
            }
        )

    # GUI live capture path with guaranteed -pgid + port teardown in `finally`
    app_handle = None
    try:
        started = start_and_wait_for_app(
            repo,
            eff_wt,
            eff_round,
            cancel_event=cancel_event,
            turn_id=round_run_id,
            paths=eff_paths,
            logger=logger,
        )
        app_handle = started["handle"]
        visual_bundle = capture_multi_viewport_evidence(
            url=started["url"],
            evidence_dir=ev_dir,
            video_dir=vid_dir,
            holdout_scenarios=scenarios,
            execute_holdout_steps_fn=execute_gui_holdout_steps,
            cancel_event=cancel_event,
            env=env,
            logger=logger,
        )
        holdout_exec = list(visual_bundle.get("holdout_step_results") or ())
        unmatched_gui = list(visual_bundle.get("unmatched_scenarios") or ())
        if visual_bundle.get("capture_complete") and unmatched_gui and visual_bundle.get("interactive_controls"):
            try:
                bound = bind_unmatched_holdout_probes(
                    repo=repo,
                    holdout_checklist=holdout_checklist,
                    unmatched_scenarios=unmatched_gui,
                    live_surface_snapshot={"interactive_controls": visual_bundle["interactive_controls"]},
                    round_dir=eff_round,
                    round_run_id=round_run_id,
                    settings=settings,
                    active_session=active_session,
                    cancel_event=cancel_event,
                    env=env,
                    logger=logger,
                )
                binder_conv_id = bound.get("conversation_id")
            except Exception as exc:
                if logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[stage-b] probe-binder GUI warning: {exc}")

        return _finish(
            {
                "capture_complete": bool(visual_bundle.get("capture_complete")),
                "evidence_dir": str(ev_dir),
                "visual_bundle": visual_bundle,
                "cli_probe_results": None,
                "holdout_execution_results": holdout_exec,
                "binder_conversation_id": binder_conv_id,
                "failure_reason": visual_bundle.get("failure_reason"),
            }
        )
    except Exception as exc:
        throw_if_operational_interruption(cancel_event, exc)
        return _finish(
            {
                "capture_complete": False,
                "evidence_dir": str(ev_dir),
                "visual_bundle": None,
                "cli_probe_results": None,
                "holdout_execution_results": [],
                "binder_conversation_id": binder_conv_id,
                "failure_reason": f"Stage B live GUI boot/capture failed: {exc}",
            }
        )
    finally:
        if app_handle is not None:
            teardown_process_group(app_handle, grace_sec=3.0, pids_path=eff_paths.afk_runtime_pids_path)
