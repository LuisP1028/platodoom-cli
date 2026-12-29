"""
Comprehensive FS-038 Part 1 Verification Suite:
  - EC-01: Non-canonical reference slot integrity (0 keyframes) across ALL 4 compiler paths
  - EC-02: Multi-clip custom draft top-level `assets` normalization & Single-Clip Re-Roll isolation
  - EC-03: Full & Verbatim Episode Compile safety with unselected (`selected=False`) library items
  - EC-04: Fail-fast semantic & cross-section validators (no silent retention masking,
           person "location environment" guard, INVALID_SPEAKER_SLOT_KIND, LLM GHOST_REFERENCE_IMAGE)
  - EC-05 / EC-06 / EC-07: Chained-clip camera inheritance, overlap-aligned sampled-window timeline
           (`[1.42s, 5.38s|10.33s|14.58s]`), anti-teleport guidance, and shared chain-root seed sync
  - EC-10: Honest underlying-provenance `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` physics advisory
           (never suppressed by `Keep as-is` / `provenance_override="stylized"`)
  - §2.4 #2: Start-Frame scale/identity continuity & anti-"studio-like space" soundscape guidance
  - EC-12: Stray `[cite: ...]` visual style sanitization + byte-for-byte Python/JS signature parity
  - Embedded Local Studio SPA JS contract parity (`node --check` + Node runtime execution)
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient


def _make_ref(
    name: str,
    *,
    kind: str = "person",
    slot: int = 1,
    provenance: str = "raw_photo",
    style_label: str = "",
    provenance_override: Optional[str] = None,
    keep_as_is: Optional[bool] = None,
    retention_mode: Optional[str] = None,
    frame_role: str = "reference",
    keyframe_time_sec: Optional[float] = None,
    selected: Optional[bool] = None,
    set_id: Optional[str] = None,
    item_id: Optional[str] = None,
) -> Dict[str, Any]:
    from platodoom.gcs_storage import encode_object_id

    if kind == "person":
        obj_path = f"refs/people/{name}"
        cat = "people"
    elif kind == "style":
        obj_path = f"refs/styles/{name}"
        cat = "styles"
    elif kind == "set":
        obj_path = f"channels/red-blue-surrealism/sets/{name}"
        cat = "sets"
    else:
        sub = {"weapon": "weapons", "vehicle": "vehicles"}.get(kind, "props")
        obj_path = f"refs/assets/{sub}/{name}"
        cat = "assets"
    fid = encode_object_id(obj_path)
    out: Dict[str, Any] = {
        "picture_slot": slot,
        "id": fid,
        "drive_file_id": fid,
        "name": name,
        "drive_name": name,
        "label": Path(name).stem.replace("_", " "),
        "kind": kind,
        "category": cat,
        "object_path": obj_path,
        "gcs_uri": f"gs://test-platodoom-bucket/{obj_path}",
        "drive_rel_path": obj_path,
        "provenance": provenance,
        "already_stylized": provenance == "stylized",
        "style_label": style_label,
        "frame_role": frame_role,
        "keyframe_time_sec": keyframe_time_sec,
    }
    if kind in ("weapon", "prop", "vehicle"):
        out["asset_subfolder"] = {"weapon": "weapons", "vehicle": "vehicles"}.get(kind, "props")
        out["asset_label"] = out["label"]
        out["item_id"] = item_id or f"item_{slot}"
    elif kind == "set":
        out["set_id"] = set_id or f"set_{slot}"
    elif kind == "style":
        out["style_id"] = f"style_{slot}"
    if provenance_override is not None:
        out["provenance_override"] = provenance_override
    if keep_as_is is not None:
        out["keep_as_is"] = keep_as_is
    if retention_mode is not None:
        out["retention_mode"] = retention_mode
    if selected is not None:
        out["selected"] = selected
    return out


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Optional[Any] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    hdrs = dict(headers or {})
    data: Optional[bytes] = None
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


def _slot_honoring_llm_factory(captured: Optional[List[str]] = None):
    """
    Deterministic mock LLM that reads the exact `<Subject s> (bound to <Picture k>): <kind>`
    and `<Picture k> [PINNED ... FRAME]` bindings & `LOCKED retention_analysis marker` directives
    from the compiler prompt and emits strictly aligned 6-section JSON tagging each slot with
    its exact kind so any post-LLM slot swap or inversion fails immediately!
    """

    def _build_clip_from_prompt(prompt: str, clip_index: int = 1, num_frames: int = 124) -> Dict[str, Any]:
        subj_defs: List[str] = []
        ret_lines: List[str] = []
        tags_for_scene: List[str] = []
        for line in prompt.splitlines():
            m_kf = re.search(
                r"<Picture\s+(\d+)>\s*\[PINNED\s+(START|MIDDLE|END)\s+FRAME[^\]]*\].*?LOCKED retention_analysis marker:\s*`([a-z_]+)`",
                line,
            )
            if m_kf:
                pk = int(m_kf.group(1))
                role_lbl = m_kf.group(2).upper()
                mk = m_kf.group(3)
                if role_lbl == "START":
                    subj_defs.append(f"<Picture {pk}> is the first frame of [Shot 1], establishing the opening scene.")
                    ret_lines.append(f"<Picture {pk}> ([Shot 1] first frame): {mk} - locks opening frame.")
                    tags_for_scene.append(f"the shot begins from <Picture {pk}>")
                elif role_lbl == "MIDDLE":
                    subj_defs.append(f"<Picture {pk}> is the keyframe of [Shot 1], anchoring mid-clip framing.")
                    ret_lines.append(f"<Picture {pk}> ([Shot 1] keyframe): {mk} - locks mid keyframe.")
                    tags_for_scene.append(f"the shot's keyframe corresponds to <Picture {pk}>")
                else:
                    subj_defs.append(f"<Picture {pk}> is the last frame of [Shot 1], establishing final framing.")
                    ret_lines.append(f"<Picture {pk}> ([Shot 1] last frame): {mk} - locks closing frame.")
                    tags_for_scene.append(f"the shot ends on <Picture {pk}>")
                continue

            m_sub = re.search(
                r"<Subject\s+(\d+)>\s*\(bound to\s*<Picture\s+(\d+)>\):\s*(.*?)\s*\[LOCKED retention_analysis marker:\s*`([a-z_]+)`",
                line,
            )
            if m_sub:
                ss = int(m_sub.group(1))
                pk = int(m_sub.group(2))
                raw_desc = m_sub.group(3).strip().lower()
                mk = m_sub.group(4)
                if raw_desc.startswith("style reference"):
                    kind = "style"
                elif raw_desc.startswith("set"):
                    kind = "set"
                elif raw_desc.startswith("weapon"):
                    kind = "weapon"
                elif raw_desc.startswith("prop"):
                    kind = "prop"
                elif raw_desc.startswith("vehicle"):
                    kind = "vehicle"
                else:
                    kind = "person"

                if kind == "person":
                    subj_defs.append(f"<Subject {ss}> is the character [role=person orig={ss}] from <Picture {pk}>.")
                    ret_lines.append(f"<Subject {ss}> (appears in [Shot 1]): {mk} - preserves character slot {ss} visual identity.")
                    tags_for_scene.append(f"<Subject {ss}> [kind=person]")
                elif kind == "set":
                    subj_defs.append(f"<Subject {ss}> is the setting [role=set orig={ss}] from <Picture {pk}>.")
                    ret_lines.append(f"<Subject {ss}> (appears in [Shot 1]): {mk} - preserves set slot {ss} spatial layout.")
                    tags_for_scene.append(f"inside <Subject {ss}> [kind=set]")
                elif kind == "style":
                    subj_defs.append(f"<Subject {ss}> is the visual style [role=style orig={ss}] from <Picture {pk}>.")
                    ret_lines.append(f"<Subject {ss}> (appears in [Shot 1]): {mk} - transfers style slot {ss} rendering treatment.")
                    tags_for_scene.append(f"styled via <Subject {ss}> [kind=style]")
                else:
                    subj_defs.append(f"<Subject {ss}> is the {kind} [role={kind} orig={ss}] from <Picture {pk}>.")
                    ret_lines.append(f"<Subject {ss}> (appears in [Shot 1]): {mk} - retains {kind} slot {ss} design.")
                    tags_for_scene.append(f"with <Subject {ss}> [kind={kind}]")

        joined_tags = ", ".join(tags_for_scene) or "<Subject 1>"
        return {
            "clip_index": clip_index,
            "num_frames": num_frames,
            "subject_definitions": subj_defs,
            "summary": f"Scene featuring {joined_tags}.",
            "retention_analysis": ret_lines,
            "style_opening": "Atmospheric cinematic scene with coherent lighting and texture.",
            "detailed_description": f"[Shot 1] Continuous motion framing {joined_tags} cleanly across the space.",
            "overall_soundscape": "Low room ambience and natural footsteps on concrete.",
        }

    def _runner(prompt: str, **kwargs: Any) -> Dict[str, Any]:
        if captured is not None:
            captured.append(prompt)
        mode = kwargs.get("mode", "single_clip")
        c_idx = int(kwargs.get("clip_index") or 1)
        m_nf = re.search(r"(\d+)f\s+preset|(\d+)f\s*/", prompt)
        nf = int(m_nf.group(1) or m_nf.group(2)) if m_nf else 124
        clip_obj = _build_clip_from_prompt(prompt, clip_index=c_idx, num_frames=nf)
        if mode in ("single_clip", "reroll"):
            return {"clip": clip_obj}
        return {"premise_summary": "test", "clips": [clip_obj]}

    return _runner


class TestFS038Part1CompilerAndStudio(unittest.TestCase):
    # ------------------------------------------------------------------
    # EC-01: Non-Canonical Slot Integrity Matrix Across ALL 4 Compilers
    # ------------------------------------------------------------------
    def test_01_ec01_non_canonical_slot_matrix_all_4_compilers(self) -> None:
        from platodoom.channels import ChannelGCSStore, parse_ref2va_sections
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            compile_verbatim_episode,
            reroll_single_clip,
        )
        from platodoom.gemini_compiler import compile_website_custom_scene_submission

        orders: List[Tuple[str, List[Dict[str, Any]]]] = [
            (
                "person_person_set_person",
                [
                    _make_ref("me_suit.jpeg", kind="person", slot=1),
                    _make_ref("brit_ortho.jpeg", kind="person", slot=2),
                    _make_ref("IMG_2608.jpg", kind="set", slot=3, set_id="set_1"),
                    _make_ref("platodoom_angle.jpeg", kind="person", slot=4),
                ],
            ),
            (
                "set_person",
                [
                    _make_ref("alley_set.jpg", kind="set", slot=1, set_id="set_1"),
                    _make_ref("hero_alice.png", kind="person", slot=2),
                ],
            ),
            (
                "prop_person",
                [
                    _make_ref("neon_bat.png", kind="prop", slot=1, item_id="item_1"),
                    _make_ref("hero_alice.png", kind="person", slot=2),
                ],
            ),
            (
                "style_person",
                [
                    _make_ref("surreal_style.png", kind="style", slot=1),
                    _make_ref("hero_alice.png", kind="person", slot=2),
                ],
            ),
            (
                "person_set_prop",
                [
                    _make_ref("hero_alice.png", kind="person", slot=1),
                    _make_ref("alley_set.jpg", kind="set", slot=2, set_id="set_1"),
                    _make_ref("neon_bat.png", kind="prop", slot=3, item_id="item_1"),
                ],
            ),
            (
                "person_style_set",
                [
                    _make_ref("hero_alice.png", kind="person", slot=1),
                    _make_ref("surreal_style.png", kind="style", slot=2),
                    _make_ref("alley_set.jpg", kind="set", slot=3, set_id="set_1"),
                ],
            ),
        ]

        runner = _slot_honoring_llm_factory()

        for order_name, refs in orders:
            # 1a. Custom Clip Builder — agy-local LLM
            res_llm = compile_single_custom_clip(
                channel_id="red-blue-surrealism",
                visual_references=copy.deepcopy(refs),
                situation="Everyone meets in dramatic tension.",
                compiler_backend="agy-local",
                agy_runner_fn=runner,
            )
            clip_llm = res_llm["clip"]
            secs = parse_ref2va_sections(clip_llm["prompt"])
            self.assertEqual(len(clip_llm["references"]), len(refs), order_name)
            for idx, expected_ref in enumerate(refs, start=1):
                self.assertEqual(clip_llm["references"][idx - 1]["picture_slot"], idx, order_name)
                self.assertEqual(clip_llm["references"][idx - 1]["name"], expected_ref["name"], order_name)
                # Verify exact 1:1 `<Subject idx>` -> `<Picture idx>` AND exact kind/orig slot fidelity (zero swaps!)
                def_line = [
                    ln for ln in secs["subject_definitions"].splitlines()
                    if re.search(rf"<\s*Subject\s+{idx}\s*>", ln)
                ][0]
                self.assertIn(f"<Picture {idx}>", def_line, f"{order_name} slot {idx}: {def_line}")
                self.assertIn(f"[role={expected_ref['kind']} orig={idx}]", def_line, f"{order_name} slot {idx} swapped! {def_line}")
                self.assertIn(f"<Subject {idx}> [kind={expected_ref['kind']}]", secs["detailed_description"], order_name)

            # 1b. Custom Clip Builder — Verbatim
            res_verb = compile_single_custom_clip(
                channel_id="red-blue-surrealism",
                visual_references=copy.deepcopy(refs),
                situation="Everyone meets in dramatic tension.",
                raw_prompt="[Shot 1] " + " ".join(f"<Subject {i}>" for i in range(1, len(refs) + 1)) + " hold position.",
                verbatim=True,
            )
            secs_v = parse_ref2va_sections(res_verb["clip"]["prompt"])
            for idx, expected_ref in enumerate(refs, start=1):
                self.assertEqual(res_verb["clip"]["references"][idx - 1]["name"], expected_ref["name"], order_name)
                self.assertRegex(secs_v["subject_definitions"], rf"<Subject {idx}>.*<Picture {idx}>", order_name)

        # 2. Public + Create (`gemini_compiler.py`) with non-canonical `[person, person, set, person]`
        #    AND auto-costar insertion shifting a trailing `style` ref slot!
        fake_gcs = _FakeGCSClient()
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp, "PLATODOOM_FILMS_GCS_BUCKET": "test-platodoom-bucket"}
            store = ChannelGCSStore(fake_gcs, env=env)
            store.read_or_init_channel_manifest("red-blue-surrealism", env=env)
            for fname, prefix in (
                ("me_suit.jpeg", "refs/people"),
                ("brit_ortho.jpeg", "refs/people"),
                ("platodoom_angle.jpeg", "refs/people"),
                ("IMG_2608.jpg", "channels/red-blue-surrealism/sets"),
                ("surreal_style.png", "refs/styles"),
            ):
                fake_gcs.put_bytes(f"{prefix}/{fname}", TINY_PNG_BYTES, content_type="image/png")

            def _gemini_fn(system_prompt: str, user_prompt: str, **kwargs: Any) -> Dict[str, Any]:
                return runner(user_prompt, mode="single_clip", clip_index=1)

            web_refs = [
                _make_ref("me_suit.jpeg", kind="person", slot=1),
                _make_ref("brit_ortho.jpeg", kind="person", slot=2),
                _make_ref("IMG_2608.jpg", kind="set", slot=3, set_id="set_1"),
                _make_ref("platodoom_angle.jpeg", kind="person", slot=4),
            ]
            ep_web = compile_website_custom_scene_submission(
                store,
                {
                    "channel_id": "red-blue-surrealism",
                    "visual_references": web_refs,
                    "scenario": "<Subject 1> and <Subject 2> confront <Subject 4> at <Subject 3>.",
                    "num_frames": 124,
                },
                env=env,
                genai_client_fn=_gemini_fn,
            )
            web_clip = ep_web["clips"][0]
            self.assertEqual([r["name"] for r in web_clip["references"]], ["me_suit.jpeg", "brit_ortho.jpeg", "IMG_2608.jpg", "platodoom_angle.jpeg"])
            web_secs = parse_ref2va_sections(web_clip["prompt"])
            self.assertIn("<Subject 3> is the setting [role=set orig=3] from <Picture 3>.", web_secs["subject_definitions"])
            self.assertIn("<Subject 4> is the character [role=person orig=4] from <Picture 4>.", web_secs["subject_definitions"])
            # Top-level assets must contain ZERO clip-local fields!
            for cat in ("subjects", "items", "sets", "styles"):
                for a in ep_web["assets"][cat]:
                    for forbidden in ("picture_slot", "frame_role", "keyframe_time_sec"):
                        self.assertNotIn(forbidden, a)

            # Auto-costar + style ref slot shift: [person1, style_ref] with blank scenario on knightcore
            # inserts costar -> style shifts from slot 2 to <Subject 3>, and visual_style.prompt MUST cite <Subject 3>!
            store.read_or_init_channel_manifest("knightcore", env=env)
            ep_costar = compile_website_custom_scene_submission(
                store,
                {
                    "channel_id": "knightcore",
                    "visual_references": [
                        _make_ref("me_suit.jpeg", kind="person", slot=1),
                        _make_ref("surreal_style.png", kind="style", slot=2),
                    ],
                    "scenario": "",  # triggers select_website_auto_seed_and_costar
                    "rng_seed": 7,
                    "num_frames": 124,
                },
                env=env,
                genai_client_fn=_gemini_fn,
            )
            costar_refs = ep_costar["clips"][0]["references"]
            style_idx = next(i for i, r in enumerate(costar_refs, start=1) if r["kind"] == "style")
            self.assertIn(f"<Subject {style_idx}>", ep_costar["visual_style"]["prompt"])

        # 3. Single-Clip Re-Roll & 4. Full/Verbatim Episode Compile preserving non-canonical clip refs
        p_clip1 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=copy.deepcopy(orders[0][1]),
            situation="<Subject 1> and <Subject 2> face <Subject 4> across <Subject 3>.",
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        draft_ep = {
            "episode_id": "ep_fs38_ec01",
            "channel_id": "red-blue-surrealism",
            "episode_mode": "custom_clip_builder",
            "clip_count": 1,
            "assets": {
                "subjects": [orders[0][1][0], orders[0][1][1], orders[0][1][3]],
                "items": [],
                "sets": [orders[0][1][2]],
                "styles": [],
                "voices": [],
            },
            "clips": [p_clip1],
        }
        rr = reroll_single_clip(
            {"draft": draft_ep, "clip_index": 1, "instruction": "Tighter framing.", "backend": "agy-local"},
            agy_runner_fn=runner,
        )
        rr_secs = parse_ref2va_sections(rr["clip"]["prompt"])
        self.assertEqual([r["name"] for r in rr["clip"]["references"]], ["me_suit.jpeg", "brit_ortho.jpeg", "IMG_2608.jpg", "platodoom_angle.jpeg"])
        self.assertIn("<Subject 3> is the setting [role=set orig=3] from <Picture 3>.", rr_secs["subject_definitions"])
        self.assertIn("<Subject 4> is the character [role=person orig=4] from <Picture 4>.", rr_secs["subject_definitions"])

        # Episode compile & Verbatim episode compile with explicit non-canonical refs
        ep_verb = compile_verbatim_episode(
            {
                "channel_id": "red-blue-surrealism",
                "episode_mode": "custom_clip_builder",
                "clip_count": 1,
                "subjects": [orders[0][1][0], orders[0][1][1], orders[0][1][3]],
                "sets": [orders[0][1][2]],
                "clips": [
                    {
                        "clip_index": 1,
                        "references": copy.deepcopy(orders[0][1]),
                        "detailed_description": "[Shot 1] <Subject 1> and <Subject 2> confront <Subject 4> at <Subject 3>.",
                        "overall_soundscape": "Low hum.",
                    }
                ],
            }
        )
        self.assertEqual([r["name"] for r in ep_verb["clips"][0]["references"]], ["me_suit.jpeg", "brit_ortho.jpeg", "IMG_2608.jpg", "platodoom_angle.jpeg"])

        ep_full = compile_episode_prompts(
            {
                "channel_id": "red-blue-surrealism",
                "clip_count": 1,
                "subjects": [_make_ref("me_suit.jpeg", kind="person", slot=1)],
                "sets": [_make_ref("IMG_2608.jpg", kind="set", slot=1, set_id="set_1")],
                "premise": "Moody confrontation.",
            },
            agy_runner_fn=runner,
        )
        self.assertEqual([r["kind"] for r in ep_full["clips"][0]["references"]], ["person", "set"])

    # ------------------------------------------------------------------
    # EC-02: Multi-Clip Draft Assets Hygiene & Re-Roll Scenario / HTTP Isolation
    # ------------------------------------------------------------------
    def test_02_ec02_clean_assets_reroll_scenario_and_http_isolation(self) -> None:
        from platodoom.channels import ChannelGCSStore, parse_ref2va_sections, validate_episode_manifest
        from platodoom.episode_compiler import (
            _adapt_scenario_for_attached_refs,
            compile_single_custom_clip,
            reroll_single_clip,
        )
        from platodoom.films import FilmsLocalServer, _SESSION_COOKIE_NAME

        p1 = _make_ref("me_suit.jpeg", kind="person", slot=1)
        p2 = _make_ref("brit_ortho.jpeg", kind="person", slot=2)
        set1_start = _make_ref("IMG_2606.jpg", kind="set", slot=1, frame_role="start_frame", set_id="set_1")
        set2_poker = _make_ref("IMG_2608.jpg", kind="set", slot=3, set_id="set_1")  # deliberately duplicate set_1!
        p4_dealer = _make_ref("platodoom_angle.jpeg", kind="person", slot=4)

        clip2_refs = [
            {**copy.deepcopy(p1), "picture_slot": 1},
            {**copy.deepcopy(p2), "picture_slot": 2},
            {**copy.deepcopy(set2_poker), "picture_slot": 3},
            {**copy.deepcopy(p4_dealer), "picture_slot": 4},
        ]

        # 1. `_adapt_scenario_for_attached_refs` MUST preserve `<Subject 4>` & `Subject 4` when slot 3 is a `set`!
        adapted = _adapt_scenario_for_attached_refs(
            "<Subject 1> and <Subject 2> walk into <Subject 3> while Subject 4 deals cards.",
            clip2_refs,
            preserve_all_subject_slots=True,
        )
        self.assertIn("<Subject 4>", adapted)
        self.assertIn("<Subject 3>", adapted)
        self.assertNotIn("the other person", adapted)

        captured: List[str] = []
        runner = _slot_honoring_llm_factory(captured)

        c1 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[
                {**copy.deepcopy(set1_start), "picture_slot": 1},
                {**copy.deepcopy(p1), "picture_slot": 2},
                {**copy.deepcopy(p2), "picture_slot": 3},
            ],
            situation="Walking down the blue neon tunnel.",
            num_frames=124,
            seed=2097670040,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        c2 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=clip2_refs,
            situation="<Subject 1> and <Subject 2> confront <Subject 4> across <Subject 3>.",
            num_frames=243,
            clip_index=2,
            chain_from_previous=True,
            previous_clip=c1,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]

        # Polluted top-level assets (mirroring legacy bug with duplicate set_1 & picture_slot)
        dirty_manifest = {
            "episode_id": "ep_20261226042703_repro",
            "channel_id": "red-blue-surrealism",
            "episode_mode": "custom_clip_builder",
            "clip_count": 2,
            "assets": {
                "subjects": [p1, p2, p4_dealer],
                "items": [],
                "sets": [set1_start, set2_poker],  # both have set_id="set_1" and picture_slot!
                "styles": [],
                "voices": [],
            },
            "clips": [c1, c2],
        }
        val = validate_episode_manifest(dirty_manifest, strict_profile=True)
        self.assertEqual([s["set_id"] for s in val["assets"]["sets"]], ["set_1", "set_2"])
        for cat in ("subjects", "items", "sets", "styles"):
            for entry in val["assets"][cat]:
                for k in ("picture_slot", "frame_role", "keyframe_time_sec", "_middleTimeTouched", "selected"):
                    self.assertNotIn(k, entry)

        # 2. Single-Clip Re-Roll on Clip 2 binds strictly Clip 2's 4 slots even if LLM emits set_ids!
        captured.clear()

        def _reroll_with_override_keys(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            out = runner(prompt, **kwargs)
            out["clip"]["set_ids"] = ["set_1"]  # stale episode set_1 should NEVER hijack Clip 2's own refs!
            out["clip"]["subject_labels"] = ["me suit", "brit ortho"]
            return out

        rr = reroll_single_clip(
            {"draft": val, "clip_index": 2, "instruction": "Focus on the dealer's hands.", "backend": "agy-local"},
            agy_runner_fn=_reroll_with_override_keys,
        )
        self.assertIn("<Subject 4>", captured[0])
        self.assertNotIn("the other person", captured[0])
        self.assertEqual([r["name"] for r in rr["clip"]["references"]], ["me_suit.jpeg", "brit_ortho.jpeg", "IMG_2608.jpg", "platodoom_angle.jpeg"])
        rr_secs = parse_ref2va_sections(rr["clip"]["prompt"])
        self.assertIn("<Subject 3> is the setting [role=set orig=3] from <Picture 3>.", rr_secs["subject_definitions"])
        self.assertIn("<Subject 4> is the character [role=person orig=4] from <Picture 4>.", rr_secs["subject_definitions"])

        # 3. Live HTTP POST /api/channels/<cid>/reroll-clip MUST NOT inject unselected GCS assets when clip has refs
        fake_gcs = _FakeGCSClient()
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp, "PLATODOOM_FILMS_GCS_BUCKET": "test-platodoom-bucket"}
            store = ChannelGCSStore(fake_gcs, env=env)
            store.read_or_init_channel_manifest("red-blue-surrealism", env=env)
            fake_gcs.put_bytes("refs/assets/props/unselected_prop.png", TINY_PNG_BYTES, content_type="image/png")

            list_calls: List[str] = []
            orig_list = store.list_reference_files

            def _spy_list(*args: Any, **kwargs: Any) -> Any:
                list_calls.append(str(kwargs.get("category") or (args[0] if args else "")))
                return orig_list(*args, **kwargs)

            store.list_reference_files = _spy_list  # type: ignore[method-assign]

            server = FilmsLocalServer(port=0, env=env)
            server._gcs_store = fake_gcs
            server._channel_store = store
            server._agy_runner_fn = runner
            server._get_gcs_store = lambda: fake_gcs
            server._get_channel_store = lambda: store
            server._get_gcs_status = lambda probe_remote=False: {"ready": True, "bucket": "test-platodoom-bucket", "configured": True}
            server.start()
            try:
                hdrs = {
                    "X-Platodoom-CSRF": server.csrf_token,
                    "Cookie": f"{_SESSION_COOKIE_NAME}={server.session_cookie_token}",
                }
                st, body = _http_json(
                    f"http://127.0.0.1:{server.port}/api/channels/red-blue-surrealism/reroll-clip",
                    method="POST",
                    headers=hdrs,
                    payload={"draft": val, "clip_index": 2, "instruction": "Smoother push-in.", "backend": "agy-local"},
                )
                self.assertEqual(st, 200, body)
                self.assertNotIn("assets", list_calls, f"Unnecessary GCS refs/assets/ listing performed: {list_calls}")
                self.assertEqual([r["name"] for r in body["clip"]["references"]], ["me_suit.jpeg", "brit_ortho.jpeg", "IMG_2608.jpg", "platodoom_angle.jpeg"])
            finally:
                server.stop()

    # ------------------------------------------------------------------
    # EC-03: Full & Verbatim Episode Compile with Unselected Library Items
    # ------------------------------------------------------------------
    def test_03_ec03_unselected_items_never_shift_set_or_style_slots(self) -> None:
        from platodoom.channels import parse_ref2va_sections
        from platodoom.episode_compiler import (
            _remap_episode_slots_to_clip_slots,
            compile_episode_prompts,
            compile_verbatim_episode,
        )

        subj = _make_ref("alice.png", kind="person", slot=1)
        unselected_prop = _make_ref("unused_mug.png", kind="prop", slot=1, selected=False, item_id="item_1")
        unselected_weapon = _make_ref("unused_sword.png", kind="weapon", slot=2, selected=False, item_id="item_2")
        set_ref = _make_ref("poker_room.jpg", kind="set", slot=1, set_id="set_1")
        style_ref = _make_ref("neon_style.png", kind="style", slot=1)

        # Direct legacy episode-subset remapper test (`clip_local=False`)
        clip_refs = [
            {**copy.deepcopy(subj), "picture_slot": 1},
            {**copy.deepcopy(set_ref), "picture_slot": 2},
            {**copy.deepcopy(style_ref), "picture_slot": 3},
        ]
        remapped = _remap_episode_slots_to_clip_slots(
            "<Subject 1> enters <Subject 2> in the look of <Subject 3>.",
            clip_refs=clip_refs,
            subjects=[subj],
            items=[unselected_prop, unselected_weapon],
            sets=[set_ref],
            styles=[style_ref],
            clip_local=False,
        )
        self.assertEqual(remapped, "<Subject 1> enters <Subject 2> in the look of <Subject 3>.")

        # Full Episode Compile with unselected library items + selected set & style
        runner = _slot_honoring_llm_factory()
        ep_llm = compile_episode_prompts(
            {
                "channel_id": "red-blue-surrealism",
                "clip_count": 1,
                "subjects": [subj],
                "items": [unselected_prop, unselected_weapon],
                "sets": [set_ref],
                "styles": [style_ref],
                "premise": "Quiet standoff in the neon poker room.",
            },
            agy_runner_fn=runner,
        )
        c_refs = ep_llm["clips"][0]["references"]
        self.assertEqual([r["kind"] for r in c_refs], ["person", "set", "style"])
        secs = parse_ref2va_sections(ep_llm["clips"][0]["prompt"])
        self.assertIn("<Subject 2> is the setting [role=set orig=2] from <Picture 2>.", secs["subject_definitions"])
        self.assertIn("<Subject 3> is the visual style [role=style orig=3] from <Picture 3>.", secs["subject_definitions"])

        # Verbatim Episode Compile with unselected items
        ep_verb = compile_verbatim_episode(
            {
                "channel_id": "red-blue-surrealism",
                "clip_count": 1,
                "subjects": [subj],
                "items": [unselected_prop, unselected_weapon],
                "sets": [set_ref],
                "styles": [style_ref],
                "premise": "Quiet standoff in the neon poker room.",
            }
        )
        self.assertEqual([r["kind"] for r in ep_verb["clips"][0]["references"]], ["person", "set", "style"])

    # ------------------------------------------------------------------
    # EC-04: All 4 Fail-Fast Semantic & Cross-Section Validator Guards
    # ------------------------------------------------------------------
    def test_04_ec04_fail_fast_semantic_and_cross_section_guards(self) -> None:
        from platodoom.channels import format_ref2va_prompt, validate_ref2va_prompt
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError

        refs = [
            _make_ref("alice.png", kind="person", slot=1),
            _make_ref("bob.png", kind="person", slot=2),
            _make_ref("poker_table.jpg", kind="set", slot=3, set_id="set_1"),
            _make_ref("dealer.png", kind="person", slot=4),
        ]

        # (a) `person` defined as "location environment" -> formatter MUST NOT launder it -> validator raises INVALID_REF2VA_SCHEMA
        bad_person_env = format_ref2va_prompt(
            summary="<Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4> meet.",
            detailed_description="[Shot 1] <Subject 1> and <Subject 2> talk to <Subject 4> around <Subject 3>.",
            overall_soundscape="Ambient murmur.",
            style_opening="Candid live-action handheld shot.",
            references=refs,
            subject_definitions=[
                "<Subject 1> is the person in <Picture 1>.",
                "<Subject 2> is the person in <Picture 2>.",
                "<Subject 3> is the location environment in <Picture 3>.",
                "<Subject 4> is the location environment in <Picture 4>.",
            ],
            auto_anchor_missing_subjects=False,
        )
        self.assertIn("<Subject 4> is the location environment in <Picture 4>.", bad_person_env)
        with self.assertRaises(FilmsValidationError) as ctx_a:
            validate_ref2va_prompt(bad_person_env, refs)
        self.assertEqual(ctx_a.exception.code, "INVALID_REF2VA_SCHEMA")

        # (b) Spoken speaker ID `(S1)` assigned to `kind="set"` OR `kind="style"` -> INVALID_SPEAKER_SLOT_KIND
        set_speaking = format_ref2va_prompt(
            summary="<Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4> at the table.",
            detailed_description=(
                "[Shot 1] <Subject 1> and <Subject 2> sit with <Subject 4> around <Subject 3>. "
                "<Subject 3> (S1) says in a gruff voice, <d>[English] Place your bets now.</d>"
            ),
            overall_soundscape="Quiet card shuffle.",
            style_opening="Candid live-action handheld shot.",
            references=refs,
            auto_anchor_missing_subjects=False,
        )
        with self.assertRaises(FilmsValidationError) as ctx_b1:
            validate_ref2va_prompt(set_speaking, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_b1.exception.code, "INVALID_SPEAKER_SLOT_KIND")

        # Compound speaker pair including a `style` slot -> INVALID_SPEAKER_SLOT_KIND
        refs_with_style = [
            _make_ref("alice.png", kind="person", slot=1),
            _make_ref("surreal_style.png", kind="style", slot=2),
        ]
        style_speaking = format_ref2va_prompt(
            summary="<Subject 1> rendered in <Subject 2>.",
            detailed_description=(
                "[Shot 1] <Subject 1> and <Subject 2> (S1,S2) shout together in bright voices, "
                "<d>[English] Let's go!</d>"
            ),
            overall_soundscape="Echoing hall.",
            style_opening="Stylized surreal scene following <Subject 2>.",
            references=refs_with_style,
            auto_anchor_missing_subjects=False,
        )
        with self.assertRaises(FilmsValidationError) as ctx_b2:
            validate_ref2va_prompt(style_speaking, refs_with_style, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_b2.exception.code, "INVALID_SPEAKER_SLOT_KIND")

        # (c) Contradictory `retention_analysis` markers in auto mode (e.g. set given `partially_preserved`,
        #     photorealistic person given `partially_preserved`) -> formatter surfaces -> SLOT_SEMANTIC_MISMATCH
        swapped_ret = format_ref2va_prompt(
            summary="<Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4> meet.",
            detailed_description="[Shot 1] <Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4>.",
            overall_soundscape="Ambient murmur.",
            style_opening="Candid live-action shot.",
            references=refs,
            retention_analysis=[
                "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face.",
                "<Subject 2> (appears in [Shot 1]): fully_preserved - keeps face.",
                "<Subject 3> (appears in [Shot 1]): partially_preserved - WRONG (set auto-locks to fully_preserved).",
                "<Subject 4> (appears in [Shot 1]): partially_preserved - WRONG (person auto-locks to fully_preserved).",
            ],
            auto_anchor_missing_subjects=False,
        )
        self.assertIn("<Subject 3> (appears in [Shot 1]): partially_preserved", swapped_ret)
        self.assertIn("<Subject 4> (appears in [Shot 1]): partially_preserved", swapped_ret)
        with self.assertRaises(FilmsValidationError) as ctx_c:
            validate_ref2va_prompt(swapped_ret, refs)
        self.assertEqual(ctx_c.exception.code, "SLOT_SEMANTIC_MISMATCH")

        # (d) LLM-compiled prompt drops attached `<Subject 4>` from summary & detailed_description ->
        #     no boilerplate auto-append -> GHOST_REFERENCE_IMAGE
        def _dropping_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is alice in <Picture 1>.",
                        "<Subject 2> is bob in <Picture 2>.",
                        "<Subject 3> is the poker room in <Picture 3>.",
                        "<Subject 4> is the dealer in <Picture 4>.",
                    ],
                    "summary": "<Subject 1> and <Subject 2> stand inside <Subject 3>.",  # dropped <Subject 4>!
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - keeps face.",
                        "<Subject 3> (appears in [Shot 1]): fully_preserved - keeps room layout.",
                        "<Subject 4> (appears in [Shot 1]): fully_preserved - keeps dealer face.",
                    ],
                    "style_opening": "Candid live-action shot.",
                    "detailed_description": "[Shot 1] <Subject 1> and <Subject 2> walk inside <Subject 3>.",  # dropped <Subject 4>!
                    "overall_soundscape": "Soft footsteps.",
                }
            }

        with self.assertRaises(FilmsValidationError) as ctx_d:
            compile_single_custom_clip(
                channel_id="red-blue-surrealism",
                visual_references=refs,
                situation="Walk into the poker room.",
                compiler_backend="agy-local",
                agy_runner_fn=_dropping_llm,
            )
        self.assertEqual(ctx_d.exception.code, "GHOST_REFERENCE_IMAGE")

        # Verbatim mode STILL auto-anchors cleanly when operator omits a `<Subject>` from summary
        verb_ok = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=refs,
            situation="Walk into the poker room.",
            raw_prompt="[Shot 1] <Subject 1> enters the room.",
            verbatim=True,
        )
        self.assertIn("<Subject 4>", verb_ok["clip"]["prompt"])

    # ------------------------------------------------------------------
    # EC-05, EC-06, EC-07: Chained Continuity, Timeline & Shared Seed
    # ------------------------------------------------------------------
    def test_05_ec05_ec06_ec07_chaining_camera_timeline_and_shared_seed(self) -> None:
        from platodoom.channels import (
            effective_clip_window_duration_sec,
            validate_detailed_description_shot_timecodes,
            validate_episode_manifest,
        )
        from platodoom.episode_compiler import (
            compile_single_custom_clip,
            reindex_custom_clips,
            reroll_single_clip,
        )
        from platodoom.films import FilmsValidationError

        # 1. Exact sampled-window durations & shot timecode boundary matrix (EC-06 / FS-042 39f/51m grid)
        self.assertEqual(effective_clip_window_duration_sec(124, chain_from_previous=False), 5.0)
        self.assertEqual(effective_clip_window_duration_sec(243, chain_from_previous=False), 10.12)
        self.assertEqual(effective_clip_window_duration_sec(362, chain_from_previous=False), 15.08)
        self.assertEqual(effective_clip_window_duration_sec(124, chain_from_previous=True), 5.88)
        self.assertEqual(effective_clip_window_duration_sec(243, chain_from_previous=True), 10.12)
        self.assertEqual(effective_clip_window_duration_sec(362, chain_from_previous=True), 14.38)

        # Unchained valid boundaries & failures
        for nf, vis, max_ok in ((124, 5.0, "00:04.500"), (243, 10.12, "00:09.620"), (362, 15.08, "00:14.580")):
            validate_detailed_description_shot_timecodes(
                f"[Shot 1] Open. [Shot 2] At 00:00.500 Mid. [Shot 3] At {max_ok} End.",
                visible_duration_sec=vis,
                chain_from_previous=False,
            )
            with self.assertRaises(FilmsValidationError) as ctx_lo:
                validate_detailed_description_shot_timecodes(
                    "[Shot 1] Open. [Shot 2] At 00:00.490 Too early.",
                    visible_duration_sec=vis,
                    chain_from_previous=False,
                )
            self.assertEqual(ctx_lo.exception.code, "INVALID_SHOT_TIMECODE")

        # Chained valid boundaries `[2.125s, 5.38s|9.62s|13.88s]` & failures `< 2.125s` or `> max_cut`
        for nf, vis, win, max_ok, max_bad in (
            (124, 4.25, 5.88, "00:05.380", "00:05.390"),
            (243, 8.50, 10.12, "00:09.620", "00:09.630"),
            (362, 12.75, 14.38, "00:13.880", "00:13.890"),
        ):
            validate_detailed_description_shot_timecodes(
                f"[Shot 1] Continue. [Shot 2] At 00:02.125 Beat. [Shot 3] At {max_ok} End.",
                visible_duration_sec=vis,
                window_duration_sec=win,
                chain_from_previous=True,
            )
            for bad_tc in ("00:00.800", "00:01.800", "00:02.120", "00:02.124", max_bad):
                with self.assertRaises(FilmsValidationError, msg=f"Should reject chained {nf}f at {bad_tc}") as ctx_c:
                    validate_detailed_description_shot_timecodes(
                        f"[Shot 1] Continue. [Shot 2] At {bad_tc} Invalid.",
                        visible_duration_sec=vis,
                        window_duration_sec=win,
                        chain_from_previous=True,
                    )
                self.assertEqual(ctx_c.exception.code, "INVALID_SHOT_TIMECODE")

        # 2. Chained Clip 2 inherits Clip 1's camera framing & root seed, emits overlap + anti-teleport prompt (EC-05)
        cam_bank = [
            {"id": "handheld_34", "label": "Handheld 3/4 Angled View", "text": "Front 3/4 handheld view"},
            {"id": "behind_side", "label": "Behind-and-Side Handheld", "text": "Over-shoulder rear angle"},
        ]
        captured: List[str] = []
        runner = _slot_honoring_llm_factory(captured)

        p1 = _make_ref("me_suit.jpeg", kind="person", slot=1)
        p2 = _make_ref("brit_ortho.jpeg", kind="person", slot=2)
        tunnel = _make_ref("IMG_2606.jpg", kind="set", slot=1, frame_role="start_frame", set_id="set_1")
        poker = _make_ref("IMG_2608.jpg", kind="set", slot=3, set_id="set_2")

        clip1 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[
                {**copy.deepcopy(tunnel), "picture_slot": 1},
                {**copy.deepcopy(p1), "picture_slot": 2},
                {**copy.deepcopy(p2), "picture_slot": 3},
            ],
            situation="Walking down the neon tunnel.",
            num_frames=124,
            seed=2097670040,
            camera_style_id="handheld_34",
            camera_styles_bank=cam_bank,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        self.assertEqual(clip1["camera_style_id"], "handheld_34")
        self.assertEqual(clip1["seed"], 2097670040)

        captured.clear()
        clip2 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[
                {**copy.deepcopy(p1), "picture_slot": 1},
                {**copy.deepcopy(p2), "picture_slot": 2},
                {**copy.deepcopy(poker), "picture_slot": 3},
            ],
            situation="Entering the poker room.",
            num_frames=243,
            clip_index=2,
            chain_from_previous=True,
            previous_clip=clip1,
            camera_style_id=None,  # Auto -> MUST inherit handheld_34!
            camera_styles_bank=cam_bank,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        self.assertEqual(clip2["camera_style_id"], "handheld_34")
        self.assertEqual(clip2["seed"], 2097670040)
        self.assertIn("00:00.000–00:01.625", captured[0])
        self.assertIn("00:02.125", captured[0])
        self.assertIn("9.62s", captured[0])
        self.assertIn("Handheld 3/4 Angled View", captured[0])
        self.assertIn("Do not teleport instantaneously", captured[0])

        # Explicit camera change on chained clip injects smooth transition directive
        captured.clear()
        clip2_chg = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[{**copy.deepcopy(p1), "picture_slot": 1}, {**copy.deepcopy(poker), "picture_slot": 2}],
            situation="Entering the poker room.",
            num_frames=243,
            clip_index=2,
            chain_from_previous=True,
            previous_clip=clip1,
            camera_style_id="behind_side",
            camera_styles_bank=cam_bank,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        self.assertEqual(clip2_chg["camera_style_id"], "behind_side")
        self.assertIn("Camera Transition Directive", captured[0])

        # 3. 3-Clip Chain Seed Sync on Reindex, Reorder/Delete & Root Re-Roll (EC-07)
        clip3 = compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[{**copy.deepcopy(p1), "picture_slot": 1}],
            situation="Standing up from table.",
            num_frames=124,
            clip_index=3,
            chain_from_previous=True,
            previous_clip=clip2,
            camera_styles_bank=cam_bank,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )["clip"]
        self.assertEqual(clip3["seed"], 2097670040)

        # Simulate stale independent seeds in a manifest -> validate_episode_manifest & reindex sync them
        draft3 = {
            "episode_id": "ep_chain_seed_test",
            "channel_id": "red-blue-surrealism",
            "episode_mode": "custom_clip_builder",
            "clip_count": 3,
            "assets": {"subjects": [p1, p2], "items": [], "sets": [tunnel, poker], "styles": [], "voices": []},
            "clips": [
                copy.deepcopy(clip1),
                {**copy.deepcopy(clip2), "seed": 506627515},
                {**copy.deepcopy(clip3), "seed": 999999999},
            ],
        }
        val3 = validate_episode_manifest(draft3, strict_profile=True)
        self.assertEqual([c["seed"] for c in val3["clips"]], [2097670040, 2097670040, 2097670040])

        # Deleting Clip 1 promotes Clip 2 to unchained root (#1) and keeps Clip 3 synced to Clip 2's seed
        c2_distinct = {**copy.deepcopy(clip2), "seed": 777777}
        c3_stale = {**copy.deepcopy(clip3), "seed": 111111}
        reindexed = reindex_custom_clips([c2_distinct, c3_stale])
        self.assertFalse(reindexed[0]["chain_from_previous"])
        self.assertIsNone(reindexed[0]["continuation"])
        self.assertTrue(reindexed[1]["chain_from_previous"])
        self.assertEqual(reindexed[0]["seed"], 777777)
        self.assertEqual(reindexed[1]["seed"], 777777)

        # Re-rolling Clip 1 (chain root) propagates Clip 1's new seed forward to Clip 2 & Clip 3!
        rr_root = reroll_single_clip(
            {"draft": val3, "clip_index": 1, "instruction": "Faster stride.", "backend": "agy-local"},
            channel_manifest={"channel_id": "red-blue-surrealism", "camera_styles": cam_bank},
            agy_runner_fn=runner,
        )
        new_root_seed = rr_root["draft"]["clips"][0]["seed"]
        self.assertNotEqual(new_root_seed, 2097670040)
        self.assertEqual([c["seed"] for c in rr_root["draft"]["clips"]], [new_root_seed, new_root_seed, new_root_seed])

        # Re-rolling chained Clip 2 (Auto camera) keeps Clip 1's seed and camera!
        rr_c2 = reroll_single_clip(
            {"draft": val3, "clip_index": 2, "instruction": "Slower reveal.", "backend": "agy-local"},
            channel_manifest={"channel_id": "red-blue-surrealism", "camera_styles": cam_bank},
            agy_runner_fn=runner,
        )
        self.assertEqual(rr_c2["clip"]["seed"], 2097670040)
        self.assertEqual(rr_c2["clip"]["camera_style_id"], "handheld_34")

    # ------------------------------------------------------------------
    # EC-10, §2.4 #2, EC-12: Advisories, Start-Frame Continuity & Cite Hygiene
    # ------------------------------------------------------------------
    def test_06_ec10_start_frame_continuity_and_ec12_citation_hygiene(self) -> None:
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.visual_styles import (
            resolve_effective_clip_provenance,
            resolve_effective_visual_retention,
            resolve_visual_style,
            sanitize_visual_style_text,
        )

        # EC-12: Stray citation stripping without mutating legitimate brackets
        self.assertEqual(sanitize_visual_style_text("sleek cinematic framing[cite: 11]."), "sleek cinematic framing.")
        self.assertEqual(sanitize_visual_style_text("neon [CITE: 1, 2] glow [90s OVA]"), "neon glow [90s OVA]")
        self.assertEqual(sanitize_visual_style_text("[cite: 11]"), "")

        vs = resolve_visual_style(
            episode_style={"preset": "custom", "prompt": "Dark surrealism, sleek cinematic framing[cite: 11]."}
        )
        self.assertEqual(vs["prompt"], "Dark surrealism, sleek cinematic framing.")
        self.assertNotIn("[cite", vs["label"].lower())
        self.assertNotIn("[cite", vs["signature"].lower())

        # EC-10 + FS-046 §2.2 + FS-047 Part 1: Underlying provenance preserved & RAW_PHOTO_FULLY_PRESERVED_STYLIZED
        # NEVER suppressed by Keep as-is on raw props/weapons/vehicles; character & set refs default
        # to fully_preserved with zero false advisory.
        raw_person_auto = _make_ref("me_suit.jpeg", kind="person", provenance="raw_photo", retention_mode="auto")
        r_person = resolve_effective_visual_retention(raw_person_auto, vs)
        self.assertEqual(r_person["locked_marker"], "fully_preserved")
        self.assertIsNone(r_person["high_conflict_advisory"])

        raw_set_auto = _make_ref("IMG_2608.jpg", kind="set", provenance="raw_photo", retention_mode="auto")
        r_set = resolve_effective_visual_retention(raw_set_auto, vs)
        self.assertEqual(r_set["locked_marker"], "fully_preserved")
        self.assertIsNone(r_set["high_conflict_advisory"])

        raw_keep_auto = _make_ref("chair.jpg", kind="prop", provenance="raw_photo", provenance_override="stylized", retention_mode="auto")
        prov_info = resolve_effective_clip_provenance(raw_keep_auto, vs)
        self.assertEqual(prov_info["stored_provenance"], "raw_photo")
        self.assertEqual(prov_info["provenance"], "stylized")
        self.assertEqual(prov_info["provenance_override"], "stylized")

        for label_case, ref_case in (
            ("keep_as_is_auto", raw_keep_auto),
            ("keep_as_is_full", _make_ref("chair.jpg", kind="prop", provenance="raw_photo", provenance_override="stylized", retention_mode="fully_preserved")),
            ("keep_as_is_partial", _make_ref("chair.jpg", kind="prop", provenance="raw_photo", provenance_override="stylized", retention_mode="partially_preserved")),
            ("keep_as_is_bool", _make_ref("chair.jpg", kind="prop", provenance="raw_photo", keep_as_is=True, retention_mode="auto")),
            ("raw_full_no_override", _make_ref("chair.jpg", kind="prop", provenance="raw_photo", retention_mode="fully_preserved")),
        ):
            r_info = resolve_effective_visual_retention(ref_case, vs)
            self.assertEqual(r_info["high_conflict_advisory"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED", label_case)
            self.assertIn("white", r_info["advisory_message"].lower(), label_case)

        # Genuinely pre-stylized asset or pinned start_frame auto MUST NOT emit false-positive advisory
        genuinely_stylized = _make_ref("knight_styl.png", kind="person", provenance="stylized", style_label="dark surrealism", retention_mode="auto")
        self.assertIsNone(resolve_effective_visual_retention(genuinely_stylized, vs)["high_conflict_advisory"])
        pinned_start = _make_ref("IMG_2606.jpg", kind="set", provenance="raw_photo", frame_role="start_frame", retention_mode="auto")
        self.assertIsNone(resolve_effective_visual_retention(pinned_start, vs)["high_conflict_advisory"])

        # §2.4 #2: Start-Frame + Character Refs injects START-FRAME SCALE & IDENTITY CONTINUITY
        captured: List[str] = []
        runner = _slot_honoring_llm_factory(captured)
        compile_single_custom_clip(
            channel_id="red-blue-surrealism",
            visual_references=[
                _make_ref("IMG_2606.jpg", kind="set", slot=1, frame_role="start_frame"),
                _make_ref("me_suit.jpeg", kind="person", slot=2),
                _make_ref("brit_ortho.jpeg", kind="person", slot=3),
            ],
            situation="They walk forward out of the tunnel talking.",
            dialogue_mode="dialogue_allowed",
            visual_style=vs,
            compiler_backend="agy-local",
            agy_runner_fn=runner,
        )
        self.assertIn("START-FRAME SCALE & IDENTITY CONTINUITY (<Picture 1> + <Subject 1>, <Subject 2>)", captured[0])
        self.assertIn("studio-like space", captured[0])
        self.assertIn("push-in", captured[0].lower())

    # ------------------------------------------------------------------
    # Studio Embedded JS Mirror Parity (Node Execution)
    # ------------------------------------------------------------------
    def test_07_studio_js_syntax_and_runtime_mirror_parity(self) -> None:
        import platodoom.films as pf
        from platodoom.visual_styles import resolve_visual_style

        html = pf._render_studio_html("tok-fs38", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertGreaterEqual(len(scripts), 1)
        js_src = scripts[0]

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(js_src)
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Studio JS syntax error:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Extract targeted JS helper definitions and execute directly in Node to verify exact behavioral parity
        def _extract_fn(name: str) -> str:
            m = re.search(rf"function {name}\([^)]*\)\s*\{{[\s\S]*?\n  \}}", js_src)
            self.assertIsNotNone(m, f"Missing JS function {name}")
            return m.group(0)

        def _extract_const(name: str) -> str:
            m = re.search(rf"const {name}\s*=\s*[\s\S]*?;", js_src)
            self.assertIsNotNone(m, f"Missing JS const {name}")
            return m.group(0)

        # FS-042 Part 2: KC_MAX_CHAIN_RUN_FRAMES must be removed (unlimited continuous chaining)
        self.assertNotIn("KC_MAX_CHAIN_RUN_FRAMES", js_src)

        harness = "\n".join(
            [
                "const kcState = { castProvenanceOverrides: {}, profileId: 'realism_30step', draft: null, music: [], selectedMusicId: null, builderMode: 'custom', visualStylePreset: 'custom', visualStylePrompt: 'Dark surrealism[cite: 11].', selectedStyleIds: [], customClip: { visualRefs: [] } };",
                "const $ = () => null;",
                "const KC_PROFILES = { realism_30step: { loraOn: true }, base_30step: { loraOn: false }, turbo_8step: { loraOn: false } };",
                "const KC_VISUAL_STYLE_PRESETS = { photorealistic: { is_stylized: false, label: 'Photorealistic', prompt: '', short_tags: [] }, low_poly_ps2: { is_stylized: true, label: 'Low-Poly PS2', prompt: 'ps2', short_tags: ['ps2'] }, claymation: { is_stylized: true, label: 'Claymation', prompt: 'clay', short_tags: ['clay'] } };",
                "const DIALOGUE_TAG_RE = /<\\s*\\/?\\s*d\\b/i;",
                "const REALISM_TOKEN_RE = /\\br34l1sm\\b/i;",
                "const SPEAKER_ID_RE_JS = /\\(\\s*S[1-9]\\d*(?:\\s*,\\s*S[1-9]\\d*)*\\s*\\)/i;",
                "function effectiveKcDialogueMode(clip) { return (clip && clip.dialogue_mode) || 'non_verbal_only'; }",
                "function validateDialogueTagsSyntaxJS() { return []; }",
                _extract_const("VALID_VISUAL_RETENTION_MARKERS_JS"),
                _extract_const("FORBIDDEN_AUDIO_RETENTION_MARKERS_JS"),
                _extract_const("VISUAL_RETENTION_SHORT_LABELS_JS"),
                _extract_const("KC_CONTINUATION_OVERLAP_FRAMES"),
                _extract_const("KC_LEGACY_CONTINUATION_OVERLAP_FRAMES"),
                _extract_const("KC_CONTINUATION_OVERLAP_VIDEO_TOKENS"),
                _extract_const("KC_CONTINUATION_OVERLAP_AUDIO_TOKENS"),
                _extract_const("KC_CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES"),
                _extract_const("KC_VALID_CHAIN_EXTENSION_FRAMES"),
                _extract_const("KC_CHAIN_CONTINUATION"),
                _extract_const("REF2VA_HEADERS"),
                _extract_fn("cleanStyleWsJS"),
                _extract_fn("sanitizeStylePromptJS"),
                _extract_fn("computeStyleSignatureJS"),
                _extract_fn("hasActiveStyleReferenceJS"),
                _extract_fn("getActiveEpisodeVisualStyleJS"),
                _extract_fn("styleLabelMatchesVisualStyleJS"),
                _extract_fn("inferRefKindJS"),
                _extract_fn("normalizeVisualRetentionModeJS"),
                _extract_fn("resolveEffectiveClipProvenanceJS"),
                _extract_fn("resolveEffectiveVisualRetentionJS"),
                _extract_fn("kcRoundHalfToEven"),
                _extract_fn("kcDurationForFrames"),
                _extract_fn("kcNormalizeFrameRole"),
                _extract_fn("kcIsLegacyContinuation"),
                _extract_fn("kcResolveContinuation"),
                _extract_fn("kcVisibleFramesForClip"),
                _extract_fn("kcVisibleDurationForClip"),
                _extract_fn("kcWindowDurationForClip"),
                _extract_fn("kcMaxMiddleSecForClip"),
                _extract_fn("kcDefaultMiddleSec"),
                _extract_fn("kcFormatCustomModePill"),
                _extract_fn("kcComputeVisualSlotLayout"),
                _extract_fn("kcExpectedSummaryTaskTags"),
                _extract_fn("parseRef2vaSections"),
                _extract_fn("parseRetentionAnalysisLineJS"),
                _extract_fn("checkRef2vaTechnicalGuards"),
                _extract_fn("reindexKcDraftClips"),
                _extract_fn("syncKcDraftAssetsAndMusic"),
                _extract_fn("recompactClipReferencesAndPrompt"),
                """
