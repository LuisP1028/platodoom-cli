# Codebase & Dataflow Map — FS-043 Part 4 of 4 (Colab MiniMax-H3 Audio-Guided Video Engine, Preflight Sample Gate, Realism LoRA Bypass, `dialogue_track_hash` Relay Invalidation & Pristine 48 kHz Re-Mux)

**Run ID:** `20261227T223311-059-3o0c`  
**Branch:** `agent/codebase-mapper-20261227T223311-059-3o0c`  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Scope Lock:** `functional_specification_043.md` §6.1–§6.3, §8.1 (Colab & assembly budgets), EC-09..EC-12, EC-14..EC-15, §9 #3 ONLY — building directly on merged Parts 1, 2 & 3 (`bb1fbd3`).

> **STRICT PART 4 EDIT BOUNDARY:**
> - **IN SCOPE (ONLY editable production files):**
>   1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (Cells 3 [optional boot-skip optimization], 4 [verified already compliant — read-only], 5, 6)
>   2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cells 4 [verified already compliant — read-only], 5)
>   3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cells 4 [verified already compliant — read-only], 5)
>   4. New dedicated FS-043 Part 4 verification suite under `tests/` (Stage 3/4).
> - **STRICTLY OUT OF SCOPE (ZERO EDITS ALLOWED):**
>   - ALL `platodoom/*.py` files (`channels.py`, `dialogue_assembler.py`, `episode_compiler.py`, `films.py`, `films_colab.py`, `voice_studio.py`, `watermark.py`, `batch_queue.py`, etc.)
>   - `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`
>   - `notebooks/MiniMax_H3_Character_Swap.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
>   - `notebooks/Qwen_Image_2_1_Studio.ipynb`
>   - `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Colab Notebook Entry Points (Part 4 Targets)
All three MiniMax-H3 episode rendering notebooks are self-contained, headless-GCS-native Jupyter notebooks (zero Drive OAuth popups, zero hardcoded secrets, empty code-cell outputs, `@param`-stamped at launch by `platodoom/films_colab.py:build_configured_episode_notebook_dict` and `build_configured_batch_notebook_dict`):

| Notebook | Domain Role (`LANGUAGE.md`) | Total Cells (LOCKED) | Target Cells for Part 4 | ComfyUI Server / Mode |
|---|---|---:|---|---|
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (30-Step Realism / Base 20-or-30-Step Zero-LoRA Production) | **7** (Cells 0–6) | Cell 5 (staging, graph builders, relay loop, `relay_meta.json`), Cell 6 (`stitch_episode_with_music_bed`); Cell 3 optional Realism-skip when all clips dialogue-locked; Cell 4 already compliant | `--cache-none`, 29 verified official nodes |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-Step Turbo v1.1 Draft Renderer) | **6** (Cells 0–5) | Cell 5 (staging, graph builders, relay loop, `relay_meta.json`, uniform 48 kHz draft concat); Cell 4 already compliant | `--cache-none`, 29 verified official nodes |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (Warm Multi-Job FIFO Drainer on `queue/episodes/`) | **6** (Cells 0–5) | Cell 5 (staging, 3-way graph builders, fenced relay loop, `relay_meta.json`, `stitch_episode_with_music_bed`); Cell 4 already compliant | `--cache-none`, 29 verified official nodes |

### 1.2 Cell 4 ComfyUI Server Launch & 29-Node Probe Audit (Already Compliant!)
Across all three notebooks (`Engine Cell[4]`, `Turbo8 Cell[4]`, `Batch Cell[4]`, 87 lines each, differing only in `COMFY_LOG` path and ready banner):
- Launches `ComfyUI/main.py` with `--listen 127.0.0.1 --port 8188 --disable-auto-launch --cache-none`.
- Probes `/object_info/<node_name>` for **exact 29 official nodes (`REQUIRED_EPISODE_NODES`)**, which **ALREADY INCLUDE**:
  - `MiniMaxH3ReferenceToVideo`, `MiniMaxH3SigmaShift`, `MiniMaxH3AddGuide`, `MiniMaxH3GuidedContinuationWindow`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3AppendContinuation`
  - `LTXVSeparateAVLatent`, `LTXVConcatAVLatent`, `LatentCut`, `SaveLatent`, `LoadLatent`, `LTXVAudioVAEDecode`, `ImageFromBatch`, `TrimAudioDuration`, `SaveAudioAdvanced`, `CreateVideo`, `SaveVideo`
  - `UNETLoader`, `CLIPLoader`, `VAELoader`, `LoraLoaderModelOnly`, `LoadImage`, `LoadAudio`, `BasicGuider`, `KSamplerSelect`, `BasicScheduler`, `RandomNoise`, `SamplerCustomAdvanced`, `VAEDecode`
- **INVARIANT:** `tests/test_fs042_part3_colab_relay_engine.py:T1` and `tests/test_fs038_part2_colab_graphs.py:test_02` assert `len(REQUIRED_EPISODE_NODES) == 29` and exact set equality. **Do NOT alter Cell 4.**

### 1.3 Upstream Producer Contract (Merged Parts 1–3 — Read-Only Anchors)
Upstream `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, and `platodoom/films.py` already assemble, validate, and publish per-clip `dialogue_track` payloads into `{GCS Single Source of Truth}` `channels/<channel_id>/episodes/<episode_id>/episode.json`:

