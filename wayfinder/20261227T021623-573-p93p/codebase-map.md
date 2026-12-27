# Codebase & Dataflow Map — FS-042 Part 2 of 4 (`platodoom films` Local Studio `{Custom Clip Builder}` API, Unlimited Clip & Chain UI, Transparent `39f`/`51m` Chained Duration Labels & Live Playwright Verification)

**Run ID:** `20261227T021623-573-p93p`  
**Branch:** `agent/codebase-mapper-20261227T021623-573-p93p`  
**Authoritative Glossary:** `LANGUAGE.md` (`{Custom Clip Builder}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Authoritative Spec & Scope:** `functional_specification_042.md` §2.1–§2.2, §3.1 (Studio API & UI), EC-01, EC-04, EC-05, EC-10, EC-12 ONLY — building directly on merged Part 1 (`8c5b638`: `platodoom/channels.py` + `platodoom/episode_compiler.py`). Parts 3 & 4 Colab notebooks are strictly DEFERRED.

---

## 1. Current Project Shape, Active Entry Points & Scope Boundaries

### 1.1 Active Entry Points (Part 2 Surface)
- **CLI / Server Bootstrap (`platodoom/films.py`):**
  - `run_films_cli()` (`L27710`) → `ensure_films_server()` (`L27513`) → `FilmsLocalServer` (`L23970+`) serving loopback `127.0.0.1:<port>` with session-cookie + CSRF (`X-Platodoom-CSRF`) protection.
  - Embedded single-page Studio HTML/CSS/JS rendered by `_render_studio_html(csrf_token: str, port: int) -> str` (`L4307–L22550+`), with `<style>` (`L4318–L6100+`), `<body>` workspace tabs (`L6159–L8100+`), and single `<script>` block (`L8219–L22540+`).
  - Channel REST API dispatcher inside `FilmsLocalServer._build_handler_class()` (`L24738–L26000`):
    - `GET /api/channels/<cid>` (`L24762`) — loads channel manifest, GCS assets, preferences, compiler capabilities.
    - `POST /api/channels/<cid>/settings` (`L25014`) — persists channel settings (`default_clip_count` bounded to `1..8` for Seed Bank Montage, `aspect_ratio`, `episode_mode`, `render_profile`, etc.).
    - `POST /api/channels/<cid>/clips/compile` (`L25094–L25156`) — single-clip `{Custom Clip Builder}` compile endpoint calling `platodoom.episode_compiler.compile_single_custom_clip()`.
    - `POST /api/channels/<cid>/compile` (`L25420–L25511`) — multi-clip `Seed Bank Montage` / `Continuous Narrative` compile endpoint (untouched).
    - `POST /api/channels/<cid>/reroll-clip` (`L25513–L25608`) — single-clip re-roll calling `platodoom.episode_compiler.reroll_single_clip()`.
    - `POST /api/channels/<cid>/episodes/publish` (`L25610–L25621`) — publishes `episode.json` via `ChannelGCSStore.publish_episode_manifest()` (validating via `validate_episode_manifest()`).
    - `POST /api/channels/<cid>/colab/launch` (`L25844–L25890`) & `POST /api/channels/<cid>/batch/enqueue` (`L25915–L26000`) — direct Colab launch / FIFO batch enqueue from draft or published episode.

### 1.2 Merged Part 1 Domain Foundation (Already on `main` @ `8c5b638` — Reuse, Do NOT Re-Architect)
Part 1 already landed all authoritative Choice A `39f`/`51m` relay grid math, unlimited clip/chain validation, and compiler logic in:
- `platodoom/channels.py`
- `platodoom/episode_compiler.py`
- `tests/test_fs042_part1_relay_grid_and_caps.py` (and updated `tests/test_fs036_long_clips_keyframes_chaining.py` + `tests/test_fs038_part1_compiler_and_studio.py` Python assertions).

### 1.3 Strictly Protected / Untouched Boundaries (Part 2 MUST NOT Modify)
1. **Unrelated modules / repos (DO NOT EDIT):** `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`.
2. **Untouched tabs & modes inside `platodoom/films.py`:**
   - **Reference Library tab:** `#wsTabRefs` (`L6161`), `#referenceLibraryView` (`L6209–L6421`).
   - **Seed Bank Montage mode & `default_clip_count` (`3..8`):** `#kcMontageComposerWrap` (`L6894–L6986`), `#kcClipCountGroup` (`L6957–L6964`: buttons `3, 4, 5, 6 · Default, 7, 8`), `kcClipCountGroup` click handler (`L16777–L16789` persisting `default_clip_count`), `KC_FRAME_LADDER` (`L10335–L10341`: `56, 73, 90, 107, 124f`), `compileKcEpisode()` (`L16129`).
   - **Character Swap workspace:** `#characterSwapWorkspaceBody` (`L7035–L7288`), `SWAP_PROFILES` (`L10539–L10565`), `renderSwapWorkspace()` (`L18450`).
   - **Image Studio tab:** `#wsTabImageStudio` (`L6166`), `#imageStudioView` (`L7289–L7535`), JS `L18862–L20990`, routes `/api/image-studio/*` (`L26726–L26802`).
   - **Voice Studio tab:** `#wsTabVoiceStudio` (`L6167`), `#voiceStudioView` (`L7536–L7890`), JS `L20996–L22370`, routes `/api/voice-studio/*` (`L27214–L27333`). Note: Voice Studio LoRA `60s min clean speech` (`L7805`, `L7810`, `L21462`) and Image Studio `1440p` regex (`L19075`) are completely unrelated to episode chaining and MUST NOT be touched.
   - **Channels Studio shared chrome & FS-034 declutter invariants:** Do not reintroduce any FS-034 banned markup or retired JS symbols verified by `tests/test_fs034_studio_declutter_and_previews.py` (`L350–L520`).

---

## 2. End-to-End Runtime Dataflow & Storage

```text
Browser UI (`_render_studio_html` in `platodoom/films.py`)
  1. Author clip in `#kcCustomClipComposer` (`kcState.customClip`):
       - Select 1..9 visual refs (`frame_role`: reference | start_frame | middle_frame [keyframe_time_sec] | end_frame)
       - Select 0..3 voice refs (<= 15s total; <= 12 combined)
       - Pick duration `#ccFramesSelect` (124 | 243 | 362) + optional `#ccChainCheck` (hidden on Clip #1; unlimited chain runs on Clip #2..N; mutually exclusive with `start_frame`)
       - Enter plain-English situation (`#ccSituationInput`) + optional Verbatim / Dialogue / Camera
  2. Click `#ccCompileAddBtn` -> `compileAndAddCustomClip()` (`L11717`):
       - POST `/api/channels/<cid>/clips/compile` (`L25094`)
       - Handler calls `platodoom.episode_compiler.compile_single_custom_clip()` (`platodoom/episode_compiler.py:4747`)
         -> validates via `platodoom/channels.py`: `validate_clip_num_frames`, `resolve_clip_continuation`, `validate_clip_frame_roles`, `validate_detailed_description_shot_timecodes`
       - Returns compiled clip dict (`clip_index`, `num_frames`, `duration_sec`, `chain_from_previous`, `continuation` [6-key dict], `seed`, `prompt`, `references`, `voice_references`)
       - Appends to `kcState.draft.clips[]`, runs `reindexKcDraftClips()`, `syncKcDraftAssetsAndMusic()`, `syncKcDraftDialogueMode()`, resets composer (including `chainFromPrevious = false`), calls `renderKcDraft()` + `renderCustomClipComposer()`
  3. Review / Edit / Reorder / Re-Roll in `#kcArcStrip` + `#kcClipList` (`renderKcDraft()` `L14788`):
       - Move Up/Down (`moveKcDraftClip` `L11620`), Remove (`removeKcDraftClip` `L11703`), Duration select (`frameSel` `L14937`), Per-clip Chain toggle (`clipChainCb` `L15061`), Per-clip Keyframe role & Middle Frame timestamp (`L15158–L15237`), Seed edit (`L14987`), Live prompt textarea edit (`checkRef2vaTechnicalGuards` `L14172`)
       - Re-Roll Clip (`rerollKcClip` `L16225`) -> POST `/api/channels/<cid>/reroll-clip` (`L25513`) -> `reroll_single_clip()` (`platodoom/episode_compiler.py:3927`)
  4. Publish / Launch:
       - `#kcPublishBtn` (`L17108`) -> POST `/api/channels/<cid>/episodes/publish` (`L25610`) -> `ChannelGCSStore.publish_episode_manifest()` -> `validate_episode_manifest()` -> writes `channels/<cid>/episodes/<ep_id>/episode.json` to `{GCS Single Source of Truth}`
       - `#kcOpenColabTabBtn` / `#kcAutorunColabBtn` -> `launchKcColabRun()` (`L13303`) -> POST `/api/channels/<cid>/colab/launch` (`L25844`)
```

---

## 3. Existing Part 1 Modules & Exports to Reuse / Mirror Exactly

### 3.1 `platodoom/channels.py` Authoritative Constants & Functions
- **Constants (`L83–L135`):**
  - `MIN_EPISODE_CLIPS = 1` (no `MAX_EPISODE_CLIPS`; no `MAX_CHAIN_RUN_FRAMES`)
  - `SEED_BANK_MONTAGE_MIN_CLIPS = 3`, `SEED_BANK_MONTAGE_MAX_CLIPS = 8` (bounded in `get_channel_preferences` `L5423` and `save_channel_preferences` `L5716–L5738`)
  - `CANONICAL_CLIP_NUM_FRAMES = (124, 243, 362)`, `MAX_CLIP_NUM_FRAMES = 362`, `CLIP_FPS = 24`
  - `CONTINUATION_OVERLAP_FRAMES = 39`, `LEGACY_CONTINUATION_OVERLAP_FRAMES = 22`
  - `CONTINUATION_OVERLAP_VIDEO_TOKENS = 12`, `CONTINUATION_OVERLAP_AUDIO_TOKENS = 65`
  - `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES = 5`, `CONTINUATION_EXTENSION_STRIDE_FRAMES = 51`
  - `VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`
  - `KEYFRAME_EDGE_MARGIN_SEC = 0.5`, `SHOT_END_MIN_REMAINING_SEC = 0.5`
  - `CHAIN_CONTINUATION_PRESETS` (`L102–L127`):
    - `124`: `{ overlap_frames: 39, extension_frames: 102, window_frames: 141, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `4.25s`, window `5.88s`, default middle `2.0s`, valid `[Shot N]` `[2.125s, 5.38s]`, valid `Middle Frame` `[0.50s, 3.75s]`
    - `243`: `{ overlap_frames: 39, extension_frames: 204, window_frames: 243, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `8.50s`, window `10.12s`, default middle `4.0s`, valid `[Shot N]` `[2.125s, 9.62s]`, valid `Middle Frame` `[0.50s, 8.00s]`
    - `362`: `{ overlap_frames: 39, extension_frames: 306, window_frames: 345, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }` → visible `12.75s`, window `14.38s`, default middle `6.5s`, valid `[Shot N]` `[2.125s, 13.88s]`, valid `Middle Frame` `[0.50s, 12.25s]`
    - Optional manifest `51m` extensions preserved by `resolve_clip_continuation`:
      - `153f` → `window_frames = 192`, visible `6.38s`, window `8.00s`, default middle `3.0s`, valid `[Shot N]` `[2.125s, 7.50s]`, valid `Middle Frame` `[0.50s, 5.88s]`
      - `255f` → `window_frames = 294`, visible `10.62s`, window `12.25s`, default middle `5.5s`, valid `[Shot N]` `[2.125s, 11.75s]`, valid `Middle Frame` `[0.50s, 10.12s]`
- **Functions:**
  - `resolve_clip_continuation(num_frames, *, chain_from_previous, raw_continuation=None)` (`L842–L1035`) — fail-fast precedence: `> 362` → `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`; `overlap_frames == 22` → `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`; invalid grid/tokens → `INVALID_RELAY_CONTINUATION_GRID`.
  - `effective_clip_visible_frames(...)` (`L1038`), `effective_clip_visible_duration_sec(...)` (`L1057`), `effective_clip_window_duration_sec(...)` (`L1072`), `default_middle_keyframe_sec(...)` (`L1101`), `keyframe_time_to_frame_index(...)` (`L1124`).
  - `validate_clip_frame_roles(...)` (`L1158–L1308`) — enforces `[0.5, visible_duration_sec - 0.5]`, `CHAIN_START_FRAME_CONFLICT`, `DUPLICATE_KEYFRAME_ROLE`, `INVALID_STYLE_FRAME_ROLE`, `INVALID_KEYFRAME_TIMESTAMP`.
  - `validate_detailed_description_shot_timecodes(...)` (`L1386–L1560`) — enforces `min_cut_sec = round(39/24 + 0.5, 3) = 2.125` and `max_cut_sec = round(window_duration_sec - 0.5, 2)`.
  - `partition_episode_render_segments(clips)` (`L1674–L1774`) & `validate_episode_manifest(...)` — unlimited `1..N` clips and unlimited continuous chains, syncing root seed across each contiguous chain run.

### 3.2 `platodoom/episode_compiler.py` Functions Called by `platodoom/films.py`
- `compile_single_custom_clip(..., clip_index=1, chain_from_previous=False, previous_clip=None, chain_run_prior_frames=0, continuation=None, ...)` (`L4747–L4920`) — accepts `continuation` (optional explicit dict validated fail-fast by `resolve_clip_continuation`), unlimited `clip_index >= 1`, and ignores `chain_run_prior_frames` as a no-op.
- `reroll_single_clip(request, *, channel_manifest=None, ...)` (`L3927–L4550`) — accepts `request["continuation"]`, `request["num_frames"]`, `request["chain_from_previous"]`, preserves optional `153f`/`255f` extensions when `num_frames` unchanged, and propagates root seed across contiguous followers.
- `reindex_custom_clips(clips)` (`L4552–L4601`) — resets Clip #1 `chain_from_previous = False`, preserves unlimited chain runs, syncs root seed across each chain run, and fails fast on legacy `22f`.

---

## 4. Required Code Edits, Gaps & Exact Callers (Part 2 Implementation Checklist)

### 4.1 Critical Python HTTP Route Gap in `platodoom/films.py`
1. **`POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:25094–25156`):**
   - **Gap (Fail-Fast Breach — EC-03):** Currently does **NOT** forward `continuation` from `body` to `compile_single_custom_clip(...)` (`L25124–L25154`). As a result, a raw API request passing `continuation: {"overlap_frames": 22, ...}` or invalid non-`51m` `{"overlap_frames": 39, "extension_frames": 119, ...}` or `{"overlap_frames": 39, "extension_frames": 357, ...}` is silently overwritten with the default canonical preset instead of raising HTTP 400 (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` / `INVALID_RELAY_CONTINUATION_GRID` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), and valid optional `153f`/`255f` extensions sent to `/clips/compile` are silently clobbered!
   - **Required Edit:** Pass `continuation=body["continuation"] if "continuation" in body else None` to `compile_single_custom_clip(...)`.
   - **Also check `clip_index` parsing (`L25144`):** `int(body.get("clip_index") or 1)` silently coerces `0` to `1` and raises raw `ValueError` (HTTP 500) on malformed non-integer `clip_index`; parse safely (`1` when omitted/`None`/`""`, fail-fast `FilmsValidationError("INVALID_CLIP_INDEX", ..., status_code=400)` if `< 1` or boolean/non-int, while allowing any `>= 1` including `25`, `40`, `105`).
   - **Verify adjacent routes (already delegating to Part 1 unlimited validators):**
     - `POST /api/channels/<cid>/reroll-clip` (`L25513–L25608`) passes full `body` dict directly to `reroll_single_clip()` — no `24`-clip cap in handler (`L25542` uses `len(draft_obj["clips"])`).
     - `POST /api/channels/<cid>/episodes/publish` (`L25610–L25621`) passes `manifest_obj` directly to `ChannelGCSStore.publish_episode_manifest()` — unlimited `1..N` clips & chains already supported.
     - `POST /api/channels/<cid>/colab/launch` (`L25844–L25890`) & `POST /api/channels/<cid>/batch/enqueue` (`L25915–L26000`) — no `24`-clip or `1440f` caps.

### 4.2 Embedded JS Continuation Grid, Preset Math & Exact Precision Fixes (`platodoom/films.py`)
1. **Replace `KC_CHAIN_CONTINUATION` & Remove `KC_MAX_CHAIN_RUN_FRAMES` (`L10343–L10356`):**
   - Replace old `22 / {119, 238, 340}` map (`L10349–L10353`) with exact Choice A `39f`/`51m` constants & 6-key preset map:
     - `KC_CONTINUATION_OVERLAP_FRAMES = 39`
     - `KC_VALID_CHAIN_EXTENSION_FRAMES = [102, 153, 204, 255, 306]`
     - `KC_CHAIN_CONTINUATION`:
       - `124`: `{ overlap_frames: 39, extension_frames: 102, window_frames: 141, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
       - `243`: `{ overlap_frames: 39, extension_frames: 204, window_frames: 243, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
       - `362`: `{ overlap_frames: 39, extension_frames: 306, window_frames: 345, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5 }`
   - Add transparent chained labels to `KC_CUSTOM_FRAME_PRESETS` (`L10343–L10347`) or helper `kcCustomFrameOptionLabel(frames, chained)`:
     - Unchained: `5s (124f)`, `10s (243f)`, `15s (362f)`
     - Chained: `5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)` (clearly contains `5s (4.25s chained` / `10s (8.50s chained` / `15s (12.75s chained` and exact extension frames).
   - **Remove `KC_MAX_CHAIN_RUN_FRAMES = 1440`** (`L10355`) and dead cap helpers `kcComputeTrailingChainFrames` (`L10471–L10485`) and `kcComputeChainRunFramesIfEnabled` (`L10487–L10507`).
2. **Update `kcResolveContinuation`, `kcVisibleFramesForClip`, `kcVisibleDurationForClip`, `kcWindowDurationForClip` (`L10376–L10405`):**
   - Accept optional 3rd param `existingCont = null` so valid optional `51m` extensions (`153f`/`255f`) with `overlap_frames === 39` are preserved rather than overwritten, and always return all 6 canonical keys (`overlap_frames`, `extension_frames`, `window_frames`, `overlap_video_tokens`, `overlap_audio_tokens`, `seam_video_holdback_frames`).
   - Pass `clip.continuation` through callers (`reindexKcDraftClips`, `renderKcDraft`, `checkRef2vaTechnicalGuards`, `kcClampMiddleFramesForClip`, `rerollKcClip`).
3. **Fix `kcDefaultMiddleSec` (`L10407–L10421`) — Exact Parity with `platodoom/channels.py:1101`:**
   - Old hardcoded chained defaults (`2.5 / 5.0 / 7.0`) are STALE for `4.25s / 8.50s / 12.75s`!
   - Update chained defaults to match Python `default_middle_keyframe_sec()` identically:
     - `124` chained (`4.25s`) → `2.0`
     - `243` chained (`8.50s`) → `4.0`
     - `362` chained (`12.75s`) → `6.5`
     - Optional `153f` (`6.38s`) → `3.0`; `255f` (`10.62s`) → `5.5` (derived via `Math.round((vis / 2.0) * 2.0) / 2.0` clamped to `[0.5, vis - 0.5]`).
4. **CRITICAL Numeric Rounding Fix #1 — `Middle Frame` Upper Bound (`.toFixed(1)` → `.toFixed(2)`):**
   - **Empirically Verified V8 Bug:** In Node/Chromium, `(4.25 - 0.5).toFixed(1) === "3.8"` (exceeds Python strict max `3.75`!) and `(12.75 - 0.5).toFixed(1) === "12.3"` (exceeds Python strict max `12.25`!). Submitting either clamped value triggers `HTTP 400 INVALID_KEYFRAME_TIMESTAMP`!
   - **Exact 5 locations to fix:**
     - `kcClampMiddleFramesForClip` (`L10511`, `L10520`)
     - `renderCustomClipComposer` (`L11174`, `L11260`, `L11269`, `L11272`)
     - `renderKcDraft` (`L15149`, `L15213`, `L15221`, `L15224`)
   - Use `.toFixed(2)` for `maxMid` and clamped values (`3.75`, `8.00`, `12.25`, `5.88`, `10.12`, unchained `4.50`, `9.62`, `14.58`), and set `kfInp.step = "0.25"` (or `"any"` / `"0.05"` so HTML5 native validation accepts `3.75` and `12.25` as well as `0.5` increments).
5. **CRITICAL Numeric Rounding Fix #2 — Chained `[Shot N]` Lower Cut Bound (`.toFixed(2)` → `.toFixed(3)`):**
   - **Empirically Verified V8 Bug:** In `checkRef2vaTechnicalGuards` (`L14262–L14315`), `(39 / 24.0 + 0.5).toFixed(2) === "2.13"`, which falsely rejects `[Shot 2] At 00:02.125` even though `platodoom/channels.py:1414` uses `round(39/24 + 0.5, 3) = 2.125` and accepts `00:02.125`!
   - **Required Edit (`L14262–L14305`):**
     - Update comment `L14263` from `1.42s` to `2.125s`.
     - Fallback overlap `L14270`: `Number(clipCont.overlap_frames || 39)` (not `22`).
     - Compute `const minCutSec = isChainedClip ? Number(((ovFrames / 24.0) + 0.5).toFixed(3)) : 0.5;` (`2.125` exact).
     - Format early-cut error message with `minCutSec.toFixed(3)` when chained (`2.125s`) and `minCutSec.toFixed(2)` when unchained (`0.50s`).
     - Pass `clip && clip.continuation` into `kcResolveContinuation` and `kcWindowDurationForClip` so chained bounds `[2.125s, 5.38s|7.50s|9.62s|11.75s|13.88s]` match Python identically.

### 4.3 Removal of ALL `24`-Clip & `60s`/`1,440f` Chain Caps + Transparent Chained UI Labels (`platodoom/films.py`)
Every single site audited across `platodoom/films.py`:
- **HTML copy & tooltips:**
  - `L6494` (`#chEpisodeModeToggle`): `Custom Clip Builder (1&ndash;24 Clips)` → `Custom Clip Builder (Unlimited Clips)`
  - `L6498` (`#chEpisodeModeToggle` hint): `1&ndash;24 independent clips` → `unlimited independent or chained clips`
  - `L6801` (`#kcBuilderModeCustomBtn`): `Custom Clip Builder (1&ndash;24 Clips)` → `Custom Clip Builder` (or `Custom Clip Builder (Unlimited)`)
  - `L6875` (`#ccChainLabel` `title`): `22-frame latent tail (max 60s / 1,440f continuous chain run)` → `39-frame latent tail (unlimited continuous relay chain; net +4.25s / +8.50s / +12.75s)`
  - `L7002–L7003` (`#kcClipList` initial empty state) & `L14803` (`renderKcDraft` empty state): remove `1&ndash;24` cap wording (`Compile or Author a Ref2VA Episode` / `author unlimited independent or chained clips`).
  - `L7903` (`#newChannelModal` Ref2VA description): `1&ndash;24 clip Custom Builder` → `Unlimited Custom Clip Builder`.
- **Mode pill formatting (remove `/24 Clips`):**
  - `L11093` (`setKcBuilderMode`), `L11616` (`reindexKcDraftClips`), `L12018` (`updateKcComposerButtons`):
    - Change `` `Custom Clip Builder · ${cnt}/24 Clips` `` → `` `Custom Clip Builder · ${cnt} ${cnt === 1 ? "Clip" : "Clips"}` `` (e.g., `Custom Clip Builder · 37 Clips`).
- **Composer (`renderCustomClipComposer` `L11118–L11578` & `compileAndAddCustomClip` `L11717–L11880`):**
  - Remove `trailingChainFrames`, `nextExtFrames`, `chainWouldExceedCap`, `chainDisabled`, `"Chain limit 60s reached — leave OFF for a fresh cut"` (`L11141–L11168`). Keep ONLY `isFirstClip` gating (Clip #1 hides/disables Chain toggle; Clip #2..N ALWAYS allows toggling Chain ON with zero cap).
  - **Transparent chained duration labels on `#ccFramesSelect` (`L6866–L6870`):** Dynamically update `<option>` labels inside `renderCustomClipComposer()` whenever `Boolean(cc.chainFromPrevious)` is ON (`5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)`) vs OFF (`5s (124f)`, `10s (243f)`, `15s (362f)`), while keeping `<option value>` strictly `"124"`, `"243"`, `"362"`.
  - Remove `atMaxClips = curDraftLen >= 24` and `"Max 24 Clips Reached"` (`L11570–L11574`).
  - Remove `if (existingClips.length >= 24)` alert guard (`L11730–L11732`).
  - Remove `chain_run_prior_frames` from `/clips/compile` request body (`L11766`).
- **Draft Reindex & Card Rendering (`reindexKcDraftClips` `L11579`, `renderKcDraft` `L14788`):**
  - `reindexKcDraftClips` (`L11579–L11618`): Remove `curChainRunFrames + cont.extension_frames > KC_MAX_CHAIN_RUN_FRAMES` reset branch (`L11598–L11604`). Preserve Clip #1 reset (`idx === 0` → `chain_from_previous = false`, `continuation = null`), propagate `curChainRootSeed` across unlimited contiguous chained followers (`2..N`), and handle `clip_id` cleanly (`String(idx + 1).padStart(2, "0")` produces `clip_01..clip_99`, `clip_100`, `clip_105`).
  - `renderKcDraft` (`L14788–L15375`):
    - Update `#kcColabWallClockWarn` (`L14817–L14828`): replace stale `passWin <= 260` branch with exact FS-042 window tiers (`<= 124`, `<= 141`, `<= 243`, `<= 294`, else `<= 362`); format total runtime & multi-hour estimates cleanly (`Xh Ym` when `>= 60m`) and reference per-clip GCS relay checkpoints.
    - Update `#kcDraftEpisodeId` (`L14862`): display episode ID + live clip count & total visible runtime (e.g., `ep_... · 35 clips · 7m 28.6s (448.6s)`), using `totalSec` that is already computed at `L14842–L14860`.
    - Update per-clip `frameSel` (`L14937–L14954`): when `isCustomBuilderDraft && isChained`, display transparent chained labels (`5s (4.25s chained · 102f)`, `10s (8.50s chained · 204f)`, `15s (12.75s chained · 306f)`) — and if a clip carries an optional `153f` or `255f` extension, reflect its exact net duration transparently; when unchained, display `5s (124f)`, `10s (243f)`, `15s (362f)`.
    - Update `chainBadge.title` (`L14969`): replace `overlap=22f` / `22 + cVisFrames` with `overlap=39f` / `(clip.continuation && clip.continuation.overlap_frames) || 39` and `39 + cVisFrames`.
    - Update per-clip `clipChainCb` (`L15053–L15069`): remove `mergedIfOn` and `chainDisabled` (`KC_MAX_CHAIN_RUN_FRAMES`) completely; update tooltip to `39-frame latent tail (unlimited continuous relay chain; disables Start Frame on this clip)`.
    - Update `clip-card-foot` `specSpan` (`L15360`): when `isChained`, show transparent chained frames/window (`+${cVisFrames}f / ${cDur.toFixed(2)}s chained · ${cWinFrames}f win @ 24fps`).
    - In `rerollKcClip` (`L16235–L16246`): include `continuation: targetClip && targetClip.chain_from_previous ? (targetClip.continuation || undefined) : undefined` so optional `153f`/`255f` extensions survive UI re-rolls.

### 4.4 Responsive Container Scrolling for `30–100+` Clips (`platodoom/films.py` CSS + JS)
- **`.clip-list` (`L5133`) & `.clip-card` (`L5134`):**
  - Currently `.clip-list` has NO `max-height` or `overflow-y: auto` (35 clips ≈ 16,870px tall; 105 clips ≈ 50,610px tall, pushing `.approve-bar` tens of thousands of pixels off-screen).
  - **Required CSS Edit:** Set `.clip-list { display: flex; flex-direction: column; gap: 12px; max-height: min(72vh, 860px); overflow-y: auto; overscroll-behavior: contain; padding-right: 4px; }` AND add **`flex-shrink: 0;`** on `.clip-card` (CRITICAL: without `flex-shrink: 0`, flex-column squashes all cards vertically instead of scrolling!).
- **`.arc-strip` (`L5114`) & `.arc-seg` (`L5116`, `L14887–L14891`):**
  - Currently `seg.style.flex = "${cVisFrames} 1 0"; seg.style.minWidth = "0";` squashes 30–100+ clips into unreadable `~4px` slivers inside `.arc-strip`.
  - **Required CSS + JS Edit:** Ensure `.arc-strip` stays `overflow-x: auto; max-width: 100%;` and when `draft.clips.length > 8` (or always via `.arc-seg` `min-width: 96px; flex-shrink: 0;` / proportional `flex: ${cVisFrames} 0 auto; min-width: 96px; max-width: 220px;`), every timeline segment remains readable and horizontally scrollable with zero page-level horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`).

### 4.5 Existing Test Suite Impacts & Proven Local Harnesses
1. **Existing Test That MUST Be Updated (`tests/test_fs038_part1_compiler_and_studio.py`):**
   - `test_07_studio_js_syntax_and_runtime_mirror_parity` (`L1083–L1253`) directly extracts `_extract_const("KC_MAX_CHAIN_RUN_FRAMES")` (`L1127`) and tests the old FS-038 `22f` chained timecode bounds (`00:01.420` & `00:10.330` accepted, `00:10.500` rejected at `L1158–L1189`).
   - Part 2 MUST update `test_07_studio_js_syntax_and_runtime_mirror_parity` to assert `KC_MAX_CHAIN_RUN_FRAMES` is removed, `KC_CHAIN_CONTINUATION` uses the `39f`/`51m` grid (`{102, 204, 306}` / `{141, 243, 345}`), and chained 10s (`243f`, window `10.12s`) accepts `00:02.125` and `00:09.620` while rejecting `00:01.800` and `00:09.800`!
2. **Existing Regression Suites to Re-Run Green (Must Not Break):**
   - `tests/test_fs042_part1_relay_grid_and_caps.py`
   - `tests/test_fs038_part1_compiler_and_studio.py`
   - `tests/test_fs036_long_clips_keyframes_chaining.py`
   - `tests/test_fs034_studio_declutter_and_previews.py`
   - `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part2_prompt_compiler_api_and_ui.py`, `tests/test_fs041_part3_voice_studio_api_and_ui.py`
3. **Proven Local Test Harness Patterns to Reuse for New Part 2 Verification Suite:**
   - **Fake GCS + `FilmsLocalServer` HTTP harness:** `tests/test_fs034_studio_declutter_and_previews.py` (`_FS034GCSState`, `_start_fs034_gcs_server`, `FilmsLocalServer(port=0, gcs_store=gcs, ...)`, session bootstrap via `films_srv.launch_url`) and `tests/test_fs036_long_clips_keyframes_chaining.py` (`_seed_knightcore_store`, `_http_json`, CSRF + session cookie headers).
   - **V8 JS syntax + Node helper mirror harness:** `tests/test_fs038_part1_compiler_and_studio.py` (`node --check` + `node -e` extracted functions; Node `v24.9.0` verified locally).
   - **Live Headless Chromium Playwright E2E Harness (Environment Fact):**
     - `/opt/homebrew/bin/python3` does NOT have `playwright` installed; **`/opt/anaconda3/bin/python3`** HAS `playwright` (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and cached Chromium binaries exist at `/Users/diesel/Library/Caches/ms-playwright/chromium-1260` & `chromium_headless_shell-1260`.
     - Reuse `_launch_playwright_chromium(pw)` fallback pattern from `tests/test_fs039_part3_profile_ui_and_e2e.py` (`L440–L452`) against live loopback `FilmsLocalServer` (`films_srv.launch_url`) to verify end-to-end in real Chromium:
       1. Switching to `Channels Studio` → `Custom Clip Builder` (zero `1–24` / `/24 Clips` / `Max 24 Clips Reached` / `Chain limit 60s` text).
       2. Authoring `30+` clips (including a continuous `> 60s` / `>= 6`-clip chained run AND EC-12 mixed unchained + chained segments AND `105`-clip stress/draft load) via real UI clicks/HTTP `/clips/compile` → verifying `#kcModePill`, `#kcDraftEpisodeId` runtime summary, transparent chained duration labels (`5s (4.25s chained`, `10s (8.50s chained`, `15s (12.75s chained`), `Middle Frame` default/clamped bounds (`2.0/4.0/6.5`, max `3.75/8.00/12.25`), chained `[Shot N]` guard chips (`00:01.800` error, `00:02.125` OK, `00:13.880` OK, `00:14.100` error), reorder/delete Clip #1 auto-resetting `chain_from_previous` + root seed propagation, scrollable `#kcClipList` (`scrollHeight > clientHeight`, `.approve-bar` reachable) & horizontally scrollable `#kcArcStrip` with zero page horizontal overflow (`scrollWidth <= innerWidth`), zero console/page errors, and live `Publish to GCS` succeeding!
       3. Verifying untouched tabs (`Reference Library`, `Seed Bank Montage` `3..8` clip buttons, `Image Studio`, `Voice Studio`) remain intact with zero JS console errors.
