# Codebase & Dataflow Map — FS-042 Part 1 of 4 (Domain Engine, Exact `39f`/`51m` Relay Grid, Unlimited Clip/Chain Validators, Compilers & Queue Contracts)

**Run ID:** `20261227T014454-954-5kif`  
**Branch:** `agent/codebase-mapper-20261227T014454-954-5kif`  
**Specification:** `functional_specification_042.md` (§1, §2.1–§2.2, §3.1 [domain/validators/compilers/queue], §4.1, §5 [local budgets], EC-01..EC-05, EC-09..EC-10, EC-12, §7 #1 [local domain assertions] ONLY)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Scope Boundary & Strictly Deferred Surfaces

### In-Scope for FS-042 Part 1 of 4
- **`platodoom/channels.py`** — Domain constants, exact `39f`/`51m` relay continuation math, unlimited clip & chain manifest validation, chained `[Shot N]` cut-window validation (`[2.125s, window_duration_sec - 0.50s]`), `Middle Frame` defaults/bounds, segment partitioning, and checkpoint filename matching/sorting for `1..99` and `>= 100`.
- **`platodoom/episode_compiler.py`** — Prompt-authoring instructions (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`), JSON schemas (`_CLIP_ITEM_SCHEMA`, `EPISODE_COMPILE_JSON_SCHEMA`), continuity/pacing helpers, unlimited clip/chain compilation (`compile_single_custom_clip`, `compile_verbatim_episode`, `compile_episode_prompts`, `reroll_single_clip`, `reindex_custom_clips`, `_validate_and_hydrate_compiled_clips`).
- **`platodoom/batch_queue.py` & `platodoom/films_colab.py`** — Audited and verified **zero `<= 24` caps** and multi-hour `BatchLeaseHeartbeat` / `REROLL_CLIP` compatibility (no application edits required; cover in unit/contract tests).
- **`platodoom/web_api.py` & `platodoom/gemini_compiler.py`** — Read-only audited and verified **strictly locked** to `{Public TikTok-Style Website}` single-clip `<= 15s` (`clip_count == 1`, `chain_from_previous == False`, `num_frames in {124, 243, 362}`).
- **Domain Test Updates & New FS-042 Part 1 Tests:**
  - `tests/test_fs036_long_clips_keyframes_chaining.py` (update Python domain assertions in `TestFS036FrameGridAndChainingMath`, `TestFS036Ref2VAGrammarAndAllFourCompilers`, and `TestFS036LiveHttpApiAndStateTransitions` ONLY; keep `TestFS036ColabNotebooksAndLiveFFmpegStitcher` untouched until Part 3).
  - `tests/test_fs038_part1_compiler_and_studio.py` (update Python domain assertions in `test_05_ec05_ec06_ec07_chaining_camera_timeline_and_shared_seed` ONLY; keep `test_07_studio_js_syntax_and_runtime_mirror_parity` untouched until Part 2 updates `platodoom/films.py`).
  - Add dedicated FS-042 Part 1 domain verification test coverage (`tests/test_fs042_part1_relay_grid_and_unlimited_caps.py` or equivalent).

### Strictly Deferred (DO NOT EDIT in Part 1)
- **Part 2:** `platodoom/films.py` (Local Studio embedded HTML/JS UI, `KC_CHAIN_CONTINUATION`, `KC_MAX_CHAIN_RUN_FRAMES`, `/24 Clips` pill, `"Max 24 Clips Reached"` guard, chained preset labels).
- **Parts 3 & 4:** ALL `notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`), Colab Choice A Latent-Space Relay Engine, `--cache-none`, `LTXVSeparateAVLatent`/`LTXVAudioVAEDecode`, per-clip `relay/` GCS checkpointing, and scalable `-filter_complex_script` FFmpeg assembly.
- **Explicit Non-Goals / Untouched Modules:** `platodoom/watermark.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `platodoom/character_swap.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`.

---

## 2. Current Project Shape & Entry Points

| File | Lines | Role in Episode / Chaining Domain | Part 1 Status |
|---|---:|---|---|
| `platodoom/channels.py` | 11,391 | Authoritative Ref2VA domain constants, temporal/continuation math, keyframe & shot-timecode validators, segment partitioner, `validate_episode_manifest`, `ChannelDriveStore` & `ChannelGCSStore` (`{GCS Single Source of Truth}` manifest/asset/episode I/O) | **MODIFY** |
| `platodoom/episode_compiler.py` | 5,141 | `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, structured JSON schemas, continuity/pacing prompt builders, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reindex_custom_clips`, `_validate_and_hydrate_compiled_clips` | **MODIFY** |
| `platodoom/batch_queue.py` | 2,597 | GCS FIFO batch queue (`queue/episodes/<job_id>.json`), OCC lease claiming, `BatchLeaseHeartbeat`, `record_job_progress`, `complete_batch_job`, `fail_or_requeue_batch_job` | **VERIFIED CLEAN (no edits needed)** |
| `platodoom/films_colab.py` | 6,515 | In-memory notebook `@param` stamping (`REROLL_CLIP`, `GCS_BUCKET`, etc.), `_align_manifest_for_target_profile`, `stage_episode_colab_notebook` | **VERIFIED CLEAN (no edits needed)** |
| `platodoom/web_api.py` | 4,098 | `{Public TikTok-Style Website}` HTTP API (`POST /api/submissions/scene`, `/api/web/submit/scene`); enforces `PUBLIC_CHAINING_NOT_SUPPORTED` and `<= 362f` | **READ-ONLY VERIFIED** |
| `platodoom/gemini_compiler.py` | 1,475 | Website Gemini single-clip scene compiler (`compile_website_scene_submission`); enforces `clip_count == 1`, `chain_from_previous == False`, `<= 362f` | **READ-ONLY VERIFIED** |
| `platodoom/films.py` | 28,067 | Local Studio HTTP server (`FilmsLocalServer`) & embedded JS SPA; routes `/api/channels/<cid>/clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish` to `episode_compiler.py` & `channels.py` | **DEFERRED TO PART 2 (read-only caller audit)** |
| `platodoom/config.py` | ~1,000 | `DEFAULT_USER_CONFIG_SCHEMA` (`default_clip_count: 6`; `batch`: `lease_ttl_sec=900`, `heartbeat_interval_sec=60`, `session_soft_limit_sec=36000`) | **VERIFIED CLEAN** |
| `tests/test_fs036_long_clips_keyframes_chaining.py` | 1,389 | FS-036 domain, HTTP API, Web API & Colab notebook test suite | **UPDATE DOMAIN TESTS ONLY** |
| `tests/test_fs038_part1_compiler_and_studio.py` | 1,256 | FS-038 compiler & Studio JS parity test suite | **UPDATE DOMAIN TEST (`test_05`) ONLY** |

---

## 3. End-to-End Runtime Dataflow & Storage

### 3.1 Local `{Custom Clip Builder}` Single-Clip & Episode Lifecycle
1. **Add Clip (`POST /api/channels/<cid>/clips/compile` in `platodoom/films.py:25093–25150`):**
   - Calls `episode_compiler.compile_single_custom_clip(...)` with `clip_index`, `num_frames`, `chain_from_previous`, `previous_clip`, `chain_run_prior_frames` (currently passed by `films.py:25134` — **must preserve kwarg in signature** until Part 2 removes it!), `visual_references`, `voice_references`, `situation`/`raw_prompt`, `verbatim`.
   - Runs fail-fast gates BEFORE any LLM call: `validate_clip_num_frames` (`<= 362f`), Clip #1 chaining ban (`INVALID_CHAIN_ON_FIRST_CLIP`), `resolve_clip_continuation` (`39f` overlap / `51m` extension), `validate_clip_reference_caps` (`<= 9` visual, `<= 3` voice, `<= 12` mixed), `_normalize_single_clip_visual_references` -> `validate_clip_frame_roles` (`CHAIN_START_FRAME_CONFLICT`, `Middle Frame` bounds `[0.5s, ext_dur - 0.5s]`).
   - Builds overlap-aligned continuity block (`_format_previous_clip_continuity_block`) and dialogue pacing (`_dialogue_word_pacing_hint`) -> executes Verbatim (`<= 200ms`) or LLM (`agy-local` / `qwen3.8-27b` / `gemini`) -> `_build_clip_ref2va_prompt` -> `format_ref2va_prompt` + `validate_ref2va_prompt` -> `validate_detailed_description_shot_timecodes` (`[2.125s, window_duration_sec - 0.50s]`).
2. **Reorder / Delete (`episode_compiler.reindex_custom_clips`):**
   - Renumbers `clip_index = 1..N`, resets Clip #1 to `chain_from_previous = False, continuation = None`, refreshes `continuation` + `duration_sec`, and propagates `cur_chain_root_seed` across contiguous chained followers with **no frame cap**.
3. **Single-Clip Re-Roll (`POST /api/channels/<cid>/reroll-clip` -> `episode_compiler.reroll_single_clip`):**
   - Validates incoming draft via `validate_episode_manifest(..., strict_profile=True)`, re-rolls `clips[target_idx - 1]` preserving preceding continuity, camera inheritance, and root-seed propagation across chained followers, then re-validates via `validate_episode_manifest`.
4. **Episode Publish & Batch Queue (`ChannelGCSStore.publish_episode_manifest` / `batch_queue.enqueue_studio_episode_job`):**
   - Runs `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)`:
     - Validates `clip_count >= 1` (unlimited) and contiguous `clip_index == 1..clip_count`.
     - Resolves each clip's `continuation`, `duration_sec`, `frame_role`/`keyframe_time_sec`, Ref2VA schema & `[Shot N]` cut timecodes.
     - Runs `partition_episode_render_segments(normalized_clips)` (producing ordered `single` `clip_<idx>.mp4` and `chain` `chain_<start>_to_<end>.mp4` segments with no `1,440f` cap).
     - Synchronizes shared root seed across every contiguous chained run.
   - Verifies all referenced GCS assets (`validate_episode_assets_on_gcs`) and writes `channels/<cid>/episodes/<ep_id>/episode.json` with covering custom metadata (`_build_episode_custom_metadata`).
   - Enqueues `queue/episodes/<batch_job_id>.json` (`BatchJobRecord` with unbounded `clip_count` & integer-sorted `completed_clips[]`) or stages direct Colab notebook (`films_colab.stage_episode_colab_notebook` with unbounded `REROLL_CLIP`).
5. **Public `{Public TikTok-Style Website}` (`POST /api/submissions/scene` & `/api/web/submit/scene`):**
   - `web_api.py:2182–2196` and `gemini_compiler.py:621–636` hard-reject `chain_from_previous: true` and `len(clips) > 1` with `HTTP 400 PUBLIC_CHAINING_NOT_SUPPORTED`; `validate_clip_num_frames(..., CANONICAL_CLIP_NUM_FRAMES)` hard-rejects `> 362` with `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`; `clip_count` is locked to `1` and `chain_from_previous` to `False`.

### 3.2 Storage Contracts (`{GCS Single Source of Truth}`)
- Channel preferences: `~/.platodoom/config.json` (`films.channels.<cid>.default_clip_count` for Seed Bank Montage).
- Channel manifest: `channels/<cid>/channel.json` (`min_clips`, `max_clips`, `default_clip_count`).
- Episode manifest: `channels/<cid>/episodes/<ep_id>/episode.json` (or `platodoomsocial/<YYYY-MM-DD>/<ep_id>/episode.json`).
- Batch queue record: `queue/episodes/<batch_job_id>.json` (`clip_count`, `completed_clips[]`, `lease` with `900s` TTL / `60s` `BatchLeaseHeartbeat`).
- Episode checkpoint objects: `clip_<idx>.mp4` (`01..99`, `100..`), `chain_<start>_to_<end>.mp4`, and (in Part 3) `relay/relay_<idx>_{video.mp4,audio.flac,tail_video.latent,tail_audio.latent}` (already skipped by `ChannelGCSStore.list_episodes:10309` via `if "/" in fname: continue`).

---

## 4. Existing Modules & Functions to Reuse

| Module & Symbol | Exact Signature & Location | Current Behavior / Reuse Role |
|---|---|---|
| `platodoom/channels.py` `validate_clip_num_frames` | `(raw_value: Any, *, allowed_frames: Sequence[int] = CANONICAL_CLIP_NUM_FRAMES, default: int = CLIP_NUM_FRAMES, allow_default_if_none: bool = True) -> int` (`L733–814`) | Reuse unchanged: fail-fast `> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, non-canonical -> `INVALID_NUM_FRAMES`. |
| `platodoom/channels.py` `clip_duration_for_frames` | `(num_frames: int) -> float` (`L727–730`) | Reuse unchanged: returns `5.0` for `124`, else `round(n / 24.0, 2)` (yields exact FS-042 table values: `102->4.25`, `141->5.88`, `153->6.38`, `192->8.0`, `204->8.5`, `243->10.12`, `255->10.62`, `294->12.25`, `306->12.75`, `345->14.38`, `362->15.08`). |
| `platodoom/channels.py` `resolve_clip_continuation` | `(num_frames: int, *, chain_from_previous: bool, raw_continuation: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, int]]` (`L817–890`) | **Extend in place** for `39f` overlap, `{102, 153, 204, 255, 306}` extensions, 6-key dict, `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`, and `INVALID_RELAY_CONTINUATION_GRID`. |
| `platodoom/channels.py` `effective_clip_visible_frames` / `effective_clip_visible_duration_sec` / `effective_clip_window_duration_sec` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> int \| float` (`L893–947`) | Reuse in place; automatically inherit updated `resolve_clip_continuation` values (update docstrings). |
| `platodoom/channels.py` `default_middle_keyframe_sec` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> float` (`L950–971`) | **Extend in place** for FS-042 chained durations (`4.25s`/`6.38s`/`8.50s`/`10.62s`/`12.75s`) and optional `continuation` parameter. |
| `platodoom/channels.py` `validate_clip_frame_roles` | `(visual_refs, *, visible_duration_sec, num_frames=124, chain_from_previous=False, clip_index=None) -> List[Dict[str, Any]]` (`L998–1125`) | **Update in place** (optional `continuation` pass-through to `default_middle_keyframe_sec` + `"39-frame latent tail"` message at `L1060`). |
| `platodoom/channels.py` `validate_detailed_description_shot_timecodes` | `(detailed_description, *, visible_duration_sec=None, clip_index=None, chain_from_previous=False, overlap_frames=CONTINUATION_OVERLAP_FRAMES, window_duration_sec=None) -> List[Dict[str, Any]]` (`L1213–1384`) | **Update in place**: fix `round(..., 3)` for exact `2.125s` lower bound, update `canonical_vis_to_win` tuples for all 5 `51m` extensions. |
| `platodoom/channels.py` `partition_episode_render_segments` | `(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]` (`L1387–1480`) | **Update in place**: remove `MAX_CHAIN_RUN_FRAMES` / `CHAIN_RUN_DURATION_EXCEEDED` cap; preserve `f"{idx:02d}"` (`01..99`, `100..`). |
| `platodoom/channels.py` `validate_episode_manifest` | `(manifest: Mapping[str, Any], *, strict_profile: bool = True, gcs_bucket: Optional[str] = None) -> Dict[str, Any]` (`L6348–7095`) | **Update in place**: remove `clip_count > MAX_EPISODE_CLIPS` cap; keep `clip_count >= 1`, contiguous `1..N`, `partition_episode_render_segments`, and root-seed sync. |
| `platodoom/episode_compiler.py` `_format_previous_clip_continuity_block` | `(previous_clip, *, prev_clip_index, current_refs=(), window_duration_sec=None, overlap_frames=CONTINUATION_OVERLAP_FRAMES, selected_camera=None, camera_explicitly_changed=False) -> str` (`L1420–1554`) | **Update in place**: fix `min_cut_sec = round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 3)` (`00:02.125`). |
| `platodoom/episode_compiler.py` `_dialogue_word_pacing_hint` | `(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> Tuple[int, float, str]` (`L1332–1356`) | **Extend in place** to accept optional `continuation` and scale pacing hints smoothly across `102/153/204/255/306f`. |
| `platodoom/batch_queue.py` `BatchLeaseHeartbeat`, `enqueue_studio_episode_job`, `record_job_progress`, `complete_batch_job` | `L387–392`, `L1007–1100`, `L1771–1972` | Reuse as-is (verified zero `<= 24` caps, unbounded integer-sorted `completed_clips`, continuous `60s`/`900s` heartbeat). |
| `platodoom/films_colab.py` `build_configured_episode_notebook_dict`, `stage_episode_colab_notebook`, `_align_manifest_for_target_profile` | `L1007–1515` | Reuse as-is (verified zero `<= 24` caps; `reroll_clip >= 0` unbounded). |

---

## 5. Required Code Edits, Additions & Callers

### 5.1 `platodoom/channels.py` — Exact Anchor Audit & Required Edits

1. **Constants (`L83–115`):**
   - `MIN_EPISODE_CLIPS: int = 1` — keep.
   - `MAX_EPISODE_CLIPS: int = 24` (`L84`) — **REMOVE cap semantics** from episode manifests & compilers. (Check: zero external Python modules other than `episode_compiler.py` import `MAX_EPISODE_CLIPS`.) Keep `SEED_BANK_MONTAGE_MIN_CLIPS: int = 3` and `SEED_BANK_MONTAGE_MAX_CLIPS: int = 8` (`L86–87`) for Seed Bank Montage bounds.
   - `MAX_CHAIN_RUN_FRAMES: int = 1440` (`L103`) — **REMOVE** (zero continuous chain frame ceiling under Choice A relay). Note: `films.py` defines its own inline JS `KC_MAX_CHAIN_RUN_FRAMES` (Part 2) and does not import from `channels.py`; `test_fs036_long_clips_keyframes_chaining.py:40` imports it and is updated in Part 1.
   - **Update & add exact Choice A relay constants (`L104–109`):**
     - `CONTINUATION_OVERLAP_FRAMES: int = 39` *(was `22`)*
     - `LEGACY_CONTINUATION_OVERLAP_FRAMES: int = 22` *(for explicit `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` detection)*
     - `CONTINUATION_OVERLAP_VIDEO_TOKENS: int = 12`
     - `CONTINUATION_OVERLAP_AUDIO_TOKENS: int = 65`
     - `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES: int = 5`
     - `CONTINUATION_EXTENSION_STRIDE_FRAMES: int = 51`
     - `VALID_CHAIN_EXTENSION_FRAMES: Tuple[int, ...] = (102, 153, 204, 255, 306)`
     - `CHAIN_CONTINUATION_PRESETS: Dict[int, Dict[str, int]]`:
       - `124 -> {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5}`
       - `243 -> {"overlap_frames": 39, "extension_frames": 204, "window_frames": 243, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5}`
       - `362 -> {"overlap_frames": 39, "extension_frames": 306, "window_frames": 345, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5}`

2. **`resolve_clip_continuation` (`L817–890`):**
   - Return `None` when `chain_from_previous` is `False`.
   - Validate `num_frames` via `validate_clip_num_frames(..., allowed_frames=CANONICAL_CLIP_NUM_FRAMES)` (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
   - When `raw_continuation is None`: return the 6-key canonical preset dict for `num_frames`.
   - When `raw_continuation is not None`:
     - Validate it is a `Mapping` and parse integer fields (`overlap_frames`, `extension_frames`, `window_frames`, plus optional `overlap_video_tokens`, `overlap_audio_tokens`, `seam_video_holdback_frames`; reject `bool` or non-int with `INVALID_RELAY_CONTINUATION_GRID`).
     - **Fail-fast precedence order (CRITICAL):**
       1. `(raw_ov + raw_ext) > MAX_CLIP_NUM_FRAMES` or `raw_win > MAX_CLIP_NUM_FRAMES` -> **`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`** (`400`) *(ensures e.g. `39 + 357 = 396f` hits trained-limit error per EC-03)*.
       2. `raw_ov == LEGACY_CONTINUATION_OVERLAP_FRAMES` (`22`) -> **`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`** (`400`) *(actionable message: pre-FS-042 `22f` overlap manifest cannot be silently migrated over existing `[Shot N]` timecodes; recompile or use already-checkpointed `chain_<SS>_to_<EE>.mp4`)*.
       3. `raw_ov != CONTINUATION_OVERLAP_FRAMES` (`39`) OR `raw_ext not in VALID_CHAIN_EXTENSION_FRAMES` (`{102, 153, 204, 255, 306}`) OR `raw_win != (raw_ov + raw_ext)` OR optional token/holdback mismatch (`overlap_video_tokens != 12`, `overlap_audio_tokens != 65`, `seam_video_holdback_frames != 5`) -> **`INVALID_RELAY_CONTINUATION_GRID`** (`400`).
     - **Support optional valid `51m` extensions (`153f`, `255f`):** Do **NOT** force `raw_ext == preset["extension_frames"]` when an explicit valid `raw_continuation` passes `extension_frames in {102, 153, 204, 255, 306}` with `overlap_frames == 39` and `window_frames == 39 + raw_ext <= 362`; return the resolved 6-key dict with `extension_frames = raw_ext`, `window_frames = 39 + raw_ext`.

3. **`effective_clip_visible_duration_sec`, `effective_clip_window_duration_sec`, `default_middle_keyframe_sec` (`L911–971`):**
   - Update docstrings (`4.25`/`6.38`/`8.50`/`10.62`/`12.75` visible; `5.88`/`8.00`/`10.12`/`12.25`/`14.38` window; `0..1.625s` overlap).
   - Update `default_middle_keyframe_sec(num_frames, *, chain_from_previous=False, continuation=None)`:
     - Unchained unchanged: `124 -> 2.5`, `243 -> 5.0`, `362 -> 7.5`.
     - Chained: compute dynamically from `vis_dur = effective_clip_visible_duration_sec(n, chain_from_previous=True, continuation=continuation)` on the 0.5s grid clamped to `[0.5, vis_dur - 0.5]` (giving `102f/4.25s -> 2.0`, `153f/6.38s -> 3.0`, `204f/8.50s -> 4.0` or `4.5`, `255f/10.62s -> 5.5`, `306f/12.75s -> 6.5` — all strictly inside `[0.5, ext_visible_duration_sec - 0.5]`, and cleanly handling optional `153f`/`255f`).

4. **`validate_clip_frame_roles` (`L998–1125`):**
   - `L1060`: Update `CHAIN_START_FRAME_CONFLICT` message from `"22-frame latent tail"` to `"39-frame latent tail"`.
   - Accept optional `continuation: Optional[Mapping[str, Any]] = None` (default `None`) and forward it to `default_middle_keyframe_sec(...)` at `L1069` so omitted `keyframe_time_sec` on optional `153f`/`255f` chained clips always stays in bounds.

5. **`validate_detailed_description_shot_timecodes` (`L1213–1384`):**
   - **CRITICAL ROUNDING BUG FIX (`L1245–1249`):** Change `round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 3)`**! With `overlap_frames = 39`, `39 / 24.0 + 0.50 = 2.125` exact; Python's banker's rounding `round(2.125, 2)` yields `2.12`, which would erroneously accept `00:02.120` in violation of FS-042 §3.1 #3 & EC-04 (`< 2.125s` MUST fail fast with `INVALID_SHOT_TIMECODE`). Also format `min_cut_sec` in error messages with `:.3f` when chained (`2.125s`) so diagnostics are exact.
   - **`L1257` fallback table:** Update `canonical_vis_to_win` from `((4.96, 5.88), (9.92, 10.83), (14.17, 15.08))` to `((4.25, 5.88), (6.38, 8.00), (8.50, 10.12), (10.62, 12.25), (12.75, 14.38))`.

6. **`partition_episode_render_segments` (`L1387–1480`) & Checkpoint Helpers:**
   - **Remove `MAX_CHAIN_RUN_FRAMES` / `CHAIN_RUN_DURATION_EXCEEDED` check (`L1454–1470`)** completely! Allow arbitrarily long continuous chains (`2..N` clips, e.g., `10`, `30`, `105` clips).
   - Keep `INVALID_CHAIN_ON_FIRST_CLIP` (`L1439–1445`) and `resolve_clip_continuation` (`L1447–1451`).
   - Verify checkpoint naming (`L1412–1413`): `f"{idx:02d}"` produces `01..99` for `1..99` and `100`, `105` (natural width) for `>= 100` — matches FS-042 §4.2. Consider adding pure reusable helpers (e.g., `format_clip_index_token`, `clip_checkpoint_filename`, `chain_checkpoint_filename`, `relay_checkpoint_filenames`) in `platodoom/channels.py` so Parts 3 & 4 share one authoritative naming helper.

7. **Channel Preferences & Manifest Bounds (`L5141–5144`, `L5437–5450`, `L5738–5740`, `L9648–9650`):**
   - `get_channel_preferences` (`L5144`) & `save_channel_preferences` (`L5437–5450`): bound `default_clip_count` (used exclusively by Seed Bank Montage's `#kcClipCountGroup` 3..8 selector in `films.py:6957–6964`) cleanly to `MIN_EPISODE_CLIPS..SEED_BANK_MONTAGE_MAX_CLIPS` (`1..8` — or preserve `1..SEED_BANK_MONTAGE_MAX_CLIPS` / check no callers save `> 8`; note zero tests call `save_channel_preferences` with `default_clip_count > 8`).
   - `build_default_channel_manifest` (`L5739–5740`) & `ChannelGCSStore.read_or_init_channel_manifest` (`L9648–9650`): remove `max_clips: 24` cap (`max_clips: None`, keeping `min_clips: MIN_EPISODE_CLIPS` and optionally exposing `seed_bank_montage_min_clips` / `seed_bank_montage_max_clips` without imposing any upper cap on `{Custom Clip Builder}`). Upgrade existing GCS `channel.json` entries carrying legacy `max_clips: 24` cleanly to `None`.