- **Exact §4.1 Timeline Grid (`platodoom/channels.py` L163–194, `resolve_dialogue_timeline_spec` L2729–2786):**
  - `AUDIO_LATENT_HZ = 40` (`1 token = 25 ms`)
  - `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`
  - `DIALOGUE_MASTER_SAMPLE_RATE = 48000`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`
  - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}` (`guide_frame_idx = 0`)
    - `124f` -> `207` tok -> `165,600` @ 32 kHz / `248,400` @ 48 kHz
    - `243f` -> `405` tok -> `324,000` @ 32 kHz / `486,000` @ 48 kHz
    - `362f` -> `603` tok -> `482,400` @ 32 kHz / `723,600` @ 48 kHz
  - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}` (`guide_frame_idx = 39`, `window_frames = 39 + ext`)
    - `102f` (`m=2`, window `141f`) -> `170` tok -> `136,000` @ 32 kHz / `204,000` @ 48 kHz
    - `153f` (`m=3`, window `192f`) -> `255` tok -> `204,000` @ 32 kHz / `306,000` @ 48 kHz
    - `204f` (`m=4`, window `243f`) -> `340` tok -> `272,000` @ 32 kHz / `408,000` @ 48 kHz
    - `255f` (`m=5`, window `294f`) -> `425` tok -> `340,000` @ 32 kHz / `510,000` @ 48 kHz
    - `306f` (`m=6`, window `345f`) -> `510` tok -> `408,000` @ 32 kHz / `612,000` @ 48 kHz
- **Published Per-Clip `dialogue_track` Shape (`platodoom/channels.py:validate_dialogue_track` L3796–3810):**
  ```json
  {
    "schema_version": "1.0",
    "mode": "voice_studio_locked",
    "audio_policy": "studio_dialogue_only",
    "target_frame_count": 243,
    "target_audio_tokens": 405,
    "clip_duration_sec": 10.125,
    "lines": [ ... ],
    "assembled_master_48k_gcs_path": "channels/<cid>/episodes/<eid>/dialogue/clip_01_master_48k.wav",
    "assembled_guide_32k_gcs_path": "channels/<cid>/episodes/<eid>/dialogue/clip_01_guide_32k.wav",
    "assembled_guide_sample_count": 324000,
    "assembled_master_sample_count": 486000,
    "dialogue_track_hash": "<64-char lowercase sha256 hex>"
  }
  ```
- **Produced WAV Audio Spec (`platodoom/dialogue_assembler.py` L57–70, L382–688):**
  - Both WAVs are 16-bit PCM stereo RIFF WAVs (`pcm_s16le`, `2 ch`), loudness-normalized to **`-17.0 LUFS` ± 1.0 LU** with true-peak ceiling `<= -1.5 dBFS` (`DIALOGUE_LIMITER_CEILING_LINEAR = 0.812831`).
  - Uploaded with GCS custom metadata: `dialogue_track_hash`, `expected_sample_count`, `sample_rate`, `channels="2"`.
  - Upstream resampling strictly uses built-in `swr` (`aresample=48000` / `aresample=32000` — **NEVER `resampler=soxr`**) for guaranteed FFmpeg 6.1.1 (Colab) + FFmpeg 9.0.1 (local) portability.

---

## 2. End-to-End Current Runtime Dataflow & Storage

### 2.1 GCS & Local NVMe Layout
- **GCS Episode Root:** `gs://<bucket>/channels/<channel_id>/episodes/<episode_id>/`
  - `episode.json` — manifest with `clips[]`, optional `clips[i].dialogue_track`, `video_spec`, `render_profile`, `assets.music`, `watermark` / `post_processing.watermark`
  - `dialogue/clip_<tok>_master_48k.wav` & `dialogue/clip_<tok>_guide_32k.wav` — pre-assembled by Part 2/3 before launch
  - `clip_<tok>.mp4` (or `draft_clip_<tok>.mp4`) — standalone (`single`) segment checkpoints
  - `chain_<start_tok>_to_<end_tok>.mp4` (or `draft_chain_<start_tok>_to_<end_tok>.mp4`) — assembled chained segment checkpoints
  - `relay/relay_<tok>_{video.mp4,audio.flac,tail_video.latent,tail_audio.latent}` (or `draft_relay/...`) — FS-042 Choice A elementary per-clip checkpoints (note: `relay_checkpoint_paths` uses `relay/relay_<tok>_audio.flac` / `draft_relay/relay_<tok>_audio.flac`)
  - **MISSING (Part 4 addition):** `relay/relay_meta.json` (and `draft_relay/relay_meta.json`) recording per-clip `dialogue_track_hash`, `dialogue_locked`, and `audio_sample_rate` for deterministic checkpoint invalidation.
  - `master_<ep_id>.mp4` (or `draft_master_<ep_id>.mp4`), `web_<ep_id>.mp4`, `poster_<ep_id>.jpg`, `video_meta.json`, and `feeds/catalog.json` — produced by `stitch_episode_with_music_bed` + `package_and_publish_web_delivery`.
- **Local Colab NVMe:**
  - `LOCAL_GCS_CACHE_DIR` (`/content/gcs_cache`)
  - `LOCAL_WORK_ROOT` (`/content/work/<channel_id>/<episode_id>`) or Batch `job_work_dir`
  - `COMFY_DIR/input` (`/content/ComfyUI/input`) — per-clip staged images/audio/latents (cleaned in `finally:`)
  - `COMFY_DIR/output` (`/content/ComfyUI/output`) — raw ComfyUI outputs (cleaned in `finally:`).

