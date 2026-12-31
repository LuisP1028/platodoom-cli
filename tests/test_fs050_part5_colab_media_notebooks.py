"""
Dedicated Verification Suite for FS-050 Part 5 of 7
(All 6 Colab Media Notebooks: 100% Pure Native MiniMax-H3 Audio, Per-Clip Realism LoRA Router,
Fenced 5 s `direct_studio/session/active.json` Heartbeats & Unconditional `finally` Teardown,
FIFO Batch Hardening, and `Qwen_Image_2_1_Studio.ipynb` Phase 2 Reference Allowlist & Boot Guard).

Covers every verification group T1..T6 in `architecture-and-dag.md` §6 and `functional_specification_050.md`
Part 5 scope (§3.1, §3.3.3, §3.4, §3.5, §3.7.1, §3.7.2, B-02..B-05, B-09, EC-14, EC-17, EC-21, EC-22).
"""

from __future__ import annotations

import ast
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
import time
import types
from typing import Any, Dict, List, Optional, Tuple
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom import films_colab as fc
from platodoom import leases

NOTEBOOK_DIR = REPO_ROOT / "notebooks"

EXPECTED_CELL_COUNTS: Dict[str, int] = {
    "MiniMax_H3_Episode_Engine.ipynb": 7,
    "MiniMax_H3_Episode_Batch.ipynb": 6,
    "MiniMax_H3_Prompt_Lab_Turbo8.ipynb": 6,
    "MiniMax_H3_Character_Swap.ipynb": 6,
    "MiniMax_H3_Character_Swap_Batch.ipynb": 6,
    "Qwen_Image_2_1_Studio.ipynb": 5,
    "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb": 6,
    "serve_sandcastle_vllm.ipynb": 7,
}

WATERMARK_CELL_MAP: Dict[str, int] = {
    "MiniMax_H3_Episode_Engine.ipynb": 6,
    "MiniMax_H3_Episode_Batch.ipynb": 1,
    "MiniMax_H3_Prompt_Lab_Turbo8.ipynb": 5,
    "MiniMax_H3_Character_Swap.ipynb": 5,
    "MiniMax_H3_Character_Swap_Batch.ipynb": 1,
}

VIDEO_NOTEBOOKS: Tuple[str, ...] = (
    "MiniMax_H3_Episode_Engine.ipynb",
    "MiniMax_H3_Episode_Batch.ipynb",
    "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
)

DIRECT_STUDIO_NOTEBOOKS: Tuple[str, ...] = (
    "MiniMax_H3_Episode_Engine.ipynb",
    "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "MiniMax_H3_Character_Swap.ipynb",
)

FIFO_BATCH_NOTEBOOKS: Tuple[str, ...] = (
    "MiniMax_H3_Episode_Batch.ipynb",
    "MiniMax_H3_Character_Swap_Batch.ipynb",
)

FORBIDDEN_VIDEO_TOKENS: Tuple[str, ...] = (
    "seed-vc",
    "Seed-VC",
    "ComfyUI_Seed-VC",
    "seed_vc",
    "RVC",
    "RVCEngineNode",
    "LoadRVCModelNode",
    "staged_rvc_files",
    "RoFormer",
    "MelBandRoFormer",
    "roformer",
    "WASAudioReverb",
    "was-node-suite",
    "TTS-Audio-Suite",
    "precision_override",
    "legacy_timbre",
    "<Audio ",
    "VAEEncodeAudio",
    "ImageToMask",
    "SetLatentNoiseMask",
    "VocalRemovalNode",
    "UnifiedVoiceChangerNode",
    "AudioMerge",
    "AudioAdjustVolume",
    "offload_minimax_vram_for_voice_swap",
)

FORBIDDEN_VIDEO_CELL5_TOKENS: Tuple[str, ...] = (
    "LoadAudio",
    "ref_audios",
    "VAEEncodeAudio",
    "ImageToMask",
    "SetLatentNoiseMask",
    "/free",
    "free_memory",
    "unload_models",
)

FORBIDDEN_QWEN_TOKENS: Tuple[str, ...] = (
    "QwenImage21Pipeline",
    "enable_model_cpu_offload",
    "TextEncodeQwenImageEdit",
    "TextEncodeQwenImageEditPlus",
    "Qwen-Image-2.1-Turbo",
    "mask_image=",
    "guidance_scale=",
    "ngrok",
    "cloudflared",
)

EXPECTED_WATERMARK_SHA16 = "beafb6fe63d99a60"
EXPECTED_VOICE_STUDIO_SHA16 = "b398ed2b5c599e49"
EXPECTED_VLLM_SHA16 = "e1218910a3c4471f"


def _load_nb(nb_name: str) -> dict:
    return json.loads((NOTEBOOK_DIR / nb_name).read_text(encoding="utf-8"))


def _cell_src(nb: dict, cell_idx: int) -> str:
    return "".join(nb["cells"][cell_idx].get("source") or [])


def _extract_cell1_pure_namespace(nb_name: str) -> Dict[str, Any]:
    """Executes Cell 1 strictly above column-0 `GCS_CLIENT = HeadlessGCSColabClient`."""
    nb = _load_nb(nb_name)
    c1_src = _cell_src(nb, 1)
    assert "GCS_CLIENT = HeadlessGCSColabClient" in c1_src, f"{nb_name} Cell 1 missing column-0 GCS_CLIENT boundary"
    head = c1_src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]
    filtered = [
        ln
        for ln in head.splitlines()
        if not ln.startswith(("import psutil", "import torch", "import numpy", "from PIL "))
    ]
    ns: Dict[str, Any] = {"__name__": f"__fs050_part5_{nb_name}_c1__"}
    exec(compile("\n".join(filtered), f"{nb_name}:cell1_pure", "exec"), ns)
    return ns