8. **`validate_episode_manifest` (`L6348–7095`):**
   - `L6398–6412`: Remove `or clip_count > MAX_EPISODE_CLIPS` upper bound! Enforce only `clip_count >= MIN_EPISODE_CLIPS` (`>= 1`) and `len(raw_clips) == clip_count`, with contiguous `clip_index == 1..clip_count`.
   - `L6564–6579`: Already passes `raw_continuation` into `resolve_clip_continuation` and checks `abs(c_dur - expected_c_dur) > 0.35`. Note: because `resolve_clip_continuation` now fails fast on `overlap_frames == 22` (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`) and non-`51m` grids (`INVALID_RELAY_CONTINUATION_GRID`), legacy/malformed manifests are automatically rejected cleanly here.
   - `L6771–6777`: Pass `continuation=c_continuation` to `validate_clip_frame_roles(...)` if added.
   - `L6926–6927`: Update comment (`# Partition & validate render segments (unlimited chain length under FS-042)`). Keep `partition_episode_render_segments(normalized_clips)` and shared chain-root seed sync (`L6929–6936`).

9. **Episode Listing Checkpoint Regex & Sorting (`L8452` & `L10388`):**
   - Both `ChannelDriveStore.list_episodes` (`L8452`) and `ChannelGCSStore.list_episodes` (`L10388`) currently run:
     ```python
     clips_present = sorted(n for n in names if re.fullmatch(r"(?:draft_)?clip_\d{2}\.mp4", n))
     ```
   - **Bugs for `>= 100` clips (EC-10):** `\d{2}` drops `clip_100.mp4+` AND lexicographic `sorted()` places `clip_100.mp4` before `clip_20.mp4`!
   - **Required fix:** Match `(?:draft_)?clip_(\d{2,})\.mp4` (and consider chain segments `(?:draft_)?chain_(\d{2,})_to_(\d{2,})\.mp4` or sort numerically by starting integer clip index, never lexicographic string order).

---

### 5.2 `platodoom/episode_compiler.py` — Exact Anchor Audit & Required Edits

1. **Imports (`L33–50`):**
   - Remove `MAX_CHAIN_RUN_FRAMES` and `MAX_EPISODE_CLIPS` imports from `platodoom.channels`.
2. **`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L160`, `L165`):**
   - Update `00:00.000–00:00.917` (`22f`) -> `00:00.000–00:01.625` (`39f`).
   - Update `[00:01.420, window_duration_sec - 0.50s]` -> `[00:02.125, window_duration_sec - 0.50s]`.
