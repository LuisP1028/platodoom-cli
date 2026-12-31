"""
Comprehensive Verification Suite for Functional Specification 035 (`platodoom-cli`):
  - T1: Canonical `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` storage, collision-resistant IDs,
        UTC creation-date anchoring (midnight-rollover safe), 12-field `metadata.json` contract,
        `feeds/catalog.json` atomic projection under selected channel, `list_episodes` hydration,
        and `curate_catalog_video` (`set_visibility`, `set_metadata` sync, reverse-topological `delete`).
  - T2: Full `platodoom films` controls parity on `/api/web/library` + `/api/web/submit/{scene,swap}`
        via personal Gemini API (zero `agy` CLI): Visual Style + `refs/styles/`, per-ref Retention
        Analysis (FS-030), 3-way Render Profile + stylized Realism lock-out (FS-028), Dialogue toggle +
        voice auto-lock (FS-031), Frames (`56..124f`), Swap Hero/Turbo, fail-fast redacted 401/403/503
        (B2 fix), and transient 202 `PENDING_COMPILE` recovery sweep.
  - T3: On-demand single-notebook Server Mac orchestrator (`<= 1` Colab via POSIX `flock`),
        `_build_channel_store` B1 fix, non-blocking `trigger_ondemand_orchestrator` (`<= 2s`),
        5-minute safety check (`NOOP_EMPTY_QUEUES <= 3s`, `0` `get_json`), server-side stale-lease
        reclamation & exhausted poison-job `FAILED` with `0` GPU boots (B4a fix), mixed scene+swap
        handoff + shutdown-window arrival race + stagnation guard, and 3rd macOS `launchd` plist.
  - T4: Inline AST + execution verification of BOTH warm FIFO batch notebooks
        (`MiniMax_H3_Episode_Batch.ipynb` & `MiniMax_H3_Character_Swap_Batch.ipynb`): dual-prefix
        `platodoomsocial/queue/` claiming, removal of `if job_source == "website"` overrides (B3 fix),
        mixed consecutive profile switching (`turbo_8step` -> `realism_30step` -> `base_30step`) with
        `/free` cache hygiene and zero LoRA/prompt bleed, and `platodoomsocial/` packaging + `metadata.json`.
"""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple
import unittest
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.batch_orchestrator import (
    _build_channel_store,
    acquire_orchestrator_lock,
    release_orchestrator_lock,
    run_batch_orchestrator_tick,
    trigger_ondemand_orchestrator,
)
from platodoom.batch_queue import (
    claim_next_fifo_job,
    enqueue_website_submission_job,
    inspect_queues_demand,
    reclaim_or_fail_expired_leases,
    transition_compiled_job_to_queued,
)
from platodoom.channels import ChannelGCSStore
from platodoom.gcs_storage import (
    CANONICAL_GCS_PREFIXES,
    CATALOG_OBJECT_PATH,
    FilmsGCSStore,
    build_social_episode_prefix,
    curate_catalog_video,
    generate_social_episode_id,
    is_technical_or_prompt_title,
    package_rendered_video_for_web,
    validate_gcs_object_path,
    write_social_metadata_json,
)
from platodoom.gemini_compiler import sweep_pending_compile_jobs
from platodoom.person_ortho import FatalGeminiAuthOrBillingError
from platodoom.web_api import WebApiHTTPServer, WebApiService
from server.cloudflare_tunnel import build_launchd_plists
from server.seed_starter_assets import (
    seed_starter_gcs_assets,
    synthesize_starter_video_mp4,
)
from http.server import ThreadingHTTPServer
try:
    from tests.test_web_api import _FullGCSServerState, _make_full_gcs_handler, _http_request
except ModuleNotFoundError:
    import importlib.util as _ilu

    _tw_spec = _ilu.spec_from_file_location("_local_test_web_api", Path(__file__).resolve().parent / "test_web_api.py")
    assert _tw_spec is not None and _tw_spec.loader is not None
    _tw_mod = _ilu.module_from_spec(_tw_spec)
    _tw_spec.loader.exec_module(_tw_mod)
    _FullGCSServerState = _tw_mod._FullGCSServerState
    _make_full_gcs_handler = _tw_mod._make_full_gcs_handler
    _http_request = _tw_mod._http_request


def _synthesize_wav_file(dst: Path, duration_sec: float = 3.0) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={duration_sec:.2f}",
            "-ar",
            "44100",
            "-ac",
            "1",
            str(dst),
        ],
        check=True,
        capture_output=True,
    )


