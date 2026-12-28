"""Pure stdlib, debounced, committed-only `.git/refs` and rotation-safe log watchers.

Guarantees:
- Uncommitted working-tree edits (e.g. modifying `specs/` without committing) NEVER fire git events.
- Commits on `afk-turn/`, `agent/`, or `repo.afk_branch` NEVER fire default-branch ref events.
- Rotation-safe log stat monitoring detects inode changes, truncations, appends, and recreations.
- `close()` cancels all pending debounce timers and joins the watcher thread cleanly (`0` stray threads).
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.afk.git_gh import resolve_committed_scan_ref

DEFAULT_DEBOUNCE_SEC = 1.5
DEFAULT_POLL_INTERVAL_SEC = 0.25


def resolve_git_dirs(repo_local_path: Path | str) -> Optional[Tuple[Path, Path]]:
    """Resolves `(git_dir, common_dir)` supporting both normal `.git/` dirs and worktree `.git` files."""
    repo_root = Path(repo_local_path).expanduser().resolve()
    dot_git = repo_root / ".git"
    if dot_git.is_dir():
        return dot_git, dot_git
    if dot_git.is_file():
        try:
            text = dot_git.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        if text.lower().startswith("gitdir:"):
            raw_target = text.split(":", 1)[1].strip()
            git_dir = Path(raw_target)
            if not git_dir.is_absolute():
                git_dir = (repo_root / git_dir).resolve()
            else:
                git_dir = git_dir.resolve()
            commondir_file = git_dir / "commondir"
            common_dir = git_dir
            if commondir_file.is_file():
                try:
                    rel_common = commondir_file.read_text(encoding="utf-8").strip()
                    if rel_common:
                        common_dir = (git_dir / rel_common).resolve()
                except OSError:
                    pass
            return git_dir, common_dir
    return None


def _is_ignored_ref_relpath(rel_posix: str, afk_branch: str) -> bool:
    if not rel_posix or rel_posix.endswith(".lock"):
        return True
    if "/afk-turn/" in f"/{rel_posix}" or rel_posix.startswith("afk-turn/"):
        return True
    if "/afk-saved/" in f"/{rel_posix}" or rel_posix.startswith("afk-saved/"):
        return True
    if "/agent/" in f"/{rel_posix}" or rel_posix.startswith("agent/"):
        return True
    if afk_branch and (
        rel_posix == f"refs/heads/{afk_branch}" or rel_posix == f"refs/remotes/origin/{afk_branch}"
    ):
        return True
    return False


def _snapshot_git_refs(
    git_dir: Path,
    common_dir: Path,
    afk_branch: str,
) -> Dict[str, Tuple[int, int, int]]:
    snap: Dict[str, Tuple[int, int, int]] = {}
    candidate_files: List[Tuple[str, Path]] = [
        ("HEAD", git_dir / "HEAD"),
        ("packed-refs", common_dir / "packed-refs"),
        ("FETCH_HEAD", git_dir / "FETCH_HEAD"),
    ]
    for sub in ("refs/heads", "refs/remotes/origin"):
        base = common_dir / sub
        if base.is_dir():
            for root, _, files in os.walk(base):
                root_p = Path(root)
                for fn in files:
                    fp = root_p / fn
                    try:
                        rel = fp.relative_to(common_dir).as_posix()
                    except ValueError:
                        continue
                    if _is_ignored_ref_relpath(rel, afk_branch):
                        continue
                    candidate_files.append((rel, fp))

    for key, fp in candidate_files:
        try:
            st = fp.stat()
            snap[key] = (int(st.st_ino), int(st.st_mtime_ns), int(st.st_size))
        except OSError:
            continue
    return snap


def _snapshot_log_file(log_path: Path) -> Optional[Tuple[int, int, int]]:
    try:
        st = log_path.stat()
        if not log_path.is_file():
            return None
        return (int(st.st_ino), int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return None


class LocalWatchers:
    """Debounced committed-only `.git/refs` and rotation-safe `server_log_paths` watcher."""

    def __init__(
        self,
        *,
        repos: Sequence[Mapping[str, Any]] = (),
        debounce_sec: float = DEFAULT_DEBOUNCE_SEC,
        poll_interval_sec: float = DEFAULT_POLL_INTERVAL_SEC,
        on_git_ref_change: Optional[Callable[[Dict[str, Any]], Any]] = None,
        on_server_log_change: Optional[Callable[[Dict[str, Any]], Any]] = None,
        logger: Any = None,
    ) -> None:
        self.debounce_sec = max(0.02, float(debounce_sec))
        self.poll_interval_sec = max(0.02, float(poll_interval_sec))
        self._on_git_ref_change = on_git_ref_change
        self._on_server_log_change = on_server_log_change
        self._logger = logger

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._timers: Dict[str, threading.Timer] = {}
        self._watched_repos: Dict[str, Dict[str, Any]] = {}
        self._events_emitted = 0

        self.sync_repos(repos)

    def sync_repos(self, next_repos: Sequence[Mapping[str, Any]]) -> Dict[str, int]:
        """Synchronizes watched non-paused repos without restarting unchanged watchers."""
        desired: Dict[str, Dict[str, Any]] = {}
        for repo in next_repos or ():
            if not isinstance(repo, Mapping):
                continue
            repo_id = str(repo.get("id") or "").strip()
            if not repo_id or repo.get("mode") == "paused":
                continue
            local_path = str(repo.get("local_path") or "").strip()
            if not local_path:
                continue
            desired[repo_id] = dict(repo)

        added = 0
        removed = 0
        with self._lock:
            for existing_id in list(self._watched_repos.keys()):
                if existing_id not in desired:
                    del self._watched_repos[existing_id]
                    self._cancel_timers_for_prefix(f"git:{existing_id}")
                    self._cancel_timers_for_prefix(f"log:{existing_id}:")
                    removed += 1

            for repo_id, repo in desired.items():
                if repo_id in self._watched_repos:
                    self._watched_repos[repo_id]["repo"] = repo
                    continue
                git_dirs = resolve_git_dirs(repo["local_path"])
                afk_branch = str(repo.get("afk_branch") or "")
                scan_ref = resolve_committed_scan_ref(repo) if git_dirs else None
                git_snap = (
                    _snapshot_git_refs(git_dirs[0], git_dirs[1], afk_branch) if git_dirs else {}
                )
                runtime = repo.get("runtime") if isinstance(repo.get("runtime"), Mapping) else {}
                raw_logs = runtime.get("server_log_paths") or []
                log_snaps: Dict[str, Optional[Tuple[int, int, int]]] = {}
                for lp in raw_logs:
                    if isinstance(lp, str) and lp.strip():
                        abs_lp = str(Path(lp.strip()).expanduser().resolve())
                        log_snaps[abs_lp] = _snapshot_log_file(Path(abs_lp))

                self._watched_repos[repo_id] = {
                    "repo": repo,
                    "git_dirs": git_dirs,
                    "afk_branch": afk_branch,
                    "last_committed_sha": scan_ref["sha"] if scan_ref else None,
                    "git_snap": git_snap,
                    "log_snaps": log_snaps,
                }
                added += 1

        return {"watched": len(self._watched_repos), "added": added, "removed": removed}

    def _cancel_timers_for_prefix(self, prefix: str) -> None:
        for key in list(self._timers.keys()):
            if key == prefix or key.startswith(prefix):
                t = self._timers.pop(key, None)
                if t is not None:
                    t.cancel()

    def _schedule_debounced(self, key: str, callback: Callable[[], None]) -> None:
        with self._lock:
            if self._stop_event.is_set():
                return
            existing = self._timers.pop(key, None)
            if existing is not None:
                existing.cancel()

            def _runner() -> None:
                with self._lock:
                    self._timers.pop(key, None)
                    if self._stop_event.is_set():
                        return
                try:
                    callback()
                except Exception as exc:
                    if self._logger is not None and hasattr(self._logger, "warn"):
                        self._logger.warn(f"[local-watchers] Callback error ({key}): {exc}")

            timer = threading.Timer(self.debounce_sec, _runner)
            timer.daemon = True
            self._timers[key] = timer
            timer.start()

    def _poll_once(self) -> None:
        with self._lock:
            items = list(self._watched_repos.items())

        for repo_id, entry in items:
            if self._stop_event.is_set():
                return
            repo = entry["repo"]
            git_dirs = entry["git_dirs"]
            if git_dirs is not None:
                new_snap = _snapshot_git_refs(git_dirs[0], git_dirs[1], entry["afk_branch"])
                if new_snap != entry["git_snap"]:
                    entry["git_snap"] = new_snap
                    scan_ref = resolve_committed_scan_ref(repo)
                    new_sha = scan_ref["sha"] if scan_ref else None
                    prev_sha = entry["last_committed_sha"]
                    if new_sha and new_sha != prev_sha:
                        entry["last_committed_sha"] = new_sha
                        payload = {
                            "repo_id": repo_id,
                            "repo": repo,
                            "before_sha": prev_sha,
                            "after_sha": new_sha,
                            "ref": scan_ref["ref"] if scan_ref else None,
                        }

                        def _emit_git(p: Dict[str, Any] = payload) -> None:
                            self._events_emitted += 1
                            if callable(self._on_git_ref_change):
                                self._on_git_ref_change(p)

                        self._schedule_debounced(f"git:{repo_id}", _emit_git)

            for abs_lp, prev_stat in list(entry["log_snaps"].items()):
                cur_stat = _snapshot_log_file(Path(abs_lp))
                if cur_stat != prev_stat:
                    entry["log_snaps"][abs_lp] = cur_stat
                    if cur_stat is not None:
                        rotated = prev_stat is not None and (
                            cur_stat[0] != prev_stat[0] or cur_stat[2] < prev_stat[2]
                        )
                        payload = {
                            "repo_id": repo_id,
                            "repo": repo,
                            "log_path": abs_lp,
                            "rotated": rotated,
                            "size": cur_stat[2],
                            "inode": cur_stat[0],
                        }

                        def _emit_log(p: Dict[str, Any] = payload) -> None:
                            self._events_emitted += 1
                            if callable(self._on_server_log_change):
                                self._on_server_log_change(p)

                        self._schedule_debounced(f"log:{repo_id}:{abs_lp}", _emit_log)

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.poll_interval_sec):
            self._poll_once()

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name="platodoom-afk-local-watchers",
                daemon=True,
            )
            self._thread.start()

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "running": bool(self._thread is not None and self._thread.is_alive()),
                "watched_repo_ids": sorted(self._watched_repos.keys()),
                "watched_repo_count": len(self._watched_repos),
                "pending_debounces": len(self._timers),
                "events_emitted": self._events_emitted,
            }

    def close(self, timeout_sec: float = 2.0) -> None:
        self._stop_event.set()
        with self._lock:
            for timer in list(self._timers.values()):
                timer.cancel()
            self._timers.clear()
            t = self._thread
            self._thread = None
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=timeout_sec)
