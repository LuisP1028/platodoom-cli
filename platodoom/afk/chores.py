"""Event-driven & calendar-scheduled custom chores, 60s ticker, and `propose_only` Part 2 hook."""

from __future__ import annotations

import datetime as _dt
import re
import threading
from pathlib import Path
from typing import Any, Callable, ContextManager, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import SchemaValidationError
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.state import load_afk_state, record_chore_run
from platodoom.afk.suggestions import compute_suggestion_fingerprint, publish_suggestion_card

_WEEKDAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

PROPOSE_CHORE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["findings"],
    "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "maxItems": 5,
            "items": {
                "type": "object",
                "required": ["title", "rationale"],
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string", "minLength": 3, "maxLength": 160},
                    "rationale": {"type": "string", "minLength": 3, "maxLength": 800},
                    "evidence_paths": {"type": "array", "items": {"type": "string"}},
                    "evidence_excerpt": {"type": "string", "maxLength": 500},
                    "file_path": {"type": "string"},
                },
            },
        },
    },
}


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _build_chore_queue_item(
    *,
    repo: Mapping[str, Any],
    chore: Mapping[str, Any],
    dedupe_key: str,
    event_meta: Mapping[str, Any],
    now_iso: str,
) -> Dict[str, Any]:
    repo_id = str(repo["id"])
    chore_id = str(chore["id"])
    instruction = str(chore.get("instruction") or "")
    mode = str(chore.get("mode") or "propose_only")

    if mode == "execute":
        sig_id = f"custom-chore:{repo_id}:{chore_id}:{dedupe_key}"
        return {
            "kind": "work_signal",
            "dedupe_key": sig_id,
            "priority": EVENT_PRIORITIES["custom_chore_execute"],
            "repo_id": repo_id,
            "source": "chore-ticker",
            "signal": {
                "signal_id": sig_id,
                "repo_id": repo_id,
                "source_type": "custom-chore",
                "priority_tier": 2,
                "priority_subrank": 2,
                "summary": f"Custom Chore [{chore_id}] ({repo_id}): {instruction[:140]}",
                "raw_evidence_paths": [],
                "metadata": {
                    "chore_id": chore_id,
                    "chore_instruction": instruction,
                    "chore_mode": "execute",
                    "event_key": dedupe_key,
                    **dict(event_meta or {}),
                },
                "discovered_at": now_iso,
            },
            "enqueued_at": now_iso,
        }

    return {
        "kind": "propose_chore",
        "dedupe_key": f"propose-chore:{repo_id}:{chore_id}:{dedupe_key}",
        "priority": EVENT_PRIORITIES["propose_chore"],
        "repo_id": repo_id,
        "source": "chore-ticker",
        "payload": {
            "repo_id": repo_id,
            "chore": dict(chore),
            "event_key": dedupe_key,
            "event_meta": dict(event_meta or {}),
        },
        "enqueued_at": now_iso,
    }


