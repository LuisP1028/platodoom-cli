# Implementation Blueprint (Auto-Bridged Stage 2 for FS-046 Part 2 Run `20261228T054916-457-3fkp`)

## FS-046 PART 2 OF 3 Governance, Episode Studio Voice-Swap UI & Zero Regex Surgery Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; permanently eliminate post-compile regex prompt surgery; never weaken FS-042/FS-043/FS-045 Episode Studio or Voice Studio capabilities.
- **STRICT PART 2 SCOPE ONLY (`platodoom/films.py` + Part 2 pytest & Playwright browser verification suites):**
  - **IN SCOPE (§2.2 manual lock UI, §3.1 #2, §4 #1 & #4, §5.1, §5.2 UI/JS, §5.3, §6 EC-01, EC-02, EC-05, EC-06, EC-08, EC-11, §7.1 #2 & #4):**
    1. **Decluttered Default Clip Authoring — Single Character-Chip `Voice:` Control (`platodoom/films.py` — §3.1 #2, §5.1 #1–#2):**
       - Show strictly **one** clean `Voice:` selector right on each attached character chip (both in the top clip builder and on compiled clip cards), pre-filled with that character's linked Voice Studio voice or `None / Native`.
       - By default (**Voice Swap** mode), keep the heavy `Dialogue Track (Voice Studio)` box, `Start(s)` timers, `Assemble & Preview` button, and old legacy `<Audio 1..3>` (`+ Attach Voice` / `Attach Voice & Re-Compact`) bars **completely hidden** from clip cards.
       - Show per-character retention lock control defaulting to `fully_preserved` on uploaded character references across all channels (including stylized) while preserving manual selection of `partially_preserved` / `attribute_transfer` / `weak_reference` (`EC-01`, `EC-02`).
    2. **Opt-In Advanced Disclosures & Room Acoustics Preset (`platodoom/films.py` — §4 #1 & #4, §5.1 #2–#4):**
       - **Precision Override (Exact Pre-Recorded Line):** Tucked behind a discreet opt-in toggle per clip. Enabling it reveals pre-recorded Voice Studio take selection, timeline fit bar, Assemble & Preview, and start timing cleanly BEFORE compiling — and if the episode is still set to `8-Step Turbo`, surfaces a clear non-blocking plain-English advisory recommending `20-Step Stock Base` with a 1-click button to switch that episode to `20-Step Base` (`EC-08`).
       - **Legacy MiniMax Native Timbre (`<Audio 1..3>`):** Tucked strictly behind a collapsed advanced toggle for backward compatibility, never shown alongside Voice Swap or Precision Override.
       - **Single-Speaker Voice-Swap Guard (`EC-05`):** When 2+ distinct Voice Studio voices are assigned as active speakers in one clip in Voice Swap mode, immediately display a clear plain-English warning explaining Voice Swap handles 1 speaking voice per clip and offering `1 shot = 1 beat` split guidance OR 1-click switch to Precision Override.
       - **Room Acoustics Preset Control:** Expose a simple optional per-clip selector (`Auto / Subtle Room` default, `Hallway / Echo`, `Outdoor`, `Dry`) on Voice-Swap and Precision-Override clips.
    3. **Zero Regex Prompt Surgery & Deterministic `Needs Re-Compile` State Machine (`platodoom/films.py` — §5.2, EC-11):**
       - Permanently remove `sync-dialogue-prompt` and all frontend regex stripping/gluing of `<d>...</d>` lines onto compiled prompt text.
       - Whenever the operator edits a clip's spoken wording, linked voice, voice mode (`Voice Swap` <-> `Precision Override`), or Precision-Override timing AFTER compiling, transition the clip deterministically to **`Needs Re-Compile`**, show a clear single **`Re-Compile Clip`** action that regenerates the full 6-section prompt cleanly, and block publish / immediate render / batch enqueue on stale `Needs Re-Compile` clips.
    4. **Per-Episode Render Profile Toggle (`platodoom/films.py` — §5.3):**
       - Preserve **8-Step Turbo (Default)** everywhere and expose one clean per-episode toggle (**`8-Step Turbo (Default)`** <-> **`20-Step Base (Max Detail)`**) that persists accurately across Direct Studio launch and Batch Queueing, without relaxing `{Public TikTok-Style Website}` `<= 15s` bounds.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..044*.mts`, `.sandcastle/scan-plan-implement-fs046-part{1,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 2 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs046_part2_studio_voice_swap_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus inspecting live rendered UI via `playwright` MCP screenshots/snapshots/console checks) asserting: (1) default clip builder & clip cards show strictly `1` character-chip `Voice:` control with stacked Dialogue Track & legacy `<Audio 1..3>` bars completely hidden (`is_visible() == False`); (2) assigning 2 distinct swapped voices inside one Voice-Swap clip triggers the multi-speaker advisory clearly; (3) toggling Precision Override reveals exact pre-recorded controls + non-blocking 20-step Base advisory on 8-step Turbo with working 1-click switch; (4) editing spoken wording or voice mode post-compile marks the clip `Needs Re-Compile`, blocks stale publish/render, and cleanly re-compiles with zero regex surgery; (5) per-episode `8-Step Turbo <-> 20-Step Base` toggle and Room Acoustics preset persist accurately with `0` browser console errors — plus keep `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (updating legacy assertions that expected Dialogue Track to be expanded by default or `sync-dialogue-prompt` regex patching to match FS-046 §5), and `tests/test_batch_architecture_and_ui.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_046.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T054916-457-3fkp/refined-specification.md`, `wayfinder/20261228T054916-457-3fkp/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T054916-457-3fkp/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Contracts & Execution DAG — FS-046 Part 2 of 3

**Run ID:** `20261228T054916-457-3fkp`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; handed off directly to single-owner Stage 3 `architecture-implementer`)  
**Target Spec:** `functional_specification_046.md` — Part 2 of 3 (§2.2 [manual retention lock UI], §3.1 #2, §4 #1 & #4, §5.1, §5.2 [UI/JS], §5.3, §6 [EC-01, EC-02, EC-05, EC-06, EC-08, EC-11], §7.1 #2 & #4)  
**Prerequisite Merged Base:** Commit `5187d66` (*FS-046 Part 1: Neutral prompt compiler, `fully_preserved` character locks, Voice-Swap schemas, `Needs Re-Compile` fingerprinting, and 800-sample audio alignment*)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Architectural Scope, Ownership Boundaries & First-Principles Invariants

### 1.1 Strict File Ownership (Zero Out-of-Scope Mutations)

| Category | Exact Files | Ownership & Rules |
|---|---|---|
| **Application Edit Target (Single File)** | `platodoom/films.py` | Sole application file modified in Part 2. Contains local HTTP API routes (`FilmsLocalServer._build_handler_class`), embedded SPA HTML/CSS (`_render_studio_html`), and embedded SPA JS (`_render_studio_html`, single `<script>` block). |
| **New Part 2 Verification Suite** | `tests/test_fs046_part2_studio_voice_swap_ui.py` | Dedicated Part 2 verification suite covering V8 `node --check`, zero regex surgery static audit, Node-vs-Python SSOT mirror parity, loopback HTTP API + fake GCS contract tests, and live headless Playwright Chromium E2E with 0 console/page errors. |
| **Surgical Legacy UI Test Alignment** | `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`<br>`tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py`<br>`tests/test_fs038_part1_compiler_and_studio.py` | Minimal targeted updates ONLY where older pre-FS-046 tests asserted superseded pre-FS-046 UI behavior (unhidden default `Dialogue Track` panels, deleted `sync-dialogue-prompt` regex patching, publishing without clicking `Re-Compile Clip`, or pre-FS-046 `kind="person"` `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory). |
| **Compatibility Preservation Suites (MUST Stay 100% Green)** | `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`<br>`tests/test_fs042_part2_custom_clip_builder_ui.py`<br>`tests/test_fs034_studio_declutter_and_previews.py`<br>`tests/test_fs030_visual_retention_controls.py`<br>`tests/test_batch_architecture_and_ui.py` | Zero regressions permitted. All retained DOM IDs (`kcProfileGrid`, `kcBaseStepsGroup`, `ccDialogueCheck`, `kcOpenColabTabBtn`, `kcAutorunColabBtn`, etc.), retained JS symbols (`ret-mode-select`, `updateClipRetentionLineInPlaceJS`, `recompactClipReferencesAndPrompt`, `retention-advisory-strip`, `retention-reroll-hint`), and isolated Node extraction harnesses MUST keep passing unmodified. |
| **Strictly Read-Only / Out of Scope (DO NOT EDIT)** | `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/` | Reuse Part 1 SSOT functions directly by import. Compensate for Part 3's not-yet-updated `films_colab.py` (`_align_manifest_for_target_profile` & `stage_episode_colab_notebook`) cleanly at the `films.py` HTTP route boundary. |

### 1.2 Core Engineering Invariants (First-Principles Constraints)
1. **Zero Post-Compile Regex Prompt Surgery (§5.2, EC-11):** Permanently delete `syncClipPromptToDialogueTrackJS` and `button[data-action="sync-dialogue-prompt"]` (0 occurrences anywhere in `platodoom/films.py`). Any post-compile change to prompt-driving clip inputs (`situation`, character chip `voice_id`, `voice_mode`, Precision Override lines/timing/wording, `num_frames`, `chain_from_previous`, `retention_mode`, `frame_role`, `dialogue_mode`) MUST leave `clip.prompt` verbatim untouched and transition the clip deterministically to `needs_recompile = true` until regenerated via full clean re-compilation (`Re-Compile Clip`).
2. **Exact Fingerprint Parity with Part 1 SSOT (`compute_clip_compile_fingerprint`):**
   - **Mutations that MUST set `needs_recompile = true`:** `situation`, `dialogue_mode`, `voice_mode`, `voice_swap`, `dialogue_track` lines (`line_id`, `speaker_type`, `character_ref`, `voice_id`, `spoken_text`, `language`, `start_offset_sec`, `duration_sec`), `voice_references`, `references` (`picture_slot`, `object_path`, `kind`, `frame_role`, `retention_mode`, `keyframe_time_sec`, `voice_id`, `speaking`), `num_frames`, `chain_from_previous`, `style_signature`.
   - **Mutations that MUST NOT falsely set `needs_recompile = true`:** `room_acoustics_preset` / `room_acoustics_resolved`, `Assemble & Preview` (`assembled_master_48k_gcs_path`, `assembled_guide_32k_gcs_path`, `dialogue_track_hash`, `speech_spans`), `gain_db`, `seed`, and episode-level `render_profile` toggling (`8-Step Turbo <-> 20-Step Base`).
3. **Zero Silent Fallbacks & Fail-Fast Multi-Layer Enforcement:**
   - **UI Layer:** Real-time inline validation & disabled publish/launch/enqueue controls (`#kcPublishBtn`, `#kcPublishQueueBtn`, `#kcOpenColabTabBtn`, `#kcAutorunColabBtn`) whenever any clip has `needs_recompile === true`, an unresolved EC-05 multi-speaker Voice-Swap conflict, or an empty Precision Override track.
   - **Local HTTP Route Layer (`platodoom/films.py`):** Independent fail-fast HTTP 400 enforcement on `/clips/compile`, `/reroll-clip`, `/episodes/publish`, `/colab/launch` (both `publish_first=True` AND `publish_first=False`), `/channels/<cid>/batch/enqueue`, and `/api/batch/enqueue`, surfacing exact Part 1 codes (`CLIP_NEEDS_RECOMPILE`, `MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `MISSING_VOICE_STUDIO_REFERENCE`, `INVALID_VOICE_MODE`, `INVALID_ROOM_ACOUSTICS_PRESET`).
   - **Route-Boundary Guard Against Unmodified `films_colab.py` (Part 3 Isolation):** Because `platodoom/films_colab.py` is read-only in Part 2 and its `_align_manifest_for_target_profile` only checks `is_dialogue_track_locked(...)` (not `voice_swap` or talking `dialogue_allowed`), `films.py` MUST resolve every episode's effective render profile via Part 1's `resolve_effective_render_profile_for_style(..., has_precision_override=..., has_talking_clips=...)` BEFORE delegating to `launch_episode_on_colab` or `_align_manifest_for_target_profile` — ensuring zero `r34l1sm` injection on talking clips and zero stale-clip launch bypasses.
4. **Isolated Node Extraction Harness Safety (`test_fs038_part1`, `test_fs042_part2`, `test_fs043_part3`):**
   - Existing unit tests extract specific individual JS functions (`checkRef2vaTechnicalGuards`, `resolveEffectiveVisualRetentionJS`, `reindexKcDraftClips`, `recompactClipReferencesAndPrompt`) via regex into minimal `node -e` harnesses that do NOT extract new FS-046 helper functions.
   - Therefore, any new FS-046 logic added inside those four extracted functions MUST be written either **self-contained inline** (zero external calls to newly introduced helpers) or strictly guarded via `typeof <newHelper> === "function"`.
5. **Single `<script>` Block & Operational Budget Compliance (§6.1):**
   - `_render_studio_html` emits strictly one valid ES script block verified via `node --check` (`0` syntax errors).
   - All local Studio UI interactions (`Voice:` chip change, EC-05 conflict check, Precision Override toggle, Room Acoustics selection, `8-Step Turbo <-> 20-Step Base` toggle, `Needs Re-Compile` state transition) execute synchronously in `< 5 ms` (well below `< 100 ms` budget), with zero blocking network calls on render-critical paths.
   - `{Public TikTok-Style Website}` (`<= 15s` bounds, `web_api.py`, `web/`) remains completely untouched.

---

## 2. End-to-End System Architecture & Dataflow

### 2.1 High-Level Dataflow Diagram

```mermaid
flowchart TD
    subgraph Browser["platodoom films Local SPA (platodoom/films.py::_render_studio_html)"]
        Load["Channel Load<br/>loadKnightcoreChannel()"]
        ProfBar["Per-Episode Render Profile Toggle<br/>#kcProfileGrid: 8-Step Turbo (Default) <-> 20-Step Base (Max Detail)<br/>+ #kcPrecisionOverrideTurboAdvisory (EC-08)"]
        Composer["Custom Clip Builder (#kcCustomClipComposer)<br/>• 1 inline Voice: control per character chip<br/>• Auto fully_preserved lock + manual override (EC-01/02)<br/>• EC-05 Multi-Speaker Warning + 1-click Precision Override<br/>• Room Acoustics preset (auto/subtle_room/hallway/outdoor/dry)<br/>• Discreet Opt-In Precision Override (pre-compile take picker + timeline)<br/>• Collapsed Legacy Timbre (hidden when Voice Swap / Precision active)"]
        ClipCard["Compiled Clip Card (#kcClipList :: renderKcDraft)<br/>• Single character-chip Voice: selector + retention lock<br/>• Compact voice-mode bar + Room Acoustics + Opt-In Precision Override<br/>• Editable Clip Situation / Spoken Wording input<br/>• Zero sync-dialogue-prompt / Zero regex surgery<br/>• Needs Re-Compile badge + Re-Compile Clip action (EC-11)"]
        Approve["Approve Bar (#kcPublishBtn / #kcPublishQueueBtn / Colab)<br/>Blocked whenever any clip needs_recompile or has EC-05 conflict"]
    end

    subgraph Server["Local HTTP Router (platodoom/films.py::FilmsLocalServer)"]
        R_Get["GET /api/channels/<cid><br/>+ room_acoustics_presets, valid_voice_modes"]
        R_Set["POST /api/channels/<cid>/settings<br/>Persists turbo_8step / base_20step (DEFAULT_BASE_STEPS=20)"]
        R_PatchV["PATCH /api/voice-studio/voices/<vid><br/>Updates default_character_ref in voice_meta.json"]
        R_Compile["POST /api/channels/<cid>/clips/compile<br/>Forwards voice_mode, voice_swap, room_acoustics_preset,<br/>dialogue_track, ref_image_max_edge_px"]
        R_Reroll["POST /api/channels/<cid>/reroll-clip<br/>Syncs voice_mode, voice_swap, room_acoustics_preset, situation"]
        R_Asm["POST /api/channels/<cid>/dialogue/assemble<br/>Forwards room_acoustics_preset & scene_text"]
        R_Guard["Shared Route Guard Helper:<br/>_inspect_episode_voice_and_staleness()<br/>_resolve_episode_route_render_profile()"]
        R_Out["POST /episodes/publish<br/>POST /colab/launch<br/>POST /channels/<cid>/batch/enqueue<br/>POST /api/batch/enqueue"]
    end

    subgraph Part1["Merged FS-046 Part 1 SSOT (Read-Only Imports)"]
        P1_VS["platodoom/visual_styles.py<br/>DEFAULT_BASE_STEPS=20, REF_IMAGE_MAX_EDGE_PX=1536"]
        P1_CH["platodoom/channels.py<br/>resolve_clip_voice_mode, validate_clip_voice_swap,<br/>resolve_room_acoustics_preset, evaluate_clip_recompile_status,<br/>resolve_effective_render_profile_for_style, publish_episode_manifest"]
        P1_EC["platodoom/episode_compiler.py<br/>compile_single_custom_clip, reroll_single_clip"]
        P1_DA["platodoom/dialogue_assembler.py<br/>assemble_clip_dialogue_track (800-sample aligned)"]
    end

    subgraph Storage["Persistence Layer"]
        Cfg["~/.platodoom/config.json (0o600)<br/>sticky render_profile & base_steps"]
        GCS["{GCS Single Source of Truth}<br/>channel.json, voice_meta.json, master_ref.wav,<br/>episode.json, guide_32k.wav, queue/episodes/*.json"]
    end

    Load --> R_Get --> P1_CH
    ProfBar --> R_Set --> Cfg
    R_Set --> GCS
    Composer -->|"Inline Voice:"| R_PatchV --> GCS
    Composer -->|"Compile & Add Clip"| R_Compile --> P1_EC
    ClipCard -->|"Re-Compile Clip (Custom)"| R_Compile
    ClipCard -->|"Re-Compile Clip (Montage)"| R_Reroll --> P1_EC
    ClipCard -->|"Assemble & Preview (Precision)"| R_Asm --> P1_DA --> GCS
    Approve --> R_Out --> R_Guard --> P1_CH --> GCS
    P1_EC --> P1_VS
    P1_EC --> P1_CH
```

### 2.2 Per-Clip Voice Mode & `Needs Re-Compile` State Machine

```mermaid
stateDiagram-v2
    [*] --> Composer_Native : Open Custom Clip Builder (0 character voices)
    Composer_Native --> Composer_VoiceSwap : Attach character with linked voice OR pick Voice: on chip
    Composer_VoiceSwap --> Composer_EC05_Conflict : 2+ distinct speaking voices assigned
    Composer_EC05_Conflict --> Composer_VoiceSwap : Unlink 1 speaker to None / Native (1 shot = 1 beat)
    Composer_EC05_Conflict --> Composer_Precision : Click 1-click "Switch to Precision Override"
    Composer_Native --> Composer_Precision : Toggle Precision Override ON
    Composer_VoiceSwap --> Composer_Precision : Toggle Precision Override ON
    Composer_Precision --> Composer_VoiceSwap : Toggle Precision Override OFF (with 1 linked char voice)
    Composer_Precision --> Composer_Native : Toggle Precision Override OFF (0 char voices)
    Composer_Native --> Composer_Legacy : Expand collapsed Legacy Timbre & attach <Audio>

    Composer_Native --> Compiled_Clean : Compile & Add Clip (voice_mode=native)
    Composer_VoiceSwap --> Compiled_Clean : Compile & Add Clip (voice_mode=voice_swap, 0 <Audio>)
    Composer_Precision --> Compiled_Clean : Compile & Add Clip (voice_mode=precision_override, >=1 take)
    Composer_Legacy --> Compiled_Clean : Compile & Add Clip (voice_mode=legacy_timbre)

    Compiled_Clean --> Compiled_Clean : Edit Room Acoustics OR Assemble & Preview OR Toggle 8-Step <-> 20-Step Base OR Edit Seed
    Compiled_Clean --> Compiled_NeedsRecompile : Edit situation/spoken wording OR chip Voice: OR toggle Precision Override OR edit Precision lines/timing OR resize/frames/chain OR retention_mode
    Compiled_NeedsRecompile --> Compiled_NeedsRecompile : Further structured edits (prompt NEVER regex-patched; Publish/Colab/Batch BLOCKED)
    Compiled_NeedsRecompile --> Compiled_Clean : Click "Re-Compile Clip" (POST /clips/compile or /reroll-clip -> fresh 6-section prompt + compiled_input_hash)
    Compiled_Clean --> Published_Or_Queued : Publish / Launch Colab / Batch Enqueue (HTTP 200 after GCS EC-06 & EC-11 checks)
```

---

## 3. Discrete Modules & Function Responsibilities

All production changes live inside `platodoom/films.py`, decomposed cleanly into 7 cohesive functional modules (2 Python backend modules + 1 HTML/CSS surface module + 4 embedded JS logic modules), plus the verification test module.

---

### Module 1 — Python Backend Helpers & Route Guards (`platodoom/films.py`, Server Layer)

Located near `_enrich_voice_studio_voice` / `_parse_strict_clip_index` and invoked across `FilmsLocalServer._build_handler_class()`.

#### 1.1 `_build_room_acoustics_ui_metadata() -> List[Dict[str, Any]]`
- **Responsibility:** Builds the canonical UI metadata array for Room Acoustics presets directly from Part 1's `ROOM_ACOUSTICS_PRESET_SPECS` (never duplicating DSP constants).
- **Input:** None (imports `ROOM_ACOUSTICS_PRESET_SPECS` from `platodoom.channels`).
- **Output:** Ordered list of 5 objects:
  ```python
  [
      {"id": "auto", "display_label": "Auto / Subtle Room", "is_default": True},
      {"id": "subtle_room", "display_label": ROOM_ACOUSTICS_PRESET_SPECS["subtle_room"]["display_label"], "is_default": False},
      {"id": "hallway", "display_label": ROOM_ACOUSTICS_PRESET_SPECS["hallway"]["display_label"], "is_default": False},
      {"id": "outdoor", "display_label": ROOM_ACOUSTICS_PRESET_SPECS["outdoor"]["display_label"], "is_default": False},
      {"id": "dry", "display_label": ROOM_ACOUSTICS_PRESET_SPECS["dry"]["display_label"], "is_default": False},
  ]
  ```

#### 1.2 `_inspect_episode_voice_and_staleness(manifest: Mapping[str, Any], *, reject_stale: bool = True) -> Dict[str, Any]`
- **Responsibility:** Single-source-of-truth route pre-flight inspector that enforces EC-11 stale-clip blocking and computes `has_precision_override` and `has_talking_clips` flags for profile resolution.
- **Input:** `manifest: Mapping[str, Any]`, `reject_stale: bool = True`.
- **Behavior:**
  1. Iterates `clips = manifest.get("clips") if isinstance(manifest.get("clips"), list) else []`.
  2. For each mapping clip `c` (1-indexed `ci = int(c.get("clip_index") or idx)`):
     - If `reject_stale`: calls `evaluate_clip_recompile_status(c)` (`platodoom/channels.py` L4022). If `status["needs_recompile"]` is `True`, records `ci` and `status["reason"]`.
     - Computes `vmode = resolve_clip_voice_mode(c)` and `dt_locked = is_dialogue_track_locked(c.get("dialogue_track"))`.
     - Computes `dmode = resolve_effective_clip_dialogue_mode(c)`.
     - Sets `has_precision_override |= (vmode == "precision_override" or dt_locked)`.
     - Sets `has_talking_clips |= (vmode in ("voice_swap", "precision_override") or dt_locked or dmode == "dialogue_allowed")`.
  3. If `reject_stale` and `stale_indices` is non-empty: raises `FilmsValidationError("CLIP_NEEDS_RECOMPILE", ..., status_code=400, details={"stale_clip_indices": stale_indices, "reasons": stale_reasons})`.
- **Output:** `{"has_precision_override": bool, "has_talking_clips": bool}`.

#### 1.3 `_resolve_episode_route_render_profile(manifest: Mapping[str, Any], *, requested_profile: Any, steps: Any, channel_id: str, env: Optional[Mapping[str, str]] = None, reject_stale: bool = True) -> Dict[str, Any]`
- **Responsibility:** Replaces raw `resolve_render_profile(...)` in `/colab/launch`, `/channels/<cid>/batch/enqueue`, and `/api/batch/enqueue` so talking/voice-swap/precision-override episodes ALWAYS route through Part 1's `resolve_effective_render_profile_for_style(...)` (eliminating `r34l1sm` injection by unmodified `films_colab.py::_align_manifest_for_target_profile` and preserving EC-08 advisory metadata).
- **Input:** `manifest`, `requested_profile` (`str | Mapping | None`), `steps` (`int | None`), `channel_id`, `env`, `reject_stale`.
- **Behavior:**
  1. Calls `flags = _inspect_episode_voice_and_staleness(manifest, reject_stale=reject_stale)`.
  2. Normalizes `eff_steps = steps` (falling back to `requested_profile.get("steps")` if `isinstance(requested_profile, Mapping)` and `steps is None`).
  3. Calls `resolve_effective_render_profile_for_style(requested_profile, visual_style=manifest.get("visual_style"), steps=eff_steps, channel_id=channel_id, env=env, strict=True, has_precision_override=flags["has_precision_override"], has_talking_clips=flags["has_talking_clips"])`.
- **Output:** Normalized Part 1 render profile dict (`profile_id`, `workflow_mode`, `use_realism_lora`, `steps`, `precision_override_turbo_advisory`, etc.).

---

### Module 2 — Python Backend HTTP Routes (`platodoom/films.py`, `FilmsLocalServer._build_handler_class`)

| Route | Line Range (Current) | Exact Modifications & Contracts |
|---|---|---|
| `GET /api/channels/<cid>` | L29116–29202 | In BOTH `gcs_ready=True` (Ref2VA) and `gcs_ready=False` (Ref2VA) responses, attach `"room_acoustics_presets": _build_room_acoustics_ui_metadata()` and `"valid_voice_modes": list(VALID_CLIP_VOICE_MODES)`. |
| `POST /api/channels/<cid>/profile` & `/settings` | L29374–29449 | Import `DEFAULT_BASE_STEPS` (`20`) from `platodoom.visual_styles`. Replace stale `30` defaults at L29402 (`prefs.get("base_steps", DEFAULT_BASE_STEPS)`) and L29424 (`srp.get("steps", DEFAULT_BASE_STEPS)`). |
| `POST /api/channels/<cid>/dialogue/assemble` | L29450–29566 | Forward `room_acoustics_preset=body.get("room_acoustics_preset") if "room_acoustics_preset" in body else "auto"` and `scene_text=str(body.get("scene_text") or body.get("situation") or "")` to `assemble_clip_dialogue_track(...)`. |
| `POST /api/channels/<cid>/clips/compile` | L29567–29646 | Import `resolve_clip_voice_mode` from `platodoom.channels`. Extract `raw_vis_refs = body.get("visual_references") or body.get("references") or []`, `raw_dialogue_track = body.get("dialogue_track")`, `raw_voice_swap = body.get("voice_swap")`, `raw_voice_mode = body.get("voice_mode")`. Resolve `req_voice_mode = resolve_clip_voice_mode(raw_voice_mode, visual_references=raw_vis_refs, voice_references=() if req_dt_locked else (body.get("voice_references") or []), dialogue_track=raw_dialogue_track, voice_swap=raw_voice_swap)`. Set `eff_voice_refs = [] if (req_dt_locked or req_voice_mode in ("voice_swap", "precision_override")) else (body.get("voice_references") or [])` and `raw_req_dm = "dialogue_allowed" if (req_dt_locked or req_voice_mode in ("voice_swap", "precision_override")) else (...)`. Forward `voice_mode=raw_voice_mode`, `voice_swap=raw_voice_swap`, `room_acoustics_preset=body.get("room_acoustics_preset") if "room_acoustics_preset" in body else "auto"`, `ref_image_max_edge_px=body.get("ref_image_max_edge_px")` to `compile_single_custom_clip(...)`. Keep GCS `head_object` verification on publish/launch/enqueue (matching EC-06 and keeping offline unit compilation fast). |
| `POST /api/channels/<cid>/reroll-clip` | L30004–30114 | Move `draft_obj` / `target_clip_obj` extraction & field sync **outside** `if gcs_ready:` so offline and GCS-ready calls behave identically. When `isinstance(target_clip_obj, dict)`: sync `"dialogue_track"`, `"voice_mode"`, `"voice_swap"`, `"room_acoustics_preset"`, and `"situation"` from `body` when present. Resolve `target_voice_mode = resolve_clip_voice_mode(...)`. When `target_voice_mode in ("voice_swap", "precision_override")`: set `target_clip_obj["voice_references"] = []`, `target_clip_obj["dialogue_mode"] = "dialogue_allowed"`, and skip auto-hydrating legacy `voices` from GCS. Forward updated `body` to `reroll_single_clip(...)`. |
| `POST /api/channels/<cid>/colab/launch` | L30349–30396 | For Ref2VA channels: (1) If inline `manifest = body.get("episode") or body.get("draft")` is provided, call `eff_rp = _resolve_episode_route_render_profile(manifest, requested_profile=req_rp_launch, steps=body.get("steps"), channel_id=cid, env=owner.env, reject_stale=True)` and pass `render_profile=eff_rp` into `launch_episode_on_colab(...)`. (2) If no inline manifest (`publish_first=False` with `episode_id`), read `channels/{cid}/episodes/{ep_id}/episode.json` from GCS if present, call `_inspect_episode_voice_and_staleness(loaded_ep, reject_stale=True)` (closing the stale-clip bypass on `publish_first=False`!), and if `req_rp_launch` was requested, resolve via `_resolve_episode_route_render_profile(loaded_ep, ...)`. |
| `POST /api/channels/<cid>/batch/enqueue` | L30420–30507 | Call `_inspect_episode_voice_and_staleness(ep_manifest, reject_stale=True)`. When `body.get("render_profile") or body.get("profile_id")` is provided, resolve `req_prof` via `_resolve_episode_route_render_profile(ep_manifest, requested_profile=raw_req_rp, steps=body.get("steps"), channel_id=cid, env=owner.env, reject_stale=True)` BEFORE calling `_align_manifest_for_target_profile(ep_manifest, req_prof)`. |
| `POST /api/batch/enqueue` | L30901–30993 | Identical fix to `POST /api/channels/<cid>/batch/enqueue` using `cid_req`. |

---

### Module 3 — Episode Studio HTML & CSS Surface (`platodoom/films.py`, `_render_studio_html` L4720–7450)

#### 3.1 Render Profile Grid & Precision Override 20-Step Base Advisory
- **`#kcProfileGrid` (L6909–6923):**
  - Card 1 (default `active`): `<button type="button" class="profile-card active" data-profile="turbo_8step">` — title **`8-Step Turbo (Default)`**, ETA **`~45s/clip`**.
  - Card 2: `<button type="button" class="profile-card" data-profile="base_20step">` — title **`20-Step Base (Max Detail)`**, ETA **`~5.5-6m/clip`**.
- **`#kcBaseStepsGroup` (L6990–6996):** Retain exact DOM ID (required by `test_fs034_studio_declutter_and_previews.py` L492); switch default `active-blue` button to `data-bsteps="20"` (`20 steps (Default)`), keeping `data-bsteps="30"` (`30 steps`).
- **New `#kcPrecisionOverrideTurboAdvisory` Banner (inside `#kcVisualStyleBar`, right after `#kcTurboStylizedAdvisory`):**
  - Hidden by default (`display: none`; `.show { display: flex; }`).
  - Plain-English copy: **`Precision Override (Hard Audio Lock) Advisory:`** `Exact pre-recorded audio tracks lips most reliably on 20-Step Base (Max Detail). 8-Step Turbo remains active unless you switch.`
  - 1-click switch button: `<button id="kcSwitchToBaseFromPrecisionBtn" type="button" class="btn-xs btn-blue" data-action="switch-to-base-20step">Switch to 20-Step Base</button>`.
- **CSS Addition (L4728):** Add `.profile-card.active[data-profile="base_20step"] {{ border-color: var(--blue); box-shadow: 0 0 0 1px rgba(59, 130, 246, 0.45); }}` alongside existing `[data-profile="turbo_8step"]` and `[data-profile="realism_30step"]`.

#### 3.2 Decluttered Custom Clip Composer (`#kcCustomClipComposer`, L7230–7295)
- **Header & Cap Pills:**
  - Update title to `Author Independent Clip (1–9 Visuals · Voice Swap Auto Timing)`.
  - Hide `#ccVoiceCapPill` by default (`style="display:none;"`) — revealed ONLY when Legacy Timbre disclosure is expanded and Voice Swap / Precision Override are inactive.
- **Reference Picker Tabs (`#ccRefPickerTabs`):**
  - Keep `People`, `Assets`, `Sets`, `Styles` visible.
  - Set `button[data-cctab="voices"]` to `style="display:none;"` by default (revealed ONLY when `#ccLegacyTimbreDisclosure` is opened under `native` / `legacy_timbre` mode).
- **New Compact Voice Controls Inserted Inside `#kcCustomClipComposer` (between `#ccSelectedSlotsStrip` and `#ccSituationInput` / controls row):**
  1. **`#ccMultiSpeakerVoiceSwapWarn`** (`class="kc-voice-swap-conflict-banner"`, `data-multi-speaker-voice-swap-warn="composer"`, `role="alert"`, hidden by default):
     - Displays conflicting speaker voice names, explains Voice Swap converts 1 speaking voice per clip, recommends `1 shot = 1 beat` split (or setting non-speaking character's `Voice:` to `None / Native`), and provides 1-click button `<button id="ccSwitchToPrecisionBtn" type="button" class="btn-xs btn-blue" data-action="switch-composer-precision-override">Switch to Precision Override</button>`.
  2. **Composer Voice-Mode & Room Acoustics Strip (`#ccVoiceModeBar`, `class="kc-voice-mode-bar"`):**
     - Active mode chip `#ccVoiceModeBadge` (`Voice Swap · Auto Timing` / `Native Audio` / `Precision Override · Hard Audio Lock` / `Legacy Timbre`).
     - `#ccRoomAcousticsWrap` (hidden when `native`/`legacy_timbre`, visible when `voice_swap`/`precision_override`): `<label for="ccRoomAcousticsSelect">Room Acoustics</label>` + `<select id="ccRoomAcousticsSelect">` (`auto` -> `Auto / Subtle Room`, `subtle_room` -> `Subtle Room`, `hallway` -> `Hallway / Echo`, `outdoor` -> `Outdoor`, `dry` -> `Dry`).
     - Discreet opt-in Precision Override toggle: `<label id="ccPrecisionOverrideWrap" class="kc-precision-optin-toggle" for="ccPrecisionOverrideCheck"><input id="ccPrecisionOverrideCheck" type="checkbox" data-action="toggle-composer-precision-override"> <span>Precision Override (Exact Pre-Recorded Audio)</span></label>`.
  3. **Pre-Compile Precision Override Panel (`#ccPrecisionOverridePanel`, `data-composer-precision-panel="1"`, `style="display:none;"`):**
     - Rendered dynamically by `renderComposerPrecisionOverridePanelJS()` ONLY when `cc.precisionOverride === true`. Contains speaker selector, voice filter, `Pick Existing Take` button, ordered dialogue lines (`Start(s)`, `spoken_text`, `language`, move/delete), visual timeline fit bar + 1-click resize (`124 -> 243 -> 362`), and hint if 0 lines attached.
  4. **Collapsed Legacy Timbre Disclosure (`#ccLegacyTimbreDisclosure`, `<details class="kc-legacy-timbre-disclosure" data-composer-legacy-timbre="1">`):**
     - Strictly collapsed (`open = false`) by default; completely hidden (`display: none`) whenever `effVoiceMode` is `"voice_swap"` or `"precision_override"`.
     - Opening it reveals the legacy `Voices` `<Audio 1..3>` picker controls cleanly for backward compatibility.

#### 3.3 Approve Bar Blocking Notice (`#kcApproveBlockBanner`, inside `.approve-bar`, L7407)
- Insert `<div id="kcApproveBlockBanner" class="kc-approve-block-banner" role="status" style="display:none;"></div>` directly above the action button row inside `.approve-bar`, showing clear actionable guidance whenever stale `Needs Re-Compile` clips or EC-05 conflicts block publishing/launching/queueing.

#### 3.4 New CSS Classes (added near L6325)
- `.kc-voice-mode-bar`, `.kc-voice-mode-badge`, `.kc-voice-mode-badge.voice-swap`, `.kc-voice-mode-badge.precision`, `.kc-precision-optin-toggle`, `.kc-room-acoustics-wrap`, `.kc-room-acoustics-select`, `.kc-voice-swap-conflict-banner`, `.kc-precision-turbo-advisory`, `.kc-needs-recompile-badge`, `.kc-recompile-bar`, `.kc-clip-situation-wrap`, `.kc-clip-situation-input`, `.kc-approve-block-banner`.

---

### Module 4 — Embedded JS Core Mirrors & State Helpers (`platodoom/films.py`, `_render_studio_html` `<script>` L10300–12430)

#### 4.1 Render Profile Defaults & Constants
- **`KC_PROFILES` (L10312):**
  - `turbo_8step`: `name: "8-Step Turbo (Default)"`, `shortLabel: "8-Step Turbo"`, `steps: 8`, `sampler: "euler"`, `scheduler: "simple"`, `loraOn: false`, `isBaseZeroLora: false`.
  - `base_20step`: `name: "20-Step Base (Max Detail)"`, `shortLabel: "20-Step Base"`, `steps: 20`, `quantization: "int8_convrot"`, `sampler: "res_multistep"`, `scheduler: "simple"`, `shift_video: 12.0`, `shift_audio: 3.0`, `loraOn: false`, `isBaseZeroLora: true`.
  - Retain `base_30step` and `realism_30step` for backward compatibility.
- **`normalizeBaseStepsJS(raw)` (L10401):** `return Number(raw) === 30 ? 30 : 20;` (defaults to `20`, matching `DEFAULT_BASE_STEPS = 20`!).
- **`normalizeKcProfileId(rawId)` (L10973):** Default fallback `"turbo_8step"` (NOT `"realism_30step"`).
- **`kcState` init (L11919–11945):**
  - `profileId: "turbo_8step"`, `baseSteps: 20`
  - `openPrecisionOverrideClipIds: new Set()`
  - `roomAcousticsPresets: [...]` (seeded from Part 1 defaults, hydrated from `GET /api/channels/<cid>`)
  - `customClip` extended fields: `precisionOverride: false`, `dialogueTrack: null`, `roomAcousticsPreset: "auto"`, `legacyTimbreOpen: false`.

#### 4.2 Appearance-Neutral Character Retention Mirrors (Exact Parity with `platodoom/visual_styles.py` L883–1070)
- **`resolveEffectiveVisualRetentionJS(ref, effStyle)` (L10692–10735):**
  - Exact auto-marker precedence matching `platodoom/visual_styles.py`:
    ```js
    let autoMarker = "fully_preserved";
    if (isPinnedKf) autoMarker = "fully_preserved";
    else if (kind === "style") autoMarker = "attribute_transfer";
    else if (kind === "person") autoMarker = "fully_preserved";
    else if (isStylized) autoMarker = prov.keep_as_is ? "fully_preserved" : "partially_preserved";
    else if (kind === "set") autoMarker = "partially_preserved";
    ```
  - Exact advisory guard matching `platodoom/visual_styles.py` L918:
    `else if (kind !== "person" && isStylized && underlyingIsRaw && (lockedMarker === "fully_preserved" || keepAsIsOverride))` -> `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
  - Self-contained (zero new external function dependencies — preserves `test_fs038_part1` & `test_fs042_part2` Node harnesses!).
- **`buildDefaultRetentionExplanationJS(kind, marker, provInfo, isStylized, frameRole)` (L10737–10803):**
  - Replace ALL `k === "person"` return strings with exact character-neutral copy from `platodoom/visual_styles.py` L993–1055 (zero *"person"*, *"hair"*, *"hairstyle"*, *"skin"*, *"clothing"*, *"outfit"*, *"wardrobe"*).
- **`recompactClipReferencesAndPrompt(clip)` (L16141):**
  - Replace `<Subject ${subjSlot}> is the person in <Picture ${picSlot}>.` with `<Subject ${subjSlot}> is the character in <Picture ${picSlot}>.`.

#### 4.3 New Canonical FS-046 Voice-Swap, Room Acoustics & Re-Compile JS Helpers
| Function | Inputs | Exact Output & Contract |
|---|---|---|
| `VALID_CLIP_VOICE_MODES_JS` | const array | `["voice_swap", "precision_override", "legacy_timbre", "native"]` |
| `VALID_ROOM_ACOUSTICS_PRESETS_JS` | const array | `["auto", "subtle_room", "hallway", "outdoor", "dry"]` |
| `ROOM_ACOUSTICS_PRESET_SPECS_JS` | const map | Mirrors Part 1 `ROOM_ACOUSTICS_PRESET_SPECS` (`subtle_room`, `hallway`, `outdoor`, `dry` + `display_label`, `wet_mix`, `highpass_hz`, `hf_rolloff_hz`, `decay_sec`). |
| `normalizeRoomAcousticsPresetJS(raw)` | `raw` | Returns valid preset in `VALID_ROOM_ACOUSTICS_PRESETS_JS`, defaulting to `"auto"`. |
| `resolveRoomAcousticsPresetJS(raw, sceneText)` | `raw`, `sceneText` | Mirrors `resolve_room_acoustics_preset` in `channels.py` L3376 (hallway / outdoor regexes on `"auto"`, defaulting to `"subtle_room"`). Returns `{ requested_preset, resolved_preset, display_label, wet_mix, highpass_hz, hf_rolloff_hz, decay_sec }`. |
| `resolveClipVoiceModeJS(clipOrInput)` | `clip` or `{ voice_mode, references, voice_references, dialogue_track, voice_swap, precisionOverride }` | Mirrors `resolve_clip_voice_mode` in `channels.py` L3426: explicit `voice_mode` (or `precisionOverride === true`) -> `precision_override` (`isDialogueTrackLockedJS`) -> `voice_swap` (explicit `voice_swap` or `person` ref with non-empty `voice_id` and `speaking !== false`) -> `legacy_timbre` (`voice_references.length > 0`) -> `native`. |
| `analyzeClipVoiceSwapJS(visualRefs, voiceMode, rawVoiceSwap)` | `visualRefs[]`, `voiceMode`, optional `rawVoiceSwap` | Scans `person` refs with non-empty `voice_id` and `speaking !== false` (plus `rawVoiceSwap` if present), deduplicates distinct `voice_id`s, returns `{ distinctVoiceIds, bindings, activeCount, conflict: voiceMode === "voice_swap" && distinctVoiceIds.length >= 2, primaryBinding }`. |
| `buildVoiceSwapPayloadFromBindingJS(binding)` | `{ voice_id, character_ref, subject_slot }` | Looks up structured voice metadata in `kcState.voices` (`object_path`/`master_ref_gcs_path`, `language`, `ref_text`, `pitch_shift_semitones`, `rvc_model_gcs_path`) and returns normalized `voice_swap` object matching Part 1's `validate_clip_voice_swap` contract. |
| `markClipNeedsRecompileJS(clip, reason)` | `clip`, `reason` | Sets `clip.needs_recompile = true`, `clip.recompile_reason = reason || "clip_inputs_modified"` WITHOUT touching `clip.prompt` (ZERO regex surgery!). |
| `formatRecompileReasonJS(reason)` | `reason` | Maps deterministic reason codes (`spoken_wording_edited`, `voice_mode_changed`, `voice_binding_changed`, `dialogue_timing_modified`, `clip_duration_changed`, `references_modified`, `dialogue_mode_changed`) to concise plain-English banner copy. |
| `getDraftBlockingIssuesJS()` | reads `kcState.draft` | Inspects all clips in `kcState.draft.clips` and returns `{ staleClipIndices, conflictClipIndices, emptyPrecisionIndices, blocked, message }`. |
| `hasAnyPrecisionOverrideActiveJS()` | reads `kcState.customClip` & `kcState.draft` | Returns `true` if `kcState.customClip.precisionOverride === true` OR any draft clip resolves to `voice_mode === "precision_override"` or `isDialogueTrackLockedJS(c.dialogue_track)`. |
| `updatePrecisionOverrideTurboAdvisoryJS()` | DOM updater | Shows `#kcPrecisionOverrideTurboAdvisory` iff `kcState.profileId === "turbo_8step" && hasAnyPrecisionOverrideActiveJS()`. |

#### 4.4 Deleted Legacy Code (Mandatory Permanent Removal)
- **DELETE `function syncClipPromptToDialogueTrackJS(clip)` (L11636–11745)** completely.
- **DELETE all 9 call sites** of `syncClipPromptToDialogueTrackJS` (L11796, L16771, L16789, L16804, L16825, L16847, L16865, L17000, L17042).
- **DELETE `button[data-action="sync-dialogue-prompt"]`** (`"Sync Prompt to Dialogue"`, L17039–17045).

---

### Module 5 — Inline Character-Chip `Voice:` Binding & Composer Flow (`platodoom/films.py`, JS L11417–13230)

#### 5.1 `createInlineCharVoiceBadgeJS(personRef, opts = {})` (L11472)
- **Inputs:** `personRef` (visual reference object in composer or compiled clip), `opts = { currentVoiceId?, onSelect?, persistDefault? }`.
- **Voice Resolution Priority:**
  1. If `personRef` explicitly carries own property `"voice_id"` (including `null` when explicitly unlinked on this chip), use `personRef.voice_id || ""`.
  2. Otherwise fall back to `resolveDefaultVoiceForCharacterJS(charPath).voice?.voice_id || ""`.
- **Rendered DOM:**
  - Single compact `<span class="kc-char-voice-wrap">` with label `Voice:` and `<select class="kc-char-voice-select" data-char-ref="<charPath>">`.
  - First `<option value="">None / Native</option>`.
  - Structured Voice Studio voices listed by `display_name` (NO `>15s` legacy block text — Voice Swap accepts any Voice Studio voice cleanly!).
- **Change Handler:**
  1. Reads `nextVoiceId = sel.value || ""`.
  2. Invokes `opts.onSelect(nextVoiceId, prevVoiceId)` synchronously (updating composer `vr.voice_id` or compiled clip `r.voice_id` + `clip.voice_swap` + `clip.voice_mode` + `markClipNeedsRecompileJS(clip, "voice_binding_changed")`).
  3. When `opts.persistDefault !== false`: asynchronously calls `assignVoiceToCharacterInlineJS(nextVoiceId, charPath, prevVoiceId, { skipRender: true })` to persist `default_character_ref` in `voice_meta.json` (`PATCH /api/voice-studio/voices/<vid>`), updating `kcState.voices` / `vocState.voices` cleanly without clobbering unsaved clip edits!

#### 5.2 `renderCustomClipComposer()` (L12434–12915)
- **Clicking a `People` chip in `#ccRefPickerGrid`:**
  - Appends visual ref with `retention_mode: "auto"` (`fully_preserved`), `voice_id: linkedVoice ? linkedVoice.voice_id : null`, `speaking: Boolean(linkedVoice)`.
  - **NEVER** pushes into `cc.voiceRefs` (`<Audio 1..3>`), **NEVER** sets `cc.ec16Notice`.
- **Voice-Mode Resolution & Declutter Rules:**
  - Computes `effVoiceMode = resolveClipVoiceModeJS({ references: cc.visualRefs, voice_references: cc.voiceRefs, dialogue_track: cc.dialogueTrack, precisionOverride: cc.precisionOverride })`.
  - When `effVoiceMode === "voice_swap"` or `"precision_override"`: clears `cc.voiceRefs = []`, hides `#ccLegacyTimbreDisclosure`, hides `button[data-cctab="voices"]` & `#ccVoiceCapPill` (if `cc.pickerTab === "voices"`, switches back to `"people"`).
  - When `effVoiceMode === "native"` or `"legacy_timbre"`: shows `#ccLegacyTimbreDisclosure` strictly collapsed unless `cc.legacyTimbreOpen === true`; shows `button[data-cctab="voices"]` & `#ccVoiceCapPill` ONLY while `cc.legacyTimbreOpen === true` or `cc.voiceRefs.length > 0`.
- **EC-05 Conflict Check:**
  - Runs `vsAnalysis = analyzeClipVoiceSwapJS(cc.visualRefs, effVoiceMode)`.
  - Shows `#ccMultiSpeakerVoiceSwapWarn` iff `vsAnalysis.conflict === true`.
- **Room Acoustics & Precision Override:**
  - Shows `#ccRoomAcousticsWrap` iff `effVoiceMode === "voice_swap"` or `"precision_override"`.
  - Shows `#ccPrecisionOverridePanel` iff `cc.precisionOverride === true` and renders it via `renderComposerPrecisionOverridePanelJS()`.
  - Calls `updatePrecisionOverrideTurboAdvisoryJS()`.
- **Dialogue Toggle (`#ccDialogueCheck`):**
  - Auto-locked ON (`Dialogue ON (Voice Swap)` or `Dialogue ON (Precision Override)` or `Dialogue ON (Voice)`) whenever `effVoiceMode !== "native"`.
- **Compile Button Gate (`#ccCompileAddBtn`):**
  - Disabled if: `cc.compiling`, `counts.visualCount < 1`, `!sitText`, `vsAnalysis.conflict === true`, OR `(cc.precisionOverride && precisionLinesCount < 1)`.

#### 5.3 `renderComposerPrecisionOverridePanelJS()` (New Helper)
- Builds a clean pre-compile dialogue track builder inside `#ccPrecisionOverridePanel` using the same speaker/voice/take-picker primitives as compiled clip cards:
  - Speaker dropdown (attached `<Subject N>` people + `Off-screen Narrator`), Voice filter dropdown, **`Pick Existing Take`** button (`openKcPickTakeModal(null, { targetKind: "composer", ... })`), ordered line rows (`Start(s)`, `spoken_text`, `language`, delete/reorder), visual timeline fit bar + 1-click resize updating `cc.frames` (`124 -> 243 -> 362`) cleanly BEFORE compiling!

#### 5.4 `compileAndAddCustomClip()` (L13070–13230)
- Computes `effVoiceMode`, `vsAnalysis`, `voiceSwapPayload` (`effVoiceMode === "voice_swap"`), `dialogueTrackPayload` (`effVoiceMode === "precision_override"`), `voiceRefsPayload` (`effVoiceMode === "legacy_timbre"`).
- Sends `POST /api/channels/<cid>/clips/compile` including `voice_mode`, `voice_swap`, `dialogue_track`, `voice_references`, `room_acoustics_preset: cc.roomAcousticsPreset || "auto"`, `ref_image_max_edge_px: 1536`.
- Stamps `compiledClip._verbatim = Boolean(res.verbatim || cc.verbatim)` so `Re-Compile Clip` preserves verbatim vs LLM behavior cleanly.
- Stores `ref_image_max_edge_px: res.ref_image_max_edge_px || 1536` on `kcState.draft`.
- Resets all `kcState.customClip` fields (`visualRefs`, `voiceRefs`, `precisionOverride`, `dialogueTrack`, `roomAcousticsPreset`, `legacyTimbreOpen`, `chainFromPrevious`, `ec16Notice`) to clean defaults.

---

### Module 6 — Decluttered Compiled Clip Cards, `Needs Re-Compile` & `Re-Compile Clip` (`platodoom/films.py`, JS L16389–17924)

#### 6.1 `attachTakeToClipDialogueTrackJS(clip, take, opts = {})` (L11747–11800)
- Supports BOTH pre-compile composer (`opts.targetKind === "composer"`) and compiled clip card targets:
  - **Composer target:** Appends normalized line to `kcState.customClip.dialogueTrack.lines`, calls `renderCustomClipComposer()` + `updatePrecisionOverrideTurboAdvisoryJS()`.
  - **Compiled clip target:** Sets `clip.voice_mode = "precision_override"`, `clip.voice_swap = null`, `clip.voice_references = []`, `clip.dialogue_mode = "dialogue_allowed"`, ensures `clip.dialogue_track` (`mode: "voice_studio_locked"`), appends line, calls `invalidateDialogueTrackAssemblyJS(clip)`, adds `clip.clip_index` to `kcState.openPrecisionOverrideClipIds` & `kcState.openDialogueClipIds`, calls **`markClipNeedsRecompileJS(clip, wasPrecision ? "dialogue_timing_modified" : "voice_mode_changed")`** (**ZERO `syncClipPromptToDialogueTrackJS` call!**), syncs draft dialogue mode, calls `updatePrecisionOverrideTurboAdvisoryJS()` and `renderKcDraft()`.
- **`confirmVocSendToClip()` (L25270–25291):** Delegates to updated `attachTakeToClipDialogueTrackJS` and updates alert text to indicate Precision Override was enabled and **`Re-Compile Clip`** is required before publishing.

#### 6.2 `renderClipDialogueTrackEditorJS(clip, clipArrIdx, promptArea, guardsEl)` (L16389–17095)
- **Strict Opt-In Gate:** Called ONLY when `effClipVoiceMode === "precision_override"` (or `kcState.openPrecisionOverrideClipIds.has(clipIndex)`). NEVER rendered on default `voice_swap`, `native`, or `legacy_timbre` clips!
- **Zero Regex Surgery on Every Control Inside the Precision Override Editor:**
  - `upBtn`, `dnBtn`, `delBtn`, `textInp`, `lSel`, `startInp`, `rszBtn` (`applyDialogueClipResizeJS`) call `invalidateDialogueTrackAssemblyJS(clip)` + `markClipNeedsRecompileJS(clip, <specific_reason>)` — **ZERO** `syncClipPromptToDialogueTrackJS` calls!
  - `Assemble & Preview Clip Dialogue` (`POST /dialogue/assemble`): sends `room_acoustics_preset: clip.room_acoustics_preset || "auto"` and `scene_text: clip.situation || clip.prompt || ""`; updates `clip.dialogue_track` with assembled 48k/32k metadata and preview audio player **WITHOUT** mutating `clip.prompt` and **WITHOUT** falsely dirtying `clip.needs_recompile`!
  - `Clear Track` resets `clip.dialogue_track = null`, exits Precision Override back to `voice_swap` (if a character chip has a voice) or `native`, removes from `openPrecisionOverrideClipIds`, and calls `markClipNeedsRecompileJS(clip, "voice_mode_changed")`.
  - **DELETED:** `button[data-action="sync-dialogue-prompt"]`.

#### 6.3 `renderKcDraft()` Clip Card Layout (L17200–17924)
For each compiled `clip` in `kcState.draft.clips`:
1. **Header (`headLeft` / `headRight`):**
   - If `clip.needs_recompile === true`: append prominent `<span class="kc-needs-recompile-badge" data-needs-recompile-badge="<N>">Needs Re-Compile</span>`.
   - `frameSel` (`change`) & `clipChainCb` (`change`): update `clip.num_frames` / `clip.chain_from_previous` + call `markClipNeedsRecompileJS(clip, "clip_duration_changed")` (leaving `clip.prompt` untouched).
   - `clipDialCb` (`change`): locked ON for `voice_swap`, `precision_override`, `legacy_timbre`; on `native` clip, toggling calls `markClipNeedsRecompileJS(clip, "dialogue_mode_changed")`.
2. **Attached Reference Chips (`pills`):**
   - Each character chip has `createRetentionModeSelectJS(...)` (on change: updates `r.retention_mode`, calls `updateClipRetentionLineInPlaceJS` preserving `test_fs030`, AND if `clip.compiled_input_hash` exists calls `markClipNeedsRecompileJS(clip, "references_modified")` so UI matches Part 1 fingerprint) + **strictly ONE** inline `createInlineCharVoiceBadgeJS(r, { onSelect: ... })`:
     - On change: updates `r.voice_id = nextVoiceId || null`, `r.speaking = Boolean(nextVoiceId)`.
     - If clip is NOT in `precision_override`: recomputes `nextMode = resolveClipVoiceModeJS(...)`, updates `clip.voice_mode` & `clip.voice_swap` (or clears `voice_swap` on conflict/native), sets `clip.voice_references = []` when entering `voice_swap`, and calls `markClipNeedsRecompileJS(clip, "voice_binding_changed")`.
     - Re-renders `renderKcDraft()`.
3. **Compact Voice-Mode & Room Acoustics Bar (`.kc-voice-mode-bar`, `data-clip-voice-bar="<N>"`):**
   - Mode pill: `Voice Swap · Auto Timing` / `Precision Override · Hard Audio Lock` / `Native Audio` / `Legacy Timbre`.
   - Room Acoustics `<select data-clip-room-acoustics="<N>">` shown iff `effClipVoiceMode === "voice_swap"` or `"precision_override"`. Changing updates `clip.room_acoustics_preset` and `clip.room_acoustics_resolved = resolveRoomAcousticsPresetJS(val, clip.situation || clip.prompt)` **WITHOUT** setting `needs_recompile = true`!
   - Discreet Opt-In Toggle `<label class="kc-precision-optin-toggle"><input type="checkbox" data-action="toggle-precision-override" data-clip-index="<N>"> <span>Precision Override (Exact Pre-Recorded Audio)</span></label>`:
     - Toggling ON: enters `precision_override`, clears `voice_swap` & `voice_references`, initializes `dialogue_track`, marks `needs_recompile = true` (`"voice_mode_changed"`), updates Turbo advisory (EC-08), re-renders.
     - Toggling OFF: clears `dialogue_track`, restores `voice_swap` (if character chip has `voice_id`) or `native`, marks `needs_recompile = true` (`"voice_mode_changed"`), updates Turbo advisory, re-renders.
4. **EC-05 Multi-Speaker Voice-Swap Warning Banner (on card, if `vsAnalysis.conflict === true`):**
   - Rendered with `data-multi-speaker-voice-swap-warn="<N>"`, clear explanation + `1 shot = 1 beat` guidance + 1-click **`Switch to Precision Override`** button (`data-action="switch-clip-precision-override"`).
5. **Editable Clip Scene & Spoken Wording Box (`.kc-clip-situation-wrap`):**
   - `<textarea class="kc-clip-situation-input" data-clip-situation-input="<N>" rows="2">` bound to `clip.situation || ""`.
   - On `input`/`change`: updates `clip.situation`, leaves `clip.prompt` **100% untouched**, calls `markClipNeedsRecompileJS(clip, "spoken_wording_edited")`, updates badge + `Re-Compile Clip` bar + Approve Bar synchronously (without destroying textarea focus on every keystroke!).
6. **`Needs Re-Compile` Action Bar (`.kc-recompile-bar`, `data-recompile-bar="<N>"`):**
   - Shown iff `clip.needs_recompile === true`.
   - Displays `formatRecompileReasonJS(clip.recompile_reason)` + prominent **`Re-Compile Clip`** button (`button[data-action="recompile-clip"][data-clip-index="<N>"]`) invoking `recompileKcClip(clip.clip_index, btnEl)`.
7. **Opt-In Disclosures (Strict Mutual Exclusion):**
   - **Precision Override Editor (`details[data-clip-dialogue-editor="<N>"]`):** Rendered **ONLY** when `effClipVoiceMode === "precision_override"`!
   - **Legacy Timbre Disclosure (`details[data-legacy-timbre-disclosure="<N>"]`):** Rendered **ONLY** when `effClipVoiceMode === "native"` or `"legacy_timbre"`, strictly collapsed by default! Completely absent (`count() == 0`) on `voice_swap` and `precision_override` clips!

#### 6.4 `recompileKcClip(clipIndex, btnEl)` (New Async Action)
- Validates no EC-05 conflict and (if `precision_override`) at least 1 dialogue line.
- **Custom Clip Builder drafts** (`draft.episode_mode === "custom_clip_builder"`): calls `POST /api/channels/<cid>/clips/compile` with the clip's updated `situation`, `visual_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `voice_references`, `room_acoustics_preset`, `ref_image_max_edge_px: 1536`, `num_frames`, `chain_from_previous`, `previous_clip`, `continuation`, `seed`, `verbatim: Boolean(clip._verbatim) || !kcState.level2Enabled`, `clip_index`, `render_profile`, `steps`, `visual_style`, `aspect_ratio`, `dialogue_mode`, `music_mode`, `compiler_backend`. Replaces `kcState.draft.clips[clipArrIdx]` cleanly (preserving `_verbatim`), runs `reindexKcDraftClips()`, `syncKcDraftAssetsAndMusic()`, `syncKcDraftDialogueMode()`, `renderKcDraft()`.
- **Montage / Continuous drafts:** calls `POST /api/channels/<cid>/reroll-clip` with `draft: kcState.draft`, `clip_index`, `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track`, `situation`, `instruction` (carrying updated `clip.situation` when edited), `num_frames`, `dialogue_mode`, `visual_style`, `render_profile`, `steps`, `level2_enabled`, `backend`. Replaces `kcState.draft = res.draft`, syncs metadata & renders.

#### 6.5 `checkRef2vaTechnicalGuards(clip)` & `updateClipGuardChips(guardsEl, clip)` (L15524–15960)
- **Self-Contained Inline Additions inside `checkRef2vaTechnicalGuards(clip)` (preserving `test_fs038_part1` & `test_fs042_part2` Node harnesses!):**
  - Inline `_isVoiceSwap = String((clip && clip.voice_mode) || "").trim().toLowerCase() === "voice_swap"` (or non-null `clip.voice_swap`).
  - Inline `_voiceSwapErrors = []`:
    - If `_isVoiceSwap` and `M > 0`: push `"VOICE_SWAP_AUDIO_REF_CONFLICT: Voice-Swap clips forbid legacy <Audio> voice references"`.
    - If `_isVoiceSwap` and `REALISM_TOKEN_RE.test(promptText)`: push `"FORBIDDEN_PROFILE_COMBO: Remove r34l1sm on Voice-Swap talking clip"`.
    - Inline multi-speaker check across `refs`: if `_isVoiceSwap` and `>= 2` distinct non-empty `r.voice_id` on `kind === "person"` with `r.speaking !== false`, push `"MULTI_SPEAKER_VOICE_SWAP_CONFLICT: Voice Swap handles 1 speaking voice per clip"`.
  - Inline `_needsRecompile = Boolean(clip && clip.needs_recompile)`.
  - Return `voiceSwap: _isVoiceSwap`, `voiceSwapErrors: _voiceSwapErrors`, `needsRecompile: _needsRecompile`, and include `_voiceSwapErrors.length === 0 && !_needsRecompile` in `allOk`.
- `updateClipGuardChips` renders clean guard badges for `_voiceSwapErrors` and `_needsRecompile`.

---

### Module 7 — Render-Profile Routing, Sticky Persistence & Approve Bar (`platodoom/films.py`, JS L13232–13420, L18050–19600)

1. **`syncVisualStyleAndAutoProfileUI(opts = {})` (L13232–13266):**
   - **REMOVE** lines 13250–13252 (`if (curPid === "base_20step" || curPid === "base_30step") nextPid = "realism_30step";`) so photorealistic episodes NEVER overwrite `base_20step` or `base_30step` (EC-07)!
   - Preserve `turbo_8step` untouched across BOTH photorealistic and stylized channels.
   - Only auto-switch `realism_30step` -> `base_20step` (or `base_30step` if `baseSteps === 30`) when `eff.is_stylized` or `opts.forceBase`.
2. **`applyKcProfileUI(profileId)` (L13268–13326):**
   - Highlights `[data-profile="turbo_8step"]` when `pid === "turbo_8step"`, and highlights `[data-profile="base_20step"]` when `pid === "base_20step"`, `"base_30step"`, or legacy `"realism_30step"`.
   - Updates `#kcBaseStepsGroup` active button (`20` default vs `30`), `#kcStylizedBaseBadge`, `#kcTurboStylizedAdvisory`, and calls `updatePrecisionOverrideTurboAdvisoryJS()`.
   - Calls updated `syncDraftPromptsForProfile(pid)` (which updates `kcState.draft.render_profile` with full canonical fields for `turbo_8step` / `base_20step` and NEVER injects `r34l1sm` on talking clips).
3. **Profile Card Click Handler (`#kcProfileGrid .profile-card`, L19081–19109):**
   - Clicking `data-profile="turbo_8step"` sets `pid = "turbo_8step"`.
   - Clicking `data-profile="base_20step"` sets `kcState.baseSteps = 20`, `pid = "base_20step"`.
   - Calls `applyKcProfileUI(pid)` and persists via `POST /api/channels/<cid>/settings` with `{ profile_id: pid, steps: isBase ? kcState.baseSteps : undefined, base_steps: isBase ? kcState.baseSteps : undefined, strict: false }`, updating `kcState.draft.render_profile` directly from the `settings` response's `sticky_render_profile` (eliminating an unnecessary extra `GET /api/channels/<cid>` roundtrip!).
4. **1-Click `#kcSwitchToBaseFromPrecisionBtn` Handler (EC-08):**
   - Sets `kcState.baseSteps = 20`, `kcState.profileId = "base_20step"`, calls `applyKcProfileUI("base_20step")`, persists `{ profile_id: "base_20step", steps: 20, base_steps: 20, strict: false }` to `POST /api/channels/<cid>/settings`, updates `kcState.draft.render_profile`, hides `#kcPrecisionOverrideTurboAdvisory`, and shows confirmation alert.
5. **`loadKnightcoreChannel` Defaults (L18054, L18096):**
   - `kcState.baseSteps = normalizeBaseStepsJS(manifest.base_steps || prefs.base_steps || (rp && rp.steps) || 20);`
   - `kcState.profileId = normalizeKcProfileId(rp.profile_id || prefs.render_profile || "turbo_8step");`
   - Hydrates `kcState.roomAcousticsPresets = data.room_acoustics_presets || ...`.
6. **`updateKcApproveBar()` (L13389–13415):**
   - Calls `const block = getDraftBlockingIssuesJS()`.
   - Renders `#kcApproveBlockBanner` cleanly when `block.blocked` is `true` (hides when clean).
   - Disables `#kcPublishBtn`, `#kcPublishQueueBtn`, `#kcOpenColabTabBtn`, and `#kcAutorunColabBtn` whenever `actionDisabled || block.blocked`.
   - Also adds defensive early-return guard inside `#kcPublishBtn`, `launchKcColabRun`, and `publishAndEnqueueEpisode` click handlers if `getDraftBlockingIssuesJS().blocked` is `true`.

---

## 4. Module Dependency Graph & Execution DAG

### 4.1 Dependency Graph

```mermaid
graph LR
    M1["M1: Backend Helpers & Route Guards<br/>(_build_room_acoustics_ui_metadata,<br/>_inspect_episode_voice_and_staleness,<br/>_resolve_episode_route_render_profile)"]
    M2["M2: Backend HTTP Routes<br/>(GET channel, settings, dialogue/assemble,<br/>clips/compile, reroll-clip, colab/launch, batch/enqueue)"]
    M3["M3: Studio HTML & CSS Surface<br/>(#kcProfileGrid, #kcPrecisionOverrideTurboAdvisory,<br/>#kcCustomClipComposer declutter, #kcApproveBlockBanner, CSS)"]
    M4["M4: Core JS Mirrors & State Helpers<br/>(KC_PROFILES, retention/neutrality parity,<br/>Voice-Swap/Acoustics/Re-Compile helpers, delete regex surgery)"]
    M5["M5: Composer & Inline Voice: Binding<br/>(createInlineCharVoiceBadgeJS, renderCustomClipComposer,<br/>pre-compile Precision panel, compileAndAddCustomClip)"]
    M6["M6: Clip Card Review & Re-Compile Flow<br/>(attachTakeToClipDialogueTrackJS, renderClipDialogueTrackEditorJS,<br/>renderKcDraft, recompileKcClip, technical guards)"]
    M7["M7: Profile Switching, Advisories & Approve Bar<br/>(syncVisualStyleAndAutoProfileUI, applyKcProfileUI,<br/>EC-08 1-click switch, updateKcApproveBar)"]
    V1["V1: Static V8 JS Check & Regex Audit<br/>(node --check + 0 syncClipPromptToDialogueTrackJS)"]
    V2["V2: New Part 2 Suite<br/>(tests/test_fs046_part2_studio_voice_swap_ui.py:<br/>Parity + HTTP API + Headless Playwright E2E)"]
    V3["V3: Legacy UI Test Alignment & Full Regression<br/>(test_fs043, test_fs044, test_fs038 + fs046_part1,<br/>fs042_part2, fs034, fs030, test_batch_architecture)"]
    V4["V4: Live Playwright MCP Visual & Console Inspection<br/>(Live FilmsLocalServer + screenshots/snapshots/0 console errors)"]

    M1 --> M2
    M3 --> M5
    M3 --> M6
    M3 --> M7
    M4 --> M5
    M4 --> M6
    M4 --> M7
    M2 --> V1
    M5 --> V1
    M6 --> V1
    M7 --> V1
    V1 --> V2
    V1 --> V3
    V2 --> V4
    V3 --> V4
```

### 4.2 Ordered Execution DAG (Sequential vs. Parallel Phases for Single-Owner Stage 3)

Because `platodoom/films.py` is a single file owned solely by `architecture-implementer`, edits inside `platodoom/films.py` execute cleanly in deterministic bottom-up dependency order (with multi-edit batching where regions are disjoint), followed by parallel verification passes:

| Phase | Mode | Tasks | Concrete Exit Gate (`{correct required outputs}`) |
|---|---|---|---|
| **Phase 1: Backend Python Layer** | Sequential (`M1 -> M2`, single batched edit pass in `platodoom/films.py` L27240–31000) | 1. Add `_build_room_acoustics_ui_metadata`, `_inspect_episode_voice_and_staleness`, `_resolve_episode_route_render_profile`.<br>2. Update `GET /api/channels/<cid>`, `POST /settings` (`DEFAULT_BASE_STEPS=20`), `POST /dialogue/assemble`, `POST /clips/compile`, `POST /reroll-clip`, `POST /colab/launch`, `POST /channels/<cid>/batch/enqueue`, `POST /api/batch/enqueue`. | `python3 -m py_compile platodoom/films.py` exits `0`; `pytest tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` stays 100% green. |
| **Phase 2: Studio HTML & CSS Surface** | Sequential (`M3`, batched edits in `platodoom/films.py` L4725–7450) | 1. Update `#kcProfileGrid` (`turbo_8step` default <-> `base_20step`), `#kcBaseStepsGroup` (`20` default), add `#kcPrecisionOverrideTurboAdvisory` + `#kcSwitchToBaseFromPrecisionBtn`.<br>2. Declutter `#kcCustomClipComposer` (hide default `voices` tab & `#ccVoiceCapPill`; add `#ccMultiSpeakerVoiceSwapWarn`, `#ccVoiceModeBar`, `#ccRoomAcousticsSelect`, `#ccPrecisionOverrideCheck`, `#ccPrecisionOverridePanel`, collapsed `#ccLegacyTimbreDisclosure`).<br>3. Add `#kcApproveBlockBanner` in `.approve-bar` and new CSS classes near L6325. | `_render_studio_html("tok", 8765)` renders cleanly with zero Python format-brace errors (`{{`/`}}` balanced). |
| **Phase 3: Core JS Mirrors & Regex Surgery Deletion** | Sequential (`M4`, edits in `platodoom/films.py` L10310–12420) | 1. Update `KC_PROFILES`, `normalizeBaseStepsJS` (`20`), `normalizeKcProfileId` (`"turbo_8step"`), `kcState` defaults.<br>2. Update `resolveEffectiveVisualRetentionJS`, `buildDefaultRetentionExplanationJS`, and `recompactClipReferencesAndPrompt` L16141 to match Part 1 SSOT byte-for-byte.<br>3. Add FS-046 JS helpers (`resolveClipVoiceModeJS`, `analyzeClipVoiceSwapJS`, `buildVoiceSwapPayloadFromBindingJS`, `resolveRoomAcousticsPresetJS`, `markClipNeedsRecompileJS`, `formatRecompileReasonJS`, `getDraftBlockingIssuesJS`, `hasAnyPrecisionOverrideActiveJS`, `updatePrecisionOverrideTurboAdvisoryJS`).<br>4. **Permanently delete `syncClipPromptToDialogueTrackJS`**. | `grep -n "syncClipPromptToDialogueTrackJS\|sync-dialogue-prompt" platodoom/films.py` returns `0` matches. |
| **Phase 4: Composer, Clip Cards, `Re-Compile Clip` & Profile Handlers** | Sequential (`M5 + M6 + M7`, edits in `platodoom/films.py` L11417–26360) | 1. Update `createInlineCharVoiceBadgeJS`, `assignVoiceToCharacterInlineJS`, `renderCustomClipComposer`, `renderComposerPrecisionOverridePanelJS`, `compileAndAddCustomClip`, `openKcPickTakeModal` (composer + clip support).<br>2. Update `attachTakeToClipDialogueTrackJS`, `confirmVocSendToClip`, `renderClipDialogueTrackEditorJS` (opt-in only, zero `sync-dialogue-prompt`, `room_acoustics_preset` forwarding on assemble), `renderKcDraft` (decluttered card, editable `situation`, `Needs Re-Compile` bar, `Re-Compile Clip` action, strict mutual exclusion of Precision Override vs Legacy Timbre), `recompileKcClip`, self-contained inline Voice-Swap guards in `checkRef2vaTechnicalGuards` + `updateClipGuardChips`.<br>3. Fix `syncVisualStyleAndAutoProfileUI` (remove `base_20step -> realism_30step` override), update `applyKcProfileUI`, `syncDraftPromptsForProfile`, `#kcProfileGrid` click handler, `#kcSwitchToBaseFromPrecisionBtn` handler, `loadKnightcoreChannel` defaults, `updateKcApproveBar` blocking guard. | Extracted `<script>` passes `node --check` with exit code `0` and strictly 1 `<script>` block. |
| **Phase 5: Test Authoring & Surgical Legacy Alignment** | Parallelizable file writes (`V2` ∥ `V3` edits) | 1. Author `tests/test_fs046_part2_studio_voice_swap_ui.py` (all 5 test groups below).<br>2. Surgically update `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (`test_02`), `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` (`test_06`), and `tests/test_fs038_part1_compiler_and_studio.py` (`test_06`/`test_07` raw-photo advisory `kind="set"` + `kind="person"` `fully_preserved` check). | All modified/new test files compile cleanly. |
| **Phase 6: Automated Verification & Live Playwright MCP Proof** | Parallel test runs (`V2` + `V3`) -> Sequential live visual proof (`V4`) | 1. Run `pytest` on `test_fs046_part2_studio_voice_swap_ui.py`, `test_fs046_part1_neutral_compiler_and_voice_contracts.py`, `test_fs042_part2_custom_clip_builder_ui.py`, `test_fs043_part3_studio_dialogue_bridge_ui.py`, `test_fs044_part6_studio_backlog_and_dialogue_ui.py`, `test_fs038_part1_compiler_and_studio.py`, `test_fs034_studio_declutter_and_previews.py`, `test_fs030_visual_retention_controls.py`, `test_batch_architecture_and_ui.py`.<br>2. Spin up live local `FilmsLocalServer` with loopback fake GCS seeded with a tuxedo cat (`tiniman_ortho.jpeg`), second character, and two Voice Studio voices (`dev_homo`, `vera_voice`), navigate via `playwright` MCP, capture screenshots/snapshots of default Voice-Swap UI, EC-05 warning, Precision Override + EC-08 20-step Base advisory, `Needs Re-Compile` -> `Re-Compile Clip`, and verify `0` console errors and `0` page errors. | **100% pytest pass rate**, `node --check` exit `0`, `0` console/page errors, `git diff --stat` strictly inside `platodoom/films.py` + `tests/`. |

---

## 5. Verification Plan & Objectively Measurable `{correct required outputs}`

`tests/test_fs046_part2_studio_voice_swap_ui.py` MUST verify all five groups against live local infrastructure (no mocked HTTP routes):

1. **Group 1 — Static Syntax, DOM Declutter & Zero Regex Surgery Audit:**
   - Single `<script>` extracted from `_render_studio_html("tok", 8765)` passes `node --check` (exit `0`).
   - Zero occurrences of `syncClipPromptToDialogueTrackJS` or `sync-dialogue-prompt` anywhere in `platodoom/films.py`.
   - `#kcProfileGrid` defaults active card to `data-profile="turbo_8step"` and offers `data-profile="base_20step"`.
2. **Group 2 — Node-vs-Python SSOT Parity (`node -e`):**
   - `resolveEffectiveVisualRetentionJS` matches `platodoom.visual_styles.resolve_effective_visual_retention` across `person`/`set`/`prop`/`style` on photorealistic & stylized channels (`person` -> `fully_preserved` with `advisory_code: null` on stylized channels; manual downgrade to `partially_preserved` honored; `set` raw photo still triggers `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`).
   - `buildDefaultRetentionExplanationJS` produces zero fabricated anatomy terms (`find_fabricated_anatomy_terms(...) == []`) for `kind="person"` across all 4 retention markers.
   - `resolveClipVoiceModeJS`, `analyzeClipVoiceSwapJS`, and `resolveRoomAcousticsPresetJS` match Part 1 Python SSOT outputs identically across all edge cases.
3. **Group 3 — Live Loopback HTTP API & Fake GCS Enforcement (`FilmsLocalServer`):**
   - `GET /api/channels/knightcore` returns `sticky_render_profile.profile_id == "turbo_8step"`, `preferences.base_steps == 20`, `room_acoustics_presets`, and `valid_voice_modes`.
   - `POST /clips/compile` forwards `voice_mode="voice_swap"`, `voice_swap`, `room_acoustics_preset="hallway"`, `ref_image_max_edge_px=1536`, returns `voice_references == []`, `needs_recompile == False`, 64-char `compiled_input_hash`, and rejects 2 distinct speaking swapped voices with HTTP 400 `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (EC-05).
   - `POST /episodes/publish`, `POST /colab/launch` (`publish_first=True` AND `publish_first=False`), `POST /channels/<cid>/batch/enqueue`, and `POST /api/batch/enqueue`:
     - All fail fast HTTP 400 `CLIP_NEEDS_RECOMPILE` on stale clips (EC-11) and HTTP 400 `MISSING_VOICE_STUDIO_REFERENCE` when `master_ref.wav` is absent on GCS (EC-06).
     - All route talking/Voice-Swap clips cleanly with zero `r34l1sm` injection (even when legacy `realism_30step` is sent) and persist `turbo_8step` or `base_20step` accurately to GCS `episode.json` and `queue/episodes/*.json`.
   - `POST /dialogue/assemble` forwards `room_acoustics_preset` and `scene_text`, stamping `room_acoustics_preset` & `audio_vae_crop_input="false"` onto GCS `guide_32k.wav` metadata.
   - `POST /reroll-clip` accepts dirty `needs_recompile=True` target clips with updated `voice_mode`/`voice_swap`/`room_acoustics_preset`/`situation`, regenerates clean 6-section prompt, and resets `needs_recompile=False`.
4. **Group 4 — Live Headless Playwright Chromium E2E (`sync_playwright()`):**
   - **Decluttered Default Voice Swap:** Attaching `tiniman_ortho.jpeg` (with linked `dev_homo` voice) shows strictly **1** `select.kc-char-voice-select` on the chip (`Auto · Full` retention lock, changeable manually to `partially_preserved` — EC-01/EC-02); legacy `<Audio>` picker tab (`data-cctab="voices"`) and `#ccVoiceCapPill` are hidden (`is_visible() == False`); compiling produces a clip card with strictly **1** character-chip `Voice:` control, `Voice Swap · Auto Timing` badge, Room Acoustics selector (`auto` -> switch to `hallway` without triggering `Needs Re-Compile`), and **0** visible Dialogue Track (`data-clip-dialogue-editor`) or Legacy Timbre (`data-legacy-timbre-disclosure`) panels (`is_visible() == False`).
   - **EC-05 Multi-Speaker Voice-Swap Warning:** Attaching a second character (`lady_vera.png` with `vera_voice`) immediately surfaces `[data-multi-speaker-voice-swap-warn]` clearly and disables compile; clicking 1-click **`Switch to Precision Override`** switches cleanly without errors.
   - **Opt-In Precision Override + EC-08 20-Step Base Advisory:** Toggling `input[data-action="toggle-precision-override"]` ON while on `8-Step Turbo` reveals `details[data-clip-dialogue-editor="1"]` AND `#kcPrecisionOverrideTurboAdvisory`; clicking `#kcSwitchToBaseFromPrecisionBtn` switches the episode to `20-Step Base (Max Detail)`, persists to `settings`, and dismisses the advisory.
   - **EC-11 Zero Regex Surgery & `Needs Re-Compile` -> `Re-Compile Clip`:** Editing `textarea[data-clip-situation-input="1"]` or toggling voice mode post-compile leaves `textarea.clip-prompt` 100% unchanged, shows `[data-needs-recompile-badge="1"]` and `button[data-action="recompile-clip"]`, disables `#kcPublishBtn`/`#kcPublishQueueBtn`/`#kcOpenColabTabBtn`/`#kcAutorunColabBtn`; clicking **`Re-Compile Clip`** regenerates the full 6-section prompt with the updated wording, clears `Needs Re-Compile`, re-enables publish/batch, and publishes cleanly to GCS with `0` browser console errors and `0` uncaught page errors.
   - **Per-Episode Profile & Acoustics Persistence:** Toggling `8-Step Turbo <-> 20-Step Base` persists across channel reload (`GET /api/channels/<cid>`), Direct Colab launch, and Batch Queue enqueue.
5. **Group 5 — Existing Regression Suites:**
   - `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`, `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py`, `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_fs034_studio_declutter_and_previews.py`, `tests/test_fs030_visual_retention_controls.py`, and `tests/test_batch_architecture_and_ui.py` all exit `0`.

