"""Branch sync, isolated turn worktree lifecycle, scratch/holdout stripping, and stacked PR delivery.

Supports BOTH remote GitHub repositories (fetch, rebase onto updated default branch, push,
cumulative Draft PR) AND local-only repositories (zero `origin` remote or `github_slug=None`)
cleanly without ever touching `main` / `default_branch` or committing factory scratch files.
"""

from __future__ import annotations

import os
import posixpath
import shutil
import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.afk.git_gh import (
    comment_issue,
    create_or_update_cumulative_pr,
    edit_issue_labels,
    fast_forward_or_merge_onto_branch,
    git_fetch_ref,
    git_has_remote,
    git_resolve_ref_sha,
    list_prs,
    rebase_onto_default_branch,
    reset_afk_branch_from_default,
)
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.rsi.diff_gen import inspect_golden_test_mutations
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic
from platodoom.rsi.git_gh import exec_cmd
from platodoom.rsi.secret_guard import assert_no_unredacted_secrets, redact_secrets_strict


class AfkStackingInvariantError(RuntimeError):
    """Fail-fast error raised when git stacking violates branch, scratch, holdout, or test invariants."""


_FORBIDDEN_SCRATCH_ROOTS: Tuple[str, ...] = (
    ".agents/",
    ".playwright-mcp/",
    ".sandcastle/",
    ".platodoom/",
)


def is_holdout_leak_path(rel_path: str) -> bool:
    clean = str(rel_path or "").strip().replace("\\", "/").lstrip("/")
    if not clean:
        return False
    low = clean.lower()
    base = posixpath.basename(low)
    return base in ("holdout-checklist.json", "holdout.json", ".holdout-checklist.json") or "/holdouts/" in f"/{low}"


def is_factory_scratch_path(
    rel_path: str,
    *,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
) -> bool:
    """Returns True for any AFK/Sandcastle scratch, session, holdout, or internal auto-spec file."""
    clean = posixpath.normpath(str(rel_path or "").strip().replace("\\", "/")).lstrip("/")
    if not clean or clean == ".":
        return False
    if is_holdout_leak_path(clean):
        return True
    for pref in _FORBIDDEN_SCRATCH_ROOTS:
        if clean == pref.rstrip("/") or clean.startswith(pref):
            return True
    for rid in turn_run_ids or ():
        r = str(rid or "").strip()
        if not r:
            continue
        for root in ("handoff", "wayfinder", "assets"):
            prefix = f"{root}/{r}"
            if clean == prefix or clean.startswith(f"{prefix}/"):
                return True
    norm_internal = {
        posixpath.normpath(str(p).strip().replace("\\", "/")).lstrip("/")
        for p in (internal_spec_rel_paths or ())
        if str(p or "").strip()
    }
    if clean in norm_internal:
        return True
    return False


def assert_no_factory_scratch_staged(
    worktree_path: Path | str,
    *,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
) -> List[str]:
    """Returns staged file paths; raises `AfkStackingInvariantError` if ANY scratch/holdout file is staged."""
    res = exec_cmd(["git", "diff", "--cached", "--name-only"], cwd=str(worktree_path), timeout_sec=10.0)
    staged = [ln.strip() for ln in str(res.get("stdout") or "").splitlines() if ln.strip()]
    bad = [
        p
        for p in staged
        if is_factory_scratch_path(
            p, turn_run_ids=turn_run_ids, internal_spec_rel_paths=internal_spec_rel_paths
        )
    ]
    if bad:
        raise AfkStackingInvariantError(
            f"Refusing to commit factory scratch/holdout artifacts: {', '.join(bad)}"
        )
    return staged


