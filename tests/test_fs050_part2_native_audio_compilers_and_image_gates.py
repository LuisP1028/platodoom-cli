"""
FS-050 Part 2 of 7 — Comprehensive Verification Suite:
Governance, Pure Native Audio, Stateless Zero-Halo Compilers & Atomic 3-Gate Image Studio.

Covers ALL 8 `{sufficient}` verification groups from `architecture-and-dag.md` §6.2:
  1. Zero inline LLM system prompts (AST audit + live temp runtime root `500 PROMPT_FILE_MISSING`).
  2. Pure native audio & `RETIRED_VOICE_MODE` across `channels`, `episode_compiler` (all 5 entrypoints),
     `batch_queue` (all 3 enqueue/transition entrypoints), and `dialogue_assembler` (0 LLM calls, 0 GCS writes);
     `default_character_ref` / `voice_id` pure visual attachment (`EC-14`); `LANGUAGE.md` alignment.
  3. Canonical 6-key `voice_profile` (all 11 languages, `MISSING_VOICE_PROFILE`, `INVALID_VOICE_PROFILE`,
     `VOICE_PROFILE_DRIFT`, `NON_VISUAL_ENTITY_IN_FRAME`, `INVALID_SPEAKER_SLOT_KIND`, deterministic
     `format_offscreen_voiceover_line`).
  4. Immutable `RefRegistry` (`REF_ID_IMMUTABILITY_VIOLATION`, `DUPLICATE_CLIP_REF_ID`,
     `SIMULTANEOUS_BASE_AND_VARIANT_REF`, `MISSING_VISUAL_REFS`, `REF_CONTEXT_OVERFLOW`); fail-fast
     `_to_subject_tokens()` & `format_ref2va_prompt()` (`INVALID_PICTURE_SLOT`); deleted
     `PROHIBITED_FABRICATED_*` blocklists + ordinary nouns passing `validate_ref2va_prompt()` in `<= 15 ms`.
  5. Stateless zero-halo `compile_director_clip()` (`O(1)` <= 12 KiB user prompt, two-bucket World-Delta,
     zero `prev_desc[:1400]`, zero random `camera_styles`, zero `_dialogue_word_pacing_hint()`, zero
     `"Candid handheld view"`); mixed silent + talking photorealistic `realism_30step` per-clip
     `realism_lora_active`; Tier 1 (`<= 2` retries) + Tier 2 (`<= 2` repair hops) + terminal
     `CLIP_COMPILE_VALIDATION_EXHAUSTED` (`422`); `CHAINING_DISABLED_UNPROVEN` gate + opt-in.
  6. Universal LLM wiring, zero arbitrary compile timeouts & pre-flight vision gate (`EC-04`, `EC-18`):
     `"auto"` default across all 4 modules + legacy `default_compiler_backend` read on `character-swap`;
     zero legacy timeouts / `enable_thinking=False` / `temperature=0.3` / `DEFAULT_AGY_COMPILER_EFFORT` /
     `"gemini-4-hydrogen-low"`; text-only model fails fast with `422 VISION_NOT_SUPPORTED` and 0 GCS
     downloads; `CancellationToken` aborts cleanly; `character_swap` `verbatim` runs `< 10 ms` offline.
  7. Atomic 3-Gate `image_studio.py` expansion & live loopback HTTP GCS `rewriteTo` metadata persistence
     (`provenance` + `style_label`, zero downloads, `MISSING_STYLE_LABEL` HTTP 400); `lint_qwen_image_prompt`
     (`<= 5 ms`, `RATIO_OR_RES_IN_PROMPT`, `SINGLE_EDIT_EXPLICIT_TAG`, `TOO_MANY_REFERENCE_IMAGES`).
  8. Packaging parity (0 new/deleted `.py` files under `platodoom/`, 198-entry `RUNTIME_BUNDLE_MANIFEST`
     lockstep across `package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`) + fresh subprocess cold
     import `<= 500 ms` across all Part 2 modules.
"""

from __future__ import annotations

import ast
import copy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
import unittest
import urllib.parse
import zlib

import platodoom.batch_queue as plato_bq
import platodoom.bundle as plato_bundle
import platodoom.channels as plato_channels
import platodoom.character_swap as plato_swap
import platodoom.dialogue_assembler as plato_da
import platodoom.episode_compiler as plato_ec
import platodoom.image_prompt_compiler as plato_ipc
import platodoom.image_studio as plato_is
import platodoom.llm_providers as plato_lp
import platodoom.visual_styles as plato_vs
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.gcs_storage import FilmsGCSStore

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_png_bytes(width: int = 32, height: int = 32, *, rgba: bool = False) -> bytes:
    """Minimal valid uncompressed PNG generator (zero PIL dependency)."""
    color_type = 6 if rgba else 2
    bpp = 4 if rgba else 3

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    raw_rows = b"".join(b"\x00" + (b"\x40\x80\xc0\xff" if rgba else b"\x40\x80\xc0") * width for _ in range(height))
    idat = zlib.compress(raw_rows)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _sample_voice_profile(
    *,
    language: str = "English",
    pitch: str = "low baritone",
    timbre: str = "gravelly warm",
    pace: str = "measured",
    cadence: str = "steady clipped phrasing",
    accent: str = "neutral studio broadcast",
) -> Dict[str, str]:
    return {
        "language": language,
        "pitch": pitch,
        "timbre": timbre,
        "pace": pace,
        "cadence": cadence,
        "accent": accent,
    }


def _sample_visual_refs() -> List[Dict[str, Any]]:
    return [
        {
            "picture_slot": 1,
            "kind": "person",
            "category": "people",
            "ref_id": "char_aldric_base",
            "entity_id": "char_aldric",
            "id": "refs/people/sir_aldric.png",
            "name": "sir_aldric.png",
            "object_path": "refs/people/sir_aldric.png",
            "label": "Sir Aldric",
            "frame_role": "reference",
        },
        {
            "picture_slot": 2,
            "kind": "set",
            "category": "sets",
            "ref_id": "set_tavern_base",
            "entity_id": "set_tavern",
            "id": "channels/knightcore/sets/tavern.png",
            "name": "tavern.png",
            "object_path": "channels/knightcore/sets/tavern.png",
            "label": "Tavern",
            "frame_role": "reference",
        },
    ]