### 2.2 Current Execution Dataflow (Per Notebook)
1. **Cell 1:** Initializes `HeadlessGCSColabClient`, verifies GPU VRAM (`>= 21 GiB`), sets `VRAM_GB` / `RAM_GB`, defines `resolve_manifest_asset_gcs_path`, `package_and_publish_web_delivery` (already encodes web MP4 audio at `48000 Hz` stereo AAC!), and (Engine) `resolve_episode_render_flags`, (Batch) OCC FIFO queue engine (`StructuralJobError`, `JobAbortedByFenceOrCancel`, `BatchLeaseHeartbeat`, watermark block).
2. **Cell 2:** Installs ComfyUI + `ComfyUI-Minimax-H3-Continuation` + Pillow, probes quant kernels, resolves `ACTIVE_PRECISION` & `ACTIVE_VIDEO_VAE_FILE` (`ContextWindows=OFF`).
3. **Cell 3:** Downloads weights to NVMe. Engine discovers `ACTIVE_EPISODE` first and conditionally skips Realism LoRA when `BOOT_RENDER_FLAGS["use_realism_lora"] == False`; Batch scans `QUEUED_PROFILES_AT_BOOT` for `NEED_REALISM_AT_BOOT` / `NEED_TURBO_AT_BOOT`; Turbo8 downloads base + Turbo8 LoRA.
4. **Cell 4:** Starts ComfyUI with `--cache-none`, verifies all 29 nodes.
5. **Cell 5 (Render Engine):**
   - `ACTIVE_VRAM_GB = require_probed_vram_gb()` executes BEFORE discovery / FIFO loop (asserted by `test_fs038_part2:test_03`).
   - Discovers `episode.json`, validates `video_spec`, partitions `clips` into `EPISODE_SEGMENTS` (`single` vs `chain`) via `partition_episode_render_segments`, runs `check_host_ram_preflight` (`>= 12.0 GiB`).
   - For each `single` segment:
     - Currently checks `REROLL_CLIP` / `is_valid_rendered_clip` (NO `dialogue_track_hash` check yet!).
     - Calls `_stage_{engine|turbo8|batch}_clip_assets` -> currently ignores `dialogue_track` completely and stages legacy `voice_references`!
     - Calls `build_*_relay_clip_graph(..., relay_role="unchained")` -> currently delegates to standalone builder with NO `MiniMaxH3AddGuide(audio=...)`, NO Realism bypass, NO `"simple"` scheduler switch!
     - Submits via `submit_comfyui_clip[_fenced]`, copies ComfyUI's 32 kHz BigVGAN MP4 directly to `clip_<tok>.mp4` (NO pristine 48 kHz master substitution, NO elementary FLAC checkpoint, NO `relay_meta.json` write!).
   - For each `chain` segment:
     - Calls `resolve_relay_chain_execution_plan` -> currently checks `chain_<SS>_to_<EE>.mp4` and elementary 32 kHz FLAC / video / `.latent` checkpoints (NO `relay_meta.json` `dialogue_track_hash` check yet!).
     - Loops `pos` from `plan["resume_pos"]` to `len(plan_clips) - 1`:
       - Stages clip assets + prior clip's `tail_video.latent` / `tail_audio.latent`.
       - Builds `chain_root` / `chain_interior` / `chain_terminal` graph via `build_*_relay_clip_graph` (currently NO `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, NO Realism bypass, NO `"simple"` scheduler switch!).
       - Submits via `submit_comfyui_relay_pass[_fenced]`.
       - Copies ComfyUI's 32 kHz `LTXVAudioVAEDecode` FLAC directly to `relay/relay_<tok>_audio.flac` (NO pristine 48 kHz substitution, NO 32 kHz -> 48 kHz upsampling for non-dialogue clips in mixed episodes, NO `relay_meta.json` update!).
     - Calls `assemble_relay_chain_segment` -> currently hardcodes `RELAY_AUDIO_SAMPLE_RATE = 32000`, `800` samples/token, `-ar 32000`.
   - **Turbo8 Cell 5 end (L2708–2769):** Concatenates `draft_clip_paths` via `ffmpeg -f concat -safe 0 -i turbo8_concat_list.txt -c copy` (WILL FAIL on mixed 48 kHz / 32 kHz draft clips!), optionally runs `_apply_platodoom_watermark_standalone`, publishes `draft_master_<ep_id>.mp4` via `package_and_publish_web_delivery`.
   - **Batch Cell 5 end (L2968–3012):** Runs `stitch_episode_with_music_bed`, then `package_and_publish_web_delivery`, then `mark_job_completed_fenced`.
6. **Engine Cell 6:** Runs `stitch_episode_with_music_bed`, then `package_and_publish_web_delivery`.

---

## 3. Existing Modules & Functions to Reuse / Extend (Exact Anchors)

### 3.1 `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells)
- **Cell 1 (`HeadlessGCSColabClient`, L161–460):**
  - `head_object(object_path)` (L286), `get_json(object_path, default=None)` (L307), `put_json(object_path, payload)` (L316), `download_to_path(object_path, dest_path)` (L369), `download_cached(object_path)` (L407), `download_many_parallel(object_paths, max_workers=8)` (L411), `upload_file(object_path, local_path, content_type=None, custom_metadata=None)` (L418).
  - **CRITICAL CACHE HAZARD IN `download_to_path` (L375–376):**
    ```python
    if dst.is_file() and expected_size > 0 and dst.stat().st_size == expected_size:
        return str(dst)
    ```
    Two edited dialogue WAVs for the same clip frame tier (`T_aud * 800 * 4 + 44` bytes for 32 kHz guide; `T_aud * 1200 * 4 + 44` bytes for 48 kHz master) have **BIT-IDENTICAL byte sizes**! Never fetch dialogue WAVs to an unhashed path via `download_cached` — always download to a **`dialogue_track_hash`-scoped path** (or unlink/use `_download_atomic` to `.part` temp file) so edited dialogue audio is NEVER masked by a same-size warm-session cache hit!
  - `resolve_episode_render_flags(ep_manifest, ...)` (L527–566) — keep untouched (tested by `test_fs028`).
