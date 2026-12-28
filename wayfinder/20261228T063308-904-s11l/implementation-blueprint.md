# Implementation Blueprint (Auto-Bridged Stage 2 for FS-046 Part 3 Run `20261228T063308-904-s11l`)

## FS-046 PART 3 OF 3 Governance, ComfyUI Voice Swap & Hard Audio Lock Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). ZERO custom handrolled audio DSP filters or DiT sampler forks—wire exclusively from verified upstream ComfyUI core and community node packs (`diodiogod/TTS-Audio-Suite`, proven ComfyUI reverb/EQ, stock `AudioMerge`, stock `SetLatentNoiseMask`/`LTXVConcatAVLatent` or `T8mars/comfyui-minimax-h3-audio-T8`). Never silently publish an unswapped wrong voice on missing ref or empty vocal stem.
- **STRICT PART 3 SCOPE ONLY (`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `platodoom/films_colab.py` & Part 3 pytest suites):**
  - **IN SCOPE (§1.3 F-01..F-08, §2.2 #2, §3.2–§3.4, §4, §5.3, §6 EC-03, EC-04, EC-06, EC-07, EC-09, EC-10, EC-12..16, §7.1 #3):**
    1. **Fail-Fast ComfyUI `>= v0.49.1` & Required Node Preflight (All 3 Episode Notebooks — `F-08`, `EC-12`):**
       - Install/pin ComfyUI `>= v0.49.1` and required upstream node packs (`diodiogod/TTS-Audio-Suite`, proven ComfyUI reverb/EQ pack, and `T8mars/comfyui-minimax-h3-audio-T8` when Precision Override uses it) cleanly in setup cells.
       - Execute a `<= 5 s` fail-fast preflight check BEFORE downloading heavy model weights or rendering any clip: abort loudly with exact diagnostics if ComfyUI version `< 0.49.1` or any required stock / `TTS-Audio-Suite` / reverb / hard-lock node is missing from `/object_info`.
    2. **L4 `<= 1536 px` Reference Cap & Clean `8-Step Turbo` / `20-Step Stock Base` Profiles (All 3 Notebooks — `F-05`, `F-07`, `§2.2 #2`, `§5.3`, `EC-07`, `EC-13`):**
       - Downscale oversized character reference images cleanly to `<= 1536 px` longest edge (preserving aspect ratio, NEVER upscaling smaller uploads) prior to MiniMax-H3 encoding, defaulting to high-detail sizing (`max`).
       - Honor per-episode `render_profile`: **8-Step Turbo (default)** vs. **20-Step Stock Base** (`int8_convrot`, 20 steps, `res_multistep` + `simple`, `shift_video = 12.0`, `shift_audio = 3.0`, zero Turbo LoRA). Enforce **Realism LoRA (`r34l1sm`) strictly disabled** on every talking clip in both profiles.
    3. **Primary Default 4-Stage Proven ComfyUI Post-Render Voice Swap Pipeline (All 3 Notebooks — `§3.2`, `§3.3`, `§3.4`, `EC-03`, `EC-04`, `EC-06`, `EC-14`..`EC-16`):**
       - For `voice_mode == 'voice_swap'`: render MiniMax-H3 with **ZERO `ref_audios`**, **ZERO soft `MiniMaxH3AddGuide(audio=...)`**, and **ZERO Realism LoRA**; for silent / non-swapped clips bypass post-render voice swap completely (`0 s` overhead, `0` extra GPU memory, `EC-03`).
       - Verify the character's Voice Studio `master_ref.wav` exists in `{GCS Single Source of Truth}` (`MISSING_VOICE_STUDIO_REFERENCE` fail-fast, `EC-06`).
       - Explicitly offload/free MiniMax-H3 GPU memory (`POST /free` / `unload_models: true` + cache cleanup) BEFORE running voice swap so peak swap VRAM stays `<= 4.5 GB` on Colab L4 (24 GB).
       - Execute the deterministic 4-stage proven ComfyUI workflow (`<= 20 s` per 5–15s clip): (Stage 1) `Mel-Band RoFormer` / `BS-RoFormer` FP16 vocal isolation (`TTS-Audio-Suite`) -> fail fast if isolated vocal stem is near-silent below energy threshold (`VOICE_SWAP_EMPTY_VOCAL_STEM`, `EC-04`); (Stage 2) unified Voice Changer (`TTS-Audio-Suite` `Seed-VC v2` zero-shot from `master_ref.wav` + transcript, or `RVC v2` when trained model configured) with pitch/register adaptation (`EC-16`); (Stage 3) proven ComfyUI reverb/EQ room-acoustics glue (`subtle_room` ~5–15% wet + 80–120 Hz HPF + gentle distance HF roll-off, `hallway`, `outdoor`, `dry`); (Stage 4) stock ComfyUI `AudioMerge` mixing converted vocal stem back onto the **100% untouched native residual Foley/ambience stem** with `-1.0 dBFS` true-peak headroom limiting and exact A/V parity check (`|audio_dur - video_dur| <= 0.10 s`, fail fast on `AUDIO_VIDEO_PARITY_BREACH` or `AUDIO_CLIPPING_BREACH`).
       - Preserve full compatibility across FS-042 `39f`/`51m` chained continuations (swapping only talking clip visible segments with `0.000 ms` cumulative drift, `EC-14`) and FS-045 warm `{FIFO Batch Notebook}` cross-channel episode isolation (resetting voice refs, room presets, LoRAs, profiles, and audio masks cleanly between episodes, `EC-15`).
    4. **Secondary Opt-In Precision Override — Proven ComfyUI Hard Audio Latent Lock (All 3 Notebooks — `§4`, `EC-09`, `EC-10`):**
       - For `voice_mode == 'precision_override'`, replace weak soft-guide-only audio hints with true hard audio latent locking (`audio_denoise_mask = 0` strictly on speech spans `[start_i, end_i]`, `audio_denoise_mask = 1` on silent action beats) using stock ComfyUI `VAEEncodeAudio` (`crop_input = False`, exact `800`-sample 32 kHz alignment) + `(H=2, W=T_40)` `SetLatentNoiseMask` + `LTXVConcatAVLatent` OR proven `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`).
       - Pass locked dry speech through the same Stage 3 In-Room Acoustic Glue (subtle room reverb + distance EQ) blended with a continuous ambient room-tone bed (from unmasked silent beats or subtle matching ambient bed) so zero digital vacuum silence occurs (`EC-09`).
    5. **Colab Launcher / Staging Alignment (`platodoom/films_colab.py`):**
       - Ensure per-episode `render_profile` (`turbo_8step` vs. `base_20step`) and FS-046 Voice-Swap / Precision-Override manifest metadata pass cleanly during notebook staging/launch across Direct Studio and Batch modes.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/batch_queue.py`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{1,2}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks, `platodoom/films_colab.py`, and Part 3 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` verifying across ALL 3 notebooks (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) via valid JSON/AST parsing + executed graph-builder functions: (1) ComfyUI `>= v0.49.1` version check & required node preflight fails fast on `< 0.49.1` or missing `TTS-Audio-Suite`/reverb/hard-lock nodes (`EC-12`); (2) oversized `4096x4096` ref is capped to `<= 1536 px` preserving aspect ratio while `<= 1536 px` uploads are never upscaled (`EC-13`); (3) Voice-Swap graphs emit `0` `ref_audios`, `0` soft `MiniMaxH3AddGuide(audio=...)`, `0` Realism LoRA, offload MiniMax-H3 before swap, wire `Mel-Band RoFormer -> Seed-VC v2 / RVC v2 -> Reverb/EQ -> AudioMerge`, fail fast on `VOICE_SWAP_EMPTY_VOCAL_STEM`/`MISSING_VOICE_STUDIO_REFERENCE`/`AUDIO_VIDEO_PARITY_BREACH`/`AUDIO_CLIPPING_BREACH`, and skip swap completely (`0 s`) on silent clips; (4) Precision-Override graphs wire true `audio_denoise_mask = 0` hard audio latent lock with `crop_input=False` & `800`-sample alignment (`EC-09`, `EC-10`) + room reverb + continuous ambient floor (zero soft-guide-only fallback); (5) 20-step Stock Base config matches `res_multistep` + `simple` + `shift_video=12.0` + `shift_audio=3.0` with zero Turbo/Realism LoRA; (6) FS-042 chained continuations (`EC-14`), FS-045 cross-channel batch isolation (`EC-15`), and zero handrolled custom DSP files — plus keep `tests/test_fs042_part3_colab_relay_engine.py` and `tests/test_fs043_part4_colab_audio_guided_rendering.py` (updating legacy soft-audio-guide assertions to FS-046 Voice-Swap / Hard-Lock contracts) 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_046.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T063308-904-s11l/refined-specification.md`, `wayfinder/20261228T063308-904-s11l/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T063308-904-s11l/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Design & Execution DAG — FS-046 Part 3 of 3

**Run ID:** `20261228T063308-904-s11l`  
**Branch:** `agent/architecture-planner-20261228T063308-904-s11l`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; unified handoff to single Stage 3 implementer `architecture-implementer`)  
**Target Specification:** [functional_specification_046.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T063308-904-s11l/functional_specification_046.md) (Part 3 scope: §1.3 `[F-01..F-08]`, §2.2 #2, §3.2–§3.4, §4, §5.3, §6 `[EC-03, EC-04, EC-06, EC-07, EC-09, EC-10, EC-12..16]`, §7.1 #3)  
**Discovery Baseline:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T063308-904-s11l/wayfinder/20261228T063308-904-s11l/codebase-map.md)  
**Primary Research Anchor:** [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T063308-904-s11l/docs/voice_cloning_and_minimax_h3_research.md)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T063308-904-s11l/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Architectural Scope, First-Principles Modeling & Binding Engineering Decisions

### 1.1 Strict Writable Scope & Non-Negotiable Invariants
**Writable Part 3 Files ONLY (single owner: `architecture-implementer`):**
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}`, **exact 7 cells**, `base_20step` / `base_30step` / `realism_30step`)
2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}`, **exact 6 cells**, `turbo_8step` default)
3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}`, **exact 6 cells**, multi-channel warm drainer for `queue/episodes/` + `platodoomsocial/queue/`)
4. `platodoom/films_colab.py` (Direct Studio & Batch notebook `@param` stamping, manifest profile alignment, staging)
5. Test suites:
   - New: `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py`
   - Targeted contract evolution: `tests/test_fs042_part3_colab_relay_engine.py` (AST-scoped `/free` guard), `tests/test_fs043_part4_colab_audio_guided_rendering.py` (T3 soft audio-guide -> hard audio latent lock upgrade)
   - Preserved 100% green without modification: `tests/test_fs038_part2_colab_graphs.py`, `tests/test_fs042_part4_scalable_episode_assembly.py`, `tests/test_batch_architecture_and_ui.py`, `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`

**Strictly Read-Only / Out of Scope (ZERO Edits):**
- Merged Part 1 (`platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`), Merged Part 2 (`platodoom/films.py`), `platodoom/batch_queue.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.

