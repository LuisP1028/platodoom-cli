#!/usr/bin/env python3
"""
FS-043 Part 1 of 4 — Voice Studio Hardening, Automatic Whisper-small ASR,
Model-Contract Bug Fixes (BUG-01..BUG-05), Non-Destructive Clip-Fit Indicators,
Dialogue Takes Library, Lock-Time Excerpt Trimming & One-to-One Character Binding.

Covers all `{correct required outputs}` across:
  - Group 1: Cold import latency (`<= 500 ms`, 0 heavy deps), zero new pip packages,
             Cell 3 lazy `openai/whisper-small` whitelist, and session state parity.
  - Group 2: Deterministic Transcript-vs-Duration Sanity Guard (`EC-01`, `EC-02`) for
             Latin & CJK scripts across `VoxCPM2 Ultimate`, `Qwen3-TTS Base` ICL,
             structured `voice_id`, and flat `refs/voices/<file>`.
  - Group 3: Non-destructive standalone clip-fit indicators (`EC-04`) across all 3
             standalone tiers (`124f`/`243f`/`362f`) + all 5 FS-042 `51m` continuation
             tiers (`102f`/`153f`/`204f`/`255f`/`306f`), including loopback worker E2E.
  - Group 4: Upstream model-contract bug fixes (`BUG-01..BUG-05`).
  - Group 5: Native `transformers==4.57.3` `openai/whisper-small` ASR (real `ffmpeg` 16 kHz
             decode, single-residency TTS eviction, VRAM unload in `finally:`, `> 30s`
             chunking), auto-ASR inside `voice_cleanup` (`EC-03`), and `voice_transcribe`
             with atomic `voice_meta.json` update + stale `.pt` invalidation.
  - Group 6: `VoiceStudioGCSStore.list_dialogue_takes`, real `ffmpeg` lock-time excerpt
             trimming, atomic one-to-one `default_character_ref` reassignment, stale `.pt`
             invalidation on `update_voice_meta`, and `EC-16` 28s voice E2E flow.
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.films import FilmsError, FilmsValidationError
from platodoom.voice_studio import (
    LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC,
    LIVE_VOICE_SESSION_STATES,
    MINIMAX_H3_ALL_CLIP_TIERS,
    MINIMAX_H3_CLIP_TIERS,
    MINIMAX_H3_CONTINUATION_CLIP_TIERS,
    VOICE_INBOX_PREFIX,
    VOICE_JOBS_PREFIX,
    VOICE_LIBRARY_PREFIX,
    WHISPER_ASR_MODEL_ID,
    VoiceStudioGCSStore,
    build_voice_studio_media_url,
    evaluate_clip_duration_compatibility,
    evaluate_transcript_duration_sanity,
    format_voxcpm_wire_prompt_text,
    measure_wav_duration_exact,
    normalize_voxcpm_text_whitespace,
    resolve_default_voice_for_character,
    trim_wav_bytes_excerpt,
    validate_dialogue_clip_duration,
    validate_qwen3_base_clone_request,
    validate_transcript_duration_sanity,
    validate_voice_meta,
    validate_voice_studio_job_request,
    validate_voice_transcribe_request,
    validate_voxcpm2_request,
)
from tests.test_fs041_part1_voice_studio_contracts_and_store import (
    _LoopbackGCSState,
    _make_wav_bytes,
    _start_loopback_gcs_server,
)
from tests.test_fs041_part2_colab_voice_notebook import (
    _FakeQwenModel,
    _FakeVoxCPMModel,
    _LoopbackGCSState as _NbLoopbackGCSState,
    _TypedPromptItem,
    _load_notebook_namespace,
    _make_fake_torch_module,
    _make_pcm16_wav_bytes,
    _start_loopback_gcs_server as _start_nb_loopback_gcs_server,
)


# ---------------------------------------------------------------------------
# Helpers for Strict LoRA (BUG-05) & Fake Whisper ASR (Group 5)
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class _StrictLoRAConfig:
    enable_lm: bool = True
    enable_dit: bool = True
    enable_proj: bool = False
    r: int = 32
    alpha: int = 32
    dropout: float = 0.0


class _StrictLoRATTSModel:
    def __init__(self, *, sample_rate: int = 48000, lora_config: Optional[_StrictLoRAConfig] = None) -> None:
        self.sample_rate = sample_rate
        self.lora_config = lora_config
        self.last_successful_seed: Optional[int] = None
        self.build_cache_calls: List[Dict[str, Any]] = []
        self.generate_cached_calls: List[Dict[str, Any]] = []

    def build_prompt_cache(
        self,
        *,
        prompt_wav_path: Optional[str] = None,
        prompt_text: Optional[str] = None,
        reference_wav_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        entry = {
            "prompt_wav_path": prompt_wav_path,
            "prompt_text": prompt_text,
            "reference_wav_path": reference_wav_path,
        }
        self.build_cache_calls.append(entry)
        return entry

    def generate_with_prompt_cache(
        self,
        *,
        target_text: str,
        prompt_cache: Dict[str, Any],
        seed: int = 42,
        **kwargs: Any,
    ) -> List[float]:
        self.generate_cached_calls.append({"target_text": target_text, "prompt_cache": prompt_cache, "seed": seed})
        self.last_successful_seed = int(seed)
        return [0.15] * int(round(1.2 * self.sample_rate))


class _StrictLoRAVoxCPMModel:
    """
    Reproduces real upstream `OpenBMB/VoxCPM/src/voxcpm/core.py:293-297`:
      - Calling `load_lora(...)` when `lora_config is None` raises `RuntimeError`.
      - Calling `load_lora(...)` when `lora_config.r` mismatches `lora_config.json` raises `RuntimeError`.
    """

    init_history: List[Dict[str, Any]] = []

    def __init__(self, *, denoiser: Any = None, lora_config: Optional[_StrictLoRAConfig] = None) -> None:
        self.denoiser = denoiser
        self.lora_config = lora_config
        self.tts_model = _StrictLoRATTSModel(lora_config=lora_config)
        self.lora_enabled = False
        self.loaded_lora_dirs: List[str] = []
        self.generate_calls: List[Dict[str, Any]] = []

    @classmethod
    def from_pretrained(
        cls,
        model_id: str,
        *,
        load_denoiser: bool = False,
        optimize: bool = False,
        lora_config: Optional[_StrictLoRAConfig] = None,
    ) -> "_StrictLoRAVoxCPMModel":
        if load_denoiser:
            raise AssertionError("load_denoiser MUST be False")
        cls.init_history.append(
            {
                "model_id": model_id,
                "load_denoiser": load_denoiser,
                "optimize": optimize,
                "lora_config": lora_config,
            }
        )
        return cls(denoiser=None, lora_config=lora_config)

    def load_lora(self, lora_dir: str) -> Tuple[List[str], List[str]]:
        if self.lora_config is None:
            raise RuntimeError("Cannot call load_lora on a VoxCPM model initialized without LoRAConfig (core.py:293).")
        cfg_file = Path(lora_dir) / "lora_config.json"
        raw = json.loads(cfg_file.read_text(encoding="utf-8"))
        src = raw.get("lora_config") if isinstance(raw.get("lora_config"), dict) else raw
        expected_r = int(src.get("r", 32))
        if int(self.lora_config.r) != expected_r:
            raise RuntimeError(f"LoRA rank mismatch: model r={self.lora_config.r}, checkpoint r={expected_r}")
        self.loaded_lora_dirs.append(str(lora_dir))
        return ["lm.layer0.lora_A", "dit.layer0.lora_B"], []

    def set_lora_enabled(self, enabled: bool) -> None:
        self.lora_enabled = bool(enabled)

    def generate(
        self,
        *,
        text: str,
        reference_wav_path: Optional[str] = None,
        prompt_wav_path: Optional[str] = None,
        prompt_text: Optional[str] = None,
        normalize: bool = False,
        denoise: bool = False,
        seed: int = 42,
        **kwargs: Any,
    ) -> List[float]:
        self.generate_calls.append(
            {
                "text": text,
                "reference_wav_path": reference_wav_path,
                "prompt_wav_path": prompt_wav_path,
                "prompt_text": prompt_text,
                "lora_enabled": self.lora_enabled,
                "lora_r": self.lora_config.r if self.lora_config else None,
            }
        )
        self.tts_model.last_successful_seed = int(seed)
        return [0.15] * int(round(1.5 * self.tts_model.sample_rate))


class _FakeFeatureTensor:
    def __init__(self, data: Any) -> None:
        self.data = data
        self.moved_to: List[Tuple[Any, Any]] = []

    def to(self, device: Any = None, dtype: Any = None) -> "_FakeFeatureTensor":
        self.moved_to.append((device, dtype))
        return self


def _make_fake_whisper_stack(
    *,
    chunk_texts: Optional[List[str]] = None,
    lang_token: str = "en",
    fail_on_load: bool = False,
) -> Tuple[Any, Any, Any, Dict[str, Any]]:
    telemetry: Dict[str, Any] = {
        "processor_from_pretrained_calls": [],
        "model_from_pretrained_calls": [],
        "generate_calls": [],
        "chunk_sample_lengths": [],
        "model_devices": [],
        "cuda_empty_cache_calls": 0,
    }
    texts = list(chunk_texts) if chunk_texts is not None else ["Hello from the test studio recording."]

    class _FakeWhisperProcessor:
        @classmethod
        def from_pretrained(cls, repo_id: str, **kwargs: Any) -> "_FakeWhisperProcessor":
            telemetry["processor_from_pretrained_calls"].append({"repo_id": repo_id, "kwargs": dict(kwargs)})
            return cls()

        def __call__(self, audio: Any, *, sampling_rate: int, return_tensors: str = "pt") -> Dict[str, Any]:
            assert sampling_rate == 16000
            telemetry["chunk_sample_lengths"].append(len(audio))
            return {"input_features": _FakeFeatureTensor(audio)}

        def batch_decode(self, predicted_ids: Any, *, skip_special_tokens: bool = True) -> List[str]:
            idx = int(predicted_ids[0])
            txt = texts[idx] if idx < len(texts) else ""
            if skip_special_tokens:
                return [txt]
            return [f"<|startoftranscript|><|{lang_token}|><|transcribe|>{txt}<|endoftext|>"]

    class _FakeWhisperModel:
        def __init__(self) -> None:
            self._call_idx = 0

        @classmethod
        def from_pretrained(cls, repo_id: str, **kwargs: Any) -> "_FakeWhisperModel":
            telemetry["model_from_pretrained_calls"].append({"repo_id": repo_id, "kwargs": dict(kwargs)})
            if fail_on_load:
                raise RuntimeError("Simulated Whisper weight load failure")
            return cls()

        def to(self, device: Any) -> "_FakeWhisperModel":
            telemetry["model_devices"].append(device)
            return self

        def eval(self) -> "_FakeWhisperModel":
            return self

        def generate(self, input_features: Any, **kwargs: Any) -> List[int]:
            idx = self._call_idx
            self._call_idx += 1
            telemetry["generate_calls"].append({"chunk_idx": idx, "kwargs": dict(kwargs)})
            return [idx]

    fake_torch = types.SimpleNamespace(
        bfloat16="bfloat16",
        float16="float16",
        float32="float32",
        cuda=types.SimpleNamespace(
            is_available=lambda: True,
            empty_cache=lambda: telemetry.__setitem__("cuda_empty_cache_calls", telemetry["cuda_empty_cache_calls"] + 1),
        ),
        inference_mode=lambda: contextlib.nullcontext(),
    )
    return _FakeWhisperProcessor, _FakeWhisperModel, fake_torch, telemetry


# ===========================================================================
# Group 1: Cold Import Latency, Zero New Pip Deps & Cell 3 Lazy Whitelist
# ===========================================================================
class TestGroup1BudgetsAndWhitelistInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_cold_import_latency_and_zero_heavy_dependencies(self) -> None:
        probe = (
            "import sys, time; "
            "t0 = time.perf_counter(); "
            "import platodoom.voice_studio as vs; "
            "dt_ms = (time.perf_counter() - t0) * 1000.0; "
            "heavy = [m for m in ('torch','transformers','voxcpm','qwen_tts','librosa','soundfile','numpy','scipy','PIL','selenium','yaml') if m in sys.modules]; "
            "print(f'{dt_ms:.2f}|{heavy}|{vs.WHISPER_ASR_MODEL_ID}')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        dt_str, heavy_str, model_id = proc.stdout.strip().split("|")
        self.assertLessEqual(float(dt_str), 500.0, f"Cold import exceeded 500 ms budget: {dt_str} ms")
        self.assertEqual(heavy_str, "[]", f"Heavy modules leaked into cold import: {heavy_str}")
        self.assertEqual(model_id, "openai/whisper-small")

    def test_zero_new_pip_packages_and_cell3_lazy_whisper_whitelist(self) -> None:
        # Cell 2: Zero new ASR pip installs, pins strictly preserved
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "constraints.txt"
            self.ns["write_pin_constraints_file"](cpath)
            ctext = cpath.read_text(encoding="utf-8")
            self.assertIn("transformers==4.57.3", ctext)
            self.assertIn("accelerate==1.12.0", ctext)
            cmds = self.ns["build_voice_studio_install_commands"](enable_lora_training=False, constraints_path=cpath)
            all_cmd_text = " ".join(" ".join(c["cmd"]) for c in cmds).lower()
            for banned_asr in ("faster-whisper", "openai-whisper", "funasr", "modelscope", "ctranslate2"):
                self.assertNotIn(banned_asr, all_cmd_text)

        # Cell 3: openai/whisper-small is whitelisted & lazy (NOT eager!)
        self.assertEqual(self.ns["WHISPER_ASR_MODEL_ID"], "openai/whisper-small")
        self.assertIn("openai/whisper-small", self.ns["ALLOWED_HF_MODEL_REPOS"])
        self.assertIn("openai/whisper-small", self.ns["DEFAULT_LAZY_HF_REPOS"])
        self.assertNotIn("openai/whisper-small", self.ns["DEFAULT_EAGER_HF_REPOS"])

        # Cell 1 & voice_studio.py session state parity
        self.assertIn("transcribing", LIVE_VOICE_SESSION_STATES)
        self.assertEqual(tuple(self.ns["LIVE_VOICE_SESSION_STATES"]), LIVE_VOICE_SESSION_STATES)


# ===========================================================================
# Group 2: Deterministic Transcript-vs-Duration Sanity Guard (EC-01, EC-02)
# ===========================================================================
class TestGroup2TranscriptDurationSanityGuard(unittest.TestCase):
    def test_latin_speaking_rate_bounds_and_remediation_message(self) -> None:
        # EC-01: 6 words / 27.8s = 0.22 wps (< 0.75) -> HTTP 400 TRANSCRIPT_DURATION_MISMATCH
        with self.assertRaises(FilmsValidationError) as ctx_low:
            validate_transcript_duration_sanity("One two three four five six.", 27.8)
        self.assertEqual(ctx_low.exception.status_code, 400)
        self.assertEqual(ctx_low.exception.code, "TRANSCRIPT_DURATION_MISMATCH")
        msg = str(ctx_low.exception)
        self.assertIn("27.80s", msg)
        self.assertIn("6 words", msg)
        self.assertIn("0.22 words/sec", msg)
        self.assertIn("VoxCPM2 Controllable", msg)
        self.assertIn("Auto-Transcribe", msg)
        self.assertEqual(ctx_low.exception.details["direction"], "too_short")

        # Too dense: 50 words / 6.0s = 8.33 wps (> 5.5) -> HTTP 400 TRANSCRIPT_DURATION_MISMATCH
        dense = " ".join(f"word{i}" for i in range(50))
        with self.assertRaises(FilmsValidationError) as ctx_high:
            validate_transcript_duration_sanity(dense, 6.0)
        self.assertEqual(ctx_high.exception.code, "TRANSCRIPT_DURATION_MISMATCH")
        self.assertEqual(ctx_high.exception.details["direction"], "too_long")

        # Exact boundaries pass: 0.75 wps (6/8.0), 2.5 wps (25/10.0), 5.5 wps (33/6.0)
        self.assertTrue(evaluate_transcript_duration_sanity("one two three four five six", 8.0)["ok"])
        self.assertTrue(evaluate_transcript_duration_sanity(" ".join(f"w{i}" for i in range(25)), 10.0)["ok"])
        self.assertTrue(evaluate_transcript_duration_sanity(" ".join(f"w{i}" for i in range(33)), 6.0)["ok"])

        # < 6.0s clip skips enforcement (e.g. 4 words / 5.5s)
        short_clip = evaluate_transcript_duration_sanity("Hold the western gate.", 5.5)
        self.assertTrue(short_clip["ok"])
        self.assertFalse(short_clip["enforced"])

        # Inline tags / phonemes stripped before counting (cannot bypass guard!)
        tagged_low = evaluate_transcript_duration_sanity("[laughing] [sigh] {HH AH0 L OW1} Hello world.", 12.0)
        self.assertFalse(tagged_low["ok"])
        self.assertEqual(tagged_low["count"], 2)

    def test_cjk_character_rate_bounds_ec02(self) -> None:
        # Chinese valid rate: 30 chars / 10.0s = 3.0 cps -> passes (would fail naive Latin whitespace split!)
        zh_valid = "今天天气非常好我们一起去城堡门口迎接骑士团的凯旋归来吧大家"
        res_zh = evaluate_transcript_duration_sanity(zh_valid, 10.0)
        self.assertTrue(res_zh["ok"])
        self.assertTrue(res_zh["enforced"])
        self.assertEqual(res_zh["script_class"], "cjk")
        self.assertEqual(res_zh["unit"], "chars_per_sec")

        # Japanese valid rate
        ja_valid = "おはようございます今日はとても良い天気ですね一緒に城へ行きましょう"
        self.assertTrue(evaluate_transcript_duration_sanity(ja_valid, 10.0)["ok"])

        # Korean valid rate
        ko_valid = "안녕하세요오늘날씨가정말좋네요우리함께성으로출발합시다모두준비하세요"
        self.assertTrue(evaluate_transcript_duration_sanity(ko_valid, 10.0)["ok"])

        # CJK too short: 2 chars / 10.0s = 0.20 cps < 1.2 -> TRANSCRIPT_DURATION_MISMATCH
        with self.assertRaises(FilmsValidationError) as ctx_cjk_low:
            validate_transcript_duration_sanity("你好。", 10.0)
        self.assertEqual(ctx_cjk_low.exception.code, "TRANSCRIPT_DURATION_MISMATCH")
        self.assertEqual(ctx_cjk_low.exception.details["unit"], "chars_per_sec")

        # CJK too dense: 80 chars / 6.0s = 13.33 cps > 11.0 -> TRANSCRIPT_DURATION_MISMATCH
        with self.assertRaises(FilmsValidationError) as ctx_cjk_hi:
            validate_transcript_duration_sanity("天" * 80, 6.0)
        self.assertEqual(ctx_cjk_hi.exception.code, "TRANSCRIPT_DURATION_MISMATCH")

    def test_enforced_on_ultimate_and_qwen_icl_skipped_on_controllable_and_xvec(self) -> None:
        # VoxCPM2 Ultimate with 6 words on 27.8s fails fast
        with self.assertRaises(FilmsValidationError) as c_ult:
            validate_voxcpm2_request(
                {
                    "mode": "ultimate_clone",
                    "reference_wav_path": "refs/voices/v1/master_ref.wav",
                    "prompt_wav_path": "refs/voices/v1/master_ref.wav",
                    "prompt_text": "Six short words are not enough.",
                    "reference_duration_sec": 27.8,
                    "text": "Speak cleanly.",
                }
            )
        self.assertEqual(c_ult.exception.code, "TRANSCRIPT_DURATION_MISMATCH")

        # VoxCPM2 Controllable on 27.8s skips transcript guard (no transcript needed)
        ok_ctrl = validate_voxcpm2_request(
            {
                "mode": "controllable_clone",
                "reference_wav_path": "refs/voices/v1/master_ref.wav",
                "reference_duration_sec": 27.8,
                "text": "Speak cleanly.",
            }
        )
        self.assertEqual(ok_ctrl["synthesis_mode"], "controllable_clone")

        # Qwen3-TTS Base ICL (x_vector_only_mode=False) enforces sanity guard
        with self.assertRaises(FilmsValidationError) as c_qicl:
            validate_qwen3_base_clone_request(
                {
                    "text": "Hello.",
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/v1/master_ref.wav",
                    "ref_text": "Six short words are not enough.",
                    "reference_duration_sec": 27.8,
                    "x_vector_only_mode": False,
                }
            )
        self.assertEqual(c_qicl.exception.code, "TRANSCRIPT_DURATION_MISMATCH")

        # Qwen3-TTS Base x_vector_only_mode=True skips transcript sanity guard
        ok_xvec = validate_qwen3_base_clone_request(
            {
                "text": "Hello.",
                "language": "English",
                "ref_audio_gcs_path": "refs/voices/v1/master_ref.wav",
                "reference_duration_sec": 27.8,
                "x_vector_only_mode": True,
            }
        )
        self.assertTrue(ok_xvec["x_vector_only_mode"])


# ===========================================================================
# Group 3: Non-Destructive Standalone Clip-Fit Indicators & FS-042 51m Tiers
# ===========================================================================
class TestGroup3NonDestructiveClipFitAndContinuationTiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_defaults_and_all_standalone_plus_fs042_continuation_tiers(self) -> None:
        # Backward compatibility: MINIMAX_H3_CLIP_TIERS stays 3x 2-tuples for films.py:23195
        self.assertEqual(MINIMAX_H3_CLIP_TIERS, ((5.0, 124), (10.0, 243), (15.0, 362)))
        self.assertEqual(
            MINIMAX_H3_CONTINUATION_CLIP_TIERS,
            ((4.25, 102), (6.375, 153), (8.5, 204), (10.625, 255), (12.75, 306)),
        )
        self.assertEqual(len(MINIMAX_H3_ALL_CLIP_TIERS), 8)

        # Default voice_synthesize leaves target_clip_duration_sec=None, mode=controllable_clone
        job_req = validate_voice_studio_job_request(
            {
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "voice_id": "hero_voice",
                "text": "Hold the line.",
            }
        )
        self.assertEqual(job_req["synthesis_mode"], "controllable_clone")
        self.assertIsNone(job_req["target_clip_duration_sec"])
        self.assertIsNone(job_req["target_num_frames"])

        # Ungated evaluation
        ungated = evaluate_clip_duration_compatibility(18.5)
        self.assertTrue(ungated["ok"])
        self.assertFalse(ungated["gated"])
        self.assertTrue(ungated["fits"])
        self.assertIsNone(ungated["warning_code"])

        # All 5 FS-042 continuation tiers + 2-decimal aliases (6.38 -> 6.375/153f, 10.63 -> 10.625/255f)
        for alias_sec, canon_sec, frames in (
            (4.25, 4.25, 102),
            (6.375, 6.375, 153),
            (6.38, 6.375, 153),
            (8.5, 8.5, 204),
            (10.625, 10.625, 255),
            (10.63, 10.625, 255),
            (12.75, 12.75, 306),
        ):
            fit_ok = evaluate_clip_duration_compatibility(canon_sec - 0.16, target_clip_duration_sec=alias_sec)
            self.assertTrue(fit_ok["gated"])
            self.assertTrue(fit_ok["fits"])
            self.assertEqual(fit_ok["target_clip_duration_sec"], canon_sec)
            self.assertEqual(fit_ok["target_num_frames"], frames)
            self.assertEqual(fit_ok["target_tier_mode"], "continuation")

        # Continuation overflow recommends next continuation tier
        cont_over = evaluate_clip_duration_compatibility(5.0, target_num_frames=102)
        self.assertFalse(cont_over["fits"])
        self.assertEqual(cont_over["warning_code"], "DIALOGUE_EXCEEDS_TARGET_WINDOW")
        self.assertEqual(cont_over["recommended_clip_duration_sec"], 6.375)
        self.assertEqual(cont_over["recommended_num_frames"], 153)

        # EC-04: 15.04s vs 10.0s returns fits=False, excess=5.19 without raising
        ec04 = evaluate_clip_duration_compatibility(15.04, target_clip_duration_sec=10.0)
        self.assertTrue(ec04["ok"])
        self.assertTrue(ec04["gated"])
        self.assertFalse(ec04["fits"])
        self.assertAlmostEqual(ec04["excess_sec"], 5.19, places=4)
        self.assertEqual(ec04["warning_code"], "DIALOGUE_EXCEEDS_TARGET_WINDOW")
        self.assertIsNone(ec04["recommended_clip_duration_sec"])
        self.assertEqual(ec04["recommended_tier_label"], "Split across chained clips")

        # Legacy strict throwing gate still throws DIALOGUE_EXCEEDS_CLIP_DURATION for films.py
        with self.assertRaises(FilmsValidationError) as ctx_strict:
            validate_dialogue_clip_duration(4.90, target_clip_duration_sec=5.0)
        self.assertEqual(ctx_strict.exception.code, "DIALOGUE_EXCEEDS_CLIP_DURATION")

    def test_loopback_worker_persists_wav_on_overflow_for_standalone_and_continuation_tiers(self) -> None:
        state = _NbLoopbackGCSState()
        srv, base_url, _gcs_local, vs_store = _start_nb_loopback_gcs_server(state)
        prev_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        try:
            os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "tok_fs043_g3"
            wav_4s = _make_wav_bytes(duration_sec=4.0, sample_rate=48000)
            vs_store.save_structured_voice(
                voice_id="clip_tester",
                display_name="Clip Tester",
                master_wav_bytes=wav_4s,
                origin="cloned_recording",
                language="English",
                ref_text="Short clean reference audio clip.",
            )

            # Create overflow jobs: VoxCPM2 15.04s vs 10.0s, and Qwen3 Base 6.50s vs 6.38s (153f)
            j_vox = vs_store.create_job(
                {
                    "job_type": "voice_synthesize",
                    "engine": "voxcpm2",
                    "synthesis_mode": "controllable_clone",
                    "voice_id": "clip_tester",
                    "text": "Long standalone dialogue line.",
                    "target_clip_duration_sec": 10.0,
                }
            )["job"]
            j_qwen = vs_store.create_job(
                {
                    "job_type": "voice_synthesize",
                    "engine": "qwen3_tts",
                    "synthesis_mode": "voice_clone",
                    "voice_id": "clip_tester",
                    "text": "Long continuation dialogue line.",
                    "language": "English",
                    "target_clip_duration_sec": 6.38,
                }
            )["job"]

            client = self.ns["HeadlessGCSColabClient"](
                bucket=state.bucket,
                api_base=f"{base_url}/storage/v1",
                upload_api_base=f"{base_url}/upload/storage/v1",
            )
            hw_info = {
                "gpu_tier": "l4",
                "tier_label": "NVIDIA L4 (24 GiB Class)",
                "gpu_name": "NVIDIA L4",
                "gpu_vram_gib": 22.5,
                "host_ram_gib": 53.0,
                "nvme_free_gib": 80.0,
                "max_resident_models": 1,
                "qwen_dtype": "bfloat16",
                "code2wav_max_batch": 8,
                "allow_lora": True,
            }
            self.ns["claim_voice_studio_session"](
                client, session_id="voc_sess_g3", worker_token="wt_g3", hw_info=hw_info
            )
            hb = self.ns["SessionHeartbeatThread"](
                client, session_id="voc_sess_g3", worker_token="wt_g3", interval_sec=10.0
            )
            fake_torch = _make_fake_torch_module()
            fake_vox = _FakeVoxCPMModel(duration_sec=15.04)
            fake_qwen = _FakeQwenModel(model_size="1b7", duration_sec=6.50)

            with tempfile.TemporaryDirectory() as td:
                td_p = Path(td)
                hub = td_p / "hub"
                for rid in ("openbmb/VoxCPM2", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"):
                    snap = hub / f"models--{rid.replace('/', '--')}" / "snapshots" / "r1"
                    snap.mkdir(parents=True, exist_ok=True)
                    (snap / "config.json").write_text("{}", encoding="utf-8")
                    (snap / "model.safetensors").write_bytes(b"w")

                vox_adapter = self.ns["VoxCPM2Adapter"](fake_vox)
                qwen_adapter = self.ns["Qwen3TTSAdapter"](
                    fake_qwen, model_id="Qwen/Qwen3-TTS-12Hz-1.7B-Base", hw_info=hw_info
                )
                orig_synth = qwen_adapter.synthesize_base_clone
                qwen_adapter.synthesize_base_clone = lambda **kw: orig_synth(
                    **kw, item_cls=_TypedPromptItem, torch_mod=fake_torch
                )
                mgr = self.ns["SingleResidencyModelManager"](
                    hw_info=hw_info,
                    env_info={"effective_voxcpm_optimize": False},
                    hf_hub_cache=hub,
                    heartbeat=hb,
                    voxcpm_loader=lambda **kw: vox_adapter,
                    qwen_loader=lambda **kw: qwen_adapter,
                    cuda_empty_cache_fn=lambda: None,
                )
                with contextlib.redirect_stdout(io.StringIO()):
                    rcpt = self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_sess_g3",
                        worker_token="wt_g3",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        heartbeat=hb,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "work",
                        cache_dir=td_p / "cache",
                        invoke_unassign=False,
                        max_iterations=4,
                        flush_sleep_sec=0.0,
                    )
                self.assertEqual(rcpt["jobs_completed"], 2)

                vox_done = vs_store.get_job(j_vox["job_id"])["job"]
                self.assertEqual(vox_done["status"], "completed")
                self.assertEqual(len(vox_done["outputs"]), 1)
                self.assertIn(vox_done["outputs"][0]["gcs_object_path"], state.objects)
                self.assertFalse(vox_done["outputs"][0]["clip_fit"]["fits"])
                self.assertAlmostEqual(vox_done["outputs"][0]["clip_fit"]["excess_sec"], 5.19, places=2)
                self.assertEqual(vox_done["outputs"][0]["clip_fit"]["warning_code"], "DIALOGUE_EXCEEDS_TARGET_WINDOW")
                self.assertIsNotNone(vox_done["outputs"][0]["measured_lufs"])
                self.assertIsNotNone(vox_done["outputs"][0]["measured_true_peak_dbfs"])
                self.assertTrue(any("DIALOGUE_EXCEEDS_TARGET_WINDOW" in w for w in vox_done["warnings"]))

                qwen_done = vs_store.get_job(j_qwen["job_id"])["job"]
                self.assertEqual(qwen_done["status"], "completed")
                self.assertIn(qwen_done["outputs"][0]["gcs_object_path"], state.objects)
                q_fit = qwen_done["outputs"][0]["clip_fit"]
                self.assertFalse(q_fit["fits"])
                self.assertEqual(q_fit["target_num_frames"], 153)
                self.assertEqual(q_fit["recommended_num_frames"], 204)
                self.assertTrue(any("DIALOGUE_EXCEEDS_TARGET_WINDOW" in w for w in qwen_done["warnings"]))
        finally:
            if prev_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = prev_tok
            srv.shutdown()
            srv.server_close()


# ===========================================================================
# Group 4: Upstream Model-Contract Bug Fixes (BUG-01..BUG-05)
# ===========================================================================
class TestGroup4UpstreamModelContractBugFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_bug01_non_cjk_trailing_space_and_cjk_no_space(self) -> None:
        # Pure helper
        self.assertEqual(format_voxcpm_wire_prompt_text("the democrats"), "the democrats ")
        self.assertEqual(format_voxcpm_wire_prompt_text("the democrats   ") + "Starling", "the democrats Starling")
        self.assertEqual(format_voxcpm_wire_prompt_text("你好世界。"), "你好世界。")
        self.assertEqual(format_voxcpm_wire_prompt_text("おはようございます"), "おはようございます")

        # Validator keeps persisted prompt_text trimmed while wire_prompt_text has trailing space
        v = validate_voxcpm2_request(
            {
                "mode": "ultimate_clone",
                "reference_wav_path": "refs/voices/v1/master_ref.wav",
                "prompt_wav_path": "refs/voices/v1/master_ref.wav",
                "prompt_text": "the democrats",
                "text": "Starling moved quickly.",
            }
        )
        self.assertEqual(v["prompt_text"], "the democrats")
        self.assertEqual(v["wire_prompt_text"], "the democrats ")

        # Notebook VoxCPM2Adapter passes wire_prompt_text with trailing space on BOTH generate AND build_prompt_cache
        VoxAdapter = self.ns["VoxCPM2Adapter"]
        fake_model = _FakeVoxCPMModel(duration_sec=1.5)
        adapter = VoxAdapter(fake_model)
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ref = td_p / "ref.wav"
            ref.write_bytes(_make_wav_bytes(duration_sec=4.0))

            # Single take -> model.generate
            adapter.synthesize(
                params={
                    "synthesis_mode": "ultimate_clone",
                    "text": "Starling moved.",
                    "prompt_text": "the democrats",
                    "num_takes": 1,
                },
                local_ref_wav=str(ref),
                local_prompt_wav=str(ref),
                out_dir=td_p / "single",
            )
            self.assertEqual(fake_model.generate_calls[-1]["prompt_text"], "the democrats ")

            # Multi-chunk -> tts_model.build_prompt_cache
            adapter.synthesize(
                params={
                    "synthesis_mode": "ultimate_clone",
                    "text": "Starling moved. Then stopped.",
                    "chunks": ["Starling moved.", "Then stopped."],
                    "prompt_text": "the democrats",
                    "num_takes": 1,
                },
                local_ref_wav=str(ref),
                local_prompt_wav=str(ref),
                out_dir=td_p / "multi",
            )
            self.assertEqual(fake_model.tts_model.build_cache_calls[-1]["prompt_text"], "the democrats ")

            # CJK prompt_text gets NO trailing space
            adapter.synthesize(
                params={
                    "synthesis_mode": "ultimate_clone",
                    "text": "我们走吧。",
                    "prompt_text": "你好世界。",
                    "num_takes": 1,
                },
                local_ref_wav=str(ref),
                local_prompt_wav=str(ref),
                out_dir=td_p / "cjk",
            )
            self.assertEqual(fake_model.generate_calls[-1]["prompt_text"], "你好世界。")

    def test_bug02_qwen3_base_non_streaming_mode_enforced(self) -> None:
        # Local validator defaults True and rejects False
        ok = validate_qwen3_base_clone_request(
            {
                "text": "Hello world.",
                "language": "English",
                "ref_audio_gcs_path": "refs/voices/v1/master_ref.wav",
                "ref_text": "Reference text.",
            }
        )
        self.assertTrue(ok["non_streaming_mode"])

        with self.assertRaises(FilmsValidationError) as ctx_ns:
            validate_qwen3_base_clone_request(
                {
                    "text": "Hello world.",
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/v1/master_ref.wav",
                    "ref_text": "Reference text.",
                    "non_streaming_mode": False,
                }
            )
        self.assertEqual(ctx_ns.exception.code, "QWEN_STREAMING_MODE_UNSUPPORTED")

        # Notebook adapter enforces non_streaming_mode=True on generate_voice_clone and rejects False
        QwenAdapter = self.ns["Qwen3TTSAdapter"]
        JobErr = self.ns["VoiceStudioJobError"]
        fake_torch = _make_fake_torch_module()
        qm = _FakeQwenModel(model_size="1b7", duration_sec=2.0)
        qa = QwenAdapter(qm, model_id="Qwen/Qwen3-TTS-12Hz-1.7B-Base", hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8})
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ref = td_p / "ref.wav"
            ref.write_bytes(_make_wav_bytes(duration_sec=4.0, sample_rate=24000))
            qa.synthesize_base_clone(
                params={"text": "Clone line.", "language": "English", "ref_text": "Reference line."},
                hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8},
                local_ref_wav=str(ref),
                out_dir=td_p / "out",
                torch_mod=fake_torch,
            )
            self.assertTrue(qm.clone_calls[-1]["non_streaming_mode"])

            with self.assertRaises(JobErr) as ctx_nb_ns:
                qa.synthesize_base_clone(
                    params={
                        "text": "Clone line.",
                        "language": "English",
                        "ref_text": "Reference line.",
                        "non_streaming_mode": False,
                    },
                    hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8},
                    local_ref_wav=str(ref),
                    out_dir=td_p / "out_bad",
                    torch_mod=fake_torch,
                )
            self.assertEqual(ctx_nb_ns.exception.code, "QWEN_STREAMING_MODE_UNSUPPORTED")

    def test_bug03_always_hydrate_voice_meta_and_2x_audio_patches(self) -> None:
        # 2x audio_patches in ultimate_clone vs 1x in controllable_clone
        dur = 28.0
        base_patches = int(math.ceil(dur * 6.25))  # 175
        valid_28s_text = " ".join(f"word{i}" for i in range(60))  # 2.14 wps

        ctrl = validate_voxcpm2_request(
            {
                "mode": "controllable_clone",
                "reference_wav_path": "refs/voices/v1/master_ref.wav",
                "reference_duration_sec": dur,
                "text": "Short test line.",
            }
        )
        ult = validate_voxcpm2_request(
            {
                "mode": "ultimate_clone",
                "reference_wav_path": "refs/voices/v1/master_ref.wav",
                "prompt_wav_path": "refs/voices/v1/master_ref.wav",
                "prompt_text": valid_28s_text,
                "reference_duration_sec": dur,
                "text": "Short test line.",
            }
        )
        self.assertEqual(ctrl["audio_patches"], base_patches)
        self.assertEqual(ult["audio_patches"], 2 * base_patches)

        # StaticKVCache boundary caught ONLY because ultimate_clone accounts for 2 * audio_patches:
        # 2 * 175 = 350 patches + ~200 text tokens = 550; max_len = 7700 -> 8250 >= 8192 -> VOXCPM_CONTEXT_OVERFLOW!
        # Whereas 1 * 175 + 200 + 7700 = 8075 < 8192 would have slipped past!
        with self.assertRaises(FilmsValidationError) as ctx_ovf:
            validate_voxcpm2_request(
                {
                    "mode": "ultimate_clone",
                    "reference_wav_path": "refs/voices/v1/master_ref.wav",
                    "prompt_wav_path": "refs/voices/v1/master_ref.wav",
                    "prompt_text": valid_28s_text,
                    "reference_duration_sec": dur,
                    "text": "Short test line.",
                    "max_len": 7700,
                }
            )
        self.assertEqual(ctx_ovf.exception.code, "VOXCPM_CONTEXT_OVERFLOW")

        # create_job ALWAYS hydrates voice_meta.json EVEN when caller passes prompt_text explicitly (0 PUTs on failure!)
        state = _LoopbackGCSState()
        srv, _url, gcs = _start_loopback_gcs_server(state)
        try:
            store = VoiceStudioGCSStore(gcs=gcs)
            wav_28s = _make_wav_bytes(duration_sec=27.8, sample_rate=48000)
            store.save_structured_voice(
                voice_id="long_voice_28",
                display_name="Long Voice 28s",
                master_wav_bytes=wav_28s,
                origin="cloned_recording",
                language="English",
                ref_text=valid_28s_text,
            )
            state.op_log.clear()
            with self.assertRaises(FilmsValidationError) as ctx_short:
                store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "voxcpm2",
                        "synthesis_mode": "ultimate_clone",
                        "voice_id": "long_voice_28",
                        "prompt_text": "Only six words for long clip.",
                        "text": "Test line.",
                    }
                )
            self.assertEqual(ctx_short.exception.code, "TRANSCRIPT_DURATION_MISMATCH")
            puts = [op for op in state.op_log if op[0] == "PUT"]
            self.assertEqual(puts, [], "Rejected create_job MUST perform zero GCS PUT writes")

            # use_lora=True fails fast with LORA_NOT_AVAILABLE when voice_meta.has_lora is False
            with self.assertRaises(FilmsValidationError) as ctx_nolora:
                store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "voxcpm2",
                        "voice_id": "long_voice_28",
                        "use_lora": True,
                        "text": "Test line.",
                    }
                )
            self.assertEqual(ctx_nolora.exception.code, "LORA_NOT_AVAILABLE")

            # Flat refs/voices/<file> defense-in-depth duration check from head_object metadata
            state.seed(
                "refs/voices/legacy_flat_28.wav",
                wav_28s,
                content_type="audio/wav",
                metadata={"category": "voices", "duration_sec": "27.8"},
            )
            state.op_log.clear()
            with self.assertRaises(FilmsValidationError) as ctx_flat:
                store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "voxcpm2",
                        "synthesis_mode": "ultimate_clone",
                        "reference_wav_path": "refs/voices/legacy_flat_28.wav",
                        "prompt_wav_path": "refs/voices/legacy_flat_28.wav",
                        "prompt_text": "Only six words for flat clip.",
                        "text": "Test line.",
                    }
                )
            self.assertEqual(ctx_flat.exception.code, "TRANSCRIPT_DURATION_MISMATCH")
            self.assertEqual([op for op in state.op_log if op[0] == "PUT"], [])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_bug04_prompt_cache_chunk_whitespace_normalization(self) -> None:
        self.assertEqual(normalize_voxcpm_text_whitespace("Line one.\r\n\n  Line   two.\tEnd."), "Line one. Line two. End.")

        VoxAdapter = self.ns["VoxCPM2Adapter"]
        fake_model = _FakeVoxCPMModel(duration_sec=1.2)
        adapter = VoxAdapter(fake_model)
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ref = td_p / "ref.wav"
            ref.write_bytes(_make_wav_bytes(duration_sec=4.0))
            adapter.synthesize(
                params={
                    "synthesis_mode": "ultimate_clone",
                    "text": "First\r\n  chunk.\n\nSecond\t\tchunk.",
                    "chunks": ["First\r\n  chunk.", "Second\n\t  chunk."],
                    "prompt_text": "Ref\nline   here.",
                    "num_takes": 1,
                },
                local_ref_wav=str(ref),
                local_prompt_wav=str(ref),
                out_dir=td_p / "norm_out",
            )
            self.assertEqual(len(fake_model.tts_model.generate_cached_calls), 2)
            self.assertEqual(fake_model.tts_model.generate_cached_calls[0]["target_text"], "First chunk.")
            self.assertEqual(fake_model.tts_model.generate_cached_calls[1]["target_text"], "Second chunk.")
            self.assertEqual(fake_model.tts_model.build_cache_calls[-1]["prompt_text"], "Ref line here. ")

    def test_bug05_lora_config_reinit_rank_switch_and_clean_disable(self) -> None:
        VoxAdapter = self.ns["VoxCPM2Adapter"]
        _StrictLoRAVoxCPMModel.init_history.clear()
        cuda_flushes: List[int] = []

        # Base model starts with lora_config=None (would crash on load_lora without BUG-05 fix!)
        base_model = _StrictLoRAVoxCPMModel(lora_config=None)
        adapter = VoxAdapter(
            base_model,
            model_id="openbmb/VoxCPM2",
            voxcpm_cls=_StrictLoRAVoxCPMModel,
            lora_config_cls=_StrictLoRAConfig,
            cuda_empty_cache_fn=lambda: cuda_flushes.append(1),
        )

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ref = td_p / "ref.wav"
            ref.write_bytes(_make_wav_bytes(duration_sec=4.0))

            # LoRA A: nested {"lora_config": {"r": 32, "alpha": 32, ...}}
            lora_a = td_p / "lora_r32"
            lora_a.mkdir()
            (lora_a / "lora_weights.safetensors").write_bytes(b"weights_32")
            (lora_a / "lora_config.json").write_text(
                json.dumps({"lora_config": {"r": 32, "alpha": 32, "enable_lm": True, "enable_dit": True, "enable_proj": False}}),
                encoding="utf-8",
            )

            # Synthesize with LoRA A -> must unload base, re-init with r=32, load_denoiser=False, enable LoRA!
            adapter.synthesize(
                params={"synthesis_mode": "controllable_clone", "text": "With LoRA 32.", "num_takes": 1},
                local_ref_wav=str(ref),
                local_lora_dir=str(lora_a),
                lora_key="refs/voices/v_a/lora/",
                out_dir=td_p / "out_a",
            )
            self.assertEqual(len(_StrictLoRAVoxCPMModel.init_history), 1)
            self.assertEqual(_StrictLoRAVoxCPMModel.init_history[0]["lora_config"].r, 32)
            self.assertFalse(_StrictLoRAVoxCPMModel.init_history[0]["load_denoiser"])
            self.assertGreaterEqual(len(cuda_flushes), 1)
            self.assertTrue(adapter.model.generate_calls[-1]["lora_enabled"])
            self.assertEqual(adapter.model.generate_calls[-1]["lora_r"], 32)

            # LoRA B: flat {"r": 16, "alpha": 16} -> detects rank mismatch & re-initializes cleanly with r=16!
            lora_b = td_p / "lora_r16"
            lora_b.mkdir()
            (lora_b / "lora_weights.safetensors").write_bytes(b"weights_16")
            (lora_b / "lora_config.json").write_text(json.dumps({"r": 16, "alpha": 16}), encoding="utf-8")

            adapter.synthesize(
                params={"synthesis_mode": "controllable_clone", "text": "With LoRA 16.", "num_takes": 1},
                local_ref_wav=str(ref),
                local_lora_dir=str(lora_b),
                lora_key="refs/voices/v_b/lora/",
                out_dir=td_p / "out_b",
            )
            self.assertEqual(len(_StrictLoRAVoxCPMModel.init_history), 2)
            self.assertEqual(_StrictLoRAVoxCPMModel.init_history[1]["lora_config"].r, 16)
            self.assertTrue(adapter.model.generate_calls[-1]["lora_enabled"])
            self.assertEqual(adapter.model.generate_calls[-1]["lora_r"], 16)

            # Subsequent job with use_lora=False (local_lora_dir=None) cleanly disables LoRA!
            adapter.synthesize(
                params={"synthesis_mode": "controllable_clone", "text": "Plain base voice.", "num_takes": 1},
                local_ref_wav=str(ref),
                local_lora_dir=None,
                out_dir=td_p / "out_base",
            )
            self.assertFalse(adapter.model.lora_enabled)
            self.assertFalse(adapter.model.generate_calls[-1]["lora_enabled"])


# ===========================================================================
# Group 5: Whisper-small ASR, VRAM Unload, Cleanup Auto-ASR & voice_transcribe
# ===========================================================================
class TestGroup5WhisperASRCleanupAndVoiceTranscribe(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_whisper_asr_direct_ffmpeg_decode_eviction_chunking_and_vram_unload(self) -> None:
        self.assertIsNotNone(shutil.which("ffmpeg"), "ffmpeg required for Whisper 16 kHz decode test")
        transcribe = self.ns["transcribe_audio_whisper_small"]
        JobErr = self.ns["VoiceStudioJobError"]

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            hub = td_p / "hub"
            snap_calls: List[str] = []

            def _fake_snap(repo_id: str) -> str:
                snap_calls.append(repo_id)
                snap = hub / f"models--{repo_id.replace('/', '--')}" / "snapshots" / "rev1"
                snap.mkdir(parents=True, exist_ok=True)
                (snap / "config.json").write_text("{}", encoding="utf-8")
                (snap / "model.safetensors").write_bytes(b"whisper-weights")
                return str(snap)

            # 35-second real 48 kHz WAV -> decodes to 16 kHz and splits into 2 chunks (30s + 5s)
            wav_35s = td_p / "speech_35s.wav"
            wav_35s.write_bytes(_make_pcm16_wav_bytes(duration_sec=35.0, sample_rate=48000))

            evicted: List[str] = []
            flushed: List[bool] = []
            fake_mgr = types.SimpleNamespace(
                max_resident_models=1,
                hf_hub_cache=str(hub),
                _snapshot_download_fn=_fake_snap,
                unload_all=lambda reason="": evicted.append(reason),
                flush_cuda_memory=lambda unload_models=False: flushed.append(unload_models),
            )

            proc_cls, model_cls, fake_torch, tel = _make_fake_whisper_stack(
                chunk_texts=["First thirty seconds of speech.", "Final five seconds."],
                lang_token="en",
            )
            res = transcribe(
                wav_35s,
                hw_info={"qwen_dtype": "bfloat16"},
                model_manager=fake_mgr,
                processor_cls=proc_cls,
                model_cls=model_cls,
                torch_mod=fake_torch,
            )
            self.assertEqual(snap_calls, ["openai/whisper-small"])
            self.assertEqual(evicted, ["whisper_asr"])
            self.assertGreaterEqual(len(flushed), 1, "Whisper MUST flush CUDA memory in finally:")
            self.assertNotIn("cache_dir", tel["processor_from_pretrained_calls"][0]["kwargs"])
            self.assertNotIn("cache_dir", tel["model_from_pretrained_calls"][0]["kwargs"])
            self.assertEqual(tel["model_from_pretrained_calls"][0]["kwargs"]["torch_dtype"], "bfloat16")
            self.assertEqual(len(tel["chunk_sample_lengths"]), 2)
            self.assertEqual(tel["chunk_sample_lengths"][0], 30 * 16000)
            self.assertAlmostEqual(tel["chunk_sample_lengths"][1], 5 * 16000, delta=64)
            self.assertEqual(res["detected_transcript"], "First thirty seconds of speech. Final five seconds.")
            self.assertEqual(res["detected_language"], "English")
            self.assertEqual(res["detected_word_count"], 8)
            self.assertEqual(res["asr_model_id"], "openai/whisper-small")
            self.assertIsNone(res["asr_warning_code"])

            # T4 float16 + fail_on_unavailable=False vs True (still flushes CUDA in finally:!)
            flushed.clear()
            bad_proc, bad_model, bad_torch, _ = _make_fake_whisper_stack(fail_on_load=True)
            res_unavail = transcribe(
                wav_35s,
                hw_info={"qwen_dtype": "float16"},
                model_manager=fake_mgr,
                fail_on_unavailable=False,
                processor_cls=bad_proc,
                model_cls=bad_model,
                torch_mod=bad_torch,
            )
            self.assertEqual(res_unavail["detected_transcript"], "")
            self.assertEqual(res_unavail["asr_warning_code"], "ASR_UNAVAILABLE")
            self.assertGreaterEqual(len(flushed), 1)

            with self.assertRaises(JobErr) as ctx_unavail:
                transcribe(
                    wav_35s,
                    hw_info={"qwen_dtype": "float16"},
                    model_manager=fake_mgr,
                    fail_on_unavailable=True,
                    processor_cls=bad_proc,
                    model_cls=bad_model,
                    torch_mod=bad_torch,
                )
            self.assertEqual(ctx_unavail.exception.code, "ASR_UNAVAILABLE")

    def test_validate_voice_transcribe_request_contracts(self) -> None:
        # Valid with voice_id + apply_to_voice_meta=True
        v1 = validate_voice_transcribe_request({"voice_id": "sir_aldric", "apply_to_voice_meta": True, "language": "en"})
        self.assertEqual(v1["asr_model_id"], WHISPER_ASR_MODEL_ID)
        self.assertEqual(v1["source_gcs_path"], "refs/voices/sir_aldric/master_ref.wav")
        self.assertEqual(v1["language"], "English")
        self.assertTrue(v1["apply_to_voice_meta"])

        # Missing both voice_id and source_gcs_path -> MISSING_TRANSCRIBE_SOURCE
        with self.assertRaises(FilmsValidationError) as c_src:
            validate_voice_transcribe_request({})
        self.assertEqual(c_src.exception.code, "MISSING_TRANSCRIBE_SOURCE")

        # apply_to_voice_meta=True without voice_id -> MISSING_VOICE_ID_FOR_META_UPDATE
        with self.assertRaises(FilmsValidationError) as c_vid:
            validate_voice_transcribe_request(
                {"source_gcs_path": "voice_studio/uploads/u1/clip.wav", "apply_to_voice_meta": True}
            )
        self.assertEqual(c_vid.exception.code, "MISSING_VOICE_ID_FOR_META_UPDATE")

        # Traversal -> 400 INVALID_MEDIA_PATH; out-of-scope prefix -> 403 FORBIDDEN_MEDIA_PATH
        with self.assertRaises(FilmsValidationError) as c_trav:
            validate_voice_transcribe_request({"source_gcs_path": "refs/voices/../people/hero.png"})
        self.assertEqual(c_trav.exception.status_code, 400)
        self.assertEqual(c_trav.exception.code, "INVALID_MEDIA_PATH")

        with self.assertRaises(FilmsError) as c_forb:
            validate_voice_transcribe_request({"source_gcs_path": "channels/demo/channel.json"})
        self.assertEqual(c_forb.exception.status_code, 403)
        self.assertEqual(c_forb.exception.code, "FORBIDDEN_MEDIA_PATH")

    def test_loopback_e2e_voice_cleanup_auto_asr_ec03_and_voice_transcribe_pt_invalidation(self) -> None:
        self.assertIsNotNone(shutil.which("ffmpeg"), "ffmpeg required for real cleanup E2E")
        state = _NbLoopbackGCSState()
        srv, base_url, gcs_local, _vs_default = _start_nb_loopback_gcs_server(state)
        prev_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        try:
            os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "tok_fs043_g5"
            clock = [1_760_000_000.0]
            vs_store = VoiceStudioGCSStore(gcs=gcs_local, now_fn=lambda: clock[0])

            raw_up = vs_store.upload_raw_voice_audio(
                _make_pcm16_wav_bytes(duration_sec=4.0, sample_rate=48000, lead_silence_sec=0.5, tail_silence_sec=0.7),
                "raw_clip.wav",
                purpose="clone_ref",
            )
            client = self.ns["HeadlessGCSColabClient"](
                bucket=state.bucket,
                api_base=f"{base_url}/storage/v1",
                upload_api_base=f"{base_url}/upload/storage/v1",
            )
            hw_info = {
                "gpu_tier": "l4",
                "tier_label": "NVIDIA L4 (24 GiB Class)",
                "gpu_name": "NVIDIA L4",
                "gpu_vram_gib": 22.5,
                "host_ram_gib": 53.0,
                "nvme_free_gib": 80.0,
                "max_resident_models": 1,
                "qwen_dtype": "bfloat16",
                "code2wav_max_batch": 8,
                "allow_lora": True,
            }

            def _fast_clean(inp, outp, *, params, work_dir, model_manager=None, ffmpeg_bin="ffmpeg"):
                return self.ns["clean_uploaded_voice_recording"](
                    inp,
                    outp,
                    params=params,
                    work_dir=work_dir,
                    model_manager=model_manager,
                    separator_fn=lambda p, wd: p,
                    denoise_fn=lambda p, wd: p,
                    ffmpeg_bin=ffmpeg_bin,
                )

            with tempfile.TemporaryDirectory() as td:
                td_p = Path(td)
                mgr = self.ns["SingleResidencyModelManager"](
                    hw_info=hw_info,
                    env_info={"effective_voxcpm_optimize": False},
                    hf_hub_cache=td_p / "hub",
                    cuda_empty_cache_fn=lambda: None,
                )

                # 1. voice_cleanup happy path -> cleaned.wav + Whisper auto-ASR transcript
                j_clean_ok = vs_store.create_job(
                    {"job_type": "voice_cleanup", "source_gcs_path": raw_up["gcs_object_path"]}
                )["job"]
                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_1", worker_token="wt5_1", hw_info=hw_info)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_1",
                        worker_token="wt5_1",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w1",
                        cache_dir=td_p / "c1",
                        invoke_unassign=False,
                        cleanup_fn=_fast_clean,
                        asr_fn=lambda *a, **kw: {
                            "detected_transcript": "Welcome back to the castle studio.",
                            "detected_language": "English",
                            "detected_word_count": 6,
                            "asr_model_id": WHISPER_ASR_MODEL_ID,
                            "asr_warning_code": None,
                        },
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                c_ok = vs_store.get_job(j_clean_ok["job_id"])["job"]
                self.assertEqual(c_ok["status"], "completed")
                self.assertEqual(c_ok["outputs"][0]["detected_transcript"], "Welcome back to the castle studio.")
                self.assertEqual(c_ok["outputs"][0]["detected_language"], "English")
                self.assertEqual(c_ok["outputs"][0]["detected_word_count"], 6)
                self.assertEqual(c_ok["outputs"][0]["asr_model_id"], "openai/whisper-small")
                self.assertIsNone(c_ok["outputs"][0]["asr_warning_code"])

                # 2. EC-03: voice_cleanup with empty ASR output -> preserves cleaned.wav, blank transcript, explicit warning
                j_clean_empty = vs_store.create_job(
                    {"job_type": "voice_cleanup", "source_gcs_path": raw_up["gcs_object_path"]}
                )["job"]
                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_2", worker_token="wt5_2", hw_info=hw_info)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_2",
                        worker_token="wt5_2",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w2",
                        cache_dir=td_p / "c2",
                        invoke_unassign=False,
                        cleanup_fn=_fast_clean,
                        asr_fn=lambda *a, **kw: {
                            "detected_transcript": "",
                            "detected_language": "Auto",
                            "detected_word_count": 0,
                            "asr_model_id": WHISPER_ASR_MODEL_ID,
                            "asr_warning_code": "ASR_EMPTY_TRANSCRIPT",
                            "warning_message": "ASR_EMPTY_TRANSCRIPT: silent audio.",
                        },
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                c_emp = vs_store.get_job(j_clean_empty["job_id"])["job"]
                self.assertEqual(c_emp["status"], "completed")
                self.assertIn(c_emp["outputs"][0]["gcs_object_path"], state.objects)
                self.assertEqual(c_emp["outputs"][0]["detected_transcript"], "")
                self.assertEqual(c_emp["outputs"][0]["asr_warning_code"], "ASR_EMPTY_TRANSCRIPT")
                self.assertTrue(any("ASR_EMPTY_TRANSCRIPT" in w for w in c_emp["warnings"]))

                # 3. voice_cleanup with crashing ASR -> ASR_UNAVAILABLE warning, cleaned.wav preserved
                j_clean_err = vs_store.create_job(
                    {"job_type": "voice_cleanup", "source_gcs_path": raw_up["gcs_object_path"]}
                )["job"]
                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_3", worker_token="wt5_3", hw_info=hw_info)

                def _boom_asr(*a, **kw):
                    raise RuntimeError("Whisper OOM")

                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_3",
                        worker_token="wt5_3",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w3",
                        cache_dir=td_p / "c3",
                        invoke_unassign=False,
                        cleanup_fn=_fast_clean,
                        asr_fn=_boom_asr,
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                c_err = vs_store.get_job(j_clean_err["job_id"])["job"]
                self.assertEqual(c_err["status"], "completed")
                self.assertIn(c_err["outputs"][0]["gcs_object_path"], state.objects)
                self.assertEqual(c_err["outputs"][0]["detected_transcript"], "")
                self.assertEqual(c_err["outputs"][0]["asr_warning_code"], "ASR_UNAVAILABLE")
                self.assertTrue(any("ASR_UNAVAILABLE" in w for w in c_err["warnings"]))

                # 4. voice_transcribe with apply_to_voice_meta=True -> atomic meta update + stale .pt deletion!
                vs_store.save_structured_voice(
                    voice_id="repair_target",
                    display_name="Repair Target",
                    master_wav_bytes=_make_wav_bytes(duration_sec=8.0, sample_rate=48000),
                    origin="cloned_recording",
                    language="Auto",
                    ref_text="Old broken partial transcript.",
                )
                # Seed stale cached .pt prompts + qwen_prompt_model_size="1b7"
                vs_store.update_voice_meta("repair_target", {"qwen_prompt_model_size": "1b7"})
                state.seed("refs/voices/repair_target/qwen_prompt_1b7.pt", b"stale-1b7")
                state.seed("refs/voices/repair_target/qwen_prompt_0b6.pt", b"stale-0b6")

                j_tr = vs_store.create_job(
                    {"job_type": "voice_transcribe", "voice_id": "repair_target", "apply_to_voice_meta": True}
                )["job"]
                self.assertEqual(j_tr["engine"], "whisper_asr")
                self.assertEqual(j_tr["params"]["source_gcs_path"], "refs/voices/repair_target/master_ref.wav")

                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_4", worker_token="wt5_4", hw_info=hw_info)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_4",
                        worker_token="wt5_4",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w4",
                        cache_dir=td_p / "c4",
                        invoke_unassign=False,
                        asr_fn=lambda *a, **kw: {
                            "detected_transcript": "This is the complete verbatim eight second recording from start to finish.",
                            "detected_language": "English",
                            "detected_word_count": 12,
                            "asr_model_id": WHISPER_ASR_MODEL_ID,
                            "asr_warning_code": None,
                        },
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                tr_done = vs_store.get_job(j_tr["job_id"])["job"]
                self.assertEqual(tr_done["status"], "completed")
                self.assertTrue(tr_done["outputs"][0]["voice_meta_updated"])
                self.assertEqual(
                    sorted(tr_done["outputs"][0]["invalidated_qwen_prompt_paths"]),
                    ["refs/voices/repair_target/qwen_prompt_0b6.pt", "refs/voices/repair_target/qwen_prompt_1b7.pt"],
                )
                self.assertNotIn("refs/voices/repair_target/qwen_prompt_1b7.pt", state.objects)
                self.assertNotIn("refs/voices/repair_target/qwen_prompt_0b6.pt", state.objects)
                vmeta_after = state.read_json("refs/voices/repair_target/voice_meta.json")
                self.assertEqual(
                    vmeta_after["ref_text"],
                    "This is the complete verbatim eight second recording from start to finish.",
                )
                self.assertEqual(vmeta_after["language"], "English")
                self.assertIsNone(vmeta_after["qwen_prompt_model_size"])

                # 5. voice_transcribe empty transcript MUST NOT overwrite existing ref_text!
                j_tr_emp = vs_store.create_job(
                    {"job_type": "voice_transcribe", "voice_id": "repair_target", "apply_to_voice_meta": True}
                )["job"]
                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_5", worker_token="wt5_5", hw_info=hw_info)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_5",
                        worker_token="wt5_5",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w5",
                        cache_dir=td_p / "c5",
                        invoke_unassign=False,
                        asr_fn=lambda *a, **kw: {
                            "detected_transcript": "",
                            "detected_language": "Auto",
                            "detected_word_count": 0,
                            "asr_model_id": WHISPER_ASR_MODEL_ID,
                            "asr_warning_code": "ASR_EMPTY_TRANSCRIPT",
                        },
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                tr_emp_done = vs_store.get_job(j_tr_emp["job_id"])["job"]
                self.assertEqual(tr_emp_done["status"], "completed")
                self.assertFalse(tr_emp_done["outputs"][0]["voice_meta_updated"])
                self.assertEqual(
                    state.read_json("refs/voices/repair_target/voice_meta.json")["ref_text"],
                    "This is the complete verbatim eight second recording from start to finish.",
                )

                # 6. voice_transcribe failing ASR -> fails fast with ASR_UNAVAILABLE
                j_tr_fail = vs_store.create_job(
                    {"job_type": "voice_transcribe", "voice_id": "repair_target", "apply_to_voice_meta": False}
                )["job"]
                self.ns["claim_voice_studio_session"](client, session_id="voc_s5_6", worker_token="wt5_6", hw_info=hw_info)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_s5_6",
                        worker_token="wt5_6",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "w6",
                        cache_dir=td_p / "c6",
                        invoke_unassign=False,
                        asr_fn=_boom_asr,
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                tr_fail_done = vs_store.get_job(j_tr_fail["job_id"])["job"]
                self.assertEqual(tr_fail_done["status"], "failed")
                self.assertEqual(tr_fail_done["error"]["code"], "ASR_UNAVAILABLE")
        finally:
            if prev_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = prev_tok
            srv.shutdown()
            srv.server_close()


# ===========================================================================
# Group 6: list_dialogue_takes, Real FFmpeg Lock Trim, One-to-One Binding & EC-16
# ===========================================================================
class TestGroup6DialogueTakesLockTrimOneToOneAndEC16(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.clock = [1_760_100_000.0]
        self.store = VoiceStudioGCSStore(gcs=self.gcs, now_fn=lambda: self.clock[0])

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def test_list_dialogue_takes_filters_ordering_and_zero_head_calls(self) -> None:
        wav_5s = _make_wav_bytes(duration_sec=5.0, sample_rate=48000)
        self.store.save_structured_voice(
            voice_id="hero_knight",
            display_name="Hero Knight",
            master_wav_bytes=wav_5s,
            origin="cloned_recording",
            language="English",
            ref_text="Ready at the castle gates.",
            default_character_ref="refs/people/knight.png",
        )
        self.store.save_structured_voice(
            voice_id="dark_mage",
            display_name="Dark Mage",
            master_wav_bytes=wav_5s,
            origin="designed_qwen3",
            language="English",
            ref_text="The shadows awaken tonight.",
            default_character_ref="refs/people/mage.png",
        )

        # Seed 2 completed voice_synthesize jobs + 1 completed voice_design + 1 failed voice_synthesize
        self.clock[0] += 10.0
        j1 = self.store.create_job(
            {
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "voice_id": "hero_knight",
                "text": "Hold the western ramparts!",
                "num_takes": 2,
            }
        )["job"]
        j1_path = f"{VOICE_JOBS_PREFIX}{j1['job_id']}/job.json"
        j1_doc = self.state.read_json(j1_path)
        j1_doc["status"] = "completed"
        j1_doc["outputs"] = [
            {
                "index": 0,
                "filename": "take_00.wav",
                "gcs_object_path": f"{VOICE_JOBS_PREFIX}{j1['job_id']}/outputs/take_00.wav",
                "duration_sec": 3.45,
                "sample_rate": 48000,
                "ref_text": "Hold the western ramparts!",
                "language": "English",
                "measured_lufs": -17.1,
                "measured_true_peak_dbfs": -1.6,
                "clip_fit": {"gated": False, "fits": True},
            },
            {
                "index": 1,
                "filename": "take_01.wav",
                "gcs_object_path": f"{VOICE_JOBS_PREFIX}{j1['job_id']}/outputs/take_01.wav",
                "duration_sec": 3.60,
                "sample_rate": 48000,
                "ref_text": "Hold the western ramparts!",
                "language": "English",
                "measured_lufs": -16.9,
                "measured_true_peak_dbfs": -1.5,
                "clip_fit": {"gated": False, "fits": True},
            },
        ]
        self.state.seed_json(j1_path, j1_doc)

        self.clock[0] += 10.0
        j2 = self.store.create_job(
            {
                "job_type": "voice_synthesize",
                "engine": "qwen3_tts",
                "voice_id": "dark_mage",
                "text": "Shadows consume the keep.",
                "language": "English",
            }
        )["job"]
        j2_path = f"{VOICE_JOBS_PREFIX}{j2['job_id']}/job.json"
        j2_doc = self.state.read_json(j2_path)
        j2_doc["status"] = "completed"
        j2_doc["outputs"] = [
            {
                "index": 0,
                "filename": "take_00.wav",
                "gcs_object_path": f"{VOICE_JOBS_PREFIX}{j2['job_id']}/outputs/take_00.wav",
                "duration_sec": 4.10,
                "sample_rate": 24000,
                "ref_text": "Shadows consume the keep.",
                "language": "English",
                "measured_lufs": -17.4,
                "measured_true_peak_dbfs": -1.8,
                "clip_fit": {"gated": False, "fits": True},
            }
        ]
        self.state.seed_json(j2_path, j2_doc)

        # Completed voice_design (MUST be excluded from dialogue takes)
        self.clock[0] += 10.0
        j_des = self.store.create_job(
            {"job_type": "voice_design", "engine": "voxcpm2", "control": "deep voice", "text": "Design audition."}
        )["job"]
        j_des_path = f"{VOICE_JOBS_PREFIX}{j_des['job_id']}/job.json"
        j_des_doc = self.state.read_json(j_des_path)
        j_des_doc["status"] = "completed"
        j_des_doc["outputs"] = [
            {
                "index": 0,
                "filename": "take_00.wav",
                "gcs_object_path": f"{VOICE_JOBS_PREFIX}{j_des['job_id']}/outputs/take_00.wav",
                "duration_sec": 2.5,
                "sample_rate": 48000,
            }
        ]
        self.state.seed_json(j_des_path, j_des_doc)

        # Failed voice_synthesize (MUST be excluded)
        j_fail = self.store.create_job(
            {"job_type": "voice_synthesize", "engine": "voxcpm2", "voice_id": "hero_knight", "text": "Failed."}
        )["job"]
        j_fail_path = f"{VOICE_JOBS_PREFIX}{j_fail['job_id']}/job.json"
        j_fail_doc = self.state.read_json(j_fail_path)
        j_fail_doc["status"] = "failed"
        self.state.seed_json(j_fail_path, j_fail_doc)

        heads_before = self.state.head_calls
        all_takes = self.store.list_dialogue_takes()
        self.assertEqual(self.state.head_calls - heads_before, 0, "list_dialogue_takes must issue 0 head_object calls")
        self.assertEqual(all_takes["count"], 3)
        # Newest job first, then take_index ASC within same job
        self.assertEqual(
            [t["take_id"] for t in all_takes["takes"]],
            [f"{j2['job_id']}:take_00", f"{j1['job_id']}:take_00", f"{j1['job_id']}:take_01"],
        )

        # Verify all standardized fields
        t0 = all_takes["takes"][0]
        required_keys = {
            "take_id",
            "job_id",
            "take_index",
            "gcs_object_path",
            "preview_url",
            "download_url",
            "voice_id",
            "voice_display_name",
            "default_character_ref",
            "engine",
            "synthesis_mode",
            "spoken_text",
            "language",
            "duration_sec",
            "sample_rate",
            "measured_lufs",
            "measured_true_peak_dbfs",
            "clip_fit",
            "created_at",
        }
        self.assertTrue(required_keys.issubset(set(t0.keys())))
        self.assertEqual(t0["voice_display_name"], "Dark Mage")
        self.assertEqual(t0["default_character_ref"], "refs/people/mage.png")
        self.assertEqual(t0["preview_url"], build_voice_studio_media_url(t0["gcs_object_path"], download=False))
        self.assertEqual(t0["download_url"], build_voice_studio_media_url(t0["gcs_object_path"], download=True))

        # Filters: voice_id, character_ref, q, limit
        by_vid = self.store.list_dialogue_takes(voice_id="hero_knight")
        self.assertEqual(by_vid["count"], 2)
        by_char = self.store.list_dialogue_takes(character_ref="refs/people/mage.png")
        self.assertEqual(by_char["count"], 1)
        self.assertEqual(by_char["takes"][0]["voice_id"], "dark_mage")
        by_q = self.store.list_dialogue_takes(q="RAMPARTS")
        self.assertEqual(by_q["count"], 2)
        limited = self.store.list_dialogue_takes(limit=1)
        self.assertEqual(limited["count"], 1)
        self.assertEqual(limited["total_matched"], 3)

    def test_real_ffmpeg_lock_trim_detected_transcript_inheritance_and_bounds(self) -> None:
        self.assertIsNotNone(shutil.which("ffmpeg"), "Real local ffmpeg required for excerpt trimming test")
        wav_25s = _make_pcm16_wav_bytes(duration_sec=25.0, sample_rate=48000)

        # Direct trim helper validation
        with self.assertRaises(FilmsValidationError) as c_short:
            trim_wav_bytes_excerpt(wav_25s, trim_start_sec=1.0, trim_end_sec=3.0)  # 2.0s < 3.0s
        self.assertEqual(c_short.exception.code, "INVALID_TRIM_RANGE")

        with self.assertRaises(FilmsValidationError) as c_oob:
            trim_wav_bytes_excerpt(wav_25s, trim_start_sec=20.0, trim_end_sec=28.0)  # > 25.0s
        self.assertEqual(c_oob.exception.code, "INVALID_TRIM_RANGE")

        # Seed a completed voice_cleanup job with detected_transcript + stale qwen_prompt_1b7.pt
        up = self.store.upload_raw_voice_audio(wav_25s, "long_raw.wav", purpose="clone_ref")
        j_clean = self.store.create_job(
            {"job_type": "voice_cleanup", "source_gcs_path": up["gcs_object_path"]}
        )["job"]
        jid = j_clean["job_id"]
        cleaned_obj = f"{VOICE_JOBS_PREFIX}{jid}/outputs/cleaned.wav"
        pt_obj = f"{VOICE_JOBS_PREFIX}{jid}/outputs/qwen_prompt_1b7.pt"
        self.state.seed(cleaned_obj, wav_25s, content_type="audio/wav")
        self.state.seed(pt_obj, b"stale-pt")
        j_doc = self.state.read_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json")
        j_doc["status"] = "completed"
        j_doc["outputs"] = [
            {
                "index": 0,
                "filename": "cleaned.wav",
                "gcs_object_path": cleaned_obj,
                "duration_sec": 25.0,
                "sample_rate": 48000,
                "cleanup_applied": True,
                "detected_transcript": "Auto transcribed full twenty five second reference clip.",
                "detected_language": "English",
                "qwen_prompt_gcs_path": pt_obj,
                "qwen_prompt_model_size": "1b7",
            }
        ]
        self.state.seed_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json", j_doc)

        # 1. Trimmed lock (2.0s -> 9.5s = 7.5s via real ffmpeg): skips stale .pt, inherits detected_transcript, warns!
        locked_trim = self.store.lock_voice_from_job(
            jid,
            voice_id="trimmed_hero",
            display_name="Trimmed Hero",
            trim_start_sec=2.0,
            trim_end_sec=9.5,
        )
        self.assertTrue(locked_trim["ok"])
        self.assertTrue(locked_trim["trimmed"])
        self.assertEqual(locked_trim["trim_info"]["backend"], "ffmpeg")
        self.assertAlmostEqual(locked_trim["voice_meta"]["duration_sec"], 7.5, delta=0.05)
        self.assertIsNone(locked_trim["voice_meta"]["qwen_prompt_model_size"])
        self.assertNotIn("refs/voices/trimmed_hero/qwen_prompt_1b7.pt", self.state.objects)
        self.assertEqual(
            locked_trim["voice_meta"]["ref_text"],
            "Auto transcribed full twenty five second reference clip.",
        )
        self.assertTrue(len(locked_trim["warnings"]) >= 1)

        # Verify actual uploaded master_ref.wav duration matches ~7.5s
        master_bytes, _ = self.store.read_media_bytes("refs/voices/trimmed_hero/master_ref.wav")
        exact = measure_wav_duration_exact(master_bytes)
        self.assertAlmostEqual(exact["duration_sec"], 7.5, delta=0.05)

        # 2. Untrimmed lock uses zero-download copy & copies .pt cleanly
        locked_full = self.store.lock_voice_from_job(
            jid,
            voice_id="full_hero",
            display_name="Full Hero",
        )
        self.assertFalse(locked_full["trimmed"])
        self.assertAlmostEqual(locked_full["voice_meta"]["duration_sec"], 25.0, places=2)
        self.assertEqual(locked_full["voice_meta"]["qwen_prompt_model_size"], "1b7")
        self.assertIn("refs/voices/full_hero/qwen_prompt_1b7.pt", self.state.objects)

    def test_atomic_one_to_one_character_reassignment_pt_invalidation_and_ec16_28s_voice(self) -> None:
        wav_10s = _make_wav_bytes(duration_sec=10.0, sample_rate=48000)
        wav_28s = _make_wav_bytes(duration_sec=28.0, sample_rate=48000)
        valid_28s_ref = " ".join(f"senator{i}" for i in range(62))  # ~2.21 wps

        self.store.save_structured_voice(
            voice_id="voice_alpha",
            display_name="Voice Alpha",
            master_wav_bytes=wav_10s,
            origin="cloned_recording",
            language="English",
            ref_text="First voice bound to the hero character.",
            default_character_ref="refs/people/hero.png",
        )
        self.store.update_voice_meta("voice_alpha", {"qwen_prompt_model_size": "1b7"})
        self.state.seed("refs/voices/voice_alpha/qwen_prompt_1b7.pt", b"pt-alpha")

        # Updating display_name WITHOUT changing ref_text preserves cached .pt
        upd_name = self.store.update_voice_meta("voice_alpha", {"display_name": "Voice Alpha Prime"})
        self.assertFalse(upd_name["ref_text_changed"])
        self.assertIn("refs/voices/voice_alpha/qwen_prompt_1b7.pt", self.state.objects)
        self.assertEqual(upd_name["voice_meta"]["qwen_prompt_model_size"], "1b7")

        # Updating ref_text invalidates stale .pt & clears qwen_prompt_model_size=None
        upd_text = self.store.update_voice_meta("voice_alpha", {"ref_text": "Updated verbatim transcript for alpha."})
        self.assertTrue(upd_text["ref_text_changed"])
        self.assertEqual(upd_text["invalidated_qwen_prompt_paths"], ["refs/voices/voice_alpha/qwen_prompt_1b7.pt"])
        self.assertNotIn("refs/voices/voice_alpha/qwen_prompt_1b7.pt", self.state.objects)
        self.assertIsNone(upd_text["voice_meta"]["qwen_prompt_model_size"])

        # EC-16: Save 28.0s voice & assign same character with clear_previous_owner=True
        self.clock[0] += 20.0
        self.store.save_structured_voice(
            voice_id="voice_senator_28s",
            display_name="Senator 28s",
            master_wav_bytes=wav_28s,
            origin="cloned_recording",
            language="English",
            ref_text=valid_28s_ref,
            default_character_ref="refs/people/hero.png",
            clear_previous_owner=True,
        )
        alpha_meta = self.state.read_json("refs/voices/voice_alpha/voice_meta.json")
        senator_meta = self.state.read_json("refs/voices/voice_senator_28s/voice_meta.json")
        self.assertIsNone(alpha_meta["default_character_ref"])
        self.assertEqual(senator_meta["default_character_ref"], "refs/people/hero.png")

        # Reassign back via update_voice_meta(..., clear_previous_owner=True)
        self.clock[0] += 20.0
        reassigned = self.store.update_voice_meta(
            "voice_alpha",
            {"default_character_ref": "refs/people/hero.png"},
            clear_previous_owner=True,
        )
        self.assertEqual(reassigned["cleared_previous_owner_voice_ids"], ["voice_senator_28s"])
        self.assertIsNone(self.state.read_json("refs/voices/voice_senator_28s/voice_meta.json")["default_character_ref"])

        # Deterministic duplicate resolution helper (§3.1)
        dup_res = resolve_default_voice_for_character(
            [
                {"voice_id": "old_v", "default_character_ref": "refs/people/hero.png", "updated_at": "2026-12-20T00:00:00Z"},
                {"voice_id": "new_v", "default_character_ref": "refs/people/hero.png", "updated_at": "2026-12-27T00:00:00Z"},
            ],
            "refs/people/hero.png",
        )
        self.assertEqual(dup_res["voice_id"], "new_v")
        self.assertEqual(dup_res["duplicate_voice_ids"], ["old_v"])
        self.assertIsNotNone(dup_res["warning"])

        # EC-16: list_voices() flags > 15s badge non-blockingly, and ALL 3 synthesis modes succeed on 28s voice!
        listed = self.store.list_voices()["voices"]
        by_id = {v["voice_id"]: v for v in listed if v.get("structured")}
        self.assertTrue(by_id["voice_senator_28s"]["exceeds_legacy_h3_voice_ref_cap"])
        self.assertTrue(by_id["voice_senator_28s"]["valid_for_voice_studio_dialogue"])
        self.assertFalse(by_id["voice_alpha"]["exceeds_legacy_h3_voice_ref_cap"])
        self.assertEqual(LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC, 15.0)

        j_ctrl = self.store.create_job(
            {
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "voice_id": "voice_senator_28s",
                "text": "Good evening, citizens.",
            }
        )["job"]
        self.assertEqual(j_ctrl["synthesis_mode"], "controllable_clone")

        j_ult = self.store.create_job(
            {
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "synthesis_mode": "ultimate_clone",
                "voice_id": "voice_senator_28s",
                "text": "Good evening, citizens.",
            }
        )["job"]
        self.assertEqual(j_ult["synthesis_mode"], "ultimate_clone")
        self.assertTrue(j_ult["params"]["wire_prompt_text"].endswith(" "))

        j_qwen = self.store.create_job(
            {
                "job_type": "voice_synthesize",
                "engine": "qwen3_tts",
                "voice_id": "voice_senator_28s",
                "text": "Good evening, citizens.",
                "language": "English",
            }
        )["job"]
        self.assertTrue(j_qwen["params"]["non_streaming_mode"])


if __name__ == "__main__":
    unittest.main()