- **Cell 3 (`BOOT_RENDER_FLAGS`, L113–133):**
  - Optional optimization: skip `REALISM_LORA_REPO` boot download if every clip in `ACTIVE_EPISODE["clips"]` has `dialogue_track.mode == "voice_studio_locked"` (preserve `discover_episode_on_gcs` before `files_to_fetch.append((REALISM_LORA_REPO` per `test_fs028`).
- **Cell 5 (2408 lines):**
  - `format_clip_index_token(clip_index: int) -> str` (L76–80) — reuse verbatim.
  - `relay_checkpoint_paths(clip_index: int, *, is_terminal: bool = False, draft: bool = False) -> dict[str, str | None]` (L83–97) — **DO NOT CHANGE RETURN KEYS** (`test_fs042_part3:T2` asserts exact equality with `platodoom.channels.relay_checkpoint_paths`!). Add a separate helper `relay_meta_checkpoint_path(draft: bool = False) -> str` returning `"draft_relay/relay_meta.json" if draft else "relay/relay_meta.json"`.
  - `expected_relay_clip_counts(*, relay_role: str, num_frames: int, extension_frames: int | None = None) -> dict[str, int]` (L100–132) — extend with optional `audio_sample_rate: int | None = None` (default `None` -> existing `32000`/`800` for 100% backward compatibility; when `48000` -> `1200` samples/token!).
  - `resolve_clip_continuation_nb(...)` (L135–285), `partition_episode_render_segments(...)` (L288–365), `extract_clip_ref_guides(...)` (L433–476), `stage_reference_image_for_comfy(...)` (L488–588) — reuse untouched.
  - `strip_realism_trigger_from_prompt(prompt: str) -> str` (L644–648), `ensure_realism_trigger_in_prompt(prompt: str, *, has_audio_refs: bool = False) -> str` (L651–664) — reuse.
  - `build_realism_production_graph(...)` (L695–842) — extend with optional `dialogue_guide_audio_name`, `dialogue_guide_frame_idx=0`, `clip_index=None`.
  - `build_realism_relay_clip_graph(...)` (L845–1189) — extend to wire `MiniMaxH3AddGuide(audio=...)`, enforce Realism LoRA bypass + `"simple"` scheduler + zero `ref_audios`.
  - `verify_relay_video_part(...)` (L1397–1462) — reuse untouched.
  - `verify_relay_audio_part(path, *, expected_samples, sample_rate=32000, channels=2, sample_tolerance=2)` (L1465–1527) — ALREADY parameterized by `sample_rate` and `sample_tolerance`! Reuse directly for both 32 kHz and 48 kHz FLAC verification!
  - `assemble_relay_chain_segment(parts, output_path, *, expected_width, expected_height, expected_total_frames, video_crf=14.0)` (L1530–1689) — extend with optional `audio_sample_rate: int | None = None` (auto-detect 48 kHz if passed or if any part declares `sample_rate == 48000` / `dialogue_locked == True`; default 32 kHz when omitted on legacy 32 kHz parts to preserve `test_fs042_part3:T6`).
  - `resolve_relay_chain_execution_plan(...)` (L1692–1980) — extend with `relay_meta.json` `dialogue_track_hash` validation & invalidation + uniform 48 kHz sample-rate awareness (`audio_sample_rate: int | None = None`).
  - `_stage_engine_clip_assets(...)` (L2043–2117) — extend with §6.1 dialogue WAV download (hash-scoped), pure-Python RIFF + `ffprobe` exact sample-count preflight gate (`DIALOGUE_GUIDE_SAMPLE_MISMATCH`), ComfyUI input staging, and EC-09 `voice_references` mutual exclusion.
  - Single-clip render loop (L2120–2216) & chain relay loop (L2218–2408) — wire `relay_meta.json` check/write, pristine 48 kHz master substitution (standalone + relay), and mixed-episode 32 kHz -> 48 kHz resampling for non-dialogue clips.
- **Cell 6 (1001 lines):**
  - `_apply_platodoom_watermark_standalone` (L301–425) — **DO NOT TOUCH** (`test_fs038_part3:T1` & `test_fs042_part4:T1` require 100% byte-for-byte identity across all 5 notebooks!).
  - `_probe_media_info` (L428–468), `_resolve_episode_segment_paths` (L471–525) — reuse.
  - `stitch_episode_with_music_bed(episode_dir, episode, *, music_path=None, studio_root=None)` (L528–961) — extend for dialogue-locked episodes (`has_dialogue_locked_clips`) with speech-aware `10–14 dB` ducking (`150–300 ms` attack/release) and `-16.0 LUFS` ± 1.0 LU / `TP <= -1.5 dBFS` (`alimiter=limit=0.812831:level=false`) loudness mastering, while preserving the exact untouched FS-038/FS-042 filtergraph path when `not has_dialogue_locked_clips`.