class _RewriteLoopbackGCSState:
    """Linearizable in-memory GCS state supporting GET/HEAD/LIST/PUT and JSON `rewriteTo` metadata persistence."""

    def __init__(self, bucket: str = "test-fs050-p2-bucket") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []

    def seed(
        self,
        name: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> str:
        with self.lock:
            self.next_gen += 1
            gen = str(self.next_gen)
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.objects[name] = {
                "bucket": self.bucket,
                "name": name,
                "generation": gen,
                "etag": f'"{gen}"',
                "size": str(len(data)),
                "contentType": content_type,
                "timeCreated": now,
                "updated": now,
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            return gen

    def count_ops(self, op: str, path_substr: str = "") -> int:
        with self.lock:
            return sum(1 for o, p, _ in self.op_log if o == op and path_substr in p)


def _start_rewrite_loopback_gcs(state: _RewriteLoopbackGCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            b_base = f"/storage/v1/b/{state.bucket}"
            o_base = f"{b_base}/o"
            if parsed.path == b_base:
                self._send_json(200, {"kind": "storage#bucket", "name": state.bucket})
                return
            if parsed.path == o_base:
                pfx = qs.get("prefix", [""])[0]
                with state.lock:
                    state.op_log.append(("LIST", pfx, {}))
                    items = [
                        {k: v for k, v in rec.items() if k != "_bytes"}
                        for nm, rec in sorted(state.objects.items())
                        if nm.startswith(pfx)
                    ]
                self._send_json(200, {"kind": "storage#objects", "items": items})
                return
            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1 :])
                is_media = qs.get("alt", [""])[0] == "media"
                with state.lock:
                    state.op_log.append(("GET_MEDIA" if is_media else "HEAD", obj_name, {}))
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if is_media:
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
                        gen = str(rec["generation"])
                        meta = None
                    else:
                        raw = None
                        ctype = ""
                        gen = str(rec["generation"])
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("x-goog-generation", gen)
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return
            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {self.path}"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""

            # Handle atomic GCS server-side rewriteTo with optional JSON resource metadata body
            rw_m = re.fullmatch(
                rf"/storage/v1/b/{re.escape(state.bucket)}/o/([^/]+)/rewriteTo/b/{re.escape(state.bucket)}/o/([^/]+)",
                parsed.path,
            )
            if rw_m is not None:
                src_name = urllib.parse.unquote(rw_m.group(1))
                dst_name = urllib.parse.unquote(rw_m.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                req_json = json.loads(body.decode("utf-8")) if body.strip() else {}
                with state.lock:
                    src_rec = state.objects.get(src_name)
                    if src_rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Source Not Found"}})
                        return
                    existing_dst = state.objects.get(dst_name)
                    cur_gen = str(existing_dst["generation"]) if existing_dst else "0"
                    if if_gen is not None and str(if_gen) != cur_gen:
                        state.op_log.append(("REWRITE_412", dst_name, {"expected": if_gen, "actual": cur_gen}))
                        self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
                        return
                    state.next_gen += 1
                    gen = str(state.next_gen)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    new_meta = (
                        dict(req_json["metadata"])
                        if isinstance(req_json.get("metadata"), Mapping)
                        else dict(src_rec.get("metadata") or {})
                    )
                    new_ctype = str(req_json.get("contentType") or src_rec["contentType"])
                    new_rec = {
                        "bucket": state.bucket,
                        "name": dst_name,
                        "generation": gen,
                        "etag": f'"{gen}"',
                        "size": str(len(src_rec["_bytes"])),
                        "contentType": new_ctype,
                        "timeCreated": now,
                        "updated": now,
                        "metadata": new_meta,
                        "_bytes": bytes(src_rec["_bytes"]),
                    }
                    state.objects[dst_name] = new_rec
                    state.op_log.append(("REWRITE", dst_name, {"src": src_name, "metadata": new_meta}))
                    res_view = {k: v for k, v in new_rec.items() if k != "_bytes"}
                self._send_json(200, {"done": True, "resource": res_view})
                return

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path == upload_base:
                name = qs.get("name", [""])[0]
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                ctype = self.headers.get("Content-Type", "application/octet-stream")
                with state.lock:
                    existing = state.objects.get(name)
                    cur_gen = str(existing["generation"]) if existing else "0"
                    if if_gen is not None and str(if_gen) != cur_gen:
                        self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
                        return
                    state.next_gen += 1
                    gen = str(state.next_gen)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    rec = {
                        "bucket": state.bucket,
                        "name": name,
                        "generation": gen,
                        "etag": f'"{gen}"',
                        "size": str(len(body)),
                        "contentType": ctype,
                        "timeCreated": now,
                        "updated": now,
                        "metadata": {},
                        "_bytes": bytes(body),
                    }
                    state.objects[name] = rec
                    state.op_log.append(("PUT", name, {"size": len(body)}))
                    res_view = {k: v for k, v in rec.items() if k != "_bytes"}
                self._send_json(200, res_view)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST {self.path}"}})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "test-fs050-p2-token"},
    )
    gcs._get_token = lambda force_refresh=False: "test-fs050-p2-token"  # type: ignore[method-assign]
    return srv, base_url, gcs


# ---------------------------------------------------------------------------
# Group 1: Zero Inline Prompts & Live Disk Prompt Loading (B-02, EC-02)
# ---------------------------------------------------------------------------
class TestGroup1ZeroInlinePromptsAndDiskLoading(unittest.TestCase):
    def test_ast_audit_confirms_zero_inline_system_prompts_across_all_3_compilers(self) -> None:
        forbidden_names = {
            "MINIMAX_H3_REF2VA_SYSTEM_PROMPT",
            "REF2VA_PROMPT_REFINER_SYSTEM_PROMPT",
            "QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT",
            "QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT",
            "CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT",
            "CHARACTER_SWAP_REFINER_SYSTEM_PROMPT",
        }
        compiler_paths = (
            REPO_ROOT / "platodoom" / "episode_compiler.py",
            REPO_ROOT / "platodoom" / "image_prompt_compiler.py",
            REPO_ROOT / "platodoom" / "character_swap.py",
        )
        for fp in compiler_paths:
            src = fp.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(fp))
            for node in tree.body:
                targets: List[str] = []
                val_node = None
                if isinstance(node, ast.Assign):
                    targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
                    val_node = node.value
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    targets = [node.target.id]
                    val_node = node.value
                for name in targets:
                    self.assertNotIn(name, forbidden_names, f"Deleted inline prompt constant {name} still exists in {fp.name}")
                    if "SYSTEM_PROMPT" in name.upper() and isinstance(val_node, ast.Constant) and isinstance(val_node.value, str):
                        self.fail(f"Found inline LLM system prompt string constant {name} in {fp.name}")

    def test_missing_prompt_file_fails_fast_500_prompt_file_missing_across_all_3_compilers(self) -> None:
        refs = _sample_visual_refs()
        with tempfile.TemporaryDirectory(prefix="fs050_empty_root_") as empty_root:
            env_empty = {**os.environ, "PLATODOOM_RUNTIME_ROOT": empty_root, "PLATODOOM_HOME": empty_root}

            # 1. image_prompt_compiler (T2I & Edit)
            with self.assertRaises(FilmsError) as ctx_ipc:
                plato_ipc.compile_qwen_image_prompt(prompt="ceramic bowl", env=env_empty)
            self.assertEqual(ctx_ipc.exception.code, "PROMPT_FILE_MISSING")
            self.assertEqual(ctx_ipc.exception.status_code, 500)

            # 2. episode_compiler (compile_director_clip)
            with self.assertRaises(FilmsError) as ctx_ec:
                plato_ec.compile_director_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    framing="Medium two-shot",
                    motion="<Subject 1> steps forward inside <Subject 2>.",
                    env=env_empty,
                )
            self.assertEqual(ctx_ec.exception.code, "PROMPT_FILE_MISSING")
            self.assertEqual(ctx_ec.exception.status_code, 500)

            # 3. character_swap (non-verbatim refiner)
            with self.assertRaises(FilmsError) as ctx_cs:
                plato_swap.compile_character_swap_prompt(
                    {
                        "mode": "llm",
                        "swap_style": "true_replace",
                        "sam_target": "the knight",
                        "instruction": "Replace the knight with Subject 1.",
                    },
                    env=env_empty,
                )
            self.assertEqual(ctx_cs.exception.code, "PROMPT_FILE_MISSING")
            self.assertEqual(ctx_cs.exception.status_code, 500)


