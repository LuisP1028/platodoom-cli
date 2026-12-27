# Refined Specification (Auto-Bridged Stage 1 for FS-041 Part 1 Run `20261227T000002-793-jym1`)

## Active FS-041 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T000002-793-jym1/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261227T000002-793-jym1/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, and Part 1 pytest verification suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261227T000002-793-jym1` for human review and merge before running `scan-plan-implement-fs041-part2.mts`.

## FS-041 PART 1 OF 3 Governance, Official Input Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`). First-principles modeling, root-cause ownership, fail-fast validation (never swallow errors or silently degrade unsupported modes), and zero local neural model imports (`<= 200 MiB` RAM / `<= 500 ms` cold import on the 8 GB M1 Mac).
- **STRICT PART 1 SCOPE ONLY (Part 2 Colab Worker Notebook & Part 3 `films.py` API/UI Deferred):**
  - **IN SCOPE:**
    1. **New Pure-Stdlib Domain Module `platodoom/voice_studio.py` (§1, §3.2–§3.4, §4.1–§4.3, §5.2–§5.3, §6–§8):**
       - Zero eager `torch`/`librosa`/`numpy`/`soundfile`/`PIL` imports (`<= 500 ms` cold boot).
       - **Official `VoxCPM2` Input, Mode & Sanitization Contracts (§3.2–§3.3):**
         - Expose canonical modes: `voice_design` (Mode 1: text + non-empty `control`, zero audio refs -> `f'({sanitized_control}){target_text}'`), `controllable_clone` (Mode 2: `reference_wav_path` only, zero `prompt_wav_path`/`prompt_text`, optional `(control)` delivery/mood), and `ultimate_clone` (Mode 3: same WAV in BOTH `reference_wav_path` & `prompt_wav_path` + exact verbatim `prompt_text`, plain `target_text` ONLY).
         - **HARD FAIL-FAST (`INVALID_VOXCPM_MODE_CONFLICT`):** Reject any non-empty `control` passed with `prompt_wav_path` / `prompt_text` (EC-05 — prevents `#360`/`#465` spoken-aloud control tags).
         - Strip all nested ASCII/full-width parentheses `()（）` inside `control` and collapse whitespace/newlines before wrapping; enforce `normalize=False` whenever `control`, inline tags, or phonemes are active (EC-06); enforce `load_denoiser=False` & `denoise=False` (EC-04).
         - Validate official case-sensitive inline non-verbal tags (`[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]`), `cfg_value` (`[0.1, 10.0]`, default `2.0`), `inference_timesteps` (`[1, 100]`, default `10`), `min_len` (`2`), `max_len` (`prefix + max_len < 8192`), `retry_badcase` (`True`, max `3`, ratio `6.0`), deterministic `seed`, sentence-boundary chunker (`1–3` sentences/call per `#234`/`#372`, EC-12), and short `< 1s` utterance advisory (`#357`).
       - **Official `VoxCPM2` LoRA Manifest & YAML Contracts (§3.4, EC-10):**
         - Validate & build `train.jsonl` + `val.jsonl` (`audio`, sentence-cased exact `text` rejecting ALL-CAPS, `duration` in `[3.0, 30.0]s`, `>= 60.0s` total clean speech else `INSUFFICIENT_LORA_AUDIO`, `10%` / min `2` validation clips, `30%–50%` `ref_audio` + `ref_duration` pairing, `< 0.50s` trailing silence constraint).
         - Generate official VoxCPM2 LoRA YAML strictly locking `pretrained_path: 'openbmb/VoxCPM2'`, **`sample_rate: 16000`** (NEVER `48000`!), `out_sample_rate: 48000`, `batch_size: 2`, `grad_accum_steps: 8`, `max_batch_tokens: 8192`, `learning_rate: 0.0001`, `lora: {enable_lm: true, enable_dit: true, enable_proj: false, r: 32, alpha: 32, dropout: 0.0}`, `distribute: true`, `hf_model_id: 'openbmb/VoxCPM2'`, early-stop `1–3` epochs (`100–500` steps).
       - **Official `Qwen3-TTS` (`VoiceDesign` & `Base`) Contracts (§4.1–§4.3, EC-07..EC-09, EC-13):**
         - Validate exact 11-language case-insensitive enum (`Auto`, `Chinese`, `English`, `French`, `German`, `Italian`, `Japanese`, `Korean`, `Portuguese`, `Russian`, `Spanish` — dialects/unknowns fail fast with `INVALID_QWEN_LANGUAGE`).
         - Validate `1.7B-VoiceDesign` inputs: non-empty `text`, non-empty `instruct` `<= 500` chars (`MISSING_VOICE_DESIGN_INSTRUCT` / `INVALID_VOICE_DESIGN_INSTRUCT`), zero celebrity-imitation requests, `audition_count` in `1..4`, `non_streaming_mode=True`, `max_new_tokens=2048`.
         - Validate `1.7B-Base` / `0.6B-Base` cloning inputs: **strict fail-fast `QWEN_BASE_INSTRUCT_UNSUPPORTED`** if any non-empty `instruct` is supplied (EC-07), **`MISSING_REF_TEXT_FOR_ICL`** when `x_vector_only_mode=False` and `ref_text` is empty, **`QWEN_PROMPT_MODEL_MISMATCH`** if cached `.pt` `model_size` (`1b7` vs `0b6`) mismatches active model (EC-09), batch decode ceiling `<= 4` on `16 GiB` GPUs (`#410`), `data:audio/wav;base64,` normalization helper (EC-08), and strict fail-fast **`QWEN_SFT_PROHIBITED`** rejecting any request to invoke broken upstream `Qwen3-TTS` SFT (`sft_12hz.py`).
       - **Canonical GCS Voice Library & No-Tunnel `VoiceStudioGCSStore` (§5.2–§5.3):**
         - Implement structured `refs/voices/<voice_id>/{master_ref.wav, voice_meta.json, raw_upload.<ext>, qwen_prompt_1b7.pt, lora/{lora_weights.safetensors, lora_config.json}}` schema + validator (`voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `duration_sec`, `sample_rate`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `created_at`, `updated_at`) with 100% backward-compatible discovery of existing flat `refs/voices/*.wav` files.
         - Implement `VoiceStudioGCSStore` (`voice_studio/{session/active.json, session/control.json, inbox/<job_id>.json, jobs/<job_id>/job.json, outputs/}`) supporting OCC CAS session boot/fencing/heartbeat/shutdown and job types `voice_design`, `voice_cleanup`, `voice_synthesize`, `voice_lora_train`.
         - Implement MiniMax-H3 clip-duration compatibility gate (`5s=124f`, `10s=243f`, `15s=362f` @ `24 fps`) failing fast with **`DIALOGUE_EXCEEDS_CLIP_DURATION`** whenever `audio_duration_sec > target_clip_duration_sec - 0.15` (EC-14), reporting measured duration and recommended next clip tier.
    2. **Colab Voice Studio Staging in `platodoom/films_colab.py` (§2, §6):**
       - Add `generate_voice_studio_session_id`, `validate_voice_studio_session_params`, `build_configured_voice_studio_notebook_dict`, `resolve_staged_voice_studio_notebook_path`, `write_local_configured_voice_studio_notebook`, `stage_voice_studio_colab_notebook`, `parse_voice_studio_receipt_from_output`, and isolated `films_voice_studio` Drive launcher / Selenium Auto-Run helpers (stamping `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`, enforcing `_assert_notebook_has_no_hardcoded_secrets`, leaving all existing Image Studio and MiniMax-H3 helpers untouched).
    3. **Backward-Compatible Structured Voice Resolution in `platodoom/channels.py` (§5.2):**
       - Ensure voice reference resolution cleanly supports BOTH legacy flat `refs/voices/<name>.wav` and structured `refs/voices/<voice_id>/master_ref.wav` without breaking any existing episode/swap manifest validators.
    4. **Bundle Manifest Sync (`platodoom/bundle.py` & `bin/platodoom.mjs`):**
       - Register `platodoom/voice_studio.py` cleanly in `RUNTIME_BUNDLE_MANIFEST` across both files (note: register `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in Part 2 when that notebook file is created, so Part 1 bundle parity tests never fail on a missing file!).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT create `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (Part 2); do NOT edit `platodoom/films.py` (Part 3); do NOT touch `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{2,3}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 files and pytest verification suites.
- **Runtime Verification Hygiene:** Write and execute comprehensive `pytest` tests (`tests/test_fs041_part1_voice_studio_contracts_and_store.py`) proving: (1) `platodoom/voice_studio.py` cold import `<= 500 ms` with zero eager ML imports; (2) VoxCPM2 Modes 1/2/3 formatting, inner-paren stripping, `normalize=False`, `load_denoiser=False`, inline tag check, sentence chunking, `< 1s` warning, and `INVALID_VOXCPM_MODE_CONFLICT` fail-fast; (3) VoxCPM2 LoRA JSONL + YAML (`sample_rate==16000`, `out_sample_rate==48000`, `INSUFFICIENT_LORA_AUDIO`, ALL-CAPS rejection, `30–50%` `ref_audio`); (4) Qwen3-TTS 11-lang enum (`INVALID_QWEN_LANGUAGE`), `<= 500` char `instruct`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `MISSING_REF_TEXT_FOR_ICL`, `QWEN_PROMPT_MODEL_MISMATCH`, `QWEN_SFT_PROHIBITED`, base64 prefixing; (5) GCS Voice Library structured + legacy flat compatibility & `VoiceStudioGCSStore` OCC CAS session/job lifecycle; (6) MiniMax-H3 `DIALOGUE_EXCEEDS_CLIP_DURATION` gate; (7) `films_colab.py` Voice Studio 6-param stamping + zero-secret guard; and (8) `RUNTIME_BUNDLE_MANIFEST` parity + existing `tests/test_colab_drive_notebook_sync.py` & `tests/test_fs031_per_clip_dialogue_controls.py` passing with zero regressions.

## Seed Specification (`functional_specification_041.md`)
# Functional Specification 041: Official `VoxCPM2` & `Qwen3-TTS` (VoiceDesign + Base) Colab Voice Studio, Input Contracts & GCS Voice Library Architecture

**Document ID:** `functional_specification_041`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` — Dual-Engine Colab GPU Voice Studio (`openbmb/VoxCPM2` + `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` & `Qwen/Qwen3-TTS-12Hz-1.7B-Base`), Pre-Clone Audio Hygiene Pipeline, Own-Voice LoRA Fine-Tuning Contract, and Canonical `{GCS Single Source of Truth}` Character Voice Library (`refs/voices/`)  
**Builds On:**
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Official MiniMax-H3 Dialogue Syntax Contract & Per-Clip Dialogue Controls)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Utility-Only Local Studio UI Architecture)
- [functional_specification_037.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_037.md) & [functional_specification_040.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_040.md) (Proven No-Tunnel `{GCS Single Source of Truth}` Live Colab Worker Lifecycle & Fail-Fast Hardware/Startup Gates)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Primary-Source Foundations:**
- [voxcpm2_and_qwen3_tts_official_contracts_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voxcpm2_and_qwen3_tts_official_contracts_research.md) — Direct source-code audit of `OpenBMB/VoxCPM` (`main` @ `300e4260` vs PyPI `2.0.3`), `openbmb/VoxCPM2` (`7936080b`), `QwenLM/Qwen3-TTS` (`main` @ `022e286b`, PyPI `qwen-tts==0.1.1`), `Qwen/Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base,CustomVoice}`, `Qwen/Qwen3-TTS-12Hz-0.6B-Base`, `arXiv:2601.15621v1`, Alibaba Cloud Model Studio Voice Design official docs (2026-12-11), and live upstream GitHub issue trackers.
- [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/voice_cloning_and_minimax_h3_research.md) — Direct source-code audit of `MiniMax-AI/MiniMax-H3`, `Comfy-Org/ComfyUI` (`nodes_minimax_h3.py`, `text_encoders/minimax.py`, `ldm/minimax/{model.py,audio_vae.py}`, `model_base.py`, `sd.py`), and `huggingface/diffusers` (`minimax_h3`).

---

## 1. Executive Summary, Feasibility Gate & Active Pushback Decisions

### 1.1 Core Desired `{functionality}`
Equip `platodoom-cli` with a 100% free, self-hosted, commercially permissive (**Apache-2.0 / MIT**) dual-engine voice studio running on Google Colab GPUs so operators can give every character a permanent, high-fidelity voice through **both** voice creation from text and real voice cloning:

1. **Dual-Engine Voice Creation from Text (Audition → Lock):** Generate novel fictional character voices from natural-language descriptions using **either** `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` (dedicated multidimensional `instruct` voice designer) **or** `openbmb/VoxCPM2` Voice Design (`48 kHz` native), audition `1..4` short preview takes, and permanently lock the winning `6–10s` reference clip + verbatim transcript into `{GCS Single Source of Truth}` (`refs/voices/`).
2. **High-Fidelity Voice Cloning & Per-Line Acting Control:** Speak unlimited character dialogue lines from any locked voice reference (designed or real-person) via **`VoxCPM2`** at native `48,000 Hz` — supporting **Ultimate Cloning** (maximum speaker likeness with exact transcript) AND **Controllable Cloning** (delivery/emotion/pace steering on top of a locked voice) — with optional native `Qwen/Qwen3-TTS-12Hz-1.7B-Base` cached-prompt playback.
3. **High-Accuracy Own-Voice Lock (Audio Hygiene + `VoxCPM2` LoRA Fine-Tuning):** Automatically strip room echo, background noise, rumble, and runaway trailing silence from user-uploaded recordings, and support fast one-time **`VoxCPM2` LoRA fine-tuning** (`5–10` minutes of clean speech, `~2–5` minutes on Colab L4 `24 GB`) with instant in-memory LoRA hot-swapping so the operator's own voice (or lead characters) sounds unmistakably authentic.
4. **Upstream-Safe Coexistence on Google Colab:** Run `VoxCPM2` and `Qwen3-TTS` reliably inside one shared Google Colab GPU runtime without triggering any of the verified upstream dependency conflicts, PyTorch 2.16 crashes, silent `ModelScope` downloads, or broken API input traps.

### 1.2 Physical Feasibility & Constructive Pushback Gate
Before any downstream planning or coding begins, four empirically verified physical and architectural constraints are locked as non-negotiable design invariants:

| Verified Constraint / Risk | Empirical Primary-Source Proof | Mandatory Architectural Decision |
|---|---|---|
| **1. Local Mac Hardware Ceiling (`Apple M1`, `8.0 GiB` Unified RAM, `Python 3.14.7`)** | Direct hardware telemetry (`arm64`, `hw.memsize = 8,589,345,920 B`, `Python 3.14.7`). Running `VoxCPM2` (`~6.3–8.0 GiB` VRAM/RAM), `Qwen3-TTS 1.7B` (`~5.5–7.0 GiB`), and AI dereverb locally alongside macOS + browser + Studio UI is physically infeasible and guarantees OOM/swap-thrashing (`VoxCPM` also breaks on Python `3.14+`, Issue `#176`). | **ALL neural audio generation, AI dereverb/denoise, and LoRA training MUST execute exclusively on Google Colab GPU.** The local Mac remains strictly lightweight (`< 200 MiB` RAM): UI, audio playback, prompt linting, and optional `FFmpeg` metadata probing. |
| **2. Plain PyPI `voxcpm` Clobbers `qwen-tts` & Ships Broken Build** | PyPI `voxcpm==2.0.3` is **46 commits behind `OpenBMB/VoxCPM` `main`**, missing `seed` (`TypeError`, Issue `#351`) and automatic `lora_config.json` loading (PR `#329`). Plain `pip install voxcpm` also upgrades `transformers` to `5.x` (fatally breaking `qwen-tts==0.1.1`'s hard pin `transformers==4.57.3`, Issue `#237`) and pulls broken `torchcodec`/`wetext`/`gradio>=6` dependencies. | **Strictly forbid plain `pip install voxcpm`.** Install `qwen-tts==0.1.1` first (locking `transformers==4.57.3`, `accelerate==1.12.0`), then install `OpenBMB/VoxCPM` from pinned GitHub `main` (`@300e4260`) with zero transitive dependency override (`--no-deps`) + explicit minimal runtime packages. Pin `torch>=2.5.0,<2.16` (PyTorch `2.16+` breaks `VoxCPM2` `@torch.jit.script`, Issue `#496`). |
| **3. `Qwen3-TTS` Official SFT Script Is Broken Upstream** | Direct audit of `QwenLM/Qwen3-TTS/finetuning/sft_12hz.py` (`main` @ `022e286b`) confirmed triple causal-loss double-shifting (`#371`, `#179` → progressively sped-up gibberish), missing `text_projection` (`#198`), hardcoded `flash_attention_2` (`#372`), `speaker_encoder` deletion, and `32–40+ GiB` A100-only VRAM cost. | **Strictly forbid running upstream `Qwen3-TTS` SFT.** All custom/own-voice fine-tuning MUST execute exclusively via **`VoxCPM2` LoRA** (`~20 GiB` VRAM, verified on Colab L4 `24 GB`, preserves zero-shot flexibility, hot-swaps in memory). |
| **4. Native MiniMax-H3 Multi-Speaker Voice Cloning Is Architecturally Broken** | Direct audit of `Comfy-Org/ComfyUI` `comfy/ldm/minimax/model.py` + `text_encoders/minimax.py` + `MiniMax-AI/MiniMax-H3 #17/#100` proved audio never enters Qwen3-VL and multiple `ref_audios` share one `audio_tag=2` with zero per-slot ID (`0/20` slot-swap fidelity; same-gender collapse even on paid API). | **Generate crisp character dialogue externally FIRST via this Voice Studio**, verify exact clip duration against MiniMax-H3's `5s`/`10s`/`15s` windows, and deliver clean WAV tracks ready for downstream fixed-audio lip-sync rendering (`MiniMaxH3AddGuide(audio=...)` / `audio_denoise_mask=0` + pristine WAV re-mux). |

**Feasibility Verdict:** **`FEASIBLE`** — 100% mathematically and physically grounded on Colab L4 (`24 GB`) / A100 (`40–80 GB`) (and T4 `16 GB` for inference-only), with zero paid APIs and zero local 8 GB Mac memory pressure.

### 1.3 Strict Scope Boundaries & Prohibitions (`DO NOT CODE YET`)
- **Pure Requirements Specification:** This document defines mandatory external library setup invariants, official upstream input/output/YAML/JSONL contracts, audio hygiene contracts, GCS artifact contracts, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits internal helper designs, concrete application syntax, and mechanical code diffs.
- **Preserved Subsystems (Zero Regression):** Existing MiniMax-H3 `{Direct Studio Notebook}`s, `{FIFO Batch Notebook}`s, `Qwen_Image_2_1_Studio.ipynb` (`image_studio/`), `feeds/catalog.json`, `platodoomsocial/`, `{Public TikTok-Style Website}`, and existing flat `refs/voices/*.wav` files remain 100% backward-compatible and untouched by this specification.

---

## 2. Google Colab GPU Setup, Dependency Coexistence & Memory Contract

### 2.1 Hardware Tiers & Fail-Fast Boot Gate
Before downloading weights or claiming jobs, the Colab Voice Studio runtime MUST probe live CUDA GPU telemetry (`torch.cuda.get_device_properties`, free NVMe space, host RAM) and enforce the following deterministic tier matrix:

| Colab GPU Tier | Detected VRAM | Supported Precision | Permitted Capabilities | Forbidden Operations (Fail-Fast) |
|---|---|---|---|---|
| **Unsupported / CPU-only** | `< 14.5 GiB` or no CUDA | N/A | None | Immediate fail-fast with `INSUFFICIENT_GPU_VRAM` (never silently fall back to slow CPU synthesis). |
| **NVIDIA T4 (SM 7.5)** | `14.5 – 20.9 GiB` | `Qwen3-TTS`: `float16` + `sdpa`<br>`VoxCPM2`: inference caution (no native BF16 tensor cores; verify fp16/bf16 stability) | Voice Design & single-line cloning inference (strict single-model residency; `Code2Wav` batch `<= 4`) | **Forbid `VoxCPM2` LoRA fine-tuning** (`INSUFFICIENT_VRAM_FOR_LORA`, requires `>= 21.0 GiB`). |
| **NVIDIA L4 (SM 8.9)** *(Recommended Default)* | `21.0 – 34.9 GiB` | Native `bfloat16` (`VoxCPM2` VAE stays `float32`; `Qwen3-TTS` uses `sdpa`) | Full Voice Design (`VoxCPM2` + `Qwen3-TTS`), Ultimate & Controllable Cloning, Audio Cleanup, AND **`VoxCPM2` LoRA Fine-Tuning** (`~20 GiB`, `batch_size=2, grad_accum_steps=8`) | **Forbid Full SFT** (`INSUFFICIENT_VRAM_FOR_FULL_SFT`, requires `>= 38.0 GiB`); unload inactive models before switching or starting LoRA training. |
| **NVIDIA A100 / H100 (SM 8.0 / 9.0)** | `>= 35.0 GiB` | Native `bfloat16` (`VoxCPM2` VAE `float32`; `Qwen3-TTS` `sdpa`) | All inference modes, fast `VoxCPM2` LoRA (`batch_size=4..8`), optional Full SFT (`>= 40 GiB`), larger batch decoding | None within supported engine modes. |

- **Local NVMe Disk Floor:** Require `>= 25.0 GiB` free NVMe space on Colab before downloading weights (`openbmb/VoxCPM2` = `4.96 GB`, `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` = `4.52 GB`, `Qwen/Qwen3-TTS-12Hz-1.7B-Base` = `4.54 GB`, plus audio cleanup models + LoRA checkpoint scratch). Fail fast with `INSUFFICIENT_NVME_SPACE` if below floor.

### 2.2 Mandatory Colab Environment & Dependency Coexistence Contract
To guarantee zero version clobbering between `Qwen3-TTS`, `VoxCPM2`, and audio-cleanup packages inside a single Colab runtime (Python `3.10`–`3.12`, Ubuntu `24.04`), environment setup MUST obey these exact external invariants:

1. **System Packages (APT):**
   - Install `ffmpeg`, `libsndfile1`, `sox`, and `libsox-fmt-all` (ensures full WAV/MP3/M4A/FLAC/OGG decoding via `librosa`/`soundfile`/`ffmpeg` and eliminates `qwen-tts`'s eager `pysox` startup warning).
   - Verify `gcc` is present whenever `VoxCPM2` `optimize=True` (Triton/Inductor compilation) is enabled; if absent, fail over deterministically to `optimize=False` with an explicit diagnostic log (never crash lazily on first synthesis, Issue `#419`).
2. **Hard Python & PyTorch Bounds:**
   - Python strictly `>= 3.10, < 3.13` (Colab default `3.11`/`3.12`).
   - PyTorch strictly **`torch>=2.5.0,<2.16`** with CUDA `>= 12.0` (hard guard against PyTorch `2.16+` removing `@torch.jit.script`, which crashes `import voxcpm` in `audio_vae_v2.py`, Issue `#496`).
   - Export **`PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`** prior to importing PyTorch to prevent CUDA fragmentation across repeated generations (`Qwen3-TTS #242`).
3. **Zero-Conflict Installation Order & Exact Pins:**
   - **Step A (`Qwen3-TTS` establishes strict Transformer floor):** Install `qwen-tts==0.1.1`, locking **`transformers==4.57.3`**, **`accelerate==1.12.0`**, and **`huggingface-hub<1.0,>=0.34.0`** (plus `librosa`, `soundfile`, `sox`, `onnxruntime`, `einops`).
   - **Step B (`VoxCPM2` from pinned GitHub `main` WITHOUT dependency clobber):** Install `OpenBMB/VoxCPM` pinned to commit **`300e4260`** (or newer audited `main` commit) with **no transitive dependency resolution (`--no-deps`)**, followed ONLY by its verified minimal runtime dependencies (`einops>=0.8.1`, `pydantic`, `safetensors`, `librosa`, `soundfile`, `tqdm`) — and add LoRA training packages (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) strictly when LoRA training is enabled.
   - **Explicitly Excluded Bloat / Conflicting Packages:** Do NOT allow `VoxCPM`'s `pyproject.toml` to install or upgrade `transformers>=5.x`, `huggingface-hub>=1.x`, `gradio>=6,<7`, `torchcodec` (`libtorchcodec` FFmpeg ABI crashes `#86/#119/#123`), `wetext`/`kaldifst` (Python 3.12 wheel failures `#386`), `funasr`, `modelscope`, or `spaces`.
   - **Zero `flash-attn` Compilation Required:** Both engines run natively on PyTorch SDPA (`VoxCPM2` uses `F.scaled_dot_product_attention(..., enable_gqa=True)`; `Qwen3-TTS` loads with `attn_implementation="sdpa"`, matching the official Hugging Face Space). Never waste 15–30 minutes compiling `flash-attn` on Colab boot.
4. **Fail-Fast Post-Install Verification Gate:**
   - Immediately after installation and before entering the worker loop, verify deterministically:
     - `transformers.__version__ == "4.57.3"` (exact match — abort with `TRANSFORMERS_VERSION_CONFLICT` if drifted)
     - `accelerate.__version__ == "1.12.0"`
     - `torch` version `< 2.16` and `torch.cuda.is_available() == True`
     - Both `voxcpm` and `qwen_tts` import cleanly with zero exceptions, and `VoxCPM.generate` exposes the `seed` parameter (proving GitHub `main` rather than stale PyPI `2.0.3` is installed!).
5. **Deterministic Weight Caching (Fixing `Qwen3-TTS #389`):**
   - Configure weight cache location exclusively via process environment variables **`HF_HOME`** and **`HF_HUB_CACHE`** (pointing to local Colab NVMe cache) rather than passing `cache_dir=...` into `Qwen3TTSModel.from_pretrained(...)` (which ignores `cache_dir` for `speech_tokenizer` and `generation_config.json` due to upstream Issue `#389`).
   - All weights MUST be downloaded exclusively from official ungated Apache-2.0 Hugging Face repos (`openbmb/VoxCPM2`, `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`, `Qwen/Qwen3-TTS-12Hz-1.7B-Base`) with zero ModelScope network pulls. Re-running on a warm VM MUST reuse existing complete NVMe files.
6. **GPU Residency & Model-Switching Hygiene:**
   - On `< 35.0 GiB` GPUs (T4 `16 GB`, L4 `24 GB`), maintain **strictly ONE resident neural TTS model at a time** (or unload `design_model` completely via reference release + garbage collection + CUDA cache flush before loading `VoxCPM2`, `Qwen3-TTS-Base`, audio cleanup models, or starting `VoxCPM2` LoRA training).
   - Never hold `1.7B-VoiceDesign` + `1.7B-Base` + `VoxCPM2` simultaneously in `<= 24 GiB` VRAM.

---

## 3. Authoritative Official `VoxCPM2` (`openbmb/VoxCPM2`) Input, Output & Fine-Tuning Contract

All behaviors below strictly enforce the live primary-source interface of `OpenBMB/VoxCPM` (`main` @ `300e4260`) and `openbmb/VoxCPM2` (`7936080b`).

### 3.1 Initialization & Runtime Invariants
- **Mandatory `load_denoiser=False`:** `VoxCPM.from_pretrained` defaults `load_denoiser=True`, which triggers an unprompted China `ModelScope` download of a 16 kHz ZipEnhancer model (`iic/speech_zipenhancer_ans_multiloss_16k_base`) that stalls/fails on US Colab VMs and alters clean vocal timbre. The runtime MUST ALWAYS initialize with **`load_denoiser=False`** and perform reference cleanup explicitly via our local/Colab audio hygiene stage (§5.1).
- **Precision:** Backbone (`model.safetensors`, `4.580 GB`) loads in `bfloat16`; `AudioVAE V2` (`audiovae.pth`, `0.377 GB`) loads strictly in `float32` (never downcast VAE to fp16/bf16).
- **CUDA Graph / Compilation Safety (`optimize`):** When `optimize=True` on CUDA (`torch.compile(mode="reduce-overhead", fullgraph=True)`), all calls to `model.generate(...)` MUST execute **strictly single-threaded and sequentially** (multithreading crashes `cudagraph_trees`, Issues `#97/#107/#125`). Provide an operator/fail-safe toggle to run `optimize=False` if variable-length batch runs trigger CUDA Graph instability (`#209`) or if `gcc` is unavailable (`#419`).

### 3.2 Exact Three Synthesis Modes & Strict Input Structure
Because `VoxCPM.generate(...)` exposes **NO separate `control` or `instruct` argument**, voice descriptions and acting/mood cues MUST be formatted inline at the exact start of `text` wrapped in ASCII parentheses `(...)` — **strictly governed by mode**:

| Mode | Required Inputs | Forbidden Inputs (Fail-Fast) | Exact `text` Wire Format | Expected `{functionality}` |
|---|---|---|---|---|
| **Mode 1: Voice Design** *(Text → New Character Voice)* | • `text` (non-empty target line)<br>• `control` (non-empty natural-language voice description)<br>• `normalize = False` | • `reference_wav_path` (MUST be `None`)<br>• `prompt_wav_path` / `prompt_text` (MUST be `None`) | `f"({sanitized_control}){target_text}"`<br>*(Zero space after `)` matches official `cli.py`/`app.py`/`README.md`)* | Synthesizes a novel character voice matching the description at `48,000 Hz`. Used for auditioning `1..4` takes and locking the winner as a permanent character ref. |
| **Mode 2: Controllable Voice Cloning** *(Locked Ref + Acting/Mood Steering, NO Transcript)* | • `reference_wav_path` (clean `5–15s` WAV)<br>• `text` (non-empty dialogue)<br>• Optional `control` (delivery/emotion/pace ONLY)<br>• `normalize = False` | • `prompt_wav_path` (MUST be `None`)<br>• `prompt_text` (MUST be `None`) | `f"({sanitized_control}){target_text}"` if `control` given, else `target_text` | Preserves speaker timbre from `reference_wav_path` while steering emotion, pace, or whispering via `(...)`. **Do NOT use for arbitrary gender/identity swaps.** |
| **Mode 3: Ultimate / Hi-Fi Voice Cloning** *(Maximum Speaker Likeness — Default for Locked Cast)* | • `reference_wav_path` = canonical WAV path<br>• `prompt_wav_path` = **exact same** WAV path<br>• `prompt_text` = exact verbatim transcript of that WAV<br>• `text` (non-empty dialogue)<br>• `normalize = False` | • **`control` MUST be empty / absent!**<br>• Mismatched `(prompt_wav_path is None) != (prompt_text is None)` | Plain `target_text` ONLY (zero leading `(...)`!) | Highest speaker similarity and voice consistency across clips (`75.3%` Seed-TTS-eval EN SIM / `85.4%` MiniMax-MLS SIM). |

### 3.3 Mandatory Input Validation, Sanitization & Prompting Rules
1. **Mutual Exclusion Gate (`INVALID_VOXCPM_MODE_CONFLICT`):** Submitting a non-empty `control` string alongside `prompt_wav_path` / `prompt_text` MUST fail fast with HTTP/job error `INVALID_VOXCPM_MODE_CONFLICT` before calling `VoxCPM.generate()`. *(Root cause: upstream `voxcpm2.py` concatenates `prompt_text + target_text`, placing `(control)` mid-sentence so the model speaks the direction verbatim — Issues `#360`, `#465`.)*
2. **Parenthesis Sanitization:** Before wrapping `f"({control}){target_text}"`, strip ALL ASCII and full-width parentheses `(`, `)`, `（`, `）` from inside `control` and collapse runs of whitespace/newlines to single spaces (matching official `app.py:325`).
3. **Voice Design Authoring Formula (Official VoxCPM2 Cookbook):** Structure `control` as **Identity** (gender, age, role) + **Texture** (pitch, vocal quality: gravelly, magnetic, breathy, crisp) + **Delivery** (emotion, pace, volume, scenario). Example:
   - `(A quiet, raspy elderly woman with a low-pitched, grainy texture and subtle breathy tremors. Delivers a slow tone at low volume for historical narration.)Your spoken line here.`
4. **Normalization Safety (`normalize=False` Default):** `normalize` MUST remain `False` whenever `control` tags, inline non-verbal tags, or phoneme overrides are present (upstream `TextNormalizer` processes the entire string including `(...)`, rewriting digits inside `control` and stripping full-width brackets). If numeric text normalization is ever desired, it MUST apply exclusively to `target_text` *before* prepending `f"({control})"`.
5. **Official Inline Non-Verbal Tags & Phoneme Overrides:**
   - Supported inline tags (exact case-sensitive spelling; max 1–2 per short line; never stack back-to-back): `[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]`.
   - Phoneme override syntax (`normalize=False`): English CMUDict `{HH AH0 L OW1}`, Chinese tone-numbered pinyin `{ni3}{hao3}`.
   - Multilingual (30 languages): zero language tags required in `text`; write target-language text directly. For Chinese dialects (e.g., Cantonese, Sichuanese), place the dialect name inside `(...)` and write authentic dialect wording in `text`.
6. **Segment Length & Prompt Caching Invariants:**
   - **Short-Line Chunking:** Target **1–3 sentences per call**; split longer multi-sentence scripts at sentence boundaries and concatenate with clean crossfades/pauses to prevent confirmed long-text distortion/screeching (`#234`, `#372`). Warn or pad isolated `< 1s` single-word utterances (`#357`).
   - **Per-Speaker Prompt Cache:** When synthesizing `>= 2` lines for the same character in one session/clip, build the character's prompt cache once (`build_prompt_cache`) and reuse it (`generate_with_prompt_cache`) to avoid redundant reference re-encoding and reduce VRAM spikes (`#472`).
7. **Deterministic Inference Parameters & Bounds:**
   - `cfg_value`: default `2.0`, valid `[0.1, 10.0]`, recommended `1.5–2.0` (`1.5–1.6` if buzzing/distortion appears on longer lines).
   - `inference_timesteps`: default `10`, valid `[1, 100]`, recommended `10` (standard) or `15–25` (maximum studio fidelity).
   - `min_len`: default `2` (`0.32s`); `max_len`: bounded strictly so `prefix_tokens + max_len < 8192` (prevents `StaticKVCache` overflow).
   - `retry_badcase = True`, `retry_badcase_max_times = 3`, `retry_badcase_ratio_threshold = 6.0` (note: streaming mode disables `retry_badcase` upstream, so studio rendering MUST use non-streaming `generate()` for reliability).
   - `denoise = False` (always `False` since `load_denoiser = False`).
   - `seed`: explicit integer seed (or freshly generated random int logged back via `last_successful_seed`) for 100% reproducible takes.
8. **Audio Input & Output Contract:**
   - **Input:** Any WAV/FLAC/MP3/M4A decodable by `librosa`/`ffmpeg`; internally auto-resampled to **`16,000 Hz` mono**. Reference clips MUST be **5–15 seconds** (hard valid window `5–30s`), single-speaker, noise/reverb-free, with trailing silence explicitly trimmed **`< 0.5s`** (upstream auto-VAD trim is OFF by default since v2.0.1).
   - **Output:** Lossless 1-D `float32` mono PCM WAV at **`48,000 Hz`** (`6.25 Hz` LM rate = `160 ms`/patch).

### 3.4 Official `VoxCPM2` Own-Voice LoRA Fine-Tuning & Hot-Swap Contract
For high-accuracy cloning of the operator's own voice (or recurring star characters):

1. **Dataset Manifest Contract (`train.jsonl` + `val.jsonl`):**
   - One JSON object per line, audio paths resolved relative to the manifest directory:
     - Required fields: `audio` (path to cleaned clip), `text` (**sentence-cased** exact verbatim transcript — NEVER ALL-CAPS).
     - Recommended fields: `duration` (seconds, float), plus `ref_audio` (another clip of the same speaker) and `ref_duration` on **`30%–50%`** of training rows so the fine-tuned adapter retains zero-shot reference conditioning alongside the locked speaker voice.
   - **Data Hygiene & Volume Floor:**
     - **`5–10` minutes** of clean speech (`5–50` clips; reject datasets `< 60s` total with `INSUFFICIENT_LORA_AUDIO`).
     - Each clip strictly **`3.0s – 30.0s`** (`< 1s` unstable; `> 30s` dropped by token cap or spikes VRAM).
     - **Mandatory Trailing Silence Trim `< 0.5s`:** Every training clip MUST have trailing silence trimmed below `0.5s` (primary cause of runaway infinite generation after fine-tuning).
     - Reserve `10%` (minimum `2` clips) as `val.jsonl` for early-stopping evaluation.
2. **Official Training Configuration Invariants (Grounded in `conf/voxcpm_v2/voxcpm_finetune_lora.yaml`):**
   - `pretrained_path`: `"openbmb/VoxCPM2"` (requires GitHub `main` `@300e4260`).
   - **`sample_rate: 16000`** (**NON-NEGOTIABLE ENCODER ASSERTION** — setting `48000` crashes `train_voxcpm_finetune.py` immediately!), `out_sample_rate: 48000`.
   - `batch_size: 2`, `grad_accum_steps: 8` (effective batch size `16`, fits Colab L4 `24 GB` at `~20 GiB` VRAM; scale `batch_size` up on A100), `max_batch_tokens: 8192`.
   - `learning_rate: 0.0001` (`1e-4`), `weight_decay: 0.01`, `max_grad_norm: 1.0`, `lambdas: {loss/diff: 1.0, loss/stop: 1.0}`.
   - `lora`: `enable_lm: true`, `enable_dit: true` (essential for vocal timbre), `enable_proj: false`, `r: 32` (`8–32` single-speaker range), `alpha: 32`, `dropout: 0.0`, `distribute: true`, `hf_model_id: "openbmb/VoxCPM2"`.
   - **Overfitting Guard:** Target **1–3 epochs** (`~100–500` steps for a `5–10` min voice; `save_interval` / `valid_interval` every `50–100` steps). Exceeding optimal validation loss causes the model to ignore input text; persist best validation checkpoint alongside `latest/`.
3. **Artifact Persistence & Zero-Reload Runtime Hot-Swapping:**
   - Persist `lora_weights.safetensors` and `lora_config.json` to `{GCS Single Source of Truth}` at `refs/voices/<voice_id>/lora/`.
   - At inference, load/switch character LoRAs in memory via `load_lora(lora_dir)` — asserting **zero skipped keys (`skipped == []`)** — and toggle `set_lora_enabled(True)` / `set_lora_enabled(False)` without ever reloading the `4.96 GB` base checkpoint.

---

## 4. Authoritative Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Input, Output & Handoff Contract

All behaviors below strictly enforce the live primary-source interface of `QwenLM/Qwen3-TTS` (`main` @ `022e286b`, `qwen-tts==0.1.1`) and Alibaba Cloud Model Studio's official Voice Design specification.

### 4.1 Model Family Roles & Hard Capability Boundaries
| Official HF Model ID | Role in `platodoom-cli` | Allowed Operations | Strictly Forbidden Operations (Fail-Fast) |
|---|---|---|---|
| **`Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`** | Dedicated text-to-voice character creator (`4.52 GB` disk, `~5.5–7.0 GiB` VRAM) | `generate_voice_design(text, language, instruct)` for auditioning `1..4` novel character takes | Calling `generate_voice_clone` / passing `ref_audio` (`ValueError`); using directly to voice multi-line episodes without locking a ref clip first |
| **`Qwen/Qwen3-TTS-12Hz-1.7B-Base`** *(Optional Playback Engine)* | Native Qwen3-TTS cloning & cached prompt playback (`4.54 GB` disk, `~5.5–7.0 GiB` VRAM) | `create_voice_clone_prompt` + `generate_voice_clone` (ICL mode default) | **Passing `instruct` / mood steering** — `1.7B-Base` has zero `instruct` support and silently ignores it upstream (`#25`); our wrapper MUST fail fast with **`QWEN_BASE_INSTRUCT_UNSUPPORTED`**! |
| **`Qwen/Qwen3-TTS-12Hz-0.6B-Base`** *(Optional Lightweight Fallback)* | Low-VRAM fallback (`2.52 GB` disk, `~3.5–4.5 GiB` VRAM) | Same as `1.7B-Base` (caveat: weaker cross-lingual accent isolation `#401`) | Sharing `.pt` prompt files with `1.7B-Base` (`1024`-dim vs `2048`-dim speaker embedding mismatch); passing `instruct` |
| **Upstream `finetuning/sft_12hz.py`** | **DISABLED / PROHIBITED** | None | Strictly prohibited unpatched due to upstream triple-shift loss bug (`#371`, `#179`), missing `text_projection` (`#198`), hardcoded FA2 (`#372`), and `32–40+ GiB` VRAM cost |

- **Loading Contract:** Always load with `attn_implementation="sdpa"`, `dtype=torch.bfloat16` on L4/A100 (`torch.float16` on T4), relying strictly on `HF_HOME` / `HF_HUB_CACHE` env vars (never `cache_dir=...`, Issue `#389`).

### 4.2 Mode 1 — `Qwen3-TTS-12Hz-1.7B-VoiceDesign` Input & Prompting Contract
1. **Exact Input Parameters:**
   - `text`: non-empty string (or list of strings) — the audition line the new character will speak (`6–10s` of natural varied prose recommended so the resulting clip makes a rich master reference!).
   - `language`: string (or list matching `text` length), validated case-insensitively against the exact official 11-value enum:
     `["Auto", "Chinese", "English", "French", "German", "Italian", "Japanese", "Korean", "Portuguese", "Russian", "Spanish"]`.
     - Explicit language (e.g., `"English"`) is recommended over `"Auto"` when known (activates the 6-token `codec_think + language_id` header).
     - Reject dialect names (e.g., `"beijing_dialect"`) or unrecognized codes with `INVALID_QWEN_LANGUAGE`.
   - `instruct`: natural-language voice description string in **English or Chinese**, strictly **`<= 500` characters** (matching Alibaba Cloud official Voice Design cap; scalar broadcasts across batch; reject empty `instruct` in VoiceDesign mode with `MISSING_VOICE_DESIGN_INSTRUCT`).
   - `non_streaming_mode = True` (official default for VoiceDesign).
   - `max_new_tokens = 2048` (explicit safety cap = `163.84s` max; prevents runaway loop risk from checkpoint's `8192` default).
   - Sampling kwargs inherit checkpoint defaults (`do_sample=True`, `temperature=0.9`, `top_k=50`, `top_p=1.0`, `repetition_penalty=1.05`, `subtalker_dosample=True`, `subtalker_temperature=0.9`, `subtalker_top_k=50`, `subtalker_top_p=1.0`) unless explicitly overridden.
2. **Official 5-Principle VoiceDesign Authoring Specification (Alibaba Cloud Docs & Paper §3.3):**
   - **Specific:** Concrete acoustic terms (`deep`, `gravelly`, `crisp`, `slightly fast speech rate`), never vague praise (`nice`, `pleasant`).
   - **Multidimensional:** Combine **Gender** (`male`/`female`/`neutral`) + **Age** (`children 5–12` / `teenagers 13–18` / `youth 19–35` / `middle-aged 36–55` / `elderly 55+`) + **Pitch** (`high`/`mid`/`low`) + **Speech Rate** (`fast`/`medium`/`slow`) + **Emotion** (`cheerful`/`calm`/`serious`/`lively`/`soothing`) + **Timbre** (`magnetic`/`crisp`/`raspy`/`mellow`/`sweet`/`deep`) + **Role/Use Case** (`animation character`, `documentary narration`, etc.).
   - **Objective:** Describe audible physical qualities, never subjective opinions (`"my favorite voice"`).
   - **Original:** Zero celebrity or real-actor imitation names.
   - **Concise + Negative Suppression:** Eliminate filler; append explicit negative phrasing such as **`"without laughing"`** when expressive prompts (`"very happy"`) risk spontaneous laughter (Issue `#16`).
3. **Mandatory Audition-Then-Lock Lifecycle (Non-Determinism Guard):**
   - Because official docs explicitly state the same `instruct` generates different voices across calls, `VoiceDesign` MUST operate strictly as an **Audition & Lock** stage: generate `1..4` numbered audition takes (`24,000 Hz` mono WAV) → operator listens and picks the winning take → system promotes that exact WAV + exact verbatim `ref_text` into `{GCS Single Source of Truth}` (`refs/voices/<voice_id>/`).

### 4.3 Mode 2 — VoiceDesign Handoff & Direct `Qwen3-TTS-12Hz-1.7B-Base` Cloning Contract
Once a VoiceDesign take (or cleaned user recording) is saved as `master_ref.wav` + exact `ref_text`:

1. **Primary Unified Handoff (Recommended Default — Lock into `VoxCPM2`):**
   - Any `24,000 Hz` `VoiceDesign` master WAV + its exact `ref_text` feeds directly into **`VoxCPM2`** (auto-resampled to `16,000 Hz` on ingest, synthesized at **`48,000 Hz`** studio quality) — unlocking **both** Ultimate Cloning AND Controllable Cloning (`(mood)` acting cues!) across all characters in a single engine.
2. **Optional Native `Qwen3-TTS-12Hz-1.7B-Base` Cloning & Cached Prompt Contract:**
   - **Default Mode:** **`x_vector_only_mode = False` (ICL mode)** with mandatory non-empty verbatim `ref_text` (fail fast with `MISSING_REF_TEXT_FOR_ICL` if omitted). `x_vector_only_mode = True` is opt-in only and MUST surface a clear UI/API warning of reduced voice likeness.
   - **Mandatory Input Sanitization (Preventing Confirmed Upstream Crashes):**
     - **1-D Mono `float32` Tuple Guard (PR `#412`):** Whenever passing `(waveform, sr)` to `create_voice_clone_prompt` or `generate_voice_clone`, strictly downmix to 1-D mono `float32` first (`qwen-tts` attempts in-place tuple item assignment on multi-channel arrays and crashes with `TypeError`).
     - **Base64 Prefix Guard (PR `#413`):** Whenever passing base64-encoded audio, strictly prefix with `data:audio/wav;base64,` (raw base64 strings containing `/` are misclassified as filesystem paths).
     - **Typed List Prompt Guard (`modeling_qwen3_tts.py:2170`):** Always pass cached prompts as **`List[VoiceClonePromptItem]`** — **NEVER** a raw Python `dict` in ICL mode (which leaves `ref_ids = None` and crashes with `TypeError: 'NoneType' object is not subscriptable`).
   - **Prompt Persistence Contract:**
     - Serialize `List[VoiceClonePromptItem]` on CPU (`ref_code`, `ref_spk_embedding`, `x_vector_only_mode`, `icl_mode`, `ref_text`) as `.pt` (`weights_only=True` loadable), strictly tagged with its generating model size (`1b7` vs `0b6` — fail fast with `QWEN_PROMPT_MODEL_MISMATCH` if a `1024`-dim `0.6B` prompt is loaded into `1.7B` or vice versa).
     - Always retain canonical `master_ref.wav` + `ref_text` alongside any `.pt` cache so prompts can always be rebuilt cleanly.
   - **Batch Decode & Text Length Hygiene:**
     - Cap `generate_voice_clone` batch size at **`<= 4`** per call on `16 GiB` GPUs (prevents `~9.5 GiB` `Code2Wav` batch decode OOM spike, Issue `#410`).
     - Chunk text into **1–3 sentences** per call (prevents long-text speed-up drift, Issue `#239`), end `ref_audio` cleanly on a sentence boundary with matching terminal punctuation in `ref_text` (minimizes ICL tail-echo, Issue `#341`), and set `max_new_tokens = 2048`.
   - **Output Contract:** 1-D `float32` mono WAV at **`24,000 Hz`** (`12.5 Hz` codec = `80 ms`/frame). Note: current 12Hz tokenizer carries an inherent `~40 ms` faint cepstral echo characteristic (`#386`), reinforcing `VoxCPM2` (`48 kHz`) as the default production playback engine.

---

## 5. Pre-Clone Audio Hygiene, Canonical GCS Voice Schema & Clip Duration Contract

### 5.1 Mandatory Pre-Clone Audio Cleanup Pipeline (Real / Own-Voice Uploads)
Every real-person voice recording uploaded for cloning or LoRA training MUST pass through an automated, 100% open-source audio hygiene pipeline on Colab (preserving the unmodified original file as `raw_upload.*` for auditability while generating the cleaned canonical WAV):

1. **Dereverb & Vocal Isolation:** Run `python-audio-separator` (MIT — **Mel-Band Roformer** vocal isolation + **UVR-DeEcho-DeReverb**) to strip room reflections, music bleed, and background chatter.
2. **Noise Suppression (Timbre-Preserving):** Run `DeepFilterNet` (MIT/Apache-2.0) to eliminate mic/fan hiss without generative timbre coloration (optional A/B `resemble-enhance --denoise_only` strictly opt-in).
3. **Deterministic `FFmpeg` Mastering & Safe Trimming:**
   - High-pass filter at **`80 Hz`** (eliminates desk thumps/AC rumble).
   - Loudness normalization to **`-18.0` to `-16.0 LUFS`** with true-peak ceiling **`<= -1.5 dBFS`** (zero clipping).
   - VAD edge trimming leaving **`150–250 ms`** clean lead-in margin (protects initial consonants AND guards against ComfyUI's `12.5 ms` leading-sample crop bug `#15972`) and strictly **`< 0.50s`** trailing silence (prevents `VoxCPM2` LoRA runaway loops).
   - Export canonical lossless **mono PCM WAV (`48,000 Hz`, 16-bit/24-bit)** for `master_ref.wav` (auto-resampled by `VoxCPM2` to `16 kHz` and by `Qwen3-TTS` to `24 kHz`; LoRA dataset slicer exports `16,000 Hz` mono WAVs matching `voxcpm validate` and `sample_rate: 16000`).
4. **Target Duration & Verbatim Transcript Enforcement:**
   - Single-clip cloning master ref sweet spot: **`6.0s – 10.0s`** (valid window `5.0s – 15.0s`; fail fast if `< 3.0s` or `> 30.0s`).
   - Verbatim `ref_text` MUST be stored and operator-verified word-for-word (exact contractions and terminal punctuation) before enabling Ultimate Cloning, Qwen ICL, or LoRA training.

### 5.2 Canonical `{GCS Single Source of Truth}` Voice Library Schema (`refs/voices/`)
Maintain 100% backward compatibility with existing flat `refs/voices/*.wav` files while introducing structured per-voice folders for rich character voice assets:

```text
gs://<bucket>/refs/voices/<voice_id>/
├── master_ref.wav              # Cleaned lossless mono PCM WAV (6–10s, <0.5s tail silence)
├── voice_meta.json             # Canonical metadata & provenance contract
├── raw_upload.<ext>            # Optional untouched original recording (for real-voice uploads)
├── qwen_prompt_1b7.pt          # Optional cached Qwen3-TTS 1.7B-Base List[VoiceClonePromptItem]
└── lora/                       # Optional VoxCPM2 own-voice LoRA adapter
    ├── lora_weights.safetensors
    └── lora_config.json
```

**Mandatory `voice_meta.json` Fields:**
- `voice_id` (slug), `display_name` (human label), `origin` (`"designed_voxcpm2"` | `"designed_qwen3"` | `"cloned_recording"` | `"lora_trained"`), `language` (canonical language string), `ref_text` (verbatim transcript of `master_ref.wav`), `design_instruct` (original text description if designed, else `""`), `duration_sec` (measured float), `sample_rate` (`48000` or `24000`), `has_lora` (bool), `lora_gcs_prefix` (nullable string), `qwen_prompt_model_size` (`"1b7"` | `"0b6"` | `null`), `default_character_ref` (optional `refs/people/<file>` pointer so adding that character auto-selects their voice while allowing per-clip override), `cleanup_applied` (bool), `created_at` / `updated_at` (ISO-8601 UTC).

### 5.3 Downstream MiniMax-H3 Clip-Duration Compatibility Gate
Whenever this Voice Studio renders a spoken dialogue track intended for a `platodoom films` video clip (`5s = 124f`, `10s = 243f`, `15s = 362f` at `24 fps`):
- Measure the exact synthesized audio duration via `ffprobe` / sample count (`len(wav) / sr`) **before** any video rendering job is enqueued.
- If `audio_duration_sec > target_clip_duration_sec - 0.15s`:
  - Fail fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` reporting exact measured duration vs selected clip length and recommending the next valid clip tier (`10s` / `15s`) or shorter wording — **never** silently truncate the final words of a character's line!

---

## 6. Operational & Performance Budgets

| Budget Dimension | Mandatory Operational Constraint | Empirical Grounding |
|---|---|---|
| **Local Mac Overhead (Apple M1 `8 GiB`)** | **`<= 200 MiB`** resident process memory; **`0`** neural TTS/dereverb weights downloaded or loaded locally. | Live telemetry confirmed `8.0 GiB` total unified RAM and `Python 3.14.7`. |
| **Colab Cold Setup Time (Fresh VM)** | **`<= 4.0 min`** for APT + pinned `qwen-tts` + `--no-deps` `VoxCPM` + `~9.5 GB` model download (`VoxCPM2` + `Qwen3-TTS-VoiceDesign`); **`<= 25s`** warm VM reuse. | Zero `flash-attn` compilation; `4.96 GB` + `4.52 GB` HF NVMe fetch @ Colab bandwidth. |
| **Inference Peak VRAM (`VoxCPM2` / `Qwen3-TTS 1.7B`)** | **`<= 8.5 GiB`** (`VoxCPM2`), **`<= 7.5 GiB`** (`Qwen3-TTS 1.7B` single/batch `<= 4`); **`<= 1` active engine** loaded on `<= 24 GiB` GPUs. | Verified NVML peak `6.29 GiB` (`VoxCPM2 #472`) and `5.5–7.0 GiB` (`Qwen3-TTS`). |
| **Single-Line Synthesis Latency (Colab L4 `24 GB`)** | **`VoxCPM2`:** `<= 6s` wall-clock for a `5–10s` line (`RTF <= 0.6` compiled).<br>**`Qwen3-TTS VoiceDesign`:** `<= 15–25s` per audition take in PyTorch SDPA (`<= 12s` per take when batched `1..3`). | `VoxCPM2` RTF `~0.30` on 4090; `Qwen3-TTS` vanilla PyTorch `RTF ~1–3` (non-streaming). |
| **`VoxCPM2` LoRA Fine-Tuning Budget (Colab L4 `24 GB`)** | **`<= 22.0 GiB`** peak VRAM (`batch_size=2, grad_accum_steps=8`); **`<= 10 min`** wall-clock for `200–500` steps on `5–10` min dataset (`~2–5 min` typical). | Verified on NVIDIA L4 `24 GB` (Issue `#272`: `2,000` steps in `~15 min`). |
| **Output Audio Fidelity** | `VoxCPM2`: **`48,000 Hz`** 1-D `float32` mono PCM WAV (`0` clipping, true peak `<= -1.0 dBFS`).<br>`Qwen3-TTS`: **`24,000 Hz`** 1-D `float32` mono PCM WAV. | Official `AudioVAEV2.out_sample_rate = 48000` and `Tokenizer-12Hz = 24000`. |
| **Dependency Integrity Gate** | **`100%`** deterministic `transformers == 4.57.3`, `accelerate == 1.12.0`, `torch < 2.16`, `VoxCPM` `seed` present, `0` ModelScope downloads. | Verified against `qwen-tts==0.1.1` + `VoxCPM` `#351/#496`. |
| **Failure Recovery & Isolation** | Single failed synthesis/training job MUST flush CUDA memory cleanly and return worker to `ready` within **`<= 5s`** (never bricking the warm Colab session or leaving zombie processes). | Matches FS-040 worker resilience standard. |

---

## 7. Edge Cases & Failure Modes (Fail-Fast Requirements)

| ID | Edge Case / Upstream Trap | Required Deterministic Behavior (`{correctness}`) |
|---|---|---|
| **EC-01** | **PyTorch `2.16+` installed on Colab** (`VoxCPM` Issue `#496`) | Boot verification gate detects `torch >= 2.16` and fails fast with `UNSUPPORTED_TORCH_VERSION` (instructing pin `torch<2.16`) before attempting `import voxcpm`. |
| **EC-02** | **`transformers` drifted to `5.x`** (via unpinned `pip install voxcpm` or transitive upgrade, `Qwen3-TTS #237`) | Boot verification gate detects `transformers != 4.57.3` and fails fast with `TRANSFORMERS_VERSION_CONFLICT` before loading models. |
| **EC-03** | **Stale PyPI `voxcpm==2.0.3` installed instead of GitHub `main`** (`#351`, PR `#329`) | Boot verification inspects `VoxCPM.generate` signature for `seed` support; fails fast with `OUTDATED_VOXCPM_BUILD` rather than crashing mid-job with `TypeError`. |
| **EC-04** | **`VoxCPM2` initialized without `load_denoiser=False`** | Strictly enforced by initialization contract; boot probe asserts `model.denoiser is None` so zero China ModelScope downloads or silent 16 kHz timbre shifts can occur. |
| **EC-05** | **Operator submits `(control)` mood cue together with `prompt_wav_path` + `prompt_text` (Ultimate Cloning)** (`#360`, `#465`) | Reject immediately with `INVALID_VOXCPM_MODE_CONFLICT` (or route explicitly to **Mode 2: Controllable Cloning** without `prompt_wav_path`/`prompt_text` when operator selects Acting/Mood mode — never silently pass both and read `(angry)` aloud!). |
| **EC-06** | **Nested parentheses `()` or `（）` inside `VoxCPM2` `control` description, or `normalize=True` enabled with `(control)`** | Strip inner `()（）` deterministically before wrapping `f"({control}){text}"`; enforce `normalize=False` whenever `control`, inline `[tags]`, or `{phonemes}` are present. |
| **EC-07** | **Operator passes mood/emotion `instruct` while `Qwen3-TTS-1.7B-Base` is selected** (`#25`) | Fail fast with `QWEN_BASE_INSTRUCT_UNSUPPORTED` (suggesting `VoxCPM2` Controllable Cloning or a mood-specific ref clip) — NEVER silently drop `instruct`. |
| **EC-08** | **Stereo `(waveform, sr)` tuple or raw base64 string passed to `Qwen3-TTS-Base`** (PRs `#412`, `#413`) | Normalize all in-memory audio arrays to 1-D mono `float32` and prefix any base64 audio with `data:audio/wav;base64,` before invoking `qwen-tts`. |
| **EC-09** | **Cached `Qwen3-TTS` `.pt` prompt loaded as raw `dict` or across mismatched model sizes (`0.6B` ↔ `1.7B`)** | Always reconstruct typed `List[VoiceClonePromptItem]`, verify embedded `model_size` metadata matches active checkpoint, and fail fast with `QWEN_PROMPT_MODEL_MISMATCH` on mismatch. |
| **EC-10** | **`VoxCPM2` LoRA training requested on T4 (`16 GiB`) or with `sample_rate=48000` or untrimmed trailing silence (`> 0.5s`) or `< 60s` audio** | Reject T4 with `INSUFFICIENT_VRAM_FOR_LORA`; unconditionally lock training YAML `sample_rate: 16000` and `out_sample_rate: 48000`; automatically trim trailing silence `< 0.5s` during dataset prep; fail fast on `< 60s` total clean speech (`INSUFFICIENT_LORA_AUDIO`). |
| **EC-11** | **`VoxCPM2` LoRA checkpoint loaded with mismatched rank/config (`skipped` keys non-empty)** | Assert `skipped == []` immediately after `load_lora()`; if non-empty, abort with `LORA_WEIGHT_MISMATCH` rather than generating silently degraded audio. |
| **EC-12** | **Long multi-paragraph dialogue script (`> 3` sentences) or single `< 1s` isolated word** (`VoxCPM #234/#357/#372`, `Qwen3-TTS #239`) | Automatically split long scripts at sentence boundaries (`1–3` sentences/chunk) and stitch cleanly; surface a warning if an isolated `< 1s` utterance risks end-word truncation. |
| **EC-13** | **`Qwen3-TTS VoiceDesign` invoked with `> 500` char `instruct`, celebrity name, empty `instruct`, or invalid `language`** | Fail fast with `INVALID_VOICE_DESIGN_INSTRUCT` / `INVALID_QWEN_LANGUAGE` before consuming GPU cycles. |
| **EC-14** | **Synthesized dialogue clip exceeds target MiniMax-H3 clip duration (`5s`/`10s`/`15s`)** | Fail fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` showing exact measured duration vs clip window and prompting clip-length upsize (`5s → 10s → 15s`) or tighter wording. |
| **EC-15** | **`VoxCPM2` CUDA Graph hang or missing `gcc` when `optimize=True`** (`#209`, `#419`) | Enforce single-threaded sequential calls; detect missing `gcc` at boot and switch cleanly to `optimize=False` with visible log telemetry; catch runtime CUDA errors, flush memory, and recover worker state. |

---

## 8. Measurable `{correct required outputs}` (Live Verification Contract)

Implementation of this specification is **`{sufficient}`** ONLY when ALL of the following are objectively verified against a **live Google Colab GPU runtime (L4 `24 GB` or A100)** and live `{GCS Single Source of Truth}` (zero synthetic mocks replacing live model execution):

1. **Colab Dual-Engine Coexistence Verified Live:**
   - Fresh Colab L4 (`24 GB`) install completes in `<= 4.0 min` with zero `flash-attn` build and zero ModelScope network downloads.
   - Live probe asserts: `transformers == 4.57.3`, `accelerate == 1.12.0`, `torch < 2.16`, `torch.cuda.is_available() == True`, `VoxCPM.generate` exposes `seed`, `model.denoiser is None`, and both `voxcpm` and `qwen_tts` execute consecutively in the same Python process with peak VRAM `<= 8.5 GiB` during single-engine inference.
2. **Official `VoxCPM2` All-3-Modes Verified Live (`48,000 Hz`):**
   - **Voice Design:** `(Identity + Texture + Delivery)Target text` with `normalize=False` produces a valid `48,000 Hz` mono WAV (`ffprobe` verified, zero spoken control words, reproducible with identical `seed`).
   - **Controllable Cloning:** `reference_wav_path` (no `prompt_text`) + `(whispering, slightly faster)` produces audible delivery shift while retaining speaker timbre (`48,000 Hz`).
   - **Ultimate Cloning:** Same WAV passed to `reference_wav_path` + `prompt_wav_path` + exact `prompt_text` produces high-likeness `48,000 Hz` speech; negative test confirms passing `(control)` alongside `prompt_text` fails fast with `INVALID_VOXCPM_MODE_CONFLICT`.
3. **Official `Qwen3-TTS` VoiceDesign + Handoff Verified Live (`24,000 Hz` → `48,000 Hz`):**
   - `1.7B-VoiceDesign` generates `2` distinct audition takes (`24,000 Hz` mono WAV, `max_new_tokens=2048`, explicit `language="English"`, `instruct <= 500 chars` with `"without laughing"`).
   - Locking the winning take to GCS `refs/voices/<voice_id>/` succeeds with valid `master_ref.wav` + `voice_meta.json`, and synthesizes clean follow-up lines via BOTH **`VoxCPM2`** (`48,000 Hz` Ultimate & Controllable Cloning) AND **`Qwen3-TTS-1.7B-Base`** (`create_voice_clone_prompt` serialized/reloaded as `List[VoiceClonePromptItem]` `.pt`, `24,000 Hz`).
   - Negative tests confirm: passing `instruct` to `1.7B-Base` fails fast (`QWEN_BASE_INSTRUCT_UNSUPPORTED`), stereo `(wav, sr)` inputs are cleanly downmixed with zero `TypeError`, and invalid languages / `> 500` char `instruct` fail fast before GPU submission.
4. **Audio Hygiene & Own-Voice `VoxCPM2` LoRA Verified Live:**
   - Uploading a raw reverberant recording produces a cleaned `master_ref.wav` (`-18` to `-16 LUFS`, true peak `<= -1.5 dBFS`, `150–250 ms` lead margin, `< 0.5s` trailing silence) while preserving `raw_upload.*`.
   - Training a `VoxCPM2` LoRA on a `5–10` min cleaned speech dataset on Colab L4 (`24 GB`) completes within `<= 22.0 GiB` peak VRAM and `<= 10 min`, uploads `lora_weights.safetensors` + `lora_config.json` to GCS, hot-swaps via `load_lora()` with `skipped == []`, and toggles cleanly back to Base (`set_lora_enabled(False)`) without reloading weights.
5. **Clip Duration Gate & Zero Regression:**
   - Generated dialogue exceeding a `5.0s` target clip fails fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` instead of truncating speech.
   - Local Mac resident memory remains `<= 200 MiB`, and all existing `platodoom films` Channels, `Qwen_Image_2_1_Studio.ipynb`, batch queues, and `{Public TikTok-Style Website}` paths pass with zero regressions.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-041 Part 1 of 3 (Voice Studio Domain Engine, `VoiceStudioGCSStore`, Colab Staging, Structured/Flat `refs/voices/` Compatibility & Bundle Sync)

**Run ID:** `20261227T000002-793-jym1`  
**Branch:** `agent/codebase-mapper-20261227T000002-793-jym1`  
**Authoritative Spec:** `functional_specification_041.md` + `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`  
**Authoritative Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)  

---

## 1. Scope Lock, Deferral Boundaries & Project Shape

### 1.1 Part 1 of 3 Discovery Scope Override (Locked)
Per Blackboard `[seq=#1]`, FS-041 is partitioned across 3 sequential pipelines. This map covers **strictly Part 1 of 3** (`functional_specification_041.md` §1, §2 policy/hardware/dependency gate contracts, §3.2–§3.4, §4.1–§4.3, §5.2–§5.3, §6–§8 local/domain/GCS/staging contracts):
1. **New Pure-Stdlib Module `platodoom/voice_studio.py`:** Official `VoxCPM2` (`openbmb/VoxCPM2`) + `Qwen3-TTS` (`1.7B-VoiceDesign`, `1.7B-Base`, `0.6B-Base`) input/mode/sanitization/chunking/LoRA contracts, Colab hardware/dependency policy validators, canonical GCS Voice Library (`refs/voices/<voice_id>/`) schema + `VoiceStudioGCSStore` (`voice_studio/` OCC CAS session/inbox/jobs/uploads control plane), and MiniMax-H3 clip-duration compatibility gate (`5s`/`10s`/`15s`).
2. **GCS Namespace Registration (`platodoom/gcs_storage.py`):** Register `"voice_studio/"` in `CANONICAL_GCS_PREFIXES`, `protected_prefixes`, and `_audit_preserved_counts()` so `FilmsGCSStore` permits `voice_studio/...` operations and `wipe_all_generated_videos()` protects them.
3. **Colab Notebook Staging & Isolated Auto-Run (`platodoom/films_colab.py`):** Add parallel Voice Studio staging, secret-leak guard, Drive launcher shell sync (`open_tab`), receipt parser, and isolated Selenium `films_voice_studio` Auto-Run helpers targeting `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`.
4. **Structured + Legacy Flat `refs/voices/` Compatibility (`platodoom/channels.py`):** Upgrade `ChannelGCSStore.list_reference_files()`, `_item_from_gcs_ref_meta()`, `clean_voice_label()`, `_extract_canonical_ref_coords()`, `_collect_object_path_from_ref()`, and `inspect_voice_audio_payload()` to support BOTH legacy flat `refs/voices/*.wav` AND structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json` (+ sidecars `raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`) with zero regressions and zero `head_object()` calls during listing.
5. **Runtime Bundle Sync (`platodoom/bundle.py`, `bin/platodoom.mjs`, & 6 Manifest-Count Tests):** Register `"platodoom/voice_studio.py"` in `RUNTIME_BUNDLE_MANIFEST` (`180 -> 181` entries).

### 1.2 Strictly Deferred & Out-of-Scope Boundaries
- **DEFERRED to Part 2 (`scan-plan-implement-fs041-part2.mts`):** Do **NOT** create `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, and do **NOT** add `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` to `RUNTIME_BUNDLE_MANIFEST` or `package.json` yet (see §5.5 for the verified fail-fast disk-existence gate).
- **DEFERRED to Part 3 (`scan-plan-implement-fs041-part3.mts`):** Do **NOT** edit `platodoom/films.py` (loopback HTTP `/api/voice-studio/*` endpoints and Studio UI tab).
- **READ-ONLY / SKIPPED Modules:** Do **NOT** edit `platodoom/image_studio.py` (read-only blueprint), `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, or `/Users/diesel/desktop/mycastle`.

### 1.3 Current Project Shape, Entry Points & Cold-Import Telemetry
- **CLI Entry Points:** `bin/platodoom.mjs` (Node.js hermetic runtime bootstrapper syncing `RUNTIME_BUNDLE_MANIFEST` into `<cwd>/.platodoom/runtime/` and invoking `python3 -m platodoom.cli`), `platodoom/bundle.py` (Python mirror of `RUNTIME_BUNDLE_MANIFEST` and SHA-256 digest verification), `platodoom/__init__.py` (lazy `__getattr__` export map).
- **Empirical Cold-Import Latency (Measured on local workspace Python):**
  - `platodoom.gcs_storage`: `185.68 ms` (pure stdlib + `platodoom.config`)
  - `platodoom.image_studio`: `79.31 ms` (pure stdlib + `channels` / `films` / `gcs_storage` — strictly `<= 500 ms` budget)
  - `platodoom.films_colab`: `122.78 ms` (pure stdlib + `channels` / `character_swap` / `films`; lazy-imports `selenium` and `scripts.provision_colab_serving`)
  - `platodoom.channels`: `430.93 ms` (pure stdlib + `config` / `films` / `visual_styles`; lazy-imports `gcs_storage`)
- **Acyclic Import Graph (Must Be Preserved):**
  - `platodoom.gcs_storage` -> `platodoom.config`
  - `platodoom.channels` -> `platodoom.config`, `platodoom.films`, `platodoom.visual_styles` (lazy `platodoom.gcs_storage`)
  - `platodoom.films_colab` -> `platodoom.channels`, `platodoom.character_swap`, `platodoom.films` (must NOT eagerly import `voice_studio`)
  - `platodoom.voice_studio` (new) -> `platodoom.channels`, `platodoom.films`, `platodoom.gcs_storage` (lazy-imports `platodoom.films_colab` inside `VoiceStudioGCSStore.get_session_status()`, `boot_session()`, `request_shutdown()`, mirroring `platodoom/image_studio.py`).
  - Zero eager imports of heavy packages (`PIL`, `numpy`, `torch`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`, `selenium`, `google.*`), guaranteeing local Mac RAM `<= 200 MiB` and cold import `<= 500 ms`.

---

## 2. Current End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 2.1 GCS Backbone (`platodoom/gcs_storage.py`)
All Studio persistence flows through `FilmsGCSStore` against `gs://<bucket>/` (GCP Project `986841091516`):
- **Namespace Enforcement:** `CANONICAL_GCS_PREFIXES` (`platodoom/gcs_storage.py:52-61`) currently allows exactly 8 top-level namespaces:
  `("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/", "platodoomsocial/", "image_studio/")`.
  Every `FilmsGCSStore` method (`head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_file_streaming`, `put_json`, `cas_update_json`, `delete_object`, `copy_or_move_object`) calls `validate_gcs_object_path()` (`L227-L270`) or `_validate_gcs_prefix()` (`L273-L300`), which **immediately rejects any prefix outside `CANONICAL_GCS_PREFIXES`** with `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)`.
- **OCC Linearizability:** `cas_update_json()` (`L2213-L2283`) pairs single-RTT `get_json()` (`x-goog-generation` header, with generation-pinned `get_bytes()` fallback) with `ifGenerationMatch` preconditions (`MAX_CAS_RETRIES = 5`, truncated exponential backoff + jitter, `409 CATALOG_CONCURRENCY_CONFLICT` on exhaustion).
- **Wipe Protection:** `_is_safe_wipe_target()` (`L3836-L3848`) and `_audit_preserved_counts()` (`L3851-L3879`) protect `("refs/", "studio_assets/", "feeds/", "queue/", "submissions/", "image_studio/")` during `wipe_all_generated_videos()`.
- **Root-Cause Requirement:** `"voice_studio/"` MUST be added to `CANONICAL_GCS_PREFIXES`, `protected_prefixes`, and `_audit_preserved_counts()` (mirroring commit `3c06bb28` for `"image_studio/"`).

### 2.2 Proven No-Tunnel Colab Studio Control Plane (`platodoom/image_studio.py` + `platodoom/films_colab.py`)
`ImageStudioGCSStore` establishes the exact no-tunnel Colab GPU worker architecture to mirror under `voice_studio/`:
1. **Boot & Staging (`films_colab.py`):**
   - `build_configured_image_studio_notebook_dict()` reads the tracked `.ipynb` template via `_resolve_notebook_template_path()`, deep-copies in memory (zero disk mutation), stamps `#@param` lines via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, and guarantees Colab metadata (`accelerator`, `colab.name`, `colab.gpuType`, `colab.machine_shape`).
   - `write_local_configured_image_studio_notebook()` atomically writes `0o600` JSON under `<PLATODOOM_HOME>/staged_notebooks/<studio>/<nb>.ipynb` (parent dirs `0o700`).
   - `stage_image_studio_colab_notebook()` uploads the stamped `.ipynb` to `<studio>/launchers/<nb>.ipynb` and — strictly when `sync_to_drive=True` (`open_tab`) — calls `sync_notebook_shell_to_drive()` into Google Drive `PLATODOOM_COLAB_LAUNCHERS/` (`_build_drive_launcher_filename(nb_name, scope_key, sid)`), failing fast with `401 DRIVE_AUTH_REQUIRED` if Drive write scope is absent (never returning `#create=true`).
   - `launch_image_studio_on_colab()` supports `mode="open_tab"` or `mode="autorun"` using a **strictly isolated** Selenium profile (`session_slug="films_image_studio"`), lock/thread/cancel-event globals, and **Receipt-First Unassign Handling** (`parse_image_studio_receipt_from_output()` executes *before* checking `dialogErrors` so `google.colab.runtime.unassign()` transitions cleanly to `state="offline"`, `ok=True`, `error=None`).
2. **Job Submission & Claiming (`image_studio.py`):**
   - Fail-fast pre-validation runs **before** any GCS network RTTs.
   - Reference existence is verified via `gcs.head_object()`.
   - Topological commit order: `put_json("<prefix>/jobs/<job_id>/job.json", if_generation_match=0)` **FIRST**, then `put_json("<prefix>/inbox/<job_id>.json", if_generation_match=0)` **SECOND**.
   - Monotonic sub-second UTC-sortable job IDs guarantee deterministic FIFO ordering even on same-second submissions.
3. **Session Staleness & Cancellation (`image_studio.py`):**
   - `get_session_status()` reads `<prefix>/session/active.json`; if a live state's heartbeat age exceeds `SESSION_STALE_AFTER_SEC = 45.0`, transitions `effective_state = "stale"` and runs `_reconcile_lost_worker_jobs()` (OCC CAS transitioning stuck `running` jobs claimed by `dead_session_id` to `failed` with `code="WORKER_LOST"` and deleting stale inbox pointers).
   - `cancel_job()` uses OCC CAS: `queued` -> immediate `cancelled` + inbox delete; `running` -> sets `cancel_requested=True`; `cancelled` -> idempotent no-op; `completed`/`failed` -> `409 JOB_ALREADY_TERMINAL`.
   - `delete_job()` deletes inbox pointer + all objects strictly under `<prefix>/jobs/<job_id>/` (outputs first, `job.json` last), never touching `refs/` or `uploads/`.
   - `request_shutdown()` writes `<prefix>/session/control.json` (`action="shutdown"`), optionally stopping the local Selenium Auto-Run thread.
   - Server-side promotion copies completed outputs into `refs/...` via `gcs.copy_or_move_object(..., delete_source=False)` (zero local download).

### 2.3 Current `refs/voices/` Dataflow & Verified Compatibility Gaps (`platodoom/channels.py`)
Today, voice references live strictly as flat files under `refs/voices/<filename>.{wav,mp3,m4a,flac,ogg}`:
- **Upload (`films.py:20823-20852`, deferred for edits):** Validates bytes via `platodoom.channels.inspect_voice_audio_payload(raw_audio, filename)` (currently hard-locked to `2.0–15.0s` ± `0.25s`, `<= 25 MiB`) and streams to `refs/voices/{clean_name}` with custom metadata `{category, format, sample_rate, channels, duration_sec}`.
- **Listing (`channels.py:9818-9902` `ChannelGCSStore.list_reference_files()`):** Performs a single `gcs.list_objects(prefix, max_results=1000)` call (MUST issue **zero** `head_object()` calls — asserted by `tests/test_fs028_visual_styles_and_zero_lora.py:945`!). Currently:
  - For `cat == "voices"`, EVERY object under `refs/voices/` (`len(parts) >= 3`) is passed directly into `_item_from_gcs_ref_meta(meta, category="voices")`!
  - **CRITICAL GAP #1 (Sidecar Pollution):** Under FS-041 §5.2's structured layout (`refs/voices/<voice_id>/master_ref.wav`, `voice_meta.json`, `raw_upload.<ext>`, `qwen_prompt_1b7.pt`, `lora/lora_weights.safetensors`, `lora/lora_config.json`), the current `list_reference_files()` would falsely emit `voice_meta.json`, `raw_upload.*`, `qwen_prompt_1b7.pt`, `lora_weights.safetensors`, and `lora_config.json` as separate playable audio voice items in `categories["voices"]`!
  - **CRITICAL GAP #2 (Broken Label Derivation):** `clean_voice_label()` (`channels.py:2574-2590`) reads `voice_label` -> `label` -> `os.path.basename(name)`. For `refs/voices/sir_galahad/master_ref.wav`, `os.path.basename("master_ref.wav")` degrades every structured voice's label to `"master ref"` instead of `display_name` or `"sir galahad"`!
  - **CRITICAL GAP #3 (Missing Metadata Hydration):** `_item_from_gcs_ref_meta()` does not surface structured voice fields (`structured`, `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `meta_object_path`).
  - **CRITICAL GAP #4 (Fallback Path Reconstruction):** `_collect_object_path_from_ref()` (`L10415`) and `_extract_canonical_ref_coords()` (`L1546`) correctly preserve explicit `object_path="refs/voices/<voice_id>/master_ref.wav"`, `gcs_uri`, and URL-encoded `id`, **but** if a caller passes `{voice_id: "sir_galahad", name: "master_ref.wav"}` without `object_path`, the fallback builds `refs/voices/master_ref.wav` instead of `refs/voices/sir_galahad/master_ref.wav`.
- **Episode & Clip Validation (`channels.py:1643-1780, 2592-2748, 10433-10520`):** `normalize_voice_references()` and `validate_episode_assets_on_gcs()` already operate on arbitrary `refs/voices/...` `object_path` values via `head_object(obj_path)` — once `list_reference_files()`, `clean_voice_label()`, and coordinate fallback are structured-aware, structured `master_ref.wav` voices work seamlessly across Ref2VA clips, Custom Clip Builder, and `episode_compiler.py`.

---

## 3. Authoritative External & Domain Contracts for `platodoom/voice_studio.py`

Extracted verbatim from `functional_specification_041.md` and `docs/voxcpm2_and_qwen3_tts_official_contracts_research.md`:

### 3.1 Canonical Model IDs, Dependency Pins & Hardware Policy (§2)
- **Model IDs:**
  - `VOXCPM2_MODEL_ID = "openbmb/VoxCPM2"` (`48,000 Hz` output, `16,000 Hz` encoder input, `6.25 Hz` LM rate = `160 ms`/patch; pinned GitHub commit `300e4260`)
  - `QWEN_VOICE_DESIGN_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"` (`24,000 Hz` output, `12.5 Hz` codec = `80 ms`/frame)
  - `QWEN_BASE_1B7_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"` (`2048`-dim speaker embedding, `model_size="1b7"`)
  - `QWEN_BASE_0B6_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"` (`1024`-dim speaker embedding, `model_size="0b6"`)
- **Mandatory Dependency Pin Constants & Boot Validators (EC-01..EC-04):**
  - `REQUIRED_TRANSFORMERS_VERSION = "4.57.3"` -> mismatch fails fast with **`TRANSFORMERS_VERSION_CONFLICT`**
  - `REQUIRED_ACCELERATE_VERSION = "1.12.0"` -> mismatch fails fast with **`ACCELERATE_VERSION_CONFLICT`**
  - `MIN_TORCH_VERSION = (2, 5, 0)`, `MAX_TORCH_VERSION_EXCLUSIVE = (2, 16, 0)` -> `torch >= 2.16` or `< 2.5` fails fast with **`UNSUPPORTED_TORCH_VERSION`**
  - `MIN_PYTHON_VERSION = (3, 10)`, `MAX_PYTHON_VERSION_EXCLUSIVE = (3, 13)`
  - `VoxCPM.generate` missing `seed` parameter -> fails fast with **`OUTDATED_VOXCPM_BUILD`**
  - `load_denoiser=False` invariant (`model.denoiser is None`) -> enforced unconditionally (zero ModelScope downloads)
  - `HF_HOME` / `HF_HUB_CACHE` env vars (never `cache_dir=...` on `Qwen3TTSModel.from_pretrained`, Issue `#389`); `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`; `attn_implementation="sdpa"`.
- **Colab GPU Tier & Disk Floor Policy (§2.1):**
  - `< 14.5 GiB` VRAM or no CUDA -> fail fast **`INSUFFICIENT_GPU_VRAM`**
  - `14.5 – 20.9 GiB` (T4, SM 7.5): inference-only (`float16` + `sdpa`, `code2wav_max_batch = 4`, single active model); LoRA forbidden (**`INSUFFICIENT_VRAM_FOR_LORA`**, requires `>= 21.0 GiB`); Full SFT forbidden (**`INSUFFICIENT_VRAM_FOR_FULL_SFT`**, requires `>= 38.0 GiB`)
  - `21.0 – 34.9 GiB` (L4, SM 8.9 — Recommended Default): `bfloat16` (`VoxCPM2` VAE `float32`), inference + LoRA (`batch_size=2, grad_accum_steps=8`, peak `<= 22.0 GiB`), single active model; Full SFT forbidden (**`INSUFFICIENT_VRAM_FOR_FULL_SFT`**)
  - `>= 35.0 GiB` (A100/H100): `bfloat16`, all inference + fast LoRA (`batch_size=4..8`) + Full SFT (`>= 38.0 GiB`)
  - NVMe free space `< 25.0 GiB` -> fail fast **`INSUFFICIENT_NVME_SPACE`**.

### 3.2 Official `VoxCPM2` Input, Mode, Sanitization, Chunking & LoRA Contracts (§3.2–§3.4)
- **Exact 3 Synthesis Modes:**
  1. `voice_design`: requires non-empty `text` + non-empty `control`; forbids `reference_wav_path`, `prompt_wav_path`, `prompt_text`; wire format `f"({sanitized_control}){target_text}"` (**zero space** after `)`). Supports `num_takes` in `1..4`.
  2. `controllable_clone`: requires `reference_wav_path` + non-empty `text`, optional `control`; forbids `prompt_wav_path`, `prompt_text`; wire format `f"({sanitized_control}){target_text}"` if `control` else `target_text`.
  3. `ultimate_clone`: requires `reference_wav_path`, `prompt_wav_path` (MUST equal `reference_wav_path`), non-empty `prompt_text`, non-empty `text`; **STRICTLY FORBIDS non-empty `control`** -> fail fast **`INVALID_VOXCPM_MODE_CONFLICT`** (EC-05). Also rejects mismatched `(prompt_wav_path is None) != (prompt_text is None)` or `prompt_wav_path != reference_wav_path`. Wire format: plain `target_text` ONLY.
- **Sanitization & Normalization Guards (EC-06):**
  - Strip all ASCII and full-width parentheses `(`, `)`, `（`, `）` inside `control` and collapse runs of whitespace/newlines to single spaces.
  - Default `normalize = False`; reject `normalize = True` whenever `control`, inline `[tags]`, or `{phonemes}` are present.
  - Reject `denoise = True` unconditionally (`load_denoiser = False`).
- **Official Inline Non-Verbal Tags (11 exact case-sensitive tokens):**
  `[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]` (max 1–2 per short line; warn on stacked back-to-back or unknown bracket tags).
- **Sentence Chunking & Isolated Short-Word Guard (EC-12):**
  - Split scripts with `> 3` sentences into deterministic `1–3` sentence chunks at sentence boundaries.
  - Emit advisory warning when an isolated utterance is a single short word (`< 1s` risk, `#357`).
- **Inference Parameter Bounds:**
  - `cfg_value`: default `2.0`, range `[0.1, 10.0]`
  - `inference_timesteps`: default `10`, range `[1, 100]`
  - `min_len`: default `2` (`>= 1`); `max_len`: strictly enforces `prefix_tokens + max_len < 8192`
  - `retry_badcase = True`, `retry_badcase_max_times = 3`, `retry_badcase_ratio_threshold = 6.0`
  - `seed`: explicit int `[0, 2**31 - 1]` or random int generated at submission.
- **Own-Voice `VoxCPM2` LoRA Fine-Tuning Contract (§3.4, EC-10, EC-11):**
  - Strictly forbid `Qwen3-TTS` SFT (**`QWEN_SFT_PROHIBITED`**).
  - Dataset manifest (`train.jsonl` + `val.jsonl`) validator:
    - Required keys per line: `audio` (non-empty path), `text` (non-empty sentence-cased verbatim transcript — reject ALL-CAPS transcripts!).
    - Recommended keys: `duration` (float), `ref_audio` + `ref_duration` on `30%–50%` of rows (advisory if missing/outside ratio).
    - Per-clip duration strictly `3.0s <= duration <= 30.0s`; total clean speech `< 60.0s` fails fast with **`INSUFFICIENT_LORA_AUDIO`**.
    - Trailing silence strictly `< 0.5s` (rejects `>= 0.5s` when measured).
    - `val.jsonl` reserve `>= 10%` (minimum `2` clips).
  - Official YAML Config Builder/Validator (grounded in `conf/voxcpm_v2/voxcpm_finetune_lora.yaml`):
    - `pretrained_path: "openbmb/VoxCPM2"`, **`sample_rate: 16000`** (reject `48000` or any non-`16000` encoder rate fail-fast!), `out_sample_rate: 48000`.
    - `batch_size: 2` (L4) or `4..8` (A100), `grad_accum_steps: 8`, `max_batch_tokens: 8192`, `learning_rate: 0.0001`, `weight_decay: 0.01`, `max_grad_norm: 1.0`, `lambdas: {"loss/diff": 1.0, "loss/stop": 1.0}`.
    - `lora: {enable_lm: true, enable_dit: true, enable_proj: false, r: 32, alpha: 32, dropout: 0.0, distribute: true, hf_model_id: "openbmb/VoxCPM2"}` (`r` valid in `8..32` single-speaker range).
    - Overfitting guard: `max_steps` bounded (`100..500` target for `5–10` min), `save_interval` / `valid_interval` in `50..100`.
  - Hot-swap loader verification helper: assert `skipped == []`; non-empty `skipped` fails fast with **`LORA_WEIGHT_MISMATCH`** (EC-11).

### 3.3 Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Input & Handoff Contracts (§4.1–§4.3)
- **Official 11-Value Language Enum (case-insensitive -> canonical casing):**
  `("Auto", "Chinese", "English", "French", "German", "Italian", "Japanese", "Korean", "Portuguese", "Russian", "Spanish")`. Reject dialects or unknown codes with **`INVALID_QWEN_LANGUAGE`** (EC-13).
- **Mode 1 — `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`:**
  - Reject `ref_audio` / cloning inputs on `VoiceDesign` model.
  - Require non-empty `instruct` (empty -> **`MISSING_VOICE_DESIGN_INSTRUCT`**), strictly `<= 500` chars (`> 500` -> **`INVALID_VOICE_DESIGN_INSTRUCT`**), reject celebrity/real-actor imitation requests (**`INVALID_VOICE_DESIGN_INSTRUCT`**, EC-13).
  - Lock `non_streaming_mode = True`, `max_new_tokens <= 2048` (default `2048`), `num_takes` in `1..4`.
  - Prompting lint advisories: flag vague subjective words (`"nice"`, `"pleasant"`), suggest `"without laughing"` when cheerful/happy descriptors appear (Issue `#16`).
- **Mode 2 — `Qwen/Qwen3-TTS-12Hz-1.7B-Base` / `0.6B-Base`:**
  - **Hard Capability Gate (EC-07):** Non-empty `instruct` on any `Base` model MUST fail fast with **`QWEN_BASE_INSTRUCT_UNSUPPORTED`** (never silently ignore!).
  - Default `x_vector_only_mode = False` (ICL mode); require non-empty `ref_text` when `x_vector_only_mode == False` (empty -> **`MISSING_REF_TEXT_FOR_ICL`**). Emit explicit reduced-likeness advisory when `x_vector_only_mode == True`.
  - Base64 input normalizer (PR `#413`, EC-08): prefix raw base64 audio with `data:audio/wav;base64,`.
  - Prompt `.pt` compatibility validator (EC-09): verify `prompt_model_size` (`"1b7"` vs `"0b6"`) matches target model (`2048`-dim vs `1024`-dim); mismatch -> **`QWEN_PROMPT_MODEL_MISMATCH`**.
  - Batch decode cap on `<= 20.9 GiB` (T4) GPUs: `<= 4` items per call (Issue `#410`); sentence chunking `1–3` sentences (Issue `#239`); `max_new_tokens = 2048`.

### 3.4 Canonical `{GCS Single Source of Truth}` Voice Library Schema (`refs/voices/<voice_id>/`) (§5.2)
```text
gs://<bucket>/refs/voices/<voice_id>/
├── master_ref.wav              # Cleaned lossless mono PCM WAV (6–10s sweet spot, <0.5s tail silence)
├── voice_meta.json             # Authoritative metadata & provenance contract
├── raw_upload.<ext>            # Optional untouched original recording (for real-voice uploads)
├── qwen_prompt_1b7.pt          # Optional cached Qwen3-TTS 1.7B-Base List[VoiceClonePromptItem]
└── lora/                       # Optional VoxCPM2 own-voice LoRA adapter
    ├── lora_weights.safetensors
    └── lora_config.json
```
- **Mandatory `voice_meta.json` Fields:**
  `voice_id` (slug `^[a-z0-9][a-z0-9_-]{1,63}$`), `display_name` (non-empty string), `origin` (`"designed_voxcpm2"` | `"designed_qwen3"` | `"cloned_recording"` | `"lora_trained"`), `language`, `ref_text` (verbatim transcript of `master_ref.wav`), `design_instruct` (string, `""` if non-designed), `duration_sec` (float > 0), `sample_rate` (`48000` or `24000`), `has_lora` (bool), `lora_gcs_prefix` (`"refs/voices/<voice_id>/lora/"` or `None`), `qwen_prompt_model_size` (`"1b7"` | `"0b6"` | `None`), `default_character_ref` (`"refs/people/<file>"` or `None`), `cleanup_applied` (bool), `created_at` (ISO-8601 UTC), `updated_at` (ISO-8601 UTC).
- **Pre-Clone Upload Window Policy (§5.1 #4):** Single-clip cloning master ref sweet spot `6.0s–10.0s`, valid window `5.0s–15.0s`, hard fail-fast if `< 3.0s` or `> 30.0s`.

### 3.5 Downstream MiniMax-H3 Clip-Duration Compatibility Gate (§5.3, EC-14)
- **Canonical Clip Tiers:** `5.0s` (`124f`), `10.0s` (`243f`), `15.0s` (`362f`) at `24 fps` (matching `platodoom/channels.py:CANONICAL_CLIP_NUM_FRAMES`).
- **Safety Margin:** `0.15s` (`max_allowed_audio_sec = target_clip_duration_sec - 0.15`).
- **Exact Measurement:** Compute full-precision duration via `sample_count / sample_rate`, pure-stdlib WAV RIFF `data_chunk_size / byte_rate` (do NOT round to 2 decimals prior to gate comparison), or `ffprobe`.
- **Fail-Fast Rule:** If `audio_duration_sec > target_clip_duration_sec - 0.15`, raise `FilmsValidationError("DIALOGUE_EXCEEDS_CLIP_DURATION", status_code=400)` with exact measured duration, target window, and next recommended clip tier (`5s -> 10s -> 15s`) or shorter-wording guidance — **never** silently truncate.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Return Contracts)

| File & Lines | Symbol / Signature | Purpose & Reuse Contract |
|---|---|---|
| `platodoom/films.py:204-235` | `FilmsError(code, message, *, status_code=400, details=None)` & `FilmsValidationError` | Standard structured error hierarchy with `.to_payload()`. Reuse directly in `voice_studio.py` and `films_colab.py`. |
| `platodoom/films.py:675-715` | `sanitize_reference_filename(raw_name, expected_ext=None) -> str` | Strips path traversal/control chars and caps filename length (`<= 180`). |
| `platodoom/films.py:42-60` | `DEFAULT_CONFLICT_POLICY`, `VALID_CONFLICT_POLICIES`, `MAX_UPLOAD_FILE_BYTES` | Reuse conflict-policy validation constants verbatim. |
| `platodoom/gcs_storage.py:874-2355` | `FilmsGCSStore` (`configured`, `require_bucket()`, `head_object(path)`, `list_objects(prefix, delimiter=None, max_results=1000)`, `get_bytes(path, max_bytes=None)`, `get_json(path, default=...)`, `put_bytes(path, data, content_type="", if_generation_match=None, custom_metadata=None, cache_control=None, conflict_policy="replace")`, `put_json(path, payload, ...)`, `cas_update_json(path, mutator_fn, ...)`, `delete_object(path, ignore_missing=True)`, `copy_or_move_object(src, dst, delete_source=False, conflict_policy="unique_suffix")`), `GCSStorageError` | Backing GCS client injected into `VoiceStudioGCSStore(gcs=...)`. Reuse 100% — zero duplicate HTTP/auth/CAS code. |
| `platodoom/channels.py:75-108` | `MAX_VOICE_UPLOAD_BYTES` (`25 MiB`), `MIN_VOICE_DURATION_SEC` (`2.0`), `MAX_VOICE_DURATION_SEC` (`15.0`), `VOICE_DURATION_TOLERANCE_SEC` (`0.25`), `CANONICAL_CLIP_NUM_FRAMES` (`(124, 243, 362)`), `CLIP_FPS` (`24`), `clip_duration_for_frames(num_frames)` | Authoritative voice & clip-tier constants. Reuse directly in `voice_studio.py`. |
| `platodoom/channels.py:5734-6194` | `sanitize_audio_filename(filename, expected_ext=None)`, `_parse_wav_payload(data)`, `_probe_audio_with_ffprobe(data, ext)`, `inspect_audio_payload(data, filename, max_bytes=..., allow_extended_formats=True)`, `inspect_voice_audio_payload(data, filename, max_bytes=...)` | Pure-stdlib WAV/MP3/FLAC/OGG/M4A magic-byte & duration inspector (`ffprobe` fallback). Reuse in `voice_studio.py` for raw uploads & WAV verification — zero duplicate audio header parsers. |
| `platodoom/image_studio.py:1-1931` *(Read-Only Blueprint)* | `ImageStudioGCSStore`, `validate_media_proxy_path`, `generate_job_id`, `validate_job_id`, `_reconcile_lost_worker_jobs`, `get_session_status`, `boot_session`, `request_shutdown`, `create_job`, `get_job`, `list_jobs`, `cancel_job`, `delete_job`, `promote_output_to_reference_library`, `read_media_bytes` | Proven pure-stdlib GCS worker control plane pattern to mirror cleanly in `VoiceStudioGCSStore` under `voice_studio/`. |
| `platodoom/films_colab.py:359-998` | `inspect_colab_drive_auth_status`, `_build_drive_launcher_filename`, `sync_notebook_shell_to_drive`, `_resolve_notebook_template_path`, `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `_preflight_autorun_environment`, `_import_provision_colab_helpers`, `COLAB_CELL_COUNT_JS`, `COLAB_AUTO_CONFIRM_DIALOGS_JS` | Shared Colab staging/Drive-sync/Selenium primitives. Reuse directly inside new Voice Studio staging & Auto-Run functions in `films_colab.py`. |
| `platodoom/films_colab.py:4105-5314` *(Blueprint)* | `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, `parse_image_studio_receipt_from_output`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `_run_selenium_colab_image_studio_worker`, `launch_image_studio_on_colab` | Exact isolated staging + Selenium Auto-Run + receipt-first unassign blueprint to parallel for `films_voice_studio`. |

---

## 5. Required Code Edits, Additions & Upstream/Downstream Callers (Part 1 Map)

### 5.1 NEW: `platodoom/voice_studio.py`
Pure-stdlib domain engine + `VoiceStudioGCSStore`:
- **GCS Constants:** `VOICE_STUDIO_SCHEMA_VERSION = "1.0"`, `VOICE_STUDIO_PREFIX = "voice_studio/"`, `VOICE_SESSION_ACTIVE_PATH = "voice_studio/session/active.json"`, `VOICE_SESSION_CONTROL_PATH = "voice_studio/session/control.json"`, `VOICE_INBOX_PREFIX = "voice_studio/inbox/"`, `VOICE_JOBS_PREFIX = "voice_studio/jobs/"`, `VOICE_UPLOADS_PREFIX = "voice_studio/uploads/"`, `VOICE_LAUNCHERS_PREFIX = "voice_studio/launchers/"`, `VOICE_LIBRARY_PREFIX = "refs/voices/"`, `ALLOWED_VOICE_MEDIA_PROXY_PREFIXES = ("voice_studio/", "refs/voices/")`, `SESSION_STALE_AFTER_SEC = 45.0`.
- **Domain Validators & Builders (side-effect-free):**
  - Hardware & dependency policy gates: `classify_colab_gpu_tier(vram_gib, *, cuda_available=True, nvme_free_gib=None)`, `validate_colab_environment_versions(torch_version, transformers_version, accelerate_version, *, voxcpm_has_seed=True, voxcpm_denoiser_loaded=False)`.
  - VoxCPM2 contracts: `sanitize_voxcpm_control(control)`, `format_voxcpm_wire_text(mode, target_text, control=None)`, `lint_voxcpm_inline_tags(text)`, `chunk_dialogue_sentences(text, max_sentences=3)`, `validate_voxcpm2_request(payload)`, `validate_voxcpm2_lora_dataset(train_rows, val_rows=None)`, `build_voxcpm2_lora_config(payload)`, `assert_voxcpm2_lora_loaded_clean(loaded_keys, skipped_keys)`.
  - Qwen3-TTS contracts: `normalize_qwen_language(language)`, `validate_qwen3_voice_design_request(payload)`, `validate_qwen3_base_clone_request(payload)`, `ensure_base64_audio_data_uri(raw)`, `validate_qwen_prompt_model_compatibility(prompt_model_size, target_model_id)`.
  - Unified job validator: `validate_voice_studio_job_request(payload)` covering all job kinds (`voxcpm2_voice_design`, `voxcpm2_controllable_clone`, `voxcpm2_ultimate_clone`, `qwen3_voice_design`, `qwen3_voice_clone`, `audio_cleanup`, `voxcpm2_lora_train`) and rejecting `qwen3_sft` (`QWEN_SFT_PROHIBITED`).
  - Canonical Voice Library schema: `validate_voice_id(voice_id)`, `validate_voice_meta(meta)`, `validate_voice_media_proxy_path(object_path)`, `generate_voice_job_id(epoch_sec=None)` (`voc_<YYYYMMDD_HHMMSS>_<subsec3><rand3>`), `generate_voice_upload_id()`.
  - Downstream MiniMax-H3 Clip-Duration Gate: `measure_wav_duration_exact(data, *, sample_count=None, sample_rate=None)`, `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (`5.0s`/`10.0s`/`15.0s`, `0.15s` margin -> `DIALOGUE_EXCEEDS_CLIP_DURATION`).
- **`VoiceStudioGCSStore` Orchestrator:**
  - `get_session_status(reconcile_stale_jobs=True)`, `boot_session(...)`, `request_shutdown(session_id=None, stop_autorun=False)`.
  - `upload_raw_voice_audio(data, filename, *, purpose="clone_ref")`.
  - `create_job(payload)`, `get_job(job_id)`, `list_jobs(limit=50)`, `cancel_job(job_id)`, `delete_job(job_id)`.
  - Canonical Voice Library operations: `lock_voice_from_job(...)`, `save_structured_voice(...)`, `list_voices()`, `get_voice(voice_id_or_path)`, `update_voice_meta(voice_id, updates)`, `delete_voice(voice_id_or_path)`, `read_media_bytes(object_path)`.
- **Downstream Consumers:** Part 2 Colab Worker Notebook (imports/aligns with exact `job.json`, `active.json`, `control.json`, `voice_meta.json`, LoRA YAML/JSONL, and error-code contracts); Part 3 `platodoom/films.py` (`/api/voice-studio/*` handlers & Voice Studio UI).

### 5.2 EDIT: `platodoom/gcs_storage.py`
Exact 3-location additive change mirroring `"image_studio/"` (commit `3c06bb28`):
1. `CANONICAL_GCS_PREFIXES` (`L52-L61`): append `"voice_studio/"`.
2. `_is_safe_wipe_target()` (`L3845`): add `"voice_studio/"` to `protected_prefixes`.
3. `_audit_preserved_counts()` (`L3856`): add `counts["voice_studio/"] = len((gcs.list_objects("voice_studio/", max_results=100000).get("items") or []))`.
- **Callers Checked:** `validate_gcs_object_path`, `_validate_gcs_prefix`, `wipe_all_generated_videos`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs037_part1_image_studio_engine.py` (none assert exact prefix tuple length; all use `assertIn`).

### 5.3 EDIT: `platodoom/films_colab.py`
Add strictly isolated Voice Studio section (zero shared state with MiniMax `_AUTORUN_STATE`, `_BATCH_AUTORUN_STATE`, or `_IMAGE_STUDIO_AUTORUN_STATE`):
- **Constants:**
  - `VOICE_STUDIO_NOTEBOOK_NAME = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BACKING_NOTEBOOK = "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_BROWSER_PROFILE_SLUG = "films_voice_studio"`
  - `VOICE_STUDIO_GCS_LAUNCHER_PATH = "voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`
  - `VOICE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`
  - `DEFAULT_VOICE_STUDIO_IDLE_TIMEOUT_MIN = 30` (`5..180`), `DEFAULT_VOICE_STUDIO_SOFT_LIMIT_SEC = 28800` (`60..86400`), `DEFAULT_VOICE_STUDIO_VOXCPM_OPTIMIZE = True`, `DEFAULT_VOICE_STUDIO_ENABLE_LORA_DEPS = False`.
- **Isolated State:** `_VOICE_STUDIO_AUTORUN_LOCK`, `_VOICE_STUDIO_CANCEL_EVENT`, `_VOICE_STUDIO_WORKER_THREAD`, `_VOICE_STUDIO_AUTORUN_STATE`.
- **Functions:**
  - `generate_voice_studio_session_id()` (`voc_sess_<YYYYMMDD_HHMMSS>_<hex6>`)
  - `validate_voice_studio_session_params(idle_timeout_min=..., session_soft_limit_sec=..., voxcpm_optimize=..., enable_lora_deps=...)`
  - `build_configured_voice_studio_notebook_dict(*, gcs_bucket, gcs_project_id=..., session_id, idle_timeout_min=..., session_soft_limit_sec=..., voxcpm_optimize=..., enable_lora_deps=..., repo_dir=None, env=None)` — stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `VOXCPM_OPTIMIZE`, `ENABLE_LORA_DEPS` via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, defaults `colab.gpuType = "L4"` (recommended default per FS-041 §2.1, preserving template value if set) and `colab.name = VOICE_STUDIO_NOTEBOOK_NAME`.
  - `resolve_staged_voice_studio_notebook_path(filename=VOICE_STUDIO_NOTEBOOK_NAME, *, env=None)` -> `<PLATODOOM_HOME>/staged_notebooks/voice_studio/<filename>`.
  - `write_local_configured_voice_studio_notebook(notebook_obj, *, filename=..., env=None)` (`0o600` atomic write).
  - `stage_voice_studio_colab_notebook(gcs, *, session_id=None, ..., sync_to_drive=False, drive_sync_fn=None, config=None, repo_dir=None, env=None)` — writes local `0o600`, uploads to `VOICE_STUDIO_GCS_LAUNCHER_PATH`, returns `download_url = f"/api/voice-studio/notebook/{quote(nb_name)}"`, and when `sync_to_drive=True` syncs shell to Drive via `_build_drive_launcher_filename(nb_name, "voice_studio", sid)` (fail-fast `401 DRIVE_AUTH_REQUIRED`, never `#create=true`).
  - `parse_voice_studio_receipt_from_output(combined_output)`, `get_voice_studio_colab_autorun_status()`, `_update_voice_studio_autorun_state()`, `stop_voice_studio_colab_autorun(wait_sec=0.0)`, `_run_selenium_colab_voice_studio_worker(...)` (receipt-first unassign), `launch_voice_studio_on_colab(...)`.
- **Upstream Callers:** `VoiceStudioGCSStore.get_session_status()`, `boot_session()`, `request_shutdown()` (Part 1), and `films.py` server shutdown/API routes (Part 3).

### 5.4 EDIT: `platodoom/channels.py`
Backward-compatible handling of legacy flat `refs/voices/*.<ext>` AND structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json`:
1. **`inspect_voice_audio_payload()` (`L6155-L6194`):** Preserve exact default MiniMax-H3 `2.0–15.0s` (±`0.25s`) behavior for all existing callers (`films.py:3215`, `films.py:20831`), adding optional keyword-only bounds (`min_duration_sec=MIN_VOICE_DURATION_SEC`, `max_duration_sec=MAX_VOICE_DURATION_SEC`, `tolerance_sec=VOICE_DURATION_TOLERANCE_SEC`) so `voice_studio.py` can reuse it cleanly for `3.0–30.0s` Voice Studio ref uploads without code duplication.
2. **`clean_voice_label()` (`L2574-L2590`):** Check `voice_label` -> `display_name` -> `label` -> if `object_path` matches `refs/voices/<voice_id>/master_ref.wav` (or `fname.lower() == "master_ref.wav"` with `voice_id`), humanize `<voice_id>` instead of returning `"master ref"` -> fallback to existing basename stem logic.
3. **`_extract_canonical_ref_coords()` (`L1546-L1606`) & `ChannelGCSStore._collect_object_path_from_ref()` (`L10415-L10430`):** Preserve explicit `refs/voices/<voice_id>/master_ref.wav` paths verbatim, and when `object_path` is omitted on a structured voice ref dict carrying `voice_id` and `name == "master_ref.wav"` (or `structured=True`), reconstruct `refs/voices/<voice_id>/master_ref.wav` instead of `refs/voices/master_ref.wav`.
4. **`ChannelGCSStore.list_reference_files()` (`L9818-L9902`) & `_item_from_gcs_ref_meta()` (`L9703-L9816`):**
   - For `cat == "voices"`:
     - **Flat files (`len(parts) == 3`, `refs/voices/<file>`):** Keep only supported audio extensions (`_EXTENDED_VOICE_AUDIO_EXTS`); emit standard item with `structured=False` (100% backward-compatible with all existing tests & `films.py` UI).
     - **Structured folders (`len(parts) >= 4`, `refs/voices/<voice_id>/...`):** Group all listed items by `voice_id = parts[2]`. Anchor each voice strictly on `refs/voices/<voice_id>/master_ref.wav` — **suppress** `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, and `lora/*` from appearing as separate standalone entries in `categories["voices"]`!
     - Derive sidecar presence directly from the single `list_objects` result (zero extra RTTs for flat-only buckets and **strictly ZERO `head_object()` calls ever**, preserving `tests/test_fs028_visual_styles_and_zero_lora.py:945`).
     - When `refs/voices/<voice_id>/voice_meta.json` exists in the listing, hydrate authoritative metadata (`display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `created_at`, `updated_at`) via `gcs.get_json(..., default=None)` (using bounded `ThreadPoolExecutor` when multiple structured voices exist), falling back cleanly to `master_ref.wav`'s covering `custom_metadata` if `voice_meta.json` is absent.
     - Set `structured=True`, `voice_id`, `display_name`, `voice_label=display_name or humanized(voice_id)`, `object_path=f"refs/voices/{voice_id}/master_ref.wav"`, `meta_object_path=f"refs/voices/{voice_id}/voice_meta.json"` (when present), `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `origin`, `language`, `ref_text`, `cleanup_applied`.
- **Upstream Callers Verified:** `ChannelGCSStore.list_channel_assets()` (`L11106`), `films.py` `GET /api/files` & `GET /api/channels/<cid>` (read-only consumers of `categories["voices"]`), `episode_compiler.py` (`L857-L1021`), `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`.

### 5.5 EDIT: `platodoom/bundle.py`, `bin/platodoom.mjs` & Manifest-Count Tests (Critical Part 1 Guard)
- **Verified Fail-Fast Constraint:**
  - `platodoom/bundle.py:compute_bundle_digest()` (`L264-L279`) raises `FileNotFoundError` if ANY entry in `RUNTIME_BUNDLE_MANIFEST` does not exist on disk.
  - `bin/platodoom.mjs:computeSourceDigest()` (`L229-L244`) returns `null` if ANY entry is missing on disk.
  - `tests/test_fs037_part1_image_studio_engine.py:1572` explicitly asserts `(REPO_ROOT / rel).is_file()` for every entry in `RUNTIME_BUNDLE_MANIFEST`.
- **Part 1 Exact Bundle Change (`180 -> 181`):**
  - Add **ONLY** `"platodoom/voice_studio.py"` in exact alphabetical order (between `"platodoom/visual_styles.py"` and `"platodoom/watermark.py"`) in BOTH `platodoom/bundle.py` (`L174`) and `bin/platodoom.mjs` (`L162`).
  - Defer `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"` registration in `platodoom/bundle.py`, `bin/platodoom.mjs`, and `package.json` (`files` array) strictly to **Part 2** when that `.ipynb` file is created on disk (bumping `181 -> 182`).
- **6 Existing Tests with Hardcoded Manifest Length (`180 -> 181`):**
  1. `tests/test_fs015_local_control_plane.py:130` (`self.assertEqual(len(py_manifest), 180)`)
  2. `tests/test_fs026_part1_afk_foundation.py:1432` (`self.assertEqual(len(py_manifest), 180)`)
  3. `tests/test_fs026_part2_afk_factory_e2e.py:704` (`self.assertEqual(len(py_manifest), 180)`)
  4. `tests/test_fs032_part1_manual_colab_launch.py:440` (`self.assertEqual(len(plato_bundle.RUNTIME_BUNDLE_MANIFEST), 180)`)
  5. `tests/test_fs032_part2_engine_native_sizing.py:310` (`self.assertEqual(len(py_manifest), 180)`)
  6. `tests/test_fs037_part1_image_studio_engine.py:1562` (`self.assertEqual(len(py_manifest), 180)`)

### 5.6 Verification Test Target for Part 1 Implementation
- Add `tests/test_fs041_part1_voice_studio_engine.py` verifying via real loopback HTTP fake GCS server (mirroring `tests/test_fs037_part1_image_studio_engine.py` and `tests/test_fs040_part1_comfyui_worker_and_store.py`):
  - Pure-stdlib cold import latency `<= 500 ms` and zero heavy eager imports.
  - All VoxCPM2 (3 modes, `(control)` mutual exclusion, parenthesis stripping, `normalize=False`, inline tags, chunking, LoRA JSONL/YAML `sample_rate=16000` / `< 60s` / `< 0.5s` silence / `skipped == []`), Qwen3-TTS (`VoiceDesign` 11-lang enum / `<= 500` char / celebrity guard, `Base` `QWEN_BASE_INSTRUCT_UNSUPPORTED` / ICL `ref_text` / `.pt` model-size mismatch / base64 prefix / `QWEN_SFT_PROHIBITED`), and Colab hardware/dependency policy gates.
  - `VoiceStudioGCSStore` full OCC CAS lifecycle (topological `job.json` -> `inbox/`, upload, list, cancel, delete, 45s `WORKER_LOST` reconciliation, `lock_voice_from_job`, `list_voices`/`get_voice`/`update_voice_meta`/`delete_voice`, media proxy `400`/`403` guards, `wipe_all_generated_videos` preserving `voice_studio/` and `refs/voices/`).
  - MiniMax-H3 clip-duration gate (`5s`/`10s`/`15s`, `0.15s` margin -> `DIALOGUE_EXCEEDS_CLIP_DURATION` with tier recommendation).
  - `films_colab.py` Voice Studio staging with a temp-dir mock `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`@param` stamping, secret leak guard, `0o600` write, GCS launcher upload, Drive sync `open_tab`, fail-fast `DRIVE_AUTH_REQUIRED`, isolated `films_voice_studio` Selenium Auto-Run with receipt-first unassign and zero collision with MiniMax or Image Studio).
  - `channels.py` backward-compatible flat + structured `refs/voices/` listing (zero sidecar leakage, zero `head_object()` calls, clean `voice_label`, episode reference validation).
  - `181`-entry lockstep parity between `platodoom/bundle.py` and `bin/platodoom.mjs` with every manifest entry existing on disk.