### 3.2 `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells)
- **Cell 1:** Identical `HeadlessGCSColabClient` (same `download_to_path` size-only cache hazard at L367!) & `package_and_publish_web_delivery` (48 kHz stereo AAC). No edits needed.
- **Cell 4:** Exact 29 nodes + `--cache-none`. No edits needed.
- **Cell 5 (2769 lines):**
  - Same relay helpers as Engine: `format_clip_index_token` (L76), `relay_checkpoint_paths` (L83 — keep return keys exact!), `expected_relay_clip_counts` (L100), `verify_relay_audio_part` (L1380), `assemble_relay_chain_segment` (L1445–1604), `resolve_relay_chain_execution_plan` (L1607–1882).
  - `build_turbo8_clip_graph(...)` (L653–781) & `build_turbo8_relay_clip_graph(...)` (L784–1105) — extend with `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, EC-09 zero `ref_audios`, preserving Turbo 8-step LoRA (`"5"`) + `MiniMaxH3SigmaShift` + `"simple"` scheduler + zero Realism LoRA.
  - `_stage_turbo8_clip_assets(...)` (L1937–2010) — mirror Engine §6.1 dialogue preflight staging & sample gate.
  - Single-clip loop (L2013–2100) & chain relay loop (L2101–2300) — mirror `relay_meta.json` hash invalidation, pristine 48 kHz substitution, and mixed-episode uniform 48 kHz normalization.
  - `_apply_platodoom_watermark_standalone` (L2581–2705) — **DO NOT TOUCH** (5-notebook byte-identity invariant!).
  - Draft master concat tail (L2708–2733) — handle uniform 48 kHz stereo across mixed dialogue + non-dialogue draft clips (avoid `-c copy` audio stream-rate mismatch crash when cached 32 kHz draft clips meet 48 kHz dialogue-locked draft clips!).

### 3.3 `notebooks/MiniMax_H3_Episode_Batch.ipynb` (6 cells)
- **Cell 1:** `StructuralJobError(code, message)` (L66–71), `JobAbortedByFenceOrCancel` (L74–79), `HeadlessGCSColabClient` (L226–542, same `download_to_path` size-only check at L439!), `_apply_platodoom_watermark_standalone` (L1330–1454 — **DO NOT TOUCH**!), `package_and_publish_web_delivery` (L1457–1821). No edits needed.
- **Cell 4:** Exact 29 nodes + `--cache-none`. No edits needed.
- **Cell 5 (3192 lines):**
  - Same relay helpers: `format_clip_index_token` (L64), `relay_checkpoint_paths` (L74 — keep return keys exact!), `expected_relay_clip_counts` (L91), `verify_relay_audio_part` (L1512), `assemble_relay_chain_segment` (L1577–1736), `resolve_relay_chain_execution_plan` (L1739–2014).
  - `build_episode_clip_graph(...)` (L698–852) & `build_episode_relay_clip_graph(...)` (L855–1223) — 3-way (`use_turbo` / `use_realism_lora` / base zero-LoRA): extend with `MiniMaxH3AddGuide(audio=..., frame_idx=0/39)`, EC-09 zero `ref_audios`, EC-15 unconditional Realism LoRA bypass + `"simple"` scheduler for non-Turbo dialogue-locked clips (preserving Turbo8 compatibility when `use_turbo=True`!).
  - `stitch_episode_with_music_bed(...)` (L2062–2496) — keep 100% logic parity with Engine Cell 6 `stitch_episode_with_music_bed` (speech-aware ducking + `-16.0 LUFS` ± 1.0 LU / `TP <= -1.5 dBFS` on dialogue-locked episodes; untouched FS-038/FS-042 path on non-dialogue episodes).
  - `_stage_batch_clip_assets(...)` (L2618–2700) — mirror Engine §6.1 dialogue preflight staging & sample gate, raising `StructuralJobError("DIALOGUE_GUIDE_SAMPLE_MISMATCH", ...)` on missing/corrupt/mismatched dialogue WAVs so Batch fails fast without futile retries!
  - Single-clip loop (L2709–2790) & chain relay loop (L2792–2966) — wire `relay_meta.json` hash invalidation, pristine 48 kHz substitution, mixed-episode 32 kHz -> 48 kHz resampling, and `staged_comfy_files` cleanup.

---

## 4. Exact ComfyUI `MiniMaxH3AddGuide` Wiring Contract (Primary-Source Verified)

Verified directly from `Comfy-Org/ComfyUI` `comfy_extras/nodes_minimax_h3.py` (`class MiniMaxH3AddGuide(io.ComfyNode)`):
```python
inputs = [
    io.Conditioning.Input("positive"),
    io.Vae.Input("vae", optional=True),        # Video VAE (only needed when image connected)
    io.Vae.Input("audio_vae", optional=True),  # Audio VAE (needed when audio connected -> ["4", 0])
    io.Latent.Input("latent"),                 # Target AV latent (["6", 1] standalone; [win_id, 0] chained)
    io.Image.Input("image", optional=True),    # Visual guide image
    io.Audio.Input("audio", optional=True),    # Audio guide from LoadAudio
    io.Int.Input("frame_idx", default=0, min=-9999, max=9999),
]
```
- **Standalone (`unchained` / `chain_root`):**
  - `LoadAudio` node loads staged `32 kHz` stereo `guide_32k.wav` (exact `T_aud * 800` samples, `% 800 == 0` -> zero ComfyUI `#15972` center-crop).
  - `MiniMaxH3AddGuide` wired with `{"positive": active_pos, "latent": active_latent, "frame_idx": 0, "audio_vae": ["4", 0], "audio": [dlg_aud_load_id, 0]}`.
  - Chained onto `positive` alongside any visual `MiniMaxH3AddGuide(image=..., frame_idx=0/-1/mid)` nodes.
