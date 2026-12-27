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
