# Implementation Blueprint (Auto-Bridged Stage 2 for FS-042 Part 2 Run `20261227T021623-573-p93p`)

## FS-042 PART 2 OF 4 Governance, `{Custom Clip Builder}` UI/API Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero hardcoded arbitrary `24`-clip or `1,440f` (`60s`) UI ceilings; preserve fail-fast client + server validation; verify live in a real headless browser via Playwright.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Parts 3 & 4 Colab Notebooks Deferred):**
  - **IN SCOPE (`platodoom/films.py` + Part 2 verification suites):**
    1. **Remove Arbitrary `24`-Clip Cap in `{Custom Clip Builder}` UI & Routes (§3.1 #1, EC-01, EC-10):**
       - Remove `Max 24 Clips Reached`, `atMaxClips = curDraftLen >= 24`, `existingClips.length >= 24` guards, `/24 Clips` pill caps, and `1–24 Clips` copy across `{Custom Clip Builder}` HTML/JS/Python routes.
       - Display live dynamic counts cleanly (e.g., `Custom Clip Builder · 37 Clips`) without fixed denominator caps.
       - Ensure draft clip cards, timeline arc summary, and total runtime estimates remain responsive and cleanly scrollable at `30–100+` clips (zero fixed-width overflow or broken badge wrapping).
       - Keep `Seed Bank Montage` (`3..8` default single-LLM-pass montage bounds) and channel `default_clip_count` cleanly preserved without imposing any upper cap on `{Custom Clip Builder}`.
    2. **Remove `1`-Minute (`1,440f`) Continuous Chain Cap & Update `39f`/`51m` Presets (§2.1, §3.1 #2–#3, EC-01, EC-04, EC-05):**
       - Remove `KC_MAX_CHAIN_RUN_FRAMES = 1440`, `chainWouldExceedCap`, `chainDisabled`, and `> 1440` blocking logic from UI toggle gating, draft clip addition, clip duration edits, and drag/button reordering.
       - Update client-side continuation preset map from `22 / {119, 238, 340}` to exact **`39 / {102, 204, 306}`** (`window_frames = {141, 243, 345}`, net visible durations `4.25s`, `8.50s`, `12.75s`).
       - Display transparent chained net durations in duration selectors/badges whenever `Chain from previous clip` is ON (e.g., `5s (4.25s chained)`, `10s (8.50s chained)`, `15s (12.75s chained)`) while showing `5s`, `10s`, `15s` when OFF.
       - Update client-side `[Shot N]` cut timing validation/hints to **`1.625s` (`39f`) hidden overlap** and valid window **`[2.13s, window_duration_sec - 0.50s]`** (`[2.125s, window - 0.50s]`), and `Middle Frame` bounds to **`[0.5s, ext_visible_duration_sec - 0.5s]`**.
       - Preserve Clip #1 invariants: Clip #1 can never enable `chain_from_previous`; moving a chained clip to position #1 or deleting Clip #1 automatically flips its `chain_from_previous` to `false`; new clips default `chain_from_previous` to OFF and reset to OFF after adding; `CHAIN_START_FRAME_CONFLICT` stays enforced (`start_frame` mutually exclusive with `chain_from_previous`, while `reference`/`middle_frame`/`end_frame` stay allowed); shared `C_start` seed synchronization across chained followers remains intact.
    3. **Zero Regressions Across Adjacent Studio Tabs:**
       - Leave `Reference Library`, `Channels Studio`, `Image Studio`, and `Voice Studio` tabs 100% intact and visually clean.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT re-architect `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, or `platodoom/films_colab.py` (Part 1); do NOT edit ANY `notebooks/*.ipynb` files (Parts 3 & 4), `platodoom/watermark.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `platodoom/bundle.py`, `bin/`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..041*.mts`, `.sandcastle/scan-plan-implement-fs042-part{1,3,4}.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` edits and Part 2 verification suites.
- **Runtime Verification Hygiene:** Syntax-check ALL embedded JS in `platodoom/films.py` via `node --check`; write and pass `tests/test_fs042_part2_custom_clip_builder_ui.py` covering HTTP routes & UI state for `25+`/`40`-clip drafts, continuous chains past `60s` (`> 1,440f`), exact `39f`/`{102, 204, 306}` chained durations & labels, `[2.125s, window - 0.50s]` validation, Clip #1 auto-unchain on reorder/delete, and `Seed Bank Montage` preservation; re-run `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs034_studio_declutter_and_previews.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): (a) creating/loading a `28`-clip draft in `{Custom Clip Builder}` displays `Custom Clip Builder · 28 Clips` with zero `Max 24 Clips Reached` block and clean scrolling; (b) toggling `Chain from previous clip` ON across `8+` `15s` clips (`> 90s` continuous chain) succeeds with zero `60s`/`1,440f` cap disablement and displays `5s (4.25s chained)` / `10s (8.50s chained)` / `15s (12.75s chained)`; (c) moving a chained clip to position #1 auto-flips `chain_from_previous` OFF; and (d) `Channels Studio`, `Image Studio`, `Voice Studio`, and `Reference Library` tabs render cleanly. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_042.md`
- Refined Specification & Codebase Map: `wayfinder/20261227T021623-573-p93p/refined-specification.md`, `wayfinder/20261227T021623-573-p93p/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261227T021623-573-p93p/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Decomposition & Execution DAG — FS-042 Part 2 of 4

**Run ID:** `20261227T021623-573-p93p`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; handoff to single Stage 3 implementer `architecture-implementer`)  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Public TikTok-Style Website}`  
**Authoritative Requirements:** `functional_specification_042.md` §2.1–§2.2, §3.1 (Studio API & UI), EC-01, EC-03, EC-04, EC-05, EC-10, EC-12 ONLY — layered directly onto merged Part 1 (`main` @ `8c5b638`: `platodoom/channels.py` + `platodoom/episode_compiler.py`). Parts 3 & 4 Colab notebooks are strictly **DEFERRED**.

---

## 1. Executive Architectural Mandate & First-Principles Root-Cause Findings

Part 1 (`8c5b638`) already implemented all backend domain math (`39f` overlap / `51m` extensions `{102, 153, 204, 255, 306}` / `window_frames <= 345 <= 362`), unlimited `1..N` clip & continuous chain validation, and single-clip/reroll compiler contracts inside `platodoom/channels.py` and `platodoom/episode_compiler.py`. Part 2 brings the **`platodoom films` local Studio HTTP server and embedded single-page Studio UI (`platodoom/films.py`)** into 100% contract parity with Part 1 and proves it live in real headless Chromium via Playwright.

### 1.1 Critical Root-Cause Findings Uncovered by First-Principles Modeling (Beyond `codebase-map.md`)

Direct inspection and empirical Python-vs-Node probes uncovered **four structural root-cause gaps** that MUST be resolved in Part 2 so `30–105+` clip episodes and Choice A `39f`/`51m` chains work end-to-end without silent `{errors}` or HTTP failures:

1. **HTTP 413 `PAYLOAD_TOO_LARGE` Ceiling on Unlimited Episode Manifests (`platodoom/films.py:74, 24181`):**
   - **Physical Payload Math:** A single 6-section Ref2VA clip JSON object (prompt `~2.5–3.5 KiB` + `1–9` visual refs + `0–3` voice refs + `continuation` metadata) serializes to **`~4.5–6.5 KiB`**. Under the old `24`-clip ceiling, drafts topped out at `~150 KiB`, fitting under `MAX_JSON_BODY_BYTES = 256 * 1024` (`256 KiB`). At **`60` clips (`~330 KiB`)** and **`105` clips (`~580 KiB – 1.2 MiB`, EC-10)**, `POST /api/channels/<cid>/episodes/publish`, `POST /api/channels/<cid>/reroll-clip`, `POST /api/channels/<cid>/colab/launch`, `POST /api/channels/<cid>/batch/enqueue`, and `POST /api/batch/enqueue` all call `_read_json_body()` (`256 KiB` cap) and **fail immediately with HTTP 413 `PAYLOAD_TOO_LARGE`**!
   - **Architectural Fix:** Introduce `MAX_EPISODE_JSON_BODY_BYTES: int = 16 * 1024 * 1024` (`16 MiB`, sufficient for `> 2,000` full Ref2VA clips while preserving strict memory bounding) and add optional `max_bytes: int = MAX_JSON_BODY_BYTES` to `_read_json_body()`. Pass `max_bytes=MAX_EPISODE_JSON_BODY_BYTES` on all 5 episode-manifest JSON routes while keeping the tight `256 KiB` ceiling on small metadata routes.

2. **V8 Half-Up vs. Python Banker's-Rounding Drift Across `243f`, `255f`, and `204f` (Empirically Verified in Node v24.9.0 vs. Python 3):**
   - Python's `round()` uses IEEE-754 **round-half-to-even** (`platodoom/channels.py`), whereas JS `.toFixed()` and `Math.round()` use **round-half-away-from-zero / toward `+∞`**. Empirical probing proved three silent divergences:
     - `243 / 24.0 = 10.125`: Python `clip_duration_for_frames(243) == 10.12` vs. JS `(243 / 24.0).toFixed(2) == "10.13"`. On chained `10s` (`window_frames=243`), JS computes `maxCutSec = 9.63` instead of Python's `9.62`, causing JS to accept `[Shot 2] At 00:09.630` and Python `publish` to reject it with HTTP 400 `INVALID_SHOT_TIMECODE`! Same `+0.01s` drift on unchained `10s` `Middle Frame` (`9.63 > 9.62` -> `INVALID_KEYFRAME_TIMESTAMP`).
     - `255 / 24.0 = 10.625`: Python `10.62` vs. JS `"10.63"`, producing `maxMid = 10.13 > 10.12` (`INVALID_KEYFRAME_TIMESTAMP`).
     - `204f` chained (`vis = 8.50`): Python `default_middle_keyframe_sec()` computes `round(8.5) / 2.0 == 4.0` vs. JS `Math.round(8.5) / 2.0 == 4.5`.
   - **Architectural Fix:** Implement deterministic `kcRoundHalfToEven(val, decimals = 2)` in Studio JS and route `kcDurationForFrames`, `kcMaxMiddleSecForClip`, `kcDefaultMiddleSec`, and `maxCutSec` through it — empirically verified to match Python `platodoom/channels.py` with **100% bit-exact parity across all 16 valid frame counts (`56..362`)**.

3. **Numeric Precision, HTML5 Input Step Validation & EC-03 Legacy `22f` Fail-Fast Preservation:**
   - **`.toFixed(1)` Middle-Frame Rounding Breach:** `(4.25 - 0.5).toFixed(1) === "3.8" > 3.75` and `(12.75 - 0.5).toFixed(1) === "12.3" > 12.25` trigger HTTP 400 `INVALID_KEYFRAME_TIMESTAMP`. All `Middle Frame` bounds/clamps MUST use `.toFixed(2)` and `kfInp.step = "0.01"` (preventing HTML5 native `stepMismatch` on `3.75`, `5.88`, `9.62`, `10.12`, `12.25`, `14.58`).
   - **`.toFixed(2)` Chained Lower Cut Bound Breach:** `(39 / 24.0 + 0.5).toFixed(2) === "2.13"` falsely rejects valid `[Shot 2] At 00:02.125`. Chained `minCutSec` MUST use `.toFixed(3)` (`2.125` exact).
   - **EC-03 Fail-Fast Contract (`POST /clips/compile` + JS Guards):** `POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:25124`) currently drops `body["continuation"]`, masking legacy `22f` / non-`51m` / `> 362f` payloads and clobbering valid optional `153f`/`255f` extensions. Forwarding `continuation=body["continuation"] if "continuation" in body else None` restores fail-fast HTTP 400 validation via Part 1's `resolve_clip_continuation()`. On the client, `reindexKcDraftClips` / `renderKcDraft` MUST NOT silently mutate an existing `overlap_frames === 22` clip to `39`; instead, `checkRef2vaTechnicalGuards` surfaces a fail-fast `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` guard error, while clicking `Re-Roll Clip` omits the stale `22f` continuation so the server recompiles cleanly onto `39f`/`51m`!

4. **CSS Grid/Flex Containment & Duplicate Guard Elimination at `30–105+` Clips:**
   - `.panel` (`L4442`) needs `min-width: 0;` alongside `.stage-stack` (`L4857`) so a horizontally scrollable `#kcArcStrip` (`105` segments) can NEVER expand the CSS grid track past `window.innerWidth`.
   - `.clip-list` (`L5133`) needs bounded vertical scrolling (`max-height: min(72vh, 860px); overflow-y: auto; overscroll-behavior: contain;`) paired with **`flex-shrink: 0;`** on `.clip-card` (`L5134`) so `.approve-bar` stays immediately reachable without crushing card heights.
   - `renderKcDraft` (`L14843, L14861`) contains a dead `allClipsHealthy` variable left over from FS-034 that redundantly invokes `checkRef2vaTechnicalGuards(c)` on every clip before `updateClipGuardChips` runs it a second time. Removing that dead pre-pass cuts `renderKcDraft` CPU cost in half for `100+` clip episodes.

---

## 2. Scope Boundaries & Protected Subsystems (Strict Non-Modification Contract)

### 2.1 Files Authorized for Stage 3 (`architecture-implementer`) Modification
1. `platodoom/films.py` — HTTP route fixes, `MAX_EPISODE_JSON_BODY_BYTES`, CSS containment/scrolling, Studio HTML copy, and embedded JS `{Custom Clip Builder}` logic.
2. `tests/test_fs038_part1_compiler_and_studio.py` — update `test_07_studio_js_syntax_and_runtime_mirror_parity` from removed FS-038 `KC_MAX_CHAIN_RUN_FRAMES` / `22f` (`00:01.420`, `00:10.330`) assertions to FS-042 `39f`/`51m` (`00:02.125`, `00:09.620`) assertions.
3. `tests/test_fs042_part2_custom_clip_builder_ui.py` *(NEW)* — comprehensive HTTP route, V8 JS runtime parity, regression, and live headless Chromium Playwright E2E test suite.

### 2.2 Strictly Protected / Untouched Boundaries (DO NOT EDIT)
- **Part 1 Domain Modules (Reuse Directly, Zero Edits):** `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `tests/test_fs042_part1_relay_grid_and_caps.py`.
- **Parts 3 & 4 / Other Subsystems:** `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `platodoom/voice_studio.py`, `platodoom/image_studio.py`, `platodoom/bundle.py`, `web/`, `bin/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*`.
- **Untouched Modes & Tabs Inside `platodoom/films.py`:**
  - `Reference Library` (`#wsTabRefs`, `#referenceLibraryView` `L6209–L6421`).
  - `Seed Bank Montage` (`#kcMontageComposerWrap`, `#kcClipCountGroup` `3..8`, `default_clip_count`, `KC_FRAME_LADDER` `56..124f`, `compileKcEpisode()`, `POST /api/channels/<cid>/compile`).
  - `Character Swap` (`#characterSwapWorkspaceBody`, `SWAP_PROFILES`, `estimateRelayWindowsJS` `L17267` `124 - 18` Relay 2.0 swap window math — UNRELATED to Ref2VA episode chaining!).
  - `Image Studio` (`#wsTabImageStudio`, `#imageStudioView`, `/api/image-studio/*`, `1440p` resolution regex `L19075`).
  - `Voice Studio` (`#wsTabVoiceStudio`, `#voiceStudioView`, `/api/voice-studio/*`, `60s min clean speech` LoRA meter `L7805, L7810, L21462`).
  - **FS-034 Declutter Invariants (`tests/test_fs034_studio_declutter_and_previews.py` `L350–L520`):** Zero banned markup/symbols reintroduced; all required control IDs and JS helper signatures preserved.

---

## 3. End-to-End Runtime Architecture & Dataflow

```mermaid
flowchart TD
    subgraph UI["Browser SPA (platodoom/films.py -> _render_studio_html)"]
        A["#kcCustomClipComposer\n(1..9 visual refs, 0..3 voices,\n#ccFramesSelect dynamic labels,\n#ccChainCheck unlimited on Clip #2..N)"]
        B["JS Relay Math Engine\nkcRoundHalfToEven + KC_CHAIN_CONTINUATION (39f/51m)\nkcResolveContinuation / kcDefaultMiddleSec /\nkcMaxMiddleSecForClip / kcClampMiddleFramesForClip"]
        C["compileAndAddCustomClip()\n(zero >=24 cap; no chain_run_prior_frames)"]
        D["reindexKcDraftClips()\n(Clip #1 auto-unchain; unlimited chains;\nC_start root seed sync; preserve 153f/255f;\nfail-fast preserve legacy 22f)"]
        E["renderKcDraft()\n(#kcArcStrip horizontal scroll >8 clips;\n#kcClipList bounded vertical scroll;\ntransparent chained labels & footers;\n#kcDraftEpisodeId live runtime summary)"]
        F["checkRef2vaTechnicalGuards()\n([Shot N] in [2.125s, win-0.50s];\nlegacy 22f fail-fast guard chip)"]
    end

    subgraph HTTP["FilmsLocalServer Loopback API (platodoom/films.py)"]
        R1["POST /api/channels/<cid>/clips/compile\n(_parse_strict_clip_index >=1;\nforwards body['continuation'])"]
        R2["POST /api/channels/<cid>/reroll-clip\n(_read_json_body max_bytes=16 MiB)"]
        R3["POST /api/channels/<cid>/episodes/publish\n(_read_json_body max_bytes=16 MiB)"]
        R4["POST /api/channels/<cid>/colab/launch\n& /batch/enqueue\n(_read_json_body max_bytes=16 MiB)"]
    end

    subgraph P1["Merged Part 1 Domain Layer (Untouched — Reused Directly)"]
        M1["platodoom/episode_compiler.py\ncompile_single_custom_clip()\nreroll_single_clip()"]
        M2["platodoom/channels.py\nresolve_clip_continuation()\nvalidate_clip_frame_roles()\nvalidate_detailed_description_shot_timecodes()\nvalidate_episode_manifest()"]
        M3["ChannelGCSStore\n{GCS Single Source of Truth}\nchannels/<cid>/episodes/<ep_id>/episode.json"]
    end

    A <--> B
    A --> C
    C -->|"POST JSON (1 clip)"| R1
    R1 --> M1 --> M2
    M1 -->|"compiled clip (6-key continuation)"| C
    C --> D --> E
    E <--> B
    E --> F
    E -->|"Re-Roll Clip (1..N)"| R2 --> M1
    E -->|"Publish to GCS (1..105+ clips)"| R3 --> M3 --> M2
    E -->|"Launch / Enqueue"| R4 --> M3
```

### 3.1 Canonical Choice A Mathematical Contract (Python & JS Exact Parity Table)

| Mode | `num_frames` | `overlap_frames` | `extension_frames` | `window_frames` | Visible Dur (`sec`) | Window Dur (`sec`) | `Middle Frame` Range (`[0.50, vis-0.50]`) | Default `Middle Frame` (`sec`) | Valid `[Shot N]` Cut Range |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| Unchained `5s` | `124` | — | — | `124` | `5.00` | `5.00` | `[0.50, 4.50]` | `2.50` | `[0.50, 4.50]` |
| Unchained `10s` | `243` | — | — | `243` | `10.12` | `10.12` | `[0.50, 9.62]` | `5.00` | `[0.50, 9.62]` |
| Unchained `15s` | `362` | — | — | `362` | `15.08` | `15.08` | `[0.50, 14.58]` | `7.50` | `[0.50, 14.58]` |
| Chained `5s` (canonical) | `124` | `39` | `102` | `141` | `4.25` | `5.88` | `[0.50, 3.75]` | `2.00` | `[2.125, 5.38]` |
| Chained optional `51×3` | `124`/`243`/`362` | `39` | `153` | `192` | `6.38` | `8.00` | `[0.50, 5.88]` | `3.00` | `[2.125, 7.50]` |
| Chained `10s` (canonical) | `243` | `39` | `204` | `243` | `8.50` | `10.12` | `[0.50, 8.00]` | `4.00` | `[2.125, 9.62]` |
| Chained optional `51×5` | `124`/`243`/`362` | `39` | `255` | `294` | `10.62` | `12.25` | `[0.50, 10.12]` | `5.50` | `[2.125, 11.75]` |
| Chained `15s` (canonical) | `362` | `39` | `306` | `345` | `12.75` | `14.38` | `[0.50, 12.25]` | `6.50` | `[2.125, 13.88]` |

All chained `continuation` objects emitted by JS and Python contain the exact 6 canonical keys:
```json
{
  "overlap_frames": 39,
  "extension_frames": 102 | 153 | 204 | 255 | 306,
  "window_frames": 141 | 192 | 243 | 294 | 345,
  "overlap_video_tokens": 12,
  "overlap_audio_tokens": 65,
  "seam_video_holdback_frames": 5
}
```

---

## 4. Discrete Modules & Function Responsibilities

All production edits are modularized into **6 logical units inside `platodoom/films.py`** plus **2 test modules**.

### Module M1 — Python HTTP Request Bounds & Validation (`platodoom/films.py`)

| Symbol / Location | Responsibility | Input Data Structure | Output / Error Contract |
|---|---|---|---|
| `MAX_EPISODE_JSON_BODY_BYTES` (`~L75`) | Module-level constant bounding episode manifest JSON payloads (`16 * 1024 * 1024` = `16 MiB`). Keeps `MAX_JSON_BODY_BYTES = 256 * 1024` untouched for small routes. | N/A | `int` (`16_777_216`) |
| `_parse_strict_clip_index(raw_val: Any) -> int` (module helper near `FilmsLocalServer`) | Strict fail-fast parser for `clip_index` in HTTP payloads. Accepts `None` / `""` -> `1`; accepts integer or integer string `>= 1` with **zero upper bound** (`1`, `25`, `40`, `105`, ...). | `raw_val: Any` | `int >= 1`; raises `FilmsValidationError("INVALID_CLIP_INDEX", ..., status_code=400)` on `bool`, `< 1`, `float` non-integer, or malformed string (never silently coerces `0 -> 1` or throws HTTP 500 `ValueError`). |
| `Handler._read_json_body(self, *, max_bytes: int = MAX_JSON_BODY_BYTES) -> Dict[str, Any]` (`L24180`) | Reads bounded JSON request object using caller-supplied `max_bytes`. | `max_bytes: int` | `Dict[str, Any]`; raises HTTP `413 PAYLOAD_TOO_LARGE` if `Content-Length > max_bytes`, HTTP `400 INVALID_JSON` on parse/type error. |
| `POST /api/channels/<cid>/clips/compile` (`L25094–L25156`) | Single-clip `{Custom Clip Builder}` route. Calls `_parse_strict_clip_index(body.get("clip_index"))`, forwards `continuation=body["continuation"] if "continuation" in body else None` directly to `compile_single_custom_clip(...)`, and passes `chain_run_prior_frames=0` (backward-compatible no-op; ignores any legacy client field without throwing `ValueError`). | JSON body `{visual_references, voice_references, situation, raw_prompt, verbatim, num_frames, chain_from_previous, previous_clip, continuation?, clip_index?, ...}` | HTTP `200` compiled clip dict with 6-key `continuation` (when chained); fails fast HTTP `400` (`INVALID_CLIP_INDEX`, `INVALID_CHAIN_ON_FIRST_CLIP`, `CHAIN_START_FRAME_CONFLICT`, `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`, `INVALID_RELAY_CONTINUATION_GRID`, `INVALID_KEYFRAME_TIMESTAMP`, `INVALID_SHOT_TIMECODE`). |
| Episode Manifest Routes (`L25521`, `L25617`, `L25845`, `L25922`, `L26266`) | Upgrade `self._read_json_body()` -> `self._read_json_body(max_bytes=MAX_EPISODE_JSON_BODY_BYTES)` on `POST /api/channels/<cid>/reroll-clip`, `POST /api/channels/<cid>/episodes/publish`, `POST /api/channels/<cid>/colab/launch`, `POST /api/channels/<cid>/batch/enqueue`, and `POST /api/batch/enqueue`. | Full episode `draft` / `manifest` JSON (`1..105+` clips) | HTTP `200` on `1..105+` clip manifests (`0.5–16 MiB`); HTTP `413 PAYLOAD_TOO_LARGE` only above `16 MiB`. |

### Module M2 — Responsive CSS Layout & Container Containment (`platodoom/films.py` `<style>`)

| Selector / Location | Exact CSS Update | Physical Layout Guarantee |
|---|---|---|
| `.panel` (`L4442`) | Add `min-width: 0;` alongside `overflow: hidden;`. | Prevents horizontal flex/grid blowouts when `#kcArcStrip` holds `30–105+` fixed-min-width segments inside `.studio-grid`. |
| `.arc-strip` (`L5114`) | Add `max-width: 100%; overscroll-behavior-x: contain;` (retains `display: flex; gap: 5px; overflow-x: auto;`). | Confines horizontal timeline scrolling strictly inside the panel (`document.documentElement.scrollWidth <= window.innerWidth`). |
| `.clip-list` (`L5133`) | Set `display: flex; flex-direction: column; gap: 12px; max-height: min(72vh, 860px); overflow-y: auto; overscroll-behavior: contain; padding-right: 6px;`. | Keeps `30–105+` clip drafts compactly scrollable (`scrollHeight > clientHeight`) while keeping `.approve-bar` (`Publish to GCS`, `Open in Colab`, `Auto-Run`) immediately reachable. |
| `.clip-card` (`L5134`) | Add `flex-shrink: 0;`. | **Mandatory** for `flex-direction: column` scrolling; prevents Chromium from vertically squashing clip cards to fit `max-height`. |

### Module M3 — Studio HTML Copy & Static Markup (`platodoom/films.py` `<body>`)

| Element / Location | Current Stale Text | Required FS-042 Part 2 Text |
|---|---|---|
| `#chEpisodeModeToggle` option `custom_clip_builder` (`L6494`) | `Custom Clip Builder (1&ndash;24 Clips)` | `Custom Clip Builder (Unlimited Clips)` |
| `#chEpisodeModeToggle` `.toggle-hint` (`L6498`) | `Custom Builder authors 1&ndash;24 independent clips directly...` | `Custom Builder authors unlimited independent or chained clips directly. Montage draws 1 distinct seed per clip. Continuous builds around one shared premise.` |
| `#kcBuilderModeCustomBtn` (`L6801`) | `Custom Clip Builder (1&ndash;24 Clips)` | `Custom Clip Builder` |
| `#ccChainLabel` `title` (`L6875`) | `Continue seamlessly from the previous clip's 22-frame latent tail (max 60s / 1,440f continuous chain run)` | `Continue seamlessly from the previous clip's 39-frame latent tail (unlimited continuous relay chain; net +4.25s / +8.50s / +12.75s)` |
| `#kcClipList` initial empty state (`L7002–L7003`) | `Compile or Author a 1&ndash;24 Clip Ref2VA Episode` / `author 1&ndash;24 independent clips directly` | `Compile or Author a Ref2VA Episode` / `Use <strong>Custom Clip Builder</strong> to author unlimited independent or chained clips directly, or <strong>Seed Bank Montage</strong> to generate a multi-clip montage from GCS <code>refs/</code>.` |
| `#newChannelModal` Ref2VA card description (`L7903`) | `1&ndash;24 clip Custom Builder or Seed Bank Montage...` | `Unlimited Custom Clip Builder or Seed Bank Montage, 9:16 default, 30-Step Realism / 8-Step Ref2V Turbo` |

*(Note: `#ccFramesSelect` static initial `<option>` values remain `"124"`, `"243"`, `"362"` with unchained labels `"5s (124f)"`, `"10s (243f)"`, `"15s (362f)"` because new clips always start with `chainFromPrevious = false`; JS dynamically switches labels whenever Chain is toggled ON.)*

### Module M4 — Embedded JS Choice A Relay Math & Formatting Helpers (`platodoom/films.py` `L10343–L10530`)

| Symbol | Exact Signature & Responsibility | Input -> Output Contract |
|---|---|---|
| Choice A Constants | **Remove** `KC_MAX_CHAIN_RUN_FRAMES = 1440`, `kcComputeTrailingChainFrames`, and `kcComputeChainRunFramesIfEnabled`. **Define:** `KC_CONTINUATION_OVERLAP_FRAMES = 39`, `KC_LEGACY_CONTINUATION_OVERLAP_FRAMES = 22`, `KC_CONTINUATION_OVERLAP_VIDEO_TOKENS = 12`, `KC_CONTINUATION_OVERLAP_AUDIO_TOKENS = 65`, `KC_CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES = 5`, `KC_VALID_CHAIN_EXTENSION_FRAMES = [102, 153, 204, 255, 306]`, and 6-key `KC_CHAIN_CONTINUATION` (`124 -> 102/141`, `243 -> 204/243`, `362 -> 306/345`). | Authoritative 1:1 mirror of `platodoom/channels.py`. |
| `KC_CUSTOM_FRAME_PRESETS` | Add `chainedLabel` alongside `label`: `124 -> "5s (4.25s chained) · 102f"`, `243 -> "10s (8.50s chained) · 204f"`, `362 -> "15s (12.75s chained) · 306f"`. Unchained `label` remains `"5s (124f)"`, `"10s (243f)"`, `"15s (362f)"`. | Matches literal substrings `"5s (4.25s chained)"`, `"10s (8.50s chained)"`, `"15s (12.75s chained)"` AND displays exact extension frame count. |
| `kcRoundHalfToEven(val, decimals = 2)` | IEEE-754 banker's rounding using `toPrecision(12)` tie detection. | `(10.125, 2) -> 10.12`, `(10.625, 2) -> 10.62`, `(8.5, 0) -> 8`, `(12.75, 0) -> 13`. |
| `kcDurationForFrames(frames)` | `f === 124 ? 5.0 : kcRoundHalfToEven(f / 24.0, 2)`. | Bit-exact match with `platodoom/channels.py:clip_duration_for_frames` for all 16 frame values. |
| `kcIsLegacyContinuation(cont)` | Returns `Boolean(cont && typeof cont === "object" && Number(cont.overlap_frames) === KC_LEGACY_CONTINUATION_OVERLAP_FRAMES)`. | `boolean` — guards against silent `22f -> 39f` mutation (EC-03). |
| `kcResolveContinuation(frames, chained, existingCont = null)` | If `!chained`, returns `null`. If `existingCont` has `overlap_frames === 39` and `extension_frames` in `KC_VALID_CHAIN_EXTENSION_FRAMES` (`39 + ext <= 362`), returns normalized 6-key dict preserving `ext` (`153f`/`255f` intact!). Otherwise resolves canonical 6-key copy from `KC_CHAIN_CONTINUATION[Number(frames || 124)] || KC_CHAIN_CONTINUATION[124]`. | `null` or `{overlap_frames: 39, extension_frames, window_frames, overlap_video_tokens: 12, overlap_audio_tokens: 65, seam_video_holdback_frames: 5}`. |
| `kcVisibleFramesForClip(frames, chained, existingCont = null)` | Returns `cont.extension_frames` when chained (respecting `existingCont` `153f`/`255f`), else `Number(frames || 124)`. | `number` (`102|153|204|255|306` chained; `56..362` unchained). |
| `kcVisibleDurationForClip(frames, chained, existingCont = null)` | `kcDurationForFrames(kcVisibleFramesForClip(frames, chained, existingCont))`. | `number` (`4.25|6.38|8.50|10.62|12.75` chained; `5.0|10.12|15.08` unchained). |
| `kcWindowDurationForClip(frames, chained, existingCont = null)` | Returns `kcDurationForFrames(cont.window_frames)` when chained, else `kcDurationForFrames(frames)`. | `number` (`5.88|8.00|10.12|12.25|14.38` chained). |
| `kcMaxMiddleSecForClip(frames, chained, existingCont = null)` | `kcRoundHalfToEven(Math.max(0.5, kcVisibleDurationForClip(frames, chained, existingCont) - 0.5), 2)`. | `number` (`3.75|5.88|8.00|10.12|12.25` chained; `4.50|9.62|14.58` unchained). |
| `kcDefaultMiddleSec(frames, chained, existingCont = null)` | Unchained: `124->2.5, 243->5.0, 362->7.5`. Chained/general: `vis = kcVisibleDurationForClip(...)`, `maxMid = kcMaxMiddleSecForClip(...)`, `mid = kcRoundHalfToEven(vis, 0) / 2.0`, return `kcRoundHalfToEven(Math.max(0.5, Math.min(maxMid, mid)), 2)`. | `number` (`2.0|3.0|4.0|5.5|6.5` chained; `2.5|5.0|7.5` unchained — 100% identical to Python `default_middle_keyframe_sec`). |
| `kcClampMiddleFramesForClip(refs, frames, chained, existingCont = null)` | Clamps every `middle_frame` ref into `[0.5, kcMaxMiddleSecForClip(...)]` rounded via `kcRoundHalfToEven(..., 2)` (NOT `.toFixed(1)`!). | Mutates `r.keyframe_time_sec` in place; never emits `3.8` or `12.3`. |
| `kcCustomFrameOptionLabel(frames, chained, existingCont = null)` | Returns transparent duration label for `<select>` options. For canonical presets (`124`, `243`, `362`) when chained without custom `153f`/`255f`, returns `preset.chainedLabel` (`"5s (4.25s chained) · 102f"` etc.); for optional `153f`/`255f`, returns `"6.38s chained · 153f"` / `"10.62s chained · 255f"`; when unchained, returns `preset.label`. | `string` |
| `kcFormatCustomModePill(clipCount)` | Returns `` `Custom Clip Builder · ${cnt} ${cnt === 1 ? "Clip" : "Clips"}` ``. Used by `setKcBuilderMode` (`L11093`), `reindexKcDraftClips` (`L11616`), `updateKcComposerButtons` (`L12018`). | `string` (zero `/24 Clips`!). |
| `kcFormatRuntimeSummary(totalSec)` | Formats total visible episode runtime: `< 60s` -> `"42.5s"`, `>= 60s` -> `"2m 15.8s"`, `>= 3600s` -> `"1h 12m 04s"`. | `string` |

### Module M5 — Embedded JS Composer, Draft Reindex, Re-Roll & Technical Guards (`platodoom/films.py`)

| Function / Location | Exact Required Behavioral Updates |
|---|---|
| `renderCustomClipComposer()` (`L11118–L11578`) | 1. Remove `trailingChainFrames`, `nextExtFrames`, `chainWouldExceedCap`, `chainDisabled`, and `"Chain limit 60s reached — leave OFF for a fresh cut"`. Gate `#ccChainLabel`/`#ccChainCheck` **strictly** on `isFirstClip = existingDraftClips.length === 0`. Clear & hide `#ccChainLimitNote`.<br>2. Dynamically sync `#ccFramesSelect` `<option>` text labels on every render using `kcCustomFrameOptionLabel(Number(opt.value), Boolean(cc.chainFromPrevious))` while keeping `opt.value` (`"124"`, `"243"`, `"362"`) and selected `cc.frames` intact.<br>3. Use `ccMaxMidSec = kcMaxMiddleSecForClip(cc.frames || 124, Boolean(cc.chainFromPrevious))`, `kfInp.step = "0.01"`, `kfInp.max = ccMaxMidSec.toFixed(2)`, and `.toFixed(2)` formatting/clamping.<br>4. Remove `atMaxClips = curDraftLen >= 24` and `"Max 24 Clips Reached"` from `#ccCompileAddBtn`.<br>5. Preserve `start_frame` mutual exclusion (`opt.disabled = true` when `cc.chainFromPrevious` is ON). |
| `reindexKcDraftClips()` (`L11579–L11618`) | 1. Remove `curChainRunFrames` and `KC_MAX_CHAIN_RUN_FRAMES` reset check.<br>2. Enforce Clip #1 invariant: when `idx === 0`, always set `clip.chain_from_previous = false`, `clip.continuation = null`, `clip.duration_sec = kcDurationForFrames(nf)`, and establish `curChainRootSeed = validSeed`.<br>3. When `idx > 0 && wantChain`: if `kcIsLegacyContinuation(clip.continuation)` preserve `clip.continuation` without silent `22 -> 39` shift; otherwise set `clip.continuation = kcResolveContinuation(nf, true, clip.continuation)` and `clip.duration_sec = kcVisibleDurationForClip(nf, true, clip.continuation)`; unconditionally propagate `curChainRootSeed` across **all** contiguous chained followers (`2..N`, unlimited).<br>4. Keep `clip_id = "clip_" + String(idx + 1).padStart(2, "0")` (`clip_01..clip_99`, `clip_100`, `clip_105`) and update `#kcModePill` via `kcFormatCustomModePill(kcState.draft.clips.length)`. |
| `compileAndAddCustomClip()` (`L11717–L11880`) | 1. Remove `if (existingClips.length >= 24)` guard (`L11730–L11732`).<br>2. Remove `chain_run_prior_frames` from `/clips/compile` request JSON (`L11766`).<br>3. Preserve reset of `cc.chainFromPrevious = false` after adding clip. |
| `checkRef2vaTechnicalGuards(clip)` (`L14172–L14430`) & `updateClipGuardChips(guardsEl, clip)` (`L14432–L14550`) | 1. Detect `legacyOverlapError`: if `Boolean(clip && clip.chain_from_previous) && kcIsLegacyContinuation(clip.continuation)`, set `legacyOverlapError = "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED: Legacy 22f overlap — Re-Roll Clip to recompile on FS-042 39f/51m grid"`, include `!legacyOverlapError` in `allOk`, and render a `.guard-err` chip in `updateClipGuardChips`.<br>2. Update `[Shot N]` cut bounds: pass `clip && clip.continuation` into `kcResolveContinuation` and `kcWindowDurationForClip`; fallback `ovFrames = KC_CONTINUATION_OVERLAP_FRAMES` (`39`, not `22`); `minCutSec = isChainedClip ? Number(((ovFrames / 24.0) + 0.5).toFixed(3)) : 0.5` (`2.125` exact); `maxCutSec = kcRoundHalfToEven(axisDur - 0.5, 2)` (`5.38/7.50/9.62/11.75/13.88`); format early-cut error with `minCutSec.toFixed(3)` when chained (`2.125s`) and `.toFixed(2)` when unchained (`0.50s`). |
| `renderKcDraft()` (`L14788–L15525`) | 1. Update empty state HTML (`L14803`) removing `1–24` copy.<br>2. Update `#kcColabWallClockWarn` (`L14810–L14830`): use `passWin <= 124 (1.0) / <= 141 (1.2) / <= 192 (2.1) / <= 243 (3.47) / <= 294 (5.2) / else (7.43)`, pass `c.continuation` into `kcResolveContinuation`, format `>= 60m` as `Xh Ym`, and reference per-clip GCS relay checkpoints.<br>3. Remove dead `allClipsHealthy` / duplicate `checkRef2vaTechnicalGuards(c)` call (`L14843, L14861`). Pass `c.continuation` into `kcVisibleDurationForClip` and only fill missing `c.continuation` when `!c.continuation` (preserving legacy `22f` and optional `153f`/`255f`).<br>4. Update `#kcDraftEpisodeId` (`L14863`): `` `${draft.episode_id || "draft"} · ${draft.clips.length} ${draft.clips.length === 1 ? "clip" : "clips"} · ${kcFormatRuntimeSummary(totalSec)}` ``.<br>5. Responsive `#kcArcStrip` (`L14887–L14891`): for `<= 8` clips keep `seg.style.flex = "${cVisFrames} 1 0"; seg.style.minWidth = "0"`; for `> 8` clips set `seg.style.flex = "0 0 auto"; seg.style.minWidth = "${Math.round(96 + (cVisFrames / 362) * 72)}px";` so `30–105+` segments remain legible and horizontally scrollable.<br>6. Per-clip `frameSel` (`L14937–L14954`): when `isCustomBuilderDraft`, label canonical options via `kcCustomFrameOptionLabel(opt.frames, isChained)`. If a chained clip carries optional `153f`/`255f`, prepend/select a dedicated option `"custom_ext"` displaying `kcCustomFrameOptionLabel(cFrames, true, clip.continuation)` so its exact net duration is transparent; on `"change"` to `"124"|"243"|"362"`, compute fresh `kcResolveContinuation(nf, Boolean(clip.chain_from_previous), null)` and clamp middle frames.<br>7. `chainBadge.title` (`L14969`): display actual `ovF` (`39f`) and `winF` (`ovF + cVisFrames`), never hardcoded `22f`.<br>8. Per-clip `clipChainCb` (`L15053–L15089`): remove `mergedIfOn` and `chainDisabled` completely (`disabled = false` unconditionally for every `clipArrIdx >= 1`); update tooltip to `39-frame latent tail (unlimited continuous relay chain; disables Start Frame on this clip)`.<br>9. Per-clip `Middle Frame` `<input>` (`L15149, L15203–L15237`): use `kcMaxMiddleSecForClip(cFrames, isChained, clip.continuation)`, `step = "0.01"`, and `.toFixed(2)` clamping/formatting.<br>10. Footer `specSpan` (`L15360`): when `isChained`, display `+${cVisFrames}f (${cDur.toFixed(2)}s chained · ${cWinFrames}f win) @ 24fps`; when unchained, keep `${cFrames}f @ 24fps`. |
| `rerollKcClip(clipIndex, btnEl)` (`L16225–L16255`) | Pass `continuation: (targetClip && targetClip.chain_from_previous && targetClip.continuation && !kcIsLegacyContinuation(targetClip.continuation)) ? targetClip.continuation : undefined` in the `/reroll-clip` JSON body so optional `153f`/`255f` extensions survive re-rolls while legacy `22f` clips cleanly recompile onto `39f`/`51m`. |

### Module M6 — Verification Suites (`tests/`)

| File | Exact Test Responsibilities |
|---|---|
| `tests/test_fs038_part1_compiler_and_studio.py` *(UPDATE)* | Update `test_07_studio_js_syntax_and_runtime_mirror_parity`: (a) assert `KC_MAX_CHAIN_RUN_FRAMES` is **absent** from Studio JS; (b) extract `KC_CONTINUATION_OVERLAP_FRAMES`, `KC_LEGACY_CONTINUATION_OVERLAP_FRAMES`, `KC_CONTINUATION_OVERLAP_VIDEO_TOKENS`, `KC_CONTINUATION_OVERLAP_AUDIO_TOKENS`, `KC_CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES`, `KC_VALID_CHAIN_EXTENSION_FRAMES`, `KC_CHAIN_CONTINUATION`, `kcRoundHalfToEven`, `kcIsLegacyContinuation`, `kcMaxMiddleSecForClip`, `kcDefaultMiddleSec`; (c) verify chained `10s` (`243f`, window `10.12s`) rejects `00:01.800`, accepts `00:02.125` & `00:09.620`, and rejects `00:09.630` & `00:09.800`; (d) preserve all existing FS-038 assertions (`syncedSeeds`, `assetSetIds`, `recompactedKinds`, semantic & retention guards). |
| `tests/test_fs042_part2_custom_clip_builder_ui.py` *(NEW)* | 1. **Static HTML & V8 Syntax Contract:** `node --check` on embedded `<script>`; zero `Max 24 Clips Reached`, `/24 Clips`, `1–24 Clips`, `KC_MAX_CHAIN_RUN_FRAMES`, `Chain limit 60s`, `22-frame latent tail`, `overlap=22f`; Voice Studio `60s min` & Seed Bank Montage `3..8` preserved untouched.<br>2. **Node-vs-Python Exhaustive Math & Guard Parity (16/16 frame counts):** Verify `kcDurationForFrames`, `kcResolveContinuation` (including `153f`/`255f` preservation & 6-key shape), `kcVisibleDurationForClip`, `kcWindowDurationForClip`, `kcDefaultMiddleSec`, `kcMaxMiddleSecForClip`, `kcClampMiddleFramesForClip`, `checkRef2vaTechnicalGuards` (`[2.125s, 5.38|7.50|9.62|11.75|13.88s]`, legacy `22f` fail-fast error), `reindexKcDraftClips` (40-clip continuous chain + Clip #1 auto-unchain + seed sync + `clip_105` ID formatting).<br>3. **Live Loopback `FilmsLocalServer` HTTP API Integration (Isolated Fake GCS):** `POST /clips/compile` with `clip_index=25`, `40`, `105` + `chain_from_previous=true` returns `200 OK` with 6-key `39f`/`51m` continuation; optional `153f`/`255f` preserved; EC-03 fail-fast HTTP `400` on `overlap_frames=22` (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED`), `extension_frames=119` (`INVALID_RELAY_CONTINUATION_GRID`), `extension_frames=357` (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`), `clip_index=0`/`"abc"` (`INVALID_CLIP_INDEX`); `POST /episodes/publish` & `POST /reroll-clip` succeed on a full **`105`-clip (`> 256 KiB` payload, EC-10 + EC-12 mixed unchained + multi-chain runs)** draft.<br>4. **Live Headless Chromium Playwright E2E (Real `FilmsLocalServer` + Fake GCS, `0` JS Console/Page Errors):**<br>   - Load `Channels Studio` -> `Custom Clip Builder`; verify zero `1–24` / `/24 Clips` text.<br>   - Author/load a **`28`-clip draft** including **`8+` consecutive chained `15s` clips (`> 90s` / `> 1,440f` continuous run)** -> assert `#kcModePill` reads `Custom Clip Builder · 28 Clips`, `#ccCompileAddBtn` is NOT disabled with `Max 24 Clips Reached`, `#ccChainCheck` stays enabled with zero `60s` cap warning, toggling `#ccChainCheck` ON updates `#ccFramesSelect` options to display `5s (4.25s chained)` / `10s (8.50s chained)` / `15s (12.75s chained)` and toggling OFF restores `5s (124f)` / `10s (243f)` / `15s (362f)`.<br>   - Verify `Middle Frame` default (`2.00`/`4.00`/`6.50`) & upper clamp (`3.75`/`8.00`/`12.25`) + chained `[Shot N]` live guard chips (`00:01.800` error -> `00:02.125` OK -> `00:13.880` OK -> `00:14.100` error).<br>   - Move a chained clip into position #1 (and delete Clip #1) -> assert new Clip #1 automatically flips `chain_from_previous` OFF and syncs root seed to chained followers.<br>   - Stress-load **`105` clips** -> assert `#kcClipList` scrolls cleanly (`scrollHeight > clientHeight`), `.approve-bar` is visible/reachable, `#kcArcStrip` scrolls horizontally (`scrollWidth > clientWidth`) with **zero page-level horizontal overflow** (`document.documentElement.scrollWidth <= window.innerWidth`), and live `Publish to GCS` succeeds (`200 OK`)!<br>   - Click through `Reference Library`, `Seed Bank Montage` (assert `3..8` clip buttons intact), `Image Studio`, and `Voice Studio` tabs -> assert clean render & **zero console/page errors**. |

---

## 5. Dependency Graph & Execution DAG

```mermaid
flowchart LR
    S1["Step 1 (Sequential)\nM1: Python HTTP Routes\n& MAX_EPISODE_JSON_BODY_BYTES\nin platodoom/films.py"]
    S2["Step 2 (Sequential)\nM2 + M3: CSS Scrolling/Containment\n& HTML Copy Updates\nin platodoom/films.py"]
    S3["Step 3 (Sequential)\nM4: JS Relay Math, Banker's Rounding\n& Formatting Helpers\nin platodoom/films.py"]
    S4["Step 4 (Sequential)\nM5: Composer, Reindex, Draft Cards,\nGuards & Re-Roll Updates\nin platodoom/films.py"]
    S5["Step 5 (Gate)\nV8 Syntax Check (node --check)\n& Stale-String Grep Audit"]
    S6A["Step 6A (Parallel)\nUpdate test_fs038_part1_compiler_and_studio.py"]
    S6B["Step 6B (Parallel)\nWrite test_fs042_part2_custom_clip_builder_ui.py\n(HTTP + Node Parity + Playwright E2E)"]
    S7A["Step 7A (Parallel)\nRun FS-042 Part 1 & Part 2 Suites\n+ FS-038 / FS-036 / FS-034"]
    S7B["Step 7B (Parallel)\nRun Adjacent Studio Regressions\n(FS-028, 030, 031, 037, 040, 041)"]
    S8["Step 8 (Sequential Gate)\nLive Interactive Playwright MCP\nVerification vs Loopback FilmsLocalServer\n+ Clean Shutdown & Zero .playwright-mcp/"]

    S1 --> S2 --> S3 --> S4 --> S5
    S5 --> S6A
    S5 --> S6B
    S6A --> S7A
    S6B --> S7A
    S5 --> S7B
    S7A --> S8
    S7B --> S8
```

### 5.1 Ordered Execution Schedule & Parallelization Plan

- **Phase A — Single-File Production Implementation (`platodoom/films.py`, Strictly Sequential):**
  Because `architecture-implementer` edits a single file (`platodoom/films.py`), Steps `1 -> 2 -> 3 -> 4` execute sequentially in clean bottom-up dependency order (Python HTTP layer -> CSS/HTML -> JS math primitives -> JS UI controllers) to avoid line-drift collisions, followed immediately by **Step 5 Gate**:
  - Extract `<script>` from `_render_studio_html("tok", 8765)` and run `node --check`.
  - Grep `platodoom/films.py` confirming zero remaining `Max 24 Clips Reached`, `/24 Clips`, `1&ndash;24`, `KC_MAX_CHAIN_RUN_FRAMES`, `Chain limit 60s`, `22-frame latent tail`, or `overlap=22f` occurrences.

- **Phase B — Test Authoring (Parallelizable Across Two Independent Test Files):**
  - **Track 6A:** Update `tests/test_fs038_part1_compiler_and_studio.py` (`test_07_studio_js_syntax_and_runtime_mirror_parity`).
  - **Track 6B:** Create `tests/test_fs042_part2_custom_clip_builder_ui.py` reusing the proven fake-GCS `FilmsLocalServer` harness (`tests/test_fs034_studio_declutter_and_previews.py` / `tests/test_fs036_long_clips_keyframes_chaining.py`) and `_launch_playwright_chromium` helper (`tests/test_fs039_part3_profile_ui_and_e2e.py`).
  - **Environment Runtime Fact (Empirically Verified):** `/opt/homebrew/bin/python3` lacks `playwright`; run Playwright-backed unittest suites with **`/opt/anaconda3/bin/python3 -m unittest ...`** (which has `playwright` installed alongside cached Chromium at `/Users/diesel/Library/Caches/ms-playwright/chromium-1260` & `chromium_headless_shell-1260`), and verify non-Playwright tests under default `python3` too (using graceful skip ONLY if `playwright` package is absent under bare system python, while NEVER skipping under `/opt/anaconda3/bin/python3`!).

- **Phase C — Regression & Live Runtime Verification (Parallel Suites -> Final Live Playwright MCP Gate):**
  - **Track 7A (Core Suites):** Run `tests/test_fs042_part2_custom_clip_builder_ui.py` (via `/opt/anaconda3/bin/python3` so live Chromium E2E executes!), `tests/test_fs042_part1_relay_grid_and_caps.py`, `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, and `tests/test_fs034_studio_declutter_and_previews.py`.
  - **Track 7B (Adjacent Tab Regressions):** Run `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part2_prompt_compiler_api_and_ui.py`, and `tests/test_fs041_part3_voice_studio_api_and_ui.py`.
  - **Step 8 (Live Scoped Playwright MCP Gate — Mandatory):** Boot a real loopback `FilmsLocalServer` backed by an isolated fake GCS HTTP server in a temporary background process, open `launch_url` via scoped `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_console_messages`, `browser_close`), and visually/interactively confirm:
    1. `28`-clip draft in `{Custom Clip Builder}` displays `Custom Clip Builder · 28 Clips`, zero `Max 24 Clips Reached`, clean `#kcClipList` vertical scroll & `.approve-bar` visibility.
    2. Chaining `8+` `15s` clips (`> 90s` continuous run) succeeds with zero `60s`/`1,440f` disablement and renders `5s (4.25s chained)` / `10s (8.50s chained)` / `15s (12.75s chained)`.
    3. Moving a chained clip to position #1 auto-flips `chain_from_previous` OFF.
    4. `Channels Studio`, `Reference Library`, `Seed Bank Montage` (`3..8` clip buttons), `Image Studio`, and `Voice Studio` render cleanly with **`0` JS console errors**.
    5. Close browser, stop temporary server, and ensure **`.playwright-mcp/` is deleted / never staged or committed** (`git status` strictly shows ONLY `platodoom/films.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs042_part2_custom_clip_builder_ui.py` plus required handoff files).

---

## 6. Objectively Measurable `{correct required outputs}` & Stage 3 Alignment Rules

Stage 3 (`architecture-implementer`) MUST enforce `LANGUAGE.md` and `RULE[user_global]` invariants without exception:
1. **Zero Scope Drift:** `git diff --name-only` against Stage 3 base contains ONLY `platodoom/films.py`, `tests/test_fs038_part1_compiler_and_studio.py`, and `tests/test_fs042_part2_custom_clip_builder_ui.py` (plus Stage 3 handoff metadata). Zero edits to Part 1/3/4 files or notebooks.
2. **Fail Fast, Never Mask Failures:** `POST /clips/compile` returns HTTP `400` on `overlap_frames=22`, non-`51m` extensions, `> 362f`, and invalid `clip_index`; JS guards flag legacy `22f` manifests without silent mutation; JS-vs-Python rounding matches on all 16 valid frame counts (`0.000s` drift).
3. **Runtime Reality Proof:** Every listed automated test suite passes `0` failures AND live headless Chromium Playwright verification passes with `0` console/page errors, verified scrollable `28`-clip and `105`-clip drafts, verified `> 90s` continuous chaining, verified live `Publish to GCS` (`200 OK` on `105`-clip payload `> 256 KiB`), and `0` horizontal page overflow (`scrollWidth <= innerWidth`).

