# Refined Specification (Auto-Bridged Stage 1 for FS-042 Part 3 Run `20261227T024701-745-o511`)

## Active FS-042 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261227T024701-745-o511/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261227T024701-745-o511/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns Cells 0/2/4/5 relay logic across all 3 episode notebooks and Part 3 pytest/ffmpeg verification suites).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261227T024701-745-o511` for human review and merge before running `scan-plan-implement-fs042-part4.mts`.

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

## Seed Specification (`functional_specification_042.md`)
# Functional Specification 042: Unlimited Variable-Length MiniMax-H3 Chaining via Official ComfyUI Latent-Space Relay Race & Removal of 1-Minute / 24-Clip Caps

**Document ID:** `functional_specification_042`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio `{Custom Clip Builder}`, Episode Manifest & Prompt Validators, Episode/Single-Clip Compilers, `{GCS Single Source of Truth}` Checkpoint & Batch Queue Schema, `{Direct Studio Notebook}` Engine & Turbo8, `{FIFO Batch Notebook}` Episode Batch, and Automated FFmpeg Assembly)  
**Builds On & Evolves:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture, Visual Styles & Base Zero-LoRA Routing)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (`{Public TikTok-Style Website}` `+ Create` Parity & On-Demand Colab Batch Rendering — **PLATODOOM WORLD `<= 15s` single-clip cap strictly preserved**)
- [functional_specification_036.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_036.md) (15-Second Native MiniMax-H3 Clips, Per-Image Keyframe Bridging & Latent-Tail Clip Chaining — **supersedes the `<= 1,440f` / `60.0s` continuous chain cap, `< 64 GiB` `720f` L4 host-RAM block, `22f` overlap, and monolithic single-graph chain execution**)
- [functional_specification_038.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_038.md) (Native Single-Pass Execution Without `MiniMaxH3ContextWindows`, Shared Chain Seed, Overlap-Aligned Chained Timelines, Reference Slot Integrity, Keyframe Pre-Crop, and Lossless FFmpeg 6.1.1 `amerge + pan` Audio Mastering — **all 7 remediations strictly preserved**)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Primary Sources Audited During Pre-Specification Research:**
- `Comfy-Org/ComfyUI` (`master`, audited through commit `a286ac2`):
  - `comfy_extras/nodes_lt.py` (`LTXVSeparateAVLatent` L978–1009 & `LTXVConcatAVLatent` L903–975 — docstrings explicitly declare multi-model AV `NestedTensor` support including MiniMax-H3)
  - `comfy_extras/nodes_lt_audio.py` (`LTXVAudioVAEDecode` L53–84 — unnormalized 32 kHz audio decode explicitly referenced by `MiniMaxH3AudioVAE.output_sample_rate`)
  - `comfy_extras/nodes_latent.py` (`LatentCut` L168–209 — 5D temporal `dim="t"` and 4D audio temporal `dim="x"` slicing via `torch.narrow`)
  - `nodes.py` (`SaveLatent` L510–564 & `LoadLatent` L565–602 — exact `float32` safetensors persistence with `latent_format_version_0` and `multiplier = 1.0`)
  - `comfy_extras/nodes_images.py` (`ImageFromBatch` L291–317 — exact frame-range slicing)
  - `comfy_extras/nodes_audio.py` (`TrimAudioDuration` L465–520, `SaveAudioAdvanced` L290–340 lossless FLAC, and `VAEDecodeAudio` L95–109 confirming independent per-call `std * 5.0` gain normalization)
  - `comfy_extras/nodes_video.py` (`CreateVideo` with optional `audio`, `SaveVideo`, `ConcatenateVideo`)
  - `comfy/ldm/minimax/vae.py` (`MiniMaxH3VideoVAE.decode_temporal` L597–605, L899–955 — 5-token chunk + 2-token overlap = 17f + 5f linear crossfade)
  - `comfy/ldm/minimax/audio_vae.py` (`MiniMaxH3AudioVAE` BigVGAN 32 kHz stereo vocoder, `hop_length = 800`, `40 Hz` latent rate, `output_sample_rate = 32000`)
  - `comfy/sd.py` (`VAE.decode` pre-allocated full-chain `float32` CPU RGB buffer L1430–1434; `MiniMaxH3AudioVAE` missing `extra_1d_channel` breaking tiled audio decode L548, L1159–1178, L1546–1565; `crop_input = True` open PR `#15972`)
  - `comfy_extras/nodes_minimax_h3.py`, `comfy_extras/nodes_context_windows.py`, `comfy/context_windows.py` (PR `#15439`, PR `#17425`, PR `#17993`, open PR `#17900`, open Issue `#15453`)
  - `server.py` (L1306–1315) & `main.py` (L449–460) (`POST /free` `free_memory=true` bug that implicitly triggers `unload_all_models()`, vs. `--cache-none` CLI flag in `comfy/cli_args.py`)
  - `execution.py` (`INPUT_TYPES()` refreshed per `POST /prompt` execution, enabling dynamic staging of `.latent` files into ComfyUI `input/` without server restart)
- `ttulttul/ComfyUI-Minimax-H3-Continuation` (Official Comfy Registry package `comfyui-minimax-h3-continuation`, `v0.6.3` @ `e1768d5`):
  - `continuation_nodes.py` (`MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`, `validate_h3_av_latent`, `audio_t_at_frame_boundary`), `README.md`, `docs/LEARNINGS.md`
- `docs.comfy.org/tutorials/video/minimax/minimax-h3` & `Comfy-Org/workflow_templates`

---

## 1. Executive Mandate, Research Synthesis & Architectural Decision (Choice A)

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements (`DO NOT CODE YET`):** This specification exhaustively defines the verified research findings, desired `{functionality}`, external ComfyUI/manifest/API/GCS/FFmpeg contracts, exact mathematical invariants, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper signatures, internal variable names, regexes, and mechanical diffs.
> 2. **Strict Zero-Hand-Rolled-ComfyUI-Code Mandate:** Rendering on Colab MUST use **ONLY** officially shipped `Comfy-Org/ComfyUI` core nodes paired with the existing Comfy Registry package `ttulttul/ComfyUI-Minimax-H3-Continuation` (`comfyui-minimax-h3-continuation`, already installed in all three episode notebooks). Zero custom ComfyUI nodes, zero custom diffusion/VAE math, and zero ComfyUI core monkey-patching are permitted.
> 3. **Arbitrary Caps Removed (Local Studio & Notebooks ONLY):**
>    - Remove the `1,440`-frame (`60.0s`) continuous chain ceiling (`MAX_CHAIN_RUN_FRAMES`) and remove the `< 64 GiB` `720`-frame (`30.0s`) L4 host-RAM block. Continuous chained runs of **any variable length** MUST execute in **`O(1)` constant CPU RAM (`<= 4.2 GiB` RGB peak) and `O(1)` constant GPU VRAM** on every supported GPU tier (`>= 21.0 GiB`: L4-24GB, A100-40GB, A100/H100-80GB).
>    - Remove the arbitrary `24`-clip episode cap (`MAX_EPISODE_CLIPS = 24`) from `{Custom Clip Builder}`, episode manifests, episode/single-clip compilers, batch queue records, all three episode notebooks, and automated FFmpeg assembly — supporting any `1..N` clip count cleanly.
> 4. **Preserved Hard Boundaries (Explicit Non-Goals):**
>    - **MiniMax-H3 Single-Pass Trained Ceiling (`<= 362f` / `15.08s`) Preserved:** Every individual sampling pass — unchained clip OR chained continuation window (`overlap_frames + extension_frames`) — MUST still strictly satisfy `<= 362` frames.
>    - **PLATODOOM WORLD (`{Public TikTok-Style Website}` `+ Create`) Locked to `<= 15s` Single Clip:** Public web submissions remain strictly single-clip (`clip_count == 1`, `num_frames in {124, 243, 362}`, `<= 15.08s`, `chain_from_previous == false`) to protect the shared Colab queue.
>    - **`Seed Bank Montage` & `Character Swap` Untouched:** `Seed Bank Montage` preserves its existing single-LLM-pass multi-clip montage bounds (`<= 8` default / existing behavior) and `Character Swap` preserves its existing `<= 15.0s` source-video swap cap.

### 1.1 Verified Pre-Specification Research Findings (Why the 1-Minute Cap Existed & Why Choice A Won)

Our read-only primary-source investigation audited `Comfy-Org/ComfyUI`, `docs.comfy.org`, `Comfy-Org/workflow_templates`, and `ttulttul/ComfyUI-Minimax-H3-Continuation`, proving:

1. **Root Cause of the 1-Minute Cap (Monolithic Final `VAEDecode` CPU RAM Wall, Not Sampling VRAM):**
   - Sampling VRAM per clip is already `O(1)` because each continuation pass samples at most `<= 362` frames.
   - However, executing an entire chained run inside **one monolithic ComfyUI graph** forces ComfyUI (`comfy/sd.py:1430-1434`, `comfy/ldm/minimax/vae.py:903-907`) to pre-allocate one contiguous `float32` CPU RGB buffer `[1, 3, total_frames, H, W]` at final `VAEDecode`: **`11.8125 MiB/frame`** at `768×1344` → **`16.53 GiB` at 60s**, **`33.20 GiB` at 2 min**, **`49.87 GiB` at 3 min**, **`99.68 GiB` at 6 min**, and **`166.16 GiB` at 10 min** (OOM-killing Colab A100-40GB `83.5 GiB` RAM past ~1 min, L4 `53 GiB` RAM past ~30s, and even A100-80GB `167 GiB` RAM by 10 min).
   - Compounding this, ComfyUI's active-workflow cache retained `O(N²)` intermediate concatenated cumulative latents across hops (`~12.2 GiB` by 6 min), and monolithic execution offered **zero mid-chain crash-resume** (losing hours of GPU work on any Colab disconnect).

2. **Evaluation of Official ComfyUI Alternatives & Selection of Choice A:**

| Evaluated Official Path | Official Support Status | Verdict | Empirically Verified Architectural Rationale |
|---|---|---|---|
| **Choice A (SELECTED): Latent-Space Relay Race** (`Comfy-Org/ComfyUI` core latent/video/audio nodes + existing Comfy Registry `ttulttul/ComfyUI-Minimax-H3-Continuation` 3 nodes) | **100% Official ComfyUI Core + existing Comfy Registry pack** *(0 hand-rolled nodes)* | **SELECTED (`{sufficient}`)** | Every required latent/slice/save/load/audio/video node already exists natively in ComfyUI core (`LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`). Achieves **`O(1)` constant RAM (`<= 4.2 GiB`)**, **zero VAE round-trip burn**, **bit-for-bit Video VAE seam parity**, **zero audio gain jumps**, **zero lip-sync drift across `1..∞` clips**, and **full per-clip GCS crash-resume + mid-chain re-roll**. |
| **Choice B (Rejected): Pixel/Audio-Space Relay Race via `MiniMaxH3AddGuide`** | 100% Pure `Comfy-Org/ComfyUI` Core *(no Registry packs)* | Rejected | Gives `O(1)` RAM and unlimited length, **but** forces a full Video+Audio VAE decode/encode round-trip on every clip boundary. Official `docs.comfy.org` explicitly warns this causes compounding generational burn (faces soften first; accelerated under 8-step Turbo), lacks authoritative 5-frame Video VAE seam blending, and requires lossless PNG+FLAC intermediates plus `39f` overlap to dodge unfixed PR `#15972` audio cropping. |
| **Pure-Core Masked Latent Inpaint (`SetLatentNoiseMask`)** | Core primitives exist; workflow unvalidated | Rejected | Unvalidated upstream for standalone relay without a joint multi-window finish; high risk of binary-mask seam flashing and brittle 5D/4D mask construction. |
| **`MiniMaxH3ContextWindows` (`sequential_steps` / `carry_frames`, PR `#17993`)** | 100% Pure `Comfy-Org/ComfyUI` Core | Rejected (`{insufficient}`) | Still allocates full-length `[1,3,T,H,W]` CPU RAM in monolithic `VAEDecode` (OOMs `> 60s` at `768p`), hard-caps at `3,600` frames (`150s`), breaks variable-length multi-clip Ref2VA prompts/refs via uniform center-ratio conditioning splits (`ERR-01` from FS-038), and has zero mid-episode crash-resume. |

