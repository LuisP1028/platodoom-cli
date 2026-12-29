# Codebase & Dataflow Map — FS-047 Part 1 of 3

**Run ID:** `20261229T000523-902-h5bd`  
**Branch:** `agent/codebase-mapper-20261229T000523-902-h5bd`  
**Target Specification:** `functional_specification_047.md` — **Part 1 of 3 Scope Override** (`ERR-03`, `ERR-04` [compiler / set retention & prompting / room acoustics / voice-ref hygiene], `ERR-05` [backend validation], `R-05`, `FM-02`, `FM-03`, `FM-04`)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Deferred Scopes (STRICTLY DO NOT EDIT IN PART 1):**
- **Part 2 (Studio UI / Local HTTP Server):** `platodoom/films.py` (including JS mirrors `resolveEffectiveVisualRetentionJS`, `resolveRoomAcousticsPresetJS`, `analyzeClipVoiceSwapJS`, and Studio HTTP routes), `tests/test_fs046_part2_studio_voice_swap_ui.py` (noted below for cross-part awareness only).
- **Part 3 (Colab Notebooks & Launchers):** `notebooks/*.ipynb`, `platodoom/films_colab.py`, `platodoom/dialogue_assembler.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`.
- **Out-of-Scope Subsystems:** `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.
- **Hermetic Bundle Invariant:** **ZERO new runtime `.py` files under `platodoom/`**. `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (183 entries) and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` MUST stay in 100% lockstep parity, and cold-import of `platodoom.visual_styles`, `platodoom.dialogue_assembler`, `platodoom.voice_studio` must remain `<= 500 ms` with zero eager ML/DSP imports (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, `google`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Part 1 Runtime Modules (Pure-Stdlib Python, Zero Eager ML/DSP Imports)

| Module | Size / Lines | Responsibility in Part 1 Scope |
|---|---|---|
| `platodoom/visual_styles.py` | 1,278 lines | Visual style presets, reference provenance normalization, **deterministic visual retention resolver** (`resolve_effective_clip_provenance`, `resolve_effective_visual_retention`), default retention explanations (`build_default_retention_explanation`), reference image resolution ceiling (`REF_IMAGE_MAX_EDGE_PX = 1536`, `resolve_ref_image_size`). |
| `platodoom/channels.py` | 14,412 lines | Authoritative schemas, constants (`PROHIBITED_FABRICATED_ANATOMY_PATTERNS`, `ROOM_ACOUSTICS_PRESET_SPECS`, `_HALLWAY_SCENE_ACOUSTICS_RE`, `_OUTDOOR_SCENE_ACOUSTICS_RE`), `resolve_room_acoustics_preset`, `resolve_clip_voice_mode`, `validate_clip_voice_swap`, `resolve_effective_clip_dialogue_mode`, `find_fabricated_anatomy_terms`, `format_ref2va_prompt`, `validate_ref2va_prompt`, `apply_clip_post_compile_edit`, `validate_dialogue_track`, `validate_episode_manifest`, and `ChannelGCSStore` (`_item_from_gcs_ref_meta`, `list_reference_files`, `validate_episode_assets_on_gcs`, `publish_episode_manifest`). |
| `platodoom/episode_compiler.py` | 6,438 lines | `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, `_format_ref_slot_for_llm`, `_build_dialogue_instructions`, `_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`, `_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`, and all 4 public compilation entrypoints: `compile_single_custom_clip`, `compile_episode_prompts`, `compile_verbatim_episode`, `reroll_single_clip`. |
| `platodoom/voice_studio.py` | 6,076 lines | Voice Studio constants (`VALID_VOICE_ORIGINS`, `MIN_VOICE_REF_DURATION_SEC = 3.0`, `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0`, `MAX_VOICE_REF_DURATION_SEC = 30.0`), `resolve_voice_master_ref_gcs_path`, `verify_voice_studio_reference_on_gcs`, `validate_voice_meta`, and `VoiceStudioGCSStore` (`lock_voice_from_job`, `save_structured_voice`, `list_voices`, `get_voice`, `update_voice_meta`, `verify_voice_reference`). |
| `platodoom/bundle.py` + `bin/platodoom.mjs` | 538 lines | Hermetic `RUNTIME_BUNDLE_MANIFEST` (183 entries) checked in lockstep by `test_fs046_part1_neutral_compiler_and_voice_contracts.py:1292` and `test_fs030_visual_retention_controls.py:143`. **No new runtime files allowed.** |

### 1.2 Upstream Entry Points Calling Part 1 Modules (Read-Only Inventory)

