"""Branch sync, isolated turn worktree lifecycle, scratch/holdout stripping, and stacked PR delivery.

Supports BOTH remote GitHub repositories (fetch, rebase onto updated default branch, push,
cumulative Draft PR) AND local-only repositories (zero `origin` remote or `github_slug=None`)
cleanly without ever touching `main` / `default_branch` or committing factory scratch files.
"""

from __future__ import annotations

import os
import posixpath
import re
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
from platodoom.afk.local_watchers import resolve_git_dirs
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

PRESERVED_BRANCH_PREFIX: str = "afk-saved/"
MAX_PRESERVED_BRANCHES_PER_REPO: int = 5

_CKPT_ROUND_RE = re.compile(r"^round-(\d+)$")
_CKPT_STAGE_A_RE = re.compile(r"^round-(\d+)-stage-a$")
_CKPT_IMPL_RE = re.compile(r"^round-(\d+)-impl$")
_CKPT_INNER_RE = re.compile(r"^inner-(.+)-i(\d+)-s(\d+)$")
_CKPT_RID_ROUND_RE = re.compile(r"-r(\d+)$")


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


def _is_turn_scoped_scratch_path(rel_path: str, turn_id: Optional[str]) -> bool:
    """Returns True for turn-scoped `wayfinder/<turn_id>*`, `handoff/<turn_id>*`, or `assets/<turn_id>*` scratch files."""
    tid = str(turn_id or "").strip()
    if not tid:
        return False
    clean = posixpath.normpath(str(rel_path or "").strip().replace("\\", "/")).lstrip("/")
    if not clean or clean == ".":
        return False
    parts = clean.split("/", 2)
    if len(parts) < 2 or parts[0] not in ("wayfinder", "handoff", "assets"):
        return False
    seg = parts[1]
    return seg == tid or seg.startswith(f"{tid}-")


def commit_has_project_changes(
    repo_path: Path | str,
    base_sha: Optional[str],
    candidate_sha: str,
    *,
    turn_id: Optional[str] = None,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
) -> bool:
    """Returns True iff `candidate_sha` introduces at least one non-scratch project file diff beyond `base_sha`."""
    cwd = str(Path(repo_path).expanduser().resolve())
    cand = git_resolve_ref_sha(cwd, candidate_sha)
    if not cand:
        return False
    base = git_resolve_ref_sha(cwd, base_sha) if base_sha else None
    if base:
        if base == cand:
            return False
        diff_res = exec_cmd(["git", "diff", "--name-only", f"{base}..{cand}"], cwd=cwd, timeout_sec=15.0)
    else:
        diff_res = exec_cmd(
            ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", cand],
            cwd=cwd,
            timeout_sec=15.0,
        )
    if diff_res.get("code") != 0:
        return False
    for raw_line in str(diff_res.get("stdout") or "").splitlines():
        rel = raw_line.strip()
        if not rel:
            continue
        if is_factory_scratch_path(
            rel,
            turn_run_ids=turn_run_ids,
            internal_spec_rel_paths=internal_spec_rel_paths,
        ):
            continue
        if _is_turn_scoped_scratch_path(rel, turn_id):
            continue
        return True
    return False


def _parse_checkpoint_ref_priority(ref_name: str, turn_id: str) -> Tuple[int, int, int, int, str]:
    """Parses `refs/afk-checkpoints/<turn_id>/<leaf>` into a deterministic descending priority tuple."""
    prefix = f"refs/afk-checkpoints/{turn_id}/"
    leaf = ref_name[len(prefix) :] if ref_name.startswith(prefix) else ref_name.rsplit("/", 1)[-1]

    m = _CKPT_ROUND_RE.match(leaf)
    if m:
        return (4, int(m.group(1)), 0, 0, leaf)
    m = _CKPT_STAGE_A_RE.match(leaf)
    if m:
        return (3, int(m.group(1)), 0, 0, leaf)
    m = _CKPT_IMPL_RE.match(leaf)
    if m:
        return (2, int(m.group(1)), 0, 0, leaf)
    m = _CKPT_INNER_RE.match(leaf)
    if m:
        rid_part = m.group(1)
        r_match = _CKPT_RID_ROUND_RE.search(rid_part)
        round_num = int(r_match.group(1)) if r_match else 0
        return (1, round_num, int(m.group(2)), int(m.group(3)), leaf)
    return (0, 0, 0, 0, leaf)


