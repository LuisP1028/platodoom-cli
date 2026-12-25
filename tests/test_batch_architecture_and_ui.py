"""
End-to-End Architecture, Orchestrator, Conditional Colab Launcher, Live Studio HTTP Server,
and Bundle Digest Parity Verification Suite (`functional_specification_004.md`).

Owned exclusively by `architecture-implementer` (zero overlap with `storage-implementer`).
Compatible with both `python3 -m unittest` (pure stdlib) and `pytest`.
Automatically uses the real `platodoom.batch_queue`, `platodoom.gemini_compiler`, and
`notebooks/*_Batch.ipynb` modules once merged, while providing a contract-exact GCS-backed
fallback adapter when executed inside an isolated pre-merge worktree.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import http.cookiejar
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# In-Memory Strongly-Consistent GCS Store Double (Generation CAS + Metadata)
# ---------------------------------------------------------------------------
class LinearizableFakeGCSStore:
    """
    Thread-safe in-memory `FilmsGCSStore` implementation supporting `if_generation_match`
    preconditions (HTTP 412 on mismatch), `delimiter="/"` prefix partitioning, and
    custom object `metadata` (`bj_*` covering index).
    """

    def __init__(self, bucket: str = "platodoom-test-bucket", project_id: str = "986841091516") -> None:
        self.bucket = bucket
        self.project_id = project_id
        self._lock = threading.RLock()
        self._next_gen = 100
        self._objects: Dict[str, Dict[str, Any]] = {}

    def require_bucket(self) -> str:
        if not self.bucket:
            raise RuntimeError("GCS bucket not configured")
        return self.bucket

    def _check_precondition_locked(self, object_path: str, if_generation_match: Optional[int | str]) -> None:
        if if_generation_match is None:
            return
        expected = str(int(if_generation_match))
        cur = self._objects.get(object_path)
        if expected == "0":
            if cur is not None:
                from platodoom.gcs_storage import GCSPreconditionError

                raise GCSPreconditionError(f"412 Precondition Failed: {object_path} already exists")
            return
        actual = str(cur["generation"]) if cur is not None else None
        if actual != expected:
            from platodoom.gcs_storage import GCSPreconditionError

            raise GCSPreconditionError(
                f"412 Precondition Failed on {object_path}: expected={expected}, actual={actual}"
            )

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        if_generation_match: Optional[int | str] = None,
        conflict_policy: str = "replace",
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        _ = conflict_policy
        key = object_path.lstrip("/")
        with self._lock:
            self._check_precondition_locked(key, if_generation_match)
            self._next_gen += 1
            gen = str(self._next_gen)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            md = {str(k): str(v) for k, v in (custom_metadata or {}).items()}
            rec = {
                "name": key,
                "bucket": self.bucket,
                "generation": gen,
                "size": len(data),
                "contentType": content_type,
                "updated": now_iso,
                "metadata": md,
                "data": bytes(data),
                "gcs_uri": f"gs://{self.bucket}/{key}",
            }
            self._objects[key] = rec
            return {k: v for k, v in rec.items() if k != "data"}

    def put_json(
        self,
        object_path: str,
        payload: Mapping[str, Any],
        *,
        if_generation_match: Optional[int | str] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self.put_bytes(
            object_path,
            raw,
            content_type="application/json",
            if_generation_match=if_generation_match,
            custom_metadata=custom_metadata,
        )

    def get_json(self, object_path: str, *, default: Any = None) -> Tuple[Any, Optional[str]]:
        key = object_path.lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            if rec is None:
                return copy.deepcopy(default), None
            return json.loads(rec["data"].decode("utf-8")), str(rec["generation"])

    def cas_update_json(
        self,
        object_path: str,
        mutator_fn: Any,
        *,
        max_retries: int = 5,
        custom_metadata: Optional[Mapping[str, str]] = None,
        metadata_fn: Optional[Any] = None,
    ) -> Tuple[Dict[str, Any], str]:
        for _ in range(max_retries + 1):
            cur_doc, gen = self.get_json(object_path, default=None)
            next_doc = mutator_fn(copy.deepcopy(cur_doc))
            eff_md = metadata_fn(next_doc) if callable(metadata_fn) else custom_metadata
            try:
                written = self.put_json(
                    object_path,
                    next_doc,
                    if_generation_match=0 if gen is None else gen,
                    custom_metadata=eff_md,
                )
                return next_doc, str(written["generation"])
            except Exception as exc:
                if "412" in str(exc):
                    continue
                raise
        raise RuntimeError(f"CAS retries exhausted on {object_path}")

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        key = object_path.lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            if rec is None:
                return None
            return {k: v for k, v in rec.items() if k != "data"}

    def delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool:
        key = object_path.lstrip("/")
        with self._lock:
            existed = key in self._objects
            if not existed and not ignore_missing:
                raise FileNotFoundError(key)
            self._objects.pop(key, None)
            return existed

    def list_objects(
        self,
        prefix: str = "",
        *,
        delimiter: Optional[str] = None,
        max_results: int = 1000,
    ) -> Dict[str, Any]:
        clean_p = prefix.lstrip("/")
        out: List[Dict[str, Any]] = []
        prefixes_seen: set[str] = set()
        with self._lock:
            for key in sorted(self._objects.keys()):
                if not key.startswith(clean_p):
                    continue
                rest = key[len(clean_p) :]
                if delimiter and delimiter in rest:
                    prefixes_seen.add(clean_p + rest.split(delimiter, 1)[0] + delimiter)
                    continue
                rec = self._objects[key]
                out.append({k: copy.deepcopy(v) for k, v in rec.items() if k != "data"})
                if len(out) >= max_results:
                    break
        return {"items": out, "prefixes": sorted(prefixes_seen)}


# ---------------------------------------------------------------------------
# Pre-Merge Contract Adapter (Used ONLY if storage-implementer files aren't in worktree yet)
# ---------------------------------------------------------------------------
def _make_batch_notebook_template_json(queue_kind: str) -> Dict[str, Any]:
    cell1 = (
        '# Cell 1: Batch Worker Config & GCS Setup\n'
        'GCS_BUCKET = ""  #@param {type:"string"}\n'
        'GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}\n'
        'WORKER_ID = "worker_default"  #@param {type:"string"}\n'
        'PRELOAD_TURBO_LORA = False  #@param {type:"boolean"}\n'
        'LEASE_TTL_SEC = 900  #@param {type:"integer"}\n'
        'HEARTBEAT_INTERVAL_SEC = 60  #@param {type:"integer"}\n'
        'SESSION_SOFT_LIMIT_SEC = 36000  #@param {type:"integer"}\n'
        'NVME_MIN_FREE_GB = 15.0  #@param {type:"number"}\n'
        'PRECISION = "bf16"  #@param ["auto", "bf16", "fp8_scaled", "int8_convrot"]\n'
    )
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {
                "name": (
                    "MiniMax_H3_Episode_Batch.ipynb"
                    if queue_kind == "episodes"
                    else "MiniMax_H3_Character_Swap_Batch.ipynb"
                )
            }
        },
        "cells": [
            {"cell_type": "code", "metadata": {}, "outputs": [], "source": cell1.splitlines(keepends=True)},
            {"cell_type": "code", "metadata": {}, "outputs": [], "source": ["# Cell 2: ComfyUI Setup\n"]},
            {"cell_type": "code", "metadata": {}, "outputs": [], "source": ["# Cell 3: Warm Weights\n"]},
            {"cell_type": "code", "metadata": {}, "outputs": [], "source": ["# Cell 4: Boot ComfyUI\n"]},
            {
                "cell_type": "code",
                "metadata": {},
                "outputs": [],
                "source": [
                    "# Cell 5: Strict FIFO Drain Loop + Zero-Idle Unassign\n",
                    'print("PLATODOOM_BATCH_RECEIPT_JSON:" + "{}")\n',
                ],
            },
        ],
    }


def _ensure_peer_modules_available() -> None:
    try:
        import platodoom.batch_queue  # noqa: F401
    except ModuleNotFoundError:
        bq = types.ModuleType("platodoom.batch_queue")

        def _now_iso() -> str:
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

        def build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]:
            lease = job.get("lease") if isinstance(job.get("lease"), Mapping) else {}
            attempts = job.get("attempts") if isinstance(job.get("attempts"), Mapping) else {}
            err = job.get("error") if isinstance(job.get("error"), Mapping) else {}
            prog = job.get("progress") if isinstance(job.get("progress"), Mapping) else {}
            return {
                "bj_schema": "1",
                "bj_id": str(job.get("batch_job_id") or ""),
                "bj_queue": str(job.get("queue_kind") or "episodes"),
                "bj_state": str(job.get("state") or "QUEUED"),
                "bj_queued_at": str(job.get("queued_at") or ""),
                "bj_created_at": str(job.get("created_at") or ""),
                "bj_lease_exp": str(lease.get("lease_expires_epoch") or 0),
                "bj_attempt": str(attempts.get("attempt_count") or 0),
                "bj_max_attempts": str(attempts.get("max_attempts") or 3),
                "bj_channel": str(job.get("channel_id") or "knightcore"),
                "bj_source": str(job.get("source") or "studio"),
                "bj_aspect": str(job.get("aspect_ratio") or "9:16"),
                "bj_profile": str(job.get("render_profile_id") or job.get("render_profile") or "realism_30step"),
                "bj_exec_mode": str(job.get("execution_mode") or "episode"),
                "bj_target": str(job.get("target_id") or ""),
                "bj_progress": str(prog.get("label") or job.get("state") or "queued"),
                "bj_error_code": str(err.get("code") or ""),
            }

        def _inspect_one(gcs: Any, qk: str, now_ep: float) -> Dict[str, Any]:
            items = gcs.list_objects(f"queue/{qk}/", delimiter="/")
            counts = {
                "queue_kind": qk,
                "pending_compile_count": 0,
                "queued_count": 0,
                "stale_reclaimable_count": 0,
                "active_leased_count": 0,
                "failed_count": 0,
                "completed_count": 0,
                "cancelled_count": 0,
                "eligible_gpu_count": 0,
                "required_profiles": [],
            }
            req_profs = set()
            for it in items:
                if not str(it.get("name") or "").endswith(".json"):
                    continue
                md = it.get("metadata") or {}
                st = str(md.get("bj_state") or "QUEUED")
                prof = str(md.get("bj_profile") or "")
                try:
                    lexp = float(md.get("bj_lease_exp") or 0.0)
                except ValueError:
                    lexp = 0.0
                if st == "PENDING_COMPILE":
                    counts["pending_compile_count"] += 1
                elif st == "QUEUED":
                    counts["queued_count"] += 1
                    if prof:
                        req_profs.add(prof)
                elif st in ("CLAIMED", "RENDERING", "POST_PROCESSING"):
                    if lexp > 0 and lexp < now_ep:
                        counts["stale_reclaimable_count"] += 1
                        if prof:
                            req_profs.add(prof)
                    else:
                        counts["active_leased_count"] += 1
                elif st == "FAILED":
                    counts["failed_count"] += 1
                elif st == "COMPLETED":
                    counts["completed_count"] += 1
                elif st == "CANCELLED":
                    counts["cancelled_count"] += 1
            counts["eligible_gpu_count"] = counts["queued_count"] + counts["stale_reclaimable_count"]
            counts["required_profiles"] = sorted(req_profs)
            return counts

        def inspect_queues_demand(gcs: Any, *, now_epoch: Optional[float] = None) -> Dict[str, Any]:
            t0 = time.perf_counter()
            now_ep = float(now_epoch if now_epoch is not None else time.time())
            ep = _inspect_one(gcs, "episodes", now_ep)
            sw = _inspect_one(gcs, "swap", now_ep)
            return {
                "ok": True,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "episodes": ep,
                "swap": sw,
                "any_pending_compile": (ep["pending_compile_count"] + sw["pending_compile_count"]) > 0,
                "any_gpu_demand": (ep["eligible_gpu_count"] + sw["eligible_gpu_count"]) > 0,
            }

        def list_batch_queue_jobs(
            gcs: Any, *, queue_kind: Optional[str] = None, include_completed: bool = True, limit: int = 200
        ) -> Dict[str, Any]:
            demand = inspect_queues_demand(gcs)
            result: Dict[str, List[Dict[str, Any]]] = {"episodes": [], "swap": []}
            kinds = ("episodes", "swap") if not queue_kind else (queue_kind,)
            for qk in kinds:
                active_jobs = []
                term_jobs = []
                for it in gcs.list_objects(f"queue/{qk}/", delimiter="/"):
                    name = str(it.get("name") or "")
                    if not name.endswith(".json"):
                        continue
                    doc, _ = gcs.get_json(name)
                    if not isinstance(doc, dict):
                        continue
                    st = str(doc.get("state") or "QUEUED")
                    if st in ("COMPLETED", "CANCELLED") and not include_completed:
                        continue
                    if st in ("COMPLETED", "FAILED", "CANCELLED"):
                        term_jobs.append(doc)
                    else:
                        active_jobs.append(doc)
                active_jobs.sort(
                    key=lambda d: (str(d.get("queued_at") or d.get("created_at") or ""), str(d.get("batch_job_id") or ""))
                )
                term_jobs.sort(key=lambda d: str(d.get("updated_at") or ""), reverse=True)
                result[qk] = (active_jobs + term_jobs)[:limit]
            return {
                "ok": True,
                "episodes": result["episodes"],
                "swap": result["swap"],
                "counts": {"episodes": demand["episodes"], "swap": demand["swap"]},
            }

        def enqueue_studio_episode_job(
            store: Any, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio"
        ) -> Dict[str, Any]:
            pub = store.publish_episode_manifest(channel_id, manifest)
            ep_id = str(pub["episode_id"])
            ep_doc = pub.get("episode") or manifest
            rp = ep_doc.get("render_profile")
            rp_id = rp.get("profile_id") if isinstance(rp, Mapping) else str(rp or "realism_30step")
            vs = ep_doc.get("video_spec") if isinstance(ep_doc.get("video_spec"), Mapping) else {}
            ar = str(vs.get("aspect_ratio") or ep_doc.get("aspect_ratio") or "9:16")
            now = _now_iso()
            bj_id = f"bje_{int(time.time() * 1000000)}_{ep_id[-6:]}"
            job = {
                "schema_version": 1,
                "batch_job_id": bj_id,
                "queue_kind": "episodes",
                "state": "QUEUED",
                "source": source,
                "channel_id": channel_id,
                "channel_title": channel_id,
                "aspect_ratio": ar,
                "render_profile_id": rp_id,
                "render_profile": rp_id,
                "execution_mode": "episode",
                "watermark_enabled": bool(ep_doc.get("watermark_enabled", True)),
                "created_at": now,
                "queued_at": now,
                "updated_at": now,
                "completed_at": None,
                "target_id": ep_id,
                "manifest_object_path": str(pub.get("object_path") or f"channels/{channel_id}/episodes/{ep_id}/episode.json"),
                "clip_count": len(ep_doc.get("clips") or [1]),
                "completed_clips": [],
                "progress": {"stage": "queued", "label": "QUEUED", "clip_current": 0, "clip_total": len(ep_doc.get("clips") or [1])},
                "lease": {"worker_id": None, "lease_token": None, "lease_expires_epoch": 0.0},
                "attempts": {"attempt_count": 0, "max_attempts": 3, "history": []},
                "cancel_requested": False,
                "error": None,
                "outputs": None,
            }
            obj_path = f"queue/episodes/{bj_id}.json"
            store._gcs().put_json(obj_path, job, if_generation_match=0, custom_metadata=build_job_custom_metadata(job))
            return {"ok": True, "batch_job_id": bj_id, "queue_kind": "episodes", "object_path": obj_path, "job": job}

        def enqueue_studio_swap_job(
            store: Any, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio"
        ) -> Dict[str, Any]:
            pub = store.publish_swap_job_manifest(channel_id, manifest)
            jid = str(pub["job_id"])
            jdoc = pub.get("job") or manifest
            rp = jdoc.get("render_profile")
            rp_id = rp.get("profile_id") if isinstance(rp, Mapping) else str(rp or "swap_turbo_8step")
            now = _now_iso()
            bj_id = f"bjs_{int(time.time() * 1000000)}_{jid[-6:]}"
            job = {
                "schema_version": 1,
                "batch_job_id": bj_id,
                "queue_kind": "swap",
                "state": "QUEUED",
                "source": source,
                "channel_id": channel_id,
                "channel_title": channel_id,
                "aspect_ratio": "9:16",
                "render_profile_id": rp_id,
                "render_profile": rp_id,
                "execution_mode": str(jdoc.get("execution_mode") or "full_swap"),
                "watermark_enabled": bool(jdoc.get("watermark_enabled", True)),
                "created_at": now,
                "queued_at": now,
                "updated_at": now,
                "completed_at": None,
                "target_id": jid,
                "manifest_object_path": str(pub.get("object_path") or f"channels/{channel_id}/jobs/{jid}/swap_job.json"),
                "clip_count": 1,
                "completed_clips": [],
                "progress": {"stage": "queued", "label": "QUEUED", "clip_current": 0, "clip_total": 1},
                "lease": {"worker_id": None, "lease_token": None, "lease_expires_epoch": 0.0},
                "attempts": {"attempt_count": 0, "max_attempts": 3, "history": []},
                "cancel_requested": False,
                "error": None,
                "outputs": None,
            }
            obj_path = f"queue/swap/{bj_id}.json"
            store._gcs().put_json(obj_path, job, if_generation_match=0, custom_metadata=build_job_custom_metadata(job))
            return {"ok": True, "batch_job_id": bj_id, "queue_kind": "swap", "object_path": obj_path, "job": job}

        def _locate_job(gcs: Any, batch_job_id: str, queue_kind: Optional[str]) -> Tuple[str, str]:
            kinds = (queue_kind,) if queue_kind in ("episodes", "swap") else ("episodes", "swap")
            for qk in kinds:
                p = f"queue/{qk}/{batch_job_id}.json"
                if gcs.head_object(p) is not None:
                    return qk, p
            raise FileNotFoundError(f"Batch job '{batch_job_id}' not found")

        def cancel_batch_job(gcs: Any, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]:
            qk, obj_path = _locate_job(gcs, batch_job_id, queue_kind)

            def _mut(doc: Dict[str, Any]) -> Dict[str, Any]:
                doc["state"] = "CANCELLED"
                doc["cancel_requested"] = True
                doc["updated_at"] = _now_iso()
                doc["completed_at"] = doc["updated_at"]
                return doc

            updated, _ = gcs.cas_update_json(obj_path, _mut, metadata_fn=build_job_custom_metadata)
            return {"ok": True, "batch_job_id": batch_job_id, "queue_kind": qk, "job": updated}

        def retry_batch_job(gcs: Any, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]:
            qk, obj_path = _locate_job(gcs, batch_job_id, queue_kind)

            def _mut(doc: Dict[str, Any]) -> Dict[str, Any]:
                now = _now_iso()
                doc["state"] = "QUEUED" if doc.get("manifest_object_path") else "PENDING_COMPILE"
                doc["queued_at"] = now if doc["state"] == "QUEUED" else None
                doc["updated_at"] = now
                doc["completed_at"] = None
                doc["cancel_requested"] = False
                doc["error"] = None
                doc["attempts"] = {"attempt_count": 0, "max_attempts": 3, "history": []}
                return doc

            updated, _ = gcs.cas_update_json(obj_path, _mut, metadata_fn=build_job_custom_metadata)
            return {"ok": True, "batch_job_id": batch_job_id, "queue_kind": qk, "job": updated}

        def archive_expired_terminal_jobs(
            gcs: Any, *, older_than_hours: float = 48.0, max_to_archive: int = 50
        ) -> int:
            _ = (gcs, older_than_hours, max_to_archive)
            return 0

        bq.build_job_custom_metadata = build_job_custom_metadata
        bq.inspect_queues_demand = inspect_queues_demand
        bq.list_batch_queue_jobs = list_batch_queue_jobs
        bq.list_batch_jobs = list_batch_queue_jobs
        bq.enqueue_studio_episode_job = enqueue_studio_episode_job
        bq.enqueue_studio_swap_job = enqueue_studio_swap_job
        bq.cancel_batch_job = cancel_batch_job
        bq.retry_batch_job = retry_batch_job
        bq.archive_expired_terminal_jobs = archive_expired_terminal_jobs
        sys.modules["platodoom.batch_queue"] = bq

    try:
        import platodoom.gemini_compiler  # noqa: F401
    except ModuleNotFoundError:
        gc = types.ModuleType("platodoom.gemini_compiler")

        class FatalGeminiAuthOrBillingError(RuntimeError):
            def __init__(self, code: str, message: str, status_code: int = 401) -> None:
                super().__init__(message)
                self.code = code
                self.status_code = status_code

        def sweep_pending_compile_jobs(store: Any, **kwargs: Any) -> Dict[str, Any]:
            _ = (store, kwargs)
            return {
                "ok": True,
                "compiled_count": 0,
                "failed_count": 0,
                "skipped_locked_count": 0,
                "compiled_job_ids": [],
                "failed_jobs": [],
                "fatal_gemini_error": None,
            }

        gc.FatalGeminiAuthOrBillingError = FatalGeminiAuthOrBillingError
        gc.sweep_pending_compile_jobs = sweep_pending_compile_jobs
        sys.modules["platodoom.gemini_compiler"] = gc


_ensure_peer_modules_available()


class FakeChannelStore:
    """Lightweight ChannelGCSStore double backed by `LinearizableFakeGCSStore`."""

    def __init__(self, gcs: LinearizableFakeGCSStore, env: Optional[Mapping[str, str]] = None) -> None:
        self._gcs_inst = gcs
        self._env_map = dict(env or {})
        self._seq = 0

    def _gcs(self) -> LinearizableFakeGCSStore:
        return self._gcs_inst

    def _eff_env(self) -> Dict[str, str]:
        return dict(self._env_map)

    def sync_watermark_logo_to_gcs(self, **_: Any) -> Dict[str, Any]:
        self._gcs_inst.put_bytes("studio_assets/platodoom_logo.png", b"\x89PNG\r\n\x1a\nlogo")
        return {"ok": True, "synced": True}

    def gcs_console_object_url(self, object_path: str) -> str:
        return f"https://console.cloud.google.com/storage/browser/_details/{self._gcs_inst.bucket}/{object_path}"

    def gcs_console_prefix_url(self, prefix: str) -> str:
        return f"https://console.cloud.google.com/storage/browser/{self._gcs_inst.bucket}/{prefix}"

    def validate_episode_assets_on_gcs(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        _ = manifest
        return {"ok": True, "verified_count": 1}

    def validate_swap_job_assets_on_gcs(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        _ = manifest
        return {"ok": True, "verified_count": 2}

    def publish_episode_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        self._seq += 1
        ep_id = str(manifest.get("episode_id") or f"ep_test_{self._seq:03d}")
        ep_copy = copy.deepcopy(dict(manifest))
        ep_copy["episode_id"] = ep_id
        ep_copy["channel_id"] = channel_id
        obj_path = f"channels/{channel_id}/episodes/{ep_id}/episode.json"
        self._gcs_inst.put_json(obj_path, ep_copy)
        return {
            "ok": True,
            "channel_id": channel_id,
            "episode_id": ep_id,
            "object_path": obj_path,
            "gcs_uri": f"gs://{self._gcs_inst.bucket}/{obj_path}",
            "episode_folder_link": self.gcs_console_prefix_url(f"channels/{channel_id}/episodes/{ep_id}/"),
            "verified_assets_count": 1,
            "episode": ep_copy,
        }

    def publish_swap_job_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        self._seq += 1
        jid = str(manifest.get("job_id") or f"swap_test_{self._seq:03d}")
        jcopy = copy.deepcopy(dict(manifest))
        jcopy["job_id"] = jid
        jcopy["channel_id"] = channel_id
        obj_path = f"channels/{channel_id}/jobs/{jid}/swap_job.json"
        self._gcs_inst.put_json(obj_path, jcopy)
        return {
            "ok": True,
            "channel_id": channel_id,
            "job_id": jid,
            "object_path": obj_path,
            "gcs_uri": f"gs://{self._gcs_inst.bucket}/{obj_path}",
            "job_folder_link": self.gcs_console_prefix_url(f"channels/{channel_id}/jobs/{jid}/"),
            "verified_assets_count": 2,
            "job": jcopy,
        }

    def read_swap_job_manifest(self, channel_id: str, job_id: str) -> Tuple[Dict[str, Any], str, str]:
        obj_path = f"channels/{channel_id}/jobs/{job_id}/swap_job.json"
        doc, _ = self._gcs_inst.get_json(obj_path)
        if not isinstance(doc, dict):
            raise FileNotFoundError(obj_path)
        return doc, f"channels/{channel_id}/jobs/{job_id}/", self.gcs_console_prefix_url(f"channels/{channel_id}/jobs/{job_id}/")

    def list_channels(self, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
        _ = env
        return {
            "ok": True,
            "active_channel_id": "knightcore",
            "channels": [
                {"channel_id": "knightcore", "channel_kind": "ref2va", "display_title": "knightcore"},
                {"channel_id": "character-swap", "channel_kind": "character_swap", "display_title": "character-swap"},
            ],
        }


def _create_repo_with_batch_notebooks(base_dir: Path) -> Path:
    nb_dir = base_dir / "repo" / "notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)
    for existing in (REPO_ROOT / "notebooks").glob("*.ipynb"):
        shutil.copy2(existing, nb_dir / existing.name)

    ep_batch_p = nb_dir / "MiniMax_H3_Episode_Batch.ipynb"
    if not ep_batch_p.is_file():
        ep_batch_p.write_text(json.dumps(_make_batch_notebook_template_json("episodes"), indent=1), encoding="utf-8")

    sw_batch_p = nb_dir / "MiniMax_H3_Character_Swap_Batch.ipynb"
    if not sw_batch_p.is_file():
        sw_batch_p.write_text(json.dumps(_make_batch_notebook_template_json("swap"), indent=1), encoding="utf-8")

    return base_dir / "repo"


class BatchArchitectureAndStudioUITests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.fake_repo = _create_repo_with_batch_notebooks(self.tmp_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_cold_boot_budget_and_no_eager_heavy_imports(self) -> None:
        probe_code = (
            "import sys, time\n"
            "t0 = time.perf_counter()\n"
            "import platodoom.cli\n"
            "cli_ms = (time.perf_counter() - t0) * 1000.0\n"
            "t1 = time.perf_counter()\n"
            "import platodoom.films\n"
            "films_ms = (time.perf_counter() - t1) * 1000.0\n"
            "assert 'selenium' not in sys.modules, 'selenium imported eagerly!'\n"
            "assert 'google.genai' not in sys.modules, 'google.genai imported eagerly!'\n"
            "print(f'{cli_ms:.2f},{films_ms:.2f}')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe_code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        cli_ms_s, films_ms_s = proc.stdout.strip().split(",")
        self.assertLessEqual(float(cli_ms_s), 500.0, f"cli.py cold import exceeded 500ms: {cli_ms_s}ms")
        self.assertLessEqual(float(films_ms_s), 500.0, f"films.py cold import exceeded 500ms: {films_ms_s}ms")

    def test_02_batch_notebook_stamping_0600_and_secret_leak_guard(self) -> None:
        from platodoom.films import FilmsError
        from platodoom.films_colab import (
            build_configured_batch_notebook_dict,
            stage_batch_colab_notebook,
        )

        env = {"PLATODOOM_HOME": str(self.tmp_path / "plato_home")}
        gcs = LinearizableFakeGCSStore()
        store = FakeChannelStore(gcs, env=env)

        staged_ep = stage_batch_colab_notebook(
            store,
            "episodes",
            preload_turbo_lora=True,
            worker_id="w_ep_unit_01",
            lease_ttl_sec=900,
            heartbeat_interval_sec=60,
            session_soft_limit_sec=36000,
            nvme_min_free_gb=15.0,
            precision="bf16",
            repo_dir=self.fake_repo,
            env=env,
        )
        self.assertTrue(staged_ep["ok"])
        self.assertEqual(staged_ep["notebook_name"], "MiniMax_H3_Episode_Batch.ipynb")
        self.assertTrue(staged_ep["preload_turbo_lora"])

        local_p = Path(staged_ep["local_notebook_path"])
        self.assertTrue(local_p.is_file())
        self.assertEqual(stat.S_IMODE(local_p.stat().st_mode), 0o600)

        # Backup object under `queue/episodes/staged/` is excluded from `delimiter="/"` hot scans
        self.assertEqual(gcs.list_objects("queue/episodes/", delimiter="/")["items"], [])
        self.assertIsNotNone(gcs.head_object(staged_ep["gcs_notebook_object_path"]))

        stamped_text = local_p.read_text(encoding="utf-8")
        self.assertIn("platodoom-test-bucket", stamped_text)
        self.assertIn("PRELOAD_TURBO_LORA = True", stamped_text)
        self.assertIn("w_ep_unit_01", stamped_text)

        bad_repo = self.tmp_path / "bad_repo"
        (bad_repo / "notebooks").mkdir(parents=True)
        leaked_nb = _make_batch_notebook_template_json("swap")
        leaked_nb["cells"][1]["source"] = ["HF_TOKEN = 'hf_abcdefghijklmnopqrstuvwxyz123456'\n"]
        (bad_repo / "notebooks" / "MiniMax_H3_Character_Swap_Batch.ipynb").write_text(
            json.dumps(leaked_nb), encoding="utf-8"
        )
        with self.assertRaises(FilmsError) as ctx:
            build_configured_batch_notebook_dict(
                queue_kind="swap",
                gcs_bucket="platodoom-test-bucket",
                worker_id="w_sw_leak",
                repo_dir=bad_repo,
                env=env,
            )
        self.assertEqual(ctx.exception.code, "NOTEBOOK_SECRET_LEAK")

    def test_03_conditional_launch_empty_noop_single_queue_and_direct_run_isolation(self) -> None:
        from platodoom.batch_queue import (
            enqueue_studio_episode_job,
            enqueue_studio_swap_job,
            inspect_queues_demand,
        )
        from platodoom.films_colab import (
            launch_conditional_batch_on_colab,
            launch_episode_on_colab,
            stop_batch_colab_autorun,
        )

        env = {"PLATODOOM_HOME": str(self.tmp_path / "home")}
        gcs = LinearizableFakeGCSStore()
        store = FakeChannelStore(gcs, env=env)
        launched_workers: List[Dict[str, Any]] = []

        def _fake_batch_worker(
            run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **_: Any
        ) -> Dict[str, Any]:
            _ = cancel_ev
            launched_workers.append(
                {
                    "run_id": run_id,
                    "queue_kind": staged["queue_kind"],
                    "notebook": staged["notebook_name"],
                    "preload_turbo": staged["preload_turbo_lora"],
                }
            )
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "unassign_invoked": True}}

        t0 = time.perf_counter()
        noop_res = launch_conditional_batch_on_colab(
            store,
            mode="autorun",
            repo_dir=self.fake_repo,
            env=env,
            worker_fn=_fake_batch_worker,
        )
        self.assertLess(time.perf_counter() - t0, 3.0)
        self.assertTrue(noop_res["ok"])
        self.assertTrue(noop_res["noop"])
        self.assertEqual(noop_res["launched"], [])
        self.assertEqual(noop_res["message"], "Both batch queues are empty — no Colab GPU launched")
        self.assertEqual(launched_workers, [])

        enqueue_studio_swap_job(
            store,
            "character-swap",
            {
                "job_id": "swap_only_01",
                "render_profile": {"profile_id": "swap_hero_30step"},
                "execution_mode": "full_swap",
                "source_video": {"object_path": "refs/videos/clip.mp4"},
                "character_image": {"object_path": "refs/people/hero.png"},
                "prompt": "Replace the person in <Video 1> with <Picture 1>.",
            },
        )
        swap_only_res = launch_conditional_batch_on_colab(
            store,
            mode="autorun",
            repo_dir=self.fake_repo,
            env=env,
            worker_fn=_fake_batch_worker,
        )
        stop_batch_colab_autorun(wait_sec=2.0)
        self.assertFalse(swap_only_res["noop"])
        self.assertEqual(swap_only_res["launched"], ["swap"])
        self.assertEqual(len(launched_workers), 1)
        self.assertEqual(launched_workers[0]["notebook"], "MiniMax_H3_Character_Swap_Batch.ipynb")
        self.assertFalse(launched_workers[0]["preload_turbo"])

        for idx, prof_id in enumerate(("realism_30step", "turbo_8step"), start=1):
            enqueue_studio_episode_job(
                store,
                "knightcore",
                {
                    "episode_id": f"ep_q_{idx}",
                    "render_profile": {"profile_id": prof_id},
                    "video_spec": {"aspect_ratio": "9:16"},
                    "clips": [{"clip_index": 1, "prompt": "summary:\n[reference generation] test"}],
                },
            )

        before_demand = inspect_queues_demand(gcs)
        self.assertEqual(before_demand["episodes"]["eligible_gpu_count"], 2)
        self.assertEqual(before_demand["swap"]["eligible_gpu_count"], 1)

        direct_calls: List[str] = []

        def _fake_direct_worker(run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **_: Any) -> None:
            _ = (run_id, cancel_ev)
            direct_calls.append(str(staged["notebook_name"]))

        direct_res = launch_episode_on_colab(
            store,
            "knightcore",
            mode="autorun",
            manifest={
                "episode_id": "ep_direct_studio_now",
                "render_profile": {"profile_id": "realism_30step"},
                "video_spec": {"aspect_ratio": "9:16"},
                "clips": [{"clip_index": 1, "prompt": "summary:\n[reference generation] r34l1sm direct run"}],
            },
            render_profile="realism_30step",
            repo_dir=self.fake_repo,
            env=env,
            worker_fn=_fake_direct_worker,
        )
        time.sleep(0.1)
        self.assertEqual(direct_res["notebook_name"], "MiniMax_H3_Episode_Engine.ipynb")
        self.assertEqual(direct_calls, ["MiniMax_H3_Episode_Engine.ipynb"])

        after_demand = inspect_queues_demand(gcs)
        self.assertEqual(after_demand["episodes"]["eligible_gpu_count"], 2)
        self.assertEqual(after_demand["swap"]["eligible_gpu_count"], 1)

    def test_04_receipt_first_selenium_unassign_monitor_and_session_errors(self) -> None:
        import platodoom.films_colab as fc

        env = {"PLATODOOM_HOME": str(self.tmp_path / "home")}
        gcs = LinearizableFakeGCSStore()
        store = FakeChannelStore(gcs, env=env)
        staged = fc.stage_batch_colab_notebook(
            store,
            "episodes",
            worker_id="w_ep_selenium_test",
            repo_dir=self.fake_repo,
            env=env,
        )

        quit_called = {"count": 0}
        used_slugs: List[str] = []

        class FakeDriver:
            def __init__(self, dom_frames: List[Dict[str, Any]]) -> None:
                self.current_url = "https://colab.research.google.com/notebook#test"
                self._frames = list(dom_frames)
                self._poll_idx = 0

            def execute_script(self, script: str) -> Any:
                if "codeCells: codeCells.length" in script:
                    return {"hasNotebook": True, "totalCells": 5, "codeCells": 5, "url": self.current_url}
                if "RUN_ALL_MOCK" in script:
                    return True
                if "findAndClickButton" in script:
                    return None
                if "KEEPALIVE_MOCK" in script:
                    return True
                idx = min(self._poll_idx, len(self._frames) - 1)
                self._poll_idx += 1
                return self._frames[idx]

            def quit(self) -> None:
                quit_called["count"] += 1

        class FakePCS:
            COLAB_RUN_ALL_JS = "return true; // RUN_ALL_MOCK"
            COLAB_DOM_INSPECT_JS = "return {}; // DOM_INSPECT_MOCK"
            COLAB_KEEPALIVE_PING_JS = "return true; // KEEPALIVE_MOCK"

            @staticmethod
            def _sync_headless_browser_profile(project_root: Path, session_slug: str = "") -> Path:
                used_slugs.append(session_slug)
                p = project_root / f"prof_{session_slug}"
                p.mkdir(parents=True, exist_ok=True)
                return p

            @staticmethod
            def _detect_chromium_browser_binary() -> str:
                return "/usr/bin/true"

            @staticmethod
            def _resolve_chromedriver_executable() -> Optional[str]:
                return None

            @staticmethod
            def _upload_local_notebook_in_colab_browser(
                driver: Any, local_nb: Path, timeout_sec: float = 30.0
            ) -> bool:
                _ = (driver, timeout_sec)
                return local_nb.is_file()

        receipt_json = json.dumps(
            {
                "jobs_completed": 3,
                "jobs_failed": 0,
                "clips_rendered": 7,
                "elapsed_sec": 312.4,
                "stop_reason": "queue_empty",
                "unassign_invoked": True,
            }
        )
        active_dom_frames = [
            {
                "kernelState": "busy",
                "activeIdx": 4,
                "completedCount": 4,
                "cellErrors": [],
                "dialogErrors": [],
                "outageBanners": [],
                "sessionLimitDialogs": [],
                "combinedOutput": "Rendering job 1/3...\n",
            },
            {
                "kernelState": "disconnected",
                "activeIdx": -1,
                "completedCount": 5,
                "cellErrors": [],
                "dialogErrors": ["Runtime disconnected: Your runtime has been disconnected."],
                "outageBanners": [],
                "sessionLimitDialogs": [],
                "combinedOutput": f"Queue empty!\nPLATODOOM_BATCH_RECEIPT_JSON:{receipt_json}\n",
            },
        ]

        fake_selenium = types.ModuleType("selenium")
        fake_webdriver = types.ModuleType("selenium.webdriver")
        fake_chrome_mod = types.ModuleType("selenium.webdriver.chrome")
        fake_service_mod = types.ModuleType("selenium.webdriver.chrome.service")

        class FakeChromeOptions:
            def __init__(self) -> None:
                self.binary_location = ""
                self.args: List[str] = []

            def add_argument(self, arg: str) -> None:
                self.args.append(arg)

            def add_experimental_option(self, *_: Any) -> None:
                pass

        class FakeChromeService:
            def __init__(self, executable_path: str = "") -> None:
                self.executable_path = executable_path

        driver_frames_holder = {"frames": active_dom_frames}
        fake_webdriver.ChromeOptions = FakeChromeOptions
        fake_webdriver.Chrome = lambda **_: FakeDriver(driver_frames_holder["frames"])
        fake_service_mod.Service = FakeChromeService
        fake_selenium.webdriver = fake_webdriver

        fast_cancel = threading.Event()
        fast_cancel.wait = lambda _timeout=0.0: False  # type: ignore[method-assign]

        with mock.patch.object(fc, "_import_provision_colab_helpers", return_value=FakePCS), mock.patch.dict(
            sys.modules,
            {
                "selenium": fake_selenium,
                "selenium.webdriver": fake_webdriver,
                "selenium.webdriver.chrome": fake_chrome_mod,
                "selenium.webdriver.chrome.service": fake_service_mod,
            },
        ):
            res = fc.run_selenium_colab_batch_worker(
                "brun_test_01",
                fast_cancel,
                staged,
                headless=True,
                repo_dir=self.tmp_path,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["state"], "completed")
            self.assertIsNone(res["error_code"])
            self.assertEqual(res["receipt"]["jobs_completed"], 3)
            self.assertTrue(res["receipt"]["unassign_invoked"])
            self.assertEqual(used_slugs[-1], "films_batch_episodes")
            self.assertEqual(quit_called["count"], 1)

            driver_frames_holder["frames"] = [
                {
                    "kernelState": "disconnected",
                    "activeIdx": -1,
                    "completedCount": 0,
                    "cellErrors": [],
                    "dialogErrors": [],
                    "outageBanners": [],
                    "sessionLimitDialogs": ["Too many active sessions on Google Colab Pro+"],
                    "combinedOutput": "",
                }
            ]
            err_res = fc.run_selenium_colab_batch_worker(
                "brun_test_02",
                fast_cancel,
                staged,
                headless=True,
                repo_dir=self.tmp_path,
            )
            self.assertFalse(err_res["ok"])
            self.assertEqual(err_res["state"], "failed")
            self.assertEqual(err_res["error_code"], "COLAB_SESSION_LIMIT")
            self.assertEqual(quit_called["count"], 2)

    def test_05_orchestrator_flock_overlap_gemini_auth_isolation_and_concurrency_caps(self) -> None:
        from platodoom.batch_orchestrator import run_batch_orchestrator_tick
        from platodoom.batch_queue import enqueue_studio_episode_job, enqueue_studio_swap_job

        lock_file = self.tmp_path / "locks" / "batch_orchestrator.lock"
        log_dir = self.tmp_path / "logs" / "batch_runs"
        env = {"PLATODOOM_HOME": str(self.tmp_path / "home")}
        gcs = LinearizableFakeGCSStore()
        store = FakeChannelStore(gcs, env=env)

        lock_file.parent.mkdir(parents=True, exist_ok=True)
        holder_proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                (
                    "import fcntl, sys, time\n"
                    f"f = open({str(lock_file)!r}, 'w')\n"
                    "fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                    "f.write('{\"pid\": 99999, \"started_at\": \"test\"}\\n'); f.flush()\n"
                    "sys.stdout.write('LOCKED\\n'); sys.stdout.flush()\n"
                    "time.sleep(10)\n"
                ),
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert holder_proc.stdout is not None
            self.assertEqual(holder_proc.stdout.readline().strip(), "LOCKED")

            base_cfg = {
                "colab": {"max_concurrent_sessions": 2, "keepalive_interval_sec": 20},
                "batch": {
                    "cron_lock_path": str(lock_file),
                    "cron_log_dir": str(log_dir),
                    "cron_headless": True,
                },
            }
            overlap_res = run_batch_orchestrator_tick(
                config=base_cfg,
                env=env,
                repo_dir=self.fake_repo,
                store=store,
            )
            self.assertEqual(overlap_res["status"], "SKIPPED_OVERLAP")
            self.assertTrue(overlap_res["noop"])
            self.assertEqual(overlap_res["colab_sessions_launched"], 0)
            self.assertEqual(overlap_res["exit_code"], 0)
        finally:
            if holder_proc.stdout is not None:
                holder_proc.stdout.close()
            holder_proc.terminate()
            holder_proc.wait(timeout=5)

        enqueue_studio_episode_job(
            store,
            "knightcore",
            {
                "episode_id": "ep_orch_1",
                "render_profile": {"profile_id": "realism_30step"},
                "video_spec": {"aspect_ratio": "9:16"},
                "clips": [{"clip_index": 1, "prompt": "summary:\n[reference generation] r34l1sm test"}],
            },
        )
        enqueue_studio_swap_job(
            store,
            "character-swap",
            {
                "job_id": "swap_orch_1",
                "render_profile": {"profile_id": "swap_hero_30step"},
                "execution_mode": "full_swap",
                "source_video": {"object_path": "refs/videos/v.mp4"},
                "character_image": {"object_path": "refs/people/p.png"},
                "prompt": "Replace person in <Video 1> with <Picture 1>.",
            },
        )

        def _failing_gemini_sweep(*_args: Any, **_kwargs: Any) -> Dict[str, Any]:
            return {
                "ok": False,
                "compiled_count": 0,
                "failed_count": 0,
                "fatal_gemini_error": {
                    "code": "GEMINI_AUTH_FAILED",
                    "status_code": 401,
                    "message": "Invalid Gemini API key (HTTP 401)",
                },
            }

        concurrency_tracker: Dict[str, Any] = {"active": 0, "peak": 0, "order": []}
        tr_lock = threading.Lock()

        def _tracking_worker(
            run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **_: Any
        ) -> Dict[str, Any]:
            _ = (run_id, cancel_ev)
            with tr_lock:
                concurrency_tracker["active"] += 1
                concurrency_tracker["peak"] = max(concurrency_tracker["peak"], concurrency_tracker["active"])
                concurrency_tracker["order"].append(f"start:{staged['queue_kind']}")
            time.sleep(0.12)
            with tr_lock:
                concurrency_tracker["order"].append(f"end:{staged['queue_kind']}")
                concurrency_tracker["active"] -= 1
            return {
                "ok": True,
                "queue_kind": staged["queue_kind"],
                "state": "completed",
                "receipt": {"jobs_completed": 1, "unassign_invoked": True},
            }

        parallel_cfg = {
            "colab": {"max_concurrent_sessions": 2, "keepalive_interval_sec": 20},
            "batch": {"cron_lock_path": str(lock_file), "cron_log_dir": str(log_dir), "cron_headless": True},
        }
        par_res = run_batch_orchestrator_tick(
            config=parallel_cfg,
            env=env,
            repo_dir=self.fake_repo,
            store=store,
            compile_sweep_fn=_failing_gemini_sweep,
            batch_worker_fn=_tracking_worker,
        )
        self.assertEqual(par_res["launched_queues"], ["episodes", "swap"])
        self.assertEqual(par_res["colab_sessions_launched"], 2)
        self.assertEqual(par_res["execution_plan"], "parallel")
        self.assertEqual(concurrency_tracker["peak"], 2)
        self.assertEqual(par_res["compile_error"]["code"], "GEMINI_AUTH_FAILED")
        self.assertEqual(par_res["status"], "COMPLETED_WITH_COMPILE_ERROR")

        concurrency_tracker["active"] = 0
        concurrency_tracker["peak"] = 0
        concurrency_tracker["order"] = []

        seq_cfg = {
            "colab": {"max_concurrent_sessions": 1, "keepalive_interval_sec": 20},
            "batch": {"cron_lock_path": str(lock_file), "cron_log_dir": str(log_dir), "cron_headless": True},
        }
        seq_res = run_batch_orchestrator_tick(
            config=seq_cfg,
            env=env,
            repo_dir=self.fake_repo,
            store=store,
            compile_sweep_fn=lambda *_a, **_k: {
                "ok": True,
                "compiled_count": 0,
                "failed_count": 0,
                "fatal_gemini_error": None,
            },
            batch_worker_fn=_tracking_worker,
        )
        self.assertTrue(seq_res["ok"])
        self.assertEqual(seq_res["status"], "COMPLETED")
        self.assertEqual(seq_res["execution_plan"], "sequential")
        self.assertEqual(concurrency_tracker["peak"], 1)
        self.assertEqual(
            concurrency_tracker["order"],
            ["start:episodes", "end:episodes", "start:swap", "end:swap"],
        )

    def test_06_live_films_http_server_batch_routes_and_studio_ui(self) -> None:
        from platodoom.films import FilmsLocalServer
        import platodoom.films_colab as fc

        env = {
            "PLATODOOM_HOME": str(self.tmp_path / "studio_home"),
            "PLATODOOM_RUNTIME_ROOT": str(self.fake_repo),
        }
        gcs = LinearizableFakeGCSStore()
        ch_store = FakeChannelStore(gcs, env=env)

        def _mock_batch_worker(
            run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **_: Any
        ) -> Dict[str, Any]:
            _ = (run_id, cancel_ev, staged)
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "unassign_invoked": True}}

        synced_drive_files: List[Dict[str, Any]] = []

        def _mock_drive_sync(nb_bytes: bytes, *, drive_filename: str, **_: Any) -> Dict[str, Any]:
            fid = f"drive_batch_file_{len(synced_drive_files) + 1}"
            synced_drive_files.append({"file_id": fid, "name": drive_filename, "size_bytes": len(nb_bytes)})
            return {
                "file_id": fid,
                "name": drive_filename,
                "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                "size_bytes": len(nb_bytes),
                "mime_type": "application/vnd.google.colaboratory",
                "colab_url": f"https://colab.research.google.com/drive/{fid}",
                "mode": "create",
            }

        server = FilmsLocalServer(
            port=0,
            config={"storage": {"gcs_bucket": "platodoom-test-bucket", "gcs_project_id": "986841091516"}},
            env=env,
            gcs_store=gcs,
            batch_worker_fn=_mock_batch_worker,
            drive_sync_fn=_mock_drive_sync,
        )
        server._get_gcs_status = lambda probe_remote=False: {  # type: ignore[method-assign]
            "configured": True,
            "ready": True,
            "bucket": "platodoom-test-bucket",
            "project_id": "986841091516",
        }
        server._get_channel_store = lambda: ch_store  # type: ignore[method-assign]

        server.start()
        try:
            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

            with opener.open(server.launch_url, timeout=5.0) as resp:
                self.assertEqual(resp.status, 200)
                studio_html = resp.read().decode("utf-8")

            # FS-034 §2.1 #5: Studio Batch Queue UI chrome is retired while backend /api/batch/* routes remain active.
            self.assertNotIn('id="batchQueuePanel"', studio_html)
            self.assertNotIn('id="kcAddToBatchBtn"', studio_html)
            self.assertNotIn('id="swapAddToBatchBtn"', studio_html)
            self.assertNotIn('id="batchOpenColabBtn"', studio_html)
            self.assertNotIn('id="batchAutorunColabBtn"', studio_html)

            def _api_req(method: str, path: str, body: Optional[Mapping[str, Any]] = None) -> Tuple[int, Any, Any]:
                url = f"http://127.0.0.1:{server.port}{path}"
                data = json.dumps(body).encode("utf-8") if body is not None else (b"{}" if method == "POST" else None)
                headers = {
                    "Host": f"127.0.0.1:{server.port}",
                    "Origin": f"http://127.0.0.1:{server.port}",
                    "X-Platodoom-CSRF": server.csrf_token,
                }
                if data is not None:
                    headers["Content-Type"] = "application/json"
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                with opener.open(req, timeout=5.0) as r:
                    raw = r.read()
                    ctype = r.headers.get("Content-Type", "")
                    if "application/json" in ctype:
                        return r.status, json.loads(raw.decode("utf-8")), r.headers
                    return r.status, raw, r.headers

            st_code, empty_launch, _ = _api_req("POST", "/api/batch/launch", {"mode": "autorun", "queue_kind": "all"})
            self.assertEqual(st_code, 200)
            self.assertTrue(empty_launch["noop"])
            self.assertEqual(empty_launch["message"], "Both batch queues are empty — no Colab GPU launched")

            st_code, ep_enq, _ = _api_req(
                "POST",
                "/api/channels/knightcore/batch/enqueue",
                {
                    "render_profile": "realism_30step",
                    "episode": {
                        "episode_id": "ep_ui_001",
                        "video_spec": {"aspect_ratio": "9:16"},
                        "clips": [{"clip_index": 1, "prompt": "summary:\n[reference generation] r34l1sm custom scene"}],
                    },
                },
            )
            self.assertEqual(st_code, 200)
            self.assertEqual(ep_enq["demand"]["episodes"]["eligible_gpu_count"], 1)

            st_code, sw_enq, _ = _api_req(
                "POST",
                "/api/channels/character-swap/batch/enqueue",
                {
                    "render_profile": "swap_hero_30step",
                    "job": {
                        "job_id": "swap_ui_001",
                        "execution_mode": "full_swap",
                        "source_video": {"object_path": "refs/videos/src.mp4"},
                        "character_image": {"object_path": "refs/people/char.png"},
                        "prompt": "Replace person in <Video 1> with <Picture 1>.",
                    },
                },
            )
            self.assertEqual(st_code, 200)
            sw_bj_id = sw_enq["batch_job_id"]
            self.assertEqual(sw_enq["demand"]["swap"]["eligible_gpu_count"], 1)

            st_code, q_view, _ = _api_req("GET", "/api/batch/queue")
            self.assertEqual(st_code, 200)
            self.assertEqual(len(q_view["episodes"]), 1)
            self.assertEqual(len(q_view["swap"]), 1)
            self.assertEqual(q_view["episodes"][0]["source"], "studio")
            self.assertEqual(q_view["episodes"][0]["state"], "QUEUED")

            st_code, cancel_res, _ = _api_req("POST", f"/api/batch/jobs/{sw_bj_id}/cancel", {"queue_kind": "swap"})
            self.assertEqual(st_code, 200)
            self.assertEqual(cancel_res["job"]["state"], "CANCELLED")
            self.assertEqual(cancel_res["demand"]["swap"]["eligible_gpu_count"], 0)

            st_code, open_res, _ = _api_req("POST", "/api/batch/launch", {"mode": "open_tab", "queue_kind": "all"})
            self.assertEqual(st_code, 200)
            self.assertFalse(open_res["noop"])
            self.assertEqual(open_res["launched"], ["episodes"])
            self.assertTrue(str(open_res["colab_url"]).startswith("https://colab.research.google.com/drive/"))
            self.assertNotIn("#create=true", str(open_res["colab_url"]))
            self.assertEqual(len(synced_drive_files), 1)
            dl_url = open_res["download_url"]

            st_code, nb_bytes, hdrs = _api_req("GET", dl_url)
            self.assertEqual(st_code, 200)
            self.assertIn("application/x-ipynb+json", hdrs.get("Content-Type", ""))
            parsed_dl_nb = json.loads(nb_bytes.decode("utf-8"))
            self.assertEqual(parsed_dl_nb["metadata"]["colab"]["name"], "MiniMax_H3_Episode_Batch.ipynb")

            st_code, retry_res, _ = _api_req("POST", f"/api/batch/jobs/{sw_bj_id}/retry", {"queue_kind": "swap"})
            self.assertEqual(st_code, 200)
            self.assertEqual(retry_res["job"]["state"], "QUEUED")
            self.assertEqual(retry_res["demand"]["swap"]["eligible_gpu_count"], 1)
        finally:
            fc.stop_batch_colab_autorun(wait_sec=1.0)
            server.stop()

    def test_07_bundle_manifest_and_node_python_digest_parity(self) -> None:
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST, compute_bundle_digest

        expected_new_entries = {
            "platodoom/batch_orchestrator.py",
            "platodoom/batch_queue.py",
            "platodoom/gemini_compiler.py",
            "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb",
            "notebooks/MiniMax_H3_Episode_Batch.ipynb",
            "scripts/batch_cron_orchestrator.py",
        }
        self.assertTrue(expected_new_entries.issubset(set(RUNTIME_BUNDLE_MANIFEST)))

        pkg_json = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        pkg_files = set(pkg_json.get("files") or [])
        self.assertIn("notebooks/MiniMax_H3_Episode_Batch.ipynb", pkg_files)
        self.assertIn("notebooks/MiniMax_H3_Character_Swap_Batch.ipynb", pkg_files)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[(.*?)\];", mjs_text, flags=re.DOTALL)
        self.assertIsNotNone(m, "Could not locate RUNTIME_BUNDLE_MANIFEST in bin/platodoom.mjs")
        assert m is not None
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(tuple(mjs_items), RUNTIME_BUNDLE_MANIFEST)

        stage_src = self.tmp_path / "bundle_src"
        for rel in RUNTIME_BUNDLE_MANIFEST:
            src_fp = REPO_ROOT / rel
            dst_fp = stage_src / rel
            dst_fp.parent.mkdir(parents=True, exist_ok=True)
            if src_fp.is_file():
                shutil.copy2(src_fp, dst_fp)
            elif rel.endswith(".ipynb"):
                qk = "episodes" if "Episode" in rel else "swap"
                dst_fp.write_text(json.dumps(_make_batch_notebook_template_json(qk)), encoding="utf-8")
            else:
                dst_fp.write_text(f'"""Placeholder for {rel}."""\n', encoding="utf-8")

        py_digest = compute_bundle_digest(stage_src)
        self.assertEqual(len(py_digest), 16)

        if shutil.which("node"):
            node_probe = subprocess.run(
                [
                    "node",
                    "--input-type=module",
                    "-e",
                    (
                        "import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';\n"
                        f"const manifest = {json.dumps(list(RUNTIME_BUNDLE_MANIFEST))};\n"
                        f"const root = {json.dumps(str(stage_src))};\n"
                        "const hash = crypto.createHash('sha256');\n"
                        "for (const rel of manifest) {\n"
                        "  const buf = fs.readFileSync(path.join(root, rel));\n"
                        "  hash.update(`${rel}:${buf.length}\\0`);\n"
                        "  hash.update(buf);\n"
                        "}\n"
                        "process.stdout.write(hash.digest('hex').slice(0, 16));\n"
                    ),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(node_probe.stdout.strip(), py_digest)

    def test_08_rendered_studio_javascript_v8_syntax_and_cron_entrypoint(self) -> None:
        from platodoom.films import _render_studio_html
        from scripts import batch_cron_orchestrator

        html = _render_studio_html("csrf_v8_test", 8999)
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.DOTALL)
        self.assertGreaterEqual(len(scripts), 1)

        if shutil.which("node"):
            js_file = self.tmp_path / "rendered_studio.js"
            js_file.write_text(scripts[0], encoding="utf-8")
            subprocess.run(["node", "--check", str(js_file)], check=True)

        parser = batch_cron_orchestrator.build_cron_parser()
        parsed = parser.parse_args(["run", "--queue", "swap", "--headless", "--dry-run", "--json"])
        self.assertEqual(parsed.action, "run")
        self.assertEqual(parsed.queue, "swap")
        self.assertTrue(parsed.headless)
        self.assertTrue(parsed.dry_run)
        self.assertTrue(parsed.json)


if __name__ == "__main__":
    unittest.main()
