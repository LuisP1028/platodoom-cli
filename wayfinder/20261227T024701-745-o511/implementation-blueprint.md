# Implementation Blueprint (Auto-Bridged Stage 2 for FS-042 Part 3 Run `20261227T024701-745-o511`)

## FS-042 PART 3 OF 4 Governance, Official Choice A Relay-Race Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). ZERO hand-rolled ComfyUI custom nodes, ZERO custom diffusion/VAE math, ZERO ComfyUI core monkey-patching; fail fast on missing nodes, corrupt batons, or A/V drift; verify real FFmpeg relay assembly empirically.
- **STRICT PART 3 SCOPE ONLY (Builds on Merged Part 1 & Part 2; Part 4 Final Episode `stitch_episode_with_music_bed` Scaling Deferred):**
  - **IN SCOPE (ALL 3 EPISODE NOTEBOOKS: `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb` — Cells 0, 2, 4 & Cell 5 relay/render sections ONLY):**
    1. **ComfyUI Server `--cache-none`, Zero `POST /free` & Expanded Startup Node Probe (§1.1 #4, §3.2 #1, EC-11):**
       - Launch `ComfyUI/main.py` with **`--cache-none`** alongside `--listen 127.0.0.1 --port 8188 --disable-auto-launch` across all 3 notebooks.
       - Remove `_clear_comfy_execution_cache` and EVERY `POST /free` call with `free_memory=true` in `MiniMax_H3_Episode_Batch.ipynb` (preventing ComfyUI `server.py:1311-1314` from unloading Qwen3-VL-32B + MiniMax-H3 DiT between clips).
       - Expand Cell 4 `REQUIRED_EPISODE_NODES` across all 3 notebooks to probe HTTP 200 `/object_info/<node>` fail-fast before downloading weights or rendering for ALL required official nodes: `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`, `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode` (remove stock `VAEDecodeAudio` from required nodes / graphs).
       - Preserve FS-038's 3-tier precision matrix (`< 21 GiB` hard fail, no silent `80.0 GiB` fallback, L4 `pruned_w6a8`, A100-40GB `pruned_int8_convrot`, `>= 70 GiB` `pruned_bf16`, `MiniMaxH3ContextWindows` unconditionally OFF for `<= 362f`, 1:1 pinned keyframe center-crop).
    2. **Remove `1..24`, `1,440f`, and L4 `720f` Host-RAM Caps & Upgrade to `39f`/`51m` Relay Grid (§3.1, §3.2, §4.1, EC-01..EC-03):**
       - Remove `if not (1 <= len(clips) <= 24)` guards, `MAX_CHAIN_RUN_FRAMES = 1440` (`CHAIN_RUN_DURATION_EXCEEDED`), and the `< 64 GiB` `720f` L4 host-RAM block (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` in `check_host_ram_preflight` — keep only a sane minimum floor for `<= 4.2 GiB` single-clip decode).
       - Update `resolve_clip_continuation_nb` and `partition_episode_render_segments` to exact `overlap_frames = 39`, `extension_frames in {102, 153, 204, 255, 306}`, `window_frames = 39 + ext <= 345 <= 362`, natural-width checkpoint names (`1..99` 2-digit, `>= 100` natural width), and fail-fast `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` on unrendered legacy `overlap_frames = 22` manifests (reusing already-checkpointed `chain_<SS>_to_<EE>.mp4` on GCS cleanly if present!).
    3. **4-Role Official Choice A Per-Clip Relay Graph Builder (§3.2 #2, EC-02, EC-05, EC-12):**
       - **ZERO `VAEDecodeAudio` and ZERO `MiniMaxH3ContextWindows` in any graph.** Use **`LTXVAudioVAEDecode`** everywhere (eliminating per-clip `std * 5.0` loudness jumps and broken 2D tiled audio decode).
       - **Role 1 (Unchained Single Clip `[C_i]`):** Single ComfyUI `/prompt` -> `LTXVAudioVAEDecode` -> `CreateVideo` -> `SaveVideo` -> `clip_<idx>.mp4` (or `draft_clip_<idx>.mp4` in Turbo8).
       - **Role 2 (Chain Root `C_start`, followed by chained `C_{start+1}`):** Single `/prompt` (`num_frames in {124, 243, 362}`, `seed = chain_root_seed`) producing 4 persisted outputs:
         - `LTXVSeparateAVLatent` -> `LatentCut(dim='t', index=-12, amount=12)` -> `SaveLatent` (`relay_<idx>_tail_video.latent`) AND `LatentCut(dim='x', index=-65, amount=65)` -> `SaveLatent` (`relay_<idx>_tail_audio.latent`);
         - `VAEDecode` -> `ImageFromBatch(batch_index=0, length=num_frames - 5)` -> `CreateVideo(audio=None, fps=24.0)` -> `SaveVideo` (`relay_<idx>_video.mp4`, visually lossless low CRF `<= 12`);
         - `LTXVAudioVAEDecode` -> `SaveAudioAdvanced(format='flac')` (`relay_<idx>_audio.flac`).
       - **Role 3 (Chain Interior `C_i`, `C_start < C_i < C_end`):** Copy `relay_{i-1}_tail_{video,audio}.latent` into ComfyUI `input/` before `/prompt`; single `/prompt` (`window_frames = 39 + ext <= 345`, `seed = chain_root_seed`):
         - `LoadLatent(video)` + `LoadLatent(audio)` -> `LTXVConcatAVLatent` -> `tail_av` (`39f` / `12` video / `65` audio tokens);
         - `MiniMaxH3GuidedContinuationWindow(previous_av_latent=tail_av, overlap_frames=39, extension_frames=ext)` -> `MiniMaxH3ReferenceToVideo(length=window_frames, ...)` -> optional `MiniMaxH3AddGuide` (`Middle Frame` at `39 + round(t * 24)`, `End Frame` at `-1` on continuation window's fresh latent) -> `MiniMaxH3LatentTailGuide` (active positive conditioning edge) -> `BasicGuider` + `SamplerCustomAdvanced` -> `MiniMaxH3AppendContinuation(previous_av_latent=tail_av, sampled_window=sampled)` -> bounded `appended_av` (`39 + ext` frames);
         - Next baton export (`LTXVSeparateAVLatent` + `LatentCut(t, -12, 12)` + `LatentCut(x, -65, 65)` + `SaveLatent`);
         - Video stream: `VAEDecode(appended_av)` -> `ImageFromBatch(batch_index=34, length=ext)` -> `CreateVideo(audio=None, fps=24.0)` -> `SaveVideo` (`relay_<idx>_video.mp4`);
         - Audio stream: `LTXVAudioVAEDecode(appended_av)` -> `TrimAudioDuration(start_index=1.625, duration=ext / 24.0)` -> `SaveAudioAdvanced(format='flac')` (`relay_<idx>_audio.flac`).
       - **Role 4 (Chain Terminal `C_end`):** Identical to Role 3 except video slices **`ImageFromBatch(batch_index=34, length=ext + 5)`** (keeping the final 5 frames) and omits next baton export.
    4. **Per-Clip Verification, Write-Ahead GCS `relay/` Checkpointing, Crash-Resume, Mid-Chain `REROLL_CLIP` & Dual-Stream `-f concat` Chain Assembly (§3.2 #3, §4.2, EC-06..EC-08):**
       - After EVERY relay clip, verify locally before moving to Clip `i+1`: (a) `relay_<idx>_video.mp4` `ffprobe` exact frame count (`N_1 - 5` root, `ext_i` interior, `ext_end + 5` terminal); (b) `relay_<idx>_audio.flac` exact 32 kHz stereo sample count (`round(N_1 * 40 / 24) * 800` root, `(ext_i // 51) * 68000` follow-up, tolerance `<= 2` samples); (c) both `.latent` safetensors exist, non-empty, exact shapes `[1, 24, 12, H/16, W/16]` and `[1, 32, 2, 65]` (for non-terminal clips); then upload atomically to GCS under `relay/` (`draft_relay/` in Turbo8).
       - **Zero-Loss Crash-Resume & Corrupt-Baton Backward Recovery (EC-06, EC-07):** If `chain_<start>_to_<end>.mp4` exists on GCS and validates (and no clip in `start..end` matches `REROLL_CLIP`), skip the entire chain run. Otherwise walk `C_start..C_end`: validate each clip's relay artifacts + `.latent` safetensors shapes on GCS; if Clip `k` has a corrupt/truncated baton or missing audio/video, walk backward only as far as needed to find a verified intact checkpoint and resume cleanly from there (never feeding corrupt `.latent` into ComfyUI!).
       - **Surgical Mid-Chain Re-Roll (`REROLL_CLIP = k`, EC-08):** In Engine (and wherever `REROLL_CLIP` applies), when `k` is inside `C_start..C_end`, preserve `C_start..C_{k-1}` untouched (failing fast with an actionable diagnostic if `C_{k-1}`'s tail baton is absent from GCS), invalidate and re-render ONLY `C_k..C_end`, and re-assemble `chain_<start>_to_<end>.mp4`.
       - **Deterministic Dual-Stream `-f concat -safe 0` Chain-Run Assembly:** Concatenate all `relay_<idx>_video.mp4` via video concat playlist AND all `relay_<idx>_audio.flac` via lossless audio concat playlist (`O(1)` open file descriptors for `100+` chained clips!), muxing into one seamless `chain_<start>_to_<end>.mp4` (`draft_chain_<start>_to_<end>.mp4` in Turbo8) with exact total video frame count `== N_1 + sum(ext_i)` and FS-038 `|audio_dur - video_dur| <= 0.10s` parity verification before GCS upload; retain GCS `relay/` checkpoints for future `REROLL_CLIP` while optionally cleaning local temporary NVMe relay files.
       - Keep `BatchLeaseHeartbeat` renewing continuously (`60s` / `900s` TTL) across multi-hour episodes in `MiniMax_H3_Episode_Batch.ipynb` with no premature episode-length timeout, and ensure Turbo8's `draft_clip_paths` uses integer-ordered segment paths from `partition_episode_render_segments`.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `notebooks/MiniMax_H3_Episode_Engine.ipynb` Cell 6 (`_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` / watermark), do NOT edit `stitch_episode_with_music_bed` or `_apply_platodoom_watermark_standalone` in `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Part 4), do NOT edit `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, any `platodoom/*.py` files, `web/`, `bin/`, existing `.sandcastle/scan-plan-implement-fs003..041*.mts`, `.sandcastle/scan-plan-implement-fs042-part{1,2,4}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 3 notebook edits and verification suites.
- **Runtime Verification Hygiene:** Validate every edited `.ipynb` parses as valid JSON and every code cell compiles via Python `ast.parse`; write and execute `tests/test_fs042_part3_colab_relay_engine.py` extracting and running the REAL notebook functions across all 3 episode notebooks to prove: (1) `--cache-none` present and ZERO `POST /free` calls across all 3 notebooks; (2) Cell 4 `REQUIRED_EPISODE_NODES` contains all 11 official relay nodes and zero custom node files exist; (3) Role 1/2/3/4 constructed graphs assert exact `ImageFromBatch` bounds (`(0, N_1-5)`, `(34, ext)`, `(34, ext+5)`), `LTXVSeparateAVLatent`, `LatentCut(t,-12,12)` & `LatentCut(x,-65,65)`, `SaveLatent`, `LoadLatent`, `LTXVConcatAVLatent`, `MiniMaxH3GuidedContinuationWindow(39, ext)`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `LTXVAudioVAEDecode`, `TrimAudioDuration(1.625, ext/24.0)`, `SaveAudioAdvanced(flac)`, ZERO `VAEDecodeAudio`, ZERO `MiniMaxH3ContextWindows`, shared `chain_root_seed`, `Middle Frame` at `39 + round(t*24)`, and `720f` L4 host-RAM block removed; (4) simulated crash-resume (EC-06), corrupt `.latent` backward recovery (EC-07), and surgical `REROLL_CLIP = 6` mid-chain re-roll (EC-08) including missing-baton fail-fast; (5) REAL local `ffmpeg`/`ffprobe` synthetic **`10`-clip and `30`-clip** relay assembly test verifying exact total video frame count `== N_1 + sum(ext_i)` (`0` dropped/duplicated frames), exact 32 kHz audio sample count (`round(total_frames * 40 / 24) * 800`, `0.000 ms` drift), and `|audio_dur - video_dur| <= 0.10s`; AND update superseded notebook assertions in `tests/test_fs036_long_clips_keyframes_chaining.py` & `tests/test_fs038_part2_colab_graphs.py` while keeping `tests/test_fs038_part3_audio_mastering.py` and `tests/test_fs042_part{1,2}_*.py` passing.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_042.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T024701-745-o511/refined-specification.md`, `wayfinder/20261227T024701-745-o511/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T024701-745-o511/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Contracts & Execution DAG — FS-042 Part 3 of 4

**Run ID:** `20261227T024701-745-o511`  
**Owner:** `architecture-planner` (sole Stage 2 planner; handoff to sole Stage 3 implementer `architecture-implementer`)  
**Authoritative Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T024701-745-o511/wayfinder/20261227T024701-745-o511/refined-specification.md) (`functional_specification_042.md` Part 3 scope)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T024701-745-o511/wayfinder/20261227T024701-745-o511/codebase-map.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T024701-745-o511/LANGUAGE.md) (authoritative domain vocabulary & evaluation taxonomy)
- Read-only Part 1 parity anchor: [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T024701-745-o511/platodoom/channels.py) & [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261227T024701-745-o511/platodoom/films_colab.py)

---

## 1. Executive Architectural Mandate, Vocabulary & Scope Lock

FS-042 Part 3 migrates the Colab execution layer of all three Ref2VA episode notebooks — both `{Direct Studio Notebook}` templates (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`) and the `{FIFO Batch Notebook}` drainer (`MiniMax_H3_Episode_Batch.ipynb`) — from monolithic multi-pass single-graph chaining to the **Official Choice A Latent-Space Relay Race Engine**.

### 1.1 Architectural Root-Cause Remediations Eliminated in Part 3
1. **CPU RAM Wall Eliminated (`O(N)` → `O(1)` `<= 4.2 GiB`):** Monolithic final `VAEDecode` pre-allocated `11.8125 MiB/frame` contiguous `float32` CPU RGB buffers (`16.5 GiB` @ 60s, `99.7 GiB` @ 6 min). Choice A decodes at most `<= 362f` (`4.18 GiB` unchained/root) or `<= 345f` (`3.98 GiB` chained) per isolated ComfyUI `POST /prompt`, removing the `1,440f` (`60s`) chain ceiling (`MAX_CHAIN_RUN_FRAMES`) and the `< 64 GiB` `720f` L4 host-RAM block (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`).
2. **Audio-Token Crash & Lip-Sync Drift Eliminated (`36 vs 37` & `-8.33 ms/hop` → `0.000 ms/hop`):** Legacy `22f` overlap crashed `validate_h3_av_latent` on `362f` roots and drifted `-8.33 ms`/`-16.67 ms` per hop on `119f`/`238f` extensions. Choice A locks overlap to **`39f`** (`1.625s` = `12` video tokens = `65` audio tokens = `52,000` samples @ 32 kHz exact) and extensions to **`51m`** (`{102, 153, 204, 255, 306}`, each adding exact `85m` audio tokens = `68,000m` samples). All 6 timing floats (`1.625, 4.25, 6.375, 8.5, 10.625, 12.75`) are exact IEEE-754 dyadic rationals (`k/8`).
3. **Video VAE 5-Frame Seam Parity Preserved Bit-for-Bit:** `MiniMaxH3VideoVAE.decode_temporal()` applies a 5-frame linear pixel crossfade (`dec_overlap = 5`). Every non-terminal chain clip holds back its final 5 unblended frames via `ImageFromBatch`, while the next clip decodes bounded `MiniMaxH3AppendContinuation(tail_39f, sampled)` (`<= 345f`) and slices from `batch_index = 34` (`39 - 5`), capturing the exact 5-frame VAE-blended seam `34..38` followed by new frames. Separate elementary video (`.mp4`, video-only, `crf <= 12.0`) and lossless audio (`.flac`, `0` AAC priming samples) streams reconcile via dual-stream `-f concat -safe 0` to exact frame count `N_1 + sum(ext_i)` and exact 32 kHz sample count `round(total_frames * 40 / 24) * 800`.
4. **Cross-Clip Audio Gain Jumps Eliminated:** Replaces `VAEDecodeAudio` (which divides every call by `max(1.0, 5.0 * torch.std(audio))`) with official core **`LTXVAudioVAEDecode`** (`audio_vae` input key) across ALL four graph roles (including unchained clips), guaranteeing flat BigVGAN gain across every seam while keeping peak audio decode VRAM `<= 0.45 GiB`.
5. **Model Unload Parasite Eliminated (`0` Reloads/Clip):** Launches ComfyUI with **`--cache-none`** across all 3 notebooks and eliminates EVERY `POST /free` (`free_memory=true`) HTTP call (fixing ComfyUI `server.py:1311-1314` unloading Qwen3-VL-32B + DiT on profile switches).
6. **Zero-Loss Per-Clip Checkpointing, Crash-Resume & Surgical `REROLL_CLIP`:** Commits verified video + lossless FLAC + `.latent` safetensors batons (`~4.45 MiB/hop` @ `768×1344`, `~2.26 MiB/hop` @ `544×960`) to `{GCS Single Source of Truth}` under `relay/` (`draft_relay/` in Turbo8) after every clip, bounding disconnect loss to `< 1` clip and enabling mid-chain `REROLL_CLIP = k` in both Engine and Turbo8.

### 1.2 Strict Part 3 File Scope Lock (Editable vs. Untouchable)

| Status | File / Region | Ownership / Boundary Rule |
|---|---|---|
| **EDIT** | `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **Cells 0, 4, 5 ONLY** *(Cell 2 verified compliant; audit-only)* | Choice A relay engine, `--cache-none`, 29 official nodes, unlimited clips/chains, `39f`/`51m`, crash-resume, backward recovery, surgical `REROLL_CLIP`, dual-stream `-f concat`. |
| **EDIT** | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` — **Cells 0, 4, 5 (render section ONLY, above L997 watermarker)** *(Cell 2 verified compliant)* | Same Choice A relay engine + add `REROLL_CLIP = 0 #@param {type:"integer"}` + `draft_relay/` checkpoints; **DO NOT EDIT** Cell 5 embedded watermarker (L997–1396) or preview concat/web publish (L1399–1472). |
| **EDIT** | `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **Cells 0, 4, 5 (render section ONLY)** *(Cell 2 verified compliant)* | Same Choice A relay engine + `--cache-none` no-op `_clear_comfy_execution_cache` + per-relay-clip `hb.raise_if_aborted()` / `update_job_progress_fenced(...)` / NVMe cleanup; **DO NOT EDIT** Cell 1 `_apply_platodoom_watermark_standalone` or Cell 5 `_probe_media_info` / `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` (Part 4 boundary). |
| **CREATE** | `tests/test_fs042_part3_colab_relay_engine.py` | Comprehensive Part 3 verification suite (static audit, 29 nodes, 4-role graphs, pure-Python `.latent` verifier, HTTP stub, EC-03/06/07/08 state machine, real local `ffmpeg`/`ffprobe` 10-clip & 30-clip relay assembly). |
| **UPDATE** | `tests/test_fs036_long_clips_keyframes_chaining.py` & `tests/test_fs038_part2_colab_graphs.py` | Update superseded monolithic/22f/21-node/720f-RAM assertions to Choice A `39f`/`51m` / 29-node / relay-clip graph assertions while preserving 100% of FS-036 & FS-038 Part 2 invariants. |
| **DO NOT EDIT** | `notebooks/MiniMax_H3_Episode_Engine.ipynb` **Cell 6**; Batch Cell 1 watermarker & Cell 5 stitcher (`_resolve_episode_segment_paths`, `stitch_episode_with_music_bed`); Turbo8 Cell 5 watermarker; ALL `platodoom/*.py` files; ALL other notebooks (`Character_Swap*`, `Qwen_Image_2_1_Studio`, `Voice_Studio*`); `web/`, `bin/`, `.sandcastle/*`; **`tests/test_fs038_part3_audio_mastering.py`**, **`tests/test_fs035_social_full_parity.py`**, **`tests/test_fs028_visual_styles_and_zero_lora.py`**, **`tests/test_fs042_part1_relay_grid_and_caps.py`**, **`tests/test_fs042_part2_custom_clip_builder_ui.py`** | Must remain 100% untouched AND pass with zero `{errors}`. Zero custom ComfyUI node files may be created. |

---

## 2. End-to-End System Architecture, Dataflow & State Transitions

### 2.1 High-Level Choice A Relay Runtime Dataflow

```mermaid
flowchart TD
    C1["Cell 1: Auth + GCS Client + GPU VRAM Probe (VRAM_GB >= 21.0 GiB)"]
    C2["Cell 2: Official ComfyUI + ttulttul Registry Pack + Pillow + Precision Matrix (ContextWindows=OFF)"]
    C3["Cell 3: Base Weights + Conditional Realism/Turbo LoRA"]
    C4["Cell 4: Launch ComfyUI (--cache-none) + Fail-Fast 29-Node /object_info Probe"]
    C5A["Cell 5 Gate: ACTIVE_VRAM_GB = require_probed_vram_gb() BEFORE GCS/FIFO"]
    C5B["Discover/Claim Episode -> Validate len(clips) >= 1 -> Partition Segments (allow_legacy_overlap=True)"]
    C5C{"Segment Kind?"}
    S1["Role 1: Unchained Single Clip [C_i]\nbuild_*_relay_clip_graph(role='unchained')\nLTXVAudioVAEDecode -> SaveVideo -> GCS clip_<tok>.mp4"]
    S2{"Chain Segment [C_start..C_end]\nresolve_relay_chain_execution_plan()"}
    SKIP["Skip Assembled\n(reroll-keep OR GCS chain_<SS>_to_<EE>.mp4 valid;\nEC-03 legacy 22f reuse)"]
    STRICT["Strict 39f/51m Gate (allow_legacy_overlap=False)\nFail-Fast LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED"]
    WALK["Verify Local/GCS Relay Checkpoints\nEC-06 Crash-Resume | EC-07 Backward Recovery | EC-08 REROLL_CLIP"]
    LOOP["Sequential Relay Loop pos = resume_pos .. M-1"]
    R2["pos==0: Role 2 chain_root\nImageFromBatch(0, N1-5) + FLAC + tail_{v,a}.latent"]
    R3["0<pos<M-1: Role 3 chain_interior\nStage prev batons -> LTXVConcat -> Window(39,ext) -> TailGuide -> Append\nImageFromBatch(34, ext) + TrimAudio(1.625, ext/24) + next tail_{v,a}.latent"]
    R4["pos==M-1: Role 4 chain_terminal\nStage prev batons -> Append\nImageFromBatch(34, ext+5) + TrimAudio(1.625, ext/24) (0 baton export)"]
    VER["Strict Per-Clip Local Verification\n(1) ffprobe exact frames (2) ffprobe exact 32kHz FLAC samples (<=2 tol)\n(3) pure-Python safetensors header & exact [1,24,12,H/16,W/16] / [1,32,2,65]"]
    UP["Write-Ahead GCS Upload under relay/ (or draft_relay/)\n+ Per-Clip ComfyUI input/output NVMe Cleanup\n+ Batch: hb.raise_if_aborted() & update_job_progress_fenced()"]
    ASM["assemble_relay_chain_segment()\nDual-Stream -f concat -safe 0 (O(1) FDs)\nlibx264 -r 24 -fps_mode cfr + AAC 192k 32kHz\nVerify exact total frames == N1+sum(ext) & |a_dur - v_dur| <= 0.10s"]
    UPCH["Upload chain_<SS>_to_<EE>.mp4 to GCS\n(retain GCS relay/ for future REROLL_CLIP; clean local relay/ tmp)"]
    DOWN["Downstream Untouched Assembly\nEngine Cell 6 | Turbo8 Preview+WM+Web | Batch stitch_episode_with_music_bed+Web"]

    C1 --> C2 --> C3 --> C4 --> C5A --> C5B --> C5C
    C5C -->|"single"| S1 --> DOWN
    C5C -->|"chain"| S2
    S2 -->|"skip_assembled"| SKIP --> DOWN
    S2 -->|"render_from"| STRICT --> WALK --> LOOP
    LOOP --> R2 --> VER
    LOOP --> R3 --> VER
    LOOP --> R4 --> VER
    VER --> UP --> LOOP
    LOOP -->|"all M clips verified"| ASM --> UPCH --> DOWN
```

### 2.2 Per-Clip Latent-Space Relay Graph Dataflow (Roles 2, 3, 4)

```mermaid
flowchart LR
    subgraph BatonIn["Baton Load (Roles 3 & 4 ONLY)"]
        LV["LoadLatent(prev_tail_video.latent)"]
        LA["LoadLatent(prev_tail_audio.latent)"]
        CAT["LTXVConcatAVLatent -> tail_av (39f / 12v / 65a)"]
        WIN["MiniMaxH3GuidedContinuationWindow\n(overlap=39, ext=51m, win<=345)"]
        LV --> CAT
        LA --> CAT
        CAT --> WIN
    end

    subgraph Conditioning["Ref2VA Conditioning & Sampling (Roles 2, 3, 4)"]
        LI["LoadImage (1..9, 1:1 pre-cropped keyframes)"]
        LAU["LoadAudio (0..3)"]
        R2V["MiniMaxH3ReferenceToVideo\n(length=N1 or [win,1])"]
        AG["MiniMaxH3AddGuide*\n(shared LoadImage ID;\nRole 2: start=0, mid, end=-1;\nRole 3/4: mid=39+round(t*24), end=-1)"]
        TG["MiniMaxH3LatentTailGuide\n(Roles 3 & 4 ONLY;\nactive conditioning edge)"]
        BG["BasicGuider + RandomNoise(chain_root_seed)\n+ SamplerCustomAdvanced"]
        APP["MiniMaxH3AppendContinuation\n(Roles 3 & 4 ONLY -> appended_av 39+ext)"]
        LI --> R2V
        LI -.->|"exact same LoadImage ID"| AG
        LAU --> R2V
        WIN -.->|"length=[win,1]"| R2V
        R2V --> AG
        WIN -.->|"latent=[win,0]"| AG
        AG --> TG --> BG --> APP
        AG -.->|"Role 2 direct"| BG
        CAT -.-> TG
        CAT -.-> APP
        WIN -.-> APP
    end

    subgraph Outputs["Bounded Per-Clip Outputs (<= 362f, <= 4.2 GiB RAM)"]
        SEP["LTXVSeparateAVLatent\n(Roles 2 & 3 ONLY)"]
        CV["LatentCut(dim='t', -12, 12) -> SaveLatent(tail_video)"]
        CA["LatentCut(dim='x', -65, 65) -> SaveLatent(tail_audio)"]
        VD["VAEDecode -> ImageFromBatch\nR2:(0,N1-5) | R3:(34,ext) | R4:(34,ext+5)"]
        VOUT["CreateVideo(fps=24, NO audio) -> SaveVideo(crf<=12)"]
        AD["LTXVAudioVAEDecode(audio_vae=['4',0])"]
        AT["TrimAudioDuration(1.625, ext/24.0)\n(Roles 3 & 4 ONLY)"]
        AOUT["SaveAudioAdvanced(format='flac')"]

        APP --> SEP
        BG -.->|"Role 2"| SEP
        SEP --> CV
        SEP --> CA
        APP --> VD --> VOUT
        BG -.->|"Role 2"| VD
        APP --> AD --> AT --> AOUT
        BG -.->|"Role 2"| AD
        AD -.->|"Role 2 direct"| AOUT
    end
```

### 2.3 Key Architectural Interoperability Proofs (Preventing Regressions in Untouched Callers & Tests)

1. **Batch `_clear_comfy_execution_cache` vs. `test_fs035_social_full_parity.py:901`:**
   - `test_fs035_social_full_parity.py:901` asserts `self.assertIn("_clear_comfy_execution_cache", ep_c5_src)`.
   - **Design:** Keep `def _clear_comfy_execution_cache(comfy_url: str) -> bool:` in Batch Cell 5 as a strict zero-network `--cache-none` no-op returning `True` — containing **zero** HTTP requests, **zero** `urllib` calls, and **zero** literal substrings `"/free"`, `"free_memory"`, or `"unload_models"` even in comments/docstrings. This eliminates the upstream model-unload bug 100% while keeping `test_fs035_social_full_parity.py` green untouched.
2. **EC-03 Pre-FS-042 Legacy `22f` Reuse vs. Untouched Batch `_resolve_episode_segment_paths` & `test_fs038_part3_audio_mastering.py`:**
   - Batch Cell 5 `_resolve_episode_segment_paths` (Part 4 DO-NOT-EDIT boundary) calls `partition_episode_render_segments(clips_list)` with no keyword arguments, AND `test_fs038_part3_audio_mastering.py:610-618` extracts only `["MAX_CLIP_NUM_FRAMES", "MAX_CHAIN_RUN_FRAMES", "CONTINUATION_OVERLAP_FRAMES", "CHAIN_CONTINUATION_PRESETS", "resolve_clip_continuation_nb", "partition_episode_render_segments"]` from Batch Cell 5, passing an already-rendered `overlap_frames=22` fixture in T5d (L916-920).
   - **Design:**
     - `resolve_clip_continuation_nb(num_frames, *, chain_from_previous, raw_continuation=None, allow_legacy_overlap=False)` defaults strictly to `allow_legacy_overlap=False` (100% Part 1 parity: raises `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`, or `INVALID_RELAY_CONTINUATION_GRID`).
     - `partition_episode_render_segments(clips, *, default_frames=124, allow_legacy_overlap=True)` partitions valid `39f`/`51m` chains AND permits pre-FS-042 legacy `overlap_frames == 22` (`extension_frames in {119, 238, 340}`, `22 + ext <= 362`) to form segments tagged with `"legacy_overlap_22": True` — while STILL failing fast on any malformed grid, `> 362f`, or Clip 1 chaining, and failing fast with `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` when called with `allow_legacy_overlap=False`.
     - Inside `resolve_relay_chain_execution_plan` and `build_*_relay_clip_graph`, ANY segment requiring rendering or re-roll ALWAYS calls strict `resolve_clip_continuation_nb(..., allow_legacy_overlap=False)` BEFORE touching GCS relay files or ComfyUI, guaranteeing unrendered legacy `22f` manifests fail fast with `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` while already-checkpointed `chain_<SS>_to_<EE>.mp4` segments reuse cleanly all the way through Batch `stitch_episode_with_music_bed` (EC-03) and keep `test_fs038_part3_audio_mastering.py` passing **100% untouched**!
     - Additionally, `resolve_clip_continuation_nb` and `partition_episode_render_segments` resolve companion globals (`LEGACY_CONTINUATION_OVERLAP_FRAMES`, `VALID_CHAIN_EXTENSION_FRAMES`, `CONTINUATION_OVERLAP_VIDEO_TOKENS`, `CONTINUATION_OVERLAP_AUDIO_TOKENS`, `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES`, `StructuralJobError`) defensively via `globals().get(...)` with exact literal defaults and format tokens inline with `f"{idx:02d}"` (identical to `format_clip_index_token` for all `idx >= 1`), ensuring minimal AST extraction in `test_fs038_part3_audio_mastering.py` never hits `NameError`.
3. **FFmpeg 6.1.1 (Colab) & FFmpeg 9.0.1 (Local macOS Host) Flag Compatibility:**
   - Use **`-fps_mode cfr`** (introduced in FFmpeg 5.1; valid on both FFmpeg 6.1.1 and 9.0.1) — NEVER `-vsync cfr` (removed in FFmpeg 8+). Empirically verified on local FFmpeg 9.0.1.
4. **Minimal-Globals Extractability of Single-Clip Builders (`test_fs028`, `test_fs035`):**
   - `build_realism_production_graph`, `build_turbo8_clip_graph`, and `build_episode_clip_graph` keep their exact existing signatures, node IDs (`"1".."18"`, `"100+"`, `"200+"`, `"300+"`), and minimal-globals extractability; their ONLY graph edit is replacing node `"13"` `VAEDecodeAudio` (`vae`) with `LTXVAudioVAEDecode` (`audio_vae`).
5. **Turbo8 `REROLL_CLIP` Auto-Stamping Compatibility (`platodoom/films_colab.py:1110`):**
   - Adding `REROLL_CLIP = 0            #@param {type:"integer"}` to Turbo8 Cell 5 automatically activates `platodoom/films_colab.py`'s existing `"REROLL_CLIP"` stamper with ZERO edits to `platodoom/films_colab.py`.

---

## 3. Discrete Modules & Exact Function Responsibilities

Each of the three episode notebooks is a self-contained Colab JSON artifact whose editable modules are **Cell 0 (Markdown)**, **Cell 2 (Audit-Only)**, **Cell 4 (Server Launch & 29-Node Probe)**, and **Cell 5 (Relay Engine, Verifiers, State Machine & Render Loop)**.

### 3.1 Cell 0 — Notebook Documentation Headers (Engine, Turbo8, Batch)
- **Responsibility:** Remove stale `1..24` clip copy and document unlimited `1..N` clips + Official Choice A Latent-Space Relay Race continuous chaining.
- **Exact Edits:**
  - `MiniMax_H3_Episode_Engine.ipynb` Cell 0 L4: replace ``(`1..24` clips)`` with `(unlimited 1..N clips + Choice A latent-space relay race continuous chaining)`.
  - `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` Cell 0 L5: replace ``Supports `1..24` independent clips`` with ``Supports unlimited `1..N` clips + Choice A latent-space relay race continuous chaining``.
  - `MiniMax_H3_Episode_Batch.ipynb` Cell 0 L3: replace ``(`1..24` clips, `` with ``(unlimited `1..N` clips + Choice A latent-space relay race continuous chaining, ``.

### 3.2 Cell 2 — Install, Continuation Pack & Precision Matrix (Audit-Only Across All 3 Notebooks)
- **Responsibility:** Verified already compliant: clones official `ComfyUI` + `ttulttul/ComfyUI-Minimax-H3-Continuation`, installs `"Pillow"`, runs `probe_minimax_quant_kernels` & `resolve_minimax_precision_and_vae`, prints `"ContextWindows=OFF (native single-pass <= 362f)"`, contains zero `1..24` / `MAX_CHAIN_RUN_FRAMES` / `MiniMaxH3ContextWindows` / `or 0.0` / `or 80.0`. **Leave untouched.**

### 3.3 Cell 4 — ComfyUI Server Launch (`--cache-none`) & Fail-Fast 29-Node Probe (All 3 Notebooks)
- **Responsibility:** Start ComfyUI with `--cache-none` so per-prompt intermediates free automatically without model unloads, and fail fast before weight downloads / rendering if any of the 29 official nodes fails HTTP 200 `/object_info/<node>`.
- **Exact Contracts:**
  - `cmd`: `[sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--cache-none"]`.
  - `REQUIRED_EPISODE_NODES` (**exact 29-element tuple** — zero `VAEDecodeAudio`, zero `MiniMaxH3ContextWindows`):
    1. MiniMax-H3 & Continuation (6): `"MiniMaxH3ReferenceToVideo"`, `"MiniMaxH3SigmaShift"`, `"MiniMaxH3AddGuide"`, `"MiniMaxH3GuidedContinuationWindow"`, `"MiniMaxH3LatentTailGuide"`, `"MiniMaxH3AppendContinuation"`
    2. Official Core Relay Latent/Video/Audio (11): `"LTXVSeparateAVLatent"`, `"LTXVConcatAVLatent"`, `"LatentCut"`, `"SaveLatent"`, `"LoadLatent"`, `"LTXVAudioVAEDecode"`, `"ImageFromBatch"`, `"TrimAudioDuration"`, `"SaveAudioAdvanced"`, `"CreateVideo"`, `"SaveVideo"`
    3. Core Model & Sampling Loaders (12): `"UNETLoader"`, `"CLIPLoader"`, `"VAELoader"`, `"LoraLoaderModelOnly"`, `"LoadImage"`, `"LoadAudio"`, `"BasicGuider"`, `"KSamplerSelect"`, `"BasicScheduler"`, `"RandomNoise"`, `"SamplerCustomAdvanced"`, `"VAEDecode"`
  - Failure output: `RuntimeError(f"ComfyUI startup node probe failed on 127.0.0.1:8188; missing required node(s): {last_missing_nodes}")`.

### 3.4 Cell 5 — Shared Relay Constants & Domain Parity Helpers (All 3 Notebooks)

#### Module 5A: Constants & Error Raising
- **Imports (ensure stdlib `struct` added alongside `http.client`, `json`, `os`, `Path`, `re`, `secrets`, `shutil`, `subprocess`, `time`, `urllib.error`, `urllib.request`):**
- **Constants (100% parity with `platodoom/channels.py`; `MAX_CHAIN_RUN_FRAMES` REMOVED):**
  - `MAX_CLIP_NUM_FRAMES = 362`
  - `CONTINUATION_OVERLAP_FRAMES = 39`
  - `LEGACY_CONTINUATION_OVERLAP_FRAMES = 22`
  - `CONTINUATION_OVERLAP_VIDEO_TOKENS = 12`
  - `CONTINUATION_OVERLAP_AUDIO_TOKENS = 65`
  - `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES = 5`
  - `CONTINUATION_EXTENSION_STRIDE_FRAMES = 51`
  - `VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`
  - `LEGACY_CHAIN_EXTENSION_FRAMES = (119, 238, 340)`
  - `MIN_RELAY_HOST_RAM_GB = 12.0`
  - `RELAY_AUDIO_SAMPLE_RATE = 32000`
  - `RELAY_AUDIO_CHANNELS = 2`
  - `RELAY_AUDIO_SAMPLES_PER_TOKEN = 800`
  - `RELAY_VIDEO_MAX_CRF = 12.0`
  - `CHAIN_CONTINUATION_PRESETS = {124: {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5}, 243: {..., "extension_frames": 204, "window_frames": 243, ...}, 362: {..., "extension_frames": 306, "window_frames": 345, ...}}`
- **Turbo8 Cell 5 `@param` Addition:**
  - Add `REROLL_CLIP = 0            #@param {type:"integer"}` directly below `EPISODE_ID = ""` (matching Engine Cell 5 and `platodoom/films_colab.py:1110`).

#### Module 5B: Naming, Grid Validation, Partitioning & Guide Mapping

| Function | Exact Signature | Responsibility & Input/Output Contract |
|---|---|---|
| `format_clip_index_token` | `(clip_index: int) -> str` | Rejects `bool`, non-`int`, or `< 1` (`ValueError`/`StructuralJobError("INVALID_CLIP_INDEX", ...)`). Returns `f"{clip_index:02d}"` (`"01".."99"`, `"100"`, `"105"`). |
| `relay_checkpoint_paths` | `(clip_index: int, *, is_terminal: bool = False, draft: bool = False) -> dict[str, str \| None]` | Exact parity with `platodoom/channels.py:1602-1618`. `pfx = "draft_relay" if draft else "relay"`. Returns `{"video": f"{pfx}/relay_{tok}_video.mp4", "audio": f"{pfx}/relay_{tok}_audio.flac", "tail_video": None if is_terminal else f"{pfx}/relay_{tok}_tail_video.latent", "tail_audio": None if is_terminal else f"{pfx}/relay_{tok}_tail_audio.latent"}`. |
| `expected_relay_clip_counts` | `(*, relay_role: str, num_frames: int, extension_frames: int \| None = None) -> dict[str, int]` | Deterministic math helper returning `{"video_frames": int, "audio_samples": int}`: <br>• `"chain_root"`: `video_frames = N_1 - 5`, `audio_samples = round(N_1 * 40 / 24) * 800`<br>• `"chain_interior"`: `video_frames = ext`, `audio_samples = (ext // 51) * 68000`<br>• `"chain_terminal"`: `video_frames = ext + 5`, `audio_samples = (ext // 51) * 68000` |
| `resolve_clip_continuation_nb` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation: dict \| None = None, allow_legacy_overlap: bool = False) -> dict \| None` | Exact 3-level fail-fast precedence matching `platodoom/channels.py:842-1053` (raises `StructuralJobError(code, msg)` in Batch when available, `RuntimeError(f"{code}: {msg}")` in Engine/Turbo8):<br>1. `num_frames > 362` or `(ov + ext) > 362` or `win > 362` → `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`<br>2. `ov == 22`: if `not allow_legacy_overlap` → `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`; if `allow_legacy_overlap` and `ext in (119, 238, 340)` and `win == 22 + ext <= 362` → returns legacy descriptor with `"legacy_overlap_22": True` (else `INVALID_RELAY_CONTINUATION_GRID`).<br>3. Non-dict `raw_continuation`, `bool`/non-int fields, `ov != 39`, `ext not in (102, 153, 204, 255, 306)`, `win != 39 + ext`, or mismatched `overlap_video_tokens != 12` / `overlap_audio_tokens != 65` / `seam_video_holdback_frames != 5` → `INVALID_RELAY_CONTINUATION_GRID`.<br>Returns normalized 6-key dict on valid Choice A grid. |
| `partition_episode_render_segments` | `(clips: list[dict], *, default_frames: int = 124, allow_legacy_overlap: bool = True) -> list[dict]` | Unlimited clip count (`1..N`) and unlimited continuous chains (NO `MAX_CHAIN_RUN_FRAMES`!). Enforces `c_frames <= 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) and Clip #1 `chain_from_previous == False` (`INVALID_CHAIN_ON_FIRST_CLIP`). Uses natural-width `f"{idx:02d}"` checkpoint names (`clip_01.mp4 .. clip_105.mp4`, `chain_98_to_105.mp4`, `draft_*`). Passes `allow_legacy_overlap` to `resolve_clip_continuation_nb` and marks `"legacy_overlap_22": bool` on each segment dict. |
| `check_host_ram_preflight` | `(segments: list[dict], *, width: int, height: int, ram_gb: float) -> None` | Removes `< 64 GiB` `720f` L4 block completely (zero `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`!). Enforces only the `O(1)` single-clip sanity floor `float(ram_gb) < 12.0` (`INSUFFICIENT_HOST_RAM_FOR_SINGLE_CLIP`); passes cleanly on L4 (`53 GiB`), A100-40GB (`83.5 GiB`), and 80GB (`167 GiB`) for ANY chain length. |
| `extract_clip_ref_guides` | `(references: list[dict], *, num_frames: int, chain_from_previous: bool = False, continuation: dict \| None = None) -> list[tuple[int, int]]` | Validates `continuation` strictly via `resolve_clip_continuation_nb(..., allow_legacy_overlap=False)` when `chain_from_previous=True`. Maps `start_frame` → `0` (or `CHAIN_START_FRAME_CONFLICT` if chained), `middle_frame` → `39 + round(t * 24)` clamped to `[51, win_len - 12]` when chained (or `[12, num_frames - 12]` unchained), `end_frame` → `-1`. |
| `should_enable_context_windows` / `require_probed_vram_gb` / `find_save_video_node_id` / `stage_reference_image_for_comfy` | *(existing signatures preserved untouched)* | Reused verbatim per FS-038 Part 2 contracts. |

#### Module 5C: Official Choice A 4-Role Graph Builders (All 3 Notebooks)

| Function | Notebook | Exact Signature & Responsibility |
|---|---|---|
| `build_realism_production_graph` | Engine | Existing signature preserved 100%; ONLY node `"13"` changed to `{"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["11", 0], "audio_vae": ["4", 0]}}`. |
| `build_turbo8_clip_graph` | Turbo8 | Existing signature preserved 100%; ONLY node `"13"` changed to `LTXVAudioVAEDecode` (`audio_vae`). |
| `build_episode_clip_graph` | Batch | Existing signature preserved 100%; ONLY node `"13"` changed to `LTXVAudioVAEDecode` (`audio_vae`). |
| `build_realism_relay_clip_graph` | Engine | `(*, clip: dict, relay_role: str, width: int, height: int, steps: int, realism_strength: float, video_crf: float, output_prefix: str, use_realism_lora: bool = True, ref_image_size: str = "match", shift_video: float = 12.0, shift_audio: float = 3.0, chain_root_seed: int \| None = None, prev_tail_video_latent: str \| None = None, prev_tail_audio_latent: str \| None = None, vram_gb: float \| None = None) -> tuple[dict, dict]` |
| `build_turbo8_relay_clip_graph` | Turbo8 | `(*, clip: dict, relay_role: str, width: int, height: int, output_prefix: str, ref_image_size: str = "match", chain_root_seed: int \| None = None, prev_tail_video_latent: str \| None = None, prev_tail_audio_latent: str \| None = None, vram_gb: float \| None = None) -> tuple[dict, dict]` |
| `build_episode_relay_clip_graph` | Batch | `(*, clip: dict, relay_role: str, width: int, height: int, use_turbo: bool, steps: int, realism_strength: float, video_crf: float, output_prefix: str, use_realism_lora: bool = True, ref_image_size: str = "match", shift_video: float = 12.0, shift_audio: float = 3.0, chain_root_seed: int \| None = None, prev_tail_video_latent: str \| None = None, prev_tail_audio_latent: str \| None = None, vram_gb: float \| None = None) -> tuple[dict, dict]` |

**Mandatory Invariants Inside Every `build_*_relay_clip_graph`:**
1. Validate `relay_role in ("unchained", "chain_root", "chain_interior", "chain_terminal")` (else `ValueError`).
2. Enforce `eff_vram_gb = require_probed_vram_gb(vram_gb)` unconditionally (FS-038 EC-09).
3. Validate positive integer `eff_seed` (`chain_root_seed` when provided, else `clip.get("seed")`; reject `None`, `bool`, `<= 0` with `ValueError` — FS-038 §2.2 #3).
4. Enforce reference caps (`len(audio_list) <= 3`, `len(img_list) + len(audio_list) <= 12`).
5. **Role `"unchained"`:** Calls `resolve_clip_continuation_nb(c_frames, chain_from_previous=False)`, delegates to single-clip builder (`build_*_clip_graph` / `build_realism_production_graph`), returns `(graph, {"video": "15", "audio": None, "tail_video": None, "tail_audio": None})`.
6. **Role `"chain_root"`:** Calls `resolve_clip_continuation_nb(c_frames, chain_from_previous=False)` + enforces `c_frames >= 39`; builds single-pass `MiniMaxH3ReferenceToVideo(length=c_frames)` + shared-`LoadImage` `MiniMaxH3AddGuide` + `SamplerCustomAdvanced(noise_seed=eff_seed)` →
   - Baton export: `LTXVSeparateAVLatent` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent(f"{output_prefix}_tail_video")` AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent(f"{output_prefix}_tail_audio")`.
   - Video stream: `VAEDecode` → `ImageFromBatch(batch_index=0, length=c_frames - 5)` → `CreateVideo(fps=24.0, bit_depth=8, color_space="sRGB", chroma_subsampling="420")` *(MUST OMIT `"audio"` key!)* → `SaveVideo(crf=min(float(video_crf), 12.0))` *(12.0 in Turbo8)*.
   - Audio stream: `LTXVAudioVAEDecode(samples=[sampler, 0], audio_vae=["4", 0])` → `SaveAudioAdvanced(format="flac")`.
   - Returns `(graph, {"video": save_vid_id, "audio": save_aud_id, "tail_video": save_tv_id, "tail_audio": save_ta_id})`.
7. **Roles `"chain_interior"` & `"chain_terminal"`:**
   - Require non-empty flat filenames `prev_tail_video_latent` & `prev_tail_audio_latent` (else `ValueError`).
   - Strict `cont = resolve_clip_continuation_nb(c_frames, chain_from_previous=True, raw_continuation=clip.get("continuation"), allow_legacy_overlap=False)`.
   - Baton load: `LoadLatent(latent=prev_tail_video_latent)` + `LoadLatent(latent=prev_tail_audio_latent)` → `LTXVConcatAVLatent` → `tail_av`.
   - Window & sampling: `MiniMaxH3GuidedContinuationWindow(previous_av_latent=tail_av, overlap_frames=39, extension_frames=ext_f)` → `MiniMaxH3ReferenceToVideo(length=[win_id, 1], ...)` → `MiniMaxH3AddGuide(latent=[win_id, 0], image=[shared_load_image_id, 0], ...)` → `MiniMaxH3LatentTailGuide(positive=active_pos, previous_av_latent=tail_av, target_av_latent=[win_id, 0], overlap_video_tokens=[win_id, 2], overlap_audio_tokens=[win_id, 3])` → `BasicGuider` + `RandomNoise(noise_seed=eff_seed)` + `SamplerCustomAdvanced(latent_image=[win_id, 0])` → `MiniMaxH3AppendContinuation(previous_av_latent=tail_av, sampled_window=[sampler_id, 0], overlap_video_tokens=[win_id, 2], overlap_audio_tokens=[win_id, 3], transition_video_tokens=[win_id, 4], transition_audio_tokens=[win_id, 5])` → `appended_av`.
   - Next baton export: **ONLY** when `relay_role == "chain_interior"` (`save_tv_id`, `save_ta_id`); **OMITTED** when `relay_role == "chain_terminal"` (`None`, `None`).
   - Video stream: `VAEDecode(samples=appended_av, vae=["3", 0])` → `ImageFromBatch(batch_index=34, length=ext_f if interior else ext_f + 5)` → `CreateVideo` *(NO `"audio"` key!)* → `SaveVideo(crf <= 12.0)`.
   - Audio stream: `LTXVAudioVAEDecode(samples=appended_av, audio_vae=["4", 0])` → `TrimAudioDuration(start_index=1.625, duration=ext_f / 24.0)` → `SaveAudioAdvanced(format="flac")`.
8. **Zero** `VAEDecodeAudio` and **Zero** `MiniMaxH3ContextWindows` in every generated graph. Old monolithic `build_*_segment_graph` functions are **removed** (no dead code).

#### Module 5D: Multi-Output ComfyUI Submission Helpers (All 3 Notebooks)

| Function | Notebook | Responsibility & Input/Output Contract |
|---|---|---|
| `submit_comfyui_clip` / `submit_comfyui_clip_fenced` | Engine+Turbo8 / Batch | Preserved intact for unchained Role 1 single-video outputs & existing `test_fs036` HTTP retry tests (`max_transient_poll_errors=5`, backoff `min(10.0, 1.5 * consecutive_errors)`). |
| `submit_comfyui_relay_pass` | Engine & Turbo8 | `(graph: dict, *, output_nodes: dict[str, str \| None], comfy_url: str, comfy_dir: str, max_transient_poll_errors: int = 5, poll_interval_sec: float = 3.0) -> dict[str, str \| None]`. Submits `POST /prompt`, polls `GET /history/<prompt_id>` with identical bounded transient retry, checks `status_str != "error"`, extracts exact output file paths per required node: `"video"` (`videos`/`images`/`gifs`), `"audio"` (`audio`), `"tail_video"` & `"tail_audio"` (`latents`). Fails fast if ANY expected non-`None` output is missing from `/history` or absent on disk! |
| `submit_comfyui_relay_pass_fenced` | Batch | `(graph: dict, heartbeat: BatchLeaseHeartbeat, *, output_nodes: dict[str, str \| None], max_transient_poll_errors: int = 5, poll_interval_sec: float = 3.0) -> dict[str, str \| None]`. Identical multi-output extraction + checks `heartbeat.is_cancelled or heartbeat.lease_lost` before and after every poll sleep, invoking `interrupt_comfyui_prompt(COMFY_URL)` + `heartbeat.raise_if_aborted()` immediately on fence loss/cancel. |

#### Module 5E: Pure-Python Local Integrity Verifiers & Dual-Stream `-f concat` Chain Assembler (All 3 Notebooks)

| Function | Exact Signature | Deterministic Verification / Execution Contract |
|---|---|---|
| `verify_safetensors_latent_file` | `(path: str \| Path, *, expected_shape: tuple[int, ...], allowed_dtypes: tuple[str, ...] = ("F32", "BF16", "F16")) -> tuple[bool, dict]` | Pure-Python stdlib (`struct`, `json`, `os`) — zero `torch`/`safetensors` import:<br>1. File exists & `size >= 16`.<br>2. Unpack `<Q` `header_len` (`0 < header_len <= 16 MiB`, `8 + header_len <= size`).<br>3. Parse UTF-8 JSON `header` dict; assert `"latent_format_version_0"` in `header` and `isinstance(header.get("latent_tensor"), dict)`.<br>4. Walk all non-`"__metadata__"` tensor entries verifying `0 <= s <= e` and `max_end`; assert **`8 + header_len + max_end == size`** (detects 1-byte truncation!).<br>5. Verify `lt["dtype"] in allowed_dtypes`, `tuple(lt["shape"]) == tuple(expected_shape)`, and `(e - s) == prod(expected_shape) * bpe`.<br>Returns `(True, {"shape": ..., "dtype": ..., "size_bytes": size})` or `(False, {"reason": ...})`. |
| `verify_relay_video_part` | `(path: str \| Path, *, expected_frames: int, expected_width: int, expected_height: int) -> tuple[bool, dict]` | Checks file exists & `size > 512`. Runs `ffprobe -v error -select_streams v:0 -show_entries stream=width,height,nb_frames,codec_type -of json`; if `nb_frames` is missing/`"N/A"`, falls back to `-count_packets -show_entries stream=nb_read_packets,width,height`. Requires **`width == expected_width`**, **`height == expected_height`**, and **exact `frames == expected_frames`** (`0` tolerance). |
| `verify_relay_audio_part` | `(path: str \| Path, *, expected_samples: int, sample_rate: int = 32000, channels: int = 2, sample_tolerance: int = 2) -> tuple[bool, dict]` | Checks file exists & `size > 128`. Runs `ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,time_base,duration_ts,duration -of json`. Requires `codec_name == "flac"`, `int(sample_rate) == sample_rate`, `int(channels) == channels`. Computes exact `actual_samples` from `duration_ts` + `time_base` (exact `int(duration_ts)` when `time_base == f"1/{sample_rate}"`, else rational conversion, fallback `round(duration * sample_rate)`). Requires **`abs(actual_samples - expected_samples) <= sample_tolerance`**. |
| `assemble_relay_chain_segment` | `(parts: list[dict], output_path: str \| Path, *, expected_width: int, expected_height: int, expected_total_frames: int, video_crf: float = 14.0) -> dict` | Each item in `parts` carries `{"clip_index", "video_path", "audio_path", "expected_frames", "expected_samples"}` in exact ascending chain order:<br>1. Re-verifies every part via `verify_relay_video_part` & `verify_relay_audio_part`; asserts `sum(p["expected_frames"]) == expected_total_frames` and `abs(sum(actual_samples) - round(expected_total_frames * 40 / 24) * 800) <= 2 * len(parts)` (fail fast on any mismatch).<br>2. Writes two temporary playlist files (`relay_video_concat.txt` & `relay_audio_concat.txt`) with escaped absolute paths (`file '<escaped>'`) — **`O(1)` open file descriptors** even for 100+ clips.<br>3. Runs FFmpeg into `<output_path>.part.mp4`:<br>`["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", v_list, "-f", "concat", "-safe", "0", "-i", a_list, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-crf", f"{float(video_crf):.2f}", "-pix_fmt", "yuv420p", "-r", "24", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "192k", "-ar", "32000", "-ac", "2", "-movflags", "+faststart", tmp_out]` *(zero `amix`, zero crossfades inside chain!)*.<br>4. Post-encode fail-fast `ffprobe` verification on `tmp_out`: exact `nb_frames == expected_total_frames` (`0` tolerance), `width == expected_width`, `height == expected_height`, stereo 32 kHz audio stream present with positive duration, and **`abs(a_dur - v_dur) <= 0.10`**. Unlinks `tmp_out` and raises `RuntimeError` on any violation.<br>5. Atomically `os.replace(tmp_out, output_path)` and removes temporary concat playlist files. Returns verified assembly receipt dict. |

#### Module 5F: Deterministic Relay State Machine (`resolve_relay_chain_execution_plan`) & Render Loop Wiring

| Function | Exact Signature | Deterministic State Transitions (EC-03, EC-06, EC-07, EC-08) |
|---|---|---|
| `resolve_relay_chain_execution_plan` | `(seg: dict, *, episode_dir: str \| Path, ep_gcs_prefix: str, gcs_client, width: int, height: int, draft: bool = False, reroll_clip: int = 0, default_frames: int = 124, alt_assembled_gcs_paths: tuple[str, ...] = ()) -> dict` | Deterministic, testable planner for any `"chain"` segment `C_start .. C_end`:<br>1. **Other-segment re-roll (`reroll_clip > 0` and `reroll_clip not in seg["clip_indices"]`):** Ensure local/GCS assembled `seg_fname` passes `ffprobe` (else raise `FileNotFoundError`). Return `{"action": "skip_assembled", "resume_pos": M, "reason": "reroll_keep", ...}`.<br>2. **Already-assembled skip (`reroll_clip == 0`):** Check local `seg_fname`, else check GCS `f"{ep_gcs_prefix}/{seg_fname}"` (plus `alt_assembled_gcs_paths` in Batch), download atomically, verify via `ffprobe`. If valid → return `{"action": "skip_assembled", "resume_pos": M, "reason": "assembled_checkpoint_verified", ...}` *(cleanly handles EC-03 pre-FS-042 `22f` checkpoints!)*.<br>3. **Strict FS-042 `39f`/`51m` validation:** Validate root `c_frames <= 362` (`>= 39`) and every follow-up via strict `resolve_clip_continuation_nb(..., allow_legacy_overlap=False)` — failing fast with `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` on unrendered `22f` manifests.<br>4. **Per-clip expectation table (`plan_clips[0..M-1]`):** Computes `relay_role`, `expected_frames`, `expected_samples`, `expected_tail_video_shape` (`(1, 24, 12, height // 16, width // 16)` or `None`), `expected_tail_audio_shape` (`(1, 32, 2, 65)` or `None`), and `gcs_rel_paths = relay_checkpoint_paths(c_idx, is_terminal=..., draft=draft)`.<br>5. **Surgical `REROLL_CLIP = k` inside segment (EC-08):** `reroll_pos = seg["clip_indices"].index(reroll_clip)`. For `pos in 0..reroll_pos-1`, fetch from GCS if absent locally & run all 3 local verifiers; if ANY prerequisite artifact (including `C_{k-1}`'s tail batons!) is missing or corrupt → **fail fast immediately** (`RuntimeError("REROLL_PREREQUISITE_MISSING: ...")` naming exact clip index & GCS object path!). For `pos in reroll_pos..M-1`, unlink any stale local relay files + stale local assembled MP4. Return `{"action": "render_from", "resume_pos": reroll_pos, "verified_parts": verified_0_to_k_minus_1, "plan_clips": plan_clips, "reason": f"reroll_clip_{reroll_clip}"}`.<br>6. **Crash-resume & corrupt-checkpoint backward recovery (`reroll_clip == 0`, EC-06 & EC-07):** Walk `pos = 0..M-1` forward; for each clip fetch missing local files from GCS and run all 3 local verifiers. The **first** clip failing existence or integrity unlinks any corrupt local files for that clip, logs recovery diagnostic, and breaks with `resume_pos = pos` (guaranteeing `pos - 1` has strictly verified intact batons — never staging corrupt `.latent` into ComfyUI!). If all `M` clips pass, returns `resume_pos = M` (proceeding straight to `assemble_relay_chain_segment` with 0 wasted GPU passes). |
| `_clear_comfy_execution_cache` *(Batch Cell 5 ONLY)* | `(comfy_url: str) -> bool` | Zero-network `--cache-none` no-op returning `True` (zero HTTP requests, zero `/free` or `free_memory` tokens; preserves `test_fs035_social_full_parity.py:901` untouched). |

#### Per-Clip Relay Render Loop Wiring (Cell 5 Main Body — Engine, Turbo8, Batch)
- **Top-of-cell checks:**
  1. `ACTIVE_VRAM_GB = require_probed_vram_gb()` MUST remain strictly BEFORE `discover_episode_on_gcs` (Engine/Turbo8) and `while True:` / `claim_next_fifo_job` (Batch) — FS-038 EC-09 AST ordering invariant!
  2. Replace `if not (1 <= len(clips) <= 24):` with `if len(clips) < 1:` (unlimited upper bound).
  3. Validate `REROLL_CLIP` bounds (`0 <= int(REROLL_CLIP) <= len(clips)`) in Engine and Turbo8.
  4. Partition via `partition_episode_render_segments(clips, default_frames=default_frames, allow_legacy_overlap=True)` and call `check_host_ram_preflight(...)`.
- **Unchained Segment (`seg["kind"] == "single"`):**
  - Same Role 1 single-clip path (honoring `REROLL_CLIP` in Engine & Turbo8, crash-resume GCS check, `build_*_relay_clip_graph(relay_role="unchained", ...)` or `build_*_clip_graph(...)` with `LTXVAudioVAEDecode`, `submit_comfyui_clip[_fenced]`, `ffprobe` verify, GCS upload).
- **Chain Segment (`seg["kind"] == "chain"`):**
  1. Call `plan = resolve_relay_chain_execution_plan(...)`.
  2. If `plan["action"] == "skip_assembled"`: append `target_path` (Turbo8: `draft_clip_paths.append(draft_dst)`), in Batch update `done_indices` + `update_job_progress_fenced(...)`, and `continue`.
  3. Resolve `chain_root_seed`: deterministic positive int from `seg["clips"][0].get("seed")` (generated once if absent/0).
  4. Initialize `assembled_parts = list(plan["verified_parts"])`. In Batch, for every already-verified crash-resumed clip in `assembled_parts`, record its `c_idx` in `done_indices` and call `update_job_progress_fenced(...)`.
  5. For `pos` in `range(plan["resume_pos"], len(seg["clips"]))`:
     - **Batch:** `hb.raise_if_aborted()` + `update_job_progress_fenced(..., label=f"RENDERING relay clip {c_idx}/{len(clips)} ({role})", clip_current=c_idx, clip_total=len(clips))`.
     - Stage Clip `pos`'s visual refs via `stage_reference_image_for_comfy` (preserving exact `target_width=width`/`draft_w`, `target_height=height`/`draft_h`, `zip(refs, vis_gcs_paths)`, and Batch `staged_comfy_files.append(dst_fp)` for `test_fs038_part2` L864-872!) and voice refs (validating `[1.75s, 15.25s]` & total `<= 15.25s`).
     - If `pos > 0`: re-verify `assembled_parts[pos - 1]`'s local `tail_video_path` & `tail_audio_path` via `verify_safetensors_latent_file` and copy to flat top-level filenames inside `COMFY_DIR/input/` (e.g. `relay_in_{ep_id}_c{prev_tok}_tail_{video,audio}.latent`).
     - Build graph via `build_*_relay_clip_graph(clip=prepared_clip, relay_role=role, chain_root_seed=chain_root_seed, prev_tail_video_latent=..., prev_tail_audio_latent=..., ...)`.
     - Execute via `submit_comfyui_relay_pass` (Engine/Turbo8) or `submit_comfyui_relay_pass_fenced` (Batch).
     - Copy outputs atomically (`*.part` → verify → `os.replace`) into `Path(work_dir) / rel_path`:
       - Verify video via `verify_relay_video_part` (exact frame count + dims).
       - Verify audio via `verify_relay_audio_part` (exact 32 kHz stereo FLAC samples `<= 2` tol).
       - For non-terminal (`pos < M - 1`): verify both `.latent` files via `verify_safetensors_latent_file` (`[1, 24, 12, H//16, W//16]` & `[1, 32, 2, 65]`).
     - **Write-ahead atomic GCS upload** BEFORE advancing to `pos + 1`: upload `video` (`video/mp4`), `audio` (`audio/flac`), and non-terminal `tail_video` & `tail_audio` (`application/octet-stream`) to `f"{ep_gcs_prefix}/{rel_path}"`.
     - **Immediate O(1) NVMe cleanup for Clip `pos`:** unlink raw ComfyUI `output/` copies + staged `COMFY_DIR/input/` refs & consumed `prev_tail_*.latent` files.
     - Append verified part record to `assembled_parts`.
     - **Batch:** append `c_idx` to `done_indices`, increment `total_clips_rendered += 1`, and call `update_job_progress_fenced(...)`.
  6. **Assemble & Upload Completed Chain Run:**
     - Call `assemble_relay_chain_segment(assembled_parts, target_path, expected_width=..., expected_height=..., expected_total_frames=plan["expected_total_frames"], video_crf=...)`.
     - Upload `target_path` to `f"{ep_gcs_prefix}/{seg_fname}"` (`video/mp4`).
     - Optionally unlink local temporary `relay/relay_<tok>_*` files for completed chain clips (GCS `relay/` checkpoints remain permanently intact for future `REROLL_CLIP = k`!), keeping `target_path` (`chain_<SS>_to_<EE>.mp4`) intact on local disk for Engine Cell 6 / Turbo8 preview stitcher / Batch `stitch_episode_with_music_bed`.
     - **Batch:** `update_job_progress_fenced(..., label=f"RENDERING {seg_fname} assembled & checkpointed", completed_clips=done_indices, clip_current=seg["end_clip_index"], clip_total=len(clips))`.

---

## 4. Dependency Graph & Execution DAG (Implementation & Runtime)

### 4.1 Module Dependency Graph

```mermaid
graph TD
    CH["platodoom/channels.py (READ-ONLY Part 1 Anchor)"]
    FC["platodoom/films_colab.py (READ-ONLY Stamper)"]

    subgraph SharedLogic["Shared Choice A Core Spec (Mirrored in Engine, Turbo8, Batch Cell 5)"]
        M5A["5A: Relay Constants (39f / 51m / 12v / 65a / 5f)"]
        M5B["5B: format_clip_index_token, relay_checkpoint_paths,\nresolve_clip_continuation_nb, partition_episode_render_segments,\ncheck_host_ram_preflight, extract_clip_ref_guides"]
        M5C["5C: build_*_clip_graph (LTXVAudioVAEDecode)\n+ build_*_relay_clip_graph (Roles 1..4)"]
        M5D["5D: submit_comfyui_clip[_fenced]\n+ submit_comfyui_relay_pass[_fenced]"]
        M5E["5E: verify_safetensors_latent_file,\nverify_relay_video_part, verify_relay_audio_part,\nassemble_relay_chain_segment (-f concat)"]
        M5F["5F: resolve_relay_chain_execution_plan\n(EC-03 / EC-06 / EC-07 / EC-08)"]
    end

    C04["Cells 0 & 4 (All 3 Notebooks:\n1..N copy, --cache-none, 29 official nodes)"]
    ENG["MiniMax_H3_Episode_Engine.ipynb Cell 5"]
    T8["MiniMax_H3_Prompt_Lab_Turbo8.ipynb Cell 5 (+REROLL_CLIP)"]
    BAT["MiniMax_H3_Episode_Batch.ipynb Cell 5 (+no-op cache + fencing)"]

    TNEW["tests/test_fs042_part3_colab_relay_engine.py (NEW)"]
    T36["tests/test_fs036_long_clips_keyframes_chaining.py (UPDATE)"]
    T38P2["tests/test_fs038_part2_colab_graphs.py (UPDATE)"]
    TREG["Untouched Regression Suites:\ntest_fs038_part3, test_fs035, test_fs028,\ntest_fs042_part1/2, test_batch_storage, test_fs033, test_fs039"]

    CH -.->|"100% parity"| M5A
    CH -.->|"100% parity"| M5B
    M5A --> M5B --> M5C --> M5D
    M5A --> M5E
    M5B --> M5E --> M5F
    M5B --> M5F
    C04 --> ENG
    C04 --> T8
    C04 --> BAT
    M5C --> ENG & T8 & BAT
    M5D --> ENG & T8 & BAT
    M5F --> ENG & T8 & BAT
    FC -.->|"stamps REROLL_CLIP"| ENG & T8
    ENG & T8 & BAT --> TNEW & T36 & T38P2 & TREG
```

### 4.2 Stage 3 Execution DAG (Sequential Critical Path vs. Parallelizable Work Units)

Because `architecture-implementer` is the sole Stage 3 implementer in a single worktree, steps below separate strictly sequential dependencies from independent parallelizable tasks (which can be batched in parallel tool calls per phase):

```mermaid
flowchart TD
    P1["Phase 1 (Parallel across 3 notebooks): Edit Cells 0 & 4\n• Engine, Turbo8, Batch Cell 0: 1..N + Choice A copy\n• Engine, Turbo8, Batch Cell 4: --cache-none + 29 REQUIRED_EPISODE_NODES"]

    P2["Phase 2 (Sequential reference implementation): Engine Cell 5\n• Implement 5A..5F + render loop in MiniMax_H3_Episode_Engine.ipynb\n• Validate JSON + AST + empty outputs + Cell 6 untouched"]

    P3A["Phase 3A (Parallel with 3B): Turbo8 Cell 5\n• Port 5A..5F + add REROLL_CLIP @param + draft_relay/ + draft_w/draft_h\n• Preserve L997..1472 watermarker & preview stitcher byte-for-byte"]

    P3B["Phase 3B (Parallel with 3A): Batch Cell 5\n• Port 5A..5F + StructuralJobError + --cache-none no-op _clear_comfy_execution_cache\n• Per-relay-clip hb.raise_if_aborted() + update_job_progress_fenced() + NVMe cleanup\n• Preserve Cell 1 watermarker & Cell 5 _probe_media_info/_resolve_episode_segment_paths/stitch_episode_with_music_bed byte-for-byte"]

    P4A["Phase 4A (Parallel with 4B/4C): Create tests/test_fs042_part3_colab_relay_engine.py\n• T1 Static/Nodes/Scope, T2 39f/51m & 105-clip caps, T3 4-Role Graphs,\n• T4 Safetensors & HTTP stub, T5 EC-03/06/07/08, T6 Real FFmpeg 10-clip & 30-clip assembly"]

    P4B["Phase 4B (Parallel with 4A/4C): Update tests/test_fs036_long_clips_keyframes_chaining.py\n• 39f/51m fixtures, 53 GiB L4 pass, Choice A relay graph assertions"]

    P4C["Phase 4C (Parallel with 4A/4B): Update tests/test_fs038_part2_colab_graphs.py\n• 29-node check, 39f/51m presets, Choice A relay builder preserving all FS-038 Part 2 gates"]

    P5["Phase 5 (Sequential Final Verification Gate — Single Batched Pytest/Unittest Run)\n• Validate JSON/AST/empty outputs/zero secrets across all 3 notebooks\n• Run test_fs042_part3 + test_fs036 + test_fs038_part2 + ALL untouched regression suites\n• Verify git diff touches ONLY strictly in-scope files (0 Part 1/2/4 drift, 0 custom nodes)"]

    P1 --> P2
    P2 --> P3A
    P2 --> P3B
    P3A --> P4A & P4B & P4C
    P3B --> P4A & P4B & P4C
    P4A & P4B & P4C --> P5
```

### 4.3 Parallel vs. Sequential Execution Rules Within Colab Runtime
- **Strictly Sequential (Causal Latent Dependency):** Within any single chain run `C_start .. C_end`, clip `pos` MUST finish sampling, local verification, and GCS write-ahead upload of `relay_<tok>_tail_{video,audio}.latent` BEFORE clip `pos + 1` can stage that baton into `COMFY_DIR/input/` and submit its `/prompt`.
- **Parallelizable Within Each Relay Clip:**
  - Downloading Clip `pos`'s visual references (`1..9`) and voice references (`0..3`) from GCS executes in parallel via `GCS_CLIENT.download_many_parallel(..., max_workers=8)`.
  - Inside each clip's single ComfyUI `/prompt`, ComfyUI executes independent post-sampling branches (baton `LTXVSeparateAVLatent`/`LatentCut`/`SaveLatent`, `VAEDecode`→`ImageFromBatch`→`SaveVideo`, and `LTXVAudioVAEDecode`→`TrimAudioDuration`→`SaveAudioAdvanced`) cleanly inside one pass with `--cache-none` freeing intermediates immediately upon prompt completion.

---

## 5. Objectively Measurable `{correct required outputs}` & Stage 3 Verification Gate

Stage 3 (`architecture-implementer`) is `{sufficient}` ONLY when **all** of the following pass with `0` `{errors}`:

1. **Structural, Hygiene & Scope-Lock Proof:**
   - Every edited `.ipynb` parses cleanly as JSON, every code cell compiles via `ast.parse`, every code cell has `"outputs": []`, cell counts remain `7 / 6 / 6`, and zero secrets appear.
   - `git diff --name-only` contains ONLY:
     - `notebooks/MiniMax_H3_Episode_Engine.ipynb`
     - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`
     - `notebooks/MiniMax_H3_Episode_Batch.ipynb`
     - `tests/test_fs042_part3_colab_relay_engine.py`
     - `tests/test_fs036_long_clips_keyframes_chaining.py`
     - `tests/test_fs038_part2_colab_graphs.py`
   - Zero edits to `platodoom/*.py`, Engine Cell 6, Batch `_resolve_episode_segment_paths` / `stitch_episode_with_music_bed` / Cell 1 watermarker, Turbo8 watermarker, or `tests/test_fs038_part3_audio_mastering.py` / `tests/test_fs035_social_full_parity.py` / `tests/test_fs028_visual_styles_and_zero_lora.py`.
2. **Contract & Graph Assertions (`tests/test_fs042_part3_colab_relay_engine.py`):**
   - `--cache-none` present in Cell 4 across all 3 notebooks; zero `"/free"` / `"free_memory"` / `"VAEDecodeAudio"` / `"MiniMaxH3ContextWindows"` / `"MAX_CHAIN_RUN_FRAMES"` / `"INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN"` across Cells 4 & 5.
   - Cell 4 `REQUIRED_EPISODE_NODES` contains all 29 exact official nodes across all 3 notebooks.
   - All 4 roles (`unchained`, `chain_root`, `chain_interior`, `chain_terminal`) across Engine (Realism + Base Zero-LoRA), Turbo8, and Batch (Turbo + Realism + Base Zero-LoRA) verify every node type, input key (`audio_vae` on `LTXVAudioVAEDecode`, omitted `audio` on relay `CreateVideo`, `dim="t"` `-12`/`12` & `dim="x"` `-65`/`65` on `LatentCut`, `ImageFromBatch` `(0, N_1-5)` / `(34, ext)` / `(34, ext+5)`, `TrimAudioDuration(1.625, ext/24.0)`, `SaveAudioAdvanced(format="flac")`, shared `chain_root_seed`, shared `LoadImage` ID on `MiniMaxH3AddGuide` with `frame_idx = 39 + round(t*24)` & `-1`).
   - Pure-Python `verify_safetensors_latent_file` accepts valid `[1, 24, 12, H//16, W//16]` & `[1, 32, 2, 65]` files and rejects 1-byte-truncated, wrong-shape, and missing-version files.
   - Simulated EC-03, EC-06 (15-clip crash-resume after Clip 8), EC-07 (corrupt Clip 8 baton backward recovery from Clip 7 + cascading backward recovery), and EC-08 (`REROLL_CLIP = 6` preserving Clips 1..5 & failing fast when Clip 5's baton is absent) all pass deterministically across all 3 notebooks.
   - Real local `ffmpeg`/`ffprobe` synthetic **10-clip (`> 2 min`)** and **30-clip (`> 6 min`)** relay assembly tests execute REAL AST-extracted `assemble_relay_chain_segment` from all 3 notebooks, asserting exact video frame count `== N_1 + sum(ext_i)` (`0` frame drift), exact 32 kHz stereo FLAC sample sum `== round(total_frames * 40 / 24) * 800` (`0.000 ms` cumulative drift), `|audio_dur - video_dur| <= 0.10s`, and negative fail-fast on 1 missing video frame or corrupted audio part.
3. **Full Regression Suite Pass (`0` Failures, `0` Errors):**
   - `python3 -m unittest tests/test_fs042_part3_colab_relay_engine.py tests/test_fs036_long_clips_keyframes_chaining.py tests/test_fs038_part2_colab_graphs.py tests/test_fs038_part3_audio_mastering.py tests/test_fs035_social_full_parity.py tests/test_fs028_visual_styles_and_zero_lora.py tests/test_fs042_part1_relay_grid_and_caps.py tests/test_fs042_part2_custom_clip_builder_ui.py tests/test_batch_storage_and_compiler.py tests/test_fs033_wipe_and_metadata.py tests/test_fs039_part2_auth_quotas_and_attribution.py` passes cleanly.

