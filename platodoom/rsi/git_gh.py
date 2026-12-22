"""Read-only git patch exports, repository checks, isolated worktrees, and GitHub Draft PR helpers."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple
import uuid

from platodoom.rsi.config import (
    RsiPaths,
    RsiRepos,
    is_test_file_path,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.fs_utils import ensure_dir_cached, file_exists

_DIFF_GIT_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")
_HEX_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)

_repo_ref_lock = threading.Lock()
_repo_ref_set_cache: Dict[str, Set[str]] = {}


def clear_git_caches() -> None:
    """Clears memoized per-repository ref caches."""
    with _repo_ref_lock:
        _repo_ref_set_cache.clear()


def exec_cmd(
    cmd: Sequence[str],
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout_sec: Optional[float] = None,
) -> Dict[str, Any]:
    """Executes a subprocess with shell=False and returns {code, stdout, stderr}."""
    cmd_list = [str(part) for part in cmd]
    eff_cwd = str(Path(cwd)) if cwd is not None else None
    eff_env = dict(env) if env is not None else None
    try:
        proc = subprocess.run(
            cmd_list,
            cwd=eff_cwd,
            env=eff_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec if (timeout_sec is not None and timeout_sec > 0) else None,
            check=False,
        )
        return {
            "code": int(proc.returncode),
            "stdout": proc.stdout or "",
            "stderr": proc.stderr or "",
        }
    except subprocess.TimeoutExpired as exc:
        out_str = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_str = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        msg = f"Command timed out after {timeout_sec}s: {' '.join(cmd_list)}"
        combined_err = "\n".join(p for p in (err_str.strip(), msg) if p)
        return {"code": 124, "stdout": out_str, "stderr": combined_err}
    except FileNotFoundError as exc:
        return {"code": 127, "stdout": "", "stderr": str(exc)}
    except OSError as exc:
        return {"code": 1, "stdout": "", "stderr": str(exc)}


def get_repo_ref_set(repo_path: Path | str) -> Set[str]:
    """Returns a memoized set of short ref names under refs/heads and refs/remotes/origin."""
    if not repo_path:
        return set()
    key = str(Path(repo_path).expanduser().resolve())
    with _repo_ref_lock:
        cached = _repo_ref_set_cache.get(key)
        if cached is not None:
            return set(cached)

    res = exec_cmd(
        [
            "git",
            "-C",
            key,
            "for-each-ref",
            "--format=%(refname:short)",
            "refs/heads",
            "refs/remotes/origin",
        ]
    )
    refs: Set[str] = set()
    if res["code"] == 0:
        for line in res["stdout"].splitlines():
            trimmed = line.strip()
            if trimmed:
                refs.add(trimmed)

    with _repo_ref_lock:
        _repo_ref_set_cache[key] = refs
    return set(refs)


def _get_repo_sha_and_dirty(repo_path: Path | str) -> Dict[str, Any]:
    repo_str = str(Path(repo_path))
    with ThreadPoolExecutor(max_workers=2) as pool:
        head_fut = pool.submit(exec_cmd, ["git", "-C", repo_str, "rev-parse", "HEAD"])
        status_fut = pool.submit(exec_cmd, ["git", "-C", repo_str, "status", "--porcelain"])
        head_res = head_fut.result()
        status_res = status_fut.result()

    if head_res["code"] != 0:
        detail = head_res["stderr"].strip() or "git rev-parse HEAD failed"
        raise RuntimeError(f"Invalid git repository at {repo_str}: {detail}")
    if status_res["code"] != 0:
        detail = status_res["stderr"].strip() or "git status failed"
        raise RuntimeError(f"Failed reading git status at {repo_str}: {detail}")

    return {
        "sha": head_res["stdout"].strip(),
        "dirty": len(status_res["stdout"].strip()) > 0,
    }


def _get_repo_sha_and_dirty_optional(repo_path: Path | str) -> Dict[str, Any]:
    path_obj = Path(repo_path)
    if not file_exists(path_obj) or not file_exists(path_obj / ".git"):
        return {"sha": "unavailable", "dirty": False}
    try:
        return _get_repo_sha_and_dirty(path_obj)
    except Exception:
        return {"sha": "unavailable", "dirty": False}


def get_harness_versions(
    paths: Optional[RsiPaths] = None,
    repos: Optional[RsiRepos] = None,
) -> Dict[str, Any]:
    """Reads live git HEAD SHA and dirty state for platodoom-cli (and optional agy-skills / myCastle) in parallel."""
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    if repos is not None:
        skills_path = repos.agy_skills.local_path
        mycastle_path = repos.my_castle.local_path
    else:
        skills_path = eff_paths.skills_repo
        mycastle_path = eff_paths.mycastle_repo
    platodoom_root = Path(__file__).resolve().parents[2]

    with ThreadPoolExecutor(max_workers=3) as pool:
        skills_fut = pool.submit(_get_repo_sha_and_dirty_optional, skills_path)
        castle_fut = pool.submit(_get_repo_sha_and_dirty_optional, mycastle_path)
        plato_fut = pool.submit(_get_repo_sha_and_dirty_optional, platodoom_root)
        skills = skills_fut.result()
        castle = castle_fut.result()
        plato = plato_fut.result()

    return {
        "platodoom_cli_sha": plato["sha"],
        "platodoom_cli_dirty": plato["dirty"],
        "agy_skills_sha": skills["sha"],
        "agy_skills_dirty": skills["dirty"],
        "mycastle_sha": castle["sha"],
        "mycastle_dirty": castle["dirty"],
    }


def verify_repo_and_remote(repo_path: Path | str, check_remote: bool = True) -> Dict[str, Any]:
    """Verifies a local git checkout and (when check_remote=True) its origin remote reachability."""
    path_obj = Path(repo_path)
    repo_str = str(path_obj)
    if not file_exists(path_obj):
        raise RuntimeError(f"Repository directory does not exist: {repo_str}")
    if not file_exists(path_obj / ".git"):
        raise RuntimeError(f"Directory is not a git checkout (missing .git): {repo_str}")

    def _get_remote_url() -> Optional[str]:
        res = exec_cmd(["git", "-C", repo_str, "remote", "get-url", "origin"])
        if res["code"] == 0 and res["stdout"].strip():
            return res["stdout"].strip()
        return None

    def _check_origin() -> None:
        remote_res = exec_cmd(["git", "-C", repo_str, "ls-remote", "--exit-code", "origin", "HEAD"])
        if remote_res["code"] != 0:
            detail = remote_res["stderr"].strip() or f"exit {remote_res['code']}"
            raise RuntimeError(f"Unreachable or invalid git remote 'origin' for {repo_str}: {detail}")

    with ThreadPoolExecutor(max_workers=3) as pool:
        info_fut = pool.submit(_get_repo_sha_and_dirty, repo_str)
        url_fut = pool.submit(_get_remote_url)
        remote_fut = pool.submit(_check_origin) if check_remote else None

        info = info_fut.result()
        remote_url = url_fut.result()
        if remote_fut is not None:
            remote_fut.result()

    return {
        "path": repo_str,
        "sha": info["sha"],
        "dirty": info["dirty"],
        "remote_url": remote_url,
    }


def check_gh_auth(gh_bin: Optional[str] = None) -> Tuple[bool, str]:
    """Checks GitHub CLI authentication status via `gh auth status`."""
    bin_path = gh_bin or str(resolve_rsi_paths().gh_bin)
    res = exec_cmd([bin_path, "auth", "status"])
    detail = "\n".join(part for part in (res["stdout"].strip(), res["stderr"].strip()) if part).strip()
    ok = res["code"] == 0
    if not detail:
        detail = "gh authenticated" if ok else f"gh auth status exited {res['code']}"
    return ok, detail


def _inspect_diff_line_for_test_file(line: str) -> bool:
    if line.startswith("diff --git "):
        match = _DIFF_GIT_RE.match(line)
        if match and (is_test_file_path(match.group(1)) or is_test_file_path(match.group(2))):
            return True
    elif line.startswith("+++ b/"):
        rel = line[6:].strip()
        if is_test_file_path(rel):
            return True
    return False


def _verify_commitish(repo_path: Path | str, ref: str) -> Optional[str]:
    res = exec_cmd(["git", "-C", str(repo_path), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
    if res["code"] == 0:
        sha = res["stdout"].strip()
        return sha or None
    return None


def _stream_git_batches_to_patch(
    repo_path: Path | str,
    arg_batches: Sequence[Sequence[str]],
    dest_patch_path: Path | str,
    header_prefix: str = "",
) -> Dict[str, bool]:
    """Streams one or more read-only git diff/show invocations atomically to dest_patch_path."""
    if not repo_path or not arg_batches:
        return {"written": False, "has_test_diff": False}

    dest = Path(dest_patch_path)
    ensure_dir_cached(dest.parent)
    tmp_path = dest.parent / f".tmp-{os.getpid()}-{uuid.uuid4()}"

    diff_bytes_written = 0
    has_test_diff = False
    header_emitted = False

    try:
        with open(tmp_path, "w", encoding="utf-8", buffering=65536) as out_fh:
            for git_args in arg_batches:
                proc = subprocess.Popen(
                    ["git", "-C", str(repo_path), *[str(a) for a in git_args]],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=65536,
                )
                assert proc.stdout is not None
                assert proc.stderr is not None

                stderr_chunks: List[str] = []

                def _drain_err(pipe: Any = proc.stderr, buf: List[str] = stderr_chunks) -> None:
                    total = 0
                    try:
                        for chunk in iter(lambda: pipe.read(4096), ""):
                            if total < 8192:
                                buf.append(chunk)
                                total += len(chunk)
                    except OSError:
                        pass

                err_thread = threading.Thread(target=_drain_err, daemon=True)
                err_thread.start()

                try:
                    for raw_line in proc.stdout:
                        if not raw_line:
                            continue
                        if not header_emitted and header_prefix:
                            header_emitted = True
                            out_fh.write(header_prefix)
                        diff_bytes_written += len(raw_line.encode("utf-8"))
                        out_fh.write(raw_line)
                        if not has_test_diff:
                            clean_ln = raw_line.rstrip("\r\n")
                            if _inspect_diff_line_for_test_file(clean_ln):
                                has_test_diff = True
                finally:
                    proc.stdout.close()
                    rc = proc.wait()
                    err_thread.join(timeout=5.0)
                    proc.stderr.close()

                if rc != 0:
                    tmp_path.unlink(missing_ok=True)
                    return {"written": False, "has_test_diff": False}

            out_fh.flush()
            os.fsync(out_fh.fileno())

        if diff_bytes_written == 0:
            tmp_path.unlink(missing_ok=True)
            return {"written": False, "has_test_diff": False}

        os.replace(tmp_path, dest)
        return {"written": True, "has_test_diff": has_test_diff}
    except Exception:
        tmp_path.unlink(missing_ok=True)
        return {"written": False, "has_test_diff": False}


def export_branch_diff_to_patch(
    repo_path: Path | str,
    branch_name: str,
    dest_patch_path: Path | str,
) -> Dict[str, bool]:
    """Exports read-only merge-base..branch unified diff atomically to dest_patch_path."""
    if not repo_path or not branch_name:
        return {"written": False, "has_test_diff": False}

    ref_set = get_repo_ref_set(repo_path)
    target_ref: Optional[str] = None
    if branch_name in ref_set:
        target_ref = branch_name
    elif f"origin/{branch_name}" in ref_set:
        target_ref = f"origin/{branch_name}"
    else:
        if _verify_commitish(repo_path, branch_name):
            target_ref = branch_name
        elif _verify_commitish(repo_path, f"origin/{branch_name}"):
            target_ref = f"origin/{branch_name}"

    if not target_ref:
        return {"written": False, "has_test_diff": False}

    base_candidates = ["origin/main", "main", "origin/master", "master"]
    if ref_set:
        filtered = [c for c in base_candidates if c in ref_set]
        if filtered:
            base_candidates = filtered

    merge_base: Optional[str] = None
    for base_candidate in base_candidates:
        mb_res = exec_cmd(["git", "-C", str(repo_path), "merge-base", base_candidate, target_ref])
        if mb_res["code"] == 0 and mb_res["stdout"].strip():
            merge_base = mb_res["stdout"].strip()
            break

    if not merge_base:
        return {"written": False, "has_test_diff": False}

    return _stream_git_batches_to_patch(
        repo_path,
        [["diff", "--no-ext-diff", f"{merge_base}..{target_ref}"]],
        dest_patch_path,
    )


def export_merge_commit_diff_to_patch(
    repo_path: Path | str,
    commit_sha: str,
    dest_patch_path: Path | str,
) -> Dict[str, bool]:
    """Exports read-only first-parent merge-commit patch atomically to dest_patch_path."""
    if not repo_path or not commit_sha:
        return {"written": False, "has_test_diff": False}

    verified = _verify_commitish(repo_path, commit_sha)
    if not verified:
        return {"written": False, "has_test_diff": False}

    return _stream_git_batches_to_patch(
        repo_path,
        [["show", "-m", "--first-parent", "--no-ext-diff", "--format=", "--patch", verified]],
        dest_patch_path,
    )


def export_commit_list_diff_to_patch(
    repo_path: Path | str,
    commit_shas: Sequence[str],
    dest_patch_path: Path | str,
) -> Dict[str, bool]:
    """Exports read-only patches for reachable commit SHAs atomically to dest_patch_path."""
    if not repo_path or not commit_shas:
        return {"written": False, "has_test_diff": False}

    unique_shas: List[str] = []
    seen_raw: Set[str] = set()
    for raw in commit_shas:
        s = str(raw or "").strip()
        if s and _HEX_SHA_RE.match(s) and s not in seen_raw:
            seen_raw.add(s)
            unique_shas.append(s)

    if not unique_shas:
        return {"written": False, "has_test_diff": False}

    reachable: List[str] = []
    for sha in unique_shas:
        full = _verify_commitish(repo_path, sha)
        if full and full not in reachable:
            reachable.append(full)

    if not reachable:
        return {"written": False, "has_test_diff": False}

    batches = [["show", "--no-ext-diff", "--format=", "--patch", sha] for sha in reachable]
    return _stream_git_batches_to_patch(
        repo_path,
        batches,
        dest_patch_path,
        header_prefix="# source: git-commits\n",
    )


def cleanup_worktree(
    repo_path: Path | str,
    worktree_path: Path | str,
    branch_to_delete: Optional[str] = None,
) -> None:
    """Removes an isolated git worktree, prunes stale worktree metadata, and optionally deletes its branch."""
    repo_str = str(Path(repo_path))
    wt_path = Path(worktree_path)
    exec_cmd(["git", "-C", repo_str, "worktree", "remove", "--force", str(wt_path)])
    if wt_path.exists():
        shutil.rmtree(wt_path, ignore_errors=True)
    exec_cmd(["git", "-C", repo_str, "worktree", "prune"])
    if branch_to_delete:
        exec_cmd(["git", "-C", repo_str, "branch", "-D", branch_to_delete])


def provision_isolated_worktree(
    repo_path: Path | str,
    worktree_path: Path | str,
    branch_name: str,
    offline: bool = False,
) -> str:
    """Creates a clean isolated git worktree at worktree_path on branch_name and returns base_sha."""
    repo_str = str(Path(repo_path))
    wt_path = Path(worktree_path)

    if not offline:
        fetch_res = exec_cmd(["git", "-C", repo_str, "fetch", "origin", "main"])
        if fetch_res["code"] != 0:
            detail = fetch_res["stderr"].strip() or f"exit {fetch_res['code']}"
            raise RuntimeError(f"Failed fetching origin/main for {repo_str}: {detail}")

    base_sha = (
        _verify_commitish(repo_str, "origin/main")
        or _verify_commitish(repo_str, "main")
        or _verify_commitish(repo_str, "HEAD")
    )
    if not base_sha:
        raise RuntimeError(f"Unable to resolve base commit (origin/main or main) in {repo_str}")

    if wt_path.exists():
        cleanup_worktree(repo_str, wt_path)
    ensure_dir_cached(wt_path.parent)

    add_res = exec_cmd(
        ["git", "-C", repo_str, "worktree", "add", "--force", "-B", branch_name, str(wt_path), base_sha]
    )
    if add_res["code"] != 0:
        detail = add_res["stderr"].strip() or f"exit {add_res['code']}"
        raise RuntimeError(f"Failed provisioning isolated worktree at {wt_path}: {detail}")

    return base_sha


def _unquote_git_status_path(raw_path: str) -> str:
    trimmed = raw_path.strip()
    if trimmed.startswith('"') and trimmed.endswith('"') and len(trimmed) >= 2:
        try:
            decoded = json.loads(trimmed)
            if isinstance(decoded, str):
                return decoded
        except json.JSONDecodeError:
            return trimmed[1:-1]
    return trimmed


def _format_untracked_file_as_patch(worktree_path: Path, rel_path: str) -> str:
    abs_path = worktree_path / rel_path
    try:
        if not abs_path.is_file():
            return ""
        content = abs_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""

    has_trailing_nl = content.endswith("\n")
    lines = [] if len(content) == 0 else content.split("\n")
    if has_trailing_nl and lines and lines[-1] == "":
        lines.pop()

    line_count = len(lines)
    hunk_header = "@@ -0,0 +0,0 @@" if line_count == 0 else f"@@ -0,0 +1,{line_count} @@"
    body_lines = [f"+{ln}" for ln in lines]
    if not has_trailing_nl and line_count > 0:
        body_lines.append("\\ No newline at end of file")

    return (
        "\n".join(
            [
                f"diff --git a/{rel_path} b/{rel_path}",
                "new file mode 100644",
                "--- /dev/null",
                f"+++ b/{rel_path}",
                hunk_header,
                *body_lines,
                "",
            ]
        )
    )


def inspect_worktree_diff(worktree_path: Path | str, base_sha: str) -> Dict[str, Any]:
    """Inspects all tracked & untracked changes in an isolated worktree vs base_sha."""
    wt_path = Path(worktree_path)
    wt_str = str(wt_path)

    with ThreadPoolExecutor(max_workers=3) as pool:
        status_fut = pool.submit(
            exec_cmd,
            ["git", "-C", wt_str, "-c", "core.quotepath=false", "status", "--porcelain=v1", "-uall"],
        )
        name_status_fut = pool.submit(
            exec_cmd,
            [
                "git",
                "-C",
                wt_str,
                "-c",
                "core.quotepath=false",
                "diff",
                "--name-status",
                "--no-ext-diff",
                base_sha,
            ],
        )
        tracked_diff_fut = pool.submit(
            exec_cmd,
            ["git", "-C", wt_str, "diff", "--no-ext-diff", base_sha],
        )
        status_res = status_fut.result()
        name_status_res = name_status_fut.result()
        tracked_diff_res = tracked_diff_fut.result()

    if status_res["code"] != 0:
        raise RuntimeError(f"git status failed in worktree {wt_str}: {status_res['stderr'].strip()}")

    changed_map: Dict[str, Dict[str, str]] = {}
    untracked_rel_paths: List[str] = []

    for line in name_status_res["stdout"].splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        raw_code = parts[0].strip() if parts else "M"
        status_char = raw_code[:1] or "M"
        if status_char == "R" and len(parts) >= 3:
            old_rel = _unquote_git_status_path(parts[1])
            new_rel = _unquote_git_status_path(parts[2])
            changed_map[old_rel] = {"rel_path": old_rel, "status": "D"}
            changed_map[new_rel] = {"rel_path": new_rel, "status": "R"}
        elif len(parts) >= 2:
            rel = _unquote_git_status_path(parts[1])
            norm_status = status_char if status_char in ("A", "M", "D", "R") else "M"
            changed_map[rel] = {"rel_path": rel, "status": norm_status}

    for line in status_res["stdout"].splitlines():
        if len(line) < 4:
            continue
        xy = line[:2]
        rest = line[3:]
        if xy == "??":
            untracked_rel = _unquote_git_status_path(rest)
            if untracked_rel and untracked_rel not in changed_map:
                changed_map[untracked_rel] = {"rel_path": untracked_rel, "status": "A"}
                untracked_rel_paths.append(untracked_rel)
            continue
        if " -> " in rest:
            from_raw, to_raw = rest.split(" -> ", 1)
            from_rel = _unquote_git_status_path(from_raw)
            to_rel = _unquote_git_status_path(to_raw)
            if from_rel and from_rel not in changed_map:
                changed_map[from_rel] = {"rel_path": from_rel, "status": "D"}
            if to_rel and to_rel not in changed_map:
                changed_map[to_rel] = {"rel_path": to_rel, "status": "R"}
        else:
            rel = _unquote_git_status_path(rest)
            if rel and rel not in changed_map:
                st = "D" if "D" in xy else ("A" if "A" in xy else "M")
                changed_map[rel] = {"rel_path": rel, "status": st}

    untracked_patches: List[str] = []
    for rel in sorted(untracked_rel_paths):
        patch_txt = _format_untracked_file_as_patch(wt_path, rel)
        if patch_txt:
            untracked_patches.append(patch_txt)

    full_patch_parts: List[str] = []
    tracked_out = tracked_diff_res["stdout"]
    if tracked_out.strip():
        full_patch_parts.append(tracked_out if tracked_out.endswith("\n") else f"{tracked_out}\n")
    full_patch_parts.extend(untracked_patches)

    changed_files = sorted(changed_map.values(), key=lambda item: item["rel_path"])
    return {
        "changed_files": changed_files,
        "full_patch": "".join(full_patch_parts),
    }


def read_base_file_from_git(worktree_path: Path | str, base_sha: str, rel_path: str) -> Optional[str]:
    """Reads a file's contents at base_sha from git without touching the working tree."""
    res = exec_cmd(["git", "-C", str(worktree_path), "show", f"{base_sha}:{rel_path}"])
    if res["code"] != 0:
        return None
    return res["stdout"]