**Repo & Bundle Hygiene Invariants:**
- **Zero new runtime `.py` modules** added under `platodoom/` -> preserves exact 183-entry `RUNTIME_BUNDLE_MANIFEST` parity (`test_fs046_part1_neutral_compiler_and_voice_contracts.py:L1256`).
- **Zero in-repo custom ComfyUI node or DSP files** (`list(REPO_ROOT.rglob("*custom_nodes*")) == []`; zero custom handrolled audio DSP filters or DiT sampler forks).
- **Exact cell counts** `(Engine=7, Turbo8=6, Batch=6)`, `"outputs": []` on every code cell, valid AST, zero secret tokens, zero `amix`, zero `resampler=soxr`, `:level=false` on every `alimiter=...`, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone`.
- **`REQUIRED_EPISODE_NODES` backward compatibility:** Retain exact 29 core official nodes in `REQUIRED_EPISODE_NODES` (satisfying `test_fs038`, `test_fs042`, `test_fs043`) and probe additive FS-046 constants (`MIN_COMFYUI_VERSION`, `REQUIRED_VOICE_SWAP_NODES`, `REQUIRED_HARD_AUDIO_LOCK_NODES`) inside the exact same Cell 4 startup preflight loop.

---

### 1.2 First-Principles Empirical Findings & Constructive Architectural Resolutions

Every upstream node, VRAM budget, latency ceiling, and math invariant below was verified against primary source code and upstream repository definitions prior to design:

| # | Architectural Decision Point | Verified First-Principles Reality | Binding Part 3 Architecture |
|---|---|---|---|
| **D-01** | **CUDA `Seed-VC v2` vs. `diodiogod/TTS-Audio-Suite` Engine Split** | Primary-source verification of `diodiogod/TTS-Audio-Suite` confirmed: (a) it natively includes **`VocalRemovalNode`** (`nodes/audio/vocal_removal_node.py`) with `MELBAND/MelBandRoformer_fp16.safetensors` emitting **2 time-aligned `AUDIO` outputs** — slot `0` (`extracted` = Isolated Vocal Stem) and slot `1` (`remaining` = 100% Untouched Residual Scene/Foley Stem); (b) it natively includes **`UnifiedVoiceChangerNode`** + **`RVCEngineNode`** + **`LoadRVCModelNode`** for trained **`RVC v2`** (`.pth`) conversion; (c) however, its `Seed-VC` reference is `SeedVC-MLX Q8_0 GGUF` (Apple Silicon MLX via `audio.cpp`, **not** Colab CUDA L4). Meanwhile, **`billwuhao/ComfyUI_Seed-VC`** natively provides CUDA PyTorch **`SeedVCRun`** (`Seed-VC v2`, FP16/BF16, `f0_condition`, `auto_f0_adjust`, `semi_tone_shift`, `diffusion_steps`, `inference_cfg_rate`, `unload_model=True`). | Install **both** upstream packs in Cell 2 of all 3 notebooks: `diodiogod/TTS-Audio-Suite` (Stage 1 `VocalRemovalNode` Mel-Band RoFormer FP16 + Stage 2 trained `RVC v2` via `LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode`) **AND** `billwuhao/ComfyUI_Seed-VC` (Stage 2 zero-shot `Seed-VC v2` via `SeedVCRun`). Zero custom DSP, 100% real CUDA execution on L4/A100. |
| **D-02** | **Stage 3 In-Room Acoustic Glue Node Pack** | Verified **`WASasquatch/was-node-suite-comfyui`** (`WAS-NS v3 Reborn`) exposes **`AudioReverb`** (`WAS Suite/Audio/Space`) with exact inputs: `audio`, `room` (`small`, `hall`, `plate`, `chamber`, `spring`), `decay`, `size`, `pre_delay`, `damping`, `modulation`, `low_cut` (`80..2000 Hz`), `high_cut` (`high_cut Hz`), `width`, `mix` (`0.0..1.0`), `output_db`, and `tail` (`0.0` preserves exact duration). Every field of Part 1's `ROOM_ACOUSTICS_PRESET_SPECS` (`wet_mix`, `highpass_hz`, `hf_rolloff_hz`, `decay_sec`) maps 1-to-1 into `AudioReverb` in a single proven ComfyUI node. | Install `WASasquatch/was-node-suite-comfyui` in Cell 2 (guarding `torch`/`torchaudio`/`comfy-kitchen` against downgrade via pip constraints) and wire `AudioReverb(..., tail=0.0)` identically for both Voice-Swap Stage 3 and Precision-Override Stage 3. |
| **D-03** | **2-Pass Voice-Swap Sub-Graph Split for Fail-Fast `EC-04`** | Running Stages 1–4 in a single monolithic ComfyUI prompt cannot abort before Stage 2 (`SeedVCRun` / `RVC`) if MiniMax-H3 produced near-silent speech — wasting `5–12 s` diffusing noise/hallucinations. | Split Voice Swap into two sequential ComfyUI sub-graphs with a `< 50 ms` host CPU energy gate in between: **Sub-graph A** (`LoadAudio -> VocalRemovalNode -> 2x SaveAudioAdvanced(flac)`) -> **`assert_vocal_stem_audible`** (`EC-04`: fails fast with `VOICE_SWAP_EMPTY_VOCAL_STEM` if `rms_dbfs < -45.0` or `peak_dbfs < -32.0`) -> **Sub-graph B** (`LoadAudio(vocal) -> SeedVCRun OR RVC -> AudioReverb -> AudioMerge(add, residual_foley) -> AudioAdjustVolume(-1 dB) -> SaveAudioAdvanced(flac)`). |
| **D-04** | **Colab L4 (24 GB) VRAM Handoff & `POST /free` Scoping (`§3.3`, `§6.1`, `test_fs042`)** | On Colab L4 (22.5–23.0 GiB usable VRAM), MiniMax-H3 holds `18.5–21.0 GiB` inside ComfyUI's `ModelPatcher`. Third-party nodes (`VocalRemovalNode` / `audio-separator` + `SeedVCRun`) allocate `2.5–3.5 GiB` CUDA tensors **outside** ComfyUI's `ModelPatcher` eviction hooks. Under `--cache-none` alone, MiniMax-H3 stays resident -> **guaranteed L4 OOM** (`21 + 3.5 = 24.5 GiB > 23 GiB`). Conversely, calling `/free` between consecutive MiniMax-H3 relay passes wastes `~15 s/clip`. | Define a single dedicated helper `offload_minimax_vram_for_voice_swap(comfy_url, *, reason)` issuing `POST /free` (`{"unload_models": True, "free_memory": True}`) **exclusively** before cross-model Voice-Swap / Precision-Override post-render ComfyUI audio passes. Silent/native clips (`EC-03`) and consecutive non-swapped relay passes (`EC-14`) invoke `0` `/free` calls (`0 s` overhead). Keep `_clear_comfy_execution_cache` a 0-network no-op. Evolve `test_fs042_part3_colab_relay_engine.py` `T1` to AST-verify that `/free` appears ONLY inside `offload_minimax_vram_for_voice_swap`. |
| **D-05** | **Precision-Override Hard Audio Latent Lock Engine (`§4`, `EC-09`, `EC-10`)** | Verified from `Comfy-Org/ComfyUI` `comfy/ldm/minimax/model.py` (`rows_t = 1.0 - m * sigma`) and `tests/test_fs043_part4_colab_audio_guided_rendering.py:L1105` (audio latent shape `(1, 32, 2, T_40)`): `m = 0.0` (black pixel `0`) gives `rows_t = 1.0` (**HARD LOCK speech**), `m = 1.0` (white pixel `255`) gives `rows_t = 1.0 - sigma` (**FREE/UNMASKED footsteps & ambience**). Stock ComfyUI core (`>= v0.49.1`) natively executes `LoadAudio(800-sample aligned) -> VAEEncodeAudio -> SetLatentNoiseMask(mask=(H=2, W=T_40) via LoadImage -> ImageToMask(red)) -> LTXVSeparateAVLatent -> LTXVConcatAVLatent -> SamplerCustomAdvanced`. | Use **Stock ComfyUI Core Hard Audio Latent Lock** as the primary Precision-Override engine across all 3 notebooks — **zero** soft `MiniMaxH3AddGuide(audio=...)`, **zero** third-party experimental-node fragility, 100% pixel-verifiable `(W=T_40, H=2)` mask PNG (`0` on `speech_token_spans`, `255` on `silent_spans` & `[0, 65)` relay overlap). Mirror `align_wav_32k_to_800_samples` (`crop_input=False`, 0 leading samples dropped, `EC-10`) before encoding. Also check stock `VAEEncodeAudio`, `ImageToMask`, `SetLatentNoiseMask` in Cell 4 `REQUIRED_HARD_AUDIO_LOCK_NODES` (and optionally support `T8mars` if explicitly toggled, never falling back to soft `MiniMaxH3AddGuide`). |
| **D-06** | **Precision-Override Continuous Ambient Room-Tone Bed (`§4 #3`, `EC-09`)** | Blindly overwriting MiniMax-H3 audio with dry `master_48k.wav` destroys native footsteps/room tone generated in unmasked `audio_denoise_mask = 1` silent beats and causes "digital vacuum" silence dropouts. | After MiniMax-H3 renders a Precision-Override clip: (1) extract untouched residual Foley/ambience from MiniMax-H3's rendered clip via Stage 1 `VocalRemovalNode` (output `1`: `remaining`) — preserving real footsteps in unmasked silent beats AND removing lossy BigVGAN speech; (2) if `ambient_bed_enabled=True` and residual energy is below floor (`< -58 dBFS`), build a continuous subtle room-tone bed (`-42 dBFS` band-limited pink room tone or looped silent-beat sample) merged with the residual; (3) run `master_48k.wav` through Stage 3 `AudioReverb` (`room_acoustics_resolved`, `tail=0.0`) + stock `AudioMerge(add)` with the ambient/Foley bed + `AudioAdjustVolume(-1 dB)` -> `-1.0 dBFS` & `<= 0.10 s` parity gates! |
| **D-07** | **`base_20step` Quantization & Scheduler Physics on L4 (24 GB) vs. A100 (40 GB)** | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` is `~33 GB`. On A100-40GB (`>= 35 GiB`), `PRECISION="auto"` resolves cleanly to `int8_convrot`. On L4-24GB (`21–34.9 GiB`), `PRECISION="auto"` resolves to `w6a8` (`~24 GB`, zero PCIe thrashing), while explicit `PRECISION="int8_convrot"` uses `int8_convrot` when `int8_convrot_ok=True` (via ComfyUI weight streaming). Separately, Engine & Batch Cell 5 previously hardcoded `scheduler = "simple" if eff_dlg_audio else "beta"`, breaking `base_20step`'s required `scheduler = "simple"`. | Pass explicit `scheduler` from `render_profile["scheduler"]` (`"simple"` for `base_20step` & `turbo_8step` & all `precision_override` clips; `"beta"` only for legacy `realism_30step`/`base_30step`). Strictly disable Realism LoRA (`node "17"` absent, `MiniMaxH3SigmaShift` active, `r34l1sm` stripped) on **all** talking clips (`voice_mode in ("voice_swap", "precision_override")` or `dialogue_mode == "dialogue_allowed"`) in both notebooks AND `platodoom/films_colab.py:_align_manifest_for_target_profile`. Keep `resolve_minimax_precision_and_vae` VRAM thresholds intact (`>= 70 -> bf16`, `>= 35 -> int8_convrot`, `21–34.9 -> w6a8` under `"auto"`, explicit `"int8_convrot"` honored whenever `int8_convrot_ok=True`). |
| **D-08** | **Wall-Clock & VRAM Budget Proof (Colab L4 24 GB)** | Per 5–15s Voice-Swap clip post-render budget: `POST /free` (`~0.5 s`) + Sub-graph A `Mel-Band RoFormer FP16` (`~2.5–4.0 s`, `~1.8 GB` VRAM) + Host RMS Energy Gate (`< 0.05 s`) + Sub-graph B `Seed-VC v2` (`~5.5–11.0 s`, `~3.2 GB` VRAM) or `RVC v2` (`~1.5–3.0 s`, `~1.4 GB` VRAM) + `AudioReverb` + `AudioMerge` (`< 0.5 s`) + FFmpeg `-1.0 dBFS` verify & copy-mux (`< 0.6 s`) = **`~9.5–16.5 s` total (`<= 20 s` hard ceiling)**, **Peak Swap VRAM `<= 3.5 GB` (`<= 4.5 GB` hard ceiling)**. | Strictly satisfies §6.1 latency (`<= 20 s`), VRAM (`<= 4.5 GB`), silent-clip bypass (`0 s`, `0` VRAM), and A/V parity (`<= 0.10 s`, `<= -1.0 dBFS`). |

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 High-Level End-to-End System Architecture

```mermaid
flowchart TD
    subgraph LocalMac["Local Control Plane (platodoom/films_colab.py)"]
        M0["Episode Manifest + Render Profile<br/>(turbo_8step default | base_20step | realism_30step)"]
        M1["_align_manifest_for_target_profile()<br/>Strip r34l1sm on ALL talking clips;<br/>zero regex surgery on dialogue"]
        M2["stage_episode_colab_notebook() /<br/>stage_batch_colab_notebook()<br/>Verify EC-06 voice refs on GCS + stamp @params"]
        M0 --> M1 --> M2
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://bucket/)"]
        G1["channels/{cid}/episodes/{eid}/episode.json"]
        G2["refs/voices/{vid}/master_ref.wav + voice_meta.json + optional .pth"]
        G3[".../dialogue/clip_{tok}_{guide_32k,master_48k}.wav"]
        G4[".../relay/clip_{tok}_{video.mp4,audio.flac,tail_*.latent} + relay_meta.json"]
        G5[".../clip_{tok}.mp4 + master_{eid}.mp4 + web_{eid}.mp4 + feeds/catalog.json"]
    end

    subgraph ColabBoot["Colab Boot & Fail-Fast Preflight (Cells 1-4, All 3 Notebooks)"]
        C1["Cell 1: GCS Auth + VRAM Probe (>=21 GiB) + Render Flags"]
        C2["Cell 2: Install ComfyUI (>=v0.49.1), Continuation,<br/>TTS-Audio-Suite, ComfyUI_Seed-VC, WAS AudioReverb"]
        C2G["<=5s Pre-Download Gate (EC-12):<br/>verify_comfyui_and_node_packs_preflight()"]
        C3["Cell 3: HF Weights Download<br/>(Skip Realism LoRA if base_20step OR all clips talking)"]
        C4["Cell 4: Launch ComfyUI (--cache-none)<br/>Verify /system_stats >= 0.49.1 + 29 Core + VoiceSwap + HardLock Nodes"]
        C1 --> C2 --> C2G --> C3 --> C4
    end

    subgraph ColabRender["Colab Per-Clip Execution Engine (Cell 5, All 3 Notebooks)"]
        S0["Resolve Clip Mode + ref_image_max_edge_px (<=1536 px)"]
        S1["Stage Visual Refs via stage_reference_image_for_comfy(max_edge_px<=1536)"]
        S2{"Clip voice_mode?"}

        subgraph ModeNative["native / legacy_timbre (EC-03)"]
            N1["MiniMax-H3 Render -> Export Native Audio Untouched<br/>(0s swap overhead, 0 /free calls)"]
        end

        subgraph ModeVS["voice_swap (Primary Default, §3.2-§3.4)"]
            VS0["EC-06 GCS head_object master_ref.wav (+ optional RVC .pth)"]
            VS1["MiniMax-H3 Render: 0 ref_audios, 0 soft audio guides, 0 Realism LoRA"]
            VS2["offload_minimax_vram_for_voice_swap() (POST /free)"]
            VS3["Sub-graph A: VocalRemovalNode (Mel-Band RoFormer FP16)<br/>-> isolated_vocal.flac + residual_foley.flac"]
            VS4["EC-04 Energy Gate: assert_vocal_stem_audible()<br/>Fail fast VOICE_SWAP_EMPTY_VOCAL_STEM if silent"]
            VS5["Sub-graph B: SeedVCRun (Seed-VC v2) OR RVC v2<br/>-> AudioReverb (room_acoustics) -> AudioMerge(add, residual_foley)<br/>-> AudioAdjustVolume(-1 dB)"]
            VS6["Verify TP <= -1.0 dBFS & |a_dur - v_dur| <= 0.10s<br/>-> Mux Standalone MP4 OR Exact-Sample Relay FLAC"]
            VS0 --> VS1 --> VS2 --> VS3 --> VS4 --> VS5 --> VS6
        end

        subgraph ModePO["precision_override (Opt-In Hard Audio Lock, §4)"]
            PO0["Download guide_32k + master_48k; align_wav_32k_to_800_samples (EC-10)"]
            PO1["write_hard_audio_denoise_mask_png(W=T_40, H=2)<br/>0=speech_spans (locked), 255=silent_spans (free Foley)"]
            PO2["MiniMax-H3 Hard-Lock Render: VAEEncodeAudio + SetLatentNoiseMask<br/>+ LTXVConcatAVLatent (0 soft AddGuide, 0 ref_audios, 0 Realism LoRA)"]
            PO3["offload_minimax_vram_for_voice_swap() (POST /free)"]
            PO4["Extract Native Residual via VocalRemovalNode + Build Ambient Bed (EC-09)<br/>-> Stage 3 AudioReverb(master_48k) -> AudioMerge(add, ambient_bed)"]
            PO5["Verify TP <= -1.0 dBFS & |a_dur - v_dur| <= 0.10s<br/>-> Mux Standalone MP4 OR 48kHz Relay FLAC"]
            PO0 --> PO1 --> PO2 --> PO3 --> PO4 --> PO5
        end

        S0 --> S1 --> S2
        S2 -- "native / legacy_timbre" --> N1
        S2 -- "voice_swap" --> VS0
        S2 -- "precision_override" --> PO0
    end

    subgraph Finish["Episode Stitching & Publishing (Engine C6 / Turbo8 C5 / Batch C5)"]
        F1["Assemble Chains (0.000ms drift) + Music Ducking (voice_swap & precision_override)"]
        F2["Watermark + {Web Delivery Packaging} -> feeds/catalog.json"]
        F1 --> F2
    end

    M2 --> G1
    G1 --> C1
    G2 --> VS0
    G3 --> PO0
    C4 --> S0
    N1 --> G4
    VS6 --> G4
    PO5 --> G4
    G4 --> F1
    F2 --> G5
