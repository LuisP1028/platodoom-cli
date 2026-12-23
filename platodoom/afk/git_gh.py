"""AFK-specific GitHub GraphQL/REST/webhook helpers and committed-only Git inspection.

Reuses `platodoom.rsi.git_gh.exec_cmd` without duplicating RSI worktree/PR utilities.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.afk.paths import resolve_afk_paths
from platodoom.rsi.git_gh import exec_cmd

_GH_USER_RE = re.compile(r"Logged in to [^\s]+ account ([^\s(]+)", re.IGNORECASE)
_GH_SCOPES_RE = re.compile(r"Token scopes:\s*(.+)", re.IGNORECASE)


def _gh_bin_or_default(gh_bin: Optional[str] = None) -> str:
    if isinstance(gh_bin, str) and gh_bin.strip():
        return gh_bin.strip()
    return resolve_afk_paths().gh_bin


def _exec_with_stdin(
    cmd: Sequence[str],
    *,
    input_text: str,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            [str(part) for part in cmd],
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1.0, float(timeout_sec)),
            check=False,
        )
        return {"code": int(proc.returncode), "stdout": proc.stdout or "", "stderr": proc.stderr or ""}
    except subprocess.TimeoutExpired as exc:
        return {"code": 124, "stdout": "", "stderr": f"Command timed out after {timeout_sec}s: {exc}"}
    except OSError as exc:
        return {"code": 127, "stdout": "", "stderr": str(exc)}


def parse_gh_auth_status(output: str) -> Dict[str, Any]:
    """Parses `gh auth status` stdout/stderr into structured auth & scope flags."""
    text = str(output or "")
    m_user = _GH_USER_RE.search(text)
    username = m_user.group(1).strip() if m_user else None

    scopes: List[str] = []
    m_scopes = _GH_SCOPES_RE.search(text)
    if m_scopes:
        raw_scopes = m_scopes.group(1).strip()
        for part in raw_scopes.split(","):
            cleaned = part.strip().strip("'\"")
            if cleaned and cleaned not in scopes:
                scopes.append(cleaned)

    authenticated = bool(username) or ("logged in to github.com" in text.lower())
    scope_set = {s.lower() for s in scopes}
    has_repo_scope = "repo" in scope_set or "public_repo" in scope_set
    has_admin_hook_scope = "admin:repo_hook" in scope_set or "write:repo_hook" in scope_set

    return {
        "authenticated": authenticated,
        "username": username,
        "scopes": scopes,
        "has_repo_scope": has_repo_scope,
        "has_admin_hook_scope": has_admin_hook_scope,
    }


def check_gh_auth_detailed(
    gh_bin: Optional[str] = None,
    *,
    timeout_sec: float = 10.0,
) -> Dict[str, Any]:
    """Checks `gh auth status` and returns username, scopes, and actionable detail."""
    exe = _gh_bin_or_default(gh_bin)
    try:
        res = exec_cmd([exe, "auth", "status"], timeout_sec=timeout_sec)
    except Exception as exc:
        return {
            "ok": False,
            "authenticated": False,
            "username": None,
            "scopes": [],
            "has_repo_scope": False,
            "has_admin_hook_scope": False,
            "detail": f"gh binary error: {exc}",
        }

    combined = f"{res.get('stdout', '')}\n{res.get('stderr', '')}".strip()
    parsed = parse_gh_auth_status(combined)
    ok = res.get("code") == 0 and parsed["authenticated"]
    return {
        "ok": ok,
        "authenticated": ok,
        "username": parsed["username"],
        "scopes": parsed["scopes"],
        "has_repo_scope": parsed["has_repo_scope"],
        "has_admin_hook_scope": parsed["has_admin_hook_scope"],
        "detail": combined[:500] if combined else ("authenticated" if ok else "not authenticated"),
    }


def run_graphql_batch_query(
    query: str,
    variables: Mapping[str, Any] = (),
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    """Executes a typed GitHub GraphQL query via `gh api graphql` with zero string interpolation."""
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "api", "graphql", "-f", f"query={query}"]
    if isinstance(variables, Mapping):
        for k, v in variables.items():
            if v is None:
                continue
            if isinstance(v, (int, bool)):
                cmd.extend(["-F", f"{k}={json.dumps(v)}"])
            else:
                cmd.extend(["-f", f"{k}={v}"])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh api graphql failed (code={res.get('code')}): {str(res.get('stderr') or res.get('stdout') or '').strip()[:400]}"
        )
    parsed = json.loads(res.get("stdout") or "{}")
    if not isinstance(parsed, dict):
        raise RuntimeError("gh api graphql returned non-object JSON")
    return parsed


def fetch_github_rest_with_etag(
    endpoint: str,
    *,
    etag: Optional[str] = None,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    """Performs conditional REST GET via `gh api -i` honoring `If-None-Match` (`304 Not Modified`)."""
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "api", "-i", endpoint]
    if etag and str(etag).strip():
        cmd.extend(["-H", f"If-None-Match: {str(etag).strip()}"])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    raw = str(res.get("stdout") or "")
    header_block, _, body_text = raw.partition("\r\n\r\n")
    if not body_text and "\n\n" in raw:
        header_block, _, body_text = raw.partition("\n\n")

    status_code = 200 if res.get("code") == 0 else 500
    next_etag = etag
    lines = header_block.splitlines()
    if lines:
        m = re.match(r"^HTTP/\S+\s+(\d{3})", lines[0].strip())
        if m:
            status_code = int(m.group(1))
    for hdr_line in lines[1:]:
        if ":" not in hdr_line:
            continue
        hk, hv = hdr_line.split(":", 1)
        if hk.strip().lower() == "etag":
            next_etag = hv.strip()

    if status_code == 304:
        return {"status": 304, "not_modified": True, "etag": next_etag, "data": None}
    if res.get("code") != 0 and status_code >= 400:
        raise RuntimeError(
            f"GitHub REST GET {endpoint} failed (HTTP {status_code}): {str(res.get('stderr') or body_text).strip()[:300]}"
        )
    data = json.loads(body_text) if body_text.strip() else None
    return {"status": status_code, "not_modified": False, "etag": next_etag, "data": data}


def list_issues(
    github_slug: str,
    *,
    state: str = "open",
    labels: Optional[Sequence[str]] = None,
    limit: int = 50,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> List[Dict[str, Any]]:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [
        exe,
        "issue",
        "list",
        "--repo",
        github_slug,
        "--state",
        state,
        "--limit",
        str(max(1, int(limit))),
        "--json",
        "number,title,body,url,state,labels,updatedAt,createdAt",
    ]
    for lbl in labels or ():
        cmd.extend(["--label", str(lbl)])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(f"gh issue list failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}")
    parsed = json.loads(res.get("stdout") or "[]")
    return parsed if isinstance(parsed, list) else []


def ensure_repo_label(
    github_slug: str,
    label_name: str,
    *,
    color: str = "1d76db",
    description: str = "Managed by PlatoDoom AFK Factory",
    gh_bin: Optional[str] = None,
    timeout_sec: float = 10.0,
) -> None:
    exe = _gh_bin_or_default(gh_bin)
    exec_cmd(
        [
            exe,
            "label",
            "create",
            label_name,
            "--repo",
            github_slug,
            "--color",
            color,
            "--description",
            description,
            "--force",
        ],
        timeout_sec=timeout_sec,
    )


def create_issue(
    github_slug: str,
    *,
    title: str,
    body: str,
    labels: Sequence[str] = (),
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "issue", "create", "--repo", github_slug, "--title", title, "--body", body]
    for lbl in labels or ():
        cmd.extend(["--label", str(lbl)])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(f"gh issue create failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}")
    url = str(res.get("stdout") or "").strip().splitlines()[-1].strip() if res.get("stdout") else ""
    m = re.search(r"/issues/(\d+)$", url)
    number = int(m.group(1)) if m else None
    return {"url": url, "number": number}


def comment_issue(
    github_slug: str,
    issue_or_pr_number: int,
    body: str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> None:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd(
        [exe, "issue", "comment", str(issue_or_pr_number), "--repo", github_slug, "--body", body],
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh issue comment #{issue_or_pr_number} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )


def edit_issue_labels(
    github_slug: str,
    issue_number: int,
    *,
    add_labels: Sequence[str] = (),
    remove_labels: Sequence[str] = (),
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> None:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "issue", "edit", str(issue_number), "--repo", github_slug]
    for lbl in add_labels or ():
        cmd.extend(["--add-label", str(lbl)])
    for lbl in remove_labels or ():
        cmd.extend(["--remove-label", str(lbl)])
    if len(cmd) == 6:
        return
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh issue edit labels #{issue_number} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )


def close_issue(
    github_slug: str,
    issue_number: int,
    *,
    comment: Optional[str] = None,
    reason: str = "not planned",
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> None:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "issue", "close", str(issue_number), "--repo", github_slug, "--reason", reason]
    if comment:
        cmd.extend(["--comment", comment])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh issue close #{issue_number} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )


def list_failed_workflow_runs(
    github_slug: str,
    *,
    etag: Optional[str] = None,
    per_page: int = 10,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    endpoint = f"repos/{github_slug}/actions/runs?status=failure&per_page={max(1, int(per_page))}"
    resp = fetch_github_rest_with_etag(endpoint, etag=etag, gh_bin=gh_bin, timeout_sec=timeout_sec)
    if resp["not_modified"]:
        return {"not_modified": True, "etag": resp["etag"], "runs": []}
    data = resp.get("data") or {}
    runs = data.get("workflow_runs") if isinstance(data, dict) else []
    return {
        "not_modified": False,
        "etag": resp["etag"],
        "runs": runs if isinstance(runs, list) else [],
    }


def get_failed_run_log(
    github_slug: str,
    run_id: int | str,
    *,
    max_chars: int = 8000,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> str:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd(
        [exe, "run", "view", str(run_id), "--repo", github_slug, "--log-failed"],
        timeout_sec=timeout_sec,
    )
    text = str(res.get("stdout") or res.get("stderr") or "").strip()
    return text[-max_chars:] if len(text) > max_chars else text


def get_repo_pages_config(
    github_slug: str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 10.0,
) -> Optional[Dict[str, Any]]:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd([exe, "api", f"repos/{github_slug}/pages"], timeout_sec=timeout_sec)
    if res.get("code") != 0:
        return None
    try:
        parsed = json.loads(res.get("stdout") or "{}")
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def check_github_repo_exists(
    github_slug: str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 10.0,
) -> bool:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd([exe, "api", f"repos/{github_slug}"], timeout_sec=timeout_sec)
    return res.get("code") == 0


def create_private_github_repo(
    github_slug: str,
    *,
    description: str = "",
    gh_bin: Optional[str] = None,
    timeout_sec: float = 20.0,
) -> Dict[str, Any]:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [exe, "repo", "create", github_slug, "--private"]
    if description.strip():
        cmd.extend(["--description", description.strip()[:250]])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh repo create {github_slug} failed: {str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}"
        )
    url = str(res.get("stdout") or "").strip().splitlines()[-1].strip() if res.get("stdout") else f"https://github.com/{github_slug}"
    return {"github_slug": github_slug, "url": url}


def list_repo_webhooks(
    github_slug: str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> List[Dict[str, Any]]:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd([exe, "api", f"repos/{github_slug}/hooks"], timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(f"list_repo_webhooks failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}")
    parsed = json.loads(res.get("stdout") or "[]")
    return parsed if isinstance(parsed, list) else []


def create_repo_webhook(
    github_slug: str,
    *,
    webhook_url: str,
    secret: str,
    events: Sequence[str],
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    exe = _gh_bin_or_default(gh_bin)
    payload = {
        "name": "web",
        "active": True,
        "events": list(events),
        "config": {
            "url": webhook_url,
            "content_type": "json",
            "secret": secret,
            "insecure_ssl": "0",
        },
    }
    res = _exec_with_stdin(
        [exe, "api", "--method", "POST", f"repos/{github_slug}/hooks", "--input", "-"],
        input_text=json.dumps(payload),
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        raise RuntimeError(f"create_repo_webhook failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}")
    parsed = json.loads(res.get("stdout") or "{}")
    return parsed if isinstance(parsed, dict) else {}


def update_repo_webhook(
    github_slug: str,
    hook_id: int | str,
    *,
    webhook_url: str,
    secret: str,
    events: Sequence[str],
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    exe = _gh_bin_or_default(gh_bin)
    payload = {
        "active": True,
        "events": list(events),
        "config": {
            "url": webhook_url,
            "content_type": "json",
            "secret": secret,
            "insecure_ssl": "0",
        },
    }
    res = _exec_with_stdin(
        [exe, "api", "--method", "PATCH", f"repos/{github_slug}/hooks/{hook_id}", "--input", "-"],
        input_text=json.dumps(payload),
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        raise RuntimeError(
            f"update_repo_webhook #{hook_id} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )
    parsed = json.loads(res.get("stdout") or "{}")
    return parsed if isinstance(parsed, dict) else {}


def delete_repo_webhook(
    github_slug: str,
    hook_id: int | str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> None:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd(
        [exe, "api", "--method", "DELETE", f"repos/{github_slug}/hooks/{hook_id}"],
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        raise RuntimeError(
            f"delete_repo_webhook #{hook_id} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )


def list_authenticated_github_repos(
    *,
    limit: int = 100,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> List[Dict[str, Any]]:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd(
        [
            exe,
            "repo",
            "list",
            "--limit",
            str(max(1, int(limit))),
            "--json",
            "nameWithOwner,name,isPrivate,defaultBranchRef,updatedAt,url",
        ],
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        return []
    try:
        parsed = json.loads(res.get("stdout") or "[]")
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


# =========================================================================
# Committed-Only Git Inspection Helpers (Never reads uncommitted worktree)
# =========================================================================


def git_resolve_ref_sha(repo_path: Path | str, ref: str) -> Optional[str]:
    res = exec_cmd(
        ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
        cwd=str(repo_path),
        timeout_sec=8.0,
    )
    if res.get("code") != 0:
        return None
    sha = str(res.get("stdout") or "").strip()
    return sha or None


def git_is_ancestor(repo_path: Path | str, ancestor_ref: str, descendant_ref: str) -> bool:
    res = exec_cmd(
        ["git", "merge-base", "--is-ancestor", ancestor_ref, descendant_ref],
        cwd=str(repo_path),
        timeout_sec=8.0,
    )
    return res.get("code") == 0


def git_get_blob_sha(repo_path: Path | str, ref: str, rel_path: str) -> Optional[str]:
    clean_rel = str(rel_path or "").strip().replace("\\", "/").lstrip("/")
    if not clean_rel:
        return None
    res = exec_cmd(
        ["git", "rev-parse", "--verify", f"{ref}:{clean_rel}"],
        cwd=str(repo_path),
        timeout_sec=8.0,
    )
    if res.get("code") != 0:
        return None
    sha = str(res.get("stdout") or "").strip()
    return sha or None


def git_show_file_at_ref(repo_path: Path | str, ref: str, rel_path: str) -> Optional[str]:
    clean_rel = str(rel_path or "").strip().replace("\\", "/").lstrip("/")
    if not clean_rel:
        return None
    res = exec_cmd(
        ["git", "show", f"{ref}:{clean_rel}"],
        cwd=str(repo_path),
        timeout_sec=10.0,
    )
    if res.get("code") != 0:
        return None
    return str(res.get("stdout") or "")


def git_list_tree_at_ref(
    repo_path: Path | str,
    ref: str,
    tree_path: str = "",
) -> Tuple[Optional[str], List[Dict[str, str]]]:
    """Returns `(tree_sha, entries)` for a committed directory at `ref` without reading working tree."""
    clean_dir = str(tree_path or "").strip().replace("\\", "/").strip("/")
    tree_spec = f"{ref}:{clean_dir}" if clean_dir else f"{ref}^{{tree}}"
    tree_sha_res = exec_cmd(
        ["git", "rev-parse", "--verify", tree_spec],
        cwd=str(repo_path),
        timeout_sec=8.0,
    )
    if tree_sha_res.get("code") != 0:
        return None, []
    tree_sha = str(tree_sha_res.get("stdout") or "").strip() or None

    ls_res = exec_cmd(
        ["git", "ls-tree", "-r", tree_spec],
        cwd=str(repo_path),
        timeout_sec=10.0,
    )
    if ls_res.get("code") != 0:
        return tree_sha, []

    entries: List[Dict[str, str]] = []
    for line in str(ls_res.get("stdout") or "").splitlines():
        if "\t" not in line:
            continue
        meta_part, name = line.split("\t", 1)
        parts = meta_part.split()
        if len(parts) < 3:
            continue
        mode, obj_type, sha = parts[0], parts[1], parts[2]
        rel = f"{clean_dir}/{name}" if clean_dir else name
        entries.append(
            {
                "mode": mode,
                "type": obj_type,
                "sha": sha,
                "name": name,
                "path": rel,
            }
        )
    return tree_sha, entries


def resolve_committed_default_ref(repo: Mapping[str, Any]) -> Optional[str]:
    """Resolves the committed default branch ref (`origin/<default_branch>` preferred if present, else `<default_branch>`, else `HEAD`)."""
    repo_path = str(repo.get("local_path") or "").strip()
    default_branch = str(repo.get("default_branch") or "main").strip()
    if not repo_path:
        return None
    remote_ref = f"refs/remotes/origin/{default_branch}"
    local_ref = f"refs/heads/{default_branch}"
    remote_sha = git_resolve_ref_sha(repo_path, remote_ref)
    local_sha = git_resolve_ref_sha(repo_path, local_ref)
    if remote_sha and local_sha:
        if remote_sha == local_sha:
            return local_ref
        if git_is_ancestor(repo_path, remote_ref, local_ref):
            return local_ref
        return remote_ref
    if local_sha:
        return local_ref
    if remote_sha:
        return remote_ref
    if git_resolve_ref_sha(repo_path, "HEAD"):
        return "HEAD"
    return None


def resolve_committed_scan_ref(repo: Mapping[str, Any]) -> Optional[Dict[str, str]]:
    """Returns `{ref, sha}` for committed-only trigger scanning (never reads working tree)."""
    ref = resolve_committed_default_ref(repo)
    if not ref:
        return None
    sha = git_resolve_ref_sha(str(repo.get("local_path") or ""), ref)
    if not sha:
        return None
    return {"ref": ref, "sha": sha}