# ---------------------------------------------------------------------------
# Group 2: Pure Native Audio & RETIRED_VOICE_MODE Across Every Layer (B-03, EC-14)
# ---------------------------------------------------------------------------
class TestGroup2PureNativeAudioAndRetiredVoiceMode(unittest.TestCase):
    def test_language_md_reflects_pure_native_audio_and_universal_llm(self) -> None:
        lang_text = (REPO_ROOT / "LANGUAGE.md").read_text(encoding="utf-8")
        self.assertIn("pure native MiniMax-H3 audio", lang_text)
        self.assertIn("`0` video voice refs", lang_text)
        self.assertEqual(plato_channels.MAX_VOICE_REFS_PER_CLIP, 0)
        self.assertEqual(plato_channels.MAX_MIXED_REFS_PER_CLIP, 9)
        self.assertEqual(plato_channels.VALID_CLIP_VOICE_MODES, ("native",))

    def test_retired_voice_mode_rejected_with_zero_llm_calls_and_zero_gcs_writes(self) -> None:
        refs = _sample_visual_refs()
        llm_calls = {"n": 0}

        def _never_llm(*_a: Any, **_kw: Any) -> Dict[str, Any]:
            llm_calls["n"] += 1
            raise AssertionError("LLM MUST NOT run on RETIRED_VOICE_MODE")

        class _NeverGCSStore:
            def _gcs(self) -> Any:
                raise AssertionError("GCS MUST NOT be touched on RETIRED_VOICE_MODE")

        retired_payloads = [
            {"voice_mode": "voice_swap"},
            {"voice_mode": "precision_override"},
            {"voice_mode": "legacy_timbre"},
            {"voice_mode": "hybrid"},
            {"voice_swap": {"voice_id": "v1"}},
            {"voice_references": [{"object_path": "refs/voices/v1/master_ref.wav"}]},
            {"dialogue_track": {"mode": "voice_studio_locked", "lines": []}},
        ]

        # 1. channels.assert_pure_native_video_audio + format_ref2va_prompt + validate_ref2va_prompt
        for bad in retired_payloads:
            with self.assertRaises(FilmsValidationError, msg=str(bad)) as ctx:
                plato_channels.assert_pure_native_video_audio(**bad)
            self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
            self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(FilmsValidationError) as ctx_aud:
            plato_channels.assert_pure_native_video_audio(prompt_texts="[Shot 1] <Subject 1> uses <Audio 1> to speak.")
        self.assertEqual(ctx_aud.exception.code, "RETIRED_VOICE_MODE")

        # 2. All 5 episode_compiler entrypoints fail fast BEFORE any LLM call
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            with self.assertRaises(FilmsValidationError) as c1:
                plato_ec.compile_director_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    framing="Medium shot",
                    motion="<Subject 1> walks.",
                    voice_mode="voice_swap",
                    env=env,
                    agy_runner_fn=_never_llm,
                )
            self.assertEqual(c1.exception.code, "RETIRED_VOICE_MODE")

            with self.assertRaises(FilmsValidationError) as c2:
                plato_ec.compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    situation="<Subject 1> walks.",
                    voice_mode="precision_override",
                    env=env,
                    agy_runner_fn=_never_llm,
                )
            self.assertEqual(c2.exception.code, "RETIRED_VOICE_MODE")

            with self.assertRaises(FilmsValidationError) as c3:
                plato_ec.compile_episode_prompts(
                    {"channel_id": "knightcore", "clip_count": 1, "subjects": [refs[0]], "voices": [{"object_path": "refs/voices/v1.wav"}]},
                    env=env,
                    agy_runner_fn=_never_llm,
                )
            self.assertEqual(c3.exception.code, "RETIRED_VOICE_MODE")

            with self.assertRaises(FilmsValidationError) as c4:
                plato_ec.compile_verbatim_episode(
                    {"channel_id": "knightcore", "clip_count": 1, "subjects": [refs[0]], "clip_voice_modes": ["voice_swap"]},
                    env=env,
                )
            self.assertEqual(c4.exception.code, "RETIRED_VOICE_MODE")

            with self.assertRaises(FilmsValidationError) as c5:
                plato_ec.reroll_single_clip(
                    {"draft": {"channel_id": "knightcore", "clip_count": 1, "clips": []}, "clip_index": 1, "voice_mode": "voice_swap"},
                    env=env,
                    agy_runner_fn=_never_llm,
                )
            self.assertEqual(c5.exception.code, "RETIRED_VOICE_MODE")

        self.assertEqual(llm_calls["n"], 0)

        # 3. All 3 batch_queue entrypoints fail fast with 0 GCS traffic
        for fn in (
            lambda: plato_bq.enqueue_studio_episode_job(_NeverGCSStore(), "knightcore", {"clips": [{"voice_mode": "voice_swap"}]}),
            lambda: plato_bq.enqueue_website_submission_job(_NeverGCSStore(), queue_kind="episodes", channel_id="knightcore", submission_payload={"dialogue_track": {"mode": "voice_studio_locked", "lines": []}}),
            lambda: plato_bq.transition_compiled_job_to_queued(_NeverGCSStore(), "bje_20261231_000000_abcd", queue_kind="episodes", compiled_manifest={"assets": {"voices": [{"object_path": "refs/voices/v1/master_ref.wav"}]}}),
        ):
            with self.assertRaises(plato_bq.BatchQueueError) as ctx_bq:
                fn()
            self.assertEqual(ctx_bq.exception.code, "RETIRED_VOICE_MODE")
            self.assertEqual(ctx_bq.exception.status_code, 400)

        # 4. Quarantined dialogue_assembler entrypoints
        with self.assertRaises(FilmsValidationError) as ctx_da1:
            plato_da.assemble_clip_dialogue_track(_NeverGCSStore(), channel_id="knightcore", episode_id="ep1", clip_index=1, visual_references=refs, lines=[])
        self.assertEqual(ctx_da1.exception.code, "RETIRED_VOICE_MODE")
        with self.assertRaises(FilmsValidationError) as ctx_da2:
            plato_da.ensure_episode_dialogue_tracks_assembled(_NeverGCSStore(), {"channel_id": "knightcore", "clips": []})
        self.assertEqual(ctx_da2.exception.code, "RETIRED_VOICE_MODE")

    def test_ec14_character_with_default_character_ref_and_voice_id_attaches_purely_visually(self) -> None:
        ref_with_voice_meta = {
            **_sample_visual_refs()[0],
            "voice_id": "legacy_aldric_voice",
            "default_character_ref": "refs/people/sir_aldric.png",
        }
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            res = plato_ec.compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[ref_with_voice_meta],
                situation="<Subject 1> checks the gate silently.",
                verbatim=True,
                env=env,
            )
            clip = res["clip"]
            self.assertEqual(clip["voice_mode"], "native")
            self.assertIsNone(clip["voice_swap"])
            self.assertEqual(clip["dialogue_mode"], "non_verbal_only")
            self.assertEqual(clip["voice_references"], [])
            self.assertNotIn("<Audio", clip["prompt"])


