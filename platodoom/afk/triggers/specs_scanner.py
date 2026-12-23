"""Tree-SHA-cached committed-only `specs/` head-of-line queue scanner."""

from __future__ import annotations

import datetime as _dt
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.git_gh import (
    git_get_blob_sha,
    git_list_tree_at_ref,
    git_show_file_at_ref,
    resolve_committed_default_ref,
    resolve_committed_scan_ref,
)
from platodoom.rsi.fs_utils import parse_frontmatter

_DRAFT_FILENAME_RE = re.compile(r"^draft(?:[._\-\s]|$)", re.IGNORECASE)
_FM_DRAFT_STATUS_RE = re.compile(r"\b(?:draft|wip|work[- ]in[- ]progress)\b", re.IGNORECASE)
_HDR_DRAFT_STATUS_RE = re.compile(
    r"^(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__)?\s*(?:draft|wip|work[- ]in[- ]progress)\b",
    re.IGNORECASE,
)
_HDR_DRAFT_HEADING_RE = re.compile(r"^#\s*(?:\[\s*draft\s*\]|draft\s*:)", re.IGNORECASE)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_specs_dir(specs_dir: Optional[str] = "specs") -> str:
    if specs_dir is None or str(specs_dir).strip() == "":
        return "specs"
    raw = str(specs_dir).strip()
    if os.path.isabs(raw) or raw.startswith("/"):
        raise ValueError(f"specs_dir must be a repository-relative path (got {specs_dir!r})")
    clean = raw.replace("\\", "/").strip("/")
    if not clean or any(p in ("", ".", "..") for p in clean.split("/")):
        raise ValueError(f"specs_dir must not contain '..' path traversal (got {specs_dir!r})")
    return clean


def is_ignored_spec_filename(name: Any) -> bool:
    if not isinstance(name, str) or not name.strip():
        return True
    base = Path(name.strip()).name
    if not base.lower().endswith(".md"):
        return True
    if base.startswith("_"):
        return True
    if _DRAFT_FILENAME_RE.match(base):
        return True
    return False


def _derive_title_from_filename(fallback_name: str) -> str:
    stem = Path(str(fallback_name or "spec.md")).stem
    return re.sub(r"[-_]+", " ", stem).strip() or stem


def parse_spec_metadata(markdown: str, fallback_name: str = "spec.md") -> Dict[str, Any]:
    """Extracts spec title and draft status from frontmatter and first 30 non-empty lines."""
    fallback_title = _derive_title_from_filename(fallback_name)
    if not isinstance(markdown, str) or not markdown.strip():
        return {"title": fallback_title, "is_draft": True, "draft_reason": "empty-file"}

    title: Optional[str] = None
    is_draft = False
    draft_reason: Optional[str] = None
    body = markdown

    fm = parse_frontmatter(markdown)
    if isinstance(fm, Mapping) and fm.get("valid"):
        body = str(fm.get("body") or "")
        fields = fm.get("fields") if isinstance(fm.get("fields"), Mapping) else {}
        for k, v in fields.items():
            kl = str(k).lower()
            vs = str(v or "").strip()
            if kl == "title" and vs:
                title = vs
            elif kl == "draft" and re.match(r"^(?:true|yes|1)$", vs, re.IGNORECASE):
                is_draft = True
                draft_reason = "frontmatter:draft"
            elif kl == "status" and _FM_DRAFT_STATUS_RE.search(vs):
                is_draft = True
                draft_reason = f"frontmatter:status={vs}"

    non_empty = 0
    in_fence = False
    for raw_line in body.splitlines():
        trimmed = raw_line.strip()
        if trimmed.startswith("```") or trimmed.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence or not trimmed:
            continue
        non_empty += 1
        if not title:
            m_h1 = re.match(r"^#\s+(.+)$", trimmed)
            if m_h1:
                title = re.sub(r"\s*#+\s*$", "", m_h1.group(1)).strip()
        if not is_draft and non_empty <= 30:
            if _HDR_DRAFT_STATUS_RE.match(trimmed):
                is_draft = True
                draft_reason = "header:status-draft"
            elif _HDR_DRAFT_HEADING_RE.match(trimmed):
                is_draft = True
                draft_reason = "header:draft-heading"
        if title and (is_draft or non_empty >= 30):
            break

    return {
        "title": title or fallback_title,
        "is_draft": is_draft,
        "draft_reason": draft_reason,
    }


def resolve_specs_base_ref(repo: Mapping[str, Any]) -> Dict[str, Any]:
    specs_dir = normalize_specs_dir(repo.get("specs_dir") if isinstance(repo, Mapping) else "specs")
    repo_path = str(repo.get("local_path") or "").strip() if isinstance(repo, Mapping) else ""
    if not repo_path:
        return {"ref": None, "tree_sha": None, "specs_dir": specs_dir}

    scan = resolve_committed_scan_ref(repo)
    chosen_ref = scan["ref"] if scan else None
    if not chosen_ref:
        return {"ref": None, "tree_sha": None, "specs_dir": specs_dir}

    tree_sha = git_get_blob_sha(repo_path, chosen_ref, specs_dir)
    eff_ref = chosen_ref
    if not tree_sha:
        def_ref = resolve_committed_default_ref(repo)
        if def_ref and def_ref != chosen_ref:
            fb_sha = git_get_blob_sha(repo_path, def_ref, specs_dir)
            if fb_sha:
                tree_sha = fb_sha
                eff_ref = def_ref

    return {"ref": eff_ref, "tree_sha": tree_sha, "specs_dir": specs_dir}