| Caller | Location | Invokes | Notes |
|---|---|---|---|
| `FilmsLocalServer` (`POST /api/channels/<cid>/clips/compile`) | `platodoom/films.py:31016-31115` | `resolve_clip_voice_mode`, `compile_single_custom_clip` | Deferred to Part 2. Passes `situation`, `raw_prompt`, `visual_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `room_acoustics_preset`. Returns JSON directly (including any `FilmsValidationError` code/details as HTTP 400). |
| `FilmsLocalServer` (`POST /api/channels/<cid>/episodes/compile`) | `platodoom/films.py:31386-31465` | `compile_episode_prompts`, `publish_episode_manifest` | Deferred to Part 2. |
| `FilmsLocalServer` (`POST /api/channels/<cid>/reroll-clip`) | `platodoom/films.py:31480-31610` | `resolve_clip_voice_mode`, `reroll_single_clip` | Deferred to Part 2. **Important quirk (`films.py:31523-31529`):** copies `body["situation"]` into `target_clip_obj["situation"]`, `body["instruction"]`, and (when `level2_enabled=False`) `body["prompt"]` before calling `reroll_single_clip`. |
| `FilmsLocalServer` (`POST /api/channels/<cid>/episodes/publish`) | `platodoom/films.py:31611-31622` | `ChannelGCSStore.publish_episode_manifest` | Deferred to Part 2. Returns the dict from `publish_episode_manifest` directly (so top-level `voice_ref_advisories` returned by `publish_episode_manifest` passes through cleanly!). |
| `platodoom/gemini_compiler.py` (`compile_website_submission`) | `platodoom/gemini_compiler.py:611, 807` | `compile_single_custom_clip` | Public `+ Create` single-clip website path (`voice_mode="native"` or `legacy_timbre`, never `voice_swap`). Unaffected by `voice_swap` empty-dialogue guard; benefits automatically from `set -> fully_preserved` and neutral set prompting. |
| `platodoom/dialogue_assembler.py` (`ensure_episode_dialogue_tracks_assembled`) | `platodoom/dialogue_assembler.py:1475-1530` | `assemble_clip_dialogue_track` -> `validate_dialogue_track` -> `resolve_room_acoustics_preset` | Deferred to Part 3. Only runs on `precision_override` (`voice_studio_locked`) clips. Line 1504 passes `str(clip.get("situation") or clip.get("prompt") or "")`. |

### 1.3 Reference & Channel Storage Schema (`{GCS Single Source of Truth}`)

- **Visual References:** `refs/people/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/styles/<file>`, `refs/scenes/<file>`, `channels/<cid>/sets/<file>`.
- **Structured Voice Library:** `refs/voices/<voice_id>/master_ref.wav` + `refs/voices/<voice_id>/voice_meta.json` (15 core fields + 2 FS-046 optional fields: `voice_id`, `display_name`, `origin`, `language`, `ref_text`, `design_instruct`, `duration_sec`, `sample_rate`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `created_at`, `updated_at`), plus optional sidecars (`raw_upload.<ext>`, `qwen_prompt_{1b7,0b6}.pt`, `lora/*`, `rvc/*`).
- **Channel Aesthetics:** `channels/<cid>/aesthetics.md` (local template in `channels/knightcore/aesthetics.md`, GCS override per channel in `channels/<cid>/channel.json`).
- **Episode Manifest:** `channels/<cid>/episodes/<episode_id>/episode.json` (normalized and validated by `validate_episode_manifest`, verified by `ChannelGCSStore.validate_episode_assets_on_gcs`, persisted by `ChannelGCSStore.publish_episode_manifest`).

---

## 2. End-to-End Runtime Dataflow & Verified Part 1 Root Causes

Below is the exact runtime trace of `ep_20261228134214` (channel `red-blue-surrealism`, character `refs/people/tiniman_ortho.jpeg`, outdoor flower-field set `channels/red-blue-surrealism/sets/IMG_2609.jpg`, attached Voice Studio voice `trump` / `"dev homo"` from job `voc_20261227_195843_a3963a` with `duration_sec=5.44`, `cleanup_applied=false`, `origin=cloned_recording` / synthetic `voxcpm2` `controllable_clone`, action-only `situation="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`) showing **every exact line where Part 1 defects occurred**:

### 2.1 Root Cause Trace A — ERR-03 & ERR-05 (Unconstrained Dialogue Hallucination Under `voice_swap`)

1. **Voice Mode Inference (`channels.py:3426-3477` `resolve_clip_voice_mode`):** Because `<Subject 1>` (`tiniman_ortho.jpeg`) carries `voice_id="trump"` with `speaking=True`, `resolve_clip_voice_mode` resolves `eff_voice_mode = "voice_swap"`.
2. **Voice Swap Validation (`channels.py:3480-3771` `validate_clip_voice_swap`):** Checks single-speaker conflict (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`) and resolves `voice_swap = {"voice_id": "trump", "master_ref_gcs_path": "refs/voices/trump/master_ref.wav", ..., "ref_text": "..."}`. **Does NOT verify that the operator supplied spoken dialogue.**
3. **Unconditional `dialogue_allowed` Promotion:**
   - `episode_compiler.py:5988` (`compile_single_custom_clip`): `eff_dialogue = "dialogue_allowed" if (bound_voices or clip_dialogue_locked or eff_voice_mode == "voice_swap") else validated_dialogue`
   - `episode_compiler.py:4574` (`compile_episode_prompts`), `episode_compiler.py:4910` (`reroll_single_clip`), `episode_compiler.py:3212` (`_build_clip_ref2va_prompt`), `channels.py:4893` (`resolve_effective_clip_dialogue_mode`): ALL unconditionally force `dialogue_mode = "dialogue_allowed"` whenever `voice_mode == "voice_swap"` or `voice_swap` is present — with **ZERO empty-dialogue check** on `situation` / `premise` / `raw_prompt`!
4. **LLM Prompt Mandates Dialogue Without Banning Fabrication (`episode_compiler.py:1990-2004` `_build_dialogue_instructions`):**
   - Branch 0.5 (`eff_vmode == "voice_swap"`) injects: `VOICE-SWAP MODE ACTIVE ... Pace spoken dialogue naturally for this clip (~22-34 spoken words (2-4 natural lines/exchanges))` for a 10s (`243f`) clip.
   - `voice_swap.ref_text` is never passed to the LLM (by design in `voice_swap`, Voice Studio supplies timbre only), and the prompt lacks a hard prohibition against inventing dialogue lines not authored by the operator.
   - Result on `ep_20261228134214`: LLM fabricated 32 words of Backrooms corridor dialogue (`"Hey, stop right there! I finally found someone! The corridor behind that green tube just folded sideways..."`) to satisfy the `22-34` word pacing target.
5. **Semantic Boundary Failure (ERR-05):** Operator expected the pre-recorded Voice Studio dialogue take (`trump` / `"dev homo"`) to be spoken verbatim (`precision_override`), left `situation` action-only, and received zero backend validation error distinguishing `voice_swap` (timbre-only; write spoken lines in `situation`) from `precision_override` (exact pre-recorded Voice Studio audio via `dialogue_track.mode='voice_studio_locked'`).

### 2.2 Root Cause Trace B — ERR-04 Part (i) (`set` Defaulting to `partially_preserved` & Blind Indoor Corridor Hallucination)

1. **Set Retention Default (`visual_styles.py:1057-1160` `resolve_effective_clip_provenance`):**
   - Line 1103 (photorealistic): `"recommended_marker": "partially_preserved" if kind == "set" else "fully_preserved"`
   - Line 1157 (stylized + raw photo): `"recommended_marker": "fully_preserved" if kind == "person" else "partially_preserved"`
   - Result: `IMG_2609.jpg` (`kind == "set"`) auto-locked to `partially_preserved`, giving the LLM license to *"rebuild surfaces, geometry, and lighting in the target visual style"* (literally instructed by `visual_styles.py:1034` and `channels.py:6159`: *"rebuilt with geometry, surfaces, and lighting native to the active target visual style"*!).
2. **Validator Actively Blocked Auto-Mode `fully_preserved` on Raw Sets (`channels.py:6644-6653` `validate_ref2va_prompt`):**
   - Line 6644: `if is_stylized and kind not in ("style", "person"): if ret_info["provenance"] != "stylized" and marker == "fully_preserved": raise FilmsValidationError("INVALID_REF2VA_SCHEMA", ...)`.
   - Must be updated alongside `visual_styles.py` to `kind not in ("style", "person", "set")` so auto-mode `fully_preserved` on raw sets is valid!
3. **False-Positive High-Conflict Advisory on Raw Sets (`visual_styles.py:920-926` `resolve_effective_visual_retention`):**
   - Line 920: `elif kind != "person" and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized"):` emits `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
   - Once `kind == "set"` defaults to `fully_preserved` in auto mode, leaving `kind != "person"` unchanged would fire `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on **every** auto-mode stylized episode with a set reference! Must exclude `set` (i.e., `kind not in ("person", "set")`, preserving the advisory for raw `prop`/`weapon`/`vehicle` items) just as FS-046 excluded `person`.
4. **Architecture-Biased Set Prompting & Zero Set-Neutrality Guard:**
   - `episode_compiler.py:147-153` (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`): `STRICT APPEARANCE-NEUTRALITY RULE` forbids fabricated human anatomy/wardrobe but says **nothing** about forbidding fabricated indoor architecture (`corridor`, `hallway`, `backrooms`, `fluorescent panels`, `dropped ceiling`, `walls`, `linoleum`, `drywall`, `office ceiling`) over attached `set` references whose pixels the text-only compiler cannot see!
   - `episode_compiler.py:1393-1405` (`_format_ref_slot_for_llm`): formats `raw_k == "set"` as bare `set (location environment)` with zero neutrality warning (unlike `person` at lines 1407-1410).
   - `visual_styles.py:1001, 1012, 1022, 1028` (`build_default_retention_explanation`) and `channels.py:6148, 6152` (`format_ref2va_prompt`): hardcode `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"`, `"architectural context"` on `set` defaults — biasing non-architectural outdoor sets (like flower fields) toward indoor buildings!
   - `channels.py:248-266` (`PROHIBITED_FABRICATED_ANATOMY_PATTERNS`), `channels.py:3774-3835` (`find_fabricated_anatomy_terms`), and `channels.py:6934-6951` (`validate_ref2va_prompt`): only scan the 17 human-anatomy terms and do NOT reject fabricated indoor-architecture terms over attached `set` references when absent from operator `situation`/`premise`.

### 2.3 Root Cause Trace C — ERR-04 Part (ii) & R-05 (Hallucinated `room_acoustics_preset="auto"` Scanning Compiled `prompt_text`)

1. **`compile_single_custom_clip` (`episode_compiler.py:5952-5953`):**
   - `clip_scene_hint = " ".join(p for p in (situation_text, raw_prompt_text) if p)` -> clean at single-clip compile time (`subtle_room` for `ep_20261228134214`).
2. **SMOKING GUN #1 — `validate_episode_manifest` (`channels.py:9544-9559`):**
   ```python
   clip_scene_hint = " ".join(
       part
       for part in (
           str(raw_clip.get("situation") or "").strip(),
           str(manifest.get("premise") or "").strip(),
           prompt_text,  # <--- SCANS LLM-GENERATED PROMPT!
       )
       if part
   )
   clip_acoustics_resolved = resolve_room_acoustics_preset(raw_acoustics, scene_text=clip_scene_hint)
   ```
   When publishing `ep_20261228134214`, `prompt_text` contained the compiler-hallucinated `"sterile backrooms corridor"`, matching `_HALLWAY_SCENE_ACOUSTICS_RE` (`\b(?:hallway|corridor|...)\b`) and **overwriting** `room_acoustics_resolved` from `subtle_room` (`0.10` wet, `0.35s` decay) to `hallway` (`0.15` wet, `0.85s` decay)!
3. **SMOKING GUN #2 — `_validate_and_hydrate_compiled_clips` (`episode_compiler.py:3703-3706`):**
   ```python
   clip_scene_text = " ".join(
       p for p in (c_premise, str(rc.get("situation") or "").strip(), str(rc.get("detailed_description") or rc.get("prompt") or "").strip()) if p
   )
   clip_acoustics_res = resolve_room_acoustics_preset(raw_clip_acoustics, scene_text=clip_scene_text)
   ```
   Concatenates LLM-generated `rc["detailed_description"]` / `rc["prompt"]` into `clip_scene_text` during episode compilation (even when `level2_enabled=True`)!
4. **SMOKING GUN #3 — `apply_clip_post_compile_edit` (`channels.py:3994-3997`):**
   ```python
   ac_res = resolve_room_acoustics_preset(
       updated.get("room_acoustics_preset"),
       scene_text=str(updated.get("situation") or updated.get("prompt") or ""),
   )
   ```
   Falls back to compiled `updated.get("prompt")` when `situation` is absent/empty, AND does not re-resolve `"auto"` when `situation` changes in `patch` without `"room_acoustics_preset"` in `patch`.
5. **Narrow Outdoor Regex (`channels.py:244-247`):**
   `_OUTDOOR_SCENE_ACOUSTICS_RE` only matches `street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza`, missing common outdoor words like `field`, `meadow`, `flower`, `garden`, `sky`, `yard`, `lawn`, `trail`, `mountain`, `hill`, `valley`, `desert`, `open air`.

### 2.4 Root Cause Trace D — ERR-04 Part (iii) & FM-03 (Uncleaned Short Synthetic Voice Reference With Zero Hygiene Advisories)

1. In `ep_20261228134214`, `refs/voices/trump/voice_meta.json` had `duration_sec: 5.44` (`< 6.0s` FS-046 §1.2 `6–10s` target envelope), `cleanup_applied: false`, and originated from synthetic TTS (`voxcpm2` `controllable_clone`).
2. `voice_studio.py:3329-3572` (`validate_voice_meta`) enforces only the hard floor `MIN_VOICE_REF_DURATION_SEC = 3.0`, accepting `5.44s` and `cleanup_applied: false` silently.
3. `voice_studio.py:637-790` (`verify_voice_studio_reference_on_gcs`) ALREADY fetches `refs/voices/<voice_id>/voice_meta.json` into `voice_meta`, and `channels.py:12770-12826` (`_item_from_gcs_ref_meta`) ALREADY hydrates `cleanup_applied`, `duration_sec`, `origin` onto listed voice entries — yet **neither** evaluates or surfaces non-blocking `voice_ref_advisories` when a `voice_swap` reference is `< 6.0s`, `cleanup_applied is False`, or synthetic origin (`designed_voxcpm2` / `designed_qwen3`, or uncleaned synthetic clone)!
4. `channels.py:13626-13680` (`ChannelGCSStore.validate_episode_assets_on_gcs`) already calls `verify_voice_studio_reference_on_gcs` for every `voice_swap` clip during `publish_episode_manifest`, discarding `v_res["voice_meta"]` after verifying existence (`head_object`).

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

Downstream planners and implementers MUST extend these existing single-source-of-truth functions rather than writing duplicate helpers or new runtime `.py` files:

### 3.1 `platodoom/visual_styles.py`
- `resolve_effective_clip_provenance(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]]) -> Dict[str, Any]` (`L1057-1160`)
  - Returns `{provenance, stored_provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`.
  - Current `kind == "set"` branches: `L1103` (photorealistic) and `L1157` (stylized raw photo).
- `resolve_effective_visual_retention(ref: Mapping[str, Any], visual_style: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` (`L887-946`)
  - Returns `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, stored_provenance, provenance_override, already_in_target_style, high_conflict_advisory, advisory_message}`.
  - High-conflict advisory check at `L920`.
- `build_default_retention_explanation(kind: str, marker: str, prov_info: Optional[Mapping[str, Any]] = None, is_stylized: bool = False, *, frame_role: str = "reference") -> str` (`L949-1054`)
  - Set prose lines at `L1001, L1006, L1012, L1022, L1028, L1034, L1045, L1054`.
- `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None) -> str` (`L1224-1278`)
  - Keep `set`-only stylized episodes at `"match"` (preserves L4 VRAM budget and `test_fs046_part1:402`).

### 3.2 `platodoom/channels.py`
- Constants (`L203-266`):
  - `VALID_ROOM_ACOUSTICS_PRESETS = ("auto", "subtle_room", "hallway", "outdoor", "dry")`
  - `ROOM_ACOUSTICS_PRESET_SPECS` (`subtle_room`, `hallway`, `outdoor`, `dry`)
  - `_HALLWAY_SCENE_ACOUSTICS_RE` (`L239-242`) & `_OUTDOOR_SCENE_ACOUSTICS_RE` (`L244-247`)
  - `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` (`L248-266`, 17 tuples — **NOTE:** `test_fs046_part1_neutral_compiler_and_voice_contracts.py:251` explicitly asserts `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`! Keep `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` at length 17 and define a separate dedicated tuple `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` so existing test assertion `L251` never breaks!)
- `resolve_room_acoustics_preset(raw: Any, *, scene_text: str = "") -> Dict[str, Any]` (`L3375-3396`)
  - Returns `{"requested_preset": req, "resolved_preset": ..., "display_label": ..., "wet_mix": ..., "highpass_hz": ..., "hf_rolloff_hz": ..., "decay_sec": ...}`.
- `resolve_clip_voice_mode(clip_or_mode=None, *, visual_references=(), voice_references=(), dialogue_track=None, voice_swap=None) -> str` (`L3426-3477`)
- `validate_clip_voice_swap(raw_voice_swap, *, visual_references, voice_mode, clip_index=None) -> Optional[Dict[str, Any]]` (`L3480-3771`)
  - Enforces `MISSING_VOICE_STUDIO_REFERENCE` and `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (`EC-05`).
- `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=(...)) -> List[Dict[str, str]]` (`L3774-3835`)
  - Model pattern for a companion `find_fabricated_set_architecture_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=(...)) -> List[Dict[str, str]]` (strip `<d>...</d>` first, exempt terms present in `allowed_source_text`, word-bounded regexes, zero substring false positives).
- `apply_clip_post_compile_edit(clip, patch, *, reason="") -> Dict[str, Any]` (`L3963-4048`)
- `resolve_effective_clip_dialogue_mode(clip, *, episode_dialogue_mode="non_verbal_only") -> str` (`L4872-4912`)
- `extract_dialogue_blocks(text: str) -> List[str]` (`L4915-4925`)
- `format_ref2va_prompt(...) -> str` (`L5496-6305`) — set default lines at `L6142-6161`.
- `validate_ref2va_prompt(...) -> Dict[str, str]` (`L6358-6954`) — auto raw-photo stylized check at `L6644-6653`; appearance-neutrality gate at `L6934-6951`.
- `validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None, require_assembled_dialogue=False, reject_stale_clips=False, enforce_appearance_neutrality=False) -> Dict[str, Any]` (`L9044-10075`) — acoustics resolution at `L9544-9574`.
- `ChannelGCSStore._item_from_gcs_ref_meta(...) -> Dict[str, Any]` (`L12700-12833`) — hydrates structured `voice_meta` onto every listed voice item (`L12770-12826`).
- `ChannelGCSStore.validate_episode_assets_on_gcs(self, manifest) -> Dict[str, Any]` (`L13552-13723`) — invokes `verify_voice_studio_reference_on_gcs` at `L13647` & `L13667`.
- `ChannelGCSStore.publish_episode_manifest(self, channel_id, manifest, *, gcs_output_prefix=None) -> Dict[str, Any]` (`L13725-13825`).

### 3.3 `platodoom/episode_compiler.py`
- `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L145-210`)
- `_format_ref_slot_for_llm(slot, r, *, visual_style=None, subject_slot=None) -> str` (`L1315-1420`)
- `_build_dialogue_instructions(dialogue_mode, voice_items=(), *, num_frames=CLIP_NUM_FRAMES, chain_from_previous=False, continuation=None, dialogue_track=None, voice_mode="native", voice_swap=None) -> str` (`L1900-2039`)
- `_build_clip_ref2va_prompt(...) -> Tuple[str, str, str, int, List[Dict[str, Any]]]` (`L3166-3476`)
- `_validate_and_hydrate_compiled_clips(...) -> Dict[str, Any]` (`L3478-3965`)
- `compile_verbatim_episode(request, *, channel_manifest=None, env=None) -> Dict[str, Any]` (`L3969-4251`)
- `compile_episode_prompts(request, *, channel_manifest=None, env=None, agy_runner_fn=None, qwen_client_fn=None, mcp_probe_fn=None) -> Dict[str, Any]` (`L4343-4726`)
- `reroll_single_clip(request, *, channel_manifest=None, env=None, agy_runner_fn=None, qwen_client_fn=None, mcp_probe_fn=None) -> Dict[str, Any]` (`L4729-5550`)
- `compile_single_custom_clip(...) -> Dict[str, Any]` (`L5787-6438`)

### 3.4 `platodoom/voice_studio.py`
- Constants: `VALID_VOICE_ORIGINS` (`L184-189`: `"designed_voxcpm2"`, `"designed_qwen3"`, `"cloned_recording"`, `"lora_trained"`), `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0` (`L274`), `MIN_VOICE_REF_DURATION_SEC = 3.0` (`L299`), `MAX_VOICE_REF_DURATION_SEC = 30.0` (`L300`).
- `resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]` (`L539-634`)
- `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path, *, rvc_model_gcs_path=None, clip_index=None) -> Dict[str, Any]` (`L637-790`)
- `validate_voice_meta(meta, *, require_timestamps=False) -> Dict[str, Any]` (`L3329-3572`)
- `VoiceStudioGCSStore.list_voices(self) -> Dict[str, Any]` (`L5830-5865`) and `VoiceStudioGCSStore.verify_voice_reference(...)` (`L6053-6065`).

---

## 4. Required Code Edits, Additions & Callers (Part 1 Scope Only)

### 4.1 Workstream 1 — Core Compiler Empty-Dialogue Guard under `voice_swap` (`ERR-03`, `ERR-05`, `FM-02`)

1. **Add Pure Shared Helper in `platodoom/channels.py`:**
   - `has_explicit_spoken_dialogue_input(text: str) -> bool` (and optional `validate_voice_swap_dialogue_present(operator_text: str, *, voice_swap: Optional[Mapping[str, Any]] = None, clip_index: Optional[int] = None) -> None`):
     - Returns `True` when `operator_text` contains:
       1. A non-empty `<d>...</d>` tag (`_DIALOGUE_BLOCK_RE`), OR
       2. Quoted speech (`"..."`, `“...”`, or standalone `'...'` containing at least 1 word character, strictly avoiding English contractions/possessives like `he's`, `don't`, `cat's`, `o'clock`), OR
       3. Explicit dialogue-directive phrasing followed by spoken text (e.g., `says:`, `shouts:`, `whispers:`, `asks:`, `replies:`, `yells:`, `dialogue:`, `line:`).
     - Returns `False` on purely physical action prose such as `"<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"` or `"Character greets viewers enthusiastically."`.
     - On `False` under `voice_mode == "voice_swap"`, raises `FilmsValidationError("VOICE_SWAP_MISSING_DIALOGUE", ..., status_code=400, details={...})` containing:
       - `clip_index`, `voice_id`, `has_stored_ref_text` (bool indicating if `voice_swap.get("ref_text")` was non-empty — explicitly calling out ERR-03/ERR-05 that `voice_swap` ignores stored voice-clip words!), and
       - `recommended_actions`: `["add_spoken_dialogue_in_situation", "switch_to_precision_override", "mute_or_unlink_voice_for_silent_clip"]`.
   - **Critical Ordering Constraint:** MUST execute **AFTER** `validate_clip_voice_swap` (so `EC-05` `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` still triggers first when 2+ voices are attached, preserving `test_fs046_part1:588` and `test_fs046_part2:832`) and **BEFORE** any LLM invocation (`0` wasted `agy`/`gemini`/`qwen` calls!).
2. **Wire Across All 4 Entrypoints in `platodoom/episode_compiler.py`:**
   - `compile_single_custom_clip` (`L5946-5960`, after `validate_clip_voice_swap`): guard `clip_scene_hint` (`situation_text` + `raw_prompt_text`) when `eff_voice_mode == "voice_swap"` (covers BOTH LLM and `verbatim=True` paths).
   - `compile_episode_prompts` (`L4522-4549`, per clip after `validate_clip_voice_swap`): guard each clip's scenario text (`clip_seeds[idx-1]["text"]` or `request["clips"][idx-1]["situation"]` or `premise`) when `c_vm_i == "voice_swap"`.
   - `_validate_and_hydrate_compiled_clips` (`L3715-3725`, covering `compile_verbatim_episode` too): when `clip_voice_mode == "voice_swap"` and `not level2_enabled` (verbatim episode), guard operator's `c_premise` / `rc.get("situation")` / `rc.get("detailed_description")` / `rc.get("prompt")`.
   - `reroll_single_clip` (`L4897-4906`, after `validate_clip_voice_swap`): also honor `request.get("situation")` if passed directly; when `target_voice_mode == "voice_swap"`, guard operator text (`request.get("situation")`, `instruction`, `existing_clip.get("situation")`, `request.get("prompt")` if verbatim, `validated_draft.get("premise")`, or `existing_clip.get("prompt")` ONLY when `not level2_enabled` AND no new `situation` replaced it — wait: be careful with `test_fs046_part2:908-923` where `/reroll-clip` passes `situation: "Updated rooftop speech for clean re-compile!"` in verbatim mode; see Section 5 below!).
3. **Tighten LLM Voice-Swap Dialogue Instruction (`episode_compiler.py:1990-2004`, `_build_dialogue_instructions` Branch 0.5):**
   - Explicitly command: *"NEVER invent, fabricate, or pad extra spoken lines beyond the operator's authored dialogue in SITUATION; transcribe the operator's spoken words verbatim inside `<d>[Language] ...</d>` (do not fill word-count targets with unrequested speech)."*

### 4.2 Workstream 2 — Default `fully_preserved` Set Retention & Neutral Set Prompting (`ERR-04`, `FM-04`)

1. **`platodoom/visual_styles.py`:**
   - `resolve_effective_clip_provenance` (`L1103`): change photorealistic `"recommended_marker"` for `kind == "set"` from `"partially_preserved"` to `"fully_preserved"` (all non-style content refs default to `"fully_preserved"`).
   - `resolve_effective_clip_provenance` (`L1157`): change stylized raw-photo default from `"fully_preserved" if kind == "person" else "partially_preserved"` to `"fully_preserved" if kind in ("person", "set") else "partially_preserved"`. (Explicit `provenance_override="raw_photo"` / `keep_as_is=False` and manual `retention_mode="partially_preserved"` remain honored cleanly!)
   - `resolve_effective_visual_retention` (`L920`): change `elif kind != "person" and ...` to `elif kind not in ("person", "set") and ...` so auto-mode raw `set` photos default to `fully_preserved` with `high_conflict_advisory = None` (zero false alarm), while raw `prop`/`weapon`/`vehicle` overrides still emit `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`.
   - `build_default_retention_explanation` (`L1001, L1012, L1022, L1028`): replace `"architectural details"`, `"architectural surfaces"`, `"architectural elements"`, `"architectural framing"` with strictly environment-neutral phrasing (`"spatial layout, ground/sky/surface details, and lighting"`, `"spatial layout, visual elements, and lighting"`, `"spatial layout and framing"`).
2. **`platodoom/channels.py`:**
   - `validate_ref2va_prompt` (`L6644`): change `if is_stylized and kind not in ("style", "person"):` to `if is_stylized and kind not in ("style", "person", "set"):` so auto-mode raw `set` references with `fully_preserved` pass validation on stylized channels!
   - `format_ref2va_prompt` (`L6148, L6152`): remove `"architectural surfaces"` / `"architectural context"` from default set `subject_definitions` lines; use environment-neutral phrasing (`"preserving its full spatial layout, visual elements, surface details, and lighting"` / `"supplying spatial layout and environmental context"`).
   - Add `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` + `find_fabricated_set_architecture_terms(...)` (keeping `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` untouched at exact length 17!). Candidate unrequested fabricated indoor/backrooms terms (exempted whenever explicitly authored in `operator_text` OR inside `<d>...</d>`):
     - e.g. `backrooms`, `fluorescent panels`, `fluorescent lights`, `fluorescent lighting`, `fluorescent hum`, `fluorescent buzz`, `fluorescent`, `dropped ceiling`, `drop ceiling`, `ceiling tiles`, `office ceiling`, `linoleum`, `drywall`, `corridor`, `hallway`, `stairwell`, `sterile corridor`, `sterile hallway`.
     - **CRITICAL GUARD SCOPE:** Only enforce `find_fabricated_set_architecture_terms` inside `validate_ref2va_prompt` (and flat fallback in `validate_episode_manifest`) when `enforce_appearance_neutrality=True` **AND** the clip has at least one attached `set` reference (`any(e["kind"] == "set" for e in layout["entries"])`)! That prevents false positives on clips WITHOUT a set ref (e.g., `test_fs028` / `test_fs046_part1` clips that only attach a `person` ref).
     - Also double-check `test_fs046_part1` (`_make_cat_refs()` includes `living_room.png` as a `set`, and uses `"room"` / `"indoor"` in `_neutral_llm` soundscape `"quiet indoor room tone"` — so do NOT include generic `"room"` or `"indoor"` in the fabricated-corridor list; target specifically fabricated corridor/hallway/backrooms/fluorescent/ceiling/drywall/linoleum architecture!).
3. **`platodoom/episode_compiler.py`:**
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L147-153` & `L195`): extend `STRICT APPEARANCE-NEUTRALITY RULE` with a mandatory **ENVIRONMENT/SET NEUTRALITY** clause: attached `set` references (`<Picture k>`) may depict outdoor fields, nature, beaches, streets, or indoor spaces; never fabricate unrequested indoor architecture (`corridor`, `hallway`, `backrooms`, `fluorescent panels`, `ceiling tiles`, `walls`, `fluorescent hum`) from channel style prose when a `set` reference is attached; rely 100% on `<Picture k>` pixels.
   - `_format_ref_slot_for_llm` (`L1393-1405`): update `raw_k == "set"` formatter to include `[ENVIRONMENT-NEUTRAL — rely 100% on <Picture {slot}> pixels; NEVER fabricate indoor corridors, hallways, fluorescent panels, ceilings, or walls unless explicitly written by the operator]`.

### 4.3 Workstream 3 — Non-Hallucinated `room_acoustics_preset="auto"` Resolution (`ERR-04`, `R-05`, `FM-04`)

Audit of **ALL 7 call sites** of `resolve_room_acoustics_preset` across the codebase:

| # | File & Line | Function | Current `scene_text` Passed | Defect / Required Part 1 Edit |
|---|---|---|---|---|
| 1 | `platodoom/channels.py:9544-9558` | `validate_episode_manifest` | `" ".join(situation, premise, prompt_text)` | **BUG (PRIMARY ROOT CAUSE):** Remove `prompt_text` from `clip_scene_hint`! Scan ONLY operator-authored `raw_clip.get("situation")` and `manifest.get("premise")`. Also pass that clean operator-only `clip_scene_hint` into `validate_dialogue_track(..., scene_text=clip_scene_hint)` at `L9573`! |
| 2 | `platodoom/episode_compiler.py:3703-3706` | `_validate_and_hydrate_compiled_clips` | `" ".join(c_premise, rc.situation, rc.detailed_description/prompt)` | **BUG:** When `level2_enabled=True` (LLM-compiled), do NOT include LLM-generated `rc.get("detailed_description")` or `rc.get("prompt")`! Use ONLY operator-authored `c_premise` and `rc.get("situation")` (include `rc.get("detailed_description")`/`prompt` ONLY when `not level2_enabled` i.e. verbatim operator-written text, and even then only if `situation`/`c_premise` is empty). Pass the same clean `clip_scene_text` to `validate_dialogue_track` at `L3733`. |
| 3 | `platodoom/channels.py:3994-3997` | `apply_clip_post_compile_edit` | `str(updated.get("situation") or updated.get("prompt") or "")` | **BUG:** Never fall back to compiled Ref2VA `updated.get("prompt")` when `situation` is empty (use `str(updated.get("situation") or "")`, or only fall back if `not is_ref2va_prompt(prompt)`). Also re-resolve `room_acoustics_resolved` when `"situation" in patch` and current `room_acoustics_preset == "auto"`. |
| 4 | `platodoom/episode_compiler.py:4903-4906` | `reroll_single_clip` | `" ".join(instruction, existing_clip.situation, validated_draft.premise)` | Clean (operator-only); also include `request.get("situation")` if present. Downstream `validate_episode_manifest` (`L5539`) will stop corrupting it once #1 is fixed. |
| 5 | `platodoom/episode_compiler.py:5952-5953` | `compile_single_custom_clip` | `" ".join(situation_text, raw_prompt_text)` | Clean (operator-only). Note: if `raw_prompt_text` is empty (normal LLM path), scans strictly `situation_text`. |
| 6 | `platodoom/channels.py:4690` | `validate_dialogue_track` | caller's `scene_text` | Clean once callers #1 & #2 pass operator-only text. |
| 7 | `platodoom/dialogue_assembler.py:1504` | `ensure_episode_dialogue_tracks_assembled` | `str(clip.get("situation") or clip.get("prompt") or "")` | **DEFERRED (Part 3 / out-of-scope file)** — document for follow-up; safe whenever `clip["situation"]` is populated. |

Additionally in `platodoom/channels.py:244-247` (`_OUTDOOR_SCENE_ACOUSTICS_RE`) and `resolve_room_acoustics_preset` (`L3375-3396`):
- Expand `_OUTDOOR_SCENE_ACOUSTICS_RE` to cover open-air natural settings (`field`, `meadow`, `flower`, `garden`, `yard`, `lawn`, `hill`, `mountain`, `valley`, `desert`, `open\s+air`, `sky`, `trail`) while preserving all existing matches (`street`, `alley`, `park`, `beach`, `forest`, `outdoor`, `outdoors`, `outside`, `rooftop`, `courtyard`, `plaza`) and ensuring `auto` with no explicit keyword in operator text ALWAYS resolves deterministically to `subtle_room` (`wet_mix=0.10, decay_sec=0.35`), never `hallway` (`0.85s`).
- Preserve exact backward-compatible signature `resolve_room_acoustics_preset(raw: Any, *, scene_text: str = "") -> Dict[str, Any]` (optional extra kwargs like `has_set_ref` must default cleanly if added).

### 4.4 Workstream 4 — Voice-Reference Hygiene Advisories (`ERR-04`, `FM-03`)

1. **Add Pure Shared Helper in `platodoom/voice_studio.py`:**
   - Constant: `RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC: float = 6.0` (matching FS-046 §1.2 `6–10s` cleaned master-reference envelope and `TRANSCRIPT_SANITY_MIN_DURATION_SEC`).
   - Function: `evaluate_voice_reference_hygiene(voice_meta: Optional[Mapping[str, Any]], *, voice_id: Optional[str] = None, rvc_model_gcs_path: Optional[str] = None, clip_index: Optional[int] = None) -> List[Dict[str, Any]]`:
     - Strictly **non-blocking** (never raises!).
     - When `rvc_model_gcs_path` (explicit or from `voice_meta`) is present, zero-shot master-ref warnings can either be skipped or labeled informational since a trained RVC model is bound (verify desired policy in planning; flagging `< 6.0s` / uncleaned on zero-shot refs is the primary ERR-04 case!).
     - Inspects `voice_meta`:
       1. **`VOICE_REF_SHORT_DURATION`**: `duration_sec` is a finite number `< 6.0` (`RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC`) — explains zero-shot voice conversion performs best with a `6–10s` master reference (current: `{duration_sec:.2f}s`).
       2. **`VOICE_REF_NOT_CLEANED`**: `cleanup_applied is False` — recommends running Voice Studio Audio Hygiene (`voice_cleanup`: dereverb + denoise + normalize) on the master voice reference before zero-shot voice swap.
       3. **`VOICE_REF_SYNTHETIC_ORIGIN`** (optional / when `origin in ("designed_voxcpm2", "designed_qwen3")` or uncleaned synthetic take): informs operator that synthetic TTS master references without Audio Hygiene cleanup or `< 6.0s` duration may lower zero-shot conversion likeness.
     - Each advisory item carries structured fields: `{"code": ..., "severity": "warning", "voice_id": ..., "clip_index": ..., "message": ..., "details": {"duration_sec": ..., "cleanup_applied": ..., "origin": ...}}`.
2. **Surface Cleanly Across Storage & Publish Paths (`platodoom/voice_studio.py` & `platodoom/channels.py`):**
   - `verify_voice_studio_reference_on_gcs` (`voice_studio.py:775-790`): compute and attach `"voice_ref_advisories": evaluate_voice_reference_hygiene(voice_meta, voice_id=vid, rvc_model_gcs_path=eff_rvc_path, clip_index=clip_index)` in the returned dict!
   - `ChannelGCSStore._item_from_gcs_ref_meta` (`channels.py:12770-12826`): for structured voices (`structured_voice_id`), attach `"voice_ref_advisories": evaluate_voice_reference_hygiene(vmeta, voice_id=structured_voice_id, rvc_model_gcs_path=vmeta.get("rvc_model_gcs_path"))` onto each voice dict returned by `list_reference_files(include_voices=True)` (which ALSO automatically populates `VoiceStudioGCSStore.list_voices()` and `get_voice()` AND Episode Studio's `/api/channels/<cid>/references`!).
   - `ChannelGCSStore.validate_episode_assets_on_gcs` (`channels.py:13626-13723`): collect all non-blocking `voice_ref_advisories` returned by `verify_voice_studio_reference_on_gcs` for `voice_swap` clips (tagging `clip_index`) and include `"voice_ref_advisories": collected_advisories` in the return dict (`{"ok": True, "verified_count": ..., "assets": ..., "voice_ref_advisories": ...}`).
   - `ChannelGCSStore.publish_episode_manifest` (`channels.py:13805-13825`): include `"voice_ref_advisories": list(verified_assets.get("voice_ref_advisories") or [])` in the return dict (additive key, 100% backward compatible with all existing callers!).
   - Optional compiler-level surfacing (`episode_compiler.py:compile_single_custom_clip`): if the caller passes voice metadata (e.g. `voice_swap` includes optional `duration_sec`/`cleanup_applied`/`origin` metadata or `voice_ref_meta`), surface `"voice_ref_advisories": [...]` on the compile response without requiring GCS I/O during compilation!

---

## 5. Legacy Test Impact Matrix (Exact Files & Line Numbers)

Changing (a) `kind == "set"` default from `partially_preserved` -> `fully_preserved` (with `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` scoped to non-person/non-set raw photos) and (b) enforcing the `voice_swap` empty-dialogue guard directly affects these **exact** existing test assertions:

### 5.1 Part 1 & Core Test Files (Update Cleanly in Part 1)

| Test File | Exact Lines | Legacy Expectation | Required Alignment |
|---|---|---|---|
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L214** (`_neutral_llm`) | Hardcodes `<Subject 3> (appears in [Shot 1]): partially_preserved` for `set` ref (`retention_mode` omitted -> `auto`). | Update `<Subject 3>` mock line to `fully_preserved`. |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L384-392** (`TestGroup2`) | Asserts `resolve_effective_visual_retention(set_ref, ps2)["locked_marker"] == "partially_preserved"` and `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on `set_ref` locked to `fully_preserved`. | Update `set_ref` default assertion to `"fully_preserved"` with `high_conflict_advisory is None`; test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` on a raw `prop` (`cat_tower.png`) locked to `fully_preserved` instead, AND assert manual `set_ref` downgrade to `partially_preserved` works cleanly! |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L511** (`TestGroup3`) | Calls `compile_single_custom_clip` with `cat_with_voice` (`voice_mode="voice_swap"`) and action-only `situation="Character greets viewers enthusiastically."` (no explicit spoken words!). | Update `situation` to include explicit spoken words (e.g. `'Character greets viewers and says, "Welcome back to the studio."'`) AND add dedicated new FS-047 tests proving action-only `situation` under `voice_swap` fails fast with `VOICE_SWAP_MISSING_DIALOGUE`! |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L251** (`TestGroup1`) | Asserts `len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS) == 17`. | **DO NOT modify length of `PROHIBITED_FABRICATED_ANATOMY_PATTERNS`**; add a separate `PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS` constant. |
| `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` | **L1292-1315** (`TestGroup6`) | Enforces exact 183-entry `RUNTIME_BUNDLE_MANIFEST` parity and `<= 500 ms` cold import with zero eager ML/DSP imports. | Must continue passing untouched (**ZERO new runtime `.py` files**). |
| `tests/test_fs030_visual_retention_controls.py` | **L189, L191, L200, L204-209** (`test_02`) | Asserts `kind="set"` auto-locks to `partially_preserved` (both `photo_vs` and `ps2_vs`) and `raw_set_forced` triggers `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`. | Update `set` auto assertions to `fully_preserved` (with `high_conflict_advisory is None`) and test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using a raw `weapon`/`prop` (`sword.png`, `provenance="raw_photo", retention_mode="fully_preserved"`). |
| `tests/test_fs030_visual_retention_controls.py` | **L376-389** (`test_03`) | Uses `kind="set", provenance="raw_photo", retention_mode="auto"` to verify `validate_ref2va_prompt` rejects auto-mode raw photo `fully_preserved` under stylization. | Switch fixture to `kind="prop"` or `kind="weapon"` (`sword.png`, `provenance="raw_photo", retention_mode="auto"`), which still auto-locks to `partially_preserved` under stylization! |
| `tests/test_fs038_part1_compiler_and_studio.py` | **L759, L787** | Hardcodes `<Subject 3>` (`kind="set"`) as auto-locking to `partially_preserved` (L759 expects `fully_preserved` on set to be WRONG; L787 `_dropping_llm` returns `partially_preserved` for set). | Update L759 to use `partially_preserved` as the WRONG marker for `set` (since set now auto-locks to `fully_preserved`) and L787 to `fully_preserved`. |
| `tests/test_fs038_part1_compiler_and_studio.py` | **L1045-1059** | Tests `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using `kind="set"` (`IMG_2608.jpg`). | Update test fixture to raw `prop`/`weapon` (e.g. `kind="prop"`) for `RAW_PHOTO_FULLY_PRESERVED_STYLIZED`, and add assertion that raw `set` auto-locks to `fully_preserved` with `None` advisory (note: `L1173, L1266` test JS in `films.py` — deferred to Part 2!). |
| `tests/test_fs043_part2_dialogue_timeline_and_compiler.py` | **L1322, L1586** | Mock LLM returns `<Subject 3>: partially_preserved` for courtyard `set` ref (`self.refs[2]`, `retention_mode` omitted -> `auto`). | Update `<Subject 3>` mock lines to `fully_preserved`. |
| `tests/test_scenes_sets_unification.py` | **L128** | Hardcoded prompt writes `<Subject 1>: partially_preserved` for `refs/scenes/dyckman.png` (`kind="set"`, `retention_mode` omitted -> `auto`). | Update L128 to `fully_preserved` (or explicitly set `retention_mode="partially_preserved"` on the ref). |

### 5.2 Cross-Part Handoff Awareness (Deferred to Part 2 — DO NOT EDIT `platodoom/films.py` in Part 1!)

- `platodoom/films.py:10843-10875` (`resolveEffectiveVisualRetentionJS`): still has `else if (kind === "set") autoMarker = "partially_preserved";` and `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` for `set`. Part 2 will sync this JS mirror (along with `tests/test_fs046_part2_studio_voice_swap_ui.py:690-691` and `tests/test_fs038_part1_compiler_and_studio.py:1173, 1266`).
- `platodoom/films.py:11187-11200` (`resolveRoomAcousticsPresetJS`): JS mirror of `_OUTDOOR_SCENE_ACOUSTICS_RE` & `resolve_room_acoustics_preset`. Note `tests/test_fs046_part2_studio_voice_swap_ui.py:714-717` compares JS vs Python on `"Two characters chat in a bedroom."`, `"Walking down a concrete hallway."`, `"Standing in a rainy street alley."`, and `"Echoing cathedral"` (dry) — all 4 continue matching 100% identically!
- `tests/test_fs046_part2_studio_voice_swap_ui.py:908-923`: calls `/api/channels/knightcore/reroll-clip` with `voice_mode: "voice_swap"`, `level2_enabled: False` (`verbatim`), and `situation: "Updated rooftop speech for clean re-compile!"` (no quotes / no `<d>`). **Be aware:** `films.py:31523-31529` overwrites `body["prompt"] = sit_str` when `level2_enabled=False`! If Part 1 enforces `VOICE_SWAP_MISSING_DIALOGUE` on verbatim `reroll_single_clip` when `situation` has no quotes/`<d>`, Part 2's `test_fs046_part2:914` will need updating in Part 2 (or should be flagged explicitly to Part 2).
- `platodoom/dialogue_assembler.py:1504` (`ensure_episode_dialogue_tracks_assembled`): still falls back to `clip.get("prompt")` if `clip.get("situation")` is empty. Deferred to Part 3.

---

## 6. Verification Checklist for Downstream Part 1 Implementer

1. **Unit & Integration Suites:**
   - `tests/test_fs046_part1_neutral_compiler_and_voice_contracts.py` (existing + new FS-047 Part 1 tests covering `VOICE_SWAP_MISSING_DIALOGUE`, `set -> fully_preserved`, fabricated indoor corridor/fluorescent rejection over attached `set` refs, non-hallucinated `room_acoustics_preset='auto'` across `validate_episode_manifest` / `_validate_and_hydrate_compiled_clips` / `apply_clip_post_compile_edit`, and `voice_ref_advisories` for `< 6.0s` / `cleanup_applied=False` / synthetic origin).
   - `tests/test_fs030_visual_retention_controls.py`
   - `tests/test_fs038_part1_compiler_and_studio.py` (Python backend tests; note JS harness test at `L1266` depends on `films.py` which is Part 2)
   - `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`
   - `tests/test_scenes_sets_unification.py`
   - `tests/test_fs028_visual_styles_and_zero_lora.py`
   - `tests/test_fs031_per_clip_dialogue_controls.py`
2. **Exact Repro Regression Test (`ep_20261228134214` Mirror):**
   - Channel `red-blue-surrealism` (stylized), `<Subject 1>` = `tiniman_ortho.jpeg` (`voice_id="trump"`), `<Subject 2>` = `IMG_2609.jpg` (`kind="set"`, raw outdoor photo), action-only `situation="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"`:
     1. `compile_single_custom_clip` fails fast BEFORE LLM call with `VOICE_SWAP_MISSING_DIALOGUE` (`0` LLM calls), guiding operator to write spoken lines OR switch to `precision_override` OR mute/unlink voice.
     2. Adding explicit spoken dialogue (e.g. `says, "Tremendous flower field!"`) compiles cleanly: `<Subject 2>` (`IMG_2609.jpg`) locks to `fully_preserved` with zero false advisory; any rogue LLM output injecting `"sterile backrooms corridor"` or `"overhead fluorescent panels"` over the attached `set` ref fails fast; `validate_episode_manifest` resolves `room_acoustics_preset="auto"` to `outdoor` / `subtle_room` (NEVER `hallway`!); and `publish_episode_manifest` surfaces non-blocking `voice_ref_advisories` when `refs/voices/trump/voice_meta.json` has `duration_sec=5.44` (`< 6.0s`) and `cleanup_applied=False`.
3. **Scope & Hygiene Gates:**
   - `git diff --name-only` touches ONLY Part 1 files (`platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, and Part 1 tests).
   - Zero new runtime `.py` files; 183-entry `RUNTIME_BUNDLE_MANIFEST` parity passes; cold import `<= 500 ms` with zero eager third-party imports.
