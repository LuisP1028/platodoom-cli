# Implementation Blueprint (Auto-Bridged Stage 2 for FS-038 Part 1 Run `20261226T202709-159-i4am`)

## FS-038 PART 1 OF 3 Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution (ZERO silent fallback/masking), and runtime-reality verification.
- **STRICT PART 1 SCOPE ONLY (Part 2 Colab Graphs & Part 3 FFmpeg Audio Mastering Deferred):**
  - **IN SCOPE:**
    1. **Reference Slot Integrity Across ALL 4 Compiler Paths (§2.3, EC-01..EC-03):**
       - Eliminate destructive category-sorted episode-to-clip slot remapping on already clip-local prompts (`compile_single_custom_clip` LLM & Verbatim, `reroll_single_clip`, `compile_episode_prompts` with pre-assigned `clip_refs_plan`, `compile_verbatim_episode`, and Public `+ Create` via `gemini_compiler.py`). Any non-canonical order (`[person, person, set, person]`, `[set, person]`, `[prop, person]`, `[style, person]`, `[person, set, prop]`, `[person, style, set]`) with 0 pinned keyframes MUST preserve exact 1:1 `<Subject>` / `<Picture>` slot fidelity.
       - If any legacy episode-subset compaction path remaps episode indices, include ONLY the slots actually presented to the LLM (never unselected `selected=False` library items).
       - Fix `_adapt_scenario_for_attached_refs` in `episode_compiler.py` so explicit `<Subject N>` / `Subject N` tags (`1 <= N <= clip_subject_count`) are preserved intact when a `set`/`prop` precedes a `person` (never replacing `<Subject 4>` with `'the other person'`).
       - Fix top-level `episode.json -> assets` aggregation in `platodoom/films.py` (`syncKcDraftAssetsAndMusic()`) AND normalize in `validate_episode_manifest` (`platodoom/channels.py`): strip clip-local `picture_slot`, `frame_role`, `keyframe_time_sec` and assign globally unique sequential episode-level `set_id` (`set_1..set_M`), `item_id`, `style_id`. Ensure `reroll_single_clip` binds slots strictly from the target clip's own `references`, never cross-clip `draft.assets`.
    2. **Fail-Fast Semantic & Cross-Section Validators (§2.3, EC-04):**
       - Stop silently masking explicit contradictory `retention_analysis` markers in `format_ref2va_prompt`: if the compiler emitted an explicit marker disagreeing with the slot's locked retention marker, surface the mismatch so `validate_ref2va_prompt` fails fast (`INVALID_REF2VA_SCHEMA` / `SLOT_SEMANTIC_MISMATCH`) instead of silently overwriting prose and hiding a slot inversion (filling defaults when `retention_analysis` is absent in Verbatim mode remains allowed).
       - Add `'person'` to the `'location environment'` rejection guard in both `format_ref2va_prompt` and `validate_ref2va_prompt`.
       - Reject on-screen spoken dialogue (`<Subject s> (Sx)` paired with `<d>...</d>`) assigned to a `kind == 'set'` or `kind == 'style'` visual slot (`INVALID_SPEAKER_SLOT_KIND`).
       - Stop silently papering over dropped/collided `<Subject s>` references in LLM-compiled prompts by auto-appending boilerplate to `summary:` — let `validate_ref2va_prompt` fail fast (`GHOST_REFERENCE_IMAGE`); keep Verbatim auto-anchoring intact.
    3. **Chained-Clip Continuity, Overlap-Aligned Timeline & Shared Chain Seed (§2.2, EC-05..EC-07):**
       - When `chain_from_previous == True` and Camera Framing is Auto/unset, deterministically inherit `previous_clip`'s `camera_style_id` and `camera_motion`/`camera_style_label` (never draw a random contrasting camera style). Pass `previous_clip`'s camera framing, ending state, visual refs, and soundscape into `_format_previous_clip_continuity_block`.
       - Align chained clip prompts & timed-cut validation (`[Shot N] At MM:SS.mmm`, `N >= 2`) to the sampled window's exact time axis (`overlap_sec = overlap_frames / 24.0 = 0.917s`, `window_duration_sec = window_frames / 24.0`): instruct `[Shot 1]` that `00:00.000–00:00.917` is occupied by Clip `i-1`'s ending 22 frames (forbidding instant room teleport or 180° flip at `t=0` when changing sets — require continuous motion/progression out of Clip `i-1`'s space or a clean timed `[Shot 2]` cut after the overlap), and enforce `overlap_sec + 0.50s <= t_k <= window_duration_sec - 0.50s` (`[1.42s, 5.38s|10.33s|14.58s]`) on chained clips while keeping `[0.50s, visible_duration_sec - 0.50s]` on unchained clips (update any existing FS-036 unit test that used chained cut `< 1.42s` only if strictly needed to reflect FS-038 §2.2).
       - Inherit `previous_clip.seed` (tracing back to chain root `C_start`) whenever compiling a chained clip without an explicit operator seed override, AND synchronize chain-run root seed cleanly during draft clip chaining/reordering in `episode_compiler.py` (`reindex_custom_clips`) and `films.py`.
    4. **Honest Physics Advisory, Start-Frame Scale Continuity & Style Citation Hygiene (§2.4, EC-10, EC-12):**
       - In BOTH `platodoom/visual_styles.py` and `platodoom/films.py`, evaluate `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` against the asset's **underlying stored provenance** (`provenance == 'raw_photo'` / `already_stylized == False`) whenever `is_stylized` is true AND the operator pins `retention_mode == 'fully_preserved'` OR sets `provenance_override == 'stylized'` (`Keep as-is`). Toggling `Keep as-is` MUST NEVER suppress this warning.
       - When a clip combines a pinned `start_frame` with character `reference` images, instruct `[Shot 1]` in the compiler prompt to open continuously inside `<Picture k>`'s exact environment, bind `<Subject s>` onto figures emerging/moving within `<Picture k>`'s space (via smooth motion/push-in rather than cutting away to a reference photo's white studio backdrop), and avoid injecting unrequested `'studio-like space'` cues in `overall_soundscape`.
       - Strip stray pasted citation markup (`[cite: 11]`, `[cite: 1, 2]`, case-insensitive) cleanly during `resolve_visual_style` in `platodoom/visual_styles.py`.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Zero edits to ANY `notebooks/*.ipynb` file, `platodoom/watermark.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `platodoom/image_studio.py`, `platodoom/films_colab.py`, `web/`, FS-028 render profile schedulers (`beta`/`simple`), existing `.sandcastle/scan-plan-implement-fs003..037*.mts`, `.sandcastle/scan-plan-implement-fs038-part2.mts`, `.sandcastle/scan-plan-implement-fs038-part3.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`, write and pass comprehensive `tests/test_fs038_part1_compiler_and_studio.py` covering every §5.1 Part 1 contract + regression suites (`test_fs028`, `test_fs030`, `test_fs031`, `test_fs034`, `test_fs035`, `test_fs036`, `test_web_api.py`), AND boot a real local `FilmsLocalServer` with an isolated fake/local store to live-verify via scoped `playwright` MCP (`0` JS console errors): (a) toggling `Keep as-is` + `fully_preserved` on a `raw_photo` under a stylized channel STILL displays the `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` warning, (b) attaching non-canonical `[person, person, set, person]` refs preserves exact `1..4` slots and compiles cleanly, and (c) enabling `Chain from previous clip` on Clip 2 preserves clean draft `assets` (no duplicate `picture_slot`/`set_1`) and inherits Clip 1's seed/camera cleanly. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_038.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T202709-159-i4am/refined-specification.md`, `wayfinder/20261226T202709-159-i4am/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T202709-159-i4am/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-038 Part 1 of 3

**Run ID:** `20261226T202709-159-i4am`  
**Owner:** `architecture-planner` (sole Stage 2 planner) → handoff to `architecture-implementer` (sole Stage 3 implementer, single worktree)  
**Target Specification:** [functional_specification_038.md](../../functional_specification_038.md) & [refined-specification.md](./refined-specification.md) — **Part 1 of 3 Scope Override**  
**Codebase Baseline:** [codebase-map.md](./codebase-map.md) (empirically verified against live source & 57/57 passing baseline regression tests across 7 suites)  
**Authoritative Vocabulary:** Strictly aligned with [LANGUAGE.md](../../LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`) and `RULE[user_global]` (first-principles modeling, root-cause architectural ownership, fail-fast execution with zero silent masking, runtime-reality verification).

---

## 1. Scope Boundaries & Non-Negotiable Governance

### 1.1 Strictly In-Scope Production & Verification Modules (Part 1 of 3)

| Layer | File Path | Architectural Ownership |
|---|---|---|
| **Tier 0 — Pure Stdlib Style & Provenance Core** | `platodoom/visual_styles.py` | Stray `[cite: ...]` citation sanitization (`EC-12`); underlying `stored_provenance` retention so `Keep as-is` never suppresses `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` (`EC-10`). |
| **Tier 1 — Core Ref2VA Schema, Validators & Manifest Normalization** | `platodoom/channels.py` | Sampled-window duration helper & overlap-aligned `[Shot N]` cut bounds (`EC-06`); fail-fast retention mismatch surfacing, `person` `"location environment"` guard, `INVALID_SPEAKER_SLOT_KIND`, LLM ghost-reference fail-fast (`EC-04`); episode-level `assets` normalization (`EC-02`); chained-run root seed sync (`EC-05`, `EC-07`). |
| **Tier 2 — Prompt Compilers, Continuity, Re-Roll & Reindexing** | `platodoom/episode_compiler.py` | Zero destructive category-sorted remapping on clip-local prompts across all compiler paths (`EC-01`, `EC-02`, `EC-03`); layout-aware `_adapt_scenario_for_attached_refs` (`EC-02`); chained camera inheritance, enhanced continuity block, and shared chain-root seed inheritance/propagation (`EC-05`, `EC-06`, `EC-07`); Start-Frame scale/identity continuity & anti-`"studio-like space"` soundscape instructions (`§2.4 #2`). |
| **Tier 3A — Public `+ Create` Parity** | `platodoom/gemini_compiler.py`, `platodoom/web_api.py` | Independent layout `style_subject_slots` computation; post-costar `visual_style` slot recomputation; normalized top-level `assets` without clip-local key leakage (`EC-01`, `EC-02`, `EC-12`). |
| **Tier 3B — Local Studio SPA & HTTP Boundary** | `platodoom/films.py` | JS mirrors for `[cite: ...]` style sanitization, underlying-provenance physics advisories (`+ kcSetsRetentionAdvisory`), chained sampled-window timecode & semantic guards, chain-root seed propagation on reorder/delete/edit, clean `syncKcDraftAssetsAndMusic()` cloning + sequential IDs, custom-builder slot-order preservation in `recompactClipReferencesAndPrompt()`, and stopping unselected GCS asset injection on `POST /reroll-clip`. |
| **Tier 4 — Verification Suites** | `tests/test_fs038_part1_compiler_and_studio.py` (new), `tests/test_fs030_visual_retention_controls.py` (targeted update to superseded silent-overwrite assertions in `test_03`/`test_04`) | Exhaustive Part 1 unit/contract tests + 7-suite regression pass + `node --check` JS syntax verification + live isolated `FilmsLocalServer` Playwright verification (`0` JS console errors). |

### 1.2 Strictly Out of Scope for Part 1 (DO NOT TOUCH)

- **ZERO edits** to ANY `notebooks/*.ipynb` file (deferred to Part 2 & Part 3).
- **ZERO edits** to `platodoom/watermark.py` (deferred to Part 3).
- **ZERO edits** to `platodoom/afk/`, `platodoom/rsi/`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/onboarding.py`, `platodoom/swarm.py`, `platodoom/image_studio.py`, `platodoom/films_colab.py`, `web/`, FS-028 render profile schedulers (`beta`/`simple`), `.sandcastle/scan-plan-implement-fs003..037*.mts`, `.sandcastle/scan-plan-implement-fs038-part2.mts`, `.sandcastle/scan-plan-implement-fs038-part3.mts`, or stock `.sandcastle/*.md` files.

---

## 2. System Architecture, End-to-End Dataflow & First-Principles Models

### 2.1 Architectural Root-Cause Thesis

Live forensic telemetry from `ep_20261226042703` proved that FS-038 Part 1 defects stem from **five architectural boundary violations** across existing modules — all solvable by repairing the authoritative single sources of truth in-place without duplicating logic:

1. **Broken Slot Coordinate Space (`ERR-02`):** `_build_clip_ref2va_prompt` unconditionally ran an episode-level category-sorted (`person -> item -> set -> style`) slot remapper on *already clip-local* prompts whenever `keyframe_slots_set` was empty, inverting non-canonical slots (e.g., `[p1, p2, set3, p4]` swapped `3 <-> 4`). Downstream, `format_ref2va_prompt` silently overwrote contradictory `retention_analysis` markers, silently replaced invalid `"location environment"` definitions, and silently appended boilerplate `"Set inside <Subject N>."` to `summary:`, masking the corruption from `validate_ref2va_prompt`. Meanwhile, `syncKcDraftAssetsAndMusic()` pushed raw clip ref dicts into top-level `episode.json -> assets` (leaking `picture_slot`/`frame_role` and duplicating `set_1`), and `reroll_single_clip` + `POST /reroll-clip` fed cross-clip/unselected GCS assets back into `_assign_clip_references` and `_adapt_scenario_for_attached_refs` (which mapped `<Subject N>` only against `person_slots`, deleting `<Subject 4>`).
2. **Missing Continuity Coordinate Frame on Chained Clips (`ERR-03`):** Chained clips (`chain_from_previous=True`) sample a `window_frames` window (`141f = 5.88s`, `260f = 10.83s`, `362f = 15.08s`) whose opening `22f` (`00:00.000–00:00.917`) is physically occupied by `Clip i-1`'s latent tail (`MiniMaxH3LatentTailGuide`) and discarded upon splice. Previously, chained clips (a) drew random contrasting cameras, (b) minted independent seeds instead of sharing chain root `C_start.seed`, and (c) validated/prompted `[Shot N]` cuts against `[0.0s, visible_duration_sec - 0.50s]` instead of the sampled window's exact valid interior range `[overlap_sec + 0.50s, window_duration_sec - 0.50s] = [1.42s, 5.38s|10.33s|14.58s]`.
3. **Lost Underlying Provenance After Override (`ERR-04`):** `resolve_effective_clip_provenance` (Python) and `resolveEffectiveClipProvenanceJS` (JS) overwrote `provenance = "stylized"` when `provenance_override = "stylized"` (`Keep as-is`) was toggled, erasing `stored_provenance = "raw_photo"` before physics-advisory evaluation. Toggling `Keep as-is` on a raw white-studio ortho photo therefore silently suppressed `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
4. **Missing Start-Frame Scale & Environment Continuity Guidance (`ERR-04`):** Combining a pinned `start_frame` (`<Picture k>`) with ortho character `reference` photos (`<Subject 1..S>`) gave the LLM no instruction to keep `[Shot 1]` inside `<Picture k>`'s environment or bridge distant silhouettes smoothly via push-in/movement instead of cutting to a white studio backdrop or writing `"studio-like space"` in `overall_soundscape`.
5. **Unsanitized Style Prompt Text (`ERR-07`):** `normalize_visual_style_input()` and `_make_style_spec()` (plus JS `cleanStyleWsJS`) did not strip pasted `[cite: 11]` tags before formatting prompts or hashing `style_signature`.

### 2.2 End-to-End Unified Dataflow Architecture

```mermaid
flowchart TD
    subgraph UI["Surfaces: Local Studio SPA (films.py) & Public + Create (web_api.py)"]
        U1["Custom Clip Builder\n1..9 refs arbitrary order\nProv/Retention/Chain controls"]
        U2["Draft Cards & Re-Roll\nReorder / Delete / Chain Toggle\nSeed Edit / Publish"]
        U3["Full / Verbatim Episode\nSeed Bank Montage / Continuous"]
        U4["Public + Create HTTP\nPOST /api/submissions/scene"]
    end

    subgraph T0["Tier 0: platodoom/visual_styles.py (+ films.py JS mirror)"]
        VS1["sanitize_visual_style_text()\nstrip [cite: ...] before signature"]
        VS2["resolve_effective_clip_provenance()\npreserve stored_provenance"]
        VS3["resolve_effective_visual_retention()\nhonest RAW_PHOTO_FULLY_PRESERVED_STYLIZED\neven when Keep as-is toggled"]
    end

    subgraph T2["Tier 2: platodoom/episode_compiler.py & gemini_compiler.py"]
        C1["compile_single_custom_clip()\nclip_local_slots=True\nchain camera + chain seed inheritance\nstart-frame & overlap continuity prompts"]
        C2["reroll_single_clip()\nclip_local_slots=True\nclip-own refs only (0 cross-clip leakage)\nlayout-aware _adapt_scenario_for_attached_refs\nchain camera + seed sync"]
        C3["compile_episode_prompts() &\ncompile_verbatim_episode()\npreserve selected flags; clip_local when planned/verbatim"]
        C4["compile_website_custom_scene_submission()\npost-costar style_subject_slots recompute\nclean episode assets"]
        C5["reindex_custom_clips() & JS reindexKcDraftClips()\ncontiguous chain-run root seed sync"]
    end

    subgraph T1["Tier 1: platodoom/channels.py (Fail-Fast Gatekeeper)"]
        V1["compute_visual_slot_layout()\nindependent <Picture 1..K> vs <Subject 1..S>"]
        V2["format_ref2va_prompt()\nauto_anchor_missing_subjects=bool(verbatim)\nsurface contradictory markers & bad defs verbatim"]
        V3["validate_ref2va_prompt()\n- SLOT_SEMANTIC_MISMATCH / INVALID_REF2VA_SCHEMA\n- person location-environment reject\n- INVALID_SPEAKER_SLOT_KIND (set/style + Sx + <d>)\n- GHOST_REFERENCE_IMAGE on dropped LLM <Subject s>\n- validate_detailed_description_shot_timecodes\n  unchained [0.50, vis-0.50] | chained [1.42, win-0.50]"]
        V4["validate_episode_manifest()\n- normalize_episode_level_assets() strip clip-local keys + unique IDs\n- chain-run root seed synchronization\n- partition_episode_render_segments() <= 1440f"]
    end

    U1 --> VS1 & VS2 --> VS3
    U1 --> C1
    U2 --> C2 & C5
    U3 --> C3
    U4 --> VS1 --> C4 --> C1

    C1 & C2 & C3 --> V1 --> V2 --> V3 --> V4
    V4 --> GCS[("episode.json\n{GCS Single Source of Truth}")]
```

### 2.3 First-Principles Mathematical & Performance Models

#### A. Sampled-Window Time-Axis Coordinate System (`CLIP_FPS = 24`, `CONTINUATION_OVERLAP_FRAMES = 22`, `SHOT_END_MIN_REMAINING_SEC = 0.50`)

| Mode | Preset (`num_frames`) | Overlap (`f` / `s`) | Extension Visible (`f` / `s`) | Sampled Window (`f` / `s`) | Valid `[Shot N]` (`N >= 2`) Cut Range `[min_cut_sec, max_cut_sec]` |
|---|---:|---:|---:|---:|---|
| **Unchained** | `124f` (`5s`) | `0f` / `0.000s` | `124f` / `5.00s` | `124f` / `5.00s` | **`[0.50s, 4.50s]`** (`00:00.500` .. `00:04.500`) |
| **Unchained** | `243f` (`10s`) | `0f` / `0.000s` | `243f` / `10.12s` | `243f` / `10.12s` | **`[0.50s, 9.62s]`** (`00:00.500` .. `00:09.620`) |
| **Unchained** | `362f` (`15s`) | `0f` / `0.000s` | `362f` / `15.08s` | `362f` / `15.08s` | **`[0.50s, 14.58s]`** (`00:00.500` .. `00:14.580`) |
| **Chained** | `124f` (`5s`) | `22f` / `0.917s` | `119f` / `4.96s` | `141f` / `5.88s` | **`[1.42s, 5.38s]`** (`00:01.420` .. `00:05.380`) |
| **Chained** | `243f` (`10s`) | `22f` / `0.917s` | `238f` / `9.92s` | `260f` / `10.83s` | **`[1.42s, 10.33s]`** (`00:01.420` .. `00:10.330`) |
| **Chained** | `362f` (`15s`) | `22f` / `0.917s` | `340f` / `14.17s` | `362f` / `15.08s` | **`[1.42s, 14.58s]`** (`00:01.420` .. `00:14.580`) |

- Exact formulas:
  - `overlap_sec = float(overlap_frames) / float(CLIP_FPS)` (`22 / 24.0 = 0.9166667s`, formatted as `00:00.917`).
  - `min_cut_sec = round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 2)` when `chain_from_previous` else `SHOT_END_MIN_REMAINING_SEC` (`1.42` chained, `0.50` unchained).
  - `window_duration_sec = clip_duration_for_frames(continuation["window_frames"])` when `chain_from_previous` (`5.88`, `10.83`, `15.08`) else `visible_duration_sec`.
  - `max_cut_sec = round(window_duration_sec - SHOT_END_MIN_REMAINING_SEC, 2)` (`5.38`, `10.33`, `14.58` chained; `4.50`, `9.62`, `14.58` unchained).
  - Boundary checks use `1e-6` epsilon (`t_sec < min_cut_sec - 1e-6` or `t_sec > max_cut_sec + 1e-6`) to prevent floating-point jitter while matching FS-038 §2.2 #2 and `EC-06` to the exact millisecond.

#### B. Operational Overhead Budget Verification
- **Additional LLM roundtrips:** `0` (all rules are injected into the existing single compilation call).
- **Additional GCS RPCs:** `0` (and `POST /reroll-clip` eliminates an unnecessary `list_reference_files(category="assets")` GCS listing whenever the target clip already has explicit `references`).
- **Verbatim latency:** Pure in-memory regex/dict operations (`< 5 ms` per clip; stays far beneath the `<= 200 ms` Verbatim budget and `<= 250 ms` 24-clip × 9-ref benchmark).
- **Semantic validation cost:** `O(|prompt| + K)` linear scans (`< 2 ms` CPU per clip).

---

## 3. Discrete Modules & Exact Function Responsibilities

### 3.1 Module 1 — `platodoom/visual_styles.py` (Tier 0 Foundation)

#### 1. `sanitize_visual_style_text(text: Any) -> str` (NEW pure helper)
- **Responsibility:** Deterministically strips pasted citation markup (e.g., `[cite: 11]`, `[cite: 1, 2]`, `[CITE: 3-5]`, flexible inner spacing) without altering legitimate creative style prose or non-citation brackets (e.g., `[90s OVA]`).
- **Exact Regex & Normalization:**
  - `_CITATION_TAG_RE = re.compile(r"\[\s*cite\s*:[^\]]*\]", flags=re.IGNORECASE)`
  - Remove matches -> collapse whitespace before punctuation (`re.sub(r"\s+([.,;:!?])", r"\1", cleaned)`) -> `_clean_whitespace(...)`.
- **Integration Points:**
  - `normalize_visual_style_input(raw_style)` (`L317`): apply to `raw_style` (when `str`), `raw_prompt`, and `raw_label` before preset lookup, `_short_custom_label`, and `_make_style_spec`. If stripping leaves `raw_prompt` empty for `preset="custom"`, return `None` (clean fallback to channel default / photorealistic).
  - `_make_style_spec(...)` (`L277`): apply `sanitize_visual_style_text(prompt)` and `sanitize_visual_style_text(label)` before computing `_compute_style_signature(...)`.
  - `_compute_style_signature(...)` (`L271`): apply `sanitize_visual_style_text(prompt).lower()` as defense-in-depth.
- **Downstream Coverage:** Automatically sanitizes `resolve_visual_style`, `get_channel_preferences`, `save_channel_preferences`, `validate_episode_manifest`, `compile_single_custom_clip`, `reroll_single_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `web_api.py`, and `gemini_compiler.py` from one single source of truth.

#### 2. `resolve_effective_clip_provenance(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]]) -> Dict[str, Any]` (`L1037`)
- **Responsibility:** Resolve effective clip provenance while preserving the asset's **underlying stored provenance** (`stored_provenance`) even when `provenance_override="stylized"` (`Keep as-is`) or `keep_as_is=True` is set.
- **Output Schema Change (additive, 100% backward-compatible):**
  - Add `"stored_provenance": "style"` for `kind == "style"` and `"stored_provenance": stored_prov` (`"raw_photo"` | `"stylized"`) on every other return branch.
  - Preserve existing keys (`provenance`, `already_in_target_style`, `style_label`, `provenance_override`, `recommended_marker`) identically.

#### 3. `resolve_effective_visual_retention(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` (`L872`)
- **Responsibility:** Resolve locked visual retention marker AND compute honest non-blocking physics advisories evaluated against **underlying stored provenance** (`EC-10`).
- **Exact Advisory Decision Table (`is_stylized == True` and `not is_pinned_keyframe`):**
  - `kind == "style"` and `is_manual` and `locked_marker == "fully_preserved"` → `high_conflict_advisory = "STYLE_REF_FULLY_PRESERVED"` (unchanged).
  - `kind != "style"` and `stored_prov != "stylized"` (`underlying_is_raw == True`) and (`locked_marker == "fully_preserved"` **OR** `prov_info.get("provenance_override") == "stylized"`):
    - `high_conflict_advisory = "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"`
    - `advisory_message`: explicitly states that forcing full pixel/lighting preservation or `Keep as-is` on a raw photograph (especially studio/ortho portraits on white backdrops) can pull live-action skin, lighting, and white studio backgrounds into the stylized render.
  - All other combinations (e.g., `is_pinned_keyframe == True` with `auto`; genuinely pre-stylized asset `stored_prov == "stylized"`; raw photo with `retention_mode in ("auto", "partially_preserved", "attribute_transfer", "weak_reference")` and no `Keep as-is` override; photorealistic mode): `high_conflict_advisory = None`, `advisory_message = ""`.
- **Additive Return Fields:** `"stored_provenance": stored_prov`, `"provenance_override": prov_info.get("provenance_override")`.

---

### 3.2 Module 2 — `platodoom/channels.py` (Tier 1 Core Contracts & Fail-Fast Validators)

#### 1. `effective_clip_window_duration_sec(num_frames: int, *, chain_from_previous: bool = False, continuation: Optional[Mapping[str, Any]] = None) -> float` (NEW canonical helper near `L910`)
- **Responsibility:** Single source of truth for the sampled window duration of a clip on MiniMax-H3's temporal axis:
  - When `chain_from_previous == True`: resolve `cont` via `continuation` (if `window_frames` present) or `resolve_clip_continuation(int(num_frames), chain_from_previous=True)` and return `clip_duration_for_frames(int(cont["window_frames"]))` (`5.88`, `10.83`, `15.08`).
  - When `chain_from_previous == False`: return `clip_duration_for_frames(int(num_frames))` (`5.0`, `10.12`, `15.08`, etc.).

#### 2. `validate_detailed_description_shot_timecodes(...)` (`L1189`)
- **Updated Signature (100% backward-compatible):**
  ```python
  def validate_detailed_description_shot_timecodes(
      detailed_description: str,
      *,
      visible_duration_sec: Optional[float] = None,
      clip_index: Optional[int] = None,
      chain_from_previous: bool = False,
      overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
      window_duration_sec: Optional[float] = None,
  ) -> List[Dict[str, Any]]
  ```
- **Contract:**
  - `[Shot 1]` must be first and carry NO `At ...` timestamp.
  - Every `[Shot N]` (`N >= 2`) must be sequential (`prev + 1`), exact `At MM:SS.mmm` (`ss < 60`), strictly monotonic (`t_N > t_{N-1}`).
  - **Lower Bound (`min_cut_sec`):**
    - `chain_from_previous == True`: `min_cut_sec = round((float(overlap_frames) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 2)` (`1.42s`).
    - `chain_from_previous == False`: `min_cut_sec = SHOT_END_MIN_REMAINING_SEC` (`0.50s`).
    - Reject `t_sec < (min_cut_sec - 1e-6)` with `FilmsValidationError("INVALID_SHOT_TIMECODE", ..., status_code=400)` including `min_cut_sec`, `overlap_frames`, and `chain_from_previous` in `details`.
  - **Upper Bound (`max_cut_sec`):**
    - Determine `eff_axis_dur`:
      - If `chain_from_previous == True`: use `float(window_duration_sec)` if supplied; else if `visible_duration_sec is not None`, map canonical visible durations `{4.96: 5.88, 9.92: 10.83, 14.17: 15.08}` (falling back to `round(float(visible_duration_sec) + float(overlap_frames) / float(CLIP_FPS), 2)`).
      - If `chain_from_previous == False`: use `float(visible_duration_sec)` if supplied.
    - When `eff_axis_dur is not None`: `max_cut_sec = round(eff_axis_dur - SHOT_END_MIN_REMAINING_SEC, 2)`.
    - Reject `t_sec >= eff_axis_dur or t_sec > (max_cut_sec + 1e-6)` with `FilmsValidationError("INVALID_SHOT_TIMECODE", ..., status_code=400)`.

#### 3. `format_ref2va_prompt(...)` (`L2916`)
- **Updated Signature (additive, backward-compatible):**
  - Add `auto_anchor_missing_subjects: bool = True` (default `True` preserves Verbatim & direct utility calls; `_build_clip_ref2va_prompt` passes `auto_anchor_missing_subjects=bool(verbatim)` so ALL LLM-compiled runs set `False`!).
- **Three Fail-Fast Anti-Masking Behavioral Fixes (`§2.3 #4`):**
  1. **No Silent Boilerplate Appending on LLM Runs (`L3155–L3182`):** Wrap the missing `<Subject s>` summary-append loop in `if auto_anchor_missing_subjects:`. When `False`, a dropped `<Subject s>` stays absent from `summary:` + `detailed_description:` so `validate_ref2va_prompt` immediately raises `GHOST_REFERENCE_IMAGE`. Keep `<Audio 1..M>` summary citation (`L3185–L3194`) intact so existing mixed-voice mocks (`test_fs035`) continue working cleanly.
  2. **No Silent Laundering of Bad `subject_definitions` (`L3392`):** Whenever `cand_def` IS provided by the compiler (`cand_def is not None`), append `cand_def` verbatim — DO NOT silently replace `"location environment"` prose on `person`/`weapon`/`prop`/`vehicle`/`style` with a clean default! Only synthesize default subject definitions when `cand_def` is absent (`None`, e.g., Verbatim mode).
  3. **No Silent Overwriting of Explicit Contradictory `retention_analysis` Markers (`L3366–L3385` keyframes, `L3516–L3535` normal refs, `L3557–L3575` audio):**
     - When `cand_ret` IS explicitly provided (`cand_ret is not None`):
       - Parse `parsed_ret = _parse_retention_analysis_line(cand_ret)`.
       - Let `emitted = parsed_ret["raw_marker"]` and `expected = locked_marker` (or `"reference"` for `<Audio j>`).
       - If `emitted` is non-empty AND `emitted != expected`:
         - **Preserve `emitted` verbatim** (and preserve `parsed_ret["explanation"]` or cleaned `parsed_ret["after_marker"]` without synthesizing clean default prose that masks the contradiction!):
           - `<Picture k> ({scope_str}): {emitted} - {raw_expl}` (or `{emitted}` if no explanation)
           - `<Subject s> ({scope_str}): {emitted} - {raw_expl}`
           - `<Audio j>: {emitted} - {raw_expl}`
         - Downstream `validate_ref2va_prompt` immediately detects the contradictory marker and fails fast!
       - Else (`emitted == expected` or empty): keep existing clean formatting with `expected` + `expl or default_expl`.
     - When `cand_ret is None` (e.g., `retention_analysis=None` in Verbatim mode): keep generating canonical default lines with `locked_marker` + `default_expl`.

#### 4. `_find_invalid_speaker_slot_bindings(detailed_description: str, subject_definitions: str, layout: Mapping[str, Any]) -> Optional[Tuple[int, str, str]]` (NEW helper near `L3620`)
- **Responsibility:** Detect any on-screen spoken dialogue speaker assignment (`(S1)`, `(S2)`, compound `(S1,S2)`) bound to a visual `<Subject s>` whose attached reference `kind` is `"set"` or `"style"` (`EC-04`).
- **Detection Rules:**
  - Build `kind_by_subject = {e["subject_slot"]: e["kind"] for e in layout["entries"] if e["subject_slot"] is not None}`.
  - Check `subject_definitions` unconditionally for `<Subject s> (Sx)` (catches `<Audio j>` bound to a set/style slot).
  - Whenever `_DIALOGUE_TAG_RE.search(detailed_description)` is present, check `detailed_description` for:
    - Direct speaker tag: `r"<\s*Subject\s+(\d+)\s*>\s*\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*\s*\)"`
    - Compound speaker pair: `r"<\s*Subject\s+(\d+)\s*>\s+(?:and|&)\s+<\s*Subject\s+(\d+)\s*>\s*\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)+\s*\)"`
  - Return `(slot, kind, source_section)` on the first match where `kind in ("set", "style")`, else `None`.

#### 5. `validate_ref2va_prompt(...)` (`L3622`)
- **Updated Signature (additive, backward-compatible):**
  - Add `window_duration_sec: Optional[float] = None`, `overlap_frames: int = CONTINUATION_OVERLAP_FRAMES`.
- **Four New / Expanded Fail-Fast Checks:**
  1. **Complete Kind-vs-Definition Guard (`L3829`):** Expand `if kind in ("weapon", "prop", "vehicle", "style"):` → `if kind in ("person", "weapon", "prop", "vehicle", "style"):` rejecting `"location environment"` in `subject_definitions:` with `FilmsValidationError("INVALID_REF2VA_SCHEMA", ..., status_code=400)`.
  2. **Locked Retention Marker Contradiction Guard (`L3798` keyframes & `L3875` normal refs):**
     - Preserve exact existing error code `INVALID_REF2VA_SCHEMA` for:
       - Audio-only markers (`fully_copy`, `partially_copy`, `reference`) or unknown markers on visual slots (preserves `test_fs030:280`),
       - `kind == "style"` (auto) != `attribute_transfer` (preserves `test_fs028:498`),
       - `is_stylized` raw photo (auto, non-keyframe) == `fully_preserved` (preserves `test_fs028:486` & `test_fs030:313`).
     - For ALL remaining cases where `marker != ret_info["locked_marker"]` (covering BOTH `is_manual_override == True` AND `retention_mode == "auto"` on normal refs AND pinned keyframes — e.g., `set` receiving `fully_preserved`, photorealistic `person` receiving `partially_preserved`, stylized-match `person` receiving `partially_preserved`, pinned keyframe receiving `partially_preserved`):
       - Raise `FilmsValidationError("SLOT_SEMANTIC_MISMATCH", f"{clip_prefix}{slot_label} in retention_analysis: uses '{marker}', contradicting locked retention marker '{ret_info['locked_marker']}' (kind='{kind}', retention_mode='{ret_info['retention_mode']}').", status_code=400, details=...)`.
  3. **Non-Person Dialogue Speaker Guard (`INVALID_SPEAKER_SLOT_KIND`):**
     - Call `_find_invalid_speaker_slot_bindings(sections["detailed_description"], sections["subject_definitions"], layout)`.
     - If non-None → raise `FilmsValidationError("INVALID_SPEAKER_SLOT_KIND", ..., status_code=400, details={"clip_index": clip_index, "subject_slot": s, "kind": k, "section": sec})`.
  4. **Overlap-Aligned Shot Timecode Validation (`L3937`):**
     - Forward `chain_from_previous=bool(chain_from_previous)`, `overlap_frames=int(overlap_frames)`, and `window_duration_sec=window_duration_sec` to `validate_detailed_description_shot_timecodes(...)`.

#### 6. `normalize_episode_level_assets(raw_assets: Mapping[str, Any], *, collected_style_refs: Optional[Mapping[str, Mapping[str, Any]]] = None) -> Dict[str, Any]` (NEW canonical normalizer near `L6560`)
- **Responsibility:** Produce clean episode-level `assets` free of clip-local fields and duplicate IDs (`EC-02`).
- **Exact Rules:**
  - Strip clip-local/transient keys `("picture_slot", "frame_role", "keyframe_time_sec", "_middleTimeTouched", "selected")` from every entry in `subjects`, `items`, `sets`, and `styles`.
  - Deduplicate entries within each category by canonical identity key `(object_path or id or drive_file_id or name).lower()` preserving first-seen order.
  - Re-assign globally unique sequential episode-level IDs across distinct entries:
    - `sets`: `set_id = f"set_{i}"` (`set_1..set_M`)
    - `items`: `item_id = f"item_{i}"` (`item_1..item_P`)
    - `styles`: `style_id = f"style_{i}"` (`style_1..style_Q`)
  - Keep `voices` and `music` cleanly deep-copied (validating voice non-retention and music coords as before).

#### 7. `validate_episode_manifest(...)` (`L6000`)
- **Three Exact Integrations:**
  1. At `L6478`: compute `c_window_dur = effective_clip_window_duration_sec(c_frames, chain_from_previous=chain_from_prev, continuation=c_continuation)` and `c_ov_frames = int(c_continuation["overlap_frames"]) if (chain_from_prev and c_continuation) else CONTINUATION_OVERLAP_FRAMES`, passing `window_duration_sec=c_window_dur, overlap_frames=c_ov_frames` into `validate_ref2va_prompt(...)`.
  2. Immediately after `partition_episode_render_segments(normalized_clips)` (`L6560`): synchronize chain-run seeds across every contiguous chained run (`cur_root_seed = clip["seed"]` when `not clip["chain_from_previous"]`; else `clip["seed"] = cur_root_seed`).
  3. At `L6562`: construct `assets_out` through `normalize_episode_level_assets(raw_assets, collected_style_refs=collected_style_refs)` so every published `episode.json` guarantees zero clip-local keys and zero duplicate `set_1`/`item_1`/`style_1` IDs.

---

### 3.3 Module 3 — `platodoom/episode_compiler.py` (Tier 2 Prompt Authoring, Slot Integrity & Continuity)

#### 1. `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L124–L200`)
- Update rule `1. subject_definitions`: `never define a person, prop, weapon, vehicle, or style reference as a "location environment"`.
- Update rule `5. detailed_description`:
  - Clarify that for `chain_from_previous = true`, `[Shot 1]` spans the hidden `00:00.000–00:00.917` (`22f`) overlap inherited from the preceding clip before progressing, and any `[Shot N] At MM:SS.mmm` (`N >= 2`) must lie within `[00:01.420, window_duration_sec - 0.50s]`.
  - Add concise positive-only Start-Frame continuity rule: when a pinned `start_frame` `<Picture k>` is combined with character `<Subject s>` references, open `[Shot 1]` continuously inside `<Picture k>`'s exact environment and bring characters closer via smooth motion or camera push-in inside that world.
- Update rule `6. overall_soundscape`: describe acoustics strictly from the visible on-screen scene location (avoiding unrequested photo-studio or `"studio-like space"` cues when character portraits are attached).

#### 2. `_resolve_inherited_previous_camera(previous_clip: Optional[Mapping[str, Any]], cam_bank: Sequence[Mapping[str, Any]]) -> Optional[Dict[str, Any]]` (NEW helper near `L1355`)
- **Responsibility:** Deterministically recover Clip `i-1`'s camera framing dict `{id, label, text}` for chained inheritance (`§2.2 #1`, `EC-05`).
- **Resolution Order:**
  1. Match `previous_clip["camera_style_id"]` in `cam_bank` → return `dict(matched)`.
  2. If `camera_style_id` is non-empty but absent from `cam_bank`, synthesize `{"id": prev_cam_id, "label": prev_cam_label or prev_cam_id, "text": prev_cam_label or prev_cam_id}`.
  3. Else match `previous_clip["camera_style_label"]` or `previous_clip["camera_motion"]` case-insensitively against `cam_bank` `label`; if unmatched but non-empty, synthesize `{"id": "", "label": prev_cam_label, "text": prev_cam_label}`.
  4. Else return `None`.

#### 3. `_build_start_frame_continuity_instructions(layout: Mapping[str, Any], *, dialogue_mode: str = "non_verbal_only") -> str` (NEW helper near `L1355`)
- **Responsibility:** Whenever `layout["entries"]` contains BOTH a pinned `frame_role == "start_frame"` (`<Picture k>`) AND `>= 1` normal `kind == "person"` (`<Subject s>`), return an explicit `START-FRAME SCALE & IDENTITY CONTINUITY` prompt block (`§2.4 #2`):
  - Instruct `[Shot 1]` to open strictly inside `<Picture k>`'s exact environment, lighting, and palette (zero cutaways to a reference photo's white or gridded studio backdrop).
  - Bind `<Subject 1..S>` directly onto characters appearing/emerging within `<Picture k>`'s space, bridging distant figures via continuous movement or smooth camera push-in inside `<Picture k>`'s world before or during close-ups / spoken dialogue.
  - Instruct `overall_soundscape` to reflect `<Picture k>`'s real environment acoustics and avoid unrequested `"studio-like space"` phrasing.
  - When `dialogue_mode == "dialogue_allowed"`, explicitly specify that spoken exchanges unfold inside `<Picture k>`'s space during/after the visual approach.
- Returns `""` when no `start_frame` + `person` combination is present.

#### 4. `_format_previous_clip_continuity_block(...)` (`L1357`)
- **Updated Signature (backward-compatible):**
  ```python
  def _format_previous_clip_continuity_block(
      previous_clip: Optional[Mapping[str, Any]],
      *,
      prev_clip_index: int,
      current_refs: Sequence[Mapping[str, Any]] = (),
      window_duration_sec: Optional[float] = None,
      overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
      selected_camera: Optional[Mapping[str, Any]] = None,
      camera_explicitly_changed: bool = False,
  ) -> str
  ```
- **Contract:**
  - Always states exact sampled-window axis: `00:00.000–00:00.917` (`{overlap_frames}f`) is physically occupied by Clip `i-1`'s ending tail (discarded at splice); `[Shot 1]` continues Clip `i-1`'s ending pose, direction, lighting, and location across `00:00.000–00:00.917` before advancing after `00:00.917`.
  - When `window_duration_sec` is provided, states full sampled window end (`window_duration_sec`) and exact valid `[Shot N] At MM:SS.mmm` (`N >= 2`) cut window `[00:01.420, max_cut_sec]`.
  - Includes Clip `i-1`'s camera framing (`camera_style_label` / `camera_motion` / `camera_style_id`).
    - If `camera_explicitly_changed`: instructs `[Shot 1]` to open from Clip `i-1`'s ending vantage during `00:00.000–00:00.917` and transition smoothly to `selected_camera` via continuous camera movement or an intentional `[Shot 2]` cut strictly `>= 00:01.420`.
    - Else: instructs maintaining Clip `i-1`'s camera vantage/direction across the handoff (forbidding an unrequested 180° flip at `t=0`).
  - **Different-Set / Location Anti-Teleport Check:** Compares environment keys (`kind == "set"` or pinned keyframes) in `current_refs` against `previous_clip["references"]`. Whenever `current_refs` attaches a set/location not matching `previous_clip`'s ending set/keyframe, emits an explicit directive forbidding instant room teleport at `00:00.000` — requiring `[Shot 1]` either to carry characters physically out of Clip `i-1`'s space into the new set after `00:00.917` OR sustain Clip `i-1`'s ending motion past `00:01.420` before cutting cleanly on a timed `[Shot 2] At MM:SS.mmm` (`>= 00:01.420`).
  - Preserves preceding clip's visual refs, `detailed_description` ending state, and `overall_soundscape`.

#### 5. `_adapt_scenario_for_attached_refs(scenario_text, clip_refs, clip_voices=(), *, preserve_all_subject_slots: bool = False) -> str` (`L1472`)
- **Responsibility:** Layout-aware scenario adaptation that NEVER deletes `<Subject 4>` when a `set`/`prop` precedes a `person` (`EC-02`).
- **Exact Logic:**
  - Compute `layout = compute_visual_slot_layout(clip_refs)`.
  - `max_subj = layout["subject_count"]`.
  - `person_subject_slots = [e["subject_slot"] for e in layout["entries"] if e["subject_slot"] is not None and e["kind"] == "person"]`.
  - Token replacement for `<Subject N>` vs bare `Subject N`:
    - Explicit angle-bracket `<Subject N>`: if `1 <= N <= max_subj` → **ALWAYS preserve `<Subject N>` verbatim**; else `"the other person"`.
    - Bare `Subject N`:
      - If `preserve_all_subject_slots == True` (ALWAYS passed by `_build_reroll_compiler_prompt` and custom builder): if `1 <= N <= max_subj` → `<Subject N>`, else `"the other person"`.
      - If `preserve_all_subject_slots == False` (Seed Bank Montage generic template): if `1 <= N <= len(person_subject_slots)` → `<Subject {person_subject_slots[N - 1]}>`, else `"the other person"`.
  - `@mention` replacement: walk `layout["entries"]`; match returns `<Subject {entry["subject_slot"]}>` when `entry["subject_slot"] is not None`, else `<Picture {entry["picture_slot"]}>` for pinned keyframes.
  - Unmentioned-people suffix: iterate `person_subject_slots` (not raw `picture_slot`!).

#### 6. `_remap_episode_slots_to_clip_slots(...)` (`L2179`)
- **Updated Signature:**
  ```python
  def _remap_episode_slots_to_clip_slots(
      text: str,
      *,
      clip_refs: Sequence[Mapping[str, Any]],
      subjects: Sequence[Mapping[str, Any]],
      items: Sequence[Mapping[str, Any]],
      sets: Sequence[Mapping[str, Any]],
      styles: Sequence[Mapping[str, Any]] = (),
      target_tag: Optional[str] = None,
      clip_local: bool = False,
      source_clip_refs: Optional[Sequence[Mapping[str, Any]]] = None,
  ) -> str
  ```
- **Exact Logic:**
  - **Branch 1 (`clip_local == True` OR `bool(layout["keyframe_slots_set"])`):**
    - **NEVER** construct category-sorted `episode_slots`!
    - If `not target_tag`: return `text` unchanged.
    - If `target_tag.lower() == "subject"`: map non-keyframe `<Picture k>` → `<Subject pic_to_subject[k]>`; keep pinned `<Picture k>` as `<Picture k>` and valid `<Subject 1..S>` as `<Subject s>` untouched.
    - If `target_tag.lower() == "picture"`: map `<Subject s>` → `<Picture subject_to_pic[s]>` keeping `<Picture k>` untouched.
  - **Branch 2 (`clip_local == False` and 0 keyframes — legacy episode-subset compaction ONLY):**
    - If `source_clip_refs` is provided: build `episode_slots` strictly from `source_clip_refs` (`1..len(source_clip_refs)`).
    - Else: build `episode_slots` from `subjects + [it for it in items if it.get("selected") is not False] + sets + styles` (NEVER counting `selected=False` unselected library items! Fixes `EC-03`).
    - Apply single-pass remap using canonical ref identity key `(kind, object_path/drive_file_id, drive_name)`.

#### 7. `_build_clip_ref2va_prompt(...)` (`L2380`)
- **Updated Signature (additive, safe defaults):**
  - Add `clip_local_slots: bool = True`, `source_clip_refs: Optional[Sequence[Mapping[str, Any]]] = None`, `window_duration_sec: Optional[float] = None`, `overlap_frames: int = CONTINUATION_OVERLAP_FRAMES`.
- **Wiring:**
  - Forward `clip_local=clip_local_slots, source_clip_refs=source_clip_refs` to every `_remap_episode_slots_to_clip_slots` call.
  - Forward `auto_anchor_missing_subjects=bool(verbatim)` to `format_ref2va_prompt` (BOTH Case 1 and Case 2).
  - Forward `window_duration_sec=window_duration_sec, overlap_frames=overlap_frames` to `validate_ref2va_prompt` (BOTH Case 1 and Case 2).

#### 8. `_validate_and_hydrate_compiled_clips`, `compile_episode_prompts`, `compile_verbatim_episode` (`L2615`, `L3237`, `L2932`)
- **`compile_episode_prompts` (`L3466`):** Preserve `"selected"` on `items` passed into `_validate_and_hydrate_compiled_clips` (do NOT strip `"selected"` beforehand!).
- **`_validate_and_hydrate_compiled_clips` (`L2722–L2795`):**
  - Compute `refs_match_planned`: True when `planned_refs` exists and `len(refs) == len(planned_refs)` with matching ordered identity keys.
  - Set `use_clip_local = bool((planned_refs and not has_explicit_override) or (not level2_enabled) or refs_match_planned)`.
  - Pass `clip_local_slots=use_clip_local`, `source_clip_refs=(planned_refs if (planned_refs and not use_clip_local) else None)` into `_build_clip_ref2va_prompt`.
  - Clean `manifest["assets"]` via `normalize_episode_level_assets(...)` (or via `validate_episode_manifest`).

#### 9. `reroll_single_clip` & `_build_reroll_compiler_prompt` (`L3508`, `L1756`)
- **Clip-Local Reference Binding (`EC-02`):**
  - When `existing_clip.get("references")` is non-empty, ALWAYS preserve `refs = copy.deepcopy(existing_clip["references"])` in exact `1..K` order (never feed cross-clip `validated_draft["assets"]` or unselected GCS items into `_assign_clip_references`!). Only fall back to `_assign_clip_references` if `existing_clip.get("references")` is empty.
  - Pass `clip_local_slots=True` to `_build_clip_ref2va_prompt` on BOTH Verbatim and LLM reroll paths.
- **Scenario Adaptation (`EC-02`):**
  - In `_build_reroll_compiler_prompt` (`L1896`), call `_adapt_scenario_for_attached_refs(raw_scenario, prev_refs, prev_voices, preserve_all_subject_slots=True)`.
- **Chained Camera Inheritance & Persistence (`EC-05`):**
  - Check optional `req_cam_id = str(request.get("camera_style_id") or "").strip()`.
  - When `target_chained == True` (`target_idx >= 2`):
    - `prev_sibling = updated_draft["clips"][target_idx - 2]`.
    - If `req_cam_id and req_cam_id.lower() != "auto"`: select matching camera from `raw_cam_bank` and compute `camera_explicitly_changed`.
    - Else: inherit via `_resolve_inherited_previous_camera(prev_sibling, raw_cam_bank)` (falling back to `existing_clip`'s camera or `draw_distinct_camera_styles` only if `prev_sibling` has none). Never draw contrasting random camera avoiding `prev_cam_id`!
  - Persist `camera_style_id` and `camera_style_label` onto `new_clip` on LLM reroll (and preserve/fallback `camera_motion`).
- **Chained Sampled-Window Continuity & Start-Frame Guidance (`EC-05`, `EC-06`, `§2.4 #2`):**
  - Compute `c_window_dur = effective_clip_window_duration_sec(c_frames, chain_from_previous=target_chained, continuation=c_cont)`.
  - Pass `window_duration_sec=c_window_dur`, `overlap_frames=c_cont["overlap_frames"] if c_cont else CONTINUATION_OVERLAP_FRAMES` to `_build_clip_ref2va_prompt` AND into `_build_reroll_compiler_prompt` (so prompt instructions cite `[1.42s, c_window_dur - 0.50s]` chained vs `[0.50s, vis_dur - 0.50s]` unchained).
  - Pass `current_refs=prev_refs`, `window_duration_sec`, `selected_camera`, `camera_explicitly_changed` into `_format_previous_clip_continuity_block(...)`.
  - Inject `_build_start_frame_continuity_instructions(prev_layout, dialogue_mode=eff_clip_dialogue)` into `_build_reroll_compiler_prompt`.
- **Shared Chain-Root Seed Inheritance & Downstream Sync (`EC-05`, `EC-07`):**
  - Resolve explicit optional `req_seed = request.get("seed")`.
  - When `target_chained == True` and `req_seed is None`: trace chain root seed from `updated_draft["clips"][target_idx - 2]["seed"]` (both Verbatim and LLM reroll!).
  - When `target_chained == False`: mint distinct new seed (unless `req_seed` explicitly supplied), and after updating `updated_draft["clips"][target_idx - 1] = new_clip`, propagate `new_clip["seed"]` forward across all immediately contiguous chained followers (`clips[j]["chain_from_previous"] == True`)!

#### 10. `reindex_custom_clips(clips)` (`L3959`)
- Track `cur_chain_root_seed: Optional[int] = None`.
- When `new_idx == 1` or `not want_chain` or cap-reset to unchained: capture `cur_chain_root_seed = int(clip_copy["seed"])` (if positive int).
- When `clip_copy["chain_from_previous"] == True` and `cur_chain_root_seed is not None`: set `clip_copy["seed"] = cur_chain_root_seed`.
- Guarantees `EC-07` deterministically on delete, reorder, or cap reset.

#### 11. `compile_single_custom_clip(...)` (`L4143`)
- **Chain Seed Inheritance (`L4312`):** When `is_chained == True` and explicit `seed is None` (or blank) and `isinstance(previous_clip, Mapping)` with positive int `previous_clip.get("seed")`, inherit `c_seed = int(previous_clip["seed"])`.
- **Chain Camera Inheritance (`L4322`):** When `is_chained == True` and `camera_style_id` is None/blank/`"auto"`, inherit via `_resolve_inherited_previous_camera(previous_clip, cam_bank)` (never random contrasting draw); compute `camera_explicitly_changed` when operator explicitly picked a different camera.
- **Sampled-Window Axis & Continuity Prompting (`L4480–L4530`):**
  - Compute `c_window_dur = effective_clip_window_duration_sec(c_frames, chain_from_previous=is_chained, continuation=c_continuation)`.
  - Compute `min_cut_sec = 1.42 if is_chained else 0.50` and `max_cut_sec = round((c_window_dur if is_chained else c_dur) - SHOT_END_MIN_REMAINING_SEC, 2)`.
  - Pass `current_refs=bound_refs`, `window_duration_sec=c_window_dur`, `overlap_frames=c_continuation["overlap_frames"]`, `selected_camera=selected_cam`, `camera_explicitly_changed=camera_explicitly_changed` into `_format_previous_clip_continuity_block(...)`.
  - Inject `_build_start_frame_continuity_instructions(layout, dialogue_mode=eff_dialogue)` into `user_prompt`.
  - Update clip spec line in `user_prompt` to display exact `[min_cut_sec, max_cut_sec]` valid `[Shot N]` cut bounds (and `window_duration_sec` when chained).
- **Clip-Local Assembly (`L4371` Verbatim, `L4579` LLM):** Pass `clip_local_slots=True`, `window_duration_sec=c_window_dur`, `overlap_frames=(c_continuation["overlap_frames"] if c_continuation else CONTINUATION_OVERLAP_FRAMES)` into `_build_clip_ref2va_prompt`.

---

### 3.4 Module 4 — `platodoom/gemini_compiler.py` & `platodoom/web_api.py` (Tier 3A Public `+ Create` Parity)

1. **`platodoom/gemini_compiler.py` — `compile_website_custom_scene_submission(...)` (`L572`):**
   - Replace naive `style_slots.append(idx + 1)` with `layout = compute_visual_slot_layout(visual_refs); style_slots = list(layout["style_subject_slots"])` after `validate_clip_frame_roles(...)` so pinned keyframes preceding a style ref never misnumber `<Subject s>`.
   - **Post-Costar Recompute (`L748–L760`):** After `select_website_auto_seed_and_costar(...)` mutates `visual_refs`, run `validate_clip_frame_roles(...)`, recompute `post_layout = compute_visual_slot_layout(visual_refs)`, and if `post_layout["style_subject_slots"] != style_slots`: re-resolve `eff_visual_style = resolve_visual_style(episode_style=submission.get("visual_style"), channel_default_style=ch_manifest.get("default_visual_style"), has_style_reference=bool(post_layout["style_subject_slots"]), style_ref_slots=post_layout["style_subject_slots"])`.
   - **Clean Assets (`L824–L828`):** Build `raw_manifest["assets"]` via `normalize_episode_level_assets(...)` so clip-local keys (`picture_slot`, `frame_role`, `keyframe_time_sec`) never enter top-level `assets`.
2. **`platodoom/web_api.py` — `_normalize_scene_submission_payload(...)` (`L1697–L1795`):**
   - Run `validate_clip_frame_roles(...)` prior to `resolve_visual_style(...)` (or recompute `style_slots` via `compute_visual_slot_layout(visual_refs)["style_subject_slots"]`) so independent `<Subject s>` slot indexing and `[cite: ...]` sanitization match `gemini_compiler.py` identically.

---

### 3.5 Module 5 — `platodoom/films.py` (Tier 3B Local Studio SPA & HTTP Boundary)

#### A. Embedded JavaScript Mirrors
1. **Citation Sanitization (`L8952–L9135`):**
   - Add `sanitizeStylePromptJS(raw)` stripping `/\[\s*cite\s*:[^\]]*\]/gi` and space-before-punctuation, collapsing whitespace.
   - Use in `getEpisodeVisualStyleInputJS()`, `getActiveEpisodeVisualStyleJS()`, and `computeStyleSignatureJS()` for 1:1 `style_signature` parity with Python (`EC-12`).
2. **Honest Underlying-Provenance Advisories (`L9158–L9265`, `L9469`, `L11351`, `L11515`, `L11680`):**
   - `resolveEffectiveClipProvenanceJS(ref, vs)`: return `raw_provenance: rawProv` and `provenance_override: override` on every branch.
   - `resolveEffectiveVisualRetentionJS(ref, effStyle)`: check `underlyingIsRaw = prov.raw_provenance !== "stylized"` and `keepAsIsOverride = prov.provenance_override === "stylized" || prov.provenance_override === "keep_as_is" || (r.keep_as_is === true && underlyingIsRaw)`. Whenever `isStylized && !isPinnedKf && kind !== "style" && underlyingIsRaw && (lockedMarker === "fully_preserved" || keepAsIsOverride)`, return `advisory_code: "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` and clear `physics_advisory` warning (`EC-10`).
   - `collectPhysicsAdvisoriesJS(refs, effStyle)`: iterate `kcComputeVisualSlotLayout(refs).entries` so slot labels match independent `<Subject s>`.
   - `renderKcSets()`: add `kcSetsRetentionAdvisory` strip mirroring `renderKcCast()` / `renderKcAssets()`, and pass explicit `provenance_override` in all three rail advisory collectors.
3. **Sampled-Window Duration & Chained Technical Guards (`L9564`, `L13224–L13425`):**
   - Add `kcWindowDurationForClip(frames, chained)`.
   - In `checkRef2vaTechnicalGuards(clip)`:
     - Mirror exact `[0.50, visDur - 0.50]` (unchained) and `[1.42, winDur - 0.50]` (chained) bounds (`EC-06`).
     - Mirror `"location environment"` rejection on `kind === "person"` (`EC-04`).
     - Mirror `INVALID_SPEAKER_SLOT_KIND`: reject `<Subject s> (Sx)` paired with `<d>` when `s` is `set` or `style` (`EC-04`).
4. **Shared Chain-Root Seed Sync & Clean Draft Assets (`L10685`, `L10734`, `L13545`, `L13977`):**
   - `reindexKcDraftClips()`: track `curChainRootSeed`; reset on unchained/root clip and assign `clip.seed = curChainRootSeed` on contiguous chained clips (`EC-05`, `EC-07`).
   - Draft Card `seedInput` `change` handler (`L13977`): when editing a clip's seed, call `reindexKcDraftClips()` + `renderKcDraft()` when `!clip.chain_from_previous` (propagating root seed to chained followers cleanly), and show tooltip `"Inherited from chain root"` on chained followers.
   - `syncKcDraftAssetsAndMusic()` (`L10734`): clone each deduplicated reference (`Object.assign({}, r)`), `delete` `picture_slot`, `frame_role`, `keyframe_time_sec`, `_middleTimeTouched`, and assign globally unique sequential episode IDs (`set_1..set_M`, `item_1..item_P`, `style_1..style_Q`) (`EC-02`).
   - `recompactClipReferencesAndPrompt(clip)` (`L13545`): skip category-rank sorting when `kcState.draft && kcState.draft.episode_mode === "custom_clip_builder"` to preserve non-canonical user click order during Draft Card edits.

#### B. HTTP Server Handler Hygiene (`L21742–L21805`)
- In `POST /api/channels/<cid>/reroll-clip`: check whether the target clip in `body["draft"]["clips"]` already has non-empty `references`. If so, DO NOT query/inject unselected GCS `refs/assets/` items into `body["items"]` (eliminates cross-clip/unselected catalog pollution AND saves an unnecessary GCS RPC).

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module & Function Dependency Graph

```mermaid
flowchart TD
    M1["Step 1: platodoom/visual_styles.py\n- sanitize_visual_style_text\n- resolve_effective_clip_provenance (+stored_provenance)\n- resolve_effective_visual_retention (honest advisory)"]

    M2A["Step 2A: platodoom/channels.py (Time & Assets)\n- effective_clip_window_duration_sec\n- validate_detailed_description_shot_timecodes\n- normalize_episode_level_assets"]
    M2B["Step 2B: platodoom/channels.py (Prompt & Manifest)\n- format_ref2va_prompt (no silent masking / auto_anchor flag)\n- _find_invalid_speaker_slot_bindings\n- validate_ref2va_prompt (SLOT_SEMANTIC_MISMATCH, person guard, INVALID_SPEAKER_SLOT_KIND)\n- validate_episode_manifest (seed sync, clean assets, window_dur)"]

    M3A["Step 3A: platodoom/episode_compiler.py (Helpers)\n- MINIMAX_H3_REF2VA_SYSTEM_PROMPT\n- _resolve_inherited_previous_camera\n- _build_start_frame_continuity_instructions\n- _format_previous_clip_continuity_block\n- _adapt_scenario_for_attached_refs\n- _remap_episode_slots_to_clip_slots\n- _build_clip_ref2va_prompt"]
    M3B["Step 3B: platodoom/episode_compiler.py (Entrypoints)\n- compile_single_custom_clip\n- reroll_single_clip & _build_reroll_compiler_prompt\n- compile_episode_prompts & compile_verbatim_episode\n- _validate_and_hydrate_compiled_clips\n- reindex_custom_clips"]

    M4["Step 4A (Parallelizable Track): Public + Create\n- platodoom/gemini_compiler.py\n- platodoom/web_api.py"]
    M5["Step 4B (Parallelizable Track): Local Studio\n- platodoom/films.py (JS mirrors + POST /reroll-clip)"]

    M6A["Step 5A: Test Updates & New FS-038 Part 1 Suite\n- tests/test_fs030_visual_retention_controls.py\n- tests/test_fs038_part1_compiler_and_studio.py"]
    M6B["Step 5B: Automated & Live Runtime Verification\n- node --check Studio JS\n- pytest (all 8 suites)\n- Playwright live FilmsLocalServer checks (a)(b)(c)\n- git diff scope audit"]

    M1 --> M2B
    M2A --> M2B
    M1 --> M3A
    M2B --> M3A --> M3B
    M2B --> M4
    M3B --> M4
    M1 --> M5
    M2B --> M5
    M3B --> M5
    M4 --> M6A
    M5 --> M6A
    M6A --> M6B
```

### 4.2 Execution DAG: Sequential Critical Path vs Parallelizable Paths

Because Stage 3 runs with a **single implementer** (`architecture-implementer`) in a single worktree (zero merge collisions), execute in strict topological order, batching independent parallelizable tracks cleanly:

| DAG Wave | Mode | Tasks & Exact Files | Gate to Proceed |
|---|---|---|---|
| **Wave 1** | Sequential (Foundation) | Edit `platodoom/visual_styles.py` (`sanitize_visual_style_text`, `stored_provenance`, honest `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`). | Quick import & unit smoke check (`python3 -c` / `pytest tests/test_fs028_visual_styles_and_zero_lora.py -k style`). |
| **Wave 2** | Sequential (Core Contracts) | Edit `platodoom/channels.py` (`effective_clip_window_duration_sec`, `validate_detailed_description_shot_timecodes`, `format_ref2va_prompt`, `_find_invalid_speaker_slot_bindings`, `validate_ref2va_prompt`, `normalize_episode_level_assets`, `validate_episode_manifest`). | `format_ref2va_prompt` / `validate_ref2va_prompt` contracts ready for all 4 compiler paths. |
| **Wave 3** | Sequential (Compiler Engine) | Edit `platodoom/episode_compiler.py` (system prompt, camera/start-frame/continuity helpers, `_adapt_scenario_for_attached_refs`, `_remap_episode_slots_to_clip_slots`, `_build_clip_ref2va_prompt`, all 4 compiler entrypoints, `reindex_custom_clips`). | Compiler paths fully aligned with Tier 0 & Tier 1 contracts. |
| **Wave 4** | **Parallelizable** (Track A ∥ Track B) | **Track A:** Edit `platodoom/gemini_compiler.py` & `platodoom/web_api.py` (layout `style_subject_slots`, post-costar style recompute, clean `assets`).<br>**Track B:** Edit `platodoom/films.py` (JS style sanitizer, honest advisory mirrors + `renderKcSets` strip, `kcWindowDurationForClip` + `checkRef2vaTechnicalGuards`, `reindexKcDraftClips` seed sync, clean `syncKcDraftAssetsAndMusic`, `recompactClipReferencesAndPrompt` custom-builder order, `POST /reroll-clip` hygiene). | Both tracks share zero file overlap; run `node --check` on extracted `_render_studio_html()` JS immediately after Track B! |
| **Wave 5** | Sequential (Test Alignment & New Coverage) | 1. Update superseded silent-overwrite assertions in `tests/test_fs030_visual_retention_controls.py` (`test_03` & `test_04`).<br>2. Create `tests/test_fs038_part1_compiler_and_studio.py` covering every Part 1 contract (`EC-01`–`EC-07`, `EC-10`, `EC-12`, all 4 compilers, 6 non-canonical ref orders, all 4 semantic guards, chain continuity/seeds/timecodes, advisories, citation hygiene, clean assets). | Run `PYTHONPATH=. pytest -q` across **all 8 suites** (`test_fs038_part1`, `test_fs028`, `test_fs030`, `test_fs031`, `test_fs035`, `test_fs036`, `test_web_api`, `test_batch_storage_and_compiler`) — 100% pass, 0 failures. |
| **Wave 6** | Sequential (Live Runtime Reality & Hygiene) | Boot real local `FilmsLocalServer(port=0)` with isolated `_FakeGCSClient` + `ChannelGCSStore` (zero live GCS mutations) and execute live verification via scoped `playwright` MCP (`0` JS console errors):<br>• **(a) Honest Advisory:** Stylized channel + `raw_photo` ref → toggle `Keep as-is` + `fully_preserved` → assert `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory visibly renders.<br>• **(b) Non-Canonical Slot Fidelity:** Attach `[person, person, set, person]` (0 keyframes) in `{Custom Clip Builder}` → verify `1..4` pills & compiled Clip 1 prompt preserve exact 1:1 slots.<br>• **(c) Chained Continuity & Clean Assets:** Enable `Chain from previous clip` on Clip 2 with a 2nd set → compile → assert `draft.assets.sets` has unique `set_1`/`set_2` with zero clip-local keys and Clip 2 inherited Clip 1's `seed` & `camera_style_id`.<br>Teardown: close browser, stop server, delete any temp `.playwright-mcp/` artifacts, verify `git status` & `git diff --name-only` strictly within Part 1 scope. | All `{correct required outputs}` empirically verified with zero `{errors}`. |

---

## 5. Edge-Case Traceability & Objectively Measurable `{correct required outputs}`

| Case / Spec Ref | Verification Scenario | Authoritative Module(s) | Exact Measurable `{correct required outputs}` |
|---|---|---|---|
| **EC-01** (§2.3 #1) | Attach `[person, person, set, person]`, `[set, person]`, `[prop, person]`, `[style, person]`, `[person, set, prop]`, `[person, style, set]` with **0 pinned keyframes** across Custom Clip Builder (LLM + Verbatim), Public `+ Create`, Re-Roll, Episode Compile. | `episode_compiler.py`, `gemini_compiler.py`, `channels.py` | `clip["references"][i]["picture_slot"] == i+1`; `<Subject s>` cites exact `<Picture s>` across all 6 Ref2VA sections; zero swaps/collisions. |
| **EC-02** (§2.3 #3) | Multi-clip custom draft (Clip 1 uses `set_1`, Clip 2 uses `[p1, p2, set_2, p4]` with situation citing `<Subject 4>`); sync draft assets & run `reroll_single_clip` on Clip 2. | `films.py`, `channels.py`, `episode_compiler.py` | `episode["assets"]["sets"]` has distinct `set_1` & `set_2` with ZERO `picture_slot`/`frame_role`/`keyframe_time_sec`; reroll prompt preserves `<Subject 4>` untouched (never `"the other person"`); Clip 2 compiles against its own 4 slots. |
| **EC-03** (§2.3 #2) | Full & Verbatim Episode Compile with unselected `selected=False` GCS items alongside selected `sets`/`styles`. | `episode_compiler.py`, `films.py` | Unselected items never shift `set`/`style` slot indices; selected sets/styles preserve exact 1:1 `<Subject>` tags. |
| **EC-04** (§2.3 #4) | Hallucinating LLM: (a) defines `person` as `"location environment"`; (b) assigns `<Subject 3> (S1)` + `<d>...</d>` to `kind="set"` or `"style"`; (c) emits contradictory `retention_analysis` marker; (d) drops attached `<Subject s>` from `summary` & `detailed_description`. | `channels.py`, `episode_compiler.py` | Hard fail-fast `FilmsValidationError` (HTTP `400`): (a) `INVALID_REF2VA_SCHEMA`, (b) `INVALID_SPEAKER_SLOT_KIND`, (c) `SLOT_SEMANTIC_MISMATCH` / `INVALID_REF2VA_SCHEMA` (formatter preserves contradictory marker instead of overwriting), (d) `GHOST_REFERENCE_IMAGE` (LLM run does not auto-append boilerplate to `summary:`). Verbatim `retention_analysis=None` default-fill & auto-anchoring remain intact. |
| **EC-05** (§2.2 #1, #3) | Clip 2 with `chain_from_previous=True`, Camera=Auto, after Clip 1 (`camera_style_id="handheld_34"`, `seed=2097670040`). | `episode_compiler.py`, `channels.py` | Clip 2 `camera_style_id == "handheld_34"` and `seed == 2097670040`; LLM prompt includes Clip 1's camera framing, `00:00.000–00:00.917` hidden overlap, and anti-teleport rule when sets differ. |
| **EC-06** (§2.2 #2) | Chained `5s`/`10s`/`15s` clips with `[Shot 2] At 00:00.800` or `00:01.410` or `00:10.500` (on `10s`) vs valid `[1.42s, 5.38s/10.33s/14.58s]`; unchained `< 0.50s`. | `channels.py`, `episode_compiler.py`, `films.py` | Rejected fail-fast with `INVALID_SHOT_TIMECODE` (`400`) in Python and flagged by JS `checkRef2vaTechnicalGuards`; interior cuts inside exact `[1.42s, 5.38s/10.33s/14.58s]` pass. |
| **EC-07** (§2.2 #3) | 3-clip chain `[C1, C2(chain), C3(chain)]`; delete C1 or move C2 to #1; toggle `Chain ON` on Clip 2; reroll Clip 1 root. | `episode_compiler.py`, `films.py`, `channels.py` | While chained to C1, C1/C2/C3 share C1's seed; promoting C2 to #1 resets C2 `chain_from_previous=False` as new chain root and keeps C3 synced to C2's seed; rerolling C1 propagates new seed to chained followers. |
| **EC-10** (§2.4 #1) | Stylized style + `raw_photo` (`already_stylized=False`) with `provenance_override="stylized"` (`Keep as-is`) alone OR paired with `retention_mode="fully_preserved"`. | `visual_styles.py`, `films.py` | Both Python `resolve_effective_visual_retention` and JS `resolveEffectiveVisualRetentionJS` emit `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`; Studio UI visibly displays advisory strip (`0` suppression). |
| **§2.4 #2** | Clip with pinned `start_frame` (`<Picture 1>`) + character `person` references (`<Subject 1..2>`) + dialogue. | `episode_compiler.py` | LLM prompt explicitly injects `START-FRAME SCALE & IDENTITY CONTINUITY` requiring continuous opening inside `<Picture 1>`, smooth push-in/movement scale bridging, and zero `"studio-like space"` acoustics cues. |
| **EC-12** (§2.4 #4) | Custom visual style `"sleek cinematic framing[cite: 11]."` or `"neon [CITE: 1, 2] glow"`. | `visual_styles.py`, `films.py` | Resolved `visual_style["prompt"]`, `label`, and `signature` contain zero `[cite: ...]` markup (`"sleek cinematic framing."`); JS and Python `style_signature` match byte-for-byte. |

---

## 6. Known Subtle Regression Traps & Mitigations (Pre-Verified)

1. **`tests/test_fs030_visual_retention_controls.py` (`test_03` & `test_04`):** Explicitly asserted the pre-FS-038 silent marker overwrite behavior (`_drifting_llm` returning `WRONG MARKER` / `fully_copy`). Update `test_03` and `test_04` per FS-038 §2.3 #4: verify contradictory explicit markers now fail fast (`SLOT_SEMANTIC_MISMATCH` / `INVALID_REF2VA_SCHEMA`), update happy-path mocks to emit matching locked markers, and retain `retention_analysis=None` Verbatim auto-generation tests. Keep `test_03` lines 275–280 (`fully_copy` → `INVALID_REF2VA_SCHEMA`) and lines 300–313 (raw photo `fully_preserved` under stylization → `INVALID_REF2VA_SCHEMA`) passing verbatim.
2. **`tests/test_fs035_social_full_parity.py` (`_fake_gemini_compiler`, L349):** Mock Gemini response attaches `[person, style]` + `<Audio 1>` while omitting `<Audio 1>` from `detailed_description` and omitting `retention_analysis` entirely (`None`). Mitigation: (a) keep `retention_analysis=None` default-fill intact, (b) gate ONLY `<Subject s>` summary auto-append (`L3155–L3182`) with `auto_anchor_missing_subjects=bool(verbatim)` while keeping `<Audio 1..M>` summary citation (`L3185–L3194`) intact (note `<Subject 2>` style ref is already cited by `build_default_style_opening` in `desc_body`!).
3. **`tests/test_fs036_long_clips_keyframes_chaining.py` (`L378–L385` & `L570–L635`):**
   - `L378`: `start_frame` with `retention_mode="auto"` and `provenance="raw_photo"` under stylization MUST still return `high_conflict_advisory=None` (guaranteed by `not is_pinned_keyframe` guard).
   - `L609`: Clip 1 has `seed=11` and Clip 2 is chained (`reroll_single_clip`); Clip 2 now inherits `seed=11` and Clip 1's camera cleanly (verified: `test_fs036` does NOT assert `rr["clip"]["seed"] != 11`).
4. **`platodoom/gemini_compiler.py` Auto-Costar + Style Reference Slot Shift:** When visitor submits `[person1, style_ref]` with blank scenario and auto-costar inserts `costar` at index `1` (`[person1, costar, style_ref]`), recomputing `style_subject_slots` and `eff_visual_style` AFTER `select_website_auto_seed_and_costar` ensures `eff_visual_style["prompt"]` cites `<Subject 3>` instead of stale `<Subject 2>`.
5. **Embedded Python-in-JS Brace Escaping (`platodoom/films.py`):** Remember `_render_studio_html()` uses Python f-string formatting (`{{` / `}}` for literal JS braces and `\\` for regex escapes). Always verify with `node --check` on extracted `<script>` blocks from `_render_studio_html("test-csrf", 8765)`.

