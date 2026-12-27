# Refined Specification (Auto-Bridged Stage 1 for FS-041 Part 2 Run `20261227T003530-695-qeue`)

## Active FS-041 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T003530-695-qeue/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261227T003530-695-qeue/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, bundle registration for the notebook, and Part 2 pytest + ffmpeg verification suites).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261227T003530-695-qeue` for human review and merge before running `scan-plan-implement-fs041-part3.mts`.

## FS-041 PART 2 OF 3 Governance, Colab Dual-Engine Worker Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`). Zero hardcoded secrets/tokens in the notebook; fail fast on every hardware, dependency, or upstream contract violation; never silently degrade or fall back to CPU.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Part 3 `films.py` API/UI Deferred):**
  - **IN SCOPE:**
    1. **New Tracked 5-Cell Colab GPU Notebook `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (§2, §3, §4, §5.1, §6, EC-01..EC-15):**
       - **Notebook Metadata:** `accelerator: 'GPU'`, `colab.gpuType: 'L4'` (compatible with L4 24GB, A100 40/80GB, and T4 16GB inference-only), clean JSON structure, zero cell outputs committed.
       - **Cell 1 — GCS Backbone, Session Fencing, Heartbeat & Fail-Fast Hardware Gate (§2.1):**
         - Exact 6 `@param` lines matching Part 1 `films_colab.py` stamping: `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`. Zero hardcoded secrets.
         - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` BEFORE PyTorch CUDA allocations.
         - Probe live CUDA GPU & NVMe free space: `< 14.5 GiB` or no CUDA -> fail fast `INSUFFICIENT_GPU_VRAM`; NVMe free `< 25.0 GiB` -> fail fast `INSUFFICIENT_NVME_SPACE`; classify tier (`t4_fp16_infer_only` for `14.5–20.9 GiB` forbidding LoRA with `INSUFFICIENT_VRAM_FOR_LORA`, `l4_bf16_lora` for `21.0–34.9 GiB`, `a100_bf16_full` for `>= 35.0 GiB`).
         - Reuse proven `HeadlessGCSColabClient`, OCC CAS fencing on `voice_studio/session/active.json`, `5.0s` `SessionHeartbeatThread`, and `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` structured receipt.
       - **Cell 2 — Zero-Conflict Colab Coexistence Install & Fail-Fast Dependency Gate (§2.2, EC-01..EC-03, EC-15):**
         - APT install `ffmpeg libsndfile1 sox libsox-fmt-all`; probe `gcc` (`HAS_GCC` flag -> deterministic `optimize=False` fallback with diagnostic log if missing, `#419`).
         - Assert Python `>= 3.10, < 3.13` and `torch >= 2.5.0, < 2.16` (fail fast `UNSUPPORTED_TORCH_VERSION` on PyTorch `2.16+` preventing `@torch.jit.script` crash `#496`).
         - Install **`qwen-tts==0.1.1`** FIRST (locking `transformers==4.57.3`, `accelerate==1.12.0`, `huggingface-hub<1.0,>=0.34.0`), then install **`git+https://github.com/OpenBMB/VoxCPM.git@300e4260`** strictly with **`--no-deps`**, followed ONLY by verified minimal runtime deps (`einops>=0.8.1`, `pydantic`, `safetensors`, `librosa`, `soundfile`, `tqdm`) + audio-cleanup tools (`audio-separator`, `deepfilternet` without overriding `transformers==4.57.3`) + conditional LoRA deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) ONLY when `ENABLE_LORA_TRAINING` is enabled. **NEVER install `flash-attn`, `torchcodec`, `wetext`, `kaldifst`, `gradio>=6`, `modelscope`, or `transformers>=5.x`!**
         - Mandatory post-install verification gate asserting `transformers.__version__ == '4.57.3'` (`TRANSFORMERS_VERSION_CONFLICT`), `accelerate.__version__ == '1.12.0'`, `torch < 2.16`, both `voxcpm` and `qwen_tts` import cleanly, and `inspect.signature(VoxCPM.generate)` exposes `seed` (`OUTDATED_VOXCPM_BUILD`).
       - **Cell 3 — Deterministic NVMe Weight Staging via `HF_HOME` / `HF_HUB_CACHE` (§2.2 #5, EC-04):**
         - Configure `HF_HOME` and `HF_HUB_CACHE` pointing to local NVMe (never passing `cache_dir=...` into `Qwen3TTSModel.from_pretrained`, avoiding `#389`).
         - Pre-stage official Apache-2.0 repos (`openbmb/VoxCPM2`, `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`; `Qwen/Qwen3-TTS-12Hz-1.7B-Base` lazy-loaded on demand) with warm NVMe reuse and zero ModelScope downloads.
       - **Cell 4 — Single-Active-Engine Manager, Audio Hygiene Pipeline, Official `VoxCPM2` & `Qwen3-TTS` Adapters & `VoxCPM2` LoRA Trainer (§3, §4, §5.1):**
         - Enforce strict single-engine GPU residency on `< 35.0 GiB` GPUs (release active model + `gc.collect()` + `torch.cuda.empty_cache()` before switching engines, running cleanup, or starting LoRA training).
         - **Pre-Clone Audio Hygiene (`clean_uploaded_voice_recording`):** `python-audio-separator` (Mel-Band Roformer + UVR-DeEcho-DeReverb) -> `DeepFilterNet` -> deterministic `FFmpeg` (`highpass=f=80`, `loudnorm` `-18` to `-16 LUFS` & true peak `<= -1.5 dBFS`, VAD trim preserving `150–250 ms` lead-in & `< 0.50s` trailing silence) -> lossless `48,000 Hz` mono PCM WAV (`master_ref.wav`) while preserving `raw_upload.*`, plus `16,000 Hz` mono WAV slicing for LoRA training.
         - **Official `VoxCPM2` Adapter:** Always initialize with `load_denoiser=False` and assert `model.denoiser is None` (EC-04); single-threaded sequential calls (`optimize=HAS_GCC` with safe `optimize=False` toggle); exact Mode 1 (`(sanitized_control)text`), Mode 2 (`reference_wav_path` + optional `(control)`), Mode 3 (`reference_wav_path` + `prompt_wav_path` + `prompt_text`, zero `(control)`, failing fast `INVALID_VOXCPM_MODE_CONFLICT`), `normalize=False`, `build_prompt_cache` + `generate_with_prompt_cache` for multi-line jobs, 1–3 sentence chunking + clean stitching, `48,000 Hz` mono float32 WAV export, `last_successful_seed` recording, and zero-reload LoRA hot-swapping (`load_lora` asserting `skipped == []` else `LORA_WEIGHT_MISMATCH` + `set_lora_enabled(True/False)`).
         - **Official `Qwen3-TTS` Adapter:** Load with `attn_implementation='sdpa'`, `bfloat16` (L4/A100) / `float16` (T4); `1.7B-VoiceDesign` (`1..4` audition takes, 11-lang enum, `<= 500` char `instruct`, `non_streaming_mode=True`, `max_new_tokens=2048`, `24,000 Hz` WAV); `1.7B-Base` (`create_voice_clone_prompt` + `generate_voice_clone`, strict `QWEN_BASE_INSTRUCT_UNSUPPORTED` on any `instruct`, `MISSING_REF_TEXT_FOR_ICL`, 1-D mono `float32` tuple downmix PR `#412`, `data:audio/wav;base64,` prefix PR `#413`, typed `List[VoiceClonePromptItem]` serialization/reload strictly tagged `1b7`/`0b6` with `QWEN_PROMPT_MODEL_MISMATCH`, batch cap `<= 4` on `16 GiB`, `24,000 Hz` WAV); strictly reject any `Qwen3-TTS` SFT request (`QWEN_SFT_PROHIBITED`).
         - **Official `VoxCPM2` LoRA Trainer:** Enforce `>= 21.0 GiB` VRAM (`INSUFFICIENT_VRAM_FOR_LORA`), `>= 60s` cleaned `16 kHz` clips (`3–30s`, `< 0.5s` trailing silence), sentence-cased `train.jsonl` + `val.jsonl` (`30–50%` `ref_audio`), locked YAML (`sample_rate: 16000`, `out_sample_rate: 48000`, `batch_size: 2`, `grad_accum_steps: 8`, `r: 32`, `alpha: 32`, `enable_lm: true`, `enable_dit: true`, `enable_proj: false`, `1–3` epochs early stopping), upload `lora_weights.safetensors` + `lora_config.json` to GCS `refs/voices/<voice_id>/lora/`.
       - **Cell 5 — Live No-Tunnel GCS FIFO Worker Loop, Clip-Duration Gate, Error Recovery & Clean `runtime.unassign()` (§5.3, §6):**
         - Poll `voice_studio/inbox/`, claim via OCC CAS, execute `voice_design` / `voice_cleanup` / `voice_synthesize` / `voice_lora_train`, enforce MiniMax-H3 clip-duration gate (`DIALOGUE_EXCEEDS_CLIP_DURATION`), upload outputs + `voice_meta.json` atomically to GCS, recover from single-job CUDA/runtime errors within `<= 5s` via CUDA cache flush returning to `ready`, honor cancel/shutdown/superseded cleanly, and terminate with receipt + `runtime.unassign()`.
    2. **Bundle Manifest Registration (`platodoom/bundle.py` & `bin/platodoom.mjs`):**
       - Add `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py` (Part 3), `platodoom/voice_studio.py` (Part 1 — unless a tiny bugfix is strictly necessary), `platodoom/films_colab.py`, `platodoom/channels.py`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{1,3}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, bundle manifest registration for the notebook, and Part 2 pytest verification suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs041_part2_colab_voice_notebook.py` validating: (1) notebook JSON validity, cell Python AST compilation, 6 `@param` stamps round-tripping through Part 1 `films_colab.build_configured_voice_studio_notebook_dict` + zero-secret guard; (2) Cell 1 hardware tier gating (`< 14.5 GiB`, T4 LoRA rejection, L4/A100 acceptance, NVMe `< 25 GiB` rejection); (3) Cell 2 coexistence & dependency gate (`torch >= 2.16` `UNSUPPORTED_TORCH_VERSION`, `transformers != 4.57.3` `TRANSFORMERS_VERSION_CONFLICT`, missing `seed` `OUTDATED_VOXCPM_BUILD`, missing `gcc` `optimize=False` fallback); (4) Cell 3 `HF_HOME`/`HF_HUB_CACHE` setup & zero `cache_dir=` arg on `Qwen3TTSModel`; (5) Cell 4 single-engine GPU unload switching, VoxCPM2 Modes 1/2/3 + `load_denoiser=False` + `INVALID_VOXCPM_MODE_CONFLICT` + LoRA hot-swap `skipped == []` / `LORA_WEIGHT_MISMATCH`, Qwen3-TTS VoiceDesign + Base stereo-tuple downmix + base64 prefix + typed `List[VoiceClonePromptItem]` + `QWEN_BASE_INSTRUCT_UNSUPPORTED` + `QWEN_SFT_PROHIBITED`, AND real local `ffmpeg` execution test on synthetic WAV verifying `80 Hz` highpass, loudness normalization, `150–250 ms` lead & `< 0.50s` trailing silence trimming; (6) Cell 5 FIFO worker loop, clip-duration overflow rejection, single-job CUDA error recovery returning to `ready`, cancel/shutdown receipt + `runtime.unassign()`; and (7) bundle manifest parity + `tests/test_fs041_part1_voice_studio_contracts_and_store.py` & `tests/test_colab_drive_notebook_sync.py` green.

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
# Codebase & Dataflow Map — FS-041 Part 2 of 3 (`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`)

**Run ID:** `20261227T003530-695-qeue`  
**Branch:** `agent/codebase-mapper-20261227T003530-695-qeue`  
**Base Commit:** `a14127f` (built on merged FS-041 Part 1 commit `b611be5` / `2a7c013`)  
**Target Scope (Blackboard Scope Override `seq=#1`):** Tracked Google Colab GPU Dual-Engine Worker Notebook `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (`functional_specification_041.md` §1.2, §2, §3.1–§3.4, §4.1–§4.3, §5.1, §6, EC-01..EC-15, §8 #1–#4 ONLY) + lockstep 181→182 bundle/packaging registration and manifest-parity test updates.  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Strict Part 1 / Part 2 / Part 3 Scope Boundaries

| Boundary | Files | Status in FS-041 Part 2 |
|---|---|---|
| **Part 1 (Merged — DO NOT RE-ARCHITECT)** | `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py` | **Read-only contracts.** All domain validators, `VoiceStudioGCSStore`, structured `refs/voices/<voice_id>/` support, wipe protection, 6+1 `@param` notebook stamping, receipt parsing, and isolated `films_voice_studio` Selenium Auto-Run are already merged and tested (`tests/test_fs041_part1_voice_studio_contracts_and_store.py`). |
| **Part 2 (IN SCOPE — Primary Deliverable + Lockstep Packaging)** | **NEW:** `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `tests/test_fs041_part2_voice_studio_notebook_worker.py`<br>**EDIT:** `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, and the 7 existing manifest-count test files (`181` → `182`) | Build the complete tracked dual-engine Colab GPU worker notebook, register it in `RUNTIME_BUNDLE_MANIFEST` (`182` entries) & `package.json` `"files"`, update the 7 manifest-count tests (and Part 1's `assertNotIn` → `assertIn`), and verify all cells via AST/secret audit + loopback GCS execution tests. |
| **Part 3 (DEFERRED — DO NOT EDIT)** | `platodoom/films.py` | Deferred to `scan-plan-implement-fs041-part3.mts` (API routes & Studio UI). |
| **Out of Scope (READ-ONLY / SKIP)** | `notebooks/Qwen_Image_2_1_Studio.ipynb` (read-only reference ONLY), `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/` | **Zero edits.** |

---

## 2. Current Project Shape & Entry Points

### 2.1 Active Voice Studio & Packaging Footprint
```text
platodoom-cli/
├── functional_specification_041.md                 # Authoritative FS-041 pure requirements spec (311 lines)
├── LANGUAGE.md                                     # Authoritative domain vocabulary & evaluation parameters
├── docs/voxcpm2_and_qwen3_tts_official_contracts_research.md  # Primary-source upstream API & bug audit (189 lines)
├── platodoom/
│   ├── voice_studio.py                             # [Part 1, 4356 lines] Contracts, validators, VoiceStudioGCSStore
│   ├── films_colab.py                              # [Part 1, L5315–L6515] Voice Studio staging, stamping, receipt parser, Auto-Run
│   ├── channels.py                                 # [Part 1, L9855–L10090] Flat + structured refs/voices/ listing & ref validation
│   ├── gcs_storage.py                              # [Part 1, L61, L3846, L3858] voice_studio/ canonical prefix & wipe protection
│   └── bundle.py                                   # [EDIT: L28–L209] RUNTIME_BUNDLE_MANIFEST (currently 181 entries -> 182)
├── bin/platodoom.mjs                               # [EDIT: L15–L197] Lockstep JS RUNTIME_BUNDLE_MANIFEST (currently 181 -> 182)
├── package.json                                    # [EDIT: L16–L36] npm "files" explicit notebook list (7 -> 8 notebooks)
├── notebooks/
│   ├── Qwen_Image_2_1_Studio.ipynb                 # [Read-Only Reference] Proven 5-cell no-tunnel GCS Colab worker pattern
│   ├── Voice_Studio_VoxCPM2_Qwen3TTS.ipynb         # [MISSING — PRIMARY PART 2 DELIVERABLE]
│   └── (6 other untouched notebooks)
└── tests/
    ├── test_fs041_part1_voice_studio_contracts_and_store.py  # [EDIT L1595/L1597: 181->182 & assertNotIn->assertIn]
    ├── test_fs040_part1_comfyui_worker_and_store.py          # [Read-Only Reference] Notebook cell exec & loopback GCS test pattern
    ├── test_fs015_local_control_plane.py                     # [EDIT L130: 181->182]
    ├── test_fs026_part1_afk_foundation.py                    # [EDIT L1432: 181->182]
    ├── test_fs026_part2_afk_factory_e2e.py                   # [EDIT L704: 181->182]
    ├── test_fs032_part1_manual_colab_launch.py               # [EDIT L440: 181->182]
    ├── test_fs032_part2_engine_native_sizing.py              # [EDIT L310: 181->182]
    ├── test_fs037_part1_image_studio_engine.py               # [EDIT L1562: 181->182]
    └── test_fs041_part2_voice_studio_notebook_worker.py      # [NEW — Part 2 notebook verification suite]
```

### 2.2 Staging & Execution Entry Points (`platodoom/films_colab.py` & `platodoom/voice_studio.py`)
1. `VoiceStudioGCSStore.boot_session(...)` (`platodoom/voice_studio.py:3350–3377`) delegates directly to `films_colab.launch_voice_studio_on_colab(...)` (`platodoom/films_colab.py:6304–6515`).
2. `stage_voice_studio_colab_notebook(...)` (`platodoom/films_colab.py:5624–5758`) calls `build_configured_voice_studio_notebook_dict(...)` (`platodoom/films_colab.py:5428–5568`), which loads tracked `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` via `_resolve_notebook_template_path(...)`, stamps `@param` fields in memory without mutating disk, runs `_assert_notebook_has_no_hardcoded_secrets(...)`, writes local `0o600` copy under `<PLATODOOM_HOME>/staged_notebooks/voice_studio/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, uploads to GCS `voice_studio/launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, and optionally syncs to Drive (`open_tab`) or launches isolated Selenium profile `films_voice_studio` (`autorun`).
3. `_run_selenium_colab_voice_studio_worker(...)` (`platodoom/films_colab.py:5815–6301`) hydrates `code_cell_count >= 2`, triggers `Run All`, polls DOM, and performs **receipt-first unassign detection** via `parse_voice_studio_receipt_from_output(combined_out)` BEFORE checking `dialogErrors` so `google.colab.runtime.unassign()` transitions cleanly to `state="offline"`, `error=None`, `ok=True`.

---

## 3. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage Contract

### 3.1 Control-Plane & Storage Topology (`gs://<bucket>/`)
```text
gs://<bucket>/
├── voice_studio/
│   ├── session/
│   │   ├── active.json                         # OCC CAS session lease & 5s heartbeat telemetry (stale > 45.0s)
│   │   └── control.json                        # Atomic remote shutdown signal {"session_id", "action": "shutdown", "requested_at"}
│   ├── launchers/
│   │   └── Voice_Studio_VoxCPM2_Qwen3TTS.ipynb # Stamped launcher snapshot written by films_colab.py
│   ├── uploads/<upload_id>/<clean_file>        # Raw user audio uploads (clone_ref, lora_clip, long_raw_for_slicing)
│   ├── inbox/<job_id>.json                     # FIFO pointer written SECOND (after job.json), deleted LAST after terminal job commit
│   └── jobs/<job_id>/
│       ├── job.json                            # Full validated job spec + live progress + outputs[] + timings + error
│       └── outputs/                            # Worker-uploaded audio/prompt/LoRA outputs (MUST reside under this prefix!)
│           ├── take_00.wav .. take_03.wav      # VoiceDesign / synthesis WAV outputs (48 kHz VoxCPM2 or 24 kHz Qwen3-TTS)
│           ├── cleaned.wav                     # Audio hygiene output (48 kHz or 16 kHz mono PCM WAV)
│           ├── qwen_prompt_1b7.pt              # Optional serialized List[VoiceClonePromptItem] (CPU, weights_only=True safe)
│           └── lora/
│               ├── lora_weights.safetensors    # Trained VoxCPM2 LoRA weights
│               └── lora_config.json            # Trained VoxCPM2 LoRA config
└── refs/voices/
    ├── <legacy_flat>.<ext>                     # 100% preserved backward-compatible flat voice files
    └── <voice_id>/                             # Canonical FS-041 structured character voice folder
        ├── master_ref.wav                      # Cleaned lossless mono PCM WAV (6–10s sweet spot, 3–30s valid, <0.5s tail)
        ├── voice_meta.json                     # Canonical 15-field JSON metadata (committed LAST)
        ├── raw_upload.<ext>                    # Optional untouched original recording
        ├── qwen_prompt_1b7.pt / _0b6.pt        # Optional cached Qwen3-TTS prompt tagged by model size
        └── lora/
            ├── lora_weights.safetensors        # Persisted VoxCPM2 LoRA adapter for zero-reload hot-swap
            └── lora_config.json
```

### 3.2 Critical Contract Differences vs `notebooks/Qwen_Image_2_1_Studio.ipynb` (TRAP AVOIDANCE!)
Downstream planners and implementers MUST reuse the proven architecture of `notebooks/Qwen_Image_2_1_Studio.ipynb`, while strictly honoring these **exact Voice Studio schema differences** enforced by merged Part 1 code:

| Contract Surface | `Qwen_Image_2_1_Studio.ipynb` (Reference ONLY) | `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (MANDATORY Part 1 Contract) | Source Proof |
|---|---|---|---|
| **Notebook `@param` fields** | `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `WEIGHT_PRECISION` | **6 Required + 1 Optional (include ALL 7):**<br>`GCS_BUCKET = ""  #@param {type:"string"}`<br>`GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}`<br>`SESSION_ID = ""  #@param {type:"string"}`<br>`IDLE_TIMEOUT_MIN = 30  #@param {type:"integer"}`<br>`SESSION_SOFT_LIMIT_SEC = 28800  #@param {type:"integer"}`<br>`ENABLE_LORA_TRAINING = False  #@param {type:"boolean"}`<br>`VOXCPM_OPTIMIZE = True  #@param {type:"boolean"}` | `platodoom/films_colab.py:5484–5545` |
| **Default Colab GPU metadata** | `colab.gpuType = "A100"` | `colab.gpuType = "L4"` (`metadata.accelerator = "GPU"`, `colab.name = "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `nbformat = 4`, `nbformat_minor = 5`) | `platodoom/films_colab.py:5563–5566`, FS-041 §2.1 |
| **GCS Paths** | `image_studio/session/{active,control}.json`, `image_studio/{inbox,jobs}/` | `voice_studio/session/active.json`, `voice_studio/session/control.json`, `voice_studio/inbox/`, `voice_studio/jobs/` | `platodoom/voice_studio.py:66–73` |
| **`active.json` VRAM field** | `gpu_vram_gb` | **`gpu_vram_gib`** (plus `gpu_tier` in `("t4", "l4", "a100_h100")`, `active_engine`, `supersedes_session_id`, `details`) | `platodoom/voice_studio.py:3310–3325` |
| **Valid live `active.json` `state` enum** | `"booting"`, `"downloading_model"`, `"ready"`, `"generating"`, `"shutting_down"` | **`LIVE_VOICE_SESSION_STATES`:**<br>`"booting"`, `"installing_deps"`, `"downloading_models"`, `"loading_model"`, `"ready"`, `"synthesizing"`, `"cleaning_audio"`, `"training_lora"`, `"shutting_down"`<br>*(Terminal: `"offline"`, `"error"`. NEVER write `"generating"` or `"downloading_model"` — `get_session_status()` would mark the session `offline`!)* | `platodoom/voice_studio.py:157–168`, `3224–3245` |
| **Job parameter location in `job.json`** | Flat top-level keys (`job["prompt"]`, `job["seed"]`, etc.) | **Nested inside `job["params"]`!** Top-level carries `job_id`, `status`, `cancel_requested`, `job_type`, `engine`, `synthesis_mode`, `voice_id`, `target_clip_duration_sec`, `target_num_frames`, `params`, `warnings`, `claimed_by_session_id`, `progress`, `outputs`, `timings`, `error`, timestamps. | `platodoom/voice_studio.py:3571–3596` |
| **Receipt stdout sentinel** | `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` | **`PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<json>`** (compact single-line JSON matched by `VOICE_STUDIO_RECEIPT_SENTINEL_RE`, MUST include `session_id`, `stop_reason`, `jobs_completed`, `unassign_invoked: true` prior to `runtime.unassign()`) | `platodoom/films_colab.py:5323, 5761–5776, 6103–6150` |
| **Session ID prefix** | `img_sess_...` | `voc_sess_...` (fallback generation when `SESSION_ID` param is empty) | `platodoom/films_colab.py:5364–5366` |
| **Execution model** | Subprocess ComfyUI HTTP/WS daemon (`127.0.0.1:8188`) | **In-process Python GPU worker** with strict **single-model residency** on `< 35.0 GiB` GPUs (T4/L4): unload inactive engine (`del model; gc.collect(); torch.cuda.empty_cache()`) before switching between `VoxCPM2`, `Qwen3-TTS-1.7B-VoiceDesign`, `Qwen3-TTS-1.7B-Base`, Audio Cleanup models, and `VoxCPM2` LoRA training. | FS-041 §2.1, §2.2 #6, §6 |

### 3.3 Exact `job.json` Inputs & Required `outputs[]` Contract Across All 4 Job Types

Every output written by the worker MUST reside under `voice_studio/jobs/<job_id>/outputs/...` (validated strictly by `VoiceStudioGCSStore.lock_voice_from_job()` at `platodoom/voice_studio.py:3915`) and include exact measured `duration_sec` (required at `platodoom/voice_studio.py:3972`), `sample_rate`, `channels`, `size_bytes`, `index`, `filename`, `gcs_object_path`:

1. **`voice_design`** (`engine`: `"voxcpm2"` | `"qwen3_tts"`, `synthesis_mode`: `"voice_design"`):
   - **`voxcpm2` `params`:** `wire_chunks`, `chunks`, `wire_text`, `text`, `control`, `normalize` (`False`), `load_denoiser` (`False`), `denoise` (`False`), `streaming` (`False`), `cfg_value`, `inference_timesteps`, `min_len`, `max_len`, `retry_badcase`, `retry_badcase_max_times`, `retry_badcase_ratio_threshold`, `num_takes` (`1..4`), `optimize`, `seed`.
     - Worker runs `num_takes` sequential takes (incrementing seed `(seed + i) % 2**31`), single-threaded, logging `model.tts_model.last_successful_seed`, exporting `48,000 Hz` mono `float32`/PCM16 WAVs (`take_00.wav`..).
   - **`qwen3_tts` `params`:** `model_id` (`"Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"`), `texts`, `languages`, `instruct`, `audition_count`/`num_takes` (`1..4`), `non_streaming_mode` (`True`), `max_new_tokens` (`<= 2048`), `attn_implementation` (`"sdpa"`).
     - Worker generates `audition_count` takes (`24,000 Hz` mono WAVs, `take_00.wav`..) using `generate_voice_design(...)`, each take tagged with `ref_text`, `language`, `sample_rate=24000`, `duration_sec`.
2. **`voice_synthesize`** (`engine`: `"voxcpm2"` with `controllable_clone` | `ultimate_clone`, OR `engine`: `"qwen3_tts"` with `voice_clone`):
   - **`voxcpm2` `params`:** `synthesis_mode`, `wire_chunks`, `chunks`, `control`, `reference_wav_path`, `prompt_wav_path`, `prompt_text`, `lora_gcs_prefix`, `normalize`, `cfg_value`, `inference_timesteps`, `min_len`, `max_len`, `retry_badcase*`, `num_takes`, `seed`.
     - **Defensive re-validation on worker:** Enforce EC-04 (`model.denoiser is None`), EC-05 (`INVALID_VOXCPM_MODE_CONFLICT` if `control` + `prompt_wav_path`/`prompt_text`), EC-06 (strip `()（）`, `normalize=False`), EC-11 (if `lora_gcs_prefix` set, download `lora_weights.safetensors` + `lora_config.json`, call `loaded, skipped = model.load_lora(local_dir)`, assert `skipped == []` and `len(loaded) > 0` else fail fast `LORA_WEIGHT_MISMATCH`, call `model.set_lora_enabled(True)`; otherwise call `model.set_lora_enabled(False)` so base weights run cleanly with zero reload!).
     - **Per-speaker prompt cache (§3.3 #6):** When rendering `>= 2` chunks/takes for the same reference/prompt in `ultimate_clone`/`controllable_clone`, call `model.tts_model.build_prompt_cache(...)` once and synthesize chunks via `model.tts_model.generate_with_prompt_cache(...)`, stitching multi-chunk WAVs cleanly with short crossfade/pause.
   - **`qwen3_tts` `params`:** `model_id` (`1.7B-Base` or `0.6B-Base`), `model_size` (`"1b7"` | `"0b6"`), `chunks`, `texts`, `languages`, `x_vector_only_mode`, `icl_mode`, `ref_text`, `ref_audio_gcs_path`, `ref_audio_data_uri`, `voice_clone_prompt_gcs_path`, `prompt_model_size`, `batch_size`, `max_new_tokens`.
     - **Defensive guards:** Reject non-empty `instruct`/`control` (`QWEN_BASE_INSTRUCT_UNSUPPORTED`, EC-07); normalize any `(wav, sr)` tuple to **1-D mono `float32`** (EC-08 / PR `#412`); prefix base64 with `data:audio/wav;base64,` (EC-08 / PR `#413`); enforce T4 batch `<= 4`; load/serialize `.pt` prompts strictly as typed **`List[VoiceClonePromptItem]`** on CPU (`weights_only=True` safe) with embedded `model_size` verification (`QWEN_PROMPT_MODEL_MISMATCH`, EC-09); upload freshly built `.pt` to `voice_studio/jobs/<job_id>/outputs/qwen_prompt_<size>.pt` and record `qwen_prompt_gcs_path` + `qwen_prompt_model_size` on output metadata (so `lock_voice_from_job` can copy it automatically).
   - **MiniMax-H3 Clip Duration Compatibility Gate (§5.3, EC-14):** If `job.get("target_clip_duration_sec")` is non-null (`5.0` / `10.0` / `15.0`), measure exact unrounded duration (`len(wav) / sr` & RIFF WAV bytes) BEFORE committing `completed`. If `duration_sec > target_clip_duration_sec - 0.15`, fail fast with `error.code = "DIALOGUE_EXCEEDS_CLIP_DURATION"` + exact measured vs ceiling + recommended next clip tier (`10s` / `15s`) — NEVER truncate speech!
3. **`voice_cleanup`** (`engine`: `"audio_hygiene"`, `synthesis_mode`: `"audio_cleanup"`):
   - **`params`:** `source_gcs_path`, `target_sample_rate` (`48000` | `16000`), `target_lufs` (`-18.0..-16.0`), `true_peak_dbfs` (`<= -1.5`), `highpass_hz` (`80`), `lead_in_ms` (`150..250`), `max_trailing_silence_sec` (`< 0.50`), `dereverb_backend` (`"python-audio-separator"`), `denoise_backend` (`"deepfilternet"`), `enable_resemble_enhance_denoise_only` (`bool`).
   - **Pipeline (§5.1):** Unload any resident TTS model first on `< 35 GiB` GPUs → download `source_gcs_path` (leaving original raw upload untouched) → (1) `python-audio-separator` vocal isolation (Mel-Band Roformer) + dereverb (UVR-DeEcho-DeReverb) → (2) `DeepFilterNet` noise suppression (opt-in `resemble-enhance --denoise_only`) → (3) deterministic `ffmpeg` mastering: `highpass=f=<highpass_hz>`, two-pass `loudnorm` targeting `I=<target_lufs>:TP=<true_peak_dbfs>:LRA=11`, VAD edge trimming leaving `150–250 ms` lead-in margin and strictly `< 0.50s` trailing silence, export mono PCM WAV at `target_sample_rate` → upload to `voice_studio/jobs/<job_id>/outputs/cleaned.wav` with `cleanup_applied: True`, measured LUFS, true peak, lead-in ms, trailing silence sec, `duration_sec`, `sample_rate`.
4. **`voice_lora_train`** (`engine`: `"voxcpm2"`, `synthesis_mode`: `"lora_train"`):
   - **`params`:** `model_id` (`"openbmb/VoxCPM2"`), `dataset` (`train_rows`, `val_rows`, `train_jsonl`, `val_jsonl`, `total_duration_sec`, ...), `config` (`sample_rate: 16000`, `out_sample_rate: 48000`, `batch_size`, `grad_accum_steps`, `max_batch_tokens`, `learning_rate`, `max_steps`, `save_interval`, `valid_interval`, `lora`, ...), `yaml_text`, `target_voice_id`.
   - **Execution (§3.4, EC-10, EC-11):**
     - Fail fast on `< 21.0 GiB` GPU (`INSUFFICIENT_VRAM_FOR_LORA`), `< 60.0s` total clean speech (`INSUFFICIENT_LORA_AUDIO`), or `sample_rate != 16000` (`INVALID_LORA_SAMPLE_RATE`).
     - Ensure LoRA training deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) are installed lazily if `ENABLE_LORA_TRAINING=False` at boot (without touching `transformers==4.57.3`!).
     - Unload resident inference models completely before launching training (`gc.collect(); torch.cuda.empty_cache()`).
     - Stage all audio clips locally as `16,000 Hz` mono WAVs with `< 0.50s` trailing silence enforced, rewrite local `train.jsonl` / `val.jsonl` paths + `lora_train.yaml` (strictly locking `sample_rate: 16000`, `out_sample_rate: 48000`).
     - Run official `VoxCPM` LoRA training entrypoint (`scripts/train_voxcpm_finetune.py` / `python -m voxcpm.training...` from the pinned `OpenBMB/VoxCPM@300e4260` checkout), tracking validation loss at `valid_interval` (`50–100` steps) and retaining best validation checkpoint alongside `latest/`, monitoring `cancel_requested` / `control.json` / `superseded` cooperatively between steps/checkpoints.
     - Upload `lora_weights.safetensors` & `lora_config.json` to `voice_studio/jobs/<job_id>/outputs/lora/` AND (if `target_voice_id` is provided) also publish to `refs/voices/<target_voice_id>/lora/{lora_weights.safetensors,lora_config.json}` + OCC-CAS update `refs/voices/<target_voice_id>/voice_meta.json` (`has_lora=True`, `lora_gcs_prefix="refs/voices/<target_voice_id>/lora/"`) when `voice_meta.json` exists.
     - Immediately verify zero-reload hot-swap on `VoxCPM2`: `loaded, skipped = model.load_lora(local_best_dir)` → assert `skipped == []` and `len(loaded) > 0` (`LORA_WEIGHT_MISMATCH`, EC-11) → `set_lora_enabled(True)` + synthesize verification preview WAV (`voice_studio/jobs/<job_id>/outputs/lora_preview.wav`) → `set_lora_enabled(False)` to verify clean base restoration!

---

## 4. Existing Modules, Functions & Patterns to Reuse

### 4.1 Read-Only Reference Patterns from `notebooks/Qwen_Image_2_1_Studio.ipynb`
Reuse and adapt (strictly updating all prefixes, states, field names, and receipt sentinels to Voice Studio):
- **Cell 1 (`qwen_image_studio_cell_1_gcs_hw`):**
  - `HeadlessGCSColabClient` (L208–L570): multi-source headless auth (`/tmp/.platodoom_colab_runtime.json`, `PLATODOOM_GCS_ACCESS_TOKEN`, `PLATODOOM_GCS_SA_JSON`/`GCP_SA_JSON`, `GOOGLE_APPLICATION_CREDENTIALS`, Colab `userdata` secrets, `google.auth.default`), split `"private" + "_key"` literal to satisfy `_assert_notebook_has_no_hardcoded_secrets`, no-cache `get_json`, `ifGenerationMatch` `put_json`, exponential-backoff `cas_update_json`, `list_objects`, `delete_object`, `head_object`, `download_to_path`, `download_cached`, `upload_file`.
  - `SessionHeartbeatThread` (L803–L885): 5-second background OCC CAS heartbeat thread fenced by `(session_id, worker_token)` setting `superseded_event` immediately when a newer worker claims `active.json`.
  - `check_shutdown_requested(...)` (L888–L905): exact session ID match or `"*"` with `requested_at >= session_started_epoch - 1.0`.
  - `emit_*_receipt_and_unassign(...)` (L908–L985): fenced `offline`/`error` update on `active.json` (skipped when `stop_reason == "superseded"` so newer worker's lease is never overwritten!), `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:<compact_json>`, `sys.stdout.flush()`, short flush sleep, `google.colab.runtime.unassign()` with injectable `unassign_fn` for tests.
  - `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` guard on top-level execution in every code cell so unit tests can `exec()` every cell deterministically without GPU/network side effects!
- **Cell 4 (`qwen_image_studio_cell_4_worker`):**
  - `run_*_worker_loop(...)` (L1166–L1448): FIFO `list_objects(INBOX_PREFIX)` ascending scan, dead-session `WORKER_LOST` job recovery, OCC CAS `queued` → `running` claim (handling pre-claim `cancel_requested`), idle timeout / soft limit / remote shutdown / superseded exit loop, per-job exception isolation (`CUDA_OOM` + `gc.collect()` + `torch.cuda.empty_cache()` returning worker to `ready` within `<= 5s`, FS-041 §6), `finally:` cleanup + guaranteed receipt & `runtime.unassign()`.

### 4.2 Part 1 Modules Exercised Directly by Callers & Tests (DO NOT EDIT)
- `platodoom/films_colab.py`:
  - `VOICE_STUDIO_NOTEBOOK_NAME`, `VOICE_STUDIO_BACKING_NOTEBOOK`, `VOICE_STUDIO_GCS_LAUNCHER_PATH`, `VOICE_STUDIO_RECEIPT_SENTINEL_RE` (L5319–L5323)
  - `build_configured_voice_studio_notebook_dict(...)` (L5428–L5568)
  - `_stamp_param_line(...)` (L955–L966) & `_assert_notebook_has_no_hardcoded_secrets(...)` (L969–L997)
  - `stage_voice_studio_colab_notebook(...)` (L5624–L5758)
  - `parse_voice_studio_receipt_from_output(...)` (L5761–L5776)
  - `_run_selenium_colab_voice_studio_worker(...)` (L5815–L6301)
  - `launch_voice_studio_on_colab(...)` (L6304–L6515)
- `platodoom/voice_studio.py`:
  - All constants (`LIVE_VOICE_SESSION_STATES`, `REQUIRED_TRANSFORMERS_VERSION="4.57.3"`, `REQUIRED_ACCELERATE_VERSION="1.12.0"`, `MIN_TORCH_VERSION=(2,5,0)`, `MAX_TORCH_VERSION_EXCLUSIVE=(2,16,0)`, `VOXCPM2_PINNED_COMMIT="300e4260"`, `MIN_GPU_VRAM_GIB=14.5`, `LORA_MIN_VRAM_GIB=21.0`, `A100_MIN_VRAM_GIB=35.0`, `MIN_NVME_FREE_GIB=25.0`, `T4_CODE2WAV_MAX_BATCH=4`, `VOXCPM2_INLINE_TAGS`, `QWEN3_TTS_LANGUAGES`, `MINIMAX_H3_CLIP_TIERS`, `MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC=0.15`)
  - All validators & `VoiceStudioGCSStore` methods (L1–L4356) — used directly in integration tests to produce real GCS job documents and consume worker outputs via `lock_voice_from_job()`, `get_session_status()`, `list_voices()`.
- `platodoom/bundle.py`:
  - `RUNTIME_BUNDLE_MANIFEST` (L28–L209), `compute_bundle_digest(...)` (L247–L263), `bootstrap_directory_platodoom_runtime(...)` (L394–L458).

---

## 5. Required Additions, Code Edits & All Downstream Callers

### 5.1 NEW Primary Deliverable: `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`
Recommended clean 6-cell nbformat 4.5 structure (1 Markdown overview + 5 Code cells, all guarded by `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` and `metadata.cellView = "form"`):
- **Cell 0 (Markdown):** Overview, Colab L4 24GB (recommended) / A100 / T4 (inference-only) hardware guidance, Apache-2.0/MIT dual-engine architecture, clean unassign notes.
- **Cell 1 (Code — GCS Backbone, Hardware Gates & Session Claim):**
  - Exact 7 `@param` lines (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `ENABLE_LORA_TRAINING`, `VOXCPM_OPTIMIZE`).
  - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, `HF_HOME`, and `HF_HUB_CACHE` (local NVMe `/content/hf_cache`) BEFORE importing `torch`/`huggingface_hub`.
  - `HeadlessGCSColabClient`, `HardwareGateError`, `SessionSupersededError`, `detect_colab_hardware()`, `evaluate_voice_studio_hardware_gates()` (enforcing `< 14.5 GiB` / no CUDA → `INSUFFICIENT_GPU_VRAM`, `< 25.0 GiB` NVMe → `INSUFFICIENT_NVME_SPACE`, T4 `14.5–20.9` inference-only + `float16` Qwen + `code2wav_max_batch=4` + `allow_lora=False`, L4 `21.0–34.9` `bfloat16` + LoRA enabled + `max_resident_models=1`, A100/H100 `>= 35.0` `bfloat16` + LoRA enabled; if `ENABLE_LORA_TRAINING=True` on T4 → fail fast `INSUFFICIENT_VRAM_FOR_LORA`!), `record_hardware_gate_failure()`, `claim_voice_studio_session()`, `SessionHeartbeatThread` (`5.0s`), `check_shutdown_requested()`, `emit_voice_studio_receipt_and_unassign()` (`PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:`).
- **Cell 2 (Code — Zero-Conflict Dependency Coexistence Setup & Fail-Fast Verification Gate):**
  - Transition `active.json` to `state="installing_deps"`.
  - Pre-install Python (`3.10 <= py < 3.13`) & PyTorch (`2.5.0 <= torch < 2.16`, EC-01 `UNSUPPORTED_TORCH_VERSION`) checks BEFORE importing `voxcpm`.
  - Warm-VM sentinel idempotency (skip reinstall when sentinel + verification gate already pass, `<= 25s` warm reuse).
  - Exact APT install: `ffmpeg`, `libsndfile1`, `sox`, `libsox-fmt-all` + `gcc` presence probe (if absent, deterministic fallback `effective_voxcpm_optimize=False` with visible log, EC-15).
  - Exact zero-conflict pip install sequence (§2.2 #3):
    1. `pip install -q "torch>=2.5.0,<2.16" "qwen-tts==0.1.1"` (locks `transformers==4.57.3`, `accelerate==1.12.0`, `huggingface-hub<1.0,>=0.34.0`).
    2. `pip install -q --no-deps "git+https://github.com/OpenBMB/VoxCPM.git@300e4260"` (NEVER plain `pip install voxcpm`!).
    3. Minimal VoxCPM runtime deps: `einops>=0.8.1`, `pydantic`, `safetensors`, `librosa`, `soundfile`, `tqdm`.
    4. Audio hygiene deps (`audio-separator[gpu]` or `audio-separator`, `deepfilternet`) installed with `--no-deps` or constrained so `transformers==4.57.3` and `torch<2.16` are NEVER clobbered!
    5. Conditional LoRA deps (`argbind`, `datasets>=3,<4`, `tensorboardX`, `pyyaml`, `matplotlib`) + sparse/shallow clone of `OpenBMB/VoxCPM` pinned at `300e4260` (for official `train_voxcpm_finetune.py` script) when `ENABLE_LORA_TRAINING=True` (or lazily before a `voice_lora_train` job).
  - **Fail-Fast Post-Install Verification Gate (`verify_voice_studio_environment()`):**
    - Assert `transformers.__version__ == "4.57.3"` (`TRANSFORMERS_VERSION_CONFLICT`, EC-02)
    - Assert `accelerate.__version__ == "1.12.0"` (`ACCELERATE_VERSION_CONFLICT`)
    - Assert `2.5.0 <= torch < 2.16.0` (`UNSUPPORTED_TORCH_VERSION`, EC-01) and `torch.cuda.is_available()`
    - Import both `voxcpm` and `qwen_tts` cleanly; inspect `inspect.signature(voxcpm.VoxCPM.generate).parameters` for `"seed"` (`OUTDATED_VOXCPM_BUILD`, EC-03).
    - Zero `flash-attn` compilation, zero `torchcodec`/`wetext`/`kaldifst`/`modelscope`/`gradio>=6` pulls.
- **Cell 3 (Code — Deterministic HF Weight Cache, Single-Residency Engine Manager, `VoxCPM2` & `Qwen3-TTS` Adapters):**
  - Transition `active.json` to `state="downloading_models"` / `"loading_model"`.
  - Pre-cache `openbmb/VoxCPM2` (`4.96 GB`) and `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` (`4.52 GB`) via `HF_HOME` / `HF_HUB_CACHE` (never `cache_dir=...`, Issue `#389`; lazy-fetch `Qwen/Qwen3-TTS-12Hz-1.7B-Base` / `0.6B-Base` when requested), warm-NVMe skip if complete.
  - `SingleResidencyModelManager`: on `< 35.0 GiB` GPUs (`max_resident_models == 1`), strictly unloads active model (`del` + `gc.collect()` + `torch.cuda.empty_cache()`) before loading another engine or running cleanup/LoRA.
  - **`VoxCPM2Adapter`:**
    - Initializes with `load_denoiser=False` (asserts `model.denoiser is None`, EC-04), `optimize=effective_optimize`, VAE strictly `float32`, single-threaded lock around `generate()`/`generate_with_prompt_cache()` (EC-15).
    - Enforces Mode 1 (`voice_design`), Mode 2 (`controllable_clone`), Mode 3 (`ultimate_clone`), EC-05 (`INVALID_VOXCPM_MODE_CONFLICT`), EC-06 (strip `()（）`, `normalize=False`), EC-12 (sentence chunking + crossfade stitch + `< 1s` warning).
    - Prompt cache reuse (`build_prompt_cache` + `generate_with_prompt_cache`) across multi-chunk / multi-take character runs.
    - LoRA hot-swap (`load_lora(lora_dir)` asserting `skipped == []` & `loaded != []`, EC-11 `LORA_WEIGHT_MISMATCH`; `set_lora_enabled(True/False)` zero base reload).
    - Captures `model.tts_model.last_successful_seed` and writes `48,000 Hz` mono WAV.
  - **`Qwen3TTSAdapter`:**
    - Loads `VoiceDesign` / `1.7B-Base` / `0.6B-Base` with `attn_implementation="sdpa"`, `dtype=bfloat16` (L4/A100) or `float16` (T4), zero `cache_dir=...` kwarg.
    - `VoiceDesign`: enforces 11-language enum, `<= 500` char original `instruct`, `non_streaming_mode=True`, `max_new_tokens <= 2048` (EC-13), generates `1..4` audition takes (`24,000 Hz` mono WAV).
    - `Base`: hard-rejects non-empty `instruct`/`control` (`QWEN_BASE_INSTRUCT_UNSUPPORTED`, EC-07), enforces `ref_text` in ICL mode, downmixes all `(wav, sr)` tuples to 1-D mono `float32` (EC-08 / PR `#412`), prefixes raw base64 with `data:audio/wav;base64,` (EC-08 / PR `#413`), enforces T4 batch `<= 4`, serializes/reloads `.pt` strictly as CPU `List[VoiceClonePromptItem]` (`weights_only=True` safe) with embedded `model_size` verification (`QWEN_PROMPT_MODEL_MISMATCH`, EC-09), outputs `24,000 Hz` mono WAV.
- **Cell 4 (Code — Pre-Clone Audio Hygiene Pipeline, Clip-Duration Gate & `VoxCPM2` LoRA Trainer):**
  - `run_pre_clone_audio_hygiene(...)`: `python-audio-separator` (Mel-Band Roformer + UVR-DeEcho-DeReverb) → `DeepFilterNet` (optional opt-in `resemble-enhance --denoise_only`) → deterministic `ffmpeg` (`highpass=80`, two-pass `loudnorm` `-18..-16 LUFS`, true peak `<= -1.5 dBFS`, VAD trim leaving `150–250 ms` lead-in & strictly `< 0.50s` trailing silence) → mono PCM WAV (`48 kHz` master or `16 kHz` LoRA) + measured telemetry.
  - `measure_wav_duration_exact_nb(...)` & `enforce_minimax_clip_duration_gate(...)` (unrounded `len(wav) / sr` & RIFF measurement, fail fast `DIALOGUE_EXCEEDS_CLIP_DURATION` at `target_clip_duration_sec - 0.15s`, EC-14).
  - `run_voxcpm2_lora_training(...)`: GPU VRAM `>= 21.0 GiB` check (EC-10), `>= 60s` total clean speech check, `16,000 Hz` mono `< 0.50s` tail-trimmed dataset staging, deterministic YAML locking `sample_rate: 16000` & `out_sample_rate: 48000`, `train_voxcpm_finetune.py` execution with best-val-loss tracking & cooperative cancellation, GCS upload to `jobs/<job_id>/outputs/lora/` (+ `refs/voices/<voice_id>/lora/` & `voice_meta.json` update if `target_voice_id` set), immediate hot-swap verification (`load_lora` `skipped == []`, preview WAV, `set_lora_enabled(False)`).
- **Cell 5 (Code — Live No-Tunnel GCS FIFO Worker Loop, Non-Fatal CUDA Recovery & Clean Unassign):**
  - `execute_single_voice_studio_job(...)`: dispatches all 4 `job_type`s (`voice_design`, `voice_synthesize`, `voice_cleanup`, `voice_lora_train`), updates `active.json` state (`synthesizing` / `cleaning_audio` / `training_lora`), updates `job.json` progress, checks `cancel_requested` / `control.json` / `superseded_event` cooperatively, enforces clip-duration gate, uploads outputs FIRST → commits `job.json` (`completed`/`cancelled`/`failed`) → deletes `inbox/<job_id>.json` LAST, flushes CUDA memory on non-fatal errors/OOM within `<= 5s` returning worker to `ready`, cleans up per-job local scratch.
  - `run_voice_studio_worker_loop(...)`: FIFO `voice_studio/inbox/` scan, dead-session `WORKER_LOST` recovery, OCC CAS `queued` → `running` claim, idle timeout (`IDLE_TIMEOUT_MIN * 60`), soft limit (`SESSION_SOFT_LIMIT_SEC`), remote `control.json` shutdown, superseded exit, `finally:` unload models + stop heartbeat + `emit_voice_studio_receipt_and_unassign(..., invoke_unassign=True)`.

### 5.2 Required Lockstep Bundle & Packaging Edits (181 → 182 Entries)
1. **`platodoom/bundle.py` (L196–L197):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `RUNTIME_BUNDLE_MANIFEST` immediately after `"notebooks/Qwen_Image_2_1_Studio.ipynb",` and before `"notebooks/serve_sandcastle_vllm.ipynb",` (total `182` entries).
2. **`bin/platodoom.mjs` (L184–L185):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` at the exact identical index in `RUNTIME_BUNDLE_MANIFEST` (byte-for-byte array parity with `platodoom/bundle.py`).
3. **`package.json` (L27–L28):** Insert `"notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",` in `"files"` right after `"notebooks/Qwen_Image_2_1_Studio.ipynb",`.

### 5.3 Existing Test Callers Impacted by 181 → 182 Manifest Count Bump
All **7** existing test files that assert exact `len(RUNTIME_BUNDLE_MANIFEST) == 181` MUST be updated to `182` (matching how FS-041 Part 1 commit `2a7c013` updated them from `180` → `181`):
1. `tests/test_fs015_local_control_plane.py` — L130 (`181` → `182`)
2. `tests/test_fs026_part1_afk_foundation.py` — L1430 comment & L1432 (`181` → `182`)
3. `tests/test_fs026_part2_afk_factory_e2e.py` — L702 comment & L704 (`181` → `182`)
4. `tests/test_fs032_part1_manual_colab_launch.py` — L440 (`181` → `182`)
5. `tests/test_fs032_part2_engine_native_sizing.py` — L310 (`181` → `182`)
6. `tests/test_fs037_part1_image_studio_engine.py` — L1562 (`181` → `182`)
7. `tests/test_fs041_part1_voice_studio_contracts_and_store.py` — L1595 (`181` → `182`) AND **L1597** (`self.assertNotIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)` → `self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)`!)

### 5.4 New Verification Test Suite (`tests/test_fs041_part2_voice_studio_notebook_worker.py`)
Model after `tests/test_fs040_part1_comfyui_worker_and_store.py`'s `TestFS040ComfyUINotebookWorker`:
- Structural JSON/nbformat 4.5 check, `ast.parse()` on every code cell, `_assert_notebook_has_no_hardcoded_secrets()`, forbidden-pattern scan (zero `pip install voxcpm` without `--no-deps`, zero `load_denoiser=True`, zero `sft_12hz`, zero `cache_dir=` on `Qwen3TTSModel`, zero `flash-attn` build, zero `ngrok`/`cloudflared`/`modelscope`).
- Live stamping test calling `films_colab.build_configured_voice_studio_notebook_dict()` & `stage_voice_studio_colab_notebook()` against the REAL tracked `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (all 7 `@param` fields stamped cleanly without mutating disk).
- `PLATODOOM_NOTEBOOK_IMPORT_ONLY=1` execution of all code cells testing:
  - Cell 1 hardware tiers (CPU/<14.5 fail, NVMe<25 fail, T4 inference-only + LoRA reject, L4 24GB LoRA allowed, A100), `active.json` exact field schema (`gpu_vram_gib`, `gpu_tier`, `LIVE_VOICE_SESSION_STATES`), session fencing.
  - Cell 2 install command ordering (`qwen-tts==0.1.1` → `--no-deps OpenBMB/VoxCPM@300e4260`), EC-01 (`torch>=2.16`), EC-02 (`transformers!=4.57.3`), EC-03 (missing `seed`), EC-15 (missing `gcc` → `optimize=False` fallback).
  - Cell 3 `SingleResidencyModelManager` model unloading on L4/T4, `VoxCPM2Adapter` all 3 modes + prompt cache + EC-04/05/06/11/12 + LoRA hot-swap (`skipped == []`, `set_lora_enabled(False)`), `Qwen3TTSAdapter` VoiceDesign + Base ICL `.pt` persistence + EC-07/08/09/13 + T4 batch `<= 4`.
  - Cell 4 pre-clone audio hygiene ffmpeg pipeline & telemetry, unrounded MiniMax-H3 clip-duration gate (EC-14), `VoxCPM2` LoRA training pipeline (`sample_rate: 16000` lock, `< 0.50s` tail trim, `INSUFFICIENT_VRAM_FOR_LORA`, `INSUFFICIENT_LORA_AUDIO`, GCS upload + hot-swap verify).
  - Cell 5 real loopback HTTP GCS worker loop E2E paired with real `VoiceStudioGCSStore` (`create_job` → worker claim → `voice_design` → `lock_voice_from_job` → `voice_synthesize` → `voice_cleanup` → `voice_lora_train` → cancel → non-fatal CUDA OOM recovery → follow-up job succeeds → remote shutdown / idle timeout / soft limit / superseded exit → `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` parsed by `films_colab.parse_voice_studio_receipt_from_output()` + `unassign_fn` verified).
  - 182-entry lockstep manifest parity (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `compute_bundle_digest`).