3. **Structured JSON Schemas (`L189`, `L224`):**
   - `_CLIP_ITEM_SCHEMA["properties"]["clip_index"]` (`L189`): remove `"maximum": MAX_EPISODE_CLIPS` (keep `"type": "integer", "minimum": 1`).
   - `EPISODE_COMPILE_JSON_SCHEMA["properties"]["clips"]` (`L224`): remove `"maxItems": MAX_EPISODE_CLIPS` (keep `"minItems": MIN_EPISODE_CLIPS`).
4. **`_dialogue_word_pacing_hint` (`L1332–1356`):**
   - Accept optional `continuation: Optional[Mapping[str, Any]] = None` and pass to `effective_clip_visible_frames(...)`.
   - Ensure smooth duration-proportional pacing brackets across `102f (4.25s)`, `153f (6.38s)`, `204f (8.50s)`, `255f (10.62s)`, `306f (12.75s)` (in addition to unchained `56..362f`).
5. **`_format_previous_clip_continuity_block` (`L1420–1455`):**
   - **CRITICAL ROUNDING BUG FIX (`L1435`):** Change `min_cut_sec = round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 3)`** so `39/24 + 0.50 = 2.125` renders `00:02.125` (NOT `00:02.120`!).
6. **`_build_reroll_compiler_prompt` (`L2044–2120`):**
   - `L2047`: Preserve optional valid `51m` `continuation` from `target_prev` when `target_num_frames_override` matches `target_prev.get("num_frames")`, or accept `continuation_override`.
   - `L2116`: Change `min_cut_sec = round((float(eff_ov) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(..., 3)`** (`00:02.125`).