```

### 2.2 Per-Clip Mode & Checkpoint State Machine

```mermaid
stateDiagram-v2
    [*] --> ResolveClip: Read clip from episode.json
    ResolveClip --> CheckCheckpoint: Compute clip_audio_fingerprint<br/>(dialogue_track_hash / voice_swap_hash)
    CheckCheckpoint --> SkipClip: Checkpoint valid & fingerprint matches<br/>& clip != REROLL_CLIP
    CheckCheckpoint --> StageAssets: Missing / stale hash / REROLL_CLIP

    StageAssets --> FailMissingVoiceRef: voice_swap & master_ref/RVC missing in GCS (EC-06)
    StageAssets --> RenderNative: voice_mode in (native, legacy_timbre)
    StageAssets --> RenderVoiceSwap: voice_mode == voice_swap
    StageAssets --> RenderPrecisionOverride: voice_mode == precision_override

    RenderNative --> VerifyAndCommit: Native audio untouched (0s swap)

    RenderVoiceSwap --> OffloadVRAM_VS: MiniMax-H3 complete (0 ref_audios, 0 LoRA)
    OffloadVRAM_VS --> VocalSeparation: POST /free (<=4.5GB swap VRAM)
    VocalSeparation --> FailEmptyStem: RMS < -45 dBFS or Peak < -32 dBFS (EC-04)
    VocalSeparation --> ConvertAndGlue: Audible vocal stem + untouched residual
    ConvertAndGlue --> AudioQualityGate: Seed-VC v2 / RVC v2 -> AudioReverb -> AudioMerge

    RenderPrecisionOverride --> OffloadVRAM_PO: Hard audio latent lock complete (mask=0/1)
    OffloadVRAM_PO --> PrecisionAcousticGlue: POST /free -> Residual/Ambient + AudioReverb(master_48k) -> AudioMerge
    PrecisionAcousticGlue --> AudioQualityGate

    AudioQualityGate --> FailAudioBreach: True Peak > -1.0 dBFS or |a_dur - v_dur| > 0.10s
    AudioQualityGate --> VerifyAndCommit: Pass parity & peak gates

    VerifyAndCommit --> [*]: Upload GCS checkpoint + update relay_meta.json
    SkipClip --> [*]
