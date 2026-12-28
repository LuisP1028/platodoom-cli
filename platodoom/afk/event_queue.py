"""Durable priority-ordered, canonical-deduped event queue (`event-queue.json`, `0o600`).

Features:
- Single-lock atomic persistence (`with_cross_process_lock` + `write_atomic_json`).
- Canonical deduplication shared across webhooks, Telegram commands, local watchers, and scanners.
- Bounded `X-GitHub-Delivery` deduplication ring (`<= 1,000`).
- Zero-CPU `threading.Condition` idle wakeup for Part 2 daemon loops.
"""

from __future__ import annotations

import datetime as _dt
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.paths import resolve_afk_paths
from platodoom.afk.state import (
    load_afk_state,
    record_webhook_delivery_id,
    with_cross_process_lock,
)
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json

EVENT_PRIORITIES: Dict[str, int] = {
    "catch_up_sync": 10,
    "webhook_sync": 10,
    "sleep_requeue": 15,
    "verify_pr_comment": 15,
    "human_unblocked": 20,
    "telegram_task": 20,
    "live_error": 30,
    "pr_feedback": 35,
    "rsi_review": 35,
    "human_spec": 40,
    "github_issue": 40,
    "approved_suggestion": 40,
    "manual_queue": 50,
    "suggestion_scan": 60,
    "goal_milestone": 70,
    "custom_chore_execute": 70,
    "propose_chore": 70,
    "exploratory_qa": 70,
}

MAX_DELIVERY_CACHE = 1_000
MAX_QUEUE_ITEMS = 500


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso_epoch(raw: Any) -> float:
    if not isinstance(raw, str) or not raw.strip():
        return 0.0
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return 0.0


def priority_for_work_signal(
    signal: Optional[Mapping[str, Any]],
    afk_state: Optional[Mapping[str, Any]] = None,
) -> int:
    if not isinstance(signal, Mapping):
        return 50
    sig_id = signal.get("signal_id")
    if isinstance(sig_id, str) and isinstance(afk_state, Mapping):
        attempt = (afk_state.get("task_attempts") or {}).get(sig_id)
        if isinstance(attempt, Mapping) and attempt.get("human_unblocked") is True:
            return EVENT_PRIORITIES["human_unblocked"]

    src = str(signal.get("source_type") or "")
    if src == "telegram-task":
        return EVENT_PRIORITIES["telegram_task"]
    if src == "live-error":
        return EVENT_PRIORITIES["live_error"]
    if src == "pr-feedback":
        return EVENT_PRIORITIES["pr_feedback"]
    if src == "human-spec":
        return EVENT_PRIORITIES["human_spec"]
    if src == "github-issue":
        meta = signal.get("metadata") if isinstance(signal.get("metadata"), Mapping) else {}
        if meta.get("approved_proposal"):
            return EVENT_PRIORITIES["approved_suggestion"]
        return EVENT_PRIORITIES["github_issue"]
    if src == "manual-queue":
        return EVENT_PRIORITIES["manual_queue"]
    if src == "goal-milestone":
        return EVENT_PRIORITIES["goal_milestone"]
    if src == "custom-chore":
        return EVENT_PRIORITIES["custom_chore_execute"]
    if src == "exploratory-qa":
        return EVENT_PRIORITIES["exploratory_qa"]
    return 40 if signal.get("priority_tier") == 1 else 70


def canonical_event_key(event: Optional[Mapping[str, Any]]) -> str:
    if not isinstance(event, Mapping):
        return ""
    dk = event.get("dedupe_key")
    if isinstance(dk, str) and dk.strip():
        return dk.strip()
    sig = event.get("signal")
    if isinstance(sig, Mapping):
        sid = sig.get("signal_id")
        if isinstance(sid, str) and sid.strip():
            return sid.strip()
    kind = str(event.get("kind") or "event")
    repo_id = str(event.get("repo_id") or "global")
    eid = str(event.get("id") or uuid.uuid4())
    return f"{kind}:{repo_id}:{eid}"