7. **`_validate_and_hydrate_compiled_clips` (`L2894–3225`):**
   - Support `chain_from_previous` and `continuation` cleanly when `raw_clips` entries carry them (e.g., verbatim multi-clip episodes with `episode_mode == "custom_clip_builder"` and `25/40/105` clips): resolve `c_continuation`, compute `c_dur` / `c_window_dur` / `c_ov_frames`, pass to `_build_clip_ref2va_prompt`, and emit `"chain_from_previous"` and `"continuation"` on `clip_entry` (defaulting `chain_from_previous=False, continuation=None` so Seed Bank Montage stays 100% untouched).
8. **`compile_verbatim_episode` (`L3229–3425`):**
   - `L3283`, `L3296`: Remove `or clip_count > MAX_EPISODE_CLIPS` cap (enforce `clip_count >= MIN_EPISODE_CLIPS` only, allowing `25`, `40`, `105+` clips).
9. **`compile_episode_prompts` (`L3534–3795`):**
   - `L3567–3573`: Remove `or clip_count > MAX_EPISODE_CLIPS` cap (enforce `clip_count >= MIN_EPISODE_CLIPS` only; Seed Bank Montage continues using `default_clip_count` / `3..8` defaults cleanly).
10. **`reroll_single_clip` (`L3805–4375`):**
    - Already unbounded on `1 <= target_idx <= clip_count`.
    - Pass explicit `request.get("continuation")` (or preserve `existing_clip.get("continuation")` when `num_frames` is unchanged) into `resolve_clip_continuation` at `L3985`, `L4109`, `L4222` so optional `153f`/`255f` extensions survive re-rolls and malformed continuations fail fast.