def sync_repo_afk_branch_before_turn(
    repo: Mapping[str, Any],
    settings: Optional[Mapping[str, Any]] = None,
    *,
    pr_lifecycle_events: Sequence[Mapping[str, Any]] = (),
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Synchronizes `<afk_branch>` safely before a turn without ever modifying host checkout or `main`."""
    del settings
    throw_if_operational_interruption(cancel_event)
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths())
    repo_id = str(repo.get("id") or "repo")
    repo_path = Path(str(repo["local_path"])).expanduser().resolve()
    default_branch = str(repo.get("default_branch") or "main").strip()
    afk_branch = str(repo.get("afk_branch") or "afk").strip()
    github_slug = str(repo.get("github_slug") or "").strip() or None

    if afk_branch == default_branch:
        raise AfkStackingInvariantError(
            f"Repo '{repo_id}' invariant breach: afk_branch ('{afk_branch}') MUST NOT equal default_branch ('{default_branch}')"
        )

    has_remote = git_has_remote(repo_path) and bool(github_slug)

    # Local-only repo path (zero network/gh calls!)
    if not has_remote:
        default_sha = git_resolve_ref_sha(repo_path, f"refs/heads/{default_branch}") or git_resolve_ref_sha(repo_path, "HEAD")
        if not default_sha:
            raise AfkStackingInvariantError(
                f"Local repo '{repo_id}' has no committed default branch '{default_branch}'"
            )
        afk_sha = git_resolve_ref_sha(repo_path, f"refs/heads/{afk_branch}")
        reset_from_default = False
        if not afk_sha:
            exec_cmd(["git", "update-ref", f"refs/heads/{afk_branch}", default_sha], cwd=str(repo_path), timeout_sec=10.0)
            afk_sha = default_sha
            reset_from_default = True
        return {
            "base_ref": f"refs/heads/{afk_branch}",
            "base_sha": afk_sha,
            "has_remote": False,
            "rebased": False,
            "conflict_blocked": False,
            "conflict_reason": None,
            "reset_from_default": reset_from_default,
            "pr_number": None,
            "pr_url": None,
        }

    # Remote GitHub repo path
    git_fetch_ref(repo_path, timeout_sec=30.0)
    pr_merged_or_closed = any(
        isinstance(ev, Mapping)
        and ev.get("repo_id") == repo_id
        and str(ev.get("action") or "").lower() in ("merged", "closed")
        for ev in (pr_lifecycle_events or ())
    )

    remote_afk_ref = f"refs/remotes/origin/{afk_branch}"
    remote_def_ref = f"refs/remotes/origin/{default_branch}"
    remote_afk_sha = git_resolve_ref_sha(repo_path, remote_afk_ref)
    remote_def_sha = git_resolve_ref_sha(repo_path, remote_def_ref) or git_resolve_ref_sha(repo_path, f"refs/heads/{default_branch}")
    if not remote_def_sha:
        raise AfkStackingInvariantError(f"Cannot resolve default branch '{default_branch}' in '{repo_path}'")

    open_pr: Optional[Dict[str, Any]] = None
    try:
        prs = list_prs(
            github_slug or "",
            state="open",
            head=afk_branch,
            base=default_branch,
            limit=3,
            gh_bin=eff_paths.gh_bin,
        )
        if prs:
            open_pr = prs[0]
    except Exception:
        open_pr = None

    if pr_merged_or_closed or not remote_afk_sha:
        reset_res = reset_afk_branch_from_default(
            repo_path=repo_path,
            afk_branch=afk_branch,
            default_branch=default_branch,
            push=True,
        )
        return {
            "base_ref": f"refs/heads/{afk_branch}",
            "base_sha": reset_res["base_sha"],
            "has_remote": True,
            "rebased": False,
            "conflict_blocked": False,
            "conflict_reason": None,
            "reset_from_default": True,
            "pr_number": open_pr.get("number") if open_pr else None,
            "pr_url": open_pr.get("url") if open_pr else None,
        }

    # Ensure local afk_branch points at remote afk sha and rebase onto origin/<default_branch> in isolated temp worktree
    exec_cmd(["git", "update-ref", f"refs/heads/{afk_branch}", remote_afk_sha], cwd=str(repo_path), timeout_sec=10.0)
    temp_wt = eff_paths.worktrees_dir / f"_sync-{repo_id}-{os.getpid()}"
    if temp_wt.exists():
        shutil.rmtree(temp_wt, ignore_errors=True)
    ensure_dir_cached(temp_wt.parent)

    rebased = False
    conflict_blocked = False
    conflict_reason: Optional[str] = None
    final_sha = remote_afk_sha

    try:
        wt_add = exec_cmd(
            ["git", "worktree", "add", "--detach", str(temp_wt), remote_afk_sha],
            cwd=str(repo_path),
            timeout_sec=20.0,
        )
        if wt_add.get("code") == 0:
            rb = rebase_onto_default_branch(worktree_path=temp_wt, base_ref=remote_def_sha)
            if rb["ok"]:
                new_sha = git_resolve_ref_sha(temp_wt, "HEAD") or remote_afk_sha
                if new_sha != remote_afk_sha:
                    exec_cmd(["git", "update-ref", f"refs/heads/{afk_branch}", new_sha], cwd=str(repo_path), timeout_sec=10.0)
                    exec_cmd(
                        ["git", "push", "--force-with-lease", "origin", f"{afk_branch}:{afk_branch}"],
                        cwd=str(repo_path),
                        timeout_sec=30.0,
                    )
                    rebased = True
                    final_sha = new_sha
            else:
                conflict_blocked = True
                conflict_reason = (
                    f"Rebase of '{afk_branch}' onto '{default_branch}' hit conflicts in: "
                    f"{', '.join(rb.get('conflict_files') or ['unknown'])}"
                )
                if open_pr and github_slug:
                    try:
                        comment_issue(
                            github_slug,
                            int(open_pr["number"]),
                            f"<!-- afk-factory-bot -->\nRebase conflict detected while syncing `{afk_branch}` onto `{default_branch}`:\n\n{conflict_reason}",
                            gh_bin=eff_paths.gh_bin,
                        )
                        edit_issue_labels(
                            github_slug,
                            int(open_pr["number"]),
                            add_labels=["afk:blocked"],
                            gh_bin=eff_paths.gh_bin,
                        )
                    except Exception:
                        pass
    finally:
        exec_cmd(["git", "worktree", "remove", "--force", str(temp_wt)], cwd=str(repo_path), timeout_sec=15.0)
        if temp_wt.exists():
            shutil.rmtree(temp_wt, ignore_errors=True)

    if logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[stacking] Synced {repo_id}:{afk_branch} (has_remote=True, rebased={rebased}, conflict={conflict_blocked})"
        )

    return {
        "base_ref": f"refs/heads/{afk_branch}",
        "base_sha": final_sha,
        "has_remote": True,
        "rebased": rebased,
        "conflict_blocked": conflict_blocked,
        "conflict_reason": conflict_reason,
        "reset_from_default": False,
        "pr_number": open_pr.get("number") if open_pr else None,
        "pr_url": open_pr.get("url") if open_pr else None,
    }


def provision_turn_worktree(
    repo: Mapping[str, Any],
    turn_id: str,
    base_ref: str,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Creates an isolated per-turn git worktree on branch `afk/turn-<turn_id>`."""
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths())
    repo_id = str(repo.get("id") or "repo")
    repo_path = Path(str(repo["local_path"])).expanduser().resolve()
    turn_branch = f"afk-turn/{turn_id}"
    wt_path = eff_paths.worktrees_dir / repo_id / turn_id

    if wt_path.exists():
        exec_cmd(["git", "worktree", "remove", "--force", str(wt_path)], cwd=str(repo_path), timeout_sec=15.0)
        shutil.rmtree(wt_path, ignore_errors=True)
    ensure_dir_cached(wt_path.parent)
    exec_cmd(["git", "branch", "-D", turn_branch], cwd=str(repo_path), timeout_sec=8.0)

    res = exec_cmd(
        ["git", "worktree", "add", "-b", turn_branch, str(wt_path), base_ref],
        cwd=str(repo_path),
        timeout_sec=25.0,
    )
    if res.get("code") != 0:
        raise AfkStackingInvariantError(
            f"Failed provisioning turn worktree at '{wt_path}' from '{base_ref}': {res.get('stderr') or res.get('stdout')}"
        )

    # Ensure git identity inside isolated worktree
    for k, v in (("user.name", "PlatoDoom AFK Factory"), ("user.email", "afk-factory@local.invalid")):
        chk = exec_cmd(["git", "config", "--get", k], cwd=str(wt_path), timeout_sec=5.0)
        if chk.get("code") != 0 or not str(chk.get("stdout") or "").strip():
            exec_cmd(["git", "config", k, v], cwd=str(wt_path), timeout_sec=5.0)

    # Symlink existing node_modules/.venv read-only for fast local verification when missing in worktree
    for deps_name in ("node_modules", ".venv"):
        host_deps = repo_path / deps_name
        wt_deps = wt_path / deps_name
        if host_deps.exists() and not wt_deps.exists():
            try:
                os.symlink(host_deps, wt_deps)
            except OSError:
                pass

    base_sha = git_resolve_ref_sha(wt_path, "HEAD") or ""
    return {
        "worktree_path": str(wt_path),
        "turn_branch": turn_branch,
        "base_sha": base_sha,
    }