const vs = getActiveEpisodeVisualStyleJS();
const rawKeepRef = { id: 'p2', name: 'green_tube.png', kind: 'prop', provenance: 'raw_photo', already_stylized: false, provenance_override: 'stylized', retention_mode: 'auto' };
const retInfo = resolveEffectiveVisualRetentionJS(rawKeepRef, vs);
const setStylizedRef = { id: 's1', name: 'IMG_2608.jpg', kind: 'set', provenance: 'raw_photo', already_stylized: false, retention_mode: 'auto' };
const setRetInfo = resolveEffectiveVisualRetentionJS(setStylizedRef, vs);
const personStylizedRef = { id: 'p1', name: 'me_suit.jpeg', kind: 'person', provenance: 'raw_photo', already_stylized: false, retention_mode: 'auto' };
const personRetInfo = resolveEffectiveVisualRetentionJS(personStylizedRef, vs);

// FS-042 Choice A 39f/51m Chained 10s (243f window = 10.12s):
// 00:01.800 rejected (< 2.125s), 00:02.125 & 00:09.620 accepted, 00:09.630 & 00:09.800 rejected (> 9.62s)
const baseRefs = [
  { id: 'p1', name: 'me_suit.jpeg', kind: 'person', picture_slot: 1, frame_role: 'reference' },
  { id: 's1', name: 'IMG_2608.jpg', kind: 'set', picture_slot: 2, frame_role: 'reference' },
];
const mkPrompt = (desc, def1 = '<Subject 1> is the character from <Picture 1>.') => [
  'subject_definitions:',
  def1,
  '<Subject 2> is the poker room from <Picture 2>.',
  '',
  'summary:',
  '[video continuation + reference generation] <Subject 1> in <Subject 2>.',
  '',
  'retention_analysis:',
  '<Subject 1> (appears in [Shot 1]): partially_preserved - keeps identity.',
  '<Subject 2> (appears in [Shot 1]): partially_preserved - keeps room.',
  '',
  'detailed_description:',
  'Dark surrealism.',
  desc,
  '',
  'overall_soundscape:',
  'Low room hum.',
  '',
  'non_diegetic_music:',
  'N/A',
].join('\\n');