def _extract_cell_symbols(
    nb_name: str,
    cell_idx: int,
    *,
    func_names: set[str] = frozenset(),
    assign_names: set[str] = frozenset(),
    class_names: set[str] = frozenset(),
    extra_globals: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    nb = _load_nb(nb_name)
    src = _cell_src(nb, cell_idx)
    tree = ast.parse(src, filename=f"{nb_name}:cell{cell_idx}")
    selected: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in func_names:
            selected.append(node)
        elif isinstance(node, ast.ClassDef) and node.name in class_names:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            t_names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in assign_names for t in t_names):
                selected.append(node)

    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
        "json": json,
        "sys": sys,
        "time": time,
        "shutil": shutil,
        "Path": Path,
        "ACTIVE_PRECISION": "int8_convrot",
        "DIFFUSION_FILES": {
            "bf16": "diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors",
            "int8_convrot": "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
            "fp8_scaled": "diffusion_models/minimax_h3_ref2va_pruned_fp8_scaled.safetensors",
            "w6a8": "diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors",
        },
        "TEXT_ENCODER_FILE": "text_encoders/qwen3vl.safetensors",
        "VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_int8_convrot.safetensors",
        "ACTIVE_VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_int8_convrot.safetensors",
        "AUDIO_VAE_FILE": "vae/minimax_h3_audio_vae.safetensors",
        "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
        "REALISM_LORA_FILENAME": "h3-realism-people-t2v-i2v-r2v.safetensors",
        "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
        "TURBO8_LORA_REPO": "lightx2v/Minimax-h3-Turbo",
        "TURBO8_LORA_FILENAME": "minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
        "TURBO8_LORA_REL": "loras/minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
        "REF2VA_TURBO_LORA": "loras/minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
        "TURBO_STRENGTH": 1.0,
        "SHIFT_VIDEO": 6.0,
        "SHIFT_AUDIO": 3.0,
        "SAMPLER": "euler",
        "SCHEDULER": "simple",
        "STEPS": 8,
        "VRAM_GB": 40.0,
        "download_hf_weight": lambda *a, **k: "/tmp/mock.safetensors",
    }
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell{cell_idx}", "exec"), ns)
    return ns


class _InMemoryCASGCS:
    """Thread-safe OCC CAS in-memory GCS double compatible with notebook helpers and `platodoom.leases`."""

    def __init__(self, *, cas_abort_cls: type[BaseException] | None = None) -> None:
        self.bucket = "platodoom-test-bucket"
        self.auth_source = "unit-test"
        self._lock = threading.Lock()
        self._objects: Dict[str, Tuple[Any, int]] = {}
        self.download_calls: List[str] = []
        self._cas_abort_cls = cas_abort_cls

    def get_json(self, object_path: str, default: Any = None) -> Tuple[Any, str]:
        clean = str(object_path).lstrip("/")
        with self._lock:
            entry = self._objects.get(clean)
            if entry is None:
                return default, "0"
            data, gen = entry
            return json.loads(json.dumps(data)), str(gen)

    def put_json(self, object_path: str, payload: Any, *, if_generation_match: Optional[str] = None) -> dict:
        clean = str(object_path).lstrip("/")
        with self._lock:
            cur_gen = self._objects[clean][1] if clean in self._objects else 0
            if if_generation_match is not None and str(if_generation_match) != str(cur_gen):
                raise RuntimeError(f"PRECONDITION_FAILED_412 on {clean}")
            next_gen = cur_gen + 1
            self._objects[clean] = (json.loads(json.dumps(payload)), next_gen)
            return {"generation": str(next_gen)}

    def cas_update_json(self, object_path: str, mutator_fn, max_retries: int = 5) -> Tuple[dict, str]:
        for _ in range(max_retries + 1):
            cur, gen = self.get_json(object_path, default=None)
            try:
                nxt = mutator_fn(cur)
            except BaseException as exc:
                if self._cas_abort_cls is not None and isinstance(exc, self._cas_abort_cls):
                    raise
                raise
            try:
                written = self.put_json(object_path, nxt, if_generation_match=gen)
                return nxt, str(written["generation"])
            except RuntimeError as exc:
                if "PRECONDITION_FAILED_412" in str(exc):
                    continue
                raise
        raise RuntimeError(f"CAS conflict on {object_path}")

    def delete_object(self, object_path: str, ignore_missing: bool = True) -> None:
        clean = str(object_path).lstrip("/")
        with self._lock:
            if clean in self._objects:
                del self._objects[clean]
            elif not ignore_missing:
                raise FileNotFoundError(clean)

    def download_cached(self, object_path: str, cache_dir: Optional[Path] = None) -> Path:
        self.download_calls.append(str(object_path))
        dst = (Path(cache_dir) if cache_dir else Path(tempfile.gettempdir())) / Path(object_path).name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
        return dst


