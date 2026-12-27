# Implementation Blueprint (Auto-Bridged Stage 2 for FS-042 Part 1 Run `20261227T014454-954-5kif`)

## FS-042 PART 1 OF 4 Governance, Exact Relay-Grid Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`). Apply first-principles mathematical precision, root-cause ownership, fail-fast execution (never silently shifting `22f -> 39f` over existing `[Shot N]` cut timestamps!), and linear-time validation (`<= 25 ms` for `50`-clip manifests).
- **STRICT PART 1 SCOPE ONLY (Part 2 `films.py` UI, Part 3 Colab Relay Engine & Part 4 Scalable FFmpeg Assembly Deferred):**
  - **IN SCOPE:**
    1. **Remove Arbitrary `24`-Clip & `1`-Minute (`1,440f`) Caps (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, `platodoom/films_colab.py` — §1, §2.2, §3.1, EC-01, EC-10):**
       - Remove the `<= 24` upper bound (`MAX_EPISODE_CLIPS = 24`) on episode `clip_count`, `clips[]` array validation, contiguous `clip_index == 1..clip_count`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reindex_custom_clips`, batch queue records, and `REROLL_CLIP` staging. Any positive integer `clip_count >= 1` (`25`, `40`, `105+`) MUST validate cleanly.
       - Keep `Seed Bank Montage` bounds (`SEED_BANK_MONTAGE_MIN_CLIPS = 3`, `SEED_BANK_MONTAGE_MAX_CLIPS = 8`, single-LLM-pass montage generation) strictly untouched.
       - Remove `MAX_CHAIN_RUN_FRAMES = 1440` (`60.0s`) and `CHAIN_RUN_DURATION_EXCEEDED` enforcement from `partition_episode_render_segments`, `validate_episode_manifest`, and all compiler/reindexing helpers. Continuous chains of any length (`10`, `30`, `60+` clips) MUST partition and validate cleanly.
       - Preserve MiniMax-H3's trained single-pass ceiling (`num_frames <= 362` unchained, `window_frames = 39 + extension_frames <= 362` chained -> fail fast `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
       - Preserve Clip #1 `INVALID_CHAIN_ON_FIRST_CLIP`, automatic unchaining when Clip #1 changes via reorder/delete, `CHAIN_START_FRAME_CONFLICT` (`chain_from_previous=True` incompatible with `frame_role='start_frame'`, compatible with `reference`/`middle_frame`/`end_frame`), and shared `C_start` seed + Auto camera style inheritance across `2..N` chained clips.
    2. **Exact Official Choice A `39f` / `51m` Relay Temporal Grid & Fail-Fast Guards (`platodoom/channels.py`, `platodoom/episode_compiler.py` — §2.1, §4.1, EC-02, EC-03):**
       - Upgrade `resolve_clip_continuation` and manifest continuation derivation so every chained clip produces:
         - `overlap_frames = 39` (`1.625s` exact, `12` video tokens, `65` audio tokens exact, `52,000` PCM samples @ 32 kHz exact)
         - `extension_frames` strictly in `{102, 153, 204, 255, 306}` (`51m` exact; canonical presets map `124 -> 102` [`4.25s` net], `243 -> 204` [`8.50s` net], `362 -> 306` [`12.75s` net]; optional manifest extensions `153` [`6.38s` net] & `255` [`10.62s` net])
         - `window_frames = 39 + extension_frames` (`141 | 192 | 243 | 294 | 345`, strictly `<= 362`)
         - `overlap_video_tokens = 12`, `overlap_audio_tokens = 65`, `seam_video_holdback_frames = 5`
         - `duration_sec`: exact visible duration rounded to 2 decimals (`visible_frames / 24.0`: `5.0`/`5.17`, `10.12`, `15.08` unchained; `4.25`, `6.38`, `8.50`, `10.62`, `12.75` chained).
       - **Fail-Fast Validation (EC-03):** Reject any newly authored/compiled chained clip supplying `overlap_frames != 39`, non-`51m` `extension_frames` (e.g., `119`, `238`, `340`), or `overlap + extension > 362` with `HTTP 400` (`INVALID_RELAY_CONTINUATION_GRID` / `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`). If an explicit legacy `overlap_frames == 22` manifest is validated without a completed checkpoint flag, fail fast with actionable **`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`** (never silently mutating `22f -> 39f` over existing timed cuts!).
       - Update checkpoint filename formatting in `partition_episode_render_segments` to use 2-digit zero-padding for `1..99` (`clip_01.mp4`, `chain_02_to_06.mp4`) and natural width for `>= 100` (`clip_100.mp4`, `chain_98_to_105.mp4`), strictly ordered by integer `clip_index` (EC-10, EC-12).
    3. **Overlap-Aligned Chained Prompting, `[Shot N]` Cut Validation & `Middle Frame` Bounds (`platodoom/channels.py`, `platodoom/episode_compiler.py` — §3.1 #3, EC-04, EC-05):**
       - Update `validate_detailed_description_shot_timecodes` so chained clips enforce **`overlap_sec + 0.50s <= t_k <= window_duration_sec - 0.50s`** (`2.125s <= t_k <= window_duration_sec - 0.50s` for `overlap_frames = 39`, i.e., `[2.13s, 5.38s|7.50s|9.62s|11.75s|13.88s]`), failing fast with `INVALID_SHOT_TIMECODE` for earlier (`e.g. 00:01.800`) or late (`e.g. 00:14.100` on `345f`) cuts while preserving `[0.50s, visible_duration_sec - 0.50s]` on unchained clips.
       - Update chained LLM compiler prompts in `platodoom/episode_compiler.py` to specify `00:00.000–00:01.625` (`frames 0..38`) as Clip `i-1`'s hidden latent tail guide, require `[Shot 1]` to continue smoothly out of Clip `i-1`'s ending pose/camera/lighting/space across `00:00.000–00:01.625`, guide `[Shot N]` cuts inside `[2.13s, window_duration_sec - 0.50s]`, and scale spoken dialogue pacing hints to net visible duration (`4.25s`, `8.50s`, `12.75s`).
       - Enforce pinned `Middle Frame` timestamps on chained clips strictly inside `[0.5s, ext_visible_duration_sec - 0.5s]` (corresponding on Colab to `frame_idx = 39 + round(keyframe_time_sec * 24) >= 51`).
    4. **Preserve PLATODOOM WORLD (`web_api.py` / `gemini_compiler.py`) Hard Cap (§1 #4, §2.2, EC-09):**
       - Confirm via automated tests that `POST /api/submissions/scene` and `gemini_compiler.py` continue hard-rejecting `clip_count > 1`, `chain_from_previous: true` (`PUBLIC_CHAINING_NOT_SUPPORTED`), and `num_frames > 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py` (Part 2), ANY `notebooks/*.ipynb` (Parts 3 & 4), `platodoom/watermark.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `platodoom/visual_styles.py`, `platodoom/bundle.py`, `bin/`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..041*.mts`, `.sandcastle/scan-plan-implement-fs042-part{2,3,4}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest verification suites.
- **Runtime Verification Hygiene:** Write and execute comprehensive `tests/test_fs042_part1_relay_grid_and_caps.py` verifying: (1) `25`, `40`, and `105`-clip episode manifests (including `10`-clip `> 2 min` and `30`-clip `> 6 min` continuous chains, plus mixed multi-chain/unchained episodes EC-12) validate and partition in `<= 25 ms` (50-clip manifest benchmark) with zero `MAX_EPISODE_CLIPS` or `CHAIN_RUN_DURATION_EXCEEDED` errors; (2) exact `39f` / `51m` continuation math (`overlap_frames=39`, `overlap_video_tokens=12`, `overlap_audio_tokens=65`, `seam_video_holdback_frames=5`, `{102, 153, 204, 255, 306}` -> `{141, 192, 243, 294, 345} <= 362`) and fail-fast rejections (`INVALID_RELAY_CONTINUATION_GRID`, `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`, `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`); (3) chained `[Shot N]` timecodes (`< 2.125s` and `> window_dur - 0.50s` fail with `INVALID_SHOT_TIMECODE`; valid cuts inside `[2.125s, window_dur - 0.50s]` pass) and `Middle Frame` bounds `[0.5s, ext_vis_dur - 0.5s]`; (4) Clip #1 `INVALID_CHAIN_ON_FIRST_CLIP`, `CHAIN_START_FRAME_CONFLICT`, shared `C_start` seed & Auto camera inheritance across long chains; (5) natural-width checkpoint names for `>= 100` clips; (6) `batch_queue.py` + `films_colab.py` handling `105`-clip episodes and `REROLL_CLIP = 75`; (7) PLATODOOM WORLD (`web_api.py`, `gemini_compiler.py`) still hard-rejecting `clip_count > 1`, `chain_from_previous=True`, and `num_frames > 362` and `Seed Bank Montage` bounds intact; AND update only superseded domain-level assertions in `tests/test_fs036_long_clips_keyframes_chaining.py` & `tests/test_fs038_part1_compiler_and_studio.py` (leaving notebook tests untouched for Part 3) while passing `test_fs038_part1_compiler_and_studio.py`, `test_fs035_social_full_parity.py`, `test_web_api.py`, `test_fs031_per_clip_dialogue_controls.py`, and `test_batch_storage_and_compiler.py`.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_042.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T014454-954-5kif/refined-specification.md`, `wayfinder/20261227T014454-954-5kif/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T014454-954-5kif/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-042 Part 1 of 4

**Run ID:** `20261227T014454-954-5kif`  
**Author:** `architecture-planner` (sole active Stage 2 planner)  
**Target Downstream Owner:** `architecture-implementer` (sole Stage 3 implementer, single worktree)  
**Specification Reference:** `functional_specification_042.md` (§1, §2.1–§2.2, §3.1 [domain/validators/compilers/queue], §4.1, §4.2 [checkpoint naming helpers], §5 [local budgets], EC-01..EC-05, EC-09..EC-10, EC-12, §7 #1 [local domain assertions])  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Public TikTok-Style Website}`

---

## 1. Executive Architectural Mandate, First-Principles Math & Scope Boundaries

### 1.1 Part 1 Architectural Ownership vs. Strictly Deferred Surfaces
Part 1 establishes the authoritative Python domain engine, mathematical temporal grid, fail-fast validators, Ref2VA prompt compilers, checkpoint naming/sorting primitives, and queue/staging compatibility for **Unlimited Variable-Length MiniMax-H3 Chaining (Choice A Latent-Space Relay Race)** and **Removal of Arbitrary `24`-Clip & `1`-Minute (`1,440f`) Caps** — without touching deferred UI or Colab notebook files.

| Scope Class | Modules / Files | Architectural Responsibility |
|---|---|---|
| **MODIFY (Core Domain Engine)** | `platodoom/channels.py` | Remove `MAX_EPISODE_CLIPS` (`24`) and `MAX_CHAIN_RUN_FRAMES` (`1440`); lock Choice A `39f`/`51m` relay grid constants & 6-key `continuation` resolution; enforce fail-fast error precedence (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` -> `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` -> `INVALID_RELAY_CONTINUATION_GRID`); fix exact `2.125s` chained shot-cut lower bound (banker's-rounding bug); add pure `>= 100` checkpoint naming/sorting & keyframe frame-index helpers; uncap `validate_episode_manifest`, `partition_episode_render_segments`, and `channel.json` (`max_clips: None`); fix `list_episodes` `\d{2,}` + integer sorting; keep `Seed Bank Montage` `default_clip_count` bounded to `1..8`. |
| **MODIFY (Compilers & Schemas)** | `platodoom/episode_compiler.py` | Remove `MAX_EPISODE_CLIPS` / `MAX_CHAIN_RUN_FRAMES` imports, JSON schema `maximum`/`maxItems` caps, `compile_single_custom_clip` `clip_index` clamp & `CHAIN_RUN_DURATION_EXCEEDED` guard, `reindex_custom_clips` `1440f` auto-reset, and `compile_verbatim_episode` / `compile_episode_prompts` `> 24` rejections; update `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` & continuity/reroll prompt builders to `00:00.000–00:01.625` (`39f`) and exact `00:02.125`; scale `_dialogue_word_pacing_hint` across `{102, 153, 204, 255, 306}`f; preserve optional `51m` `continuation` across single-clip compile, verbatim batch hydration, re-roll, and reindex; preserve `chain_run_prior_frames` kwarg as a backward-compatible no-op for untouched `platodoom/films.py:25134`. |
| **VERIFIED ZERO-EDIT (Contract-Tested)** | `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/config.py` | Verified zero `<= 24` caps (`clip_count = max(1, int(...))`, unbounded integer-sorted `completed_clips`, continuous `60s`/`900s` `BatchLeaseHeartbeat`, unbounded `reroll_clip = max(0, int(...))`). Covered by new `105`-clip / `REROLL_CLIP = 75` contract tests in Part 1. |
| **READ-ONLY PROTECTED (Regression-Tested)** | `platodoom/web_api.py`, `platodoom/gemini_compiler.py` | Verified locked to `{Public TikTok-Style Website}` single-clip `<= 15s` (`clip_count == 1`, `chain_from_previous == False`, `PUBLIC_CHAINING_NOT_SUPPORTED`, `num_frames in {124, 243, 362}`). Zero edits; covered by regression tests. |
| **STRICTLY DEFERRED (DO NOT EDIT)** | `platodoom/films.py` *(Part 2)*; all `notebooks/*.ipynb` *(Parts 3 & 4)*; `platodoom/watermark.py`, `voice_studio.py`, `image_studio.py`, `visual_styles.py`, `bundle.py`, `character_swap.py`, `bin/`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/*` | Read-only audited to verify cross-part compatibility (zero broken imports, `films.py:25134` `chain_run_prior_frames` kwarg preserved, `test_fs038_part1_compiler_and_studio.py::test_07` JS parity and `test_fs036::TestFS036ColabNotebooksAndLiveFFmpegStitcher` stay 100% green). |
| **TESTS (Create + Surgical Domain Updates)** | **CREATE** `tests/test_fs042_part1_relay_grid_and_caps.py`; **UPDATE DOMAIN-ONLY** in `tests/test_fs036_long_clips_keyframes_chaining.py` & `tests/test_fs038_part1_compiler_and_studio.py` | Exhaustively prove all Part 1 `{correct required outputs}`, edge cases (`EC-01..EC-05`, `EC-09`, `EC-10`, `EC-12`), `<= 25 ms` 50-clip validation budget, and zero regressions across existing FS-030..038 suites. |

### 1.2 First-Principles Mathematical Model & Precision Proof
All Part 1 constants and validators derive deterministically from MiniMax-H3's `17k + 5` video VAE grid (`24 FPS`, `5k + 2` video tokens), BigVGAN `40 Hz` stereo audio VAE (`800` PCM samples/token at `32 kHz`), and `lcm(17, 3) = 51`-frame A/V alignment:

1. **Exact Overlap Baton (`overlap_frames = 39`):**
   - `overlap_sec = 39 / 24.0 = 1.625` (exact dyadic fraction `13/8` in IEEE-754 float64 — zero representation error).
   - `overlap_video_tokens = 12` (`(39 - 5) / 17 = 2 -> 5*2 + 2 = 12`).
   - `overlap_audio_tokens = 39 * 40 / 24 = 65` exact (`65 * 800 = 52,000` PCM samples @ 32 kHz exact). For **any** integer preceding clip length `N >= 39` (including `362f` where `362 % 3 == 2`), `round(N * 5/3) - round((N - 39) * 5/3) == 65` identically, permanently eliminating the FS-036 `36` vs `37` audio-token crash (`EC-02`).
   - `seam_video_holdback_frames = 5` (matching `MiniMaxH3VideoVAE.decode_temporal` 5-frame linear chunk crossfade).
2. **Exact `51m` Extension Grid (`VALID_CHAIN_EXTENSION_FRAMES = (102, 153, 204, 255, 306)`):**
   Every valid `extension_frames = 51 * m` (`m in {2, 3, 4, 5, 6}`) satisfies `window_frames = 39 + 51m <= 345 <= 362`, adds exactly `85m` audio tokens (`68,000 * m` PCM samples @ 32 kHz; `0.000 ms` cumulative drift over `1..∞` clips), and yields exact 2-decimal `clip_duration_for_frames` values under Python's `round(n / 24.0, 2)`:

| Canonical Preset (`num_frames`) | `m` | `extension_frames` | `window_frames` (`39 + ext`) | Visible Duration (`round(ext/24, 2)`) | Window Duration (`round(win/24, 2)`) | Default `middle_frame` (`0.5s` grid) | Chained `Middle Frame` Bounds `[0.5, vis - 0.5]` | Valid `[Shot N]` Cut Window `[2.125s, win - 0.50s]` |
|---|---:|---:|---:|---:|---:|---:|---|---|
| **`124` (`5s`)** | `2` | **`102`** | **`141`** | **`4.25s`** | **`5.88s`** | **`2.0s`** (`frame 87`) | `[0.50s, 3.75s]` (`frames 51..129`) | **`[2.125s, 5.38s]`** |
| *(Optional manifest)* | `3` | **`153`** | **`192`** | **`6.38s`** | **`8.00s`** | **`3.0s`** (`frame 111`) | `[0.50s, 5.88s]` (`frames 51..180`) | **`[2.125s, 7.50s]`** |
| **`243` (`10s`)** | `4` | **`204`** | **`243`** | **`8.50s`** | **`10.12s`** | **`4.0s`** (`frame 135`) | `[0.50s, 8.00s]` (`frames 51..231`) | **`[2.125s, 9.62s]`** |
| *(Optional manifest)* | `5` | **`255`** | **`294`** | **`10.62s`** | **`12.25s`** | **`5.5s`** (`frame 171`) | `[0.50s, 10.12s]` (`frames 51..282`) | **`[2.125s, 11.75s]`** |
| **`362` (`15s`)** | `6` | **`306`** | **`345`** | **`12.75s`** | **`14.38s`** | **`6.5s`** (`frame 195`) | `[0.50s, 12.25s]` (`frames 51..333`) | **`[2.125s, 13.88s]`** |
| *(Invalid overflow)* | `7` | `357` | `396 > 362` | — | — | — | — | **Fail fast: `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`** |

3. **Critical Python Banker's-Rounding Defect on `2.125` (MUST FIX in 4 Locations):**
   - `39 / 24.0 + 0.50 == 2.125` exact. Calling `round(2.125, 2)` in Python 3 evaluates to **`2.12`** (round-half-to-even), which would erroneously accept `00:02.120` in violation of FS-042 §3.1 #3 & EC-04 (`< 2.125s` MUST fail with `INVALID_SHOT_TIMECODE`) and emit `"00:02.120"` into LLM prompts!
   - **Mandatory Fix:** Compute `min_cut_sec = round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 3)` (`2.125`) and format chained diagnostics/prompts with `:.3f` (`2.125s` / `00:02.125`) in all 4 locations:
     1. `platodoom/channels.py:1246` (`validate_detailed_description_shot_timecodes`)
     2. `platodoom/episode_compiler.py:1435` (`_format_previous_clip_continuity_block`)
     3. `platodoom/episode_compiler.py:2116` (`_build_reroll_compiler_prompt`)
     4. `platodoom/episode_compiler.py:4970` (`compile_single_custom_clip`)
4. **Algorithmic Complexity Budget (`<= 25 ms` for `50`-Clip Manifests):**
   - `validate_episode_manifest` and `partition_episode_render_segments` execute strictly in **`O(N)` linear time** over `N = clip_count` with `O(1)` continuation lookups, `O(R)` (`R <= 9`) reference checks, and `O(S)` shot-timecode checks per clip — zero `O(N²)` scans. Baseline `24`-clip validation runs in `~3–6 ms`; `50`-clip validation executes in `~6–12 ms` (`< 25 ms` budget), and `105`-clip validation executes in `~15–25 ms`.

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 End-to-End Live Call Graph & Subsystem Integration

```mermaid
flowchart TD
    subgraph Studio["Local Studio HTTP Server (platodoom/films.py — UNTOUCHED in Part 1)"]
        EP_COMPILE["POST /api/channels/&lt;cid&gt;/clips/compile"]
        EP_REROLL["POST /api/channels/&lt;cid&gt;/reroll-clip"]
        EP_PUB["POST /api/channels/&lt;cid&gt;/episodes/publish"]
        EP_LIST["GET /api/channels/&lt;cid&gt;/episodes"]
        CH_PREFS["PATCH /api/channels/&lt;cid&gt;/settings"]
    end

    subgraph PublicWeb["PLATODOOM WORLD (READ-ONLY PROTECTED)"]
        WEB_SUB["POST /api/submissions/scene (web_api.py)"]
        GEM_COMP["compile_website_scene_submission (gemini_compiler.py)"]
    end

    subgraph Compiler["Prompt & Clip Compilers (platodoom/episode_compiler.py — MODIFY)"]
        CSC["compile_single_custom_clip\n(unlimited clip_index, no 1440f cap,\n39f/51m continuation, 2.125s prompt)"]
        REROLL["reroll_single_clip\n(unlimited target_idx, preserves 51m cont,\nshared root seed propagation)"]
        REINDEX["reindex_custom_clips\n(Clip #1 reset only; unlimited chain,\nroot seed sync across 2..N)"]
        BATCH_C["compile_verbatim_episode &amp;\ncompile_episode_prompts\n(clip_count &gt;= 1, unlimited)"]
        HYDRATE["_validate_and_hydrate_compiled_clips\n(supports chained custom_clip_builder)"]
    end

    subgraph Domain["Authoritative Domain Engine (platodoom/channels.py — MODIFY)"]
        GRID["resolve_clip_continuation\n(39f/51m, 6-key dict, precedence:\n&gt;362f -&gt; 22f legacy -&gt; grid)"]
        ROLES["validate_clip_frame_roles &amp;\ndefault_middle_keyframe_sec\n(39f msg, [0.5, ext_vis - 0.5])"]
        SHOTS["validate_detailed_description_shot_timecodes\n(exact [2.125s, win - 0.50s])"]
        PART["partition_episode_render_segments\n(unlimited chains; 01..99 &amp; 100+ names)"]
        VAL_MAN["validate_episode_manifest\n(clip_count &gt;= 1, contiguous 1..N,\nsegment partition, root seed sync)"]
        CKPT_HELP["Checkpoint Naming &amp; Integer Sort Helpers\n(clip_01..105, chain_98_to_105, relay/*)"]
        PREFS["get/save_channel_preferences (1..8)\n&amp; build_default_channel_manifest (max_clips=None)"]
        STORE["ChannelGCSStore &amp; ChannelDriveStore\n(publish_episode_manifest, list_episodes,\nread_or_init_channel_manifest)"]
    end

    subgraph QueueColab["Queue &amp; Notebook Staging (VERIFIED ZERO-EDIT)"]
        BQ["batch_queue.py\n(enqueue_studio_episode_job, BatchLeaseHeartbeat,\nunbounded clip_count &amp; completed_clips)"]
        FC["films_colab.py\n(stage_episode_colab_notebook,\nunbounded REROLL_CLIP, _align_manifest)"]
    end

    EP_COMPILE --> CSC
    EP_REROLL --> REROLL
    EP_PUB --> STORE
    EP_LIST --> STORE
    CH_PREFS --> PREFS

    CSC --> GRID
    CSC --> ROLES
    CSC --> SHOTS
    REROLL --> VAL_MAN
    REROLL --> GRID
    REROLL --> ROLES
    REINDEX --> GRID
    BATCH_C --> HYDRATE
    HYDRATE --> GRID
    HYDRATE --> ROLES
    HYDRATE --> VAL_MAN

    VAL_MAN --> GRID
    VAL_MAN --> ROLES
    VAL_MAN --> SHOTS
    VAL_MAN --> PART
    PART --> GRID
    PART --> CKPT_HELP
    STORE --> VAL_MAN
    STORE --> CKPT_HELP
    STORE --> BQ
    STORE --> FC

    WEB_SUB -->|"hard lock: clip_count=1, chain=False\n(PUBLIC_CHAINING_NOT_SUPPORTED)"| GEM_COMP
    GEM_COMP -->|"validate_clip_num_frames &lt;= 362"| VAL_MAN
```

### 2.2 State-Transition & Dataflow Invariants

1. **Single-Clip Compilation (`compile_single_custom_clip`):**
   - **Pre-LLM Fail-Fast Gates (ordered):**
     1. Parse `c_idx = max(1, int(clip_index or 1))` (no `<= 24` clamp).
     2. Validate `c_frames` via `validate_clip_num_frames(..., allowed_frames=CANONICAL_CLIP_NUM_FRAMES if strict_canonical_frames else VALID_CLIP_NUM_FRAMES)` -> `> 362` raises `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
     3. Reject `c_idx == 1 and is_chained` -> `INVALID_CHAIN_ON_FIRST_CLIP`.
     4. Resolve `c_continuation = resolve_clip_continuation(c_frames, chain_from_previous=is_chained, raw_continuation=continuation)` -> returns `None` (unchained) or validated 6-key dict (chained), failing fast on `> 362f` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), legacy `22f` (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`), or non-`39f`/`51m` (`INVALID_RELAY_CONTINUATION_GRID`).
     5. Ignore `chain_run_prior_frames` (kept as no-op kwarg for `platodoom/films.py:25134`; zero `CHAIN_RUN_DURATION_EXCEEDED` error).
     6. Validate reference caps (`<= 9` visual, `<= 3` voice, `<= 12` mixed) and per-image bridging roles (`validate_clip_frame_roles` with `visible_duration_sec=c_dur`, `continuation=c_continuation`: rejects `chain_from_previous + start_frame` with `CHAIN_START_FRAME_CONFLICT` citing `"39-frame latent tail"`, enforces `middle_frame` in `[0.5, ext_vis_dur - 0.5]`).
   - **Seed & Camera Inheritance:** Unchanged FS-038 contract — chained clips inherit `previous_clip["seed"]` (unless explicit positive `seed` supplied) and inherit `previous_clip`'s camera style when `camera_style_id` is `None`/`"auto"`, or emit a smooth `Camera Transition Directive` (`>= 00:02.125`) when explicitly changed.
   - **Prompt Assembly & Validation:** Overlap continuity block specifies `00:00.000–00:01.625` (`39f`) and cut window `[00:02.125, max_cut_sec]`; dialogue pacing scales to `c_continuation["extension_frames"]`; `format_ref2va_prompt` + `validate_ref2va_prompt` + `validate_detailed_description_shot_timecodes` enforce `[2.125s, window_duration_sec - 0.50s]`.
   - **Verbatim Fast Path:** Zero LLM calls, `<= 200 ms`, returns normalized `clip` with 6-key `continuation` and exact `duration_sec`.

2. **Reordering & Deletion (`reindex_custom_clips`):**
   - Iterates `1..N` with zero upper cap (`N` can be `25`, `40`, `105+`).
   - Position `1` always resets `chain_from_previous = False`, `continuation = None`, `duration_sec = clip_duration_for_frames(c_frames)` and starts `cur_chain_root_seed`.
   - Positions `2..N` with `chain_from_previous == True`: resolve continuation via `resolve_clip_continuation(c_frames, chain_from_previous=True, raw_continuation=clip_copy.get("continuation"))` (preserving valid optional `153f`/`255f` extensions and failing fast on explicit legacy `22f` rather than silently mutating), set `duration_sec = clip_duration_for_frames(cont["extension_frames"])`, propagate `cur_chain_root_seed`, and **never** auto-reset due to cumulative frame count.

3. **Single-Clip Re-Roll (`reroll_single_clip`):**
   - Validates incoming `draft` via `validate_episode_manifest(..., strict_profile=True)` (supports any `clip_count >= 1`, including `target_idx = 75` in a `105`-clip episode).
   - Resolves `raw_cont` from explicit `request.get("continuation")` (if provided), else preserves `existing_clip.get("continuation")` when `target_chained` and `num_frames` is unchanged, else `None` (canonical preset).
   - Passes `continuation` through `validate_clip_frame_roles`, `_build_reroll_compiler_prompt`, and `_build_dialogue_instructions`; updates `clips[target_idx - 1]`; if unchained chain root, propagates new seed across all contiguous chained followers (`target_idx + 1 .. end_of_run`); re-validates full manifest via `validate_episode_manifest`.

4. **Manifest Validation, Segment Partitioning & Episode Storage (`validate_episode_manifest`, `partition_episode_render_segments`, `ChannelGCSStore`):**
   - Accepts any integer `clip_count >= 1` (`1`, `25`, `40`, `105+`) with strictly contiguous `clip_index == 1..clip_count`.
   - Validates every clip's `continuation` (strictly passing any non-`None` `raw_clip.get("continuation")` — never silently discarding non-Mapping values!), `duration_sec` tolerance (`abs(c_dur - expected_c_dur) <= 0.35`), frame roles (`Middle Frame` bounds `[0.5, ext_vis_dur - 0.5]`), and Ref2VA `[Shot N]` cut bounds (`[2.125s, window_duration_sec - 0.50s]`).
   - Partitions ordered clips into `single` (`clip_<tok>.mp4`) and maximal `chain` (`chain_<start_tok>_to_<end_tok>.mp4`) segments with zero chain-frame ceiling and natural-width tokens for `>= 100` (`01..99`, `100`, `105`).
   - Synchronizes shared `cur_root_seed` across every contiguous chained run (`2..N`).
   - `ChannelGCSStore.list_episodes` & `ChannelDriveStore.list_episodes` discover single-clip and chain-segment checkpoints for `1..99` and `>= 100`, ignore `relay/*` and `draft_relay/*` subfolders (`"/" in fname`), sort strictly by integer `(start_clip_index, end_clip_index)`, and compute accurate `rendered_clip_count`.

5. **Protected Surfaces (Zero Regression Guarantee):**
   - **PLATODOOM WORLD (`web_api.py`, `gemini_compiler.py`):** Enforces `PUBLIC_CHAINING_NOT_SUPPORTED` (`400`) for `chain_from_previous: true` or `len(clips) > 1`, enforces `CANONICAL_CLIP_NUM_FRAMES` (`<= 362f` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), and hard-codes `clip_count = 1`, `chain_from_previous = False` BEFORE calling `validate_episode_manifest`. Uncapping `validate_episode_manifest` therefore cannot weaken public website enforcement.
   - **Seed Bank Montage (`channels.py`, `episode_compiler.py`):** Keeps `SEED_BANK_MONTAGE_MIN_CLIPS = 3`, `SEED_BANK_MONTAGE_MAX_CLIPS = 8`, `DEFAULT_EPISODE_CLIPS = 6`, and `LEGACY_MONTAGE_CLIP_NUM_FRAMES = (56, 73, 90, 107, 124)`; `get_channel_preferences` and `save_channel_preferences` bound `default_clip_count` cleanly to `MIN_EPISODE_CLIPS..SEED_BANK_MONTAGE_MAX_CLIPS` (`1..8`).

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Module A (`MODIFY`): `platodoom/channels.py`

#### A.1 Constants (Lines `83–115`)
- **REMOVE completely** (verified zero imports outside `episode_compiler.py` and updated `test_fs036`):
  - `MAX_EPISODE_CLIPS` *(was `24`)*
  - `MAX_CHAIN_RUN_FRAMES` *(was `1440`)*
- **KEEP unchanged:**
  - `MIN_EPISODE_CLIPS: int = 1`
  - `DEFAULT_EPISODE_CLIPS: int = 6`
  - `SEED_BANK_MONTAGE_MIN_CLIPS: int = 3`
  - `SEED_BANK_MONTAGE_MAX_CLIPS: int = 8`
  - `CANONICAL_CLIP_NUM_FRAMES: Tuple[int, ...] = (124, 243, 362)`
  - `LEGACY_MONTAGE_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124)`
  - `VALID_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124, 243, 362)`
  - `MAX_CLIP_NUM_FRAMES: int = 362`
  - `CLIP_FPS: int = 24`, `KEYFRAME_EDGE_MARGIN_SEC: float = 0.5`, `SHOT_END_MIN_REMAINING_SEC: float = 0.5`
- **UPDATE / ADD exact Choice A relay constants:**
  - `CONTINUATION_OVERLAP_FRAMES: int = 39` *(updated from `22`)*
  - `LEGACY_CONTINUATION_OVERLAP_FRAMES: int = 22` *(for deterministic `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` detection)*
  - `CONTINUATION_OVERLAP_VIDEO_TOKENS: int = 12`
  - `CONTINUATION_OVERLAP_AUDIO_TOKENS: int = 65`
  - `CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES: int = 5`
  - `CONTINUATION_EXTENSION_STRIDE_FRAMES: int = 51`
  - `VALID_CHAIN_EXTENSION_FRAMES: Tuple[int, ...] = (102, 153, 204, 255, 306)`
  - `CHAIN_CONTINUATION_PRESETS: Dict[int, Dict[str, int]]`:
    ```python
    CHAIN_CONTINUATION_PRESETS: Dict[int, Dict[str, int]] = {
        124: {
            "overlap_frames": 39,
            "extension_frames": 102,
            "window_frames": 141,
            "overlap_video_tokens": 12,
            "overlap_audio_tokens": 65,
            "seam_video_holdback_frames": 5,
        },
        243: {
            "overlap_frames": 39,
            "extension_frames": 204,
            "window_frames": 243,
            "overlap_video_tokens": 12,
            "overlap_audio_tokens": 65,
            "seam_video_holdback_frames": 5,
        },
        362: {
            "overlap_frames": 39,
            "extension_frames": 306,
            "window_frames": 345,
            "overlap_video_tokens": 12,
            "overlap_audio_tokens": 65,
            "seam_video_holdback_frames": 5,
        },
    }
    ```

#### A.2 New Pure Shared Helpers (Add adjacent to `partition_episode_render_segments` / `default_middle_keyframe_sec`)

| Function & Exact Signature | Responsibility & Exact Input/Output Contract |
|---|---|
| `keyframe_time_to_frame_index(keyframe_time_sec: float, *, chain_from_previous: bool = False, overlap_frames: int = CONTINUATION_OVERLAP_FRAMES) -> int` | Converts a validated `middle_frame` `keyframe_time_sec` into MiniMax-H3's exact 0-based `MiniMaxH3AddGuide` `frame_idx`: `(int(overlap_frames) if chain_from_previous else 0) + int(round(float(keyframe_time_sec) * float(CLIP_FPS)))`. For chained clips (`overlap_frames=39`, `t >= 0.5s`), guarantees `frame_idx >= 51` (`39 + 12`), never colliding with `[0, 39)`. |
| `format_clip_index_token(clip_index: int) -> str` | Strictly validates positive integer `clip_index >= 1` (rejects `bool` or `< 1` with `FilmsValidationError("INVALID_CLIP_INDEX", status_code=400)`). Returns `f"{idx:02d}"` -> `"01".."99"` for `1..99` and natural width `"100"`, `"105"`, `"1000"` for `>= 100`. |
| `clip_checkpoint_filename(clip_index: int, *, draft: bool = False) -> str` | Returns `f"{'draft_' if draft else ''}clip_{format_clip_index_token(clip_index)}.mp4"`. |
| `chain_checkpoint_filename(start_clip_index: int, end_clip_index: int, *, draft: bool = False) -> str` | Validates `1 <= start < end` (else `FilmsValidationError("INVALID_CLIP_INDEX", status_code=400)`). Returns `f"{'draft_' if draft else ''}chain_{format_clip_index_token(start)}_to_{format_clip_index_token(end)}.mp4"`. |
| `relay_checkpoint_paths(clip_index: int, *, is_terminal: bool = False, draft: bool = False) -> Dict[str, Optional[str]]` | Returns canonical FS-042 §4.2 relative GCS paths under `relay/` (or `draft_relay/` when `draft=True`): `{"video": f"{pfx}/relay_{tok}_video.mp4", "audio": f"{pfx}/relay_{tok}_audio.flac", "tail_video": None if is_terminal else f"{pfx}/relay_{tok}_tail_video.latent", "tail_audio": None if is_terminal else f"{pfx}/relay_{tok}_tail_audio.latent"}`. Reused by Part 3 notebooks so Part 1 & Part 3 share one naming contract. |
| `parse_checkpoint_segment_sort_key(filename: str) -> Optional[Tuple[int, int, int, str]]` | Matches `^(?:draft_)?clip_(\d{2,})\.mp4$` -> `(idx, idx, draft_ord, filename)` OR `^(?:draft_)?chain_(\d{2,})_to_(\d{2,})\.mp4$` -> `(start_idx, end_idx, draft_ord, filename)` (`draft_ord = 1 if filename.startswith("draft_") else 0`), else `None`. Rejects `00` (`idx < 1`) or `end <= start` cleanly (`None`). |
| `sort_rendered_checkpoint_filenames(filenames: Iterable[str]) -> List[str]` | Filters valid rendered checkpoint filenames (both `clip_*` and `chain_*`, `1..99` and `>= 100`) and sorts strictly by integer `(start_idx, end_idx, draft_ord, filename)` — guaranteeing `clip_100.mp4` sorts after `clip_99.mp4` and never before `clip_20.mp4` (`EC-10`). |
| `count_covered_clips_from_checkpoints(filenames: Iterable[str]) -> int` | Computes exact count of distinct clip indices covered by rendered checkpoints (`clip_k` covers `{k}`; `chain_s_to_e` covers `range(s, e + 1)`). Equals `len(filenames)` for pure single-clip episodes and exact total covered clips for chained/mixed episodes. |

#### A.3 Existing Functions to Modify in `platodoom/channels.py`

1. **`resolve_clip_continuation(num_frames: int, *, chain_from_previous: bool, raw_continuation: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, int]]` (`L817–890`):**
   - **Input:** `num_frames` (canonical `{124, 243, 362}`), `chain_from_previous` (`bool`), optional `raw_continuation` (`Any` — validated strictly when not `None`).
   - **Output:** `None` if `not chain_from_previous`; else 6-key `Dict[str, int]`:
     `{"overlap_frames": 39, "extension_frames": <102|153|204|255|306>, "window_frames": <141|192|243|294|345>, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5}`.
   - **Exact Fail-Fast Precedence when `chain_from_previous == True`:**
     1. Validate `n = validate_clip_num_frames(num_frames, allowed_frames=CANONICAL_CLIP_NUM_FRAMES, allow_default_if_none=False)` (`> 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, else non-canonical -> `INVALID_NUM_FRAMES`).
     2. If `raw_continuation is None`: return `dict(CHAIN_CONTINUATION_PRESETS[n])`.
     3. If `not isinstance(raw_continuation, Mapping)`: raise `FilmsValidationError("INVALID_RELAY_CONTINUATION_GRID", ..., status_code=400)`.
     4. Strictly parse integer fields via a local helper `_parse_strict_int(val, default, field_name)` that rejects `bool`, non-integral `float`, non-integer `str`, etc. with `INVALID_RELAY_CONTINUATION_GRID` (`400`):
        - `raw_ov` (default `CONTINUATION_OVERLAP_FRAMES` if key missing or value is `None`)
        - `raw_ext` (default `preset["extension_frames"]` if key missing or value is `None`)
        - `raw_win` (default `raw_ov + raw_ext` if key missing or value is `None`)
        - Optional metadata keys (when explicitly provided and not `None`): `raw_v_tok` (`overlap_video_tokens`), `raw_a_tok` (`overlap_audio_tokens`), `raw_holdback` (`seam_video_holdback_frames`).
     5. **Check #1 (Trained Pass Ceiling — MUST RUN FIRST):** If `(raw_ov + raw_ext) > MAX_CLIP_NUM_FRAMES` or `raw_win > MAX_CLIP_NUM_FRAMES`:
        raise `FilmsValidationError("CLIP_DURATION_EXCEEDS_TRAINED_LIMIT", ..., status_code=400, details={...})`.
     6. **Check #2 (Legacy `22f` Guard — MUST RUN SECOND):** If `raw_ov == LEGACY_CONTINUATION_OVERLAP_FRAMES` (`22`):
        raise `FilmsValidationError("LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED", "Legacy pre-FS-042 continuation manifest uses overlap_frames=22; cannot silently shift to overlap_frames=39 over existing [Shot N] cut timecodes. Recompile the chained clip(s) on the FS-042 39f/51m relay grid or reuse an already-checkpointed chain_<SS>_to_<EE>.mp4.", status_code=400, details={"overlap_frames": 22, "required_overlap_frames": 39, ...})`.
     7. **Check #3 (Exact `39f` / `51m` Relay Grid & Token Parity):**
        If `raw_ov != CONTINUATION_OVERLAP_FRAMES` OR `raw_ext not in VALID_CHAIN_EXTENSION_FRAMES` OR `raw_win != (raw_ov + raw_ext)` OR (`raw_v_tok is not None and raw_v_tok != CONTINUATION_OVERLAP_VIDEO_TOKENS`) OR (`raw_a_tok is not None and raw_a_tok != CONTINUATION_OVERLAP_AUDIO_TOKENS`) OR (`raw_holdback is not None and raw_holdback != CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES`):
        raise `FilmsValidationError("INVALID_RELAY_CONTINUATION_GRID", ..., status_code=400, details={"expected_overlap_frames": 39, "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES), "actual": dict(raw_continuation)})`.
     8. Return normalized 6-key dict using `extension_frames = raw_ext` and `window_frames = 39 + raw_ext` (cleanly supporting both canonical `{102, 204, 306}` and optional `{153, 255}` manifest extensions!).

2. **`effective_clip_visible_frames`, `effective_clip_visible_duration_sec`, `effective_clip_window_duration_sec` (`L893–947`):**
   - Preserve exact signatures; update docstrings to reflect FS-042 visible durations (`4.25 / 6.38 / 8.50 / 10.62 / 12.75`) and window durations (`5.88 / 8.00 / 10.12 / 12.25 / 14.38`) spanning `0..1.625s` (`39f`) overlap.

3. **`default_middle_keyframe_sec(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> float` (`L950–971`):**
   - Unchained (`not chain_from_previous`): preserve exact `124 -> 2.5`, `243 -> 5.0`, `362 -> 7.5` (fallback midpoint formula for legacy montage lengths).
   - Chained (`chain_from_previous == True`): compute dynamically from `vis_dur = effective_clip_visible_duration_sec(int(num_frames), chain_from_previous=True, continuation=continuation)`, snapping `vis_dur / 2.0` to the `0.5s` grid and clamping to `[KEYFRAME_EDGE_MARGIN_SEC, max(KEYFRAME_EDGE_MARGIN_SEC, vis_dur - KEYFRAME_EDGE_MARGIN_SEC)]`. Produces exact deterministic values: `102f -> 2.0`, `153f -> 3.0`, `204f -> 4.0`, `255f -> 5.5`, `306f -> 6.5` (all strictly inside `[0.5, ext_vis_dur - 0.5]`).

4. **`validate_clip_frame_roles(visual_refs, *, visible_duration_sec, num_frames=CLIP_NUM_FRAMES, chain_from_previous=False, continuation=None, clip_index=None) -> List[Dict[str, Any]]` (`L998–1125`):**
   - Add optional keyword parameter `continuation: Optional[Mapping[str, Any]] = None` (default `None`, 100% backward compatible with all existing callers) and pass `continuation=continuation` into `default_middle_keyframe_sec(...)` at `L1069`.
   - Update `CHAIN_START_FRAME_CONFLICT` message at `L1060` from `"22-frame latent tail"` to `"39-frame latent tail"`.
   - Bounds check `[0.5, visible_duration_sec - 0.5]` automatically enforces `[0.5s, ext_visible_duration_sec - 0.5s]` (`[0.5, 3.75]`, `[0.5, 5.88]`, `[0.5, 8.00]`, `[0.5, 10.12]`, `[0.5, 12.25]`) on chained clips.

5. **`validate_detailed_description_shot_timecodes(...)` (`L1213–1384`):**
   - **Fix `L1245–1249`:** Change `round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 3)`** (`2.125` exact for `overlap_frames = 39`).
   - **Fix `L1257`:** Update `canonical_vis_to_win` lookup table to all 5 valid FS-042 chained pairs:
     `((4.25, 5.88), (6.38, 8.00), (8.50, 10.12), (10.62, 12.25), (12.75, 14.38))`.
   - **Fix `L1318–1331`:** Format chained `min_cut_sec` in error diagnostics as `f"{min_cut_sec:.3f}s"` (`2.125s`) so diagnostics never print truncated `2.12s`.
   - Update docstring (`00:00.000–00:01.625`, `[2.125s, 5.38s|7.50s|9.62s|11.75s|13.88s]`).

6. **`partition_episode_render_segments(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]` (`L1387–1480`):**
   - **REMOVE `MAX_CHAIN_RUN_FRAMES` / `CHAIN_RUN_DURATION_EXCEEDED` guard (`L1454–1470`)** completely!
   - Use `clip_checkpoint_filename` / `chain_checkpoint_filename` inside `_flush()` (produces `clip_01.mp4 .. clip_99.mp4`, `clip_100.mp4`, `chain_02_to_06.mp4`, `chain_98_to_105.mp4`, plus `draft_` equivalents).
   - Pass `raw_continuation=clip.get("continuation")` (do NOT silently swallow non-Mapping non-None values!) into `resolve_clip_continuation(...)` at `L1447–1451`.
   - Keep `INVALID_CHAIN_ON_FIRST_CLIP` and `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.

7. **Channel Preferences & Default Channel Manifest (`L5141–5144`, `L5437–5450`, `L5738–5741`, `L9648–9651`):**
   - `get_channel_preferences` (`L5144`): clamp `default_clip_count` to `max(MIN_EPISODE_CLIPS, min(SEED_BANK_MONTAGE_MAX_CLIPS, clip_count))` (`1..8`).
   - `save_channel_preferences` (`L5437–5450`): validate `default_clip_count` strictly within `MIN_EPISODE_CLIPS..SEED_BANK_MONTAGE_MAX_CLIPS` (`1..8`), raising `FilmsValidationError("CLIP_LIMIT_EXCEEDED", ..., status_code=400)` outside `1..8`.
   - `build_default_channel_manifest` (`L5738–5741`): emit `"min_clips": MIN_EPISODE_CLIPS`, `"max_clips": None`, `"seed_bank_montage_min_clips": SEED_BANK_MONTAGE_MIN_CLIPS`, `"seed_bank_montage_max_clips": SEED_BANK_MONTAGE_MAX_CLIPS`.
   - `ChannelGCSStore.read_or_init_channel_manifest` (`L9648–9651`): upgrade legacy `channel.json` documents carrying `max_clips: 24` (or `merged.get("max_clips") is not None` or `int(merged.get("min_clips") or 0) != MIN_EPISODE_CLIPS`) cleanly to `min_clips = MIN_EPISODE_CLIPS`, `max_clips = None`, `seed_bank_montage_min_clips = SEED_BANK_MONTAGE_MIN_CLIPS`, `seed_bank_montage_max_clips = SEED_BANK_MONTAGE_MAX_CLIPS` with `upgraded = True`.

8. **`validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` (`L6348–7095`):**
   - `L6398–6412`: Remove `or clip_count > MAX_EPISODE_CLIPS` upper cap! Reject `isinstance(clip_count_raw, bool)` or non-integer or `clip_count < MIN_EPISODE_CLIPS` (`< 1`) with `FilmsValidationError("CLIP_LIMIT_EXCEEDED", f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count_raw!r}.", status_code=400)`. Preserve `len(raw_clips) != clip_count` and contiguous `clip_index == 1..clip_count` checks.
   - `L6563–6568`: Pass `raw_continuation=raw_cont` directly (so non-Mapping non-None `continuation` fails fast with `INVALID_RELAY_CONTINUATION_GRID` instead of silently falling back to preset).
   - `L6771–6777`: Pass `continuation=c_continuation` to `validate_clip_frame_roles(...)`.
   - `L6926–6936`: Update comment above `partition_episode_render_segments(normalized_clips)` (unlimited chains) and preserve contiguous shared chain-root seed sync across `2..N` clips.

9. **Episode Listing Checkpoint Scanning (`ChannelDriveStore.list_episodes:8452` & `ChannelGCSStore.list_episodes:10388`):**
   - Replace:
     ```python
     clips_present = sorted(n for n in names if re.fullmatch(r"(?:draft_)?clip_\d{2}\.mp4", n))
     ```
     with:
     ```python
     clips_present = sort_rendered_checkpoint_filenames(names.keys())
     rendered_clip_count = count_covered_clips_from_checkpoints(clips_present)
     ```
   - Sets `"rendered_clips": clips_present` (strictly integer-ordered across `clip_01.mp4 .. clip_105.mp4` and `chain_02_to_06.mp4 .. chain_98_to_105.mp4`; `relay/*` already excluded by `if "/" in fname: continue` in `ChannelGCSStore.list_episodes:10309`) and `"rendered_clip_count": rendered_clip_count`.

---

### 3.2 Module B (`MODIFY`): `platodoom/episode_compiler.py`

1. **Imports (`L33–50`):**
   - Remove `MAX_CHAIN_RUN_FRAMES` and `MAX_EPISODE_CLIPS`.
   - Keep `CONTINUATION_OVERLAP_FRAMES`, `MIN_EPISODE_CLIPS`, `MAX_CLIP_NUM_FRAMES`, `SHOT_END_MIN_REMAINING_SEC`, `resolve_clip_continuation`, `effective_clip_visible_frames`, `effective_clip_visible_duration_sec`, `effective_clip_window_duration_sec`.

2. **`MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L160`, `L165`):**
   - `L160`: Update `00:00.000–00:00.917` (`22f`) -> **`00:00.000–00:01.625` (`39f`)**; update `[00:01.420, window_duration_sec - 0.50s]` -> **`[00:02.125, window_duration_sec - 0.50s]`**.
   - `L165`: Update `00:00.000–00:00.917` -> **`00:00.000–00:01.625`**.

3. **Structured JSON Schemas (`L189`, `L224`):**
   - `_CLIP_ITEM_SCHEMA["properties"]["clip_index"]` (`L189`): `{"type": "integer", "minimum": 1}` *(remove `"maximum": MAX_EPISODE_CLIPS`)*.
   - `EPISODE_COMPILE_JSON_SCHEMA["properties"]["clips"]` (`L224`): remove `"maxItems": MAX_EPISODE_CLIPS` *(keep `"minItems": MIN_EPISODE_CLIPS`)*.

4. **`_dialogue_word_pacing_hint` (`L1332–1356`) & `_build_dialogue_instructions` (`L1557–1610`):**
   - Add optional `continuation: Optional[Mapping[str, Any]] = None` parameter to both functions and pass `continuation=continuation` into `effective_clip_visible_frames(int(num_frames), chain_from_previous=True, continuation=continuation)`.
   - Refine duration-proportional spoken-word brackets so all 5 chained extensions (`102/153/204/255/306f`) AND all unchained presets (`56..362f`) scale smoothly (`~2.2–3.3 words/sec`):
     - `<= 56` -> `"~4-7 spoken words (1 short punchy line)"`
     - `<= 73` -> `"~6-10 spoken words (1 crisp line)"`
     - `<= 90` -> `"~8-13 spoken words (1 line or quick 2-beat exchange)"`
     - `<= 107` (`102f / 4.25s`, `107f / 4.46s`) -> `"~9-15 spoken words (1-2 crisp lines)"`
     - `<= 124` (`124f / 5.0s`) -> `"~12-18 spoken words (1-2 crisp lines)"`
     - `<= 170` (`153f / 6.38s`) -> `"~14-22 spoken words (2 crisp lines)"`
     - `<= 215` (`204f / 8.50s`) -> `"~18-28 spoken words (2-3 natural lines/exchanges)"`
     - `<= 265` (`243f / 10.12s`, `255f / 10.62s`) -> `"~22-34 spoken words (2-4 natural lines/exchanges)"`
     - `<= 320` (`306f / 12.75s`) -> `"~28-42 spoken words (3-5 natural lines/exchanges)"`
     - `else` (`362f / 15.08s`) -> `"~32-50 spoken words (3-6 natural lines/exchanges)"`

5. **`_format_previous_clip_continuity_block` (`L1420–1554`):**
   - **Fix `L1435`:** Change `min_cut_sec = round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 3)`** (`00:02.125` exact when `overlap_frames == 39`).

6. **`_build_reroll_compiler_prompt` (`L1930–2135`):**
   - Add optional parameter `target_continuation_override: Optional[Mapping[str, Any]] = None` (default `None`).
   - `L2047`: Resolve `target_cont` with `raw_continuation=target_continuation_override if target_continuation_override is not None else ((target_prev or {}).get("continuation") if (target_num_frames_override is None or int(target_num_frames_override) == int((target_prev or {}).get("num_frames") or 0)) else None)`.
   - Pass `continuation=target_cont` into `_build_dialogue_instructions(...)` at `L2065`.
   - **Fix `L2116`:** Change `round((float(eff_ov) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(..., 3)`** (`00:02.125` exact).

7. **`_validate_and_hydrate_compiled_clips` (`L2894–3225`):**
   - Support chained clips inside batch/verbatim payloads cleanly (e.g., `25`, `40`, `105`-clip `custom_clip_builder` episodes passed to `compile_verbatim_episode`):
     - Compute `c_chained = bool(rc.get("chain_from_previous", False))`.
     - If `c_chained and idx == 1`: raise `FilmsValidationError("INVALID_CHAIN_ON_FIRST_CLIP", "Clip 1 cannot set chain_from_previous=true.", status_code=400, details={"clip_index": 1})`.
     - Resolve `c_frames` BEFORE `_build_clip_ref2va_prompt`:
       - When `c_chained` or `(not level2_enabled and raw_c_frames is not None)`: validate strictly via `validate_clip_num_frames(raw_c_frames if raw_c_frames is not None else fallback_frames, allowed_frames=CANONICAL_CLIP_NUM_FRAMES if c_chained else VALID_CLIP_NUM_FRAMES, allow_default_if_none=False)` (failing fast on `> 362` with `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
       - Otherwise (Seed Bank Montage LLM output): preserve `snap_clip_num_frames(...)`.
     - Resolve `c_continuation = resolve_clip_continuation(c_frames, chain_from_previous=c_chained, raw_continuation=rc.get("continuation"))`.
     - Compute `c_dur = effective_clip_visible_duration_sec(c_frames, chain_from_previous=c_chained, continuation=c_continuation)`, `c_window_dur = effective_clip_window_duration_sec(c_frames, chain_from_previous=c_chained, continuation=c_continuation)`, `c_ov_frames = int(c_continuation["overlap_frames"]) if (c_chained and c_continuation) else CONTINUATION_OVERLAP_FRAMES`.
     - When `c_chained`: validate frame roles (`validate_clip_frame_roles(refs, visible_duration_sec=c_dur, num_frames=c_frames, chain_from_previous=True, continuation=c_continuation, clip_index=idx)`).
     - Pass `chain_from_previous=c_chained`, `visible_duration_sec=c_dur`, `window_duration_sec=c_window_dur`, `overlap_frames=c_ov_frames` into `_build_clip_ref2va_prompt(...)`.
     - Emit `"chain_from_previous": c_chained`, `"continuation": c_continuation` on `clip_entry`.

8. **`compile_verbatim_episode` (`L3229–3425`) & `compile_episode_prompts` (`L3534–3795`):**
   - `L3283`, `L3296`, `L3567–3573`: Remove `or clip_count > MAX_EPISODE_CLIPS` upper bound! Enforce only `clip_count >= MIN_EPISODE_CLIPS` (`>= 1`, rejecting `bool` / non-integer / `< 1` with `CLIP_LIMIT_EXCEEDED`).
   - Update docstrings (`1..N` unlimited clips; Seed Bank Montage preserves `3..8` defaults via `default_clip_count`).

9. **`reroll_single_clip` (`L3805–4375`):**
   - Extract explicit continuation override if provided: `raw_req_cont = request.get("continuation") if "continuation" in request else None`.
   - At `L3985` (verbatim branch), `L4109` (LLM preview branch), and `L4222` (LLM post-output branch):
     - Determine `eff_raw_cont = raw_req_cont if raw_req_cont is not None else (existing_clip.get("continuation") if (target_chained and c_frames == existing_clip.get("num_frames")) else None)`.
     - Call `resolve_clip_continuation(c_frames, chain_from_previous=target_chained, raw_continuation=eff_raw_cont)`.
     - Pass `continuation=c_cont` into `validate_clip_frame_roles(...)` (`L4003`, `L4250`) and `target_continuation_override=preview_cont` into `_build_reroll_compiler_prompt(...)` (`L4135`).

10. **`reindex_custom_clips` (`L4386–4441`):**
    - **REMOVE `MAX_CHAIN_RUN_FRAMES` auto-reset branch (`L4427–4433`)** and `cur_chain_visible_frames` tracker.
    - For `new_idx == 1` or `not want_chain`: reset `chain_from_previous = False`, `continuation = None`, `duration_sec = clip_duration_for_frames(c_frames)`, update `cur_chain_root_seed = _parse_pos_seed(clip_copy.get("seed"))`.
    - For `new_idx >= 2` and `want_chain`:
      - Resolve `cont = resolve_clip_continuation(c_frames, chain_from_previous=True, raw_continuation=clip_copy.get("continuation"))` (preserves optional `153f`/`255f`, derives 6-key preset when `None`, fails fast on explicit legacy `22f` without silent mutation).
      - Set `clip_copy["chain_from_previous"] = True`, `clip_copy["continuation"] = cont`, `clip_copy["duration_sec"] = clip_duration_for_frames(cont["extension_frames"])`, and propagate `cur_chain_root_seed` unconditionally across arbitrary chain length (`2..N`).

11. **`_normalize_single_clip_visual_references` (`L4444–4585`):**
    - Add optional keyword parameter `continuation: Optional[Mapping[str, Any]] = None` and forward `continuation=continuation` into `validate_clip_frame_roles(...)` at `L4575`.

12. **`compile_single_custom_clip` (`L4588–5141`):**
    - **Signature:**
      - Retain `chain_run_prior_frames: int = 0` as a backward-compatible no-op kwarg (required until Part 2 updates `platodoom/films.py:25134`).
      - Add optional `continuation: Optional[Mapping[str, Any]] = None` kwarg.
    - **`L4637` (CRITICAL BUG FIX):** Replace `c_idx = max(1, min(MAX_EPISODE_CLIPS, int(clip_index or 1)))` with **`c_idx = max(1, int(clip_index or 1))`** (removes silent clamping at `24`!).
    - **`L4653`:** Call `c_continuation = resolve_clip_continuation(c_frames, chain_from_previous=is_chained, raw_continuation=continuation)`.
    - **`L4654–4673`:** **REMOVE** `MAX_CHAIN_RUN_FRAMES` / `CHAIN_RUN_DURATION_EXCEEDED` block completely.
    - **`L4700`:** Pass `continuation=c_continuation` to `_normalize_single_clip_visual_references(...)`.
    - **`L4953`:** Pass `continuation=c_continuation` to `_build_dialogue_instructions(...)`.
    - **`L4970` (CRITICAL ROUNDING FIX):** Change `min_cut_sec = round((float(c_ov_frames) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 2)` to **`round(..., 3)`** (`00:02.125` exact).

---

### 3.3 Module C (`VERIFIED ZERO-EDIT, CONTRACT-TESTED`): `platodoom/batch_queue.py` & `platodoom/films_colab.py`

Audited line-by-line and confirmed clean — zero application edits needed:
- **`platodoom/batch_queue.py`:**
  - `normalize_batch_job_record` (`L387–392`): `clip_count = max(1, int(doc.get("clip_count") or 1))` and `completed_clips = sorted({int(x) for x in completed_clips_raw if int(x) >= 1})` — zero upper cap, integer-sorted (`100` sorts after `99`).
  - `enqueue_studio_episode_job` (`L1007–1070`): delegates manifest validation to `validate_episode_manifest` and stores arbitrary `clip_count` (`105+`).
  - `record_job_progress` (`L1866–1910`), `complete_batch_job` (`L1945`), `fail_or_requeue_batch_job` (`L1988`): preserve unbounded `completed_clips` across multi-session Colab runs.
  - `BatchLeaseHeartbeat` (`config.py:152–156`): `lease_ttl_sec = 900`, `heartbeat_interval_sec = 60`, zero episode-length timeout.
- **`platodoom/films_colab.py`:**
  - `build_configured_episode_notebook_dict` (`L1007`, `L1081`) & `stage_episode_colab_notebook` (`L1267`, `L1503`): `reroll_int = max(0, int(reroll_clip or 0))` accepts any `REROLL_CLIP` (e.g. `75`, `105`).
  - `_align_manifest_for_target_profile` (`L1200–1265`): iterates all `clips` with zero upper cap and preserves dynamic `[video continuation + ...]` summary task tags cleanly.

---

### 3.4 Module D (`READ-ONLY PROTECTED & CROSS-PART COMPATIBILITY`): `web_api.py`, `gemini_compiler.py`, `films.py`

- **`platodoom/web_api.py` (`L2155–2440`) & `platodoom/gemini_compiler.py` (`L590–930`):** Untouched. Hard-reject `chain_from_previous: true` and `len(clips) > 1` with `HTTP 400 PUBLIC_CHAINING_NOT_SUPPORTED`; hard-reject `num_frames > 362` with `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`; lock `clip_count = 1`, `chain_from_previous = False`.
- **`platodoom/films.py` (Deferred to Part 2):** Untouched. Verified zero Python imports of `MAX_EPISODE_CLIPS` or `MAX_CHAIN_RUN_FRAMES`; line `25134` calls `compile_single_custom_clip(..., chain_run_prior_frames=...)` which remains 100% compatible via the preserved no-op kwarg. `test_fs038_part1_compiler_and_studio.py::test_07_studio_js_syntax_and_runtime_mirror_parity` only tests inline JS inside `films.py` and stays 100% green untouched.

---

### 3.5 Module E (`TEST VERIFICATION SUITE`): New + Surgically Updated Tests

#### E.1 New Test Suite: `tests/test_fs042_part1_relay_grid_and_caps.py`
Must verify every FS-042 Part 1 requirement end-to-end with zero mocks masking domain logic:
1. **Unlimited Episode Clip Count & Continuous Chains (`EC-01`, `EC-10`, `EC-12`, §5 local budget):**
   - `25`, `40`, and `105`-clip episode manifests validate and partition cleanly (`validate_episode_manifest` + `partition_episode_render_segments`) with zero `MAX_EPISODE_CLIPS` or `CHAIN_RUN_DURATION_EXCEEDED` errors.
   - `10`-clip continuous chain (`> 2 min`: `362 + 306*9 = 3,116f = 129.83s`) and `30`-clip continuous chain (`> 6 min`: `362 + 306*29 = 9,236f = 384.83s`) validate, partition into a single `chain_01_to_10.mp4` / `chain_01_to_30.mp4` segment, and synchronize Clip #1's `seed` across all `10` / `30` clips.
   - Mixed multi-chain/unchained episode (`EC-12`: Clip `1` unchained, Clips `2–6` chained, Clip `7` unchained, Clips `8–15` chained) partitions strictly into `["clip_01.mp4", "chain_02_to_06.mp4", "clip_07.mp4", "chain_08_to_15.mp4"]` with independent shared seeds per chain run.
   - **Latency Benchmark (§5):** `50`-clip manifest validation + partitioning completes in **`<= 25 ms`** (measured via `time.perf_counter()` after module warmup).
   - Confirm `not hasattr(channels, "MAX_EPISODE_CLIPS")` and `not hasattr(channels, "MAX_CHAIN_RUN_FRAMES")`.
2. **Exact `39f` / `51m` Relay Grid & Fail-Fast Precedence (`EC-02`, `EC-03`, §2.1, §4.1):**
   - Canonical presets `124 -> (39, 102, 141, 12, 65, 5)` (`4.25s` vis / `5.88s` win), `243 -> (39, 204, 243, 12, 65, 5)` (`8.50s` / `10.12s`), `362 -> (39, 306, 345, 12, 65, 5)` (`12.75s` / `14.38s`).
   - Optional valid `51m` manifest extensions `153f` (`192f` win, `6.38s` vis, `8.00s` win) and `255f` (`294f` win, `10.62s` vis, `12.25s` win) validate cleanly through `resolve_clip_continuation`, `validate_episode_manifest`, `compile_single_custom_clip`, `reroll_single_clip`, and `reindex_custom_clips`.
   - `EC-02`: `15s` (`362f`, `362 % 3 == 2`) root clip followed by chained clip satisfies exact audio-token difference `round(362 * 5 / 3) - round((362 - 39) * 5 / 3) == 65` (same for `124f`, `243f`, and all `51m` extensions).
   - `EC-03` Fail-Fast Precedence:
     - `39 + 357 = 396 > 362` AND `22 + 357 = 379 > 362` AND `num_frames = 363` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` (`400`).
     - Explicit legacy `overlap_frames = 22` (e.g., `{"overlap_frames": 22, "extension_frames": 119, "window_frames": 141}` or inside `validate_episode_manifest` / `reindex_custom_clips` / `compile_single_custom_clip`) -> `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` (`400`, never silently mutated!).
     - Non-`51m` extensions (`119`, `238`, `340`), bad overlap (`overlap_frames=40`), mismatched `window_frames`, mismatched `overlap_video_tokens != 12` / `overlap_audio_tokens != 65` / `seam_video_holdback_frames != 5`, `bool` values, or non-Mapping `continuation` -> `INVALID_RELAY_CONTINUATION_GRID` (`400`).
3. **Overlap-Aligned Chained Prompting, Exact `2.125s` Cut Bounds & `Middle Frame` Mapping (`EC-04`, `EC-05`, §3.1 #3):**
   - `validate_detailed_description_shot_timecodes` rejects `00:01.800`, `00:02.120` (explicitly catching the `round(2.125, 2)` trap!), `00:02.124`, and late cuts (`00:05.390` on `141f`, `00:07.510` on `192f`, `00:09.630` on `243f`, `00:11.760` on `294f`, `00:14.100`/`00:13.890` on `345f`) with `INVALID_SHOT_TIMECODE`; accepts exact boundary `00:02.125` and `[2.125s, 5.38s|7.50s|9.62s|11.75s|13.88s]`.
   - Unchained `[0.50s, vis_dur - 0.50s]` behavior preserved identically.
   - Chained LLM prompts (`compile_single_custom_clip` and `reroll_single_clip`) include `"00:00.000–00:01.625"`, `"00:02.125"`, exact upper cut bound, and net visible duration pacing (`4.25s`, `6.38s`, `8.50s`, `10.62s`, `12.75s`).
   - `Middle Frame` on chained clips validates strictly in `[0.5s, ext_vis_dur - 0.5s]`, defaults cleanly (`2.0 / 3.0 / 4.0 / 5.5 / 6.5`), and `keyframe_time_to_frame_index(2.0, chain_from_previous=True) == 87` (`>= 51`, outside `[0, 39)`).
4. **Preserved Chaining Invariants & Unlimited Compilers:**
   - Clip #1 `INVALID_CHAIN_ON_FIRST_CLIP`; `CHAIN_START_FRAME_CONFLICT` citing `"39-frame latent tail"`; `compile_single_custom_clip(clip_index=30, chain_from_previous=True, chain_run_prior_frames=5000)` returns `clip_index == 30` (zero clamping to `24`!); Auto camera & root seed inheritance across chained clips; `compile_verbatim_episode` & `compile_episode_prompts` (with fake runner) succeed for `25` and `40` clips; `reindex_custom_clips` preserves `30`-clip continuous chain without `1,440f` reset while auto-unchaining Clip #1 on reorder/delete.
5. **Natural-Width `>= 100` Checkpoints & Integer Sorting (`EC-10`, §4.2):**
   - `clip_checkpoint_filename(1) == "clip_01.mp4"`, `clip_checkpoint_filename(99) == "clip_99.mp4"`, `clip_checkpoint_filename(100) == "clip_100.mp4"`, `chain_checkpoint_filename(98, 105) == "chain_98_to_105.mp4"`, `relay_checkpoint_paths(105, is_terminal=False/True)` exact §4.2 paths.
   - `sort_rendered_checkpoint_filenames(["clip_100.mp4", "clip_20.mp4", "clip_02.mp4", "chain_98_to_105.mp4"])` sorts strictly numerically (`clip_02`, `clip_20`, `chain_98_to_105`, `clip_100` — never `clip_100` before `clip_20`); `ChannelGCSStore.list_episodes` returns integer-ordered `rendered_clips` including `clip_100.mp4` and ignores `relay/*` subfolder artifacts.
   - `channel.json` `build_default_channel_manifest` emits `max_clips: None` and `ChannelGCSStore.read_or_init_channel_manifest` upgrades legacy `max_clips: 24` -> `None`; `save_channel_preferences` bounds `default_clip_count` strictly to `1..8` (`SEED_BANK_MONTAGE_MAX_CLIPS`).
6. **Batch Queue & Colab Staging Unlimited Contracts (`batch_queue.py`, `films_colab.py`):**
   - Enqueueing a `105`-clip episode via `enqueue_studio_episode_job`, recording progress on clips `[1, 20, 99, 100, 105]`, verifying integer-sorted `completed_clips == [1, 20, 99, 100, 105]` and `clip_count == 105`, and completing cleanly.
   - `build_configured_episode_notebook_dict(..., reroll_clip=75)` stamps `REROLL_CLIP = 75` cleanly without capping at `24`.
7. **PLATODOOM WORLD & Seed Bank Montage Hard Caps Preserved (`EC-09`, §2.2):**
   - `compile_website_scene_submission` (`gemini_compiler.py`) and `web_api` submission handler continue hard-rejecting `chain_from_previous=True`, `len(clips) > 1` (`PUBLIC_CHAINING_NOT_SUPPORTED`), and `num_frames > 362` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`).
   - Seed Bank Montage `3..8` clip preferences and legacy `{56, 73, 90, 107, 124}` frame grid remain intact.

#### E.2 Surgical Domain-Only Updates to Legacy Tests
- **`tests/test_fs036_long_clips_keyframes_chaining.py`:**
  - `L40`: Remove `MAX_CHAIN_RUN_FRAMES` import.
  - `TestFS036FrameGridAndChainingMath` (`L218–355`): Update `CONTINUATION_OVERLAP_FRAMES == 39`, remove `MAX_CHAIN_RUN_FRAMES == 1440`, update `resolve_clip_continuation` expectations to 6-key dicts (`39/102/141`, `39/204/243`, `39/306/345`), update visible durations (`4.25`, `8.50`, `12.75`) and `effective_clip_visible_frames(362, True) == 306`, update `39 + 357 = 396 > 362` overflow check, replace `CHAIN_RUN_DURATION_EXCEEDED` assertion with `5+` continuous chain validation + `362 + 306*3 = 1,280f` 4-clip segment check.
  - `TestFS036Ref2VAGrammarAndAllFourCompilers` (`L507–605`): Update chained `15s` continuation assertion to 6-key `39/306/345` (`window_frames == 345`), `duration_sec == 12.75`.
  - `TestFS036LiveHttpApiAndStateTransitions` (`L733–766`): Replace `CHAIN_RUN_DURATION_EXCEEDED` assertion with `200 OK` verification for `clip_index=30`, `chain_run_prior_frames=5000`; update expected 6-key `continuation` (`39/306/345`); update `reindex_custom_clips` check so Clip #1 auto-resets while Clip #5 remains `chain_from_previous=True` (using valid `39/306/345` input on item 0).
  - **DO NOT TOUCH** `L112` (`_extract_notebook_defs`) or `TestFS036ColabNotebooksAndLiveFFmpegStitcher` (`L963–1386`).
- **`tests/test_fs038_part1_compiler_and_studio.py`:**
  - Update ONLY `test_05_ec05_ec06_ec07_chaining_camera_timeline_and_shared_seed` (`L818–1012`):
    - `L836–838`: Chained `effective_clip_window_duration_sec` expectations -> `5.88`, `10.12`, `14.38`.
    - `L855–877`: Chained timecode matrix -> `(124, 4.25, 5.88, "00:05.380", "00:05.390")`, `(243, 8.50, 10.12, "00:09.620", "00:09.630")`, `(362, 12.75, 14.38, "00:13.880", "00:13.890")`; valid start `"00:02.125"`, rejected starts `"00:00.800"`, `"00:01.800"`, `"00:02.120"`, `"00:02.124"`.
    - `L928–930`: Continuity prompt assertions -> `"00:00.000–00:01.625"`, `"00:02.125"`, `"9.62s"`.
  - **DO NOT TOUCH** `test_07_studio_js_syntax_and_runtime_mirror_parity` (`L1074–1252`).

---

## 4. Dependency Graph & Execution DAG (Stage 3 Implementation Plan)

### 4.1 Module & Function Dependency DAG

```mermaid
flowchart TD
    N1["Step 1: channels.py Constants &amp; Pure Helpers\n(Remove MAX_EPISODE_CLIPS &amp; MAX_CHAIN_RUN_FRAMES;\nAdd 39f/51m constants, keyframe_time_to_frame_index,\ncheckpoint naming/sorting helpers)"]
    N2["Step 2: channels.py Continuation, Frame Roles &amp; Shot Timecodes\n(resolve_clip_continuation 6-key + 3-tier precedence,\ndefault_middle_keyframe_sec, validate_clip_frame_roles,\nvalidate_detailed_description_shot_timecodes exact 2.125s)"]
    N3["Step 3: channels.py Partitioner, Manifest Validator &amp; Stores\n(partition_episode_render_segments uncapped,\nvalidate_episode_manifest clip_count&gt;=1,\nchannel prefs 1..8 &amp; max_clips=None,\nlist_episodes \\d{2,} integer sort)"]
    N4["Step 4: episode_compiler.py Prompts, Schemas &amp; Pacing\n(Remove cap imports/maxItems/maximum;\nUpdate SYSTEM_PROMPT 39f/2.125s,\n_dialogue_word_pacing_hint, _format_previous_clip_continuity_block,\n_build_reroll_compiler_prompt exact 2.125s)"]
    N5["Step 5: episode_compiler.py Compilers, Re-Roll &amp; Reindex\n(_validate_and_hydrate_compiled_clips chained support,\ncompile_verbatim_episode, compile_episode_prompts,\nreroll_single_clip, reindex_custom_clips,\n_normalize_single_clip_visual_references, compile_single_custom_clip)"]
    N6A["Step 6A (Parallelizable): Write\ntests/test_fs042_part1_relay_grid_and_caps.py"]
    N6B["Step 6B (Parallelizable): Update domain tests in\ntest_fs036 &amp; test_fs038_part1"]
    N7["Step 7: Live Runtime Verification Gate\n(Run full pytest matrix + 50-clip &lt;=25ms latency\n+ git diff scope audit confirming zero deferred edits)"]

    N1 --> N2
    N1 --> N3
    N2 --> N3
    N2 --> N4
    N3 --> N5
    N4 --> N5
    N5 --> N6A
    N5 --> N6B
    N6A --> N7
    N6B --> N7
```

### 4.2 Sequential vs. Parallel Execution Schedule for `architecture-implementer`

| Phase | Mode | Targets | Explicit Entry Gate & Exit Invariant |
|---|---|---|---|
| **Phase 1: Domain Primitives** | Sequential (`channels.py` foundation) | `platodoom/channels.py` Steps 1 -> 2 -> 3 | **Exit:** `python3 -c "import platodoom.channels"` succeeds; `resolve_clip_continuation`, `validate_detailed_description_shot_timecodes`, `partition_episode_render_segments`, `validate_episode_manifest`, and checkpoint sort helpers pass smoke sanity check. |
| **Phase 2: Compiler Alignment** | Sequential (depends on Phase 1 symbols) | `platodoom/episode_compiler.py` Steps 4 -> 5 | **Exit:** `python3 -c "import platodoom.episode_compiler, platodoom.films, platodoom.batch_queue, platodoom.films_colab, platodoom.web_api, platodoom.gemini_compiler"` imports cleanly with zero `ImportError` across the entire package. |
| **Phase 3: Test Suite Authoring & Updates** | Parallelizable file edits (after Phase 2) | **Batch in parallel:** create `tests/test_fs042_part1_relay_grid_and_caps.py` (Step 6A) + surgically update `tests/test_fs036_long_clips_keyframes_chaining.py` and `tests/test_fs038_part1_compiler_and_studio.py` (Step 6B) | **Exit:** Zero edits to `TestFS036ColabNotebooksAndLiveFFmpegStitcher` or `test_07_studio_js_syntax_and_runtime_mirror_parity`. |
| **Phase 4: End-to-End Verification & Scope Audit** | Sequential gate (depends on Phase 3) | Full Part 1 `pytest` execution + `git status` / `git diff --name-only` boundary audit | **Exit (`{correct required outputs}`):** 100% pass across all 8 test suites below AND `git diff --name-only` contains ONLY `platodoom/channels.py`, `platodoom/episode_compiler.py`, `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs038_part1_compiler_and_studio.py` (plus pipeline handoff files). |

### 4.3 Mandatory Verification Commands (`{correct required outputs}`)
`architecture-implementer` MUST run and pass with zero failures and zero skipped assertions:
```bash
pytest -v \
  tests/test_fs042_part1_relay_grid_and_caps.py \
  tests/test_fs036_long_clips_keyframes_chaining.py \
  tests/test_fs038_part1_compiler_and_studio.py \
  tests/test_fs035_social_full_parity.py \
  tests/test_web_api.py \
  tests/test_fs031_per_clip_dialogue_controls.py \
  tests/test_batch_storage_and_compiler.py \
  tests/test_fs030_visual_retention_controls.py
```
Plus strict scope-boundary verification:
```bash
git diff --name-only HEAD
```
confirming **zero** modifications to `platodoom/films.py`, `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, or any other strictly deferred file.

