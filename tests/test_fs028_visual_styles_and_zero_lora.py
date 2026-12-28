"""
Comprehensive verification suite for FS-028:
  - Visual Styles & Automatic Base Zero-LoRA Routing (20 / 30 steps)
  - Official MiniMax-H3 6-Section Ref2VA Authoring & Thin Wrapper
  - Contradiction-Free Stylized Inputs (aesthetics.md + camera styles + aspect ratio)
  - Way A Pre-Stylized Reference Provenance (GCS custom metadata, 0 extra head_object calls)
  - Way B Dedicated Styles Category (refs/styles/, fixed attribute_transfer, 1..9 / <=12 caps)
  - Colab Zero-LoRA Truthfulness across Episode Engine, Episode Batch & Turbo8 Notebooks
"""

from __future__ import annotations

import ast
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS_DIR = REPO_ROOT / "notebooks"


# Tiny valid 1x1 PNG bytes for HTTP upload tests
TINY_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class _FakeGCSClient:
    """In-memory GCS client faithful to FilmsGCSStore API, tracking head_object & get_json RPC counts."""

    def __init__(self, bucket: str = "test-platodoom-bucket") -> None:
        self.bucket = bucket
        self.project_id = "986841091516"
        self.configured = True
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.head_object_calls: int = 0
        self.get_json_calls: int = 0
        self._gen_counter: int = 100

    def require_bucket(self) -> str:
        return self.bucket

    def get_status(self, *, probe_remote: bool = False) -> Dict[str, Any]:
        return {
            "configured": True,
            "ready": True,
            "bucket": self.bucket,
            "project_id": self.project_id,
            "auth_source": "test_fake",
            "cors_configured": True,
        }

    def _next_gen(self) -> str:
        self._gen_counter += 1
        return str(self._gen_counter)

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
        custom_metadata: Optional[Dict[str, str]] = None,
        cache_control: Optional[str] = None,
        conflict_policy: str = "overwrite",
        if_generation_match: Optional[Any] = None,
    ) -> Dict[str, Any]:
        key = str(object_path).lstrip("/")
        gen = self._next_gen()
        merged_meta = dict(metadata or {})
        if custom_metadata:
            merged_meta.update({str(k): str(v) for k, v in custom_metadata.items()})
        rec = {
            "name": key,
            "data": bytes(data),
            "size": len(data),
            "contentType": content_type,
            "generation": gen,
            "updated": "2026-12-23T15:30:00Z",
            "metadata": merged_meta,
            "cacheControl": cache_control or "",
        }
        self.objects[key] = rec
        return self._meta_view(rec)

    def put_file_streaming(
        self,
        object_path: str,
        local_path: Path,
        *,
        content_type: Optional[str] = None,
        custom_metadata: Optional[Dict[str, str]] = None,
        conflict_policy: str = "overwrite",
        cache_control: Optional[str] = None,
    ) -> Dict[str, Any]:
        raw = Path(local_path).read_bytes()
        return self.put_bytes(
            object_path,
            raw,
            content_type=content_type or "application/octet-stream",
            custom_metadata=custom_metadata,
            cache_control=cache_control,
            conflict_policy=conflict_policy,
        )

    def put_json(
        self,
        object_path: str,
        payload: Any,
        *,
        metadata: Optional[Dict[str, str]] = None,
        custom_metadata: Optional[Dict[str, str]] = None,
        cache_control: Optional[str] = None,
        if_generation_match: Optional[Any] = None,
    ) -> Dict[str, Any]:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        return self.put_bytes(
            object_path,
            raw,
            content_type="application/json",
            metadata=metadata,
            custom_metadata=custom_metadata,
            cache_control=cache_control,
            if_generation_match=if_generation_match,
        )

    def _meta_view(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        from platodoom.gcs_storage import encode_object_id

        key = rec["name"]
        return {
            "id": encode_object_id(key),
            "name": os.path.basename(key),
            "object_path": key,
            "bucket": self.bucket,
            "size": rec["size"],
            "size_bytes": rec["size"],
            "contentType": rec["contentType"],
            "mime_type": rec["contentType"],
            "generation": rec["generation"],
            "updated": rec["updated"],
            "modified_time": rec["updated"],
            "metadata": dict(rec.get("metadata") or {}),
            "custom_metadata": dict(rec.get("metadata") or {}),
            "gcs_uri": f"gs://{self.bucket}/{key}",
            "public_url": f"https://storage.googleapis.com/{self.bucket}/{key}",
            "web_view_link": f"https://console.cloud.google.com/storage/browser/{self.bucket}/{key}",
        }

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        self.head_object_calls += 1
        key = str(object_path).lstrip("/")
        rec = self.objects.get(key)
        return self._meta_view(rec) if rec is not None else None

    def exists(self, object_path: str) -> bool:
        return str(object_path).lstrip("/") in self.objects

    def get_bytes(self, object_path: str) -> Tuple[bytes, Dict[str, Any]]:
        key = str(object_path).lstrip("/")
        if key not in self.objects:
            raise FileNotFoundError(key)
        rec = self.objects[key]
        return bytes(rec["data"]), self._meta_view(rec)

    def get_json(self, object_path: str, *, default: Any = None) -> Tuple[Any, str]:
        self.get_json_calls += 1
        key = str(object_path).lstrip("/")
        rec = self.objects.get(key)
        if rec is None:
            return copy.deepcopy(default), "0"
        return json.loads(rec["data"].decode("utf-8")), str(rec["generation"])

    def list_objects(
        self,
        prefix: str = "",
        *,
        delimiter: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> Dict[str, Any]:
        pref = str(prefix or "").lstrip("/")
        items: List[Dict[str, Any]] = []
        prefixes_set: set[str] = set()
        for k in sorted(self.objects.keys()):
            if not k.startswith(pref):
                continue
            rest = k[len(pref) :]
            if delimiter and delimiter in rest:
                sub = pref + rest.split(delimiter, 1)[0] + delimiter
                prefixes_set.add(sub)
                continue
            items.append(self._meta_view(self.objects[k]))
            if max_results and len(items) >= max_results:
                break
        return {"items": items, "prefixes": sorted(prefixes_set)}

    def copy_or_move_object(
        self,
        src_path: str,
        dst_path: str,
        *,
        delete_source: bool = False,
        conflict_policy: str = "overwrite",
    ) -> Dict[str, Any]:
        src_k = str(src_path).lstrip("/")
        dst_k = str(dst_path).lstrip("/")
        src_rec = self.objects[src_k]
        out = self.put_bytes(
            dst_k,
            src_rec["data"],
            content_type=src_rec["contentType"],
            custom_metadata=dict(src_rec.get("metadata") or {}),
            conflict_policy=conflict_policy,
        )
        if delete_source and src_k != dst_k:
            del self.objects[src_k]
        return out

    def copy_object(self, src_path: str, dst_path: str) -> Dict[str, Any]:
        return self.copy_or_move_object(src_path, dst_path, delete_source=False)

    def delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool:
        key = str(object_path).lstrip("/")
        if key in self.objects:
            del self.objects[key]
            return True
        if not ignore_missing:
            raise FileNotFoundError(key)
        return False

    def gcs_uri(self, object_path: str) -> str:
        return f"gs://{self.bucket}/{str(object_path).lstrip('/')}"

    def console_url(self, object_path: str = "", *, is_folder: bool = False) -> str:
        clean = str(object_path or "").lstrip("/")
        return f"https://console.cloud.google.com/storage/browser/{self.bucket}/{clean}"

    def make_public_url(self, object_path: str) -> str:
        return f"https://storage.googleapis.com/{self.bucket}/{str(object_path).lstrip('/')}"


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    raw_body: Optional[bytes] = None,
) -> Tuple[int, Dict[str, Any]]:
    hdrs = dict(headers or {})
    data = raw_body
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(body)
        except Exception:
            return exc.code, {"raw": body}


def _load_notebook(name: str) -> Dict[str, Any]:
    path = NOTEBOOKS_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_defs_from_cell(code: str, names: List[str], seed_globals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Parse a notebook code cell with ast and execute only the requested top-level defs/assigns."""
    tree = ast.parse(code)
    wanted = set(names)
    selected: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in wanted:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted for t in targets):
                selected.append(node)
    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: Dict[str, Any] = dict(seed_globals or {})
    exec(compile(mod, "<notebook_cell>", "exec"), ns)
    return ns


class TestFS028VisualStylesAndZeroLora(unittest.TestCase):
    def test_01_cold_boot_under_500ms_and_bundle_manifest_parity(self) -> None:
        """Pure-stdlib visual_styles.py keeps cold boot <= 500 ms and stays in manifest lockstep."""
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST

        self.assertIn("platodoom/visual_styles.py", RUNTIME_BUNDLE_MANIFEST)
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        self.assertIn('"platodoom/visual_styles.py"', mjs_text)

        # Fresh subprocess cold-boot timing check
        code = (
            "import time; t0 = time.perf_counter(); "
            "import platodoom.cli, platodoom.films, platodoom.channels, "
            "platodoom.episode_compiler, platodoom.visual_styles; "
            "print(f'{(time.perf_counter() - t0) * 1000.0:.2f}')"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        cold_ms = float(proc.stdout.strip().splitlines()[-1])
        self.assertLessEqual(
            cold_ms,
            500.0,
            f"Cold boot exceeded 500 ms budget: {cold_ms:.2f} ms",
        )

    def test_02_visual_styles_presets_and_input_conditioning(self) -> None:
        """Starter presets, freeform styles, aesthetics.md conditioning, and camera translation."""
        from platodoom.visual_styles import (
            condition_aesthetics_markdown_for_style,
            list_visual_style_presets,
            resolve_visual_style,
            translate_camera_style_for_style,
        )

        presets = list_visual_style_presets()
        self.assertEqual([p["id"] for p in presets], ["photorealistic", "low_poly_ps2", "claymation"])

        ps2 = resolve_visual_style(episode_style="low_poly_ps2")
        self.assertTrue(ps2["is_stylized"])
        self.assertEqual(ps2["preset"], "low_poly_ps2")

        clay = resolve_visual_style(episode_style="claymation")
        self.assertTrue(clay["is_stylized"])
        self.assertEqual(clay["preset"], "claymation")

        custom = resolve_visual_style(episode_style="1990s hand-inked cel-shaded anime OVA")
        self.assertTrue(custom["is_stylized"])
        self.assertEqual(custom["preset"], "custom")
        self.assertIn("cel-shaded anime", custom["prompt"])

        # Channel default inherited unless explicitly overridden to photorealistic
        inherited = resolve_visual_style(episode_style=None, channel_default_style=ps2)
        self.assertTrue(inherited["is_stylized"])
        self.assertEqual(inherited["preset"], "low_poly_ps2")

        overridden_photo = resolve_visual_style(episode_style="photorealistic", channel_default_style=ps2)
        self.assertFalse(overridden_photo["is_stylized"])
        self.assertEqual(overridden_photo["preset"], "photorealistic")

        # Style-ref-only auto-triggers stylization even with blank text
        ref_only = resolve_visual_style(episode_style=None, has_style_reference=True)
        self.assertTrue(ref_only["is_stylized"])
        self.assertTrue(ref_only["triggered_by_style_ref"])

        # Contradiction-free aesthetics.md conditioning
        sample_md = (
            "# Channel Aesthetics\n"
            "- **Look & Lighting:** Live-action everyday realism, natural location lighting, raw exposure, subtle digital grain.\n"
            "- **Pacing:** Snappy 4-second physical comedy beats with clean visual payoff.\n"
            "- **Framing:** Clear character silhouette readability across wide and medium shots.\n"
        )
        cond_ps2 = condition_aesthetics_markdown_for_style(sample_md, ps2)
        self.assertNotIn("Live-action everyday realism", cond_ps2)
        self.assertNotIn("natural location lighting", cond_ps2.lower())
        self.assertIn("Pacing", cond_ps2)
        self.assertIn("Framing", cond_ps2)

        cond_photo = condition_aesthetics_markdown_for_style(sample_md, overridden_photo)
        self.assertIn("Live-action everyday realism", cond_photo)

        # Camera style translation
        cam_ps2 = translate_camera_style_for_style(
            "Handheld 3/4 angled view with natural depth across the scene", ps2
        )
        self.assertNotIn("handheld", cam_ps2.lower())
        self.assertIn("3/4 angled", cam_ps2.lower())

        cam_photo = translate_camera_style_for_style(
            "Handheld 3/4 angled view with natural depth across the scene", overridden_photo
        )
        self.assertIn("Handheld", cam_photo)

    def test_03_ref2va_wrapper_validator_and_provenance_rules(self) -> None:
        """Thin wrapper preserves LLM-authored 6 sections; validator enforces technical & provenance rules without prose blacklists."""
        from platodoom.channels import format_ref2va_prompt, resolve_render_profile, validate_ref2va_prompt
        from platodoom.visual_styles import resolve_visual_style

        ps2 = resolve_visual_style(episode_style="low_poly_ps2")
        base_rp = resolve_render_profile("base_30step")
        refs_mixed = [
            {
                "picture_slot": 1,
                "kind": "person",
                "label": "Sir Reginald",
                "provenance": "raw_photo",
                "effective_provenance": "raw_photo",
                "keep_as_is": False,
            },
            {
                "picture_slot": 2,
                "kind": "style",
                "label": "PS2 Cutscene Look",
            },
        ]

        llm_sd = [
            "<Subject 1> is the bearded knight in battered plate armor shown in <Picture 1>.",
            "<Subject 2> is the early-2000s PS2 low-poly visual style reference shown in <Picture 2>.",
        ]
        llm_ret = [
            "<Subject 1> (appears in [Shot 1]): partially_preserved - his face, beard, and armor silhouette remain recognizable while his surfaces are restyled into faceted PS2 low-poly geometry.",
            "<Subject 2> (appears in [Shot 1]): attribute_transfer - its faceted polygon shading, crisp vertex lighting, and low-resolution texture treatment govern the entire frame while its literal layout is not copied.",
        ]
        llm_opening = (
            "The video is rendered in an early-2000s PlayStation 2 low-poly 3D CG cutscene style "
            "with faceted character geometry, vertex lighting, and natural shadow bounce on chunky tiles."
        )
        prompt = format_ref2va_prompt(
            references=refs_mixed,
            summary="<Subject 1> stands in a retro arcade corridor rendered in the low-poly aesthetic of <Subject 2>.",
            detailed_description="[Shot 1] Wide 3/4 view as <Subject 1> inspects a glowing arcade token while adopting the faceted shading of <Subject 2>.",
            overall_soundscape="Crisp arcade cabinet hum and hollow metallic footsteps.",
            non_diegetic_music="N/A",
            render_profile=base_rp,
            subject_definitions=llm_sd,
            retention_analysis=llm_ret,
            style_opening=llm_opening,
            visual_style=ps2,
        )

        # Wrapper preserved LLM-authored definitions, retention explanations, and dedicated style_opening
        self.assertIn("bearded knight in battered plate armor", prompt)
        self.assertIn("attribute_transfer - its faceted polygon shading", prompt)
        self.assertIn(f"{llm_opening}\n[Shot 1]", prompt)
        self.assertNotIn("r34l1sm", prompt.lower())

        # Technical validator passes even when creative prose includes 'natural shadow bounce' (zero prose blacklists!)
        validate_ref2va_prompt(
            prompt,
            refs_mixed,
            render_profile=base_rp,
            visual_style=ps2,
            strict_style_sections=True,
        )

        # Unconditional (S1) rejection inside retention_analysis even with 0 voice refs
        bad_s1 = prompt.replace(
            "<Subject 1> (appears in [Shot 1]): partially_preserved",
            "<Subject 1> (S1) (appears in [Shot 1]): partially_preserved",
        )
        with self.assertRaises(Exception) as ctx_s1:
            validate_ref2va_prompt(
                bad_s1,
                refs_mixed,
                render_profile=base_rp,
                visual_style=ps2,
                strict_style_sections=True,
            )
        self.assertIn("S1", str(ctx_s1.exception))

        # Raw photo + stylized MUST NOT use fully_preserved
        bad_raw_full = prompt.replace("partially_preserved", "fully_preserved")
        with self.assertRaises(Exception) as ctx_raw:
            validate_ref2va_prompt(
                bad_raw_full,
                refs_mixed,
                render_profile=base_rp,
                visual_style=ps2,
                strict_style_sections=True,
            )
        self.assertIn("fully_preserved", str(ctx_raw.exception))

        # Style ref MUST use attribute_transfer (reject partially_preserved on style ref)
        bad_style_marker = prompt.replace("attribute_transfer", "partially_preserved")
        with self.assertRaises(Exception) as ctx_st:
            validate_ref2va_prompt(
                bad_style_marker,
                refs_mixed,
                render_profile=base_rp,
                visual_style=ps2,
                strict_style_sections=True,
            )
        self.assertIn("attribute_transfer", str(ctx_st.exception))

        # Pre-stylized matching ref CAN use fully_preserved
        refs_prestylized = [
            {
                "picture_slot": 1,
                "kind": "person",
                "label": "PS2 Knight",
                "provenance": "stylized",
                "style_label": "low poly ps2",
                "effective_provenance": "stylized",
                "keep_as_is": True,
            }
        ]
        pre_prompt = format_ref2va_prompt(
            references=refs_prestylized,
            summary="<Subject 1> marches across a chunky polygon bridge.",
            detailed_description="[Shot 1] Tracking view of <Subject 1> marching across the low-poly bridge.",
            overall_soundscape="Clanking low-fi boots on stone blocks.",
            render_profile=base_rp,
            visual_style=ps2,
        )
        self.assertIn("fully_preserved -", pre_prompt)
        validate_ref2va_prompt(
            pre_prompt,
            refs_prestylized,
            render_profile=base_rp,
            visual_style=ps2,
            strict_style_sections=True,
        )

    def test_04_render_profile_auto_routing_and_step_validation(self) -> None:
        """Automatic Base Zero-LoRA routing for stylized episodes, 20 vs 30 steps, and fail-fast validation."""
        from platodoom.channels import (
            list_render_profiles,
            resolve_effective_render_profile_for_style,
            resolve_render_profile,
        )
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import resolve_visual_style

        profiles = list_render_profiles(channel_kind="ref2va")
        pids = {p["profile_id"] for p in profiles}
        self.assertTrue({"realism_30step", "base_30step", "base_20step", "turbo_8step"}.issubset(pids))

        ps2 = resolve_visual_style(episode_style="low_poly_ps2")
        photo = resolve_visual_style(episode_style="photorealistic")

        # Photorealistic defaults to Realism 30-step
        rp_photo = resolve_effective_render_profile_for_style("realism_30step", visual_style=photo)
        self.assertEqual(rp_photo["profile_id"], "realism_30step")
        self.assertTrue(rp_photo["use_realism_lora"])
        self.assertEqual(rp_photo["realism_lora_strength"], 0.75)
        self.assertEqual(rp_photo["steps"], 30)

        # Stylized automatically switches Realism -> Base Zero-LoRA (FS-046 §5.3 default: 20 steps Stock Base)
        with tempfile.TemporaryDirectory() as td_rp:
            fresh_env = {"PLATODOOM_HOME": td_rp}
            rp_base20_default = resolve_effective_render_profile_for_style(
                "realism_30step", visual_style=ps2, env=fresh_env
            )
            self.assertEqual(rp_base20_default["profile_id"], "base_20step")
            self.assertEqual(rp_base20_default["workflow_mode"], "final_base_zero_lora")
            self.assertFalse(rp_base20_default["use_realism_lora"])
            self.assertEqual(rp_base20_default["realism_lora_strength"], 0.0)
            self.assertEqual(rp_base20_default["realism_trigger_token"], "")
            self.assertEqual(rp_base20_default["lora_repo"], "")
            self.assertEqual(rp_base20_default["lora_filename"], "")
            self.assertEqual(rp_base20_default["steps"], 20)
            self.assertEqual(rp_base20_default["scheduler"], "simple")
            self.assertEqual(rp_base20_default["quantization"], "int8_convrot")
            self.assertEqual(rp_base20_default["shift_video"], 12.0)
            self.assertEqual(rp_base20_default["shift_audio"], 3.0)

            # Stylized + explicit 30 steps routes cleanly to base_30step
            rp_base30 = resolve_effective_render_profile_for_style(
                "realism_30step", visual_style=ps2, steps=30, env=fresh_env
            )
            self.assertEqual(rp_base30["profile_id"], "base_30step")
            self.assertFalse(rp_base30["use_realism_lora"])
            self.assertEqual(rp_base30["realism_lora_strength"], 0.0)
            self.assertEqual(rp_base30["steps"], 30)

        # Stylized + explicit Turbo keeps Turbo (Zero Realism LoRA)
        rp_turbo = resolve_effective_render_profile_for_style("turbo_8step", visual_style=ps2)
        self.assertEqual(rp_turbo["profile_id"], "turbo_8step")
        self.assertFalse(rp_turbo["use_realism_lora"])
        self.assertEqual(rp_turbo["steps"], 8)

        # realism_30step with explicit use_realism_lora=False promotes to Base Zero-LoRA
        rp_promoted = resolve_render_profile({"profile_id": "realism_30step", "use_realism_lora": False, "steps": 20})
        self.assertEqual(rp_promoted["profile_id"], "base_20step")
        self.assertFalse(rp_promoted["use_realism_lora"])
        self.assertEqual(rp_promoted["steps"], 20)

        # Invalid step counts fail fast
        for bad_steps in (0, 5, 99, "twenty", True):
            with self.assertRaises(FilmsValidationError):
                resolve_render_profile("base_30step", steps=bad_steps)

    def test_05_compiler_all_entrypoints_backends_and_verbatim(self) -> None:
        """All 3 compiler entrypoints + all 3 backends + Verbatim + Website Gemini photorealistic lock."""
        from platodoom.channels import build_default_channel_manifest, validate_ref2va_prompt
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            reroll_single_clip,
        )
        from platodoom.gemini_compiler import compile_website_custom_scene_submission

        manifest = build_default_channel_manifest("knightcore")
        captured_prompts: List[str] = []

        def fake_agy_runner(
            *,
            prompt: str,
            schema: Any = None,
            timeout_sec: float = 45.0,
            mode: str = "compile",
            clip_index: Optional[int] = None,
        ) -> Dict[str, Any]:
            prompt_text = str(prompt)
            captured_prompts.append(prompt_text)
            is_single = mode in ("single_clip", "reroll") or "EXACTLY 1 clip" in prompt_text or "single Ref2VA clip" in prompt_text
            is_clay = "claymation" in prompt_text.lower()
            is_ps2 = "playstation 2" in prompt_text.lower() or "low-poly" in prompt_text.lower()
            has_style_ref = "STYLE REFERENCE" in prompt_text
            opening = (
                "The video is rendered in tactile stop-motion claymation with plasticine thumbprint textures."
                if is_clay
                else (
                    "The video is rendered in an early-2000s PlayStation 2 low-poly 3D CG style with faceted polygons."
                    if is_ps2
                    else "A candid live-action video shot with natural location lighting."
                )
            )
            sd = ["<Subject 1> is the knight in battered armor from <Picture 1>."]
            ret = [
                "<Subject 1> (appears in [Shot 1]): fully_preserved - its visual identity, silhouette, and armor markings stay faithful in the target medium."
                if (is_clay or is_ps2)
                else "<Subject 1> (appears in [Shot 1]): fully_preserved - its visual identity and armor remain faithful."
            ]
            if has_style_ref:
                sd.append("<Subject 2> is the visual style exemplar from <Picture 2>.")
                ret.append(
                    "<Subject 2> (appears in [Shot 1]): attribute_transfer - its rendering style and shading govern the scene while its composition is not copied."
                )
            clip_obj = {
                "clip_index": clip_index or 1,
                "seed_id": "test_seed",
                "beat_role": "setup",
                "num_frames": 124,
                "subject_definitions": sd,
                "retention_analysis": ret,
                "style_opening": opening,
                "summary": (
                    "<Subject 1> balances a coffee tray in the aesthetic of <Subject 2>."
                    if has_style_ref
                    else "<Subject 1> balances a coffee tray across a dimly lit hallway."
                ),
                "detailed_description": (
                    "[Shot 1] Wide 3/4 view as <Subject 1> steps carefully while rendered in the style of <Subject 2>."
                    if has_style_ref
                    else "[Shot 1] Wide 3/4 view as <Subject 1> steps carefully down the hallway."
                ),
                "overall_soundscape": "Soft clinking ceramic mugs and muted footsteps.",
            }
            if mode == "single_clip":
                return clip_obj
            if mode == "reroll":
                return {"clip": clip_obj}
            if is_single:
                return {"clips": [clip_obj]}
            clip2 = copy.deepcopy(clip_obj)
            clip2["clip_index"] = 2
            clip2["beat_role"] = "payoff"
            return {"clips": [clip_obj, clip2]}

        # 1. compile_single_custom_clip with low_poly_ps2 + 16:9 + style ref + raw photo (agy-local)
        res_single = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[
                {
                    "id": "p1",
                    "name": "sir_reginald.png",
                    "kind": "person",
                    "category": "people",
                    "object_path": "refs/people/sir_reginald.png",
                    "provenance": "raw_photo",
                },
                {
                    "id": "st1",
                    "name": "ps2_cutscene.png",
                    "kind": "style",
                    "category": "styles",
                    "object_path": "refs/styles/ps2_cutscene.png",
                },
            ],
            situation="Knight carries espresso past a glowing arcade cabinet.",
            visual_style="low_poly_ps2",
            aspect_ratio="16:9",
            render_profile="realism_30step",
            steps=20,
            compiler_backend="agy-local",
            agy_runner_fn=fake_agy_runner,
            channel_manifest=manifest,
        )
        self.assertEqual(res_single["render_profile"]["profile_id"], "base_20step")
        self.assertFalse(res_single["render_profile"]["use_realism_lora"])
        self.assertEqual(res_single["render_profile"]["steps"], 20)
        self.assertEqual(res_single["ref_image_size"], "max")
        self.assertEqual(res_single["ref_image_max_edge_px"], 1536)
        self.assertNotIn("r34l1sm", res_single["clip"]["prompt"].lower())
        self.assertIn("attribute_transfer -", res_single["clip"]["prompt"])
        self.assertIn("fully_preserved -", res_single["clip"]["prompt"])
        # Verify single LLM call + contradiction-free input (zero Look & Lighting / Handheld / wrong 768x1344)
        self.assertEqual(len(captured_prompts), 1)
        self.assertNotIn("live-action everyday realism", captured_prompts[0].lower())
        self.assertNotIn("handheld", captured_prompts[0].lower())
        self.assertIn("1344x768", captured_prompts[0])
        self.assertIn("16:9", captured_prompts[0])

        # 2. compile_episode_prompts with qwen3.8-27b warm backend (claymation)
        qwen_calls: List[str] = []

        def fake_qwen_client(*, messages: List[Dict[str, Any]], warm_endpoint: Any, craft_terms: Any) -> Dict[str, Any]:
            user_prompt = "\n".join(str(m.get("content") or "") for m in messages)
            qwen_calls.append(user_prompt)
            return fake_agy_runner(prompt=user_prompt, mode="compile")

        with tempfile.TemporaryDirectory() as td_qwen:
            draft = compile_episode_prompts(
                {
                    "channel_id": "knightcore",
                    "clip_count": 2,
                    "aspect_ratio": "9:16",
                    "visual_style": "claymation",
                    "render_profile": "realism_30step",
                    "backend": "qwen3.8-27b",
                    "premise": "Knight attempts to pour tea without spilling.",
                    "subjects": [
                        {
                            "id": "p1",
                            "name": "sir_reginald.png",
                            "object_path": "refs/people/sir_reginald.png",
                            "provenance": "raw_photo",
                        }
                    ],
                },
                channel_manifest=manifest,
                env={"PLATODOOM_HOME": td_qwen, "PLATODOOM_QWEN_URL": "http://127.0.0.1:18080/v1"},
                qwen_client_fn=fake_qwen_client,
            )
        self.assertEqual(len(qwen_calls), 1)
        self.assertEqual(draft["render_profile"]["profile_id"], "base_20step")
        self.assertFalse(draft["render_profile"]["use_realism_lora"])
        self.assertEqual(draft["visual_style"]["preset"], "claymation")
        self.assertEqual(len(draft["clips"]), 2)
        for c in draft["clips"]:
            self.assertNotIn("r34l1sm", c["prompt"].lower())
            self.assertEqual(c["style_signature"], draft["visual_style"]["signature"])
            validate_ref2va_prompt(
                c["prompt"],
                c["references"],
                render_profile=draft["render_profile"],
                visual_style=draft["visual_style"],
                strict_style_sections=True,
            )

        # 3. reroll_single_clip switching style mid-draft updates only target clip & its style_signature
        rerolled = reroll_single_clip(
            {
                "draft": draft,
                "clip_index": 1,
                "visual_style": "low_poly_ps2",
                "backend": "agy-local",
            },
            channel_manifest=manifest,
            agy_runner_fn=fake_agy_runner,
        )
        self.assertEqual(rerolled["draft"]["visual_style"]["preset"], "low_poly_ps2")
        self.assertIn("PlayStation 2", rerolled["draft"]["clips"][0]["prompt"])
        self.assertEqual(
            rerolled["draft"]["clips"][0]["style_signature"],
            rerolled["draft"]["visual_style"]["signature"],
        )
        # Sibling clip 2 preserved untouched
        self.assertEqual(rerolled["draft"]["clips"][1]["prompt"], draft["clips"][1]["prompt"])

        # 4. Verbatim mode: 0 LLM calls, <= 50 ms, no [Shot 1] duplication
        t0 = time.perf_counter()
        verb_res = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[
                {
                    "id": "p1",
                    "name": "clay_knight.png",
                    "kind": "person",
                    "category": "people",
                    "object_path": "refs/people/clay_knight.png",
                    "provenance": "stylized",
                    "style_label": "claymation",
                }
            ],
            situation="[Shot 1] <Subject 1> waves a tiny clay teacup at the camera.",
            verbatim=True,
            visual_style="claymation",
            render_profile="realism_30step",
            channel_manifest=manifest,
        )
        verb_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLessEqual(verb_ms, 50.0)
        self.assertEqual(verb_res["clip"]["prompt"].count("[Shot 1]"), 2)  # 1 in retention_analysis + 1 in detailed_description
        self.assertEqual(verb_res["ref_image_size"], "max")
        self.assertIn("fully_preserved -", verb_res["clip"]["prompt"])
        self.assertNotIn("r34l1sm", verb_res["clip"]["prompt"].lower())

        # 5. Website Gemini submission stays photorealistic-locked & honors 16:9 aspect ratio
        from platodoom.channels import ChannelGCSStore

        web_gcs = _FakeGCSClient(bucket="test-web-bucket")
        web_gcs.put_bytes("refs/people/hero.png", TINY_PNG_BYTES, content_type="image/png")
        web_store = ChannelGCSStore(web_gcs)
        gemini_captured: List[str] = []

        def fake_genai_client(
            *,
            system_prompt: str,
            user_prompt: str,
            response_schema: Any,
            model_id: str,
            api_key: Any,
            timeout_sec: float,
        ) -> str:
            gemini_captured.append(user_prompt)
            payload = {
                "clip_index": 1,
                "subject_definitions": ["<Subject 1> is the character shown in <Picture 1>."],
                "retention_analysis": [
                    "<Subject 1> (appears in [Shot 1]): fully_preserved - visual identity and surface traits stay faithful."
                ],
                "style_opening": "A candid live-action video captured with natural location lighting.",
                "summary": "r34l1sm <Subject 1> walks across a sunlit plaza.",
                "detailed_description": "[Shot 1] Wide 16:9 shot of <Subject 1> walking calmly across the sunlit plaza.",
                "overall_soundscape": "Soft plaza wind and footsteps.",
            }
            return json.dumps(payload)

        web_res = compile_website_custom_scene_submission(
            web_store,
            {
                "episode_id": "ep_web_test",
                "channel_id": "knightcore",
                "aspect_ratio": "16:9",
                "situation": "Person walks calmly across a sunlit plaza.",
                "num_frames": 124,
                "visual_references": [
                    {
                        "id": "refs/people/hero.png",
                        "name": "hero.png",
                        "kind": "person",
                        "category": "people",
                        "object_path": "refs/people/hero.png",
                    }
                ],
            },
            genai_client_fn=fake_genai_client,
        )
        self.assertEqual(web_res["render_profile"]["profile_id"], "realism_30step")
        self.assertTrue(web_res["render_profile"]["use_realism_lora"])
        self.assertIn("r34l1sm", web_res["clips"][0]["prompt"].lower())
        self.assertIn("1344x768", gemini_captured[0])
        self.assertIn("16:9", gemini_captured[0])

    def test_06_way_a_provenance_and_way_b_styles_gcs_and_http(self) -> None:
        """Live local FilmsLocalServer HTTP test for Way A GCS metadata (0 head_object calls), Way B Styles, caps & persistence."""
        from platodoom.channels import ChannelGCSStore
        from platodoom.films import FilmsLocalServer, _SESSION_COOKIE_NAME

        with tempfile.TemporaryDirectory() as tmpdir:
            env = dict(os.environ)
            env["PLATODOOM_HOME"] = tmpdir
            env["PLATODOOM_GCS_BUCKET"] = "test-platodoom-bucket"

            fake_gcs = _FakeGCSClient(bucket="test-platodoom-bucket")
            store = ChannelGCSStore(fake_gcs)

            server = FilmsLocalServer(port=0, env=env)
            server._gcs_store = fake_gcs
            server._channel_store = store
            server._get_gcs_store = lambda: fake_gcs
            server._get_channel_store = lambda: store
            server._get_gcs_status = lambda probe_remote=False: {
                "ready": True,
                "bucket": "test-platodoom-bucket",
                "configured": True,
                "message": "GCS ready (test fake)",
            }
            server.start()
            try:
                base_url = f"http://127.0.0.1:{server.port}"
                csrf = server.csrf_token
                hdrs = {
                    "X-Platodoom-CSRF": csrf,
                    "Cookie": f"{_SESSION_COOKIE_NAME}={server.session_cookie_token}",
                }

                # 1. Way A: Upload pre-stylized person reference via raw binary + headers
                st_up, body_up = _http_json(
                    f"{base_url}/api/files/upload",
                    method="POST",
                    raw_body=TINY_PNG_BYTES,
                    headers={
                        **hdrs,
                        "Content-Type": "image/png",
                        "X-Platodoom-Category": "people",
                        "X-Platodoom-Filename": "ps2_sir_reginald.png",
                        "X-Platodoom-Provenance": "stylized",
                        "X-Platodoom-Already-Stylized": "true",
                        "X-Platodoom-Style-Label": "low poly ps2",
                    },
                )
                self.assertEqual(st_up, 200, body_up)
                self.assertEqual(body_up["file"]["provenance"], "stylized")
                self.assertTrue(body_up["file"]["already_stylized"])
                self.assertEqual(body_up["file"]["style_label"], "low poly ps2")

                # 2. Way B: Upload Style Reference into refs/styles/
                st_st, body_st = _http_json(
                    f"{base_url}/api/files/upload",
                    method="POST",
                    raw_body=TINY_PNG_BYTES,
                    headers={
                        **hdrs,
                        "Content-Type": "image/png",
                        "X-Platodoom-Category": "styles",
                        "X-Platodoom-Filename": "ps2_cutscene_look.png",
                    },
                )
                self.assertEqual(st_st, 200, body_st)
                self.assertEqual(body_st["file"]["category"], "styles")
                self.assertTrue(body_st["file"]["object_path"].startswith("refs/styles/"))

                # 3. GET /api/files returns Way A provenance + Way B styles with ZERO head_object calls!
                head_before = fake_gcs.head_object_calls
                st_list, body_list = _http_json(f"{base_url}/api/files", headers=hdrs)
                self.assertEqual(st_list, 200, body_list)
                self.assertEqual(
                    fake_gcs.head_object_calls - head_before,
                    0,
                    "list_reference_files must not issue per-object head_object calls",
                )
                people_items = body_list["categories"]["people"]
                style_items = body_list["categories"]["styles"]
                self.assertEqual(len(people_items), 1)
                self.assertEqual(people_items[0]["provenance"], "stylized")
                self.assertEqual(people_items[0]["style_label"], "low poly ps2")
                self.assertEqual(len(style_items), 1)
                self.assertEqual(style_items[0]["kind"], "style")

                # 4. GET /api/channels/knightcore returns styles & visual_style_presets
                st_ch, body_ch = _http_json(f"{base_url}/api/channels/knightcore", headers=hdrs)
                self.assertEqual(st_ch, 200, body_ch)
                self.assertEqual(len(body_ch["styles"]), 1)
                self.assertEqual(
                    [p["id"] for p in body_ch["visual_style_presets"]],
                    ["photorealistic", "low_poly_ps2", "claymation"],
                )

                # 5. POST /api/channels/knightcore/clips/compile: K=1 style-ref-only is valid & auto-triggers Base Zero-LoRA!
                st_sref, body_sref = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [style_items[0]],
                        "situation": "An empty arcade corridor bathed in CRT glow.",
                        "verbatim": True,
                        "render_profile": "realism_30step",
                        "steps": 20,
                    },
                )
                self.assertEqual(st_sref, 200, body_sref)
                self.assertEqual(body_sref["render_profile"]["profile_id"], "base_20step")
                self.assertFalse(body_sref["render_profile"]["use_realism_lora"])
                self.assertTrue(body_sref["visual_style"]["triggered_by_style_ref"])
                self.assertIn("attribute_transfer -", body_sref["clip"]["prompt"])
                self.assertNotIn("r34l1sm", body_sref["clip"]["prompt"].lower())

                # 6. FS-046 §2.2: character references default to fully_preserved + ref_image_size="max"
                #    under stylized channels, while explicit manual retention_mode="partially_preserved" downgrade works cleanly!
                st_match, body_match = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [people_items[0]],
                        "situation": "<Subject 1> waves a sword.",
                        "verbatim": True,
                        "visual_style": "low_poly_ps2",
                        "render_profile": "realism_30step",
                    },
                )
                self.assertEqual(st_match, 200, body_match)
                self.assertEqual(body_match["ref_image_size"], "max")
                self.assertIn("fully_preserved -", body_match["clip"]["prompt"])

                st_mismatch, body_mismatch = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [people_items[0]],
                        "situation": "<Subject 1> waves a sword.",
                        "verbatim": True,
                        "visual_style": "claymation",
                        "render_profile": "realism_30step",
                    },
                )
                self.assertEqual(st_mismatch, 200, body_mismatch)
                self.assertEqual(body_mismatch["ref_image_size"], "max")
                self.assertIn("fully_preserved -", body_mismatch["clip"]["prompt"])

                st_manual_partial, body_manual_partial = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [{**people_items[0], "retention_mode": "partially_preserved"}],
                        "situation": "<Subject 1> waves a sword.",
                        "verbatim": True,
                        "visual_style": "claymation",
                        "render_profile": "realism_30step",
                    },
                )
                self.assertEqual(st_manual_partial, 200, body_manual_partial)
                self.assertIn("partially_preserved -", body_manual_partial["clip"]["prompt"])

                # 7. Combined 1..9 visual cap enforced with Style Reference (9 people + 1 style = 10 -> HTTP 400)
                nine_people = [
                    {
                        "id": f"refs/people/p{i}.png",
                        "name": f"p{i}.png",
                        "kind": "person",
                        "category": "people",
                        "object_path": f"refs/people/p{i}.png",
                    }
                    for i in range(9)
                ]
                st_over, body_over = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": nine_people + [style_items[0]],
                        "situation": "Too many visual references.",
                        "verbatim": True,
                    },
                )
                self.assertEqual(st_over, 400, body_over)

                # 8. Channel settings persist default_visual_style & base_steps
                st_set, body_set = _http_json(
                    f"{base_url}/api/channels/knightcore/settings",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "default_visual_style": "claymation",
                        "base_steps": 20,
                        "profile_id": "base_20step",
                        "steps": 20,
                    },
                )
                self.assertEqual(st_set, 200, body_set)
                self.assertEqual(body_set["channel_manifest"]["default_visual_style"]["preset"], "claymation")
                self.assertEqual(body_set["channel_manifest"]["base_steps"], 20)
                self.assertEqual(body_set["sticky_render_profile"]["profile_id"], "base_20step")
                self.assertEqual(body_set["sticky_render_profile"]["steps"], 20)

                # 9. Move style ref to assets and delete it cleanly
                st_mv, body_mv = _http_json(
                    f"{base_url}/api/files/{urllib.parse.quote(style_items[0]['id'], safe='')}/move",
                    method="POST",
                    headers=hdrs,
                    payload={"target_category": "assets", "target_subfolder": "props"},
                )
                self.assertEqual(st_mv, 200, body_mv)
                self.assertTrue(body_mv["file"]["object_path"].startswith("refs/assets/props/"))
            finally:
                server.stop()

    def test_07_colab_zero_lora_truthfulness_and_notebooks(self) -> None:
        """Colab staging, batch queue metadata (0 get_json), and real AST/namespace execution of all 3 notebooks."""
        from platodoom.batch_queue import inspect_queues_demand
        from platodoom.films_colab import build_configured_episode_notebook_dict

        # 1. Verify all 3 tracked notebooks parse cleanly, have empty outputs, and leak zero secrets
        for nb_name in (
            "MiniMax_H3_Episode_Engine.ipynb",
            "MiniMax_H3_Episode_Batch.ipynb",
            "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        ):
            nb = _load_notebook(nb_name)
            for idx, cell in enumerate(nb.get("cells") or []):
                if cell.get("cell_type") != "code":
                    continue
                self.assertEqual(cell.get("outputs") or [], [], f"{nb_name} cell {idx} must have empty outputs")
                src = "".join(cell.get("source") or [])
                ast.parse(src)
                self.assertNotIn("AIzaSy", src)
                self.assertNotIn("ya29.", src)

        # 2. build_configured_episode_notebook_dict stamps Base 20-step cleanly (NO 0.0 -> 0.75 falsy trap!)
        nb_base20, prof_base20, _, _ = build_configured_episode_notebook_dict(
            episode_id="ep_ps2_20",
            channel_id="knightcore",
            render_profile="base_20step",
            gcs_bucket="test-bucket",
        )
        self.assertEqual(prof_base20["profile_id"], "base_20step")
        cell1_src = "".join(nb_base20["cells"][1]["source"])
        cell5_src = "".join(nb_base20["cells"][5]["source"])
        self.assertIn('EPISODE_ID = "ep_ps2_20"', cell1_src)
        self.assertIn("USE_REALISM_LORA = False", cell1_src)
        self.assertIn("PRODUCTION_STEPS = 20", cell5_src)
        self.assertIn("REALISM_LORA_STRENGTH = 0", cell5_src)
        self.assertNotIn("REALISM_LORA_STRENGTH = 0.75", cell5_src)

        # 3. Execute MiniMax_H3_Episode_Engine.ipynb Cell 1 & Cell 5 logic directly
        eng_nb = _load_notebook("MiniMax_H3_Episode_Engine.ipynb")
        eng_c1 = "".join(eng_nb["cells"][1]["source"])
        eng_c3 = "".join(eng_nb["cells"][3]["source"])
        eng_c4 = "".join(eng_nb["cells"][4]["source"])
        eng_c5 = "".join(eng_nb["cells"][5]["source"])

        # Cell 3 must discover episode.json BEFORE conditional Realism LoRA enqueue/download!
        self.assertIn("discover_episode_on_gcs", eng_c3)
        self.assertIn("files_to_fetch.append((REALISM_LORA_REPO", eng_c3)
        self.assertLess(
            eng_c3.index("discover_episode_on_gcs"),
            eng_c3.index("files_to_fetch.append((REALISM_LORA_REPO"),
            "Episode Engine Cell 3 must discover episode.json before Realism LoRA download",
        )
        self.assertIn("MiniMaxH3SigmaShift", eng_c4)
        self.assertIn("refs/styles/", eng_c1)

        c1_ns = _extract_defs_from_cell(
            eng_c1,
            ["resolve_episode_render_flags"],
            {"USE_REALISM_LORA": True, "PRODUCTION_STEPS": 30, "REALISM_LORA_STRENGTH": 0.75, "re": re},
        )
        # Manifest with base_20step overrides notebook defaults cleanly (no 0.0 -> 0.75 coercion!)
        flags_20 = c1_ns["resolve_episode_render_flags"](
            {
                "visual_style": {"preset": "low_poly_ps2", "is_stylized": True},
                "render_profile": {
                    "profile_id": "base_20step",
                    "workflow_mode": "final_base_zero_lora",
                    "use_realism_lora": False,
                    "realism_lora_strength": 0.0,
                    "steps": 20,
                    "shift_video": 12.0,
                    "shift_audio": 3.0,
                },
                "ref_image_size": "max",
            }
        )
        self.assertFalse(flags_20["use_realism_lora"])
        self.assertEqual(flags_20["realism_lora_strength"], 0.0)
        self.assertEqual(flags_20["steps"], 20)
        self.assertEqual(flags_20["ref_image_size"], "max")

        eng_downloads: List[Tuple[str, str, str]] = []

        def fake_eng_download(repo: str, filename: str, rel: str) -> str:
            eng_downloads.append((repo, filename, rel))
            return f"/tmp/{filename}"

        c5_ns = _extract_defs_from_cell(
            eng_c5,
            ["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_realism_production_graph"],
            {
                "os": os,
                "re": re,
                "Path": Path,
                "MAX_VOICE_REFS_PER_CLIP": 3,
                "MAX_MIXED_REFS_PER_CLIP": 12,
                "ACTIVE_PRECISION": "bf16",
                "DIFFUSION_FILES": {"bf16": "diffusion_models/h3_bf16.safetensors"},
                "TEXT_ENCODER_FILE": "text_encoders/minimax_te.safetensors",
                "VIDEO_VAE_FILE": "vae/video_vae.safetensors",
                "AUDIO_VAE_FILE": "vae/audio_vae.safetensors",
                "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
                "REALISM_LORA_FILENAME": "h3-realism-people-t2v-i2v-r2v.safetensors",
                "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
                "download_hf_weight": fake_eng_download,
            },
        )
        graph_zero = c5_ns["build_realism_production_graph"](
            prompt="r34l1sm <Subject 1> stands in a PS2 arcade.",
            ref_image_names=["ref_01.png"],
            width=768,
            height=1344,
            num_frames=124,
            seed=42,
            steps=flags_20["steps"],
            realism_strength=flags_20["realism_lora_strength"],
            video_crf=19.0,
            clip_label="clip_01",
            use_realism_lora=flags_20["use_realism_lora"],
            ref_image_size=flags_20["ref_image_size"],
            shift_video=flags_20["shift_video"],
            shift_audio=flags_20["shift_audio"],
        )
        self.assertEqual(len(eng_downloads), 0)
        class_types = [n.get("class_type") for n in graph_zero.values()]
        self.assertNotIn("LoraLoaderModelOnly", class_types)
        self.assertEqual(graph_zero["18"]["class_type"], "MiniMaxH3SigmaShift")
        self.assertEqual(graph_zero["18"]["inputs"]["shift_video"], 12.0)
        self.assertEqual(graph_zero["18"]["inputs"]["shift_audio"], 3.0)
        self.assertEqual(graph_zero["7"]["inputs"]["model"], ["18", 0])
        self.assertEqual(graph_zero["8"]["inputs"]["sampler_name"], "res_multistep")
        self.assertEqual(graph_zero["9"]["inputs"]["steps"], 20)
        self.assertEqual(graph_zero["9"]["inputs"]["scheduler"], "beta")
        self.assertNotIn("r34l1sm", graph_zero["6"]["inputs"]["prompt"].lower())
        self.assertEqual(graph_zero["6"]["inputs"]["ref_image_size"], "max")

        # Photorealistic realism_30step graph still mounts LoraLoaderModelOnly @ 0.75
        graph_real = c5_ns["build_realism_production_graph"](
            prompt="<Subject 1> stands in a cafe.",
            ref_image_names=["ref_01.png"],
            width=768,
            height=1344,
            num_frames=124,
            seed=42,
            steps=30,
            realism_strength=0.75,
            video_crf=19.0,
            clip_label="clip_01",
            use_realism_lora=True,
            ref_image_size="match",
        )
        self.assertEqual(len(eng_downloads), 1)
        self.assertEqual(graph_real["17"]["class_type"], "LoraLoaderModelOnly")
        self.assertEqual(graph_real["17"]["inputs"]["strength_model"], 0.75)
        self.assertEqual(graph_real["9"]["inputs"]["steps"], 30)
        self.assertIn("r34l1sm", graph_real["6"]["inputs"]["prompt"].lower())

        # 4. Batch queue demand metadata (0 get_json calls!) + MiniMax_H3_Episode_Batch.ipynb lazy LoRA download
        fake_gcs = _FakeGCSClient(bucket="test-bucket")
        fake_gcs.put_json(
            "queue/episodes/20261223T153000Z_bj_ps2.json",
            {"job_id": "bj_ps2", "render_profile": {"profile_id": "base_20step"}},
            custom_metadata={
                "bj_id": "bj_ps2",
                "bj_kind": "episodes",
                "bj_state": "queued",
                "bj_channel": "knightcore",
                "bj_target": "ep_ps2_20",
                "bj_profile": "base_20step",
                "bj_source": "studio",
            },
        )
        get_json_before = fake_gcs.get_json_calls
        demand1 = inspect_queues_demand(fake_gcs)
        self.assertEqual(fake_gcs.get_json_calls - get_json_before, 0)
        self.assertFalse(demand1["episodes"]["needs_realism_lora"])

        # Adding a photorealistic job flips needs_realism_lora -> True with 0 get_json calls
        fake_gcs.put_json(
            "queue/episodes/20261223T153100Z_bj_real.json",
            {"job_id": "bj_real", "render_profile": {"profile_id": "realism_30step"}},
            custom_metadata={
                "bj_id": "bj_real",
                "bj_kind": "episodes",
                "bj_state": "queued",
                "bj_channel": "knightcore",
                "bj_target": "ep_real_30",
                "bj_profile": "realism_30step",
                "bj_source": "website",
            },
        )
        get_json_before2 = fake_gcs.get_json_calls
        demand2 = inspect_queues_demand(fake_gcs)
        self.assertEqual(fake_gcs.get_json_calls - get_json_before2, 0)
        self.assertTrue(demand2["episodes"]["needs_realism_lora"])

        # Execute Batch Notebook Cell 5 3-way dispatch + lazy Realism LoRA download
        batch_nb = _load_notebook("MiniMax_H3_Episode_Batch.ipynb")
        batch_c3 = "".join(batch_nb["cells"][3]["source"])
        batch_c5 = "".join(batch_nb["cells"][5]["source"])
        self.assertIn("NEED_REALISM_AT_BOOT", batch_c3)
        self.assertIn("download_hf_weight", batch_c3)

        download_calls: List[Tuple[str, str, str]] = []

        def fake_batch_download(repo: str, filename: str, rel: str) -> str:
            download_calls.append((repo, filename, rel))
            return f"/tmp/{filename}"

        b5_ns = _extract_defs_from_cell(
            batch_c5,
            ["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt", "build_episode_clip_graph"],
            {
                "os": os,
                "re": re,
                "Path": Path,
                "ACTIVE_PRECISION": "bf16",
                "DIFFUSION_FILES": {"bf16": "diffusion_models/h3_bf16.safetensors"},
                "TEXT_ENCODER_FILE": "text_encoders/minimax_te.safetensors",
                "VIDEO_VAE_FILE": "vae/video_vae.safetensors",
                "AUDIO_VAE_FILE": "vae/audio_vae.safetensors",
                "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
                "REALISM_LORA_FILENAME": "h3-realism-people-t2v-i2v-r2v.safetensors",
                "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
                "TURBO8_LORA_REPO": "lightx2v/Minimax-h3-Turbo",
                "TURBO8_LORA_FILENAME": "minimax-h3-turbo-v1.1.safetensors",
                "TURBO8_LORA_REL": "loras/minimax-h3-turbo-v1.1.safetensors",
                "download_hf_weight": fake_batch_download,
            },
        )
        # First job: stylized base_20step -> 0 Realism downloads, 0 LoraLoaderModelOnly
        g_b20 = b5_ns["build_episode_clip_graph"](
            prompt="r34l1sm <Subject 1> jumps over a low-poly barrel.",
            ref_image_names=["ref_01.png"],
            ref_audio_names=[],
            width=768,
            height=1344,
            num_frames=124,
            seed=101,
            use_turbo=False,
            steps=20,
            realism_strength=0.0,
            video_crf=19.0,
            clip_label="clip_01",
            use_realism_lora=False,
            ref_image_size="max",
            shift_video=12.0,
            shift_audio=3.0,
        )
        self.assertEqual(len(download_calls), 0)
        self.assertNotIn("LoraLoaderModelOnly", [n["class_type"] for n in g_b20.values()])
        self.assertEqual(g_b20["9"]["inputs"]["steps"], 20)
        self.assertEqual(g_b20["8"]["inputs"]["sampler_name"], "res_multistep")
        self.assertEqual(g_b20["9"]["inputs"]["scheduler"], "beta")
        self.assertEqual(g_b20["18"]["class_type"], "MiniMaxH3SigmaShift")
        self.assertEqual(g_b20["6"]["inputs"]["ref_image_size"], "max")
        self.assertNotIn("r34l1sm", g_b20["6"]["inputs"]["prompt"].lower())

        # Second job in same warm VM: photorealistic realism_30step -> triggers lazy download once!
        g_breal = b5_ns["build_episode_clip_graph"](
            prompt="<Subject 1> walks down the street.",
            ref_image_names=["ref_01.png"],
            ref_audio_names=[],
            width=768,
            height=1344,
            num_frames=124,
            seed=102,
            use_turbo=False,
            steps=30,
            realism_strength=0.75,
            video_crf=19.0,
            clip_label="clip_02",
            use_realism_lora=True,
            ref_image_size="match",
        )
        self.assertEqual(len(download_calls), 1)
        self.assertEqual(download_calls[0][0], "fal/MiniMax-H3-Realism-People-LoRA")
        self.assertEqual(g_breal["17"]["class_type"], "LoraLoaderModelOnly")
        self.assertEqual(g_breal["17"]["inputs"]["strength_model"], 0.75)
        self.assertIn("r34l1sm", g_breal["6"]["inputs"]["prompt"].lower())

        # 5. Turbo8 notebook supports refs/styles/ and manifest ref_image_size
        turbo_nb = _load_notebook("MiniMax_H3_Prompt_Lab_Turbo8.ipynb")
        turbo_c1 = "".join(turbo_nb["cells"][1]["source"])
        turbo_c5 = "".join(turbo_nb["cells"][5]["source"])
        self.assertIn("refs/styles/", turbo_c1)
        self.assertIn("ref_image_size", turbo_c5)

    def test_11_style_state_persistence_set_provenance_and_ref_image_size_regression(self) -> None:
        from platodoom.channels import ChannelGCSStore
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsLocalServer, _render_studio_html
        from platodoom.visual_styles import resolve_ref_image_size, resolve_visual_style

        # 1. FS-046 §2.2: character-bearing episodes default to "max" (capped <= 1536 px);
        #    non-character set-only episodes preserve raw-set -> "match", stylized-set -> "max"
        ps2_style = resolve_visual_style(episode_style="low_poly_ps2")
        stylized_p1 = {"kind": "person", "provenance": "stylized", "style_label": "low poly"}
        stylized_p2 = {"kind": "person", "provenance": "stylized", "style_label": "low poly"}
        raw_set = {"kind": "set", "provenance": "raw_photo", "style_label": ""}
        stylized_set = {"kind": "set", "provenance": "stylized", "style_label": "low poly"}
        self.assertEqual(
            resolve_ref_image_size([raw_set], is_stylized=True, visual_style=ps2_style),
            "match",
        )
        self.assertEqual(
            resolve_ref_image_size([stylized_p1, stylized_p2, raw_set], is_stylized=True, visual_style=ps2_style),
            "max",
        )
        self.assertEqual(
            resolve_ref_image_size([stylized_p1, stylized_p2, stylized_set], is_stylized=True, visual_style=ps2_style),
            "max",
        )

        # 2. Live HTTP: set upload persists stylized provenance, listing returns it, and single-clip compile honors it
        from platodoom.films import _SESSION_COOKIE_NAME

        with tempfile.TemporaryDirectory() as td:
            env = {
                **os.environ,
                "PLATODOOM_HOME": td,
                "PLATODOOM_GCS_BUCKET": "test-fs028-set-prov",
            }
            fake_gcs = _FakeGCSClient(bucket="test-fs028-set-prov")
            fake_store = ChannelGCSStore(fake_gcs, env=env)
            captured_prompts: List[str] = []

            def fake_agy(prompt, schema, timeout_sec, mode, clip_index):
                captured_prompts.append(str(prompt))
                return {
                    "clip": {
                        "clip_index": clip_index,
                        "num_frames": 124,
                        "subject_definitions": [
                            "<Subject 1> is the low-poly character in <Picture 1>.",
                            "<Subject 2> is the low-poly gym environment in <Picture 2>.",
                        ],
                        "summary": "A low-poly PS2 3D cutscene of <Subject 1> lifting weights inside <Subject 2>.",
                        "retention_analysis": [
                            "<Subject 1> (appears in [Shot 1]): fully_preserved - retains stylized low-poly character.",
                            "<Subject 2> (appears in [Shot 1]): fully_preserved - retains stylized low-poly gym set.",
                        ],
                        "style_opening": "Early-2000s PlayStation 2 low-poly 3D CG cutscene with faceted meshes.",
                        "detailed_description": "[Shot 1] <Subject 1> curls faceted dumbbells inside <Subject 2>.",
                        "overall_soundscape": "Arcade gym clinks and low-fi ambience.",
                    }
                }

            srv = FilmsLocalServer(port=0, env=env, agy_runner_fn=fake_agy)
            srv._gcs_store = fake_gcs
            srv._channel_store = fake_store
            srv._get_gcs_store = lambda: fake_gcs
            srv._get_channel_store = lambda: fake_store
            srv._get_gcs_status = lambda probe_remote=False: {
                "ready": True,
                "bucket": "test-fs028-set-prov",
                "configured": True,
                "message": "GCS ready (test fake)",
            }
            srv.start()
            try:
                base = f"http://127.0.0.1:{srv.port}"
                hdrs = {
                    "X-Platodoom-CSRF": srv.csrf_token,
                    "Cookie": f"{_SESSION_COOKIE_NAME}={srv.session_cookie_token}",
                }

                # Upload stylized person + stylized set
                st_p, body_p = _http_json(
                    f"{base}/api/files/upload",
                    method="POST",
                    headers={
                        **hdrs,
                        "Content-Type": "image/png",
                        "X-Platodoom-Category": "people",
                        "X-Platodoom-Filename": "ps2me.png",
                        "X-Platodoom-Upload-As-Is": "true",
                        "X-Platodoom-Provenance": "stylized",
                        "X-Platodoom-Style-Label": "low poly",
                    },
                    raw_body=TINY_PNG_BYTES,
                )
                self.assertEqual(st_p, 200, body_p)

                st_s, body_s = _http_json(
                    f"{base}/api/channels/knightcore/sets/upload",
                    method="POST",
                    headers={
                        **hdrs,
                        "Content-Type": "image/png",
                        "X-Platodoom-Filename": "ps2gym.png",
                        "X-Platodoom-Provenance": "stylized",
                        "X-Platodoom-Already-Stylized": "true",
                        "X-Platodoom-Style-Label": "low poly",
                    },
                    raw_body=TINY_PNG_BYTES,
                )
                self.assertEqual(st_s, 200, body_s)
                self.assertEqual(body_s["provenance"], "stylized")
                self.assertTrue(body_s["already_stylized"])
                self.assertEqual(body_s["style_label"], "low poly")

                # Channel pack listing surfaces set provenance cleanly
                st_ch, body_ch = _http_json(f"{base}/api/channels/knightcore", headers=hdrs)
                self.assertEqual(st_ch, 200, body_ch)
                listed_set = next(s for s in body_ch["sets"] if s["name"] == "ps2gym.png")
                self.assertEqual(listed_set["provenance"], "stylized")
                self.assertTrue(listed_set["already_stylized"])
                self.assertEqual(listed_set["style_label"], "low poly")

                # Compile custom clip with stylized person + stylized set under low_poly_ps2 -> ref_image_size="max" + ALREADY STYLIZED on both
                st_c, body_c = _http_json(
                    f"{base}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [
                            {**body_p["file"], "kind": "person", "retention_mode": "auto"},
                            {**listed_set, "kind": "set", "retention_mode": "auto"},
                        ],
                        "situation": "<Subject 1> does dumbbell curls inside <Subject 2>.",
                        "visual_style": {"preset": "low_poly_ps2"},
                        "render_profile": "turbo_8step",
                        "compiler_backend": "agy-local",
                    },
                )
                self.assertEqual(st_c, 200, body_c)
                self.assertEqual(body_c["ref_image_size"], "max")
                self.assertIn("[ALREADY STYLIZED matching target style]", captured_prompts[-1])
                self.assertEqual(captured_prompts[-1].count("[ALREADY STYLIZED matching target style]"), 2)
                self.assertNotIn("Photorealistic live-action default", captured_prompts[-1])
            finally:
                srv.stop()

        # 3. Rendered Studio UI HTML & JS syntax check + key anti-reset / mismatch hooks
        html = _render_studio_html("test-csrf-token", 8765)
        self.assertIn('id="kcStyleMismatchBanner"', html)
        self.assertIn('id="kcStyleMismatchApplyBtn"', html)
        self.assertIn('id="kcSetStylizedCheck"', html)
        self.assertIn('id="kcSetStyleLabelInput"', html)
        self.assertIn("visualStyleTouched", html)
        self.assertIn("shouldResetEpisodeStyle", html)
        self.assertIn("inferSuggestedStyleFromRefsJS", html)
        self.assertIn("renderStyleMismatchBannerJS", html)
        self.assertIn(".prov-toggle-btn.keep,", html)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertTrue(scripts)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write("\n".join(scripts))
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, f"Studio JS syntax error:\n{proc.stderr}")
        finally:
            try:
                os.unlink(js_path)
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main()
