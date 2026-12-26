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


_GITHUB_URL_PREFIX_RE = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/", re.IGNORECASE)


def normalize_github_repo_ref(raw_ref: str) -> str:
    """Normalizes a GitHub repo reference or URL into `'owner/repo'` or `'repo'`."""
    cleaned = str(raw_ref or "").strip().strip("/")
    cleaned = _GITHUB_URL_PREFIX_RE.sub("", cleaned)
    if cleaned.lower().endswith(".git"):
        cleaned = cleaned[:-4]
    parts = [p for p in cleaned.split("/") if p]
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[1]}"
    return parts[0] if parts else ""


def resolve_github_repo_metadata(
    repo_ref: str,
    *,
    gh_bin: Optional[str] = None,
    owner_hint: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Optional[Dict[str, Any]]:
    """Resolves an existing GitHub repository (`owner/repo`, short `repo`, or URL) via authenticated `gh`."""
    exe = _gh_bin_or_default(gh_bin)
    norm = normalize_github_repo_ref(repo_ref)
    if not norm:
        return None

    def _view_slug(slug: str) -> Optional[Dict[str, Any]]:
        res = exec_cmd(
            [
                exe,
                "repo",
                "view",
                slug,
                "--json",
                "nameWithOwner,name,isPrivate,defaultBranchRef,url,description",
            ],
            timeout_sec=timeout_sec,
        )
        if res.get("code") != 0:
            return None
        try:
            parsed = json.loads(res.get("stdout") or "{}")
            return parsed if isinstance(parsed, dict) and parsed.get("nameWithOwner") else None
        except json.JSONDecodeError:
            return None

    if "/" in norm:
        return _view_slug(norm)

    owner = str(owner_hint or "").strip()
    if not owner:
        auth = check_gh_auth_detailed(gh_bin=exe, timeout_sec=min(timeout_sec, 10.0))
        if auth.get("authenticated") and auth.get("username"):
            owner = str(auth["username"]).strip()
    if owner:
        direct = _view_slug(f"{owner}/{norm}")
        if direct is not None:
            return direct

    # Fall back to case-insensitive match across accessible repositories (handles orgs/collaborator repos)
    low = norm.lower()
    for item in list_authenticated_github_repos(limit=200, gh_bin=exe, timeout_sec=timeout_sec):
        if not isinstance(item, Mapping):
            continue
        iname = str(item.get("name") or "").strip().lower()
        islug = str(item.get("nameWithOwner") or "").strip().lower()
        if iname == low or islug == low:
            return dict(item)
    return None


def clone_github_repo(
    github_slug: str,
    dest_dir: Path | str,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 120.0,
) -> Path:
    """Clones an existing GitHub repository into `dest_dir` using authenticated `gh repo clone`."""
    exe = _gh_bin_or_default(gh_bin)
    target = Path(dest_dir).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    res = exec_cmd(
        [exe, "repo", "clone", github_slug, str(target)],
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        detail = str(res.get("stderr") or res.get("stdout") or "").strip()[:300]
        raise RuntimeError(f"gh repo clone {github_slug} failed: {detail}")
    return target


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


# =========================================================================
# Part 2 Stacking, Remote Detection, Rebase & Cumulative PR Helpers
# =========================================================================


def git_has_remote(repo_path: Path | str, remote: str = "origin") -> bool:
    """Returns True when `remote` is configured in the git repository (enables clean local-only repos)."""
    res = exec_cmd(
        ["git", "remote", "get-url", str(remote)],
        cwd=str(repo_path),
        timeout_sec=8.0,
    )
    return res.get("code") == 0 and bool(str(res.get("stdout") or "").strip())


def git_fetch_ref(
    repo_path: Path | str,
    ref: Optional[str] = None,
    *,
    remote: str = "origin",
    timeout_sec: float = 30.0,
) -> Dict[str, Any]:
    """Fetches `remote` (or a specific ref) cleanly without mutating the working tree."""
    cmd = ["git", "fetch", "--prune", str(remote)]
    if isinstance(ref, str) and ref.strip():
        cmd.append(ref.strip())
    res = exec_cmd(cmd, cwd=str(repo_path), timeout_sec=timeout_sec)
    return {
        "ok": res.get("code") == 0,
        "code": int(res.get("code") or 0),
        "stdout": str(res.get("stdout") or ""),
        "stderr": str(res.get("stderr") or ""),
    }


def list_prs(
    github_slug: str,
    *,
    state: str = "open",
    head: Optional[str] = None,
    base: Optional[str] = None,
    limit: int = 10,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> List[Dict[str, Any]]:
    exe = _gh_bin_or_default(gh_bin)
    cmd = [
        exe,
        "pr",
        "list",
        "--repo",
        github_slug,
        "--state",
        state,
        "--limit",
        str(max(1, int(limit))),
        "--json",
        "number,title,url,state,isDraft,headRefName,baseRefName,updatedAt,mergedAt,closedAt",
    ]
    if head:
        cmd.extend(["--head", str(head)])
    if base:
        cmd.extend(["--base", str(base)])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh pr list failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )
    parsed = json.loads(res.get("stdout") or "[]")
    return parsed if isinstance(parsed, list) else []


def view_pr_details(
    github_slug: str,
    pr_number: int,
    *,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    exe = _gh_bin_or_default(gh_bin)
    res = exec_cmd(
        [
            exe,
            "pr",
            "view",
            str(pr_number),
            "--repo",
            github_slug,
            "--json",
            "number,title,body,url,state,isDraft,headRefName,baseRefName,labels,reviews,comments,mergedAt,closedAt",
        ],
        timeout_sec=timeout_sec,
    )
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh pr view #{pr_number} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
        )
    parsed = json.loads(res.get("stdout") or "{}")
    return parsed if isinstance(parsed, dict) else {}


def create_or_update_cumulative_pr(
    github_slug: str,
    *,
    head_branch: str,
    base_branch: str,
    title: str,
    body: str,
    labels: Sequence[str] = (),
    draft: bool = True,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 20.0,
) -> Dict[str, Any]:
    """Opens or updates the single cumulative AFK Draft PR for `head_branch -> base_branch`."""
    exe = _gh_bin_or_default(gh_bin)
    existing = list_prs(
        github_slug,
        state="open",
        head=head_branch,
        base=base_branch,
        limit=5,
        gh_bin=exe,
        timeout_sec=timeout_sec,
    )
    for lbl in labels or ():
        try:
            ensure_repo_label(github_slug, str(lbl), gh_bin=exe)
        except Exception:
            pass

    if existing:
        pr = existing[0]
        pr_num = int(pr["number"])
        cmd = [
            exe,
            "pr",
            "edit",
            str(pr_num),
            "--repo",
            github_slug,
            "--title",
            title[:240],
            "--body",
            body,
        ]
        for lbl in labels or ():
            cmd.extend(["--add-label", str(lbl)])
        res = exec_cmd(cmd, timeout_sec=timeout_sec)
        if res.get("code") != 0:
            raise RuntimeError(
                f"gh pr edit #{pr_num} failed for {github_slug}: {str(res.get('stderr') or '').strip()[:300]}"
            )
        return {
            "created": False,
            "updated": True,
            "number": pr_num,
            "url": str(pr.get("url") or f"https://github.com/{github_slug}/pull/{pr_num}"),
        }

    cmd = [
        exe,
        "pr",
        "create",
        "--repo",
        github_slug,
        "--head",
        head_branch,
        "--base",
        base_branch,
        "--title",
        title[:240],
        "--body",
        body,
    ]
    if draft:
        cmd.append("--draft")
    for lbl in labels or ():
        cmd.extend(["--label", str(lbl)])
    res = exec_cmd(cmd, timeout_sec=timeout_sec)
    if res.get("code") != 0:
        raise RuntimeError(
            f"gh pr create failed for {github_slug}: {str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}"
        )
    url = str(res.get("stdout") or "").strip().splitlines()[-1].strip() if res.get("stdout") else ""
    m = re.search(r"/pull/(\d+)$", url)
    number = int(m.group(1)) if m else None
    return {"created": True, "updated": False, "number": number, "url": url}


def rebase_onto_default_branch(
    *,
    worktree_path: Path | str,
    base_ref: str,
    timeout_sec: float = 30.0,
) -> Dict[str, Any]:
    """Rebases current branch inside `worktree_path` onto `base_ref`; cleanly aborts on conflict."""
    cwd = str(worktree_path)
    res = exec_cmd(["git", "rebase", base_ref], cwd=cwd, timeout_sec=timeout_sec)
    if res.get("code") == 0:
        return {"ok": True, "conflict_files": [], "stderr": str(res.get("stderr") or "")}

    diff_res = exec_cmd(["git", "diff", "--name-only", "--diff-filter=U"], cwd=cwd, timeout_sec=8.0)
    conflict_files = [
        ln.strip() for ln in str(diff_res.get("stdout") or "").splitlines() if ln.strip()
    ]
    exec_cmd(["git", "rebase", "--abort"], cwd=cwd, timeout_sec=10.0)
    return {
        "ok": False,
        "conflict_files": conflict_files,
        "stderr": str(res.get("stderr") or res.get("stdout") or "").strip()[:1000],
    }


def reset_afk_branch_from_default(
    *,
    repo_path: Path | str,
    afk_branch: str,
    default_branch: str,
    push: bool = True,
    timeout_sec: float = 30.0,
) -> Dict[str, Any]:
    """Resets `afk_branch` ref cleanly to `origin/<default_branch>` (or local `<default_branch>`). Never touches checked-out host working tree."""
    if afk_branch == default_branch:
        raise ValueError(f"Refusing to reset afk_branch equal to default_branch ('{default_branch}')")
    cwd = str(repo_path)
    has_rem = git_has_remote(cwd)
    base_ref = (
        f"origin/{default_branch}"
        if (has_rem and git_resolve_ref_sha(cwd, f"refs/remotes/origin/{default_branch}"))
        else default_branch
    )
    base_sha = git_resolve_ref_sha(cwd, base_ref)
    if not base_sha:
        raise RuntimeError(f"Cannot resolve base ref '{base_ref}' in {cwd}")

    upd = exec_cmd(["git", "update-ref", f"refs/heads/{afk_branch}", base_sha], cwd=cwd, timeout_sec=10.0)
    if upd.get("code") != 0:
        raise RuntimeError(f"git update-ref refs/heads/{afk_branch} failed: {upd.get('stderr')}")

    pushed = False
    if push and has_rem:
        p_res = exec_cmd(
            ["git", "push", "--force-with-lease", "origin", f"{afk_branch}:{afk_branch}"],
            cwd=cwd,
            timeout_sec=timeout_sec,
        )
        pushed = p_res.get("code") == 0
    return {"ok": True, "afk_branch": afk_branch, "base_ref": base_ref, "base_sha": base_sha, "pushed": pushed}


def fast_forward_or_merge_onto_branch(
    *,
    worktree_path: Path | str,
    source_branch_or_sha: str,
    commit_msg: str,
    timeout_sec: float = 30.0,
) -> Dict[str, Any]:
    """Squash-merges or fast-forwards `source_branch_or_sha` onto current branch in `worktree_path`."""
    cwd = str(worktree_path)
    sq = exec_cmd(["git", "merge", "--squash", source_branch_or_sha], cwd=cwd, timeout_sec=timeout_sec)
    if sq.get("code") != 0:
        exec_cmd(["git", "reset", "--merge"], cwd=cwd, timeout_sec=10.0)
        return {
            "ok": False,
            "sha": None,
            "error": str(sq.get("stderr") or sq.get("stdout") or "").strip()[:600],
        }
    st = exec_cmd(["git", "status", "--porcelain"], cwd=cwd, timeout_sec=10.0)
    if not str(st.get("stdout") or "").strip():
        return {"ok": True, "sha": git_resolve_ref_sha(cwd, "HEAD"), "no_changes": True}
    cm = exec_cmd(["git", "commit", "-m", commit_msg], cwd=cwd, timeout_sec=timeout_sec)
    if cm.get("code") != 0:
        return {
            "ok": False,
            "sha": None,
            "error": str(cm.get("stderr") or cm.get("stdout") or "").strip()[:600],
        }
    return {"ok": True, "sha": git_resolve_ref_sha(cwd, "HEAD"), "no_changes": False}


def list_recent_failed_deployments(
    github_slug: str,
    *,
    limit: int = 5,
    etag: Optional[str] = None,
    gh_bin: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    """Lists recent failed deployment statuses or failed workflow runs for `on_deploy_failed` chores."""
    try:
        wf = list_failed_workflow_runs(
            github_slug, etag=etag, per_page=max(1, int(limit)), gh_bin=gh_bin, timeout_sec=timeout_sec
        )
        if wf.get("not_modified"):
            return {"not_modified": True, "etag": wf.get("etag"), "deployments": []}
        out: List[Dict[str, Any]] = []
        for run in wf.get("runs") or []:
            if not isinstance(run, Mapping):
                continue
            name_low = str(run.get("name") or "").lower()
            if "deploy" in name_low or "pages" in name_low or "release" in name_low:
                out.append(
                    {
                        "id": str(run.get("id") or ""),
                        "name": str(run.get("name") or "deployment"),
                        "head_sha": str(run.get("head_sha") or ""),
                        "url": str(run.get("html_url") or ""),
                        "updated_at": str(run.get("updated_at") or ""),
                    }
                )
        return {"not_modified": False, "etag": wf.get("etag"), "deployments": out[:limit]}
    except Exception:
        return {"not_modified": False, "etag": etag, "deployments": []}