```

### 2.3 Seamless Integration With Existing Notebook Cells & Shared Functions
To avoid duplicating logic or breaking existing cell-count contracts `(Engine=7, Turbo8=6, Batch=6)`:
- **Cell 1 (`Engine`, `Turbo8`, `Batch`):**
  - Extend `Engine` `resolve_episode_render_flags` (and add matching helper in `Batch` & `Turbo8` Cell 1/5) to return `scheduler`, `sampler`, `quantization`, and validated `ref_image_max_edge_px` (default `1536`, strict `1..1536`).
- **Cell 2 (`Engine`, `Turbo8`, `Batch`):**
  - Extend existing git-clone & pip-install block to install `diodiogod/TTS-Audio-Suite`, `billwuhao/ComfyUI_Seed-VC`, and `WASasquatch/was-node-suite-comfyui` alongside `ComfyUI` and `ComfyUI-Minimax-H3-Continuation`, installing `audio-separator` + `onnxruntime-gpu` without downgrading PyTorch/comfy-kitchen.
  - Add pure helper functions `parse_comfyui_semver(raw: str) -> tuple[int, int, int]` and `verify_comfyui_and_node_packs_preflight(comfy_dir: str = COMFY_DIR, *, min_version: tuple[int, int, int] = (0, 49, 1)) -> dict` executed at the **end of Cell 2** (completes in `< 1 s`, strictly `<= 5 s` BEFORE Cell 3 downloads any HF weights!).
- **Cell 3 (`Engine`, `Turbo8`, `Batch`):**
  - Re-assert `verify_comfyui_and_node_packs_preflight(COMFY_DIR)` at top of Cell 3 (guarding out-of-order cell re-runs).
  - In `Engine` Cell 3: extend `all_clips_dialogue_locked` check to ALSO compute `all_clips_talking_or_locked` (true when every clip has `voice_mode in ("voice_swap", "precision_override")` or `dialogue_mode == "dialogue_allowed"` or `dialogue_track.mode == "voice_studio_locked"`) so Realism LoRA (`0 bytes`) is skipped at boot for talking episodes while preserving the exact `all_clips_dialogue_locked` identifier and `DIALOGUE_LOCK_REALISM_LORA_BYPASSED` log token required by `test_fs043_part4_colab_audio_guided_rendering.py:L750-L755`!
  - Pre-fetch lightweight `MelBandRoformer_fp16.safetensors` (`~440 MB`) into `ComfyUI/models/TTS/audio_separator/` (or `TTS-Audio-Suite` expected model dir) when Voice Swap or Precision Override is present, keeping per-clip Voice Swap latency strictly `<= 20 s` (zero cold weight download inside clip timing!).
- **Cell 4 (`Engine`, `Turbo8`, `Batch`):**
  - Keep `REQUIRED_EPISODE_NODES` as the exact 29 core official nodes.
  - Define sibling constants:
    - `MIN_COMFYUI_VERSION = (0, 49, 1)`
    - `REQUIRED_VOICE_SWAP_NODES = ("VocalRemovalNode", "SeedVCRun", "UnifiedVoiceChangerNode", "RVCEngineNode", "LoadRVCModelNode", "AudioReverb", "AudioMerge", "AudioAdjustVolume")`
    - `REQUIRED_HARD_AUDIO_LOCK_NODES = ("VAEEncodeAudio", "ImageToMask", "SetLatentNoiseMask")`
  - Add pure helper `verify_comfyui_server_preflight(comfy_url: str, *, min_version: tuple[int, int, int] = MIN_COMFYUI_VERSION, required_core_nodes = REQUIRED_EPISODE_NODES, required_voice_swap_nodes = REQUIRED_VOICE_SWAP_NODES, required_hard_lock_nodes = REQUIRED_HARD_AUDIO_LOCK_NODES, urlopen_fn = urllib.request.urlopen) -> dict` called by Cell 4's startup probe loop. It verifies BOTH `/system_stats` `comfyui_version >= (0, 49, 1)` AND `/object_info/<node>` for the union of all 3 node tuples — aborting loudly with exact missing version or node names (`COMFYUI_VERSION_TOO_OLD` / `COMFYUI_MISSING_REQUIRED_NODES`, `EC-12`).
- **Cell 5 (`Engine`, `Turbo8`, `Batch`):**
  - Extend `stage_reference_image_for_comfy` with `max_edge_px: int = 1536` (preserving verbatim copy & exact SHA-256 for `<= 1536 px` unpinned refs; downscaling `> 1536 px` with LANCZOS preserving aspect ratio; never upscaling).
  - Add Voice-Swap, Hard-Audio-Lock, Room-Acoustics, Audio-Quality-Gate, and `offload_minimax_vram_for_voice_swap` helpers (detailed in §3 below).
  - Evolve all 6 MiniMax-H3 graph builders (`build_realism_production_graph`, `build_realism_relay_clip_graph`, `build_turbo8_clip_graph`, `build_turbo8_relay_clip_graph`, `build_episode_clip_graph`, `build_episode_relay_clip_graph`) to:
    1. Honor `voice_mode` (`voice_swap` -> 0 `ref_audios`, 0 soft audio guides, 0 Realism LoRA; `precision_override` -> true hard audio latent lock, 0 soft `MiniMaxH3AddGuide(audio=...)`, 0 `ref_audios`, 0 Realism LoRA).
    2. Honor `scheduler` (`"simple"` on `base_20step` & `turbo_8step` & talking/precision-override clips).
    3. Strictly disable Realism LoRA whenever `voice_mode in ("voice_swap", "precision_override")` or `dialogue_mode == "dialogue_allowed"`.
  - Integrate Voice-Swap & Precision-Override post-render processing into both standalone AND FS-042 chained relay execution loops (`EC-14`) and Batch per-episode isolation + `finally` cleanup (`EC-15`).
- **Cell 6 (`Engine`) / Cell 5 (`Batch`):**
  - Extend `stitch_episode_with_music_bed`'s `has_dialogue_locked_clips` speech-ducking flag (`Engine C6:L583`, `Batch C5:L3427`) to ALSO activate for `voice_mode == "voice_swap"` and `dialogue_mode == "dialogue_allowed"` clips so channel music beds duck cleanly under swapped voices.

---

## 3. Discrete Modules & Exact Function Responsibilities

### 3.1 Module A: `platodoom/films_colab.py` (Local Staging & Launch Alignment)

| Function | Exact Responsibility | Input Contract | Output / Error Contract |
|---|---|---|---|
| `_align_manifest_for_target_profile(manifest, target_profile)` | Aligns draft manifest `render_profile` and `r34l1sm` trigger state before GCS publish without touching `<d>...</d>` dialogue prose. Uses `resolve_clip_voice_mode(clip)`: for **any** talking clip (`clip_voice_mode in ("voice_swap", "precision_override")` or `is_dialogue_track_locked(clip.get("dialogue_track"))` or `clip.get("dialogue_mode") == "dialogue_allowed"`), enforces `clip_use_realism = False` (strips `r34l1sm`, never injects `r34l1sm`). For `voice_swap` & `precision_override`, clears `voice_references = []` and sets `dialogue_mode = "dialogue_allowed"`. Preserves `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, and `ref_image_max_edge_px`. | `manifest: Mapping[str, Any]`, `target_profile: Mapping[str, Any]` | `Dict[str, Any]` aligned deep copy; zero regex mutations on `<d>...</d>`; zero `FORBIDDEN_PROFILE_COMBO` regressions. |
| `build_configured_episode_notebook_dict(...)` | Stamps tracked `.ipynb` in memory for `turbo_8step` (default -> `Turbo8`), `base_20step` / `base_30step` / `realism_30step` (-> `Engine`). Adds `SCHEDULER` to `replacements` (`resolved_profile["scheduler"]`, i.e., `"simple"` for `base_20step`/`turbo_8step`, `"beta"` for `realism_30step`) stamped whenever the template exposes `SCHEDULER = ... #@param`. Preserves exact `USE_REALISM_LORA=False`, `PRODUCTION_STEPS=20`, `REALISM_LORA_STRENGTH=0` for `base_20step` and `STEPS=8` for `turbo_8step`. Never silently overrides operator's chosen profile (`EC-07`). | Existing kwargs (`channel_id`, `episode_id`, `gcs_bucket`, `gcs_project_id`, `aspect_ratio`, `render_profile`, `reroll_clip`, `repo_dir`, `env`, ...) | `(notebook_dict, resolved_profile, notebook_filename, template_path_str)`. Fails fast on `MISSING_EPISODE_ID`, `GCS_NOT_CONFIGURED`, `NOTEBOOK_SECRET_LEAK`, `NOTEBOOK_STAMP_FAILED`. |
| `stage_episode_colab_notebook(...)` | Publishes/verifies episode on GCS, runs `ensure_episode_dialogue_tracks_assembled` for `precision_override` clips, runs `store.validate_episode_assets_on_gcs(...)` (fail-fast `EC-06` `MISSING_VOICE_STUDIO_REFERENCE`), stamps & caches notebook. Appends additive summary keys (`voice_modes_summary`, `ref_image_max_edge_px`, `precision_override_turbo_advisory`) to returned payload without removing/renaming any existing key. | Existing kwargs (`store`, `channel_id`, `episode_id`, `manifest`, `render_profile`, `reroll_clip`, `publish_first`, `sync_to_drive`, ...) | Existing dict + `voice_modes_summary: dict[str, int]`, `ref_image_max_edge_px: int`, `precision_override_turbo_advisory: bool`. Fails fast on `MISSING_VOICE_STUDIO_REFERENCE` (400). |
| `_queue_requires_turbo_preload(queue_kind, queue_demand_info)` | Determines whether `MiniMax_H3_Episode_Batch.ipynb` should preload the 8-step Turbo LoRA at boot. Recognizes both `"turbo_8step"` and `"draft_turbo_8step"` aliases for `queue_kind == "episodes"` (parity with `platodoom/batch_queue.py:L927`). Never triggers Realism LoRA preload for `base_20step`. | `queue_kind: str`, `queue_demand_info: Mapping[str, Any]` | `bool` |

---

### 3.2 Module B: Shared Colab Preflight & Version Gate (Cells 2, 3 & 4 — All 3 Episode Notebooks)

#### B.1 Pinned Upstream Repositories Installed in Cell 2
```python
COMFY_REPO = "https://github.com/Comfy-Org/ComfyUI.git"
CONTINUATION_NODE_REPO = "https://github.com/ttulttul/ComfyUI-Minimax-H3-Continuation.git"
TTS_AUDIO_SUITE_REPO = "https://github.com/diodiogod/TTS-Audio-Suite.git"
SEED_VC_NODE_REPO = "https://github.com/billwuhao/ComfyUI_Seed-VC.git"
WAS_SUITE_REPO = "https://github.com/WASasquatch/was-node-suite-comfyui.git"
```
- **Pip Torch-Pin Protection:** Before installing custom-node requirements (`TTS-Audio-Suite`, `ComfyUI_Seed-VC`, `was-node-suite-comfyui`, `audio-separator`, `onnxruntime-gpu`), write a temporary pip constraints file pinning active `torch==<ver>`, `torchaudio==<ver>`, `torchvision==<ver>` so zero custom-node `requirements.txt` can break CUDA / `comfy-kitchen` kernels on Colab.

#### B.2 Preflight Functions & Contracts

| Cell | Function / Constant | Exact Responsibility | Input -> Output / Error |
|---|---|---|---|
| **C2** | `MIN_COMFYUI_VERSION = (0, 49, 1)` | Hard version floor eliminating ComfyUI `v0.48.0` Ref2VA reference-sheet freeze regression (`F-08`, `EC-12`). | `tuple[int, int, int]` |
| **C2** | `parse_comfyui_semver(raw: str) -> tuple[int, int, int]` | Parses `"0.49.1"`, `"v0.49.1"`, `"0.50.0-rc1"`, `"0.49.1+abc"` via regex `r"v?(\d+)\.(\d+)\.(\d+)"`. Fails fast with `ValueError("COMFYUI_VERSION_PARSE_ERROR: ...")` on unparseable/empty input. | `str -> (major, minor, patch)` |
| **C2** | `verify_comfyui_and_node_packs_preflight(comfy_dir: str = COMFY_DIR, *, min_version: tuple[int, int, int] = MIN_COMFYUI_VERSION) -> dict` | **`<= 5 s` Pre-Download Gate (runs end of Cell 2 & top of Cell 3 BEFORE any HF weight downloads):** (1) Reads `comfyui_version.py` (`__version__`) or `pyproject.toml` (`version = "..."`), parses semver, raises `RuntimeError("COMFYUI_VERSION_TOO_OLD: ...")` if `< min_version` or missing. (2) Verifies on-disk presence of `comfy_extras/nodes_minimax_h3.py`, `comfy_extras/nodes_audio.py`, `custom_nodes/ComfyUI-Minimax-H3-Continuation/continuation_nodes.py`, `custom_nodes/TTS-Audio-Suite/nodes/audio/vocal_removal_node.py`, `custom_nodes/ComfyUI_Seed-VC/` (`__init__.py` or `*.py`), and `custom_nodes/was-node-suite-comfyui/` (`__init__.py` or `WAS_Node_Suite.py`). Raises `RuntimeError("COMFYUI_MISSING_NODE_PACK: ...")` listing every missing path. | `comfy_dir -> {"comfyui_version": str, "semver": tuple, "verified_packs": list[str], "elapsed_sec": float}` |
| **C4** | `REQUIRED_EPISODE_NODES` (exact 29), `REQUIRED_VOICE_SWAP_NODES` (8), `REQUIRED_HARD_AUDIO_LOCK_NODES` (3) | Exact node registries: `REQUIRED_VOICE_SWAP_NODES = ("VocalRemovalNode", "SeedVCRun", "UnifiedVoiceChangerNode", "RVCEngineNode", "LoadRVCModelNode", "AudioReverb", "AudioMerge", "AudioAdjustVolume")`; `REQUIRED_HARD_AUDIO_LOCK_NODES = ("VAEEncodeAudio", "ImageToMask", "SetLatentNoiseMask")`. | `tuple[str, ...]` |
| **C4** | `verify_comfyui_server_preflight(comfy_url: str, *, min_version=MIN_COMFYUI_VERSION, required_core_nodes=REQUIRED_EPISODE_NODES, required_voice_swap_nodes=REQUIRED_VOICE_SWAP_NODES, required_hard_lock_nodes=REQUIRED_HARD_AUDIO_LOCK_NODES, timeout_sec: float = 4.0, urlopen_fn=urllib.request.urlopen) -> dict` | Live single-pass preflight executed by Cell 4 startup probe (completes in `< 5 s` once server accepts TCP): (1) `GET /system_stats` -> parses `system.comfyui_version` via `parse_comfyui_semver` -> raises `RuntimeError("COMFYUI_VERSION_TOO_OLD: ...")` if `< min_version` or missing! (2) Checks `GET /object_info/<node>` for every node in `core + voice_swap + hard_lock` -> raises `RuntimeError("COMFYUI_MISSING_REQUIRED_NODES: ...")` naming exact missing category & class names! | `-> {"ok": True, "comfyui_version": str, "verified_core": 29, "verified_voice_swap": 8, "verified_hard_lock": 3, "elapsed_sec": float}` |