const gEarly = checkRef2vaTechnicalGuards({ num_frames: 243, chain_from_previous: true, references: baseRefs, prompt: mkPrompt('[Shot 1] Cont. [Shot 2] At 00:01.800 Cut.') });
const gValid = checkRef2vaTechnicalGuards({ num_frames: 243, chain_from_previous: true, references: baseRefs, prompt: mkPrompt('[Shot 1] Cont. [Shot 2] At 00:02.125 Cut. [Shot 3] At 00:09.620 End.') });
const gLateTick = checkRef2vaTechnicalGuards({ num_frames: 243, chain_from_previous: true, references: baseRefs, prompt: mkPrompt('[Shot 1] Cont. [Shot 2] At 00:09.630 LateTick.') });
const gLate = checkRef2vaTechnicalGuards({ num_frames: 243, chain_from_previous: true, references: baseRefs, prompt: mkPrompt('[Shot 1] Cont. [Shot 2] At 00:09.800 Late.') });
const gPersonEnv = checkRef2vaTechnicalGuards({ num_frames: 124, chain_from_previous: false, references: baseRefs, prompt: mkPrompt('[Shot 1] Walk.', '<Subject 1> is the location environment from <Picture 1>.').replace('[video continuation + reference generation]', '[reference generation]') });
const gSetSpeak = checkRef2vaTechnicalGuards({ num_frames: 124, chain_from_previous: false, dialogue_mode: 'dialogue_allowed', references: baseRefs, prompt: mkPrompt('[Shot 1] <Subject 2> (S1) says <d>[English] Hi.</d>').replace('[video continuation + reference generation]', '[reference generation]') });

