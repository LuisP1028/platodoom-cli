# Refined Specification (Auto-Bridged Stage 1 for FS-041 Part 3 Run `20261227T010723-965-0mjw`)

## Active FS-041 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3, Scoped Playwright x5 on Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T010723-965-0mjw/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261227T010723-965-0mjw/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 3 pytest API/UI suites, and live local Playwright browser verification).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261227T010723-965-0mjw` for human review and live Colab L4 end-to-end verification before merging to main.

## FS-041 PART 3 OF 3 Governance, Local Studio API, UI Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Keep the local Mac strictly lightweight (`<= 200 MiB` resident memory, `0` local ML model imports); enforce fail-fast HTTP `400`/`409` responses matching every FS-041 error code (`INVALID_VOXCPM_MODE_CONFLICT`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `INVALID_QWEN_LANGUAGE`, `INVALID_VOICE_DESIGN_INSTRUCT`, `MISSING_REF_TEXT_FOR_ICL`, `QWEN_SFT_PROHIBITED`, `DIALOGUE_EXCEEDS_CLIP_DURATION`, `INSUFFICIENT_LORA_AUDIO`).
- **STRICT PART 3 SCOPE ONLY (Builds on Merged Part 1 & Part 2):**
  - **IN SCOPE (`platodoom/films.py` + Part 3 verification suites):**
    1. **Loopback `/api/voice-studio/*` HTTP API Routes (`platodoom/films.py`):**
       - Inherit `127.0.0.1` loopback + session cookie + `X-Platodoom-CSRF` on all mutating routes.
       - `GET /api/voice-studio/status`: active Colab Voice Studio session state, GPU tier (`t4_fp16_infer_only` / `l4_bf16_lora` / `a100_bf16_full`), active engine, LoRA training availability, and queue summary.
       - `POST /api/voice-studio/session/boot` & `POST /api/voice-studio/session/shutdown`: launch/stop `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` via `films_colab.py` (with `idle_timeout_min` and `enable_lora_training` controls).
       - `GET /api/voice-studio/voices` & backward-compatible `GET /api/files?include_voices=1`: list BOTH legacy flat `refs/voices/*.wav` and structured `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json` (`origin`, `language`, `ref_text`, `has_lora`, `default_character_ref`, `cleanup_applied`, `duration_sec`).
       - `POST /api/voice-studio/jobs`, `GET /api/voice-studio/jobs`, `POST /api/voice-studio/jobs/<job_id>/cancel`: enqueue/poll/cancel `voice_design`, `voice_cleanup`, `voice_synthesize`, and `voice_lora_train` jobs via `VoiceStudioGCSStore`, validating all VoxCPM2 & Qwen3-TTS inputs fail-fast BEFORE writing to GCS.
       - `POST /api/voice-studio/voices/<voice_id>/lock`: promote a winning audition take (`1..4`) or cleaned recording into `refs/voices/<voice_id>/master_ref.wav` + `voice_meta.json`, optionally linking `default_character_ref` (`refs/people/<file>`).
       - Audio preview route streaming GCS WAV outputs cleanly for inline `<audio controls>` playback in the browser.
    2. **Utility-Only `Voice Studio` Tab & Cast Auto-Selection in `platodoom/films.py`:**
       - Top Colab Session Bar showing GPU tier, active engine, `Enable LoRA` toggle, Boot/Shutdown buttons.
       - **Create Voice from Text (Audition -> Lock):** Engine selector (`Qwen3-TTS 1.7B-VoiceDesign` | `VoxCPM2 Voice Design`), explicit 11-language dropdown (for Qwen3-TTS), `<= 500` char counter + Alibaba 5-part formula hint & `without laughing` helper, audition count (`1..4`), inline audio players for each take, and 1-click **Lock Voice to Character**.
       - **Clone & Clean Real Voice + Own-Voice LoRA:** Raw audio upload -> Colab audio hygiene cleanup job (`python-audio-separator` + `DeepFilterNet` + `FFmpeg`) -> editable verbatim `ref_text` -> optional **Train VoxCPM2 LoRA** panel (5–10 min clean clips, `>= 60s` client + server guard, clearly disabled with explanation on T4 `16 GiB`, zero Qwen3-TTS SFT option).
       - **Voice Line Synthesis & Clip-Duration Preview:** Select locked voice, choose **`VoxCPM2 Ultimate Cloning`** (default max likeness — hides/disables mood cue so `INVALID_VOXCPM_MODE_CONFLICT` cannot occur accidentally), **`VoxCPM2 Controllable Cloning`** (enables acting/mood cue `(whispering, faster)`), or **`Qwen3-TTS 1.7B-Base`** (hides/disables `instruct` with clear tooltip), plus target MiniMax-H3 clip window (`5s` / `10s` / `15s`) displaying live duration fit vs overflow warning.
       - **Default Character Voice Binding:** In `{Custom Clip Builder}`, when a character with a linked `default_character_ref` voice is attached, surface/pre-select that character's voice cleanly while still allowing operator per-clip override.
       - Preserve `Reference Library`, `Channels Studio`, and `Image Studio` tabs 100% untouched with zero regressions.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT re-architect `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, or `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`; do NOT edit `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..040*.mts`, `.sandcastle/scan-plan-implement-fs041-part{1,2}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` edits and Part 3 verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py` (`node --check`); write and run comprehensive `pytest` suites (`tests/test_fs041_part3_voice_studio_api_and_ui.py` covering all `/api/voice-studio/*` routes, CSRF enforcement, fail-fast HTTP 400 error codes, structured + legacy flat `refs/voices/` discovery, audition-to-lock flow, default character voice binding, clip-duration overflow response, and local Mac `< 200 MiB` zero-ML-import check); re-run `tests/test_fs041_part1_voice_studio_contracts_and_store.py`, `tests/test_fs041_part2_colab_voice_notebook.py`, and `tests/test_fs034_studio_declutter_and_previews.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): `Voice Studio` tab navigation, `Qwen3-TTS VoiceDesign` vs `VoxCPM2` mode switching, `<= 500` char counter, `Ultimate` vs `Controllable` vs `Qwen3-TTS Base` control guards, audition-to-lock UI, structured + flat voice cards, and untouched `Channels Studio` / `Image Studio` / `Reference Library` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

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
# Codebase & Dataflow Map — FS-041 Part 3 of 3 (Local `platodoom films` Voice Studio API, Backward-Compatible Voice Discovery, Utility-Only UI & Live Playwright Verification)

**Run ID:** `20261227T010723-965-0mjw`  
**Branch:** `agent/codebase-mapper-20261227T010723-965-0mjw`  
**Specification:** [functional_specification_041.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/functional_specification_041.md) (§1.1, §3.2–§3.4, §4.2–§4.3, §5.2–§5.3, §6–§8 local Studio/API/UI contracts ONLY)  
**Domain Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape, Merged Prerequisites & Entry Points

FS-041 Parts 1 and 2 are already merged on `main` (`a559a1a`). Part 3 wires the local `platodoom films` loopback HTTP control plane, backward-compatible structured/flat voice UX, 4th top-level `Voice Studio` tab UI (FS-034 utility-only density), CLI/REPL launch ergonomics, and live Playwright verification on top of those merged foundations **without re-architecting Part 1 or Part 2**.

### 1.1 Active In-Scope Modules & Entry Points

| File | Role | Current Status (Part 3 Baseline) |
|---|---|---|
| [platodoom/voice_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/voice_studio.py) (4,356 lines) | Merged Part 1 pure-stdlib Voice Studio domain engine, VoxCPM2 & Qwen3-TTS validators, LoRA dataset/YAML builders, MiniMax-H3 clip-duration gate, canonical `voice_meta.json` validator, and `VoiceStudioGCSStore`. | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** Already registered in `platodoom/bundle.py:182` and `bin/platodoom.mjs:170`. |
| [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/films_colab.py) (L5316–6515) | Merged Part 1 strictly isolated `films_voice_studio` notebook stamping (`@param` injection), local `0o600` + GCS staging, Drive launcher shell sync (`open_tab`), Selenium Auto-Run, receipt-first unassign parsing, and isolated stop/status controls. | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** |
| [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/channels.py) (L74–121, L1547–1811, L2585–2710, L9840–10100, L11251–11391) | Merged Part 1 structured + flat `refs/voices/` discovery (`ChannelGCSStore.list_reference_files(..., include_voices=True)`), `list_channel_assets()`, `_normalize_ref_dict()`, `clean_voice_label()`, and voice/audio upload limits (`MAX_VOICE_UPLOAD_BYTES=25 MiB`, `MAX_AUDIO_UPLOAD_BYTES=50 MiB`). | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** |
| [notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb) | Merged Part 2 dual-engine Colab GPU worker notebook (`openbmb/VoxCPM2` + `Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base}` + pre-clone audio hygiene + `VoxCPM2` LoRA training). Already listed in `bundle.py:197`, `bin/platodoom.mjs:185`, `package.json:29`. | **Complete (Part 2 — Reuse Only, Do Not Re-Architect).** |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/films.py) (24,690 lines) | Loopback `127.0.0.1` `FilmsLocalServer`, `FilmsRequestHandler`, mode registry (`CANONICAL_MODE_ORDER`, `FILMS_MODES_REGISTRY`), CLI (`run_films_cli`), and single-file embedded Studio HTML/CSS/JS SPA (`_render_studio_html`). | **Primary Part 3 Edit Target.** Zero `/api/voice-studio/*` routes, zero `VoiceStudioGCSStore` wiring, zero `Voice Studio` UI tab, and legacy voice UI/deletion gaps on structured `refs/voices/<voice_id>/master_ref.wav`. |
| [platodoom/session.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/session.py) (L7676–7835, L7921) | Interactive REPL `/films` slash command dispatcher and `/help` text. | **Secondary Part 3 Edit Target** (if adding `/films voice` shortcut mirroring `/films image`). |
| [platodoom/cli.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/cli.py) (L765–768, L864–872) | Top-level CLI delegates `platodoom films <args...>` directly to `platodoom.films.run_films_cli`. | **No edit needed** (automatically forwards `platodoom films voice` to `run_films_cli`). |
| [platodoom/gcs_storage.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/gcs_storage.py) (L54, L61, L3846) | `{GCS Single Source of Truth}` client (`FilmsGCSStore`) with `get_json`, `put_json`, `cas_update_json`, `put_bytes`, `get_bytes`, `open_range_stream`, `copy_or_move_object`, `list_objects`, `head_object`, `delete_object`. Already protects `refs/` and `voice_studio/`. | **No edit needed.** |

### 1.2 Runtime & Test Verification Environment (Empirically Verified)
- **Local Python (`python3`):** `/opt/homebrew/bin/python3` (does **not** have `playwright` installed; standard `unittest` + stdlib).
- **Playwright Python Environment:** `/opt/anaconda3/bin/python` (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) + `/opt/anaconda3/bin/playwright`.
- **Preinstalled Chromium Binaries:** `~/Library/Caches/ms-playwright/chromium_headless_shell-1260` and `chromium-1260` (and `1259`). See `_launch_playwright_chromium()` in [tests/test_fs039_part3_profile_ui_and_e2e.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs039_part3_profile_ui_and_e2e.py#L440-L454) for the proven cache-fallback launcher pattern.
- **Node V8 JS Verification:** `node --check` and `node -e` are available and used across `test_fs034`, `test_fs037_part2`, and `test_fs040_part2`.
- **Bundle Manifest Parity:** `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`) already include `platodoom/voice_studio.py` and `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in lockstep. No new Python source module needs to be created for Part 3 (keep all Part 3 API/UI additions inside `platodoom/films.py` and optionally `platodoom/session.py` to preserve 182-entry manifest parity without churn).

---

## 2. End-to-End Runtime Dataflow & Storage Architecture

### 2.1 Loopback Server Security & Session Flow (`platodoom/films.py`)
1. **Launch & Deep-Link Handshake (`GET /launch`, L21398–21431):**
   - Server binds strictly to `127.0.0.1:<port>` (`FilmsLocalServer`, L20467).
   - `build_launch_url(workspace=..., channel_id=...)` (L21143) generates `http://127.0.0.1:<port>/launch?token=<256-bit>` (with `?workspace=image&token=...` for Image Studio).
   - `GET /launch` validates `Host` (`127.0.0.1:<port>` or `localhost:<port>`) and constant-time `bootstrap_token`, sets `Set-Cookie: platodoom_films_sid=<token>; HttpOnly; SameSite=Strict; Path=/`, and redirects `302` to `/` (or `/?workspace=image`).
   - `GET /auth/callback` (L21434–21463) preserves `return_ws` across Google OAuth Drive launcher sign-in.
2. **Studio Root & CSP (`GET /`, L21466–21473):**
   - Renders `_render_studio_html(owner.csrf_token, owner.port)` with embedded `CSRF_TOKEN` and CSP `default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; frame-ancestors 'none'`. (`media-src 'self' blob: data:` already supports `<audio>` playback from `/api/voice-studio/media` and `/api/files/<id>/media`!)
3. **API Security Guard (`_guard_api`, L21361–21390):**
   - Applies uniformly to ALL `/api/*` routes (L21479–21482):
     - `Host` must match `127.0.0.1:<port>` or `localhost:<port>` (`403 FORBIDDEN_HOST`).
     - `Origin` (if present) must match `http://127.0.0.1:<port>` or `http://localhost:<port>` (`403 FORBIDDEN_ORIGIN`).
     - `Sec-Fetch-Site` (if present) must be `same-origin` or `none` (`403 FORBIDDEN_CROSS_SITE`).
     - `Cookie` must contain valid `platodoom_films_sid` (`403 SESSION_REQUIRED`).
     - All mutating methods (`method not in ("GET", "HEAD")` — i.e., `POST`, `PUT`, `PATCH`, `DELETE`) MUST supply matching `X-Platodoom-CSRF` (`403 CSRF_MISMATCH`).
   - Note: `FilmsRequestHandler` ALREADY dispatches `do_GET`, `do_HEAD`, `do_POST`, `do_PUT`, `do_PATCH`, and `do_DELETE` (L24029–24045).

### 2.2 GCS Control Plane (`voice_studio/`) & Colab Worker Protocol
All Voice Studio state flows through `{GCS Single Source of Truth}` (`gs://<bucket>/`) with zero local tunnels:

```text
gs://<bucket>/
├── voice_studio/
│   ├── session/active.json             # Worker heartbeat (OCC CAS fenced; stale > 45s)
│   ├── session/control.json            # Operator remote shutdown signal (`action: "shutdown"`)
│   ├── launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb
│   ├── uploads/<upload_id>/<file>      # Raw uploaded voice recordings (`clone_ref`/`lora_clip`/`long_raw_for_slicing`)
│   ├── inbox/<job_id>.json             # Ascending UTC-sortable FIFO pointer (written AFTER job.json)
│   └── jobs/<job_id>/
│       ├── job.json                    # Authoritative job state, validated params, progress, outputs[], timings, error
│       └── outputs/
│           ├── take_00.wav ...         # VoxCPM2 (48kHz) / Qwen3-TTS (24kHz) takes
│           ├── qwen_prompt_{1b7,0b6}.pt# Optional cached Qwen3-TTS Base List[VoiceClonePromptItem]
│           ├── cleaned.wav             # Audio hygiene output (+ audio_metrics)
│           └── lora/                   # VoxCPM2 LoRA adapter + lora_preview.wav
│               ├── lora_weights.safetensors
│               └── lora_config.json
└── refs/voices/
    ├── <legacy_flat>.{wav,mp3,m4a,flac,ogg}  # 100% preserved legacy flat voice refs
    └── <voice_id>/                           # Canonical FS-041 structured voice folder
        ├── master_ref.wav                    # Written FIRST (48kHz or 24kHz mono PCM WAV)
        ├── voice_meta.json                   # Written LAST (15 canonical fields)
        ├── raw_upload.<ext>                  # Optional untouched original recording
        ├── qwen_prompt_{1b7,0b6}.pt          # Optional cached Qwen3-TTS prompt
        └── lora/
            ├── lora_weights.safetensors
            └── lora_config.json
```

**Notebook Worker `outputs[]` Contract (Verified in `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` Cell 5):**
Each entry in `job.json["outputs"]` contains:
- Common fields: `index`, `filename`, `gcs_object_path`, `gcs_uri`, `mime_type` (`"audio/wav"`), `size_bytes`, `sample_rate` (`48000` or `24000`), `channels` (`1`), `duration_sec`, `ref_text`, `language`.
- Mode-specific optional fields: `seed` (VoxCPM2), `qwen_prompt_gcs_path` + `qwen_prompt_model_size` (Qwen3-TTS Base), `cleanup_applied` + `audio_metrics` (`measured_lufs`, `measured_true_peak_dbfs`, `measured_lead_in_ms`, `measured_trailing_silence_sec`, `highpass_hz`) (`voice_cleanup`), `lora_weights_gcs_path` + `lora_config_gcs_path` + `hot_swap_verified` + `best_val_loss` + `steps_completed` (`voice_lora_train`).
- Session states emitted by worker (`LIVE_VOICE_SESSION_STATES`): `"booting"`, `"installing_deps"`, `"downloading_models"`, `"loading_model"`, `"ready"`, `"synthesizing"`, `"cleaning_audio"`, `"training_lora"`, `"shutting_down"`; terminal: `"offline"`, `"error"`.
- Heartbeat fields: `session_id`, `state`, `gpu_name`, `gpu_vram_gib`, `gpu_tier`, `active_engine` (`"voxcpm2"`, `"qwen3_tts_voice_design"`, `"qwen3_tts_base"`, etc.), `active_job_id`, `details`, `started_at`, `updated_at`.

### 2.3 Backward-Compatible Voice Library Discovery Flow
1. `GET /api/files?include_voices=1` (`platodoom/films.py:21739`) -> `ChannelGCSStore.list_reference_files(..., include_voices=True)` (`platodoom/channels.py:9921`).
2. `GET /api/channels/<cid>` (`platodoom/films.py:21922`) -> `ChannelGCSStore.list_channel_assets(cid)` (`platodoom/channels.py:11310`) -> calls `list_reference_files(..., include_voices=True)` and returns `voices: [...]`.
3. `VoiceStudioGCSStore.list_voices()` (`platodoom/voice_studio.py:4187`) -> delegates to the exact same `ChannelGCSStore.list_reference_files(category="voices", include_voices=True, include_asset_subfolders=False)`.
4. **Returned Voice Item Schema (Already Produced by `channels.py:9861–9913`):**
   - **Flat legacy voice (`refs/voices/narrator.wav`):** `{id, object_path, gcs_uri, generation, name: "narrator.wav", category: "voices", kind: "voice", media_kind: "audio", format: "WAV", structured: false, voice_label: "narrator", duration_sec, sample_rate, size_bytes, mime_type, media_url: "/api/files/<id>/media?v=...", web_view_link, modified_time}`.
   - **Structured FS-041 voice (`refs/voices/gravelly_knight/master_ref.wav`):** All fields above (`name: "master_ref.wav"`, `object_path: "refs/voices/gravelly_knight/master_ref.wav"`, `media_url: "/api/files/<id>/media?v=..."`) **PLUS**: `structured: true`, `voice_id: "gravelly_knight"`, `display_name: "Gravelly Knight"`, `voice_label: "Gravelly Knight"`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `meta_object_path`, `raw_upload_object_path`, `qwen_prompt_object_path`, `created_at`, `updated_at`. Sidecars (`voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`) are automatically excluded from the voice list with **zero `head_object()` calls**.

---

## 3. Existing Modules & Functions to Reuse (Strict Boundary Preservation)

Downstream planners and implementers MUST directly call these existing exports rather than writing shadow validators, duplicate GCS calls, or parallel Colab launch state:

### 3.1 `platodoom/voice_studio.py`
- **Store Class:** `VoiceStudioGCSStore(gcs=None, *, config=None, env=None, now_fn=None)` (L3060)
  - `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` (L3170) — handles unconfigured GCS cleanly (`configured=False, state="offline"`), computes `45s` staleness, reconciles `WORKER_LOST` jobs, merges isolated `films_voice_studio` Auto-Run + Drive auth status.
  - `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]` (L3348).
  - `request_shutdown(*, session_id=None, stop_autorun=False) -> Dict[str, Any]` (L3379).
  - `upload_raw_voice_audio(data: bytes, filename: str, *, purpose: str = "clone_ref") -> Dict[str, Any]` (L3430) — `purpose` in `("clone_ref", "lora_clip", "long_raw_for_slicing")`.
  - `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` (L3520) — auto-hydrates `ref_text`/`prompt_text` from `voice_meta.json` when `voice_id` is passed, validates all contracts fail-fast, checks GCS refs via `head_object()`, writes `job.json` then `inbox/<job_id>.json`.
  - `get_job(job_id: str) -> Dict[str, Any]` (L3749), `list_jobs(*, limit: int = 50) -> Dict[str, Any]` (L3758), `cancel_job(job_id: str) -> Dict[str, Any]` (L3795), `delete_job(job_id: str) -> Dict[str, Any]` (L3850).
  - `lock_voice_from_job(job_id: str, *, voice_id: str, display_name: str, output_index: int = 0, ref_text: Optional[str] = None, language: Optional[str] = None, default_character_ref: Optional[str] = None, raw_upload_gcs_path: Optional[str] = None, overwrite: bool = False) -> Dict[str, Any]` (L3893).
  - `save_structured_voice(...) -> Dict[str, Any]` (L4080).
  - `list_voices() -> Dict[str, Any]` (L4187), `get_voice(voice_id_or_path: str) -> Dict[str, Any]` (L4208), `update_voice_meta(voice_id: str, updates: Mapping[str, Any]) -> Dict[str, Any]` (L4225), `delete_voice(voice_id_or_path: str) -> Dict[str, Any]` (L4269).
  - `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` (L4348).
- **Pure Validators & Helpers:**
  - `validate_voice_studio_job_request(payload)` (L2404) — unified validator accepting canonical `(job_type, engine, synthesis_mode)` and compound aliases, unconditionally blocking Qwen SFT (`QWEN_SFT_PROHIBITED`).
  - `validate_voxcpm2_request(payload)` (L933), `sanitize_voxcpm_control(control)` (L702), `format_voxcpm_wire_text(mode, target_text, control)` (L720), `lint_voxcpm_inline_tags(text)` (L776), `chunk_dialogue_sentences(text, *, max_sentences=3)` (L890).
  - `validate_qwen3_voice_design_request(payload)` (L1930), `validate_qwen3_base_clone_request(payload)` (L2061), `normalize_qwen_language(language)` (L1812).
  - `validate_voice_cleanup_request(payload)` (L2254), `validate_voxcpm2_lora_dataset(...)` (L1440), `build_voxcpm2_lora_config(payload)` (L1613).
  - `validate_voice_meta(meta, *, require_timestamps=False)` (L2615), `measure_wav_duration_exact(...)` (L2855), `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (L2968).
  - `validate_voice_id(voice_id)` (L356), `validate_voice_job_id(job_id)` (L336), `validate_voice_media_proxy_path(object_path)` (L391).
  - Constants: `VOXCPM2_INLINE_TAGS`, `QWEN3_TTS_LANGUAGES`, `MINIMAX_H3_CLIP_TIERS`, `VALID_UPLOAD_PURPOSES`, `VOICE_LAUNCHERS_PREFIX`, `VOICE_LIBRARY_PREFIX`.

### 3.2 `platodoom/films_colab.py`
- `VOICE_STUDIO_NOTEBOOK_NAME`, `VOICE_STUDIO_BACKING_NOTEBOOK`, `VOICE_STUDIO_GCS_LAUNCHER_PATH` (L5319–5322).
- `resolve_staged_voice_studio_notebook_path(filename=VOICE_STUDIO_NOTEBOOK_NAME, *, env=None) -> Path` (L5518) — validates filename safely and resolves `<PLATODOOM_HOME>/staged_notebooks/voice_studio/<filename>`.
- `stop_voice_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]` (L5768) — isolated teardown for `FilmsLocalServer.stop()` and `POST /api/voice-studio/session/shutdown` (`stop_autorun_only=True`).
- `get_voice_studio_colab_autorun_status() -> Dict[str, Any]` (L5753).
- `launch_voice_studio_on_colab(...)` (L6293) and `stage_voice_studio_colab_notebook(...)` (L5583) — already invoked internally by `VoiceStudioGCSStore.boot_session()`.

### 3.3 `platodoom/films.py` Existing Helpers to Mirror & Reuse
- `_stream_upload_to_temp_files(...)` (bounded streaming multipart/raw upload to `0o600` temp files).
- `_infer_mime_from_bytes(data, fallback)` (L1898–1915) — **already detects WAV, FLAC, OGG, M4A (`ftyp`), MP3 (`ID3`/frame sync)**!
- `FilmsLocalServer._stream_gcs_media_to_handler(...)` (L21029) — reference for HTTP `206 Partial Content` / `Range` streaming headers (`Accept-Ranges: bytes`, `Content-Range`, `X-Content-Type-Options: nosniff`).
- `_build_image_studio_media_url` & `_enrich_image_studio_job` (L20441–20464) — exact pattern to mirror for `_build_voice_studio_media_url` & `_enrich_voice_studio_job` & `_enrich_voice_studio_voice`.
- `MAX_AUDIO_UPLOAD_BYTES` (`50 MiB`) & `MAX_AUDIO_UPLOAD_BODY_BYTES` (`52 MiB`) in `platodoom/channels.py:74–75` (and `MAX_VOICE_UPLOAD_BYTES=25 MiB`, `MAX_VOICE_UPLOAD_BODY_BYTES=27 MiB` in `platodoom/channels.py:76–77` / `films.py:60,72`).
- Existing JS helpers in `_render_studio_html`: `apiFetch` (auto-injects `X-Platodoom-CSRF`), `showAlert` / `clearAlert`, `openColabTabWithFallback`, `beginGoogleSignIn`, `isGcsReady`, `loadLibrary`, `fmtBytes`, `fmtDate`, `setStudioWorkspace`.

---

## 4. Required Code Edits, Additions & Callers (Part 3 Gap Analysis)

### 4.1 `platodoom/films.py` — Backend Server, Mode Registry, CLI & `/api/voice-studio/*` Routes

1. **Mode Registry, Launch Deep-Linking & CLI (`platodoom/films.py`):**
   - `CANONICAL_MODE_ORDER` (L114) & `FILMS_MODES_REGISTRY` (L116–198): Add `"voice"` entry (`command: "/films voice"`, `cli_command: "platodoom films voice"`, `backing_notebook: "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `notebook_name: "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `workflow_engine`, `sampling_profile`, `active_adapter_stack: []`, `required_inputs`, `sam_verification_required: False`).
   - `format_films_modes_text()` (L665–668): Mention `/films voice` / `platodoom films voice`.
   - `FilmsLocalServer.build_launch_url()` (L21143–21156): Support `ws == "voice"` -> `?workspace=voice&token=...` (parallel to `ws == "image"`).
   - `FilmsLocalServer.get_status_payload()` (L21217): Add `"voice_studio_notebook": "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`.
   - `GET /launch` (L21409–21426) & `GET /auth/callback` (L21442–21457): Preserve `workspace=voice` (and `return_ws == "voice"`) on redirect.
   - `format_films_status_text()` (L24321) & `run_films_cli()` (L24365–24625): Handle `action == "voice"` -> `target_workspace = "voice"`.

2. **`FilmsLocalServer` Store & Lifecycle Wiring (`platodoom/films.py`):**
   - `__init__()` (L20477–20525): Add optional dependency injection kwargs `voice_studio_worker_fn: Optional[Callable[..., Any]] = None` and `voice_studio_now_fn: Optional[Callable[[], float]] = None`, plus `self._voice_studio_store: Any = None`.
   - `_reset_gcs_clients()` (L20602–20606): Also reset `self._voice_studio_store = None`.
   - `_get_voice_studio_store()` (mirroring `_get_image_studio_store()`, L20608–20618): Lazy-import `VoiceStudioGCSStore` from `platodoom.voice_studio` (preserves `<= 500 ms` cold boot and `<= 200 MiB` RAM ceiling).
   - `stop()` (L20554–20560): Also invoke `stop_voice_studio_colab_autorun(wait_sec=0.5)` from `platodoom.films_colab`.
   - Helper functions (mirroring L20441–20464):
     - `_build_voice_studio_media_url(gcs_object_path: str, *, download: bool = False) -> str` -> `/api/voice-studio/media?path=<quoted>[&download=1]`.
     - `_enrich_voice_studio_job(job_doc: Mapping[str, Any]) -> Dict[str, Any]` -> attaches `preview_url` / `download_url` to each `outputs[]` entry (and `params.reference_wav_path` / `params.source_gcs_path` if present) without mutating source.
     - `_enrich_voice_studio_voice(voice_doc: Mapping[str, Any]) -> Dict[str, Any]` -> ensures `preview_url` / `download_url` (and existing `media_url`) on listed voices.

3. **Loopback `/api/voice-studio/*` Routes inside `FilmsRequestHandler._dispatch` (mirroring `/api/image-studio/*` at L23552–23996):**
   All routes automatically inherit `_guard_api(require_csrf=method not in ("GET", "HEAD"))`:
   - `GET /api/voice-studio/status`: Calls `owner._get_voice_studio_store().get_session_status(reconcile_stale_jobs=True)`. Returns clean `200` (`configured: false, state: "offline"`) when GCS is unconfigured. Surfaces top-level `active_engine`, `gpu_tier`, `gpu_name`, `gpu_vram_gib` from `session` if present, plus static contract metadata (`voxcpm2_inline_tags`, `qwen3_languages`, `minimax_clip_tiers`) if useful for UI hydration.
   - `POST /api/voice-studio/validate` (and/or `/lint`): Pure local side-effect-free validation (zero GCS writes/RTTs):
     - Validates job requests via `validate_voice_studio_job_request()` (enforcing `INVALID_VOXCPM_MODE_CONFLICT`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `QWEN_SFT_PROHIBITED`, `INVALID_QWEN_LANGUAGE`, `INVALID_VOICE_DESIGN_INSTRUCT`, `INVALID_VOXCPM_INLINE_TAG`, `VOXCPM_NORMALIZE_UNSAFE`, etc.), and if `audio_duration_sec` + `target_clip_duration_sec`/`target_num_frames` are passed, runs `validate_dialogue_clip_duration()` (`DIALOGUE_EXCEEDS_CLIP_DURATION`).
   - `POST /api/voice-studio/session/boot`: Validates `mode` (`"open_tab"` / `"autorun"`), `idle_timeout_min` (`5..180`), `session_soft_limit_sec` (`60..86400`), `enable_lora_training` (`bool`), `voxcpm_optimize` (`bool`), `headless` (`bool`), delegates to `owner._get_voice_studio_store().boot_session(..., worker_fn=owner._voice_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)`.
   - `POST /api/voice-studio/session/shutdown`: Mirrors `/api/image-studio/session/shutdown` — supports `stop_autorun_only=True` (calls `stop_voice_studio_colab_autorun(wait_sec=1.0)`), or calls `store.request_shutdown(session_id=..., stop_autorun=...)`.
   - `POST /api/voice-studio/uploads`: Streams multipart or raw audio via `_stream_upload_to_temp_files(...)`. **Critical size-limit nuance:** Read `purpose` (multipart field, `X-Platodoom-Purpose` header, or `query.get("purpose")`, default `"clone_ref"`). When `purpose == "long_raw_for_slicing"`, allow up to `MAX_AUDIO_UPLOAD_BYTES` (`50 MiB`) / `MAX_AUDIO_UPLOAD_BODY_BYTES` (`52 MiB`); for `"clone_ref"` / `"lora_clip"`, cap at `MAX_VOICE_UPLOAD_BYTES` (`25 MiB`) / `MAX_VOICE_UPLOAD_BODY_BYTES` (`27 MiB`). Delegates to `store.upload_raw_voice_audio(raw_bytes, filename, purpose=purpose)` and attaches `preview_url` + `download_url`.
   - `GET /api/voice-studio/jobs`: Parses/validates `limit` (`1..200`, default `50`). When GCS is unconfigured, returns clean `200 {ok: True, configured: False, jobs: [], count: 0, limit: eff_limit}`. Otherwise delegates to `store.list_jobs(limit=eff_limit)` and enriches jobs.
   - `POST /api/voice-studio/jobs`: Delegates to `store.create_job(body)` (which hydrates `ref_text` from `voice_meta.json` when `voice_id` is passed, runs all Part 1 validators fail-fast with zero GCS writes on failure, verifies GCS refs, and commits `job.json` -> `inbox/<job_id>.json`), enriches returned `job`.
   - `GET /api/voice-studio/jobs/<job_id>` & `DELETE /api/voice-studio/jobs/<job_id>`: Calls `store.get_job(jid)` / `store.delete_job(jid)` (ensuring HTTP/1.1 body drain on optional `DELETE` body, matching L23937).
   - `POST /api/voice-studio/jobs/<job_id>/cancel`: Calls `self._read_json_body()` (preserves keep-alive socket!) and `store.cancel_job(jid)`.
   - `POST /api/voice-studio/jobs/<job_id>/lock-voice` (consider accepting `/promote` alias or locking exact route name in spec/plan): Delegates to `store.lock_voice_from_job(jid, voice_id=..., display_name=..., output_index=..., ref_text=..., language=..., default_character_ref=..., raw_upload_gcs_path=..., overwrite=...)`, attaches `preview_url`, `media_url` (using `encode_object_id(master_ref_object_path)`), and `download_url`.
   - `GET /api/voice-studio/voices`: Returns clean `200 {ok: True, configured: False, voices: [], count: 0, structured_count: 0, flat_count: 0}` if unconfigured; otherwise delegates to `store.list_voices()` and enriches each voice with `preview_url` / `download_url`.
   - `GET /api/voice-studio/voices/<voice_id>`, `PATCH /api/voice-studio/voices/<voice_id>`, `DELETE /api/voice-studio/voices/<voice_id>`: Delegates to `store.get_voice()`, `store.update_voice_meta()`, `store.delete_voice()` (note: handle `voice_id` slug and URL-encoded `refs/voices/...` paths cleanly; `PATCH` updates `display_name`, `ref_text`, `language`, `design_instruct`, `default_character_ref`, etc. via OCC CAS!).
   - `GET|HEAD /api/voice-studio/media?path=...`: Strictly validates via `validate_voice_media_proxy_path(raw_path)` (400 `INVALID_MEDIA_PATH` on traversal, 403 `FORBIDDEN_MEDIA_PATH` outside `voice_studio/` and `refs/voices/`). Supports **HTTP `206 Partial Content` Range seeking** (important for HTML5 `<audio controls>` scrubbing!) either by streaming via `gcs.open_range_stream` after `validate_voice_media_proxy_path` OR slicing bytes from `store.read_media_bytes()` with `Accept-Ranges: bytes`, `Content-Range`, `206`/`416` handling, audio MIME detection via `_infer_mime_from_bytes(raw_bytes, "audio/wav")`, `Cache-Control`, and optional `download=1` `Content-Disposition: attachment`.
   - `GET|HEAD /api/voice-studio/notebook/<filename>`: Mirrors `/api/image-studio/notebook/<filename>` (L23962–23996) using `resolve_staged_voice_studio_notebook_path(fname, env=owner.env)` with GCS fallback `voice_studio/launchers/<fname>`.

4. **Critical Existing-Endpoint Bug / Gap for Structured Voices (`platodoom/films.py`):**
   - `FilmsLocalServer._delete_gcs_reference(encoded_id)` (L21134–21141): Currently executes `self._get_gcs_store().delete_object(obj_path, ignore_missing=True)` on a single object only! When a user clicks **Delete** on a structured voice (`refs/voices/<voice_id>/master_ref.wav`) from **Reference Library -> Voices** or the **Channel Voice Rail**, deleting only `master_ref.wav` orphans `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, and `lora/*` in GCS.
   - **Required Fix:** Detect structured voice master paths (`^refs/voices/([a-z0-9][a-z0-9_-]{1,63})/master_ref\.wav$`) inside `_delete_gcs_reference()` and delegate to `self._get_voice_studio_store().delete_voice(obj_path)` so all folder artifacts are deleted in reverse-topological order (`voice_meta.json` -> sidecars -> `master_ref.wav`) while preserving existing single-object deletion for legacy flat `refs/voices/*.<ext>` and all other categories.

### 4.2 `platodoom/films.py` — Frontend Studio UI (`_render_studio_html`)

1. **Top-Level Workspace Tab Bar (`L5985–5994`) & Workspace Switcher (`setStudioWorkspace`, `L10216–10250`):**
   - Add 4th tab button `id="wsTabVoiceStudio"` (`data-ws="voice"`, `role="tab"`, text `"Voice Studio"`) beside `Reference Library`, `Channels Studio`, and `Image Studio`.
   - Add `<section id="voiceStudioView" ... style="display:none;flex-direction:column;gap:14px;">` immediately after `#imageStudioView` (around L7336).
   - Update `setStudioWorkspace(mode)` to handle `"voice"` / `"voice_studio"`, toggle `#voiceStudioView` + `#wsTabVoiceStudio`, call `enterVoiceStudioWorkspace()` when active, and call `pauseVoiceStudioPolling()` when leaving (mirroring Image Studio polling lifecycle).
   - Update boot URL deep-link logic (L20058–20077) to recognize `?workspace=voice` (and preserve `/?workspace=voice` in `cleanUrlAfterNotice`).

2. **Utility-Only `Voice Studio` Tab UI (FS-034 Utility-Only Density — Zero Decorative Bloat):**
   - **Session Bar (`#vocSessionBar`):** Live status pill (`Offline` / `Booting` / `Installing Deps` / `Downloading Models` / `Loading Model` / `Ready` / `Synthesizing` / `Cleaning Audio` / `Training LoRA` / `Stale`), GPU tier/VRAM/engine summary, `Idle Auto-Off` (`5m..180m`), `LoRA Training` checkbox (`enable_lora_training`), `VoxCPM Optimize` checkbox (`voxcpm_optimize`), `Boot & Open in Colab`, `Boot & Auto-Run`, `Download .ipynb`, `Open Colab Tab`, `Stop Auto-Run Browser`, `Shut Down GPU`.
   - **Workflow Switcher (compact segmented tabs matching FS-034 density):**
     - **Design Voice (Audition -> Lock):** Engine selector (`VoxCPM2 · 48 kHz` vs `Qwen3-TTS 1.7B-VoiceDesign · 24 kHz`), voice description textarea (`control` / `instruct` with live char count `<= 500` for Qwen3, live lint warnings for vague terms / missing `"without laughing"` / celebrity names / VoxCPM2 `()` stripping), audition script textarea, 11-language selector (Qwen3), audition takes (`1..4`), seed, VoxCPM2 inline non-verbal tag insert chips (exact 11 tags), advanced VoxCPM2 params (`cfg_value`, `inference_timesteps`), optional MiniMax-H3 clip duration gate (`None` / `5s (124f)` / `10s (243f)` / `15s (362f)`), Submit button.
     - **Clone & Speak (Dialogue Synthesis):** Locked Voice selector (populated from structured + flat `refs/voices/`, showing `display_name`, origin badge, sample rate, LoRA badge, and pre-filling `ref_text` & `language`), mode selector (`VoxCPM2 Ultimate Clone` [default], `VoxCPM2 Controllable Clone`, `Qwen3-TTS 1.7B-Base ICL`), delivery/mood cue input **strictly enabled ONLY in `VoxCPM2 Controllable Clone`** (disabled with clear inline explanation in Ultimate Clone and Qwen Base to prevent `INVALID_VOXCPM_MODE_CONFLICT` / `QWEN_BASE_INSTRUCT_UNSUPPORTED`), LoRA enable toggle when selected voice has `has_lora`, optional `x_vector_only_mode` opt-in warning for Qwen Base, MiniMax-H3 clip duration gate selector, Submit button.
     - **Audio Cleanup & Own-Voice LoRA:** Raw audio upload zone (`POST /api/voice-studio/uploads`, supports `clone_ref` / `lora_clip` / `long_raw_for_slicing`), **Clean Audio** job trigger (`voice_cleanup` — dereverb + DeepFilterNet + FFmpeg mastering `-18..-16 LUFS`, `<0.5s` trailing silence) with preview + Lock-to-Library, and **VoxCPM2 LoRA Fine-Tune** form (multi-clip upload/manifest rows with sentence-cased transcript inputs, total duration counter enforcing `>= 60s`, target `voice_id`, epochs/steps/rank `r`, strictly `VoxCPM2` with `sample_rate: 16000` — zero Qwen SFT option).
   - **Right Column — Active Job Progress, Output Takes & Voice Library:**
     - Live job queue/history list with `<audio controls>` players, measured duration + sample rate + seed/metrics pills, `Cancel` / `Delete` actions, `Download WAV`, and **`Lock Voice to Library`** modal (`voice_id` slug, `display_name`, verbatim `ref_text`, `language`, optional `default_character_ref` picker populated from `refs/people/`, `overwrite` toggle -> `POST /api/voice-studio/jobs/<id>/lock-voice`).
     - Compact Voice Library list (showing both structured and legacy flat voices, inline `<audio controls>`, edit `display_name`/`ref_text`/`default_character_ref` via `PATCH /api/voice-studio/voices/<id>`, delete via `DELETE /api/voice-studio/voices/<id>`).

3. **Backward-Compatible Structured/Flat Voice UI Updates in Existing Tabs (`platodoom/films.py`):**
   - **Reference Library -> `Voices` Tab (`renderLibrary()`, L7966–8095):**
     - Currently displays `item.name` (`"master_ref.wav"` for structured voices!) and `@master_ref`.
     - Update to display `const voiceTitle = item.display_name || item.voice_label || item.name;` and `const mentionSlug = item.voice_id || String(item.name || "").replace(/\.[^.]+$/, "");`, plus compact metadata chips for structured voices (`item.origin`, `item.sample_rate` e.g. `48 kHz`/`24 kHz`, `item.language`, `LoRA` badge if `item.has_lora`, linked character filename if `item.default_character_ref`, truncated `ref_text` tooltip/preview). Legacy flat voices render cleanly with zero breakage.
   - **`{Custom Clip Builder}` `<Voice>` Picker (`renderCustomClipComposer()`, L10659–10825):**
     - Line 10664 (`<Voice N>` selected pill): Prefer `ar.display_name || ar.voice_label || ar.name` instead of `ar.name || ar.voice_label` so structured voices do not render as `master_ref.wav`.
     - Line 10772 (picker chip label): Prefer `it.display_name || it.voice_label || it.name` (plus optional `LoRA` indicator).
     - Line 10778–10795 (voice chip click payload): Propagate `voice_id: it.voice_id || null`, `display_name: it.display_name || null`, `structured: Boolean(it.structured)`, `language: it.language || "English"`, `ref_text: it.ref_text || ""`, `has_lora: Boolean(it.has_lora)`, `default_character_ref: it.default_character_ref || null`.
     - Line 10796–10822 (person chip click): **FS-041 §5.2 `default_character_ref` Auto-Selection:** When adding a `person` ref (`it._ccKind === "person"` and `it.object_path`), check `(kcState.voices || [])` for a voice whose `default_character_ref === it.object_path`. If found, not already attached, and adding it fits within `<= 3` voices, `<= 15.25s` combined voice duration, and `<= 12` total refs, automatically attach it to `cc.voiceRefs` bound to that person (while still letting the operator click `×` to remove or override per clip!).
   - **Channels Studio Voice Rail (`renderKcVoices()`, L12047–12200), Draft Clip Attach (`renderKcDraft()`, L14551–14748), & `collectKcDraftAssets()` (L15324–15375):**
     - Replace raw `voice.name` / `vr.drive_name` / `v.name` display labels with `display_name || voice_label || name` and mention `@voice_id` for structured voices.
     - Default `language` to `v.language || "English"` instead of hardcoding `"English"`, and preserve `voice_id` / `object_path` / `gcs_uri` when attaching voices to draft clips (note L14738 currently omits `object_path` and `gcs_uri` on attached clip voice objects — include them!).

### 4.3 `platodoom/session.py` — REPL `/films voice` & `/help`
- Line 7703 (`handle_slash_command` for `cmd == "/films"`): Add `elif low_t == "voice": films_action = "voice"` and at L7807 `elif films_action == "voice": target_workspace = "voice"`.
- Line 7921 (`/help` text): Update `/films [open|swap|image|status|stop|modes]` -> `/films [open|swap|image|voice|status|stop|modes]`.

### 4.4 Regression Pins & Existing Test Consumers to Account For
These existing test assertions touch shared registries/UI touched by Part 3 and MUST be checked/updated cleanly:

| Test File | Exact Pin / Line | Impact in Part 3 |
|---|---|---|
| [tests/test_fs037_part2_films_api_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs037_part2_films_api_and_ui.py#L117-L185) | `L117`: `assertEqual(CANONICAL_MODE_ORDER, ("default", "swap", "image"))`<br>`L122`: `assertEqual(mode_names, ["default", "swap", "image"])`<br>`L182`: `assertIn("/films [open|swap|image|status|stop|modes]", help_res["output"])` | If `"voice"` is added to `CANONICAL_MODE_ORDER` and `/help`, update these three assertions cleanly in the same commit (or keep all existing `image` checks intact). |
| [tests/test_fs034_studio_declutter_and_previews.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs034_studio_declutter_and_previews.py#L346-L420) | Asserts single `<script>`, `node --check`, and 0 occurrences of 60+ banned clutter strings (e.g. `"PNG · JPEG · WebP"`, `"<footer"`, `"Target GCS Path:"`, `"Loopback Isolated"`). | New `Voice Studio` HTML/JS MUST pass `test_fs034` with zero banned strings and a single syntactically valid `<script>`. |
| [tests/test_fs040_part2_prompt_compiler_api_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs040_part2_prompt_compiler_api_and_ui.py#L1052-L1060) | Asserts `platodoom/bundle.py` == `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` parity. | Preserved automatically if no new untracked Python modules are added outside `platodoom/films.py` & `platodoom/session.py`. |
| [tests/test_fs041_part1_voice_studio_contracts_and_store.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs041_part1_voice_studio_contracts_and_store.py) & [tests/test_fs041_part2_colab_voice_notebook.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs041_part2_colab_voice_notebook.py) | Full Part 1 & Part 2 verification suites + reusable `_make_wav_bytes()` & linearizable loopback Fake GCS HTTP server fixture. | Reuse `_make_wav_bytes` / fake GCS harness patterns in the new Part 3 test + Playwright E2E suite; zero regression on Parts 1 & 2. |

---

## 5. Out-of-Scope Boundaries Verified & Skipped
Per Discovery Scope Override (`blackboard seq=#1`), the following subsystems are explicitly out of scope for Part 3 and were **not** modified or targeted:
- `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (frozen Part 1 & Part 2 implementations — reuse only).
- `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`.