def cleanup_turn_worktree(
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    turn_branch: Optional[str] = None,
) -> None:
    """Removes the ephemeral turn worktree and temporary turn branch cleanly."""
    repo_path = Path(str(repo["local_path"])).expanduser().resolve()
    wt = Path(worktree_path).expanduser().resolve()
    # Unlink convenience symlinks before worktree removal
    for deps_name in ("node_modules", ".venv"):
        sym = wt / deps_name
        if sym.is_symlink():
            try:
                sym.unlink()
            except OSError:
                pass
    exec_cmd(["git", "worktree", "remove", "--force", str(wt)], cwd=str(repo_path), timeout_sec=15.0)
    if wt.exists():
        shutil.rmtree(wt, ignore_errors=True)
    exec_cmd(["git", "worktree", "prune"], cwd=str(repo_path), timeout_sec=10.0)
    if turn_branch and (turn_branch.startswith("afk-turn/") or turn_branch.startswith("afk/turn-")):
        exec_cmd(["git", "branch", "-D", turn_branch], cwd=str(repo_path), timeout_sec=8.0)


def _archive_and_strip_scratch_from_staged(
    *,
    worktree_path: Path,
    run_dir: Path,
    turn_run_ids: Sequence[str],
    internal_spec_rel_paths: Sequence[str],
) -> None:
    archive_dir = run_dir / "sandcastle-artifacts"
    st_res = exec_cmd(["git", "diff", "--cached", "--name-only"], cwd=str(worktree_path), timeout_sec=10.0)
    staged = [ln.strip() for ln in str(st_res.get("stdout") or "").splitlines() if ln.strip()]
    for rel in staged:
        if not is_factory_scratch_path(
            rel, turn_run_ids=turn_run_ids, internal_spec_rel_paths=internal_spec_rel_paths
        ):
            continue
        src = worktree_path / rel
        if src.is_file():
            dst = archive_dir / rel
            ensure_dir_cached(dst.parent)
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass
        exec_cmd(["git", "rm", "-rf", "--cached", "--ignore-unmatch", "--", rel], cwd=str(worktree_path), timeout_sec=10.0)
        if src.exists():
            if src.is_dir():
                shutil.rmtree(src, ignore_errors=True)
            else:
                try:
                    src.unlink()
                except OSError:
                    pass