3. **Four Critical Upstream ComfyUI Gotchas Discovered by Research (Mandatory Contract Guards):**
   - **Gotcha #1 — The `36` vs. `37` Audio-Token Boundary Crash & `-8.33 ms/clip` Lip-Sync Drift:**
     - `ttulttul`'s `validate_h3_av_latent()` enforces `audio_t == round(frame_count * 40 / 24)`. For a standalone `22`-frame tail (`22 * 40 / 24 = 36.667`), it hard-requires `37` audio tokens. Yet on a real timeline after a `362f` (`15s`) Clip 1 (`362 % 3 == 2`), the final 22 frames span `603 - 567 = 36` audio tokens — crashing `MiniMaxH3GuidedContinuationWindow` (`ValueError: expected 37, got 36`). Worse, relaying `119f` (`5s`) or `238f` (`10s`) extensions (`119 % 3 != 0`, `238 % 3 != 0`) drops `1/3` (`8.33 ms`) or `2/3` (`16.67 ms`) of an audio token per hop, drifting **`-500 ms` out of lip-sync over 5 minutes**.
     - **Proven Exact Fix:** Lock relay overlap to **`39` frames (`1.625s` = `12` video tokens = `65` audio tokens = `52,000` PCM samples @ 32 kHz EXACT)** — because `39 * 40 / 24 = 65.0` is an exact integer, ANY preceding clip length (`124f`, `243f`, `362f`, or any `51m` chained clip) has **exactly `65` audio tokens** in its final 39 frames — and lock all relay `extension_frames` to multiples of `lcm(17, 3) = 51` frames (`102`, `153`, `204`, `255`, `306`), each adding **exactly `85m` audio tokens (`68,000 * m` PCM samples)** with **zero cumulative A/V drift across `1..∞` clips** while staying strictly `<= 345f <= 362f`!
   - **Gotcha #2 — Video VAE 5-Frame Seam Crossfade Parity (`minimax_vae.py:899-955`):**
     - `MiniMaxH3VideoVAE.decode_temporal()` processes 7-latent-token chunks (`5` chunk + `2` overlap) with a `5`-frame linear pixel blend (`dec_overlap`) between consecutive chunks. A standalone clip's final `5` frames are emitted unblended.
     - **Proven Exact Fix:** In a chained run, every non-final clip (`C_i` where `C_{i+1}` has `chain_from_previous == true`) drops its last `5` unblended video frames via `ImageFromBatch`, while the follow-up clip decodes its bounded `MiniMaxH3AppendContinuation(tail_39f, sampled_window)` latent (`<= 345f`) and emits video starting at `batch_index = 39 - 5 = 34` (capturing the **exact** 5-frame VAE-blended crossfade `34..38` followed by new frames `39..end`). Because video holds back `5` frames (`0.208s`) while audio emits exact full-clip samples (`65`/`85m` token boundaries), intermediate relay video (`SaveVideo`, video-only) and lossless relay audio (`SaveAudioAdvanced`, `flac`, zero AAC priming delay) MUST be checkpointed as **separate elementary streams** per relay clip and concatenated independently into the final chain run — reconciling total video frames and total audio samples to the **exact single frame and exact single audio sample** with bit-for-bit Video VAE pixel parity to a monolithic decode!
   - **Gotcha #3 — `VAEDecodeAudio` Per-Clip Volume Jumps & Broken Tiled Audio Decode:**
     - Stock `VAEDecodeAudio` (`comfy_extras/nodes_audio.py:95-109`) divides every call by `max(1.0, 5.0 * torch.std(audio))`, causing audible loudness jumps at clip boundaries. Additionally, `MiniMaxH3AudioVAE` omits `extra_1d_channel` in `comfy/sd.py:1159-1178`, causing `VAEDecodeAudioTiled` (or OOM tiled fallback) to misroute into 2D spatial image tiling and crash.
     - **Proven Exact Fix:** Use official core **`LTXVAudioVAEDecode`** (`comfy_extras/nodes_lt_audio.py:53-84`, explicitly supported by `MiniMaxH3AudioVAE.output_sample_rate = 32000`), which skips `std * 5.0` rescaling completely, outputs raw BigVGAN `[-1, 1]` stereo waveforms with constant cross-clip gain, and runs per-clip (`<= 345f` → `~0.42 GB` VRAM) so it never approaches OOM.
   - **Gotcha #4 — `POST /free` Implicitly Unloads All Models (`server.py:1311-1314`, `main.py:451`):**
     - Sending `POST /free {"free_memory": true, "unload_models": false}` causes ComfyUI to drop the falsy `"unload_models"` flag and default `unload_models` to `free_memory` (`True`), unloading Qwen3-VL-32B + MiniMax-H3 DiT (`~40 GB`) between every clip!
     - **Proven Exact Fix:** Launch ComfyUI with its official **`--cache-none`** CLI flag (`comfy/cli_args.py:142`) and execute one clip per `POST /prompt` — automatically freeing intermediate clip tensors between passes while keeping all loaded models hot in VRAM/RAM.

---

## 2. Authoritative Mathematical Grid & Feature Surface Matrix

### 2.1 Exact Relay-Race Temporal Grid (`overlap_frames = 39`, `extension_frames = 51m`)

MiniMax-H3's `17k + 5` video grid (`24 FPS`, `5k + 2` video tokens) and `40 Hz` stereo audio grid (`800` PCM samples/token at `32 kHz`) align to exact integers on `lcm(17, 3) = 51`-frame strides and `39`-frame overlaps:

- **Universal Relay Overlap Baton (`overlap_frames = 39`):**
  - Visible span: `39 / 24 = 1.625s` exact
  - Video latent tail: `video_latent_t(39) = 12` tokens (`~4.43 MiB` `float32` at `768×1344`; `~2.24 MiB` at `544×960`)
  - Audio latent tail: `39 × 40 / 24 = 65` tokens exact (`16.6 KiB` `float32`; `52,000` PCM samples @ `32 kHz` exact)
  - Holds cleanly after **every** valid initial clip length (`124f`, `243f`, `362f`, or any chained `51m` clip) because `round(N * 5/3) - round((N - 39) * 5/3) == 65` for all integers `N >= 39`.

#### Canonical User-Facing Clip Presets (`{Custom Clip Builder}`) & Valid Manifest Extensions

| Preset Label | Unchained Sampled Frames | Unchained Visible Duration (`@24fps`) | Chained (`overlap = 39f`) Extension Frames (`51m`) | Chained Sampled Window (`39 + ext <= 362f`) | Chained Net Added Visible Duration | Chained Added Audio Tokens (`85m`, Exact) | Chained Added 32 kHz PCM Samples (Exact) | Valid Chained `[Shot N]` Cut Window (`[2.13s, win - 0.50s]`) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`5s`** *(default)* | **`124f`** (`k=7`) | `5.17s` *(display `5.0s`)* | **`102f`** (`51×2`) | **`141f`** (`5.88s`) | **`4.25s`** | **`170`** | `136,000` | **`[2.13s, 5.38s]`** |
| *(Optional API/Manifest `6.4s`)* | — | — | **`153f`** (`51×3`) | **`192f`** (`8.00s`) | **`6.38s`** | **`255`** | `204,000` | **`[2.13s, 7.50s]`** |
| **`10s`** | **`243f`** (`k=14`) | `10.12s` *(display `10.0s`)* | **`204f`** (`51×4`) | **`243f`** (`10.12s`) | **`8.50s`** | **`340`** | `272,000` | **`[2.13s, 9.62s]`** |
| *(Optional API/Manifest `10.6s`)* | — | — | **`255f`** (`51×5`) | **`294f`** (`12.25s`) | **`10.62s`** | **`425`** | `340,000` | **`[2.13s, 11.75s]`** |
| **`15s`** *(hard max)* | **`362f`** (`k=21`) | `15.08s` *(display `15.0s`)* | **`306f`** (`51×6`) | **`345f`** (`14.38s`) | **`12.75s`** | **`510`** | `408,000` | **`[2.13s, 13.88s]`** |