11. **`reindex_custom_clips` (`L4386–4441`):**
    - **REMOVE `MAX_CHAIN_RUN_FRAMES` reset branch (`L4427–4433`)!**
    - Keep Clip #1 (`new_idx == 1`) auto-reset to `chain_from_previous = False, continuation = None`.
    - Keep `cur_chain_root_seed` propagation across arbitrary-length contiguous chains (`2..N`).
    - Pass `raw_continuation=clip_copy.get("continuation") if isinstance(clip_copy.get("continuation"), Mapping) else None` into `resolve_clip_continuation` (or handle valid optional `153f`/`255f` extensions cleanly without clobbering them to `102/204/306`).
12. **`compile_single_custom_clip` (`L4585–5141`):**
    - **`L4637` (BUG):** Change `c_idx = max(1, min(MAX_EPISODE_CLIPS, int(clip_index or 1)))` to **`c_idx = max(1, int(clip_index or 1))`** (removes silent `24`-clip clamping!).
    - **`L4654–4673`:** **REMOVE `CHAIN_RUN_DURATION_EXCEEDED` / `MAX_CHAIN_RUN_FRAMES` block!**
      - **Cross-part compatibility invariant:** Retain the `chain_run_prior_frames: int = 0` keyword parameter in the function signature (ignored as a no-op) because `platodoom/films.py:25134` passes `chain_run_prior_frames=...` until Part 2 updates `films.py`!
    - Optional: accept `continuation: Optional[Mapping[str, Any]] = None` (default `None`) and pass as `raw_continuation` to `resolve_clip_continuation` so callers/tests can pass explicit `153f`/`255f` or trigger `INVALID_RELAY_CONTINUATION_GRID` / `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` directly through `compile_single_custom_clip`.
    - **`L4970` (ROUNDING BUG):** Change `min_cut_sec = round((float(c_ov_frames) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(..., 3)`** (`00:02.125`).