def _build_pr_body(
    *,
    turn_id: str,
    signal: Mapping[str, Any],
    triage: Optional[Mapping[str, Any]],
    satisfaction_summary: Optional[Mapping[str, Any]],
    staged_files: Sequence[str],
) -> str:
    title = str((triage or {}).get("task_brief", {}).get("title") or signal.get("summary") or turn_id)
    sat = satisfaction_summary or {}
    lines = [
        f"## PlatoDoom AFK Factory — Stacked Delivery (`{turn_id}`)",
        "",
        f"- **Task:** {title}",
        f"- **Signal:** `{signal.get('signal_id', turn_id)}` ({signal.get('source_type', 'unknown')})",
        f"- **Verification Status:** `{sat.get('final_status', 'PASS')}` (winning round {sat.get('winning_round', 1)}/{sat.get('total_rounds_run', 1)})",
        f"- **Files Delivered ({len(staged_files)}):** " + ", ".join(f"`{f}`" for f in list(staged_files)[:15]),
        "",
    ]
    if sat.get("dimension_breakdown"):
        lines.append("### Universal Quality Dimensions")
        for dim, verdict in (sat["dimension_breakdown"] or {}).items():
            lines.append(f"- `{dim}`: **{verdict}**")
        lines.append("")
    if sat.get("holdout_summary"):
        hs = sat["holdout_summary"]
        lines.append(
            f"### Hidden Holdouts\n- Passed: `{hs.get('passed', 0)}/{hs.get('total', 0)}` (failed: `{hs.get('failed', 0)}`)\n"
        )
    raw = "\n".join(lines)
    scrubbed, _ = redact_secrets_strict(raw)
    assert_no_unredacted_secrets(scrubbed, artifact_label=f"pr_body:{turn_id}")
    return scrubbed