**Key Mathematical Invariants:**
1. Every canonical chained preset (`102f`, `204f`, `306f`) has a sampled window (`141f`, `243f`, `345f`) strictly **`<= 362f`** (MiniMax-H3's trained ceiling) and **`<=` prior FS-036 windows (`141f`, `260f`, `362f`)**, meaning compute and VRAM per clip never regress.
2. Any manifest/API request supplying `num_frames > 362` OR a chained `window_frames > 362` MUST fail fast (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
3. Any newly authored chained clip MUST use `overlap_frames = 39` and an exact `51m` extension from `{102, 153, 204, 255, 306}` (canonical UI presets map `124 -> 102`, `243 -> 204`, `362 -> 306`, displaying the exact chained net duration transparently in the UI whenever `Chain from previous clip` is ON, e.g. `5s (4.25s chained)`, `10s (8.50s chained)`, `15s (12.75s chained)`).

### 2.2 Feature Surface Matrix

| Surface | Clip Count Limit | Continuous Chain Length Limit | Chaining Mechanism | Duration Presets |
|---|---|---|---|---|
| **Local `platodoom films` → `{Custom Clip Builder}`** | **UNLIMITED (`>= 1`)** *(arbitrary `24`-clip cap removed)* | **UNLIMITED (`>= 1` clips, zero `60s`/`1,440f` cap, zero L4 `30s` block)** | Official Choice A Latent-Space Relay Race (`39f` overlap, `51m` extensions, per-clip GCS checkpointing) | Unchained: `5s (124f)` / `10s (243f)` / `15s (362f)`; Chained: `4.25s (102f)` / `8.50s (204f)` / `12.75s (306f)` *(plus optional manifest `153f` / `255f`)* |
| **Local `platodoom films` → `Seed Bank Montage`** | **UNTOUCHED** (`1..8` single-LLM-pass montage bounds preserved) | N/A (unchained montage) | Untouched | Untouched (`56/73/90/107/124f`) |
| **`{Public TikTok-Style Website}` (PLATODOOM WORLD) → `+ Create`** | **LOCKED TO `1` CLIP** | **NO CHAINING (`chain_from_previous == false`)** | Single native clip only | **`5s (124f)` / `10s (243f)` / `15s (362f)` (hard cap `<= 15s`)** |
| **Character Swap (Local Studio & PLATODOOM WORLD)** | **UNTOUCHED** | **UNTOUCHED** | **UNTOUCHED** (`<= 15.0s` source cap preserved) | **UNTOUCHED** |

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Removal of Arbitrary `24`-Clip & `1`-Minute Caps Across Studio, Compilers & APIs
1. **Unlimited Clip Count in `{Custom Clip Builder}` & Episode Manifests:**
   - Remove the `<= 24` upper bound (`MAX_EPISODE_CLIPS`) on episode `clip_count`, `clips[]` array validation, `clip_index` bounds, single-clip compile/add/reroll endpoints, `{FIFO Batch Notebook}` queue validation, and FFmpeg episode assembly.
   - Any positive integer `clip_count >= 1` with contiguous `clip_index == 1..clip_count` MUST validate cleanly across local Studio, GCS manifests, batch queues, and all three episode notebooks.
   - Local `{Custom Clip Builder}` UI MUST:
     - Remove `"Max 24 Clips Reached"` blocking states, `/24 Clips` pill caps, and `>= 24` add guards; display live counts cleanly (e.g., `Custom Clip Builder · 37 Clips`).
     - Keep draft clip cards, timeline arc summary, and total runtime estimates responsive and usable at `30–100+` clips (scrollable container, zero fixed-width overflow).
   - Channel preferences (`default_clip_count` used by Seed Bank Montage) remain cleanly bounded for single-pass LLM montage generation without imposing any upper cap on `{Custom Clip Builder}` episodes.
2. **Unlimited Continuous Chaining in `{Custom Clip Builder}`:**
   - Remove `MAX_CHAIN_RUN_FRAMES = 1440` (`60.0s`) enforcement from UI toggle gating, draft reordering, duration edits, manifest validation, prompt compilation, and all three episode notebooks.
   - Remove the `< 64 GiB` host-RAM pre-flight block (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` for `> 720f` `768p` chains on L4) because relay-race execution bounds peak decoded RGB RAM to `<= 4.2 GiB` regardless of chain length.
   - Preserved chaining invariants from FS-036 & FS-038:
     - Clip #1 can never set `chain_from_previous = true` (`INVALID_CHAIN_ON_FIRST_CLIP`); moving a chained clip into position #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`.
     - Chained clips default `chain_from_previous` to `false` (OFF) on new clips and reset to OFF after adding a clip.
     - `chain_from_previous = true` remains mutually exclusive with `frame_role = "start_frame"` (`CHAIN_START_FRAME_CONFLICT`), while allowing `Reference`, `Middle Frame`, and `End Frame`.
     - Chained clips inherit the chain run root's (`C_start`) `seed` and Auto `camera_style_id` (FS-038 §2.2), and propagate `C_start`'s seed cleanly across every contiguous chained follower (`2..N`).
     - Pinned `Middle Frame` timestamps on chained clips stay strictly inside `[0.5s, ext_visible_duration_sec - 0.5s]` and map on Colab to `frame_idx = 39 + round(keyframe_time_sec * 24)` (strictly inside `[39 + 12, window_frames - 12]`, never colliding with the 39-frame hidden overlap).
3. **Overlap-Aligned Chained Prompting (`1.625s` / `39f` Hidden Overlap):**
   - Update chained prompt authoring instructions and deterministic `[Shot N] At MM:SS.mmm` cut validation (evolving FS-038 §2.2 #2) to use the exact `39`-frame (`1.625s`) hidden overlap:
     - Compilers inform the LLM that `00:00.000–00:01.625` (`frames 0..38`) is occupied by `Clip i-1`'s hidden latent tail guide and discarded upon append, and that `[Shot 1]` MUST continue smoothly out of `Clip i-1`'s ending pose, camera motion, lighting, and location across `00:00.000–00:01.625` before advancing into Clip `i`'s new beat/destination after `00:01.625`.
     - Valid timed cuts `[Shot N] At MM:SS.mmm` (`N >= 2`) on chained clips MUST strictly satisfy **`overlap_sec + 0.50s <= t_k <= window_duration_sec - 0.50s`** (`2.125s <= t_k <= window_duration_sec - 0.50s` for `overlap_frames = 39`), rejecting earlier or late timestamps fail-fast with `INVALID_SHOT_TIMECODE`.
     - Spoken dialogue word pacing hints scale proportionally to the chained clip's net visible duration (`4.25s`, `8.50s`, `12.75s`).

### 3.2 Official Choice A Latent-Space Relay Race Execution on Colab (All 3 Episode Notebooks)

Applies identically to `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, and `notebooks/MiniMax_H3_Episode_Batch.ipynb`:

1. **ComfyUI Server Startup & Node Verification (Cells 2 & 4):**
   - Install official `ComfyUI` + official Comfy Registry package `ttulttul/ComfyUI-Minimax-H3-Continuation` (`comfyui-minimax-h3-continuation`). Zero hand-rolled custom nodes added.
   - Launch `ComfyUI/main.py` with **`--cache-none`** (alongside `--listen 127.0.0.1 --port 8188 --disable-auto-launch`). Notebooks MUST NOT invoke `POST /free` with `free_memory=true` between clips (avoiding the upstream model-unload trap).
   - Startup node verification (Cell 4) MUST fail fast before downloading weights or rendering if HTTP 200 `/object_info/<node>` fails for **any** of the required official nodes:
     - MiniMax-H3 & Continuation: `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`
     - Official Core Latent/Audio/Video Relay Nodes: `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`
     - Core Model/Sampling Loaders: `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`
   - Preserve FS-038's 3-tier precision matrix (`< 21 GiB` hard fail, L4 `pruned_w6a8`, A100-40GB `pruned_int8_convrot`, `>= 70 GiB` `pruned_bf16`, independent kernel probes, fail-fast VRAM telemetry, and `MiniMaxH3ContextWindows` unconditionally OFF for all `<= 362f` passes).

2. **Deterministic Per-Clip Relay Graph Execution (Four Exact Roles):**
   - Episodes partition into ordered render segments: unchained single clips `[C_i]` and contiguous chained runs `[C_start → ... → C_end]` of **any length `>= 2`**.
   - **Role 1 — Unchained Single Clip (`[C_i]`):**
     - Executes as one single-clip ComfyUI `/prompt` using `LTXVAudioVAEDecode` (consistent gain baseline across the entire episode) → `CreateVideo` → `SaveVideo` → write-ahead GCS checkpoint `clip_<NN>.mp4` (or `draft_clip_<NN>.mp4` in Turbo8). Unchanged external contract.
   - **Role 2 — Chain Run Root Clip (`C_start`, followed by chained `C_{start+1}`):**
     - Executes as one bounded ComfyUI `/prompt` (`num_frames` in `{124, 243, 362}`, seed = `chain_root_seed`):
       - **Baton Export:** `LTXVSeparateAVLatent` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent` (`relay_<NN>_tail_video.latent`) AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent` (`relay_<NN>_tail_audio.latent`).
       - **Video Stream (5-Frame Holdback):** `VAEDecode` → `ImageFromBatch(batch_index=0, length=num_frames - 5)` → `CreateVideo(audio=None, fps=24.0)` → `SaveVideo` (visually lossless H.264/MKV or MP4 at low CRF `<= 12` / matching production floor) → `relay_<NN>_video.mp4`.
       - **Audio Stream (Full Lossless):** `LTXVAudioVAEDecode` → `SaveAudioAdvanced(format="flac")` → `relay_<NN>_audio.flac` (exact `round(num_frames * 40 / 24) * 800` samples @ 32 kHz).
   - **Role 3 — Chain Run Interior Clip (`C_i`, `C_start < C_i < C_end`, followed by chained `C_{i+1}`):**
     - **Baton Staging:** Copy `relay_{i-1}_tail_video.latent` and `relay_{i-1}_tail_audio.latent` into ComfyUI's `input/` directory before submitting the `/prompt`.
     - Executes as one bounded ComfyUI `/prompt` (`window_frames = 39 + extension_frames <= 345 <= 362`, seed = `chain_root_seed`):
       - **Baton Load:** `LoadLatent(video)` + `LoadLatent(audio)` → `LTXVConcatAVLatent` → `tail_av` (`39f` / `12` video tokens / `65` audio tokens).
       - **Continuation Sampling:** `MiniMaxH3GuidedContinuationWindow(previous_av_latent=tail_av, overlap_frames=39, extension_frames=ext_f)` → `MiniMaxH3ReferenceToVideo(length=window_length, ...)` → optional `MiniMaxH3AddGuide` (`Middle Frame` at `39 + round(t*24)`, `End Frame` at `-1` on continuation window's fresh latent) → `MiniMaxH3LatentTailGuide` on the active positive conditioning edge → `BasicGuider` → `SamplerCustomAdvanced` → `MiniMaxH3AppendContinuation(previous_av_latent=tail_av, sampled_window=sampled)` → bounded `appended_av` (`39 + ext_f` frames).
       - **Next Baton Export:** `LTXVSeparateAVLatent(appended_av)` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent` (`relay_<NN>_tail_video.latent`) AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent` (`relay_<NN>_tail_audio.latent`).
       - **Video Stream (Exact 5-Frame Blended Seam + 5-Frame Holdback):** `VAEDecode(appended_av)` → `ImageFromBatch(batch_index=34, length=ext_f)` → `CreateVideo(audio=None, fps=24.0)` → `SaveVideo` → `relay_<NN>_video.mp4`.
       - **Audio Stream (Exact 1.625s Overlap Trim, Lossless):** `LTXVAudioVAEDecode(appended_av)` → `TrimAudioDuration(start_index=1.625, duration=ext_f / 24.0)` → `SaveAudioAdvanced(format="flac")` → `relay_<NN>_audio.flac`.
   - **Role 4 — Chain Run Terminal Clip (`C_end`, `chain_from_previous = true`, last clip of run):**
     - Identical to Role 3, **except**:
       - No next baton export is required.
       - Video slicing uses **`ImageFromBatch(batch_index=34, length=ext_f + 5)`**, keeping the final 5 closing frames of the chain run.

3. **Per-Clip Write-Ahead GCS Checkpointing, Multi-Session Crash-Resume & Mid-Chain Re-Roll:**
   - **Immediate Verification & Upload After Every Relay Clip:** Before starting Clip `i+1`, the notebook MUST verify locally:
     - `relay_<NN>_video.mp4` (`ffprobe` frame count strictly equals expected count: `N_1 - 5` for root, `ext_i` for interior, `ext_end + 5` for terminal),
     - `relay_<NN>_audio.flac` (`ffprobe` sample count strictly equals expected 32 kHz samples: `round(N_1 * 40 / 24) * 800` for root, `(ext_i // 51) * 68000` for follow-ups, tolerance `<= 2` samples),
     - Both `.latent` tail files (for non-terminal clips) exist, are non-empty safetensors matching exact expected tensor shapes (`[1, 24, 12, H/16, W/16]` and `[1, 32, 2, 65]`), and upload atomically to `{GCS Single Source of Truth}`.
   - **Zero-Loss Crash-Resume Across Colab Sessions:**
     - If a chain run's assembled segment MP4 (`chain_<SS>_to_<EE>.mp4`, or `draft_chain_<SS>_to_<EE>.mp4` in Turbo8) already exists on GCS and passes `ffprobe` validation (and no clip inside `SS..EE` is targeted by `REROLL_CLIP`), skip the entire chain run immediately.
     - Otherwise, walk `C_start .. C_end` in order: for each clip whose verified relay artifacts (`video`, `audio`, and `tail_{video,audio}.latent` if non-terminal) already exist on GCS, download/skip rendering that clip and advance directly to the first incomplete clip, staging the preceding clip's `relay_{i-1}_tail_{video,audio}.latent` baton into ComfyUI `input/`.
   - **Surgical Mid-Chain Re-Roll (`REROLL_CLIP = k`):**
     - If `REROLL_CLIP = k` targets Clip `k` inside chain run `C_start .. C_end`:
       - Preserve Clips `C_start .. C_{k-1}` untouched (verifying their checkpoints and `C_{k-1}`'s baton exist on GCS; failing fast if missing).
       - Invalidate and re-render ONLY `C_k .. C_end` (because downstream chained clips depend causally on `C_k`'s tail baton) and re-assemble `chain_<SS>_to_<EE>.mp4`.
   - **Deterministic Chain-Run Assembly (Exact Frame & Sample Reconciliation):**
     - Once all clips `C_start .. C_end` complete, FFmpeg assembles `chain_<SS>_to_<EE>.mp4` using two **`-f concat -safe 0`** playlist files (one for `relay_<NN>_video.mp4` video streams, one for `relay_<NN>_audio.flac` lossless audio streams — **`O(1)` open file descriptors** even for `100+` chained clips!), producing one seamless MP4 with zero internal cuts, zero crossfades, and zero AAC boundary clicks, verified by the FS-038 `|audio_dur - video_dur| <= 0.10s` parity gate and exact total frame count (`N_1 + sum(ext_i)`), then uploaded to GCS.
     - Optional post-assembly cleanup may remove local temporary NVMe relay files once `chain_<SS>_to_<EE>.mp4` is uploaded, while retaining GCS relay checkpoints (`relay/` prefix) so mid-chain `REROLL_CLIP = k` works later without re-rendering earlier clips.

4. **Scalable Final Episode Assembly (`1..N` Segments, Preserving FS-038 Lossless Mastering):**
   - Episode assembly (`stitch_episode_with_music_bed`) accepts **any** `clip_count >= 1` and **any** `segment_count >= 1` (removing the `1..24` guard).
   - Segment ordering MUST derive strictly from ordered `episode.json` clip indices (never lexicographic directory sorting, preventing `clip_100` from sorting ahead of `clip_20`).
   - All FS-038 audio mastering requirements remain strictly enforced: zero `amix` filters, `amerge + pan` on duration-aligned streams, single unity-gain `alimiter` (`level=false`), and fail-fast `|audio_dur - video_dur| <= 0.10s` post-encode parity gate.
   - To support arbitrarily large episodes (`50–200+` unchained segments) without hitting OS `ARG_MAX` or open file-descriptor limits, FFmpeg filtergraphs MUST be passed via `-filter_complex_script <temp_file>` (not raw CLI arguments), and very large unchained segment counts (`> 32` segments) MUST stitch in bounded hierarchical batches (e.g., groups of `<= 24` segments) before final mastering/watermarking.

---

## 4. Data & Interface Contract Changes (External Schemas Only)

### 4.1 Per-Clip Manifest Entry (`episode.json -> clips[i]`)
- **`clip_index`** *(integer `>= 1`)*: Contiguous `1..clip_count` with **no arbitrary upper limit** (previously capped at `24`).
- **`num_frames`** *(integer `<= 362`)*: Canonical unchained presets `{124, 243, 362}` (legacy Seed Bank Montage `{56, 73, 90, 107}` preserved).
- **`chain_from_previous`** *(boolean, optional, default `false`)*: Allowed for any `clip_index >= 2` in `custom_clip_builder` mode with **no cumulative frame cap**; unconditionally `false` on Clip #1 and on PLATODOOM WORLD public submissions.
- **`continuation`** *(object | null, derived deterministically when `chain_from_previous == true`)*:
  - `overlap_frames`: **`39`** *(exact `1.625s`, `12` video tokens, `65` audio tokens)*
  - `extension_frames`: **`102`** (`5s` preset, `4.25s` net) | **`204`** (`10s` preset, `8.50s` net) | **`306`** (`15s` preset, `12.75s` net) — plus optional valid `51m` manifest extensions **`153`** (`6.38s` net) and **`255`** (`10.62s` net)
  - `window_frames`: `39 + extension_frames` (`141` | `192` | `243` | `294` | `345`, strictly `<= 362`)
  - `overlap_video_tokens`: `12`
  - `overlap_audio_tokens`: `65`
  - `seam_video_holdback_frames`: `5`
- **`duration_sec`** *(number)*: Effective visible duration rounded to 2 decimals (`5.0`/`5.17`, `10.12`, `15.08` unchained; `4.25`, `6.38`, `8.50`, `10.62`, `12.75` chained — strictly `visible_frames / 24.0`).

### 4.2 GCS Checkpoint Layout (`{GCS Single Source of Truth}`)
Under the episode's GCS prefix (`channels/<cid>/episodes/<ep_id>/` or `platodoomsocial/<date>/<ep_id>/`):
- **Unchained Clip `c_idx`:** `clip_<idx>.mp4` (2-digit zero-padded for `1..99`, natural width for `>= 100`, resolved strictly by `clip_index`, never glob sort; prefixed `draft_` in Turbo8).
- **Completed Chained Run `c_start..c_end`:** `chain_<start>_to_<end>.mp4` (prefixed `draft_` in Turbo8).
- **Per-Clip Relay Checkpoints (inside `relay/` subfolder, or `draft_relay/` in Turbo8):**
  - `relay/relay_<idx>_video.mp4` *(video-only elementary stream: `N_1 - 5` frames for root, `ext_i` for interior, `ext_end + 5` for terminal)*
  - `relay/relay_<idx>_audio.flac` *(lossless 32 kHz stereo FLAC: exact full-clip samples)*
  - `relay/relay_<idx>_tail_video.latent` *(non-terminal chain clips only; exact `float32` safetensors `[1, 24, 12, H/16, W/16]`)*
  - `relay/relay_<idx>_tail_audio.latent` *(non-terminal chain clips only; exact `float32` safetensors `[1, 32, 2, 65]`)*

---

## 5. Operational & Performance Budgets

All budgets below are grounded directly in `MiniMaxH3VideoVAE` (`11.8125 MiB/f` @ `768×1344`), `MiniMaxH3AudioVAE` (`~29 MB/s` `fp32`), `SaveLatent` tensor sizing, and Colab Pro+ hardware envelopes:

| Dimension | Mandatory Operational Budget / Invariant | Empirical & Mathematical Basis |
|---|---|---|
| **Peak Decoded Video CPU RAM (ANY Chain Length — 1 min, 5 min, 30 min)** | **`<= 4.2 GiB`** (`768×1344`, `<= 362f` per clip) / **`<= 2.2 GiB`** (`544×960`, `<= 362f` per clip) — **strictly `O(1)` constant** | Each relay pass decodes at most `362f` (`4.18 GiB` on unchained/root `15s`) or `345f` (`3.98 GiB` on chained `12.75s`). Runs safely on L4 (`53 GiB` RAM), A100-40GB (`83.5 GiB` RAM), and A100/H100-80GB (`167 GiB` RAM). |
| **Peak Audio Decode VRAM (`LTXVAudioVAEDecode`)** | **`<= 0.45 GiB` VRAM** per clip (`<= 362f` / `15.08s`) — **strictly `O(1)` constant** | `MiniMaxH3AudioVAE` `estimate_decode_memory` = `~29 MB/s` in `fp32`; stays `> 50×` below OOM and never hits ComfyUI's broken tiled audio decode path. |
| **DiT Sampling Peak VRAM** | Identical to FS-038 (`~29–32.5 GiB` on A100-40GB `pruned_int8_convrot`; `~21.5 GiB` + async block prefetch on L4 `pruned_w6a8`; `~51.5 GiB` on 80GB `pruned_bf16`) — **strictly `O(1)` constant across clip index `1..∞`** | Every pass samples `<= 362f` with `MiniMaxH3ContextWindows = OFF` and `--cache-none` freeing prior pass outputs while keeping models loaded. |
| **Per-Clip Tail Baton Storage (NVMe & GCS)** | **`~4.45 MiB` per hop** at `768×1344` (`4.43 MiB` video `.latent` + `16.6 KiB` audio `.latent`); **`~2.26 MiB` per hop** at `544×960` | Exact `float32` safetensors sizes (`24 × 12 × 84 × 48 × 4` + `32 × 2 × 65 × 4` bytes). Upload time `< 1s` on Colab GCS backbone. |
| **Per-Clip Lossless Audio Intermediate (`FLAC`)** | **`~1.5–2.5 MiB`** per `4–15s` clip (`32 kHz` stereo FLAC); **`0`** AAC encoder priming delay samples | Eliminates `1024–2048`-sample AAC boundary clicks across multi-clip chains. |
| **Cumulative Audio/Video Lip-Sync Drift Across `1..100+` Chained Clips** | **`0.000 ms` drift (`0` dropped/gained audio samples)** | Exact integer divisibility: `39f = 65` audio tokens (`52,000` samples) and `51m = 85m` audio tokens (`68,000m` samples). |
| **Model Reload Overhead Between Chained Clips** | **`0` model unloads/reloads per clip** | `--cache-none` clears intermediate tensors while keeping DiT + Qwen3-VL + VAEs hot; `POST /free` with `free_memory=true` is strictly forbidden. |
| **Local Studio / API Validation Latency** | `<= 25 ms` for `50`-clip manifest validation; `<= 200 ms` Verbatim single-clip compile; **`0`** extra LLM calls | Pure in-memory linear validation over `1..N` clips. |
| **Colab Multi-Session Wall-Clock Resilience (`{FIFO Batch Notebook}` & `{Direct Studio Notebook}`)** | Per-clip GCS write-ahead checkpointing bounds maximum lost work on any unexpected Colab disconnect to **`< 1` single clip** (vs. losing entire multi-hour chain). `BatchLeaseHeartbeat` renews every `60s` (`900s` TTL) continuously across multi-hour episodes with no premature episode-length timeout. | Necessary for long 30-step films (e.g., 3 min `12×15s` ≈ `~6–9h`; 5 min `20×15s` ≈ `~10–15h` spanning 1–2 Colab sessions). |

---

## 6. Edge Cases & Deterministic Failure Modes

| # | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior (`{correctness}` / Fail-Fast) |
|---|---|---|
| **EC-01** | Operator chains `5`, `12`, `30`, or `60` clips continuously (e.g., `2 min`, `5 min`, `10+ min`, exceeding both old `60s` and `24`-clip caps) in `{Custom Clip Builder}`. | Validates cleanly with zero `CHAIN_RUN_DURATION_EXCEEDED` or `> 24` clip rejections; renders clip-by-clip on Colab in `<= 4.2 GiB` peak CPU RAM (including on L4 `53 GiB` RAM runtimes) and assembles one seamless `chain_<SS>_to_<EE>.mp4`. |
| **EC-02** | Clip #1 is `15s` (`362f`, where `362 % 3 == 2`) and Clip #2 is chained (`chain_from_previous = true`). | Clip #1 extracts exact `39f` (`12` video / `65` audio tokens — **NOT** `22f` which would yield `36` vs `37` mismatch). `validate_h3_av_latent` succeeds identically on `124f`, `243f`, and `362f` chain roots. |
| **EC-03** | Raw API or manifest requests a chained clip with `overlap_frames != 39`, a non-`51m` `extension_frames` (e.g., `119`, `238`, `340`), or `overlap + extension > 362` (e.g., `39 + 357 = 396f`). | For any new/compiled request: **fail fast** (`HTTP 400`, `INVALID_RELAY_CONTINUATION_GRID` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`). For pre-FS-042 published manifests on GCS: if `chain_<SS>_to_<EE>.mp4` is already checkpointed on GCS, reuse it cleanly; if an unrendered legacy manifest explicitly carries `overlap_frames = 22`, fail fast with an actionable `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` error (never silently shifting `22f -> 39f` over existing `[Shot N]` cut timestamps!). |
| **EC-04** | Chained clip prompt includes `[Shot 2] At 00:01.800` (inside or `< 0.50s` past the `1.625s` hidden overlap) OR `[Shot 2] At 00:14.100` on a `345f` (`14.38s`) chained clip. | Prompt validator **fails fast** (`INVALID_SHOT_TIMECODE`); valid chained cut window is strictly `[2.125s, window_duration_sec - 0.50s]`. |
| **EC-05** | Chained clip pins a `Middle Frame` at `t = 2.0s` (or `End Frame`). | Validates strictly within `[0.5s, ext_visible_duration_sec - 0.5s]` and maps on Colab to `frame_idx = 39 + round(2.0 * 24) = 87` (strictly outside `[0, 39)` hidden overlap) and `frame_idx = -1` for `End Frame`, with 1:1 pre-staged aspect-ratio center-crop (preserving FS-038 ERR-05 fix). |
| **EC-06** | Colab disconnects mid-chain after Clip 8 of a 15-clip continuous chain (`C_01..C_15`). | Clips `1..8` already committed verified `relay_<NN>_video.mp4`, `relay_<NN>_audio.flac`, and `relay_<NN>_tail_{video,audio}.latent` to GCS. On restart (even on a brand-new Colab VM), Clips `1..8` are skipped automatically, `relay_08_tail_{video,audio}.latent` (`~4.45 MiB`) is staged into ComfyUI `input/`, and rendering resumes directly at Clip 9. |
| **EC-07** | Corrupt or truncated `.latent` tail baton or missing `relay_<NN>_audio.flac` found on GCS during crash-resume at Clip 8. | Pre-stage shape/integrity check fails fast on the corrupt checkpoint for Clip 8, re-renders Clip 8 cleanly from Clip 7's valid baton (walking backward only as far as needed to find a verified intact checkpoint — never feeding a corrupt `.latent` tensor into ComfyUI). |
| **EC-08** | Operator sets `REROLL_CLIP = 6` on a 10-clip continuous chain (`C_01..C_10`). | Preserves Clips `1..5` untouched, stages `relay_05_tail_{video,audio}.latent` from GCS, re-renders ONLY Clips `6..10`, re-assembles `chain_01_to_10.mp4`, and re-stitches the episode. If `relay_05_tail_{video,audio}.latent` is missing from GCS, fails fast with an actionable diagnostic telling the operator which prerequisite clip baton is absent. |
| **EC-09** | Operator submits a `2`-clip or `chain_from_previous: true` request or `num_frames > 362` to PLATODOOM WORLD (`POST /api/submissions/scene`). | SSH Server Mac Web API **hard-rejects** with `HTTP 400` (`PUBLIC_CHAINING_NOT_SUPPORTED` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`); PLATODOOM WORLD remains strictly single-clip `<= 15s`. |
| **EC-10** | Episode contains `>= 100` clips (e.g., `105` clips: `clip_01..clip_105` or mixed long chains + unchained clips). | All manifest, checkpoint, and FFmpeg assembly paths resolve strictly by integer `clip_index` (never lexicographic glob order); FFmpeg uses `-f concat` playlists for chain runs and `-filter_complex_script` + bounded hierarchical staging for `> 32` unchained segments, avoiding `ARG_MAX` and `ulimit -n` failures. |
| **EC-11** | Startup node probe finds any required official ComfyUI node missing (e.g., older ComfyUI build lacking `LTXVSeparateAVLatent`, `LTXVAudioVAEDecode`, or `SaveAudioAdvanced`). | Cell 4 startup probe **fails fast** immediately before downloading weights or rendering, naming the exact missing node ID(s). |
| **EC-12** | An episode mixes multiple independent chains and unchained cuts (e.g., `Clip 1 [unchained]`, `Clips 2–6 [chained 5-clip run]`, `Clip 7 [unchained]`, `Clips 8–15 [chained 8-clip run]`). | Segment partitioner produces `[clip_01.mp4, chain_02_to_06.mp4, clip_07.mp4, chain_08_to_15.mp4]`. Each chain run executes via Choice A relay with zero internal cuts/crossfades; final episode assembly applies FFmpeg `0.15s` audio crossfades **strictly** across the 3 unchained segment boundaries. |

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared `{sufficient}` or complete until **all** of the following objectively measurable `{correct required outputs}` pass with zero `{errors}`:

1. **Automated Unit & Contract Verification Suite (Zero Regressions Across Existing FS-028..038 Suites + New FS-042 Coverage):**
   - **Cap Removal Verification:** Creating, validating, compiling, reordering, and segment-partitioning episodes with `25`, `40`, and `105` clips — including a continuous `10`-clip (`> 2 min`) and `30`-clip (`> 6 min`) chain run — succeeds with zero `MAX_EPISODE_CLIPS` or `CHAIN_RUN_DURATION_EXCEEDED` errors.
   - **PLATODOOM WORLD & Seed Bank Montage Protection:** `POST /api/submissions/scene` continues hard-rejecting `clip_count > 1`, `chain_from_previous: true`, and `num_frames > 362`; `Seed Bank Montage` continues operating identically to pre-FS-042.
   - **Exact `39f` / `51m` Relay Math & Prompt Timeline Verification:**
     - `resolve_clip_continuation` deterministically yields `overlap_frames = 39`, `overlap_video_tokens = 12`, `overlap_audio_tokens = 65`, and `extension_frames` in `{102, 204, 306}` (`window_frames` in `{141, 243, 345} <= 362`) for canonical presets `124 / 243 / 362` (plus optional `153 / 255`).
     - Chained `[Shot N]` cut timestamps `< 2.125s` or `> window_duration_sec - 0.50s` fail fast (`INVALID_SHOT_TIMECODE`); timestamps inside `[2.125s, window_duration_sec - 0.50s]` validate cleanly.
     - Chained `Middle Frame` guides map to `frame_idx = 39 + round(t * 24)` (`>= 51`, never colliding with `[0, 39)`).
   - **Notebook Graph & Startup Contract Assertions (All 3 Episode Notebooks):**
     - ComfyUI launch command includes `--cache-none` and contains **zero** `POST /free` calls with `free_memory=true`.
     - Zero custom Python ComfyUI node files are created or installed beyond official `ComfyUI` + `ttulttul/ComfyUI-Minimax-H3-Continuation`.
     - Cell 4 `REQUIRED_EPISODE_NODES` includes `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`.
     - Constructed per-clip relay graphs verify:
       - Root clip: `ImageFromBatch(0, N_1 - 5)`, `LTXVSeparateAVLatent` + `LatentCut(t, -12, 12)` + `LatentCut(x, -65, 65)` + `SaveLatent`, `LTXVAudioVAEDecode` + `SaveAudioAdvanced(flac)`.
       - Interior clip: `LoadLatent` + `LTXVConcatAVLatent` → `MiniMaxH3GuidedContinuationWindow(39, ext)` → `MiniMaxH3LatentTailGuide` (active conditioning edge) → `MiniMaxH3AppendContinuation` → `ImageFromBatch(34, ext)` + `LTXVAudioVAEDecode` + `TrimAudioDuration(1.625, ext / 24.0)` + next baton `SaveLatent`.
       - Terminal clip: `ImageFromBatch(34, ext + 5)` + `TrimAudioDuration(1.625, ext / 24.0)` + no baton export.
       - Zero `MiniMaxH3ContextWindows` and zero `VAEDecodeAudio` nodes inside relay graphs; `chain_root_seed` shared across all passes of a chain run; `check_host_ram_preflight` `720f` L4 block removed.

2. **Exact Mathematical & FFmpeg Assembly Verification (Local + Colab FFmpeg 6.1.1):**
   - Synthetic multi-part relay assembly test (`10`-clip and `30`-clip chains with `N_1 - 5` root, `ext_i` interior, `ext_end + 5` terminal video parts + exact `32 kHz` lossless FLAC parts):
     - Assembled `chain_01_to_<N>.mp4` has **exact total video frame count** `== N_1 + sum(ext_i)` (`0` dropped or duplicated frames).
     - Assembled audio has **exact expected sample count** (`round(total_frames * 40 / 24) * 800`, `0.000 ms` cumulative A/V drift across 30+ clips) and passes the FS-038 `|audio_dur - video_dur| <= 0.10s` parity gate on FFmpeg 6.1.1 (`-threads 13`) with zero `amix` filters.
   - `105`-clip index-resolution & `-filter_complex_script` stitch test verifies exact clip order (`1..105`, no `100` before `20`) and zero CLI `ARG_MAX` / file-descriptor failures.

3. **Live Colab End-to-End Runtime Reality Proof (Mandatory Before Sign-Off):**
   - Execute a **continuous `> 60s` chained episode** (e.g., `6`-clip or `8`-clip chained run totaling **`>= 75–90 seconds`** at `768×1344` Production or `544×960` Turbo8, including at least one `15s` `362f` Chain Root clip and a pinned `End Frame` / `Middle Frame` on a chained follow-up clip) on a Colab GPU runtime (including an **L4 `53 GiB` RAM** or **A100-40GB `83.5 GiB` RAM** runtime):
     - **Memory Telemetry Proof:** Live host-RAM telemetry confirms peak ComfyUI RSS remains flat (`O(1)`) across Clip 1 through Clip `N` with `<= 4.5 GiB` decode spike per clip (zero host-RAM OOM past 60s, and zero model reloads between clips).
     - **Seam & A/V Parity Proof:** `ffprobe` on `chain_01_to_<N>.mp4` and final `master_<ep_id>.mp4` confirms exact expected frame count, `|audio_dur - video_dur| <= 0.10s`, continuous smooth volume across clip seams (zero `std * 5` loudness steps), and exact lip-sync on the final clip.
     - **Crash-Resume & Mid-Chain Re-Roll Proof:** Interrupting a run after Clip 3 uploads its `relay_03_*` checkpoints + `.latent` baton, restarting the notebook fresh, and verifying Clips `1..3` are skipped cleanly while Clip 4 resumes directly from `relay_03_tail_{video,audio}.latent` on GCS; then verifying `REROLL_CLIP = 4` preserves Clips `1..3` and re-renders only Clips `4..N`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Runtime Dataflow Map — FS-042 Part 3 of 4 (Official Choice A Latent-Space Relay Race Engine Across All 3 Episode Notebooks)

**Run ID:** `20261227T024701-745-o511`  
**Branch:** `agent/codebase-mapper-20261227T024701-745-o511`  
**Authoritative Spec:** `functional_specification_042.md` (§1, §2.1, §3.2 #1–#3, §4.2, §5, EC-01..EC-03, EC-05..EC-08, EC-11..EC-12, §7 #1–#2 [relay assembly] ONLY)  
**Domain Vocabulary:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Scope Lock & Strict Part 1 / Part 2 / Part 4 Boundaries

FS-042 Part 1 (authoritative domain engine in `platodoom/*.py`, 39f/51m relay grid, unlimited caps, natural-width `1..99` / `>= 100` naming) and Part 2 (`{Custom Clip Builder}` unlimited UI & presets) are already merged on `HEAD`. **Part 3 of 4** migrates the Colab execution layer of all 3 Ref2VA episode notebooks from monolithic multi-pass single-graph chaining to the **Official Choice A Latent-Space Relay Race Engine**.

### Strictly In-Scope Files (Part 3 Editable Targets)
1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` — **Cells 0, 2, 4, 5 ONLY**
2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` — **Cells 0, 2, 4, 5 ONLY** (note: preserve Cell 5's embedded watermarker & final preview stitching region intact except where relay-produced `draft_chain_<SS>_to_<EE>.mp4` / `draft_clip_<tok>.mp4` feeds into it)
3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` — **Cells 0, 2, 4, 5 ONLY** (excluding Cell 5's Part 4 final assembly functions listed below)
4. Test suites requiring targeted FS-042 Part 3 updates + new FS-042 Part 3 verification suite:
   - `tests/test_fs036_long_clips_keyframes_chaining.py`
   - `tests/test_fs038_part2_colab_graphs.py`
   - `tests/test_fs038_part3_audio_mastering.py`
   - New dedicated Part 3 verification suite (e.g., `tests/test_fs042_part3_colab_relay_engine.py`)

### Strictly Out-of-Scope / DO NOT EDIT Boundaries
- **Part 4 Deferred Boundaries:**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` **Cell 6** (`stitch_episode_with_music_bed`, `_resolve_episode_segment_paths`, `_apply_platodoom_watermark_standalone`, `1..24` guard at Cell 6 L1 & L507–508) — **DO NOT EDIT**.
  - `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 5 **`_resolve_episode_segment_paths`**, **`stitch_episode_with_music_bed`**, and Cell 1 **`_apply_platodoom_watermark_standalone`** — **DO NOT EDIT**.
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` Cell 5 **`_apply_platodoom_watermark_standalone`** (must remain 100% byte-for-byte identical across all 5 notebooks per `tests/test_fs038_part3_audio_mastering.py:390-396`) — **DO NOT EDIT**.
- **Part 1 / Part 2 / Other Notebooks:**
  - **ZERO edits** to any `platodoom/*.py` file (`platodoom/channels.py`, `platodoom/films_colab.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, `platodoom/watermark.py`, etc. — read-only parity references only).
  - **ZERO edits** to `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, or `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`.
- **Zero Hand-Rolled ComfyUI Nodes:**
  - Colab notebooks MUST install/use **ONLY** official `Comfy-Org/ComfyUI` core nodes + existing Comfy Registry package `ttulttul/ComfyUI-Minimax-H3-Continuation` (`comfyui-minimax-h3-continuation`). Zero custom Python node files or ComfyUI monkey-patching permitted.

---

## 2. Current Project Shape & Entry Points

### 2.1 Three Episode Notebooks (Exact Cell Topology)

| Notebook | Role (`LANGUAGE.md`) | Total Cells | Cell 0 (MD) | Cell 1 (GCS + GPU) | Cell 2 (Install + Precision) | Cell 3 (Weights) | Cell 4 (ComfyUI Launch + Probe) | Cell 5 (Render Loop) | Cell 6 (Assembly) |
|---|---|---:|---|---|---|---|---|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (30-Step Realism / Base 20/30-Step Zero-LoRA) | 7 | 6 lines (`1..24` copy) | 880 lines (`HeadlessGCSColabClient`, `resolve_episode_render_flags`, `package_and_publish_web_delivery`, `VRAM_GB`, `RAM_GB`) | 238 lines (ComfyUI + `ttulttul` clone, `probe_minimax_quant_kernels`, `resolve_minimax_precision_and_vae`) | 133 lines (Base weights + conditional Realism LoRA) | 75 lines (`REQUIRED_EPISODE_NODES` [21], `main.py` without `--cache-none`) | 1108 lines (`REROLL_CLIP`, `MAX_CHAIN_RUN_FRAMES=1440`, legacy `22f`, `check_host_ram_preflight`, `1..24` guard, monolithic `build_realism_segment_graph`, `VAEDecodeAudio`) | 804 lines (**Part 4 — DO NOT EDIT**) |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-Step Turbo Draft) | 6 | 5 lines (`1..24` copy) | 804 lines (`HeadlessGCSColabClient`, `package_and_publish_web_delivery`, `VRAM_GB`, `RAM_GB`) | 238 lines (identical to Engine Cell 2) | 113 lines (Base weights + Turbo8 LoRA) | 75 lines (`REQUIRED_EPISODE_NODES` [21], `main.py` without `--cache-none`) | 1472 lines (NO `REROLL_CLIP` param yet, `MAX_CHAIN_RUN_FRAMES=1440`, legacy `22f`, `check_host_ram_preflight`, `1..24` guard, monolithic `build_turbo8_segment_graph`, `VAEDecodeAudio`, embedded watermarker L997–1396 + draft concat/web publish L1399–1472) | — |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (`queue/episodes/` & `platodoomsocial/queue/` warm drainer) | 6 | 5 lines (`1..24` copy) | 1839 lines (`StructuralJobError`, `JobAbortedByFenceOrCancel`, `HeadlessGCSColabClient`, OCC FIFO claim, `BatchLeaseHeartbeat` [`LEASE_TTL_SEC=900`, `HEARTBEAT_INTERVAL_SEC=60`, `SESSION_SOFT_LIMIT_SEC=36000`], `update_job_progress_fenced`, `ensure_nvme_free_space`, `_apply_platodoom_watermark_standalone`, `package_and_publish_web_delivery`) | 238 lines (identical to Engine Cell 2 except `#@title`) | 119 lines (Warm base weights + lazy Realism/Turbo LoRA) | 75 lines (`REQUIRED_EPISODE_NODES` [21], `main.py` without `--cache-none`) | 1596 lines (`MAX_CHAIN_RUN_FRAMES=1440`, legacy `22f`, `check_host_ram_preflight`, `1..24` guard, monolithic `build_episode_segment_graph`, `VAEDecodeAudio`, `_clear_comfy_execution_cache` using `POST /free`, Part 4 `_resolve_episode_segment_paths` L917–922 & `stitch_episode_with_music_bed` L925–1177, FIFO drain loop L1207–1585) | — |

### 2.2 Read-Only Upstream Configuration & Domain Parity Anchors
- **`platodoom/channels.py`** (Part 1 authoritative reference — DO NOT EDIT):
  - Constants (L83–145): `MIN_EPISODE_CLIPS = 1`, `MAX_CLIP_NUM_FRAMES = 362`, `CONTINUATION_OVERLAP_FRAMES = 39`, `LEGACY_CONTINUATION_OVERLAP_FRAMES = 22`, `CONTINUATION_OVERLAP_VIDEO_TOKENS = 12`, `CONTINUATION_OVERLAP_AUDIO_TOKENS = 65`, `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES = 5`, `CONTINUATION_EXTENSION_STRIDE_FRAMES = 51`, `VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`, `CHAIN_CONTINUATION_PRESETS` (`124 -> ext 102 / win 141`, `243 -> ext 204 / win 243`, `362 -> ext 306 / win 345`, each carrying all 6 keys). `MAX_EPISODE_CLIPS` and `MAX_CHAIN_RUN_FRAMES` are removed.
  - Functions: `resolve_clip_continuation` (L842–1053), `effective_clip_visible_frames` (L1056–1072), `keyframe_time_to_frame_index` (L1123–1136), `format_clip_index_token` (L1566–1579), `clip_checkpoint_filename` (L1582–1585), `chain_checkpoint_filename` (L1588–1599), `relay_checkpoint_paths` (L1602–1618), `partition_episode_render_segments` (L1672–1754).
- **`platodoom/films_colab.py`** (read-only staging caller — DO NOT EDIT):
  - `build_configured_episode_notebook_dict` (L999–1160): stamps `@param` lines in Engine and Turbo8 notebooks. Already supports stamping `"REROLL_CLIP": str(reroll_int)` (L1110, optional — stamps automatically if present in Turbo8 Cell 5, with no `<= 24` cap; verified for `reroll_clip=75` in `test_fs042_part1_relay_grid_and_caps.py:926`). Required stamped keys are `{"GCS_BUCKET", "GCS_PROJECT_ID", "CHANNEL_ID", "EPISODE_ID"}`.
  - `build_configured_batch_notebook_dict` (L2850–2990): stamps Batch Cell 1 `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`).

---

## 3. End-to-End Runtime Dataflow, Storage & Verified Upstream Contracts

### 3.1 Current Pre-FS-042 Runtime Dataflow (Root-Cause Parasites Being Replaced)
1. **ComfyUI Server (Cell 4):** Launches `python main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch` **without** `--cache-none`; probes 21 nodes including `VAEDecodeAudio` (which injects independent per-call `std * 5.0` loudness shifts). Batch Cell 5 calls `_clear_comfy_execution_cache` (`POST /free {"unload_models": false, "free_memory": true}`) on profile switches — triggering upstream ComfyUI's `server.py:1311-1314` bug that unloads all ~40 GB models.
2. **Episode Validation & Partitioning (Cell 5):**
   - Rejects `len(clips) > 24` (Engine L919, Turbo8 L834, Batch L1261).
   - `resolve_clip_continuation_nb` uses legacy `overlap_frames=22` and `extension_frames` `{119, 238, 340}` (which crashes `validate_h3_av_latent` on `362f` roots `36 vs 37` and introduces `-8.33 ms`/`-16.67 ms` lip-sync drift per hop).
   - `partition_episode_render_segments` enforces `MAX_CHAIN_RUN_FRAMES = 1440` (`CHAIN_RUN_DURATION_EXCEEDED`).
   - `check_host_ram_preflight` blocks `< 64 GiB` RAM machines (L4 `53 GiB`) from running `768p` chains `> 720f` (`INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`).
3. **Monolithic Single-Graph Chain Rendering (Cell 5):**
   - `build_*_segment_graph` chains all `len(segment_clips) >= 2` passes inside ONE ComfyUI `/prompt`, accumulating `cumulative_latent` (`O(N^2)` cache) and running ONE final `VAEDecode` (`11.8125 MiB/frame` contiguous CPU `float32` RGB allocation → OOMs past ~60s on A100-40GB and ~30s on L4) and `VAEDecodeAudio` → `CreateVideo` → `SaveVideo`.
   - Zero mid-chain GCS checkpointing or crash-resume; `REROLL_CLIP = k` in Engine re-renders the entire chain segment from `C_start`, and Turbo8 lacks `REROLL_CLIP` altogether.

### 3.2 Target FS-042 Part 3 Choice A Latent-Space Relay Race Dataflow

#### Step A — Server Launch & Startup Node Verification (Cell 4 across all 3 notebooks)
- Add `"--cache-none"` to `cmd` launching `ComfyUI/main.py`:
  `[sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--cache-none"]`.
- Update `REQUIRED_EPISODE_NODES` from 21 nodes to **29 exact official nodes** (removing `VAEDecodeAudio`, never including `MiniMaxH3ContextWindows`):
  - **MiniMax-H3 & Continuation (6):** `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`
  - **Official Core Latent / Audio / Video Relay Nodes (11):** `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`
  - **Core Model / Sampling Loaders (12):** `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`
- **Batch Cell 5 `_clear_comfy_execution_cache`:** Eliminate `POST /free` (`free_memory=true`) completely! **CRITICAL TEST COUPLING:** `tests/test_fs035_social_full_parity.py:901` asserts `self.assertIn("_clear_comfy_execution_cache", ep_c5_src)`. Keeping `def _clear_comfy_execution_cache(comfy_url: str) -> bool:` as an explicit `--cache-none` no-op (zero HTTP `/free` call, zero `free_memory` payload, returning `True` with a clear log) satisfies BOTH FS-042 §3.2 #1 / §7 #1 AND `test_fs035_social_full_parity.py:901` without touching `test_fs035`!

#### Step B — Verified Primary-Source ComfyUI Core Node Contracts (`Comfy-Org/ComfyUI` master & `ttulttul/ComfyUI-Minimax-H3-Continuation`)
Every input key, output index, and `/history/<prompt_id>` JSON key below was verified directly against upstream source code:

| Official Node ID | Source File | Verified `inputs` Keys | Verified Output Indices | Verified `/history/<prompt_id>` `outputs[nid]` Payload |
|---|---|---|---|---|
| `LTXVSeparateAVLatent` | `comfy_extras/nodes_lt.py:978` | `av_latent` (`LATENT`) | `0`: `video_latent`, `1`: `audio_latent` | — (non-output) |
| `LTXVConcatAVLatent` | `comfy_extras/nodes_lt.py:903` | `video_latent` (`LATENT`), `audio_latent` (`LATENT`) | `0`: `latent` (joint AV `NestedTensor`) | — (non-output) |
| `LatentCut` | `comfy_extras/nodes_latent.py:176` | `samples` (`LATENT`), `dim` (`"t"` for 5D video `[1,24,T,H/16,W/16]`; `"x"` for 4D audio `[1,32,2,T_a]`), `index` (`-12` / `-65`), `amount` (`12` / `65`) | `0`: sliced `LATENT` | — (non-output) |
| `SaveLatent` | `nodes.py:510` | `samples` (`LATENT`), `filename_prefix` (`STRING`) | `0`: passthrough `LATENT` | **`outputs[nid]["latents"]`**: `[{"filename": "<prefix>_00001_.latent", "subfolder": "...", "type": "output"}]` |
| `LoadLatent` | `nodes.py:565` | `latent` (`STRING`, filename relative to ComfyUI `input/` directory; `INPUT_TYPES()` rescans `input/` per prompt) | `0`: `LATENT` (`multiplier=1.0` when `latent_format_version_0` key exists) | — (non-output) |
| `LTXVAudioVAEDecode` | `comfy_extras/nodes_lt_audio.py:60` | **`samples`** (`LATENT`, accepts nested AV or audio-only latent), **`audio_vae`** (`VAE` — **NOTE: NOT `"vae"`!**) | `0`: `AUDIO` (`{"waveform": ..., "sample_rate": 32000}`, zero `std*5.0` gain rescaling!) | — (non-output) |
| `ImageFromBatch` | `comfy_extras/nodes_images.py:291` | `image` (`IMAGE`), `batch_index` (`INT`), `length` (`INT`) | `0`: sliced `IMAGE` | — (non-output) |
| `TrimAudioDuration` | `comfy_extras/nodes_audio.py:465` | `audio` (`AUDIO`), `start_index` (`FLOAT`, seconds: `1.625` -> exact `52000` samples @ 32 kHz), `duration` (`FLOAT`, seconds: `ext_f / 24.0` -> exact `(ext_f // 51) * 68000` samples @ 32 kHz) | `0`: trimmed `AUDIO` | — (non-output) |
| `SaveAudioAdvanced` | `comfy_extras/nodes_audio.py:290` | `audio` (`AUDIO`), `filename_prefix` (`STRING`), `format` (`"flac"` — `DynamicCombo` option `"flac"` has zero sub-inputs) | `0`: passthrough `AUDIO` | **`outputs[nid]["audio"]`**: `[{"filename": "<prefix>_00001.flac", "subfolder": "...", "type": "output"}]` |
| `CreateVideo` | `comfy_extras/nodes_video.py:209` | `images`, `fps` (`24.0`), optional `audio` (**OMIT `"audio"` key completely** for video-only relay clips), `bit_depth` (`8`), `color_space` (`"sRGB"`), `chroma_subsampling` (`"420"`) | `0`: `VIDEO` | — (non-output) |
| `SaveVideo` | `comfy_extras/nodes_video.py:137` | `video`, `filename_prefix`, `format` (`"mp4"`), `format.codec` (`"h264"`), `format.codec.encoding` (`"re-encode"`), `format.codec.encoding.crf` (`FLOAT`, use `<= 12.0` e.g. `min(float(video_crf), 12.0)` for relay intermediates) | `0`: passthrough `VIDEO` | **`outputs[nid]["images"]`** (or fallback `"videos"` / `"gifs"`): `[{"filename": "...", "subfolder": "...", "type": "output"}]` |
| `MiniMaxH3GuidedContinuationWindow` | `continuation_nodes.py` | `previous_av_latent` (the 39f `tail_av`), `overlap_frames` (`39`), `extension_frames` (`ext_f` in `{102,153,204,255,306}`) | `0`: `latent`, `1`: `window_length`, `2`: `overlap_video_tokens` (`12`), `3`: `overlap_audio_tokens` (`65`), `4`: `transition_video_tokens` (`0`), `5`: `transition_audio_tokens` (`0`) | — |
| `MiniMaxH3LatentTailGuide` | `continuation_nodes.py` | `positive`, `previous_av_latent` (`tail_av`), `target_av_latent` (`[win, 0]`), `overlap_video_tokens` (`[win, 2]`), `overlap_audio_tokens` (`[win, 3]`) | `0`: guided `CONDITIONING` (feeds `BasicGuider`) | — |
| `MiniMaxH3AppendContinuation` | `continuation_nodes.py` | `previous_av_latent` (`tail_av`), `sampled_window` (`[sampler, 0]`), `overlap_video_tokens` (`[win, 2]`), `overlap_audio_tokens` (`[win, 3]`), `transition_video_tokens` (`[win, 4]`), `transition_audio_tokens` (`[win, 5]`) | `0`: bounded `appended_av` (`39 + ext_f <= 345f`) | — |

#### Step C — Exact Four Per-Clip Graph Roles (All `<= 362f`, Constant `O(1)` RAM `<= 4.2 GiB`, Zero `VAEDecodeAudio`, Zero `MiniMaxH3ContextWindows`)

1. **Role 1 — Unchained Single Clip (`[C_i]`):**
   - Existing `build_realism_production_graph` (Engine) / `build_turbo8_clip_graph` (Turbo8) / `build_episode_clip_graph` (Batch).
   - **Required edit:** Replace node `"13"` `VAEDecodeAudio` (`{"samples": ["11", 0], "vae": ["4", 0]}`) with **`LTXVAudioVAEDecode` (`{"samples": ["11", 0], "audio_vae": ["4", 0]}`)**. Preserve all other node IDs (`"1".."18"`, `"100+"`, `"200+"`, `"300+"`) and minimal-globals compatibility for `test_fs028` and `test_fs035`.
2. **Role 2 — Chain Run Root Clip (`C_start`, `relay_role="chain_root"`):**
   - Samples `num_frames` (`124`, `243`, or `362`) with `noise_seed = chain_root_seed`, optional `MiniMaxH3AddGuide` (`start_frame` at `0`, `middle_frame` at `round(t*24)`, `end_frame` at `-1`) on `[ref2va, 1]`.
   - **Baton Export:** `LTXVSeparateAVLatent(av_latent=[sampler, 0])` →
     - `LatentCut(samples=[sep, 0], dim="t", index=-12, amount=12)` → `SaveLatent` (`tail_video`)
     - `LatentCut(samples=[sep, 1], dim="x", index=-65, amount=65)` → `SaveLatent` (`tail_audio`)
   - **Video Stream (5-Frame Holdback):** `VAEDecode(samples=[sampler, 0], vae=["3", 0])` → `ImageFromBatch(image=[vdec, 0], batch_index=0, length=num_frames - 5)` → `CreateVideo(images=[slice, 0], fps=24.0, bit_depth=8, color_space="sRGB", chroma_subsampling="420")` *(no `audio`)* → `SaveVideo(crf <= 12.0)`.
   - **Audio Stream (Full Lossless FLAC):** `LTXVAudioVAEDecode(samples=[sampler, 0], audio_vae=["4", 0])` → `SaveAudioAdvanced(audio=[adec, 0], format="flac")`.
3. **Role 3 — Chain Run Interior Clip (`C_i`, `C_start < C_i < C_end`, `relay_role="chain_interior"`):**
   - Stages previous clip's `relay_<prev_tok>_tail_video.latent` and `relay_<prev_tok>_tail_audio.latent` into ComfyUI `input/` before `/prompt`.
   - **Baton Load:** `LoadLatent(latent=prev_tail_video)` + `LoadLatent(latent=prev_tail_audio)` → `LTXVConcatAVLatent` → `tail_av` (`39f`).
   - **Continuation Sampling:** `MiniMaxH3GuidedContinuationWindow(previous_av_latent=tail_av, overlap_frames=39, extension_frames=ext_f)` → `MiniMaxH3ReferenceToVideo(length=[win, 1], ...)` → optional `MiniMaxH3AddGuide` (`middle_frame` at `39 + round(t*24)`, `end_frame` at `-1`, binding `latent=[win, 0]` and sharing exact `LoadImage` node ID) → `MiniMaxH3LatentTailGuide` on active conditioning edge → `BasicGuider` + `RandomNoise(noise_seed=chain_root_seed)` + `SamplerCustomAdvanced(latent_image=[win, 0])` → `MiniMaxH3AppendContinuation(previous_av_latent=tail_av, sampled_window=[sampler, 0], ...)` → bounded `appended_av` (`39 + ext_f <= 345f`).
   - **Next Baton Export:** `LTXVSeparateAVLatent(av_latent=[append, 0])` → `LatentCut(dim="t", index=-12, amount=12)` → `SaveLatent` (`tail_video`) AND `LatentCut(dim="x", index=-65, amount=65)` → `SaveLatent` (`tail_audio`).
   - **Video Stream (5-Frame Blended Seam + 5-Frame Holdback):** `VAEDecode(samples=[append, 0], vae=["3", 0])` → `ImageFromBatch(image=[vdec, 0], batch_index=34, length=ext_f)` → `CreateVideo` *(no `audio`)* → `SaveVideo(crf <= 12.0)`.
   - **Audio Stream (Exact 1.625s Trim, Lossless FLAC):** `LTXVAudioVAEDecode(samples=[append, 0], audio_vae=["4", 0])` → `TrimAudioDuration(audio=[adec, 0], start_index=1.625, duration=ext_f / 24.0)` → `SaveAudioAdvanced(format="flac")`.
4. **Role 4 — Chain Run Terminal Clip (`C_end`, `relay_role="chain_terminal"`):**
   - Identical to Role 3 **EXCEPT**:
     - **Zero** baton export nodes (`LTXVSeparateAVLatent` / `LatentCut` / `SaveLatent` omitted).
     - Video slicing uses **`ImageFromBatch(image=[vdec, 0], batch_index=34, length=ext_f + 5)`** (emits blended seam `34..38` + new frames + final 5 closing frames).
     - Audio slicing stays `LTXVAudioVAEDecode` → `TrimAudioDuration(start_index=1.625, duration=ext_f / 24.0)` → `SaveAudioAdvanced(format="flac")`.

#### Step D — Per-Clip Local Verification, GCS Write-Ahead Checkpointing, Crash-Resume & Surgical `REROLL_CLIP` (§3.2 #3, §4.2, EC-03, EC-06, EC-07, EC-08)

- **GCS Paths (exact parity with `platodoom/channels.py:relay_checkpoint_paths`):**
  - Clip index token: `format_clip_index_token(clip_index)` (`f"{clip_index:02d}"` -> `"01".."99"`, `"100"`, `"105"`).
  - Unchained segment: `clip_<tok>.mp4` (Engine/Batch) or `draft_clip_<tok>.mp4` (Turbo8).
  - Assembled chain run: `chain_<start_tok>_to_<end_tok>.mp4` (Engine/Batch) or `draft_chain_<start_tok>_to_<end_tok>.mp4` (Turbo8).
  - Per-clip relay subfolder: `relay/` (Engine/Batch) or `draft_relay/` (Turbo8):
    - `{pfx}/relay_<tok>_video.mp4`
    - `{pfx}/relay_<tok>_audio.flac`
    - `{pfx}/relay_<tok>_tail_video.latent` *(non-terminal only)*
    - `{pfx}/relay_<tok>_tail_audio.latent` *(non-terminal only)*
- **Strict Local Verification Gates (Before GCS Upload & During Crash-Resume Reuse):**
  - **Video part (`relay_<tok>_video.mp4`):** `ffprobe` verifies `width == expected_w`, `height == expected_h`, and **exact frame count** (`nb_frames` or packet count via `-count_frames`/`-count_packets` fallback if `nb_frames` is `"N/A"`) equals:
    - Root: `N_1 - 5`
    - Interior: `ext_i`
    - Terminal: `ext_end + 5`
  - **Audio part (`relay_<tok>_audio.flac`):** `ffprobe` verifies stereo (`channels == 2`), `sample_rate == 32000`, and **exact sample count** (`duration_ts` / `sample_rate * duration` or decoded sample count) within `<= 2` samples of:
    - Root: `round(N_1 * 40 / 24) * 800`
    - Follow-up: `(ext_i // 51) * 68000`
  - **Latent tail batons (`relay_<tok>_tail_{video,audio}.latent`):** Pure-Python `safetensors` header integrity validator (zero `torch`/`safetensors` dependency required!):
    - Parses 8-byte little-endian `uint64` header length + UTF-8 JSON header; verifies `8 + header_len + max_data_offset == file_size` (detects truncated uploads/downloads immediately!).
    - Verifies `"latent_format_version_0"` key present and `"latent_tensor"` dtype in `("F32", "BF16", "F16")` (`"F32"` expected from `SaveLatent`).
    - Verifies exact tensor shape:
      - Video baton: `[1, 24, 12, height // 16, width // 16]` (e.g. `[1, 24, 12, 84, 48]` @ `768×1344`, `[1, 24, 12, 60, 34]` @ `544×960`).
      - Audio baton: `[1, 32, 2, 65]`.
- **Multi-Session Crash-Resume & Corrupt Checkpoint Backward Recovery (EC-06, EC-07):**
  1. First, if assembled segment `chain_<SS>_to_<EE>.mp4` (or `draft_chain_<SS>_to_<EE>.mp4`) already exists on GCS, passes `ffprobe` validation, AND `REROLL_CLIP` does NOT fall inside `seg["clip_indices"]`: download/reuse it cleanly and skip the entire chain run! *(Note: this ALSO satisfies EC-03 for already-checkpointed pre-FS-042 `overlap_frames=22` segments if `partition_episode_render_segments(..., allow_legacy_overlap=True)` is used at the top of the render loop before enforcing strict `resolve_clip_continuation_nb` on segments that actually require rendering!)*
  2. Otherwise, before rendering any clip in the chain, validate all continuation metadata strictly via `resolve_clip_continuation_nb` (failing fast on unrendered legacy `overlap_frames=22` with `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`).
  3. Determine the exact resume point by walking `C_start .. C_end` in order:
     - For each clip `C_i`, try downloading any missing local relay files from GCS and run all 3 local verifiers (video frame count, audio FLAC sample count, and `.latent` shapes for non-terminal clips).
     - The **first** clip whose local+GCS checkpoint is missing OR fails integrity verification becomes the resume start index `resume_pos`. Because checkpoints are verified strictly forward from `C_start`, `C_{resume_pos - 1}` is guaranteed to have a verified intact baton (and if `C_8` is corrupt per EC-07, `C_1..C_7` pass verification, `C_8` fails verification, so rendering cleanly resumes at `C_8` using `C_7`'s verified baton — walking backward only as far as needed if `C_7` were also corrupt, never feeding a corrupt `.latent` into ComfyUI!).
- **Surgical Mid-Chain Re-Roll (`REROLL_CLIP = k`, EC-08 — Engine & Turbo8):**
  - Add `REROLL_CLIP = 0 #@param {type:"integer"}` to Turbo8 Cell 5 (matching Engine Cell 5 L14; `platodoom/films_colab.py:1110` already stamps it automatically!).
  - When `REROLL_CLIP = k > 0`:
    - Segments NOT containing `k`: preserve untouched (verify local/GCS assembled MP4 exists; fail fast if missing).
    - Unchained segment `[C_k]`: re-render `clip_<tok>.mp4` (or `draft_clip_<tok>.mp4`) and upload.
    - Chain segment `C_start .. C_end` containing `k` at position `reroll_pos`:
      - Do NOT skip via existing `chain_<SS>_to_<EE>.mp4`.
      - For `C_start .. C_{k-1}`: require verified local/GCS relay checkpoints (`video`, `audio`, and `C_{k-1}`'s `tail_{video,audio}.latent` baton). If any prerequisite checkpoint or `C_{k-1}`'s baton is missing or corrupt on GCS, **fail fast immediately** naming the exact missing/corrupt prerequisite clip and GCS path(s) (EC-08).
      - For `C_k .. C_end`: ignore any pre-existing stale relay checkpoints on GCS/local (unlink local stale files), re-render ONLY `C_k .. C_end` sequentially from `C_{k-1}`'s staged baton, verify + overwrite each `relay_<j>_*` atomically on GCS, then re-assemble and overwrite `chain_<SS>_to_<EE>.mp4` on GCS.
- **Dual-Stream `-f concat` Chain Assembly (`assemble_relay_chain_segment`, §3.2 #3 & §7 #2):**
  - Writes two temporary concat playlist files (`relay_video_concat.txt` listing `relay_<tok>_video.mp4` in exact `clip_index` order, and `relay_audio_concat.txt` listing `relay_<tok>_audio.flac` in exact `clip_index` order) — **`O(1)` open file descriptors** even for 100+ chained clips.
  - Verifies cumulative FLAC sample count across all parts equals `round(expected_total_frames * 40 / 24) * 800` (`0` dropped/gained samples).
  - Runs FFmpeg with `-f concat -safe 0 -i <video_list> -f concat -safe 0 -i <audio_list> -map 0:v:0 -map 1:a:0 -c:v libx264 -crf <video_crf> -pix_fmt yuv420p -r 24 -c:a aac -b:a 192k -ar 32000 -ac 2 -movflags +faststart <tmp_out>` (zero `amix`, zero crossfades inside the chain run!).
  - Post-encode fail-fast verification gate on `<tmp_out>` before `os.replace`:
    - Exact video frame count `== N_1 + sum(ext_i)` (`0` dropped/duplicated frames).
    - Both video and audio streams present with valid positive durations.
    - FS-038 A/V parity gate: `abs(audio_dur - video_dur) <= 0.10` seconds.
  - Uploads assembled `chain_<SS>_to_<EE>.mp4` (or `draft_chain_<SS>_to_<EE>.mp4`) to GCS; optionally removes local temporary NVMe relay files while retaining GCS `relay/` checkpoints for future `REROLL_CLIP = k`.
- **Batch Multi-Session Heartbeat & Incremental Progress (`MiniMax_H3_Episode_Batch.ipynb` Cell 5):**
  - `BatchLeaseHeartbeat` (Cell 1 L766–815) already renews every `HEARTBEAT_INTERVAL_SEC = 60` (`LEASE_TTL_SEC = 900`) in a background daemon thread, and `SESSION_SOFT_LIMIT_SEC = 36000` is checked only between jobs (L1208).
  - Inside Batch Cell 5's relay loop:
    - Check `hb.raise_if_aborted()` before EVERY individual relay clip `C_i` (not only once per segment).
    - Call `update_job_progress_fenced(...)` after EVERY completed or crash-resumed relay clip `C_i` (appending `c_idx` to `done_indices`, setting `clip_current=c_idx`, `clip_total=len(clips)`), AND again after `chain_<SS>_to_<EE>.mp4` is assembled & uploaded.
    - Track staged per-clip `.latent` batons and ComfyUI output files in `staged_comfy_files` / clean up temporary ComfyUI `output/` & `input/` copies after each clip's verified copy+upload so long 50–100 clip jobs stay `O(1)` on NVMe (`NVME_MIN_FREE_GB = 15.0`).

---

## 4. Existing Modules, Notebook Functions & Part 1 Parity Contracts

### 4.1 `platodoom/channels.py` Part 1 Parity Contract (Read-Only Reference)

| Symbol (`platodoom/channels.py`) | Exact Value / Behavior | Notebook Parity Requirement (Cells 5 of Engine, Turbo8, Batch) |
|---|---|---|
| `MAX_CLIP_NUM_FRAMES` | `362` | Keep `362` |
| `MAX_CHAIN_RUN_FRAMES` | **REMOVED** | **REMOVE** from all 3 notebooks |
| `CONTINUATION_OVERLAP_FRAMES` | `39` | Update `22 -> 39` |
| `LEGACY_CONTINUATION_OVERLAP_FRAMES` | `22` | Add `22` |
| `CONTINUATION_OVERLAP_VIDEO_TOKENS` | `12` | Add `12` |
| `CONTINUATION_OVERLAP_AUDIO_TOKENS` | `65` | Add `65` |
| `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES` | `5` | Add `5` |
| `CONTINUATION_EXTENSION_STRIDE_FRAMES` | `51` | Add `51` |
| `VALID_CHAIN_EXTENSION_FRAMES` | `(102, 153, 204, 255, 306)` | Add `(102, 153, 204, 255, 306)` |
| `CHAIN_CONTINUATION_PRESETS` | `124 -> {39,102,141,12,65,5}`, `243 -> {39,204,243,12,65,5}`, `362 -> {39,306,345,12,65,5}` | Exact 6-key dict parity |
| `resolve_clip_continuation` (L842–1053) | 3-level fail-fast precedence: (1) `> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, (2) `overlap_frames == 22` -> `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`, (3) non-`39f` / non-`51m` / mismatched `window_frames` / mismatched tokens/holdback / non-dict / bool -> `INVALID_RELAY_CONTINUATION_GRID`. Accepts optional `153f` & `255f` extensions cleanly. | Mirror identically in `resolve_clip_continuation_nb` (raising `StructuralJobError(code, msg)` in Batch, `RuntimeError(f"{code}: {msg}")` in Engine & Turbo8) |
| `format_clip_index_token` (L1566–1579) | Validates positive int (rejects bool / `<= 0`), returns `f"{clip_index:02d}"` (`"01".."99"`, `"100"`, `"105"`) | Mirror in notebooks |
| `relay_checkpoint_paths` (L1602–1618) | Returns `{"video": "{pfx}/relay_{tok}_video.mp4", "audio": "{pfx}/relay_{tok}_audio.flac", "tail_video": None if is_terminal else ..., "tail_audio": None if is_terminal else ...}` | Mirror in notebooks (`pfx = "draft_relay" if draft else "relay"`) |
| `partition_episode_render_segments` (L1672–1754) | Unlimited clips & unlimited continuous chains; Clip #1 `chain_from_previous=True` -> `INVALID_CHAIN_ON_FIRST_CLIP`; natural-width checkpoint filenames. | Mirror in notebooks; MUST still accept unchained `<= 362` clip frame counts (e.g. `48, 72, 96, 108` used in `test_fs038_part3_audio_mastering.py`) AND support `allow_legacy_overlap: bool = False` (default `False` for strict parity; `True` at render-loop entry so already-checkpointed pre-FS-042 `chain_<SS>_to_<EE>.mp4` on GCS can be reused per EC-03 before strict validation runs on unrendered chains). |

### 4.2 Existing Notebook Functions to Reuse / Extend / Replace

| Function | Engine Cell 5 | Turbo8 Cell 5 | Batch Cell 5 | Part 3 Action |
|---|---|---|---|---|
| `resolve_clip_continuation_nb` | L42–56 | L41–55 | L30–44 | **Rewrite for 100% Part 1 `39f`/`51m` parity + 3-level fail-fast precedence** |
| `partition_episode_render_segments` | L59–116 | L58–115 | L47–104 | **Extend**: remove `MAX_CHAIN_RUN_FRAMES` cap, use `format_clip_index_token`, support `allow_legacy_overlap: bool = False` (marking `legacy_overlap_22` on segments) |
| `should_enable_context_windows` | L119–125 | L118–124 | L107–113 | **Reuse untouched** (returns `False` — asserted by `test_fs036` & `test_fs038_part2`) |
| `require_probed_vram_gb` | L128–166 | L127–165 | L116–154 | **Reuse untouched** (FS-038 EC-09 gate — asserted by `test_fs038_part2`) |
| `check_host_ram_preflight` | L169–179 & L944 | L168–178 & L859 | L157–167 & L1311 | **Remove `< 64 GiB` `720f` L4 block** (either delete function + call site or replace with non-blocking O(1) telemetry check that never raises `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` on 53 GiB L4; update `test_fs036`) |
| `extract_clip_ref_guides` | L182–217 | L181–216 | L170–205 | **Reuse/verify**: automatically shifts `middle_frame` to `39 + round(t*24)` (`min_allowed = 39 + 12 = 51`, `max_allowed = win_len - 12`) once `resolve_clip_continuation_nb` returns `overlap_frames=39`; keep `CHAIN_START_FRAME_CONFLICT` guard |
| `find_save_video_node_id` | L220–225 | L219–224 | L208–213 | **Reuse untouched** (tested in `test_fs036` & `test_fs038_part2`) |
| `stage_reference_image_for_comfy` | L228–327 | L227–326 | L216–315 | **Reuse untouched** (FS-038 EC-11 1:1 keyframe pre-crop — asserted by `test_fs038_part2`) |
| `strip_realism_trigger_from_prompt` / `ensure_realism_trigger_in_prompt` | L382–402 | — | L344–364 | **Reuse untouched** (asserted by `test_fs028`, `test_fs035`, `test_fs036`) |
| `build_realism_production_graph` / `build_turbo8_clip_graph` / `build_episode_clip_graph` | L450–585 | L416–530 | L426–571 | **Extend**: switch node `"13"` from `VAEDecodeAudio` (`vae`) to `LTXVAudioVAEDecode` (`audio_vae`); keep all other node IDs & minimal-globals AST extractability intact |
| `build_realism_segment_graph` / `build_turbo8_segment_graph` / `build_episode_segment_graph` | L588–853 | L533–768 | L574–854 | **Replace monolithic multi-pass graph with Choice A per-clip relay graph builder(s)** (e.g., `build_*_relay_clip_graph` returning `(graph, output_node_ids)` for roles `unchained` / `chain_root` / `chain_interior` / `chain_terminal`, enforcing `require_probed_vram_gb`, `chain_root_seed`, zero `VAEDecodeAudio`, zero `MiniMaxH3ContextWindows`, shared `LoadImage` IDs for `MiniMaxH3AddGuide`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced(flac)`, `LoadLatent`+`LTXVConcatAVLatent`, `LTXVSeparateAVLatent`+`LatentCut`+`SaveLatent`). Eliminate monolithic multi-clip `VAEDecode`! |
| `submit_comfyui_clip` / `submit_comfyui_clip_fenced` | L856–907 | L771–820 | L857–914 | **Preserve single-video return for backward compatibility**, and add multi-output relay submission helper (`submit_comfyui_relay_pass` / `submit_comfyui_relay_pass_fenced`) parsing `video` (`videos`/`images`/`gifs`), `audio` (`audio`), and optional `tail_video`/`tail_audio` (`latents`) from `/history/<prompt_id>` with the same bounded `max_transient_poll_errors=5` retry + Batch heartbeat fencing |
| `_clear_comfy_execution_cache` | — | — | L1190–1204 | **Replace `POST /free` body with `--cache-none` no-op** (zero `/free` HTTP request, zero `free_memory=true`, symbol retained for `test_fs035:901`) |
| **NEW Helpers (All 3 Notebooks Cell 5)** | NEW | NEW | NEW | `format_clip_index_token`, `relay_checkpoint_paths`, `verify_relay_video_part` (exact `nb_frames` + dims), `verify_relay_audio_part` (exact 32 kHz stereo FLAC sample count `<= 2` tol), `verify_safetensors_latent_file` (pure-Python safetensors header & exact `[1,24,12,H//16,W//16]` / `[1,32,2,65]` shape check), `assemble_relay_chain_segment` (dual-stream `-f concat -safe 0`, exact total frame count, exact FLAC sample sum, FS-038 `<= 0.10s` A/V parity gate) |

---

## 5. Required Code Edits, Upstream Callers & Coupled Test Suites

### 5.1 Notebook Edits Summary (Cells 0, 2, 4, 5 Across All 3 Episode Notebooks)
- **Cell 0 (Markdown — all 3 notebooks):** Update `1..24` clip copy to unlimited (`1..N` clips) and note Choice A Latent-Space Relay Race unlimited continuous chaining.
- **Cell 2 (Install + Precision — all 3 notebooks):** Audit confirms Cell 2 already clones `ComfyUI` + `ttulttul/ComfyUI-Minimax-H3-Continuation`, installs `Pillow`, and prints `ContextWindows=OFF (native single-pass <= 362f)`. Confirm zero `1..24` or `MAX_CHAIN_RUN_FRAMES` references; no functional change needed unless banner note is desired (do NOT change the `ContextWindows=OFF (native single-pass <= 362f)` string asserted by `test_fs038_part2_colab_graphs.py:354`!).
- **Cell 4 (ComfyUI Launch + Node Probe — all 3 notebooks):**
  - Append `"--cache-none"` to `cmd`.
  - Update `REQUIRED_EPISODE_NODES` to the exact 29 official nodes (remove `VAEDecodeAudio`, add `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`).
- **Cell 5 (Render Loop & Graph Builders — all 3 notebooks):**
  - Remove `1 <= len(clips) <= 24` upper bound → enforce `len(clips) >= 1` (`if len(clips) < 1:`).
  - Remove `MAX_CHAIN_RUN_FRAMES = 1440` and `< 64 GiB` `720f` L4 host-RAM block.
  - Upgrade `resolve_clip_continuation_nb` & `partition_episode_render_segments` to exact `39f`/`51m` Choice A grid with natural-width `1..99`/`>= 100` naming and EC-03 reuse-vs-fail-fast behavior.
  - Switch unchained single-clip audio decode to `LTXVAudioVAEDecode` (`audio_vae`).
  - Replace monolithic multi-clip segment graph builder with Choice A per-clip relay graph builder (Roles 1–4), multi-output `/history/<prompt_id>` extractor, pure-Python `.latent` / video-frame / FLAC-sample verifiers, per-clip GCS checkpointing under `relay/` (`draft_relay/` in Turbo8), multi-session crash-resume with corrupt-checkpoint backward recovery (EC-06, EC-07), surgical mid-chain `REROLL_CLIP = k` (Engine & Turbo8 — add `REROLL_CLIP = 0 #@param` to Turbo8 Cell 5; EC-08), dual-stream `-f concat` chain assembly (`assemble_relay_chain_segment`), Batch `--cache-none` no-op `_clear_comfy_execution_cache`, and Batch per-relay-clip `hb.raise_if_aborted()` + `update_job_progress_fenced(...)` + NVMe staging cleanup.
  - **Engine Cell 5 -> Cell 6 Handoff Invariant (DO NOT BREAK):** Engine Cell 6 consumes `ACTIVE_EPISODE_DIR`, `ACTIVE_EPISODE`, `ACTIVE_EPISODE_GCS_PREFIX`, `ACTIVE_CHANNEL_TITLE`, `ACTIVE_ASPECT_RATIO`, `RESOLVED_MUSIC_PATH`, and expects every segment's assembled `clip_<tok>.mp4` or `chain_<start_tok>_to_<end_tok>.mp4` on disk in `ACTIVE_EPISODE_DIR` (note: Cell 6's `1..24` guard is Part 4 — untouched in Part 3).

### 5.2 Exact Audit of Coupled Test Suites (Must Update vs. Must Keep Passing Untouched)

| Test File | Exact Lines & Legacy Assertions Impacted by Part 3 | Required Action in Part 3 |
|---|---|---|
| **`tests/test_fs036_long_clips_keyframes_chaining.py`** | • L111: `_extract_notebook_defs` whitelist includes `"MAX_CHAIN_RUN_FRAMES"` (also missing new relay constants `LEGACY_CONTINUATION_OVERLAP_FRAMES`, `VALID_CHAIN_EXTENSION_FRAMES`, etc.)<br>• L1076–1086: `clip2`/`clip3` fixtures hardcode `overlap_frames=22, extension_frames=340, window_frames=362` and `22 + round(7.0*24)`<br>• L1105–1107: references `build_*_segment_graph`<br>• L1116, L1136–1151: asserts `check_host_ram_preflight` raises `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN` for `1382f` @ `53 GiB`<br>• L1153–1163: asserts `extract_clip_ref_guides` offset `+22`<br>• L1165–1215: asserts monolithic 3-clip segment graph (1 `SaveVideo`, 1 `VAEDecodeAudio`, 3 `SamplerCustomAdvanced`, 2 `MiniMaxH3GuidedContinuationWindow`, `190`)<br>• L1391: `episode_doc` stitch fixture uses legacy `overlap_frames=22, extension_frames=119` (passed into Batch `stitch_episode_with_music_bed` -> `_resolve_episode_segment_paths` -> `partition_episode_render_segments`!) | **Update cleanly in Part 3**: switch fixtures to `39f`/`51m` (`39 + 306 = 345`, `39 + 102 = 141`), verify `720f` L4 RAM block is removed (53 GiB L4 passes cleanly), update graph assertions to verify Choice A per-clip relay graphs (`LTXVAudioVAEDecode`, `SaveLatent`/`LoadLatent`, `LTXVSeparateAVLatent`/`LTXVConcatAVLatent`, `LatentCut`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, zero `VAEDecodeAudio`, zero `MiniMaxH3ContextWindows`, shared `chain_root_seed`), and preserve `test_bounded_history_poll_retry_and_dynamic_save_node_resolution` + `test_live_ffmpeg_segment_aware_stitcher_on_engine_and_batch`! |
| **`tests/test_fs038_part2_colab_graphs.py`** | • L106–113: `_extract_cell_defs` injects legacy `MAX_CHAIN_RUN_FRAMES=1440`, `CONTINUATION_OVERLAP_FRAMES=22`, `CHAIN_CONTINUATION_PRESETS` (22f)<br>• L164–166, L184, L204–211, L283–320: extracts & calls `build_*_segment_graph` with legacy `22f` fixtures<br>• L454–456: asserts `len(REQUIRED_EPISODE_NODES) == 21` (must update to `29` including all official Choice A relay nodes and excluding `VAEDecodeAudio` & `MiniMaxH3ContextWindows`)<br>• L483–495, L532–554, L607–660, L817–853: tests VRAM fail-fast, shared `chain_root_seed`, 0 `MiniMaxH3ContextWindows`, and shared `LoadImage` node IDs across chained passes using `build_*_segment_graph` | **Update cleanly in Part 3**: update `REQUIRED_EPISODE_NODES` count `21 -> 29`, update `22f` -> `39f`/`51m` presets, adapt chained-pass assertions to Choice A per-clip relay graph builder(s) while **100% preserving ALL FS-038 Part 2 invariants** (0 `MiniMaxH3ContextWindows` across 24/40/80 GiB, Cell 2 precision matrix & Pillow & banner, EC-09 fail-fast VRAM telemetry ordering before GCS/FIFO, shared `chain_root_seed` across root/interior/terminal passes, EC-11 1:1 keyframe center-crop & shared `LoadImage` binding, empty cell outputs, zero secrets, `films_colab.py` stamping parity, and Cell 6 / watermarker boundaries). |
| **`tests/test_fs038_part3_audio_mastering.py`** | • L609–618: `_build_stitch_ns("batch", ...)` extracts `["MAX_CLIP_NUM_FRAMES", "MAX_CHAIN_RUN_FRAMES", "CONTINUATION_OVERLAP_FRAMES", "CHAIN_CONTINUATION_PRESETS", "resolve_clip_continuation_nb", "partition_episode_render_segments"]` from Batch Cell 5 (**TRAP:** if `resolve_clip_continuation_nb` / `partition_episode_render_segments` reference new constants or helpers like `LEGACY_CONTINUATION_OVERLAP_FRAMES`, `VALID_CHAIN_EXTENSION_FRAMES`, `format_clip_index_token`, `StructuralJobError`, they MUST be included in `stitch_defs` or extracted alongside, and `"MAX_CHAIN_RUN_FRAMES"` removed!)<br>• L772 & L806: `test_t5_empirical_ffmpeg_611_threads_13_regression` passes legacy `{"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}` into Batch `stitch_episode_with_music_bed` | **Update cleanly in Part 3**: sync Batch Cell 5 extracted symbols in `_build_stitch_ns("batch", ...)` (remove `MAX_CHAIN_RUN_FRAMES`, add new relay constants/helpers needed by `partition_episode_render_segments`) and update L772 & L806 fixtures to canonical `39f`/`51m` (`overlap_frames=39, extension_frames=204, window_frames=243`), while **100% preserving ALL FS-038 Part 3 invariants** (zero `amix`, single `alimiter=limit=0.95:level=false`, 5-notebook identical `_apply_platodoom_watermark_standalone`, `<= 0.10s` parity gate, FFmpeg 6.1.1 `-threads 13` proof). |
| **`tests/test_fs035_social_full_parity.py`** | • L901: `self.assertIn("_clear_comfy_execution_cache", ep_c5_src)`<br>• L1058–1115: extracts `build_episode_clip_graph` with minimal globals (no `VRAM_GB`, no relay constants) and checks node IDs `"5"`, `"6"`, `"17"`, zero `LoraLoaderModelOnly` in base mode | **Must keep passing UNTOUCHED**: keep `_clear_comfy_execution_cache` symbol as `--cache-none` no-op in Batch Cell 5 and keep `build_episode_clip_graph` node IDs & minimal-globals signature intact. |
| **`tests/test_fs028_visual_styles_and_zero_lora.py`** | • L1078–1356: verifies empty cell outputs, AST, zero secrets, `build_realism_production_graph` & `build_episode_clip_graph` with minimal globals and node IDs `"6"`, `"7"`, `"8"`, `"9"`, `"17"`, `"18"` | **Must keep passing UNTOUCHED**: preserve single-clip node IDs and minimal-globals extractability. |
| **`tests/test_batch_storage_and_compiler.py`** & **`tests/test_fs039_part2_auth_quotas_and_attribution.py`** & **`tests/test_fs033_wipe_and_metadata.py`** | • Parse all cells of all 3 episode notebooks as valid JSON + AST, empty outputs, zero secrets, Cell 1 `@param` & web-packaging checks | **Must keep passing UNTOUCHED**: ensure clean JSON formatting, valid Python AST in every code cell, empty `outputs: []`, and zero leaked secrets. |