def _normalize_queue_shape(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {"version": 1, "items": []}
    raw_items = raw.get("items")
    items = [dict(x) for x in raw_items if isinstance(x, Mapping)] if isinstance(raw_items, list) else []
    ver = raw.get("version")
    return {
        "version": ver if isinstance(ver, int) and not isinstance(ver, bool) else 1,
        "items": items,
    }


def _sort_queue_items(items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def _key(it: Dict[str, Any]) -> tuple:
        prio = it.get("priority")
        p_val = int(prio) if isinstance(prio, (int, float)) and not isinstance(prio, bool) else 50
        ts = _parse_iso_epoch(it.get("enqueued_at"))
        return (p_val, ts, str(it.get("id") or ""))

    return sorted(items, key=_key)


def summarize_event_queue_store(raw: Any) -> Dict[str, Any]:
    store = _normalize_queue_shape(raw)
    by_kind: Dict[str, int] = {}
    for it in store["items"]:
        k = str(it.get("kind") or "unknown")
        by_kind[k] = by_kind.get(k, 0) + 1
    return {
        "depth": len(store["items"]),
        "by_kind": by_kind,
        "items": [
            {
                "id": it.get("id"),
                "kind": it.get("kind"),
                "dedupe_key": it.get("dedupe_key"),
                "priority": it.get("priority"),
                "repo_id": it.get("repo_id"),
                "source": it.get("source"),
                "enqueued_at": it.get("enqueued_at"),
            }
            for it in store["items"]
        ],
    }


class EventQueue:
    """Durable, priority-ordered, deduplicated event queue with zero-CPU condition wakeup."""

    def __init__(
        self,
        *,
        queue_path: Optional[Path | str] = None,
        state_path: Optional[Path | str] = None,
        logger: Any = None,
    ) -> None:
        paths = resolve_afk_paths()
        self.queue_path: Path = (
            Path(queue_path).expanduser().resolve() if queue_path else paths.event_queue_path
        )
        self.state_path: Path = (
            Path(state_path).expanduser().resolve() if state_path else paths.afk_state_path
        )
        self._logger = logger

        self._cond = threading.Condition()
        self._delivery_lock = threading.Lock()
        self._delivery_ring: Deque[str] = deque()
        self._delivery_set: Set[str] = set()

        try:
            init_state = load_afk_state(self.state_path)
            for did in init_state.get("handled_webhook_deliveries") or ():
                if isinstance(did, str) and did.strip() and did.strip() not in self._delivery_set:
                    clean = did.strip()
                    self._delivery_ring.append(clean)
                    self._delivery_set.add(clean)
            while len(self._delivery_ring) > MAX_DELIVERY_CACHE:
                evicted = self._delivery_ring.popleft()
                self._delivery_set.discard(evicted)
        except Exception:
            pass

    def _mutate_queue(self, mutator: Callable[[Dict[str, Any]], Any]) -> Any:
        with with_cross_process_lock(self.queue_path):
            store = _normalize_queue_shape(read_json_safe(self.queue_path))
            outcome = mutator(store)
            if len(store["items"]) > MAX_QUEUE_ITEMS:
                store["items"] = _sort_queue_items(store["items"])[:MAX_QUEUE_ITEMS]
            write_atomic_json(self.queue_path, store, fsync_dir=True, mode=0o600)
            return outcome

    def notify_wake(self) -> None:
        with self._cond:
            self._cond.notify_all()

    def enqueue(self, raw_event: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(raw_event, Mapping):
            raise ValueError("EventQueue.enqueue requires an event mapping")
        dedupe_key = canonical_event_key(raw_event)
        raw_id = raw_event.get("id")
        event_id = str(raw_id).strip() if isinstance(raw_id, str) and raw_id.strip() else str(uuid.uuid4())
        prio_raw = raw_event.get("priority")
        priority = (
            int(prio_raw)
            if isinstance(prio_raw, (int, float)) and not isinstance(prio_raw, bool)
            else 50
        )
        sig = raw_event.get("signal")
        repo_id = raw_event.get("repo_id")
        if repo_id is None and isinstance(sig, Mapping):
            repo_id = sig.get("repo_id")

        enq_at = raw_event.get("enqueued_at")
        normalized: Dict[str, Any] = {
            "id": event_id,
            "kind": str(raw_event.get("kind") or "work_signal"),
            "dedupe_key": dedupe_key,
            "priority": priority,
            "repo_id": repo_id,
            "source": str(raw_event.get("source") or "unknown"),
            "signal": dict(sig) if isinstance(sig, Mapping) else None,
            "payload": dict(raw_event["payload"]) if isinstance(raw_event.get("payload"), Mapping) else None,
            "enqueued_at": str(enq_at).strip() if isinstance(enq_at, str) and enq_at.strip() else _utc_now_iso(),
            "attempts": (
                int(raw_event["attempts"])
                if isinstance(raw_event.get("attempts"), int)
                and not isinstance(raw_event.get("attempts"), bool)
                else 0
            ),
        }

        def _mut(store: Dict[str, Any]) -> Dict[str, Any]:
            for existing in store["items"]:
                if canonical_event_key(existing) == dedupe_key:
                    existing_prio = existing.get("priority")
                    cur_p = (
                        int(existing_prio)
                        if isinstance(existing_prio, (int, float))
                        and not isinstance(existing_prio, bool)
                        else 50
                    )
                    existing["priority"] = min(cur_p, normalized["priority"])
                    if normalized["signal"] is not None:
                        existing["signal"] = normalized["signal"]
                    if normalized["payload"] is not None:
                        merged_payload = dict(existing.get("payload") or {})
                        merged_payload.update(normalized["payload"])
                        existing["payload"] = merged_payload
                    return {"enqueued": False, "deduplicated": True, "item": existing}
            store["items"].append(normalized)
            return {"enqueued": True, "deduplicated": False, "item": normalized}

        res = self._mutate_queue(_mut)
        self.notify_wake()
        return res

    def requeue_front(self, raw_event: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(raw_event, Mapping):
            return {"enqueued": False, "deduplicated": False, "item": None}
        cur_p = raw_event.get("priority")
        p_val = (
            min(int(cur_p), EVENT_PRIORITIES["sleep_requeue"])
            if isinstance(cur_p, (int, float)) and not isinstance(cur_p, bool)
            else EVENT_PRIORITIES["sleep_requeue"]
        )
        updated = dict(raw_event)
        updated["priority"] = p_val
        updated["source"] = raw_event.get("source") or "sleep-recovery"
        updated["enqueued_at"] = _utc_now_iso()
        return self.enqueue(updated)

    def pop_next(
        self,
        *,
        paused: bool = False,
        repos: Sequence[Mapping[str, Any]] = (),
        afk_state: Optional[Mapping[str, Any]] = None,
        target_repo_id: Optional[str] = None,
        can_dispatch: Optional[Callable[[Mapping[str, Any]], bool]] = None,
    ) -> Optional[Dict[str, Any]]:
        if paused:
            return None
        repo_by_id: Dict[str, Mapping[str, Any]] = {}
        for r in repos or ():
            if isinstance(r, Mapping) and r.get("id"):
                repo_by_id[str(r["id"])] = r

        def _mut(store: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            if not store["items"]:
                return None
            sorted_items = _sort_queue_items(store["items"])
            keep: List[Dict[str, Any]] = []
            chosen: Optional[Dict[str, Any]] = None

            for item in sorted_items:
                if chosen is not None:
                    keep.append(item)
                    continue

                item_repo = item.get("repo_id")
                if target_repo_id and item_repo and item_repo != target_repo_id:
                    keep.append(item)
                    continue

                if item_repo and repo_by_id:
                    repo = repo_by_id.get(str(item_repo))
                    if repo is not None and repo.get("mode") == "paused":
                        continue
                    if repo is None and item.get("kind") not in ("catch_up_sync", "rsi_review"):
                        continue

                if item.get("kind") == "work_signal":
                    sig = item.get("signal")
                    sig_id = sig.get("signal_id") if isinstance(sig, Mapping) else None
                    if sig_id and isinstance(afk_state, Mapping):
                        attempt = (afk_state.get("task_attempts") or {}).get(sig_id)
                        if isinstance(attempt, Mapping):
                            st = attempt.get("status")
                            if st in ("passed", "skipped", "ignored"):
                                continue
                            if st in ("blocked-needs-human", "blocked"):
                                keep.append(item)
                                continue

                if callable(can_dispatch):
                    try:
                        if not bool(can_dispatch(item)):
                            keep.append(item)
                            continue
                    except Exception:
                        keep.append(item)
                        continue

                chosen = item

            store["items"] = keep
            return chosen

        return self._mutate_queue(_mut)

    def wait_for_next(
        self,
        *,
        stop_event: threading.Event,
        is_paused: Callable[[], bool] = lambda: False,
        get_context: Callable[[], Mapping[str, Any]] = lambda: {},
        poll_fallback_sec: Optional[float] = None,
        timeout_sec: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        deadline = (
            time.monotonic() + max(0.05, float(timeout_sec))
            if timeout_sec is not None
            else None
        )
        while not stop_event.is_set():
            if not is_paused():
                ctx = dict(get_context() or {})
                eff_paused = bool(ctx.get("paused")) or bool(is_paused())
                nxt = self.pop_next(
                    paused=eff_paused,
                    repos=ctx.get("repos") or (),
                    afk_state=ctx.get("afk_state"),
                    target_repo_id=ctx.get("target_repo_id"),
                    can_dispatch=ctx.get("can_dispatch"),
                )
                if nxt is not None:
                    return nxt

            if deadline is not None and time.monotonic() >= deadline:
                return None

            with self._cond:
                if stop_event.is_set():
                    return None
                wait_timeout = (
                    max(0.05, float(poll_fallback_sec))
                    if poll_fallback_sec is not None
                    else 0.5
                )
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    wait_timeout = min(wait_timeout, remaining)
                self._cond.wait(timeout=wait_timeout)
        return None

    def is_duplicate_delivery(self, delivery_id: str) -> bool:
        clean = str(delivery_id or "").strip()
        if not clean:
            return False
        with self._delivery_lock:
            return clean in self._delivery_set

    def mark_delivery_seen(self, delivery_id: str) -> None:
        clean = str(delivery_id or "").strip()
        if not clean:
            return
        with self._delivery_lock:
            if clean not in self._delivery_set:
                self._delivery_ring.append(clean)
                self._delivery_set.add(clean)
                while len(self._delivery_ring) > MAX_DELIVERY_CACHE:
                    evicted = self._delivery_ring.popleft()
                    self._delivery_set.discard(evicted)
        record_webhook_delivery_id(clean, state_path=self.state_path)

    def get_summary(self) -> Dict[str, Any]:
        raw = read_json_safe(self.queue_path)
        return summarize_event_queue_store(raw)

    def ack(self, event_id: str) -> bool:
        clean = str(event_id or "").strip()
        if not clean:
            return False

        def _mut(store: Dict[str, Any]) -> bool:
            before = len(store["items"])
            store["items"] = [it for it in store["items"] if str(it.get("id") or "") != clean]
            return len(store["items"]) < before

        return bool(self._mutate_queue(_mut))