kcState.draft = {
  episode_mode: 'custom_clip_builder',
  clips: [
    { clip_index: 1, num_frames: 124, chain_from_previous: false, seed: 123456, references: [{ id: 'st1', name: 'IMG_2606.jpg', kind: 'set', picture_slot: 1, frame_role: 'start_frame', set_id: 'set_1' }] },
    {
      clip_index: 2,
      num_frames: 243,
      chain_from_previous: true,
      seed: 999999,
      references: [
        { id: 'p1', name: 'me_suit.jpeg', kind: 'person', picture_slot: 1, frame_role: 'reference' },
        { id: 'p2', name: 'brit_ortho.jpeg', kind: 'person', picture_slot: 2, frame_role: 'reference' },
        { id: 'st2', name: 'IMG_2608.jpg', kind: 'set', picture_slot: 3, frame_role: 'reference', set_id: 'set_1' },
        { id: 'p4', name: 'platodoom_angle.jpeg', kind: 'person', picture_slot: 4, frame_role: 'reference' },
      ],
      prompt: '',
    },
  ],
};
reindexKcDraftClips();
syncKcDraftAssetsAndMusic();
recompactClipReferencesAndPrompt(kcState.draft.clips[1]);

console.log(JSON.stringify({
  vsPrompt: vs.prompt,
  vsSig: vs.signature,
  advisoryCode: retInfo.advisory_code,
  hasAdvisoryMsg: Boolean(retInfo.physics_advisory),
  setLockedMarker: setRetInfo.locked_marker,
  setAdvisoryCode: setRetInfo.advisory_code,
  personLockedMarker: personRetInfo.locked_marker,
  personAdvisoryCode: personRetInfo.advisory_code,
  gEarlyOk: gEarly.timecodesValid,
  gValidOk: gValid.timecodesValid,
  gLateTickOk: gLateTick.timecodesValid,
  gLateOk: gLate.timecodesValid,
  gPersonEnvOk: gPersonEnv.semanticValid,
  gSetSpeakOk: gSetSpeak.semanticValid,
  syncedSeeds: kcState.draft.clips.map(c => c.seed),
  assetSetIds: kcState.draft.assets.sets.map(s => s.set_id),
  assetSetKeys: kcState.draft.assets.sets.map(s => Object.keys(s)),
  recompactedKinds: kcState.draft.clips[1].references.map(r => r.kind),
}));
""",
            ]
        )

        out = subprocess.check_output(["node", "-e", harness], text=True)
        res = json.loads(out)
        py_vs = resolve_visual_style(episode_style={"preset": "custom", "prompt": "Dark surrealism[cite: 11]."})
        self.assertEqual(res["vsPrompt"], "Dark surrealism.")
        self.assertEqual(res["vsSig"], py_vs["signature"])
        self.assertEqual(res["advisoryCode"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")
        self.assertTrue(res["hasAdvisoryMsg"])
        self.assertEqual(res["setLockedMarker"], "fully_preserved")
        self.assertIsNone(res["setAdvisoryCode"])
        self.assertEqual(res["personLockedMarker"], "fully_preserved")
        self.assertIsNone(res["personAdvisoryCode"])
        self.assertFalse(res["gEarlyOk"])
        self.assertTrue(res["gValidOk"])
        self.assertFalse(res["gLateTickOk"])
        self.assertFalse(res["gLateOk"])
        self.assertFalse(res["gPersonEnvOk"])
        self.assertFalse(res["gSetSpeakOk"])
        self.assertEqual(res["syncedSeeds"], [123456, 123456])
        self.assertEqual(res["assetSetIds"], ["set_1", "set_2"])
        self.assertEqual(res["recompactedKinds"], ["person", "person", "set", "person"])
        for keys in res["assetSetKeys"]:
            self.assertNotIn("picture_slot", keys)
            self.assertNotIn("frame_role", keys)
            self.assertNotIn("keyframe_time_sec", keys)


if __name__ == "__main__":
    unittest.main()