def commit_and_push_worktree(
    worktree_path: Path | str,
    branch_name: str,
    commit_msg: str,
    *,
    base_sha: Optional[str] = None,
) -> str:
    """Stages and commits any uncommitted edits onto branch_name (or reuses existing commits ahead of base_sha), pushes to origin, and returns HEAD SHA."""
    wt_str = str(Path(worktree_path))
    status_res = exec_cmd(["git", "-C", wt_str, "status", "--porcelain"])
    if status_res["code"] != 0:
        raise RuntimeError(f"git status failed in {wt_str}: {status_res['stderr'].strip()}")

    if status_res["stdout"].strip():
        add_res = exec_cmd(["git", "-C", wt_str, "add", "-A"])
        if add_res["code"] != 0:
            raise RuntimeError(f"git add -A failed in {wt_str}: {add_res['stderr'].strip()}")

        commit_res = exec_cmd(["git", "-C", wt_str, "commit", "-m", commit_msg])
        if commit_res["code"] != 0:
            detail = commit_res["stderr"].strip() or commit_res["stdout"].strip()
            raise RuntimeError(f"git commit failed in {wt_str}: {detail}")
    else:
        compare_base = (
            base_sha
            or _verify_commitish(wt_str, "origin/main")
            or _verify_commitish(wt_str, "main")
        )
        ahead_count = 0
        if compare_base:
            cnt_res = exec_cmd(["git", "-C", wt_str, "rev-list", "--count", f"{compare_base}..HEAD"])
            if cnt_res["code"] == 0 and cnt_res["stdout"].strip().isdigit():
                ahead_count = int(cnt_res["stdout"].strip())
        if ahead_count <= 0:
            raise RuntimeError(
                f"git commit failed in {wt_str}: nothing to commit and no commits ahead of {compare_base or 'base'}"
            )

    push_res = exec_cmd(["git", "-C", wt_str, "push", "-u", "origin", branch_name])
    if push_res["code"] != 0:
        raise RuntimeError(
            f"git push -u origin {branch_name} failed in {wt_str}: {push_res['stderr'].strip()}"
        )

    head_res = exec_cmd(["git", "-C", wt_str, "rev-parse", "HEAD"])
    return head_res["stdout"].strip()


