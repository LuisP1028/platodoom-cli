# Codebase & Dataflow Map — FS-046 Part 1 of 3

**Run ID:** `20261228T050301-318-7msf`  
**Branch:** `agent/codebase-mapper-20261228T050301-318-7msf`  
**Target Spec:** `functional_specification_046.md` (Part 1 of 3 Scope Override per Blackboard `[seq=#1]`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Research Anchor:** `docs/voice_cloning_and_minimax_h3_research.md`

---

## 1. Part 1 Scope Boundaries & Deferred Surfaces

Per Blackboard `[seq=#1]`, this discovery pass covers **FS-046 Part 1 of 3 ONLY**:
- **In-Scope Spec Sections:** `functional_specification_046.md` §2, §3.1 (contracts), §4 (alignment & schema), §5.2 (backend state machine & zero regex patching), §5.3 (render-profile schema & defaults), §6 (`EC-01`..`EC-03`, `EC-05`, `EC-06`, `EC-10`, `EC-11`, `EC-13`), and §7.1 `#1`–`#2`.
- **In-Scope Backend Modules:**
  1. `platodoom/visual_styles.py` — visual style resolution, retention markers & explanations, high-detail reference sizing & `<= 1536 px` cap.
  2. `platodoom/channels.py` — Ref2VA prompt formatting/validation, clip voice-mode / room-acoustics / `needs_recompile` schemas, `dialogue_track` speech-span intervals, render-profile registry (`turbo_8step` default <-> `base_20step` official Stock Base), `ChannelGCSStore` voice hydration and `MISSING_VOICE_STUDIO_REFERENCE` pre-publish validation.
  3. `platodoom/episode_compiler.py` — `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`, appearance-neutral reference & dialogue prompt builders, prohibited fabricated-anatomy checks, Voice-Swap zero-`<Audio>` compilation, and `needs_recompile` / `compiled_input_hash` stamping.
  4. `platodoom/dialogue_assembler.py` — 32 kHz / 48 kHz local FFmpeg assembly, exact `800`-sample alignment/padding (`crop_input=False`), and speech-span `[start_i, end_i]` / 40 Hz token-span metadata export.
  5. `platodoom/voice_studio.py` — `master_ref.wav` GCS path resolution + fail-fast `MISSING_VOICE_STUDIO_REFERENCE` verification, and `voice_meta.json` optional `pitch_shift_semitones` / `rvc_model_gcs_path` fields.
  6. *(Config default alignment note)* `platodoom/config.py` (`DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]["render_profile"]` at L115 currently hardcodes `"realism_30step"` and `"base_steps": 30`, which overrides `DEFAULT_RENDER_PROFILE_ID` for fresh `knightcore` configs unless aligned).
- **Strictly Deferred (DO NOT EDIT in Part 1):**
  - **Part 2 (Studio UI & HTTP API):** `platodoom/films.py` (Note: legacy JS regex prompt surgery `syncClipPromptToDialogueTrackJS` at `platodoom/films.py:11636` and `recompactClipReferencesAndPrompt` at `platodoom/films.py:16006` live here and will be removed in Part 2; Part 1 supplies the backend `needs_recompile` contract and validation gates).
  - **Part 3 (Colab Execution & Notebooks):** `platodoom/films_colab.py`, all `notebooks/*.ipynb`.
  - **Out of Scope:** `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `curation/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape & Entry Points

### 2.1 Relevant Repository Layout
```text
platodoom-cli/
├── LANGUAGE.md                           # Authoritative domain & evaluation glossary
├── functional_specification_046.md       # Target specification
├── docs/
│   ├── voice_cloning_and_minimax_h3_research.md  # Primary-source audio/H3 research
│   └── films_pipeline_problem_audit.md           # Historical render audit context
├── platodoom/
│   ├── visual_styles.py       (1,202 L)  # Pure-stdlib (<2 ms) style, retention & ref-size logic
│   ├── channels.py           (13,115 L)  # Domain schemas, Ref2VA formatter/validator, render profiles, GCS store
│   ├── episode_compiler.py    (5,932 L)  # Headless agy / Gemini / warm-Qwen / verbatim compilers
│   ├── dialogue_assembler.py  (1,274 L)  # Local 2-pass FFmpeg mixer, RIFF exact verifier & GCS cache
│   ├── voice_studio.py        (5,740 L)  # Voice Studio contracts, voice_meta.json schema & GCS store
│   ├── config.py              (1,075 L)  # ~/.platodoom/config.json schema & persistence
│   ├── gcs_storage.py                    # FilmsGCSStore (HTTP+JSON GCS client & OCC CAS)
│   ├── gemini_compiler.py     (1,475 L)  # Website Gemini single-clip caller (calls compile_single_custom_clip)
│   ├── films.py              (32,881 L)  # [DEFERRED Part 2] Local Studio HTTP server + embedded HTML/JS
│   ├── films_colab.py         (7,852 L)  # [DEFERRED Part 3] Colab notebook staging & launch orchestration
│   ├── batch_queue.py         (3,661 L)  # [DEFERRED] GCS FIFO batch queue manager
│   └── web_api.py             (4,098 L)  # [DEFERRED] Public TikTok-Style Website API
└── tests/
    ├── test_fs028_visual_styles_and_zero_lora.py
    ├── test_fs030_visual_retention_controls.py
    ├── test_fs031_per_clip_dialogue_controls.py
    ├── test_fs041_part1_voice_studio_contracts_and_store.py
    ├── test_fs043_part1_voice_studio_hardening_and_asr.py
    └── test_fs043_part2_dialogue_timeline_and_compiler.py
```

### 2.2 Active Entry Points & Hot-Path Invariants
- **Pure-stdlib hot-path constraints:**
  - `platodoom/visual_styles.py` (L4): Pure stdlib, `< 2 ms` cold import; imported on startup by `channels.py`, `episode_compiler.py`, `films.py`.
  - `platodoom/voice_studio.py` (L8–12): Pure stdlib + lightweight `platodoom.{channels,films,gcs_storage}` ONLY; zero eager `torch`, `numpy`, `scipy`, `PIL`, `librosa`, `soundfile`, `yaml`, or `google.*` imports (`<= 500 ms` cold import, `<= 200 MiB` RSS).
  - `platodoom/dialogue_assembler.py`: Pure stdlib + local `ffmpeg`/`ffprobe` subprocesses + pure-Python streaming RIFF WAV parser.
- **Primary Backend Entry Points (invoked by `films.py`, `gemini_compiler.py`, `films_colab.py`, and tests):**
  - `platodoom/episode_compiler.py`:
    - `compile_single_custom_clip(...)` (L5360) — `{Custom Clip Builder}` single-clip compiler (`POST /api/channels/<cid>/clips/compile` in `films.py:29570`, plus `gemini_compiler.py:808`).
    - `compile_episode_prompts(...)` (L4150+) — multi-clip montage compiler (`POST /api/channels/<cid>/compile` in `films.py:29982`).
    - `compile_verbatim_episode(...)` (L3755) — zero-LLM `< 200 ms` verbatim compiler.
    - `reroll_single_clip(...)` (L4410) — single-clip re-roll (`POST /api/channels/<cid>/reroll-clip` in `films.py:30105`).
    - `reindex_custom_clips(...)` (L5142) — clip renumbering & FS-042 chain integrity helper.
  - `platodoom/dialogue_assembler.py`:
    - `assemble_clip_dialogue_track(...)` (L830) — single-clip 48 kHz master + 32 kHz guide assembly (`POST /api/channels/<cid>/dialogue/assemble` in `films.py:29508`).
    - `ensure_episode_dialogue_tracks_assembled(...)` (L1220) — episode-wide pre-publish/pre-launch assembler (called by `channels.py:12475` and `films_colab.py:1400`).
  - `platodoom/channels.py`:
    - `validate_episode_manifest(...)` (L7958) — authoritative manifest normalizer/validator.
    - `ChannelGCSStore.publish_episode_manifest(...)` (L12434) — pre-publish assembly, GCS `head_object` asset check, and atomic `episode.json` upload (`POST /api/channels/<cid>/episodes/publish` in `films.py:30125`).
    - `ChannelGCSStore.list_reference_files(...)` (L11600) — single-pass GCS `refs/` listing + `voice_meta.json` hydration.
  - `platodoom/voice_studio.py`:
    - `validate_voice_meta(...)` (L3075), `VoiceStudioGCSStore.{lock_voice_from_job, save_structured_voice, list_voices, get_voice, update_voice_meta, delete_voice}` (L5134–5732).

---

## 3. End-to-End Dataflow & Storage

### 3.1 Storage Schemas & `{GCS Single Source of Truth}` Paths
1. **Local User Preferences (`~/.platodoom/config.json` via `platodoom/config.py` + `platodoom/channels.py:6641-7160`):**
   - Stores `films.active_channel_id` and per-channel `films.channels.<cid>.{render_profile, base_steps, default_visual_style, aspect_ratio, dialogue_mode, music_mode, episode_mode, compiler_backend, ...}`.
   - Default seed in `platodoom/config.py:115` currently sets `knightcore.render_profile = "realism_30step"` and `base_steps = 30`.
2. **Shared Reference Libraries (`gs://<bucket>/refs/`):**
   - Visual refs: `refs/people/<file>`, `refs/assets/{props,weapons,vehicles}/<file>`, `refs/scenes/<file>`, `refs/styles/<file>`, channel-scoped `channels/<cid>/sets/<file>`.
   - Structured Voice Studio library: `refs/voices/<voice_id>/`:
     - `master_ref.wav` (written FIRST; 24 kHz or 48 kHz, `3.0–30.0 s`)
     - `voice_meta.json` (committed LAST; currently 15 validated fields — missing optional `pitch_shift_semitones` and `rvc_model_gcs_path`)
     - Optional sidecars: `raw_upload.<ext>`, `qwen_prompt_{1b7,0b6}.pt`, `lora/{lora_weights.safetensors, lora_config.json}`
   - Legacy flat voices: `refs/voices/<filename>.{wav,mp3,m4a,flac,ogg}` (backward compatible).
3. **Episode Manifest & Dialogue Artifacts (`gs://<bucket>/channels/<cid>/episodes/<eid>/`):**
   - `episode.json` (schema v2): holds `visual_style`, `ref_image_size` (currently missing `ref_image_max_edge_px`), `render_profile`, `dialogue_mode`, `assets`, `clips[]`, `compiler_telemetry`.
   - Per-clip assembled Precision-Override audio (when `dialogue_track.mode == "voice_studio_locked"`):
     - `dialogue/clip_<tok>_master_48k.wav` (`T_aud * 1200` samples, 48 kHz 16-bit stereo PCM, `-17.0 LUFS`, `TP <= -1.5 dBFS`)
     - `dialogue/clip_<tok>_guide_32k.wav` (`T_aud * 800` samples, 32 kHz 16-bit stereo PCM, exact multiple of `800` samples)
     - GCS custom metadata on both WAVs: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`, `measured_lufs`, `measured_true_peak_dbfs` (currently missing `speech_spans` / `crop_input=false` metadata).

### 3.2 Current Runtime Dataflow (Compile → Validate → Assemble → Publish)
1. **Input Normalization & Layout (`episode_compiler.py` + `channels.py`):**
   - Selected visual references are normalized into `1..9` `<Picture 1..K>` slots (`_normalize_single_clip_visual_references` / `_preassign_clip_references`).
   - `compute_visual_slot_layout(refs)` (`channels.py:1332`) maps normal references (`frame_role == "reference"`) to independent sequential `<Subject 1..S>` and leaves pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) as standalone `<Picture k>`.
   - `resolve_visual_style(...)` + `resolve_effective_visual_retention(ref, visual_style)` (`visual_styles.py:424,884`) lock each visual slot's MiniMax-H3 retention marker BEFORE the LLM call.
   - `resolve_effective_render_profile_for_style(...)` (`channels.py:6513`) resolves `render_profile` (currently defaulting to `realism_30step` for photorealistic, auto-switching to `base_30step` for stylized unless `turbo_8step` was explicitly chosen).
2. **Prompt Construction & LLM Compilation (`episode_compiler.py`):**
   - `_format_ref_slot_for_llm(...)` (L1288) injects each slot's role, provenance, and locked retention marker into the compiler prompt.
   - `_build_dialogue_instructions(...)` (L1850) emits dialogue instructions across 4 branches: `voice_studio_locked` (Branch 0), legacy `<Audio 1..M>` (Branch 1), voice-ref-free `dialogue_allowed` (Branch 2), or `non_verbal_only` (Branch 3).
   - LLM returns structured JSON (`subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`).
3. **Structural Assembly & Fail-Fast Validation (`channels.py`):**
   - `_build_clip_ref2va_prompt(...)` (`episode_compiler.py:3050`) invokes `format_ref2va_prompt(...)` (`channels.py:4572`) and `validate_ref2va_prompt(...)` (`channels.py:5416`).
   - `resolve_ref_image_size(...)` (`visual_styles.py:1144`) computes `ref_image_size` (`"match"` or `"max"`).
   - `validate_episode_manifest(...)` (`channels.py:7958`) validates every clip, frame tier, FS-042 `39f`/`51m` continuation, `dialogue_track`, prompt schema, and render profile.
4. **Dialogue Assembly & Pre-Publish Verification (`dialogue_assembler.py` + `channels.py`):**
   - `ChannelGCSStore.publish_episode_manifest(...)` (`channels.py:12434`) calls `ensure_episode_dialogue_tracks_assembled(...)` for `voice_studio_locked` clips (checking 6-invariant GCS cache, else running 2-pass FFmpeg `mix_dialogue_wavs_local` + RIFF sample-count verification), re-validates with `require_assembled_dialogue=True`, runs `validate_episode_assets_on_gcs(...)` (`head_object` on every referenced visual/voice/music/dialogue object), and writes `episode.json`.

---

## 4. Existing Modules & Functions to Reuse

Downstream stages MUST reuse and extend these existing authoritative helpers rather than creating shadow duplicates:

### 4.1 `platodoom/visual_styles.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `VALID_VISUAL_RETENTION_MARKERS`, `VALID_VISUAL_RETENTION_MODES`, `FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS` (L24–40) | Official 4 visual markers + `"auto"` + forbidden audio markers | Reuse unchanged; add `REF_IMAGE_MAX_EDGE_PX = 1536` constant here |
| `DEFAULT_BASE_STEPS` (L20) | Currently `30` | Update to `20` (aligned with FS-046 §5.3 `base_20step`) |
| `resolve_visual_style(...)` (L424) | Deterministic precedence: episode > channel default > photorealistic; upgrades on Style Reference | Reuse unchanged |
| `build_default_style_opening(...)` (L480) | Guaranteed positive-only 1–2 sentence style opening above `[Shot 1]` | Reuse unchanged |
| `condition_aesthetics_markdown_for_style(...)` (L530) & `condition_aesthetics_markdown_for_dialogue(...)` (L618) | Strips live-action look / non-verbal conflicts cleanly | Reuse unchanged |
| `normalize_visual_retention_mode(...)` (L837) | Validates `"auto"` or 4 official visual markers; rejects audio-only markers | Reuse unchanged |
| `resolve_effective_visual_retention(ref, visual_style=None)` (L884) | Single source of truth for `locked_marker`, `auto_marker`, `is_manual_override`, `high_conflict_advisory` | **Extend/Update** (see §5.2) |
| `build_default_retention_explanation(kind, marker, prov_info=None, is_stylized=False, *, frame_role="reference")` (L945) | Generates `retention_analysis:` explanation text | **Refactor to appearance-neutral** (see §5.1) |
| `resolve_effective_clip_provenance(ref, visual_style)` (L1066) | Resolves provenance and `recommended_marker` | **Update `person` default to `fully_preserved`** (see §5.2) |
| `resolve_ref_image_size(clips_or_refs, *, requested_ref_image_size=None, is_stylized=False, visual_style=None)` (L1144) | Returns `"match"` or `"max"` | **Update character-bearing default to `"max"` + add `compute_capped_ref_dimensions`** (see §5.2) |

### 4.2 `platodoom/channels.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `STANDALONE_AUDIO_TOKENS_BY_FRAMES` (L182), `CHAINED_AUDIO_TOKENS_BY_FRAMES` (L187), `DIALOGUE_GUIDE_SAMPLES_PER_TOKEN = 800` (L170) | Exact 40 Hz audio-token grids (`124→207`, `243→405`, `362→603`; chained `102→170..306→510`) | Reuse directly for 800-sample alignment & speech-span token mapping |
| `DEFAULT_RENDER_PROFILE_ID` (L232) & `RENDER_PROFILE_REGISTRY` (L239–328) | Currently defaults to `"realism_30step"`; `base_20step` has `"scheduler": "beta"` | **Update default to `"turbo_8step"` and `base_20step` to official `"simple"` + `"int8_convrot"`** (see §5.7) |
| `compute_visual_slot_layout(references)` (L1332) | Authoritative `<Picture 1..K>` vs `<Subject 1..S>` bijection | Reuse unchanged |
| `is_dialogue_track_locked(dialogue_track)` (L2721) | True iff `dialogue_track.mode == "voice_studio_locked"` | Reuse directly for Precision Override checks |
| `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)` (L2729) | Computes `T_aud`, `guide_sample_count = T_aud * 800`, `master_sample_count = T_aud * 1200`, `max_spoken_end_sec` | Reuse directly |
| `canonicalize_dialogue_spoken_text(text)` (L2824) & `compute_dialogue_track_hash(...)` (L2846) | Canonical text & SHA-256 track hash | Reuse directly |
| `resolve_dialogue_track_speakers(lines, visual_references)` (L2907) | Binds `character_ref` -> `subject_slot`, assigns `S1..SK`, computes overlaps | Reuse directly |
| `validate_dialogue_track(...)` (L3185) | Full Precision-Override `dialogue_track` normalizer/validator | **Extend** with `speech_spans`, `speech_token_spans`, `audio_vae_crop_input=False`, `room_acoustics_preset`, `ambient_bed_enabled` (see §5.3 & §5.5) |
| `find_negative_subtitle_phrasing(...)` (L3813) & `validate_dialogue_locked_prompt_integrity(...)` (L3845) | ComfyUI `#18311` clean-frame check & verbatim `<d>` alignment | Reuse directly; mirror pattern for new `find_fabricated_anatomy_terms(...)` |
| `resolve_effective_clip_dialogue_mode(clip, *, episode_dialogue_mode="non_verbal_only")` (L3960) | 4-tier per-clip `dialogue_mode` resolver | **Extend** tier 0/1 to account for `voice_mode == "voice_swap"` |
| `format_ref2va_prompt(...)` (L4572) & `validate_ref2va_prompt(...)` (L5416) | 6-section Ref2VA assembler & fail-fast validator | **Update** appearance-neutral defaults, allow stylized `fully_preserved` on characters, forbid `r34l1sm` on talking/voice-swap clips, enforce fabricated-anatomy check (see §5.1, §5.2, §5.3) |
| `resolve_render_profile(...)` (L6319) & `resolve_effective_render_profile_for_style(...)` (L6513) | Render profile resolution & safety guards | **Update** for `turbo_8step` default, `base_20step` `simple` scheduler, talking-clip Realism LoRA disable, and non-blocking `precision_override_turbo_advisory` (see §5.7) |
| `validate_episode_manifest(...)` (L7958) | Full episode manifest validator | **Extend** with clip `voice_mode`, `voice_swap`, `room_acoustics_preset`, single-speaker EC-05 validation, `needs_recompile` / `compiled_input_hash` gate, `ref_image_max_edge_px <= 1536` |
| `ChannelGCSStore._item_from_gcs_ref_meta(...)` (L11434) | Hydrates `voice_meta.json` onto listed voice items | **Extend** to surface `pitch_shift_semitones` & `rvc_model_gcs_path` |
| `ChannelGCSStore.validate_episode_assets_on_gcs(...)` (L12317) & `publish_episode_manifest(...)` (L12434) | Pre-publish GCS `head_object` verification & atomic manifest write | **Extend** to reject `needs_recompile=True` clips and fail fast with `MISSING_VOICE_STUDIO_REFERENCE` on missing Voice-Swap `master_ref.wav` (EC-06, EC-11) |

### 4.3 `platodoom/episode_compiler.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L136–194) | System prompt for `agy-local`, `gemini`, and `qwen3.8-27b` | **Update** to enforce strict appearance-neutrality & non-human action fidelity (see §5.1) |
| `_format_ref_slot_for_llm(...)` (L1288) | Formats visual reference slots for LLM prompt | **Update** `person` wording to appearance-neutral character/subject guidance (see §5.1) |
| `_build_dialogue_instructions(...)` (L1850) | Builds per-clip dialogue instructions across modes | **Extend** with Voice-Swap branch (zero `<Audio N>`, clean `<d>[Language] ...</d>`, neutral voice description, zero `r34l1sm`) |
| `_build_clip_ref2va_prompt(...)` (L3050) | Thin wrapper invoking `format_ref2va_prompt` + `validate_ref2va_prompt` | **Update** to pass `voice_mode`, `operator_text` (for fabricated-anatomy allowlist), and suppress `r34l1sm` on talking clips |
| `_validate_and_hydrate_compiled_clips(...)` (L3338), `compile_verbatim_episode(...)` (L3755), `compile_episode_prompts(...)` (L4150+), `reroll_single_clip(...)` (L4410), `compile_single_custom_clip(...)` (L5360) | All compilation entry points | **Extend** to accept/preserve `voice_mode`, `voice_swap`, `room_acoustics_preset`, stamp `needs_recompile=False` + `compiled_input_hash`, and emit `ref_image_max_edge_px=1536` |
| `reindex_custom_clips(...)` (L5142) | Re-indexes clip sequence & invalidates stale assembled dialogue | **Extend** to preserve `voice_mode`/`voice_swap`/`room_acoustics_preset` & recompute/preserve recompile state cleanly |

### 4.4 `platodoom/dialogue_assembler.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `probe_audio_file_exact(path, *, ffprobe_bin=None)` (L122) | Pure-Python streaming RIFF WAV parser + `ffprobe` fallback | Reuse directly |
| `mix_dialogue_wavs_local(...)` (L553) | Deterministic 2-pass FFmpeg mixer locking `guide_32k.wav` to `T_aud * 800` (`% 800 == 0`) & RIFF-verifying exact sample counts | Reuse directly; add standalone 800-sample WAV alignment helper for EC-10 |
| `_check_gcs_dialogue_cache(...)` (L712) | 6-invariant GCS `head_object` cache check | Reuse; ensure cache metadata carries `speech_spans` / `audio_vae_crop_input` |
| `assemble_clip_dialogue_track(...)` (L830) & `ensure_episode_dialogue_tracks_assembled(...)` (L1220) | End-to-end clip/episode Precision-Override assembly & GCS upload | **Extend** to populate `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input=False` on returned `dialogue_track` and GCS guide custom metadata |

### 4.5 `platodoom/voice_studio.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Role in Part 1 |
|---|---|---|
| `build_structured_voice_paths(voice_id)` (L394) | Returns canonical `refs/voices/<voice_id>/{master_ref.wav, voice_meta.json, ...}` dict | Reuse directly for Voice-Swap `master_ref.wav` GCS resolution |
| `validate_voice_id(voice_id)` (L378) & `validate_voice_media_proxy_path(object_path)` (L410) | Strict slug & GCS path traversal/prefix validators | Reuse directly |
| `validate_voice_meta(meta, *, require_timestamps=False)` (L3075) | Validates canonical `voice_meta.json` | **Extend** with optional `pitch_shift_semitones` & `rvc_model_gcs_path` (see §5.6) |
| `resolve_default_voice_for_character(voices, character_ref)` (L3644) | Deterministic `default_character_ref` -> voice resolver | Reuse directly |
| `VoiceStudioGCSStore.{lock_voice_from_job, save_structured_voice, get_voice, update_voice_meta}` (L5134–5650) | Atomic GCS voice persistence & OCC CAS metadata updates | **Extend** to accept/preserve `pitch_shift_semitones` & `rvc_model_gcs_path`; add fail-fast `resolve_voice_master_ref_on_gcs` (`MISSING_VOICE_STUDIO_REFERENCE`) |

---

## 5. Required Code Edits, Additions & Callers (Mapped to FS-046 Part 1 Invariants)

### 5.1 Strictly Appearance-Neutral Prompting & Prohibited Anatomy Validator (§2.1, EC-01, EC-02, §7.1 #1)

**Current Root-Cause Leaks Found (must be eliminated):**
1. `platodoom/visual_styles.py:996, 1002, 1007, 1017, 1023, 1028, 1040` (`build_default_retention_explanation`):
   - Hardcodes `"the person's facial likeness, hair, build, and clothing"` (L996), `"outfit"` (L1002, L1023, L1028), `"the person's full facial likeness, hair, clothing"` (L1007), `"the person's recognizable facial identity... wardrobe"` (L1017), `"hairstyle... outfit color cues... skin, clothing surfaces"` (L1028), `"wardrobe palette"` (L1040).
   - **Edit:** Replace all `norm_kind == "person"` branches with 100% appearance-neutral language referencing strictly *"the character's / subject's visual identity, silhouette, proportions, markings, and surface traits depicted in the reference image"* — zero `"person"`, `"hair"`, `"hairstyle"`, `"skin"`, `"clothing"`, `"outfit"`, `"wardrobe"`.
2. `platodoom/channels.py:5112-5113, 5161, 5165, 5173-5175` (`format_ref2va_prompt` default `subject_definitions`) & `L4651, 4657`:
   - Hardcodes `"the person in <Picture ...>, preserving facial likeness, build, hair, and outfit details"` (L5161), `"the person in <Picture ...>, retaining recognizable facial identity... wardrobe"` (L5165), `"hairstyle, build, and outfit color cues"` (L5174), `"from the person... wardrobe palette"` (L5112-5113), and fallback `"the other person"` (L4651, L4657).
   - **Edit:** Replace with strictly appearance-neutral definitions (`"<Subject {s_slot}> is the character depicted in <Picture {pic_slot}>, preserving its exact appearance, silhouette, markings, and defining visual traits directly from the reference pixels."`, and fallback `"another character"`).
3. `platodoom/episode_compiler.py`:
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (L136–194):
     - Remove L151's `"hairstyle, build, and outfit color cues... skin texture"`, L162's `"(e.g. outfit...)"`, L186's `"character type/age/gender"` / `"casual young male voice"`, and L190's `"while his lips remain completely closed"`.
     - Add an explicit **STRICT APPEARANCE-NEUTRALITY RULE** forbidding invented species, gender, human anatomy, hair, skin, facial features, or clothing (*"the person"*, *"man"*, *"woman"*, *"hairstyle"*, *"hair"*, *"skin"*, *"skin rendering"*, *"clothing"*, *"outfit"*, *"wardrobe"*, *"arms"*, *"hands"*, *"index finger"*, *"fingers"*, *"eyebrows"*, *"brows"*, *"sneakers"*) unless explicitly written by the operator, and forbidding anatomical expansion of neutral actions (e.g., never expanding *"gesturing"* into *"raising his right index finger"*).
   - `_format_ref_slot_for_llm` (L1366–1375): Replace `: person` with `: character/subject [APPEARANCE-NEUTRAL — rely 100% on <Picture {slot}> pixels; NEVER assume human species, gender, hair, skin, hands, fingers, eyebrows, or clothing]`.
   - `_build_dialogue_instructions` (L1959): Replace `"gruff adult male voice"` with an appearance-neutral vocal delivery example (e.g., `"says in a clear, expressive voice with a natural conversational pace"`).
   - `_adapt_scenario_for_attached_refs` (L2001, L2006, L2010): Replace `"the other person"` with `"the other character"`.

**New Component Needed (Prohibited Fabricated-Anatomy Validator):**
- Add `PROHIBITED_FABRICATED_ANATOMY_PATTERNS` + `find_fabricated_anatomy_terms(prompt_or_sections, *, allowed_source_text="")` in `platodoom/channels.py` (modeled directly on `find_negative_subtitle_phrasing` at L3813):
  - Strips `<d>...</d>` spoken dialogue spans first (characters may say `"hands"` or `"man"` inside dialogue!).
  - Checks `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape` against word-bounded regexes for the FS-046 §2.1 / §7.1 #1 prohibited term list (`the person`, `man`, `woman`, `hairstyle`, `hair`, `skin`, `skin rendering`, `clothing`, `outfit`, `wardrobe`, `arms`, `hands`, `index finger`, `fingers`, `eyebrows`, `brows`, `sneakers`).
  - Exempts any specific term that appears verbatim in `allowed_source_text` (the operator's `situation` / `premise` / `instruction` / `raw_prompt` when explicitly authored by the operator!).
  - Wire into `validate_ref2va_prompt(..., enforce_appearance_neutrality=..., operator_text=...)` and `_build_clip_ref2va_prompt` so fabricated human-anatomy terms fail fast with `FABRICATED_ANATOMY_TERM` (HTTP 400) before publish/render. *(Careful: only enforce when `enforce_appearance_neutrality=True` or on compiled/published clips with `situation`/`premise` context, or verify impact on existing hand-crafted test prompts in legacy suites — see §5.8!)*

### 5.2 Default Strict `fully_preserved` Character Locks & `<= 1536 px` High-Detail Reference Sizing (§2.2, F-07, EC-01, EC-02, EC-13, §7.1 #1)

**Exact Edits Needed:**
1. **`platodoom/visual_styles.py:1066–1142` (`resolve_effective_clip_provenance`):**
   - For `kind == "person"` (`frame_role == "reference"`):
     - Default (`raw_override` empty and `keep_as_is is None`): ALWAYS return `"recommended_marker": "fully_preserved"` on **both** photorealistic AND stylized channels (even when `stored_prov == "raw_photo"`!).
     - Preserve explicit manual downgrade: if `raw_override in ("raw_photo", "restyle", "raw")` or `keep_as_is is False`, return `"recommended_marker": "partially_preserved"` (and explicit `retention_mode = "partially_preserved" | "attribute_transfer" | "weak_reference"` continues to override `auto` in `resolve_effective_visual_retention` per EC-02).
   - Non-character references preserve natural defaults per §2.2:
     - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) -> `fully_preserved`
     - `kind == "style"` -> `attribute_transfer`
     - `kind == "set"` -> `partially_preserved` (unless `already_in_target_style` or manually locked to `fully_preserved`)
     - `kind in ("prop", "weapon", "vehicle")` -> photorealistic `fully_preserved`; stylized retains `partially_preserved` for raw photos unless already stylized or manually locked.
2. **`platodoom/visual_styles.py:884–942` (`resolve_effective_visual_retention`):**
   - Remove/suppress `RAW_PHOTO_FULLY_PRESERVED_STYLIZED` high-conflict warning for `kind == "person"` (since `fully_preserved` is now the intended default on stylized channels, and its old text mentioned `"live-action skin"`). Keep `STYLE_REF_FULLY_PRESERVED` warning for `kind == "style"`.
3. **`platodoom/channels.py:5699–5708` (`validate_ref2va_prompt`):**
   - **Critical unblocker:** Currently rejects `marker == "fully_preserved"` whenever `is_stylized and kind != "style" and ret_info["provenance"] != "stylized"` in `auto` mode! Update so `kind == "person"` is unconditionally permitted (and required when `locked_marker == "fully_preserved"`) to use `fully_preserved` under stylized channels.
4. **`platodoom/visual_styles.py:1144–1202` (`resolve_ref_image_size`) + `<= 1536 px` Cap Helper:**
   - Add `REF_IMAGE_MAX_EDGE_PX: int = 1536` and pure-stdlib `compute_capped_ref_dimensions(width: int, height: int, *, max_edge_px: int = REF_IMAGE_MAX_EDGE_PX) -> Tuple[int, int]` (preserves aspect ratio cleanly, scales down if `max(w, h) > max_edge_px`, NEVER upscales when `max(w, h) <= max_edge_px`; validates positive ints and `max_edge_px <= 1536`).
   - Update `resolve_ref_image_size(...)`: when any attached reference is a character (`_infer_ref_kind(r) == "person"`), default to **`"max"`** (unless `requested_ref_image_size == "match"` is explicitly passed!), regardless of whether `is_stylized` is True or False!
   - Add `validate_ref_image_max_edge_px(raw_val, *, default=REF_IMAGE_MAX_EDGE_PX) -> int` rejecting values `> 1536` or `<= 0` with `INVALID_REF_IMAGE_RESOLUTION`, and persist `"ref_image_max_edge_px": eff_max_edge` (default `1536`) in `episode_compiler.py` (`_validate_and_hydrate_compiled_clips` L3713, `compile_single_custom_clip` L5689/L5921) and `channels.py` (`validate_episode_manifest` L8729).

### 5.3 Voice-Swap Default vs. Precision-Override Clip Schema, Single-Speaker Guard, Room Acoustics & `MISSING_VOICE_STUDIO_REFERENCE` (§3.1, §3.2, §4, §5.1, EC-03, EC-05, EC-06)

**New Canonical Clip-Level Schema Contracts (`platodoom/channels.py` + `platodoom/episode_compiler.py`):**
1. **`voice_mode` Enum (`channels.py`):**
   - `VALID_CLIP_VOICE_MODES = ("none", "voice_swap", "precision_override", "legacy_audio_ref")`
   - Backward-compatible inference when omitted on legacy manifests:
     - `is_dialogue_track_locked(clip.get("dialogue_track"))` -> `"precision_override"`
     - `bool(clip.get("voice_swap"))` or any character ref with `voice_id` while not `precision_override` -> `"voice_swap"`
     - `bool(clip.get("voice_references"))` -> `"legacy_audio_ref"`
     - Otherwise -> `"none"`
   - Mutual-exclusion invariants:
     - `voice_mode == "voice_swap"` -> `voice_references` MUST be `[]` (0 `<Audio N>` tokens in prompt), `dialogue_track` must be `None` or `mode="none"`, `dialogue_mode = "dialogue_allowed"`, `r34l1sm` strictly forbidden!
     - `voice_mode == "precision_override"` -> `dialogue_track.mode == "voice_studio_locked"` required, `voice_references` MUST be `[]` (0 `<Audio N>` tokens), `dialogue_mode = "dialogue_allowed"`, `r34l1sm` strictly forbidden!
     - `voice_mode == "none"` (EC-03) -> silent / native audio untouched (`voice_swap` is `None`).
2. **Voice-Swap Assignment Schema & Single-Speaker Collision Guard (EC-05):**
   - Define `validate_clip_voice_swap(clip_or_voice_swap, *, visual_references, clip_index=None)` in `channels.py`:
     - Supports binding via explicit clip-level `voice_swap` object (`{voice_id, master_ref_gcs_path, character_ref, subject_slot, ref_text, language, pitch_shift_semitones, rvc_model_gcs_path}`) AND/OR per-character-ref `voice_id` / `speaking` assignments on `references[]`.
     - **EC-05 Fail-Fast Single-Speaker Guard:** Collects distinct active speaking `voice_id`s assigned on the clip in `voice_mode == "voice_swap"`. If `len(distinct_voice_ids) >= 2`, immediately raises `FilmsValidationError("VOICE_SWAP_MULTI_SPEAKER_CONFLICT", ..., status_code=400, details={"clip_index": ..., "voice_ids": ..., "recommended_actions": ["split_into_single_speaker_clips", "switch_to_precision_override"]})`.
     - Normalizes canonical `master_ref_gcs_path` via `resolve_voice_master_ref_gcs_path(voice_id)` (e.g., `refs/voices/<voice_id>/master_ref.wav`).
     - Validates `character_ref` / `subject_slot` belongs to an attached character reference when specified.
3. **Room-Acoustics Preset Contract (§3.3 Stage 3, §4 #3, §5.1 #4):**
   - `VALID_ROOM_ACOUSTICS_PRESETS = ("auto", "subtle_room", "hallway", "outdoor", "dry")`
   - `ROOM_ACOUSTICS_PRESET_SPECS`: deterministic acoustic parameter dictionary (e.g., `subtle_room`: `wet_mix=0.10`, `highpass_hz=100`, `hf_rolloff_hz=8500`, `decay_sec=0.35`; `hallway`: `wet_mix=0.15`, `highpass_hz=110`, `hf_rolloff_hz=7500`, `decay_sec=0.85`; `outdoor`: `wet_mix=0.05`, `highpass_hz=90`, `hf_rolloff_hz=9500`, `decay_sec=0.18`; `dry`: `wet_mix=0.0`, `highpass_hz=80`, `hf_rolloff_hz=None`, `decay_sec=0.0`).
   - `resolve_room_acoustics_preset(raw_preset, *, scene_text="")` normalizes `"auto"` deterministically from scene text (hallway/corridor/gym/warehouse -> `"hallway"`, street/park/beach/alley/outdoor -> `"outdoor"`, default -> `"subtle_room"`) and rejects invalid preset strings with `INVALID_ROOM_ACOUSTICS_PRESET` (HTTP 400).
   - Stored on clips (`clip["room_acoustics_preset"]`) and on Precision-Override `dialogue_track` (`room_acoustics_preset`, `ambient_bed_enabled=True`).
4. **Zero Realism LoRA (`r34l1sm`) on Talking Clips (§3.2):**
   - Currently `channels.py:4634`, `5893`, `8506` and `episode_compiler.py:3089` only strip/forbid `r34l1sm` on `dialogue_locked`, `turbo_8step`, and `final_base_zero_lora`.
   - **Edit:** Extend the guard so **every talking clip** (`voice_mode in ("voice_swap", "precision_override")` OR `dialogue_mode == "dialogue_allowed"`) unconditionally disables `use_realism_lora` for that clip and forbids `r34l1sm` in its prompt!
5. **`MISSING_VOICE_STUDIO_REFERENCE` Fail-Fast Verification (EC-06):**
   - Extend `ChannelGCSStore.validate_episode_assets_on_gcs` (`platodoom/channels.py:12317-12432`):
     - For every clip with `voice_mode == "voice_swap"` (and its `voice_swap` target / character-linked `voice_id`), resolve `master_ref_gcs_path` (`refs/voices/<voice_id>/master_ref.wav` or flat `refs/voices/<file>`) and verify via `gcs.head_object(...)` that it exists and `size_bytes > 0` (and verify `rvc_model_gcs_path` if configured).
     - On missing, deleted, or 0-byte reference, raise `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"clip_index": ..., "voice_id": ..., "object_path": ...})` — NEVER silently fall back to unswapped native MiniMax-H3 voice!

### 5.4 Zero Post-Compile Regex Prompt Surgery & Backend `needs_recompile` State Machine (§5.2, EC-11, §7.1 #2)

**Audit Finding on Existing Regex Surgery:**
- **Python backend (`episode_compiler.py`, `channels.py`, `dialogue_assembler.py`):** ZERO post-compile dialogue regex-patching helpers exist.
  - Note: `episode_compiler.py:2565` (`_strip_dialogue_tags`) is a compile-time sanitizer for `non_verbal_only` clips; `episode_compiler.py:3155/3282` appends `build_locked_dialogue_prose_lines` ONLY in zero-LLM Verbatim mode when no `<d>` tags exist yet. Do NOT introduce any post-compile regex patcher in Python.
- **UI JavaScript (`platodoom/films.py:11636` `syncClipPromptToDialogueTrackJS` and `L16006` `recompactClipReferencesAndPrompt`):** This is where post-compile regex stripping/gluing of `<d>...</d>` lines currently lives. Per Blackboard `[seq=#1]`, `platodoom/films.py` is **strictly deferred to Part 2**, which will delete `syncClipPromptToDialogueTrackJS` and wire the UI to the Part 1 backend `needs_recompile` contract below.

**New Backend State Machine Required in Part 1 (`platodoom/channels.py` + `platodoom/episode_compiler.py`):**
1. **`compute_clip_compile_fingerprint(clip: Mapping[str, Any]) -> str` (`channels.py`):**
   - Deterministic SHA-256 hex digest over the clip's compilation-driving inputs: normalized `situation`, `dialogue_mode`, `voice_mode`, `voice_swap` (`voice_id`, `character_ref`, `subject_slot`), `dialogue_track` (`mode`, `dialogue_track_hash`, lines `spoken_text`/`start_offset_sec`/`language`/`speaker_type`/`character_ref`), `voice_references` identities, `references` (`object_path`, `kind`, `frame_role`, `retention_mode`, `keyframe_time_sec`), `num_frames`, `chain_from_previous`, `style_signature`.
2. **`mark_clip_needs_recompile(clip, *, reason="")` & `apply_clip_post_compile_edit(clip, patch)` (`channels.py`):**
   - Mutates/returns a deep copy of `clip` applying dialogue wording, voice binding, `voice_mode`, or `dialogue_track` edits WITHOUT touching `clip["prompt"]` (zero regex surgery!).
   - Sets `clip["needs_recompile"] = True` and `clip["recompile_reason"] = reason` whenever the new `compute_clip_compile_fingerprint(clip)` differs from `clip.get("compiled_input_hash")` (or when explicitly flagged).
3. **`evaluate_clip_recompile_status(clip)` (`channels.py`):**
   - Returns `{"needs_recompile": bool, "reason": str, "compiled_input_hash": ..., "current_input_hash": ...}` — detects BOTH explicit `clip["needs_recompile"] is True` AND silent drift where `compiled_input_hash` was stamped at compile time and later invalidated by an edit.
4. **Stamp on Compile & Reset on Re-Compile (`episode_compiler.py`):**
   - `compile_single_custom_clip`, `_validate_and_hydrate_compiled_clips` (used by `compile_episode_prompts` and `compile_verbatim_episode`), and `reroll_single_clip` all stamp:
     - `clip["needs_recompile"] = False`
     - `clip["recompile_reason"] = ""`
     - `clip["compiled_input_hash"] = compute_clip_compile_fingerprint(clip)`
   - In `reroll_single_clip` (L4451–4483): also relax stale pre-reroll validation when `raw_target_clip.get("needs_recompile")` is True so re-compiling a dirty clip always succeeds cleanly!
5. **Publish / Render Fail-Fast Gate (`channels.py`):**
   - In `validate_episode_manifest(..., reject_stale_clips: bool = False)` (default `False` for draft inspection/reroll, `True` in `ChannelGCSStore.publish_episode_manifest` and explicit publish checks):
     - If ANY clip has `needs_recompile == True` OR (`compiled_input_hash` is present and `!= compute_clip_compile_fingerprint(clip)`), raise `FilmsValidationError("CLIP_NEEDS_RECOMPILE", ..., status_code=400, details={"stale_clip_indices": [...], "reasons": {...}})` — blocking stale publish/render deterministically!

### 5.5 Exact 800-Sample 32 kHz Audio Alignment & Speech-Span `[start_i, end_i]` Metadata Export (`platodoom/dialogue_assembler.py` + `platodoom/channels.py`, §4, EC-09, EC-10)

**Already Present (Reuse):**
- `mix_dialogue_wavs_local` (`dialogue_assembler.py:553–702`) already pads/trims `guide_32k.wav` to exact `T_aud * 800` samples and verifies `sample_count % 800 == 0` via pure-Python RIFF probing.

**Gaps to Add in Part 1:**
1. **Speech-Span & 40 Hz Latent-Token Mask Interval Export (`channels.py` + `dialogue_assembler.py`, §4 #2, EC-09):**
   - Add `compute_dialogue_speech_spans(lines, *, target_audio_tokens, clip_duration_sec)` in `channels.py` (re-exported in `dialogue_assembler.py`):
     - Extracts every line's `[start_offset_sec, end_offset_sec]` (clamped to `[0.0, clip_duration_sec]`), merges overlapping/adjacent intervals (`start_next <= end_prev + 1e-4`), and computes exact 40 Hz token spans:
       - `speech_spans`: `[[round(s, 6), round(e, 6)], ...]` (seconds, e.g., `[[2.5, 7.9]]` for EC-09)
       - `speech_token_spans`: `[[max(0, math.floor(s * 40)), min(T_aud, math.ceil(e * 40))], ...]` (exact `audio_denoise_mask = 0` columns in `(H=2, W=T_40)`)
       - `silent_spans`: complementary intervals in `[0.0, clip_duration_sec]` (`audio_denoise_mask = 1` for native footsteps/room tone!)
       - `audio_vae_crop_input`: `False` (explicitly enforcing ComfyUI `#15972` guard)
   - Emit `speech_spans`, `speech_token_spans`, `silent_spans`, and `audio_vae_crop_input: False` on every validated/assembled `voice_studio_locked` `dialogue_track`, AND persist serialized `speech_spans` + `speech_token_spans` + `audio_vae_crop_input: "false"` in `guide_custom_meta` on GCS (`dialogue_assembler.py:1174-1182`).
2. **Standalone Arbitrary-WAV 800-Sample Alignment Helper (`dialogue_assembler.py`, EC-10):**
   - Add `align_sample_count_800(sample_count: int) -> int` (`((n + 799) // 800) * 800` for `n > 0`) and `align_wav_32k_to_800_samples(input_wav_path, output_wav_path)` (pure-stdlib PCM16/PCM24/PCM32 RIFF reader/padder — zero external deps — that deterministically zero-pads the tail of any 32 kHz WAV whose sample count is not a multiple of `800` samples and verifies `out_samples % 800 == 0` with zero leading samples dropped / `crop_input=False`).

### 5.6 `voice_studio.py` — `master_ref.wav` GCS Path Resolution & `voice_meta.json` Schema Extension (EC-06, EC-16)

**Exact Edits Needed:**
1. **`validate_voice_meta` (`platodoom/voice_studio.py:3075–3257`):**
   - Add optional field `pitch_shift_semitones`:
     - Accepts `None` (default) or finite `int`/`float` (not `bool`) within `[-12.0, +12.0]` (rounded to 3 decimals). Rejects invalid types/bounds with `FilmsValidationError("INVALID_VOICE_META", ..., status_code=400)`.
   - Add optional field `rvc_model_gcs_path`:
     - Accepts `None` / `""` (normalized to `None`) or a validated canonical GCS object path under `refs/voices/<voice_id>/` or `voice_studio/` (using `validate_voice_media_proxy_path`, rejecting traversal/`gs://`/control chars and enforcing `.pth` or `.zip` suffix). Rejects invalid paths with `FilmsValidationError("INVALID_VOICE_META", ..., status_code=400)`.
   - Include both fields in the returned normalized dict (preserving 100% backward compatibility for existing 15-field `voice_meta.json` docs — both default cleanly to `None`).
2. **Persistence & Hydration Call Sites:**
   - `VoiceStudioGCSStore.lock_voice_from_job` (L5134, L5276) & `save_structured_voice` (L5396, L5426): accept optional `pitch_shift_semitones: Optional[float] = None` and `rvc_model_gcs_path: Optional[str] = None` kwargs and pass into `validate_voice_meta`.
   - `VoiceStudioGCSStore.update_voice_meta` (L5609): automatically supports OCC CAS patching of both fields via `validate_voice_meta`.
   - `ChannelGCSStore._item_from_gcs_ref_meta` (`platodoom/channels.py:11545–11595`): hydrate `item["pitch_shift_semitones"]` and `item["rvc_model_gcs_path"]` from `vmeta` so listed voices expose them to Studio & Colab.
3. **`master_ref.wav` GCS Path Resolution & Fail-Fast Verifier (`voice_studio.py`):**
   - Add `resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]`:
     - Structured slug (`voice_id`) -> `{"voice_id": vid, "structured": True, "master_ref_gcs_path": f"refs/voices/{vid}/master_ref.wav", "voice_meta_gcs_path": f"refs/voices/{vid}/voice_meta.json"}`.
     - Explicit `refs/voices/<vid>/master_ref.wav` -> structured resolution.
     - Explicit legacy flat `refs/voices/<file>.<ext>` -> `{"voice_id": None, "structured": False, "master_ref_gcs_path": valid_path, "voice_meta_gcs_path": None}`.
   - Add `verify_voice_studio_reference_on_gcs(gcs_store, voice_id_or_path: str) -> Dict[str, Any]` (and thin wrapper on `VoiceStudioGCSStore`):
     - Resolves canonical path, runs `gcs_store.head_object(master_ref_gcs_path)` (verifying non-null & `size_bytes > 0`), optionally hydrates `voice_meta.json` (and verifies `rvc_model_gcs_path` via `head_object` if configured).
     - Fails fast with `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", ..., status_code=400, details={"voice_id": ..., "object_path": ...})` if missing, deleted, or empty!

### 5.7 Per-Episode Render Profile Default (`turbo_8step` Default <-> `base_20step` Official Stock Base) (§5.3, EC-07, EC-08)

**Exact Edits Needed:**
1. **`platodoom/channels.py:232–328`:**
   - Change `DEFAULT_RENDER_PROFILE_ID: str = "turbo_8step"` (was `"realism_30step"`).
   - In `RENDER_PROFILE_REGISTRY`:
     - `"turbo_8step"`: set `"is_default": True`, `"display_label": "8-Step Turbo (Default)"`.
     - `"base_20step"`: update to official Stock MiniMax-H3 settings per §5.3:
       - `"display_label": "20-Step Base (Max Detail)"`
       - `"steps": 20`
       - `"sampler": "res_multistep"`
       - `"scheduler": "simple"` (**CRITICAL:** was `"beta"` at L299!)
       - `"shift_video": 12.0`, `"shift_audio": 3.0`
       - `"quantization": "int8_convrot"`
       - `"use_realism_lora": False`, `"realism_lora_strength": 0.0`, `"realism_trigger_token": ""`
       - `"is_default": False`
     - `"realism_30step"`: set `"is_default": False` (keep registered for backward compatibility).
   - In `list_render_profiles()` (L6217): put `"turbo_8step"` first, `"base_20step"` second, followed by `"base_30step"` and `"realism_30step"`.
2. **`platodoom/channels.py:6513–6605` (`resolve_effective_render_profile_for_style`):**
   - Preserve `turbo_8step` as the default across BOTH photorealistic AND stylized channels (never force-switch `turbo_8step` to `base_30step` or `realism_30step`!).
   - Keep `base_20step` cleanly honored whenever explicitly requested (`20-Step Base` toggle).
   - Add optional `has_precision_override: bool = False` and `has_talking_clips: bool = False` kwargs (or compute in `validate_episode_manifest`):
     - When `has_precision_override=True` and resolved profile is `turbo_8step`, attach non-blocking advisory flags `precision_override_turbo_advisory = True` and `precision_override_advisory_message = "..."` recommending `base_20step` WITHOUT silently switching the operator's profile (EC-08).
     - When `has_talking_clips=True` and resolved profile has `use_realism_lora=True`, disable Realism LoRA (`use_realism_lora=False` / route to Base Zero-LoRA) per §3.2 so talking clips NEVER run with `r34l1sm`.
3. **`platodoom/visual_styles.py:20` & `platodoom/config.py:115-117`:**
   - Update `DEFAULT_BASE_STEPS: int = 20` (was `30`).
   - Align `platodoom/config.py:115-117` (`DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`): `"render_profile": "turbo_8step"` and `"base_steps": 20`. *(Verify whether `config.py` edits are in-scope or if `get_channel_preferences` should also respect the new default — `config.py` is NOT in the deferred list in Blackboard `[seq=#1]`, so aligning `config.py:115-117` prevents fresh `knightcore` configs from silently overriding `DEFAULT_RENDER_PROFILE_ID` back to `realism_30step`!)*

---

## 5.8 Upstream Callers, Downstream Consumers & Impacted Existing Tests

### Callers & Consumers That Must Stay Contract-Compatible
| Caller / Consumer File | Status in Part 1 | Touched Part 1 Interfaces | Compatibility Notes |
|---|---|---|---|
| `platodoom/films.py` | **DEFERRED (Part 2)** | Calls `compile_single_custom_clip`, `compile_episode_prompts`, `reroll_single_clip`, `assemble_clip_dialogue_track`, `publish_episode_manifest`, `get_channel_preferences`, `validate_voice_meta` | Keep all new parameters on Part 1 functions **optional with sensible defaults** so `films.py` continues importing and executing cleanly until Part 2 updates the UI/routes! |
| `platodoom/gemini_compiler.py` | Unchanged | Calls `compile_single_custom_clip` (L808), `validate_episode_manifest`, `resolve_effective_render_profile_for_style` | Public website (`{Public TikTok-Style Website}`) passes explicit `render_profile` (`realism_30step` / `base_30step` / `turbo_8step`) and `ref_image_size`; keep `compile_single_custom_clip` backward-compatible with its existing kwargs (FS-046 §5.3 #3). |
| `platodoom/films_colab.py` | **DEFERRED (Part 3)** | Imports `DEFAULT_RENDER_PROFILE_ID`, `is_dialogue_track_locked`, calls `ensure_episode_dialogue_tracks_assembled`, reads `episode["render_profile"]`, `episode["ref_image_size"]` | Exporting `"ref_image_max_edge_px"`, `"voice_mode"`, `"voice_swap"`, `"room_acoustics_preset"`, and `dialogue_track["speech_spans"]` as additive fields on `episode.json` gives Part 3 clean typed inputs without breaking existing readers. |
| `platodoom/batch_queue.py` & `platodoom/web_api.py` | **DEFERRED** | Read `episode.json` and `render_profile` | Keep `realism_30step` and `base_30step` registered in `RENDER_PROFILE_REGISTRY` so legacy queued episodes continue validating cleanly. |

### Existing Test Suites With Pre-FS-046 Assertions Requiring Intentional Reconciliation
The following existing unit tests assert pre-FS-046 behaviors that are **explicitly superseded** by FS-046 Part 1 and will need targeted updates alongside the new FS-046 Part 1 test suite:
1. **`tests/test_fs028_visual_styles_and_zero_lora.py`:**
   - L483–493, L635, L710, L984–1016: asserted raw `person` refs under stylized channels defaulted to `partially_preserved` and rejected `fully_preserved` (superseded by FS-046 §2.2 — `person` now defaults to `fully_preserved`; `set` / `prop` raw refs remain `partially_preserved`).
   - L1365–1380: asserted `resolve_ref_image_size` returned `"match"` for raw refs under stylized channels (superseded by FS-046 §2.2 — character-bearing episodes default to `"max"` capped at `<= 1536 px`).
   - Note: L1203, L1324 test Colab notebook graph generation (`scheduler == "beta"`) in `films_colab.py` — do NOT touch `films_colab.py` in Part 1; verify whether those tests read `RENDER_PROFILE_REGISTRY["base_20step"]["scheduler"]` or hardcoded notebook JSON.
2. **`tests/test_fs030_visual_retention_controls.py`:**
   - L196, L205: asserted raw `person` under stylized PS2 resolved `locked_marker == "partially_preserved"` and emitted `high_conflict_advisory == "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"` (superseded by FS-046 §2.2).
   - Check hardcoded test fixture prompts containing `"hair"`, `"outfit"`, `"face"` if the fabricated-anatomy validator runs globally vs. strictly when `enforce_appearance_neutrality=True` or on `compile_*` outputs! **Design recommendation:** Make `find_fabricated_anatomy_terms` enforced unconditionally in `episode_compiler.py` (`_build_clip_ref2va_prompt` for all compiled prompts, exempting terms explicitly present in operator `situation`/`premise`/`raw_prompt`), and opt-in (`enforce_appearance_neutrality: bool = False` default on low-level `validate_ref2va_prompt` for legacy hand-crafted test prompts, `True` on `compile_*` and when `operator_text` is provided) OR update legacy fixtures cleanly — planner should lock this boundary carefully!
3. **`tests/test_fs041_part1_voice_studio_contracts_and_store.py`:**
   - Confirm `validate_voice_meta` optional fields (`pitch_shift_semitones=None`, `rvc_model_gcs_path=None`) do not break any exact-key-count assertions on `voice_meta.json`.
4. **`tests/test_fs043_part2_dialogue_timeline_and_compiler.py`:**
   - Verify additive `speech_spans`, `speech_token_spans`, `silent_spans`, `audio_vae_crop_input=False` on `dialogue_track` remain 100% compatible with existing `dialogue_track_hash` tests (do NOT change the existing `compute_dialogue_track_hash` tuple so cached GCS WAVs stay valid!).
5. **Any test asserting `DEFAULT_RENDER_PROFILE_ID == "realism_30step"` or default `knightcore` profile:**
   - Check `tests/test_fs028*`, `tests/test_batch_storage_and_compiler.py`, `tests/test_fs043_part3*`, `tests/test_fs035*` when switching `DEFAULT_RENDER_PROFILE_ID` to `"turbo_8step"` and `config.py:115` to `"turbo_8step"`.
