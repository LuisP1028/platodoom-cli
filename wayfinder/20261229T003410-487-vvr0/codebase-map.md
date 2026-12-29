# Codebase & Dataflow Map — FS-047 Part 2 of 3 (`platodoom films` Episode Studio UX & Guardrails)

**Run ID:** `20261229T003410-487-vvr0`  
**Branch:** `agent/codebase-mapper-20261229T003410-487-vvr0`  
**Target Spec:** `functional_specification_047.md` (building on `functional_specification_046.md` and merged FS-047 Part 1 commit `813706ca` / `184d2d1e`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Strict Part 2 Scope & Partition Boundaries

Per Blackboard `[seq=#1]` Discovery Scope Override, **FS-047 Part 2 of 3** owns ONLY the local `platodoom films` Episode Studio UI/UX, client-side JS SSOT mirrors, minimal `platodoom/films.py` route/enrichment hooks, and Studio UI/Playwright verification covering:

- **`ERR-03` (UI guard) & `FM-02`:** Live Empty-Dialogue Warning Banner + 1-click Precision-Override switch (plus 1-click mute/unlink voice guidance) in `{Custom Clip Builder}` composer and compiled clip cards, backed by a deterministic JS mirror of Part 1's `has_explicit_spoken_dialogue_input`, plus actionable client recovery on HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` across `/clips/compile` and `/reroll-clip`.
- **`ERR-04` (set lock chip & voice-ref advisory) & `FM-03`:**
  1. Attached `set` chip display and JS retention resolver parity with Part 1 (`set` defaults to **`Auto · Full`** / `fully_preserved` on both photorealistic and stylized channels with **zero** false `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory; environment-neutral JS retention explanations with zero `"architectural"` prose; operator-only room acoustics JS mirror matching Part 1's expanded outdoor keywords).
  2. Non-blocking Short (`< 6.0s`) / Uncleaned (`cleanup_applied=false`) / Synthetic (`designed_voxcpm2`, `designed_qwen3`) Voice-Ref Advisory Badge on character chips, composer/card advisory strips, Voice Studio library cards, and Reference Library voice cards, plus forwarding voice hygiene metadata inside `buildVoiceSwapPayloadFromBindingJS` so Part 1's compile-time `voice_ref_advisories` hydrates end-to-end.
- **`ERR-05` & `FM-05` (UX contract):** Clear plain-English mode distinction between **Voice Swap (Auto Timing)** (timbre-only conversion of spoken words typed in `Clip Situation`, ignoring attached audio's original `ref_text`) and **Precision Override (Exact Pre-Recorded Audio)** (hard audio latent lock *during* MiniMax-H3 rendering; 20-Step Base recommended; no post-render lip-synced audio drop onto freely rendered non-human clips).
- **Live Playwright Verification:** Real `FilmsLocalServer` + fake loopback GCS + `node --check` V8 syntax + Node-vs-Python SSOT parity + headless Chromium Playwright E2E with 0 console/page errors, plus updating legacy tests broken by Part 1/Part 2 contracts.

### Hard Partition Boundary (DO NOT EDIT in Part 2)
- **Part 1 (Already Merged — Read-Only SSOT):** `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`.
- **Part 3 (Deferred to `scan-plan-implement-fs047-part3.mts`):** `platodoom/films_colab.py`, ALL `notebooks/*.ipynb`.
- **Out-of-Scope Subsystems:** `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape, Entry Points & Verified Test Runtime

### Active Application & Test Files Relevant to Part 2
- `platodoom/films.py` (`34,398` lines, `1.68 MB`): Monolithic local HTTP server (`FilmsLocalServer`) + single-file HTML/CSS/JS Studio renderer (`_render_studio_html(csrf_token, port)` starting at `L4308`, emitting strictly **one** `<script>` block verified by `node --check`).
- `platodoom/channels.py` (`14,857` lines): Read-only Part 1 SSOT for spoken-dialogue detection (`has_explicit_spoken_dialogue_input`, `validate_voice_swap_dialogue_present`), set architecture guard (`PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS`, `find_fabricated_set_architecture_terms`), expanded `_OUTDOOR_SCENE_ACOUSTICS_RE`, `validate_clip_voice_swap` (computing `voice_ref_advisories`), `ChannelGCSStore.list_reference_files` (hydrating `voice_ref_advisories` with 0 `head_object` calls), and `ChannelGCSStore.publish_episode_manifest` (returning `voice_ref_advisories`).
- `platodoom/episode_compiler.py`: Read-only Part 1 SSOT for `compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, and `reroll_single_clip` (all enforcing `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` pre-LLM and returning `voice_ref_advisories`).
- `platodoom/visual_styles.py` (`1,278` lines): Read-only Part 1 SSOT for `resolve_effective_clip_provenance` (`L1057-1144`), `resolve_effective_visual_retention` (`L885-942`), and environment-neutral `build_default_retention_explanation` (`L945-1055`).
- `platodoom/voice_studio.py` (`6,187` lines): Read-only Part 1 SSOT for `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC = 6.0`, `SYNTHETIC_VOICE_ORIGINS = ("designed_voxcpm2", "designed_qwen3")`, `evaluate_voice_reference_hygiene` (`L639-733`), `verify_voice_studio_reference_on_gcs` (`L736-888`), and `VoiceStudioGCSStore.list_voices` (`L5941-5973`).
- `tests/test_fs046_part2_studio_voice_swap_ui.py` (`1,232` lines): Proven 4-group Studio UI verification harness (`node --check`, Node-vs-Python SSOT parity, live loopback `FilmsLocalServer` + `_FakeGCSState`, and headless Playwright Chromium E2E).
- `tests/test_fs038_part1_compiler_and_studio.py` (`1,291` lines): Contains a Node JS-mirror test (`L1140-1290`) asserting `resolveEffectiveVisualRetentionJS` behavior.
- `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py` (`1,317` lines): Merged Part 1 verification suite defining exact Part 1 test matrices (`false_cases` / `true_cases`, `ep_20261228134214` repro, hygiene advisories).

### Verified Local Python / Playwright / Node Execution Environment
Empirical probe results on this host:
- **`node`:** `/opt/homebrew/bin/node` (used for `node --check` V8 syntax checks and `node -e` SSOT parity harnesses).
- **Homebrew Python (`/opt/homebrew/bin/python3`, Python 3.14):** Has zero site-packages collision on `tests.*` (`python3 -m unittest tests/test_...` works), but does **NOT** have `playwright` installed (skips Group 4 Playwright tests).
- **Anaconda Python (`/opt/anaconda3/bin/python3`, Python 3.12 + `/opt/anaconda3/bin/pytest` 9.1.1):** **HAS `playwright` installed** (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and runs headless Chromium live E2E cleanly (~7s for full FS-046 Part 2 suite!).
  - **Gotcha discovered:** Anaconda site-packages contains an unrelated `tests` package, so `python3 -m unittest tests.test_...` fails with `ModuleNotFoundError`; invoke via `PYTHONPATH=. /opt/anaconda3/bin/python3 tests/<test_file>.py -v` or `/opt/anaconda3/bin/pytest tests/<test_file>.py -v`.

---

## 3. End-to-End Runtime Dataflow & Storage

### 3.1 Voice Library & Channel Hydration Dataflow (`{GCS Single Source of Truth}` -> Episode Studio)
1. **GCS Storage Layout:**
   - Structured voices: `refs/voices/<voice_id>/master_ref.wav` + `refs/voices/<voice_id>/voice_meta.json` (fields include `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `duration_sec`, `sample_rate`, `cleanup_applied`, `default_character_ref`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `updated_at`).
   - Synthesized dialogue takes (for Precision Override): `voice_studio/jobs/<job_id>/job.json` + `outputs/take_XX.wav`.
   - Channel assets & sets: `channels/<cid>/channel.json`, `channels/<cid>/sets/*`, shared `refs/people/*`, `refs/assets/{props,weapons,vehicles}/*`, `refs/styles/*`, `refs/scenes/*`.
2. **Backend Hydration Routes in `platodoom/films.py`:**
   - `GET /api/channels/<cid>` (`L30550-30638`): Calls `ChannelGCSStore.list_channel_assets(cid)` -> `list_reference_files(..., include_voices=True)` (`platodoom/channels.py:13199-13260`) which ALREADY populates `duration_sec`, `cleanup_applied`, `origin`, `ref_text`, `default_character_ref`, `rvc_model_gcs_path`, and **`voice_ref_advisories`** (computed via `evaluate_voice_reference_hygiene` with 0 `head_object` calls). Then `films.py:30562` maps `_enrich_voice_studio_voice(v)` (`L28551-28576`), which deep-clones all fields (preserving `voice_ref_advisories`) and attaches `preview_url`, `download_url`, `display_label`, `exceeds_legacy_h3_voice_ref_cap`.
   - `GET /api/voice-studio/voices` (`L33589-33606`): Calls `VoiceStudioGCSStore.list_voices()` (`platodoom/voice_studio.py:5941-5973`) -> `list_reference_files(category="voices", include_voices=True)` -> `_enrich_voice_studio_voice(v)`. Also already preserves `voice_ref_advisories`.
   - `GET /api/files` (`L30367-30378`): Calls `ChannelGCSStore.list_reference_files(...)` directly -> includes `voice_ref_advisories` on structured voice items when `include_voices=1`.
3. **Frontend Hydration in `platodoom/films.py`:**
   - `loadKnightcoreChannel(cid)` (`L19267-19276`) stores `kcState.voices = data.voices`, `kcState.people = data.people`, `kcState.sets = data.sets`, `kcState.roomAcousticsPresets = data.room_acoustics_presets`.
   - `loadVoiceStudioVoices()` (`L25836-25845`) stores `vocState.voices = res.voices` and syncs `kcState.voices = vocState.voices.slice()`.

### 3.2 `{Custom Clip Builder}` Compile, Re-Compile, Reroll & Publish Dataflow
1. **Composer Authoring (`#kcCustomClipComposer`, `L7326-7435`):**
   - Operator clicks character/set/asset chips in `#ccRefPickerGrid` -> appended to `kcState.customClip.visualRefs`.
   - For `kind === "person"`, `renderCustomClipComposer()` (`L13517-13525`) auto-binds `vr.voice_id = linkedVoice.voice_id` and `vr.speaking = true` via `resolveDefaultVoiceForCharacterJS(it.object_path)`.
   - `resolveClipVoiceModeJS(...)` (`L11200-11244`) resolves mode:
     - `precisionOverride === true` or `dialogue_track.mode === "voice_studio_locked"` -> `"precision_override"`
     - `voice_swap` present OR any `person` ref with truthy `voice_id` and `speaking !== false` -> `"voice_swap"`
     - `voice_references.length > 0` -> `"legacy_timbre"`
     - otherwise -> `"native"`
   - `analyzeClipVoiceSwapJS(...)` (`L11246-11304`) computes `distinctVoiceIds`, `bindings`, `activeCount`, `conflict` (EC-05 when `>= 2` distinct voices in `voice_swap`), and `primaryBinding`.
   - `buildVoiceSwapPayloadFromBindingJS(binding)` (`L11306-11326`) builds the `voice_swap` object sent to `/clips/compile` and `/reroll-clip`.
2. **Compile & Re-Compile HTTP Roundtrips:**
   - `compileAndAddCustomClip()` (`L13756-13965`) -> `POST /api/channels/<cid>/clips/compile` (`L31018-31111`) -> `compile_single_custom_clip(...)` (`platodoom/episode_compiler.py:5949+`).
   - `recompileKcClip(clipIndex, btnEl)` (`L19012-19144`) -> `POST /api/channels/<cid>/clips/compile` (for `custom_clip_builder` drafts) or `POST /api/channels/<cid>/reroll-clip` (for montage drafts).
   - `rerollKcClip(clipIndex, btnEl)` (`L19850-19898`) -> `POST /api/channels/<cid>/reroll-clip` (`L31470-31607`) -> `reroll_single_clip(...)`.
   - **Error Serialization (`L33710-33711` & `apiFetch` `L9083-9108`):** `FilmsValidationError` (such as `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` or `FABRICATED_SET_ARCHITECTURE_TERM`) returns HTTP 400 JSON `{ok: false, error: code, code, message, details}`, which `apiFetch` throws as `Error` with `err.status`, `err.code`, and `err.payload`.
3. **Publish / Colab Launch / Batch Enqueue:**
   - `POST /api/channels/<cid>/episodes/publish` (`L31610-31622`) -> `ChannelGCSStore.publish_episode_manifest(cid, manifest)` -> returns `{..., voice_ref_advisories: [...]}` (non-blocking).
   - `POST /api/channels/<cid>/colab/launch` and `POST /api/channels/<cid>/batch/enqueue` (`L31955-32037`) / `POST /api/batch/enqueue` (`L32427-32515`) -> enforce `_inspect_episode_voice_and_staleness(..., reject_stale=True)` (`L28661-28710`) and call `publish_episode_manifest`.

---

## 4. Merged Part 1 Contracts to Reuse & Mirror Exactly (Zero Drift)

### 4.1 Spoken-Dialogue Detector (`platodoom/channels.py:290-367`, `3934-4037`)
- **Python SSOT:** `has_explicit_spoken_dialogue_input(text: str) -> bool` and `validate_voice_swap_dialogue_present(operator_text, *, voice_swap=None, clip_index=None) -> None`.
- **6 Detection Rules (O(N), deterministic):**
  1. Non-empty `<d>...</d>` block containing `\w` after stripping leading `[Language]`.
  2. Double/curly/angle/corner-quoted text (`"..."`, `“...”`, `«...»`, `「...」`, `『...』`) with at least one `\w` (after stripping `<d>...</d>` / `<d>` tags).
  3. Standalone single-quoted speech (`(?<!\w)['‘](?!\s|\d{2}s\b)([^'’\n]*?\w[^'’\n]*?)(?<!\s)['’](?!\w)`) whose inner text has `>= 2` `\w` chars or `[.!?]` (avoiding contractions/possessives and `'90s`).
  4. Explicit colon directive (`say|says|...|speak|speaks|spoken|dialogue|line|voiceover|vo` + `[^.\n]{0,48}:\s*(?=\S*\w)`).
  5. Explicit speech verb + comma + spoken clause (excluding `, and|but|then|while|as|before|after`).
  6. Direct speech verb + tail (`says|say|said|yells|...|chants|chant` + `[^.;\n]+`), stripping leading `<Subject N>`/`<Picture N>`/`<Audio N>`/`(S1)` tokens, rejecting if first word is in `_NON_SPEECH_VERB_TAIL_STARTERS` (50 words: prepositions `to/at/in/...`, manner adverbs `softly/quietly/loudly/...`, indefinite pronouns `nothing/something/anything/everything`, conjunctions `and/but/or/while/as/before/after/then`).
- **HTTP 400 Error Contract:** `code = "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE"`, `status_code = 400`, `details = {clip_index, voice_id, voice_mode: "voice_swap", has_stored_ref_text: bool, recommended_actions: ["add_spoken_dialogue_in_situation", "switch_to_precision_override", "mute_or_unlink_voice_for_silent_clip"]}`.
- **Priority Ordering Invariant:** `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (EC-05) MUST fire BEFORE `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (`test_fs047_part1` L339).

### 4.2 Default `fully_preserved` Set Retention & Set-Neutrality (`platodoom/visual_styles.py:885-1144`)
- **Python SSOT:** `resolve_effective_clip_provenance(ref, visual_style)` & `resolve_effective_visual_retention(ref, visual_style)`:
  - `kind == "style"` -> `auto_marker = "attribute_transfer"`.
  - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) -> `auto_marker = "fully_preserved"`.
  - Photorealistic (`!is_stylized`) -> `auto_marker = "fully_preserved"` for ALL non-style kinds (including `set`!).
  - Stylized (`is_stylized`):
    - Explicit `provenance_override == "stylized"` or `keep_as_is == True` -> `"fully_preserved"`.
    - Explicit `provenance_override == "raw_photo"` or `keep_as_is == False` -> `"partially_preserved"` (honors explicit Restyle override on both `person` and `set`).
    - Matched pre-stylized -> `"fully_preserved"`.
    - Default raw/unmatched -> **`"fully_preserved"` for `kind in ("person", "set")`**, `"partially_preserved"` for `prop`/`weapon`/`vehicle`.
  - High-conflict advisory `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`: ONLY fires when `kind not in ("person", "set") and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized")`. **NEVER fires for `set` or `person`!**
- **Environment-Neutral Retention Explanations (`platodoom/visual_styles.py:998-1035`):** Zero `"architectural"` / `"architectur*"` words on `kind == "set"` across all 4 markers.

### 4.3 Operator-Only Room Acoustics (`platodoom/channels.py:240-248`, `4329-4335`)
- **Expanded `_OUTDOOR_SCENE_ACOUSTICS_RE`:** Includes `street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza|field|meadow|flowers?|garden|yard|lawn|hill|mountain|valley|desert|trail|open\s+air|sky`.
- **Operator-Only Text:** `room_acoustics_preset == "auto"` scans ONLY operator-authored `situation` (and `premise`), NEVER compiled `clip.prompt`.

### 4.4 Non-Blocking Voice-Reference Hygiene Advisories (`platodoom/voice_studio.py:275-276`, `639-733`; `platodoom/channels.py:3864-3931`)
- **Constants:** `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC = 6.0`; `SYNTHETIC_VOICE_ORIGINS = ("designed_voxcpm2", "designed_qwen3")`.
- **Codes & Rules (`evaluate_voice_reference_hygiene`):**
  - `VOICE_REF_SHORT_DURATION`: `duration_sec < 6.0` (strictly `< 6.0`, finite positive float).
  - `VOICE_REF_NOT_CLEANED`: `"cleanup_applied" in voice_meta` and `cleanup_applied is False`.
  - `VOICE_REF_SYNTHETIC_ORIGIN`: `origin in ("designed_voxcpm2", "designed_qwen3")`.
  - `severity`: `"info"` if `rvc_model_gcs_path` is non-empty, else `"warning"`.
  - **Strictly non-blocking:** Never raises or disables compile/publish/enqueue.
- **Compile-Time Hydration Hook (`platodoom/channels.py:3895-3918`):** `validate_clip_voice_swap` reads `duration_sec`, `cleanup_applied`, `origin` (or `voice_meta` / `voice_ref_advisories`) directly from the incoming `voice_swap` dict and computes `clip.voice_swap.voice_ref_advisories` and top-level `compile_single_custom_clip()["voice_ref_advisories"]` with zero extra GCS reads.

---

## 5. Detailed Audit of `platodoom/films.py` — Existing Anchors & Verified Gaps

| Gap ID | Spec Mapping | Exact Location(s) in `platodoom/films.py` | Current Broken / Missing Behavior | Required Part 2 Fix |
|---|---|---|---|---|
| **G-01** | `ERR-04` (set chip), `FM-04` | `resolveEffectiveVisualRetentionJS` (`L10843-10885`) | (a) `else if (kind === "set") autoMarker = "partially_preserved"` and stylized fallback force `set` chips to **`Auto · Partial`** instead of **`Auto · Full`** (`fully_preserved`); (b) ignores explicit `provenance_override === "raw_photo"` on `person`/`set` under stylization; (c) `L10870` `kind !== "person"` still emits false `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory for `kind === "set"`. | Align 1:1 with `platodoom/visual_styles.py:885-1144`: `set` defaults to `"fully_preserved"` (`Auto · Full`) on photorealistic & stylized channels; honor explicit `prov.provenance_override === "raw_photo"` -> `"partially_preserved"`; exclude BOTH `"person"` and `"set"` from `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. Also update stylized `pBtn` tooltip (`L13257-13262`, `L14669-14672`) so raw `person`/`set` tooltips don't claim Auto is `partially_preserved`. |
| **G-02** | `ERR-04` (set-neutrality) | `buildDefaultRetentionExplanationJS` (`L10887-10961`) | Lines `L10918`, `L10927`, `L10935`, `L10941` still inject `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"` on `kind === "set"` during in-place retention edits (`updateClipRetentionLineInPlaceJS`). | Sync all 4 `set` clauses verbatim with `platodoom/visual_styles.py:1001-1030` (zero `"architectur*"` words). |
| **G-03** | `ERR-04` (acoustics parity) | `OUTDOOR_SCENE_ACOUSTICS_RE_JS` (`L11180`), `renderKcDraft` acoustics handler (`L18622`) | (a) `OUTDOOR_SCENE_ACOUSTICS_RE_JS` misses Part 1's 14 new outdoor keywords (`field`, `meadow`, `flowers?`, `garden`, `yard`, `lawn`, `hill`, `mountain`, `valley`, `desert`, `trail`, `open\s+air`, `sky`); (b) `L18622` passes `clip.situation \|\| clip.prompt \|\| ""` instead of operator-only `clip.situation \|\| ""`. | Sync regex with `platodoom/channels.py:244-246` and change `L18622` to `resolveRoomAcousticsPresetJS(nextAc, clip.situation \|\| "")`. |
| **G-04** | `ERR-03` (UI guard), `ERR-05`, `FM-02` | Composer HTML (`L7340-7398`), CSS (`L6340-6395`), `renderCustomClipComposer` (`L13339-13605`), `compileAndAddCustomClip` (`L13756-13965`), clip cards (`L18678-18745`), `recompileKcClip` (`L19012-19144`), `rerollKcClip` (`L19850-19898`) | (a) Zero JS spoken-dialogue detector (`hasExplicitSpokenDialogueInputJS`); (b) No Empty-Dialogue Warning Banner in Composer when `effVoiceMode === "voice_swap"` and `ccSituationInput` has no spoken words (only action prose like `ep_20261228134214`); (c) `#ccCompileAddBtn` remains enabled for action-only Voice-Swap input; (d) No 1-click **"Switch to Precision Override"** (or 1-click **"Mute / Unlink Voice"**) button on the empty-dialogue warning banner in composer or compiled clip card; (e) `compileAndAddCustomClip`, `recompileKcClip`, and `rerollKcClip` catch blocks only show plain text alert on `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` without 1-click Precision Override recovery. | Add deterministic `hasExplicitSpokenDialogueInputJS(text)` mirroring Part 1's 6 rules verbatim; add composer banner `#ccEmptyDialogueVoiceSwapWarn` (`data-empty-dialogue-voice-swap-warn="composer"`) + 1-click `#ccEmptyDialSwitchPrecisionBtn` + 1-click unlink/mute option (strictly below EC-05 multi-speaker priority); disable `#ccCompileAddBtn` when Voice Swap lacks spoken dialogue (or if server returns `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`, surface inline recovery + action button); add matching inline empty-dialogue warning + 1-click Precision-Override switch on compiled Voice-Swap clip cards (`[data-empty-dialogue-voice-swap-warn="<clip_index>"]`, live-updated on `sitInp` `input` event). |
| **G-05** | `ERR-05`, `FM-05` (UX clarity) | `#ccVoiceModeBar` (`L7345-7363`), `#ccPrecisionOverrideWrap` (`L7359-7362`), `#ccSituationInput` label/placeholder (`L7389-7396`), clip card `[data-clip-voice-bar]` (`L18588-18677`) | (a) `#ccVoiceModeBar` shows only a terse badge (`Voice Swap · Auto Timing`) and a bare checkbox (`Precision Override (Exact Pre-Recorded Audio)`) with zero explanation that Voice Swap converts **typed words in Clip Situation** and **ignores the attached audio's original words (`ref_text`)**, whereas Precision Override hard-locks an exact pre-recorded Voice Studio take **during** MiniMax-H3 rendering (20-Step Base recommended; post-render overlay on freely rendered non-human video is physically impossible); (b) `#ccSituationInput` placeholder shows an action-only example even while Voice Swap is active. | Add a concise, high-clarity contextual mode explainer line (`#ccVoiceModeExplain` / `[data-clip-voice-mode-explain]`) inside/under `#ccVoiceModeBar` and clip voice bar reflecting active mode (`voice_swap` vs `precision_override` vs `native`), clear tooltip/copy on `#ccPrecisionOverrideWrap`, and dynamic `#ccSituationInput` placeholder + label cue when `effVoiceMode === "voice_swap"` (showing quoted speech example and noting that stored `ref_text` is ignored in Voice Swap mode). |
| **G-06** | `ERR-04` (voice-ref advisory), `FM-03` | `createInlineCharVoiceBadgeJS` (`L11894-11951`), `buildVoiceSwapPayloadFromBindingJS` (`L11306-11326`), `renderCustomClipComposer` (`L13280-13335`), `renderKcDraft` (`L18503-18545`), `renderVocVoicesList` (`L25750-25782`), Reference Library (`L9460-9486`), `_enrich_voice_studio_voice` (`L28551-28576`) | (a) `buildVoiceSwapPayloadFromBindingJS` omits `duration_sec`, `cleanup_applied`, `origin`, and `voice_ref_advisories` from `vDoc`, causing `POST /clips/compile` (`validate_clip_voice_swap`) to receive zero hygiene metadata and return `voice_ref_advisories: []` even for short/uncleaned/synthetic voices like `trump` (`5.44s`, `cleanup_applied: false`, `designed_voxcpm2`); (b) `createInlineCharVoiceBadgeJS` renders no advisory badge for short/uncleaned/synthetic voices on composer or clip card character chips; (c) Composer and clip cards display no non-blocking voice-ref advisory strip/tooltip; (d) `renderVocVoicesList` and Reference Library only show `Cleaned` when `cleanup_applied=true`, showing nothing for `VOICE_REF_SHORT_DURATION`, `VOICE_REF_NOT_CLEANED`, or `VOICE_REF_SYNTHETIC_ORIGIN`; (e) `_enrich_voice_studio_voice` does not backfill `voice_ref_advisories` if a structured voice dict lacks the key. | (1) Forward `duration_sec`, `cleanup_applied`, `origin`, and `voice_ref_advisories` in `buildVoiceSwapPayloadFromBindingJS` (strictly non-blocking; matches Part 1 `channels.py:3895-3918`); (2) Add `evaluateVoiceRefAdvisoriesJS(voiceDoc)` reading hydrated `voiceDoc.voice_ref_advisories` or computing exact Part 1 rules; (3) Render compact non-blocking advisory badge (`.kc-voice-ref-advisory-badge`, `data-voice-ref-advisory-badge="<vid>"`, `data-advisory-severity="warning\|info"`, `data-advisory-codes="..."`) inside `createInlineCharVoiceBadgeJS` (both composer & clip cards) + non-blocking advisory detail strip (`#ccVoiceRefAdvisoryStrip` / `[data-clip-voice-ref-advisory]`); (4) Render non-blocking hygiene badges in `renderVocVoicesList` and Reference Library voice cards; (5) In `_enrich_voice_studio_voice` (`L28551`), preserve existing `voice_ref_advisories` or backfill via `evaluate_voice_reference_hygiene` for structured voices. |

### Callers / Downstream Surfaces Verified Clean (No Extra Changes Needed)
- `GET /api/channels/<cid>` (`L30550-30563`): Already calls `list_channel_assets` -> `list_reference_files(..., include_voices=True)` (Part 1 already attaches `voice_ref_advisories`, `duration_sec`, `cleanup_applied`, `origin`, `ref_text`) -> `_enrich_voice_studio_voice`.
- `GET /api/voice-studio/voices` (`L33589-33606`): Already returns Part 1 `voice_ref_advisories` through `_enrich_voice_studio_voice`.
- `POST /api/channels/<cid>/clips/compile` (`L31018-31111`): Passes `voice_swap`, `voice_mode`, `situation`, `room_acoustics_preset` straight to Part 1 `compile_single_custom_clip` and returns full JSON (`clip`, `voice_ref_advisories`) or HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`.
- `POST /api/channels/<cid>/reroll-clip` (`L31470-31607`): Passes `voice_mode`, `voice_swap`, `situation`, `room_acoustics_preset` to Part 1 `reroll_single_clip`.
- `POST /api/channels/<cid>/episodes/publish` (`L31610-31622`): Already returns Part 1 `voice_ref_advisories` from `publish_episode_manifest`.
- Left-rail `renderKcSets` (`L14686`) & `renderKcCast` (`L14337`) & `renderKcDraft` (`L18481`) & `renderCustomClipComposer` (`L13269`): ALL call `createRetentionModeSelectJS` -> `resolveEffectiveVisualRetentionJS`, so fixing `resolveEffectiveVisualRetentionJS` fixes `Auto · Full` display across **every** set chip in the entire Studio automatically!

---

## 6. Legacy Test Suite Audit (Verified Failing / Stale Assertions)

Running the existing suites against the post-Part-1 tree empirically confirmed TWO legacy test files with assertions that now conflict with FS-047 Part 1 & Part 2:

1. **`tests/test_fs046_part2_studio_voice_swap_ui.py`** (empirically ran under `/opt/anaconda3/bin/python3` — 5/6 passed including live Playwright, 1/6 FAILED immediately):
   - **ALREADY FAILING (`L905-924`, `test_02`):** `POST /api/channels/knightcore/reroll-clip` sends `"voice_mode": "voice_swap"` with `"situation": "Updated rooftop speech for clean re-compile!"` (no quoted speech or speech verb), which Part 1 now properly rejects with HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE`. Fix: update test situation to include explicit spoken dialogue (e.g., `'<Subject 1> says, "Updated rooftop speech for clean re-compile!"'`).
   - **WILL BREAK UPON G-01 FIX (`L690-691`, `TestGroup2NodeVsPythonSSOTParity`):**
     - `self.assertEqual(res["setAutoStylized"]["locked_marker"], "partially_preserved")` -> MUST update to `"fully_preserved"` (matching Part 1 `resolve_effective_visual_retention`!).
     - `self.assertEqual(res["setManualFullStylized"]["advisory_code"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")` -> MUST assert `is None` for `set`, and assert `"RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` on a raw `prop` instead (matching Part 1 `test_fs047_part1` `L539-541`).
   - **Playwright Fixture (`L288-334`, `_seed_fs046_studio_fixture`):** Seeds `dev_homo` (`duration_sec: 3.0`, no `cleanup_applied` key) and `hallway_set.png`. Note that `3.0s < 6.0s` will now surface a non-blocking `VOICE_REF_SHORT_DURATION` advisory badge on `dev_homo` (which MUST remain strictly non-blocking so all existing FS-046 Part 2 Playwright steps continue passing with 0 console errors!).
2. **`tests/test_fs038_part1_compiler_and_studio.py`** (`L1180-1272`):
   - **WILL BREAK UPON G-01 FIX:** `L1180` constructs `rawKeepRef = { ..., kind: 'set', provenance: 'raw_photo', provenance_override: 'stylized', retention_mode: 'auto' }` and `L1271` asserts `self.assertEqual(res["advisoryCode"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")`. Part 1 ALREADY updated the Python half of this exact test (`L1036-1065`) to use `kind="prop"` (`chair.jpg`) because sets no longer trigger `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. Update `L1180` to `kind: 'prop'` (and optionally verify `set` has `advisory_code === null`).
3. **New Verification Suite (`tests/test_fs047_part2_studio_voice_swap_ux.py`):**
   - Reuse the proven `_FakeGCSState` + `_start_fake_gcs_server` + `FilmsLocalServer` + `_StudioClient` + `_launch_playwright_chromium` pattern from `tests/test_fs046_part2_studio_voice_swap_ui.py` to test:
     1. Static V8 `node --check` + single `<script>` block + DOM/CSS anchor assertions.
     2. Exhaustive Node-vs-Python SSOT parity for `hasExplicitSpokenDialogueInputJS` (all Part 1 `false_cases` + `true_cases`), `resolveEffectiveVisualRetentionJS` (sets/people/props/styles across photorealistic & stylized, manual overrides, Restyle override), `buildDefaultRetentionExplanationJS` (zero `"architectur*"`), `resolveRoomAcousticsPresetJS` (expanded outdoor keywords including `flower field`, `meadow`, `sky`), and `evaluateVoiceRefAdvisoriesJS` (short `<6s`, uncleaned `false`, synthetic origin, clean `>=6s`, RVC `"info"` downgrade).
     3. Loopback HTTP API & fake GCS tests verifying `GET /api/channels/<cid>` + `GET /api/voice-studio/voices` voice hygiene hydration, `POST /clips/compile` returning HTTP 400 `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` on action-only `ep_20261228134214` repro, and returning `voice_ref_advisories` when voice metadata is forwarded.
     4. Live Headless Playwright Chromium E2E (`PYTHONPATH=. /opt/anaconda3/bin/python3` / `/opt/anaconda3/bin/pytest`) exercising the exact `ep_20261228134214` scenario (`red-blue-surrealism` stylized channel, `tiniman_ortho.jpeg`, outdoor `IMG_2609.jpg` set showing **`Auto · Full`** with 0 false advisory, short/uncleaned/synthetic `trump` voice showing non-blocking advisory badge, action-only situation triggering Empty-Dialogue Warning Banner + disabled Compile + **1-click Switch to Precision Override** revealing take picker & 20-Step Base advisory, returning to Voice Swap + typing explicit spoken dialogue clearing the banner & compiling cleanly, and editing compiled clip card situation to remove dialogue triggering inline clip warning + 1-click Precision-Override switch — all with **0 console errors and 0 page errors**).

---

## 7. Required Code Edits Summary (Files Allowed to Change in Part 2)

1. **`platodoom/films.py`:**
   - HTML (`_render_studio_html`, `#kcCustomClipComposer` around `L7340-7398`): add `#ccEmptyDialogueVoiceSwapWarn` banner + `#ccEmptyDialSwitchPrecisionBtn` + optional 1-click unlink/mute button, `#ccVoiceModeExplain` UX explainer, `#ccVoiceRefAdvisoryStrip` non-blocking voice-ref hygiene strip, improved `#ccPrecisionOverrideWrap` title/copy.
   - CSS (`_render_studio_html`, around `L6300-6405`): styles for `.kc-voice-mode-explain`, `.kc-empty-dialogue-warn-banner`, `.kc-voice-ref-advisory-badge` (`warning` / `info` variants), and `.kc-voice-ref-advisory-strip`.
   - JS SSOT helpers (`L10843-11330`): fix `resolveEffectiveVisualRetentionJS`, `buildDefaultRetentionExplanationJS`, `OUTDOOR_SCENE_ACOUSTICS_RE_JS`, `buildVoiceSwapPayloadFromBindingJS`; add `hasExplicitSpokenDialogueInputJS` and `evaluateVoiceRefAdvisoriesJS`.
   - JS UI renderers & handlers (`L9460-9486`, `L11894-11951`, `L13250-13605`, `L13756-13965`, `L14665-14675`, `L18503-18745`, `L19012-19144`, `L19850-19898`, `L20070-20110`, `L25750-25782`): wire Voice-Swap vs. Precision-Override UX clarity, empty-dialogue banners + 1-click Precision-Override switch (composer + clip cards + server 400 recovery), non-blocking voice-ref advisory badges/strips, and operator-only `clip.situation || ""` at `L18622`.
   - Python helper (`_enrich_voice_studio_voice`, `L28551-28576`): ensure `voice_ref_advisories` is always populated (preserving existing list or evaluating via `evaluate_voice_reference_hygiene` for structured voices).
2. **`tests/test_fs046_part2_studio_voice_swap_ui.py`:** Update legacy assertions at `L690-691` (`setAutoStylized`, `setManualFullStylized`) and `L911` (explicit spoken dialogue for Voice-Swap `/reroll-clip`).
3. **`tests/test_fs038_part1_compiler_and_studio.py`:** Update legacy JS-mirror assertion at `L1180` (`kind: 'set'` -> `kind: 'prop'`) matching Part 1's Python update at `L1036-1065`.
4. **`tests/test_fs047_part2_studio_voice_swap_ux.py` (new):** Full 4-group FS-047 Part 2 verification suite including live headless Playwright Chromium E2E.
