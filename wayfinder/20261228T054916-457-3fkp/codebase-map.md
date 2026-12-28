# Codebase & Dataflow Map — FS-046 Part 2 of 3 (`platodoom films` Episode Studio Simplified Voice-Swap UI, Opt-In Precision Override, Zero Regex Prompt Surgery, `Needs Re-Compile` State Machine & Per-Episode `8-Step Turbo <-> 20-Step Base` Toggle)

**Run ID:** `20261228T054916-457-3fkp`  
**Target Spec:** `functional_specification_046.md` (§2.2 [manual lock UI], §3.1 #2, §4 #1 & #4, §5.1, §5.2 [UI/JS], §5.3, §6 [EC-01, EC-02, EC-05, EC-06, EC-08, EC-11], §7.1 #2 & #4)  
**Prerequisite Commit Merged on `main`:** `5187d66` (*Merge FS-046 Part 1: Neutral prompt compiler, fully_preserved locks, Voice-Swap schemas, and 800-sample audio alignment*)  
**Authoritative Glossary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape, Entry Points & Strict Part Boundaries

### 1.1 Active Entry Points & Runtime Configuration
- **Local Studio Server & UI Monolith:** `platodoom/films.py` (`32,881` lines)
  - Entry point: `run_films_cli(...)` (L32524) → `ensure_films_server(...)` (L32327) → `FilmsLocalServer` (L27440) serving `127.0.0.1:<port>` with session-cookie + CSRF (`X-Platodoom-CSRF`) + Host/Origin validation.
  - Embedded SPA HTML/CSS/JS renderer: `_render_studio_html(csrf_token: str, port: int) -> str` (L4308–26631; single `<script>` block verified via `node --check`).
  - HTTP API router: `FilmsLocalServer._build_handler_class()` (L28447–32238).
  - Body limits: `MAX_JSON_BODY_BYTES = 256 * 1024`, `MAX_EPISODE_JSON_BODY_BYTES = 16 * 1024 * 1024`.
- **Storage & Configuration Backbone:**
  - Local user config (`0o600`): `~/.platodoom/config.json` (overridable via `PLATODOOM_CONFIG_PATH` / `PLATODOOM_HOME`), storing `films.active_channel_id` and `films.channels.<channel_id>` preferences (`render_profile`, `base_steps`, `dialogue_mode`, `music_mode`, `episode_mode`, `aspect_ratio`, `default_visual_style`, `excluded_*`, `seed_bank`).
  - `{GCS Single Source of Truth}` (`gs://<bucket>/`, GCP project `986841091516`):
    - `refs/people/<file>`, `refs/scenes/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/styles/<file>`, `refs/videos/<file>`
    - `refs/voices/<voice_id>/{master_ref.wav,voice_meta.json,<optional_rvc>.pth|.zip}` (and legacy flat `refs/voices/<file>.<ext>`)
    - `voice_studio/jobs/<job_id>/job.json` + synthesized takes (`outputs/*.wav`)
    - `channels/<channel_id>/channel.json`
    - `channels/<channel_id>/episodes/<episode_id>/episode.json` (+ `dialogue/clip_<NN>/{master_48k.wav,guide_32k.wav}`)
    - `queue/episodes/<batch_job_id>.json` & `queue/swap/<batch_job_id>.json`
    - `feeds/catalog.json`

### 1.2 Strict Part 1 / Part 2 / Part 3 Scope Boundaries
- **IN SCOPE (Part 2 — Edit Targets):**
  - `platodoom/films.py` (Episode Studio `{Custom Clip Builder}` + Clip-List Review HTML/CSS/JS, render-profile controls, character chip voice/retention controls, opt-in Precision Override disclosure, `Needs Re-Compile` state machine, and local HTTP route forwarding).
  - New Part 2 test suite (`tests/test_fs046_part2_*.py`) plus surgical test-expectation alignment where older FS-043/FS-044/FS-038 UI tests explicitly asserted pre-FS-046 regex patching (`sync-dialogue-prompt`), unhidden default `Dialogue Track` panels, or pre-FS-046 `person` `partially_preserved` / `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisories.
- **STRICTLY OUT OF SCOPE (Read-Only / Do NOT Edit):**
  - Part 1 merged contracts: `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`
  - Part 3 deferred Colab engine: `platodoom/films_colab.py`, all `notebooks/*.ipynb`
  - Unrelated subsystems: `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`

---

## 2. End-to-End Current Dataflow & Storage

### 2.1 Channel Load & Render-Profile Resolution
1. Browser enters Channels Studio (`setStudioWorkspace("knightcore")`, L12184) → calls `loadKnightcoreChannel(cid)` (L17930) → `GET /api/channels/<cid>` (L29116).
2. Server calls `ChannelGCSStore.list_channel_assets(cid)` (`platodoom/channels.py` L14270), which returns:
   - `sticky_render_profile` (from `get_channel_preferences` → defaults to `turbo_8step` and `base_steps=20` on fresh workspaces after Part 1!),
   - `render_profiles` (`[turbo_8step, base_20step, base_30step, realism_30step]` via `list_render_profiles()`),
   - `people`, `assets`, `sets`, `styles`, `voices` (enriched via `_enrich_voice_studio_voice` at `films.py` L27241), `music`, `episodes`, `preferences`, `channel_manifest`.
3. **Current Disconnect in `films.py` JS:**
   - `kcState.profileId` initializes to `"realism_30step"` (L11919), `kcState.baseSteps` initializes to `30` (L11942), `normalizeKcProfileId` defaults to `"realism_30step"` (L10973), `normalizeBaseStepsJS` defaults to `30` (L10401), and `#kcProfileGrid` renders `[30-Step Realism LoRA | 8-Step Turbo]` (L6909–6923).
   - `syncVisualStyleAndAutoProfileUI` (L13232–13266) forcibly overrides `base_20step` / `base_30step` back to `realism_30step` whenever the episode is photorealistic (L13250–13252), violating FS-046 §5.3 & EC-07!
   - Switching profile cards calls `POST /api/channels/<cid>/settings` (L29374), which persists to `~/.platodoom/config.json` + GCS `channel.json` (currently with stale `30` fallbacks at L29402 & L29424).

### 2.2 Custom Clip Authoring & Compilation (`{Custom Clip Builder}`)
1. Operator opens Custom Clip Builder (`#kcCustomClipComposer`, L7230–7295; rendered by `renderCustomClipComposer`, L12434–12915).
2. Clicking a `People` chip (L12817–12868):
   - Appends visual ref to `kcState.customClip.visualRefs` with `retention_mode: "auto"`.
   - **Current Legacy Behavior (To Replace):** Lines 12841–12868 look up `resolveDefaultVoiceForCharacterJS(it.object_path)` and **auto-push the voice into legacy `cc.voiceRefs` (`<Audio 1..3>`)**, emitting `cc.ec16Notice` if `duration_sec > 15.0`.
   - Inline chip badge (`createInlineCharVoiceBadgeJS`, L11472) renders `Voice:` `<select class="kc-char-voice-select">`, whose `change` calls `assignVoiceToCharacterInlineJS` (L11417) → `PATCH /api/voice-studio/voices/<voice_id>` updating `default_character_ref` in `voice_meta.json`, **without** stamping `vr.voice_id` onto the clip ref or managing clip-level `voice_mode`.
3. Clicking `Compile & Add Clip` (`compileAndAddCustomClip`, L13070–13230) → `POST /api/channels/<cid>/clips/compile` (`films.py` L29567–29646) → `compile_single_custom_clip(...)` (`episode_compiler.py` L5795).
   - **Current Route Gap:** `films.py` L29608–29645 does **NOT** forward `voice_mode`, `voice_swap`, `room_acoustics_preset`, or `ref_image_max_edge_px` to `compile_single_custom_clip(...)`, nor does it clear `voice_references` when `voice_mode == "voice_swap"`.
   - **Current JS Gap:** `compileAndAddCustomClip` does **NOT** send `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track` (when Precision Override is opted-in pre-compile), or `ref_image_max_edge_px`, and does not capture `ref_image_max_edge_px` onto `kcState.draft`.

### 2.3 Compiled Clip Review, Post-Compile Edits & Regex Prompt Patching (To Replace)
1. Compiled clips render via `renderKcDraft()` (L17097–17924).
2. **Current Cluttered Stacking on Every Clip Card:**
   - Character chip shows `createRetentionModeSelectJS` + `createInlineCharVoiceBadgeJS` (`Voice:`), AND
   - `renderClipDialogueTrackEditorJS` (L16389–17095) unconditionally appends a `<details class="kc-dialogue-track-box" data-clip-dialogue-editor="N">` titled `"Dialogue Track (Voice Studio)"` (with `Start(s)` inputs, `Assemble & Preview Clip Dialogue`, and `Sync Prompt to Dialogue`), AND
   - Lines 17654–17816 append `<details class="kc-legacy-timbre-disclosure" data-legacy-timbre-disclosure="N">` (`"Legacy Timbre Reference (Advanced)"` with `"Attach Voice & Re-Compact"`) on every non-dialogue-locked clip.
3. **Current Post-Compile Regex Prompt Surgery (To Eliminate Permanently):**
   - `syncClipPromptToDialogueTrackJS(clip)` (L11636–11745) strips `<d>...</d>` and splices timestamped cues directly into compiled `clip.prompt` via regexes.
   - Invoked from 9 call sites: `attachTakeToClipDialogueTrackJS` (L11796), reorder up/down/delete/text/language/start-offset handlers in `renderClipDialogueTrackEditorJS` (L16771, L16789, L16804, L16825, L16847, L16865), post-`dialogue/assemble` handler (L17000), and the `"Sync Prompt to Dialogue"` button (`data-action="sync-dialogue-prompt"`, L17039–17045).
   - `Voice Studio` modal `confirmVocSendToClip()` (L25270–25291) calls `attachTakeToClipDialogueTrackJS` → triggers regex surgery instead of opting into `precision_override` and marking `needs_recompile = true`.

### 2.4 Publish, Colab Launch & Cross-Channel Batch Enqueue
1. **Publish to GCS:** `#kcPublishBtn` (L19363) → `POST /api/channels/<cid>/episodes/publish` (L30115) → `ChannelGCSStore.publish_episode_manifest(cid, manifest_obj)` (`channels.py` L13726).
   - Part 1 ALREADY enforces `validate_episode_manifest(..., reject_stale_clips=True)` (`CLIP_NEEDS_RECOMPILE`), `validate_clip_voice_swap` (`MULTI_SPEAKER_VOICE_SWAP_CONFLICT`), `ensure_episode_dialogue_tracks_assembled`, and `validate_episode_assets_on_gcs` → `verify_voice_studio_reference_on_gcs` (`MISSING_VOICE_STUDIO_REFERENCE`).
2. **Publish & Open / Auto-Run Colab:** `launchKcColabRun` (L14660) → `POST /api/channels/<cid>/colab/launch` (L30349) → `launch_episode_on_colab` (`films_colab.py` L2323) → `stage_episode_colab_notebook` → `store.publish_episode_manifest` (when `publish_first=True`).
3. **Publish & Add to Batch Queue:** `publishAndEnqueueEpisode` (L26247) → `POST /api/channels/<cid>/batch/enqueue` (L30420) / `POST /api/batch/enqueue` (L30901) → `enqueue_studio_episode_job` (`batch_queue.py` L1408) → `store.publish_episode_manifest`.
   - **Current Route Bug in `films.py` (L30470–30493 & L30957–30980):** Both enqueue routes call raw `resolve_render_profile(...)` + `_align_manifest_for_target_profile(...)` instead of `resolve_effective_render_profile_for_style(...)` — if a caller submits `render_profile="realism_30step"` on a talking episode, raw `resolve_render_profile` leaves `use_realism_lora=True`, `_align_manifest_for_target_profile` injects `r34l1sm`, and `validate_episode_manifest` fails instead of routing talking clips cleanly off Realism LoRA!

---

## 3. Existing Merged FS-046 Part 1 Modules & Functions to Reuse (DO NOT Re-Implement or Modify)

### 3.1 `platodoom/visual_styles.py`
| Export / Function | Location | Exact Contract / Return Shape |
|---|---|---|
| `DEFAULT_BASE_STEPS` | L14 (top constants) | `20` (20-Step Stock Base default) |
| `REF_IMAGE_MAX_EDGE_PX` | L15 (top constants) | `1536` (L4 attention-budget longest-edge cap) |
| `resolve_effective_clip_provenance(ref, visual_style)` | L1073–1140 | Returns `{provenance, stored_provenance, already_in_target_style, style_label, provenance_override, recommended_marker}`. **Key FS-046 change:** `recommended_marker == "fully_preserved"` for `kind == "person"` on BOTH photorealistic AND stylized channels (`"partially_preserved"` for `set` / raw non-person stylized refs, `"attribute_transfer"` for `style`). |
| `resolve_effective_visual_retention(ref, visual_style=None)` | L883–944 | Returns `{kind, retention_mode, locked_marker, auto_marker, is_manual_override, short_label, auto_short_label, provenance, stored_provenance, provenance_override, already_in_target_style, high_conflict_advisory, advisory_message}`. **Key FS-046 change (L918):** `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` advisory only fires when `kind != "person"`. |
| `build_default_retention_explanation(kind, marker, prov_info=None, is_stylized=False, *, frame_role="reference")` | L947–1070 | Strictly appearance-neutral clauses for `kind == "person"` (zero *"person"*, *"hair"*, *"skin"*, *"clothing"*, *"outfit"*, *"wardrobe"*). |
| `validate_ref_image_max_edge_px(raw_val, *, default=1536)` | L1143–1183 | Validates integer in `[1, 1536]`, raises `ValueError` otherwise. |
| `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None)` | L1212–1278 | Returns `"max"` automatically whenever any ref has `kind == "person"`. |

### 3.2 `platodoom/channels.py`
| Export / Function | Location | Exact Contract / Return Shape |
|---|---|---|
| `DEFAULT_RENDER_PROFILE_ID` | L296 | `"turbo_8step"` |
| `RENDER_PROFILE_REGISTRY` | L303–395 | Includes `"turbo_8step"` (`is_default=True`, `display_label="8-Step Turbo (Default)"`, `steps=8`, `sampler="euler"`, `scheduler="simple"`), `"base_20step"` (`display_label="20-Step Base (Max Detail)"`, `quantization="int8_convrot"`, `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`), `"base_30step"`, `"realism_30step"`. |
| `list_render_profiles(channel_kind=None)` | L7200–7213 | Returns `[turbo_8step, base_20step, base_30step, realism_30step]` for Ref2VA. |
| `VALID_CLIP_VOICE_MODES` | L204 | `("voice_swap", "precision_override", "legacy_timbre", "native")` |
| `VALID_ROOM_ACOUSTICS_PRESETS` | L205 | `("auto", "subtle_room", "hallway", "outdoor", "dry")` |
| `ROOM_ACOUSTICS_PRESET_SPECS` | L206–240 | Dict mapping `subtle_room`, `hallway`, `outdoor`, `dry` → `{resolved_preset, display_label, wet_mix, highpass_hz, hf_rolloff_hz, decay_sec}`. |
| `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` | L249–267 | 17 prohibited anatomy/species/wardrobe regexes (`skin rendering`, `index finger`, `the person`, `hairstyle`, `eyebrows`, `clothing`, `wardrobe`, `sneakers`, `fingers`, `outfit`, `woman`, `hands`, `brows`, `hair`, `skin`, `arms`, `man`). |
| `validate_room_acoustics_preset(raw, *, default="auto")` | L3353–3373 | Returns normalized preset string or raises `FilmsValidationError("INVALID_ROOM_ACOUSTICS_PRESET", 400)`. |
| `resolve_room_acoustics_preset(raw, *, scene_text="")` | L3376–3395 | Resolves `"auto"` via hallway/outdoor keywords → `{requested_preset, resolved_preset, display_label, wet_mix, highpass_hz, hf_rolloff_hz, decay_sec}`. |
| `validate_clip_voice_mode(raw, *, allow_none=False, default="native")` | L3398–3423 | Validates against `VALID_CLIP_VOICE_MODES` or raises `INVALID_VOICE_MODE`. |
| `resolve_clip_voice_mode(clip_or_mode=None, *, visual_references=(), voice_references=(), dialogue_track=None, voice_swap=None)` | L3426–3476 | Deterministic precedence: explicit `voice_mode` → `precision_override` (locked `dialogue_track`) → `voice_swap` (explicit `voice_swap` or `person` ref with `voice_id` and `speaking != False`) → `legacy_timbre` (`voice_references`) → `native`. |
| `validate_clip_voice_swap(raw_voice_swap, *, visual_references, voice_mode, clip_index=None)` | L3479–3735 | Raises `MISSING_VOICE_STUDIO_REFERENCE` (400) if 0 voices in `voice_swap` mode; raises `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` (400, details: `{clip_index, voice_ids, recommended_actions}`) if `>= 2` distinct speaking voices (EC-05). Returns normalized `{voice_id, master_ref_gcs_path, character_ref, subject_slot, speaker_tag, language, ref_text, pitch_shift_semitones, rvc_model_gcs_path}`. |
| `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="", sections_to_check=...)` | L3738–3806 | Returns list of `{section, term, matched}` violations (exempts `<d>...</d>` and operator-authored terms). |
| `compute_clip_compile_fingerprint(clip)` | L3809–3906 | 64-char SHA-256 over `{situation, dialogue_mode, voice_mode, voice_swap, dialogue_track[lines], voice_references, references, num_frames, chain_from_previous, style_signature}`. Excludes `prompt`, `seed`, `room_acoustics_preset`, `assembled_*`, `audio_gcs_path`, `gain_db`, `needs_recompile`. |
| `mark_clip_needs_recompile(clip, *, reason="clip_inputs_modified")` | L3909–3918 | Deep-copies clip setting `needs_recompile=True`, `recompile_reason=reason` without touching `prompt`. |
| `apply_clip_post_compile_edit(clip, patch, *, reason="")` | L3936–4019 | Raises `REGEX_PROMPT_SURGERY_FORBIDDEN` if `"prompt" in patch`; updates allowed structured keys, resolves `room_acoustics_preset`, flips `needs_recompile=True` with deterministic reason (`voice_mode_changed`, `spoken_wording_edited`, `dialogue_timing_modified`, `voice_binding_changed`, `clip_duration_changed`, `references_modified`, `dialogue_mode_changed`) when fingerprint changes. |
| `evaluate_clip_recompile_status(clip)` | L4022–4039 | Returns `{needs_recompile, reason, compiled_input_hash, current_input_hash, hash_drifted}`. |
| `resolve_effective_render_profile_for_style(requested_profile=None, *, visual_style=None, steps=None, channel_id=..., env=None, strict=True, has_precision_override=False, has_talking_clips=False)` | L7496–7622 | Keeps `turbo_8step` default everywhere; attaches `precision_override_turbo_advisory=True` & `precision_override_advisory_message` when `turbo_8step` + `has_precision_override=True` (EC-08); disables Realism LoRA on stylized or talking clips; never overrides explicit `base_20step`/`base_30step` back to `realism_30step` or `turbo_8step` (EC-07). |
| `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` | L13580–13724 | Calls `verify_voice_studio_reference_on_gcs` on every `voice_swap` clip and every `dialogue_track` line `voice_id` (EC-06 fail-fast `MISSING_VOICE_STUDIO_REFERENCE`). |
| `ChannelGCSStore.publish_episode_manifest(channel_id, manifest, *, gcs_output_prefix=None)` | L13726–13795 | Enforces `validate_episode_manifest(..., reject_stale_clips=True)` (`CLIP_NEEDS_RECOMPILE`), auto-assembles Precision Override dialogue tracks, verifies GCS assets & Voice Studio refs (`MISSING_VOICE_STUDIO_REFERENCE`), writes `episode.json`. |

### 3.3 `platodoom/episode_compiler.py`
| Function | Location | Relevant FS-046 Part 1 Parameters & Outputs |
|---|---|---|
| `compile_single_custom_clip(...)` | L5795–6438 | Accepts `voice_mode=None`, `voice_swap=None`, `room_acoustics_preset="auto"`, `ref_image_max_edge_px=None`, `dialogue_track=None`. Returns `{ok, clip, visual_style, render_profile, ref_image_size, ref_image_max_edge_px, ...}` where `clip` includes `voice_mode`, `voice_swap`, `room_acoustics_preset`, `room_acoustics_resolved`, `needs_recompile=False`, `recompile_reason=""`, `compiled_input_hash`. |
| `compile_episode_prompts(request, ...)` | L4503–4745 | Accepts `clip_voice_modes`, `clip_voice_swaps`, `clip_room_acoustics_presets`, `ref_image_max_edge_px`; resolves `has_precision_override` & `has_talking_clips`. |
| `reroll_single_clip(request, ...)` | L4748–5600 | Accepts `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track`, `instruction`, `prompt`; automatically relaxes dirty outgoing `needs_recompile=True` target clip during pre-validation; returns refreshed clip with `needs_recompile=False`, `recompile_reason=""`, fresh `compiled_input_hash`. |

### 3.4 `platodoom/dialogue_assembler.py` & `platodoom/voice_studio.py`
- `assemble_clip_dialogue_track(...)` (`dialogue_assembler.py` L1035–1470): Accepts `room_acoustics_preset: str = "auto"` and `scene_text: str = ""`; stamps `audio_vae_crop_input="false"`, `speech_spans`, `speech_token_spans`, `room_acoustics_preset`, `room_acoustics_resolved` onto GCS `guide_32k.wav` custom metadata and returns updated `dialogue_track`.
- `resolve_voice_master_ref_gcs_path(voice_id_or_path)` & `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path, *, rvc_model_gcs_path=None, clip_index=None)` (`voice_studio.py` L540–790): Fail-fast `MISSING_VOICE_STUDIO_REFERENCE` (HTTP 400) verifier.

---

## 4. Required Code Edits, Additions & Callers (FS-046 Part 2 Scope)

All application edits are strictly localized to **`platodoom/films.py`**, plus tests under **`tests/`**.

### 4.1 `platodoom/films.py` — Backend Python Routes (`FilmsLocalServer._build_handler_class`)
1. **`GET /api/channels/<cid>` (L29116–29202):**
   - Include `room_acoustics_presets` (`ROOM_ACOUSTICS_PRESET_SPECS` + `"auto"` metadata) and `valid_voice_modes` (`list(VALID_CLIP_VOICE_MODES)`) in both GCS-ready and non-GCS Ref2VA payloads so Studio JS reads canonical presets cleanly.
2. **`POST /api/channels/<cid>/profile` and `POST /api/channels/<cid>/settings` (L29374–29449):**
   - Replace stale `30` defaults at L29402 (`prefs.get("base_steps", DEFAULT_BASE_STEPS)`) and L29424 (`srp.get("steps", DEFAULT_BASE_STEPS)`).
3. **`POST /api/channels/<cid>/dialogue/assemble` (L29450–29566):**
   - Forward `room_acoustics_preset=str(body.get("room_acoustics_preset") or "auto")` and `scene_text=str(body.get("scene_text") or body.get("situation") or "")` to `assemble_clip_dialogue_track(...)` (L29500–29513).
4. **`POST /api/channels/<cid>/clips/compile` (L29567–29646):**
   - Import `resolve_clip_voice_mode` from `platodoom.channels`.
   - Resolve `req_voice_mode = resolve_clip_voice_mode(body.get("voice_mode"), visual_references=body.get("visual_references") or body.get("references") or [], voice_references=() if req_dt_locked else (body.get("voice_references") or []), dialogue_track=raw_dialogue_track, voice_swap=body.get("voice_swap"))`.
   - Set `eff_voice_refs = [] if (req_dt_locked or req_voice_mode == "voice_swap") else (body.get("voice_references") or [])` and `raw_req_dm = "dialogue_allowed" if (req_dt_locked or req_voice_mode == "voice_swap") else (...)`.
   - Forward `voice_mode=body.get("voice_mode")`, `voice_swap=body.get("voice_swap")`, `room_acoustics_preset=str(body.get("room_acoustics_preset") or "auto")`, `ref_image_max_edge_px=body.get("ref_image_max_edge_px")` to `compile_single_custom_clip(...)`.
   - Note: If GCS is ready and `req_voice_mode == "voice_swap"`, optionally verify the Voice Studio reference exists on GCS (or let publish/enqueue verify — verifying via `verify_voice_studio_reference_on_gcs` before publish/enqueue is already enforced in `publish_episode_manifest`, and pre-checking on compile when GCS is ready gives instant feedback on EC-06 too — ensure unit tests that compile without seeded voice WAVs are checked carefully before deciding whether compile vs publish performs GCS `head_object`!). Specifically: `test_fs046_part1` runs `compile_single_custom_clip` offline without GCS, while `publish_episode_manifest` runs `verify_voice_studio_reference_on_gcs` against GCS; therefore keep GCS `head_object` verification on **publish / colab-launch / batch-enqueue** (matching FS-046 EC-06: *"Fails fast locally before publish/enqueue AND at Colab preflight"*).
5. **`POST /api/channels/<cid>/reroll-clip` (L30004–30114):**
   - Sync `voice_mode`, `voice_swap`, `room_acoustics_preset`, and `situation` from `body` onto `target_clip_obj` when provided.
   - When `target_voice_mode == "voice_swap"`, clear `target_clip_obj["voice_references"] = []`, set `target_clip_obj["dialogue_mode"] = "dialogue_allowed"`, and skip auto-hydrating legacy `voices` from GCS at L30088.
6. **`POST /api/channels/<cid>/colab/launch` (L30349–30396):**
   - Fail fast with `CLIP_NEEDS_RECOMPILE` (HTTP 400) if an inline `episode`/`draft` manifest is supplied containing any clip where `evaluate_clip_recompile_status(c)["needs_recompile"]` is `True` (even when `publish_first=False`, guaranteeing zero stale-clip launch bypass).
7. **`POST /api/channels/<cid>/batch/enqueue` (L30420–30507) and `POST /api/batch/enqueue` (L30901–30993):**
   - Replace raw `resolve_render_profile(...)` at L30471–30493 and L30958–30980 with `resolve_effective_render_profile_for_style(...)` (passing `visual_style=ep_manifest.get("visual_style")`, `has_precision_override=...`, `has_talking_clips=...`) so talking episodes never have `r34l1sm` injected by `_align_manifest_for_target_profile` and `precision_override_turbo_advisory` is preserved cleanly.

### 4.2 `platodoom/films.py` — Studio HTML & CSS (`_render_studio_html`, L4308–9800)
1. **Per-Episode Render Profile Toggle (`#kcProfileGrid`, L6909–6923 & `#kcBaseStepsGroup`, L6990–6996):**
   - Update `#kcProfileGrid` primary two-card toggle to:
     - Card 1 (default `active`): `data-profile="turbo_8step"` — **`8-Step Turbo (Default)`** (`~45s/clip`)
     - Card 2: `data-profile="base_20step"` — **`20-Step Base (Max Detail)`** (`~5.5-6m/clip`)
   - Keep `#kcProfileGrid` and `#kcBaseStepsGroup` IDs intact (required by `test_fs034_studio_declutter_and_previews.py` L492–493); update `#kcBaseStepsGroup` default active button to `data-bsteps="20"` (`20 steps (Default)`).
   - Add a dedicated non-blocking **Precision Override 20-Step Base Advisory Banner** (e.g., `#kcPrecisionOverrideTurboAdvisory` inside `#kcVisualStyleBar` or Episode Studio hero) with plain-English copy recommending **20-Step Base (Max Detail)** for tight hard-locked lip-sync and a 1-click **`Switch to 20-Step Base`** button (`#kcSwitchToBaseFromPrecisionBtn`) (FS-046 §4 #4, EC-08, §7.1 #4).
   - Add CSS active border styling for `.profile-card.active[data-profile="base_20step"]` (around L4729).
2. **Decluttered Custom Clip Composer (`#kcCustomClipComposer`, L7230–7295):**
   - Keep visual picker tabs (`People`, `Assets`, `Sets`, `Styles`) primary; remove/hide the default `Voices` `<Audio 1..3>` picker tab (`data-cctab="voices"`) and `#ccVoiceCapPill` unless the operator explicitly expands the collapsed advanced legacy-timbre disclosure.
   - Add clean, compact controls in `#kcCustomClipComposer`:
     - **Multi-Speaker Voice-Swap Conflict Advisory Strip** (`#ccMultiSpeakerVoiceSwapWarn`) — hidden by default; shown immediately when `>= 2` distinct speaking swapped voices are bound in Voice-Swap mode, offering `1 shot = 1 beat` split guidance + 1-click **`Switch to Precision Override`** button (EC-05).
     - **Room Acoustics Preset Selector** (`#ccRoomAcousticsSelect`: `Auto / Subtle Room` [default `"auto"`], `Subtle Room`, `Hallway / Echo`, `Outdoor`, `Dry`) — shown when Voice Swap or Precision Override is active.
     - **Discreet Opt-In Precision Override Toggle** (`#ccPrecisionOverrideCheck` / `#ccPrecisionOverrideWrap`) — unchecked by default. When checked pre-compile, reveals the clean pre-compile Precision Override Dialogue Track builder (take picker, speaker binding, `Start(s)`, visual timeline fit bar, `Assemble & Preview`) BEFORE compiling the clip (FS-046 §5.1 #2).
     - **Collapsed Legacy Timbre Reference (`<Audio 1..3>`) Disclosure** (`#ccLegacyTimbreDisclosure`) — strictly collapsed by default and hidden whenever Voice Swap or Precision Override is active.
3. **CSS Additions (near L6150–6325):**
   - Styles for `.kc-needs-recompile-badge`, `.kc-recompile-bar`, `.kc-voice-swap-conflict-banner`, `.kc-precision-turbo-advisory`, `.kc-voice-mode-bar`, `.kc-room-acoustics-select`, `.kc-clip-situation-input` (for editable spoken wording / situation on compiled clip cards so operators can cleanly trigger `Needs Re-Compile` → `Re-Compile Clip`).

### 4.3 `platodoom/films.py` — Embedded JS Logic (`_render_studio_html`, L10300–26630)
1. **Render Profile Defaults & Sticky Per-Episode Switching:**
   - `KC_PROFILES` (L10312–10361): update `turbo_8step.name` / `shortLabel` (`"8-Step Turbo (Default)"`), `base_20step.name` / `shortLabel` (`"20-Step Base (Max Detail)"`).
   - `normalizeBaseStepsJS` (L10401): default to `20` (only `30` when explicitly `30`).
   - `normalizeKcProfileId` (L10973): default fallback to `"turbo_8step"` (NOT `"realism_30step"`).
   - `kcState` init (L11919, L11942): `profileId: "turbo_8step"`, `baseSteps: 20`.
   - `loadKnightcoreChannel` (L18054, L18096): fallback `baseSteps` → `20`, `profileId` → `"turbo_8step"`.
   - `syncVisualStyleAndAutoProfileUI` (L13232–13266): **REMOVE** the photorealistic override that flipped `base_20step`/`base_30step` back to `realism_30step` (L13250–13252)! Preserve operator choice of `turbo_8step` OR `base_20step` across both photorealistic and stylized channels (EC-07).
   - `applyKcProfileUI` (L13268–13326): highlight active card cleanly (`turbo_8step` vs `base_20step`), evaluate Precision Override + Turbo advisory across composer & draft clips (`updatePrecisionOverrideTurboAdvisoryJS()`), and keep `syncDraftPromptsForProfile` strictly stripping `r34l1sm` on `turbo_8step`, `base_20step`, `base_30step`, and all talking clips (`voice_swap`, `precision_override`, `dialogue_allowed`).
   - `#kcProfileGrid .profile-card` click handler (L19081–19109): persist `turbo_8step` or `base_20step` cleanly to `POST /api/channels/<cid>/settings` and update `kcState.draft.render_profile` immediately without dropping `base_20step`!
2. **Character Reference Default `fully_preserved` + Appearance-Neutral JS Mirrors (§2.2, EC-01, EC-02):**
   - `resolveEffectiveVisualRetentionJS` (L10692–10735):
     - Match `platodoom/visual_styles.py` L883–944: `kind === "person"` auto-resolves to `"fully_preserved"` on BOTH photorealistic AND stylized channels (`else if (kind === "person") autoMarker = "fully_preserved";` BEFORE `else if (isStylized)`!).
     - Match `platodoom/visual_styles.py` L918: guard `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` with `kind !== "person"` so character references locked to `fully_preserved` under stylized channels do NOT trigger false physics conflict warnings.
   - `buildDefaultRetentionExplanationJS` (L10737–10803):
     - Replace all fabricated human anatomy terms (*"the person"*, *"hair"*, *"hairstyle"*, *"skin"*, *"clothing"*, *"outfit"*, *"wardrobe"*) with Part 1's strictly appearance-neutral strings from `platodoom/visual_styles.py` L993–1040.
   - `recompactClipReferencesAndPrompt` (L16141):
     - Replace `<Subject ${subjSlot}> is the person in <Picture ${picSlot}>.` with `<Subject ${subjSlot}> is the character in <Picture ${picSlot}>.`.
   - Manual per-character retention lock selector (`createRetentionModeSelectJS`, L10841) remains right on every attached character chip (both composer & clip card), defaulting to `Auto · Full` (`fully_preserved`) and allowing manual downgrade to `Partial (partially_preserved)`, `Transfer (attribute_transfer)`, or `Weak (weak_reference)` (EC-02).
3. **Single Visible Character-Chip `Voice:` Control & Multi-Speaker Voice-Swap Guard (§3.1 #2, §5.1, EC-05):**
   - Add JS helpers mirroring Part 1:
     - `VALID_ROOM_ACOUSTICS_PRESETS_JS = ["auto", "subtle_room", "hallway", "outdoor", "dry"]`
     - `resolveClipVoiceModeJS(clipOrCc)`: mirrors `resolve_clip_voice_mode` (`precision_override` → `voice_swap` → `legacy_timbre` → `native`).
     - `analyzeClipVoiceSwapJS(visualRefs, voiceMode)`: collects distinct active Voice Studio `voice_id`s on speaking `person` refs; returns `{ activeCount, distinctVoiceIds, conflict: activeCount >= 2 && voiceMode === "voice_swap", primaryBinding }`.
     - `computeClipCompileFingerprintJS(clip)` / `markClipNeedsRecompileJS(clip, reason)` / `hasAnyStaleClipInDraftJS()`: deterministic `Needs Re-Compile` state machine (zero mutation of `clip.prompt`).
   - Update `createInlineCharVoiceBadgeJS(personRef, opts = {})` (L11472):
     - Dropdown label `Voice:`, default option `"None / Native"` (value `""`), listing all Voice Studio voices (without blocking `>15s` voices — Voice Swap uses `master_ref.wav` directly!).
     - Accepts `opts.onSelect(nextVoiceId, prevVoiceId)` so:
       - In **Custom Clip Composer**: sets `personRef.voice_id = nextVoiceId || null`, updates `default_character_ref` in `voice_meta.json` (when `opts.persistDefault !== false`), updates composer `voice_mode` (`voice_swap` when `>= 1` character voice assigned and Precision Override is OFF), and re-evaluates multi-speaker conflict immediately.
       - On **Compiled Clip Card**: updates `personRef.voice_id = nextVoiceId || null` and `clip.voice_swap` / `clip.voice_mode` cleanly, persists optional default, and calls `markClipNeedsRecompileJS(clip, "voice_binding_changed")` (ZERO regex prompt surgery!).
   - Update `renderCustomClipComposer` (L12434–12915):
     - Clicking a `People` chip (L12817–12868) pre-fills `vr.voice_id = linkedVoice.voice_id` (if character has a linked default Voice Studio voice) on the visual ref itself — **NEVER** auto-attaches to legacy `cc.voiceRefs` (`<Audio 1..3>`) and removes the legacy auto-attach EC-16 noise!
     - Evaluates `analyzeClipVoiceSwapJS(cc.visualRefs, effVoiceMode)`: if `conflict === true`, shows `#ccMultiSpeakerVoiceSwapWarn` with `1 shot = 1 beat` split guidance + 1-click **`Switch to Precision Override`** button and disables `#ccCompileAddBtn` until resolved!
     - Shows `#ccRoomAcousticsSelect` when `effVoiceMode` is `voice_swap` or `precision_override`.
     - Shows pre-compile Precision Override take picker / `Start(s)` / timeline bar ONLY when `#ccPrecisionOverrideCheck` is checked ON!
     - Hides legacy `Voices` `<Audio 1..3>` controls behind a collapsed advanced toggle, completely hidden when Voice Swap or Precision Override is active.
   - Update `compileAndAddCustomClip` (L13070–13230):
     - Sends `voice_mode`, `voice_swap` (when `voice_mode === "voice_swap"`), `dialogue_track` (when `voice_mode === "precision_override"`), `voice_references` (ONLY when `voice_mode === "legacy_timbre"`), `room_acoustics_preset`, `ref_image_max_edge_px: 1536`.
     - Resets `cc.voiceMode`, `cc.precisionOverride`, `cc.dialogueTrack`, `cc.roomAcousticsPreset`, `cc.legacyTimbreOpen` cleanly after adding clip.
4. **Decluttered Clip Card, Zero Regex Prompt Surgery & `Needs Re-Compile` Flow (§5.1, §5.2, EC-11, §7.1 #2 & #4):**
   - **PERMANENTLY DELETE:**
     - `function syncClipPromptToDialogueTrackJS(clip)` (L11636–11745) and every call site (9 sites).
     - `data-action="sync-dialogue-prompt"` button (`"Sync Prompt to Dialogue"`, L17039–17045).
   - **Update `attachTakeToClipDialogueTrackJS` (L11747–11800) & `confirmVocSendToClip` (L25270–25291):**
     - Sets `clip.voice_mode = "precision_override"`, `clip.voice_swap = null`, `clip.voice_references = []`, appends line to `clip.dialogue_track`, calls `invalidateDialogueTrackAssemblyJS(clip)`, and (if `clip` is already compiled) calls `markClipNeedsRecompileJS(clip, "voice_mode_changed")` or `"dialogue_timing_modified"` — ZERO mutation of `clip.prompt`!
   - **Update `renderClipDialogueTrackEditorJS` (L16389–17095) & `renderKcDraft` (L17200–17924):**
     - On default **Voice Swap** or **Native** clips:
       - Do **NOT** render the stacked `Dialogue Track (Voice Studio)` box, `Start(s)` inputs, or `Assemble & Preview` button!
       - Render ONLY:
         1. Attached visual reference chips (with single inline `Voice:` selector + manual retention lock on character chips).
         2. Compact voice-mode & acoustics bar showing: mode badge (`Voice Swap · Auto Timing` or `Native Audio`), optional `Room Acoustics` `<select>` (`auto`, `subtle_room`, `hallway`, `outdoor`, `dry`) when Voice Swap is active, and a discreet opt-in **`Precision Override (Exact Pre-Recorded Audio)`** toggle (`data-action="toggle-precision-override"`, `data-clip-index="<N>"`).
         3. Multi-Speaker Voice-Swap Conflict banner (EC-05) if `>= 2` distinct swapped voices are active on the card in `voice_swap` mode, with 1-click **`Switch to Precision Override`**.
         4. Collapsed `Legacy Timbre Reference (Advanced)` `<details data-legacy-timbre-disclosure="<N>">` ONLY when `voice_mode` is `"native"` or `"legacy_timbre"` (NEVER shown alongside `voice_swap` or `precision_override` — satisfying both FS-046 §5.1 #2 and FS-044 EC-15/EC-16!).
     - When **`Precision Override`** is toggled ON (`clip.voice_mode === "precision_override"`):
       - Reveals the Precision Override Dialogue Track editor (`data-clip-dialogue-editor="<N>"`) with speaker/take picker, `Start(s)` inputs, visual timeline fit bar + 1-click resize, `Assemble & Preview`, and Room Acoustics preset (with ZERO `sync-dialogue-prompt` button!).
       - Any edit to lines (add/remove/reorder/spoken_text/language/start_offset_sec) calls `invalidateDialogueTrackAssemblyJS(clip)` + `markClipNeedsRecompileJS(clip, ...)` (zero regex prompt patching!).
       - Clicking `Assemble & Preview` updates assembled GCS paths & audio player ONLY (does NOT mutate `clip.prompt` and does NOT falsely dirty a clean compiled clip!).
       - Shows non-blocking 20-Step Base advisory when `kcState.profileId === "turbo_8step"` (EC-08).
     - **Editable Clip Situation / Spoken Wording + `Needs Re-Compile` State Machine on Clip Card:**
       - Expose a compact editable **Clip Scene & Spoken Wording** input (`data-clip-situation-input="<N>"`) bound to `clip.situation` (when present or added). Editing it calls `markClipNeedsRecompileJS(clip, "spoken_wording_edited")` WITHOUT mutating `clip.prompt`.
       - When `clip.needs_recompile` is true:
         - Render prominent **`Needs Re-Compile`** badge (`data-needs-recompile-badge="<N>"`) with reason text.
         - Render prominent **`Re-Compile Clip`** button (`data-action="recompile-clip"`, `data-clip-index="<N>"`) wired to `recompileKcClip(clipIndex, btnEl)`:
           - For Custom Clip Builder clips (`draft.episode_mode === "custom_clip_builder"` or `clip.situation`), posts to `POST /api/channels/<cid>/clips/compile` with the clip's updated `situation`, `visual_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `voice_references`, `room_acoustics_preset`, `num_frames`, `chain_from_previous`, `previous_clip`, `continuation`, `seed`, `verbatim: !kcState.level2Enabled || Boolean(clip._verbatim)`, `clip_index`, `render_profile`, `visual_style` — cleanly regenerating the full 6-section prompt and resetting `needs_recompile = false` + fresh `compiled_input_hash`!
           - For Montage clips, posts to `POST /api/channels/<cid>/reroll-clip` with `voice_mode`, `voice_swap`, `room_acoustics_preset`, `dialogue_track`, `instruction` (if wording changed) — cleanly regenerating the full 6-section prompt and clearing `needs_recompile`!
     - **Approve Bar Guard (`updateKcApproveBar`, L13389, plus publish / launch / enqueue click handlers):**
       - When ANY clip has `needs_recompile === true` or a multi-speaker Voice-Swap conflict, show a clear status notice in the approve bar and disable `#kcPublishBtn`, `#kcPublishQueueBtn`, `#kcOpenColabTabBtn`, `#kcAutorunColabBtn` until stale clips are re-compiled / conflicts resolved (backed by server-side HTTP 400 `CLIP_NEEDS_RECOMPILE` / `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` / `MISSING_VOICE_STUDIO_REFERENCE`).
   - **Update `checkRef2vaTechnicalGuards` (L15460–15900):**
     - Ensure `voice_swap` clips guard against `<Audio N>` tokens and `r34l1sm`, and surface `Needs Re-Compile` / `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` guard chips clearly.

---

## 5. Downstream Consumers, Callers & Test Impact Matrix

### 5.1 Proven Verification Patterns to Reuse (`tests/`)
- **`tests/test_fs043_part3_studio_dialogue_bridge_ui.py`** & **`tests/test_fs042_part2_custom_clip_builder_ui.py`** & **`tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py`**:
  - **Static V8 syntax & DOM check:** Extract single `<script>` from `_render_studio_html("tok", 8765)` and run `node --check <tmp.js>`.
  - **Node-vs-Python JS mirror parity:** Extract JS constants/functions via regex and execute in `node -e` comparing outputs against Python Part 1 SSOT functions (`resolve_effective_visual_retention`, `resolve_clip_voice_mode`, `resolve_room_acoustics_preset`, `validate_clip_voice_swap`).
  - **Loopback HTTP API + Fake GCS:** Local HTTP fake GCS server (`_FS043GCSState` + `_start_gcs_server` + `FilmsLocalServer(env=..., gcs_store=...)`) using real `urllib` cookie-jar + CSRF headers and real `ffmpeg`/`ffprobe` WAV assembly.
  - **Live Headless Playwright Chromium E2E:** `sync_playwright()` (`_launch_playwright_chromium(pw)`), navigating to `server.build_launch_url(workspace="channels")`, asserting zero `console` errors and zero `pageerror` exceptions.

### 5.2 Existing Test Suites Requiring Compatibility Preservation vs. Explicit FS-046 Alignment
| Test File | Assertions Impacted by FS-046 Part 2 | Required Handling |
|---|---|---|
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | Single `<script>`, `node --check`, zero stale 24-clip tokens, CSS containment, Node-vs-Python math & guard parity, Playwright Custom Clip Builder. | Keep 100% passing (update Node harness stub only if `checkRef2vaTechnicalGuards` adds new helper deps). |
| `tests/test_fs034_studio_declutter_and_previews.py` | Checks retained IDs (`kcProfileGrid`, `kcBaseStepsGroup`, `ccDialogueCheck`, `kcOpenColabTabBtn`, `kcAutorunColabBtn`, etc.). | Keep all required DOM IDs intact; stays 100% passing. |
| `tests/test_fs030_visual_retention_controls.py` | Checks `ret-mode-select`, `updateClipRetentionLineInPlaceJS`, `recompactClipReferencesAndPrompt`, `retention-advisory-strip`, `retention-reroll-hint`, `node --check`, no retention select in `renderKcVoices`. | Keep all symbols/classes intact; stays 100% passing. |
| `tests/test_fs038_part1_compiler_and_studio.py` | L1044–1053 (Python) & L1157/L1255 (JS Node parity) test `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` using `kind="person"`. Part 1 (`visual_styles.py` L918) restricted that advisory to `kind != "person"` (EC-01/§2.2). | Verify/align test fixture to `kind="set"` for `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` while verifying `kind="person"` defaults to `fully_preserved` with `advisory_code=None` (matching Part 1 SSOT). |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | L1751–1760 tests legacy >15s auto-attach notice; L1776 clicks `details[data-clip-dialogue-editor="1"]` without opting into Precision Override; L1838–1880 tests deleted `button[data-action="sync-dialogue-prompt"]`; L1883 publishes without clicking `Re-Compile Clip`. | Update Playwright E2E flow to match FS-046 superseding contract: opt into Precision Override first, verify zero `sync-dialogue-prompt` regex patching, click `Re-Compile Clip` before publishing. |
| `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` | L839 checks `"Legacy Timbre Reference (Advanced)"`; L1392–1422 opens `details[data-clip-dialogue-editor="1"]` directly and publishes without re-compiling. | Keep collapsed `"Legacy Timbre Reference (Advanced)"` on unlocked Native clips; update L1392–1422 to toggle Precision Override ON and click `Re-Compile Clip` before publish & enqueue. |
| **NEW** `tests/test_fs046_part2_studio_voice_swap_ui.py` | Full Part 2 verification (§7.1 #2 & #4): `node --check`, zero `syncClipPromptToDialogueTrackJS` / `sync-dialogue-prompt`, JS-vs-Python parity for `fully_preserved` character default & neutral explanations & `voice_mode` & `room_acoustics_preset`, HTTP API tests (`clips/compile`, `reroll-clip`, `dialogue/assemble`, `episodes/publish`, `colab/launch`, `batch/enqueue` enforcing EC-05 `MULTI_SPEAKER_VOICE_SWAP_CONFLICT`, EC-06 `MISSING_VOICE_STUDIO_REFERENCE`, EC-11 `CLIP_NEEDS_RECOMPILE`, EC-08 advisory), and Live Headless Playwright Chromium E2E covering default single `Voice:` control, hidden `Dialogue Track` & legacy `<Audio>` bars, manual `fully_preserved <-> partially_preserved` lock, multi-speaker EC-05 warning + 1-click Precision Override switch, opt-in Precision Override + 20-step Base EC-08 advisory, `Needs Re-Compile` -> `Re-Compile Clip` flow, Room Acoustics preset selection, and per-episode `8-Step Turbo <-> 20-Step Base` persistence with zero console/page errors. | Author as dedicated Part 2 verification suite. |