---

### 5.3 Verified Zero-Edit Modules & Upstream Callers

| Module | Audited Lines | Finding |
|---|---|---|
| `platodoom/batch_queue.py` | `L387–392`, `L535–565`, `L1007–1100`, `L1380–1520`, `L1740–1972` | Zero `<= 24` clip caps anywhere (`clip_count = max(1, int(...))`; `completed_clips` unbounded integer-sorted list); `BatchLeaseHeartbeat` renews every `<= 60s` with `900s` TTL (`config.py:152–156`) and zero episode-length timeout; `fail_or_requeue_batch_job` preserves `completed_clips` across multi-session runs. |
| `platodoom/films_colab.py` | `L1007–1515` | `reroll_int = max(0, int(reroll_clip or 0))` has zero upper cap; `_align_manifest_for_target_profile` iterates all clips with zero cap and preserves `video continuation` bracket tags; `stage_episode_colab_notebook` delegates validation to `ChannelGCSStore.publish_episode_manifest`. |
| `platodoom/web_api.py` | `L2155–2440` | Read-only verified: rejects `chain_from_previous: true` and `len(clips) > 1` with `HTTP 400 PUBLIC_CHAINING_NOT_SUPPORTED`; enforces `CANONICAL_CLIP_NUM_FRAMES` (`<= 362f` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`); locks `clip_count = 1`, `chain_from_previous = False`. |
| `platodoom/gemini_compiler.py` | `L590–930` | Read-only verified: enforces identical `PUBLIC_CHAINING_NOT_SUPPORTED`, `<= 362f`, `clip_count = 1`, `chain_from_previous = False` guards. |
| `platodoom/films.py` | `L25093–25620`, `L10349–15085`, `L6957–6964` | **DEFERRED TO PART 2.** Confirmed it imports ZERO removed constants (`MAX_EPISODE_CLIPS`, `MAX_CHAIN_RUN_FRAMES`) from `channels.py`; passes `chain_run_prior_frames` to `compile_single_custom_clip` (`L25134` — keep kwarg backwards-compatible in Part 1); `#kcClipCountGroup` uses `3..8` for Seed Bank Montage. |

---

### 5.4 Legacy Test Audit & Required Test Updates (Part 1 Scope Only)

1. **`tests/test_fs036_long_clips_keyframes_chaining.py`:**
   - **Update in Part 1:**
     - `L37–41`: Remove `MAX_CHAIN_RUN_FRAMES` import (or adjust if deprecated); keep `CONTINUATION_OVERLAP_FRAMES`, `CHAIN_CONTINUATION_PRESETS`.
     - `TestFS036FrameGridAndChainingMath` (`L218–355`):
       - `L224–225`: Update `CONTINUATION_OVERLAP_FRAMES == 39`; remove `MAX_CHAIN_RUN_FRAMES == 1440`.
       - `L248–275`: Update `resolve_clip_continuation` assertions to 6-key dicts (`39/102/141`, `39/204/243`, `39/306/345` + `overlap_video_tokens=12`, `overlap_audio_tokens=65`, `seam_video_holdback_frames=5`), visible durations (`4.25`, `8.50`, `12.75`), `effective_clip_visible_frames(362, chain_from_previous=True) == 306`, overflow check (`39 + 357 = 396 > 362 -> CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), plus new assertions for optional `153f`/`255f`, `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` (`overlap_frames=22`), and `INVALID_RELAY_CONTINUATION_GRID` (`119/238/340`).
       - `L276–354`: Replace `CHAIN_RUN_DURATION_EXCEEDED` assertion (`L326–330`) with verification that 5+, 10+, and 30+ continuous chained clips AND `25` / `40` / `105`-clip manifests validate cleanly with zero cap rejections (total frames `362 + 306*3 = 1280` for 4-clip run, etc., latency `<= 25ms` for 50 clips).
     - `TestFS036Ref2VAGrammarAndAllFourCompilers` (`L507–605`):
       - `L526–527`, `L598`: Update chained 15s assertions to `overlap_frames=39, extension_frames=306, window_frames=345`, `duration_sec=12.75`, and `middle_frame` `keyframe_time_sec=6.5` (or `7.0`, still valid inside `[0.5, 12.25]`).
     - `TestFS036LiveHttpApiAndStateTransitions` (`L733–766`):
       - `L733–740`: Replace `CHAIN_RUN_DURATION_EXCEEDED` check with `200 OK` acceptance for long continuous chains (`chain_run_prior_frames=5000`, `clip_index=30` -> `clip_index == 30`, no clamp to `24`!).
       - `L748`: Update expected `continuation` to 6-key `39/306/345` dict.
       - `L750–766`: Update `reindex_custom_clips` test: Clip #1 still auto-resets `chain_from_previous=False`, while Clip #5+ remains `chain_from_previous=True` (no `1,440f` auto-reset!) and shares Clip #1's seed.
   - **DO NOT TOUCH in Part 1:**
     - `TestFS036ColabNotebooksAndLiveFFmpegStitcher` (`L963–1386`) — tests `notebooks/*.ipynb` (deferred to Part 3).
2. **`tests/test_fs038_part1_compiler_and_studio.py`:**
   - **Update in Part 1:**
     - `test_05_ec05_ec06_ec07_chaining_camera_timeline_and_shared_seed` (`L818–1012`):
       - `L836–838`: Update `effective_clip_window_duration_sec` chained expectations to `5.88`, `10.12`, `14.38`.
       - `L855–877`: Update chained `[Shot N]` cut boundaries to `[2.125s, 5.38s|9.62s|13.88s]` (plus optional `153f -> [2.125s, 7.50s]` & `255f -> [2.125s, 11.75s]`); verify `00:02.120` and `00:01.800` fail fast (`INVALID_SHOT_TIMECODE`) and `00:02.125` passes.
       - `L928–930`: Update prompt assertions to `"00:00.000–00:01.625"`, `"00:02.125"`, `"9.62s"`.
   - **DO NOT TOUCH in Part 1:**
     - `test_07_studio_js_syntax_and_runtime_mirror_parity` (`L1074–1252`) — tests embedded JS in `platodoom/films.py` (deferred to Part 2).
3. **Untouched Other Suites Verified Compatible:**
   - `tests/test_fs038_part2_colab_graphs.py` & `tests/test_fs038_part3_audio_mastering.py` only inspect notebooks (Part 3).
   - `tests/test_fs030_visual_retention_controls.py` (`L563`: `clip_count=24` verbatim benchmark), `tests/test_web_api.py`, `tests/test_batch_storage_and_compiler.py`, `tests/test_batch_architecture_and_ui.py` have zero breaking assertions against FS-042 Part 1 changes.

---

## 6. Key Architectural & Edge-Case Gotchas for Downstream Planner/Implementer

1. **Python Banker's Rounding Trap on `2.125`:** `39 / 24.0 + 0.50 == 2.125` exact. Calling `round(2.125, 2)` yields `2.12` (allowing `00:02.120` illegally!). Use **`round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 3)`** in `channels.py:1246`, `episode_compiler.py:1435`, `episode_compiler.py:2116`, and `episode_compiler.py:4970`.
2. **Error-Code Precedence in `resolve_clip_continuation`:** Check `(raw_ov + raw_ext) > 362 or raw_win > 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`) **before** `raw_ov == 22` (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`) **before** `raw_ov != 39 or raw_ext not in {102, 153, 204, 255, 306}` (`INVALID_RELAY_CONTINUATION_GRID`).
3. **Optional `51m` Manifest Extensions (`153f`, `255f`):** Must not be rejected just because `num_frames` is one of canonical `{124, 243, 362}`. Allow any explicit `raw_continuation` with `overlap_frames == 39`, `extension_frames in {102, 153, 204, 255, 306}`, `window_frames == 39 + extension_frames <= 362`.
4. **Silent `clip_index` Clamping in `compile_single_custom_clip`:** Line `4637` currently clamps `clip_index` via `min(MAX_EPISODE_CLIPS, ...)`. Must remove upper clamp (`max(1, int(clip_index or 1))`).
5. **Cross-Part Kwarg Compatibility with Untouched `platodoom/films.py`:** Keep `chain_run_prior_frames: int = 0` in `compile_single_custom_clip`'s signature (no-op) so `platodoom/films.py:25134` continues working cleanly before Part 2 lands.
6. **`>= 100` Clip Sorting & Regex in `list_episodes` (`channels.py:8452, 10388`):** Replace `r"(?:draft_)?clip_\d{2}\.mp4"` and lexicographic `sorted(...)` with `\d{2,}` and integer-index sorting so `clip_100.mp4` is included and sorts after `clip_99.mp4` (never before `clip_20.mp4`).