- **FS-042 Chained Continuation (`chain_interior` / `chain_terminal`, EC-10):**
  - `MiniMaxH3AddGuide` wired with `{"positive": active_pos, "latent": [win_id, 0], "frame_idx": 39, "audio_vae": ["4", 0], "audio": [dlg_aud_load_id, 0]}` **BEFORE** `MiniMaxH3LatentTailGuide`.
  - Why this order is critical:
    1. `MiniMaxH3LatentTailGuide._reject_conflicting_head_guides` checks `0 <= position < 39`; `frame_idx = 39` sits strictly outside `[0, 39)` and lands on exact audio token `65` (`(5/3) * 39 = 65.0`).
    2. Visual `end_frame` (`frame_idx=-1`) and `middle_frame` (`frame_idx=39+rel`) coexist on `[win_id, 0]` with zero index collision.
    3. `BasicGuider["conditioning"]` remains `[tail_guide_id, 0]` (preserving `test_fs036` & `test_fs042_part3` topology invariants!).
  - Non-terminal chained clips (`chain_root`, `chain_interior`) KEEP `LTXVSeparateAVLatent` -> `LatentCut(dim="x", index=-65, amount=65)` -> `SaveLatent(..._tail_audio)` **100% unchanged** (§6.2 #4) so Clip `N+1`'s `MiniMaxH3LatentTailGuide` receives seamless latent-space continuity.

---

## 5. Required Code Edits, Additions & Regression Constraints (Zero-Regression Checklist)

### 5.1 New Helper Functions to Add Consistently Across Engine Cell 5, Turbo8 Cell 5, and Batch Cell 5
1. **§4.1 Constants (mirroring `platodoom/channels.py`):**
   - `DIALOGUE_GUIDE_SAMPLE_RATE = 32000`, `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800`
   - `DIALOGUE_MASTER_SAMPLE_RATE = 48000`, `DIALOGUE_MASTER_SAMPLES_PER_TOKEN = 1200`
   - `STANDALONE_AUDIO_TOKENS_BY_FRAMES = {124: 207, 243: 405, 362: 603}`
   - `CHAINED_AUDIO_TOKENS_BY_FRAMES = {102: 170, 153: 255, 204: 340, 255: 425, 306: 510}`
2. **`is_dialogue_track_locked(dialogue_track: dict | None) -> bool` & `resolve_clip_dialogue_spec(clip: dict, *, num_frames: int, chain_from_previous: bool, continuation: dict | None = None) -> dict | None`:**
   - Returns `None` when clip has no locked `dialogue_track`.
   - When `mode == "voice_studio_locked"`, resolves exact `(target_frame_count, target_audio_tokens, expected_guide_samples, expected_master_samples, guide_frame_idx, guide_gcs_path, master_gcs_path, dialogue_track_hash)` and fails fast with `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (`StructuralJobError` in Batch, `RuntimeError` in Engine/Turbo8) if fields are missing or misaligned with `(num_frames, chain_from_previous, continuation)`.
3. **`probe_wav_exact_samples(path: str | Path) -> dict` & `verify_dialogue_wav_pair(guide_path, master_path, *, expected_audio_tokens: int) -> dict`:**
   - Pure-Python streaming RIFF WAV parser (mirroring `platodoom/dialogue_assembler.py:probe_audio_file_exact`) with `ffprobe` fallback.
   - Verifies Guide: `sample_rate == 32000`, `channels == 2`, `sample_count == T_aud * 800`, `sample_count % 800 == 0`.
   - Verifies Master: `sample_rate == 48000`, `channels == 2`, `sample_count == T_aud * 1200`.
   - Raises `DIALOGUE_GUIDE_SAMPLE_MISMATCH` (`StructuralJobError` in Batch) on ANY discrepancy (EC-14).
4. **`relay_meta_checkpoint_path(draft: bool = False) -> str`, `load_relay_meta(...)`, `save_relay_meta(...)`, `clip_dialogue_hash(clip: dict) -> str | None`:**
   - Stored at `{ep_gcs_prefix}/relay/relay_meta.json` (or `draft_relay/relay_meta.json`).
   - **CRITICAL TEST COMPATIBILITY:** Must read/write using ONLY `gcs_client.head_object` + `download_to_path` (atomic via `.dl.part` temp file) + `upload_file(..., content_type="application/json")` — **NEVER require `gcs_client.get_json` / `put_json` inside `resolve_relay_chain_execution_plan`**, because `tests/test_fs042_part3_colab_relay_engine.py`'s `_InMemoryGCSClient` ONLY implements `head_object`, `download_to_path`, and `upload_file`!
   - Legacy rule: when `relay_meta.json` is absent AND a clip is NOT dialogue-locked (`desired_hash is None`), treat as matching (preserves FS-042 T5). When a clip IS dialogue-locked (`desired_hash` set) OR stored hash differs from desired hash, deterministically invalidate that clip and all subsequent clips in the same continuous chain (EC-12).
5. **Pristine 48 kHz Audio Helpers:**
   - `encode_master_wav_to_relay_flac(master_wav_path, out_flac_path, *, expected_samples: int)` -> lossless `ffmpeg -i master_48k.wav -c:a flac -ar 48000 -ac 2` + `verify_relay_audio_part(..., sample_rate=48000, channels=2, sample_tolerance=0)`.
   - `resample_relay_flac_to_48k(src_32k_flac, out_48k_flac, *, expected_samples_48k: int)` -> built-in `swr` (`aresample=48000,aformat=sample_fmts=s16:sample_rates=48000:channel_layouts=stereo,apad=whole_len={n48},atrim=end_sample={n48},asetpts=PTS-STARTPTS`) + `-c:a flac -ar 48000 -ac 2` + `verify_relay_audio_part(..., sample_rate=48000, channels=2)` (**NEVER `resampler=soxr`**).
   - `remux_standalone_clip_with_master_audio(video_mp4_path, master_wav_path, out_mp4_path, *, expected_audio_samples: int)` -> `-map 0:v:0 -c:v copy -map 1:a:0 -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart` + A/V duration parity check (`<= 0.10s`) + `48000 Hz / 2 ch` verification — 100% replacing ComfyUI's 32 kHz BigVGAN audio (zero blending, P-02!).

### 5.2 Graph Builders, Relay Planner & Stitcher Modifications
1. **All 6 Graph Builders (`Engine`, `Turbo8`, `Batch` — standalone + relay):**
   - Accept optional `dialogue_guide_audio_name` (and `dialogue_guide_frame_idx` / `clip_index`).
   - Enforce **EC-09**: zero `ref_audios.ref_audio_*` wired on `MiniMaxH3ReferenceToVideo` whenever `dialogue_guide_audio_name` is active.
   - Enforce **EC-15** (Engine & Batch): unconditionally bypass Realism LoRA (`LoraLoaderModelOnly` node `"17"` omitted, zero Realism download, `r34l1sm` stripped from prompt), wire `MiniMaxH3SigmaShift(shift_video=12.0, shift_audio=3.0)` (or Turbo8 when `use_turbo=True`), set `BasicScheduler` `"scheduler": "simple"` for dialogue-locked clips, and log `[dialogue-lock] DIALOGUE_LOCK_REALISM_LORA_BYPASSED: Realism LoRA bypassed on Clip <N> to prevent hallucinated speech`.
   - Wire `LoadAudio` + `MiniMaxH3AddGuide(positive=active_pos, latent=active_latent, frame_idx=0|39, audio_vae=["4", 0], audio=[load_id, 0])` before `MiniMaxH3LatentTailGuide`.
2. **`resolve_relay_chain_execution_plan` & `assemble_relay_chain_segment` (`Engine`, `Turbo8`, `Batch`):**
   - `resolve_relay_chain_execution_plan`: inspect `relay_meta.json` BEFORE returning `skip_assembled` (Step 2) and during `REROLL_CLIP` (Step 4) / crash-resume (Step 5) to detect `dialogue_track_hash` changes; accept optional `audio_sample_rate: int | None = None` (auto-upgrade to `48000` whenever any clip in the segment is dialogue-locked or caller specifies `48000`, keeping `32000` default for pure legacy FS-042 chains).
   - `assemble_relay_chain_segment`: accept optional `audio_sample_rate: int | None = None` (auto-detect `48000` if any part declares `sample_rate == 48000` / `dialogue_locked == True`; default `32000` on legacy FS-042 parts); verify exact `T_aud * 1200` FLAC samples at `48000 Hz` (resampling any mixed 32 kHz non-dialogue part to temp 48 kHz FLAC if passed directly) and mux `chain_<SS>_to_<EE>.mp4` at `-ar 48000 -ac 2`!
3. **`stitch_episode_with_music_bed` (`Engine Cell[6]` & `Batch Cell[5]`):**
   - Detect `has_dialogue_locked_clips = any(is_dialogue_track_locked(c.get("dialogue_track")) for c in (episode.get("clips") or []))`.
   - **When `not has_dialogue_locked_clips`:** execute the **EXACT EXISTING** FS-038 / FS-042 path (`sidechaincompress=threshold=0.05:ratio={ducking_ratio:.2f}:attack=20:release=250`, strictly one `alimiter=limit=0.95:level=false`, zero loudness gain shift without music) -> **100% zero regression on `test_fs038_part3` and `test_fs042_part4`!**
   - **When `has_dialogue_locked_clips`:**
     - Uniform `48,000 Hz` stereo timeline (all segment MP4s already 48 kHz or resampled via built-in `swr` `aresample=48000`).
     - When `has_music and ducking_enabled`: apply speech-aware ducking targeting **`10–14 dB` attenuation during active `-17 LUFS` speech with `150–300 ms` attack/release** (e.g., `sidechaincompress=threshold=0.02:ratio=4.5:attack=160:release=280:knee=2.82843`, followed by mandatory `aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur=...,atrim=0:...,asetpts=PTS-STARTPTS[mduck]`), mixed via `amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3`.
     - Finalize master loudness to **`-16.0 LUFS` ± 1.0 LU, true peak `<= -1.5 dBFS`**: run a file-backed (`filter_script_flag`, NEVER inline `"-filter_complex"`!) `ebur128=peak=true` measurement pass on the pre-limited `[apre_loud]` stream (or full mixed audio), compute bounded linear scalar gain `delta_db = clamp(-16.0 - measured_lufs, -18.0, +12.0)` (0 dB on digital silence `<= -60 LUFS`), and apply `volume={delta_db:.3f}dB,alimiter=limit=0.812831:level=false` in the final pass!
     - Preserves `> 32` segment hierarchical batching (`24`-segment lossless 48 kHz FLAC intermediates), CRT watermark overlay, A/V parity gate (`<= 0.10s`), and `{Web Delivery Packaging}`.
4. **Turbo8 Draft Master Concat (`Turbo8 Cell[5]` L2708–2733):**
   - For mixed episodes (`episode_has_dialogue_lock == True`), resample non-dialogue standalone draft clips cleanly to `48,000 Hz` stereo AAC (video `-c:v copy`) so every `draft_clip_*.mp4` and `draft_chain_*.mp4` is uniform `48,000 Hz` stereo; also probe audio stream compatibility before `-f concat -c copy` and fall back to `-c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2` if mixed cached sample rates occur.

### 5.3 Hard Regression Invariants Verified Across Existing Test Suites (MUST NEVER BREAK)
Every downstream edit MUST keep all existing suites green:
1. `tests/test_fs042_part3_colab_relay_engine.py`:
   - Exact cell counts (`engine=7`, `turbo8=6`, `batch=6`), empty code-cell outputs, valid AST, zero secrets.
   - Cell 4 exact 29 nodes + `--cache-none`; zero forbidden tokens (`/free`, `free_memory`, `unload_models`, `VAEDecodeAudio`, `MiniMaxH3ContextWindows`, `MAX_CHAIN_RUN_FRAMES`, `INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN`, `or 80.0`, `1..24`, `amix` — **even in comments!**).
   - `relay_checkpoint_paths(...)` exact dict equality with `platodoom.channels.relay_checkpoint_paths`.
   - `resolve_relay_chain_execution_plan` works with `_InMemoryGCSClient` (which lacks `get_json`/`put_json`).
   - `assemble_relay_chain_segment` legacy 32 kHz calls in T6 still emit `32000 Hz / 2 ch` when no 48 kHz/dialogue flag is set.
   - `platodoom/films_colab.py` `@param` stamping (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `REROLL_CLIP`, `USE_REALISM_LORA`, `PRODUCTION_STEPS`) stays intact.
2. `tests/test_fs042_part4_scalable_episode_assembly.py`:
   - Zero raw inline `"-filter_complex"` string literal ANYWHERE inside `stitch_episode_with_music_bed` AST!
   - Local `import tempfile` and `import shutil` inside `stitch_episode_with_music_bed` (AST-extracted without module globals).
   - Zero `amix`; every `alimiter=` includes `:level=false`; 100% byte-identical `_apply_platodoom_watermark_standalone` across all 5 notebooks.
   - Direct (`<= 32`), hierarchical (`> 32`, batch size `24`, lossless FLAC intermediates), 49-seg singleton, 105-clip shuffled integer order, and FFmpeg 6.1.1 `-threads 13` parity all pass with zero temp leaks.
3. `tests/test_fs038_part3_audio_mastering.py`:
   - Literal `"sidechaincompress=threshold=0.05"` and exact 3-line post-`sidechaincompress` `aresample=48000` / `apad` source regex MUST remain intact in `stitch_episode_with_music_bed` (non-dialogue branch)!
   - Non-dialogue episodes with `has_music=False` MUST have `<= 0.10 dB` RMS shift and strictly ONE `alimiter=limit=0.95:level=false`!
4. `tests/test_fs038_part2_colab_graphs.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs035_social_full_parity.py`:
   - Non-dialogue `build_realism_production_graph` / `build_episode_clip_graph` keep `"scheduler": "beta"` (asserted by `test_fs028` L1196 & L1323!).
   - `ACTIVE_VRAM_GB = require_probed_vram_gb()` remains before discovery / FIFO claim loop.
   - Shared `chain_root_seed`, shared `LoadImage` node IDs, and `[tail_guide_id, 0]` feeding `BasicGuider` remain intact.

---

## 6. Upstream Callers & Downstream Consumers Touching Part 4
- **Upstream Callers (Read-Only):**
  - `platodoom/films_colab.py` (`build_configured_episode_notebook_dict`, `build_configured_batch_notebook_dict`) — stamps `@param` values into all 3 notebooks at launch; requires all `#@param` headers (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`) to remain syntactically valid.
  - `platodoom/channels.py` (`validate_dialogue_track`, `resolve_dialogue_timeline_spec`, `compute_dialogue_track_hash`, `relay_checkpoint_paths`) — defines canonical `episode.json` `dialogue_track` schema and relay path naming.
  - `platodoom/dialogue_assembler.py` (`assemble_clip_dialogue_track`, `ensure_episode_dialogue_tracks_assembled`, `probe_audio_file_exact`, `mix_dialogue_wavs_local`) — produces `clip_<tok>_master_48k.wav` (`48 kHz`, `-17 LUFS`, `T_aud * 1200`) and `clip_<tok>_guide_32k.wav` (`32 kHz`, `T_aud * 800`) on GCS prior to notebook launch.
  - `platodoom/episode_compiler.py` — ensures zero `<Audio N>` tokens and verbatim `<d>[Language] ...</d>` lines in prompts for dialogue-locked clips.
  - `platodoom/batch_queue.py` — enqueues `queue/episodes/<job_id>.json` jobs consumed by `MiniMax_H3_Episode_Batch.ipynb`.
- **Downstream Consumers:**
  - ComfyUI server on Colab (`MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3LatentTailGuide`, `MiniMaxH3SigmaShift`, `LoadAudio`, `BasicScheduler`, `LTXVAudioVAEDecode`, `SaveAudioAdvanced`).
  - `{GCS Single Source of Truth}` (`relay/relay_meta.json`, `relay/relay_<tok>_audio.flac`, `clip_<tok>.mp4`, `chain_<SS>_to_<EE>.mp4`, `master_<ep_id>.mp4`, `web_<ep_id>.mp4`, `poster_<ep_id>.jpg`, `video_meta.json`, `feeds/catalog.json`).
  - Local `platodoom films` Studio UI & `{Public TikTok-Style Website}` (reads published `master_*.mp4`, `web_*.mp4`, `feeds/catalog.json`).