def stack_verified_turn_and_update_pr(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    source_commit_sha: str,
    turn_id: str,
    signal: Mapping[str, Any],
    triage: Optional[Mapping[str, Any]] = None,
    visual_bundle: Optional[Mapping[str, Any]] = None,
    satisfaction_summary: Optional[Mapping[str, Any]] = None,
    settings: Optional[Mapping[str, Any]] = None,
    run_dir: Path | str,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Strips scratch/holdouts, re-checks Golden-Test Diff Lock, squashes onto `afk_branch`, and updates PR (or completes local-only)."""
    del visual_bundle, settings
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths())
    repo_id = str(repo.get("id") or "repo")
    repo_path = Path(str(repo["local_path"])).expanduser().resolve()
    default_branch = str(repo.get("default_branch") or "main").strip()
    afk_branch = str(repo.get("afk_branch") or "afk").strip()
    github_slug = str(repo.get("github_slug") or "").strip() or None
    eff_run_dir = Path(run_dir).expanduser().resolve()

    if afk_branch == default_branch:
        raise AfkStackingInvariantError(
            f"Refusing to stack onto default_branch '{default_branch}' (afk_branch must be separate)"
        )

    has_remote = git_has_remote(repo_path) and bool(github_slug)
    stack_wt = eff_paths.worktrees_dir / repo_id / f"stack-{turn_id}"
    if stack_wt.exists():
        exec_cmd(["git", "worktree", "remove", "--force", str(stack_wt)], cwd=str(repo_path), timeout_sec=15.0)
        shutil.rmtree(stack_wt, ignore_errors=True)
    ensure_dir_cached(stack_wt.parent)

    afk_sha = git_resolve_ref_sha(repo_path, f"refs/heads/{afk_branch}")
    if not afk_sha:
        def_sha = git_resolve_ref_sha(repo_path, f"refs/heads/{default_branch}") or git_resolve_ref_sha(repo_path, "HEAD")
        if not def_sha:
            raise AfkStackingInvariantError(f"Cannot resolve base commit for '{afk_branch}'")
        exec_cmd(["git", "update-ref", f"refs/heads/{afk_branch}", def_sha], cwd=str(repo_path), timeout_sec=10.0)
        afk_sha = def_sha

    try:
        # Checkout detached at afk_sha so we never collide if afk_branch is checked out anywhere
        add_res = exec_cmd(
            ["git", "worktree", "add", "--detach", str(stack_wt), afk_sha],
            cwd=str(repo_path),
            timeout_sec=20.0,
        )
        if add_res.get("code") != 0:
            raise AfkStackingInvariantError(
                f"Failed creating stacking worktree: {add_res.get('stderr') or add_res.get('stdout')}"
            )
        for k, v in (("user.name", "PlatoDoom AFK Factory"), ("user.email", "afk-factory@local.invalid")):
            chk = exec_cmd(["git", "config", "--get", k], cwd=str(stack_wt), timeout_sec=5.0)
            if chk.get("code") != 0 or not str(chk.get("stdout") or "").strip():
                exec_cmd(["git", "config", k, v], cwd=str(stack_wt), timeout_sec=5.0)

        sq_res = exec_cmd(["git", "merge", "--squash", source_commit_sha], cwd=str(stack_wt), timeout_sec=25.0)
        if sq_res.get("code") != 0:
            raise AfkStackingInvariantError(
                f"git merge --squash {source_commit_sha} onto {afk_branch} failed: {sq_res.get('stderr') or sq_res.get('stdout')}"
            )

        _archive_and_strip_scratch_from_staged(
            worktree_path=stack_wt,
            run_dir=eff_run_dir,
            turn_run_ids=turn_run_ids,
            internal_spec_rel_paths=internal_spec_rel_paths,
        )
        staged_files = assert_no_factory_scratch_staged(
            stack_wt,
            turn_run_ids=turn_run_ids,
            internal_spec_rel_paths=internal_spec_rel_paths,
        )
        if not staged_files:
            raise AfkStackingInvariantError(
                "Zero real project files remained staged after stripping factory scratch artifacts."
            )

        # Double-check Golden-Test Diff Lock on final staged patch
        patch_res = exec_cmd(["git", "diff", "--cached", "--no-ext-diff"], cwd=str(stack_wt), timeout_sec=15.0)
        patch_text = str(patch_res.get("stdout") or "")
        allow_tm = bool((triage or {}).get("allow_test_modification"))
        if not allow_tm:
            golden = inspect_golden_test_mutations(patch_text)
            if golden["eroded"]:
                raise AfkStackingInvariantError(
                    f"Golden-Test Diff Lock blocked stacking: {'; '.join(golden['violations'])}"
                )

        # Outbound secret canary check on staged patch
        assert_no_unredacted_secrets(patch_text, artifact_label=f"staged_patch:{turn_id}")

        brief_title = str((triage or {}).get("task_brief", {}).get("title") or signal.get("summary") or turn_id).strip()
        commit_msg = f"afk({turn_id}): {brief_title[:96]}"
        cm_res = exec_cmd(["git", "commit", "-m", commit_msg], cwd=str(stack_wt), timeout_sec=20.0)
        if cm_res.get("code") != 0:
            raise AfkStackingInvariantError(
                f"Failed committing stacked turn onto {afk_branch}: {cm_res.get('stderr') or cm_res.get('stdout')}"
            )
        stacked_sha = git_resolve_ref_sha(stack_wt, "HEAD")
        if not stacked_sha:
            raise AfkStackingInvariantError("Could not resolve stacked commit SHA")

        # Atomically advance local `refs/heads/<afk_branch>` (never touches `main` or host checkout!)
        upd = exec_cmd(
            ["git", "update-ref", f"refs/heads/{afk_branch}", stacked_sha],
            cwd=str(repo_path),
            timeout_sec=10.0,
        )
        if upd.get("code") != 0:
            raise AfkStackingInvariantError(f"git update-ref {afk_branch} failed: {upd.get('stderr')}")

        pr_number: Optional[int] = None
        pr_url: Optional[str] = None
        if has_remote and github_slug:
            push_res = exec_cmd(
                ["git", "push", "origin", f"{afk_branch}:{afk_branch}"],
                cwd=str(repo_path),
                timeout_sec=30.0,
            )
            if push_res.get("code") != 0:
                raise AfkStackingInvariantError(
                    f"git push origin {afk_branch} failed: {push_res.get('stderr') or push_res.get('stdout')}"
                )
            pr_body = _build_pr_body(
                turn_id=turn_id,
                signal=signal,
                triage=triage,
                satisfaction_summary=satisfaction_summary,
                staged_files=staged_files,
            )
            pr_res = create_or_update_cumulative_pr(
                github_slug,
                head_branch=afk_branch,
                base_branch=default_branch,
                title=f"afk({repo_id}): {brief_title[:100]}",
                body=pr_body,
                labels=("afk-factory",),
                draft=True,
                gh_bin=eff_paths.gh_bin,
            )
            pr_number = pr_res.get("number")
            pr_url = pr_res.get("url")

        if logger is not None and hasattr(logger, "info"):
            logger.info(
                f"[stacking] Stacked {len(staged_files)} file(s) onto {afk_branch}@{stacked_sha[:10]} "
                f"(local_only={not has_remote}, pr={pr_url or 'none'})"
            )

        return {
            "stacked_branch": afk_branch,
            "stacked_sha": stacked_sha,
            "local_only": not has_remote,
            "pr_number": pr_number,
            "pr_url": pr_url,
            "staged_files": staged_files,
        }
    finally:
        exec_cmd(["git", "worktree", "remove", "--force", str(stack_wt)], cwd=str(repo_path), timeout_sec=15.0)
        if stack_wt.exists():
            shutil.rmtree(stack_wt, ignore_errors=True)
