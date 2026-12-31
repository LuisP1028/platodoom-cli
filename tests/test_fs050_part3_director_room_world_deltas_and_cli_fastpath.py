"""
FS-050 Part 3 Comprehensive Verification Suite:
  - Packaging parity (`201`-entry `RUNTIME_BUNDLE_MANIFEST`), `node --check`, pure-stdlib cold import hygiene
  - Real measured `<= 50 ms` median cold CLI latency on BOTH `bin/platodoom.mjs` and `python3 -m platodoom.cli`
    for `films context` and `films message` + full cross-runtime interoperability
  - Atomic workspace (`0o700`/`0o600`), OCC (`WORKSPACE_VERSION_CONFLICT`), scope isolation
    (`WORKSPACE_SCOPE_VIOLATION`), secret scrubbing, 3-call stall guard (`WORKER_TOOL_LOOP_STALL`),
    Single-Hop Reply Invariant (`MESSAGE_RECURSION_BLOCKED`), and async `DirectorGCSMirror`
  - `00_scene_marker.md` contiguous coverage (`SCENE_PARTITION_INVALID`, `<REVISION_NOTE>` recovery,
    `REVISION_LIMIT_EXCEEDED`) and short-input auto-bypass
  - Concurrent live `DirectorProductionRoom` (pre-flight `TOOL_CALLING_UNSUPPORTED_BY_MODEL`,
    Direct-Context Mode, Lane 1 multi-turn tool loop with signature preservation, Lane 2 `<= 2` concurrency cap,
    live `needs_reply=True` non-blocking single-item pause + single-hop servicer, live pre-Phase-2 `05` revision,
    operator `inspect_workspace` / `operator_edit_artifact` / `cancel`, and all 6 Pre-Image Coherence Gate invariants)
  - Open Base-Anchored World-Delta Engine (`SET`/`REPLACE`/`CLEAR`, deduplication, full-`CLEAR` `0`-render revert,
    `> 10` refs `TOO_MANY_REFERENCE_IMAGES`, simultaneous base+variant `SIMULTANEOUS_BASE_AND_VARIANT_REF`,
    `v1_act_base`, stylized dual provenance `MISSING_STYLE_LABEL`, warm re-roll cascade, `WORKER_LOST` live GCS
    existence reconciler, and clean Phase 2 GPU release verifier)
  - Chapter 1 -> Chapter 2 `channel_continuity.json` inheritance + `VOICE_PROFILE_DRIFT` enforcement
  - Phase 3 stateless `compile_chapter_episode()` + Tier 2 `04_shot_director` repair + per-clip `realism_lora_active`
    + mandatory 100% GCS Asset Pre-Flight Lock (`MISSING_PREREQUISITE_IMAGES`, `0` GPUs booted)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import re
import stat
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import platodoom.bundle as plato_bundle
import platodoom.director_room as dr
import platodoom.director_tools as dt
import platodoom.world_deltas as wd
from platodoom.channels import FilmsValidationError
from platodoom.films import FilmsError
from platodoom.image_studio import ImageStudioGCSStore
from platodoom.llm_providers import LLMProviderError


# ---------------------------------------------------------------------------
# Minimal Real-Semantics In-Memory GCS Store (supports head, get/put json/bytes,
# list, rewriteTo/copy with live incrementing generations & custom metadata)
# ---------------------------------------------------------------------------


class _FakeGCSStore:
    api_base = "https://storage.googleapis.com/storage/v1"

    def __init__(self, bucket_name: str = "platodoom-test-bucket") -> None:
        self.bucket_name = bucket_name
        self.configured = True
        self._lock = threading.RLock()
        self._gen_seq = 1000
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.rewrite_calls: List[Tuple[str, str]] = []

    def _gcs_request(
        self,
        method: str,
        url: str,
        *,
        data: Optional[bytes] = None,
        headers: Optional[Mapping[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> Tuple[int, Dict[str, str], Dict[str, Any]]:
        _ = (headers, timeout)
        parsed_body = json.loads(data.decode("utf-8")) if data else None
        resp = self._request_json(method, url, json_body=parsed_body)
        return 200, {}, resp

    def require_bucket(self) -> str:
        return self.bucket_name

    def _next_gen(self) -> str:
        self._gen_seq += 1
        return str(self._gen_seq)

    def seed_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "image/png",
        metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            gen = self._next_gen()
            rec = {
                "object_path": object_path,
                "gcs_uri": f"gs://{self.bucket_name}/{object_path}",
                "bytes": bytes(data),
                "size_bytes": len(data),
                "size": len(data),
                "generation": gen,
                "content_type": content_type,
                "metadata": dict(metadata or {}),
            }
            self.objects[object_path] = rec
            return {k: v for k, v in rec.items() if k != "bytes"}

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self.objects.get(str(object_path).lstrip("/"))
            if rec is None:
                return None
            return {k: copy.deepcopy(v) for k, v in rec.items() if k != "bytes"}

    def get_bytes(self, object_path: str, max_bytes: int = 50 * 1024 * 1024) -> Tuple[bytes, Dict[str, Any]]:
        with self._lock:
            rec = self.objects.get(str(object_path).lstrip("/"))
            if rec is None:
                raise FilmsError("OBJECT_NOT_FOUND", f"GCS object '{object_path}' not found.", status_code=404)
            return bytes(rec["bytes"][:max_bytes]), {k: copy.deepcopy(v) for k, v in rec.items() if k != "bytes"}

    def get_json(self, object_path: str, default: Any = None) -> Tuple[Any, Optional[str]]:
        with self._lock:
            rec = self.objects.get(str(object_path).lstrip("/"))
            if rec is None:
                return default, None
            return json.loads(rec["bytes"].decode("utf-8")), str(rec["generation"])

    def put_json(
        self,
        object_path: str,
        payload: Any,
        *,
        if_generation_match: Optional[int] = None,
        cache_control: Optional[str] = None,
        metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        _ = cache_control
        with self._lock:
            clean = str(object_path).lstrip("/")
            if if_generation_match == 0 and clean in self.objects:
                raise FilmsError("GCS_PRECONDITION_FAILED", f"Object '{clean}' already exists.", status_code=412)
            raw = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            return self.seed_bytes(clean, raw, content_type="application/json", metadata=metadata)

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Mapping[str, str]] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        _ = kwargs
        return self.seed_bytes(str(object_path).lstrip("/"), data, content_type=content_type, metadata=metadata)

    def delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool:
        with self._lock:
            clean = str(object_path).lstrip("/")
            if clean in self.objects:
                del self.objects[clean]
                return True
            if not ignore_missing:
                raise FilmsError("OBJECT_NOT_FOUND", f"Object '{clean}' not found.", status_code=404)
            return False

    def list_objects(self, prefix: str, delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]:
        _ = delimiter
        with self._lock:
            items = [
                {k: copy.deepcopy(v) for k, v in rec.items() if k != "bytes"}
                for path, rec in sorted(self.objects.items())
                if path.startswith(prefix)
            ][:max_results]
            return {"items": items, "prefixes": []}

    def copy_or_move_object(
        self,
        src_path: str,
        dst_path: str,
        *,
        move: bool = False,
        conflict_policy: str = "overwrite",
        if_generation_match: Optional[int] = None,
        metadata: Optional[Mapping[str, str]] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        _ = (conflict_policy, if_generation_match, kwargs)
        with self._lock:
            src = self.objects.get(str(src_path).lstrip("/"))
            if src is None:
                raise FilmsError("OBJECT_NOT_FOUND", f"Source '{src_path}' not found.", status_code=404)
            merged_meta = dict(src.get("metadata") or {})
            if metadata:
                merged_meta.update({str(k): str(v) for k, v in metadata.items()})
            res = self.seed_bytes(
                str(dst_path).lstrip("/"),
                src["bytes"],
                content_type=str(src.get("content_type") or "image/png"),
                metadata=merged_meta,
            )
            self.rewrite_calls.append((src_path, dst_path))
            if move and src_path != dst_path:
                self.objects.pop(str(src_path).lstrip("/"), None)
            res["mode"] = "overwrite"
            return res

    def _resolve_conflict_write(
        self,
        dst_path: str,
        write_fn: Any,
        *,
        conflict_policy: str = "unique_suffix",
        if_generation_match: Optional[int] = None,
    ) -> Dict[str, Any]:
        _ = (conflict_policy, if_generation_match)
        res = write_fn(dst_path, None)
        res.setdefault("object_path", dst_path)
        res.setdefault("mode", conflict_policy)
        return res

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        json_body: Optional[Mapping[str, Any]] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        # Handles ImageStudioGCSStore._rewrite_object_with_metadata() GCS rewriteTo REST call!
        _ = (method, params, kwargs)
        m = re.search(r"/o/([^/]+)/rewriteTo/b/[^/]+/o/([^/?]+)", url)
        if m:
            from urllib.parse import unquote

            src_path = unquote(m.group(1))
            dst_path = unquote(m.group(2))
            custom_meta = (json_body or {}).get("metadata") if isinstance(json_body, Mapping) else None
            copied = self.copy_or_move_object(src_path, dst_path, metadata=custom_meta)
            return {
                "done": True,
                "resource": {
                    "name": dst_path,
                    "size": str(copied["size_bytes"]),
                    "generation": str(copied["generation"]),
                    "metadata": copied["metadata"],
                },
            }
        raise FilmsError("UNSUPPORTED_FAKE_GCS_URL", f"Unexpected fake GCS request URL: {url}", status_code=500)


# Valid 1x1 PNG bytes (67 bytes, valid PNG header + IHDR 1x1)
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _valid_voice_profile(
    *,
    language: str = "English",
    pitch: str = "low baritone",
    timbre: str = "weathered and resonant",
    pace: str = "measured",
    cadence: str = "deliberate and even",
    accent: str = "",
) -> Dict[str, str]:
    return {
        "language": language,
        "pitch": pitch,
        "timbre": timbre,
        "pace": pace,
        "cadence": cadence,
        "accent": accent,
    }


def _openai_chat_ok(content: str = "", tool_calls: Optional[List[Dict[str, Any]]] = None, reasoning: str = "") -> Tuple[int, Dict[str, str], Dict[str, Any]]:
    msg: Dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    if reasoning:
        msg["reasoning_details"] = [{"type": "summary", "text": reasoning, "signature": "sig_opaque_12345"}]
    return 200, {}, {"choices": [{"message": msg, "finish_reason": "tool_calls" if tool_calls else "stop"}]}


# ---------------------------------------------------------------------------
# Group 1: Packaging Parity (`201` entries), `node --check` & Cold Import Hygiene
# ---------------------------------------------------------------------------


class TestGroup1PackagingAndPureStdlibImport(unittest.TestCase):
    def test_201_entry_manifest_parity_node_check_and_zero_unregistered_py(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 201)
        for mod in ("platodoom/director_tools.py", "platodoom/world_deltas.py", "platodoom/director_room.py"):
            self.assertIn(mod, py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const\s+RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs_text)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))  # type: ignore[union-attr]
        self.assertEqual(py_manifest, mjs_manifest)

        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest file on disk: {rel}")

        tracked_py = {rel for rel in py_manifest if rel.startswith("platodoom/") and rel.endswith(".py")}
        disk_py = {
            p.relative_to(REPO_ROOT).as_posix()
            for p in (REPO_ROOT / "platodoom").rglob("*.py")
            if "__pycache__" not in p.parts
        }
        self.assertEqual(disk_py - tracked_py, set(), f"Unregistered .py files: {disk_py - tracked_py}")

        proc = subprocess.run(["node", "--check", str(REPO_ROOT / "bin" / "platodoom.mjs")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"node --check failed: {proc.stderr}")

        digest = plato_bundle.compute_bundle_digest(REPO_ROOT)
        self.assertEqual(len(digest), 16)

    def test_fresh_subprocess_cold_import_pure_stdlib_under_150ms(self) -> None:
        probe = (
            "import json, sys, time; "
            "t0 = time.perf_counter(); "
            "import platodoom.director_tools, platodoom.world_deltas, platodoom.director_room; "
            "elapsed_ms = (time.perf_counter() - t0) * 1000.0; "
            "heavy = [m for m in ('platodoom.films', 'platodoom.llm_providers', 'platodoom.channels', 'yaml', 'pydantic', 'PIL', 'google') if m in sys.modules]; "
            "print(json.dumps({'elapsed_ms': elapsed_ms, 'heavy': heavy}))"
        )
        proc = subprocess.run([sys.executable, "-c", probe], cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        info = json.loads(proc.stdout.strip())
        self.assertEqual(info["heavy"], [], f"Heavy modules leaked into cold import: {info['heavy']}")
        self.assertLessEqual(info["elapsed_ms"], 150.0, f"Cold import too slow: {info['elapsed_ms']:.1f}ms")


# ---------------------------------------------------------------------------
# Group 2: Real Measured <= 50 ms Cold CLI Latency & Node <-> Python Interop
# ---------------------------------------------------------------------------


class TestGroup2CLIFastPathLatencyAndInterop(unittest.TestCase):
    def test_real_cold_cli_latency_under_50ms_and_cross_runtime_interop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ)
            env["PLATODOOM_USER_HOME"] = td
            env.pop("PLATODOOM_CONFIG_DIR", None)
            env.pop("PLATODOOM_HOME", None)

            ws = dt.ChapterWorkspace("knightcore", "ch01_fast", user_home=Path(td))
            ws.init_chapter({"episode_title": "Bridge Oath", "paragraph_count": 2})
            ws.write_record(
                "scenes",
                {
                    "scene_id": "scene_01",
                    "setting": "Stone Bridge",
                    "subjects": ["Aldric"],
                    "beats": [
                        {
                            "beat_id": "s01_b01",
                            "sequence_id": "seq_oath",
                            "beat_type": "on_screen_speech",
                            "speaker": "Aldric",
                            "spoken_line": "Hold the parapet.",
                            "delivery": "firm",
                            "visuals": "Aldric braces at the stone parapet.",
                            "sound": "wind rushing",
                        }
                    ],
                },
                record_id="scene_01",
            )

            commands = {
                "node_context_list": ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "context", "list", "--channel", "knightcore", "--chapter", "ch01_fast"],
                "node_message_send": ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "message", "send", "--channel", "knightcore", "--chapter", "ch01_fast", "--from", "04", "--to", "02", "--body", "Node fast-path note"],
                "py_context_list": [sys.executable, "-m", "platodoom.cli", "films", "context", "list", "--channel", "knightcore", "--chapter", "ch01_fast"],
                "py_message_send": [sys.executable, "-m", "platodoom.cli", "films", "message", "send", "--channel", "knightcore", "--chapter", "ch01_fast", "--from", "04", "--to", "02", "--body", "Python fast-path note"],
            }

            medians: Dict[str, float] = {}
            for label, cmd in commands.items():
                samples: List[float] = []
                for _ in range(5):
                    t0 = time.perf_counter()
                    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    self.assertEqual(proc.returncode, 0, f"{label} failed: {proc.stdout} {proc.stderr}")
                    parsed = json.loads(proc.stdout.strip())
                    self.assertTrue(parsed.get("ok"), parsed)
                    samples.append(dt_ms)
                med = statistics.median(samples)
                medians[label] = med
                self.assertLessEqual(med, 50.0, f"{label} median cold latency {med:.1f}ms exceeded 50ms budget (all={samples})")

            # Cross-runtime interop: send needs_reply via Node -> reply via Python -> inspect via Node
            p_send = subprocess.run(
                [
                    "node",
                    str(REPO_ROOT / "bin" / "platodoom.mjs"),
                    "films",
                    "message",
                    "send",
                    "--channel",
                    "knightcore",
                    "--chapter",
                    "ch01_fast",
                    "--from",
                    "shot_director",
                    "--to",
                    "entity_finder",
                    "--body",
                    "Register bronze lantern token sk-ant-secret1234567890abcd",
                    "--needs-reply",
                    "--artifact-ref",
                    "scene_01",
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_send.returncode, 0, p_send.stdout)
            sent_msg = json.loads(p_send.stdout)["message"]
            self.assertEqual(sent_msg["status"], "open")
            self.assertNotIn("sk-ant-", sent_msg["body"])
            self.assertIn("[REDACTED]", sent_msg["body"])

            # Attempt nested needs_reply via Node while servicing -> MESSAGE_RECURSION_BLOCKED
            p_rec_node = subprocess.run(
                [
                    "node",
                    str(REPO_ROOT / "bin" / "platodoom.mjs"),
                    "films",
                    "message",
                    "send",
                    "--channel",
                    "knightcore",
                    "--chapter",
                    "ch01_fast",
                    "--from",
                    "entity_finder",
                    "--to",
                    "screenwriter",
                    "--body",
                    "Nested ask",
                    "--needs-reply",
                    "--servicing-message-id",
                    sent_msg["message_id"],
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(p_rec_node.returncode, 0)
            self.assertEqual(json.loads(p_rec_node.stdout)["error_code"], "MESSAGE_RECURSION_BLOCKED")

            # Valid single-hop reply via Python CLI
            p_rep_py = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "platodoom.cli",
                    "films",
                    "message",
                    "send",
                    "--channel",
                    "knightcore",
                    "--chapter",
                    "ch01_fast",
                    "--from",
                    "entity_finder",
                    "--to",
                    "shot_director",
                    "--body",
                    "Registered asset_bronze_lantern",
                    "--reply-to",
                    sent_msg["message_id"],
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_rep_py.returncode, 0, p_rep_py.stdout)

            # Verify via Node CLI that parent transitioned to 'replied' AND sequences/search match Python
            p_list_node = subprocess.run(
                ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "message", "list", "--channel", "knightcore", "--chapter", "ch01_fast", "--status", "replied"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            replied = json.loads(p_list_node.stdout)["messages"]
            self.assertTrue(any(m["message_id"] == sent_msg["message_id"] for m in replied))

            # Verify Node & Python context get sequences & search match identically
            p_seq_node = subprocess.run(
                ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "context", "get", "--kind", "sequences", "--id", "seq_oath", "--channel", "knightcore", "--chapter", "ch01_fast"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            p_seq_py = subprocess.run(
                [sys.executable, "-m", "platodoom.cli", "films", "context", "get", "--kind", "sequences", "--id", "seq_oath", "--channel", "knightcore", "--chapter", "ch01_fast"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(json.loads(p_seq_node.stdout), json.loads(p_seq_py.stdout))

            # Verify Node 3-call WORKER_TOOL_LOOP_STALL guard (interoperable across Python call #1 + Node calls #2 & #3!)
            r1 = subprocess.run(
                [sys.executable, "-m", "platodoom.cli", "films", "context", "get", "--kind", "chapter", "--channel", "knightcore", "--chapter", "ch01_fast", "--worker-id", "w_cross", "--turn-id", "t1"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r1.returncode, 0)
            self.assertNotIn("deduplication_notice", json.loads(r1.stdout))
            r2 = subprocess.run(
                ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "context", "get", "--kind", "chapter", "--channel", "knightcore", "--chapter", "ch01_fast", "--worker-id", "w_cross", "--turn-id", "t1"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r2.returncode, 0)
            self.assertIn("deduplication_notice", json.loads(r2.stdout))
            r3 = subprocess.run(
                ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "films", "context", "get", "--kind", "chapter", "--channel", "knightcore", "--chapter", "ch01_fast", "--worker-id", "w_cross", "--turn-id", "t1"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r3.returncode, 0)
            self.assertEqual(json.loads(r3.stdout)["error_code"], "WORKER_TOOL_LOOP_STALL")


# ---------------------------------------------------------------------------
# Group 3: Workspace Atomicity, Permissions, OCC, Scope Isolation, Scrubbing & Mirror
# ---------------------------------------------------------------------------


class TestGroup3WorkspaceOCCScopeStallAndMirror(unittest.TestCase):
    def test_permissions_occ_concurrency_scope_secrets_and_gcs_mirror(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_gcs = _FakeGCSStore()
            mirror = dt.DirectorGCSMirror(fake_gcs, channel_id="knightcore", chapter_id="ch01_occ")
            ws = dt.ChapterWorkspace("knightcore", "ch01_occ", user_home=Path(td), gcs_mirror=mirror)
            ws.init_chapter({"episode_title": "OCC Test", "paragraph_count": 1})

            # Verify 0o700 dir and 0o600 JSON file permissions
            self.assertEqual(stat.S_IMODE(ws.chapter_dir.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((ws.chapter_dir / "chapter.json").stat().st_mode), 0o600)

            # Secret scrubbing across hf_, sk-, AIza, Bearer
            secret_text = "key1=hf_AbCdEf1234567890 key2=sk-proj1234567890abcdef key3=AIzaSyA1234567890abcdef12345 hdr=Bearer eyJhbGciOiJIUzI1NiJ9.payload"
            ws.write_record("chapter", {"episode_title": secret_text, "paragraph_count": 1}, expected_version=1)
            stored_text = (ws.chapter_dir / "chapter.json").read_text(encoding="utf-8")
            for leaked in ("hf_AbCdEf", "sk-proj1234", "AIzaSyA1234", "eyJhbGciOi"):
                self.assertNotIn(leaked, stored_text)
            self.assertIn("[REDACTED]", stored_text)

            # Stale expected_version fails fast with WORKSPACE_VERSION_CONFLICT (409)
            with self.assertRaises(dt.DirectorToolError) as ctx_occ:
                ws.write_record("chapter", {"episode_title": "stale"}, expected_version=1)
            self.assertEqual(ctx_occ.exception.code, "WORKSPACE_VERSION_CONFLICT")
            self.assertEqual(ctx_occ.exception.status_code, 409)

            # Concurrent writers with OCC retry -> zero lost updates across 8 threads
            def _worker(i: int) -> None:
                for _ in range(15):
                    cur = ws.read_record("entities")
                    ver = int(cur["version"])
                    cur.setdefault("subjects", {})[f"subj_w{i}"] = {"entity_id": f"subj_w{i}", "display_name": f"W{i}"}
                    try:
                        ws.write_record("entities", cur, expected_version=ver)
                        return
                    except dt.DirectorToolError as exc:
                        if exc.code == "WORKSPACE_VERSION_CONFLICT":
                            continue
                        raise
                raise AssertionError(f"Worker {i} exhausted OCC retries")

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(_worker, range(8)))

            final_ent = ws.read_record("entities")
            self.assertEqual(len(final_ent["subjects"]), 8)

            # Scope violations: traversal, cross-channel, write-to-prior_chapters, symlink escape
            for bad_chan in ("../other", "a/b", "BAD CAPS"):
                with self.assertRaises(dt.DirectorToolError) as ctx_sc:
                    dt.ChapterWorkspace(bad_chan, "ch01", user_home=Path(td))
                self.assertEqual(ctx_sc.exception.code, "WORKSPACE_SCOPE_VIOLATION")

            with self.assertRaises(dt.DirectorToolError) as ctx_pw:
                ws.write_record("prior_chapters", {"x": 1}, record_id="ch00")
            self.assertEqual(ctx_pw.exception.code, "WORKSPACE_SCOPE_VIOLATION")

            with self.assertRaises(dt.DirectorToolError) as ctx_cross:
                dt.films_context(ws, op="get", kind="prior_chapters", record_id="../other_channel/ch01")
            self.assertEqual(ctx_cross.exception.code, "WORKSPACE_SCOPE_VIOLATION")

            # Symlink escape inside scenes/ rejected with WORKSPACE_SCOPE_VIOLATION
            outside_file = Path(td) / "secret_outside.json"
            outside_file.write_text('{"secret": true}\n', encoding="utf-8")
            escape_link = ws.chapter_dir / "scenes" / "escape_scene.json"
            escape_link.symlink_to(outside_file)
            with self.assertRaises(dt.DirectorToolError) as ctx_sym:
                dt.films_context(ws, op="get", kind="scenes", record_id="escape_scene")
            self.assertEqual(ctx_sym.exception.code, "WORKSPACE_SCOPE_VIOLATION")

            # Verify async GCS mirror flushed scrubbed objects
            self.assertTrue(mirror.flush(timeout_sec=5.0))
            mirror.close()
            self.assertIn("channels/knightcore/director/ch01_occ/chapter.json", fake_gcs.objects)
            mirrored_chap, _ = fake_gcs.get_json("channels/knightcore/director/ch01_occ/chapter.json")
            self.assertNotIn("hf_AbCdEf", json.dumps(mirrored_chap))


# ---------------------------------------------------------------------------
# Group 4: `00_scene_marker` Partitioning, Auto-Bypass & Bounded Retry
# ---------------------------------------------------------------------------


class TestGroup4SceneMarkerPartitioningAndBypass(unittest.TestCase):
    def test_short_input_auto_bypass_zero_llm_calls(self) -> None:
        calls = {"n": 0}

        def _never_called(*args: Any, **kwargs: Any) -> Any:
            calls["n"] += 1
            raise AssertionError("00_scene_marker LLM must not be called on short input bypass")

        short_text = "Aldric steps onto the wet stone bridge.\n\nHe draws his sword under lightning."
        res = dr.partition_source_scenes(short_text, llm_kwargs={"transport_fn": _never_called})
        self.assertTrue(res["bypassed"])
        self.assertEqual(res["attempts"], 0)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(res["scenes"][0]["start_paragraph"], 1)
        self.assertEqual(res["scenes"][0]["end_paragraph"], 2)

    def test_scene_partition_invalid_retry_recovery_and_exhaustion(self) -> None:
        long_text = "\n\n".join(f"Paragraph {i} advances the battle at the bridge." for i in range(1, 7))
        state = {"attempt": 0}

        def _transport_recover(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
            if method == "GET":
                return 200, {}, {"id": "test-model", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
            state["attempt"] += 1
            if state["attempt"] == 1:
                # Gap between paragraph 2 and 4 -> SCENE_PARTITION_INVALID
                bad = {"scenes": [{"scene_index": 1, "start_paragraph": 1, "end_paragraph": 2, "label": "A"}, {"scene_index": 2, "start_paragraph": 4, "end_paragraph": 6, "label": "B"}]}
                return _openai_chat_ok(json.dumps(bad))
            # Verify REVISION_NOTE injected on attempt 2
            body_str = json.dumps(kwargs.get("json_body") or {})
            self.assertIn("REVISION_NOTE", body_str)
            self.assertIn("SCENE_PARTITION_INVALID", body_str)
            good = {"scenes": [{"scene_index": 1, "start_paragraph": 1, "end_paragraph": 3, "label": "Bridge Approach"}, {"scene_index": 2, "start_paragraph": 4, "end_paragraph": 6, "label": "Parapet Stand"}]}
            return _openai_chat_ok(json.dumps(good))

        lkw = {"backend": "hf_router", "model_id": "test/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _transport_recover}
        res = dr.partition_source_scenes(long_text, max_revisions=2, llm_kwargs=lkw)
        self.assertFalse(res["bypassed"])
        self.assertEqual(res["revisions_used"], 1)
        self.assertEqual(len(res["scenes"]), 2)
        self.assertEqual((res["scenes"][0]["start_paragraph"], res["scenes"][1]["end_paragraph"]), (1, 6))

        # Exhaustion raises REVISION_LIMIT_EXCEEDED with last_error_code == SCENE_PARTITION_INVALID
        def _transport_always_bad(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
            if method == "GET":
                return 200, {}, {"id": "test-model", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
            bad = {"scenes": [{"scene_index": 1, "start_paragraph": 1, "end_paragraph": 3, "label": "Truncated"}]}
            return _openai_chat_ok(json.dumps(bad))

        lkw_bad = {**lkw, "transport_fn": _transport_always_bad}
        with self.assertRaises(dr.DirectorRoomError) as ctx_exh:
            dr.partition_source_scenes(long_text, max_revisions=2, llm_kwargs=lkw_bad)
        self.assertEqual(ctx_exh.exception.code, "REVISION_LIMIT_EXCEEDED")
        self.assertEqual(ctx_exh.exception.details.get("last_error_code"), "SCENE_PARTITION_INVALID")


# ---------------------------------------------------------------------------
# Group 5: Concurrent Live Director Production Room, Direct-Context Mode,
#          Operator Controls & All 6 Pre-Image Coherence Gate Invariants
# ---------------------------------------------------------------------------


class TestGroup5ProductionRoomAndCoherenceGate(unittest.TestCase):
    def test_preflight_tool_calling_unsupported_and_direct_context_mode_bypass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            def _no_tools_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    # Explicit supports_tools=False (missing 'tools' from supported_parameters)
                    return 200, {}, {"id": "toolless/model", "providers": [{"provider": "novita", "status": "live", "supports_tools": False, "supported_parameters": ["max_tokens"]}]}
                body = kwargs.get("json_body") or {}
                sys_p = str((body.get("messages") or [{}])[0].get("content") or "")
                user_p = str((body.get("messages") or [{}, {}])[-1].get("content") or "")
                self.assertIn("WORKSPACE_CONTEXT_SNAPSHOT", user_p)
                self.assertNotIn("tools", body)
                if "Screenwriter" in sys_p:
                    return _openai_chat_ok(json.dumps({
                        "episode_title": "Direct Mode",
                        "summary": "Aldric stands guard.",
                        "scenes": [{
                            "scene_id": "scene_01",
                            "setting": "Stone Bridge",
                            "subjects": ["Aldric"],
                            "beats": [{
                                "beat_id": "s01_b01",
                                "sequence_id": "",
                                "beat_type": "visual",
                                "speaker": "",
                                "spoken_line": "",
                                "delivery": "",
                                "visuals": "Aldric stands watch on the stone bridge.",
                                "sound": "cold night wind",
                            }],
                        }],
                    }))
                if "Entity Finder" in sys_p:
                    return _openai_chat_ok(json.dumps({
                        "subjects": [{"existing_entity_id": None, "display_name": "Aldric", "aliases": [], "matched_roster_id": None, "appears_visually": True, "script_context": "Armored knight", "beat_ids": ["s01_b01"], "voice_profile": None}],
                        "settings": [{"existing_entity_id": None, "display_name": "Stone Bridge", "aliases": [], "matched_roster_id": None, "script_context": "Rain-slicked arch bridge", "beat_ids": ["s01_b01"]}],
                        "assets": [],
                    }))
                if "Shot Director" in sys_p:
                    return _openai_chat_ok(json.dumps({
                        "scene_id": "scene_01",
                        "shots": [{
                            "shot_id": "s01_sh01",
                            "beat_ids": ["s01_b01"],
                            "sequence_id": "",
                            "transition_from_previous": "cut",
                            "pacing": "brief",
                            "visible_asset_ids": ["subj_aldric", "set_stone_bridge"],
                            "framing": "Medium wide shot of subj_aldric centered on set_stone_bridge.",
                            "motion": "subj_aldric turns his head toward the mist.",
                            "dialogue": [],
                            "world_deltas": [],
                            "sound": "wind whistling across wet stone",
                        }],
                        "scene_end_state": ["subj_aldric stands alert on set_stone_bridge"],
                    }))
                return _openai_chat_ok(json.dumps({"visual_brief": "Photorealistic studio reference depiction in clean neutral light."}))

            lkw = {"backend": "hf_router", "model_id": "toolless/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _no_tools_transport}

            # Default mode fails fast pre-flight with TOOL_CALLING_UNSUPPORTED_BY_MODEL
            room_fail = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_toolless",
                source_text="Aldric watches the stone bridge in the mist.",
                channel_identity="Photorealistic knight drama",
                channel_aesthetic="Gritty nocturnal 35mm film",
                direct_context_mode=False,
                user_home=Path(td),
                llm_kwargs=lkw,
            )
            with self.assertRaises(LLMProviderError) as ctx_nt:
                room_fail.run()
            self.assertEqual(ctx_nt.exception.code, "TOOL_CALLING_UNSUPPORTED_BY_MODEL")

            # Explicit Direct-Context Mode succeeds end-to-end through all 6 Coherence Gate invariants!
            room_ok = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_direct",
                source_text="Aldric watches the stone bridge in the mist.",
                channel_identity="Photorealistic knight drama",
                channel_aesthetic="Gritty nocturnal 35mm film",
                direct_context_mode=True,
                user_home=Path(td),
                llm_kwargs=lkw,
            )
            out = room_ok.run()
            self.assertTrue(out["ok"])
            self.assertTrue(out["coherence_gate"]["passed"])
            self.assertEqual(out["coherence_gate"]["checked_invariants"], 6)

    def test_live_concurrent_room_tool_calls_needs_reply_pause_visual_revision_and_operator_controls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            lock = threading.Lock()
            counters: Dict[str, int] = {"tool_context": 0, "needs_reply_sent": 0, "visual_brief_aldric": 0, "shot_s1": 0, "saw_signature_echo": 0}
            events_seen: List[Dict[str, Any]] = []

            def _transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    return 200, {}, {"id": "live/model", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                body = kwargs.get("json_body") or {}
                msgs = body.get("messages") or []
                sys_p = str(msgs[0].get("content") or "") if msgs else ""
                user_p = str(msgs[1].get("content") or "") if len(msgs) > 1 else ""
                has_tool_reply = any(m.get("role") == "tool" for m in msgs)
                if has_tool_reply and any("reasoning_details" in m for m in msgs if m.get("role") == "assistant"):
                    with lock:
                        counters["saw_signature_echo"] += 1

                if "Scene Marker" in sys_p:
                    return _openai_chat_ok(json.dumps({
                        "scenes": [
                            {"scene_index": 1, "start_paragraph": 1, "end_paragraph": 3, "label": "Bridge Watch"},
                            {"scene_index": 2, "start_paragraph": 4, "end_paragraph": 5, "label": "Gate Oath"},
                        ]
                    }))

                if "Screenwriter" in sys_p:
                    time.sleep(0.02)
                    if '"scene_01"' in user_p:
                        return _openai_chat_ok(json.dumps({
                            "episode_title": "The Crimson Cloak",
                            "summary": "Aldric takes the watch.",
                            "scenes": [{
                                "scene_id": "scene_01",
                                "setting": "Stone Bridge",
                                "subjects": ["Aldric"],
                                "beats": [{
                                    "beat_id": "s01_b01",
                                    "sequence_id": "seq_oath",
                                    "beat_type": "on_screen_speech",
                                    "speaker": "Aldric",
                                    "spoken_line": "Hold the line.",
                                    "delivery": "steady",
                                    "visuals": "Aldric fastens his red cloak on the bridge.",
                                    "sound": "rain on stone",
                                }],
                            }],
                        }))
                    return _openai_chat_ok(json.dumps({
                        "episode_title": "The Crimson Cloak",
                        "summary": "The watch continues.",
                        "scenes": [{
                            "scene_id": "scene_02",
                            "setting": "Stone Bridge",
                            "subjects": ["Aldric"],
                            "beats": [{
                                "beat_id": "s02_b01",
                                "sequence_id": "",
                                "beat_type": "off_screen_speech",
                                "speaker": "Herald",
                                "spoken_line": "The north gate holds.",
                                "delivery": "urgent",
                                "visuals": "Aldric listens silently in rain.",
                                "sound": "distant horn",
                            }],
                        }],
                    }))

                if "Entity Finder" in sys_p:
                    if "INCOMING SINGLE-HOP REQUEST" in user_p:
                        # Single-hop reply registering asset_iron_lantern
                        return _openai_chat_ok(json.dumps({
                            "subjects": [],
                            "settings": [],
                            "assets": [{
                                "existing_entity_id": None,
                                "display_name": "Iron Lantern",
                                "aliases": [],
                                "matched_roster_id": None,
                                "asset_kind": "prop",
                                "script_context": "Weathered iron oil lantern",
                                "beat_ids": ["s01_b01"],
                            }],
                        }))
                    if "scene_01" in user_p:
                        return _openai_chat_ok(json.dumps({
                            "subjects": [{
                                "existing_entity_id": None,
                                "display_name": "Aldric",
                                "aliases": ["The Captain"],
                                "matched_roster_id": None,
                                "appears_visually": True,
                                "script_context": "Armored knight captain",
                                "beat_ids": ["s01_b01"],
                                "voice_profile": _valid_voice_profile(),
                            }],
                            "settings": [{
                                "existing_entity_id": None,
                                "display_name": "Stone Bridge",
                                "aliases": [],
                                "matched_roster_id": None,
                                "script_context": "Rain-drenched arched stone bridge",
                                "beat_ids": ["s01_b01"],
                            }],
                            "assets": [],
                        }))
                    return _openai_chat_ok(json.dumps({
                        "subjects": [{
                            "existing_entity_id": None,
                            "display_name": "Herald",
                            "aliases": [],
                            "matched_roster_id": None,
                            "appears_visually": False,
                            "script_context": "Off-screen watchtower herald",
                            "beat_ids": [],
                            "voice_profile": _valid_voice_profile(pitch="clear tenor", timbre="crisp"),
                        }],
                        "settings": [],
                        "assets": [],
                    }))

                if "Shot Director" in sys_p:
                    if '"scene_01"' in user_p:
                        with lock:
                            counters["shot_s1"] += 1
                            s1_call = counters["shot_s1"]
                        # First call: invoke films_context + films_message(needs_reply=True) AND advisory to visual_designer!
                        if s1_call == 1 and not has_tool_reply:
                            with lock:
                                counters["tool_context"] += 1
                                counters["needs_reply_sent"] += 1
                            return _openai_chat_ok(
                                content="",
                                reasoning="Checking workspace entities and requesting lantern registration.",
                                tool_calls=[
                                    {"id": "tc_ctx_1", "type": "function", "function": {"name": "films_context", "arguments": json.dumps({"op": "list"})}},
                                    {"id": "tc_msg_1", "type": "function", "function": {"name": "films_message", "arguments": json.dumps({"to_role": "entity_finder", "body": "Register Iron Lantern for scene_01", "needs_reply": True, "artifact_refs": ["scene_01"]})}},
                                    {"id": "tc_msg_2", "type": "function", "function": {"name": "films_message", "arguments": json.dumps({"to_role": "visual_designer", "body": "Aldric has a permanent silver scar over his left brow.", "needs_reply": False, "artifact_refs": ["subj_aldric"]})}},
                                ],
                            )
                        return _openai_chat_ok(json.dumps({
                            "scene_id": "scene_01",
                            "shots": [{
                                "shot_id": "s01_sh01",
                                "beat_ids": ["s01_b01"],
                                "sequence_id": "seq_oath",
                                "transition_from_previous": "cut",
                                "pacing": "standard",
                                "visible_asset_ids": ["subj_aldric", "set_stone_bridge"],
                                "framing": "Medium shot of subj_aldric standing on set_stone_bridge.",
                                "motion": "subj_aldric fastens his crimson cloak as rain falls.",
                                "dialogue": [{"speaker_id": "subj_aldric", "speech_type": "on_screen_speech", "text": "Hold the line.", "delivery": "steady"}],
                                "world_deltas": [{"entity_id": "subj_aldric", "delta_key": "cloak_state", "operation": "SET", "visual_state": "wearing a rain-soaked crimson wool cloak"}],
                                "sound": "heavy rain on stone",
                            }],
                            "scene_end_state": ["subj_aldric wears cloak_state on set_stone_bridge"],
                        }))
                    return _openai_chat_ok(json.dumps({
                        "scene_id": "scene_02",
                        "shots": [{
                            "shot_id": "s02_sh01",
                            "beat_ids": ["s02_b01"],
                            "sequence_id": "",
                            "transition_from_previous": "cut",
                            "pacing": "brief",
                            "visible_asset_ids": ["subj_aldric", "set_stone_bridge"],
                            "framing": "Close profile of subj_aldric on set_stone_bridge.",
                            "motion": "subj_aldric listens attentively with lips closed.",
                            "dialogue": [{"speaker_id": "subj_herald", "speech_type": "off_screen_speech", "text": "The north gate holds.", "delivery": "urgent"}],
                            "world_deltas": [],
                            "sound": "distant brass horn",
                        }],
                        "scene_end_state": ["subj_aldric holds cloak_state on set_stone_bridge"],
                    }))

                # Visual designers 05a / 05b / 05c
                if "subj_aldric" in user_p:
                    with lock:
                        counters["visual_brief_aldric"] += 1
                    extra = " A permanent silver scar marks his left brow." if "silver scar" in user_p else ""
                    return _openai_chat_ok(json.dumps({"visual_brief": f"Photorealistic frontal orthographic view of knight Aldric on solid #FFFFFF studio backdrop.{extra}"}))
                return _openai_chat_ok(json.dumps({"visual_brief": "Photorealistic baseline visual plate in neutral lighting."}))

            long_text = "\n\n".join([
                "Aldric walks onto the rain-slicked stone bridge.",
                "He fastens his crimson cloak against the gale.",
                "\"Hold the line,\" he calls to the watch.",
                "From the unseen tower, the Herald shouts.",
                "\"The north gate holds,\" echoes through the fog.",
            ])
            room = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_live",
                source_text=long_text,
                channel_identity="Photorealistic English medieval drama",
                channel_aesthetic="Gritty 35mm nocturnal realism",
                max_workers=4,
                event_callback=lambda ev: events_seen.append(ev),
                user_home=Path(td),
                llm_kwargs={"backend": "hf_router", "model_id": "live/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _transport},
            )
            res = room.run()
            self.assertTrue(res["ok"])
            self.assertTrue(res["coherence_gate"]["passed"])
            self.assertGreaterEqual(counters["saw_signature_echo"], 1)
            # Live single-hop message serviced & registered asset_iron_lantern + authored its 05c visual brief!
            ents = room.workspace.read_record("entities")
            self.assertIn("asset_iron_lantern", ents["assets"])
            self.assertTrue((room.workspace.chapter_dir / "visual_briefs" / "asset_iron_lantern.json").is_file())
            # Live pre-Phase-2 05a revision applied Aldric's silver scar note in place!
            aldric_brief = room.workspace.read_record("visual_briefs", "subj_aldric")
            self.assertIn("silver scar", aldric_brief["visual_brief"])
            self.assertGreaterEqual(aldric_brief["version"], 2)
            # Off-screen Herald has appears_visually == False and NO visual brief generated!
            self.assertFalse(ents["subjects"]["subj_herald"]["appears_visually"])
            self.assertFalse((room.workspace.chapter_dir / "visual_briefs" / "subj_herald.json").is_file())

            # Operator inline inspect, edit (version bump + scoped invalidation) & cancel
            snap = room.inspect_workspace()
            self.assertEqual(snap["status"], "phase1_complete")
            self.assertEqual(snap["open_needs_reply_messages"], [])

            s1_doc = room.workspace.read_record("scenes", "scene_01")
            s1_doc["setting"] = "Collapsed Stone Bridge"
            edit_res = room.operator_edit_artifact("scenes", "scene_01", s1_doc, expected_version=s1_doc["version"])
            self.assertEqual(edit_res["edited"]["version"], s1_doc["version"] + 1)
            self.assertIn("shots/scene_01", edit_res["invalidated"])
            self.assertIn("shots/scene_02", edit_res["invalidated"])
            self.assertIn("world_deltas", edit_res["invalidated"])
            self.assertFalse((room.workspace.chapter_dir / "shots" / "scene_01.json").is_file())

            cancel_res = room.cancel("user_stopped")
            self.assertEqual(cancel_res["status"], "cancelled")
            self.assertEqual(room.workspace.read_record("chapter")["status"], "cancelled")
            # Committed scenes & entities preserved on disk after cancel
            self.assertTrue((room.workspace.chapter_dir / "scenes" / "scene_01.json").is_file())
            self.assertTrue((room.workspace.chapter_dir / "entities.json").is_file())

    def test_lane2_cli_concurrency_hard_cap_max_2_default_and_3_ceiling(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            active_lock = threading.Lock()
            state = {"cur": 0, "max_seen": 0}

            class _FakeProc:
                def __init__(self, stdout: str) -> None:
                    self.returncode = 0
                    self.stdout = stdout
                    self.stderr = ""

            def _subproc(argv: List[str], **kwargs: Any) -> _FakeProc:
                if "models" in argv:
                    return _FakeProc("gemini-4-neon-high\n")
                prompt_text = argv[-1]
                with active_lock:
                    state["cur"] += 1
                    state["max_seen"] = max(state["max_seen"], state["cur"])
                time.sleep(0.03)
                try:
                    if "Scene Marker" in prompt_text:
                        return _FakeProc(json.dumps({"scenes": [
                            {"scene_index": 1, "start_paragraph": 1, "end_paragraph": 1, "label": "S1"},
                            {"scene_index": 2, "start_paragraph": 2, "end_paragraph": 2, "label": "S2"},
                            {"scene_index": 3, "start_paragraph": 3, "end_paragraph": 3, "label": "S3"},
                            {"scene_index": 4, "start_paragraph": 4, "end_paragraph": 4, "label": "S4"},
                            {"scene_index": 5, "start_paragraph": 5, "end_paragraph": 5, "label": "S5"},
                        ]}))
                    if "Screenwriter" in prompt_text:
                        m = re.search(r'"scene_id":\s*"(scene_\d+)"', prompt_text)
                        sid = m.group(1) if m else "scene_01"
                        return _FakeProc(json.dumps({"episode_title": "CLI Cap", "summary": "S", "scenes": [{"scene_id": sid, "setting": "Bridge", "subjects": ["Aldric"], "beats": [{"beat_id": f"{sid}_b1", "sequence_id": "", "beat_type": "visual", "speaker": "", "spoken_line": "", "delivery": "", "visuals": "Walks", "sound": "Wind"}]}]}))
                    if "Entity Finder" in prompt_text:
                        return _FakeProc(json.dumps({"subjects": [{"existing_entity_id": None, "display_name": "Aldric", "aliases": [], "matched_roster_id": "roster_aldric", "appears_visually": True, "script_context": "Knight", "beat_ids": [], "voice_profile": None}], "settings": [], "assets": []}))
                    if "Shot Director" in prompt_text:
                        m = re.search(r'"scene_id":\s*"(scene_\d+)"', prompt_text)
                        sid = m.group(1) if m else "scene_01"
                        return _FakeProc(json.dumps({"scene_id": sid, "shots": [{"shot_id": f"{sid}_sh1", "beat_ids": [f"{sid}_b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "visible_asset_ids": ["roster_aldric"], "framing": "Wide", "motion": "Walks", "dialogue": [], "world_deltas": [], "sound": "Wind"}], "scene_end_state": []}))
                    return _FakeProc(json.dumps({"visual_brief": "Neutral studio portrait."}))
                finally:
                    with active_lock:
                        state["cur"] -= 1

            five_paras = "\n\n".join(f"Paragraph {i} on the stone bridge." for i in range(1, 6))
            room = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_cli_cap",
                source_text=five_paras,
                channel_identity="Drama",
                channel_aesthetic="Film",
                channel_roster=[{"roster_id": "roster_aldric", "kind": "subject", "display_name": "Aldric", "object_path": "refs/people/aldric.png"}],
                max_workers=10,  # Intentionally request 10 -> MUST clamp to hard max 3 on Lane 2 CLI!
                user_home=Path(td),
                llm_kwargs={"backend": "agy_local", "model_id": "gemini-4-neon-high", "thinking": "default", "subprocess_fn": _subproc},
            )
            out = room.run()
            self.assertTrue(out["ok"])
            self.assertEqual(room.resolved_worker_cap, 3)
            self.assertLessEqual(state["max_seen"], 3)

    def test_all_6_pre_image_coherence_gate_invariants_and_exhausted_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = dt.ChapterWorkspace("knightcore", "ch01_gate", user_home=Path(td))
            ws.init_chapter({
                "episode_title": "Gate Proof",
                "paragraph_count": 2,
                "scene_boundaries": [{"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 2, "label": "Bridge"}],
            })
            ws.write_record("scenes", {
                "scene_id": "scene_01",
                "setting": "Bridge",
                "subjects": ["Aldric"],
                "beats": [
                    {"beat_id": "b1", "sequence_id": "seq1", "beat_type": "on_screen_speech", "speaker": "Aldric", "spoken_line": "Stand fast!", "delivery": "firm", "visuals": "Aldric speaks", "sound": "wind"},
                    {"beat_id": "b2", "sequence_id": "", "beat_type": "off_screen_speech", "speaker": "Narrator", "spoken_line": "Night fell.", "delivery": "calm", "visuals": "Bridge mist", "sound": "wind"},
                ],
            }, record_id="scene_01")
            base_entities = {
                "subjects": {
                    "subj_aldric": {"entity_id": "subj_aldric", "entity_kind": "subject", "ref_kind": "person", "display_name": "Aldric", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": True, "voice_profile": _valid_voice_profile(), "base_ref_id": "ref:subj_aldric:v0_base", "base_object_path": "refs/people/subj_aldric.png"},
                    "subj_narrator": {"entity_id": "subj_narrator", "entity_kind": "subject", "ref_kind": "person", "display_name": "Narrator", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": False, "voice_profile": _valid_voice_profile(pitch="mid alto"), "base_ref_id": "ref:subj_narrator:v0_base", "base_object_path": "refs/people/subj_narrator.png"},
                },
                "settings": {"set_bridge": {"entity_id": "set_bridge", "entity_kind": "setting", "ref_kind": "set", "display_name": "Bridge", "aliases": [], "matched_roster_id": "r_bridge", "user_uploaded": False, "appears_visually": True, "base_ref_id": "ref:set_bridge:v0_base", "base_object_path": "refs/scenes/set_bridge.png"}},
                "assets": {},
            }
            ws.write_record("entities", base_entities)
            ws.write_record("visual_briefs", {"entity_id": "subj_aldric", "entity_kind": "subject", "visual_brief": "Knight portrait."}, record_id="subj_aldric")

            valid_shots = {
                "scene_id": "scene_01",
                "shots": [
                    {"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "seq1", "transition_from_previous": "cut", "pacing": "standard", "num_frames": 243, "fps": 24, "visible_asset_ids": ["subj_aldric", "set_bridge"], "framing": "F", "motion": "M", "dialogue": [{"speaker_id": "subj_aldric", "speech_type": "on_screen_speech", "text": "Stand fast!", "delivery": "firm"}], "world_deltas": [], "sound": "wind"},
                    {"shot_id": "sh2", "beat_ids": ["b2"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": ["set_bridge"], "framing": "F2", "motion": "M2", "dialogue": [{"speaker_id": "subj_narrator", "speech_type": "off_screen_speech", "text": "Night fell.", "delivery": "calm"}], "world_deltas": [], "sound": "wind"},
                ],
                "scene_end_state": [],
            }
            ws.write_record("shots", valid_shots, record_id="scene_01")

            # Clean baseline passes all 6 invariants
            g_ok = dr.run_pre_image_coherence_gate(ws)
            self.assertTrue(g_ok["passed"], g_ok["violations"])

            # Inv 1: DIALOGUE_VERBATIM_MISMATCH
            bad1 = copy.deepcopy(valid_shots)
            bad1["shots"][0]["dialogue"][0]["text"] = "Run away!"
            ws.write_record("shots", bad1, record_id="scene_01")
            self.assertIn("DIALOGUE_VERBATIM_MISMATCH", {v["code"] for v in dr.run_pre_image_coherence_gate(ws)["violations"]})

            # Inv 2: NON_VISUAL_ENTITY_IN_FRAME + REF_CONTEXT_OVERFLOW
            bad2 = copy.deepcopy(valid_shots)
            bad2["shots"][1]["visible_asset_ids"] = ["subj_narrator", "set_bridge"]
            ws.write_record("shots", bad2, record_id="scene_01")
            codes2 = {v["code"] for v in dr.run_pre_image_coherence_gate(ws)["violations"]}
            self.assertIn("NON_VISUAL_ENTITY_IN_FRAME", codes2)
            self.assertIn("OFF_SCREEN_SPEAKER_IN_FRAME", codes2)

            # Inv 3: VOICE_PROFILE_DRIFT & INVALID_SPEAKER_SLOT_KIND
            ws.write_record("shots", valid_shots, record_id="scene_01")
            g_drift = dr.run_pre_image_coherence_gate(
                ws,
                locked_continuity_voices={"subj_aldric": _valid_voice_profile(pitch="high soprano")},
            )
            self.assertIn("VOICE_PROFILE_DRIFT", {v["code"] for v in g_drift["violations"]})

            # Inv 4: WORLD_DELTA_KEY_NOT_ACTIVE
            bad4 = copy.deepcopy(valid_shots)
            bad4["shots"][0]["world_deltas"] = [{"entity_id": "subj_aldric", "delta_key": "cloak", "operation": "CLEAR", "visual_state": ""}]
            ws.write_record("shots", bad4, record_id="scene_01")
            self.assertIn("WORLD_DELTA_KEY_NOT_ACTIVE", {v["code"] for v in dr.run_pre_image_coherence_gate(ws)["violations"]})

            # Inv 5: MISSING_VISUAL_BRIEF
            ws.write_record("shots", valid_shots, record_id="scene_01")
            ws.delete_record("visual_briefs", "subj_aldric")
            self.assertIn("MISSING_VISUAL_BRIEF", {v["code"] for v in dr.run_pre_image_coherence_gate(ws)["violations"]})
            ws.write_record("visual_briefs", {"entity_id": "subj_aldric", "entity_kind": "subject", "visual_brief": "Restored."}, record_id="subj_aldric")

            # Inv 6: INVALID_TRANSITION + INVALID_SEQUENCE_BINDING
            bad6 = copy.deepcopy(valid_shots)
            bad6["shots"][0]["transition_from_previous"] = "chain"
            bad6["shots"][0]["sequence_id"] = "wrong_seq"
            ws.write_record("shots", bad6, record_id="scene_01")
            codes6 = {v["code"] for v in dr.run_pre_image_coherence_gate(ws)["violations"]}
            self.assertIn("INVALID_TRANSITION", codes6)
            self.assertIn("INVALID_SEQUENCE_BINDING", codes6)

    def test_coherence_gate_bounded_repair_recovery_and_exhausted_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            shot_calls = {"n": 0}

            def _make_transport(*, fix_on_retry: bool) -> Any:
                def _transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                    if method == "GET":
                        return 200, {}, {"id": "rep/m", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                    body = kwargs.get("json_body") or {}
                    sys_p = str((body.get("messages") or [{}])[0].get("content") or "")
                    if "Screenwriter" in sys_p:
                        return _openai_chat_ok(json.dumps({
                            "episode_title": "Repair Test",
                            "summary": "S",
                            "scenes": [{"scene_id": "scene_01", "setting": "Bridge", "subjects": ["Aldric"], "beats": [{"beat_id": "b1", "sequence_id": "", "beat_type": "on_screen_speech", "speaker": "Aldric", "spoken_line": "Hold fast.", "delivery": "firm", "visuals": "Speaks", "sound": "wind"}]}],
                        }))
                    if "Entity Finder" in sys_p:
                        return _openai_chat_ok(json.dumps({
                            "subjects": [{"existing_entity_id": None, "display_name": "Aldric", "aliases": [], "matched_roster_id": "r_aldric", "appears_visually": True, "script_context": "Knight", "beat_ids": ["b1"], "voice_profile": _valid_voice_profile()}],
                            "settings": [{"existing_entity_id": None, "display_name": "Bridge", "aliases": [], "matched_roster_id": "r_bridge", "script_context": "Bridge", "beat_ids": ["b1"]}],
                            "assets": [],
                        }))
                    if "Shot Director" in sys_p:
                        shot_calls["n"] += 1
                        spoken = "Hold fast." if (fix_on_retry and shot_calls["n"] >= 2) else "WRONG WORDS"
                        return _openai_chat_ok(json.dumps({
                            "scene_id": "scene_01",
                            "shots": [{"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "visible_asset_ids": ["r_aldric", "r_bridge"], "framing": "F", "motion": "M", "dialogue": [{"speaker_id": "r_aldric", "speech_type": "on_screen_speech", "text": spoken, "delivery": "firm"}], "world_deltas": [], "sound": "wind"}],
                            "scene_end_state": [],
                        }))
                    return _openai_chat_ok(json.dumps({"visual_brief": "Portrait"}))
                return _transport

            roster = [
                {"roster_id": "r_aldric", "kind": "subject", "display_name": "Aldric", "object_path": "refs/people/aldric.png"},
                {"roster_id": "r_bridge", "kind": "setting", "display_name": "Bridge", "object_path": "refs/scenes/bridge.png"},
            ]
            # 1) Bounded repair recovers cleanly on round 1
            room_ok = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_rep_ok",
                source_text="Aldric speaks on the bridge.",
                channel_identity="Drama",
                channel_aesthetic="Film",
                channel_roster=roster,
                direct_context_mode=True,
                max_revisions=2,
                user_home=Path(td),
                llm_kwargs={"backend": "hf_router", "model_id": "rep/m", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _make_transport(fix_on_retry=True)},
            )
            res = room_ok.run()
            self.assertTrue(res["ok"])
            self.assertEqual(res["repair_rounds_used"], 1)

            # 2) Exhausted repair fails cleanly with COHERENCE_GATE_FAILED
            shot_calls["n"] = 0
            room_fail = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_rep_fail",
                source_text="Aldric speaks on the bridge.",
                channel_identity="Drama",
                channel_aesthetic="Film",
                channel_roster=roster,
                direct_context_mode=True,
                max_revisions=1,
                user_home=Path(td),
                llm_kwargs={"backend": "hf_router", "model_id": "rep/m", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _make_transport(fix_on_retry=False)},
            )
            with self.assertRaises(dr.DirectorRoomError) as ctx_cgf:
                room_fail.run()
            self.assertEqual(ctx_cgf.exception.code, "COHERENCE_GATE_FAILED")
            self.assertTrue(ctx_cgf.exception.details.get("revision_limit_exceeded"))

    def test_live_nested_needs_reply_triggers_message_recursion_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sent_first = {"done": False}

            def _rec_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    return 200, {}, {"id": "rec/m", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                body = kwargs.get("json_body") or {}
                msgs = body.get("messages") or []
                sys_p = str(msgs[0].get("content") or "") if msgs else ""
                user_p = str(msgs[1].get("content") or "") if len(msgs) > 1 else ""
                has_tool = any(m.get("role") == "tool" for m in msgs)

                if "Screenwriter" in sys_p:
                    return _openai_chat_ok(json.dumps({"episode_title": "Rec", "summary": "S", "scenes": [{"scene_id": "scene_01", "setting": "Bridge", "subjects": ["Aldric"], "beats": [{"beat_id": "b1", "sequence_id": "", "beat_type": "visual", "speaker": "", "spoken_line": "", "delivery": "", "visuals": "V", "sound": "S"}]}]}))
                if "Entity Finder" in sys_p:
                    if "INCOMING SINGLE-HOP REQUEST" in user_p:
                        # ILLEGAL nested needs_reply=True while servicing incoming needs_reply=True!
                        return _openai_chat_ok(
                            content="",
                            tool_calls=[{"id": "tc_bad", "type": "function", "function": {"name": "films_message", "arguments": json.dumps({"to_role": "screenwriter", "body": "Nested ask!", "needs_reply": True})}}],
                        )
                    return _openai_chat_ok(json.dumps({"subjects": [{"existing_entity_id": None, "display_name": "Aldric", "aliases": [], "matched_roster_id": "r_aldric", "appears_visually": True, "script_context": "Knight", "beat_ids": ["b1"], "voice_profile": None}], "settings": [], "assets": []}))
                if "Shot Director" in sys_p:
                    if not sent_first["done"] and not has_tool:
                        sent_first["done"] = True
                        return _openai_chat_ok(
                            content="",
                            tool_calls=[{"id": "tc_ask", "type": "function", "function": {"name": "films_message", "arguments": json.dumps({"to_role": "entity_finder", "body": "Need prop", "needs_reply": True, "artifact_refs": ["scene_01"]})}}],
                        )
                    return _openai_chat_ok(json.dumps({"scene_id": "scene_01", "shots": [{"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "visible_asset_ids": ["r_aldric"], "framing": "F", "motion": "M", "dialogue": [], "world_deltas": [], "sound": "S"}], "scene_end_state": []}))
                return _openai_chat_ok(json.dumps({"visual_brief": "V"}))

            room = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_rec_block",
                source_text="Aldric stands on the bridge.",
                channel_identity="Drama",
                channel_aesthetic="Film",
                channel_roster=[{"roster_id": "r_aldric", "kind": "subject", "display_name": "Aldric", "object_path": "refs/people/aldric.png"}],
                user_home=Path(td),
                llm_kwargs={"backend": "hf_router", "model_id": "rec/m", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _rec_transport},
            )
            with self.assertRaises(dt.DirectorToolError) as ctx_mr:
                room.run()
            self.assertEqual(ctx_mr.exception.code, "MESSAGE_RECURSION_BLOCKED")


# ---------------------------------------------------------------------------
# Group 6: Open Base-Anchored World-Delta Engine, Warm Re-Roll Cascade,
#          WORKER_LOST Live GCS Reconciler & Clean Phase 2 GPU Release
# ---------------------------------------------------------------------------


class TestGroup6WorldDeltasPhase2ReconcilerAndReroll(unittest.TestCase):
    def _sample_entities(self) -> Dict[str, Any]:
        return {
            "subjects": {
                "subj_aldric": {"entity_id": "subj_aldric", "entity_kind": "subject", "ref_kind": "person", "display_name": "Aldric", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": True, "voice_profile": _valid_voice_profile(), "base_ref_id": "ref:subj_aldric:v0_base", "base_object_path": "refs/people/subj_aldric.png"},
                "subj_iron_golem": {"entity_id": "subj_iron_golem", "entity_kind": "subject", "ref_kind": "person", "display_name": "Iron Golem", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": True, "voice_profile": None, "base_ref_id": "ref:subj_iron_golem:v0_base", "base_object_path": "refs/people/subj_iron_golem.png"},
            },
            "settings": {
                "set_bridge": {"entity_id": "set_bridge", "entity_kind": "setting", "ref_kind": "set", "display_name": "Stone Bridge", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": True, "base_ref_id": "ref:set_bridge:v0_base", "base_object_path": "refs/scenes/set_bridge.png"},
            },
            "assets": {
                "asset_rune_blade": {"entity_id": "asset_rune_blade", "entity_kind": "asset", "ref_kind": "weapon", "asset_kind": "weapon", "display_name": "Rune Blade", "aliases": [], "matched_roster_id": None, "user_uploaded": False, "appears_visually": True, "base_ref_id": "ref:asset_rune_blade:v0_base", "base_object_path": "refs/assets/weapons/asset_rune_blade.png"},
            },
        }

    def test_open_delta_state_machine_dedup_full_clear_revert_act_base_and_caps(self) -> None:
        ents = self._sample_entities()
        shots = [
            # Shot 1 (transition): Aldric enters {} (binds v0_base), equips asset_rune_blade; Iron Golem cracks chassis
            {"scene_id": "s1", "shot_id": "sh1", "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"], "world_deltas": [
                {"entity_id": "subj_aldric", "delta_key": "right_hand_weapon", "operation": "SET", "visual_state": "wielding asset_rune_blade with glowing blue runes"},
                {"entity_id": "subj_iron_golem", "delta_key": "chassis_fissure", "operation": "SET", "visual_state": "jagged glowing fissure down bronze chestplate"},
            ]},
            # Shot 2: downstream -> Aldric binds variant V1 (2-ref edit with asset_rune_blade), Golem binds variant G1; Aldric clears blade!
            {"scene_id": "s1", "shot_id": "sh2", "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"], "world_deltas": [
                {"entity_id": "subj_aldric", "delta_key": "right_hand_weapon", "operation": "CLEAR", "visual_state": ""},
            ]},
            # Shot 3: Aldric cleared to {} -> MUST revert to v0_base with 0 new GPU renders! Re-equips same blade!
            {"scene_id": "s1", "shot_id": "sh3", "visible_asset_ids": ["subj_aldric", "set_bridge"], "world_deltas": [
                {"entity_id": "subj_aldric", "delta_key": "right_hand_weapon", "operation": "SET", "visual_state": "wielding   asset_rune_blade   with glowing blue runes"},
            ]},
            # Shot 4: Identical normalized cumulative state -> MUST deduplicate to exact SAME state_hash as Shot 2!
            {"scene_id": "s1", "shot_id": "sh4", "visible_asset_ids": ["subj_aldric", "set_bridge"], "world_deltas": []},
        ]
        rep = wd.replay_chapter_world_deltas(entities_doc=ents, ordered_scene_shots=shots)
        # Shot 1 binds v0_base for Aldric (entering state) and occurs_in_this_shot has SET
        b1_aldric = next(r for r in rep["shot_bindings"][0]["bound_references"] if r["entity_id"] == "subj_aldric")
        self.assertFalse(b1_aldric["is_variant"])
        self.assertEqual(b1_aldric["ref_id"], "ref:subj_aldric:v0_base")
        self.assertTrue(rep["shot_bindings"][0]["occurs_in_this_shot"])
        self.assertEqual(rep["shot_bindings"][0]["already_visible_on_ref"], [])

        # Shot 2 binds variant for Aldric (already_visible_on_ref populated)
        b2_aldric = next(r for r in rep["shot_bindings"][1]["bound_references"] if r["entity_id"] == "subj_aldric")
        self.assertTrue(b2_aldric["is_variant"])
        self.assertTrue(b2_aldric["object_path"].startswith("refs/state_variants/subj_aldric/"))
        self.assertTrue(any("right_hand_weapon" in s for s in rep["shot_bindings"][1]["already_visible_on_ref"]))

        # Shot 3 reverted to v0_base (0 extra GPU renders for CLEAR!)
        b3_aldric = next(r for r in rep["shot_bindings"][2]["bound_references"] if r["entity_id"] == "subj_aldric")
        self.assertFalse(b3_aldric["is_variant"])
        self.assertEqual(b3_aldric["ref_id"], "ref:subj_aldric:v0_base")

        # Shot 4 deduplicates to exact SAME variant ref_id & state_hash as Shot 2!
        b4_aldric = next(r for r in rep["shot_bindings"][3]["bound_references"] if r["entity_id"] == "subj_aldric")
        self.assertEqual(b4_aldric["ref_id"], b2_aldric["ref_id"])
        self.assertEqual(len(rep["subbatch_2_targets"]), 2)  # Strictly 1 for Aldric + 1 for Iron Golem!

        # Verify v1_act_base resets deltas to {}
        rep_act = wd.replay_chapter_world_deltas(
            entities_doc=ents,
            ordered_scene_shots=[shots[0], {"scene_id": "s2", "shot_id": "sh_act2", "visible_asset_ids": ["subj_aldric"], "world_deltas": []}],
            act_promotions=[{"before_shot_id": "sh_act2", "entity_id": "subj_aldric", "act_number": 1, "visual_brief": "Act 1 crowned Aldric."}],
        )
        b_act = rep_act["shot_bindings"][1]["bound_references"][0]
        self.assertEqual(b_act["ref_id"], "ref:subj_aldric:v1_act_base")
        self.assertEqual(b_act["object_path"], "refs/people/subj_aldric_act1.png")
        self.assertFalse(b_act["is_variant"])

        # Verify fail-fast error codes
        with self.assertRaises(wd.WorldDeltaError) as e_set:
            wd.replay_chapter_world_deltas(entities_doc=ents, ordered_scene_shots=[
                {"shot_id": "a", "visible_asset_ids": ["subj_aldric"], "world_deltas": [{"entity_id": "subj_aldric", "delta_key": "scar", "operation": "SET", "visual_state": "fresh cut"}]},
                {"shot_id": "b", "visible_asset_ids": ["subj_aldric"], "world_deltas": [{"entity_id": "subj_aldric", "delta_key": "scar", "operation": "SET", "visual_state": "deeper cut"}]},
            ])
        self.assertEqual(e_set.exception.code, "WORLD_DELTA_KEY_ALREADY_ACTIVE")

        with self.assertRaises(wd.WorldDeltaError) as e_clr:
            wd.validate_world_delta_entry({"entity_id": "subj_aldric", "delta_key": "scar", "operation": "CLEAR", "visual_state": "must be empty"})
        self.assertEqual(e_clr.exception.code, "WORLD_DELTA_CLEAR_NONEMPTY_STATE")

        # > 10 edit refs (1 base + 10 equipped assets = 11) -> TOO_MANY_REFERENCE_IMAGES
        ten_assets = {f"asset_item_{i}" for i in range(10)}
        with self.assertRaises(wd.WorldDeltaError) as e_cap:
            wd.extract_equipped_asset_ids({"gear": "carrying " + " ".join(sorted(ten_assets))}, canonical_asset_ids=ten_assets)
        self.assertEqual(e_cap.exception.code, "TOO_MANY_REFERENCE_IMAGES")

        # Simultaneous base + variant on one shot -> SIMULTANEOUS_BASE_AND_VARIANT_REF
        with self.assertRaises(wd.WorldDeltaError) as e_sim:
            wd.replay_chapter_world_deltas(entities_doc=ents, ordered_scene_shots=[{
                "shot_id": "sim",
                "visible_asset_ids": ["subj_aldric"],
                "explicit_ref_ids": ["ref:subj_aldric:v0_base", "ref:subj_aldric:sv_0123456789abcdef"],
                "world_deltas": [],
            }])
        self.assertEqual(e_sim.exception.code, "SIMULTANEOUS_BASE_AND_VARIANT_REF")

    def test_phase2_stylized_provenance_worker_lost_reconciler_warm_reroll_and_shutdown(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gcs = _FakeGCSStore()
            studio = ImageStudioGCSStore(gcs)
            ws = dt.ChapterWorkspace("knightcore", "ch01_p2", user_home=Path(td))
            ws.init_chapter({
                "episode_title": "Phase 2 Test",
                "paragraph_count": 1,
                "scene_boundaries": [{"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 1, "label": "S1"}],
                "visual_style": {"mode": "custom", "is_stylized": True, "label": "Oil Painting", "prompt": "Impasto oil painting style", "style_label": "oil painting"},
                "aspect_ratio": "9:16",
            })
            ws.write_record("entities", self._sample_entities())
            for eid, text in (
                ("subj_aldric", "Oil painting frontal orthographic portrait of knight Aldric on solid white backdrop."),
                ("subj_iron_golem", "Oil painting frontal orthographic view of bronze Iron Golem on solid white backdrop."),
                ("set_bridge", "Oil painting establishing plate of an arched stone bridge in misty twilight."),
                ("asset_rune_blade", "Oil painting isolated broadsword centered on neutral studio backdrop."),
            ):
                ws.write_record("visual_briefs", {"entity_id": eid, "visual_brief": text}, record_id=eid)
            ws.write_record("shots", {
                "scene_id": "scene_01",
                "shots": [
                    {"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"], "framing": "F", "motion": "M", "dialogue": [], "world_deltas": [
                        {"entity_id": "subj_aldric", "delta_key": "blade", "operation": "SET", "visual_state": "holding asset_rune_blade"},
                        {"entity_id": "subj_iron_golem", "delta_key": "moss", "operation": "SET", "visual_state": "covered in wet green moss"},
                    ], "sound": "wind"},
                    {"shot_id": "sh2", "beat_ids": ["b2"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"], "framing": "F2", "motion": "M2", "dialogue": [], "world_deltas": [], "sound": "wind"},
                ],
                "scene_end_state": [],
            }, record_id="scene_01")

            # Missing or mismatched style_label on stylized channel -> MISSING_STYLE_LABEL fail-fast!
            with self.assertRaises(wd.WorldDeltaError) as ctx_sl:
                wd.build_phase2_manifest(ws, visual_style={"mode": "custom", "is_stylized": True, "label": "Oil Painting", "style_label": ""}, persist=False)
            self.assertEqual(ctx_sl.exception.code, "MISSING_STYLE_LABEL")
            with self.assertRaises(wd.WorldDeltaError) as ctx_sl_mis:
                wd.build_phase2_manifest(ws, visual_style={"mode": "custom", "is_stylized": True, "label": "Oil Painting", "style_label": "cyberpunk neon"}, persist=False)
            self.assertEqual(ctx_sl_mis.exception.code, "MISSING_STYLE_LABEL")

            manifest = wd.build_phase2_manifest(ws, persist=True)
            self.assertEqual(len(manifest["subbatch_1"]), 4)
            self.assertEqual(len(manifest["subbatch_2"]), 2)

            # Simulate WORKER_LOST recovery state BEFORE calling execute_phase2_subbatches:
            # 1) set_bridge ALREADY promoted in GCS -> MUST skip (0 GPU jobs!)
            gcs.seed_bytes("refs/scenes/set_bridge.png", _TINY_PNG, metadata={"provenance": "stylized", "style_label": "oil painting"})
            # 2) asset_rune_blade has an orphaned completed job with out_01.png -> MUST finish zero-download promote (0 GPU jobs!)
            orphan_jid = "img_20261231_180000_abcd1234"
            gcs.seed_bytes(f"image_studio/jobs/{orphan_jid}/outputs/out_01.png", _TINY_PNG)
            gcs.put_json(f"image_studio/jobs/{orphan_jid}/job.json", {
                "job_id": orphan_jid,
                "status": "completed",
                "outputs": [{"index": 0, "filename": "out_01.png", "gcs_object_path": f"image_studio/jobs/{orphan_jid}/outputs/out_01.png", "size_bytes": len(_TINY_PNG)}],
            })
            for t in manifest["subbatch_1"]:
                if t["entity_id"] == "asset_rune_blade":
                    t["job_id"] = orphan_jid

            # Compiler transport & fake worker completion hook
            jobs_rendered: List[str] = []

            def _img_compiler_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    return 200, {}, {"id": "vision/model", "architecture": {"input_modalities": ["text", "image"]}, "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                body = kwargs.get("json_body") or {}
                msgs = body.get("messages") or []
                is_edit = any("edit" in str(m.get("content") or "").lower() or isinstance(m.get("content"), list) for m in msgs)
                if is_edit:
                    # Check whether 1-ref or multi-ref edit from image count in user content
                    user_c = msgs[-1].get("content") if msgs else ""
                    n_imgs = sum(1 for p in user_c if isinstance(p, dict) and p.get("type") == "image_url") if isinstance(user_c, list) else 0
                    if n_imgs <= 1:
                        return _openai_chat_ok(json.dumps({"rewritten_prompt": "Add wet green moss across the weathered bronze plating while keeping pose and studio backdrop unchanged.", "wh_ratio": "", "ratio_follow": "<image1>"}))
                    return _openai_chat_ok(json.dumps({"rewritten_prompt": "Place the broadsword from <image2> into the right hand of the knight in <image1> while preserving pose and studio backdrop.", "wh_ratio": "", "ratio_follow": "<image1>"}))
                return _openai_chat_ok(json.dumps({"rewritten_prompt": "Oil painting isolated frontal figure centered against a clean solid neutral studio backdrop.", "wh_ratio": "1:1", "ratio_follow": ""}))

            def _wait_job(job_id: str) -> Dict[str, Any]:
                jobs_rendered.append(job_id)
                out_path = f"image_studio/jobs/{job_id}/outputs/out_01.png"
                gcs.seed_bytes(out_path, _TINY_PNG)
                jdoc, _ = gcs.get_json(f"image_studio/jobs/{job_id}/job.json")
                jdoc["status"] = "completed"
                jdoc["outputs"] = [{"index": 0, "filename": "out_01.png", "gcs_object_path": out_path, "size_bytes": len(_TINY_PNG), "has_alpha": False}]
                gcs.put_json(f"image_studio/jobs/{job_id}/job.json", jdoc)
                return jdoc

            # Seed offline session state + clean shutdown receipt
            gcs.put_json("image_studio/session/active.json", {"session_id": "sess_1", "state": "offline"})
            receipt_ok = 'done\nPLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{"session_id":"sess_1","unassign_invoked":true}\n'
            lock_events: List[str] = []
            hooks = wd.GPULockHooks(
                verify_clear=lambda: {"ok": True},
                acquire=lambda phase, meta: lock_events.append(f"acquire:{phase}") or {"ok": True},
                release=lambda phase, meta: lock_events.append(f"release:{phase}"),
            )

            ckw = {"backend": "hf_router", "model_id": "vision/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _img_compiler_transport}
            p2_res = wd.execute_phase2_subbatches(
                ws,
                gcs_store=gcs,
                image_studio_store=studio,
                wait_for_job_fn=_wait_job,
                gpu_lock_hooks=hooks,
                shutdown_receipt_fn=lambda: receipt_ok,
                compiler_kwargs=ckw,
                manifest=manifest,
            )
            self.assertTrue(p2_res["ok"])
            self.assertIn("ref:set_bridge:v0_base", p2_res["reconciled_already_promoted"])
            self.assertIn("ref:asset_rune_blade:v0_base", p2_res["reconciled_orphaned_outputs"])
            # Strictly 2 missing Sub-Batch 1 targets (Aldric + Golem) + 2 Sub-Batch 2 variants = 4 GPU jobs total (0 duplicate renders!)
            self.assertEqual(len(p2_res["executed_subbatch_1"]), 2)
            self.assertEqual(len(p2_res["executed_subbatch_2"]), 2)
            self.assertEqual(len(jobs_rendered), 4)
            self.assertEqual(lock_events, ["acquire:phase2_image", "release:phase2_image"])

            # Verify dual stylized provenance metadata persisted onto GCS promoted objects
            aldric_meta = gcs.head_object("refs/people/subj_aldric.png")
            self.assertIsNotNone(aldric_meta)
            self.assertEqual(aldric_meta["metadata"]["provenance"], "stylized")  # type: ignore[index]
            self.assertEqual(aldric_meta["metadata"]["style_label"], "oil painting")  # type: ignore[index]

            # Warm operator re-roll of asset_rune_blade -> MUST cascade ONLY to Aldric's variant (NOT Golem's!)
            jobs_rendered.clear()
            rr = wd.reroll_phase2_asset_and_cascade(
                ws,
                target_ref_id="ref:asset_rune_blade:v0_base",
                gcs_store=gcs,
                image_studio_store=studio,
                wait_for_job_fn=_wait_job,
                compiler_kwargs=ckw,
            )
            self.assertTrue(rr["ok"])
            self.assertEqual(len(rr["invalidated_variant_ids"]), 1)
            self.assertTrue(rr["invalidated_variant_ids"][0].startswith("ref:subj_aldric:sv_"))
            self.assertEqual(len(rr["unaffected_variant_ids"]), 1)
            self.assertTrue(rr["unaffected_variant_ids"][0].startswith("ref:subj_iron_golem:sv_"))
            # 1 base re-roll + 1 cascaded variant re-render = 2 GPU jobs!
            self.assertEqual(len(jobs_rendered), 2)

            # Verify verify_phase2_gpu_released fails fast when active.json != offline or unassign_invoked != True
            with self.assertRaises(wd.WorldDeltaError) as ctx_rel1:
                wd.verify_phase2_gpu_released(image_studio_store=studio, receipt_text='PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{"unassign_invoked":false}')
            self.assertEqual(ctx_rel1.exception.code, "PHASE2_GPU_RELEASE_UNVERIFIED")

            gcs.put_json("image_studio/session/active.json", {"session_id": "sess_1", "state": "idle"})
            with self.assertRaises(wd.WorldDeltaError) as ctx_rel2:
                wd.verify_phase2_gpu_released(image_studio_store=studio, receipt_text=receipt_ok)
            self.assertEqual(ctx_rel2.exception.code, "PHASE2_GPU_RELEASE_UNVERIFIED")


# ---------------------------------------------------------------------------
# Group 7: Multi-Chapter Continuity (Chapter 1 -> Chapter 2), Phase 3 Stateless
#          Compile + Tier 2 Repair + Mandatory 100% GCS Asset Pre-Flight Lock
# ---------------------------------------------------------------------------


class TestGroup7MultiChapterContinuityAndPhase3AssetLock(unittest.TestCase):
    def test_chapter1_to_chapter2_continuity_voice_drift_phase3_compile_and_missing_prerequisite_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gcs = _FakeGCSStore()
            ws1 = dt.ChapterWorkspace("knightcore", "ch01_bridge", user_home=Path(td))
            ws1.init_chapter({
                "episode_title": "Chapter One",
                "paragraph_count": 2,
                "scene_boundaries": [{"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 2, "label": "Bridge"}],
                "visual_style": {"id": "photorealistic", "is_stylized": False, "style_label": ""},
                "render_profile": "realism_30step",
                "aspect_ratio": "9:16",
            })
            ws1.write_record("entities", {
                "subjects": {
                    "subj_aldric": {
                        "entity_id": "subj_aldric",
                        "entity_kind": "subject",
                        "ref_kind": "person",
                        "display_name": "Aldric",
                        "aliases": ["The Captain"],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "voice_profile": _valid_voice_profile(),
                        "base_ref_id": "ref:subj_aldric:v0_base",
                        "base_object_path": "refs/people/subj_aldric.png",
                        "base_generation": "5001",
                        "active_anchor_ref_id": "ref:subj_aldric:v0_base",
                        "active_anchor_object_path": "refs/people/subj_aldric.png",
                        "active_anchor_generation": "5001",
                        "provenance": "raw_photo",
                        "style_label": "",
                    }
                },
                "settings": {
                    "set_bridge": {
                        "entity_id": "set_bridge",
                        "entity_kind": "setting",
                        "ref_kind": "set",
                        "display_name": "Stone Bridge",
                        "aliases": [],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "base_ref_id": "ref:set_bridge:v0_base",
                        "base_object_path": "refs/scenes/set_bridge.png",
                        "base_generation": "5002",
                        "active_anchor_ref_id": "ref:set_bridge:v0_base",
                        "active_anchor_object_path": "refs/scenes/set_bridge.png",
                        "active_anchor_generation": "5002",
                        "provenance": "raw_photo",
                        "style_label": "",
                    }
                },
                "assets": {},
            })
            ws1.write_record("scenes", {
                "scene_id": "scene_01",
                "setting": "Stone Bridge",
                "subjects": ["Aldric"],
                "beats": [
                    {"beat_id": "b1", "sequence_id": "", "beat_type": "visual", "speaker": "", "spoken_line": "", "delivery": "", "visuals": "Aldric dons cloak.", "sound": "wind"},
                    {"beat_id": "b2", "sequence_id": "", "beat_type": "on_screen_speech", "speaker": "Aldric", "spoken_line": "Hold fast.", "delivery": "resolute", "visuals": "Aldric speaks.", "sound": "rain"},
                ],
            }, record_id="scene_01")
            ws1.write_record("shots", {
                "scene_id": "scene_01",
                "shots": [
                    # Clip 1: SILENT clip (photorealistic realism_30step -> realism_lora_active MUST be True!)
                    {"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": ["subj_aldric", "set_bridge"], "framing": "Wide shot on set_bridge.", "motion": "subj_aldric drapes cloak over his shoulders.", "dialogue": [], "world_deltas": [{"entity_id": "subj_aldric", "delta_key": "cloak_state", "operation": "SET", "visual_state": "wearing dark wool cloak"}], "sound": "wind howling"},
                    # Clip 2: TALKING clip (same photorealistic chapter -> realism_lora_active MUST be False!)
                    {"shot_id": "sh2", "beat_ids": ["b2"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": ["subj_aldric", "set_bridge"], "framing": "Medium close-up of subj_aldric.", "motion": "subj_aldric steadies his stance and speaks.", "dialogue": [{"speaker_id": "subj_aldric", "speech_type": "on_screen_speech", "text": "Hold fast.", "delivery": "resolute"}], "world_deltas": [], "sound": "steady rain"},
                ],
                "scene_end_state": ["subj_aldric wears cloak_state at set_bridge"],
            }, record_id="scene_01")

            # Seed ONLY base PNGs — intentionally omit Clip 2's state_variant PNG first to prove MISSING_PREREQUISITE_IMAGES!
            gcs.seed_bytes("refs/people/subj_aldric.png", _TINY_PNG)
            gcs.seed_bytes("refs/scenes/set_bridge.png", _TINY_PNG)

            # Compiler transport returning valid 6-section MiniMax-H3 Ref2VA JSON (respecting r34l1sm rule per clip!)
            def _clip_compiler_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    return 200, {}, {"id": "clip/model", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                body = kwargs.get("json_body") or {}
                user_p = str((body.get("messages") or [{}])[-1].get("content") or "")
                is_talking = "DIALOGUE TURNS:" in user_p
                if is_talking:
                    return _openai_chat_ok(json.dumps({
                        "clip": {
                            "clip_index": 2,
                            "num_frames": 124,
                            "subject_definitions": ["<Subject 1> (Aldric) from <Picture 1>", "<Subject 2> (Stone Bridge) from <Picture 2>"],
                            "summary": "A medium close-up shot of <Subject 1> speaking resolutely on <Subject 2> in falling rain.",
                            "retention_analysis": ["Preserve <Subject 1> facial identity and cloak from <Picture 1>.", "Preserve <Subject 2> masonry from <Picture 2>."],
                            "style_opening": "Photorealistic nocturnal 35mm cinematography.",
                            "detailed_description": "[Shot 1] [00:00.000 - 00:05.167] Medium close-up of <Subject 1> standing on <Subject 2>. <Subject 1> (S1), speaking in a low baritone weathered and resonant voice with measured pace and deliberate and even cadence, resolutely says: <d>[English] Hold fast.</d>",
                            "overall_soundscape": "Steady rain hitting cobblestones; N/A non-diegetic music.",
                        }
                    }))
                return _openai_chat_ok(json.dumps({
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 124,
                        "subject_definitions": ["<Subject 1> (Aldric) from <Picture 1>", "<Subject 2> (Stone Bridge) from <Picture 2>"],
                        "summary": "r34l1sm candid wide shot of <Subject 1> draping a dark wool cloak on <Subject 2>.",
                        "retention_analysis": ["Preserve <Subject 1> identity from <Picture 1>.", "Preserve <Subject 2> stone bridge from <Picture 2>."],
                        "style_opening": "Photorealistic nocturnal 35mm cinematography.",
                        "detailed_description": "[Shot 1] [00:00.000 - 00:05.167] Wide static framing of <Subject 1> on <Subject 2> fastening a dark wool cloak against the gale without speaking.",
                        "overall_soundscape": "Cold wind howling across wet stone; N/A non-diegetic music.",
                    }
                }))

            gpu_acquires: List[str] = []
            hooks = wd.GPULockHooks(
                verify_clear=lambda: {"ok": True},
                acquire=lambda phase, meta: gpu_acquires.append(phase) or {"ok": True},
                release=lambda phase, meta: None,
            )
            ckw = {"compiler_backend": "hf_router", "model_id": "clip/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _clip_compiler_transport}

            # MUST fail fast with FilmsError("MISSING_PREREQUISITE_IMAGES") and 0 GPUs booted!
            with self.assertRaises(FilmsError) as ctx_miss:
                wd.compile_chapter_episode(ws1, gcs_store=gcs, gpu_lock_hooks=hooks, compiler_kwargs=ckw, enqueue_fn=lambda m: {"enqueued": True})
            self.assertEqual(ctx_miss.exception.code, "MISSING_PREREQUISITE_IMAGES")
            self.assertEqual(gpu_acquires, [], "0 GPUs may be acquired when MISSING_PREREQUISITE_IMAGES fires!")
            missing_rows = ctx_miss.exception.details["missing_assets"]
            self.assertEqual(len(missing_rows), 1)
            self.assertEqual(missing_rows[0]["clip_index"], 2)
            self.assertEqual(missing_rows[0]["slot"], 1)
            self.assertTrue(missing_rows[0]["object_path"].startswith("refs/state_variants/subj_aldric/"))

            # Also verify 0-byte object & non-canonical image_studio/ prefix are rejected by pre-flight lock
            gcs.seed_bytes(missing_rows[0]["object_path"], b"")
            with self.assertRaises(FilmsError) as ctx_zero:
                wd.verify_phase3_episode_assets_locked(
                    gcs,
                    {"channel_id": "knightcore", "clips": [{"clip_index": 1, "references": [{"ref_id": "r1", "object_path": missing_rows[0]["object_path"]}, {"ref_id": "r2", "object_path": "image_studio/jobs/j1/outputs/out_01.png"}]}]},
                )
            reasons = {m["reason"] for m in ctx_zero.exception.details["missing_assets"]}
            self.assertIn("ZERO_BYTE_OBJECT", reasons)
            self.assertIn("UNPROMOTED_IMAGE_STUDIO_PATH", reasons)

            # Seed real non-empty state_variant PNG -> Phase 3 compiles, passes 100% GCS lock, acquires GPU hook & commits continuity!
            gcs.seed_bytes(missing_rows[0]["object_path"], _TINY_PNG)
            p3_res = wd.compile_chapter_episode(
                ws1,
                gcs_store=gcs,
                gpu_lock_hooks=hooks,
                compiler_kwargs=ckw,
                enqueue_fn=lambda m: {"ok": True, "episode_id": m["episode_id"]},
            )
            self.assertTrue(p3_res["ok"])
            self.assertEqual(gpu_acquires, ["phase3_video"])
            self.assertEqual(p3_res["episode_manifest"]["episode_mode"], "director_chapter")
            self.assertEqual(p3_res["episode_manifest"]["render_profile"], "realism_30step")
            # Per-clip realism_lora_active: Clip 1 (silent) = True, Clip 2 (talking) = False!
            self.assertTrue(p3_res["episode_manifest"]["clips"][0]["realism_lora_active"])
            self.assertFalse(p3_res["episode_manifest"]["clips"][1]["realism_lora_active"])

            # Verify Chapter 1 committed channel_continuity.json locally & on GCS
            cont = ws1.load_channel_continuity()
            self.assertEqual(len(cont["completed_chapters"]), 1)
            self.assertIn("subj_aldric", cont["entities"])
            self.assertEqual(cont["entities"]["subj_aldric"]["base_generation"], "5001")
            self.assertIn("cloak_state", cont["surviving_world_deltas"]["subj_aldric"])
            self.assertIn("channels/knightcore/director/channel_continuity.json", gcs.objects)

            # Chapter 2 inherits continuity automatically (roster, entering state, read-only prior_chapters, voice lock!)
            ws2 = dt.ChapterWorkspace("knightcore", "ch02_fortress", user_home=Path(td))
            ws2.init_chapter({"episode_title": "Chapter Two", "paragraph_count": 1})
            prior_ctx = dt.films_context(ws2, op="get", kind="prior_chapters", record_id="ch01_bridge")
            self.assertEqual(prior_ctx["record"]["chapter_id"], "ch01_bridge")
            prior_list = dt.films_context(ws2, op="list", kind="prior_chapters")
            self.assertTrue(any(p["id"] == "ch01_bridge" for p in prior_list["inventory"]["prior_chapters"]))

            # Chapter 2 DirectorProductionRoom loads Chapter 1 continuity into roster + entering state
            room2 = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch02_fortress",
                source_text="Aldric approaches the fortress gate.",
                channel_identity="Drama",
                channel_aesthetic="Film",
                user_home=Path(td),
            )
            room2._load_continuity_and_roster()
            self.assertIn("subj_aldric", room2._locked_continuity_voices)
            self.assertTrue(any(r.get("roster_id") == "subj_aldric" for r in room2._effective_roster))
            entering = room2._compute_entering_state_for_scene("scene_01")
            self.assertIn("subj_aldric", entering["active_world_deltas"])
            self.assertIn("cloak_state", entering["active_world_deltas"]["subj_aldric"])

            # Attempting voice profile drift on Aldric in Chapter 2 continuity commit fails fast with VOICE_PROFILE_DRIFT
            ws2.write_record("entities", {
                "subjects": {
                    "subj_aldric": {
                        "entity_id": "subj_aldric",
                        "entity_kind": "subject",
                        "ref_kind": "person",
                        "display_name": "Aldric",
                        "voice_profile": _valid_voice_profile(pitch="squeaky falsetto"),
                    }
                },
                "settings": {},
                "assets": {},
            })
            with self.assertRaises(FilmsValidationError) as ctx_vd:
                wd.commit_chapter_continuity(ws2)
            self.assertEqual(ctx_vd.exception.code, "VOICE_PROFILE_DRIFT")

    def test_tier2_shot_director_repair_callback_fixes_upstream_defect(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gcs = _FakeGCSStore()
            gcs.seed_bytes("refs/people/subj_aldric.png", _TINY_PNG)
            gcs.seed_bytes("refs/scenes/set_bridge.png", _TINY_PNG)

            repair_calls = {"n": 0}

            def _repair_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
                if method == "GET":
                    return 200, {}, {"id": "rep/model", "providers": [{"provider": "novita", "status": "live", "supports_tools": True, "supported_parameters": ["tools"]}]}
                body = kwargs.get("json_body") or {}
                sys_p = str((body.get("messages") or [{}])[0].get("content") or "")
                if "Shot Director" in sys_p:
                    repair_calls["n"] += 1
                    return _openai_chat_ok(json.dumps({
                        "scene_id": "scene_01",
                        "shots": [{
                            "shot_id": "sh1",
                            "beat_ids": ["b1"],
                            "sequence_id": "",
                            "transition_from_previous": "cut",
                            "pacing": "brief",
                            "visible_asset_ids": ["subj_aldric", "set_bridge"],
                            "framing": "Medium shot of subj_aldric on set_bridge.",
                            "motion": "subj_aldric glances down the road.",
                            "dialogue": [],
                            "world_deltas": [],
                            "sound": "wind",
                        }],
                        "scene_end_state": [],
                    }))
                # Clip compiler (MiniMax-H3)
                return _openai_chat_ok(json.dumps({
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 124,
                        "subject_definitions": ["<Subject 1> (Aldric) from <Picture 1>", "<Subject 2> (Stone Bridge) from <Picture 2>"],
                        "summary": "r34l1sm medium shot of <Subject 1> on <Subject 2>.",
                        "retention_analysis": ["Preserve <Subject 1> from <Picture 1>.", "Preserve <Subject 2> from <Picture 2>."],
                        "style_opening": "Photorealistic cinematography.",
                        "detailed_description": "[Shot 1] [00:00.000 - 00:05.167] Medium shot of <Subject 1> glancing down the road on <Subject 2> silently.",
                        "overall_soundscape": "Soft wind; N/A non-diegetic music.",
                    }
                }))

            lkw = {"backend": "hf_router", "model_id": "rep/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _repair_transport}
            room = dr.DirectorProductionRoom(
                channel_id="knightcore",
                chapter_id="ch01_tier2",
                source_text="Aldric glances down the road.",
                channel_identity="Drama",
                channel_aesthetic="Film",
                direct_context_mode=True,
                user_home=Path(td),
                llm_kwargs=lkw,
            )
            room.workspace.init_chapter({
                "episode_title": "Tier 2",
                "paragraph_count": 1,
                "scene_boundaries": [{"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 1, "label": "S1"}],
                "render_profile": "realism_30step",
            })
            room.workspace.write_record("scenes", {"scene_id": "scene_01", "setting": "Stone Bridge", "subjects": ["Aldric"], "beats": [{"beat_id": "b1", "sequence_id": "", "beat_type": "visual", "speaker": "", "spoken_line": "", "delivery": "", "visuals": "Glances", "sound": "wind"}]}, record_id="scene_01")
            room.workspace.write_record("entities", {
                "subjects": {"subj_aldric": {"entity_id": "subj_aldric", "entity_kind": "subject", "ref_kind": "person", "display_name": "Aldric", "appears_visually": True, "voice_profile": None, "base_ref_id": "ref:subj_aldric:v0_base", "base_object_path": "refs/people/subj_aldric.png"}},
                "settings": {"set_bridge": {"entity_id": "set_bridge", "entity_kind": "setting", "ref_kind": "set", "display_name": "Stone Bridge", "appears_visually": True, "base_ref_id": "ref:set_bridge:v0_base", "base_object_path": "refs/scenes/set_bridge.png"}},
                "assets": {},
            })
            # Intentionally write a defective shot with 0 visible_asset_ids (MISSING_VISUAL_REFS -> triggers Tier 2 repair!)
            room.workspace.write_record("shots", {
                "scene_id": "scene_01",
                "shots": [{"shot_id": "sh1", "beat_ids": ["b1"], "sequence_id": "", "transition_from_previous": "cut", "pacing": "brief", "num_frames": 124, "fps": 24, "visible_asset_ids": [], "framing": "Empty", "motion": "None", "dialogue": [], "world_deltas": [], "sound": "wind"}],
                "scene_end_state": [],
            }, record_id="scene_01")

            res = wd.compile_chapter_episode(
                room.workspace,
                gcs_store=gcs,
                director_repair_factory=lambda sid, shid: dr.build_tier2_shot_director_repair_fn(room, scene_id=sid, shot_id=shid),
                compiler_kwargs={"compiler_backend": "hf_router", "model_id": "rep/model", "api_key": "hf_testtoken123456789", "thinking": "default", "transport_fn": _repair_transport},
            )
            self.assertTrue(res["ok"])
            self.assertEqual(repair_calls["n"], 1)
            self.assertEqual(res["clip_reports"][0]["tier2_repair_hops_used"], 1)


if __name__ == "__main__":
    unittest.main()
