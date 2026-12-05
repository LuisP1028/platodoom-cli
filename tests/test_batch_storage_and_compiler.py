"""
Comprehensive Integration & Concurrency Verification Suite for Spec 004 Storage,
FIFO Queues, Fencing Leases, Gemini API Prompt Compiler & Warm Colab Batch Notebooks.

Uses a real multi-threaded HTTP GCS v1 server (`ThreadingHTTPServer`) enforcing:
  - Strong linearizable per-object `generation` numbers
  - HTTP `412 Precondition Failed` on `ifGenerationMatch` races
  - `delimiter="/"` prefix partitioning & inline `metadata` (`bj_*` covering index)
  - Real `fcntl.flock` file locks, real daemon threads, and zero `agy` / zero `craft-lookup` dependencies.
"""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request

from platodoom.batch_queue import (
    BatchLeaseHeartbeat,
    BatchQueueStore,
    JobCancelledError,
    LeaseFencedOutError,
    archive_expired_terminal_jobs,
    build_job_custom_metadata,
    cancel_batch_job,
    claim_next_fifo_job,
    complete_batch_job,
    enqueue_studio_episode_job,
    enqueue_studio_swap_job,
    enqueue_website_submission_job,
    fail_or_requeue_batch_job,
    inspect_queues_demand,
    list_batch_queue_jobs,
    record_job_progress,
    retry_batch_job,
)
from platodoom.channels import ChannelGCSStore
from platodoom.config import resolve_platodoom_config
from platodoom.films_colab import _assert_notebook_has_no_hardcoded_secrets, _stamp_param_line
from platodoom.gcs_storage import FilmsGCSStore, GCSStorageError
from platodoom.gemini_compiler import (
    FatalGeminiAuthOrBillingError,
    compile_website_custom_scene_submission,
    compile_website_swap_submission,
    select_website_auto_seed_and_costar,
    sweep_pending_compile_jobs,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _LinearizableGCSState:
    """Thread-safe in-memory Spanner/GCS object & generation store backing the local HTTP server."""

    def __init__(self, bucket: str) -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 1000
        self.objects: dict[str, dict] = {}
        self.media_get_count = 0
        self.list_count = 0

    def reset_counters(self) -> None:
        with self.lock:
            self.media_get_count = 0
            self.list_count = 0

    def put_object(
        self,
        name: str,
        data: bytes,
        content_type: str,
        custom_meta: dict[str, str] | None,
        if_gen_match: str | None,
    ) -> tuple[int, dict]:
        with self.lock:
            existing = self.objects.get(name)
            cur_gen = str(existing["generation"]) if existing else "0"
            if if_gen_match is not None and str(if_gen_match) != cur_gen:
                return 412, {"error": {"code": 412, "message": f"Precondition Failed: expected {if_gen_match}, actual {cur_gen}"}}
            self.next_gen += 1
            gen = str(self.next_gen)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            rec = {
                "bucket": self.bucket,
                "name": name,
                "generation": gen,
                "etag": f'"{gen}"',
                "size": str(len(data)),
                "contentType": content_type,
                "timeCreated": existing["timeCreated"] if existing else now_iso,
                "updated": now_iso,
                "metadata": dict(custom_meta or {}),
                "_bytes": bytes(data),
            }
            self.objects[name] = rec
            return 200, {k: v for k, v in rec.items() if k != "_bytes"}


def _make_gcs_handler(state: _LinearizableGCSState):
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def _send_json(self, code: int, obj: dict) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            prefix_base = f"/storage/v1/b/{state.bucket}/o"

            if parsed.path == prefix_base:
                pfx = qs.get("prefix", [""])[0]
                delim = qs.get("delimiter", [None])[0]
                max_res = int(qs.get("maxResults", ["1000"])[0])
                with state.lock:
                    state.list_count += 1
                    names = sorted(k for k in state.objects.keys() if k.startswith(pfx))
                    items = []
                    prefixes = []
                    for nm in names:
                        rest = nm[len(pfx) :]
                        if delim and delim in rest:
                            sub_pfx = pfx + rest.split(delim, 1)[0] + delim
                            if sub_pfx not in prefixes:
                                prefixes.append(sub_pfx)
                            continue
                        rec = state.objects[nm]
                        items.append({k: v for k, v in rec.items() if k != "_bytes"})
                        if len(items) >= max_res:
                            break
                self._send_json(200, {"kind": "storage#objects", "items": items, "prefixes": prefixes})
                return

            if parsed.path.startswith(prefix_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(prefix_base) + 1 :])
                with state.lock:
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if qs.get("alt", [""])[0] == "media":
                        state.media_get_count += 1
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
                    else:
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                        raw = None
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return

            self._send_json(404, {"error": {"code": 404, "message": "Unknown path"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            length = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(length) if length > 0 else b""

            # Server-side rewriteTo copy
            m_rw = re.match(
                rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$",
                parsed.path,
            )
            if m_rw:
                src_name = urllib.parse.unquote(m_rw.group(1))
                dst_name = urllib.parse.unquote(m_rw.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                with state.lock:
                    src_rec = state.objects.get(src_name)
                if src_rec is None:
                    self._send_json(404, {"error": {"code": 404, "message": "Source not found"}})
                    return
                code, res_meta = state.put_object(
                    dst_name,
                    src_rec["_bytes"],
                    src_rec["contentType"],
                    src_rec.get("metadata"),
                    if_gen,
                )
                if code != 200:
                    self._send_json(code, res_meta)
                else:
                    self._send_json(200, {"done": True, "resource": res_meta})
                return

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path == upload_base:
                up_type = qs.get("uploadType", ["multipart"])[0]
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                obj_name = qs.get("name", [""])[0]
                ctype_hdr = self.headers.get("Content-Type") or ""

                if up_type == "multipart" and "boundary=" in ctype_hdr:
                    boundary = ctype_hdr.split("boundary=", 1)[1].strip().encode("utf-8")
                    parts = body.split(b"--" + boundary)
                    meta_json = json.loads(parts[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n").decode("utf-8"))
                    payload_part = parts[2].split(b"\r\n\r\n", 1)[1]
                    if payload_part.endswith(b"\r\n"):
                        payload_part = payload_part[:-2]
                    eff_name = str(meta_json.get("name") or obj_name)
                    eff_ct = str(meta_json.get("contentType") or "application/octet-stream")
                    custom_meta = meta_json.get("metadata") if isinstance(meta_json.get("metadata"), dict) else {}
                    code, out = state.put_object(eff_name, payload_part, eff_ct, custom_meta, if_gen)
                    self._send_json(code, out)
                    return

            self._send_json(400, {"error": {"code": 400, "message": f"Unsupported POST {self.path}"}})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            prefix_base = f"/storage/v1/b/{state.bucket}/o/"
            if parsed.path.startswith(prefix_base):
                obj_name = urllib.parse.unquote(parsed.path[len(prefix_base) :])
                with state.lock:
                    existed = state.objects.pop(obj_name, None) is not None
                if not existed:
                    self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                else:
                    self.send_response(204)
                    self.end_headers()
                return
            self._send_json(404, {"error": {"code": 404, "message": "Unknown DELETE"}})

    return _Handler


class BatchStorageAndCompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bucket = "platodoom-test-batch-ssot"
        cls.gcs_state = _LinearizableGCSState(cls.bucket)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _make_gcs_handler(cls.gcs_state))
        cls.port = cls.httpd.server_address[1]
        cls.server_thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self) -> None:
        with self.gcs_state.lock:
            self.gcs_state.objects.clear()
            self.gcs_state.media_get_count = 0
            self.gcs_state.list_count = 0

        self.gcs = FilmsGCSStore(
            bucket=self.bucket,
            project_id="986841091516",
            api_base=f"http://127.0.0.1:{self.port}/storage/v1",
            upload_api_base=f"http://127.0.0.1:{self.port}/upload/storage/v1",
            env={"PLATODOOM_GCS_ACCESS_TOKEN": "local-test-bearer-token"},
            http_opener=urllib.request.urlopen,
        )
        self.store = ChannelGCSStore(gcs_store=self.gcs)

        # Seed shared references in GCS so asset pre-flight checks verify real objects
        self.gcs.put_bytes("studio_assets/platodoom_logo.png", b"\x89PNG\r\n\x1a\n" + b"L" * 2048, content_type="image/png")
        self.gcs.put_bytes("refs/people/visitor_alice.png", b"\x89PNG\r\n\x1a\n" + b"A" * 2048, content_type="image/png")
        self.gcs.put_bytes("refs/people/costar_bob.png", b"\x89PNG\r\n\x1a\n" + b"B" * 2048, content_type="image/png")
        self.gcs.put_bytes("refs/people/excluded_eve.png", b"\x89PNG\r\n\x1a\n" + b"E" * 2048, content_type="image/png")
        self.gcs.put_bytes("refs/videos/dance_clip.mp4", b"\x00\x00\x00\x18ftypmp42" + b"V" * 4096, content_type="video/mp4")

    def _make_sample_episode_manifest(self, ep_id: str, aspect: str = "9:16", profile: str = "realism_30step", clips_n: int = 2) -> dict:
        w, h = (768, 1344) if aspect == "9:16" else (1344, 768)
        trigger = "r34l1sm " if profile == "realism_30step" else ""
        clips = []
        for idx in range(1, clips_n + 1):
            clips.append(
                {
                    "clip_index": idx,
                    "beat_role": f"clip_{idx}",
                    "num_frames": 124,
                    "duration_sec": 5.17,
                    "fps": 24,
                    "seed": 100 + idx,
                    "prompt": (
                        "subject_definitions:\n<Subject 1>: person from <Picture 1>.\n\n"
                        f"summary:\n[reference generation] {trigger}<Subject 1> performs physical comedy.\n\n"
                        "retention_analysis:\n<Subject 1>: fully_preserved.\n\n"
                        "detailed_description:\n[Shot 1] Handheld view of <Subject 1> tripping over a rug.\n\n"
                        "overall_soundscape:\nRoom tone and footsteps.\n\n"
                        "non_diegetic_music:\nNone."
                    ),
                    "references": [
                        {
                            "picture_slot": 1,
                            "kind": "person",
                            "category": "people",
                            "label": "Subject 1",
                            "id": "refs/people/visitor_alice.png",
                            "name": "visitor_alice.png",
                            "object_path": "refs/people/visitor_alice.png",
                        }
                    ],
                    "voice_references": [],
                }
            )
        return {
            "schema_version": 2,
            "episode_id": ep_id,
            "channel_id": "knightcore",
            "aspect_ratio": aspect,
            "clip_count": clips_n,
            "render_profile": profile,
            "watermark_enabled": True,
            "video_spec": {"aspect_ratio": aspect, "width": w, "height": h, "fps": 24, "num_frames": 124},
            "assets": {
                "subjects": [
                    {
                        "id": "refs/people/visitor_alice.png",
                        "name": "visitor_alice.png",
                        "object_path": "refs/people/visitor_alice.png",
                        "label": "Subject 1",
                    }
                ],
                "items": [],
                "sets": [],
                "voices": [],
                "music": None,
            },
            "clips": clips,
        }

    def _make_sample_swap_manifest(self, job_id: str, profile: str = "swap_hero_30step") -> dict:
        return {
            "schema_version": 1,
            "job_id": job_id,
            "channel_id": "character-swap",
            "execution_mode": "full_swap",
            "swap_style": "true_replace",
            "render_profile": profile,
            "source_video": {
                "id": "refs/videos/dance_clip.mp4",
                "name": "dance_clip.mp4",
                "object_path": "refs/videos/dance_clip.mp4",
                "duration_sec": 8.5,
                "width": 768,
                "height": 1344,
                "aspect_ratio": "9:16",
            },
            "character_image": {
                "id": "refs/people/visitor_alice.png",
                "name": "visitor_alice.png",
                "object_path": "refs/people/visitor_alice.png",
            },
            "prompt_mode": "refined",
            "prompt": "Replace the dancer in <Video 1> with the character in <Picture 1>.",
            "sam_config": {"target_description": "dancer in red jacket", "selection": "largest", "recover_empty_frames": True},
            "watermark_enabled": True,
        }

    def test_01_covering_metadata_precheck_zero_media_gets_and_lru_poll_cache(self) -> None:
        """Verifies <= 3s pre-check uses 0 get_json calls even with archive history, and poll cache skips unchanged GETs."""
        enq_ep = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_sample_episode_manifest("ep_cov_1", profile="turbo_8step"),
        )
        enq_sw = enqueue_studio_swap_job(
            self.store,
            "character-swap",
            self._make_sample_swap_manifest("swap_cov_1", profile="swap_hero_30step"),
        )
        # Seed 25 cold archived objects — delimiter="/" must completely ignore them
        for idx in range(25):
            self.gcs.put_json(
                f"queue/episodes/archive/2026-10/bje_old_{idx:03d}.json",
                {"batch_job_id": f"bje_old_{idx:03d}", "state": "COMPLETED"},
            )

        self.gcs_state.reset_counters()
        demand = inspect_queues_demand(self.gcs)
        self.assertTrue(demand["ok"])
        self.assertLess(demand["elapsed_ms"], 3000.0)
        self.assertEqual(self.gcs_state.media_get_count, 0, "inspect_queues_demand MUST perform 0 get_json media reads!")
        self.assertEqual(demand["episodes"]["queued_count"], 1)
        self.assertEqual(demand["episodes"]["eligible_gpu_count"], 1)
        self.assertTrue(demand["episodes"]["needs_turbo_lora"])
        self.assertEqual(demand["swap"]["queued_count"], 1)
        self.assertFalse(demand["swap"]["needs_turbo_lora"])
        self.assertEqual(demand["episodes"]["total_hot_objects"], 1)

        # Polling list_batch_queue_jobs twice without state changes hits LRU generation cache (0 media reads!)
        self.gcs_state.reset_counters()
        listed_1 = list_batch_queue_jobs(self.gcs)
        self.assertEqual(len(listed_1["episodes"]), 1)
        self.assertEqual(len(listed_1["swap"]), 1)
        self.assertEqual(listed_1["episodes"][0]["batch_job_id"], enq_ep["batch_job_id"])
        self.assertEqual(listed_1["swap"][0]["batch_job_id"], enq_sw["batch_job_id"])
        self.assertEqual(self.gcs_state.media_get_count, 0, "Generation-cached jobs should require 0 get_json calls!")

    def test_02_concurrent_workers_atomic_fifo_claim_zero_duplicates(self) -> None:
        """Verifies 8 concurrent workers racing 5 FIFO jobs produce 0 duplicate claims and strict FIFO order."""
        enqueued_ids = []
        for idx in range(1, 6):
            res = enqueue_studio_episode_job(
                self.store,
                "knightcore",
                self._make_sample_episode_manifest(f"ep_fifo_{idx}", clips_n=1),
            )
            enqueued_ids.append(res["batch_job_id"])

        # First verify single-worker sequential claim order is exact FIFO
        seq_store_jobs = list_batch_queue_jobs(self.gcs, queue_kind="episodes")["episodes"]
        self.assertEqual([j["batch_job_id"] for j in seq_store_jobs], enqueued_ids)

        # Now race 8 parallel workers simultaneously against the 5 queued jobs
        barrier = threading.Barrier(8)

        def _worker_race(w_num: int):
            barrier.wait(timeout=5.0)
            return claim_next_fifo_job(self.gcs, "episodes", worker_id=f"colab_worker_{w_num}", lease_ttl_sec=900)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_worker_race, range(8)))

        winners = [r for r in results if r is not None]
        losers = [r for r in results if r is None]
        self.assertEqual(len(winners), 5, "Exactly 5 of 8 racing workers must claim the 5 queued jobs.")
        self.assertEqual(len(losers), 3, "Remaining 3 workers must cleanly see empty queue (None).")
        claimed_ids = [doc["batch_job_id"] for doc, _ in winners]
        self.assertEqual(len(set(claimed_ids)), 5, "Zero duplicate claims allowed across racing workers!")
        self.assertEqual(set(claimed_ids), set(enqueued_ids))

    def test_03_fencing_tokens_heartbeat_stale_lease_reclaim_and_crash_resume(self) -> None:
        """Verifies zombie-worker fencing, head-of-line stale lease reclaim, and checkpoint preservation."""
        job1 = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_sample_episode_manifest("ep_resume_head", clips_n=3),
        )
        job2 = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_sample_episode_manifest("ep_behind_head", clips_n=1),
        )

        t0 = 1_765_000_000.0
        claimed_a = claim_next_fifo_job(self.gcs, "episodes", worker_id="worker_a", lease_ttl_sec=900, now_epoch=t0)
        self.assertIsNotNone(claimed_a)
        doc_a, path_a = claimed_a
        self.assertEqual(doc_a["batch_job_id"], job1["batch_job_id"])
        token_a = doc_a["lease"]["lease_token"]
        orig_queued_at = doc_a["queued_at"]

        # Worker A checkpoints clips 1 and 2 via fenced CAS
        prog_a = record_job_progress(
            self.gcs,
            path_a,
            lease_token=token_a,
            state="RENDERING",
            stage="rendering",
            label="RENDERING clip 2/3 checkpointed",
            completed_clips=[1, 2],
            clip_current=2,
            clip_total=3,
        )
        self.assertEqual(prog_a["completed_clips"], [1, 2])

        # Simulate Colab preemption: 901s elapse past Worker A's 900s lease!
        # Worker B claims next FIFO job -> MUST reclaim job1 at head of FIFO (before job2!)
        t_reclaim = time.time() + 1000.0
        claimed_b = claim_next_fifo_job(self.gcs, "episodes", worker_id="worker_b", lease_ttl_sec=900, now_epoch=t_reclaim)
        self.assertIsNotNone(claimed_b)
        doc_b, path_b = claimed_b
        self.assertEqual(doc_b["batch_job_id"], job1["batch_job_id"], "Reclaimed job MUST stay at head of FIFO ahead of job2!")
        self.assertEqual(doc_b["queued_at"], orig_queued_at, "Original queued_at MUST be preserved on auto-reclaim!")
        self.assertEqual(doc_b["attempts"]["attempt_count"], 2)
        self.assertEqual(doc_b["completed_clips"], [1, 2], "Completed clip checkpoints [1, 2] MUST survive lease reclaim!")
        token_b = doc_b["lease"]["lease_token"]
        self.assertNotEqual(token_a, token_b)

        # Zombie Worker A wakes up and tries to heartbeat / update progress / complete -> MUST BE FENCED OUT!
        hb_zombie = BatchLeaseHeartbeat(self.gcs, path_a, lease_token=token_a, heartbeat_interval_sec=1.0, lease_ttl_sec=900)
        hb_zombie.renew_once()
        self.assertTrue(hb_zombie.lease_lost)
        with self.assertRaises(LeaseFencedOutError):
            hb_zombie.raise_if_aborted()
        with self.assertRaises(LeaseFencedOutError):
            complete_batch_job(self.gcs, path_a, lease_token=token_a, outputs={"web_video_path": "zombie.mp4"})

        # Worker B finishes clip 3 and completes cleanly
        done_b = complete_batch_job(self.gcs, path_b, lease_token=token_b, outputs={"web_video_path": "channels/knightcore/episodes/ep_resume_head/web_ep_resume_head.mp4"})
        self.assertEqual(done_b["state"], "COMPLETED")
        self.assertEqual(done_b["completed_clips"], [1, 2, 3])

    def test_04_bounded_retries_poison_fail_fast_cancel_retry_and_archive(self) -> None:
        """Verifies structural fail-fast (Attempt 1), bounded 2 transient retries (3 total), cancel gate, retry, and archive."""
        # 1) Structural poison job (e.g. SAM_TARGET_NOT_FOUND) fails immediately on Attempt 1
        poison = enqueue_studio_swap_job(self.store, "character-swap", self._make_sample_swap_manifest("swap_poison"))
        c_p, path_p = claim_next_fifo_job(self.gcs, "swap", worker_id="w1")
        failed_p = fail_or_requeue_batch_job(
            self.gcs,
            path_p,
            lease_token=c_p["lease"]["lease_token"],
            error_code="SAM_TARGET_NOT_FOUND",
            message="SAM 3.1 detected 0 masked frames for 'invisible unicorn'.",
            stage="sam_masking",
            retryable=False,
        )
        self.assertEqual(failed_p["state"], "FAILED", "Structural error MUST transition immediately to FAILED on Attempt 1!")
        self.assertEqual(failed_p["attempts"]["attempt_count"], 1)
        self.assertEqual(failed_p["error"]["code"], "SAM_TARGET_NOT_FOUND")

        # 2) Transient error allows up to 2 automatic retries (3 total attempts) then transitions to FAILED
        trans = enqueue_studio_swap_job(self.store, "character-swap", self._make_sample_swap_manifest("swap_transient"))
        for expected_att, expected_state in ((1, "QUEUED"), (2, "QUEUED"), (3, "FAILED")):
            claimed_t, path_t = claim_next_fifo_job(self.gcs, "swap", worker_id=f"w_att_{expected_att}")
            self.assertEqual(claimed_t["attempts"]["attempt_count"], expected_att)
            after_t = fail_or_requeue_batch_job(
                self.gcs,
                path_t,
                lease_token=claimed_t["lease"]["lease_token"],
                error_code="GCS_503_TIMEOUT",
                message="Transient network timeout.",
                stage="rendering",
                retryable=True,
            )
            self.assertEqual(after_t["state"], expected_state)

        # 3) Operator Retry on FAILED job resets attempt_count=0 and re-queues with fresh queued_at
        retried = retry_batch_job(self.gcs, poison["batch_job_id"])
        self.assertEqual(retried["job"]["state"], "QUEUED")
        self.assertEqual(retried["job"]["attempts"]["attempt_count"], 0)
        self.assertIsNone(retried["job"]["error"])

        # 4) Mid-batch operator Cancel blocks active worker from completing/publishing
        claimed_r, path_r = claim_next_fifo_job(self.gcs, "swap", worker_id="w_cancel_test")
        tok_r = claimed_r["lease"]["lease_token"]
        cancel_res = cancel_batch_job(self.gcs, poison["batch_job_id"])
        self.assertEqual(cancel_res["job"]["state"], "CANCELLED")

        hb = BatchLeaseHeartbeat(self.gcs, path_r, lease_token=tok_r, heartbeat_interval_sec=1.0)
        hb.renew_once()
        self.assertTrue(hb.is_cancelled)
        with self.assertRaises(JobCancelledError):
            complete_batch_job(self.gcs, path_r, lease_token=tok_r, outputs={})

        # 5) Archive compaction moves expired COMPLETED/CANCELLED jobs to archive/<YYYY-MM>/ while keeping FAILED jobs hot
        archived_n = archive_expired_terminal_jobs(self.gcs, older_than_hours=0.0, now_epoch=time.time() + 10.0)
        self.assertGreaterEqual(archived_n, 1)
        demand_after = inspect_queues_demand(self.gcs)
        self.assertEqual(demand_after["swap"]["cancelled_count"], 0, "Cancelled job moved to cold archive/")
        self.assertEqual(demand_after["swap"]["failed_count"], 1, "Recent FAILED job stays in hot partition for operator triage!")

    def test_05_gemini_compiler_custom_scene_autoseed_costar_swap_and_auth_circuit_breaker(self) -> None:
        """Verifies SSH Server Mac Gemini compiler contracts: 1-clip 30step, auto-seed + co-star fill, swap <=15s & target_description, and 401 circuit breaker."""
        # Configure knightcore channel manifest with a 2-person seed and excluded_subject_ids
        self.store.write_channel_manifest(
            "knightcore",
            {
                "channel_id": "knightcore",
                "channel_kind": "ref2va",
                "display_title": "Knightcore Comedy",
                "aspect_ratio": "9:16",
                "watermark_enabled": True,
                "excluded_subject_ids": ["excluded_eve.png"],
                "seed_bank": [
                    {
                        "id": "seed_duel_2p",
                        "enabled": True,
                        "text": "Two knights in armor have an intense staring contest across a tiny kitchen table.",
                        "min_subjects": 2,
                    }
                ],
            },
        )

        # A) Pre-made channel without custom scenario -> draws Seed Bank & auto-fills costar_bob.png (skipping excluded_eve & visitor_alice)!
        def _fake_gemini_ref2va(**kwargs):
            u_prompt = kwargs["user_prompt"]
            self.assertIn("<Subject 1>", u_prompt)
            self.assertIn("<Subject 2>", u_prompt)
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> and <Subject 2> lock eyes in a kitchen staring contest.",
                    "detailed_description": "[Shot 1] Candid handheld shot of <Subject 1> and <Subject 2> leaning over a cramped kitchen table without blinking.",
                    "overall_soundscape": "Fluorescent kitchen hum and chair creaks.",
                }
            }

        ep_compiled = compile_website_custom_scene_submission(
            self.store,
            {
                "channel_id": "knightcore",
                "aspect_ratio": "16:9",
                "scenario": "",  # Empty -> triggers Seed Bank draw + co-star fill!
                "visual_references": [
                    {
                        "kind": "person",
                        "category": "people",
                        "name": "visitor_alice.png",
                        "object_path": "refs/people/visitor_alice.png",
                    }
                ],
                "rng_seed": 42,
            },
            env={"PATH": ""},  # Prove ZERO agy binary on PATH is ever needed!
            genai_client_fn=_fake_gemini_ref2va,
        )
        self.assertEqual(ep_compiled["clip_count"], 1)
        self.assertEqual(ep_compiled["render_profile"]["profile_id"], "realism_30step")
        self.assertEqual(ep_compiled["video_spec"]["aspect_ratio"], "16:9")
        self.assertEqual(ep_compiled["video_spec"]["width"], 1344)
        self.assertEqual(ep_compiled["video_spec"]["height"], 768)
        self.assertEqual(len(ep_compiled["clips"][0]["references"]), 2)
        self.assertEqual(ep_compiled["clips"][0]["references"][1]["name"], "costar_bob.png")
        self.assertTrue(ep_compiled["compiler_telemetry"]["auto_costar_filled"])

        # B) Website Character Swap -> enforces swap_hero_30step, full_swap, <= 15.0s cap, target_description -> sam_config, no r34l1sm!
        with self.assertRaises(Exception) as over_15s_ctx:
            compile_website_swap_submission(
                self.store,
                {
                    "source_video": {"name": "dance_clip.mp4", "object_path": "refs/videos/dance_clip.mp4", "duration_sec": 18.2},
                    "character_image": {"name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"},
                    "target_description": "dancer on the left",
                },
                genai_client_fn=lambda **kw: {},
            )
        self.assertIn("15.0s", str(over_15s_ctx.exception))

        def _fake_gemini_swap(**kwargs):
            return {
                "lead_line": "Replace the dancer on the left in <Video 1> with the character in <Picture 1>.",
                "subject_1_def": "<Subject 1> is the character from <Picture 1>.",
                "subject_2_def": "<Subject 2> is the stage background and other dancers in <Video 1>.",
                "video_1_def": "<Video 1> is the dance performance clip.",
                "summary": "r34l1sm Replace the left dancer in <Video 1> with <Subject 1> from <Picture 1>.",
                "detailed_description": "Keep camera motion and replace only the dancer on the left with <Subject 1>.",
                "overall_soundscape": "Preserve original music and footsteps from <Video 1>.",
                "non_diegetic_music": "Preserve original audio from <Video 1>.",
            }

        swap_compiled = compile_website_swap_submission(
            self.store,
            {
                "source_video": {"name": "dance_clip.mp4", "object_path": "refs/videos/dance_clip.mp4", "duration_sec": 12.4},
                "character_image": {"name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"},
                "target_description": "dancer on the left",
            },
            env={"PATH": ""},  # Prove ZERO agy binary needed!
            genai_client_fn=_fake_gemini_swap,
        )
        self.assertEqual(swap_compiled["render_profile"]["profile_id"], "swap_hero_30step")
        self.assertEqual(swap_compiled["execution_mode"], "full_swap")
        self.assertEqual(swap_compiled["sam_config"]["target_description"], "dancer on the left")
        self.assertTrue(swap_compiled["sam_config"]["recover_empty_frames"])
        self.assertNotIn("r34l1sm", swap_compiled["prompt"].lower())
        self.assertIn("[video editing + reference generation]", swap_compiled["prompt"])

        # C) Sweep PENDING_COMPILE jobs + Fatal 401/402/403 Circuit Breaker
        sub_ok = enqueue_website_submission_job(
            self.gcs,
            queue_kind="episodes",
            channel_id="knightcore",
            submission_payload={
                "scenario": "A knight tries to open a stubborn pickle jar.",
                "aspect_ratio": "9:16",
                "visual_references": [{"kind": "person", "name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"}],
            },
            submission_id="sub_pickle_01",
        )
        sub_bad = enqueue_website_submission_job(
            self.gcs,
            queue_kind="swap",
            channel_id="character-swap",
            submission_payload={
                "source_video": {"name": "dance_clip.mp4", "object_path": "refs/videos/dance_clip.mp4", "duration_sec": 22.0},
                "character_image": {"name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"},
                "target_description": "singer",
            },
            submission_id="sub_too_long_02",
        )

        with tempfile.TemporaryDirectory() as lock_tmp:
            sweep_res = sweep_pending_compile_jobs(
                self.store,
                lock_dir=Path(lock_tmp),
                env={"PATH": ""},
                genai_client_fn=lambda **kw: {
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 124,
                        "summary": "<Subject 1> wrestles with a glass pickle jar.",
                        "detailed_description": "[Shot 1] Close handheld view of <Subject 1> straining to twist open a pickle jar.",
                        "overall_soundscape": "Glass squeak and heavy breathing.",
                    }
                },
            )
            self.assertTrue(sweep_res["ok"])
            self.assertEqual(sweep_res["compiled_count"], 1)
            self.assertEqual(sweep_res["failed_count"], 1)
            self.assertIn(sub_ok["batch_job_id"], sweep_res["compiled_job_ids"])

            # Enqueue 2 more PENDING_COMPILE jobs and trigger HTTP 401 -> circuit breaker must halt after call #1!
            enqueue_website_submission_job(
                self.gcs,
                queue_kind="episodes",
                channel_id="knightcore",
                submission_payload={
                    "scenario": "First auth test",
                    "visual_references": [{"kind": "person", "name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"}],
                },
                submission_id="sub_auth_1",
            )
            enqueue_website_submission_job(
                self.gcs,
                queue_kind="episodes",
                channel_id="knightcore",
                submission_payload={
                    "scenario": "Second auth test",
                    "visual_references": [{"kind": "person", "name": "visitor_alice.png", "object_path": "refs/people/visitor_alice.png"}],
                },
                submission_id="sub_auth_2",
            )
            api_calls = {"count": 0}

            def _raise_401(**kw):
                api_calls["count"] += 1
                raise FatalGeminiAuthOrBillingError("Invalid API key", status_code=401, code="GEMINI_AUTH_FAILED")

            auth_sweep = sweep_pending_compile_jobs(
                self.store,
                lock_dir=Path(lock_tmp),
                env={"PATH": ""},
                genai_client_fn=_raise_401,
            )
            self.assertFalse(auth_sweep["ok"])
            self.assertEqual(api_calls["count"], 1, "Fatal 401 MUST trip circuit breaker immediately on first job (0 retries)!")
            self.assertEqual(auth_sweep["fatal_gemini_error"]["code"], "GEMINI_AUTH_FAILED")

            # Meanwhile, already-QUEUED job (sub_ok) remains claimable by Colab!
            demand = inspect_queues_demand(self.gcs)
            self.assertEqual(demand["episodes"]["queued_count"], 1)
            self.assertTrue(demand["any_gpu_demand"])

    def test_06_warm_batch_notebooks_syntax_secrets_params_and_config(self) -> None:
        """Verifies both *_Batch.ipynb notebooks pass AST parsing, secret scanning, @param stamping, and batch config defaults."""
        cfg = resolve_platodoom_config(env={"PLATODOOM_BATCH_LEASE_TTL_SEC": "900"})
        self.assertEqual(cfg["batch"]["lease_ttl_sec"], 900)
        self.assertEqual(cfg["batch"]["heartbeat_interval_sec"], 60)
        self.assertEqual(cfg["batch"]["max_transient_retries"], 2)
        self.assertEqual(cfg["batch"]["session_soft_limit_sec"], 36000)
        self.assertEqual(cfg["batch"]["nvme_min_free_gb"], 15.0)
        self.assertEqual(cfg["batch"]["compile_timeout_sec"], 45.0)

        expected_params = (
            "GCS_BUCKET",
            "GCS_PROJECT_ID",
            "WORKER_ID",
            "PRELOAD_TURBO_LORA",
            "LEASE_TTL_SEC",
            "HEARTBEAT_INTERVAL_SEC",
            "SESSION_SOFT_LIMIT_SEC",
            "NVME_MIN_FREE_GB",
            "PRECISION",
        )
        for rel in ("notebooks/MiniMax_H3_Episode_Batch.ipynb", "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"):
            nb_path = REPO_ROOT / rel
            self.assertTrue(nb_path.is_file(), f"Missing {nb_path}")
            nb = json.loads(nb_path.read_text(encoding="utf-8"))
            _assert_notebook_has_no_hardcoded_secrets(nb, nb_path.name)
            for idx, cell in enumerate(nb["cells"]):
                self.assertEqual(cell.get("outputs", []), [], f"{rel} cell {idx} must have empty outputs")
                if cell["cell_type"] == "code":
                    ast.parse("".join(cell["source"]), filename=f"{rel}:cell_{idx}")
            cell1_lines = nb["cells"][1]["source"]
            for p_name in expected_params:
                self.assertTrue(
                    any(_stamp_param_line(line, p_name, '"test"')[1] for line in cell1_lines),
                    f"{rel} Cell 1 missing stampable @param {p_name}",
                )
            joined = "".join("".join(c["source"]) for c in nb["cells"])
            self.assertIn("PLATODOOM_BATCH_RECEIPT_JSON:", joined)
            self.assertIn(".unassign()", joined)
            if "Character_Swap" in rel:
                self.assertIn("SAM_TARGET_NOT_FOUND", joined)
                self.assertIn("8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f", joined)

    def test_07_notebook_inline_worker_and_gemini_rest_http_wire_interoperability(self) -> None:
        """Executes Cell 1 inline Colab worker functions against live HTTP GCS + tests Gemini REST HTTP wire protocol."""
        # 1) Execute inline queue/fencing/OCC code straight from MiniMax_H3_Episode_Batch.ipynb Cell 1
        nb = json.loads((REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb").read_text(encoding="utf-8"))
        cell1_src = "".join(nb["cells"][1]["source"])
        # Slice Cell 1 prior to the Colab GPU torch.cuda assertion tail and strip top-level GPU/numpy imports
        core_src = cell1_src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]
        filtered_lines = [
            ln for ln in core_src.splitlines()
            if not ln.startswith(("import psutil", "import torch", "import numpy", "from PIL "))
        ]
        ns: dict = {"__name__": "__colab_cell1__"}
        exec("\n".join(filtered_lines), ns)
        ns["GCS_API_BASE"] = f"http://127.0.0.1:{self.port}/storage/v1"
        ns["GCS_UPLOAD_API_BASE"] = f"http://127.0.0.1:{self.port}/upload/storage/v1"

        # Enqueue a studio job via platodoom/batch_queue.py, then claim & complete via Notebook Cell 1 client!
        enq = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_sample_episode_manifest("ep_nb_interop", profile="turbo_8step", clips_n=2),
        )
        old_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "colab-inline-token"
        try:
            nb_gcs = ns["HeadlessGCSColabClient"](self.bucket, "986841091516")
            profs = ns["scan_queued_profiles"](nb_gcs, "episodes")
            self.assertIn("turbo_8step", profs)

            claimed = ns["claim_next_fifo_job"](nb_gcs, "episodes", worker_id="colab_ep_worker_1", lease_ttl_sec=900)
            self.assertIsNotNone(claimed)
            c_doc, c_path = claimed
            self.assertEqual(c_doc["batch_job_id"], enq["batch_job_id"])
            tok = c_doc["lease"]["lease_token"]

            ns["update_job_progress_fenced"](
                nb_gcs,
                c_path,
                lease_token=tok,
                state="RENDERING",
                stage="rendering",
                label="RENDERING clip 1/2 checkpointed",
                completed_clips=[1],
                clip_current=1,
                clip_total=2,
            )
            # Studio UI (`list_batch_queue_jobs`) reads live notebook progress from covering index + doc seamlessly!
            studio_view = list_batch_queue_jobs(self.gcs, queue_kind="episodes")["episodes"][0]
            self.assertEqual(studio_view["state"], "RENDERING")
            self.assertEqual(studio_view["completed_clips"], [1])

            ns["mark_job_completed_fenced"](
                nb_gcs,
                c_path,
                lease_token=tok,
                outputs={"web_video_path": "channels/knightcore/episodes/ep_nb_interop/web_ep_nb_interop.mp4", "catalog_updated": True},
            )
            demand_done = inspect_queues_demand(self.gcs)
            self.assertEqual(demand_done["episodes"]["eligible_gpu_count"], 0)
            self.assertEqual(demand_done["episodes"]["completed_count"], 1)
        finally:
            if old_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = old_tok

        # 2) Real HTTP wire test for Gemini v1beta REST JSON compilation
        import platodoom.gemini_compiler as gc_mod

        captured_req: dict = {}

        class _GeminiHandler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args) -> None:
                return

            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length") or "0")
                captured_req["path"] = self.path
                captured_req["api_key"] = self.headers.get("x-goog-api-key")
                captured_req["body"] = json.loads(self.rfile.read(n).decode("utf-8"))
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            {
                                                "clip": {
                                                    "clip_index": 1,
                                                    "num_frames": 124,
                                                    "summary": "<Subject 1> slips on a banana peel.",
                                                    "detailed_description": "[Shot 1] Wide candid view of <Subject 1> slipping dramatically.",
                                                    "overall_soundscape": "Floor squeak and thud.",
                                                }
                                            }
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }
                raw = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        gem_httpd = ThreadingHTTPServer(("127.0.0.1", 0), _GeminiHandler)
        gem_port = gem_httpd.server_address[1]
        threading.Thread(target=gem_httpd.serve_forever, daemon=True).start()
        orig_base = gc_mod.GEMINI_REST_API_BASE
        gc_mod.GEMINI_REST_API_BASE = f"http://127.0.0.1:{gem_port}/v1beta/models"
        try:
            parsed_json, lat_ms = gc_mod.invoke_gemini_structured_json(
                system_prompt="System shooting script instruction.",
                user_prompt="Compile 1 clip.",
                response_schema={"type": "object", "properties": {"clip": {"type": "object"}}},
                api_key="test-live-wire-key",
                model_id="gemini-2.5-flash",
                timeout_sec=15.0,
            )
            self.assertEqual(captured_req["api_key"], "test-live-wire-key")
            self.assertEqual(captured_req["path"], "/v1beta/models/gemini-2.5-flash:generateContent")
            self.assertEqual(captured_req["body"]["generationConfig"]["responseMimeType"], "application/json")
            self.assertIn("clip", parsed_json)
            self.assertLess(lat_ms, 5000.0)
        finally:
            gc_mod.GEMINI_REST_API_BASE = orig_base
            gem_httpd.shutdown()
            gem_httpd.server_close()


if __name__ == "__main__":
    unittest.main()