---

### 3.3 Module C: L4 Reference Cap, Voice-Mode Resolution & 800-Sample Alignment (Cell 5 — All 3 Episode Notebooks)

| Function | Exact Responsibility | Input -> Output / Fail-Fast Contract |
|---|---|---|
| `resolve_ref_image_max_edge_px(ep_manifest: dict | None, default: int = 1536) -> int` | Reads `ep_manifest.get("ref_image_max_edge_px", default)`. Validates `isinstance` int (not bool), `1 <= val <= 1536`. Raises `ValueError("INVALID_REF_IMAGE_MAX_EDGE_PX: ...")` if invalid or `> 1536`. | `dict -> int` (`<= 1536`) |
| `stage_reference_image_for_comfy(src_path, dst_path, *, frame_role="reference", target_width, target_height, ar_tolerance=0.01, max_edge_px=1536) -> dict` | **Upgraded L4 Attention-Budget Cap (`F-07`, `EC-13`):** Validates `max_edge_px` (`1..1536`). (1) **Unpinned `reference`:** opens via Pillow + `ImageOps.exif_transpose` to inspect `(src_w, src_h)`. If `max(src_w, src_h) <= max_edge_px`, performs `shutil.copy2(src_p, dst_p)` verbatim (preserving exact SHA-256 & `reason="unpinned_reference"`, `cropped=False`, `resized=False` — 100% compatible with `test_fs038`!). If `max(src_w, src_h) > max_edge_px` (e.g. `4096×4096` -> `1536×1536`, `3000×2000` -> `1536×1024`), computes `scale = max_edge_px / max(src_w, src_h)`, `new_w = max(1, round(src_w * scale))`, `new_h = max(1, round(src_h * scale))`, resizes with `Image.Resampling.LANCZOS`, saves clean upright image (`cropped=False`, `resized=True`, `reason="downscaled_max_edge_cap"`). **NEVER upscales.** (2) **Pinned keyframes (`start_frame`/`middle_frame`/`end_frame`):** EXIF-transpose -> center-crop if `rel_diff > ar_tolerance` -> if post-crop `max(w, h) > max_edge_px`, LANCZOS downscale to `<= max_edge_px` preserving aspect ratio (`resized=True`). | Returns `{"cropped": bool, "resized": bool, "reason": str, "frame_role": str, "src_size": (w, h), "staged_size": (w, h), "max_edge_px": int, "dst_path": str}`. Raises `ValueError` on in-place path or invalid dims/cap, `FileNotFoundError`, `OSError`. |
| `resolve_clip_voice_mode_nb(clip: dict | None) -> str` | Mirrors `platodoom/channels.py:resolve_clip_voice_mode`: explicit `clip["voice_mode"]` (strictly validated against `("voice_swap", "precision_override", "legacy_timbre", "native")`) -> else `precision_override` if `is_dialogue_track_locked(clip.get("dialogue_track"))` -> else `voice_swap` if active `voice_swap` payload or speaking person ref with `voice_id` -> else `legacy_timbre` if `voice_references` -> else `"native"`. | `dict -> str` (`"voice_swap" | "precision_override" | "legacy_timbre" | "native"`) |
| `resolve_room_acoustics_nb(clip: dict | None) -> dict` | Reads `clip.get("room_acoustics_resolved")` (or `dialogue_track.get("room_acoustics_resolved")`); if absent, resolves `clip.get("room_acoustics_preset", "auto")` against the exact 4 presets from `ROOM_ACOUSTICS_PRESET_SPECS` (`subtle_room`, `hallway`, `outdoor`, `dry`). | `dict -> {"requested_preset", "resolved_preset", "wet_mix", "highpass_hz", "hf_rolloff_hz", "decay_sec"}` |
| `resolve_clip_voice_swap_spec(clip: dict | None, *, clip_index: int | None = None) -> dict | None` | Returns `None` when `voice_mode != "voice_swap"` (`EC-03`). When `voice_mode == "voice_swap"`, extracts `voice_id`, `master_ref_gcs_path` (defaulting structured `refs/voices/<voice_id>/master_ref.wav`), `ref_text`, `language`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `room_acoustics_resolved`. Fails fast with `MISSING_VOICE_STUDIO_REFERENCE` if `master_ref_gcs_path` is empty (`EC-06`). | `-> dict | None` |
| `verify_and_stage_voice_swap_assets(gcs_client, voice_swap_spec, *, comfy_input_dir, comfy_models_dir, cache_root, ep_id, clip_token) -> dict` | **Colab EC-06 Preflight & Staging:** (1) `gcs_client.head_object(master_ref_gcs_path)` -> fails fast with `RuntimeError("MISSING_VOICE_STUDIO_REFERENCE: ...")` if `None` or `size <= 0`. (2) If structured `refs/voices/<vid>/voice_meta.json` exists, hydrates missing `ref_text`, `pitch_shift_semitones`, `rvc_model_gcs_path`. (3) If `rvc_model_gcs_path` is set, runs `head_object` -> fails fast `MISSING_VOICE_STUDIO_REFERENCE` if missing/empty; downloads into `ComfyUI/models/TTS/RVC/<safe_name>`. (4) Downloads `master_ref.wav` hash-/generation-scoped into `comfy_input_dir` and computes deterministic 64-hex `voice_swap_hash` over `(voice_id, master_ref_gcs_path, generation/size, rvc_model_gcs_path, pitch_shift_semitones, room_acoustics_resolved)`. | `-> {"master_ref_comfy_name": str, "master_ref_local_path": str, "rvc_model_filename": str | None, "ref_text": str, "pitch_shift_semitones": float | None, "voice_swap_hash": str, "staged_paths": list[Path]}` |
| `align_wav_32k_to_800_samples_nb(input_wav_path, output_wav_path) -> dict` | Pure-stdlib RIFF PCM 32 kHz WAV tail-padder mirroring `platodoom/dialogue_assembler.py:align_wav_32k_to_800_samples` (`crop_input=False`, `0` leading samples dropped, `((n + 799) // 800) * 800` exact zero-tail padding, `EC-10`). | `-> {"aligned": bool, "original_samples": int, "aligned_samples": int, "padded_samples": int, "audio_tokens": int, "crop_input": False}` |
| `compute_hard_audio_mask_tokens(dialogue_spec, *, relay_role, overlap_audio_tokens=65) -> dict` | Resolves total audio latent width `T_total` (`target_audio_tokens` on `unchained`/`chain_root`; `overlap_audio_tokens + target_audio_tokens` on `chain_interior`/`chain_terminal`) and locked token intervals `locked_intervals: list[tuple[int, int]]` (shifted by `+overlap_audio_tokens` on continuations; derived from `speech_token_spans`, else `speech_spans`, else full extension `[offset, T_total)` if legacy FS-043 locked clip omitted spans). | `-> {"total_tokens": int, "offset_tokens": int, "locked_intervals": list[tuple[int, int]], "silent_intervals": list[tuple[int, int]]}` |
| `write_hard_audio_denoise_mask_png(out_png_path, *, total_tokens: int, locked_intervals: list[tuple[int, int]]) -> dict` | Writes exact 8-bit lossless grayscale PNG of size `(width=total_tokens, height=2)` using Pillow: pixel `0` (`audio_denoise_mask = 0.0` -> hard lock speech) for every `x` in `locked_intervals`; pixel `255` (`audio_denoise_mask = 1.0` -> unmasked native footsteps/ambience + prior overlap handled by `MiniMaxH3LatentTailGuide`) everywhere else. | `-> {"path": str, "width": int, "height": 2, "locked_tokens": int, "free_tokens": int}` |

---

### 3.4 Module D: Upgraded MiniMax-H3 Graph Builders (Cell 5 — All 3 Episode Notebooks)

All 6 existing graph builders (`Engine`: `build_realism_production_graph`, `build_realism_relay_clip_graph`; `Turbo8`: `build_turbo8_clip_graph`, `build_turbo8_relay_clip_graph`; `Batch`: `build_episode_clip_graph`, `build_episode_relay_clip_graph`) share the exact same upgraded contract:

1. **New Optional Keyword Parameters (100% Backward Compatible With Existing Callers):**
   - `voice_mode: str | None = None` (defaults from `clip.get("voice_mode")` or inferred from `dialogue_guide_audio_name`)
   - `dialogue_mode: str | None = None` (defaults from `clip.get("dialogue_mode")`)
   - `scheduler: str | None = None` (on Engine/Batch: honors explicit `"simple"` / `"beta"`; defaults to `"simple"` when `steps == 20 and not use_realism_lora` OR `voice_mode in ("voice_swap", "precision_override")` OR `eff_dlg_audio is not None`, else `"beta"` for legacy 30-step Realism!)
   - `hard_audio_mask_image_name: str | None = None` (staged `(W=T_40, H=2)` mask PNG filename for `precision_override`)
   - `dialogue_speech_token_spans: list[list[int]] | None = None` (optional metadata validation)
2. **Strict Talking-Clip Realism LoRA Guard (`§3.2`, `EC-07`):**
   - `is_talking_clip = (eff_voice_mode in ("voice_swap", "precision_override")) or (eff_dlg_audio is not None) or (str(dialogue_mode or "").strip().lower() == "dialogue_allowed")`
   - Whenever `is_talking_clip` is `True` and `eff_use_realism_lora` is `True`:
     - Log `[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED: Realism LoRA bypassed on Clip ...` (preserving FS-043 log assertion!).
     - Force `eff_use_realism_lora = False` -> **omit node `"17"` (`LoraLoaderModelOnly` Realism)**, wire **node `"18"` (`MiniMaxH3SigmaShift`, `shift_video=12.0`, `shift_audio=3.0`)**, strip `r34l1sm` from prompt, and **never** download Realism LoRA!