class TestFS035SocialFullParity(unittest.TestCase):
    """End-to-end verification of FS-035 Run 3 storage, compiler, API, orchestrator, and notebooks."""

    def _make_isolated_env(self) -> Tuple[Path, _FullGCSServerState, Any, FilmsGCSStore, ChannelGCSStore, Dict[str, str]]:
        tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs035_"))
        self.addCleanup(lambda: shutil.rmtree(str(tmp_root), ignore_errors=True))
        bucket = "platodoom-fs035-test"
        state = _FullGCSServerState(bucket)
        httpd_ref: List[Any] = [None]
        httpd = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            _make_full_gcs_handler(
                state,
                lambda: f"http://127.0.0.1:{httpd_ref[0].server_address[1]}",
            ),
        )
        httpd_ref[0] = httpd
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        gcs_base = f"http://127.0.0.1:{httpd.server_address[1]}"
        json_base = f"{gcs_base}/storage/v1"
        upload_base = f"{gcs_base}/upload/storage/v1"

        env = {
            **os.environ,
            "PLATODOOM_CONFIG_DIR": str(tmp_root / "home"),
            "PLATODOOM_HOME": str(tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "ya29.fake-fs035-token",
            "PLATODOOM_GCS_API_BASE": json_base,
            "PLATODOOM_GCS_UPLOAD_API_BASE": upload_base,
            "PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR": "1",
        }
        for secret_env in (
            "PLATODOOM_GEMINI_API_KEY",
            "GEMINI_API_KEY",
            "HF_TOKEN",
            "PLATODOOM_HF_TOKEN",
            "HUGGING_FACE_HUB_TOKEN",
            "ANTHROPIC_API_KEY",
            "PLATODOOM_ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "PLATODOOM_OPENAI_API_KEY",
            "OPENROUTER_API_KEY",
            "PLATODOOM_OPENROUTER_API_KEY",
            "XAI_API_KEY",
            "PLATODOOM_XAI_API_KEY",
            "PLATODOOM_WEB_COMPILER_BACKEND",
            "PLATODOOM_WEB_COMPILER_BASE_URL",
            "PLATODOOM_WEB_COMPILER_MODEL",
            "PLATODOOM_WEB_COMPILER_THINKING",
        ):
            env.pop(secret_env, None)

        gcs = FilmsGCSStore(
            bucket=bucket,
            project_id="986841091516",
            api_base=json_base,
            upload_api_base=upload_base,
            env=env,
            http_opener=urllib.request.urlopen,
        )
        ch_store = ChannelGCSStore(gcs_store=gcs, env=env)
        return tmp_root, state, httpd, gcs, ch_store, env

    def test_01_platodoomsocial_storage_date_anchor_midnight_rollover_and_curation(self) -> None:
        """T1: Verifies platodoomsocial/ namespace, unique IDs, midnight-rollover immunity, metadata.json, catalog & curation."""
        self.assertIn("platodoomsocial/", CANONICAL_GCS_PREFIXES)
        self.assertEqual(
            validate_gcs_object_path("platodoomsocial/2026-12-24/ps_20261224_235800_deadbeef/metadata.json"),
            "platodoomsocial/2026-12-24/ps_20261224_235800_deadbeef/metadata.json",
        )

        # Collision resistance across 50 concurrent/rapid IDs
        dt_before_midnight = datetime(2026, 12, 24, 23, 58, 12, tzinfo=timezone.utc)
        ids = set()
        for _ in range(50):
            ep_id, d_str, t_iso = generate_social_episode_id(created_dt=dt_before_midnight)
            self.assertEqual(d_str, "2026-12-24")
            self.assertEqual(t_iso, "2026-12-24T23:58:12Z")
            self.assertTrue(ep_id.startswith("ps_20261224_235812_"))
            self.assertTrue(is_technical_or_prompt_title(ep_id, video_id=ep_id))
            ids.add(ep_id)
        self.assertEqual(len(ids), 50)

        tmp_root, state, _, gcs, ch_store, _ = self._make_isolated_env()
        ep_id, utc_date, utc_iso = generate_social_episode_id(created_dt=dt_before_midnight)
        prefix = build_social_episode_prefix(ep_id, utc_date)
        self.assertEqual(prefix, f"platodoomsocial/2026-12-24/{ep_id}")

        # Step 1: Write initial submission-time metadata.json on 2026-12-24T23:58:12Z
        write_social_metadata_json(
            gcs,
            gcs_output_prefix=prefix,
            updates={
                "episode_id": ep_id,
                "channel_id": "knightcore",
                "video_kind": "scene",
                "creator": "SocialDirector",
                "title": "Midnight Courtyard Duel",
                "description": "Rendered across UTC midnight rollover.",
                "time": utc_iso,
                "date": utc_date,
                "render_profile": "base_30step",
                "source": "platodoomsocial",
                "gcs_prefix": prefix,
                "status": "queued",
            },
        )
        gcs.put_json(f"{prefix}/episode.json", {"episode_id": ep_id, "channel_id": "knightcore", "title": "Midnight Courtyard Duel"})

        # Step 2: Simulate render completion AFTER UTC midnight (2026-12-25) -> must stay in 2026-12-24 folder!
        sample_mp4 = tmp_root / f"master_{ep_id}.mp4"
        synthesize_starter_video_mp4(
            {"filename": sample_mp4.name, "width": 768, "height": 1344, "duration_sec": 2.5, "fps": 24},
            sample_mp4,
        )
        master_obj = f"{prefix}/master_{ep_id}.mp4"
        gcs.put_file_streaming(master_obj, sample_mp4, content_type="video/mp4", conflict_policy="replace")

        pkg = package_rendered_video_for_web(
            gcs,
            local_master_or_active_mp4=sample_mp4,
            channel_id="knightcore",
            channel_title="KNIGHTCORE",
            video_id=ep_id,
            video_kind="scene",
            master_object_path=master_obj,
            watermarked=True,
            source="platodoomsocial",
            creator="SocialDirector",
            title="Midnight Courtyard Duel",
            description="Rendered across UTC midnight rollover.",
            aspect_ratio="9:16",
            created_at=utc_iso,
            gcs_output_prefix=prefix,
            render_profile="base_30step",
        )
        self.assertEqual(pkg["gcs_prefix"], prefix)
        self.assertEqual(pkg["metadata_path"], f"{prefix}/metadata.json")
        self.assertEqual(pkg["web_video_path"], f"{prefix}/web_{ep_id}.mp4")
        self.assertEqual(pkg["poster_path"], f"{prefix}/poster_{ep_id}.jpg")
        self.assertLessEqual(pkg["poster_size_bytes"], 150 * 1024)
        self.assertTrue(pkg["web_faststart"])

        # Verify all 12 mandatory FS-035 metadata.json keys and preserved original UTC date!
        meta_doc, _ = gcs.get_json(f"{prefix}/metadata.json")
        for req_k in (
            "schema_version",
            "episode_id",
            "channel_id",
            "video_kind",
            "creator",
            "title",
            "description",
            "time",
            "date",
            "render_profile",
            "source",
            "gcs_prefix",
        ):
            self.assertIn(req_k, meta_doc)
        self.assertEqual(meta_doc["date"], "2026-12-24")
        self.assertEqual(meta_doc["time"], "2026-12-24T23:58:12Z")
        self.assertEqual(meta_doc["source"], "platodoomsocial")
        self.assertEqual(meta_doc["status"], "completed")
        self.assertEqual(meta_doc["render_profile"], "base_30step")
        self.assertEqual(meta_doc["web_video_path"], f"{prefix}/web_{ep_id}.mp4")

        # Verify atomic feeds/catalog.json projection under user's selected channel
        catalog, _ = gcs.get_json(CATALOG_OBJECT_PATH)
        self.assertEqual(len(catalog["entries"]), 1)
        cat_e = catalog["entries"][0]
        self.assertEqual(cat_e["video_id"], ep_id)
        self.assertEqual(cat_e["channel_id"], "knightcore")
        self.assertEqual(cat_e["source"], "platodoomsocial")
        self.assertEqual(cat_e["gcs_prefix"], prefix)
        self.assertEqual(cat_e["web_video_path"], f"{prefix}/web_{ep_id}.mp4")

        # Verify ChannelGCSStore.list_episodes surfaces platodoomsocial/ entry for curation
        listed_eps = ch_store.list_episodes("knightcore")
        self.assertTrue(any(e["episode_id"] == ep_id and e["is_rendered"] for e in listed_eps))

        # Verify curation: set_visibility -> set_metadata (syncs metadata.json!) -> reverse-topological delete
        vis_res = curate_catalog_video(
            gcs, channel_id="knightcore", video_id=ep_id, video_kind="scene", action="set_visibility", hidden=True
        )
        self.assertTrue(vis_res["hidden"])

        meta_res = curate_catalog_video(
            gcs,
            channel_id="knightcore",
            video_id=ep_id,
            video_kind="scene",
            action="set_metadata",
            creator="EditedCreator",
            title="Edited Social Title",
            description="Updated description",
        )
        self.assertEqual(meta_res["creator"], "EditedCreator")
        synced_social_meta, _ = gcs.get_json(f"{prefix}/metadata.json")
        self.assertEqual(synced_social_meta["creator"], "EditedCreator")
        self.assertEqual(synced_social_meta["title"], "Edited Social Title")
        self.assertEqual(synced_social_meta["date"], "2026-12-24")  # Anchor preserved

        del_res = curate_catalog_video(
            gcs, channel_id="knightcore", video_id=ep_id, video_kind="scene", action="delete"
        )
        self.assertTrue(del_res["ok"])
        cat_after, _ = gcs.get_json(CATALOG_OBJECT_PATH)
        self.assertEqual(len(cat_after["entries"]), 0)
        remaining_under_prefix = [k for k in state.objects if k.startswith(f"{prefix}/")]
        self.assertEqual(remaining_under_prefix, [])

    def test_02_full_films_controls_validation_gemini_compilation_and_fail_fast_redaction(self) -> None:
        """T2: Verifies library styles/presets, FS-028/030/031/035 validation & compilation, Swap profiles, and B2 fail-fast redaction."""
        tmp_root, state, _, gcs, ch_store, env = self._make_isolated_env()
        seed_starter_gcs_assets(gcs, ensure_public_read=True)

        # Seed a style ref under refs/styles/ and a 3s voice ref under refs/voices/
        style_png = tmp_root / "ps2_style.png"
        from PIL import Image

        Image.new("RGB", (512, 512), color=(40, 20, 90)).save(style_png, format="PNG")
        gcs.put_file_streaming("refs/styles/ps2_style.png", style_png, content_type="image/png", conflict_policy="replace")

        voice_wav = tmp_root / "hero_voice.wav"
        _synthesize_wav_file(voice_wav, duration_sec=3.0)
        gcs.put_file_streaming(
            "refs/voices/hero_voice.wav",
            voice_wav,
            content_type="audio/wav",
            conflict_policy="replace",
            custom_metadata={"duration_sec": "3.0", "category": "voices"},
        )

        captured_prompts: List[Dict[str, Any]] = []
        triggered: List[str] = []

        def _fake_gemini_compiler(**kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(dict(kwargs))
            sys_p = str(kwargs.get("system_prompt") or "")
            usr_p = str(kwargs.get("user_prompt") or "")
            if "video editing" in sys_p.lower() or "lead_line" in sys_p.lower() or "<Video 1>" in usr_p:
                return {
                    "lead_line": "Replace the targeted performer in <Video 1> with the character in <Picture 1>.",
                    "subject_1_def": "<Subject 1> is the replacement character from <Picture 1>.",
                    "subject_2_def": "<Subject 2> is the surrounding stage in <Video 1>.",
                    "video_1_def": "<Video 1> is the source clip.",
                    "summary": "Replace performer with <Subject 1>.",
                    "detailed_description": "Preserve motion and lighting while swapping in <Subject 1>.",
                    "overall_soundscape": "Ambient audio from <Video 1>.",
                    "non_diegetic_music": "None.",
                }
            has_dialogue = (
                "NATIVE MINIMAX-H3 SPEECH ENABLED" in usr_p.upper()
                or "DIALOGUE ALLOWED" in usr_p.upper()
                or "DIALOGUE_ALLOWED" in usr_p.upper()
            )
            has_style = "<Picture 2>" in usr_p
            if has_dialogue:
                return {
                    "subject_definitions": [
                        "<Subject 1> is the knight from <Picture 1>.",
                        *(["<Subject 2> is the visual style from <Picture 2>."] if has_style else []),
                    ],
                    "summary": "<Subject 1> speaks a sharp battle vow.",
                    "detailed_description": (
                        '[0-3s] Medium shot of <Subject 1> (S1), who speaks in a gritty low voice: '
                        '<d>[English] Stand firm at the courtyard gate.</d>'
                    ),
                    "overall_soundscape": "Echoing stone acoustics and gentle wind.",
                    "non_diegetic_music": "None.",
                }
            return {
                "subject_definitions": [
                    "<Subject 1> is the knight from <Picture 1>.",
                    *(["<Subject 2> is the visual style from <Picture 2>."] if has_style else []),
                ],
                "summary": "<Subject 1> strides through the stylized courtyard.",
                "detailed_description": "[0-4s] Crisp low-poly tracking shot as <Subject 1> raises a glowing banner.",
                "overall_soundscape": "Metallic boots clanking on stone slabs.",
                "non_diegetic_music": "None.",
            }

        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "allowed_origins": ["https://*.github.io"]},
            env=env,
            genai_client_fn=_fake_gemini_compiler,
            orchestrator_trigger_fn=lambda *, queue_kind=None: (triggered.append(str(queue_kind)) or {"ok": True, "triggered": True, "queue_kind": queue_kind}),
        )
        httpd = WebApiHTTPServer(("127.0.0.1", 0), svc, allowed_origins=["https://*.github.io"], quiet=True)
        srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        srv_thread.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        api_base = f"http://127.0.0.1:{httpd.server_address[1]}"

        # 1. GET /api/web/library exposes styles, visual_style_presets, render_profiles, frame_options, retention_modes
        l_code, _, l_raw = _http_request(f"{api_base}/api/web/library?channel_id=knightcore")
        self.assertEqual(l_code, 200)
        lib = json.loads(l_raw.decode("utf-8"))
        self.assertEqual(len(lib["styles"]), 1)
        self.assertEqual(lib["styles"][0]["locked_retention_mode"], "attribute_transfer")
        self.assertGreaterEqual(len(lib["visual_style_presets"]), 3)
        self.assertEqual(lib["frame_options"], [124, 243, 362])
        ret_ids = [r["id"] for r in lib["retention_modes"]]
        self.assertEqual(ret_ids, ["auto", "fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"])
        for forbidden_audio_marker in ("fully_copy", "partially_copy", "reference"):
            self.assertNotIn(forbidden_audio_marker, ret_ids)

        person_ref = {
            "name": "starter_knight_paladin.png",
            "object_path": "refs/people/starter_knight_paladin.png",
            "kind": "person",
            "category": "people",
        }
        style_ref = {
            "name": "ps2_style.png",
            "object_path": "refs/styles/ps2_style.png",
            "kind": "style",
            "category": "styles",
        }
        voice_ref = {
            "name": "hero_voice.wav",
            "object_path": "refs/voices/hero_voice.wav",
            "kind": "voice",
            "category": "voices",
            "duration_sec": 3.0,
        }

        def _post_json(path: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
            body = json.dumps(payload).encode("utf-8")
            code, _, raw = _http_request(
                f"{api_base}{path}",
                method="POST",
                headers={"Content-Type": "application/json", "Content-Length": str(len(body))},
                body=body,
            )
            return code, json.loads(raw.decode("utf-8"))

        # 2. Fail-fast HTTP 400 validation gates (0 GCS queue tickets written!)
        before_queue_keys = set(k for k in state.objects if "queue/" in k)

        # 2a. Stylized + realism_30step contradiction -> 400 STYLIZED_REALISM_CONFLICT
        c_con, r_con = _post_json(
            "/api/web/submit/scene",
            {
                "channel_id": "knightcore",
                "visual_refs": [person_ref],
                "visual_style": "low_poly_ps2",
                "render_profile": "realism_30step",
                "scenario": "A knight walks across the courtyard.",
            },
        )
        self.assertEqual(c_con, 400)
        self.assertEqual(r_con["error"], "STYLIZED_REALISM_CONFLICT")

        # 2b. Audio-only retention marker on visual ref -> 400 INVALID_RETENTION_MODE
        for bad_marker in ("fully_copy", "partially_copy", "reference"):
            c_bad, r_bad = _post_json(
                "/api/web/submit/scene",
                {
                    "channel_id": "knightcore",
                    "visual_refs": [{**person_ref, "retention_mode": bad_marker}],
                    "scenario": "Test",
                },
            )
            self.assertEqual(c_bad, 400)
            self.assertEqual(r_bad["error"], "INVALID_RETENTION_MODE")

        # 2c. Legacy voice_refs -> fail-fast 400 RETIRED_VOICE_MODE (FS-050 §3.4)
        c_vbad, r_vbad = _post_json(
            "/api/web/submit/scene",
            {
                "channel_id": "knightcore",
                "visual_refs": [person_ref],
                "voice_refs": [{**voice_ref, "retention_mode": "fully_preserved"}],
                "scenario": "Test",
            },
        )
        self.assertEqual(c_vbad, 400)
        self.assertEqual(r_vbad["error"], "RETIRED_VOICE_MODE")

        # 2d. Incompatible retention override on style ref -> 400 INVALID_RETENTION_MODE
        c_sbad, r_sbad = _post_json(
            "/api/web/submit/scene",
            {
                "channel_id": "knightcore",
                "visual_refs": [person_ref, {**style_ref, "retention_mode": "weak_reference"}],
                "render_profile": "base_30step",
                "scenario": "Test",
            },
        )
        self.assertEqual(c_sbad, 400)
        self.assertEqual(r_sbad["error"], "INVALID_RETENTION_MODE")

        # 2e. Invalid num_frames -> 400 INVALID_NUM_FRAMES
        c_fbad, r_fbad = _post_json(
            "/api/web/submit/scene",
            {
                "channel_id": "knightcore",
                "visual_refs": [person_ref],
                "num_frames": 200,
                "scenario": "Test",
            },
        )
        self.assertEqual(c_fbad, 400)
        self.assertEqual(r_fbad["error"], "INVALID_NUM_FRAMES")

        self.assertEqual(set(k for k in state.objects if "queue/" in k), before_queue_keys)

        # 3. Register verified @PS2Creator session (FS-039 §6.1 verified attribution & user quota)
        reg_body = json.dumps({"username": "PS2Creator", "password": "StrongPassword123!"}).encode("utf-8")
        c_reg, h_reg, raw_reg = _http_request(
            f"{api_base}/api/web/auth/register",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(reg_body)),
                "Origin": "https://luisp1028.github.io",
            },
            body=reg_body,
        )
        self.assertEqual(c_reg, 201, msg=raw_reg)
        ps2_cookie = str(h_reg.get("set-cookie") or "").split(";", 1)[0]
        self.assertTrue(ps2_cookie.startswith("pd_session="))

        def _post_auth_json(path: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
            body = json.dumps(payload).encode("utf-8")
            code, _, raw = _http_request(
                f"{api_base}{path}",
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(body)),
                    "Origin": "https://luisp1028.github.io",
                    "Cookie": ps2_cookie,
                },
                body=body,
            )
            return code, json.loads(raw.decode("utf-8"))

        def _wait_job(jid: str, target_states: Sequence[str], *, target_svc: Optional[WebApiService] = None) -> Dict[str, Any]:
            targets = {s.upper() for s in target_states}
            deadline = time.monotonic() + 10.0
            last: Dict[str, Any] = {}
            while time.monotonic() < deadline:
                if target_svc is not None:
                    last = target_svc.get_job_status(jid)
                else:
                    code_j, _, raw_j = _http_request(f"{api_base}/api/web/jobs/{jid}")
                    self.assertEqual(code_j, 200)
                    last = json.loads(raw_j.decode("utf-8"))
                if str(last.get("state") or "").upper() in targets:
                    return last
                time.sleep(0.05)
            self.fail(f"Job '{jid}' did not reach {sorted(targets)}; last={last}")

        # Stylized 30-Step Base (Non-Realism) + Style Ref + per-ref retention + Pure Native Dialogue ON + 243f (10s) -> HTTP 202 async
        c_ok, r_ok = _post_auth_json(
            "/api/web/submit/scene",
            {
                "channel_id": "knightcore",
                "visual_refs": [{**person_ref, "retention_mode": "fully_preserved"}, style_ref],
                "visual_style": "low_poly_ps2",
                "render_profile": "base_30step",
                "dialogue_mode": "dialogue_allowed",
                "num_frames": 243,
                "scenario": "The knight delivers a battle vow at the gate.",
                "creator": "PS2Creator",
                "title": "PS2 Gate Vow",
                "description": "Full controls test clip",
            },
        )
        self.assertEqual(c_ok, 202, msg=r_ok)
        self.assertEqual(r_ok["state"], "PENDING_COMPILE")
        self.assertTrue(r_ok["gcs_prefix"].startswith("platodoomsocial/"))
        q_ok = _wait_job(r_ok["batch_job_id"], ("QUEUED",))
        self.assertEqual(q_ok["job"]["render_profile_id"], "base_30step")
        self.assertEqual(triggered[-1], "episodes")

        ep_doc, _ = gcs.get_json(f"{r_ok['gcs_prefix']}/episode.json")
        self.assertEqual(ep_doc["render_profile"]["profile_id"], "base_30step")
        self.assertFalse(ep_doc["render_profile"]["use_realism_lora"])
        self.assertEqual(ep_doc["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(ep_doc["assets"]["voices"], [])
        self.assertFalse(ep_doc["clips"][0].get("realism_lora_active"))
        self.assertEqual(ep_doc["video_spec"]["num_frames"], 243)
        self.assertEqual(len(ep_doc["assets"]["styles"]), 1)
        self.assertNotIn("r34l1sm", ep_doc["clips"][0]["prompt"].lower())
        self.assertIn("<d>", ep_doc["clips"][0]["prompt"])
        self.assertIn("(S1)", ep_doc["clips"][0]["prompt"])

        meta_doc, _ = gcs.get_json(r_ok["metadata_path"])
        self.assertEqual(meta_doc["status"], "queued")
        self.assertEqual(meta_doc["render_profile"], "base_30step")
        self.assertEqual(meta_doc["creator"], "PS2Creator")
        self.assertEqual(meta_doc["creator_handle"], "ps2creator")
        self.assertTrue(meta_doc["creator_user_id"])

        # 4. Character Swap with 8-Step Turbo profile routed into platodoomsocial/ -> HTTP 202 async
        vid_ref = {
            "name": "starter_stage_solo_9x16.mp4",
            "object_path": "refs/videos/starter_stage_solo_9x16.mp4",
            "duration_sec": 4.0,
        }
        c_sw, r_sw = _post_auth_json(
            "/api/web/submit/swap",
            {
                "character_image": person_ref,
                "source_video": vid_ref,
                "target_description": "the performer in the center",
                "render_profile": "swap_turbo_8step",
                "creator": "SwapMaker",
                "title": "Turbo Swap Test",
            },
        )
        self.assertEqual(c_sw, 202, msg=r_sw)
        self.assertEqual(r_sw["state"], "PENDING_COMPILE")
        self.assertTrue(r_sw["gcs_prefix"].startswith("platodoomsocial/"))
        q_sw = _wait_job(r_sw["batch_job_id"], ("QUEUED",))
        self.assertEqual(q_sw["job"]["render_profile_id"], "swap_turbo_8step")
        self.assertEqual(triggered[-1], "swap")
        sw_manifest, _ = gcs.get_json(f"{r_sw['gcs_prefix']}/swap_job.json")
        self.assertEqual(sw_manifest["render_profile"]["profile_id"], "swap_turbo_8step")
        self.assertNotIn("r34l1sm", sw_manifest["prompt"].lower())

        # 5. Upfront missing API credentials (503, 0 GCS writes) & async FatalGeminiAuthOrBillingError (FAILED + [REDACTED] + refunded quota!)
        svc_nokey = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket},
            env=env,
            genai_client_fn=None,
        )
        self.addCleanup(svc_nokey.close)
        before_nokey_objs = set(state.objects.keys())
        with self.assertRaises(Exception) as ctx_nokey:
            svc_nokey.submit_custom_scene({"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Test"})
        self.assertEqual(getattr(ctx_nokey.exception, "status_code", None), 503)
        self.assertEqual(getattr(ctx_nokey.exception, "code", None), "GEMINI_API_KEY_MISSING")
        self.assertEqual(set(state.objects.keys()), before_nokey_objs)  # Zero junk GCS writes!

        secret_aiza = "AIzaSyTestSecretLeakCheck1234567890abcd"
        secret_custom = "custom-secret-token-987654321"
        env_with_key = {**env, "PLATODOOM_GEMINI_API_KEY": secret_custom}

        def _fatal_auth_fn(**_kwargs: Any) -> Dict[str, Any]:
            raise FatalGeminiAuthOrBillingError(
                f"Upstream 401 rejected key {secret_aiza} and {secret_custom}",
                status_code=401,
                code="GEMINI_AUTH_INVALID",
            )

        svc_fatal = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket},
            env=env_with_key,
            genai_client_fn=_fatal_auth_fn,
        )
        self.addCleanup(svc_fatal.close)
        res_fatal = svc_fatal.submit_custom_scene(
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Test"},
            ip_key="198.51.100.51",
        )
        self.assertEqual(res_fatal["http_status"], 202)
        self.assertEqual(res_fatal["state"], "PENDING_COMPILE")
        failed_view = _wait_job(res_fatal["batch_job_id"], ("FAILED",), target_svc=svc_fatal)
        err_msg = str((failed_view.get("error") or {}).get("message") or "")
        self.assertNotIn(secret_aiza, err_msg)
        self.assertNotIn(secret_custom, err_msg)
        self.assertIn("[REDACTED]", err_msg)
        # Refunded anonymous quota restores remaining back to 1
        q_after_refund = svc_fatal.auth_store.get_quota_summary(user_id=None, ip_key="198.51.100.51")
        self.assertEqual(q_after_refund["remaining"], 1)

        # 6. Crash-stranded PENDING_COMPILE job in GCS recovered cleanly by single-owner WebApiService.reconcile_pending_compile_jobs
        ep_id_orph, dt_orph, iso_orph = generate_social_episode_id()
        pfx_orph = build_social_episode_prefix(ep_id_orph, dt_orph)
        enq_orph = enqueue_website_submission_job(
            gcs,
            queue_kind="episodes",
            channel_id="knightcore",
            submission_payload={
                "channel_id": "knightcore",
                "visual_references": [person_ref],
                "scenario": "Recover me after restart",
                "render_profile": "turbo_8step",
                "aspect_ratio": "9:16",
                "num_frames": 124,
                "episode_id": ep_id_orph,
                "target_id": ep_id_orph,
                "gcs_output_prefix": pfx_orph,
            },
            queue_namespace="platodoomsocial",
            source="platodoomsocial",
            gcs_output_prefix=pfx_orph,
        )
        svc_rec = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket},
            env=env,
            lock_dir=tmp_root / "locks",
            genai_client_fn=_fake_gemini_compiler,
        )
        self.addCleanup(svc_rec.close)
        rec_res = svc_rec.reconcile_pending_compile_jobs(wait=True, timeout_sec=10.0)
        self.assertTrue(rec_res["ok"])
        self.assertIn(enq_orph["batch_job_id"], rec_res["dispatched_job_ids"])
        recovered_status = svc_rec.get_job_status(enq_orph["batch_job_id"])
        self.assertEqual(recovered_status["state"], "QUEUED")
        self.assertEqual(recovered_status["job"]["render_profile_id"], "turbo_8step")

    def test_03_ondemand_single_notebook_orchestrator_mixed_handoff_stale_reclaim_and_launchd(self) -> None:
        """T3: Verifies B1 fix, trigger_ondemand_orchestrator <=2s + flock, <=3s NOOP, B4a stale reclaim, mixed handoff, and launchd."""
        tmp_root, state, _, gcs, ch_store, env = self._make_isolated_env()
        seed_starter_gcs_assets(gcs, ensure_public_read=True)

        # 1. Verify B1 Fix: _build_channel_store succeeds without TypeError
        built_store = _build_channel_store(config={"storage": {"gcs_bucket": gcs.bucket}}, env=env)
        self.assertEqual(built_store._gcs().bucket, gcs.bucket)

        lock_path = tmp_root / "locks" / "orch.lock"
        log_dir = tmp_root / "logs"
        orch_cfg = {
            "batch": {
                "cron_lock_path": str(lock_path),
                "cron_log_dir": str(log_dir),
                "cron_headless": True,
                "max_transient_retries": 2,
            },
            "colab": {"max_concurrent_sessions": 3},
        }

        # 2. Empty-queue 5-minute safety check -> NOOP_EMPTY_QUEUES in <= 3s, 0 Colab boots, 0 get_json reads
        t0 = time.perf_counter()
        noop_res = run_batch_orchestrator_tick(
            config=orch_cfg,
            env=env,
            store=ch_store,
            max_concurrent_sessions_override=1,
            recheck_after_exit=True,
            compile_sweep_fn=lambda *a, **k: {"ok": True, "compiled_count": 0, "failed_count": 0},
        )
        elapsed_noop = time.perf_counter() - t0
        self.assertEqual(noop_res["status"], "NOOP_EMPTY_QUEUES")
        self.assertEqual(noop_res["colab_sessions_launched"], 0)
        self.assertLessEqual(elapsed_noop, 3.0)

        # 3. Non-blocking trigger_ondemand_orchestrator <= 2s + POSIX flock suppression
        spawned_cmds: List[List[str]] = []

        class _FakeProc:
            pid = 42424

            def poll(self) -> Optional[int]:
                return 0  # finished so second test isn't debounced

        trig_idle = trigger_ondemand_orchestrator(
            queue_kind="episodes",
            config=orch_cfg,
            env=env,
            spawn_fn=lambda cmd, **_kw: (spawned_cmds.append(list(cmd)) or _FakeProc()),
        )
        self.assertTrue(trig_idle["triggered"])
        self.assertLessEqual(trig_idle["elapsed_ms"], 2000.0)
        self.assertIn("--social-safety-check", spawned_cmds[0])

        # Hold POSIX flock -> second submission skips spawning (0 extra notebooks!)
        held_fd = acquire_orchestrator_lock(lock_path)
        self.assertIsNotNone(held_fd)
        try:
            trig_busy = trigger_ondemand_orchestrator(
                queue_kind="episodes",
                config=orch_cfg,
                env=env,
                spawn_fn=lambda cmd, **_kw: (spawned_cmds.append(list(cmd)) or _FakeProc()),
            )
            self.assertFalse(trig_busy["triggered"])
            self.assertEqual(trig_busy["reason"], "already_running")
            self.assertEqual(len(spawned_cmds), 1)
        finally:
            release_orchestrator_lock(held_fd)

        # 4. B4a Fix: Exhausted stale lease fails cleanly on Server Mac with ZERO Colab boots!
        ep_id_ex, d_ex, t_ex = generate_social_episode_id()
        pfx_ex = build_social_episode_prefix(ep_id_ex, d_ex)
        write_social_metadata_json(
            gcs,
            gcs_output_prefix=pfx_ex,
            updates={"episode_id": ep_id_ex, "channel_id": "knightcore", "video_kind": "scene", "date": d_ex, "time": t_ex, "status": "queued"},
        )
        enq_ex = enqueue_website_submission_job(
            gcs,
            queue_kind="episodes",
            channel_id="knightcore",
            submission_payload={"channel_id": "knightcore", "render_profile": "turbo_8step"},
            queue_namespace="platodoomsocial",
            source="platodoomsocial",
            gcs_output_prefix=pfx_ex,
        )
        # Force ticket into expired RENDERING state at attempt 3/3
        ex_path = enq_ex["object_path"]
        ex_doc, _ = gcs.get_json(ex_path)
        ex_doc["state"] = "RENDERING"
        ex_doc["queued_at"] = "2026-12-24T01:00:00.000000Z"
        ex_doc["attempts"] = {"attempt_count": 3, "max_attempts": 3, "history": []}
        ex_doc["lease"] = {
            "worker_id": "crashed-colab",
            "lease_token": "dead-tok",
            "claimed_at": "2026-12-24T01:00:01Z",
            "heartbeat_at": "2026-12-24T01:00:01Z",
            "lease_expires_at": "2026-12-24T01:05:00Z",
            "lease_expires_epoch": time.time() - 600.0,
        }
        from platodoom.batch_queue import build_job_custom_metadata

        gcs.put_json(ex_path, ex_doc, custom_metadata=build_job_custom_metadata(ex_doc))

        res_exhausted = run_batch_orchestrator_tick(
            config=orch_cfg,
            env=env,
            store=ch_store,
            max_concurrent_sessions_override=1,
            recheck_after_exit=True,
            compile_sweep_fn=lambda *a, **k: {"ok": True, "compiled_count": 0, "failed_count": 0},
        )
        self.assertEqual(res_exhausted["status"], "NOOP_EMPTY_QUEUES")
        self.assertEqual(res_exhausted["colab_sessions_launched"], 0)
        ex_after, _ = gcs.get_json(ex_path)
        self.assertEqual(ex_after["state"], "FAILED")
        self.assertEqual(ex_after["error"]["code"], "LEASE_EXPIRED_MAX_RETRIES")

        # 5. Mixed Scene + Swap Sequential Handoff + Shutdown-Window Arrival Race (peak == 1!)
        def _put_ready_social_job(qkind: str, jid_suffix: str, queued_at_iso: str) -> str:
            eid, dt_s, _ = generate_social_episode_id()
            pfx = build_social_episode_prefix(eid, dt_s)
            enq = enqueue_website_submission_job(
                gcs,
                queue_kind=qkind,
                channel_id=("character-swap" if qkind == "swap" else "knightcore"),
                submission_payload={"channel_id": "character-swap" if qkind == "swap" else "knightcore"},
                submission_id=jid_suffix,
                queue_namespace="platodoomsocial",
                source="platodoomsocial",
                gcs_output_prefix=pfx,
            )
            p = enq["object_path"]
            d, _ = gcs.get_json(p)
            d["state"] = "QUEUED"
            d["queued_at"] = queued_at_iso
            d["target_id"] = eid
            d["manifest_object_path"] = f"{pfx}/{'swap_job.json' if qkind == 'swap' else 'episode.json'}"
            gcs.put_json(p, d, custom_metadata=build_job_custom_metadata(d))
            return p

        _put_ready_social_job("episodes", "mix_ep_1", "2026-12-24T10:00:01.000000Z")
        _put_ready_social_job("swap", "mix_sw_1", "2026-12-24T10:00:02.000000Z")

        active_now = 0
        peak_active = 0
        worker_lock = threading.Lock()
        shutdown_race_injected = {"done": False}

        def _draining_mock_worker(run_id: str, cancel_ev: Any, staged: Mapping[str, Any], **_kw: Any) -> Dict[str, Any]:
            nonlocal active_now, peak_active
            with worker_lock:
                active_now += 1
                peak_active = max(peak_active, active_now)
            try:
                qk = str(staged["queue_kind"])
                while True:
                    claimed = claim_next_fifo_job(gcs, qk, worker_id=str(staged["worker_id"]))
                    if claimed is None:
                        break
                    doc_c, path_c = claimed
                    from platodoom.batch_queue import complete_batch_job

                    complete_batch_job(gcs, path_c, lease_token=doc_c["lease"]["lease_token"], outputs={"video_id": doc_c["target_id"]})
                # Inject a shutdown-window arrival right as swap notebook finishes!
                if qk == "swap" and not shutdown_race_injected["done"]:
                    shutdown_race_injected["done"] = True
                    _put_ready_social_job("episodes", "mix_ep_race", "2026-12-24T10:05:00.000000Z")
                return {"ok": True, "queue_kind": qk, "worker_id": staged["worker_id"]}
            finally:
                with worker_lock:
                    active_now -= 1

        handoff_res = run_batch_orchestrator_tick(
            config=orch_cfg,
            env=env,
            store=ch_store,
            batch_worker_fn=_draining_mock_worker,
            compile_sweep_fn=lambda *a, **k: {"ok": True, "compiled_count": 0, "failed_count": 0},
            max_concurrent_sessions_override=1,
            recheck_after_exit=True,
        )
        self.assertTrue(handoff_res["ok"])
        self.assertEqual(peak_active, 1)
        self.assertEqual(handoff_res["launched_queues"], ["episodes", "swap", "episodes"])
        self.assertEqual(handoff_res["colab_sessions_launched"], 3)

        # 6. Stagnation guard: stalled worker that doesn't drain must stop after 1 round (no infinite loop!)
        _put_ready_social_job("episodes", "stag_ep_1", "2026-12-24T11:00:00.000000Z")
        stag_calls: List[str] = []
        stag_res = run_batch_orchestrator_tick(
            config=orch_cfg,
            env=env,
            store=ch_store,
            batch_worker_fn=lambda run_id, cancel_ev, staged, **_kw: (stag_calls.append(staged["queue_kind"]) or {"ok": True}),
            compile_sweep_fn=lambda *a, **k: {"ok": True, "compiled_count": 0, "failed_count": 0},
            max_concurrent_sessions_override=1,
            recheck_after_exit=True,
            max_recheck_rounds=5,
        )
        self.assertEqual(len(stag_calls), 1)
        self.assertEqual(stag_res["colab_sessions_launched"], 1)

        # 7. Verify all 3 launchd plists parse cleanly as valid XML plists
        plists = build_launchd_plists(bucket=gcs.bucket, tunnel_name="platodoom-web-api")
        self.assertEqual(
            set(plists.keys()),
            {"com.platodoom.web-api.plist", "com.platodoom.cloudflared.plist", "com.platodoom.social-safety-check.plist"},
        )
        safety_parsed = plistlib.loads(plists["com.platodoom.social-safety-check.plist"])
        self.assertEqual(safety_parsed["Label"], "com.platodoom.social-safety-check")
        self.assertEqual(safety_parsed["StartInterval"], 300)
        self.assertTrue(safety_parsed["RunAtLoad"])
        self.assertIn("--social-safety-check", safety_parsed["ProgramArguments"])

    def test_04_batch_notebooks_inline_dual_prefix_mixed_profiles_and_social_packaging(self) -> None:
        """T4: Executes extracted Cell 1 + Cell 5 helpers from both batch notebooks against live fake GCS."""
        tmp_root, state, _, gcs, ch_store, env = self._make_isolated_env()

        ep_nb = json.loads((REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb").read_text(encoding="utf-8"))
        sw_nb = json.loads((REPO_ROOT / "notebooks" / "MiniMax_H3_Character_Swap_Batch.ipynb").read_text(encoding="utf-8"))

        # AST-parse every code cell in both notebooks and verify B3 website override is gone!
        for label, nb in (("episodes", ep_nb), ("swap", sw_nb)):
            for idx, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    code = "".join(cell.get("source") or [])
                    ast.parse(code, filename=f"{label}#cell{idx}")

        ep_c5_src = "".join(ep_nb["cells"][5]["source"])
        sw_c5_src = "".join(sw_nb["cells"][5]["source"])
        self.assertNotIn('if job_source == "website":', ep_c5_src)
        self.assertNotIn('profile_id = "swap_hero_30step" if job_source == "website"', sw_c5_src)
        self.assertIn("_clear_comfy_execution_cache", ep_c5_src)
        self.assertIn("_clear_comfy_execution_cache", sw_c5_src)
        self.assertIn("STYLIZED_REALISM_CONFLICT", ep_c5_src)

        # Extract pure Cell 1 functions (everything before `GCS_CLIENT = HeadlessGCSColabClient(...)`) and execute them!
        ep_c1_src = "".join(ep_nb["cells"][1]["source"])
        cutoff = ep_c1_src.index("GCS_CLIENT = HeadlessGCSColabClient")
        cell1_mod_src = ep_c1_src[:cutoff]
        import types

        ns: Dict[str, Any] = {}
        fake_mods = {
            "psutil": types.ModuleType("psutil"),
            "torch": types.ModuleType("torch"),
        }
        # Only save/restore the stubbed keys; never use patch.dict(sys.modules, ...)
        # because exiting patch.dict removes newly imported C-extensions (e.g. numpy),
        # which cannot be loaded more than once per process in NumPy 2.x.
        saved_mods = {k: sys.modules.get(k) for k in fake_mods}
        try:
            for k, v in fake_mods.items():
                sys.modules[k] = v
            exec(compile(cell1_mod_src, "MiniMax_H3_Episode_Batch.ipynb#cell1", "exec"), ns)
        finally:
            for k, orig in saved_mods.items():
                if orig is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = orig

        # Point HeadlessGCSColabClient at our fake GCS HTTP server!
        ns["GCS_API_BASE"] = env["PLATODOOM_GCS_API_BASE"]
        ns["GCS_UPLOAD_API_BASE"] = env["PLATODOOM_GCS_UPLOAD_API_BASE"]
        prev_gcs_token = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = env["PLATODOOM_GCS_ACCESS_TOKEN"]
        try:
            nb_gcs = ns["HeadlessGCSColabClient"](gcs.bucket, "986841091516")

            # Enqueue 1 episodes job + 1 swap job into platodoomsocial/queue/
            eid1, dt1, iso1 = generate_social_episode_id()
            pfx1 = build_social_episode_prefix(eid1, dt1)
            write_social_metadata_json(
                gcs,
                gcs_output_prefix=pfx1,
                updates={
                    "episode_id": eid1,
                    "channel_id": "knightcore",
                    "video_kind": "scene",
                    "creator": "WarmRunner",
                    "title": "Warm Drain Clip",
                    "description": "Rendered via notebook inline check",
                    "time": iso1,
                    "date": dt1,
                    "render_profile": "turbo_8step",
                    "source": "platodoomsocial",
                    "gcs_prefix": pfx1,
                    "status": "queued",
                },
            )
            enq_ep = enqueue_website_submission_job(
                gcs,
                queue_kind="episodes",
                channel_id="knightcore",
                submission_payload={"channel_id": "knightcore", "render_profile": "turbo_8step"},
                queue_namespace="platodoomsocial",
                source="platodoomsocial",
                gcs_output_prefix=pfx1,
            )
            ep_jdoc, _ = gcs.get_json(enq_ep["object_path"])
            ep_jdoc["state"] = "QUEUED"
            ep_jdoc["queued_at"] = "2026-12-24T12:00:01.000000Z"
            ep_jdoc["target_id"] = eid1
            from platodoom.batch_queue import build_job_custom_metadata

            gcs.put_json(enq_ep["object_path"], ep_jdoc, custom_metadata=build_job_custom_metadata(ep_jdoc))

            enq_sw = enqueue_website_submission_job(
                gcs,
                queue_kind="swap",
                channel_id="character-swap",
                submission_payload={"channel_id": "character-swap", "render_profile": "swap_turbo_8step"},
                queue_namespace="platodoomsocial",
                source="platodoomsocial",
                gcs_output_prefix=build_social_episode_prefix(generate_social_episode_id()[0], dt1),
            )
            sw_jdoc, _ = gcs.get_json(enq_sw["object_path"])
            sw_jdoc["state"] = "QUEUED"
            sw_jdoc["queued_at"] = "2026-12-24T12:00:00.000000Z"  # Earlier than episode, but different queue_kind!
            gcs.put_json(enq_sw["object_path"], sw_jdoc, custom_metadata=build_job_custom_metadata(sw_jdoc))

            # Verify scan_queued_profiles + claim_next_fifo_job partition platodoomsocial/queue/ cleanly by queue_kind!
            ep_profs = ns["scan_queued_profiles"](nb_gcs, "episodes")
            sw_profs = ns["scan_queued_profiles"](nb_gcs, "swap")
            self.assertEqual(ep_profs, {"turbo_8step"})
            self.assertEqual(sw_profs, {"swap_turbo_8step"})

            claimed_ep = ns["claim_next_fifo_job"](nb_gcs, "episodes", worker_id="nb-ep-1", lease_ttl_sec=900)
            self.assertIsNotNone(claimed_ep)
            self.assertEqual(claimed_ep[0]["batch_job_id"], enq_ep["batch_job_id"])
            self.assertEqual(claimed_ep[1], f"platodoomsocial/queue/{enq_ep['batch_job_id']}.json")

            claimed_sw = ns["claim_next_fifo_job"](nb_gcs, "swap", worker_id="nb-sw-1", lease_ttl_sec=900)
            self.assertIsNotNone(claimed_sw)
            self.assertEqual(claimed_sw[0]["batch_job_id"], enq_sw["batch_job_id"])

            # Verify package_and_publish_web_delivery routes into platodoomsocial/<date>/<episode_id>/ & updates metadata.json + catalog
            local_mp4 = tmp_root / f"master_{eid1}.mp4"
            synthesize_starter_video_mp4(
                {"filename": local_mp4.name, "width": 768, "height": 1344, "duration_sec": 2.0, "fps": 24},
                local_mp4,
            )
            web_pkg = ns["package_and_publish_web_delivery"](
                nb_gcs,
                local_master_mp4=local_mp4,
                channel_id="knightcore",
                channel_title="KNIGHTCORE",
                video_id=eid1,
                video_kind="scene",
                master_object_path=f"{pfx1}/master_{eid1}.mp4",
                watermarked=True,
                source="platodoomsocial",
                creator="WarmRunner",
                title="Warm Drain Clip",
                description="Rendered via notebook inline check",
                aspect_ratio="9:16",
                created_at=iso1,
                gcs_output_prefix=pfx1,
                render_profile="turbo_8step",
            )
            self.assertEqual(web_pkg["gcs_prefix"], pfx1)
            self.assertEqual(web_pkg["metadata_path"], f"{pfx1}/metadata.json")
            self.assertEqual(web_pkg["web_video_path"], f"{pfx1}/web_{eid1}.mp4")

            updated_meta, _ = gcs.get_json(f"{pfx1}/metadata.json")
            self.assertEqual(updated_meta["status"], "completed")
            self.assertEqual(updated_meta["render_profile"], "turbo_8step")
            self.assertEqual(updated_meta["date"], dt1)
            self.assertEqual(updated_meta["web_video_path"], f"{pfx1}/web_{eid1}.mp4")

            cat_doc, _ = gcs.get_json(CATALOG_OBJECT_PATH)
            self.assertTrue(
                any(
                    e["video_id"] == eid1
                    and e["channel_id"] == "knightcore"
                    and e["web_video_path"] == f"{pfx1}/web_{eid1}.mp4"
                    and e["gcs_prefix"] == pfx1
                    for e in cat_doc["entries"]
                )
            )
        finally:
            if prev_gcs_token is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = prev_gcs_token

        # Verify build_episode_clip_graph produces clean 3-way graphs (Turbo -> Realism -> Base Zero-LoRA) with zero bleed!
        ep_tree = ast.parse(ep_c5_src)
        wanted_funcs = {
            "strip_realism_trigger_from_prompt",
            "ensure_realism_trigger_in_prompt",
            "build_episode_clip_graph",
        }
        func_nodes = [n for n in ep_tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted_funcs]
        self.assertEqual({n.name for n in func_nodes}, wanted_funcs)
        graph_ns: Dict[str, Any] = {
            "os": os,
            "re": __import__("re"),
            "ACTIVE_PRECISION": "bf16",
            "DIFFUSION_FILES": {"bf16": "minimax_h3_bf16.safetensors"},
            "TEXT_ENCODER_FILE": "qwen3vl.safetensors",
            "VIDEO_VAE_FILE": "video_vae.safetensors",
            "AUDIO_VAE_FILE": "audio_vae.safetensors",
            "TURBO8_LORA_REPO": "lightx2v/Minimax-h3-Turbo",
            "TURBO8_LORA_FILENAME": "turbo8.safetensors",
            "TURBO8_LORA_REL": "loras/turbo8.safetensors",
            "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
            "REALISM_LORA_FILENAME": "realism.safetensors",
            "REALISM_LORA_REL": "loras/realism.safetensors",
            "download_hf_weight": lambda *a, **k: "",
        }
        exec(compile(ast.Module(body=func_nodes, type_ignores=[]), "ep_graph_test", "exec"), graph_ns)

        g_turbo = graph_ns["build_episode_clip_graph"](
            prompt="r34l1sm test clip", ref_image_names=["a.png"], ref_audio_names=[], width=544, height=960,
            num_frames=124, seed=1, use_turbo=True, steps=8, realism_strength=0.0, video_crf=14.0,
            clip_label="c1", use_realism_lora=False,
        )
        g_realism = graph_ns["build_episode_clip_graph"](
            prompt="photoreal clip", ref_image_names=["a.png"], ref_audio_names=[], width=768, height=1344,
            num_frames=124, seed=2, use_turbo=False, steps=30, realism_strength=0.75, video_crf=14.0,
            clip_label="c2", use_realism_lora=True,
        )
        g_base = graph_ns["build_episode_clip_graph"](
            prompt="r34l1sm stylized claymation clip", ref_image_names=["a.png"], ref_audio_names=[], width=768, height=1344,
            num_frames=124, seed=3, use_turbo=False, steps=30, realism_strength=0.0, video_crf=14.0,
            clip_label="c3", use_realism_lora=False,
        )

        # Turbo: node 5 = Turbo LoRA, no Realism node 17, r34l1sm stripped
        self.assertEqual(g_turbo["5"]["inputs"]["lora_name"], "turbo8.safetensors")
        self.assertNotIn("17", g_turbo)
        self.assertNotIn("r34l1sm", g_turbo["6"]["inputs"]["prompt"].lower())

        # Realism: node 17 = Realism LoRA, no Turbo node 5, r34l1sm injected
        self.assertEqual(g_realism["17"]["inputs"]["lora_name"], "realism.safetensors")
        self.assertNotIn("5", g_realism)
        self.assertIn("r34l1sm", g_realism["6"]["inputs"]["prompt"].lower())

        # Base Zero-LoRA: ZERO LoraLoaderModelOnly nodes, r34l1sm stripped
        lora_nodes_in_base = [nid for nid, node in g_base.items() if node.get("class_type") == "LoraLoaderModelOnly"]
        self.assertEqual(lora_nodes_in_base, [])
        self.assertNotIn("r34l1sm", g_base["6"]["inputs"]["prompt"].lower())


if __name__ == "__main__":
    unittest.main()