def list_recent_rsi_prs(repo_slug: str, gh_bin: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists up to 20 recent PRs from repo_slug, prioritizing headRefName starting with 'rsi/'."""
    paths = resolve_rsi_paths()
    repos = resolve_rsi_repos(paths)
    target_slug = str(repo_slug or repos.my_castle.slug or "").strip()
    if not target_slug:
        raise ValueError(
            "Unable to resolve GitHub repository slug (owner/repo). Configure `git remote origin` "
            "or set RSI_SKILLS_SLUG / RSI_MYCASTLE_SLUG."
        )
    bin_path = gh_bin or str(paths.gh_bin)

    res = exec_cmd(
        [
            bin_path,
            "pr",
            "list",
            "--repo",
            target_slug,
            "--state",
            "all",
            "--limit",
            "20",
            "--json",
            "number,title,state,headRefName,baseRefName,isDraft,url,createdAt,closedAt,mergedAt",
        ]
    )
    if res["code"] != 0:
        detail = res["stderr"].strip() or f"exit {res['code']}"
        raise RuntimeError(f"gh pr list failed for {target_slug}: {detail}")

    try:
        parsed = json.loads(res["stdout"] or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Failed parsing gh pr list JSON for {target_slug}: {exc}") from exc

    if not isinstance(parsed, list):
        return []

    annotated = [{"repo": target_slug, **pr} for pr in parsed if isinstance(pr, dict)]
    rsi_prs = [pr for pr in annotated if isinstance(pr.get("headRefName"), str) and pr["headRefName"].startswith("rsi/")]
    non_rsi_prs = [
        pr
        for pr in annotated
        if not (isinstance(pr.get("headRefName"), str) and pr["headRefName"].startswith("rsi/"))
    ]
    return [*rsi_prs, *non_rsi_prs]


def create_batch_pr(
    *,
    repo_slug: str,
    head_branch: str,
    title: str,
    body_file_path: Path | str,
    is_draft: bool = True,
    gh_bin: Optional[str] = None,
) -> str:
    """Opens a single GitHub PR (Draft by default) for head_branch against main."""
    clean_slug = str(repo_slug or "").strip()
    if not clean_slug:
        raise ValueError(
            "Unable to open GitHub Draft PR: missing GitHub repository slug (owner/repo). "
            "Configure `git remote origin` or set RSI_SKILLS_SLUG / RSI_MYCASTLE_SLUG."
        )
    bin_path = gh_bin or str(resolve_rsi_paths().gh_bin)
    args = [
        bin_path,
        "pr",
        "create",
        "--repo",
        clean_slug,
        "--base",
        "main",
        "--head",
        head_branch,
        "--title",
        title,
        "--body-file",
        str(Path(body_file_path)),
    ]
    if is_draft:
        args.append("--draft")

    res = exec_cmd(args)
    if res["code"] != 0:
        detail = res["stderr"].strip() or res["stdout"].strip() or f"exit {res['code']}"
        raise RuntimeError(f"gh pr create failed for {repo_slug} ({head_branch}): {detail}")

    lines = [ln.strip() for ln in res["stdout"].splitlines() if ln.strip()]
    return lines[-1] if lines else res["stdout"].strip()