3. **Zero `ref_audios` & Zero Soft Audio Guide for `voice_swap` (`§3.2`):**
   - When `eff_voice_mode == "voice_swap"`:
     - Force `audio_list = []` (zero `ref_audios.ref_audio_*` on `MiniMaxH3ReferenceToVideo`, zero `LoadAudio` node `"200"`).
     - Force `eff_dlg_audio = None` (zero `MiniMaxH3AddGuide(audio=...)`, zero hard lock).
     - MiniMax-H3 acts 100% natively (deciding speech onset, jaw movement, footsteps, and ambience).
4. **True Hard Audio Latent Lock for `precision_override` (`§4`, `EC-09`, `EC-10`, Zero Soft-Guide Fallback):**
   - When `eff_voice_mode == "precision_override"` or `eff_dlg_audio is not None`:
     - Enforce `DIALOGUE_GUIDE_FRAME_IDX_CONFLICT` guard (`0` for standalone/`chain_root`, `>= ov_frames` for `chain_interior`/`chain_terminal`).
     - Force `audio_list = []` (zero `ref_audios.ref_audio_*`).
     - **REMOVE legacy soft `MiniMaxH3AddGuide(audio=...)` completely** (visual `MiniMaxH3AddGuide(image=...)` guides remain intact!).
     - Require `hard_audio_mask_image_name` (fail fast `MISSING_HARD_AUDIO_LOCK_MASK` if omitted on a live Precision Override build — or auto-resolve from `clip["hard_audio_mask_image_name"]`!).
     - Wire **Stock ComfyUI Core Hard Audio Latent Lock** immediately before `SamplerCustomAdvanced`:
       ```json
       {
         "<load_aud>":  {"class_type": "LoadAudio", "inputs": {"audio": "<aligned_guide_32k_window.wav>"}},
         "<enc_aud>":   {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["<load_aud>", 0], "vae": ["4", 0]}},
         "<load_msk>":  {"class_type": "LoadImage", "inputs": {"image": "<hard_audio_mask_H2_WT40.png>"}},
         "<img2msk>":   {"class_type": "ImageToMask", "inputs": {"image": ["<load_msk>", 0], "channel": "red"}},
         "<set_msk>":   {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["<enc_aud>", 0], "mask": ["<img2msk>", 0]}},
         "<sep_av>":    {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": "<active_latent>"}},
         "<cat_av>":    {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["<sep_av>", 0], "audio_latent": ["<set_msk>", 0]}}
       }
       ```
       Then connect `SamplerCustomAdvanced["inputs"]["latent_image"] = ["<cat_av>", 0]`!
     - **Chained Continuation Alignment (`chain_interior` / `chain_terminal`):**
       - Stage `aligned_guide_32k_window.wav` by prepending `ov_a_tok * 800 = 52,000` silent 32 kHz stereo samples (`[0, 65)` overlap window) ahead of the exact `target_audio_tokens * 800`-sample extension `guide_32k.wav` (exact total length `(65 + target_audio_tokens) * 800` samples, `% 800 == 0`).
       - In the `(W=65 + target_audio_tokens, H=2)` mask PNG: `[0, 65)` has pixel `255` (`1.0`, leaving `MiniMaxH3LatentTailGuide` in sole control of the `[0, 65)` continuation overlap via `cond_audio`), `[65 + s_tok, 65 + e_tok)` has pixel `0` (`0.0` = hard lock speech!), and silent extension beats have pixel `255` (`1.0` = free footsteps/ambience!).
       - `MiniMaxH3LatentTailGuide` stays wired onto `positive` before `BasicGuider`, and `SaveLatent` still exports the exact `-65`-token `tail_audio.latent` baton on `chain_root` & `chain_interior`!

---

### 3.5 Module E: Proven ComfyUI 4-Stage Voice-Swap & Precision-Override Acoustic Pipeline (Cell 5 — All 3 Notebooks)

| Function | Exact Responsibility | Input -> Output / Fail-Fast Contract |
|---|---|---|
| `offload_minimax_vram_for_voice_swap(comfy_url: str, *, reason: str = "voice_swap_stage", timeout_sec: float = 15.0, urlopen_fn=urllib.request.urlopen) -> dict` | **Scoped L4 VRAM Offload (`§3.3`, `§6.1`):** Sends `POST {comfy_url}/free` with JSON `{"unload_models": True, "free_memory": True}` and runs `gc.collect()` + `torch.cuda.empty_cache()` (when CUDA available) **strictly before** submitting a post-render Voice-Swap or Precision-Override audio graph so peak swap VRAM stays `<= 4.5 GB` on Colab L4 (24 GB). **NEVER called on silent/native clips or between consecutive MiniMax-H3 relay passes.** | `-> {"ok": True, "reason": str, "status_code": int}` (fails fast on HTTP `!= 200` with `COMFYUI_VRAM_OFFLOAD_FAILED`). |
| `build_room_acoustics_reverb_inputs(room_acoustics_resolved: dict | None) -> dict` | Maps Part 1's `room_acoustics_resolved` (`subtle_room`, `hallway`, `outdoor`, `dry`) deterministically into `WASasquatch/was-node-suite-comfyui` `AudioReverb` parameters (`tail=0.0` always so duration stays exact):<br>- `subtle_room`: `room="small"`, `decay=0.35`, `size=0.60`, `pre_delay=12.0`, `damping=0.65`, `modulation=0.10`, `low_cut=100.0`, `high_cut=8500.0`, `width=0.65`, `mix=0.10`, `output_db=0.0`, `tail=0.0`<br>- `hallway`: `room="hall"`, `decay=0.85`, `size=1.20`, `pre_delay=22.0`, `damping=0.50`, `modulation=0.15`, `low_cut=110.0`, `high_cut=7500.0`, `width=0.85`, `mix=0.15`, `output_db=0.0`, `tail=0.0`<br>- `outdoor`: `room="small"`, `decay=0.18`, `size=0.45`, `pre_delay=8.0`, `damping=0.75`, `modulation=0.05`, `low_cut=90.0`, `high_cut=9500.0`, `width=0.50`, `mix=0.05`, `output_db=0.0`, `tail=0.0`<br>- `dry`: `room="small"`, `decay=0.10`, `size=0.30`, `pre_delay=0.0`, `damping=0.80`, `modulation=0.0`, `low_cut=80.0`, `high_cut=20000.0`, `width=0.50`, `mix=0.0`, `output_db=0.0`, `tail=0.0` | `dict -> dict` (exact `AudioReverb` widget inputs) |
| `build_voice_swap_stage1_separation_graph(*, source_audio_name: str, output_prefix: str, roformer_model: str = "MELBAND/MelBandRoformer_fp16.safetensors") -> tuple[dict, dict]` | **Voice Swap Stage 1 ComfyUI Graph (Mel-Band RoFormer FP16 via `TTS-Audio-Suite`):**<br>- `"1"`: `LoadAudio(audio=source_audio_name)`<br>- `"2"`: `VocalRemovalNode(audio=["1", 0], model=roformer_model, ...)` -> slot `0` = Isolated Vocal Stem, slot `1` = 100% Untouched Residual Scene/Foley Stem<br>- `"3"`: `SaveAudioAdvanced(audio=["2", 0], filename_prefix=f"{output_prefix}_vocal", format="flac")`<br>- `"4"`: `SaveAudioAdvanced(audio=["2", 1], filename_prefix=f"{output_prefix}_residual", format="flac")` | `-> (graph, {"vocal": "3", "residual": "4"})` |
| `assert_vocal_stem_audible(vocal_audio_path: str | Path, *, min_rms_dbfs: float = -45.0, min_peak_dbfs: float = -32.0, min_duration_sec: float = 0.25) -> dict` | **Fail-Fast `EC-04` Empty-Vocal-Stem Gate:** Probes isolated vocal FLAC via `ffmpeg -af volumedetect` / `ffprobe` for `rms_dbfs`, `peak_dbfs`, and `duration_sec`. If `duration_sec < min_duration_sec` OR `rms_dbfs < min_rms_dbfs` OR `peak_dbfs < min_peak_dbfs`, raises `RuntimeError("VOICE_SWAP_EMPTY_VOCAL_STEM: MiniMax-H3 did not produce audible speech on this seed (rms=... dBFS, peak=... dBFS). Re-roll this clip seed.")` — NEVER silently exports silence or unswapped voice! | `-> {"audible": True, "rms_dbfs": float, "peak_dbfs": float, "duration_sec": float}` |
| `build_voice_swap_stage2_to_4_graph(*, isolated_vocal_name: str, residual_foley_name: str, master_ref_audio_name: str, output_prefix: str, room_acoustics_resolved: dict | None = None, rvc_model_filename: str | None = None, pitch_shift_semitones: float | None = None, ref_text: str = "", seed_vc_steps: int = 25, seed_vc_cfg_rate: float = 0.7) -> tuple[dict, dict]` | **Voice Swap Stages 2–4 Proven ComfyUI Graph (ZERO custom DSP):**<br>- `"1"`: `LoadAudio(audio=isolated_vocal_name)`<br>- `"2"`: `LoadAudio(audio=residual_foley_name)`<br>- **Stage 2 (Voice Conversion):**<br>  - If `rvc_model_filename`: `"3"` `LoadRVCModelNode(model_path=rvc_model_filename)`, `"4"` `RVCEngineNode(f0_up_key=int(round(pitch_shift_semitones or 0)), f0_method="rmvpe", index_rate=0.75, protect=0.33)`, `"5"` `UnifiedVoiceChangerNode(TTS_engine=["4", 0], source_audio=["1", 0], narrator_target=["3", 0])`<br>  - Else (Zero-Shot Default `Seed-VC v2`): `"3"` `LoadAudio(audio=master_ref_audio_name)`, `"5"` `SeedVCRun(source=["1", 0], target=["3", 0], diffusion_steps=int(seed_vc_steps), length_adjust=1.0, inference_cfg_rate=float(seed_vc_cfg_rate), f0_condition=True, auto_f0_adjust=(pitch_shift_semitones is None), semi_tone_shift=int(round(pitch_shift_semitones or 0)), unload_model=True)`<br>- **Stage 3 (In-Room Acoustic Glue):** `"6"` `AudioReverb(audio=["5", 0], **build_room_acoustics_reverb_inputs(room_acoustics_resolved))`<br>- **Stage 4 (Stock Remix + Headroom):** `"7"` `AudioMerge(audio1=["6", 0], audio2=["2", 0], merge_method="add")` -> `"8"` `AudioAdjustVolume(audio=["7", 0], volume=-1)` -> `"9"` `SaveAudioAdvanced(audio=["8", 0], filename_prefix=f"{output_prefix}_swapped_mix", format="flac")` | `-> (graph, {"audio": "9", "engine": "rvc_v2" | "seed_vc_v2"})` |
| `build_precision_override_acoustic_mix_graph(*, master_speech_audio_name: str, ambient_bed_audio_name: str | None, output_prefix: str, room_acoustics_resolved: dict | None = None, ambient_bed_enabled: bool = True) -> tuple[dict, dict]` | **Precision-Override Stage 3 + Ambient Floor Proven ComfyUI Graph (`§4 #3`, `EC-09`):**<br>- `"1"`: `LoadAudio(audio=master_speech_audio_name)`<br>- `"2"`: `AudioReverb(audio=["1", 0], **build_room_acoustics_reverb_inputs(room_acoustics_resolved))`<br>- If `ambient_bed_enabled and ambient_bed_audio_name`: `"3"` `LoadAudio(audio=ambient_bed_audio_name)` -> `"4"` `AudioMerge(audio1=["2", 0], audio2=["3", 0], merge_method="add")` -> `"5"` `AudioAdjustVolume(audio=["4", 0], volume=-1)` -> `"6"` `SaveAudioAdvanced(audio=["5", 0], filename_prefix=f"{output_prefix}_po_mix", format="flac")`<br>- Else: `"5"` `AudioAdjustVolume(audio=["2", 0], volume=-1)` -> `"6"` `SaveAudioAdvanced(...)` | `-> (graph, {"audio": "6"})` |
| `prepare_precision_override_ambient_bed(residual_foley_path: str | Path | None, out_bed_path: str | Path, *, duration_sec: float, sample_rate: int = 48000, min_floor_dbfs: float = -58.0) -> dict` | Ensures continuous ambient room-tone bed for `EC-09` (zero digital vacuum silence): inspects residual stem extracted by Stage 1 `VocalRemovalNode` from MiniMax-H3's rendered Precision-Override clip. If `rms_dbfs >= min_floor_dbfs`, resamples/trims residual cleanly to `duration_sec @ sample_rate` (preserving real footsteps from unmasked `audio_denoise_mask = 1` silent beats!). If residual is near-silent (`< min_floor_dbfs`), blends a subtle `-42 dBFS` band-limited pink room-tone floor (`ffmpeg anoisesrc=color=pink:amplitude=0.004,highpass=f=60,lowpass=f=1800`) onto the residual via `ffmpeg` (zero `amix`: use ComfyUI `AudioMerge` or single-source `anoisesrc` when residual is empty!). | `-> {"path": str, "source": "native_residual" | "room_tone_floor", "duration_sec": float, "rms_dbfs": float}` |
| `verify_output_audio_quality_and_parity(audio_path: str | Path, *, video_duration_sec: float, max_av_delta_sec: float = 0.10, max_true_peak_dbfs: float = -1.0, min_rms_dbfs: float = -70.0) -> dict` | **Final Quality & Parity Gate (`§6.1`):** Runs `ffprobe` + `ffmpeg -af ebur128=peak=true` / `volumedetect` to verify:<br>1. `abs(audio_dur - video_duration_sec) <= max_av_delta_sec` -> else raises `RuntimeError("AUDIO_VIDEO_PARITY_BREACH: ...")`.<br>2. `true_peak_dbfs <= max_true_peak_dbfs` (`-1.0 dBFS`) -> else raises `RuntimeError("AUDIO_CLIPPING_BREACH: ...")`.<br>3. `rms_dbfs >= min_rms_dbfs` -> else raises `RuntimeError("VOICE_SWAP_EMPTY_VOCAL_STEM: ...")`. | `-> {"audio_duration_sec": float, "video_duration_sec": float, "av_delta_sec": float, "true_peak_dbfs": float, "rms_dbfs": float}` |
| `apply_headroom_limiter_and_package_clip_audio(swapped_flac_path, *, target_audio_path, target_sample_rate: int, expected_samples: int | None = None, video_duration_sec: float) -> dict` | Applies deterministic `-1.0 dBFS` headroom ceiling (`alimiter=limit=0.891251:level=false` — note `:level=false` required by `test_fs043`!) and exact sample-count trim/pad (`expected_samples` for FS-042 `0.000 ms` chain parity!) when encoding output FLAC/WAV, then immediately calls `verify_output_audio_quality_and_parity(...)` (failing fast on `AUDIO_CLIPPING_BREACH` or `AUDIO_VIDEO_PARITY_BREACH`). | `-> dict` (telemetry + verified peak/duration/sample counts) |
| `execute_post_render_voice_swap_clip(...)` | Orchestrates the complete sequential post-render Voice-Swap pipeline for a single standalone OR chained clip: (1) extract lossless 32 kHz clip audio (standalone MP4) or use visible-window FLAC (chained); (2) `offload_minimax_vram_for_voice_swap`; (3) submit Sub-graph A (`VocalRemovalNode`) -> save isolated vocal + residual Foley; (4) `assert_vocal_stem_audible` (`EC-04`); (5) submit Sub-graph B (`SeedVCRun` / `RVC` -> `AudioReverb` -> `AudioMerge` -> `AudioAdjustVolume`); (6) `apply_headroom_limiter_and_package_clip_audio` + `verify_output_audio_quality_and_parity`; (7) log wall-clock elapsed time (`<= 20 s` telemetry warning/check) and clean all temporary `comfy_input/` / `comfy_output/` swap artifacts in `finally`. | `-> {"swapped_audio_path": str, "engine": str, "elapsed_sec": float, "true_peak_dbfs": float, "av_delta_sec": float, "vocal_rms_dbfs": float}` |
| `execute_post_render_precision_override_audio(...)` | Orchestrates post-render Precision-Override Stage 3 + Continuous Ambient Bed: (1) extract MiniMax-H3 rendered audio; (2) `offload_minimax_vram_for_voice_swap`; (3) run Sub-graph A (`VocalRemovalNode`) on MiniMax-H3's rendered clip to isolate native footsteps/ambience residual (`remaining`); (4) `prepare_precision_override_ambient_bed` (`EC-09`); (5) submit `build_precision_override_acoustic_mix_graph(master_48k, ambient_bed, room_acoustics_resolved)`; (6) `apply_headroom_limiter_and_package_clip_audio` + `verify_output_audio_quality_and_parity`; (7) clean temp files in `finally`. | `-> {"final_audio_path": str, "ambient_source": str, "elapsed_sec": float, "true_peak_dbfs": float, "av_delta_sec": float}` |