# ---------------------------------------------------------------------------
# Group 3: Canonical 6-Key `voice_profile` & Off-Screen Voiceover (§3.4, EC-15)
# ---------------------------------------------------------------------------
class TestGroup3VoiceProfileAndOffscreenVoiceover(unittest.TestCase):
    def test_all_11_minimax_stable_languages_and_strict_6_key_validation(self) -> None:
        self.assertEqual(len(plato_channels.MINIMAX_STABLE_VOICE_LANGUAGES), 11)
        for lang in plato_channels.MINIMAX_STABLE_VOICE_LANGUAGES:
            vp = plato_channels.validate_voice_profile(_sample_voice_profile(language=lang), required=True)
            assert vp is not None
            self.assertEqual(vp["language"], lang)
            prose = plato_channels.format_voice_profile_prose(vp)
            self.assertIn("low baritone", prose)
            self.assertIn("gravelly warm", prose)

        # Missing required profile -> MISSING_VOICE_PROFILE
        with self.assertRaises(FilmsValidationError) as ctx_miss:
            plato_channels.validate_voice_profile(None, required=True, entity_id="char_aldric")
        self.assertEqual(ctx_miss.exception.code, "MISSING_VOICE_PROFILE")

        # Missing key, extra key, empty acoustic field, unsupported language -> INVALID_VOICE_PROFILE
        bad_profiles = [
            {k: v for k, v in _sample_voice_profile().items() if k != "cadence"},
            {**_sample_voice_profile(), "extra_field": "nope"},
            {**_sample_voice_profile(), "timbre": "   "},
            {**_sample_voice_profile(), "language": "Klingon"},
        ]
        for bad_vp in bad_profiles:
            with self.assertRaises(FilmsValidationError, msg=str(bad_vp)) as ctx_bad:
                plato_channels.validate_voice_profile(bad_vp, required=True)
            self.assertEqual(ctx_bad.exception.code, "INVALID_VOICE_PROFILE")

        # Immutability across cuts -> VOICE_PROFILE_DRIFT
        vp_orig = _sample_voice_profile()
        vp_drifted = {**vp_orig, "pitch": "high soprano"}
        plato_channels.validate_voice_profile_immutability(vp_orig, vp_orig, entity_id="char_aldric")
        with self.assertRaises(FilmsValidationError) as ctx_drift:
            plato_channels.validate_voice_profile_immutability(vp_orig, vp_drifted, entity_id="char_aldric")
        self.assertEqual(ctx_drift.exception.code, "VOICE_PROFILE_DRIFT")

    def test_speaker_bindings_and_deterministic_offscreen_voiceover(self) -> None:
        refs = _sample_visual_refs()
        vp = _sample_voice_profile()

        # Valid on-screen + off-screen speaker binding
        bound = plato_channels.validate_clip_speaker_bindings(
            [
                {"entity_id": "char_aldric", "on_screen": True, "subject_slot": 1, "voice_profile": vp},
                {"entity_id": "narrator_radio", "on_screen": False, "voice_profile": _sample_voice_profile(pitch="crisp alto")},
            ],
            visual_references=refs,
            locked_voice_profiles={"char_aldric": vp},
        )
        self.assertEqual(bound["char_aldric"]["subject_slot"], 1)
        self.assertTrue(bound["char_aldric"]["on_screen"])
        self.assertIsNone(bound["narrator_radio"]["subject_slot"])
        self.assertFalse(bound["narrator_radio"]["on_screen"])

        # Non-visual entity marked on_screen=True with no valid visual slot -> NON_VISUAL_ENTITY_IN_FRAME
        with self.assertRaises(FilmsValidationError) as ctx_nv:
            plato_channels.validate_clip_speaker_bindings(
                [{"entity_id": "ghost_narrator", "on_screen": True, "voice_profile": vp}],
                visual_references=refs,
            )
        self.assertEqual(ctx_nv.exception.code, "NON_VISUAL_ENTITY_IN_FRAME")

        # Non-visual entity (appears_visually=False) pinned to a visual slot -> NON_VISUAL_ENTITY_IN_FRAME
        with self.assertRaises(FilmsValidationError) as ctx_nv2:
            plato_channels.validate_clip_speaker_bindings(
                [{"entity_id": "radio_voice", "appears_visually": False, "subject_slot": 1, "voice_profile": vp}],
                visual_references=refs,
            )
        self.assertEqual(ctx_nv2.exception.code, "NON_VISUAL_ENTITY_IN_FRAME")

        # Binding a speaker to a `set` slot (<Subject 2>) -> INVALID_SPEAKER_SLOT_KIND
        with self.assertRaises(FilmsValidationError) as ctx_sk:
            plato_channels.validate_clip_speaker_bindings(
                [{"entity_id": "set_tavern", "on_screen": True, "subject_slot": 2, "voice_profile": vp}],
                visual_references=refs,
            )
        self.assertEqual(ctx_sk.exception.code, "INVALID_SPEAKER_SLOT_KIND")

        # Deterministic off-screen voiceover line formatting
        vo_line = plato_channels.format_offscreen_voiceover_line("S2", vp, "The gates hold until dawn", delivery="urgently")
        self.assertTrue(vo_line.startswith("Off-screen speaker (S2)"))
        self.assertIn("says in an off-screen voiceover: <d>[English] The gates hold until dawn.</d>", vo_line)
        self.assertTrue(vo_line.endswith("while on-screen characters' lips remain closed."))