def scan_specs_trigger(
    repo: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Committed-only `specs/` head-of-line queue scanner (`active` + `maintenance` repos)."""
    if not isinstance(repo, Mapping) or repo.get("mode") not in ("active", "maintenance"):
        return {
            "signals": [],
            "pending_specs": [],
            "tree_sha": None,
            "ref": None,
            "cached": False,
            "cache_entry": None,
        }

    repo_id = str(repo.get("id") or "")
    base = resolve_specs_base_ref(repo)
    ref, tree_sha, specs_dir = base["ref"], base["tree_sha"], base["specs_dir"]
    if not ref or not tree_sha:
        return {
            "signals": [],
            "pending_specs": [],
            "tree_sha": None,
            "ref": ref,
            "cached": False,
            "cache_entry": None,
        }

    blob_cache = ((state.get("file_blob_sha_by_repo") or {}).get(repo_id) or {}).get("specs")
    used_cache = False
    files_by_path: Dict[str, Dict[str, Any]] = {}

    if (
        isinstance(blob_cache, Mapping)
        and blob_cache.get("tree_sha") == tree_sha
        and blob_cache.get("specs_dir") == specs_dir
        and isinstance(blob_cache.get("files_by_path"), Mapping)
    ):
        files_by_path = dict(blob_cache["files_by_path"])
        used_cache = True
    else:
        prev_files = (
            blob_cache.get("files_by_path")
            if isinstance(blob_cache, Mapping) and isinstance(blob_cache.get("files_by_path"), Mapping)
            else {}
        )
        _, entries = git_list_tree_at_ref(repo["local_path"], ref, specs_dir)
        # Only direct child markdown blobs inside specs_dir (ignore subdirectories like drafts/, archive/)
        direct_blobs = [
            e
            for e in entries
            if e.get("type") == "blob"
            and "/" not in str(e.get("name") or "")
            and not is_ignored_spec_filename(e.get("name"))
        ]
        direct_blobs.sort(key=lambda e: str(e.get("name") or ""))

        for entry in direct_blobs:
            path = str(entry["path"])
            sha = str(entry["sha"])
            name = str(entry["name"])
            prev = prev_files.get(path)
            if isinstance(prev, Mapping) and prev.get("sha") == sha and isinstance(prev.get("is_draft"), bool):
                files_by_path[path] = dict(prev)
                continue
            content = git_show_file_at_ref(repo["local_path"], ref, path) or ""
            meta = parse_spec_metadata(content, name)
            files_by_path[path] = {
                "sha": sha,
                "name": name,
                "path": path,
                "title": meta["title"],
                "is_draft": meta["is_draft"],
                "draft_reason": meta["draft_reason"],
            }

    completed_map = (state.get("completed_specs_by_repo") or {}).get(repo_id) or {}
    skipped_map = (state.get("skipped_specs_by_repo") or {}).get(repo_id) or {}
    task_attempts = state.get("task_attempts") or {}
    now = now_iso or _utc_now_iso()

    pending_specs: List[Dict[str, Any]] = []
    for path in sorted(files_by_path.keys()):
        info = files_by_path[path]
        if info.get("is_draft"):
            continue
        sha = str(info.get("sha") or "")
        comp = completed_map.get(path)
        if isinstance(comp, Mapping) and comp.get("content_hash") == sha:
            continue
        sk = skipped_map.get(path)
        if isinstance(sk, Mapping) and sk.get("content_hash") == sha:
            continue
        pending_specs.append(info)

    signals: List[Dict[str, Any]] = []
    if pending_specs:
        head = pending_specs[0]
        signal_id = f"human-spec:{repo_id}:{head['path']}@{str(head['sha'])[:12]}"
        attempt = task_attempts.get(signal_id) if isinstance(task_attempts, Mapping) else None
        is_blocked = isinstance(attempt, Mapping) and attempt.get("status") in (
            "blocked",
            "blocked-needs-human",
        )
        # Head-of-line blocking: if earliest pending spec is blocked, do NOT skip ahead!
        if not is_blocked:
            signals.append(
                {
                    "signal_id": signal_id,
                    "repo_id": repo_id,
                    "source_type": "human-spec",
                    "priority_tier": 1,
                    "priority_subrank": 3,
                    "summary": f"Committed spec {head['path']}: {head['title']}",
                    "raw_evidence_paths": [head["path"]],
                    "metadata": {
                        "spec_path": head["path"],
                        "spec_name": head["name"],
                        "spec_title": head["title"],
                        "spec_content_hash": head["sha"],
                        "ref": ref,
                    },
                    "discovered_at": now,
                }
            )

    cache_entry = {
        "tree_sha": tree_sha,
        "specs_dir": specs_dir,
        "files_by_path": files_by_path,
    }
    return {
        "signals": signals,
        "pending_specs": pending_specs,
        "tree_sha": tree_sha,
        "ref": ref,
        "cached": used_cache,
        "cache_entry": cache_entry,
    }