def resolve_latest_preservable_commit(
    *,
    repo_path: Path | str,
    turn_id: str,
    worktree_path: Optional[Path | str] = None,
    anchor_sha: Optional[str] = None,
    preferred_sha: Optional[str] = None,
    turn_run_ids: Sequence[str] = (),
    internal_spec_rel_paths: Sequence[str] = (),
) -> Optional[Dict[str, str]]:
    """Selects the highest-priority valid commit with non-scratch project diffs across Tiers 5..0."""
    cwd = str(Path(repo_path).expanduser().resolve())
    clean_turn_id = str(turn_id or "").strip()
    candidates: List[Tuple[str, str]] = []

    # Tier 5: Best-of-N / preferred SHA
    if isinstance(preferred_sha, str) and preferred_sha.strip():
        candidates.append(("preferred", preferred_sha.strip()))

    # Tiers 4..1: pinned `refs/afk-checkpoints/<turn_id>/*` ordered descending by tier/round/iter/stage
    if clean_turn_id:
        prefix = f"refs/afk-checkpoints/{clean_turn_id}/"
        ref_res = exec_cmd(
            ["git", "for-each-ref", "--format=%(refname)\t%(objectname)", prefix],
            cwd=cwd,
            timeout_sec=10.0,
        )
        if ref_res.get("code") == 0:
            ref_entries: List[Tuple[Tuple[int, int, int, int, str], str, str]] = []
            for line in str(ref_res.get("stdout") or "").splitlines():
                if "\t" not in line:
                    continue
                ref_name, obj_sha = line.split("\t", 1)
                ref_name = ref_name.strip()
                obj_sha = obj_sha.strip()
                if ref_name.startswith(prefix) and obj_sha:
                    prio = _parse_checkpoint_ref_priority(ref_name, clean_turn_id)
                    ref_entries.append((prio, ref_name, obj_sha))
            ref_entries.sort(key=lambda item: item[0], reverse=True)
            for _prio, ref_name, obj_sha in ref_entries:
                candidates.append((ref_name, obj_sha))

    # Tier 0: live turn worktree HEAD fallback
    if worktree_path is not None:
        wt = Path(worktree_path).expanduser()
        if wt.is_dir():
            wt_head = git_resolve_ref_sha(wt, "HEAD")
            if wt_head:
                candidates.append(("worktree:HEAD", wt_head))

    checked_shas: Set[str] = set()
    for source_label, raw_sha in candidates:
        resolved = git_resolve_ref_sha(cwd, raw_sha)
        if not resolved or resolved in checked_shas:
            continue
        checked_shas.add(resolved)
        if commit_has_project_changes(
            cwd,
            anchor_sha,
            resolved,
            turn_id=clean_turn_id or None,
            turn_run_ids=turn_run_ids,
            internal_spec_rel_paths=internal_spec_rel_paths,
        ):
            return {"commit_sha": resolved, "source_ref": source_label}
    return None


def _sanitize_preserved_turn_id(turn_id: str) -> str:
    """Sanitizes `turn_id` into a strictly valid git branch segment under `refs/heads/afk-saved/`."""
    raw = str(turn_id or "").strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw)
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    cleaned = cleaned.strip(".-/")
    if cleaned.endswith(".lock"):
        cleaned = cleaned[:-5].rstrip(".-/") or "turn"
    return cleaned or "turn"