def evaluate_event_chores_for_repo(
    *,
    repo: Mapping[str, Any],
    event_type: str,
    event_key: str,
    commit_sha: Optional[str] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    afk_state: Optional[Mapping[str, Any]] = None,
    event_queue: Optional[EventQueue] = None,
    logger: Any = None,
    state_path: Optional[Path | str] = None,
) -> Dict[str, List[str]]:
    """Evaluates enabled event chores (`on_pr_merged`, `on_push`, `on_deploy_failed`) with idempotent dedupe."""
    if not isinstance(repo, Mapping) or repo.get("mode") == "paused":
        return {"enqueued_chore_ids": []}
    chores = repo.get("chores") if isinstance(repo.get("chores"), list) else []
    matching = [
        c
        for c in chores
        if isinstance(c, Mapping)
        and c.get("enabled") is True
        and isinstance(c.get("trigger"), Mapping)
        and c["trigger"].get("type") == "event"
        and c["trigger"].get("event") == event_type
    ]
    if not matching:
        return {"enqueued_chore_ids": []}

    state = afk_state if isinstance(afk_state, Mapping) else load_afk_state(state_path)
    repo_id = str(repo["id"])
    now_iso = _utc_now_iso()
    enqueued_ids: List[str] = []

    for chore in matching:
        cid = str(chore["id"])
        prev = ((state.get("chore_runs_by_repo") or {}).get(repo_id) or {}).get(cid)
        if isinstance(prev, Mapping):
            if prev.get("last_event_key") == event_key:
                continue
            if commit_sha and prev.get("last_commit_sha") == commit_sha and event_type != "on_deploy_failed":
                continue

        item = _build_chore_queue_item(
            repo=repo,
            chore=chore,
            dedupe_key=event_key,
            event_meta={"event_type": event_type, "commit_sha": commit_sha, **dict(metadata or {})},
            now_iso=now_iso,
        )
        if event_queue is not None:
            event_queue.enqueue(item)
        record_chore_run(
            repo_id,
            cid,
            event_key=event_key,
            commit_sha=commit_sha,
            status="enqueued",
            state_path=state_path,
        )
        enqueued_ids.append(cid)

    return {"enqueued_chore_ids": enqueued_ids}