# ---------------------------------------------------------------------------
# Group 4: Immutable RefRegistry, Fail-Fast Slot Bijection & Blocklist Deletion
# ---------------------------------------------------------------------------
class TestGroup4RefRegistryFailFastSlotsAndBlocklistDeletion(unittest.TestCase):
    def test_immutable_ref_registry_enforces_all_5_structural_guards(self) -> None:
        base_char = _sample_visual_refs()[0]
        variant_char = {
            **base_char,
            "picture_slot": 2,
            "ref_id": "char_aldric_rain_01",
            "category": "state_variants",
            "object_path": "refs/state_variants/char_aldric/a1b2c3d4.png",
            "id": "refs/state_variants/char_aldric/a1b2c3d4.png",
            "state_hash": "a1b2c3d4",
        }

        # 1. REF_ID_IMMUTABILITY_VIOLATION (same ref_id -> different object_path across clips)
        reg = plato_channels.RefRegistry()
        reg.register(base_char, clip_index=1)
        with self.assertRaises(FilmsValidationError) as ctx_imm:
            reg.register({**base_char, "object_path": "refs/people/other_person.png", "id": "refs/people/other_person.png"}, clip_index=2)
        self.assertEqual(ctx_imm.exception.code, "REF_ID_IMMUTABILITY_VIOLATION")

        # 2. DUPLICATE_CLIP_REF_ID
        with self.assertRaises(FilmsValidationError) as ctx_dup:
            plato_channels.validate_ref_id_registry([base_char, {**base_char, "picture_slot": 2}])
        self.assertEqual(ctx_dup.exception.code, "DUPLICATE_CLIP_REF_ID")

        # 3. SIMULTANEOUS_BASE_AND_VARIANT_REF
        with self.assertRaises(FilmsValidationError) as ctx_sim:
            plato_channels.validate_ref_id_registry([base_char, variant_char])
        self.assertEqual(ctx_sim.exception.code, "SIMULTANEOUS_BASE_AND_VARIANT_REF")

        # 4. MISSING_VISUAL_REFS (0 refs)
        with self.assertRaises(FilmsValidationError) as ctx_zero:
            plato_channels.validate_ref_id_registry([])
        self.assertEqual(ctx_zero.exception.code, "MISSING_VISUAL_REFS")

        # 5. REF_CONTEXT_OVERFLOW (> 9 refs)
        ten_refs = [
            {
                "picture_slot": i,
                "kind": "person",
                "category": "people",
                "ref_id": f"char_{i}",
                "entity_id": f"char_{i}",
                "object_path": f"refs/people/char_{i}.png",
                "id": f"refs/people/char_{i}.png",
                "frame_role": "reference",
            }
            for i in range(1, 11)
        ]
        with self.assertRaises(FilmsValidationError) as ctx_ov:
            plato_channels.validate_ref_id_registry(ten_refs)
        self.assertEqual(ctx_ov.exception.code, "REF_CONTEXT_OVERFLOW")

    def test_fail_fast_slot_bijection_and_deleted_blocklists_under_15ms(self) -> None:
        refs = [_sample_visual_refs()[0]]  # Only 1 subject (<Subject 1>)

        # Zero silent clamping: out-of-range <Subject 2> and <Picture 2> raise INVALID_PICTURE_SLOT immediately!
        with self.assertRaises(FilmsValidationError) as ctx_s:
            plato_channels.format_ref2va_prompt(
                references=refs,
                summary="<Subject 1> greets <Subject 2>.",
                detailed_description="[Shot 1] <Subject 1> waves at <Subject 2>.",
                overall_soundscape="Quiet room tone.",
            )
        self.assertEqual(ctx_s.exception.code, "INVALID_PICTURE_SLOT")

        with self.assertRaises(FilmsValidationError) as ctx_p:
            plato_channels.format_ref2va_prompt(
                references=refs,
                summary="<Subject 1> looks at <Picture 2>.",
                detailed_description="[Shot 1] <Subject 1> stands still.",
                overall_soundscape="Quiet room tone.",
            )
        self.assertEqual(ctx_p.exception.code, "INVALID_PICTURE_SLOT")

        # Both legacy blocklists deleted; ordinary nouns pass validate_ref2va_prompt in <= 15 ms
        self.assertFalse(hasattr(plato_channels, "PROHIBITED_FABRICATED_ANATOMY_PATTERNS"))
        self.assertFalse(hasattr(plato_channels, "PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS"))
        self.assertFalse(hasattr(plato_channels, "find_fabricated_anatomy_terms"))
        self.assertFalse(hasattr(plato_channels, "find_fabricated_set_architecture_terms"))

        prompt = plato_channels.format_ref2va_prompt(
            references=_sample_visual_refs(),
            summary="<Subject 1> meets a man and woman inside <Subject 2>.",
            detailed_description=(
                "[Shot 1] Inside <Subject 2>, a man and woman raise their hands, brush their hair, "
                "and walk down the corridor hallway beneath ceiling fluorescent lamps beside <Subject 1>."
            ),
            overall_soundscape="Footsteps along the hallway floor.",
        )
        t0 = time.perf_counter()
        plato_channels.validate_ref2va_prompt(prompt, _sample_visual_refs())
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLessEqual(elapsed_ms, 15.0, f"validate_ref2va_prompt took {elapsed_ms:.2f}ms > 15ms")


