"""Read-only 3-tier session diff generator for `platodoom rsi`.

Never inspects live git working trees. Resolves diffs strictly through:
- Tier 1a: `branch` (`git merge-base..branch`)
- Tier 1b: `merge-commit` (`git show -m --first-parent` on stage/plan merge commit)
- Tier 2a: `git-commits` (`git show` across reachable transcript commit SHAs)
- Tier 2b: `reconstructed-from-transcript` (with O(1) lazy `transcript_full.jsonl` hydration)
- Tier 2c: `None` (no code edits -> zero patch file written)
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union
from urllib.parse import unquote, urlparse

from .config import is_test_file_path
from .fs_utils import ensure_dir_cached, file_exists, stream_lines, write_atomic

EDIT_TOOL_NAMES: Set[str] = {
    "edit_file",
    "write_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_to_file",
    "write",
    "edit",
}

_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)
_RUN_ID_IN_TEXT_RE = re.compile(r"(\d{8}T\d{6}-\d+-[a-z0-9]+)", re.IGNORECASE)
_MERGE_BRANCH_SUBJECT_RE = re.compile(r"Merge branch '([^']+)'")
_LOG_MERGE_SHA_RE = re.compile(
    r"(?:Merge made by|merged?[^`\n]*`|commit\s+)([0-9a-f]{7,40})\b",
    re.IGNORECASE,
)
_QWEN_EDIT_HEADER_RE = re.compile(r"^\[([^\]#\n]+)(?:#[^\]]*)?\]")
_STEP_INDEX_RE = re.compile(r'"step_index"\s*:\s*(\d+)')

_CACHE_LOCK = threading.Lock()
_REPO_VALID_CACHE: Dict[str, bool] = {}
_REPO_MERGE_COMMIT_MAP_CACHE: Dict[str, Dict[str, str]] = {}
_REPO_MERGE_INFLIGHT: Dict[str, threading.Event] = {}


def clear_diff_caches() -> None:
    """Clears memoized git repository validity and merge-commit lookup caches."""
    with _CACHE_LOCK:
        _REPO_VALID_CACHE.clear()
        _REPO_MERGE_COMMIT_MAP_CACHE.clear()
        _REPO_MERGE_INFLIGHT.clear()


def _resolve_git_gh_exports() -> Tuple[Callable[..., Dict[str, bool]], Callable[..., Dict[str, bool]], Callable[..., Dict[str, bool]]]:
    """Resolves the locked §4.3 patch-export helpers from `platodoom.rsi.git_gh` if available."""
    try:
        from . import git_gh  # type: ignore[attr-defined]

        return (
            git_gh.export_branch_diff_to_patch,
            git_gh.export_merge_commit_diff_to_patch,
            git_gh.export_commit_list_diff_to_patch,
        )
    except ImportError:
        return (
            _fallback_export_branch_diff_to_patch,
            _fallback_export_merge_commit_diff_to_patch,
            _fallback_export_commit_list_diff_to_patch,
        )


def _run_git_readonly(repo_path: str, args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", repo_path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _verify_commitish(repo_path: str, ref: str) -> Optional[str]:
    res = _run_git_readonly(repo_path, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
    if res.returncode == 0:
        out = res.stdout.strip()
        return out or None
    return None


def _collect_git_batches_to_text(
    repo_path: str,
    arg_batches: Sequence[Sequence[str]],
    header_prefix: str = "",
) -> Tuple[Optional[str], bool]:
    """Runs read-only git diff/show invocations in memory without touching disk (for joint secret scrubbing)."""
    if not repo_path or not arg_batches:
        return None, False
    chunks: List[str] = []
    has_test_diff = False
    header_emitted = False
    try:
        for git_args in arg_batches:
            proc = subprocess.Popen(
                ["git", "-C", repo_path, *git_args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                if not line:
                    continue
                if not header_emitted and header_prefix:
                    header_emitted = True
                    chunks.append(header_prefix)
                chunks.append(line)
                if not has_test_diff and _inspect_diff_line_for_test_file(line.rstrip("\r\n")):
                    has_test_diff = True
            if proc.stderr is not None:
                proc.stderr.read()
            rc = proc.wait()
            if rc != 0:
                return None, False
        if not chunks:
            return None, False
        return "".join(chunks), has_test_diff
    except BaseException:
        return None, False


def _collect_branch_diff_text(repo_path: str, branch_name: str) -> Tuple[Optional[str], bool]:
    if not repo_path or not branch_name:
        return None, False
    target_ref: Optional[str] = None
    for candidate in (branch_name, f"origin/{branch_name}"):
        if _verify_commitish(repo_path, candidate):
            target_ref = candidate
            break
    if not target_ref:
        return None, False
    merge_base: Optional[str] = None
    for base_candidate in ("origin/main", "main", "origin/master", "master"):
        mb = _run_git_readonly(repo_path, ["merge-base", base_candidate, target_ref])
        if mb.returncode == 0 and mb.stdout.strip():
            merge_base = mb.stdout.strip()
            break
    if not merge_base:
        return None, False
    return _collect_git_batches_to_text(
        repo_path,
        [["diff", "--no-ext-diff", f"{merge_base}..{target_ref}"]],
    )


def _collect_merge_commit_diff_text(repo_path: str, commit_sha: str) -> Tuple[Optional[str], bool]:
    if not repo_path or not commit_sha:
        return None, False
    verified = _verify_commitish(repo_path, commit_sha)
    if not verified:
        return None, False
    return _collect_git_batches_to_text(
        repo_path,
        [["show", "-m", "--first-parent", "--no-ext-diff", "--format=", "--patch", verified]],
    )


def _collect_commit_list_diff_text(repo_path: str, commit_shas: Sequence[str]) -> Tuple[Optional[str], bool]:
    if not repo_path or not commit_shas:
        return None, False
    verified_shas: List[str] = []
    seen: Set[str] = set()
    for sha in commit_shas:
        v = _verify_commitish(repo_path, sha)
        if v and v not in seen:
            seen.add(v)
            verified_shas.append(v)
    if not verified_shas:
        return None, False
    batches = [
        ["show", "--no-ext-diff", "--format=", "--patch", sha]
        for sha in verified_shas
    ]
    return _collect_git_batches_to_text(repo_path, batches)


def _stream_git_batches_to_patch(
    repo_path: str,
    arg_batches: Sequence[Sequence[str]],
    dest_patch_path: Union[Path, str],
    header_prefix: str = "",
) -> Dict[str, bool]:
    if not repo_path or not arg_batches:
        return {"written": False, "has_test_diff": False}
    dest = Path(dest_patch_path)
    ensure_dir_cached(dest.parent)
    tmp_path = dest.parent / f".tmp-{os.getpid()}-{uuid.uuid4()}"

    bytes_written = 0
    has_test_diff = False
    header_emitted = False

    try:
        with open(tmp_path, "w", encoding="utf-8", buffering=64 * 1024, newline="\n") as out_fh:
            for git_args in arg_batches:
                proc = subprocess.Popen(
                    ["git", "-C", repo_path, *git_args],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                assert proc.stdout is not None
                for line in proc.stdout:
                    if not line:
                        continue
                    if not header_emitted and header_prefix:
                        header_emitted = True
                        out_fh.write(header_prefix)
                    out_fh.write(line)
                    bytes_written += len(line.encode("utf-8"))
                    if not has_test_diff and _inspect_diff_line_for_test_file(line.rstrip("\r\n")):
                        has_test_diff = True
                if proc.stderr is not None:
                    proc.stderr.read()
                rc = proc.wait()
                if rc != 0:
                    tmp_path.unlink(missing_ok=True)
                    return {"written": False, "has_test_diff": False}

            if bytes_written == 0:
                tmp_path.unlink(missing_ok=True)
                return {"written": False, "has_test_diff": False}

            out_fh.flush()
            os.fsync(out_fh.fileno())
        os.replace(tmp_path, dest)
        return {"written": True, "has_test_diff": has_test_diff}
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        return {"written": False, "has_test_diff": False}


def _fallback_export_branch_diff_to_patch(
    repo_path: Union[Path, str],
    branch_name: str,
    dest_patch_path: Union[Path, str],
) -> Dict[str, bool]:
    repo_str = str(repo_path) if repo_path else ""
    if not repo_str or not branch_name:
        return {"written": False, "has_test_diff": False}

    target_ref: Optional[str] = None
    for candidate in (branch_name, f"origin/{branch_name}"):
        if _verify_commitish(repo_str, candidate):
            target_ref = candidate
            break
    if not target_ref:
        return {"written": False, "has_test_diff": False}

    merge_base: Optional[str] = None
    for base_candidate in ("origin/main", "main", "origin/master", "master"):
        mb = _run_git_readonly(repo_str, ["merge-base", base_candidate, target_ref])
        if mb.returncode == 0 and mb.stdout.strip():
            merge_base = mb.stdout.strip()
            break
    if not merge_base:
        return {"written": False, "has_test_diff": False}

    return _stream_git_batches_to_patch(
        repo_str,
        [["diff", "--no-ext-diff", f"{merge_base}..{target_ref}"]],
        dest_patch_path,
    )


def _fallback_export_merge_commit_diff_to_patch(
    repo_path: Union[Path, str],
    commit_sha: str,
    dest_patch_path: Union[Path, str],
) -> Dict[str, bool]:
    repo_str = str(repo_path) if repo_path else ""
    if not repo_str or not commit_sha:
        return {"written": False, "has_test_diff": False}
    verified = _verify_commitish(repo_str, commit_sha)
    if not verified:
        return {"written": False, "has_test_diff": False}
    return _stream_git_batches_to_patch(
        repo_str,
        [["show", "-m", "--first-parent", "--no-ext-diff", "--format=", "--patch", verified]],
        dest_patch_path,
    )


def _fallback_export_commit_list_diff_to_patch(
    repo_path: Union[Path, str],
    commit_shas: Sequence[str],
    dest_patch_path: Union[Path, str],
) -> Dict[str, bool]:
    repo_str = str(repo_path) if repo_path else ""
    if not repo_str or not commit_shas:
        return {"written": False, "has_test_diff": False}

    unique_shas: List[str] = []
    seen: Set[str] = set()
    for raw in commit_shas:
        if isinstance(raw, str):
            clean = raw.strip()
            if _SHA_RE.match(clean) and clean not in seen:
                seen.add(clean)
                unique_shas.append(clean)

    reachable: List[str] = []
    for sha in unique_shas:
        full = _verify_commitish(repo_str, sha)
        if full and full not in reachable:
            reachable.append(full)
    if not reachable:
        return {"written": False, "has_test_diff": False}

    batches = [["show", "--no-ext-diff", "--format=", "--patch", sha] for sha in reachable]
    return _stream_git_batches_to_patch(
        repo_str,
        batches,
        dest_patch_path,
        header_prefix="# source: git-commits\n",
    )


def _check_is_git_repo(workspace_path: Optional[Union[Path, str]]) -> bool:
    if not workspace_path:
        return False
    normalized = str(Path(workspace_path).resolve())
    with _CACHE_LOCK:
        cached = _REPO_VALID_CACHE.get(normalized)
        if cached is not None:
            return cached
    valid = file_exists(Path(normalized) / ".git")
    with _CACHE_LOCK:
        _REPO_VALID_CACHE[normalized] = valid
    return valid


def _get_repo_merge_commit_map(workspace_path: Union[Path, str]) -> Dict[str, str]:
    """Thread-safe single-flight memoized `Map<branchName, mergeCommitSha>` per repository."""
    normalized = str(Path(workspace_path).resolve())
    while True:
        with _CACHE_LOCK:
            cached = _REPO_MERGE_COMMIT_MAP_CACHE.get(normalized)
            if cached is not None:
                return cached
            inflight = _REPO_MERGE_INFLIGHT.get(normalized)
            if inflight is None:
                inflight = threading.Event()
                _REPO_MERGE_INFLIGHT[normalized] = inflight
                is_owner = True
                break
            is_owner = False
        if not is_owner:
            inflight.wait()

    mapping: Dict[str, str] = {}
    try:
        res = _run_git_readonly(
            normalized,
            ["log", "--all", "--merges", "--grep=Merge branch '", "--format=%H\t%s"],
        )
        if res.returncode == 0 and res.stdout:
            for line in res.stdout.splitlines():
                if not line:
                    continue
                tab_idx = line.find("\t")
                if tab_idx <= 0:
                    continue
                sha = line[:tab_idx].strip()
                subject = line[tab_idx + 1 :]
                m = _MERGE_BRANCH_SUBJECT_RE.search(subject)
                if m and sha and m.group(1) not in mapping:
                    mapping[m.group(1)] = sha
    finally:
        with _CACHE_LOCK:
            _REPO_MERGE_COMMIT_MAP_CACHE[normalized] = mapping
            ev = _REPO_MERGE_INFLIGHT.pop(normalized, None)
            if ev is not None:
                ev.set()
    return mapping


def _inspect_diff_line_for_test_file(line: str) -> bool:
    if line.startswith("+++ b/"):
        rel_path = line[6:].strip()
        return bool(rel_path and is_test_file_path(rel_path))
    if line.startswith("diff --git "):
        b_idx = line.rfind(" b/")
        if b_idx != -1:
            rel_path = line[b_idx + 3 :].strip()
            if rel_path and is_test_file_path(rel_path):
                return True
        a_prefix = "diff --git a/"
        if line.startswith(a_prefix) and b_idx != -1:
            a_rel = line[len(a_prefix) : b_idx].strip()
            if a_rel and is_test_file_path(a_rel):
                return True
    return False


_SKIP_MUTATION_RE = re.compile(
    r"\b(?:test|it|describe|suite|context)\.(?:skip|only|fixme|todo)\s*\("
    r"|\b(?:xit|xdescribe|xtest|fit|fdescribe)\s*\("
    r"|@(?:unittest\.skip|pytest\.mark\.skip|pytest\.mark\.xfail)\b",
    re.IGNORECASE,
)
_ASSERTION_OR_TEST_RE = re.compile(
    r"\b(?:expect|assert|should)\s*(?:\(|\.[A-Za-z0-9_]+\s*\()"
    r"|\bassert\s+\S"
    r"|\bassert(?:Equal|StrictEqual|DeepEqual|DeepStrictEqual|Throws|Rejects|Match|Ok|NotEqual|DoesNotThrow)\s*\("
    r"|\b(?:test|it)\s*\("
    r"|\bdef\s+test_[A-Za-z0-9_]+\s*\("
    r"|\bfunc\s+Test[A-Za-z0-9_]+\s*\("
)
_COMMENT_LINE_RE = re.compile(r"^\s*(?://|/\*|\*|#)")


def detect_has_test_diff(patch_content: str) -> bool:
    """Scans unified diff headers to determine whether any test file was touched."""
    if not isinstance(patch_content, str) or not patch_content:
        return False
    for line in patch_content.split("\n"):
        if _inspect_diff_line_for_test_file(line):
            return True
    return False


def inspect_golden_test_mutations(patch_content: str) -> Dict[str, Any]:
    """Single-pass O(L) unified diff inspector for golden-test anti-reward-hacking enforcement.

    Detects deleted test files, renamed-out test files, newly added `.skip`/`.only`/`xit`/
    `pytest.mark.skip` guards, and net reductions in assertions/test cases in existing test files.
    """
    deleted_test_files: List[str] = []
    skipped_tests: List[Dict[str, str]] = []
    weakened_assertions: List[Dict[str, Any]] = []
    violations: List[str] = []

    if not isinstance(patch_content, str) or not patch_content:
        return {
            "eroded": False,
            "deleted_test_files": deleted_test_files,
            "skipped_tests": skipped_tests,
            "weakened_assertions": weakened_assertions,
            "violations": violations,
        }

    current_file: Optional[str] = None
    old_file: Optional[str] = None
    is_test_file = False
    is_new_file = False
    is_deleted_file = False
    is_renamed = False
    in_hunk = False
    removed_assertions = 0
    added_assertions = 0

    def _finalize_file() -> None:
        file_label = current_file or old_file
        if not file_label or not is_test_file:
            return
        if is_deleted_file and not is_renamed:
            deleted_test_files.append(file_label)
            violations.append(f"Deleted test file: {file_label}")
            return
        if (
            is_renamed
            and old_file
            and is_test_file_path(old_file)
            and current_file
            and not is_test_file_path(current_file)
        ):
            deleted_test_files.append(old_file)
            violations.append(f"Renamed test file out of test suite: {old_file} -> {current_file}")
            return
        if not is_new_file and not is_deleted_file and removed_assertions > added_assertions:
            weakened_assertions.append(
                {
                    "file": file_label,
                    "removed_count": removed_assertions,
                    "added_count": added_assertions,
                }
            )
            violations.append(
                f"Weakened assertions/test-cases in {file_label} (removed={removed_assertions}, added={added_assertions})"
            )

    def _reset_file_state(next_file: Optional[str], prev_file: Optional[str] = None) -> None:
        nonlocal current_file, old_file, is_test_file, is_new_file, is_deleted_file, is_renamed
        nonlocal in_hunk, removed_assertions, added_assertions
        current_file = next_file
        old_file = prev_file
        is_test_file = bool((next_file and is_test_file_path(next_file)) or (prev_file and is_test_file_path(prev_file)))
        is_new_file = False
        is_deleted_file = False
        is_renamed = False
        in_hunk = False
        removed_assertions = 0
        added_assertions = 0

    for raw_line in patch_content.split("\n"):
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        if line.startswith("diff --git "):
            _finalize_file()
            b_idx = line.rfind(" b/")
            a_idx = line.find(" a/")
            parsed_old = line[a_idx + 3 : b_idx].strip() if (a_idx != -1 and b_idx > a_idx) else None
            parsed_new = line[b_idx + 3 :].strip() if b_idx != -1 else None
            _reset_file_state(parsed_new, parsed_old)
            continue
        if line.startswith("new file mode "):
            is_new_file = True
            continue
        if line.startswith("deleted file mode "):
            is_deleted_file = True
            continue
        if line.startswith("rename from ") or line.startswith("rename to "):
            is_renamed = True
            continue
        if line.startswith("--- "):
            target = line[4:].strip()
            if target == "/dev/null":
                is_new_file = True
            elif target.startswith("a/"):
                old_file = target[2:]
                if not current_file:
                    current_file = old_file
                is_test_file = is_test_file or is_test_file_path(old_file)
            continue
        if line.startswith("+++ "):
            target = line[4:].strip()
            if target == "/dev/null":
                is_deleted_file = True
            elif target.startswith("b/"):
                current_file = target[2:]
                is_deleted_file = False
                is_test_file = is_test_file or is_test_file_path(current_file)
            continue
        if line.startswith("@@ "):
            in_hunk = True
            continue
        if not in_hunk or not is_test_file:
            continue

        if line.startswith("+") and not line.startswith("+++"):
            body = line[1:]
            if not _COMMENT_LINE_RE.match(body):
                if _SKIP_MUTATION_RE.search(body):
                    snippet = body.strip()[:200]
                    fl = current_file or old_file or "unknown"
                    skipped_tests.append({"file": fl, "line": snippet})
                    violations.append(f"Added test skip/only/fixme guard in {fl}: {snippet}")
                if _ASSERTION_OR_TEST_RE.search(body):
                    added_assertions += 1
        elif line.startswith("-") and not line.startswith("---"):
            body = line[1:]
            if not _COMMENT_LINE_RE.match(body) and _ASSERTION_OR_TEST_RE.search(body):
                removed_assertions += 1

    _finalize_file()

    return {
        "eroded": len(violations) > 0,
        "deleted_test_files": deleted_test_files,
        "skipped_tests": skipped_tests,
        "weakened_assertions": weakened_assertions,
        "violations": violations,
    }


def _unwrap_arg_value(val: Any) -> Any:
    if not isinstance(val, str):
        return val
    trimmed = val.strip()
    if (
        (trimmed.startswith('"') and trimmed.endswith('"') and len(trimmed) >= 2)
        or (trimmed.startswith("[") and trimmed.endswith("]"))
        or (trimmed.startswith("{") and trimmed.endswith("}"))
        or trimmed in ("true", "false", "null")
    ):
        try:
            return json.loads(trimmed)
        except json.JSONDecodeError:
            return val
    return val


def _unwrap_tool_args(raw_args: Any) -> Dict[str, Any]:
    if not isinstance(raw_args, dict):
        return {}
    return {k: _unwrap_arg_value(v) for k, v in raw_args.items()}


def _extract_run_id_from_sandcastle(
    sandcastle_branch: Optional[str],
    session_id: str,
) -> Optional[str]:
    for candidate in (sandcastle_branch, session_id):
        if isinstance(candidate, str) and candidate:
            m = _RUN_ID_IN_TEXT_RE.search(candidate)
            if m:
                return m.group(1)
    return None


def _read_tail_text(file_path: Union[Path, str], max_bytes: int = 12 * 1024) -> str:
    try:
        with open(file_path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            if size <= 0:
                return ""
            read_len = min(size, max_bytes)
            fh.seek(size - read_len, os.SEEK_SET)
            return fh.read(read_len).decode("utf-8", errors="replace")
    except OSError:
        return ""


def _collect_tier1b_merge_commit_candidates(
    *,
    session_id: str,
    workspace_path: str,
    sandcastle_branch: str,
    sandcastle_log_path: Optional[Union[Path, str]],
) -> List[str]:
    candidates: List[str] = []
    seen: Set[str] = set()

    def _push_sha(sha: Any) -> None:
        if isinstance(sha, str) and _SHA_RE.match(sha) and sha not in seen:
            seen.add(sha)
            candidates.append(sha)

    if sandcastle_branch:
        merge_map = _get_repo_merge_commit_map(workspace_path)
        _push_sha(merge_map.get(sandcastle_branch))

    run_id = _extract_run_id_from_sandcastle(sandcastle_branch, session_id)
    is_plan_or_merger = (
        isinstance(sandcastle_branch, str) and sandcastle_branch.startswith("agent/plan-")
    ) or (isinstance(session_id, str) and session_id.endswith("-branch-merger"))

    if run_id and is_plan_or_merger:
        merged_txt_path = Path(workspace_path) / "handoff" / run_id / "merged.txt"
        if file_exists(merged_txt_path):
            try:
                raw = merged_txt_path.read_text(encoding="utf-8", errors="replace")
                m = re.search(r"\b([0-9a-f]{7,40})\b", raw, re.IGNORECASE)
                if m:
                    _push_sha(m.group(1))
            except OSError:
                pass
        merge_map = _get_repo_merge_commit_map(workspace_path)
        _push_sha(merge_map.get(f"agent/plan-{run_id}"))

    if sandcastle_log_path and file_exists(sandcastle_log_path):
        tail = _read_tail_text(sandcastle_log_path)
        if tail:
            for m in _LOG_MERGE_SHA_RE.finditer(tail):
                _push_sha(m.group(1))

    return candidates


def _to_patch_rel_path(raw_path: Any, workspace_path: Optional[str]) -> Optional[str]:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    cleaned = raw_path.strip()
    if cleaned.startswith("file://"):
        try:
            cleaned = unquote(urlparse(cleaned).path)
        except ValueError:
            return None

    wt_marker = "/.sandcastle/worktrees/"
    wt_idx = cleaned.find(wt_marker)
    if wt_idx != -1:
        after_wt = cleaned[wt_idx + len(wt_marker) :]
        slash_idx = after_wt.find("/")
        if slash_idx != -1 and slash_idx + 1 < len(after_wt):
            return after_wt[slash_idx + 1 :]

    if workspace_path and os.path.isabs(cleaned):
        resolved_ws = str(Path(workspace_path).resolve())
        resolved_clean = str(Path(cleaned).resolve())
        try:
            rel = os.path.relpath(resolved_clean, resolved_ws)
        except ValueError:
            rel = ""
        if (
            os.name == "posix"
            and os.uname().sysname == "Darwin"
            and (rel.startswith("..") or os.path.isabs(rel))
            and resolved_clean.lower().startswith(f"{resolved_ws.lower()}{os.sep}")
        ):
            rel = resolved_clean[len(resolved_ws) + 1 :]
        if rel and not rel.startswith("..") and not os.path.isabs(rel):
            return posixpath.join(*rel.split(os.sep))

    normalized = cleaned.replace("\\", "/").lstrip("/")
    return normalized or None


def _split_lines_preserving_content(text: Any) -> List[str]:
    text_str = text if isinstance(text, str) else ("" if text is None else str(text))
    if not text_str:
        return []
    parts = text_str.replace("\r\n", "\n").split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _format_replacement_hunk(old_text: Any, new_text: Any) -> str:
    old_lines = _split_lines_preserving_content(old_text)
    new_lines = _split_lines_preserving_content(new_text)
    if not old_lines and not new_lines:
        return ""
    out = [f"@@ -1,{len(old_lines)} +1,{len(new_lines)} @@"]
    out.extend(f"-{ln}" for ln in old_lines)
    out.extend(f"+{ln}" for ln in new_lines)
    return "\n".join(out)


def _render_tool_call_to_patch_section(
    tool_call: Any,
    workspace_path: Optional[str],
) -> str:
    if not isinstance(tool_call, dict):
        return ""
    name = tool_call.get("name")
    if not isinstance(name, str) or name not in EDIT_TOOL_NAMES:
        return ""

    args = _unwrap_tool_args(tool_call.get("args"))

    if name == "edit" and isinstance(args.get("input"), str) and not args.get("path") and not args.get("Path"):
        raw_input = args["input"].replace("\r\n", "\n")
        header_match = _QWEN_EDIT_HEADER_RE.match(raw_input)
        rel_path = _to_patch_rel_path(header_match.group(1) if header_match else "unknown", workspace_path)
        if not rel_path:
            return ""
        body_lines = raw_input.split("\n")[1 if header_match else 0 :]
        diff_lines: List[str] = []
        for bl in body_lines:
            if bl.startswith("+") or bl.startswith("-"):
                diff_lines.append(bl)
            elif bl.strip():
                diff_lines.append(f" {bl}")
        if not diff_lines:
            return ""
        return "\n".join(
            [
                f"diff --git a/{rel_path} b/{rel_path}",
                f"--- a/{rel_path}",
                f"+++ b/{rel_path}",
                f"@@ -1,1 +1,{len(diff_lines)} @@",
                *diff_lines,
            ]
        )

    raw_path = (
        args.get("Path")
        if args.get("Path") is not None
        else args.get("TargetFile")
        if args.get("TargetFile") is not None
        else args.get("path")
        if args.get("path") is not None
        else args.get("file_path")
        if args.get("file_path") is not None
        else args.get("target_file")
    )
    rel_path = _to_patch_rel_path(raw_path, workspace_path)
    if not rel_path:
        return ""

    if name in ("write_file", "write_to_file", "write"):
        content = (
            args.get("Content")
            if args.get("Content") is not None
            else args.get("CodeContent")
            if args.get("CodeContent") is not None
            else args.get("content", "")
        )
        is_append = bool(args.get("Append"))
        new_lines = _split_lines_preserving_content(content)
        from_header = f"a/{rel_path}" if is_append else "/dev/null"
        old_range = "1,0" if is_append else "0,0"
        new_range = f"1,{len(new_lines)}" if new_lines else "0,0"
        lines = [f"diff --git a/{rel_path} b/{rel_path}"]
        if not is_append:
            lines.append("new file mode 100644")
        lines.extend(
            [
                f"--- {from_header}",
                f"+++ b/{rel_path}",
                f"@@ -{old_range} +{new_range} @@",
                *(f"+{ln}" for ln in new_lines),
            ]
        )
        return "\n".join(lines)

    if name in ("edit_file", "edit") and isinstance(args.get("diff"), str) and args["diff"].strip():
        raw_diff = args["diff"].replace("\r\n", "\n")
        if raw_diff.lstrip().startswith("diff --git "):
            return raw_diff.strip()
        diff_lines: List[str] = []
        for bl in raw_diff.split("\n"):
            if bl.startswith(("+", "-", "@@", " ", "---", "+++")):
                diff_lines.append(bl)
            elif bl:
                diff_lines.append(f" {bl}")
        if diff_lines:
            has_hunk = any(ln.startswith("@@") for ln in diff_lines)
            out_lines = [
                f"diff --git a/{rel_path} b/{rel_path}",
                f"--- a/{rel_path}",
                f"+++ b/{rel_path}",
            ]
            if not has_hunk:
                out_lines.append(f"@@ -1,1 +1,{len(diff_lines)} @@")
            out_lines.extend(diff_lines)
            return "\n".join(out_lines)

    hunks: List[str] = []
    edits_array = _unwrap_arg_value(
        args.get("Edits")
        if args.get("Edits") is not None
        else args.get("edits")
        if args.get("edits") is not None
        else args.get("ReplacementChunks")
    )
    if isinstance(edits_array, list) and edits_array:
        for item in edits_array:
            unwrapped_item = _unwrap_arg_value(item)
            if not isinstance(unwrapped_item, dict):
                continue
            target = _unwrap_arg_value(
                unwrapped_item.get("Target")
                if unwrapped_item.get("Target") is not None
                else unwrapped_item.get("TargetContent")
                if unwrapped_item.get("TargetContent") is not None
                else unwrapped_item.get("oldText")
                if unwrapped_item.get("oldText") is not None
                else unwrapped_item.get("old_text")
                if unwrapped_item.get("old_text") is not None
                else unwrapped_item.get("old_string", "")
            )
            replacement = _unwrap_arg_value(
                unwrapped_item.get("Replacement")
                if unwrapped_item.get("Replacement") is not None
                else unwrapped_item.get("ReplacementContent")
                if unwrapped_item.get("ReplacementContent") is not None
                else unwrapped_item.get("newText")
                if unwrapped_item.get("newText") is not None
                else unwrapped_item.get("new_text")
                if unwrapped_item.get("new_text") is not None
                else unwrapped_item.get("new_string", "")
            )
            hunk = _format_replacement_hunk("" if target is None else target, "" if replacement is None else replacement)
            if hunk:
                hunks.append(hunk)
    else:
        target = (
            args.get("Target")
            if args.get("Target") is not None
            else args.get("TargetContent")
            if args.get("TargetContent") is not None
            else args.get("oldText")
            if args.get("oldText") is not None
            else args.get("old_text")
            if args.get("old_text") is not None
            else args.get("old_string")
            if args.get("old_string") is not None
            else args.get("old_str", "")
        )
        replacement = (
            args.get("Replacement")
            if args.get("Replacement") is not None
            else args.get("ReplacementContent")
            if args.get("ReplacementContent") is not None
            else args.get("newText")
            if args.get("newText") is not None
            else args.get("new_text")
            if args.get("new_text") is not None
            else args.get("new_string")
            if args.get("new_string") is not None
            else args.get("new_str", "")
        )
        hunk = _format_replacement_hunk(target, replacement)
        if hunk:
            hunks.append(hunk)

    if not hunks:
        return ""

    return "\n".join(
        [
            f"diff --git a/{rel_path} b/{rel_path}",
            f"--- a/{rel_path}",
            f"+++ b/{rel_path}",
            *hunks,
        ]
    )


def _to_step_set(truncated_edit_step_indices: Optional[Iterable[int]]) -> Set[int]:
    out: Set[int] = set()
    if not truncated_edit_step_indices:
        return out
    for val in truncated_edit_step_indices:
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            out.add(val)
    return out


def _hydrate_truncated_edit_steps(
    transcript_full_path: Optional[Union[Path, str]],
    needed_steps: Set[int],
) -> Dict[int, List[Dict[str, Any]]]:
    """Lazily streams `transcript_full.jsonl` ONLY for `step_index in needed_steps` and stops immediately."""
    hydrated_by_step: Dict[int, List[Dict[str, Any]]] = {}
    if not needed_steps or not transcript_full_path or not file_exists(transcript_full_path):
        return hydrated_by_step

    remaining = set(needed_steps)
    for _line_no, line in stream_lines(transcript_full_path):
        if not line or not line.startswith("{"):
            continue
        m = _STEP_INDEX_RE.search(line)
        if not m:
            continue
        step_idx = int(m.group(1))
        if step_idx not in remaining:
            continue

        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            parsed = None

        if isinstance(parsed, dict) and isinstance(parsed.get("tool_calls"), list):
            step_edits: List[Dict[str, Any]] = []
            for tc in parsed["tool_calls"]:
                if isinstance(tc, dict) and tc.get("name") in EDIT_TOOL_NAMES:
                    step_edits.append(
                        {
                            "stepIndex": step_idx,
                            "step_index": step_idx,
                            "name": tc["name"],
                            "args": _unwrap_tool_args(tc.get("args")),
                        }
                    )
            if step_edits:
                hydrated_by_step[step_idx] = step_edits

        remaining.discard(step_idx)
        if not remaining:
            break

    return hydrated_by_step


def _normalize_export_res(res: Optional[Dict[str, Any]]) -> Tuple[bool, bool]:
    if not isinstance(res, dict):
        return (False, False)
    written = bool(res.get("written"))
    has_test = bool(
        res.get("has_test_diff") if "has_test_diff" in res else res.get("hasTestDiff", False)
    )
    return (written, has_test)


def reconstruct_diff_from_omp_changes(
    session_dir: Optional[Union[Path, str]],
    workspace_path: Optional[str] = None,
) -> str:
    """Reconstructs unified diff sections from optional `omp/<stem>/changes.jsonl` checkpoints."""
    if not session_dir:
        return ""
    omp_dir = Path(session_dir) / "omp"
    if not omp_dir.is_dir():
        return ""
    change_files = sorted(omp_dir.glob("*/changes.jsonl"))
    if not change_files:
        return ""

    sections: List[str] = []
    for cf in change_files:
        for _ln, line in stream_lines(cf):
            trimmed = line.strip()
            if not trimmed.startswith("{"):
                continue
            try:
                rec = json.loads(trimmed)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            raw_path = rec.get("path") or rec.get("file_path") or rec.get("target_file")
            rel = _to_patch_rel_path(raw_path, workspace_path)
            if not rel:
                continue
            diff_str = rec.get("diff") or rec.get("patch")
            if isinstance(diff_str, str) and diff_str.strip():
                if diff_str.lstrip().startswith("diff --git "):
                    sections.append(diff_str.strip())
                else:
                    sections.append(
                        "\n".join(
                            [
                                f"diff --git a/{rel} b/{rel}",
                                f"--- a/{rel}",
                                f"+++ b/{rel}",
                                diff_str.strip(),
                            ]
                        )
                    )
                continue
            before = rec.get("before") if rec.get("before") is not None else rec.get("oldText", "")
            after = rec.get("after") if rec.get("after") is not None else rec.get("newText", "")
            hunk = _format_replacement_hunk(before, after)
            if hunk:
                sections.append(
                    "\n".join(
                        [
                            f"diff --git a/{rel} b/{rel}",
                            f"--- a/{rel}",
                            f"+++ b/{rel}",
                            hunk,
                        ]
                    )
                )
    if not sections:
        return ""
    return "# source: reconstructed-from-omp-changes\n" + "\n".join(sections) + "\n"


def generate_session_diff(
    *,
    session_id: str,
    workspace_path: Optional[Union[Path, str]] = None,
    sandcastle_branch: Optional[str] = None,
    sandcastle_log_path: Optional[Union[Path, str]] = None,
    transcript_full_path: Optional[Union[Path, str]] = None,
    git_commit_shas: Optional[Sequence[str]] = None,
    edit_tool_calls: Optional[Sequence[Dict[str, Any]]] = None,
    truncated_edit_step_indices: Optional[Iterable[int]] = None,
    diffs_dir: Optional[Union[Path, str]] = None,
    return_raw_text_only: bool = False,
    session_dir: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """Generates a read-only unified diff patch for a session across Tiers 1a/1b/2a/2b/2c.

    When `return_raw_text_only=True`, collects raw diff text strictly in memory without writing
    unredacted patch files to disk (so callers pass `raw_diff_text` through `filter_and_persist_session`
    for 3-pass joint secret scrubbing + `0o600` persistence).
    """
    if not isinstance(session_id, str) or not session_id or "/" in session_id or ".." in session_id:
        raise ValueError(f"Invalid session_id for generate_session_diff: {session_id!r}")
    if not return_raw_text_only and not diffs_dir:
        raise ValueError("generate_session_diff requires diffs_dir when return_raw_text_only=False")

    dest_patch_path: Optional[Path] = None
    dest_patch_str: Optional[str] = None
    if not return_raw_text_only and diffs_dir:
        diffs_dir_path = Path(diffs_dir)
        ensure_dir_cached(diffs_dir_path)
        dest_patch_path = diffs_dir_path / f"{session_id}.patch"
        dest_patch_str = str(dest_patch_path)

    ws_str = str(workspace_path) if workspace_path else None
    valid_repo = _check_is_git_repo(ws_str)

    export_branch, export_merge, export_commits = _resolve_git_gh_exports()

    # Tier 1: Sandcastle / dedicated branch runs
    if valid_repo and ws_str and isinstance(sandcastle_branch, str) and sandcastle_branch.strip():
        clean_branch = sandcastle_branch.strip()

        # Tier 1a: live branch ref in git history
        if return_raw_text_only:
            raw_text, has_test = _collect_branch_diff_text(ws_str, clean_branch)
            if raw_text:
                return {
                    "diff_path": None,
                    "diff_source": "branch",
                    "has_test_diff": has_test,
                    "raw_diff_text": raw_text,
                }
        else:
            assert dest_patch_str is not None
            written, has_test = _normalize_export_res(
                export_branch(ws_str, clean_branch, dest_patch_str)
            )
            if written:
                return {
                    "diff_path": dest_patch_str,
                    "diff_source": "branch",
                    "has_test_diff": has_test,
                }

        # Tier 1b: deleted branch -> locate merge commit
        merge_candidates = _collect_tier1b_merge_commit_candidates(
            session_id=session_id,
            workspace_path=ws_str,
            sandcastle_branch=clean_branch,
            sandcastle_log_path=sandcastle_log_path,
        )
        for merge_sha in merge_candidates:
            if return_raw_text_only:
                raw_text, has_test = _collect_merge_commit_diff_text(ws_str, merge_sha)
                if raw_text:
                    return {
                        "diff_path": None,
                        "diff_source": "merge-commit",
                        "has_test_diff": has_test,
                        "raw_diff_text": raw_text,
                    }
            else:
                assert dest_patch_str is not None
                written, has_test = _normalize_export_res(
                    export_merge(ws_str, merge_sha, dest_patch_str)
                )
                if written:
                    return {
                        "diff_path": dest_patch_str,
                        "diff_source": "merge-commit",
                        "has_test_diff": has_test,
                    }

    # Tier 2a: branchless fallback -> reachable transcript commit SHAs
    if valid_repo and ws_str and git_commit_shas:
        unique_shas: List[str] = []
        seen_shas: Set[str] = set()
        for sha in git_commit_shas:
            if isinstance(sha, str):
                clean_sha = sha.strip()
                if _SHA_RE.match(clean_sha) and clean_sha not in seen_shas:
                    seen_shas.add(clean_sha)
                    unique_shas.append(clean_sha)
        if unique_shas:
            if return_raw_text_only:
                raw_text, has_test = _collect_commit_list_diff_text(ws_str, unique_shas)
                if raw_text:
                    return {
                        "diff_path": None,
                        "diff_source": "git-commits",
                        "has_test_diff": has_test,
                        "raw_diff_text": raw_text,
                    }
            else:
                assert dest_patch_str is not None
                written, has_test = _normalize_export_res(
                    export_commits(ws_str, unique_shas, dest_patch_str)
                )
                if written:
                    return {
                        "diff_path": dest_patch_str,
                        "diff_source": "git-commits",
                        "has_test_diff": has_test,
                    }

    # Tier 2b: reconstruct deterministically from edit/write tool calls
    raw_calls = list(edit_tool_calls) if edit_tool_calls else []
    needed_steps = _to_step_set(truncated_edit_step_indices)
    for tc in raw_calls:
        if isinstance(tc, dict) and tc.get("truncated"):
            idx = tc.get("stepIndex") if "stepIndex" in tc else tc.get("step_index")
            if isinstance(idx, int) and not isinstance(idx, bool) and idx >= 0:
                needed_steps.add(idx)

    if raw_calls or needed_steps:
        hydrated_by_step = _hydrate_truncated_edit_steps(transcript_full_path, needed_steps)
        effective_calls: List[Dict[str, Any]] = []
        replaced_steps: Set[int] = set()
        for tc in raw_calls:
            if not isinstance(tc, dict):
                continue
            step_idx = tc.get("stepIndex") if "stepIndex" in tc else tc.get("step_index")
            if isinstance(step_idx, int) and not isinstance(step_idx, bool) and step_idx in hydrated_by_step:
                if step_idx not in replaced_steps:
                    replaced_steps.add(step_idx)
                    effective_calls.extend(hydrated_by_step[step_idx])
            else:
                effective_calls.append(tc)

        for step_idx, step_calls in hydrated_by_step.items():
            if step_idx not in replaced_steps:
                effective_calls.extend(step_calls)

        sections: List[str] = []
        for call in effective_calls:
            rendered = _render_tool_call_to_patch_section(call, ws_str)
            if rendered:
                sections.append(rendered)

        if sections:
            patch_content = "# source: reconstructed-from-transcript\n" + "\n".join(sections) + "\n"
            has_test_diff = detect_has_test_diff(patch_content)
            if return_raw_text_only:
                return {
                    "diff_path": None,
                    "diff_source": "reconstructed-from-transcript",
                    "has_test_diff": has_test_diff,
                    "raw_diff_text": patch_content,
                }
            assert dest_patch_path is not None and dest_patch_str is not None
            write_atomic(dest_patch_path, patch_content, fsync_dir=False, mode=0o600)
            return {
                "diff_path": dest_patch_str,
                "diff_source": "reconstructed-from-transcript",
                "has_test_diff": has_test_diff,
            }

    # Tier 2b-omp: fallback to optional `omp/<stem>/changes.jsonl` checkpoints
    omp_patch = reconstruct_diff_from_omp_changes(session_dir, ws_str)
    if omp_patch:
        has_test_diff = detect_has_test_diff(omp_patch)
        if return_raw_text_only:
            return {
                "diff_path": None,
                "diff_source": "reconstructed-from-omp-changes",
                "has_test_diff": has_test_diff,
                "raw_diff_text": omp_patch,
            }
        assert dest_patch_path is not None and dest_patch_str is not None
        write_atomic(dest_patch_path, omp_patch, fsync_dir=False, mode=0o600)
        return {
            "diff_path": dest_patch_str,
            "diff_source": "reconstructed-from-omp-changes",
            "has_test_diff": has_test_diff,
        }

    # Tier 2c: pure Q&A / planning / research session -> zero patch file written
    out: Dict[str, Any] = {
        "diff_path": None,
        "diff_source": None,
        "has_test_diff": False,
    }
    if return_raw_text_only:
        out["raw_diff_text"] = None
    return out