class TestFS050Part5ColabMediaNotebooks(unittest.TestCase):
    # ------------------------------------------------------------------
    # T1. Static Hygiene, Parity & Zero Remnants Across All 8 Notebooks
    # ------------------------------------------------------------------
    def test_t1_static_hygiene_parity_and_zero_remnants(self) -> None:
        wm_hashes: Dict[str, str] = {}

        for nb_name, exp_cells in EXPECTED_CELL_COUNTS.items():
            nb_path = NOTEBOOK_DIR / nb_name
            self.assertTrue(nb_path.is_file(), f"Missing tracked notebook {nb_name}")
            raw = nb_path.read_text(encoding="utf-8")
            sha16 = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
            nb = json.loads(raw)

            # Exact cell count invariant
            self.assertEqual(len(nb["cells"]), exp_cells, f"{nb_name} cell count drifted")

            # Secret & Seed-VC v1 guards
            fc._assert_notebook_has_no_hardcoded_secrets(nb, nb_name)
            if nb_name in VIDEO_NOTEBOOKS:
                fc._assert_episode_notebook_has_no_legacy_seed_vc_v1(nb, nb_name)

            # Clean code cells + valid Python AST + 0 hardcoded LLM system prompts
            all_cell_texts: List[str] = []
            for ci, cell in enumerate(nb["cells"]):
                src = _cell_src(nb, ci)
                all_cell_texts.append(src)
                self.assertNotIn("system_instruction", src, f"{nb_name} C{ci} must contain 0 hardcoded LLM system prompts")
                self.assertNotIn("You are an expert", src, f"{nb_name} C{ci} must contain 0 hardcoded LLM system prompts")
                if cell.get("cell_type") == "code":
                    self.assertEqual(cell.get("outputs"), [], f"{nb_name} C{ci} must have empty outputs")
                    self.assertIsNone(cell.get("execution_count"), f"{nb_name} C{ci} execution_count must be None")
                    tree = ast.parse(src, filename=f"{nb_name}:cell{ci}")
                    if nb_name in WATERMARK_CELL_MAP and ci == WATERMARK_CELL_MAP[nb_name]:
                        wm_defs = [
                            n for n in tree.body
                            if isinstance(n, ast.FunctionDef) and n.name == "_apply_platodoom_watermark_standalone"
                        ]
                        self.assertEqual(len(wm_defs), 1, f"{nb_name} C{ci} must define 1 top-level watermark helper")
                        fn_lines = src.splitlines()[wm_defs[0].lineno - 1 : wm_defs[0].end_lineno]
                        wm_hashes[nb_name] = hashlib.sha256("\n".join(fn_lines).encode("utf-8")).hexdigest()[:16]

            joined = "\n".join(all_cell_texts)

            # Video notebook zero-remnant & FFmpeg invariants
            if nb_name in VIDEO_NOTEBOOKS:
                for tok in FORBIDDEN_VIDEO_TOKENS:
                    self.assertNotIn(tok, joined, f"{nb_name} still contains forbidden legacy token {tok!r}")
                for pat in (r"seed[-_ ]vc", r"\brvc\b", r"roformer", r"wasaudioreverb", r"was-node-suite", r"tts-audio-suite", r"precision_override", r"legacy_timbre", r"<audio\s"):
                    self.assertEqual(re.findall(pat, joined, flags=re.IGNORECASE), [], f"{nb_name} matched forbidden regex {pat}")
                c4_src = _cell_src(nb, 4)
                c5_src = _cell_src(nb, 5)
                self.assertIn("--cache-none", c4_src)
                c4_ns = _extract_cell_symbols(nb_name, 4, assign_names={"REQUIRED_EPISODE_NODES"})
                self.assertEqual(len(c4_ns["REQUIRED_EPISODE_NODES"]), 29)
                for tok5 in FORBIDDEN_VIDEO_CELL5_TOKENS:
                    self.assertNotIn(tok5, c5_src, f"{nb_name} Cell 5 must not contain {tok5!r}")

            # Character Swap notebooks preserve legitimate source-video audio window
            if nb_name in ("MiniMax_H3_Character_Swap.ipynb", "MiniMax_H3_Character_Swap_Batch.ipynb"):
                self.assertIn('"ref_audios.ref_audio_0": ["window", 6]', _cell_src(nb, 5))

            # Qwen Image Studio forbidden token hygiene
            if nb_name == "Qwen_Image_2_1_Studio.ipynb":
                for tok_q in FORBIDDEN_QWEN_TOKENS:
                    self.assertNotIn(tok_q, joined, f"Qwen_Image_2_1_Studio.ipynb contains forbidden token {tok_q!r}")

            # Out-of-scope notebooks 100% untouched
            if nb_name == "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb":
                self.assertEqual(sha16, EXPECTED_VOICE_STUDIO_SHA16, "Voice_Studio notebook must remain untouched")
            if nb_name == "serve_sandcastle_vllm.ipynb":
                self.assertEqual(sha16, EXPECTED_VLLM_SHA16, "serve_sandcastle_vllm.ipynb must remain untouched")

        # 5-notebook byte-identical watermark invariant
        self.assertEqual(len(wm_hashes), 5)
        self.assertEqual(set(wm_hashes.values()), {EXPECTED_WATERMARK_SHA16}, f"Watermark hash mismatch: {wm_hashes}")

        # Cell 1 column-0 GCS_CLIENT boundary & FFmpeg audio mastering invariants across all 5 MiniMax notebooks
        for nb_name in WATERMARK_CELL_MAP:
            c1_src = _cell_src(_load_nb(nb_name), 1)
            self.assertIn("\nGCS_CLIENT = HeadlessGCSColabClient(", c1_src)
            raw_nb = (NOTEBOOK_DIR / nb_name).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"amix", raw_nb, flags=re.IGNORECASE), [])
            for hit in re.findall(r"alimiter=[^\"'\n\]]+", raw_nb):
                self.assertIn(":level=false", hit)

    # ------------------------------------------------------------------
    # T2. Live `RETIRED_VOICE_MODE` Fail-Fast Execution (All 3 Video NBs)
    # ------------------------------------------------------------------
    def test_t2_live_retired_voice_mode_fail_fast(self) -> None:
        graph_map = {
            "MiniMax_H3_Episode_Engine.ipynb": ("build_realism_production_graph", "build_realism_relay_clip_graph"),
            "MiniMax_H3_Episode_Batch.ipynb": ("build_episode_clip_graph", "build_episode_relay_clip_graph"),
            "MiniMax_H3_Prompt_Lab_Turbo8.ipynb": ("build_turbo8_clip_graph", "build_turbo8_relay_clip_graph"),
        }

        for nb_name in VIDEO_NOTEBOOKS:
            c1_ns = _extract_cell1_pure_namespace(nb_name)
            assert_native = c1_ns["assert_pure_native_video_audio_nb"]
            is_batch = nb_name == "MiniMax_H3_Episode_Batch.ipynb"
            err_cls = c1_ns["StructuralJobError"] if is_batch else None
            exp_exc = c1_ns["StructuralJobError"] if is_batch else ValueError

            # Clean pure-native manifest + EC-14 visual character ref carrying voice_id / default_character_ref PASSES
            clean_ep = {
                "episode_id": "ep_native_ok",
                "voice_mode": "native",
                "clips": [
                    {
                        "clip_index": 1,
                        "prompt": "summary:\n[reference generation] <Subject 1> speaks: <d>Hold the gate!</d>",
                        "dialogue_mode": "dialogue_allowed",
                        "references": [
                            {
                                "name": "hero.png",
                                "object_path": "refs/people/hero.png",
                                "default_character_ref": "char_hero",
                                "voice_id": "voice_hero_01",
                            }
                        ],
                    }
                ],
            }
            self.assertEqual(assert_native(clean_ep, error_cls=err_cls), "native")

            # Every retired legacy video voice payload fails fast with RETIRED_VOICE_MODE
            retired_payloads = [
                {"voice_mode": "voice_swap", "clips": []},
                {"voice_mode": "precision_override", "clips": []},
                {"voice_mode": "legacy_timbre", "clips": []},
                {"clips": [{"clip_index": 1, "voice_mode": "voice_swap"}]},
                {"clips": [{"clip_index": 1, "voice_swap": {"voice_id": "v1"}}]},
                {"clips": [{"clip_index": 1, "voice_references": [{"name": "v.wav"}]}]},
                {"clips": [{"clip_index": 1, "voice_refs": ["refs/voices/v.wav"]}]},
                {"clips": [{"clip_index": 1, "voices": ["v1"]}]},
                {"assets": {"voices": [{"name": "v.wav"}]}, "clips": []},
                {"clips": [{"clip_index": 1, "references": [{"category": "voices", "name": "v.wav"}]}]},
                {"clips": [{"clip_index": 1, "dialogue_track": {"mode": "voice_studio_locked", "lines": [{"text": "hi"}]}}]},
                {"clips": [{"clip_index": 1, "dialogue_track": {"assembled_guide_32k_gcs_path": "x.wav"}}]},
                {"clips": [{"clip_index": 1, "prompt": "Subject uses <Audio 1> voice."}]},
                {"clips": [{"clip_index": 1, "situation": "Speak like <audio 2>."}]},
            ]
            def _assert_retired_exc(exc: BaseException) -> None:
                if is_batch:
                    self.assertEqual(exc.code, "RETIRED_VOICE_MODE")
                else:
                    self.assertIn("RETIRED_VOICE_MODE", str(exc))

            for payload in retired_payloads:
                with self.assertRaises(exp_exc, msg=f"{nb_name} failed to reject {payload!r}") as ctx:
                    assert_native(payload, error_cls=err_cls)
                _assert_retired_exc(ctx.exception)

            # Voice asset resolution in resolve_manifest_asset_gcs_path also fails fast
            with self.assertRaises(exp_exc) as ctx_res:
                c1_ns["resolve_manifest_asset_gcs_path"]({"category": "voices", "name": "v.wav"}, channel_id="kc")
            _assert_retired_exc(ctx_res.exception)

            # Graph builders reject audio refs / retired kwargs / <Audio N> and emit 0 LoadAudio / ref_audios
            single_name, relay_name = graph_map[nb_name]
            c5_funcs = {
                "resolve_clip_continuation_nb",
                "require_probed_vram_gb",
                "strip_realism_trigger_from_prompt",
                "ensure_realism_trigger_in_prompt",
                single_name,
                relay_name,
            }
            c5_extra = {
                "assert_pure_native_video_audio_nb": assert_native,
                "is_talking_clip_nb": c1_ns["is_talking_clip_nb"],
                "resolve_clip_realism_lora_active_nb": c1_ns["resolve_clip_realism_lora_active_nb"],
            }
            if is_batch:
                c5_extra["StructuralJobError"] = c1_ns["StructuralJobError"]
            c5_ns = _extract_cell_symbols(
                nb_name,
                5,
                func_names=c5_funcs,
                assign_names={
                    "MAX_VISUAL_REFS_PER_CLIP",
                    "MAX_CLIP_NUM_FRAMES",
                    "CONTINUATION_OVERLAP_FRAMES",
                    "CONTINUATION_OVERLAP_VIDEO_TOKENS",
                    "CONTINUATION_OVERLAP_AUDIO_TOKENS",
                    "CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES",
                    "CONTINUATION_EXTENSION_STRIDE_FRAMES",
                    "VALID_CHAIN_EXTENSION_FRAMES",
                    "CHAIN_CONTINUATION_PRESETS",
                    "RELAY_VIDEO_MAX_CRF",
                },
                extra_globals=c5_extra,
            )

            if "ensure_realism_trigger_in_prompt" in c5_ns:
                with self.assertRaises(exp_exc) as ctx_tr:
                    c5_ns["ensure_realism_trigger_in_prompt"]("summary:\nTest", has_audio_refs=True)
                _assert_retired_exc(ctx_tr.exception)

            def _base_single_kw(**overrides: Any) -> Dict[str, Any]:
                if nb_name == "MiniMax_H3_Episode_Engine.ipynb":
                    kw: Dict[str, Any] = dict(
                        prompt="summary:\n[reference generation] A knight walks in rain.",
                        ref_image_names=["pic1.png"],
                        width=768,
                        height=1344,
                        num_frames=124,
                        seed=42,
                        steps=30,
                        realism_strength=0.75,
                        video_crf=14.0,
                        clip_label="clip_01",
                        use_realism_lora=True,
                        vram_gb=40.0,
                    )
                elif nb_name == "MiniMax_H3_Episode_Batch.ipynb":
                    kw = dict(
                        prompt="summary:\n[reference generation] A knight walks in rain.",
                        ref_image_names=["pic1.png"],
                        width=768,
                        height=1344,
                        num_frames=124,
                        seed=42,
                        use_turbo=False,
                        steps=30,
                        realism_strength=0.75,
                        video_crf=14.0,
                        clip_label="clip_01",
                        use_realism_lora=True,
                        vram_gb=40.0,
                    )
                else:
                    kw = dict(
                        prompt="summary:\n[reference generation] A knight walks in rain.",
                        staged_names=["pic1.png"],
                        width=544,
                        height=960,
                        num_frames=124,
                        seed=42,
                        clip_prefix="draft_01",
                        vram_gb=40.0,
                    )
                kw.update(overrides)
                return kw

            g_ok = c5_ns[single_name](**_base_single_kw())
            self.assertNotIn("LoadAudio", [n.get("class_type") for n in g_ok.values()])
            self.assertFalse(any(k.startswith("ref_audios") for k in g_ok["6"]["inputs"]))

            audio_kw = "staged_audio_names" if nb_name == "MiniMax_H3_Prompt_Lab_Turbo8.ipynb" else "ref_audio_names"
            for bad_over in (
                {audio_kw: ["voice1.wav"]},
                {"voice_mode": "voice_swap"},
                {"voice_mode": "precision_override"},
                {"dialogue_guide_audio_name": "guide.wav"},
                {"hard_audio_mask_image_name": "mask.png"},
                {"prompt": "summary:\n<Audio 1> speaks."},
            ):
                with self.assertRaises(exp_exc, msg=f"{nb_name} {single_name} must reject {bad_over}") as ctx_g:
                    c5_ns[single_name](**_base_single_kw(**bad_over))
                _assert_retired_exc(ctx_g.exception)

            # Visual ref cap 1..9 enforced
            img_kw = "staged_names" if nb_name == "MiniMax_H3_Prompt_Lab_Turbo8.ipynb" else "ref_image_names"
            with self.assertRaises(ValueError):
                c5_ns[single_name](**_base_single_kw(**{img_kw: []}))
            with self.assertRaises(ValueError):
                c5_ns[single_name](**_base_single_kw(**{img_kw: [f"p{i}.png" for i in range(10)]}))

    # ------------------------------------------------------------------
    # T3. Live Per-Clip Realism LoRA Router (Mixed Chapter + Boot Skip)
    # ------------------------------------------------------------------
    def test_t3_live_per_clip_realism_lora_router(self) -> None:
        mixed_clips = [
            {
                "clip_index": 1,
                "prompt": "subject_definitions:\nHero.\n\nsummary:\n[reference generation] Silent walk through fog.",
                "dialogue_mode": "non_verbal_only",
                "realism_lora_active": True,
                "ref_image_names": ["p1.png"],
                "num_frames": 124,
                "seed": 1001,
            },
            {
                "clip_index": 2,
                "prompt": "subject_definitions:\nHero.\n\nsummary:\n[reference generation] r34l1sm <d>Sound the alarm!</d>",
                "dialogue_mode": "dialogue_allowed",
                "dialogue": [{"speaker": "Hero", "text": "Sound the alarm!"}],
                "realism_lora_active": False,
                "ref_image_names": ["p1.png"],
                "num_frames": 124,
                "seed": 1002,
            },
            {
                "clip_index": 3,
                "prompt": "subject_definitions:\nHero.\n\nsummary:\n[reference generation] Wide shot over battlements.",
                "dialogue_mode": "non_verbal_only",
                "ref_image_names": ["p1.png"],
                "num_frames": 124,
                "seed": 1003,
            },
        ]

        # Engine & Batch mixed photorealistic realism_30step chapter (standalone + relay)
        for nb_name, single_fn, relay_fn, is_batch in (
            ("MiniMax_H3_Episode_Engine.ipynb", "build_realism_production_graph", "build_realism_relay_clip_graph", False),
            ("MiniMax_H3_Episode_Batch.ipynb", "build_episode_clip_graph", "build_episode_relay_clip_graph", True),
        ):
            c1_ns = _extract_cell1_pure_namespace(nb_name)
            extra = {
                "assert_pure_native_video_audio_nb": c1_ns["assert_pure_native_video_audio_nb"],
                "is_talking_clip_nb": c1_ns["is_talking_clip_nb"],
                "resolve_clip_realism_lora_active_nb": c1_ns["resolve_clip_realism_lora_active_nb"],
            }
            if is_batch:
                extra["StructuralJobError"] = c1_ns["StructuralJobError"]
            c5_ns = _extract_cell_symbols(
                nb_name,
                5,
                func_names={
                    "resolve_clip_continuation_nb",
                    "require_probed_vram_gb",
                    "strip_realism_trigger_from_prompt",
                    "ensure_realism_trigger_in_prompt",
                    single_fn,
                    relay_fn,
                },
                assign_names={
                    "MAX_VISUAL_REFS_PER_CLIP",
                    "MAX_CLIP_NUM_FRAMES",
                    "CONTINUATION_OVERLAP_FRAMES",
                    "CONTINUATION_OVERLAP_VIDEO_TOKENS",
                    "CONTINUATION_OVERLAP_AUDIO_TOKENS",
                    "CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES",
                    "CONTINUATION_EXTENSION_STRIDE_FRAMES",
                    "VALID_CHAIN_EXTENSION_FRAMES",
                    "CHAIN_CONTINUATION_PRESETS",
                    "RELAY_VIDEO_MAX_CRF",
                },
                extra_globals=extra,
            )

            for cl in mixed_clips:
                buf = io.StringIO()
                kw_relay: Dict[str, Any] = dict(
                    clip=cl,
                    relay_role="unchained",
                    width=768,
                    height=1344,
                    steps=30,
                    realism_strength=0.75,
                    video_crf=14.0,
                    output_prefix=f"ep_c{cl['clip_index']}",
                    use_realism_lora=True,
                    shift_video=12.0,
                    shift_audio=3.0,
                    vram_gb=40.0,
                    scheduler="beta",
                )
                if is_batch:
                    kw_relay["use_turbo"] = False
                with redirect_stdout(buf):
                    g, _ = c5_ns[relay_fn](**kw_relay)
                out_log = buf.getvalue()

                if cl["clip_index"] in (1, 3):
                    self.assertIn("17", g, f"{nb_name} Clip {cl['clip_index']} must load Realism LoRA")
                    self.assertEqual(g["17"]["class_type"], "LoraLoaderModelOnly")
                    self.assertEqual(g["17"]["inputs"]["strength_model"], 0.75)
                    self.assertNotIn("18", g)
                    self.assertIn("r34l1sm", g["6"]["inputs"]["prompt"])
                    self.assertEqual(g["9"]["inputs"]["scheduler"], "beta")
                else:
                    self.assertNotIn("17", g, f"{nb_name} talking Clip 2 must bypass Realism LoRA")
                    self.assertIn("18", g)
                    self.assertEqual(g["18"]["class_type"], "MiniMaxH3SigmaShift")
                    self.assertEqual(g["18"]["inputs"]["shift_video"], 12.0)
                    self.assertEqual(g["18"]["inputs"]["shift_audio"], 3.0)
                    self.assertNotIn("r34l1sm", g["6"]["inputs"]["prompt"].lower())
                    self.assertEqual(g["9"]["inputs"]["scheduler"], "simple")
                    self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", out_log)

            # Also verify <d> tag alone (without dialogue_mode='dialogue_allowed') bypasses Realism LoRA!
            dtag_clip = {
                "clip_index": 4,
                "prompt": "summary:\n[reference generation] r34l1sm <d>Wait!</d>",
                "ref_image_names": ["p1.png"],
                "num_frames": 124,
                "seed": 1004,
            }
            kw_d = dict(
                clip=dtag_clip,
                relay_role="unchained",
                width=768,
                height=1344,
                steps=30,
                realism_strength=0.75,
                video_crf=14.0,
                output_prefix="ep_c4",
                use_realism_lora=True,
                vram_gb=40.0,
                scheduler="beta",
            )
            if is_batch:
                kw_d["use_turbo"] = False
            g_d, _ = c5_ns[relay_fn](**kw_d)
            self.assertNotIn("17", g_d)
            self.assertEqual(g_d["18"]["class_type"], "MiniMaxH3SigmaShift")
            self.assertNotIn("r34l1sm", g_d["6"]["inputs"]["prompt"].lower())
            self.assertEqual(g_d["9"]["inputs"]["scheduler"], "simple")

        # Engine Cell 3: downloads Realism LoRA on mixed chapter, skips ONLY when ALL clips are talking
        eng_c1 = _extract_cell1_pure_namespace("MiniMax_H3_Episode_Engine.ipynb")
        eng_c3 = _extract_cell_symbols(
            "MiniMax_H3_Episode_Engine.ipynb",
            3,
            func_names={"should_download_episode_realism_lora"},
            extra_globals={
                "assert_pure_native_video_audio_nb": eng_c1["assert_pure_native_video_audio_nb"],
                "resolve_clip_realism_lora_active_nb": eng_c1["resolve_clip_realism_lora_active_nb"],
            },
        )
        flags_real = {"profile_id": "realism_30step", "use_realism_lora": True, "steps": 30, "scheduler": "beta"}
        self.assertTrue(
            eng_c3["should_download_episode_realism_lora"]({"clips": mixed_clips}, boot_render_flags=flags_real),
            "Mixed chapter with silent clips MUST download Realism LoRA",
        )
        buf_all_talk = io.StringIO()
        with redirect_stdout(buf_all_talk):
            need_all_talk = eng_c3["should_download_episode_realism_lora"](
                {"clips": [mixed_clips[1]]},
                boot_render_flags=flags_real,
            )
        self.assertFalse(need_all_talk, "All-talking chapter MUST skip Realism LoRA boot download")
        self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", buf_all_talk.getvalue())

        # Prompt Lab Turbo8 always strips r34l1sm
        t8_c5 = _extract_cell_symbols("MiniMax_H3_Prompt_Lab_Turbo8.ipynb", 5, func_names={"build_turbo8_clip_graph"})
        g_t8 = t8_c5["build_turbo8_clip_graph"](
            prompt="summary:\n[reference generation] r34l1sm Action beat.",
            staged_names=["p1.png"],
            width=544,
            height=960,
            num_frames=124,
            seed=99,
            clip_prefix="draft_01",
            vram_gb=40.0,
        )
        self.assertNotIn("r34l1sm", g_t8["6"]["inputs"]["prompt"].lower())

    # ------------------------------------------------------------------
    # T4. Live Direct Studio 5 s OCC Heartbeat & Unconditional `finally`
    # ------------------------------------------------------------------
    def test_t4_live_direct_studio_heartbeat_and_finally_teardown(self) -> None:
        for nb_name in DIRECT_STUDIO_NOTEBOOKS:
            c1_ns = _extract_cell1_pure_namespace(nb_name)
            self.assertEqual(c1_ns["DIRECT_STUDIO_ACTIVE_PATH"], "direct_studio/session/active.json")
            self.assertEqual(c1_ns["DIRECT_STUDIO_NOTEBOOK_NAME"], nb_name)

            # Live OCC CAS test across normal completion, induced exception, and KeyboardInterrupt
            for scenario in ("completed", "error", "cancelled"):
                gcs = _InMemoryCASGCS(cas_abort_cls=c1_ns["_CASAbort"])
                sid = f"ds_test_{scenario}_{nb_name[:8]}"
                wtok = f"wt_test_{scenario}"
                t0 = time.monotonic()

                claimed = c1_ns["claim_direct_studio_session"](
                    gcs,
                    session_id=sid,
                    worker_token=wtok,
                    notebook_name=nb_name,
                    channel_id="knightcore",
                    target_id="target_01",
                    gpu_name="NVIDIA A100-SXM4-40GB",
                    gpu_vram_gb=40.0,
                    state="booting",
                )
                self.assertEqual(claimed["state"], "booting")

                # Plane 1 lock probe MUST detect live Direct Studio session as BUSY
                p1_live = leases._probe_plane1_gcs_active(gcs=gcs, now_epoch=time.time())
                self.assertTrue(p1_live["busy"], f"{nb_name}/{scenario}: Plane 1 must report busy while live")
                self.assertEqual(p1_live["holder"]["remote_state_ref"], "direct_studio/session/active.json")
                self.assertEqual(p1_live["holder"]["notebook_name"], nb_name)

                hb = c1_ns["DirectStudioHeartbeatThread"](
                    gcs,
                    session_id=sid,
                    worker_token=wtok,
                    interval_sec=0.05,
                    initial_state="booting",
                    channel_id="knightcore",
                    target_id="target_01",
                ).start()
                self.assertTrue(hb.set_state(state="rendering", message="Rendering live clip..."))
                time.sleep(0.08)

                unassign_calls = {"count": 0}
                captured = io.StringIO()

                def _body() -> str:
                    if scenario == "completed":
                        return "published_ok"
                    if scenario == "error":
                        raise RuntimeError("Induced GPU render crash")
                    raise KeyboardInterrupt("Operator cancelled Colab run")

                with redirect_stdout(captured):
                    if scenario == "completed":
                        res, rec = c1_ns["run_direct_studio_lifecycle"](
                            _body,
                            gcs=gcs,
                            session_id=sid,
                            worker_token=wtok,
                            notebook_name=nb_name,
                            channel_id="knightcore",
                            target_id_fn=lambda: "target_01",
                            started_mono=t0,
                            heartbeat=hb,
                            invoke_unassign=True,
                            unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                            flush_sleep_sec=0.0,
                        )
                        self.assertEqual(res, "published_ok")
                        self.assertTrue(rec["ok"])
                    elif scenario == "error":
                        with self.assertRaises(RuntimeError):
                            c1_ns["run_direct_studio_lifecycle"](
                                _body,
                                gcs=gcs,
                                session_id=sid,
                                worker_token=wtok,
                                notebook_name=nb_name,
                                channel_id="knightcore",
                                target_id_fn=lambda: "target_01",
                                started_mono=t0,
                                heartbeat=hb,
                                invoke_unassign=True,
                                unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                                flush_sleep_sec=0.0,
                            )
                    else:
                        with self.assertRaises(KeyboardInterrupt):
                            c1_ns["run_direct_studio_lifecycle"](
                                _body,
                                gcs=gcs,
                                session_id=sid,
                                worker_token=wtok,
                                notebook_name=nb_name,
                                channel_id="knightcore",
                                target_id_fn=lambda: "target_01",
                                started_mono=t0,
                                heartbeat=hb,
                                invoke_unassign=True,
                                unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                                flush_sleep_sec=0.0,
                            )

                # Verify single unassign + idempotency
                self.assertEqual(unassign_calls["count"], 1, f"{nb_name}/{scenario}: unassign must fire exactly once")
                c1_ns["emit_direct_studio_receipt_and_unassign"](
                    gcs,
                    session_id=sid,
                    worker_token=wtok,
                    notebook_name=nb_name,
                    stop_reason=scenario,
                    ok=(scenario == "completed"),
                    started_mono=t0,
                    invoke_unassign=True,
                    unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                    flush_sleep_sec=0.0,
                )
                self.assertEqual(unassign_calls["count"], 1, f"{nb_name}/{scenario}: teardown must be idempotent")

                # Verify receipt parsed by films_colab.parse_direct_studio_receipt_from_output
                parsed_rec = fc.parse_direct_studio_receipt_from_output(captured.getvalue())
                self.assertIsNotNone(parsed_rec, f"{nb_name}/{scenario}: missing PLATODOOM_DIRECT_STUDIO_RECEIPT_JSON")
                self.assertTrue(parsed_rec["unassign_invoked"])
                self.assertEqual(parsed_rec["stop_reason"], scenario)
                self.assertEqual(parsed_rec["final_state"], "offline")
                self.assertEqual(parsed_rec["ok"], scenario == "completed")

                # Verify active.json transitioned to offline & Plane 1 now reports idle + terminal verified
                active_doc, _ = gcs.get_json("direct_studio/session/active.json")
                self.assertEqual(active_doc["state"], "offline")
                self.assertTrue(active_doc["unassign_invoked"])
                self.assertEqual(active_doc["stop_reason"], scenario)

                p1_after = leases._probe_plane1_gcs_active(gcs=gcs, now_epoch=time.time())
                self.assertFalse(p1_after["busy"], f"{nb_name}/{scenario}: Plane 1 must be idle after teardown")
                self.assertTrue(
                    leases._open_tab_terminal_verified_in_plane1(
                        {"remote_state_ref": "direct_studio/session/active.json", "session_id": sid},
                        p1_after["records"],
                    )
                )

            # Verify OCC fencing: foreign (session_id, worker_token) supersedes heartbeat without overwrite
            gcs_fence = _InMemoryCASGCS(cas_abort_cls=c1_ns["_CASAbort"])
            c1_ns["claim_direct_studio_session"](
                gcs_fence,
                session_id="ds_old",
                worker_token="wt_old",
                notebook_name=nb_name,
                state="running",
            )
            hb_old = c1_ns["DirectStudioHeartbeatThread"](
                gcs_fence,
                session_id="ds_old",
                worker_token="wt_old",
                interval_sec=0.5,
            )
            # Foreign session takes over active.json
            c1_ns["claim_direct_studio_session"](
                gcs_fence,
                session_id="ds_new",
                worker_token="wt_new",
                notebook_name=nb_name,
                state="booting",
            )
            self.assertFalse(hb_old.beat_once())
            self.assertTrue(hb_old.superseded_event.is_set())
            # Old session teardown MUST NOT overwrite new session's active.json
            c1_ns["emit_direct_studio_receipt_and_unassign"](
                gcs_fence,
                session_id="ds_old",
                worker_token="wt_old",
                notebook_name=nb_name,
                stop_reason="error",
                ok=False,
                invoke_unassign=True,
                unassign_fn=lambda: None,
                flush_sleep_sec=0.0,
            )
            cur_doc, _ = gcs_fence.get_json("direct_studio/session/active.json")
            self.assertEqual(cur_doc["session_id"], "ds_new")
            self.assertEqual(cur_doc["state"], "booting")

            # AST verification of multi-cell except BaseException + final-cell unconditional finally teardown
            nb = _load_nb(nb_name)
            last_idx = len(nb["cells"]) - 1
            for ci in range(2, last_idx):
                src_i = _cell_src(nb, ci)
                self.assertIn("except BaseException", src_i, f"{nb_name} C{ci} missing except BaseException teardown")
                self.assertIn("emit_direct_studio_receipt_and_unassign(", src_i)
            final_src = _cell_src(nb, last_idx)
            final_tree = ast.parse(final_src, filename=f"{nb_name}:C{last_idx}")
            has_final_try_finally = any(
                isinstance(st, ast.Try) and bool(st.finalbody)
                and any(
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "package_and_publish_web_delivery"
                    for bd in st.body
                    for call in ast.walk(bd)
                )
                and any(
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "emit_direct_studio_receipt_and_unassign"
                    for fb in st.finalbody
                    for call in ast.walk(fb)
                )
                for st in final_tree.body
            )
            self.assertTrue(
                has_final_try_finally,
                f"{nb_name} C{last_idx} missing top-level try/finally publishing web delivery before teardown",
            )
            self.assertLess(
                final_src.index("package_and_publish_web_delivery("),
                final_src.rindex("emit_direct_studio_receipt_and_unassign("),
                f"{nb_name} C{last_idx} must publish web delivery BEFORE final teardown",
            )
            if nb_name == "MiniMax_H3_Character_Swap.ipynb":
                self.assertIn("mask_preview_only", _cell_src(nb, 1))
                self.assertIn("mask_preview_ready", final_src)
                self.assertIn("full_swap", final_src)

    # ------------------------------------------------------------------
    # T5. `{FIFO Batch Notebook}` Alignment (`Episode_Batch` & `Swap_Batch`)
    # ------------------------------------------------------------------
    def test_t5_fifo_batch_notebooks_alignment(self) -> None:
        for nb_name in FIFO_BATCH_NOTEBOOKS:
            c1_ns = _extract_cell1_pure_namespace(nb_name)
            self.assertEqual(c1_ns["LEASE_TTL_SEC"], 900)
            self.assertEqual(c1_ns["HEARTBEAT_INTERVAL_SEC"], 60)
            self.assertEqual(c1_ns["SESSION_SOFT_LIMIT_SEC"], 36000)
            self.assertGreaterEqual(float(c1_ns["NVME_MIN_FREE_GB"]), 15.0)

            # Verify refs/state_variants/ & channels/<cid>/sets/ path resolution
            res_fn = c1_ns["resolve_manifest_asset_gcs_path"]
            self.assertEqual(
                res_fn({"object_path": "refs/state_variants/char_01/abc123.png"}, channel_id="kc"),
                "refs/state_variants/char_01/abc123.png",
            )
            self.assertEqual(
                res_fn({"drive_rel_path": "channels/kc/sets/throne.png"}, channel_id="kc"),
                "channels/kc/sets/throne.png",
            )

            # Verify live emit_batch_receipt_and_unassign idempotency & unassign_fn invocation
            unassign_calls = {"count": 0}
            buf = io.StringIO()
            with redirect_stdout(buf):
                rec1 = c1_ns["emit_batch_receipt_and_unassign"](
                    stop_reason="queue_empty",
                    jobs_completed=2,
                    jobs_failed=0,
                    jobs_requeued=0,
                    clips_rendered=4,
                    completed_ids=["j1", "j2"],
                    failed_ids=[],
                    unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                    flush_sleep_sec=0.0,
                )
                rec2 = c1_ns["emit_batch_receipt_and_unassign"](
                    stop_reason="queue_empty",
                    jobs_completed=2,
                    jobs_failed=0,
                    jobs_requeued=0,
                    clips_rendered=4,
                    completed_ids=["j1", "j2"],
                    failed_ids=[],
                    unassign_fn=lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1),
                    flush_sleep_sec=0.0,
                )
            self.assertEqual(unassign_calls["count"], 1)
            self.assertEqual(rec1, rec2)
            parsed = fc.parse_batch_receipt_from_output(buf.getvalue())
            self.assertIsNotNone(parsed)
            self.assertTrue(parsed["unassign_invoked"])
            self.assertEqual(parsed["session_soft_limit_sec"], 36000)

            nb = _load_nb(nb_name)
            c1_src = _cell_src(nb, 1)
            c5_src = _cell_src(nb, 5)
            self.assertIn("package_and_publish_web_delivery", c1_src)
            self.assertIn("emit_batch_receipt_and_unassign(", c5_src)
            self.assertIn("except BaseException", c5_src)
            if nb_name == "MiniMax_H3_Episode_Batch.ipynb":
                self.assertIn("SESSION_SOFT_LIMIT_HANDOFF", c1_src)
                c5_const = _extract_cell_symbols(nb_name, 5, assign_names={"MIN_RELAY_HOST_RAM_GB"})
                self.assertGreaterEqual(float(c5_const["MIN_RELAY_HOST_RAM_GB"]), 12.0)

    # ------------------------------------------------------------------
    # T6. `Qwen_Image_2_1_Studio.ipynb` Alignment
    # ------------------------------------------------------------------
    def test_t6_qwen_image_studio_alignment(self) -> None:
        nb_name = "Qwen_Image_2_1_Studio.ipynb"
        nb = _load_nb(nb_name)
        c1_src = _cell_src(nb, 1)
        c2_src = _cell_src(nb, 2)
        c3_src = _cell_src(nb, 3)
        c4_src = _cell_src(nb, 4)

        # Boot-crash teardown in Cells 2 & 3 + WORKER_LOST orphan recovery in Cell 4
        for ci, src in ((2, c2_src), (3, c3_src)):
            self.assertIn("except BaseException", src, f"Qwen C{ci} missing boot-crash teardown")
            self.assertIn("emit_image_studio_receipt_and_unassign(", src, f"Qwen C{ci} must emit receipt & unassign on boot crash")
        self.assertIn('"WORKER_LOST"', c4_src)

        # Live import of Cells 1 & 4 under PLATODOOM_NOTEBOOK_IMPORT_ONLY=1
        old_flag = os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY")
        os.environ["PLATODOOM_NOTEBOOK_IMPORT_ONLY"] = "1"
        try:
            q_ns: Dict[str, Any] = {"__name__": "__fs050_part5_qwen__"}
            exec(compile(c1_src, "qwen:c1", "exec"), q_ns)
            exec(compile(c4_src, "qwen:c4", "exec"), q_ns)
        finally:
            if old_flag is None:
                os.environ.pop("PLATODOOM_NOTEBOOK_IMPORT_ONLY", None)
            else:
                os.environ["PLATODOOM_NOTEBOOK_IMPORT_ONLY"] = old_flag

        val_path = q_ns["validate_image_studio_reference_path"]
        # Permitted paths (including Phase 2 refs/state_variants/ & 4-segment channels/<cid>/sets/<file>)
        for ok_path in (
            "image_studio/uploads/u1.png",
            "image_studio/jobs/j1/out_01.png",
            "refs/people/hero.png",
            "refs/state_variants/char_01/a1b2c3d4e5f6.png",
            "channels/knightcore/sets/throne_room.png",
        ):
            self.assertEqual(val_path(ok_path), ok_path)

        # Rejected traversal / unsafe paths -> INVALID_MEDIA_PATH
        for bad_path in ("", "   ", "../secret.png", "refs/../secret.png", "refs/./a.png", "refs\\a.png", "/refs/a.png", "refs//a.png", "refs/a\x00.png"):
            with self.assertRaises(ValueError, msg=f"Must reject {bad_path!r}") as ctx_inv:
                val_path(bad_path)
            self.assertIn("INVALID_MEDIA_PATH", str(ctx_inv.exception))

        # Rejected out-of-scope prefixes -> FORBIDDEN_MEDIA_PATH
        for forb_path in (
            "channels/knightcore/episodes/ep1/clip_01.png",
            "channels/knightcore/sets/nested/sub.png",
            "queue/episodes/job1.json",
            "studio_assets/platodoom_logo.png",
        ):
            with self.assertRaises(ValueError, msg=f"Must forbid {forb_path!r}") as ctx_forb:
                val_path(forb_path)
            self.assertIn("FORBIDDEN_MEDIA_PATH", str(ctx_forb.exception))

        # Live execute_single_image_studio_job fail-fast checks with ZERO GCS downloads
        tmp_dir = Path(tempfile.mkdtemp(prefix="fs050_p5_qwen_"))
        try:
            q_ns["comfy_free_memory"] = lambda *a, **k: None
            cases = [
                (
                    "too_many_refs",
                    {
                        "job_id": "j_11refs",
                        "prompt": "test",
                        "num_images_per_prompt": 1,
                        "references": [{"gcs_object_path": f"refs/people/p{i}.png"} for i in range(11)],
                    },
                    "TOO_MANY_REFERENCE_IMAGES",
                ),
                (
                    "forbidden_prefix",
                    {
                        "job_id": "j_forb",
                        "prompt": "test",
                        "num_images_per_prompt": 1,
                        "references": [{"gcs_object_path": "channels/knightcore/episodes/ep1/x.png"}],
                    },
                    "FORBIDDEN_MEDIA_PATH",
                ),
                (
                    "traversal",
                    {
                        "job_id": "j_trav",
                        "prompt": "test",
                        "num_images_per_prompt": 1,
                        "references": [{"gcs_object_path": "refs/../secrets.json"}],
                    },
                    "INVALID_MEDIA_PATH",
                ),
                (
                    "bad_num_0",
                    {"job_id": "j_num0", "prompt": "test", "num_images_per_prompt": 0, "references": []},
                    "INVALID_NUM_IMAGES",
                ),
                (
                    "bad_num_5",
                    {"job_id": "j_num5", "prompt": "test", "num_images_per_prompt": 5, "references": []},
                    "INVALID_NUM_IMAGES",
                ),
            ]
            for label, job_doc, exp_code in cases:
                gcs = _InMemoryCASGCS(cas_abort_cls=q_ns["_CASAbort"])
                jid = job_doc["job_id"]
                gcs.put_json(f"image_studio/jobs/{jid}/job.json", dict(job_doc, status="running"))
                gcs.put_json(f"image_studio/inbox/{jid}.json", {"job_id": jid})
                outcome, should_exit, _, _ = q_ns["execute_single_image_studio_job"](
                    gcs,
                    comfy_url="http://127.0.0.1:8188",
                    comfy_proc=None,
                    comfy_dir=tmp_dir / "comfy",
                    model_files={},
                    job=job_doc,
                    session_id="img_s1",
                    session_started_epoch=time.time(),
                    heartbeat=None,
                    work_dir=tmp_dir / "work",
                    cache_dir=tmp_dir / "cache",
                )
                self.assertEqual(outcome, "failed", f"{label} must fail fast")
                self.assertFalse(should_exit)
                self.assertEqual(gcs.download_calls, [], f"{label} must perform 0 GCS downloads")
                saved_job, _ = gcs.get_json(f"image_studio/jobs/{jid}/job.json")
                self.assertEqual(saved_job["status"], "failed")
                self.assertEqual(saved_job["error"]["code"], exp_code, f"{label} wrong error code: {saved_job['error']}")

            # Verify emit_image_studio_receipt_and_unassign transitions active.json offline & emits receipt
            gcs_r = _InMemoryCASGCS(cas_abort_cls=q_ns["_CASAbort"])
            q_ns["claim_image_studio_session"](
                gcs_r,
                session_id="img_sess_ok",
                worker_token="wt_img_ok",
                hw_info={"gpu_name": "A100", "gpu_vram_gb": 40.0, "host_ram_gb": 80.0, "execution_mode": "dynamic_vram"},
            )
            unassign_q = {"count": 0}
            buf_q = io.StringIO()
            with redirect_stdout(buf_q):
                q_ns["emit_image_studio_receipt_and_unassign"](
                    gcs_r,
                    session_id="img_sess_ok",
                    worker_token="wt_img_ok",
                    stop_reason="idle_timeout",
                    jobs_completed=3,
                    jobs_failed=0,
                    invoke_unassign=True,
                    unassign_fn=lambda: unassign_q.__setitem__("count", unassign_q["count"] + 1),
                    flush_sleep_sec=0.0,
                )
            self.assertEqual(unassign_q["count"], 1)
            self.assertIn("PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:", buf_q.getvalue())
            self.assertIn('"unassign_invoked":true', buf_q.getvalue())
            q_act, _ = gcs_r.get_json("image_studio/session/active.json")
            self.assertEqual(q_act["state"], "offline")
            self.assertTrue(q_act["unassign_invoked"])
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