def evaluate_due_calendar_chores(
    *,
    repos: Sequence[Mapping[str, Any]],
    afk_state: Optional[Mapping[str, Any]] = None,
    now_dt: Optional[_dt.datetime] = None,
    event_queue: Optional[EventQueue] = None,
    logger: Any = None,
    state_path: Optional[Path | str] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Evaluates enabled calendar chores deduped strictly per `(repo_id, chore_id, YYYY-MM-DD@HH:MM)`."""
    eligible = [
        r
        for r in (repos or ())
        if isinstance(r, Mapping)
        and r.get("mode") != "paused"
        and isinstance(r.get("chores"), list)
        and len(r["chores"]) > 0
    ]
    if not eligible:
        return {"enqueued": []}

    dt = now_dt if now_dt is not None else _dt.datetime.now()
    weekday = _WEEKDAY_NAMES[dt.weekday()]
    date_str = dt.strftime("%Y-%m-%d")
    cur_minutes = dt.hour * 60 + dt.minute
    now_iso = _utc_now_iso()

    state = afk_state if isinstance(afk_state, Mapping) else load_afk_state(state_path)
    enqueued: List[Dict[str, Any]] = []

    for repo in eligible:
        repo_id = str(repo["id"])
        for chore in repo["chores"]:
            if not isinstance(chore, Mapping) or chore.get("enabled") is not True:
                continue
            trig = chore.get("trigger")
            if not isinstance(trig, Mapping) or trig.get("type") != "schedule":
                continue
            days = trig.get("days")
            day_ok = days == "daily" or (isinstance(days, list) and weekday in [str(d).lower() for d in days])
            if not day_ok:
                continue
            t_str = str(trig.get("time") or "").strip()
            m = _HHMM_RE.match(t_str)
            if not m:
                continue
            sched_mins = int(m.group(1)) * 60 + int(m.group(2))
            if cur_minutes < sched_mins:
                continue
            slot_key = f"{date_str}@{t_str}"
            cid = str(chore["id"])
            prev = ((state.get("chore_runs_by_repo") or {}).get(repo_id) or {}).get(cid)
            if isinstance(prev, Mapping) and prev.get("last_slot_key") == slot_key:
                continue

            item = _build_chore_queue_item(
                repo=repo,
                chore=chore,
                dedupe_key=slot_key,
                event_meta={"schedule_slot": slot_key, "weekday": weekday},
                now_iso=now_iso,
            )
            if event_queue is not None:
                event_queue.enqueue(item)
            record_chore_run(
                repo_id,
                cid,
                slot_key=slot_key,
                status="enqueued",
                state_path=state_path,
            )
            enqueued.append({"repo_id": repo_id, "chore_id": cid, "slot_key": slot_key})

    return {"enqueued": enqueued}


class ChoreCalendarTicker:
    """Zero-LLM 60s background ticker for scheduled chores (`< 1 ms` when idle/paused)."""

    def __init__(
        self,
        *,
        get_repos: Callable[[], Sequence[Mapping[str, Any]]],
        get_state: Callable[[], Optional[Mapping[str, Any]]] = lambda: None,
        is_paused: Callable[[], bool] = lambda: False,
        event_queue: Optional[EventQueue] = None,
        state_path: Optional[Path | str] = None,
        interval_sec: float = 60.0,
        logger: Any = None,
    ) -> None:
        self._get_repos = get_repos
        self._get_state = get_state
        self._is_paused = is_paused
        self._event_queue = event_queue
        self._state_path = state_path
        self.interval_sec = max(0.05, float(interval_sec))
        self._logger = logger
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def tick_now(self, now_dt: Optional[_dt.datetime] = None) -> Dict[str, List[Dict[str, Any]]]:
        if self._stop_event.is_set() or self._is_paused():
            return {"enqueued": []}
        repos = list(self._get_repos() or ())
        has_sched = any(
            isinstance(r, Mapping)
            and r.get("mode") != "paused"
            and any(
                isinstance(c, Mapping)
                and c.get("enabled") is True
                and isinstance(c.get("trigger"), Mapping)
                and c["trigger"].get("type") == "schedule"
                for c in (r.get("chores") or ())
            )
            for r in repos
        )
        if not has_sched:
            return {"enqueued": []}
        state = self._get_state()
        return evaluate_due_calendar_chores(
            repos=repos,
            afk_state=state,
            now_dt=now_dt,
            event_queue=self._event_queue,
            logger=self._logger,
            state_path=self._state_path,
        )

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.interval_sec):
            try:
                self.tick_now()
            except Exception as exc:
                if self._logger is not None and hasattr(self._logger, "warn"):
                    self._logger.warn(f"[chores] Calendar ticker warning: {exc}")

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="platodoom-afk-chore-ticker",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_sec: float = 2.0) -> None:
        self._stop_event.set()
        t = self._thread
        self._thread = None
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=timeout_sec)


def validate_propose_chore_output(candidate: Any) -> Dict[str, Any]:
    """Strict schema validator for `propose_only` chore structured LLM output (`<= 5` findings)."""
    if not isinstance(candidate, dict):
        raise SchemaValidationError("propose_only chore output must be a JSON object", ["expected dict"])
    errors: List[str] = []
    allowed_root = {"summary", "findings"}
    for k in candidate.keys():
        if k not in allowed_root:
            errors.append(f"Unknown root key '{k}'")

    summary = candidate.get("summary")
    if summary is not None and not isinstance(summary, str):
        errors.append("summary must be a string")

    raw_findings = candidate.get("findings")
    if not isinstance(raw_findings, list):
        errors.append("findings must be an array")
        raw_findings = []
    elif len(raw_findings) > 5:
        errors.append(f"findings must contain at most 5 items (got {len(raw_findings)})")

    allowed_finding = {"title", "rationale", "evidence_paths", "evidence_excerpt", "file_path"}
    norm_findings: List[Dict[str, Any]] = []
    for idx, f in enumerate(raw_findings):
        pref = f"findings[{idx}]"
        if not isinstance(f, dict):
            errors.append(f"{pref} must be an object")
            continue
        for k in f.keys():
            if k not in allowed_finding:
                errors.append(f"Unknown key '{pref}.{k}'")
        title = f.get("title")
        rationale = f.get("rationale")
        if not isinstance(title, str) or len(title.strip()) < 3:
            errors.append(f"{pref}.title must be a string with length >= 3")
        if not isinstance(rationale, str) or len(rationale.strip()) < 3:
            errors.append(f"{pref}.rationale must be a string with length >= 3")
        ev_paths = f.get("evidence_paths")
        if ev_paths is not None and (
            not isinstance(ev_paths, list) or not all(isinstance(p, str) for p in ev_paths)
        ):
            errors.append(f"{pref}.evidence_paths must be a string[]")
        ev_ex = f.get("evidence_excerpt")
        if ev_ex is not None and not isinstance(ev_ex, str):
            errors.append(f"{pref}.evidence_excerpt must be a string")
        fp = f.get("file_path")
        if fp is not None and not isinstance(fp, str):
            errors.append(f"{pref}.file_path must be a string")

        if isinstance(title, str) and isinstance(rationale, str):
            norm_findings.append(
                {
                    "title": title.strip()[:160],
                    "rationale": rationale.strip()[:800],
                    "evidence_paths": [p.strip() for p in (ev_paths or []) if p.strip()],
                    "evidence_excerpt": ev_ex.strip()[:500] if isinstance(ev_ex, str) and ev_ex.strip() else None,
                    "file_path": fp.strip() if isinstance(fp, str) and fp.strip() else None,
                }
            )

    if errors:
        raise SchemaValidationError("Invalid propose_only chore output", errors)

    return {
        "summary": summary.strip() if isinstance(summary, str) else "",
        "findings": norm_findings,
    }


def run_propose_only_chore_turn(
    *,
    repo: Mapping[str, Any],
    chore: Mapping[str, Any],
    event_meta: Optional[Mapping[str, Any]] = None,
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    settings: Mapping[str, Any],
    structured_llm_runner: Optional[Callable[..., Dict[str, Any]]] = None,
    worktree_integrity_guard: Optional[Callable[[Path], ContextManager[Any]]] = None,
    logger: Any = None,
    stop_reason: Any = None,
    suggestions_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Executes a read-only `propose_only` chore using Part 2's injected LLM runner & worktree guard."""
    throw_if_operational_interruption(stop_reason)
    if not callable(structured_llm_runner):
        raise NotImplementedError(
            "run_propose_only_chore_turn requires Part 2's structured_llm_runner callback."
        )

    wt = Path(worktree_path).expanduser().resolve()
    raw_result: Dict[str, Any]
    if callable(worktree_integrity_guard):
        with worktree_integrity_guard(wt):
            raw_result = structured_llm_runner(
                repo=repo,
                chore=chore,
                event_meta=dict(event_meta or {}),
                worktree_path=wt,
                run_dir=Path(run_dir).expanduser().resolve(),
                turn_id=turn_id,
                json_schema=PROPOSE_CHORE_JSON_SCHEMA,
                settings=settings,
            )
    else:
        raw_result = structured_llm_runner(
            repo=repo,
            chore=chore,
            event_meta=dict(event_meta or {}),
            worktree_path=wt,
            run_dir=Path(run_dir).expanduser().resolve(),
            turn_id=turn_id,
            json_schema=PROPOSE_CHORE_JSON_SCHEMA,
            settings=settings,
        )

    validated = validate_propose_chore_output(raw_result)
    max_batch = int(((settings.get("suggestions") or {}).get("max_per_change_batch")) or 3)
    published: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for finding in validated["findings"][:max_batch]:
        fp = compute_suggestion_fingerprint(
            str(repo.get("id") or ""),
            kind=f"chore:{chore.get('id')}",
            file_path=finding.get("file_path"),
            summary=finding["title"],
        )
        res = publish_suggestion_card(
            repo,
            {**finding, "kind": f"chore:{chore.get('id')}", "fingerprint": fp},
            settings,
            logger=logger,
            suggestions_path=suggestions_path,
            env=env,
        )
        if res.get("published"):
            published.append(res["suggestion"])
        else:
            skipped.append(res)

    return {
        "ok": True,
        "summary": validated["summary"],
        "findings_count": len(validated["findings"]),
        "published": published,
        "skipped": skipped,
    }