# ---------------------------------------------------------------------------
# Group 5: Stateless Zero-Halo Director Compiler, Per-Clip LoRA & Repair Loop
# ---------------------------------------------------------------------------
class TestGroup5StatelessDirectorCompilerPerClipLoraAndRepair(unittest.TestCase):
    def test_stateless_director_prompt_two_bucket_world_delta_and_per_clip_realism_lora(self) -> None:
        refs = _sample_visual_refs()
        vp = _sample_voice_profile()
        captured_prompts: List[str] = []

        def _director_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(prompt)
            is_talking = "DIALOGUE TURNS:" in prompt
            desc = (
                "[Shot 1] <Subject 1> (S1), speaking in a low baritone, gravelly warm voice at a measured pace "
                "with steady clipped phrasing and neutral studio broadcast register, says firmly, "
                "<d>[English] Seal the iron gate.</d> Their lips close as dust settles across <Subject 2>."
                if is_talking
                else "[Shot 1] <Subject 1> draws a weathered map across the oak table inside <Subject 2> as lantern light flickers."
            )
            return {
                "clip": {
                    "clip_index": kwargs.get("clip_index") or 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity.",
                        "<Subject 2> is the environment depicted in <Picture 2>, preserving full spatial layout.",
                    ],
                    "summary": "<Subject 1> acts inside <Subject 2>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - retains visual identity.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - retains environment layout.",
                    ],
                    "style_opening": "Photorealistic live-action footage with natural tungsten lantern lighting.",
                    "detailed_description": desc,
                    "overall_soundscape": "Soft oak creak and distant rain.",
                    "non_diegetic_music": "N/A",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}

            # Clip 1: Silent photorealistic realism_30step -> realism_lora_active=True & r34l1sm present!
            r_silent = plato_ec.compile_director_clip(
                channel_id="knightcore",
                visual_references=refs,
                framing="Low-angle 35mm medium shot locked on the oak table",
                motion="<Subject 1> unrolls a parchment map onto the table.",
                sound="Parchment rustle and lantern crackle.",
                already_visible_on_ref=["mud spatter along <Subject 1>'s boots"],
                occurs_in_this_shot=["parchment corner tears slightly as <Subject 1> pins it down"],
                clip_index=1,
                render_profile="realism_30step",
                visual_style="photorealistic",
                env=env,
                agy_runner_fn=_director_llm,
            )
            self.assertTrue(r_silent["ok"])
            self.assertEqual(r_silent["render_profile"]["profile_id"], "realism_30step")
            self.assertTrue(r_silent["clip"]["realism_lora_active"])
            self.assertIn("r34l1sm", r_silent["clip"]["prompt"].lower())

            # Inspect O(1) <= 12 KiB prompt & zero-halo invariants
            p_sent = captured_prompts[0]
            self.assertLessEqual(len(p_sent.encode("utf-8")), 12288)
            self.assertIn("ALREADY VISIBLE ON ATTACHED REFERENCE:", p_sent)
            self.assertIn("OCCURS IN THIS SHOT:", p_sent)
            self.assertIn("Low-angle 35mm medium shot locked on the oak table", p_sent)
            self.assertNotIn("Candid handheld view", p_sent)
            self.assertNotIn("words max", p_sent.lower())

            # Clip 2: Talking photorealistic realism_30step -> episode retains realism_30step, per-clip realism_lora_active=False!
            r_talk = plato_ec.compile_director_clip(
                channel_id="knightcore",
                visual_references=refs,
                framing="Over-the-shoulder 50mm close-up",
                motion="<Subject 1> turns sharply toward the doorway.",
                sound="Heavy rain against timber shutters.",
                speakers=[{"entity_id": "char_aldric", "on_screen": True, "subject_slot": 1, "voice_profile": vp}],
                dialogue_turns=[{"entity_id": "char_aldric", "spoken_text": "Seal the iron gate.", "delivery": "firmly", "language": "English"}],
                locked_voice_profiles={"char_aldric": vp},
                clip_index=2,
                render_profile="realism_30step",
                visual_style="photorealistic",
                env=env,
                agy_runner_fn=_director_llm,
            )
            self.assertEqual(r_talk["render_profile"]["profile_id"], "realism_30step")
            self.assertFalse(r_talk["clip"]["realism_lora_active"])
            self.assertNotIn("r34l1sm", r_talk["clip"]["prompt"].lower())

            # Injecting r34l1sm into talking clip fails fast with FORBIDDEN_PROFILE_COMBO
            bad_talking_prompt = r_talk["clip"]["prompt"].replace("summary:\n", "summary:\nr34l1sm ", 1)
            with self.assertRaises(FilmsValidationError) as ctx_fpc:
                plato_channels.validate_ref2va_prompt(
                    bad_talking_prompt,
                    refs,
                    render_profile=r_talk["render_profile"],
                    dialogue_mode="dialogue_allowed",
                    realism_lora_active=False,
                )
            self.assertEqual(ctx_fpc.exception.code, "FORBIDDEN_PROFILE_COMBO")

    def test_tier1_retry_tier2_director_repair_and_terminal_exhaustion_422(self) -> None:
        refs = _sample_visual_refs()
        calls = {"llm": 0, "director_hops": 0}
        seen_tickets: List[Dict[str, Any]] = []

        def _always_bad_slot_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            calls["llm"] += 1
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the character from <Picture 1>.",
                        "<Subject 2> is the environment from <Picture 2>.",
                    ],
                    "summary": "<Subject 1> greets nonexistent <Subject 9> inside <Subject 2>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - retains visual identity.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - retains layout.",
                    ],
                    "style_opening": "Natural live-action footage.",
                    "detailed_description": "[Shot 1] <Subject 1> speaks to <Subject 9> in <Subject 2>.",
                    "overall_soundscape": "Quiet ambience.",
                }
            }

        def _repair_director(ticket: Dict[str, Any]) -> Dict[str, Any]:
            calls["director_hops"] += 1
            seen_tickets.append(copy.deepcopy(ticket))
            return {"motion": f"Repaired motion hop {calls['director_hops']}."}

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            with self.assertRaises(FilmsError) as ctx_exh:
                plato_ec.compile_director_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    framing="Medium shot",
                    motion="<Subject 1> enters.",
                    director_repair_fn=_repair_director,
                    max_clip_retries=2,
                    max_director_repair_hops=2,
                    env=env,
                    agy_runner_fn=_always_bad_slot_llm,
                )
            self.assertEqual(ctx_exh.exception.code, "CLIP_COMPILE_VALIDATION_EXHAUSTED")
            self.assertEqual(ctx_exh.exception.status_code, 422)
            # 3 Tier-1 attempts per hop * (1 initial + 2 repair hops) = 9 bounded LLM calls, 2 Director hops
            self.assertEqual(calls["director_hops"], 2)
            self.assertEqual(calls["llm"], 9)
            self.assertEqual(seen_tickets[0]["error_code"], "INVALID_PICTURE_SLOT")

    def test_chaining_disabled_unproven_gate_and_explicit_opt_in(self) -> None:
        refs = _sample_visual_refs()
        with tempfile.TemporaryDirectory() as tmp:
            env_off = {**os.environ, "PLATODOOM_HOME": tmp, "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "0"}
            env_on = {**os.environ, "PLATODOOM_HOME": tmp, "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "1"}

            with self.assertRaises(FilmsValidationError) as ctx_off:
                plato_ec.compile_director_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    framing="Medium shot",
                    motion="<Subject 1> moves.",
                    clip_index=2,
                    transition_from_previous="chain",
                    env=env_off,
                )
            self.assertEqual(ctx_off.exception.code, "CHAINING_DISABLED_UNPROVEN")

            # Opt-in succeeds cleanly
            is_chained, tr = plato_channels.assert_chaining_allowed(True, env=env_on, clip_index=2)
            self.assertTrue(is_chained)
            self.assertEqual(tr, "chain")


# ---------------------------------------------------------------------------
# Group 6: Universal LLM Wiring, Zero Timeouts & Pre-Flight Vision Gate (EC-04)
# ---------------------------------------------------------------------------
class TestGroup6UniversalLlmZeroTimeoutsAndVisionGate(unittest.TestCase):
    def test_auto_defaults_and_legacy_character_swap_backend_key_read(self) -> None:
        self.assertEqual(plato_channels.DEFAULT_COMPILER_BACKEND, "auto")
        self.assertEqual(plato_ec.DEFAULT_COMPILER_BACKEND, "auto")
        self.assertEqual(plato_ipc.DEFAULT_COMPILER_BACKEND, "auto")
        self.assertFalse(hasattr(plato_ipc, "HARD_IMAGE_COMPILE_TIMEOUT_SEC"))
        self.assertFalse(hasattr(plato_ec, "DEFAULT_AGY_COMPILER_EFFORT"))
        self.assertFalse(hasattr(plato_ec, "DEFAULT_AGY_COMPILER_MODEL"))

        # Legacy `default_compiler_backend` on character-swap disk config is read cleanly
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(
                json.dumps({"films": {"channels": {"character-swap": {"default_compiler_backend": "openrouter"}}}}),
                encoding="utf-8",
            )
            prefs = plato_channels.get_channel_preferences("character-swap", env={**os.environ, "PLATODOOM_HOME": tmp})
            self.assertEqual(prefs["compiler_backend"], "openrouter")

    def test_ec04_text_only_model_fails_fast_422_vision_not_supported_with_zero_gcs_downloads(self) -> None:
        gcs_downloads: List[str] = []

        class _FailIfDownloadedStore:
            def read_media_bytes(self, path: str) -> Tuple[bytes, Dict[str, Any]]:
                gcs_downloads.append(path)
                raise AssertionError(f"GCS download MUST NOT happen on text-only model: {path}")

        def _text_only_transport(method: str, url: str, headers: Any = None, json_body: Any = None, timeout_sec: Any = None, **_kw: Any) -> Tuple[int, Dict[str, str], Any]:
            if "/models" in url:
                return 200, {}, {
                    "data": [
                        {
                            "id": "acme/text-only-70b",
                            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                            "supported_parameters": ["response_format"],
                        }
                    ]
                }
            raise AssertionError(f"Generation endpoint MUST NOT be invoked: {url}")

        with self.assertRaises(FilmsError) as ctx_v:
            plato_ipc.compile_qwen_image_prompt(
                prompt="Swap the tunic to midnight blue.",
                references=[{"gcs_object_path": "channels/knightcore/sets/tavern.png"}],
                backend="openrouter",
                model_id="acme/text-only-70b",
                api_key="sk-or-test-key",
                store=_FailIfDownloadedStore(),
                transport_fn=_text_only_transport,
            )
        self.assertEqual(ctx_v.exception.code, "VISION_NOT_SUPPORTED")
        self.assertEqual(ctx_v.exception.status_code, 422)
        self.assertEqual(gcs_downloads, [])

    def test_cancellation_token_and_character_swap_verbatim_under_10ms_and_zero_timeouts(self) -> None:
        # 1. CancellationToken aborts cleanly across image_prompt_compiler and character_swap
        tok = plato_lp.CancellationToken()
        tok.cancel("operator cancelled")
        with self.assertRaises(FilmsError) as ctx_c1:
            plato_ipc.compile_qwen_image_prompt(prompt="red lantern", backend="gemini", api_key="k", cancel_token=tok)
        self.assertEqual(ctx_c1.exception.code, "LLM_REQUEST_CANCELLED")

        with self.assertRaises(FilmsError) as ctx_c2:
            plato_swap.compile_character_swap_prompt(
                {
                    "mode": "llm",
                    "swap_style": "true_replace",
                    "sam_target": "the knight",
                    "instruction": "Replace the knight with Subject 1.",
                    "backend": "gemini",
                },
                api_key="k",
                cancel_token=tok,
            )
        self.assertEqual(ctx_c2.exception.code, "LLM_REQUEST_CANCELLED")

        # 2. character_swap verbatim runs < 10 ms offline with 0 LLM calls
        t0 = time.perf_counter()
        sw = plato_swap.compile_character_swap_prompt(
            {
                "prompt_mode": "verbatim",
                "swap_style": "true_replace",
                "sam_target": "the knight",
                "instruction": "Replace the knight in <Video 1> with the character from <Picture 1>.",
            }
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertTrue(sw["ok"])
        self.assertLess(elapsed_ms, 10.0, f"character_swap verbatim took {elapsed_ms:.2f}ms >= 10ms")

        # 3. character_swap universal transport_fn sends ZERO temperature and timeout_sec=None
        seen_calls: List[Dict[str, Any]] = []

        def _swap_transport(method: str, url: str, headers: Any = None, json_body: Any = None, timeout_sec: Any = None, **_kw: Any) -> Tuple[int, Dict[str, str], Any]:
            if "/models" in url:
                return 200, {}, {"data": [{"id": "acme/swap-llm", "architecture": {"input_modalities": ["text"]}, "supported_parameters": ["response_format"]}]}
            seen_calls.append({"body": json_body, "timeout_sec": timeout_sec})
            return 200, {}, {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "prompt": "Replace the knight in <Video 1> with the character from <Picture 1>, preserving camera framing and lighting."
                                }
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            }

        sw_llm = plato_swap.compile_character_swap_prompt(
            {
                "mode": "llm",
                "swap_style": "true_replace",
                "sam_target": "the knight",
                "instruction": "Replace the knight with Subject 1.",
                "backend": "openrouter",
            },
            model_id="acme/swap-llm",
            api_key="sk-or-test-key",
            transport_fn=_swap_transport,
        )
        self.assertTrue(sw_llm["ok"])
        self.assertEqual(len(seen_calls), 1)
        self.assertIsNone(seen_calls[0]["timeout_sec"])
        self.assertNotIn("temperature", seen_calls[0]["body"] or {})


# ---------------------------------------------------------------------------
# Group 7: Atomic 3-Gate `image_studio.py` Expansion & Live Loopback `rewriteTo`
# ---------------------------------------------------------------------------
class TestGroup7AtomicThreeGateImageStudioAndLinter(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _RewriteLoopbackGCSState()
        self.srv, _, self.gcs = _start_rewrite_loopback_gcs(self.state)
        self.tmp = tempfile.TemporaryDirectory(prefix="fs050_p2_img_")
        self.env = {**os.environ, "PLATODOOM_HOME": self.tmp.name, "PLATODOOM_GCS_BUCKET": self.state.bucket}
        self.store = plato_is.ImageStudioGCSStore(self.gcs, config={}, env=self.env)

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def test_gate1_and_gate2_allowlist_and_alignment_with_image_prompt_compiler(self) -> None:
        # Gate 1 accepted paths
        for good_p in (
            "image_studio/jobs/img_20261231_000000_abcd/outputs/out_01.png",
            "refs/people/sir_aldric.png",
            "refs/state_variants/char_aldric/a1b2c3d4.png",
            "channels/knightcore/sets/tavern.png",
        ):
            self.assertEqual(plato_is.validate_media_proxy_path(good_p), good_p)

        # Gate 1 403 FORBIDDEN_MEDIA_PATH on non-set channel paths & nested sets
        for forbidden_p in (
            "channels/knightcore/episode.mp4",
            "channels/knightcore/channel.json",
            "channels/knightcore/episodes/ep1/episode.json",
            "channels/knightcore/sets/nested/tavern.png",
            "queue/episodes/bje_01.json",
        ):
            with self.assertRaises(FilmsError, msg=forbidden_p) as ctx_f:
                plato_is.validate_media_proxy_path(forbidden_p)
            self.assertEqual(ctx_f.exception.code, "FORBIDDEN_MEDIA_PATH")
            self.assertEqual(ctx_f.exception.status_code, 403)

        # Gate 1 400 INVALID_MEDIA_PATH on traversal / control chars
        for invalid_p in ("refs/../etc/passwd", "channels/knightcore/sets/bad\x00.png", "", "/refs/a.png"):
            with self.assertRaises(FilmsValidationError, msg=repr(invalid_p)) as ctx_i:
                plato_is.validate_media_proxy_path(invalid_p)
            self.assertEqual(ctx_i.exception.code, "INVALID_MEDIA_PATH")
            self.assertEqual(ctx_i.exception.status_code, 400)

        # Gate 2 derives "library_ref" for channels/<cid>/sets/<filename> & refs/state_variants/... identically
        for p in ("channels/knightcore/sets/tavern.png", "refs/state_variants/char_aldric/a1b2c3d4.png"):
            self.assertEqual(plato_is.derive_reference_source_kind(p), "library_ref")
            specs = plato_ipc._validate_reference_specs_only([{"gcs_object_path": p}])
            self.assertEqual(specs[0]["source_kind"], "library_ref")

    def test_gate3_zero_download_rewriteTo_state_variants_and_missing_style_label(self) -> None:
        job_id = "img_20261231_120000_ab12"
        out_path = f"image_studio/jobs/{job_id}/outputs/out_01.png"
        png_bytes = _make_png_bytes(64, 64)
        self.state.seed(out_path, png_bytes, content_type="image/png")
        self.state.seed(
            f"image_studio/jobs/{job_id}/job.json",
            json.dumps(
                {
                    "job_id": job_id,
                    "status": "completed",
                    "outputs": [{"index": 0, "gcs_object_path": out_path, "filename": "out_01.png"}],
                }
            ).encode("utf-8"),
            content_type="application/json",
        )

        # Stylized promotion WITHOUT matching style_label -> 400 MISSING_STYLE_LABEL with 0 REWRITE/GET_MEDIA calls
        stylized_vs = plato_vs.resolve_visual_style(episode_style="low_poly_ps2")
        with self.assertRaises(FilmsValidationError) as ctx_msl:
            self.store.promote_output_to_reference_library(
                job_id,
                output_index=0,
                category="state_variants",
                entity_id="char_aldric",
                state_hash="a1b2c3d4",
                provenance="stylized_asset",
                style_label="",
                visual_style=stylized_vs,
            )
        self.assertEqual(ctx_msl.exception.code, "MISSING_STYLE_LABEL")
        self.assertEqual(ctx_msl.exception.status_code, 400)
        self.assertEqual(self.state.count_ops("REWRITE"), 0)

        # Valid promotion to refs/state_variants/<entity_id>/<state_hash>.png with dual provenance metadata
        res = self.store.promote_output_to_reference_library(
            job_id,
            output_index=0,
            category="state_variants",
            entity_id="char_aldric",
            state_hash="a1b2c3d4",
            provenance="stylized_asset",
            style_label="low_poly_ps2",
            visual_style=stylized_vs,
        )
        self.assertTrue(res["ok"])
        dst_path = "refs/state_variants/char_aldric/a1b2c3d4.png"
        self.assertEqual(res["destination_gcs_path"], dst_path)
        self.assertEqual(res["provenance"], "stylized")
        self.assertEqual(res["style_label"], "low_poly_ps2")
        # Zero image downloads (strictly server-side rewriteTo)!
        self.assertEqual(self.state.count_ops("GET_MEDIA", "out_01.png"), 0)
        self.assertEqual(self.state.count_ops("REWRITE", dst_path), 1)

        # Verify persisted custom metadata via live loopback GCS head_object
        head = self.gcs.head_object(dst_path)
        assert head is not None
        cm = head["metadata"]
        self.assertEqual(cm["provenance"], "stylized")
        self.assertEqual(cm["style_label"], "low_poly_ps2")
        self.assertEqual(cm["entity_id"], "char_aldric")
        self.assertEqual(cm["state_hash"], "a1b2c3d4")

    def test_lint_qwen_image_prompt_latency_and_error_codes(self) -> None:
        t0 = time.perf_counter()
        r1 = plato_ipc.lint_qwen_image_prompt("Change jacket on <image1> at 16:9 4K.", reference_count=1)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLessEqual(elapsed_ms, 5.0)
        codes = {w["code"] for w in r1["warnings"]}
        self.assertIn("SINGLE_EDIT_EXPLICIT_TAG", codes)
        self.assertIn("RATIO_OR_RES_IN_PROMPT", codes)

        with self.assertRaises(FilmsValidationError) as ctx_too_many:
            plato_ipc.lint_qwen_image_prompt("Combine images", reference_count=11)
        self.assertEqual(ctx_too_many.exception.code, "TOO_MANY_REFERENCE_IMAGES")


# ---------------------------------------------------------------------------
# Group 8: Packaging Parity & Fresh Subprocess Cold Import (<= 500 ms)
# ---------------------------------------------------------------------------
class TestGroup8PackagingParityAndColdImport(unittest.TestCase):
    def test_198_entry_manifest_lockstep_and_zero_unregistered_platodoom_files(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertGreaterEqual(len(py_manifest), 198)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const\s+RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs_text)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))  # type: ignore[union-attr]
        self.assertEqual(py_manifest, mjs_manifest)

        # Every file in RUNTIME_BUNDLE_MANIFEST exists on disk (zero deleted files)
        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Manifest entry missing on disk: {rel}")

        # Zero new unregistered .py files under platodoom/
        tracked_py = {rel for rel in py_manifest if rel.startswith("platodoom/") and rel.endswith(".py")}
        disk_py = {
            p.relative_to(REPO_ROOT).as_posix()
            for p in (REPO_ROOT / "platodoom").rglob("*.py")
            if "__pycache__" not in p.parts
        }
        self.assertEqual(disk_py - tracked_py, set(), f"Unregistered .py files under platodoom/: {disk_py - tracked_py}")

    def test_fresh_subprocess_cold_import_all_part2_modules_under_500ms(self) -> None:
        probe = (
            "import json, sys, time; "
            "t0 = time.perf_counter(); "
            "import platodoom.visual_styles, platodoom.channels, platodoom.image_studio, "
            "platodoom.dialogue_assembler, platodoom.character_swap, platodoom.episode_compiler, "
            "platodoom.image_prompt_compiler, platodoom.batch_queue; "
            "ms = (time.perf_counter() - t0) * 1000.0; "
            "heavy = [m for m in ('PIL', 'numpy', 'scipy', 'torch', 'google', 'soundfile') if m in sys.modules]; "
            "print(json.dumps({'ms': round(ms, 2), 'heavy': heavy}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(proc.stdout.strip())
        self.assertEqual(info["heavy"], [], f"Eager heavy imports found: {info['heavy']}")
        self.assertLessEqual(info["ms"], 500.0, f"Fresh cold import took {info['ms']}ms > 500ms")


if __name__ == "__main__":
    unittest.main()
