# Implementation Blueprint (Auto-Bridged Stage 2 for FS-047 Part 2 Run `20261229T003410-487-vvr0`)

## FS-047 PART 2 OF 3 Governance, Studio Voice-Mode Clarity & Empty-Dialogue UI Guard Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; keep default Episode Studio decluttered (FS-046 §5.1) while making the difference between Voice Swap and Precision Override unmistakable.
- **STRICT PART 2 SCOPE ONLY (`platodoom/films.py` + Part 2 pytest & Playwright browser verification suites):**
  - **IN SCOPE (ERR-03 UI guard, ERR-04 set lock UI & voice-ref advisory, ERR-05 UX clarity, FM-02, FM-03, FM-05):**
    1. **Clear Plain-English Voice-Mode Semantics (`platodoom/films.py` — ERR-05, FM-05):**
       - On the Episode Studio `{Custom Clip Builder}` voice-mode bar and character-chip context, display concise plain-English copy clearly distinguishing **Voice Swap (Default)** (uses only the voice's sound/timbre — type the character's spoken words in the clip situation box; the voice sample's original words are not played) from **Precision Override** (locks an exact pre-recorded Voice Studio audio take directly into MiniMax during rendering so both exact words and voice are preserved).
       - Keep heavy `Dialogue Track (Voice Studio)` panels and legacy `<Audio 1..3>` bars hidden by default in Voice Swap mode (preserving FS-046 §5.1 decluttering).
    2. **Proactive Empty-Dialogue Warning & 1-Click Precision-Override Switch (`platodoom/films.py` — ERR-03, FM-02):**
       - When a character has a Voice Studio voice attached in `voice_swap` mode and `ccSituationInput` (or a compiled clip card's situation) contains non-empty action text with NO spoken dialogue, display an inline non-intrusive warning banner explaining that Voice Swap needs spoken dialogue typed in the situation box (or use Precision Override for a pre-recorded Voice Studio recording) with a working 1-click **'Switch to Precision Override'** button.
       - When compile returns `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` from Part 1, render that exact actionable recovery banner (never a raw opaque error string).
    3. **Short/Uncleaned Voice-Reference Hygiene Badge & Default `fully_preserved` Set Lock Chip (`platodoom/films.py` — ERR-04, FM-03):**
       - Surface a subtle non-blocking advisory badge when an attached `voice_swap` voice has `cleanup_applied === false` or `duration_sec < 6.0` (consuming Part 1 `voice_ref_advisories` / voice metadata).
       - Update attached `set` chip auto-retention badge/label rendering to reflect Part 1's `fully_preserved` default (`Auto · Full`) across photorealistic and stylized channels while preserving manual override to `partially_preserved` / `attribute_transfer` / `weak_reference`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/films_colab.py`, ANY `notebooks/*.ipynb`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{1,3}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 2 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus inspecting live rendered UI via `playwright` MCP screenshots/snapshots/console checks) verifying: (1) plain-English Voice-Swap vs. Precision-Override distinction is clearly visible while keeping Dialogue Track / legacy `<Audio 1..3>` hidden by default; (2) attaching a Voice Studio voice (`trump`, `5.44s`, `cleanup_applied=False`) to `<Subject 1>` with action-only `situation` surfaces the empty-dialogue warning banner + working 1-click switch to Precision Override AND displays the short/uncleaned voice-ref advisory badge; (3) typing spoken dialogue in `situation` clears the empty-dialogue warning cleanly; (4) attached `set` chips show `Auto · Full` (`fully_preserved`) by default on stylized channels with working manual override; (5) `0` browser console errors — plus keep `tests/test_fs046_part2_studio_voice_swap_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`, and `tests/test_batch_architecture_and_ui.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_047.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261229T003410-487-vvr0/refined-specification.md`, `wayfinder/20261229T003410-487-vvr0/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261229T003410-487-vvr0/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-047 Part 2 of 3 (`platodoom films` Episode Studio UX & Guardrails)

**Run ID:** `20261229T003410-487-vvr0`  
**Planner Role:** `architecture-planner` (Sole Stage 2 Planner — Unified Part 2 Architecture & Execution DAG)  
**Downstream Stage 3 Owner:** `architecture-implementer` (Single-Owner Stage 3, `playwright` MCP enabled, zero parallel worktree merge collisions)  
**Target Specification:** `functional_specification_047.md` (FS-047 Part 2 of 3, building on `functional_specification_046.md` and merged FS-047 Part 1 SSOT)  
**Authoritative Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Scope Governance, Hard Partition Boundaries & Deliverable Reconciliation

### 1.1 Strict Allowed Edit Surface (Part 2 ONLY)
Only the following files may be edited or created during Stage 3 (`architecture-implementer`):

| File | Action | Purpose |
|---|---|---|
| `platodoom/films.py` | **Modify** | Single-file local Studio HTTP server + embedded HTML/CSS/JS (`_render_studio_html`, strictly one `<script>` block): voice-mode UX clarity (`ERR-05`, `FM-05`), proactive empty-dialogue guard & 1-click Precision-Override / silent-unlink recovery (`ERR-03`, `FM-02`), default `fully_preserved` set retention parity + environment-neutral JS retention explanations + operator-only room acoustics JS parity (`ERR-04`, `FM-04`), non-blocking voice-ref hygiene advisory badges/strips & compile-payload metadata forwarding (`ERR-04`, `FM-03`), and `_enrich_voice_studio_voice` hygiene backfill. |
| `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` | **Create** | Authoritative 4-group FS-047 Part 2 verification suite (static V8 `node --check` + DOM/CSS anchors, exhaustive Node-vs-Python SSOT parity, loopback HTTP API + fake GCS enforcement, and live headless Playwright Chromium E2E covering the exact `ep_20261228134214` scenario with `0` console/page errors). **Filename Note:** Reconciles `refined-specification.md` L24 (`tests/test_fs047_part2_studio_dialogue_clarity_ui.py`) over the exploratory name in `codebase-map.md` L160 — the canonical mandatory filename is **`tests/test_fs047_part2_studio_dialogue_clarity_ui.py`**. |
| `tests/test_fs046_part2_studio_voice_swap_ui.py` | **Modify** | Remediate 2 stale pre-FS-047 assertions verified against post-Part-1 reality: `L690-691` (`setAutoStylized` -> `"fully_preserved"`, `setManualFullStylized` -> `advisory_code is None`, plus raw `prop` check for `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`) and `L911` (explicit spoken dialogue for Voice-Swap `/reroll-clip`). |
| `tests/test_fs038_part1_compiler_and_studio.py` | **Modify** | Remediate stale JS-mirror assertion at `L1180` (`kind: 'set'` -> `kind: 'prop'`) matching Part 1's Python update at `L1058`, plus optional assertion that `kind: 'set'` returns `advisory_code: null`. |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | **Modify** | Remediate pre-existing post-Part-1 failure empirically discovered at `L1781`: single-speaker Voice Swap (`sir_todd.png` bound to `knight_voice`) sent action-only situation `"<Subject 1> and <Subject 2> brace behind the neon barricade."`, which Part 1 now rejects with HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`; update to include explicit spoken dialogue (e.g., `'<Subject 1> and <Subject 2> brace behind the neon barricade as <Subject 1> yells, "Hold the line!"'`). |
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | **Modify** | Remediate pre-existing post-FS-046 failure empirically discovered at `L133` (`_make_valid_ref2va_prompt` still injected retired `r34l1sm` trigger token, causing HTTP 400 `FORBIDDEN_PROFILE_COMBO` in `test_02_105_clip_payload_exceeding_256kib_publishes_rerolls_and_enqueues`); remove `r34l1sm ` from `L133` so the required regression suite returns to 100% green. |

### 1.2 Hard Partition Boundary (DO NOT EDIT in Part 2)
- **Part 1 Read-Only SSOT (Already Merged):** `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`.
- **Part 3 Deferred Scope:** `platodoom/films_colab.py`, ALL `notebooks/*.ipynb`.
- **Out-of-Scope Subsystems:** `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `scripts/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*.mts`, `.sandcastle/*.md`.

### 1.3 Non-Negotiable Structural Invariants
1. **Single `<script>` Block & Zero Syntax Errors:** `_render_studio_html(csrf_token, port)` MUST emit strictly one `<script>` block that passes `node --check` with exit code `0`. Because `_render_studio_html` is a Python f-string (`f"""..."""`), **every JS brace must be doubled (`{{`, `}}`) and every JS regex backslash must be doubled (`\\s`, `\\w`, `\\b`, `\\d`, `\\n`, `\\p{{L}}`, `\\u201c`)**.
2. **FS-046 §5.1 Decluttering Preserved:** In default `voice_swap` mode, `#ccPrecisionOverridePanel`, `#ccLegacyTimbreDisclosure`, `#ccVoiceCapPill`, `#ccRefPickerTabs button[data-cctab="voices"]`, clip card `details[data-clip-dialogue-editor]`, and clip card `details[data-legacy-timbre-disclosure]` MUST stay hidden/absent.
3. **EC-05 Priority Ordering Invariant:** Multi-speaker conflict (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, `>= 2` distinct voices in `voice_swap`) MUST take priority over Empty-Dialogue Warning (`VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`) on both composer and compiled clip cards so operators never see two competing alert banners.
4. **Strict Non-Blocking Hygiene Invariant:** Voice-reference hygiene advisories (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`) MUST remain purely informational/advisory — NEVER disable Compile, Re-Compile, Publish, Colab Launch, or Batch Enqueue.
5. **Zero-Cost Client Execution & Zero Extra GCS Roundtrips:** All JS mirrors (`hasExplicitSpokenDialogueInputJS`, `resolveEffectiveVisualRetentionJS`, `evaluateVoiceRefAdvisoriesJS`, `resolveRoomAcousticsPresetJS`) execute in deterministic $O(N)$ (< 0.2 ms per keystroke) with zero network roundtrips, and `_enrich_voice_studio_voice` performs `0` GCS `head_object` / `get_object` calls.

---

## 2. System Architecture & End-to-End Dataflow

All Part 2 capabilities integrate directly into `platodoom/films.py` and mirror Part 1's merged Python SSOT 1:1 with zero duplicated business-logic forks.

```mermaid
flowchart TD
    GCS["{GCS Single Source of Truth}<br/>refs/voices/&lt;id&gt;/voice_meta.json + master_ref.wav<br/>channels/&lt;cid&gt;/sets/* + refs/people/*"]
    subgraph PyServer["platodoom/films.py (Python HTTP Server)"]
        Enrich["_enrich_voice_studio_voice(voice_doc)<br/>Preserves or backfills voice_ref_advisories (0 GCS calls)"]
        GetCh["GET /api/channels/&lt;cid&gt;<br/>GET /api/voice-studio/voices<br/>GET /api/files"]
        CompileEP["POST /api/channels/&lt;cid&gt;/clips/compile<br/>POST /api/channels/&lt;cid&gt;/reroll-clip"]
        Part1["Read-Only Part 1 SSOT<br/>channels.py · episode_compiler.py<br/>visual_styles.py · voice_studio.py"]
    end

    subgraph StudioJS["platodoom/films.py (_render_studio_html Embedded JS)"]
        Hydrate["kcState.voices / vocState.voices<br/>(duration_sec, cleanup_applied, origin, ref_text, voice_ref_advisories)"]
        SSOT["JS SSOT Mirrors (O(N), Zero Drift)<br/>M1: resolveEffectiveVisualRetentionJS + buildDefaultRetentionExplanationJS<br/>M2: OUTDOOR_SCENE_ACOUSTICS_RE_JS + resolveRoomAcousticsPresetJS<br/>M3: hasExplicitSpokenDialogueInputJS<br/>M4: evaluateVoiceRefAdvisoriesJS + formatVoiceModeExplanationJS<br/>M5: buildVoiceSwapPayloadFromBindingJS"]
        Composer["{Custom Clip Builder} Composer<br/>#ccVoiceModeBar + #ccVoiceModeExplain<br/>#ccEmptyDialogueVoiceSwapWarn + 1-click Precision/Unlink<br/>#ccVoiceRefAdvisoryStrip + chip badges + Auto·Full set chips"]
        ClipCards["Compiled Clip Cards (renderKcDraft)<br/>[data-clip-voice-mode-explain]<br/>[data-empty-dialogue-voice-swap-warn] (live in-place)<br/>[data-clip-voice-ref-advisory] + chip badges<br/>operator-only clip.situation acoustics"]
        Libraries["Voice Studio & Reference Library Cards<br/>renderVocVoicesList + renderFilesGrid<br/>Non-blocking hygiene badges"]
        Recovery["Actionable HTTP 400 Recovery<br/>compileAndAddCustomClip / recompileKcClip / rerollKcClip<br/>on VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"]
    end

    GCS --> GetCh --> Enrich --> Hydrate
    Hydrate --> SSOT
    SSOT --> Composer
    SSOT --> ClipCards
    SSOT --> Libraries
    Composer -- "POST /clips/compile<br/>(voice_swap + duration_sec, cleanup_applied, origin, voice_ref_advisories)" --> CompileEP
    ClipCards -- "POST /clips/compile or /reroll-clip" --> CompileEP
    CompileEP --> Part1
    Part1 -- "HTTP 200: clip + voice_ref_advisories" --> ClipCards
    Part1 -- "HTTP 400: VOICE_SWAP_MISSING_SPOKEN_DIALOGUE" --> Recovery
    Recovery --> Composer
    Recovery --> ClipCards
```

### 2.1 Four End-to-End Runtime Dataflows

1. **Flow A — Voice Hygiene Hydration & Compile-Time Roundtrip (`ERR-04`, `FM-03`):**
   - `GET /api/channels/<cid>` (`L30550-30563`) & `GET /api/voice-studio/voices` (`L33589-33606`) read structured voices via Part 1 `list_reference_files(..., include_voices=True)` (which already populates `duration_sec`, `cleanup_applied`, `origin`, `ref_text`, `rvc_model_gcs_path`, and `voice_ref_advisories`) and pass each voice through `_enrich_voice_studio_voice(v)`.
   - `_enrich_voice_studio_voice` preserves existing `voice_ref_advisories` if present, or backfills via `evaluate_voice_reference_hygiene` for structured voices lacking the key.
   - Frontend stores voices in `kcState.voices` / `vocState.voices`. `evaluateVoiceRefAdvisoriesJS(voiceDoc)` consumes hydrated `voice_ref_advisories` (or computes identical rules if absent) to render non-blocking badges on: (i) inline character chips (`createInlineCharVoiceBadgeJS`), (ii) composer strip (`#ccVoiceRefAdvisoryStrip`), (iii) clip card strip (`[data-clip-voice-ref-advisory]`), (iv) Voice Studio library (`renderVocVoicesList`), and (v) Reference Library (`renderFilesGrid`).
   - When compiling/re-compiling/rerolling a `voice_swap` clip, `buildVoiceSwapPayloadFromBindingJS` forwards `duration_sec`, `cleanup_applied`, `origin`, and `voice_ref_advisories` onto the outgoing `voice_swap` payload. Part 1 `validate_clip_voice_swap` (`platodoom/channels.py:3895-3918`) validates and attaches authoritative `voice_ref_advisories` to `clip.voice_swap.voice_ref_advisories` and top-level response `voice_ref_advisories` with `0` extra GCS reads.

2. **Flow B — Proactive Empty-Dialogue Guard & 1-Click Recovery (`ERR-03`, `ERR-05`, `FM-02`):**
   - **Composer:** Every `input` event on `#ccSituationInput` (and every ref/voice/mode toggle) runs `renderCustomClipComposer()`, which evaluates `hasExplicitSpokenDialogueInputJS(sitText)`.
   - Whenever `effVoiceMode === "voice_swap"` AND `!vsAnalysis.conflict` AND `((sitText.length > 0 && !hasExplicitSpokenDialogueInputJS(sitText)) || Boolean(cc.serverEmptyDialogueError))`:
     - `#ccEmptyDialogueVoiceSwapWarn` becomes visible (`class="kc-empty-dialogue-warn-banner show"`), naming the attached voice, explicitly noting if stored `ref_text` is ignored in Voice Swap mode, and exposing 1-click **Switch to Precision Override** (`#ccEmptyDialSwitchPrecisionBtn`) + 1-click **Mute / Unlink Voice (Silent Clip)** (`#ccEmptyDialUnlinkVoiceBtn`).
     - `#ccCompileAddBtn` is disabled with explanatory tooltip.
   - Typing any valid spoken dialogue (quotes, `says: ...`, `says, ...`, `<d>[English] ...</d>`, or direct speech verb + spoken clause) immediately hides the banner, clears `cc.serverEmptyDialogueError`, and re-enables `#ccCompileAddBtn`.
   - Clicking **Switch to Precision Override** runs shared helper `switchComposerToPrecisionOverrideJS()`: sets `cc.precisionOverride = true`, clears `cc.voiceRefs`, calls `ensureComposerDialogueTrackJS()`, hides `#ccEmptyDialogueVoiceSwapWarn`, reveals `#ccPrecisionOverridePanel`, and triggers `updatePrecisionOverrideTurboAdvisoryJS()`.
   - Clicking **Mute / Unlink Voice (Silent Clip)** runs `unlinkComposerVoicesForSilentClipJS()`: sets `vr.voice_id = null; vr.speaking = false;` on composer person refs (clip-local only — does NOT overwrite GCS channel defaults!), switching mode to `native` and re-enabling `#ccCompileAddBtn`.
   - **Compiled Clip Card:** Editing `textarea[data-clip-situation-input="<idx>"]` fires `input` -> sets `clip.situation = sitInp.value`, clears `clip._serverMissingDialogueError = null`, marks `clip.needs_recompile = true`, and runs `syncClipRecompileUiInPlace()` (preserving cursor/focus!). That live-updates `[data-empty-dialogue-voice-swap-warn="<idx>"]`, disables `button[data-action="recompile-clip"]` while dialogue is missing, and updates `#kcApproveBlockBanner` / publish buttons.
   - **Server HTTP 400 Catch Recovery:** If `POST /clips/compile` or `POST /reroll-clip` ever returns HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (e.g., programmatic submission or montage reroll), `compileAndAddCustomClip`, `recompileKcClip`, and `rerollKcClip` store the error state (`cc.serverEmptyDialogueError` / `clip._serverMissingDialogueError`), render the inline recovery banner with 1-click Precision Override & Unlink buttons, AND pass `{ actionLabel: "Switch to Precision Override", onAction: ... }` to `showAlert(...)` — never displaying only a raw opaque error string.

3. **Flow C — Plain-English Voice-Mode Clarity (`ERR-05`, `FM-05`):**
   - `formatVoiceModeExplanationJS(mode, ctx)` powers `#ccVoiceModeExplain` (composer) and `[data-clip-voice-mode-explain="<idx>"]` (clip cards), dynamically updating copy as mode switches between `voice_swap`, `precision_override`, `legacy_timbre`, and `native`.
   - `#ccSituationLabel` and `#ccSituationInput.placeholder` dynamically adapt when `effVoiceMode === "voice_swap"` vs `precision_override` vs `native`, making unmistakable that Voice Swap converts typed words and ignores stored `ref_text`, while Precision Override hard-locks a pre-recorded Voice Studio take during MiniMax-H3 rendering (20-Step Base recommended).

4. **Flow D — Set Lock Chip Default (`Auto · Full`), Environment-Neutral Explanations & Operator-Only Acoustics (`ERR-04`, `FM-04`):**
   - Fixing `resolveEffectiveVisualRetentionJS` propagates automatically to **all** retention dropdowns (`renderCustomClipComposer`, `renderKcSets`, `renderKcDraft`, `renderKcCast`) because every surface delegates to `createRetentionModeSelectJS`.
   - `set` chips default to **`Auto · Full`** (`fully_preserved`) on photorealistic and stylized channels with `advisory_code: null`, while manual dropdown overrides (`partially_preserved`, `attribute_transfer`, `weak_reference`) and explicit Restyle override (`provenance_override === "raw_photo"` / `keep_as_is === false` -> `partially_preserved`) work cleanly.
   - `buildDefaultRetentionExplanationJS` emits environment-neutral prose (zero `"architectur*"` substrings) on in-place `updateClipRetentionLineInPlaceJS`.
   - `OUTDOOR_SCENE_ACOUSTICS_RE_JS` matches all 26 outdoor keywords from Part 1, and `renderKcDraft` (`L18622`) resolves `room_acoustics_resolved` strictly from operator-only `clip.situation || ""` (never `clip.prompt`).

---

## 3. Discrete Modules & Function Responsibilities

All changes decompose into 7 discrete, non-overlapping logical modules across `platodoom/films.py` and the verification suites.

### Module M1 — Python Voice Enrichment Hook (`platodoom/films.py:28551-28576`)

| Function | Exact Responsibility | Input / Output Contract |
|---|---|---|
| `_enrich_voice_studio_voice(voice_doc: Mapping[str, Any]) -> Dict[str, Any]` | Preserve existing `voice_ref_advisories` when already hydrated by Part 1 `list_reference_files`; backfill via lazy import `from platodoom.voice_studio import evaluate_voice_reference_hygiene` whenever `voice_ref_advisories` is absent/not a list on structured voices or voice dicts carrying any of `duration_sec`, `cleanup_applied`, or `origin`. Strictly `0` GCS calls, non-mutating. | **In:** `voice_doc` dict (structured or legacy flat).<br>**Out:** Deep-cloned dict with all existing fields + `voice_ref_advisories: List[Dict[str, Any]]` (always a list on structured voices; `[]` if clean). |

---

### Module M2 — JS Visual Retention & Room Acoustics SSOT Mirrors (`platodoom/films.py:10843-10965`, `11175-11200`, `13255-13264`, `14318-14324`, `14668-14674`, `18620-18624`)

| Symbol / Function | Exact Responsibility | Input / Output & Exact Parity Spec |
|---|---|---|
| `resolveEffectiveVisualRetentionJS(ref, effStyle)` | 1:1 mirror of `platodoom/visual_styles.py:885-942` + `1057-1144`. | **Auto-marker rule:**<br>1. `isPinnedKf` (`start_frame`/`middle_frame`/`end_frame`) -> `"fully_preserved"`<br>2. `kind === "style"` -> `"attribute_transfer"`<br>3. `!isStylized` -> `"fully_preserved"` (ALL non-style kinds, including `set`)<br>4. `isStylized` + `prov.provenance_override === "stylized"` -> `"fully_preserved"`<br>5. `isStylized` + `prov.provenance_override === "raw_photo"` -> `"partially_preserved"` (honors explicit Restyle override on `person`, `set`, and assets)<br>6. `isStylized` + `prov.keep_as_is` (matched pre-stylized) -> `"fully_preserved"`<br>7. `isStylized` default raw/unmatched -> `(kind === "person" \|\| kind === "set") ? "fully_preserved" : "partially_preserved"`.<br>**Advisory rule (`!isPinnedKf`):**<br>- `kind === "style" && isManual && lockedMarker === "fully_preserved"` -> `"STYLE_REF_FULLY_PRESERVED"`<br>- `kind !== "person" && kind !== "set" && isStylized && underlyingIsRaw && (lockedMarker === "fully_preserved" \|\| prov.provenance_override === "stylized")` -> `"RAW_PHOTO_FULLY_PRESERVED_STYLIZED"`.<br>**Never fires for `person` or `set`.** |
| `buildDefaultRetentionExplanationJS(kind, marker, provInfo, isStylized, frameRole)` | 1:1 mirror of `platodoom/visual_styles.py:945-1055`. Replace all 4 `"architectural ..."` strings on `kind === "set"` (`L10918`, `L10927`, `L10935`, `L10941`) verbatim with Part 1's environment-neutral clauses. | **Exact 4 replacement strings for `set`:**<br>- `fully_preserved`, `!isStylized`: `"preserves the location's spatial layout, environmental elements, ground/sky/surface details, and lighting consistently across the scene."`<br>- `fully_preserved`, `isStylized`, `raw_photo`: `"preserves the environment's full spatial layout, visual elements, surface details, and lighting directly from the reference image."`<br>- `partially_preserved`, `!isStylized`: `"retains the location's spatial layout and recognizable environmental landmarks while adapting perspective and lighting to camera motion."`<br>- `partially_preserved`, `isStylized`, `stylized`: `"retains the stylized environment's spatial layout while adapting framing and lighting to the camera movement."`<br>**Invariant:** Zero matches for `/architectur/i` across all 4 markers and styles. |
| `OUTDOOR_SCENE_ACOUSTICS_RE_JS` | 1:1 mirror of `platodoom/channels.py:244-246`. | `/\b(?:street\|alley\|park\|beach\|forest\|outdoor\|outdoors\|outside\|rooftop\|courtyard\|plaza\|field\|meadow\|flowers?\|garden\|yard\|lawn\|hill\|mountain\|valley\|desert\|trail\|open\s+air\|sky)\b/i` (doubled backslashes in Python f-string). |
| Clip-card acoustics handler (`L18622`) | Operator-only text source matching `platodoom/channels.py:4329-4335`. | Change `resolveRoomAcousticsPresetJS(nextAc, clip.situation \|\| clip.prompt \|\| "")` -> `resolveRoomAcousticsPresetJS(nextAc, clip.situation \|\| "")`. |
| Stylized `pBtn` tooltips (`L13257-13262`, `L14319-14322`, `L14669-14672`) | Accurate tooltips for `person` and `set` under stylization. | Clarify that Auto defaults to `fully_preserved` for `person`/`set` (`partially_preserved` for props/assets) and clicking toggles explicit Restyle (`raw_photo` -> `partially_preserved`) vs Keep as-is (`stylized` -> `fully_preserved`). |

---

### Module M3 — JS Spoken-Dialogue Detector & Voice Hygiene SSOT Mirrors (`platodoom/films.py`, adjacent to `L11180-11330`)

| Symbol / Function | Exact Responsibility | Input / Output & Exact Parity Spec |
|---|---|---|
| `DIALOGUE_BLOCK_RE_JS`, `DIALOGUE_TAG_RE_JS`, `DOUBLE_QUOTED_SPEECH_RE_JS`, `SINGLE_QUOTED_SPEECH_RE_JS`, `DIALOGUE_COLON_DIRECTIVE_RE_JS`, `DIALOGUE_COMMA_VERB_RE_JS`, `DIALOGUE_DIRECT_VERB_RE_JS`, `NON_SPEECH_VERB_TAIL_STARTERS_JS` | 1:1 constant mirrors of `platodoom/channels.py:290-375`, `2855`, `2861` (using Unicode-aware `[\p{L}\p{N}_]` with `/u` flag to match Python 3 `\w` across ASCII + CJK/accented scripts, and exact 48-word `NON_SPEECH_VERB_TAIL_STARTERS_JS` `Set`). | **Empirically verified in Node V8** against all 12 Part 1 `false_cases` + 10 `true_cases` (`0` mismatches). Exact 48 words:<br>`to, at, in, into, with, toward, towards, from, for, about, by, on, off, out, up, down, over, back, away, across, through, under, softly, quietly, loudly, angrily, calmly, nervously, excitedly, enthusiastically, silently, wildly, frantically, furiously, gently, barely, nothing, something, anything, everything, and, but, or, while, as, before, after, then`. |
| `hasExplicitSpokenDialogueInputJS(text)` | 1:1 deterministic $O(N)$ mirror of `has_explicit_spoken_dialogue_input` (`platodoom/channels.py:3934-3987`). | **In:** `text: string \| null \| undefined`.<br>**Out:** `boolean`. Executes the exact 6 rules in order: (1) non-empty `<d>...</d>` with word char after stripping leading `[Lang]`; strip `<d>...</d>` & `<d>` tags -> (2) double/curly/angle/corner quotes with word char; (3) standalone single quotes avoiding contractions/possessives/`'90s` with `>= 2` word chars or `[.!?]`; (4) colon directive (`say\|says\|...\|vo` + `[^.\n]{0,48}:`); (5) speech verb + comma + non-conjunction clause; (6) direct speech verb + tail stripping leading `<Subject/Picture/Audio N>`/`(S1)` and rejecting `NON_SPEECH_VERB_TAIL_STARTERS_JS`. |
| `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC_JS = 6.0`, `SYNTHETIC_VOICE_ORIGINS_JS = new Set(["designed_voxcpm2", "designed_qwen3"])` | 1:1 constant mirrors of `platodoom/voice_studio.py:275-276`. | Immutable constants. |
| `evaluateVoiceRefAdvisoriesJS(voiceDoc, opts = {})` | 1:1 mirror of `evaluate_voice_reference_hygiene` (`platodoom/voice_studio.py:639-733`). | **In:** `voiceDoc: object \| null`, `opts?: { voice_id?, rvc_model_gcs_path?, clip_index?, recompute? }`.<br>**Behavior:** If `!voiceDoc \|\| typeof voiceDoc !== "object"` -> `[]`. If `Array.isArray(voiceDoc.voice_ref_advisories)` and `!opts.recompute` and `opts.rvc_model_gcs_path === undefined`, returns normalized clones (propagating `clip_index` if provided). Otherwise computes exact 3 rules (`VOICE_REF_SHORT_DURATION` when finite `number > 0 && < 6.0`; `VOICE_REF_NOT_CLEANED` when own-property `cleanup_applied === false`; `VOICE_REF_SYNTHETIC_ORIGIN` when `origin` in `SYNTHETIC_VOICE_ORIGINS_JS`) with `severity = effRvc ? "info" : "warning"`.<br>**Out:** `Array<{ code, severity, voice_id, clip_index, message, details }>`. |
| `formatVoiceRefAdvisoryShortLabelJS(advisories, voiceDoc)` | Formats compact chip badge summary for inline character chips & library cards. | **In:** `advisories: Array`, `voiceDoc?: object`.<br>**Out:** `{ severity: "warning" \| "info", codes: string[], badgeText: string, tooltipText: string } \| null`. Maps: `VOICE_REF_SHORT_DURATION` -> `"${dur.toFixed(1)}s (<6s)"` (or `"<6s"`), `VOICE_REF_NOT_CLEANED` -> `"Uncleaned"`, `VOICE_REF_SYNTHETIC_ORIGIN` -> `"Synthetic"`; joins with `" · "` prefixed by `"⚠ "` (`warning`) or `"ℹ "` (`info`). |
| `formatVoiceModeExplanationJS(voiceMode, opts = {})` | Single plain-English UX copy generator (`ERR-05`, `FM-05`) shared by composer and compiled clip cards. | **In:** `voiceMode: "voice_swap" \| "precision_override" \| "legacy_timbre" \| "native"`, `opts?: { voiceName?, hasStoredRefText? }`.<br>**Out:** `{ badgePrefix: string, headline: string, body: string }` clearly distinguishing:<br>- `voice_swap`: timbre-only conversion of typed spoken words in Clip Situation; voice sample's original words (`ref_text`) are NOT played; use Precision Override for exact pre-recorded Voice Studio audio.<br>- `precision_override`: hard-locks exact pre-recorded Voice Studio audio into MiniMax-H3 *during* rendering (exact words + voice; 20-Step Base recommended; no post-render overlay on freely rendered non-human clips).<br>- `legacy_timbre`: legacy `<Audio 1..3>` native timbre refs (`<= 15.0s`).<br>- `native`: native MiniMax-H3 audio from Clip Situation (bind Voice on chip for Voice Swap or check Precision Override for exact pre-recorded take). |
| `buildVoiceSwapPayloadFromBindingJS(binding)` (`L11306-11326`) | Extend existing payload builder to forward voice hygiene metadata so Part 1 compile-time `validate_clip_voice_swap` hydrates `voice_ref_advisories` end-to-end with `0` extra GCS calls. | Adds optional fields when present on `vDoc`: `duration_sec` (finite positive number), `cleanup_applied` (strict boolean), `origin` (non-empty string), and `voice_ref_advisories` (from `evaluateVoiceRefAdvisoriesJS`, when non-empty). Preserves all existing keys (`voice_id`, `master_ref_gcs_path`, `character_ref`, `subject_slot`, `language`, `ref_text`, `pitch_shift_semitones`, `rvc_model_gcs_path`). |
| `isClipMissingVoiceSwapDialogueJS(clip, effMode, vsAnalysis)` | Shared clip-card predicate for live empty-dialogue detection & draft-level blocking check. | Returns `false` if `effMode !== "voice_swap"` or `(vsAnalysis && vsAnalysis.conflict)`. Returns `true` if `Boolean(clip._serverMissingDialogueError)`. Otherwise let `sit = String(clip.situation \|\| "").trim()`: if `sit.length > 0`, returns `!hasExplicitSpokenDialogueInputJS(sit)`; if `sit.length === 0`, returns `Boolean(clip.needs_recompile && clip.recompile_reason === "spoken_wording_edited")` (avoids false positives on legacy montage clips that lack `clip.situation` but have valid compiled `<d>` prompt). |

---

### Module M4 — Studio HTML & CSS Surfaces (`platodoom/films.py:6300-6415`, `7340-7405`)

#### New / Updated CSS Classes (around `L6395`)
- `.kc-voice-mode-explain`: subtle inset 1-line helper bar (`font-size: 11px; line-height: 1.4; padding: 6px 9px; border-radius: 6px; background: rgba(15, 23, 42, 0.34); border: 1px solid var(--border); color: var(--text-dim);`), with `.mode-voice-swap` (subtle emerald left border) and `.mode-precision` (subtle violet left border) accents.
- `.kc-empty-dialogue-warn-banner`: `display: none; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; border-radius: 7px; background: rgba(245, 158, 11, 0.15); border: 1px solid rgba(245, 158, 11, 0.62); font-size: 11.5px; color: #fef3c7; line-height: 1.4;` with `.show { display: flex; }` and `.kc-empty-dialogue-actions { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }`.
- `.kc-voice-ref-advisory-badge`: compact inline pill (`display: inline-flex; align-items: center; gap: 3px; padding: 1px 6px; border-radius: 999px; font-family: var(--mono); font-size: 9.5px; font-weight: 700; cursor: help;`), `.severity-warning` (amber-soft `#fde68a`) and `.severity-info` (blue-soft `#bae6fd`).
- `.kc-voice-ref-advisory-strip`: `display: none; align-items: center; gap: 8px; flex-wrap: wrap; padding: 6px 9px; border-radius: 6px; font-size: 11px; line-height: 1.38;` with `.show { display: flex; }`, `.severity-warning` (amber-soft border/text), `.severity-info` (sky-blue border/text).

#### New / Updated Composer HTML Anchors (`#kcCustomClipComposer`, `L7345-7398`)
- Directly after `#ccVoiceModeBar` (`L7363`):
  - `<div id="ccVoiceModeExplain" class="kc-voice-mode-explain" data-voice-mode-explain="composer" role="note"></div>`
  - `<div id="ccVoiceRefAdvisoryStrip" class="kc-voice-ref-advisory-strip" data-voice-ref-advisory-strip="composer" role="status"></div>`
- On `#ccPrecisionOverrideWrap` (`L7359`): add `title="Lock an exact pre-recorded Voice Studio take directly into MiniMax-H3 during rendering (preserves exact words + voice; 20-Step Base recommended)."`.
- On `#ccSituationInput` label (`L7389`): add `id="ccSituationLabel"` so `renderCustomClipComposer()` dynamically updates both label copy and `#ccSituationInput.placeholder` for `voice_swap` vs `precision_override` vs `native`.
- Directly below `#ccSituationInput`'s wrapper `<div>` and above `.cc-controls-row` (`L7397`):
  ```html
  <div id="ccEmptyDialogueVoiceSwapWarn" class="kc-empty-dialogue-warn-banner" data-empty-dialogue-voice-swap-warn="composer" role="alert">
    <span id="ccEmptyDialogueVoiceSwapText"></span>
    <div class="kc-empty-dialogue-actions">
      <button id="ccEmptyDialSwitchPrecisionBtn" type="button" class="btn-xs btn-blue" data-action="switch-composer-empty-dialogue-precision-override">Switch to Precision Override</button>
      <button id="ccEmptyDialUnlinkVoiceBtn" type="button" class="btn-xs btn-ghost" data-action="unlink-composer-voice-for-silent-clip">Mute / Unlink Voice (Silent Clip)</button>
    </div>
  </div>
  ```

---

### Module M5 — Composer & Library UI Wiring (`platodoom/films.py:9460-9490`, `11894-11955`, `13335-13615`, `13755-13965`, `20070-20115`, `25750-25790`)

| Function / Area | Exact Responsibility | Key Behavioral Contracts |
|---|---|---|
| `createInlineCharVoiceBadgeJS(personRef, opts)` (`L11894-11951`) | Append non-blocking `.kc-voice-ref-advisory-badge` inside `wrap` right after `<select class="kc-char-voice-select">` whenever `activeVoiceId` maps to a voice doc with `evaluateVoiceRefAdvisoriesJS(vDoc).length > 0`. | Sets `data-voice-ref-advisory-badge="<vid>"`, `data-advisory-severity="warning\|info"`, `data-advisory-codes="<csv>"`, and full multi-line `title`. Automatically covers BOTH composer character pills AND compiled clip card character pills. |
| `switchComposerToPrecisionOverrideJS()` & `unlinkComposerVoicesForSilentClipJS()` | Clean, reusable 1-click composer state-transition helpers wired to `#ccSwitchToPrecisionBtn`, `#ccEmptyDialSwitchPrecisionBtn`, `#ccEmptyDialUnlinkVoiceBtn`, and server-400 toast action. | - `switchComposerToPrecisionOverrideJS`: sets `cc.precisionOverride = true`, clears `cc.voiceRefs = []`, `cc.legacyTimbreOpen = false`, `cc.serverEmptyDialogueError = null`, calls `ensureComposerDialogueTrackJS()` + `renderCustomClipComposer()`.<br>- `unlinkComposerVoicesForSilentClipJS`: sets `vr.voice_id = null; vr.speaking = false;` on all `person` refs in `cc.visualRefs` (clip-local only, zero GCS mutation), clears `cc.serverEmptyDialogueError = null`, calls `renderCustomClipComposer()`. |
| `renderCustomClipComposer()` (`L13339-13610`) | Wire `#ccVoiceModeExplain`, `#ccVoiceRefAdvisoryStrip`, `#ccSituationLabel` + `#ccSituationInput.placeholder`, `#ccEmptyDialogueVoiceSwapWarn`, and `#ccCompileAddBtn.disabled`. | - Computes `sitText`, `hasSpokenDial = hasExplicitSpokenDialogueInputJS(sitText)`, `missingVoiceSwapDialogue = effVoiceMode === "voice_swap" && !vsAnalysis.conflict && ((sitText.length > 0 && !hasSpokenDial) \|\| Boolean(cc.serverEmptyDialogueError))`.<br>- Shows `#ccEmptyDialogueVoiceSwapWarn` iff `missingVoiceSwapDialogue`; populates `#ccEmptyDialogueVoiceSwapText` with clear plain-English message referencing the bound voice name and `ref_text` warning if present.<br>- Shows `#ccVoiceRefAdvisoryStrip` iff `effVoiceMode === "voice_swap" && !vsAnalysis.conflict && activeVoiceAdvisories.length > 0` (strictly non-blocking!).<br>- Updates `#ccCompileAddBtn.disabled` to include `\|\| missingVoiceSwapDialogue` (and sets clear `title` when disabled).<br>- Clears `cc.serverEmptyDialogueError = null` inside `#ccSituationInput` `input` listener (`L20104`), voice select `onSelect`, and `ccClearRefsBtn`. |
| `compileAndAddCustomClip()` (`L13756-13965`) | Pre-submit fail-fast guard + structured HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` recovery. | - Before `apiFetch`, if `effVoiceMode === "voice_swap" && !vsAnalysis.conflict && !hasExplicitSpokenDialogueInputJS(sitText)`, invokes `renderCustomClipComposer()` and shows actionable alert with 1-click Precision Override button (0 wasted network roundtrips).<br>- In `catch (err)`: if `err && err.code === "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"`, sets `cc.serverEmptyDialogueError = { message: err.message, details: (err.payload && err.payload.details) \|\| {} }`, clears raw opaque error dump in `#ccTelemetryLine` in favor of clean actionable guidance, calls `showAlert(..., "error", { actionLabel: "Switch to Precision Override", onAction: switchComposerToPrecisionOverrideJS })`, and re-renders composer (finally block calls `renderCustomClipComposer()`). |
| `renderVocVoicesList()` (`L25750-25785`) & Reference Library (`L9460-9490`) | Render compact non-blocking hygiene badges (`<6s`, `Uncleaned`, `Synthetic`) on structured voice cards alongside existing chips (`Cleaned`, `LoRA`, `>15s`). | Uses `evaluateVoiceRefAdvisoriesJS(v)` + `formatVoiceRefAdvisoryShortLabelJS` so all surfaces stay 100% consistent. |

---

### Module M6 — Compiled Clip Cards, Re-Compile, Reroll & Approve Bar Wiring (`platodoom/films.py:11350-11386`, `18310-18345`, `18588-18755`, `19012-19150`, `19850-19905`)

| Function / Area | Exact Responsibility | Key Behavioral Contracts |
|---|---|---|
| `switchClipToPrecisionOverrideJS(clip)` & `unlinkClipVoicesForSilentClipJS(clip)` | Reusable 1-click clip-card state transitions (eliminating duplicated inline switch logic across `precToggleCb`, EC-05 `swBtn`, empty-dialogue `swBtn`, and HTTP 400 toast action). | - `switchClipToPrecisionOverrideJS`: sets `clip.voice_mode = "precision_override"`, `clip.voice_swap = null`, `clip.voice_references = []`, `clip.dialogue_mode = "dialogue_allowed"`, `clip._serverMissingDialogueError = null`, calls `ensureClipDialogueTrackJS(clip)`, adds `clip.clip_index` to `openPrecisionOverrideClipIds` & `openDialogueClipIds`, removes from `openLegacyTimbreClipIds`, marks `needs_recompile = true` (`"voice_mode_changed"`), syncs draft dialogue mode + turbo advisory + `renderKcDraft()`.<br>- `unlinkClipVoicesForSilentClipJS`: clears `r.voice_id = null; r.speaking = false;` on all person refs in `clip.references`, sets `clip.voice_mode = (clip.voice_references && clip.voice_references.length) ? "legacy_timbre" : "native"`, `clip.voice_swap = null`, `clip._serverMissingDialogueError = null`, marks `needs_recompile = true` (`"voice_binding_changed"`), syncs + `renderKcDraft()`. |
| `renderKcDraft()` (`L18310-18755`) | Add 3 lightweight clip-card elements & wire live in-place updates without losing `sitInp` focus: (1) `[data-clip-voice-mode-explain="<idx>"]` directly below `voiceBar`; (2) `[data-clip-voice-ref-advisory="<idx>"]` non-blocking hygiene strip (populated from `clip.voice_swap.voice_ref_advisories` or `kcState.voices` lookup); (3) `[data-empty-dialogue-voice-swap-warn="<idx>"]` warning banner with 1-click **Switch to Precision Override** (`data-action="switch-clip-empty-dialogue-precision-override"`) and **Mute / Unlink Voice** (`data-action="unlink-clip-voice-for-silent-clip"`) right below `sitWrap`. | - Inside `syncClipRecompileUiInPlace()` (invoked on every `sitInp` `input` event): clears `clip._serverMissingDialogueError = null` on edit, evaluates `isClipMissingVoiceSwapDialogueJS(clip, effClipVoiceMode, clipVsAnalysis)`, toggles `.show` on the clip's empty-dialogue warning banner, sets `recompileBtn.disabled = missingDial` (with explanatory `title`), updates `guards` + `refreshKcDraftHealthBadge()` + `updateKcApproveBar()`.<br>- Zero DOM teardown of `sitInp`, preserving cursor and selection on every keystroke.<br>- Keeps `details[data-clip-dialogue-editor]` and `details[data-legacy-timbre-disclosure]` 100% absent on Voice Swap clip cards (FS-046 §5.1). |
| `getDraftBlockingIssuesJS()` (`L11350-11385`) | Add `emptyDialogueClipIndices` check using `isClipMissingVoiceSwapDialogueJS(c, vm, vsa)` so Publish/Batch/Colab cannot slip through if a clip has an active empty-dialogue guard or server 400 error. | Preserves existing `staleClipIndices`, `conflictClipIndices`, `emptyPrecisionIndices`; adds `emptyDialogueClipIndices` with actionable message. |
| `recompileKcClip()` (`L19012-19145`) & `rerollKcClip()` (`L19850-19900`) | Pre-submit check (for `recompileKcClip`) + structured HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` recovery (for both). | On `err.code === "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"`, sets `clip._serverMissingDialogueError = { message: err.message, details: (err.payload && err.payload.details) \|\| {} }`, calls `renderKcDraft()`, and calls `showAlert(..., "error", { actionLabel: "Switch to Precision Override", onAction: () => switchClipToPrecisionOverrideJS(clip) })`. On HTTP 200 success, ensures `clip._serverMissingDialogueError = null`. |

---

### Module M7 — Verification & Regression Test Suites (`tests/`)

#### M7.1 New Suite: `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` (4 Groups)
Reuses the proven `_FakeGCSState`, `_start_fake_gcs_server`, `_StudioClient`, `_launch_playwright_chromium`, and `FilmsLocalServer` architecture from `tests/test_fs046_part2_studio_voice_swap_ui.py` (with `sys.path.insert(0, str(REPO_ROOT))` at top so Anaconda Python never hits site-packages `tests` shadowing):

1. **Group 1 — Static V8 JS Syntax (`node --check`) & HTML/CSS Anchor Verification:**
   - Asserts `_render_studio_html` emits strictly **1** `<script>` block and `node --check` exits `0`.
   - Verifies all new DOM IDs/data-attributes (`#ccVoiceModeExplain`, `#ccVoiceRefAdvisoryStrip`, `#ccEmptyDialogueVoiceSwapWarn`, `#ccEmptyDialSwitchPrecisionBtn`, `#ccEmptyDialUnlinkVoiceBtn`, `#ccSituationLabel`, `data-empty-dialogue-voice-swap-warn`, `data-clip-voice-mode-explain`, `data-clip-voice-ref-advisory`, `data-voice-ref-advisory-badge`) and CSS rules exist cleanly with zero unescaped `{` / `}` f-string artifacts.
2. **Group 2 — Exhaustive Node-vs-Python SSOT Parity (`node -e` vs Part 1 Python):**
   - `hasExplicitSpokenDialogueInputJS` vs `platodoom.channels.has_explicit_spoken_dialogue_input`: runs ALL 12 `false_cases` + ALL 10 `true_cases` (including `ep_20261228134214` exact prompt, contractions/`'90s`, empty `<d>[English]</d>`, curly/single/CJK quotes, colon directives, comma speech, direct speech verbs vs 48-word action tails) -> 100% boolean equality.
   - `resolveEffectiveVisualRetentionJS` vs `platodoom.visual_styles.resolve_effective_visual_retention`: tests `set`, `person`, `prop`, `style`, and pinned `start_frame` across photorealistic + stylized channels, default Auto, manual overrides (`partially_preserved`, `attribute_transfer`, `weak_reference`, `fully_preserved`), and explicit Restyle (`provenance_override: "raw_photo"` / `keep_as_is: false`) -> 100% parity on `locked_marker`, `auto_marker`, and `advisory_code` (specifically confirming `set` -> `"fully_preserved"` + `advisory_code: null`, while raw `prop` -> `"partially_preserved"` and forced `fully_preserved` -> `"RAW_PHOTO_FULLY_PRESERVED_STYLIZED"`).
   - `buildDefaultRetentionExplanationJS` vs `platodoom.visual_styles.build_default_retention_explanation`: asserts zero `"architectur*"` across all 4 markers and both photorealistic/stylized states for `kind="set"`.
   - `resolveRoomAcousticsPresetJS` vs `platodoom.channels.resolve_room_acoustics_preset`: verifies expanded outdoor keywords (`flower field`, `meadow`, `garden`, `mountain`, `open air`, `sky`), indoor `hallway`, default `subtle_room`, and explicit `dry`.
   - `evaluateVoiceRefAdvisoriesJS` vs `platodoom.voice_studio.evaluate_voice_reference_hygiene`: tests `trump` (`5.44s`, `cleanup_applied: false`, `designed_voxcpm2` -> 3 `"warning"` codes), RVC-bound downgrade (`"info"`), exact boundary `6.0s` + `cleanup_applied: true` + `uploaded_recording` (`[]`), missing `cleanup_applied` key (no `VOICE_REF_NOT_CLEANED`), and hydrated pass-through.
3. **Group 3 — Live Loopback HTTP API & Fake GCS Hydration / Enforcement:**
   - Seeds the exact `ep_20261228134214` fixture: stylized channel `red-blue-surrealism`, `refs/people/tiniman_ortho.jpeg`, outdoor set `channels/red-blue-surrealism/sets/IMG_2609.jpg`, short/uncleaned/synthetic voice `trump` (`display_name: "dev homo"`, `duration_sec: 5.44`, `cleanup_applied: false`, `origin: "designed_voxcpm2"`, `ref_text: "Devon is a tremendous friend."`, `default_character_ref: "refs/people/tiniman_ortho.jpeg"`), plus a clean 8.0s voice and a pre-recorded Voice Studio take for Precision Override.
   - Verifies `GET /api/channels/red-blue-surrealism` and `GET /api/voice-studio/voices` return all 3 `voice_ref_advisories` on `trump` (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`) and `[]` on the clean 8.0s voice.
   - Verifies `POST /api/channels/red-blue-surrealism/clips/compile` with action-only `ep_20261228134214` situation returns HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` with `details.has_stored_ref_text == True` and `recommended_actions`.
   - Verifies `POST /api/channels/red-blue-surrealism/clips/compile` with spoken dialogue + forwarded `trump` hygiene fields returns HTTP 200 with non-blocking `voice_ref_advisories` populated (length 3) on both `clip.voice_swap.voice_ref_advisories` and top-level `voice_ref_advisories`.
4. **Group 4 — Live Headless Playwright Chromium E2E (`ep_20261228134214` Full User Journey + 0 Console/Page Errors):**
   - Opens `red-blue-surrealism` in `{Custom Clip Builder}`.
   - Attaches `tiniman_ortho.jpeg` (`trump` auto-binds) and outdoor set `IMG_2609.jpg`:
     1. Asserts plain-English Voice-Swap vs. Precision-Override distinction is visible in `#ccVoiceModeExplain` (mentions timbre-only / typed words / ignores voice sample's original words / Precision Override for exact pre-recorded audio) while Dialogue Track, `#ccPrecisionOverridePanel`, `#ccLegacyTimbreDisclosure`, and legacy `<Audio>` Voices tab remain hidden.
     2. Asserts attached `set` chip (`IMG_2609.jpg`) defaults to **`Auto · Full`** (`fully_preserved`) with `0` false `#ccRetentionAdvisoryStrip`, and manual override to `partially_preserved` -> `attribute_transfer` -> `auto` works cleanly.
     3. Asserts short/uncleaned/synthetic voice-ref advisory badge (`[data-voice-ref-advisory-badge="trump"]`) appears on the character chip AND `#ccVoiceRefAdvisoryStrip` is visible with all 3 codes (`VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, `VOICE_REF_SYNTHETIC_ORIGIN`), strictly non-blocking.
     4. Types the exact `ep_20261228134214` action-only situation (`"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`): asserts `#ccEmptyDialogueVoiceSwapWarn` becomes visible, `#ccCompileAddBtn` is disabled, and clicking 1-click `#ccEmptyDialSwitchPrecisionBtn` switches cleanly to Precision Override (hiding empty-dialogue banner, revealing `#ccPrecisionOverridePanel`, showing `#kcPrecisionOverrideTurboAdvisory`).
     5. Unchecks `#ccPrecisionOverrideCheck` (returning to Voice Swap), verifies empty-dialogue warning returns while situation is still action-only; then tests 1-click `#ccEmptyDialUnlinkVoiceBtn` (switches to `native`, hides warning, enables Compile), re-binds `trump` on chip, and types spoken dialogue (`'<Subject 1> emerges from behind the green tube in the flower field and yells, "Tremendous flower field!"'`): asserts `#ccEmptyDialogueVoiceSwapWarn` disappears, `#ccCompileAddBtn` is enabled EVEN WITH the non-blocking `trump` hygiene badge active!
     6. Compiles Clip #1 (Verbatim): verifies clip card shows `Voice Swap · Auto Timing`, `[data-clip-voice-mode-explain="1"]`, `[data-voice-ref-advisory-badge="trump"]`, `[data-clip-voice-ref-advisory="1"]`, `Auto · Full` on `IMG_2609.jpg`, and NO heavy Dialogue Track / Legacy Timbre disclosures.
     7. Edits compiled clip's `textarea[data-clip-situation-input="1"]` to action-only text: verifies `[data-empty-dialogue-voice-swap-warn="1"]` appears live without losing focus, `Re-Compile Clip` is disabled, publish/batch buttons are disabled, and clicking clip card's 1-click `Switch to Precision Override` reveals `details[data-clip-dialogue-editor="1"]` and hides the empty-dialogue warning!
     8. Switches to Voice Studio workspace (`#wsTabVoiceStudio`) and Reference Library (`#wsTabRefs`) and asserts non-blocking voice-ref hygiene badge renders on `trump` (`dev homo`).
     9. Asserts `console_errors == []` and `page_errors == []`.
   - **Stage 3 Live `playwright` MCP Inspection:** In addition to the automated Playwright pytest E2E, `architecture-implementer` launches a local `FilmsLocalServer` instance and inspects the live rendered Studio DOM, console messages, and visual layout via `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, `browser_console_messages`) to verify visual ergonomics, decluttering, and zero console errors.

#### M7.2 Legacy Regression Suite Updates (Exact Lines)
| Test File | Exact Stale Line(s) | Exact Required Update |
|---|---|---|
| `tests/test_fs046_part2_studio_voice_swap_ui.py` | `L690-691` | Update `setAutoStylized["locked_marker"]` assertion -> `"fully_preserved"`, `setManualFullStylized["advisory_code"]` -> `None`, and add a raw `prop` case asserting `locked_marker == "partially_preserved"` (auto) and `advisory_code == "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` (manual `fully_preserved`). |
| `tests/test_fs046_part2_studio_voice_swap_ui.py` | `L911` | Update Voice-Swap `/reroll-clip` situation `"Updated rooftop speech for clean re-compile!"` -> `'<Subject 1> yells, "Updated rooftop speech for clean re-compile!"'`. |
| `tests/test_fs038_part1_compiler_and_studio.py` | `L1180` | Update `rawKeepRef` from `kind: 'set'` to `kind: 'prop'` (matching Part 1's Python test update at `L1058`), keeping `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` coverage on raw props while verifying sets do not false-warn. |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | `L1781` | Update single-speaker Voice-Swap situation `"<Subject 1> and <Subject 2> brace behind the neon barricade."` -> `'<Subject 1> and <Subject 2> brace behind the neon barricade as <Subject 1> yells, "Hold the line!"'`. |
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | `L133` | Remove retired `r34l1sm ` trigger token from `_make_valid_ref2va_prompt` (`f"{prefix} <Subject 1> moves through the rain-slick plaza."`) so 105-clip publish/reroll/enqueue passes under zero-LoRA default. |

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module Dependency Graph

```mermaid
flowchart LR
    M1["M1: Python _enrich_voice_studio_voice<br/>(platodoom/films.py)"]
    M2["M2: JS Retention & Acoustics SSOT<br/>(platodoom/films.py)"]
    M3["M3: JS Dialogue & Hygiene SSOT<br/>(platodoom/films.py)"]
    M4["M4: Studio HTML & CSS Anchors<br/>(platodoom/films.py)"]
    M5["M5: Composer & Library Wiring<br/>(platodoom/films.py)"]
    M6["M6: Clip Card, Re-Compile & Recovery<br/>(platodoom/films.py)"]
    V1["V1: V8 Syntax Check (node --check)"]
    M7A["M7A: Update Legacy Tests<br/>(fs046_p2, fs038_p1, fs043_p3, fs042_p2)"]
    M7B["M7B: Create New Suite<br/>(test_fs047_part2_studio_dialogue_clarity_ui.py)"]
    V2["V2: Full Pytest + Headless Playwright Suite"]
    V3["V3: Live Playwright MCP Visual & Console Audit"]

    M3 --> M5
    M4 --> M5
    M2 --> M5
    M3 --> M6
    M4 --> M6
    M2 --> M6
    M1 --> V1
    M5 --> V1
    M6 --> V1
    V1 --> M7A
    V1 --> M7B
    M7A --> V2
    M7B --> V2
    V2 --> V3
```

### 4.2 Stage 3 Execution DAG (Strict Sequential vs. Parallel Path Separation)

Because `platodoom/films.py` is a single 34,398-line file owned exclusively by `architecture-implementer`, edits inside `platodoom/films.py` are strictly ordered by dependency while independent test-file updates and final verification checks parallelize cleanly.

| Phase | Mode | Tasks & Exact Commands / Targets | Exit Gate (`{correct required outputs}`) |
|---|---|---|---|
| **Phase 1 — Foundation SSOT & Enrichment (`platodoom/films.py`)** | **Sequential** (single file, batched edits in one/two `edit_file` calls) | 1. **M1:** Update `_enrich_voice_studio_voice` (`L28551-28576`) to preserve or backfill `voice_ref_advisories` (`0` GCS calls).<br>2. **M2:** Fix `resolveEffectiveVisualRetentionJS`, `buildDefaultRetentionExplanationJS`, `OUTDOOR_SCENE_ACOUSTICS_RE_JS`, `L18622` operator-only `clip.situation \|\| ""`, and stylized `pBtn` tooltips.<br>3. **M3:** Add `hasExplicitSpokenDialogueInputJS` (+ 8 regex/set constants), `evaluateVoiceRefAdvisoriesJS`, `formatVoiceRefAdvisoryShortLabelJS`, `formatVoiceModeExplanationJS`, `isClipMissingVoiceSwapDialogueJS`, and extend `buildVoiceSwapPayloadFromBindingJS`.<br>4. **M4:** Add CSS rules (`.kc-voice-mode-explain`, `.kc-empty-dialogue-warn-banner`, `.kc-voice-ref-advisory-badge`, `.kc-voice-ref-advisory-strip`) and Composer HTML anchors (`#ccVoiceModeExplain`, `#ccVoiceRefAdvisoryStrip`, `#ccSituationLabel`, `#ccEmptyDialogueVoiceSwapWarn` + 1-click buttons). | All pure helpers and DOM/CSS anchors in place with valid Python f-string `{{}}` and `\\` escaping. |
| **Phase 2 — Interactive UI & Recovery Wiring (`platodoom/films.py`)** | **Sequential** (depends on Phase 1 anchors & SSOT helpers) | 1. **M5:** Wire `createInlineCharVoiceBadgeJS` advisory badge, `switchComposerToPrecisionOverrideJS`, `unlinkComposerVoicesForSilentClipJS`, `renderCustomClipComposer`, `compileAndAddCustomClip` (client guard + HTTP 400 recovery), `#ccSituationInput` / button listeners, `renderVocVoicesList`, and Reference Library voice card badges.<br>2. **M6:** Wire `switchClipToPrecisionOverrideJS`, `unlinkClipVoicesForSilentClipJS`, `renderKcDraft` (`[data-clip-voice-mode-explain]`, `[data-clip-voice-ref-advisory]`, `[data-empty-dialogue-voice-swap-warn]` live inside `syncClipRecompileUiInPlace`), `getDraftBlockingIssuesJS`, `recompileKcClip`, and `rerollKcClip` HTTP 400 recovery. | Complete UI integration across Composer, Clip Cards, Voice Studio, and Reference Library. |
| **Phase 3 — Fail-Fast Syntax & Import Gate** | **Sequential Gate** (blocks Phase 4 until exit 0) | Run Python compile + embedded JS extraction + `node --check`:<br>`/opt/anaconda3/bin/python3 -c "import re, subprocess, tempfile; from platodoom.films import _render_studio_html; h = _render_studio_html('tok', 8765); scripts = re.findall(r'<script[^>]*>([\s\S]*?)</script>', h, re.I); assert len(scripts) == 1, len(scripts); f = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False); f.write(scripts[0]); f.close(); subprocess.run(['node', '--check', f.name], check=True); print('V8_OK', len(scripts[0]))"` | Strictly `1` `<script>` block; `node --check` exits `0`; `platodoom.films` imports cleanly. |
| **Phase 4 — Test Authoring & Legacy Remediation** | **Parallel** (5 independent files under `tests/`, zero overlap) | Execute in parallel:<br>- **Track 4A:** Create `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` (Groups 1–4).<br>- **Track 4B:** Update `tests/test_fs046_part2_studio_voice_swap_ui.py` (`L690-691`, `L911`).<br>- **Track 4C:** Update `tests/test_fs038_part1_compiler_and_studio.py` (`L1180`).<br>- **Track 4D:** Update `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (`L1781`).<br>- **Track 4E:** Update `tests/test_fs042_part2_custom_clip_builder_ui.py` (`L133`). | All 5 test files syntactically valid and aligned with Part 1 + Part 2 contracts. |
| **Phase 5 — Automated Full Regression & Headless Playwright Verification** | **Parallel Sub-Suites** (or single batched pytest command) | Execute with Anaconda Python + Playwright (note: use `PYTHONPATH=.` or `sys.path.insert(0, REPO_ROOT)` to prevent Anaconda site-packages `tests` shadowing):<br>1. `/opt/anaconda3/bin/pytest tests/test_fs047_part2_studio_dialogue_clarity_ui.py tests/test_fs046_part2_studio_voice_swap_ui.py tests/test_fs042_part2_custom_clip_builder_ui.py tests/test_fs043_part3_studio_dialogue_bridge_ui.py tests/test_batch_architecture_and_ui.py tests/test_fs038_part1_compiler_and_studio.py -v`<br>2. `/opt/homebrew/bin/python3 -m unittest tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py tests/test_fs030_visual_retention_controls.py` (confirms zero regression against Part 1 & FS-030). | **100% pass rate** (`0` failures, `0` skips on Playwright tests, `0` browser console/page errors). |
| **Phase 6 — Live `playwright` MCP Visual & Runtime Inspection + Clean Diff Audit** | **Sequential** (final runtime-reality sign-off) | 1. Boot a temporary local `FilmsLocalServer` backed by the seeded `ep_20261228134214` fake GCS state, drive it with `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, `browser_console_messages`), verify: (a) plain-English Voice-Swap vs Precision-Override copy visible while decluttered panels stay hidden; (b) `IMG_2609.jpg` set shows `Auto · Full`; (c) `trump` (`5.44s`, uncleaned, synthetic) displays non-blocking hygiene badge; (d) action-only situation surfaces empty-dialogue warning banner + working 1-click Precision Override switch; (e) `0` console errors. Shut down temporary server cleanly.<br>2. Run `git diff --name-only` to verify ONLY Part 2 allowed files (`platodoom/films.py` + Part 2 test files) were touched — ZERO edits to Part 1/Part 3/out-of-scope files. | Live visual & DOM sign-off confirmed; `git diff --name-only` strictly within Part 2 partition. |

---

## 5. Verification Checklist & `{sufficient}` Acceptance Criteria

Implementation is `{sufficient}` ONLY when every item below is empirically verified against live runtime execution:

- [ ] **V8 Syntax & Single Script Invariant:** `_render_studio_html` emits strictly 1 `<script>` block passing `node --check` with exit code `0`.
- [ ] **Plain-English Mode Clarity (`ERR-05`, `FM-05`):** Both `{Custom Clip Builder}` composer (`#ccVoiceModeExplain`, `#ccSituationLabel`, `#ccSituationInput.placeholder`) and compiled clip cards (`[data-clip-voice-mode-explain]`) unmistakably distinguish **Voice Swap (Default — timbre-only on typed words; ignores voice sample's original `ref_text`)** from **Precision Override (Exact Pre-Recorded Audio locked during MiniMax-H3 rendering; 20-Step Base recommended)** while keeping Dialogue Track & legacy `<Audio 1..3>` hidden by default.
- [ ] **Proactive Empty-Dialogue Warning & 1-Click Recovery (`ERR-03`, `FM-02`):** `hasExplicitSpokenDialogueInputJS` achieves 100% parity with Part 1 across all 22+ positive/negative test cases; action-only text in `voice_swap` mode raises `#ccEmptyDialogueVoiceSwapWarn` / `[data-empty-dialogue-voice-swap-warn]` (strictly below EC-05 priority), disables Compile/Re-Compile, provides working 1-click **Switch to Precision Override** and **Mute / Unlink Voice (Silent Clip)** buttons, clears immediately when spoken dialogue is typed, and recovers cleanly on HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`.
- [ ] **Non-Blocking Voice-Ref Hygiene Advisories (`ERR-04`, `FM-03`):** `evaluateVoiceRefAdvisoriesJS` achieves 100% parity with Part 1 (`< 6.0s`, `cleanup_applied === false`, synthetic origins, RVC `"info"` downgrade); badges appear on character chips, composer/card advisory strips, Voice Studio library, and Reference Library; `buildVoiceSwapPayloadFromBindingJS` forwards metadata so `/clips/compile` hydrates `voice_ref_advisories` end-to-end; compile/publish/enqueue are NEVER blocked.
- [ ] **Default `Auto · Full` Set Retention, Environment-Neutrality & Operator-Only Acoustics (`ERR-04`, `FM-04`):** `resolveEffectiveVisualRetentionJS` defaults `set` chips to `Auto · Full` (`fully_preserved`) with `0` false `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory while honoring manual overrides and Restyle overrides; `buildDefaultRetentionExplanationJS` contains zero `"architectur*"` wording; `OUTDOOR_SCENE_ACOUSTICS_RE_JS` matches all 26 Part 1 outdoor keywords; clip-card acoustics resolution reads only `clip.situation || ""`.
- [ ] **Full Green Suites & Zero Console Errors:** `tests/test_fs047_part2_studio_dialogue_clarity_ui.py`, `tests/test_fs046_part2_studio_voice_swap_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`, `tests/test_batch_architecture_and_ui.py`, `tests/test_fs038_part1_compiler_and_studio.py`, `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py`, and `tests/test_fs030_visual_retention_controls.py` all pass 100% with `0` Playwright console/page errors, plus live `playwright` MCP visual verification.

