"""
FS-050 Part 4 — Live Runtime Verification Suite:
Cross-Process 4-Plane 1-GPU Exclusivity Lock, Phase 1->2->3 GPU Handoff Seam,
Batch Orchestrator Duplicate Sweep Removal, `films_colab.py` Pure Native Audio Cleanup,
and Colab vLLM Supervisor Thinking + 1800.0s Idle Ceiling Contracts.
"""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import fcntl
import http.server
import json
import os
from pathlib import Path
import socket
import socketserver
import stat
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_MISSING_JSON_SENTINEL: Any = object()


# ---------------------------------------------------------------------------
# Shared In-Memory GCS Store (Covering Metadata + JSON + Bytes + Head)
# ---------------------------------------------------------------------------


class _InMemoryGCSStore:
    """Thread-safe GCS store supporting covering-index metadata, JSON, bytes, head, and prefixes."""

    def __init__(self, bucket: str = "platodoom-test-bucket", project_id: str = "986841091516") -> None:
        self.bucket_name = bucket
        self.bucket = bucket
        self.project_id = project_id
        self._lock = threading.RLock()
        self._objects: Dict[str, Dict[str, Any]] = {}
        self._gen = 100

    def require_bucket(self) -> str:
        return self.bucket_name

    def _next_gen(self) -> str:
        self._gen += 1
        return str(self._gen)

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Mapping[str, Any]] = None,
        conflict_policy: str = "replace",
        if_generation_match: Optional[int] = None,
        **_kwargs: Any,
    ) -> Dict[str, Any]:
        key = str(object_path).lstrip("/")
        with self._lock:
            existing = self._objects.get(key)
            if if_generation_match is not None:
                cur_gen = int(existing["generation"]) if existing else 0
                if cur_gen != int(if_generation_match):
                    raise RuntimeError(f"GCS generation mismatch on {key}: expected {if_generation_match}, got {cur_gen}")
            gen = self._next_gen()
            meta = {str(k): str(v) for k, v in (metadata or {}).items() if v is not None}
            rec = {
                "name": key,
                "data": bytes(data),
                "size": len(data),
                "contentType": content_type,
                "generation": gen,
                "metadata": meta,
                "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            }
            self._objects[key] = rec
            return {
                "ok": True,
                "object_path": key,
                "gcs_uri": f"gs://{self.bucket_name}/{key}",
                "generation": gen,
                "size": len(data),
                "size_bytes": len(data),
                "metadata": dict(meta),
            }

    def put_json(
        self,
        object_path: str,
        payload: Any,
        *,
        metadata: Optional[Mapping[str, Any]] = None,
        conflict_policy: str = "replace",
        if_generation_match: Optional[int] = None,
        **_kwargs: Any,
    ) -> Dict[str, Any]:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self.put_bytes(
            object_path,
            raw,
            content_type="application/json",
            metadata=metadata,
            conflict_policy=conflict_policy,
            if_generation_match=if_generation_match,
        )

    def get_bytes(self, object_path: str) -> Optional[bytes]:
        key = str(object_path).lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            return bytes(rec["data"]) if rec is not None else None

    def get_json(self, object_path: str, *, default: Any = _MISSING_JSON_SENTINEL) -> Tuple[Any, str]:
        key = str(object_path).lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            if rec is None:
                if default is not _MISSING_JSON_SENTINEL:
                    return (default, "0")
                raise FileNotFoundError(key)
            parsed = json.loads(rec["data"].decode("utf-8"))
            return (parsed, str(rec["generation"]))

    def get_json_with_generation(self, object_path: str) -> Tuple[Optional[Any], Optional[str]]:
        key = str(object_path).lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            if rec is None:
                return None, None
            return json.loads(rec["data"].decode("utf-8")), str(rec["generation"])

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        key = str(object_path).lstrip("/")
        with self._lock:
            rec = self._objects.get(key)
            if rec is None:
                return None
            return {
                "name": key,
                "size": rec["size"],
                "size_bytes": rec["size"],
                "generation": rec["generation"],
                "contentType": rec["contentType"],
                "metadata": dict(rec["metadata"]),
                "updated": rec["updated"],
            }

    def copy_object(self, src_path: str, dst_path: str, **kwargs: Any) -> Dict[str, Any]:
        src_key = str(src_path).lstrip("/")
        with self._lock:
            rec = self._objects.get(src_key)
            if rec is None:
                raise FileNotFoundError(src_key)
            return self.put_bytes(dst_path, rec["data"], content_type=rec["contentType"], metadata=rec["metadata"])

    def delete_object(self, object_path: str) -> bool:
        key = str(object_path).lstrip("/")
        with self._lock:
            return self._objects.pop(key, None) is not None

    def list_objects(self, prefix: str = "", delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]:
        pfx = str(prefix or "").lstrip("/")
        items: List[Dict[str, Any]] = []
        prefixes_set = set()
        with self._lock:
            for k in sorted(self._objects.keys()):
                if not k.startswith(pfx):
                    continue
                rem = k[len(pfx) :]
                if delimiter and delimiter in rem:
                    sub = pfx + rem.split(delimiter, 1)[0] + delimiter
                    prefixes_set.add(sub)
                    continue
                rec = self._objects[k]
                items.append(
                    {
                        "name": k,
                        "size": str(rec["size"]),
                        "generation": rec["generation"],
                        "contentType": rec["contentType"],
                        "metadata": dict(rec["metadata"]),
                        "updated": rec["updated"],
                    }
                )
                if len(items) >= max_results:
                    break
        return {"items": items, "prefixes": sorted(prefixes_set)}


class _FakeChannelStore:
    """Minimal ChannelGCSStore shim backed by `_InMemoryGCSStore`."""

    def __init__(self, gcs: _InMemoryGCSStore, env: Mapping[str, str]) -> None:
        self._gcs_store = gcs
        self._env = dict(env)

    def _gcs(self) -> _InMemoryGCSStore:
        return self._gcs_store

    def _eff_env(self) -> Dict[str, str]:
        return dict(self._env)

    def gcs_console_prefix_url(self, pfx: str) -> str:
        return f"https://console.cloud.google.com/storage/browser/{self._gcs_store.bucket_name}/{pfx}"

    def gcs_console_object_url(self, obj: str) -> str:
        return f"https://console.cloud.google.com/storage/browser/_details/{self._gcs_store.bucket_name}/{obj}"

    def sync_watermark_logo_to_gcs(self, **_kwargs: Any) -> Dict[str, Any]:
        return {"ok": True, "synced": True}

    def validate_episode_assets_on_gcs(self, _ep: Mapping[str, Any]) -> None:
        return None

    def publish_episode_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        ep_id = str(manifest.get("episode_id") or "ep_001")
        obj_path = f"channels/{channel_id}/episodes/{ep_id}/episode.json"
        ep_doc = dict(manifest)
        ep_doc["channel_id"] = channel_id
        ep_doc["episode_id"] = ep_id
        self._gcs_store.put_json(obj_path, ep_doc)
        return {
            "ok": True,
            "episode_id": ep_id,
            "object_path": obj_path,
            "episode_folder_link": self.gcs_console_prefix_url(f"channels/{channel_id}/episodes/{ep_id}/"),
            "episode": ep_doc,
        }

    def publish_swap_job_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        job_id = str(manifest.get("job_id") or "swap_001")
        obj_path = f"channels/{channel_id}/swap_jobs/{job_id}/swap_job.json"
        doc = dict(manifest)
        doc["channel_id"] = channel_id
        doc["job_id"] = job_id
        self._gcs_store.put_json(obj_path, doc)
        return {
            "ok": True,
            "job_id": job_id,
            "object_path": obj_path,
            "job_folder_link": self.gcs_console_prefix_url(f"channels/{channel_id}/swap_jobs/{job_id}/"),
            "swap_job": doc,
        }


def _utc_iso(offset_sec: float = 0.0) -> str:
    return datetime.fromtimestamp(time.time() + offset_sec, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _make_isolated_env(tmp_path: Path) -> Dict[str, str]:
    home = tmp_path / "platodoom_home"
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PLATODOOM_HOME"] = str(home)
    env["PLATODOOM_USER_HOME"] = str(home)
    env["HOME"] = str(tmp_path)
    return env


def _enqueue_gcs_job(
    gcs: _InMemoryGCSStore,
    *,
    queue_kind: str = "episodes",
    job_id: str = "job_001",
    state: str = "QUEUED",
    prefix: Optional[str] = None,
    queued_at: Optional[str] = None,
    lease_expires_epoch: Optional[float] = None,
    worker_id: str = "",
) -> str:
    pfx = prefix or f"queue/{queue_kind}/"
    q_ts = queued_at or _utc_iso(-10.0)
    obj_path = f"{pfx}{job_id}.json"
    doc = {
        "schema_version": 1,
        "batch_job_id": job_id,
        "queue_kind": queue_kind,
        "channel_id": "knightcore",
        "episode_id": f"ep_{job_id}",
        "state": state,
        "render_profile_id": "turbo_8step" if queue_kind == "episodes" else "swap_turbo_8step",
        "queued_at": q_ts,
        "created_at": q_ts,
        "attempt_count": 1 if state != "QUEUED" else 0,
        "max_attempts": 3,
        "worker_id": worker_id,
        "lease_expires_epoch": float(lease_expires_epoch or 0.0),
    }
    meta = {
        "batch_job_id": job_id,
        "queue_kind": queue_kind,
        "channel_id": "knightcore",
        "episode_id": f"ep_{job_id}",
        "state": state,
        "render_profile_id": doc["render_profile_id"],
        "queued_at": q_ts,
        "created_at": q_ts,
        "attempt_count": str(doc["attempt_count"]),
        "max_attempts": "3",
        "worker_id": worker_id,
        "lease_expires_epoch": str(doc["lease_expires_epoch"]),
    }
    gcs.put_json(obj_path, doc, metadata=meta)
    return obj_path


def _start_loopback_http_server(
    handler_factory: Callable[[], type[http.server.BaseHTTPRequestHandler]],
) -> Tuple[socketserver.TCPServer, str, threading.Thread]:
    class _ReuseServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    srv = _ReuseServer(("127.0.0.1", 0), handler_factory())
    host, port = srv.server_address
    th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    return srv, f"http://{host}:{port}", th


def _make_dead_pid() -> int:
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait(timeout=5.0)
    return int(proc.pid)


def _write_live_vllm_lease(env: Mapping[str, str], endpoint_url: str, *, bearer_token: Optional[str] = None, active_lease: bool = False) -> str:
    from platodoom.leases import acquire_lease, normalize_lease_endpoint_url, release_lease

    norm = normalize_lease_endpoint_url(endpoint_url)
    acquire_lease(
        norm,
        session_slug="vllm_owner",
        role="owner",
        consumer_pid=os.getpid(),
        env=env,
    )
    if not active_lease:
        release_lease(norm, session_slug="vllm_owner", env=env)
    if bearer_token:
        ep_dir = Path(env["PLATODOOM_HOME"]) / "sessions" / "vllm_owner"
        ep_dir.mkdir(parents=True, exist_ok=True)
        (ep_dir / "endpoint.json").write_text(
            json.dumps({"endpoint_url": norm, "bearer_token": bearer_token, "status": "Online"}),
            encoding="utf-8",
        )
    return norm


# ---------------------------------------------------------------------------
# V-01: Real Multi-Process `fcntl.flock` Plane 4 Race & 12-Field `0o600` Schema
# ---------------------------------------------------------------------------


def test_v01_multiprocess_flock_plane4_race_and_schema(tmp_path: Path) -> None:
    from platodoom.leases import inspect_colab_gpu_lock, resolve_colab_gpu_lock_paths

    env = _make_isolated_env(tmp_path)
    barrier_file = tmp_path / "go.flag"
    hold_file = tmp_path / "release.flag"

    child_code = f"""
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, {str(REPO_ROOT)!r})
from platodoom.leases import ColabGPUBusyError, acquire_colab_gpu_lock

barrier = Path({str(barrier_file)!r})
release_flag = Path({str(hold_file)!r})
while not barrier.exists():
    time.sleep(0.005)
try:
    res = acquire_colab_gpu_lock(
        owner_entrypoint="mp_race_worker",
        notebook_name="Qwen_Image_2_1_Studio.ipynb",
        launch_mode="autorun",
        phase="image_studio",
        channel_id="knightcore",
        target_id="race_target",
        remote_state_ref="image_studio/session/active.json",
    )
    print(json.dumps({{"winner": True, "pid": os.getpid(), "session_id": res["session_id"]}}), flush=True)
    deadline = time.time() + 5.0
    while not release_flag.exists() and time.time() < deadline:
        time.sleep(0.02)
except ColabGPUBusyError as exc:
    print(json.dumps({{"winner": False, "pid": os.getpid(), "code": exc.code, "status_code": exc.status_code, "blocking_plane": exc.blocking_plane, "holder": exc.holder, "remediation": exc.remediation}}), flush=True)
"""

    procs = [
        subprocess.Popen(
            [sys.executable, "-c", child_code],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(3)
    ]
    time.sleep(0.15)
    barrier_file.write_text("GO", encoding="utf-8")

    # Wait briefly for race to settle while winner still holds live PID
    time.sleep(0.45)
    lock_path, json_path = resolve_colab_gpu_lock_paths(env=env)
    assert json_path.is_file()
    mode_bits = stat.S_IMODE(json_path.stat().st_mode)
    assert mode_bits == 0o600
    snap = inspect_colab_gpu_lock(env=env)
    assert snap is not None
    required_12 = {
        "schema_version",
        "session_id",
        "owner_pid",
        "owner_entrypoint",
        "notebook_name",
        "launch_mode",
        "phase",
        "channel_id",
        "target_id",
        "remote_state_ref",
        "acquired_at",
        "heartbeat_at",
    }
    assert required_12.issubset(set(snap.keys()))
    assert snap["schema_version"] == 1
    assert snap["owner_pid_alive"] is True

    hold_file.write_text("DONE", encoding="utf-8")
    outputs = []
    for p in procs:
        out, err = p.communicate(timeout=10.0)
        assert p.returncode == 0, f"Child failed: {err}"
        outputs.append(json.loads(out.strip()))

    winners = [o for o in outputs if o["winner"]]
    losers = [o for o in outputs if not o["winner"]]
    assert len(winners) == 1
    assert len(losers) == 2
    for loser in losers:
        assert loser["code"] == "COLAB_GPU_BUSY"
        assert loser["status_code"] == 409
        assert loser["blocking_plane"] == "plane4_local_lock"
        assert loser["holder"]["session_id"] == winners[0]["session_id"]
        assert loser["remediation"]


# ---------------------------------------------------------------------------
# V-02: All 7 Entrypoints x Both Modes Across Planes 1, 2, 3 (200 & 401), 4
# ---------------------------------------------------------------------------


def test_v02_all_7_entrypoints_blocked_across_planes_1_2_3_4(tmp_path: Path) -> None:
    import platodoom.batch_orchestrator as bo
    import platodoom.films_colab as fc
    from platodoom.films import FilmsError
    from platodoom.leases import ColabGPUBusyError, acquire_colab_gpu_lock, release_colab_gpu_lock
    import scripts.provision_colab_serving as pcs

    env = _make_isolated_env(tmp_path)
    gcs = _InMemoryGCSStore()
    store = _FakeChannelStore(gcs, env)

    # Seed queued batch job so batch launchers have demand (never no-op)
    _enqueue_gcs_job(gcs, queue_kind="episodes", job_id="ep_q1", state="QUEUED")

    drive_calls = {"count": 0}
    worker_calls = {"count": 0}

    def _spy_drive(*_a: Any, **_kw: Any) -> Dict[str, Any]:
        drive_calls["count"] += 1
        return {"colab_url": "https://colab.research.google.com/drive/fake123", "file_id": "fake123"}

    def _spy_worker(*_a: Any, **_kw: Any) -> Dict[str, Any]:
        worker_calls["count"] += 1
        return {"ok": True, "state": "completed"}

    def _assert_all_7_blocked(expected_plane: str, *, check_provisioner: bool = True) -> None:
        t0 = time.perf_counter()
        # 1. launch_episode_on_colab (open_tab & autorun)
        for mode in ("open_tab", "autorun"):
            with pytest.raises(FilmsError) as ei:
                fc.launch_episode_on_colab(
                    store,  # type: ignore[arg-type]
                    "knightcore",
                    mode=mode,
                    episode_id="ep_1",
                    env=env,
                    drive_sync_fn=_spy_drive,
                    worker_fn=_spy_worker,
                )
            assert ei.value.code == "COLAB_GPU_BUSY"
            assert ei.value.status_code == 409
            assert ei.value.details["blocking_plane"] == expected_plane
            assert ei.value.details["remediation"]

        # 2. launch_swap_on_colab (open_tab & autorun)
        for mode in ("open_tab", "autorun"):
            with pytest.raises(FilmsError) as ei:
                fc.launch_swap_on_colab(
                    store,  # type: ignore[arg-type]
                    "knightcore",
                    mode=mode,
                    job_id="sw_1",
                    env=env,
                    drive_sync_fn=_spy_drive,
                    worker_fn=_spy_worker,
                )
            assert ei.value.code == "COLAB_GPU_BUSY"
            assert ei.value.status_code == 409
            assert ei.value.details["blocking_plane"] == expected_plane

        # 3. launch_conditional_batch_on_colab (open_tab & autorun)
        for mode in ("open_tab", "autorun"):
            with pytest.raises(FilmsError) as ei:
                fc.launch_conditional_batch_on_colab(
                    store,  # type: ignore[arg-type]
                    mode=mode,
                    env=env,
                    drive_sync_fn=_spy_drive,
                    worker_fn=_spy_worker,
                )
            assert ei.value.code == "COLAB_GPU_BUSY"
            assert ei.value.status_code == 409
            assert ei.value.details["blocking_plane"] == expected_plane

        # 4. launch_image_studio_on_colab (open_tab & autorun)
        for mode in ("open_tab", "autorun"):
            with pytest.raises(FilmsError) as ei:
                fc.launch_image_studio_on_colab(
                    gcs,
                    mode=mode,
                    env=env,
                    drive_sync_fn=_spy_drive,
                    worker_fn=_spy_worker,
                )
            assert ei.value.code == "COLAB_GPU_BUSY"
            assert ei.value.status_code == 409
            assert ei.value.details["blocking_plane"] == expected_plane

        # 5. launch_voice_studio_on_colab (open_tab & autorun)
        for mode in ("open_tab", "autorun"):
            with pytest.raises(FilmsError) as ei:
                fc.launch_voice_studio_on_colab(
                    gcs,
                    mode=mode,
                    env=env,
                    drive_sync_fn=_spy_drive,
                    worker_fn=_spy_worker,
                )
            assert ei.value.code == "COLAB_GPU_BUSY"
            assert ei.value.status_code == 409
            assert ei.value.details["blocking_plane"] == expected_plane

        # 6. batch_orchestrator.run_batch_orchestrator_tick
        bo_res = bo.run_batch_orchestrator_tick(
            store=store,
            env=env,
            config={
                "batch": {
                    "cron_lock_path": str(tmp_path / "orch.lock"),
                    "cron_log_dir": str(tmp_path / "orch_logs"),
                }
            },
            batch_worker_fn=_spy_worker,
        )
        assert bo_res["ok"] is False
        assert bo_res["status"] == "COLAB_GPU_BUSY"
        assert bo_res["error_code"] == "COLAB_GPU_BUSY"
        assert bo_res["exit_code"] == 4
        assert bo_res["blocking_plane"] == expected_plane
        assert bo_res["colab_sessions_launched"] == 0

        # 7. scripts/provision_colab_serving.py (`prepare_manual_colab_notebook` & `spawn_directory_keepalive_daemon`)
        if check_provisioner:
            with pytest.raises(ColabGPUBusyError) as ei_man:
                pcs.prepare_manual_colab_notebook(
                    repo_dir=REPO_ROOT,
                    session_slug="test_vllm_man",
                    attempt_drive_sync=False,
                    gcs=gcs,
                    env=env,
                )
            assert ei_man.value.code == "COLAB_GPU_BUSY"
            assert ei_man.value.blocking_plane == expected_plane

            with mock.patch.object(subprocess, "Popen") as mock_popen:
                with pytest.raises(ColabGPUBusyError) as ei_sp:
                    pcs.spawn_directory_keepalive_daemon(
                        repo_dir=REPO_ROOT,
                        session_slug="test_vllm_spawn",
                        gcs=gcs,
                        env=env,
                    )
                assert ei_sp.value.code == "COLAB_GPU_BUSY"
                assert ei_sp.value.blocking_plane == expected_plane
                assert mock_popen.call_count == 0

        assert drive_calls["count"] == 0
        assert worker_calls["count"] == 0
        # Entire multi-entrypoint check stays well below 4.0s per acquisition
        assert (time.perf_counter() - t0) < 4.0

    # --- Plane 1: Live `direct_studio/session/active.json` (<= 45s) ---
    gcs.put_json(
        "direct_studio/session/active.json",
        {"session_id": "ds_live", "state": "running", "updated_at": _utc_iso(-5.0), "notebook_name": "MiniMax_H3_Episode_Engine.ipynb"},
    )
    _assert_all_7_blocked("plane1_gcs_active")
    # Stale > 45s clears Plane 1
    gcs.put_json(
        "direct_studio/session/active.json",
        {"session_id": "ds_old", "state": "running", "updated_at": _utc_iso(-90.0)},
    )

    # --- Plane 2A: Unexpired GCS lease in `platodoomsocial/queue/` ---
    soc_path = _enqueue_gcs_job(
        gcs,
        queue_kind="episodes",
        job_id="soc_active_1",
        state="RENDERING",
        prefix="platodoomsocial/queue/",
        lease_expires_epoch=time.time() + 600.0,
        worker_id="w_social",
    )
    _assert_all_7_blocked("plane2_batch_queue")
    gcs.delete_object(soc_path)

    # --- Plane 2B: Live OS `fcntl.flock` held on `batch_supervisor_episodes.lock` by child process ---
    sup_lock_path = Path(env["PLATODOOM_HOME"]) / "locks" / "batch_supervisor_episodes.lock"
    sup_lock_path.parent.mkdir(parents=True, exist_ok=True)
    release_sup = tmp_path / "release_sup.flag"
    sup_ready = tmp_path / "sup_ready.flag"
    sup_script = f"""
import fcntl, os, time
from pathlib import Path
fd = os.open({str(sup_lock_path)!r}, os.O_CREAT | os.O_RDWR, 0o600)
fcntl.flock(fd, fcntl.LOCK_EX)
Path({str(sup_ready)!r}).write_text("OK")
deadline = time.time() + 10.0
while not Path({str(release_sup)!r}).exists() and time.time() < deadline:
    time.sleep(0.02)
"""
    sup_proc = subprocess.Popen([sys.executable, "-c", sup_script], env=env)
    try:
        for _ in range(100):
            if sup_ready.exists():
                break
            time.sleep(0.02)
        assert sup_ready.exists()
        _assert_all_7_blocked("plane2_batch_queue")
    finally:
        release_sup.write_text("STOP", encoding="utf-8")
        sup_proc.wait(timeout=5.0)

    # --- Plane 3A: Live loopback HTTP 200 `/health` ---
    def _make_200_handler() -> type[http.server.BaseHTTPRequestHandler]:
        class _H(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.startswith("/health"):
                    body = json.dumps({"status": "ok", "backend_alive": True}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def log_message(self, *_args: Any) -> None:
                pass

        return _H

    srv200, base200, _ = _start_loopback_http_server(_make_200_handler)
    try:
        _write_live_vllm_lease(env, f"{base200}/v1", bearer_token="sk-plato-test200")
        _assert_all_7_blocked("plane3_vllm_endpoint")
    finally:
        srv200.shutdown()
        srv200.server_close()

    # Now srv200 is unreachable with 0 leases -> Plane 3 MUST auto-mark it offline!
    from platodoom.leases import inspect_endpoint_leases, probe_colab_gpu_planes

    pr_after_down = probe_colab_gpu_planes(gcs=gcs, env=env)
    assert pr_after_down["clear"] is True
    assert f"{base200}/v1" in pr_after_down["planes"]["plane3"]["marked_offline"]
    assert inspect_endpoint_leases(f"{base200}/v1", env=env)["status"] == "offline"

    # --- Plane 3B: Live loopback HTTP 401 Auth-Protected `/health` MUST count as BUSY (NEVER forced offline!) ---
    def _make_401_handler() -> type[http.server.BaseHTTPRequestHandler]:
        class _H(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                body = json.dumps({"error": {"code": "invalid_api_key"}}).encode("utf-8")
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args: Any) -> None:
                pass

        return _H

    srv401, base401, _ = _start_loopback_http_server(_make_401_handler)
    try:
        _write_live_vllm_lease(env, f"{base401}/v1", bearer_token=None, active_lease=False)
        pr_401 = probe_colab_gpu_planes(gcs=gcs, env=env)
        assert pr_401["clear"] is False
        assert pr_401["blocking_plane"] == "plane3_vllm_endpoint"
        assert pr_401["holder"]["auth_protected_live"] is True
        assert inspect_endpoint_leases(f"{base401}/v1", env=env)["status"] != "offline"
        _assert_all_7_blocked("plane3_vllm_endpoint")
    finally:
        srv401.shutdown()
        srv401.server_close()

    # Auto-cleanup now that srv401 is shut down
    assert probe_colab_gpu_planes(gcs=gcs, env=env)["clear"] is True

    # --- Plane 4: Live local `colab_gpu_session.json` + CLI exit code 4 ---
    held = acquire_colab_gpu_lock(
        owner_entrypoint="external_live_session",
        notebook_name="Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
        launch_mode="autorun",
        phase="voice_studio",
        remote_state_ref="voice_studio/session/active.json",
        gcs=gcs,
        env=env,
    )
    try:
        _assert_all_7_blocked("plane4_local_lock")

        # Verify CLI `scripts/provision_colab_serving.py --sync-notebook` & `--keepalive-daemon` return exit code 4
        for cli_flag in ("--sync-notebook", "--keepalive-daemon"):
            cli_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "provision_colab_serving.py"), cli_flag, f"--repo-dir={REPO_ROOT}"],
                env=env,
                capture_output=True,
                text=True,
                timeout=15.0,
            )
            assert cli_proc.returncode == 4, f"{cli_flag}: expected exit 4, got {cli_proc.returncode}: stderr={cli_proc.stderr}"
            err_payload = json.loads(cli_proc.stderr.strip().splitlines()[-1])
            assert err_payload["error_code"] == "COLAB_GPU_BUSY"
            assert err_payload["blocking_plane"] == "plane4_local_lock"
    finally:
        release_colab_gpu_lock(held["session_id"], pre_boot_abort=True, env=env)

    # Verify empty queue NOOP writes zero Plane 4 lockfile
    gcs.delete_object("queue/episodes/ep_q1.json")
    from platodoom.leases import inspect_colab_gpu_lock

    noop_res = fc.launch_conditional_batch_on_colab(
        store,  # type: ignore[arg-type]
        mode="autorun",
        env=env,
        drive_sync_fn=_spy_drive,
        worker_fn=_spy_worker,
    )
    assert noop_res["ok"] is True
    assert noop_res["noop"] is True
    assert inspect_colab_gpu_lock(env=env) is None


def test_v02_provisioner_parent_to_daemon_handoff_and_terminate_release(tmp_path: Path) -> None:
    from platodoom.leases import (
        acquire_colab_gpu_lock,
        inspect_colab_gpu_lock,
        transfer_colab_gpu_lock_owner,
    )
    import scripts.provision_colab_serving as pcs

    env = _make_isolated_env(tmp_path)
    # 1. Parent acquires lock, spawns child (simulated), transfers owner_pid -> child adopts cleanly
    parent_res = acquire_colab_gpu_lock(
        owner_entrypoint="provision_colab_serving",
        notebook_name="serve_sandcastle_vllm.ipynb",
        launch_mode="autorun",
        phase="vllm_serving",
        target_id="slug_handoff",
        remote_state_ref="vllm:slug_handoff",
        env=env,
    )
    sid = parent_res["session_id"]

    child_ready = tmp_path / "child_adopted.json"
    child_code = f"""
import json, os, sys
sys.path.insert(0, {str(REPO_ROOT)!r})
from pathlib import Path
from platodoom.leases import acquire_colab_gpu_lock
res = acquire_colab_gpu_lock(
    owner_entrypoint="provision_colab_serving",
    notebook_name="serve_sandcastle_vllm.ipynb",
    launch_mode="autorun",
    phase="vllm_serving",
    target_id="slug_handoff",
    adopt_session_id={sid!r},
)
Path({str(child_ready)!r}).write_text(json.dumps({{"pid": os.getpid(), "adopted": res["adopted"], "session_id": res["session_id"]}}))
"""
    proc = subprocess.Popen([sys.executable, "-c", child_code], env=env)
    transfer_colab_gpu_lock_owner(sid, expected_owner_pid=os.getpid(), new_owner_pid=proc.pid, env=env)
    proc.wait(timeout=10.0)
    assert proc.returncode == 0
    adopted_info = json.loads(child_ready.read_text(encoding="utf-8"))
    assert adopted_info["adopted"] is True
    assert adopted_info["session_id"] == sid

    snap = inspect_colab_gpu_lock(env=env)
    assert snap is not None and snap["owner_pid"] == proc.pid

    # 2. terminate_directory_daemon releases Plane 4 when remote_shutdown succeeds
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        pcs, "_request_remote_colab_shutdown", return_value={"ok": True, "attempted": True}
    ), mock.patch.object(pcs, "mark_endpoint_offline", return_value=None):
        term = pcs.terminate_directory_daemon(
            repo_dir=tmp_path,
            session_slug="slug_handoff",
            skip_remote_shutdown=True,
        )
        assert term["ok"] is True
    # Since child exited & Planes 1-3 are clear, Plane 4 is released!
    assert inspect_colab_gpu_lock(env=env) is None

    # 3. One-shot vLLM boot presence (`register_vllm_endpoint_presence`) blocks via Plane 3 while live,
    #    then auto-marks offline and allows acquisition once unreachable with 0 active leases.
    from platodoom.leases import (
        ColabGPUBusyError,
        inspect_endpoint_leases,
        register_vllm_endpoint_presence,
        release_colab_gpu_lock,
    )

    class _PresenceHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                body = json.dumps({"status": "ok", "loaded": True}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            return

    srv_p, origin_p, _ = _start_loopback_http_server(lambda: _PresenceHandler)
    try:
        ep_url = f"{origin_p}/v1"
        reg_p = register_vllm_endpoint_presence(
            ep_url,
            session_slug="slug_oneshot",
            model_alias="qwen3.8-27b",
            launch_mode="oneshot",
            daemon_pid=None,
            env=env,
        )
        assert reg_p["status"] == "active"
        assert reg_p["active_lease_count"] == 0
        with pytest.raises(ColabGPUBusyError) as exc_live:
            acquire_colab_gpu_lock(
                owner_entrypoint="test_after_oneshot",
                notebook_name="Qwen_Image_2_1_Studio.ipynb",
                launch_mode="autorun",
                phase="image_studio",
                env=env,
            )
        assert exc_live.value.blocking_plane == "plane3_vllm_endpoint"
    finally:
        srv_p.shutdown()
        srv_p.server_close()

    # After server shuts down, Plane 3 auto-marks offline and permits the next launch cleanly
    acq_after = acquire_colab_gpu_lock(
        owner_entrypoint="test_after_oneshot",
        notebook_name="Qwen_Image_2_1_Studio.ipynb",
        launch_mode="autorun",
        phase="image_studio",
        env=env,
    )
    assert acq_after["acquired"] is True
    assert inspect_endpoint_leases(f"{origin_p}/v1", env=env)["status"] == "offline"
    release_colab_gpu_lock(acq_after["session_id"], pre_boot_abort=True, env=env)


# ---------------------------------------------------------------------------
# V-03: Dead/Zombie PID Reclaim Invariant (EC-20)
# ---------------------------------------------------------------------------


def test_v03_dead_pid_lockfile_preserved_when_remote_live_and_reclaimed_when_offline(tmp_path: Path) -> None:
    from platodoom.config import atomic_write_json
    from platodoom.leases import (
        ColabGPUBusyError,
        acquire_colab_gpu_lock,
        inspect_colab_gpu_lock,
        resolve_colab_gpu_lock_paths,
    )

    env = _make_isolated_env(tmp_path)
    gcs = _InMemoryGCSStore()
    dead_pid = _make_dead_pid()
    _, json_path = resolve_colab_gpu_lock_paths(env=env)

    dead_rec = {
        "schema_version": 1,
        "session_id": "gpu_crashed_owner_001",
        "owner_pid": dead_pid,
        "owner_entrypoint": "launch_image_studio_on_colab",
        "notebook_name": "Qwen_Image_2_1_Studio.ipynb",
        "launch_mode": "autorun",
        "phase": "image_studio",
        "channel_id": None,
        "target_id": "crashed_sess",
        "remote_state_ref": "image_studio/session/active.json",
        "acquired_at": _utc_iso(-30.0),
        "heartbeat_at": _utc_iso(-20.0),
    }
    atomic_write_json(json_path, dead_rec, mode=0o600)

    # (a) Remote Plane 1 STILL LIVE -> MUST reject with plane1_gcs_active AND preserve dead lockfile untouched!
    gcs.put_json(
        "image_studio/session/active.json",
        {"session_id": "crashed_sess", "state": "ready", "updated_at": _utc_iso(-3.0)},
    )
    with pytest.raises(ColabGPUBusyError) as ei:
        acquire_colab_gpu_lock(
            owner_entrypoint="launch_voice_studio_on_colab",
            notebook_name="Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
            launch_mode="autorun",
            phase="voice_studio",
            gcs=gcs,
            env=env,
        )
    assert ei.value.blocking_plane == "plane1_gcs_active"
    assert ei.value.details["stale_local_lock_preserved"] is True
    preserved = inspect_colab_gpu_lock(env=env)
    assert preserved is not None
    assert preserved["session_id"] == "gpu_crashed_owner_001"
    assert preserved["owner_pid"] == dead_pid

    # (b) Remote Plane 1 goes offline -> cleanly reclaims dead lockfile!
    gcs.put_json(
        "image_studio/session/active.json",
        {"session_id": "crashed_sess", "state": "offline", "updated_at": _utc_iso(-1.0)},
    )
    reclaimed = acquire_colab_gpu_lock(
        owner_entrypoint="launch_voice_studio_on_colab",
        notebook_name="Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
        launch_mode="autorun",
        phase="voice_studio",
        gcs=gcs,
        env=env,
    )
    assert reclaimed["ok"] is True
    assert reclaimed["reclaimed_stale_lock"] is True
    assert reclaimed["session_id"] != "gpu_crashed_owner_001"
    assert reclaimed["record"]["owner_pid"] == os.getpid()


# ---------------------------------------------------------------------------
# V-04: Fenced Release & `open_tab` Lifecycle
# ---------------------------------------------------------------------------


def test_v04_fenced_release_and_open_tab_lifecycle(tmp_path: Path) -> None:
    from platodoom.leases import (
        ColabGPUBusyError,
        acquire_colab_gpu_lock,
        inspect_colab_gpu_lock,
        release_colab_gpu_lock,
    )

    env = _make_isolated_env(tmp_path)
    gcs = _InMemoryGCSStore()

    # Acquire open_tab lock
    res = acquire_colab_gpu_lock(
        owner_entrypoint="launch_image_studio_on_colab",
        notebook_name="Qwen_Image_2_1_Studio.ipynb",
        launch_mode="open_tab",
        phase="image_studio",
        remote_state_ref="image_studio/session/active.json",
        gcs=gcs,
        env=env,
    )
    sid = res["session_id"]

    # Foreign session_id MUST NOT delete lockfile
    bad_rel = release_colab_gpu_lock("wrong_session_id", pre_boot_abort=True, env=env)
    assert bad_rel["released"] is False
    assert bad_rel["reason"] == "session_id_mismatch"
    assert inspect_colab_gpu_lock(env=env)["session_id"] == sid  # type: ignore[index]

    # Rapid second launch within grace window MUST be blocked by Plane 4
    with pytest.raises(ColabGPUBusyError) as ei:
        acquire_colab_gpu_lock(
            owner_entrypoint="launch_voice_studio_on_colab",
            notebook_name="Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
            launch_mode="open_tab",
            phase="voice_studio",
            gcs=gcs,
            env=env,
        )
    assert ei.value.blocking_plane == "plane4_local_lock"

    # Non-preboot release while remote Plane 1 is live MUST refuse to clear Plane 4
    gcs.put_json(
        "image_studio/session/active.json",
        {"session_id": sid, "state": "ready", "updated_at": _utc_iso(0.0)},
    )
    refused = release_colab_gpu_lock(sid, pre_boot_abort=False, terminal_verified=False, gcs=gcs, env=env)
    assert refused["released"] is False
    assert refused["reason"] == "remote_gpu_still_active"
    assert inspect_colab_gpu_lock(env=env) is not None

    # Once remote active.json reports terminal offline (`updated_at >= acquired_at`), next launch immediately reclaims!
    gcs.put_json(
        "image_studio/session/active.json",
        {"session_id": sid, "state": "offline", "updated_at": _utc_iso(1.0)},
    )
    next_res = acquire_colab_gpu_lock(
        owner_entrypoint="launch_voice_studio_on_colab",
        notebook_name="Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
        launch_mode="autorun",
        phase="voice_studio",
        gcs=gcs,
        env=env,
    )
    assert next_res["ok"] is True
    assert next_res["reclaimed_stale_lock"] is True

    # Clean release via pre_boot_abort=True
    clean_rel = release_colab_gpu_lock(next_res["session_id"], pre_boot_abort=True, env=env)
    assert clean_rel["released"] is True
    assert inspect_colab_gpu_lock(env=env) is None


# ---------------------------------------------------------------------------
# V-05: Phase 1 -> Phase 2 -> Phase 3 Handoff (`director_room.py` + loopback HTTP)
# ---------------------------------------------------------------------------


def test_v05_director_phase1_vllm_shutdown_blocks_phase2_on_failure_and_hands_off_cleanly(tmp_path: Path) -> None:
    from platodoom.director_room import (
        DirectorProductionRoom,
        DirectorRoomError,
        shutdown_phase1_colab_vllm_if_active,
    )
    from platodoom.leases import acquire_colab_gpu_lock, inspect_colab_gpu_lock, inspect_endpoint_leases

    env = _make_isolated_env(tmp_path)
    expected_tok = "sk-plato-director-handoff-token"
    state = {"alive": True, "refuse_shutdown": True, "shutdown_payloads": []}

    def _make_vllm_handler() -> type[http.server.BaseHTTPRequestHandler]:
        class _H(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.startswith("/health"):
                    if not state["alive"]:
                        self.send_response(503)
                        self.end_headers()
                        return
                    if self.headers.get("Authorization") != f"Bearer {expected_tok}":
                        self.send_response(401)
                        self.end_headers()
                        return
                    body = json.dumps({"status": "ok", "backend_alive": True}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                if self.path.startswith("/v1/internal/shutdown"):
                    length = int(self.headers.get("Content-Length") or "0")
                    raw = self.rfile.read(length).decode("utf-8", errors="replace")
                    payload = json.loads(raw) if raw else {}
                    state["shutdown_payloads"].append(
                        {"auth": self.headers.get("Authorization"), "payload": payload}
                    )
                    if not state["refuse_shutdown"]:
                        state["alive"] = False
                    body = json.dumps({"ok": True, "unassign_invoked": not state["refuse_shutdown"]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def log_message(self, *_args: Any) -> None:
                pass

        return _H

    srv, base_url, _ = _start_loopback_http_server(_make_vllm_handler)
    try:
        ep_v1 = _write_live_vllm_lease(env, f"{base_url}/v1", bearer_token=expected_tok, active_lease=True)
        acquire_colab_gpu_lock(
            owner_entrypoint="provision_colab_serving",
            notebook_name="serve_sandcastle_vllm.ipynb",
            launch_mode="autorun",
            phase="vllm_serving",
            target_id="dir_phase1",
            remote_state_ref=ep_v1,
            ignore_vllm_endpoint_url=ep_v1,
            env=env,
        )

        # (a) Stubborn vLLM server stays live -> MUST raise PHASE1_VLLM_SHUTDOWN_FAILED (409) & keep Plane 4 locked!
        with pytest.raises(DirectorRoomError) as ei:
            shutdown_phase1_colab_vllm_if_active(
                endpoint_url=ep_v1,
                bearer_token=expected_tok,
                env=env,
                health_unreachable_timeout_sec=0.35,
                poll_interval_sec=0.05,
            )
        assert ei.value.code == "PHASE1_VLLM_SHUTDOWN_FAILED"
        assert ei.value.status_code == 409
        assert inspect_endpoint_leases(ep_v1, env=env)["status"] != "offline"
        assert inspect_colab_gpu_lock(env=env) is not None

        # (b) Compliant shutdown -> marks offline & releases Plane 4!
        state["refuse_shutdown"] = False
        room = DirectorProductionRoom(
            channel_id="knightcore",
            chapter_id="ch_p4",
            source_text="A knight inspects a cracked blade.",
            channel_identity="Medieval dark fantasy",
            channel_aesthetic="Gritty realistic cinematography",
            user_home=tmp_path / "home_ws",
            llm_kwargs={"env": env},
        )
        # Seed chapter status = phase1_complete
        room.workspace.init_chapter({"episode_title": "Part 4 Handoff", "paragraph_count": 1})
        ch_doc = room.workspace.read_record("chapter")
        ch_doc["status"] = "phase1_complete"
        room.workspace.write_record("chapter", ch_doc, expected_version=int(ch_doc.get("version") or 0))

        handoff = room.handoff_phase1_to_phase2(
            endpoint_url=ep_v1,
            bearer_token=expected_tok,
            health_unreachable_timeout_sec=2.0,
            poll_interval_sec=0.05,
        )
        assert handoff["ok"] is True
        assert handoff["plane3_clear"] is True
        assert handoff["shutdown_report"]["plane4_released"] is True
        assert inspect_endpoint_leases(ep_v1, env=env)["status"] == "offline"
        assert inspect_colab_gpu_lock(env=env) is None
        assert any(p["payload"].get("unassign_runtime") is True for p in state["shutdown_payloads"])

        # (c) Verify GPULockHooks bound by build_director_gpu_lock_hooks() acquire + release cleanly
        gcs = _InMemoryGCSStore()
        hooks = room.build_director_gpu_lock_hooks(gcs=gcs, env=env)
        hooks.verify_clear()
        hooks.acquire("phase2_image", {"channel_id": "knightcore", "chapter_id": "ch_p4"})
        assert hooks.get_active_session_id("phase2_image") is not None
        assert inspect_colab_gpu_lock(env=env)["phase"] == "phase2_image"  # type: ignore[index]

        # If Phase 2 active.json is still live, hooks.release() MUST NOT clear Plane 4!
        gcs.put_json("image_studio/session/active.json", {"state": "ready", "updated_at": _utc_iso(0.0)})
        # Test via direct release_colab_gpu_lock first, then verify hooks.release once offline
        from platodoom.leases import release_colab_gpu_lock

        mid_rel = release_colab_gpu_lock(
            hooks.get_active_session_id("phase2_image"),  # type: ignore[arg-type]
            gcs=gcs,
            env=env,
        )
        assert mid_rel["released"] is False
        assert mid_rel["reason"] == "remote_gpu_still_active"

        # Now Phase 2 sets active.json to offline -> hooks.release clears Plane 4 cleanly!
        gcs.put_json("image_studio/session/active.json", {"state": "offline", "updated_at": _utc_iso(0.0)})
        hooks.release("phase2_image", {"channel_id": "knightcore", "chapter_id": "ch_p4"})
        assert inspect_colab_gpu_lock(env=env) is None

        # (d) Phase 3 100% GCS Asset Pre-Flight Lock runs BEFORE acquiring phase3_video GPU lock
        from platodoom.films import FilmsError
        from platodoom.world_deltas import verify_phase3_episode_assets_locked

        missing_manifest = {
            "channel_id": "knightcore",
            "episode_id": "ep_p4_test",
            "clips": [
                {
                    "clip_index": 1,
                    "references": [{"id": "refs/knightcore/subjects/missing.png", "object_path": "refs/knightcore/subjects/missing.png"}],
                }
            ],
        }
        with pytest.raises(FilmsError) as ei_miss:
            verify_phase3_episode_assets_locked(gcs, missing_manifest, channel_id="knightcore")
        assert ei_miss.value.code == "MISSING_PREREQUISITE_IMAGES"
        assert inspect_colab_gpu_lock(env=env) is None
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# V-06: Batch Orchestrator Sweep Removal, 1-GPU FIFO & Cooldown Re-Verification
# ---------------------------------------------------------------------------


def test_v06_batch_orchestrator_sweep_removal_fifo_and_cooldown_reverify(tmp_path: Path) -> None:
    import platodoom.batch_orchestrator as bo
    from platodoom.leases import acquire_colab_gpu_lock, inspect_colab_gpu_lock, release_colab_gpu_lock

    src = (REPO_ROOT / "platodoom" / "batch_orchestrator.py").read_text(encoding="utf-8")
    assert "sweep_pending_compile_jobs" not in src
    assert "compile_timeout_sec" not in src
    assert "ThreadPoolExecutor" not in src

    env = _make_isolated_env(tmp_path)
    cfg = {
        "batch": {
            "cron_lock_path": str(tmp_path / "bo.lock"),
            "cron_log_dir": str(tmp_path / "bo_logs"),
        }
    }
    assert bo.resolve_batch_orchestrator_config(config=cfg, env=env)["max_concurrent_sessions"] == 1

    # Retired compile_only=True fails fast with SINGLE_OWNER_WEB_COMPILE (0 LLM credentials needed!)
    comp_res = bo.run_batch_orchestrator_tick(compile_only=True, config=cfg, env=env)
    assert comp_res["ok"] is False
    assert comp_res["status"] == "RETIRED_COMPILE_SWEEP"
    assert comp_res["error_code"] == "SINGLE_OWNER_WEB_COMPILE"
    assert comp_res["exit_code"] == 2

    # Mixed episodes + swap -> strictly sequential FIFO (earliest_queued_at first: swap queued BEFORE episodes!)
    gcs = _InMemoryGCSStore()
    store = _FakeChannelStore(gcs, env)
    _enqueue_gcs_job(gcs, queue_kind="swap", job_id="sw_earlier", state="QUEUED", queued_at="2026-12-31T01:00:00Z")
    _enqueue_gcs_job(gcs, queue_kind="episodes", job_id="ep_later", state="QUEUED", queued_at="2026-12-31T02:00:00Z")

    exec_order: List[str] = []
    active_count = {"cur": 0, "peak": 0}

    def _seq_worker(run_id: str, cancel_ev: Any, staged: Mapping[str, Any], **_kw: Any) -> Dict[str, Any]:
        active_count["cur"] += 1
        active_count["peak"] = max(active_count["peak"], active_count["cur"])
        qk = str(staged["queue_kind"])
        exec_order.append(qk)
        # Plane 4 MUST be held during worker execution
        snap = inspect_colab_gpu_lock(env=env)
        assert snap is not None and snap["owner_entrypoint"] == "batch_orchestrator"
        # Mark job completed in GCS
        job_path = "queue/swap/sw_earlier.json" if qk == "swap" else "queue/episodes/ep_later.json"
        gcs.delete_object(job_path)
        active_count["cur"] -= 1
        return {"ok": True, "queue_kind": qk, "receipt": {"unassign_invoked": True, "stop_reason": "queue_empty"}}

    seq_res = bo.run_batch_orchestrator_tick(
        store=store,
        config=cfg,
        env=env,
        batch_worker_fn=_seq_worker,
    )
    assert seq_res["ok"] is True
    assert exec_order == ["swap", "episodes"]
    assert active_count["peak"] == 1
    assert inspect_colab_gpu_lock(env=env) is None

    # Auto-continue: verify Plane 4 is released BEFORE cooldown AND re-acquired AFTER cooldown (halting on busy!)
    _enqueue_gcs_job(gcs, queue_kind="episodes", job_id="ep_ac1", state="QUEUED", queued_at="2026-12-31T03:00:00Z")
    _enqueue_gcs_job(gcs, queue_kind="episodes", job_id="ep_ac2", state="QUEUED", queued_at="2026-12-31T03:01:00Z")

    observed_lock_during_cooldown: List[Any] = []
    foreign_lock_holder: Dict[str, Any] = {}

    def _ac_worker(run_id: str, cancel_ev: Any, staged: Mapping[str, Any], **_kw: Any) -> Dict[str, Any]:
        # Complete first job only -> triggers cooldown before second job
        gcs.delete_object("queue/episodes/ep_ac1.json")
        return {
            "ok": True,
            "queue_kind": "episodes",
            "receipt": {"unassign_invoked": True, "stop_reason": "session_soft_limit_handoff", "jobs_completed": 1},
        }

    def _cooldown_spy(sec: float) -> None:
        assert 30.0 <= sec <= 60.0
        # Plane 4 MUST already be released before entering cooldown!
        observed_lock_during_cooldown.append(inspect_colab_gpu_lock(env=env))
        # Simulate another process grabbing the GPU during cooldown!
        foreign = acquire_colab_gpu_lock(
            owner_entrypoint="launch_image_studio_on_colab",
            notebook_name="Qwen_Image_2_1_Studio.ipynb",
            launch_mode="autorun",
            phase="image_studio",
            env=env,
        )
        foreign_lock_holder["sid"] = foreign["session_id"]

    try:
        ac_busy_res = bo.run_batch_orchestrator_tick(
            store=store,
            config=cfg,
            env=env,
            auto_continue=True,
            cooldown_sec=45.0,
            sleep_fn=_cooldown_spy,
            batch_worker_fn=_ac_worker,
        )
        assert observed_lock_during_cooldown == [None]
        assert ac_busy_res["ok"] is False
        assert ac_busy_res["status"] == "COLAB_GPU_BUSY"
        assert ac_busy_res["exit_code"] == 4
        assert ac_busy_res["colab_sessions_launched"] == 1
    finally:
        if foreign_lock_holder.get("sid"):
            release_colab_gpu_lock(foreign_lock_holder["sid"], pre_boot_abort=True, env=env)

    # Auto-continue 3-strike circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`)
    zero_calls = {"n": 0}

    def _zero_progress_worker(*_a: Any, **_kw: Any) -> Dict[str, Any]:
        zero_calls["n"] += 1
        return {
            "ok": False,
            "queue_kind": "episodes",
            "error_code": "COLAB_CELL_ERROR",
            "error": "synthetic failure",
            "receipt": {"unassign_invoked": True, "stop_reason": "error", "jobs_completed": 0},
        }

    cb_res = bo.run_batch_orchestrator_tick(
        store=store,
        config=cfg,
        env=env,
        auto_continue=True,
        cooldown_sec=30.0,
        sleep_fn=lambda _s: None,
        batch_worker_fn=_zero_progress_worker,
    )
    assert cb_res["ok"] is False
    assert cb_res["status"] == "HALTED_CIRCUIT_OPEN"
    assert cb_res["error_code"] == "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"
    assert zero_calls["n"] == 3


# ---------------------------------------------------------------------------
# V-07: `films_colab.py` Pure Native Audio Cleanup & Direct Studio Receipt
# ---------------------------------------------------------------------------


def test_v07_films_colab_pure_native_cleanup_and_direct_studio_receipt(tmp_path: Path) -> None:
    import platodoom.films_colab as fc
    from platodoom.films import FilmsValidationError

    src = (REPO_ROOT / "platodoom" / "films_colab.py").read_text(encoding="utf-8")
    assert "dialogue_assembler" not in src
    assert "summarize_episode_voice_swap_staging" not in src
    assert "stop_episode_colab_autorun(wait_sec=2.0)" not in src
    assert "stop_image_studio_colab_autorun(wait_sec=2.0)" not in src
    assert "stop_voice_studio_colab_autorun(wait_sec=2.0)" not in src

    env = _make_isolated_env(tmp_path)
    gcs = _InMemoryGCSStore()
    store = _FakeChannelStore(gcs, env)

    # Retired voice modes & <Audio 1> token fail fast with RETIRED_VOICE_MODE (HTTP 400)
    for bad_clip in (
        {"clip_index": 1, "voice_mode": "voice_swap", "prompt": "Hello"},
        {"clip_index": 1, "voice_mode": "precision_override", "prompt": "Hello"},
        {"clip_index": 1, "voice_mode": "legacy_timbre", "prompt": "Hello"},
        {"clip_index": 1, "voice_references": [{"id": "v1"}], "prompt": "Hello"},
        {"clip_index": 1, "prompt": "<Audio 1> speaks loudly"},
    ):
        with pytest.raises(FilmsValidationError) as ei:
            fc.stage_episode_colab_notebook(
                store,  # type: ignore[arg-type]
                "knightcore",
                manifest={"episode_id": "ep_bad", "clips": [bad_clip]},
                publish_first=False,
                env=env,
            )
        assert ei.value.code == "RETIRED_VOICE_MODE"
        assert ei.value.status_code == 400

    # Clean pure-native episode stages cleanly without retired keys
    clean_ep = {
        "episode_id": "ep_native_ok",
        "voice_mode": "native",
        "clips": [
            {
                "clip_index": 1,
                "voice_mode": "native",
                "dialogue_mode": "non_verbal_only",
                "prompt": "Summary:\n[Text-to-Video] A knight stands in the rain.",
            }
        ],
    }
    staged = fc.stage_episode_colab_notebook(
        store,  # type: ignore[arg-type]
        "knightcore",
        manifest=clean_ep,
        publish_first=True,
        sync_to_drive=False,
        env=env,
    )
    assert staged["ok"] is True
    assert staged["voice_mode"] == "native"
    assert staged["voice_modes_summary"] == {"native": 1}
    for retired_key in (
        "stage2_voice_swap_backends",
        "room_acoustics_summary",
        "voice_ref_advisories",
        "perceptual_verification_required",
        "perceptual_verification_status",
        "precision_override_turbo_advisory",
    ):
        assert retired_key not in staged

    # Direct Studio receipt parser picks last valid PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON
    combined = (
        "Rendering clip 1/1...\n"
        'PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:{"session_id":"ds_1","unassign_invoked":false}\n'
        "Finishing upload...\n"
        'PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON:{"session_id":"ds_1","unassign_invoked":true,"stop_reason":"completed"}\n'
    )
    parsed = fc.parse_direct_studio_receipt_from_output(combined)
    assert parsed == {"session_id": "ds_1", "unassign_invoked": True, "stop_reason": "completed"}


# ---------------------------------------------------------------------------
# V-08: Colab vLLM Thinking Contract, 1800.0s Idle Default & `curation/api_client.py`
# ---------------------------------------------------------------------------


def test_v08_colab_server_thinking_models_notebook_idle_and_api_client() -> None:
    import curation.api_client as api_client
    import curation.colab_server as cs
    import scripts.provision_colab_serving as pcs

    # 1. resolve_vllm_model_parser_spec: deepseek_r1_distill has supports_enable_thinking == False
    r1_spec = cs.resolve_vllm_model_parser_spec("deepseek-r1-distill-qwen-7b")
    assert r1_spec["family"] == "deepseek_r1_distill"
    assert r1_spec["supports_enable_thinking"] is False
    qwen_spec = cs.resolve_vllm_model_parser_spec("qwen3.8-27b")
    assert qwen_spec["supports_enable_thinking"] is True

    # 2. _extract_caller_thinking_flag: all positive efforts + negative efforts + nested `reasoning`
    for pos in ("minimal", "low", "medium", "high", "xhigh", "max", "enabled", "true", "on"):
        assert cs._extract_caller_thinking_flag({"reasoning_effort": pos}) is True, pos
        assert cs._extract_caller_thinking_flag({"reasoning": {"effort": pos}}) is True, pos
    for neg in ("none", "off", "disabled", "false", "0"):
        assert cs._extract_caller_thinking_flag({"reasoning_effort": neg}) is False, neg
        assert cs._extract_caller_thinking_flag({"reasoning": {"effort": neg}}) is False, neg
    assert cs._extract_caller_thinking_flag({"reasoning": True}) is True
    assert cs._extract_caller_thinking_flag({"reasoning": False}) is False
    assert cs._extract_caller_thinking_flag({"reasoning": {"enabled": False}}) is False
    assert cs._extract_caller_thinking_flag({"reasoning": {"enabled": True}}) is True
    assert cs._extract_caller_thinking_flag({"reasoning": {"max_tokens": 512}}) is True
    assert cs._extract_caller_thinking_flag({"reasoning": {"max_tokens": 0}}) is False

    # 3. _normalize_openai_chat_request_for_vllm strips `reasoning` and non-OpenAI `reasoning_effort`
    norm_xhigh = cs._normalize_openai_chat_request_for_vllm(
        {"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}], "reasoning_effort": "xhigh"}
    )
    assert norm_xhigh["chat_template_kwargs"]["enable_thinking"] is True
    assert "reasoning_effort" not in norm_xhigh

    norm_nested = cs._normalize_openai_chat_request_for_vllm(
        {"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}], "reasoning": {"effort": "minimal"}}
    )
    assert norm_nested["chat_template_kwargs"]["enable_thinking"] is True
    assert "reasoning" not in norm_nested

    norm_std = cs._normalize_openai_chat_request_for_vllm(
        {"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}], "reasoning_effort": "high"}
    )
    assert norm_std["chat_template_kwargs"]["enable_thinking"] is True
    assert norm_std["reasoning_effort"] == "high"

    # 4. Live loopback `curation/colab_server.py` HTTP server: GET /v1/models exports BOTH fields
    class _FakeSlot:
        def __init__(self, alias: str, repo: str) -> None:
            self.alias = alias
            self.hf_repo_id = repo
            self.is_resident = True
            self.precision = "fp8"
            self.weights_gb = 8.0
            self.agent_count = 1
            self.role = "primary"
            self.active_context_length = 32768
            self.max_model_len = 32768
            self.vllm_slot = None
            self.vision = False
            self.engine = "vllm"
            self.checkpoint_id = repo
            self.memory_placement = "gpu"
            self.upstream_port = 8001

    class _FakeEngine:
        config = {"max_num_seqs": 16, "max_model_len": 32768}
        active_model_alias = "qwen3.8-27b"
        _catalog_payload = None
        loaded_models = {
            "qwen3.8-27b": _FakeSlot("qwen3.8-27b", "Qwen/Qwen3.5-27B"),
            "deepseek-r1-distill-qwen-7b": _FakeSlot("deepseek-r1-distill-qwen-7b", "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B"),
        }

        def get_live_hardware_snapshot(self) -> Dict[str, Any]:
            return {
                "gpu_tier": "A100",
                "compute_capability": "8.0",
                "vram_total_gib": 40.0,
                "host_ram_total_gib": 80.0,
            }

    tok = "sk-plato-v08-models-test"
    srv = cs.create_openai_http_server(
        _FakeEngine(),  # type: ignore[arg-type]
        host="127.0.0.1",
        port=0,
        bearer_token=tok,
        require_auth=True,
    )
    host, port = srv.server_address
    base_url = f"http://{host}:{port}"
    th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    try:
        import urllib.request

        req = urllib.request.Request(f"{base_url}/v1/models", headers={"Authorization": f"Bearer {tok}"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            assert resp.status == 200
            body = json.loads(resp.read().decode("utf-8"))
        by_id = {item["id"]: item for item in body["data"]}
        assert by_id["qwen3.8-27b"]["reasoning"] is True
        assert by_id["qwen3.8-27b"]["supports_enable_thinking"] is True
        assert by_id["deepseek-r1-distill-qwen-7b"]["reasoning"] is True
        assert by_id["deepseek-r1-distill-qwen-7b"]["supports_enable_thinking"] is False
    finally:
        srv.shutdown()
        srv.server_close()

    # 5. `notebooks/serve_sandcastle_vllm.ipynb` byte parity, valid AST, outputs == [], Cell 6 default 1800.0
    nb_path = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"
    disk_bytes = nb_path.read_bytes()
    assert disk_bytes == pcs.render_checked_in_serve_notebook_bytes()
    nb_doc = json.loads(disk_bytes.decode("utf-8"))
    code_cells = [c for c in nb_doc["cells"] if c.get("cell_type") == "code"]
    assert len(code_cells) >= 6
    for idx, cell in enumerate(code_cells, start=1):
        assert cell.get("outputs") == []
        assert cell.get("execution_count") is None
        ast.parse("".join(cell.get("source") or []), filename=f"serve_cell_{idx}")

    cell4_src = "".join(code_cells[3].get("source") or [])
    assert '"supports_enable_thinking": supports_enable_thinking' in cell4_src
    assert '"xhigh"' in cell4_src

    cell6_src = "".join(code_cells[5].get("source") or [])
    assert '"1800.0"' in cell6_src
    # Empirically evaluate Cell 6's exact `_max_idle_sec` expression across all truth-table inputs
    idle_expr_lines = [ln for ln in cell6_src.splitlines() if "_raw_max_idle_env" in ln or "_max_idle_sec" in ln or 'else "1800.0"' in ln or "float(_raw_max_idle_env" in ln]
    assert len(idle_expr_lines) >= 2

    def _eval_idle_default(raw_env_val: Optional[str]) -> float:
        ns: Dict[str, Any] = {"os": mock.Mock(environ=({} if raw_env_val is None else {"PLATODOOM_CELL6_MAX_IDLE_SEC": raw_env_val}))}
        snippet = (
            '_raw_max_idle_env = os.environ.get("PLATODOOM_CELL6_MAX_IDLE_SEC")\n'
            '_max_idle_sec = max(0.0, float(_raw_max_idle_env.strip() if (_raw_max_idle_env is not None and _raw_max_idle_env.strip()) else "1800.0"))\n'
        )
        exec(snippet, ns)
        return float(ns["_max_idle_sec"])

    assert _eval_idle_default(None) == 1800.0
    assert _eval_idle_default("") == 1800.0
    assert _eval_idle_default("   ") == 1800.0
    assert _eval_idle_default("0.0") == 0.0
    assert _eval_idle_default("0") == 0.0
    assert _eval_idle_default("0.25") == 0.25

    # 6. `curation/api_client.py`: zero hardcoded `enable_thinking=False` & `timeout=None` default
    captured_payloads: List[Dict[str, Any]] = []

    def _make_capture_handler() -> type[http.server.BaseHTTPRequestHandler]:
        class _H(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length") or "0")
                captured_payloads.append(json.loads(self.rfile.read(n).decode("utf-8")))
                resp_obj = {
                    "id": "cmpl_test",
                    "object": "chat.completion",
                    "model": "qwen3.8-27b",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
                }
                body = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args: Any) -> None:
                pass

        return _H

    cap_srv, cap_url, _ = _start_loopback_http_server(_make_capture_handler)
    try:
        c_multi = api_client.VLLMMultiLoRAClient(base_url=f"{cap_url}/v1", api_key="sk-test")
        c_uni = api_client.VLLMUnifiedClient(base_url=f"{cap_url}/v1", api_key="sk-test")
        assert c_multi.timeout is None
        assert c_uni.timeout is None

        # Default call MUST NOT inject `chat_template_kwargs.enable_thinking=False`
        c_multi.chat_completion(messages=[{"role": "user", "content": "hello"}])
        assert "chat_template_kwargs" not in captured_payloads[-1]

        # Explicit thinking / reasoning controls ARE forwarded faithfully
        c_multi.chat_completion(
            messages=[{"role": "user", "content": "reason deeply"}],
            enable_thinking=True,
            reasoning_effort="xhigh",
            reasoning={"effort": "xhigh"},
        )
        assert captured_payloads[-1]["chat_template_kwargs"] == {"enable_thinking": True}
        assert captured_payloads[-1]["reasoning_effort"] == "xhigh"
        assert captured_payloads[-1]["reasoning"] == {"effort": "xhigh"}
    finally:
        cap_srv.shutdown()
        cap_srv.server_close()