def prune_preserved_work_branches(
    repo_path: Path | str,
    *,
    max_keep: int = MAX_PRESERVED_BRANCHES_PER_REPO,
    keep_branches: Sequence[str] = (),
) -> Dict[str, List[str]]:
    """Bounds `refs/heads/afk-saved/*` to at most `max_keep` newest branches, deterministically pruning oldest."""
    root = Path(repo_path).expanduser().resolve()
    cwd = str(root)
    eff_keep = max(1, int(max_keep))
    keep_set: Set[str] = set()
    for kb in keep_branches or ():
        s = str(kb or "").strip()
        if s.startswith("refs/heads/"):
            s = s[len("refs/heads/") :]
        if s:
            keep_set.add(s)

    ref_res = exec_cmd(
        [
            "git",
            "for-each-ref",
            "--format=%(refname)\t%(refname:short)\t%(objectname)\t%(committerdate:unix)",
            f"refs/heads/{PRESERVED_BRANCH_PREFIX}",
        ],
        cwd=cwd,
        timeout_sec=10.0,
    )
    if ref_res.get("code") != 0:
        return {"kept_branches": [], "pruned_branches": []}

    git_dirs = resolve_git_dirs(root)
    common_dir = git_dirs[1] if git_dirs is not None else (root / ".git")

    entries: List[Tuple[int, int, int, str, str]] = []
    for line in str(ref_res.get("stdout") or "").splitlines():
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        full_ref = parts[0].strip()
        short_name = parts[1].strip()
        if not full_ref.startswith(f"refs/heads/{PRESERVED_BRANCH_PREFIX}") or not short_name:
            continue
        try:
            committer_unix = int(parts[3].strip())
        except ValueError:
            committer_unix = 0
        mtime_ns = committer_unix * 1_000_000_000
        loose_ref = common_dir / full_ref
        if loose_ref.is_file():
            try:
                mtime_ns = int(loose_ref.stat().st_mtime_ns)
            except OSError:
                pass
        in_keep = 1 if short_name in keep_set else 0
        entries.append((in_keep, mtime_ns, committer_unix, short_name, full_ref))

    entries.sort(key=lambda item: (item[0], item[1], item[2], item[3]), reverse=True)
    kept_entries = entries[:eff_keep]
    prune_entries = entries[eff_keep:]

    kept_branches = [item[3] for item in kept_entries]
    pruned_branches: List[str] = []
    for _in_keep, _mtime_ns, _cu, short_name, full_ref in prune_entries:
        if not full_ref.startswith(f"refs/heads/{PRESERVED_BRANCH_PREFIX}"):
            continue
        del_res = exec_cmd(["git", "update-ref", "-d", full_ref], cwd=cwd, timeout_sec=8.0)
        if del_res.get("code") == 0:
            pruned_branches.append(short_name)

    return {"kept_branches": kept_branches, "pruned_branches": pruned_branches}