---

### 3.6 Module F: Checkpoint Metadata, Cross-Channel Batch Isolation & Music Ducking

1. **`relay_meta.json` Voice-Swap Hash Tracking (Cell 5 — All 3 Notebooks):**
   - Extend `record_clip_relay_meta` with optional `voice_mode: str = "native"` and `voice_swap_hash: str | None = None` (backward-compatible defaults so every existing FS-042/FS-043 call succeeds unchanged!).
   - Extend `check_clip_dialogue_hash_match` (or add sibling `check_clip_audio_fingerprint_match`) used by `should_reuse_standalone_clip_checkpoint` and `resolve_relay_chain_execution_plan` so modifying a clip's `voice_id`, `master_ref.wav`, `rvc_model_gcs_path`, `pitch_shift_semitones`, or `room_acoustics_preset` deterministically invalidates cached standalone/relay checkpoints.
2. **Batch Cross-Channel Isolation (`notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 5 — `EC-15`):**
   - Default fallback profile when both `episode_doc["render_profile"]` and `job_doc["render_profile_id"]` omit a profile: `"turbo_8step"` (aligned with `DEFAULT_RENDER_PROFILE_ID`), while strictly honoring explicit `"base_20step"`, `"base_30step"`, `"realism_30step"`, `"turbo_8step"`.
   - Per-episode state reset at the top of every `while True` job iteration: fresh `eff_ref_image_max_edge_px`, `eff_scheduler`, `use_realism_lora`, `use_turbo`, `steps`, `staged_comfy_files = []`, `staged_rvc_files = []`.
   - In the `finally:` block of every job iteration: unlink all `staged_comfy_files` (visual refs, `master_ref.wav`, `guide_32k.wav`, mask PNGs, temp vocal/residual FLACs) AND any staged `staged_rvc_files` in `ComfyUI/models/TTS/RVC/`, plus `shutil.rmtree(job_work_dir, ignore_errors=True)`.
   - Structural vs. transient error classification in Batch:
     - `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`), `COMFYUI_VERSION_TOO_OLD` (`EC-12`), `INVALID_REF_IMAGE_MAX_EDGE_PX` -> `StructuralJobError` (`retryable=False`, fail fast immediately without wasting retries!).
     - `VOICE_SWAP_EMPTY_VOCAL_STEM` (`EC-04`) -> fail fast with actionable diagnostic message (`error_code="VOICE_SWAP_EMPTY_VOCAL_STEM"`, `retryable=False` on identical fixed seed so operator re-rolls seed cleanly instead of looping identically!).
3. **Episode Stitching Music Ducking (`Engine C6` & `Batch C5` `stitch_episode_with_music_bed`):**
   - Update `has_dialogue_locked_clips` (keeping variable semantics backward compatible) to trigger speech-aware `10–14 dB` music ducking (`sidechaincompress=threshold=0.02`, ratio `5.0..8.0`) whenever ANY clip has `dialogue_track.mode == "voice_studio_locked"` **OR** `voice_mode in ("voice_swap", "precision_override")` **OR** `dialogue_mode == "dialogue_allowed"`.

---

## 4. Dependency Graph & Execution DAG

### 4.1 Stage 3 Implementation Execution DAG (For `architecture-implementer`)

Because `architecture-implementer` is the single Stage 3 owner across all 4 production files + test suites, the DAG below explicitly separates **sequential blocking prerequisites** from **parallelizable implementation/verification units**:

```mermaid
flowchart LR
    subgraph P0["Phase 0: Staging & Profile Alignment (Sequential Root)"]
        T0["T0: platodoom/films_colab.py<br/>Fix _align_manifest_for_target_profile talking-clip LoRA guard;<br/>add SCHEDULER stamp + FS-046 stage metadata;<br/>fix _queue_requires_turbo_preload alias"]
    end

    subgraph P1["Phase 1: Core Shared Notebook Primitives (Design Once, Apply Identically)"]
        T1["T1: Engine Notebook (Canonical Reference)<br/>C1 flags + C2/C3 packs & <=5s preflight<br/>+ C4 server >=0.49.1 & node probe<br/>+ C5 <=1536 cap, Hard Audio Lock, 4-Stage Voice Swap,<br/>offload_minimax_vram_for_voice_swap, relay_meta<br/>+ C6 voice_swap music ducking"]
    end

    subgraph P2["Phase 2: Parallel Parity Rollout Across Sibling Notebooks"]
        T2A["T2A: Turbo8 Notebook (6 cells)<br/>Mirror C2/C3/C4 preflight + C5 <=1536 cap,<br/>Voice Swap (8-step Turbo default),<br/>Hard Audio Lock, EC-14 chained relay"]
        T2B["T2B: Batch Notebook (6 cells)<br/>Mirror C2/C3/C4 preflight + C5 <=1536 cap,<br/>Voice Swap, Hard Audio Lock, base_20step simple,<br/>EC-15 cross-channel isolation & finally cleanup,<br/>voice_swap music ducking"]
    end

    subgraph P3["Phase 3: Parallel Contract Verification & Regression Evolution"]
        T3A["T3A: New tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py<br/>Full EC-03/04/06/07/09/10/12..16 + graph AST + execution tests"]
        T3B["T3B: Evolve test_fs042_part3 (AST-scoped /free)<br/>& test_fs043_part4 (T3 Hard Audio Lock)"]
    end

    subgraph P4["Phase 4: Full Verification Gate (Sequential Final Gate)"]
        T4["T4: Run Full Pytest Suite<br/>FS-046 P1/P2/P3 + FS-043 P4 + FS-042 P3/P4 + FS-038 P2 + Batch UI<br/>Verify 0 custom_nodes, exact cell counts (7/6/6),<br/>5-nb watermarker SHA-256, 183-entry bundle parity"]
    end

    T0 --> T1
    T1 --> T2A
    T1 --> T2B
    T2A --> T3A
    T2B --> T3A
    T2A --> T3B
    T2B --> T3B
    T3A --> T4
    T3B --> T4
```

### 4.2 Colab Live Runtime Execution DAG (Per-Episode & Per-Clip Parallelism vs. Serialization)

```mermaid
flowchart TD
    R0["SEQUENTIAL: Cell 1 GCS Auth + GPU VRAM Probe (>=21 GiB)"]
    R1["SEQUENTIAL: Cell 2 Clone ComfyUI (>=0.49.1) + 4 Node Packs + Pip Install"]
    R2["SEQUENTIAL GATE (<=5s): verify_comfyui_and_node_packs_preflight()<br/>Aborts BEFORE 30-60 GB HF downloads on version/pack breach"]
    R3["SEQUENTIAL: Cell 3 HF Weight Downloads (Parallelized per-file transfer; skip Realism LoRA if base_20step or all talking)"]
    R4["SEQUENTIAL GATE (<=5s once up): Cell 4 ComfyUI Server (--cache-none) + /system_stats >=0.49.1 + 40 Nodes Probe"]

    subgraph ClipPrep["Per-Clip Preparation (Parallel Network I/O)"]
        P_DL["PARALLEL (ThreadPool max_workers=8):<br/>Download visual refs + voice_swap master_ref.wav + voice_meta.json + optional RVC .pth<br/>OR precision_override guide_32k.wav + master_48k.wav"]
        P_IMG["CPU Prep: stage_reference_image_for_comfy(max_edge_px<=1536)<br/>+ align_wav_32k_to_800_samples + write_hard_audio_denoise_mask_png"]
        P_DL --> P_IMG
    end

    subgraph GPUCrit["GPU Critical Path (STRICTLY SEQUENTIAL — Prevents L4 24 GB OOM)"]
        G_H3["GPU Pass 1: MiniMax-H3 Ref2VA (~18-21 GB VRAM)<br/>Voice Swap: 0 ref_audios, 0 LoRA | Precision Override: Hard Audio Lock mask=0/1"]
        G_FREE["VRAM Handoff (Voice Swap / Precision Override ONLY):<br/>offload_minimax_vram_for_voice_swap() -> POST /free"]
        G_SEP["GPU Pass 2 (Sub-graph A, ~1.8 GB VRAM, 2-4s):<br/>VocalRemovalNode (Mel-Band RoFormer FP16)"]
        G_GATE["CPU Fail-Fast Gate (<50 ms, EC-04):<br/>assert_vocal_stem_audible() (Voice Swap) OR prepare_precision_override_ambient_bed()"]
        G_CONV["GPU Pass 3 (Sub-graph B, <=3.5 GB VRAM, 5-12s):<br/>SeedVCRun / RVC v2 -> AudioReverb -> AudioMerge -> AudioAdjustVolume(-1 dB)"]
        G_H3 --> G_FREE --> G_SEP --> G_GATE --> G_CONV
    end

    R5["SEQUENTIAL: Headroom Limit + verify_output_audio_quality_and_parity (TP<=-1.0dBFS, |a-v|<=0.10s)<br/>-> Write-Ahead GCS Upload + relay_meta.json"]
    R6["SEQUENTIAL: Assemble Chains -> stitch_episode_with_music_bed (speech-ducked) -> Watermark -> {Web Delivery Packaging}"]

    R0 --> R1 --> R2 --> R3 --> R4 --> P_DL
    P_IMG --> G_H3
    G_CONV --> R5 --> R6
```

**Explicit Parallel vs. Sequential Execution Rules:**
- **Parallelizable:**
  1. GCS asset fetches within a clip (`download_many_parallel(..., max_workers=8)` for visual refs, Voice Studio `master_ref.wav`, `voice_meta.json`, optional RVC `.pth`, and Precision-Override WAV pairs).
  2. During Stage 3 implementation: parity rollout to `Turbo8` & `Batch` after canonical `Engine` verification; authoring `test_fs046_part3_colab_voice_swap_and_hard_lock.py` alongside evolving `test_fs042` / `test_fs043`.
- **Strictly Sequential (Safety & Hardware Invariants):**
  1. `verify_comfyui_and_node_packs_preflight` MUST execute **before** Cell 3 downloads HF weights (`EC-12`, `<= 5 s`).
  2. `verify_comfyui_server_preflight` MUST pass **before** Cell 5 starts any clip render (`EC-12`).
  3. On Colab L4 (24 GB): `MiniMax-H3 Render` -> `offload_minimax_vram_for_voice_swap` -> `Sub-graph A (VocalRemovalNode)` -> `EC-04 Energy Gate` -> `Sub-graph B (Voice Conversion + AudioReverb + AudioMerge)` MUST run **strictly sequentially** so MiniMax-H3 (`~20 GB`) and Voice Swap (`<= 3.5 GB`) NEVER overlap in GPU VRAM (`<= 4.5 GB` peak swap VRAM, zero OOM).
  4. Within an FS-042 relay chain (`Clip 1 -> Clip 2 -> ... -> Clip K`): each clip's MiniMax-H3 pass depends on Clip `i-1`'s verified `tail_video.latent` & `tail_audio.latent` batons, and write-ahead GCS commit happens per clip before advancing.

---

## 5. Comprehensive Verification Matrix (Mandatory `{correct required outputs}` for Stage 3)

`architecture-implementer` MUST verify every item below via executed pytest tests (real AST/JSON parsing + real helper execution + real Pillow/FFmpeg/WAV/FLAC synthesis — zero shallow mocks of local media transforms):

| Test Group | Target File(s) | Exact Measurable Assertion (`{correct required outputs}`) |
|---|---|---|
| **V1. Startup Preflight & ComfyUI `>= 0.49.1` (`EC-12`)** | All 3 notebooks Cells 2, 3, 4 | `parse_comfyui_semver` + `verify_comfyui_and_node_packs_preflight` fails fast (`COMFYUI_VERSION_TOO_OLD`) on `"0.48.0"` / `"0.49.0"` and passes on `"0.49.1"` / `"0.50.2"`; fails fast (`COMFYUI_MISSING_NODE_PACK`) when any pack is absent; Cell 2 executes preflight BEFORE Cell 3 HF download; Cell 4 `verify_comfyui_server_preflight` checks `/system_stats >= (0, 49, 1)` + all 29 core + 8 voice-swap + 3 hard-lock nodes and aborts with exact missing node names. |
| **V2. L4 `<= 1536 px` Reference Cap (`F-07`, `EC-13`)** | All 3 notebooks Cell 5 | `4096×4096` unpinned ref -> `1536×1536` (`resized=True`); `3000×2000` -> `1536×1024` (exact `3:2` aspect preserved); `1170×1511` -> verbatim copy (`resized=False`, exact SHA-256 preserved); `800×600` -> NEVER upscaled; `4000×3000` pinned `start_frame` -> aspect-cropped & capped `<= 1536 px`; invalid `ref_image_max_edge_px=2048` fails fast. |
| **V3. 20-Step Stock Base & Talking-Clip Realism Guard (`F-05`, `§5.3`, `EC-07`)** | Engine, Batch, `films_colab.py` | `base_20step` graphs emit `steps=20`, `sampler_name="res_multistep"`, `scheduler="simple"`, `shift_video=12.0`, `shift_audio=3.0`, zero node `"17"` Realism LoRA, zero Turbo LoRA; `voice_swap` & `dialogue_allowed` clips under `realism_30step` strip `r34l1sm` and bypass node `"17"` cleanly in BOTH notebooks AND `films_colab.py:_align_manifest_for_target_profile` (passing `validate_episode_manifest` cleanly). |
| **V4. 4-Stage Voice-Swap Pipeline (`§3.2–§3.4`, `EC-03`, `EC-04`, `EC-06`, `EC-16`)** | All 3 notebooks Cell 5 | (a) Silent/`native` clip bypasses voice swap (`0` swap calls, `0` `/free` calls, `EC-03`). (b) `voice_swap` MiniMax-H3 graph emits `0` `ref_audios.*`, `0` `MiniMaxH3AddGuide(audio=...)`, `0` Realism LoRA. (c) Missing/empty GCS `master_ref.wav` or RVC `.pth` fails fast `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`). (d) `offload_minimax_vram_for_voice_swap` sends `POST /free` (`unload_models=True, free_memory=True`) before Sub-graph A. (e) Sub-graph A wires `LoadAudio -> VocalRemovalNode(MelBandRoformer_fp16) -> 2x SaveAudioAdvanced`. (f) Near-silent vocal FLAC fails fast `VOICE_SWAP_EMPTY_VOCAL_STEM` (`EC-04`). (g) Sub-graph B wires `SeedVCRun` (`auto_f0_adjust=True` when pitch None; `semi_tone_shift` when set, `EC-16`) OR `LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode` -> `AudioReverb` (exact `subtle_room`/`hallway`/`outdoor`/`dry` params, `tail=0.0`) -> `AudioMerge(add, residual_foley)` -> `AudioAdjustVolume(-1)` -> `SaveAudioAdvanced`. (h) Clipping (`> -1.0 dBFS`) fails fast `AUDIO_CLIPPING_BREACH`; duration drift (`> 0.10 s`) fails fast `AUDIO_VIDEO_PARITY_BREACH`. |
| **V5. Opt-In Precision Override Hard Audio Lock (`§4`, `EC-09`, `EC-10`)** | All 3 notebooks Cell 5 | (a) Unaligned 32 kHz WAV (`1000` samples) tail-pads to `1600` samples (`% 800 == 0`, `crop_input=False`, `0` leading samples dropped, `EC-10`). (b) Mask PNG is exact `(W=T_40, H=2)` with pixel `0` strictly on `speech_token_spans` and `255` on `silent_spans` (`EC-09`). (c) MiniMax-H3 graph emits `LoadAudio -> VAEEncodeAudio -> LoadImage -> ImageToMask(red) -> SetLatentNoiseMask -> LTXVSeparateAVLatent -> LTXVConcatAVLatent -> SamplerCustomAdvanced` and **ZERO** `MiniMaxH3AddGuide(audio=...)` (works on standalone, `chain_root`, `chain_interior`, `chain_terminal` while preserving `MiniMaxH3LatentTailGuide` & `65`-token `tail_audio` baton). (d) Post-render Precision Override wires Stage 3 `AudioReverb` + continuous ambient bed via stock `AudioMerge` (`EC-09`). |
| **V6. FS-042 Chained Relay (`EC-14`) & FS-045 Batch Isolation (`EC-15`)** | All 3 notebooks Cell 5, `films_colab.py` | (a) Mixed silent + Voice-Swap chain preserves exact visible sample counts (`0.000 ms` drift), leaves `tail_video.latent` / `tail_audio.latent` untouched, and invalidates checkpoints cleanly on `voice_swap_hash` change. (b) Batch resets all per-episode voice/room/profile/mask state across consecutive multi-channel episodes and unlinks staged voice/RVC/mask files in `finally`. (c) Zero `custom_nodes` in repo; exact cell counts `(7, 6, 6)`; 5-notebook byte-identical watermarker; `test_fs038`, `test_fs042`, `test_fs043`, `test_fs046_part1`, `test_fs046_part3` all 100% green. |