def preserve_turn_work_branch(
    *,
    repo: Mapping[str, Any],
    turn_id: str,
    commit_sha: str,
    max_keep: int = MAX_PRESERVED_BRANCHES_PER_REPO,
    logger: Any = None,
) -> Dict[str, Any]:
    """Creates/updates local `refs/heads/afk-saved/<turn_id>` pointing to `commit_sha` and enforces `<= max_keep` retention."""
    repo_path = Path(str(repo["local_path"])).expanduser().resolve()
    cwd = str(repo_path)
    resolved_sha = git_resolve_ref_sha(cwd, commit_sha)
    if not resolved_sha:
        raise AfkStackingInvariantError(
            f"Cannot preserve work branch for turn '{turn_id}': invalid commit_sha '{commit_sha}'"
        )

    safe_turn_id = _sanitize_preserved_turn_id(turn_id)
    branch_name = f"{PRESERVED_BRANCH_PREFIX}{safe_turn_id}"
    full_ref = f"refs/heads/{branch_name}"

    git_dirs = resolve_git_dirs(repo_path)
    common_dir = git_dirs[1] if git_dirs is not None else (repo_path / ".git")

    # Capture max existing ref timestamp across `refs/heads/afk-saved/*` for strict monotonic ordering
    prev_max_ns = 0
    existing_refs = exec_cmd(
        [
            "git",
            "for-each-ref",
            "--format=%(refname)\t%(committerdate:unix)",
            f"refs/heads/{PRESERVED_BRANCH_PREFIX}",
        ],
        cwd=cwd,
        timeout_sec=10.0,
    )
    if existing_refs.get("code") == 0:
        for line in str(existing_refs.get("stdout") or "").splitlines():
            if "\t" not in line:
                continue
            ref_n, cu_raw = line.split("\t", 1)
            ref_n = ref_n.strip()
            if not ref_n or ref_n == full_ref:
                continue
            try:
                ts_ns = int(cu_raw.strip()) * 1_000_000_000
            except ValueError:
                ts_ns = 0
            loose_p = common_dir / ref_n
            if loose_p.is_file():
                try:
                    ts_ns = int(loose_p.stat().st_mtime_ns)
                except OSError:
                    pass
            if ts_ns > prev_max_ns:
                prev_max_ns = ts_ns

    upd = exec_cmd(["git", "update-ref", full_ref, resolved_sha], cwd=cwd, timeout_sec=10.0)
    if upd.get("code") != 0:
        raise AfkStackingInvariantError(
            f"Failed creating preserved recovery branch '{branch_name}' at '{resolved_sha}': "
            f"{upd.get('stderr') or upd.get('stdout') or 'unknown git error'}"
        )

    # Best-effort strictly monotonic nanosecond mtime on loose ref so rapid back-to-back failures prune oldest-first
    new_loose_ref = common_dir / full_ref
    if new_loose_ref.is_file():
        try:
            cur_ns = int(new_loose_ref.stat().st_mtime_ns)
            if cur_ns <= prev_max_ns:
                bumped_ns = prev_max_ns + 1_000_000
                os.utime(new_loose_ref, ns=(bumped_ns, bumped_ns))
        except OSError:
            pass

    prune_res = prune_preserved_work_branches(
        repo_path,
        max_keep=max_keep,
        keep_branches=(branch_name,),
    )
    if logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[stacking] Preserved verified commit {resolved_sha[:10]} on local branch '{branch_name}' "
            f"(kept={len(prune_res['kept_branches'])}, pruned={len(prune_res['pruned_branches'])})"
        )

    return {
        "preserved_branch": branch_name,
        "preserved_commit_sha": resolved_sha,
        "kept_branches": prune_res["kept_branches"],
        "pruned_branches": prune_res["pruned_branches"],
    }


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

    vision_mode = sat.get("vision_mode")
    pixel_inspected = sat.get("pixel_inspection_performed")
    live_model = sat.get("live_model")
    live_gpu = sat.get("live_gpu")
    model_gpu_line: Optional[str] = None
    if live_model and live_gpu:
        model_gpu_line = f"- **Live Model / GPU:** `{live_model}` (`{live_gpu}`)"
    elif live_model:
        model_gpu_line = f"- **Live Model / GPU:** `{live_model}`"
    elif live_gpu:
        model_gpu_line = f"- **Live Model / GPU:** `{live_gpu}`"

    if vision_mode == "text_only_live_evidence" or (
        pixel_inspected is False and vision_mode not in (None, "not_applicable")
    ):
        lines.append("### Visual Verification Mode")
        lines.append("- **Vision Mode:** `text_only_live_evidence`")
        lines.append("- **Pixel Inspection Performed:** `false` (`pixel_inspection_performed: false`)")
        if model_gpu_line:
            lines.append(model_gpu_line)
        lines.append(
            "- **Disclosure:** Live Playwright E2E holdouts, desktop/mobile ARIA DOM snapshots, "
            "console/pageerror/HTTP 4xx-5xx telemetry, deterministic `ffmpeg` blank/frozen frame checks, "
            "broken-image checks, and mobile overflow checks were evaluated; pixel-level aesthetic "
            "screenshot inspection was skipped because the live Colab endpoint is text-only (`vision: false`). "
            "Captured screenshots remain archived in the run directory for human review."
        )
        lines.append("")
    elif vision_mode == "native_multimodal" and pixel_inspected is True:
        lines.append("### Visual Verification Mode")
        lines.append("- **Vision Mode:** `native_multimodal` (`pixel_inspection_performed: true`)")
        if model_gpu_line:
            lines.append(model_gpu_line)
        lines.append("")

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

        pr_body = _build_pr_body(
            turn_id=turn_id,
            signal=signal,
            triage=triage,
            satisfaction_summary=satisfaction_summary,
            staged_files=staged_files,
        )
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
            "pr_body": pr_body,
            "staged_files": staged_files,
        }
    finally:
        exec_cmd(["git", "worktree", "remove", "--force", str(stack_wt)], cwd=str(repo_path), timeout_sec=15.0)
        if stack_wt.exists():
            shutil.rmtree(stack_wt, ignore_errors=True)
