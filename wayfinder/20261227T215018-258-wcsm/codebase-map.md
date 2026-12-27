# Codebase & Runtime Dataflow Map — FS-043 Part 3 of 4
**Run ID:** `20261227T215018-258-wcsm`  
**Branch:** `agent/codebase-mapper-20261227T215018-258-wcsm`  
**Specification:** [functional_specification_043.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T215018-258-wcsm/functional_specification_043.md) (`§2.1–§2.2 [UI]`, `§3.1–§3.2 [API/UI]`, `§7.1–§7.2`, `EC-01..EC-09`, `EC-13`, `EC-16`)  
**Authoritative Glossary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T215018-258-wcsm/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Current Project Shape, Scope Boundaries & Entry Points

### 1.1 Partition Context & Hard File Boundaries
FS-043 is split into 4 sequential parts. **Part 1** (`bb87f96`) and **Part 2** (`edc064e`) are already merged on `main` and present in this worktree. **Part 3** owns the local `platodoom films` Studio HTTP API & UI bridge + live Playwright E2E verification. **Part 4** (Colab Episode/Batch notebooks) is strictly deferred.

| Zone | Files | Part 3 Ownership |
|---|---|---|
| **Primary Part 3 Edit Targets** | `platodoom/films.py` (28,263 lines — local loopback HTTP server `FilmsLocalServer`, embedded Studio HTML/CSS/single `<script>` UI), `platodoom/films_colab.py` (minimal targeted fix in `_align_manifest_for_target_profile` & `stage_episode_colab_notebook` to stop injecting `r34l1sm` / `+ audio reference` on `voice_studio_locked` clips), new `tests/test_fs043_part3_*.py` | **IN SCOPE** |
| **Merged Part 1 & Part 2 Domain Modules (Reuse Only — Do NOT Re-Architect)** | `platodoom/voice_studio.py` (5,740 lines), `platodoom/dialogue_assembler.py` (1,274 lines), `platodoom/channels.py` (13,115 lines), `platodoom/episode_compiler.py` (5,854 lines), `platodoom/batch_queue.py` (2,597 lines) | **READ / REUSE ONLY** |
| **Strictly Forbidden / Out of Scope** | `notebooks/*.ipynb`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/watermark.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle` | **DO NOT TOUCH** |

### 1.2 Active Entry Points & Runtime Environment
- **Local Studio Server:** `platodoom/films.py::FilmsLocalServer` (`L23326-L27610`), launched via `platodoom films` (`bin/platodoom.mjs` -> `platodoom/cli.py` -> `platodoom/films.py::run_films_cli`).
  - Serves single-page Studio HTML via `_render_studio_html(csrf_token, port)` (`platodoom/films.py`, embedded HTML `L5950-L8195`, embedded single `<script>` `L8195-L22760`).
  - Loopback security: `Host` allowlist (`127.0.0.1`/`localhost`), `Origin` check, `HttpOnly` session cookie (`_has_valid_session_cookie`), and `X-Platodoom-CSRF` header check (`_has_valid_csrf`) on all mutating `/api/*` requests.
- **Verified Local Verification Tooling (Empirical Check):**
  - Default `python3`: `/opt/homebrew/bin/python3` (**no `playwright` installed**).
  - Playwright-enabled Python: **`/opt/anaconda3/bin/python3`** (`playwright` verified at `/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`). Downstream verification MUST run Playwright E2E tests with `/opt/anaconda3/bin/python3` so `Test*PlaywrightE2E` executes live against Chromium instead of being skipped!
  - Node.js JS syntax/parity checker: `/opt/homebrew/bin/node` (`v24.9.0`, used for `node --check` and Node-vs-Python parity harnesses).
  - Local audio mastering tools: `/opt/homebrew/bin/ffmpeg` and `/opt/homebrew/bin/ffprobe` (used by `platodoom/dialogue_assembler.py` and `platodoom/voice_studio.py::trim_wav_bytes_excerpt`).

---

## 2. End-to-End Runtime Dataflow & Storage (`{GCS Single Source of Truth}`)

### 2.1 `{GCS Single Source of Truth}` Object Layout
All persisted Studio state lives under `gs://<bucket>/`:
- **Voice Studio Control Plane & Takes:**
  - `voice_studio/session/active.json` (Colab worker heartbeat: `state`, `gpu_name`, `gpu_vram_gib`, `gpu_tier`, `active_engine`, `active_job_id`, `details.allow_lora`; stale after `45.0s`)
  - `voice_studio/session/control.json` (shutdown request)
  - `voice_studio/uploads/<upload_id>_<filename>` (raw uploaded recordings)
  - `voice_studio/inbox/<job_id>.json` (FIFO job pointer)
  - `voice_studio/jobs/<job_id>/job.json` (authoritative job record: `job_type`, `engine`, `synthesis_mode`, `voice_id`, `target_clip_duration_sec`, `target_num_frames`, `params`, `outputs[]` with `duration_sec`, `sample_rate`, `clip_fit`, `detected_transcript`, `detected_language`, `detected_word_count`, `asr_model_id`, `asr_warning_code`, `asr_warning_message`)
  - `voice_studio/jobs/<job_id>/outputs/take_NN.wav` / `cleaned.wav`
- **Voice Library (`refs/voices/`):**
  - Structured: `refs/voices/<voice_id>/master_ref.wav`, `voice_meta.json` (authoritative `default_character_ref`, `ref_text`, `duration_sec`, `language`, `display_name`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `updated_at`), optional `qwen_prompt_{1b7,0b6}.pt`, `lora/{lora_weights.safetensors,lora_config.json}`.
  - Legacy flat: `refs/voices/<filename>.<ext>` (backward compatible).
- **Character References (`refs/people/`):**
  - `refs/people/<filename>` — linked to voices via `voice_meta.json["default_character_ref"]`.
- **Episode Manifests & Assembled Clip Dialogue Tracks:**
  - `channels/<channel_id>/episodes/<episode_id>/episode.json` (contains `clips[]`, each optionally carrying `dialogue_track` per §4.2)
  - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_master_48k.wav` (`48,000 Hz`, 2 ch, exact `T_aud * 1200` samples, custom GCS metadata: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate`, `channels`, `measured_lufs`, `measured_true_peak_dbfs`)
  - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<index_token>_guide_32k.wav` (`32,000 Hz`, 2 ch, exact `T_aud * 800` samples, `% 800 == 0`)

### 2.2 Voice Studio Runtime Dataflow
1. **Cleanup & Auto-ASR:** Browser uploads raw recording -> `POST /api/voice-studio/uploads` -> submits `POST /api/voice-studio/jobs` (`voice_cleanup`) -> Colab worker produces `cleaned.wav` + Whisper `detected_transcript` (or explicit `asr_warning_code: ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`) -> UI polls `GET /api/voice-studio/jobs/<job_id>` -> auto-populates `#vocCleanupRefTextInput` -> operator optionally trims (`trim_start_sec`, `trim_end_sec`) and locks via `POST /api/voice-studio/voices/<voice_id>/lock` (or `/jobs/<job_id>/lock-voice`) -> `VoiceStudioGCSStore.lock_voice_from_job(...)`.
2. **On-Demand Repair ASR:** Operator clicks `Auto-Transcribe` on a Voice Library card or Edit Voice modal -> `POST /api/voice-studio/jobs` (`job_type: "voice_transcribe"`, `voice_id`, `apply_to_voice_meta: true`) -> Colab updates `voice_meta.json["ref_text"]` atomically & invalidates stale Qwen3 `.pt` cache -> UI refreshes voices.
3. **Synthesis & Takes Library:** Default mode `VoxCPM2 Controllable` (`controllable_clone`, zero transcript required), default clip window `None` (`null`). When `VoxCPM2 Ultimate` or `Qwen3-TTS 1.7B-Base` ICL is selected, live speaking-rate pill & backend `validate_transcript_duration_sanity` enforce `0.75..5.5 wps` (Latin) / `1.2..11.0 cps` (CJK) on clips `>= 6.0s` (`HTTP 400 TRANSCRIPT_DURATION_MISMATCH`). Completed `voice_synthesize` jobs preserve WAVs regardless of optional target window overflow (`clip_fit.fits == false`, non-blocking badge), appear in Audition Deck with primary **`Send to Episode Clip`** + secondary **`Save Take as New Voice Ref`**, and are queryable via `GET /api/voice-studio/dialogue-takes`.

### 2.3 Episode Studio (`{Custom Clip Builder}`) Dialogue-to-Publish Dataflow
1. **Character ↔ Voice Binding:** `GET /api/channels/<cid>` loads `people[]` and `voices[]`. Attached `person` chips in both the Custom Clip Composer (`#ccSelectedSlotsStrip`) and clip cards (`.ref-pills`) resolve their bound voice via `default_character_ref`, display an inline badge (`Voice: <Name>` / `No voice linked`), and allow inline assignment via `PATCH /api/voice-studio/voices/<voice_id>` (`{default_character_ref, clear_previous_owner: true}`).
2. **Per-Clip Dialogue Timeline Authoring:** Inside each clip card's collapsible `Dialogue Track (Voice Studio)` editor:
   - Operator attaches lines via **Pick Existing Take** (`GET /api/voice-studio/dialogue-takes`, works 100% offline) or **Generate Line Inline** (`GET /api/voice-studio/status` live check -> `POST /api/voice-studio/jobs` -> poll `GET /api/voice-studio/jobs/<job_id>` -> attach take; shows non-crashing offline prompt + launch shortcut when Colab worker is stopped).
   - Lines bind to an attached clip character (`speaker_type: "character"`, `character_ref: "refs/people/..."`) or `Off-screen Narrator` (`speaker_type: "off_screen_narrator"`, `character_ref: null`), with auto-sequenced `start_offset_sec` (`0.25s` first line, `prev.end + 0.30s` subsequent; editable for deliberate overlap), `gain_db` (`-6..+6 dB`), language enum, reorder/delete, and visual Timeline Fit Bar + 1-click **Resize Clip to Fit** across standalone (`124f/243f/362f`) and FS-042 `51m` chained (`102f/153f/204f/255f/306f`) tiers.
3. **Local FFmpeg Assembly & Browser Preview:** `POST /api/channels/<cid>/dialogue/assemble` invokes `platodoom.dialogue_assembler.assemble_clip_dialogue_track(...)` -> writes `master_48k.wav` & `guide_32k.wav` to GCS -> returns canonical `dialogue_track` + `preview_url` (`/api/channels/<cid>/assets/<encoded_master_id>/media?v=<gen>`, streamed via range-capable `_stream_gcs_media_to_handler`).
4. **Prompt Compilation / Re-Roll:**
   - `POST /api/channels/<cid>/clips/compile` passes `dialogue_track` to `compile_single_custom_clip(...)` (Part 2).
   - `POST /api/channels/<cid>/reroll-clip` passes `draft` (and optional `dialogue_track`) to `reroll_single_clip(...)` (Part 2).
   - Both force `dialogue_mode="dialogue_allowed"`, `voice_references=[]`, `[reference generation]` without `+ audio reference`, zero `r34l1sm`, zero negative `"no subtitles"` phrasing, and exact chronological `<d>[Language] ...</d>`.
5. **Publish / Colab Launch / Batch Enqueue:**
   - `POST /api/channels/<cid>/episodes/publish` -> `ChannelGCSStore.publish_episode_manifest(cid, manifest)`
   - `POST /api/channels/<cid>/colab/launch` -> `launch_episode_on_colab` -> `stage_episode_colab_notebook` -> `_align_manifest_for_target_profile` -> `publish_episode_manifest`
   - `POST /api/channels/<cid>/batch/enqueue` & `POST /api/batch/enqueue` -> `_align_manifest_for_target_profile` -> `enqueue_studio_episode_job` -> `publish_episode_manifest`
   - `publish_episode_manifest` (`platodoom/channels.py:12465-12488`) **already** calls `ensure_episode_dialogue_tracks_assembled(...)` for every dirty/unassembled `voice_studio_locked` clip, re-validates with `require_assembled_dialogue=True`, and fails fast before writing `episode.json`!

---

## 3. Existing Merged Modules & Functions to Reuse (Zero Duplication)

### 3.1 `platodoom/voice_studio.py` (Merged Part 1 — Reuse Directly)
- **Constants (`L197-L271`):**
  - `MINIMAX_H3_ALL_CLIP_TIERS` (8 dicts: standalone `5s/124f`, `10s/243f`, `15s/362f`; continuation `4.25s/102f`, `6.375s[6.38s]/153f`, `8.5s/204f`, `10.625s[10.63s]/255f`, `12.75s/306f`, each with `mode`, `duration_sec`, `num_frames`, `max_audio_sec`, `label`, `aliases_sec`)
  - `LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC = 15.0`
  - `TRANSCRIPT_SANITY_MIN_DURATION_SEC = 6.0`, `TRANSCRIPT_LATIN_MIN_WPS = 0.75`, `TRANSCRIPT_LATIN_MAX_WPS = 5.5`, `TRANSCRIPT_CJK_MIN_CPS = 1.2`, `TRANSCRIPT_CJK_MAX_CPS = 11.0`
  - `VALID_VOICE_JOB_TYPES` (includes `"voice_transcribe"`), `LIVE_VOICE_SESSION_STATES` (includes `"transcribing"`)
- **Pure Validators & Evaluators:**
  - `evaluate_transcript_duration_sanity(transcript: str, reference_duration_sec: Optional[float]) -> Dict[str, Any]` (`L889-L1011`): returns `{ok, enforced, code, direction, reference_duration_sec, script_class, unit, count, rate, min_rate, max_rate, message}`.
  - `validate_transcript_duration_sanity(transcript, reference_duration_sec)` (`L1014-L1027`): raises `FilmsValidationError("TRANSCRIPT_DURATION_MISMATCH", ..., status_code=400, details=res)`.
  - `validate_voice_transcribe_request(payload)` (`L2700-L2763`): validates `voice_id` / `source_gcs_path`, `apply_to_voice_meta`, `language`.
  - `validate_voice_studio_job_request(payload)` (`L2851-L3076`): unified validator already supporting `voice_transcribe`, all 8 clip tiers (defaulting to `None, None`), and `TRANSCRIPT_DURATION_MISMATCH`.
  - `evaluate_clip_duration_compatibility(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None) -> Dict[str, Any]` (`L3432-L3566`): **non-throwing** evaluator returning `{ok, gated, fits, audio_duration_sec, target_clip_duration_sec, target_num_frames, target_tier_mode, target_tier_label, max_allowed_sec, safety_margin_sec, excess_sec, headroom_sec, recommended_clip_duration_sec, recommended_num_frames, recommended_tier_label, warning_code, message}`.
  - `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (`L3569-L3641`): strict throwing gate (keep wired to `/api/voice-studio/check-clip-duration` for FS-041 Part 3 test compatibility).
  - `resolve_default_voice_for_character(voices, character_ref)` (`L3644-L3697`): resolves single winning default voice + conflict metadata.
- **`VoiceStudioGCSStore` Methods:**
  - `create_job(payload)` (`L4401-L4671`): already supports `voice_transcribe`, hydrates `voice_meta.json` `duration_sec` unconditionally (BUG-03), and enforces `TRANSCRIPT_DURATION_MISMATCH` for both structured and flat voices.
  - `list_dialogue_takes(*, voice_id=None, character_ref=None, q=None, limit=50)` (`L4809-L4971`): single `list_voices()` + `list_jobs()` pass (zero `head_object()` fan-out), returns `{ok, takes, count, total_matched, limit}` with all §3.2 fields (`take_id`, `job_id`, `take_index`, `gcs_object_path`, `preview_url`, `download_url`, `voice_id`, `voice_display_name`, `default_character_ref`, `engine`, `synthesis_mode`, `spoken_text`, `language`, `duration_sec`, `sample_rate`, `measured_lufs`, `measured_true_peak_dbfs`, `clip_fit`, `created_at`).
  - `lock_voice_from_job(job_id, *, voice_id, display_name, output_index=0, ref_text=None, language=None, default_character_ref=None, raw_upload_gcs_path=None, overwrite=False, trim_start_sec=None, trim_end_sec=None, clear_previous_owner=False, ffmpeg_bin=None)` (`L5119-L5392`).
  - `list_voices()` (`L5509-L5544`): attaches `exceeds_legacy_h3_voice_ref_cap` and `valid_for_voice_studio_dialogue`.
  - `update_voice_meta(voice_id, updates, *, clear_previous_owner=None)` (`L5563-L5651`): OCC CAS update popping `clear_previous_owner` from `updates`, invalidating stale Qwen3 `.pt` cache on `ref_text` edits, and returning `cleared_previous_owner_voice_ids`, `ref_text_changed`, `invalidated_qwen_prompt_paths`.

### 3.2 `platodoom/dialogue_assembler.py` (Merged Part 2 — Reuse Directly)
- `assemble_clip_dialogue_track(gcs_store, *, channel_id, episode_id, clip_index, visual_references, lines, target_frame_count=None, num_frames=None, chain_from_previous=False, continuation=None, audio_policy="studio_dialogue_only", force_reassemble=False, gcs_output_prefix=None, ffmpeg_bin=None, ffprobe_bin=None) -> Dict[str, Any]` (`L826-L1217`):
  - Returns `{ok, dialogue_track, cache_hit, total_spoken_end_sec, clip_duration_sec, remaining_margin_sec, dialogue_track_hash, master_meta, guide_meta, measured_lufs, measured_true_peak_dbfs, assembly_ms}`.
  - Raises `FilmsValidationError` (`HTTP 400`) for `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_AUDIO_MISSING`, `DIALOGUE_DURATION_MISMATCH`, `DIALOGUE_EXCEEDS_CLIP_WINDOW` (including exact overflow & recommended frame tier in `details`).
- `ensure_episode_dialogue_tracks_assembled(gcs_store, manifest, *, gcs_output_prefix=None, ffmpeg_bin=None, ffprobe_bin=None) -> Dict[str, Any]` (`L1220-L1274`).

### 3.3 `platodoom/channels.py` & `platodoom/episode_compiler.py` (Merged Part 2 — Reuse Directly)
- `platodoom/channels.py`:
  - `is_dialogue_track_locked(dialogue_track) -> bool` (`L2721-L2726`)
  - `resolve_dialogue_timeline_spec(target_frame_count, *, chain_from_previous=False)` (`L2729-L2785`)
  - `recommend_fitting_frame_tier(required_end_sec, *, chain_from_previous=False)` (`L2788-L2821`)
  - `validate_dialogue_track(...)` (`L3185-L3810`)
  - `validate_ref2va_prompt(..., dialogue_track=None)` (`L5416-L5969`): **strictly rejects `r34l1sm` (`FORBIDDEN_PROFILE_COMBO`, `L5894-L5900`), `<Audio N>` (`INVALID_AUDIO_SLOT`), negative subtitle phrasing (`FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING`), and paraphrased/dropped `<d>` lines on `voice_studio_locked` clips!**
  - `ChannelGCSStore.publish_episode_manifest(channel_id, manifest, *, gcs_output_prefix=None)` (`L12434-L12518`): **already auto-assembles dirty `dialogue_track` clips** via `ensure_episode_dialogue_tracks_assembled` and validates with `require_assembled_dialogue=True`.
  - `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` (`L12317-L12432`): already verifies assembled `master_48k.wav` and `guide_32k.wav` exist in GCS for locked clips (`L12376`).
- `platodoom/episode_compiler.py`:
  - `compile_single_custom_clip(..., dialogue_track=None, ...)` (`L5288-L5854`): already validates `dialogue_track`, enforces `voice_references=[]` & `dialogue_mode="dialogue_allowed"`, formats verbatim `<d>` lines without `r34l1sm` or `<Audio N>`, and checks prompt integrity.
  - `compile_episode_prompts(request, ...)` (`L4034-L4344`) & `reroll_single_clip(request, ...)` (`L4347-L5059`): already support `dialogue_track` / `clip_dialogue_tracks`.

### 3.4 Existing Media Streaming & Server Utilities in `platodoom/films.py`
- `GET /api/channels/<cid>/assets/<encoded_id>/media` (`L25505-L25517`) & `GET /api/files/<encoded_id>/media` (`L24887-L24897`) -> `owner._stream_gcs_media_to_handler(...)` (`L23908-L23968`): already supports HTTP `GET`/`HEAD` + `Range`/`If-Range` (`206 Partial Content` / `416`) for ANY GCS object encoded via `platodoom.gcs_storage.encode_object_id(gcs_object_path)` — reuse directly for `preview_url` returned by `POST /api/channels/<cid>/dialogue/assemble` (`master_48k.wav` under `channels/<cid>/episodes/<ep_id>/dialogue/`), keeping `/api/voice-studio/media` strictly scoped to `voice_studio/` & `refs/voices/` (preserving HTTP 403 security invariant!).

---

## 4. Required Code Edits, Additions, Callers & Regression Hazards

### 4.1 Backend HTTP API & Server Fixes (`platodoom/films.py` + `platodoom/films_colab.py`)

| # | File & Location | Required Change | Upstream Callers / Downstream Consumers |
|---|---|---|---|
| **B-01** | `platodoom/films.py` (`~L27454`, Voice Studio routes) | **Add `GET /api/voice-studio/dialogue-takes`:** Parse `voice_id`, `character_ref`, `q`, `limit` (`1..200`, default `50`). When GCS unconfigured return `{ok: True, configured: False, takes: [], count: 0, total_matched: 0, limit}`. Otherwise call `owner._get_voice_studio_store().list_dialogue_takes(...)`. | Voice Studio Audition Deck / Episode Studio `{Custom Clip Builder}` "Pick Existing Take" modal/drawer (§3.2, §7.1 #1, EC-13). |
| **B-02** | `platodoom/films.py` (`L23166`, `L23185-L23254`, `L27113-L27150`) | **Harden Voice Studio status, job enrichment & `/validate`:** (a) Add `"transcribing"` to `is_busy` in `_normalize_voice_studio_gpu_status`; export `minimax_all_clip_tiers` (all 8 tiers from `MINIMAX_H3_ALL_CLIP_TIERS`), `transcript_sanity` thresholds, and `legacy_h3_max_voice_ref_sec: 15.0` inside `contracts` (keep `minimax_clip_tiers` intact for FS-041 tests). (b) Update `_enrich_voice_studio_job` to use non-throwing `evaluate_clip_duration_compatibility(...)` (preserving worker `out["clip_fit"]` when present and populating both `clip_fit` and `clip_duration_check` without throwing on overflow — EC-04). (c) In `POST /api/voice-studio/validate`, if `voice_id` is supplied and `reference_duration_sec`/`prompt_duration_sec` are omitted while GCS is configured, hydrate `duration_sec` from `voice_meta.json` so `/validate` catches `TRANSCRIPT_DURATION_MISMATCH` identically to `POST /api/voice-studio/jobs` (EC-01, EC-02); keep `POST /api/voice-studio/check-clip-duration` strict 400 contract intact! | Voice Studio UI polling (`loadVoiceStudioStatus`, `loadVoiceStudioJobs`, `pollActiveVoiceStudioJob`), live speaking-rate validation, FS-041 Part 3 tests. |
| **B-03** | `platodoom/films.py` (`L24105-L24161`, `_lock_voice_from_job_enriched`) | **Forward optional trim & one-to-one owner params:** Parse/validate optional `trim_start_sec`, `trim_end_sec` (numbers or `None`), and `clear_previous_owner` (bool, default `False`) and pass them to `store.lock_voice_from_job(...)`. (Note: `PATCH /api/voice-studio/voices/<voice_id>` at `L27504` already passes `body` including `clear_previous_owner` into `store.update_voice_meta(key, body)`!) | `POST /api/voice-studio/jobs/<job_id>/lock-voice`, `POST /api/voice-studio/voices/<voice_id>/lock`, Lock Voice UI modal & Quick Clone lock flow (§2.1 #3, §3.1). |
| **B-04** | `platodoom/films.py` (inside `ch_route_m` `L24931-L26188`) | **Add `POST /api/channels/<channel_id>/dialogue/assemble`:** Reject Character Swap (`CHANNEL_KIND_MISMATCH`). Parse `episode_id`, `clip_index` (`_parse_strict_clip_index`), `visual_references` (or `references`), `lines`, `target_frame_count`, `num_frames`, `chain_from_previous`, `continuation`, `audio_policy`, `force_reassemble`, `gcs_output_prefix`. Call `assemble_clip_dialogue_track(owner._get_gcs_store(), channel_id=cid, ...)`. Attach `preview_url` (`/api/channels/{cid}/assets/{encode_object_id(master_path)}/media?v={master_gen}`), `download_url`, and `guide_preview_url`. Return HTTP 200 payload per §7.1 #3, or propagate structured HTTP 400 (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, `DIALOGUE_AUDIO_MISSING`, `DIALOGUE_DURATION_MISMATCH`) with recommended frame tier `details`. | Episode Studio `{Custom Clip Builder}` "Assemble & Preview Clip Dialogue" button (§4.3, §7.1 #3, EC-05..EC-09). |
| **B-05** | `platodoom/films.py` (`L25352-L25403`, `POST /api/channels/<cid>/clips/compile`) | **Forward `dialogue_track` into `compile_single_custom_clip`:** Pass `dialogue_track=body.get("dialogue_track")` (and `voice_references=[]` if `is_dialogue_track_locked(body.get("dialogue_track"))`). | Episode Studio `compileAndAddCustomClip()` (§5, §7.1 #4, EC-09). |
| **B-06** | `platodoom/films.py` (`L24956-L24964`, `GET /api/channels/<cid>`) | **Enrich channel `voices[]` with EC-16 metadata:** Ensure every voice item returned by `GET /api/channels/<cid>` includes `exceeds_legacy_h3_voice_ref_cap` (`duration_sec > 15.0`), `valid_for_voice_studio_dialogue: True`, and `preview_url`/`download_url` via `_enrich_voice_studio_voice`, without modifying `platodoom/channels.py`. | Episode Studio `loadKnightcoreChannel()`, character voice badges, legacy `<Audio>` picker warnings (EC-16). |
| **B-07** | `platodoom/films_colab.py` (`L1211-L1265`, `_align_manifest_for_target_profile` & `L1358-L1375`, `stage_episode_colab_notebook`) | **CRITICAL ROOT-CAUSE FIX — Stop injecting `r34l1sm` / `+ audio reference` on dialogue-locked clips!** Currently, launching (`POST /api/channels/<cid>/colab/launch`) or batch-enqueuing (`POST /api/channels/<cid>/batch/enqueue`, `POST /api/batch/enqueue`) under default `realism_30step` (`use_realism_lora=True`) injects `r34l1sm` into EVERY clip, causing `publish_episode_manifest -> validate_ref2va_prompt` (`channels.py:5894`) to crash with `HTTP 400 FORBIDDEN_PROFILE_COMBO`! Fix `_align_manifest_for_target_profile` to check `clip_locked = is_dialogue_track_locked(clip.get("dialogue_track"))`; when locked, set `clip_use_realism = False` (strip `r34l1sm`), `has_voices = False`, and `clip["voice_references"] = []`. Also in `stage_episode_colab_notebook` (`publish_first=False` path `L1358-L1375`), if `loaded_ep` contains any locked `dialogue_track` clip that is dirty/unassembled, assemble & re-publish or fail fast via `validate_episode_manifest(..., require_assembled_dialogue=True)` before staging! | `POST /api/channels/<cid>/colab/launch`, `POST /api/channels/<cid>/batch/enqueue`, `POST /api/batch/enqueue`, `launch_episode_on_colab` (§7.1 #4, EC-09, EC-15). |
| **B-08** | `platodoom/films.py` (`L25781-L25797`, `POST /api/channels/<cid>/reroll-clip`) | **Minor hygiene guard:** Skip auto-injecting fallback `voices` list when `is_dialogue_track_locked(target_clip_obj.get("dialogue_track"))` (defense-in-depth alongside `reroll_single_clip`'s existing `dialogue_track` handling). | `rerollKcClip()` in Episode Studio. |

### 4.2 Voice Studio UI Hardening Edits (`platodoom/films.py` HTML `L7535-L8195`, CSS `L5970-L6110`, JS `L20940-L22760`)
1. **Default Cloning Mode = `VoxCPM2 Controllable` (§2.1 #1):**
   - Switch default `.active` button in `#vocPanelSynthesize` (`L7711-L7713`) from `vocSynthModeUltimateBtn` to `vocSynthModeControllableBtn`, and default `vocState.synthMode` (`L20969`) from `"ultimate_clone"` to `"controllable_clone"`.
   - Preserve exact DOM IDs (`vocSynthModeUltimateBtn`, `vocSynthModeControllableBtn`, `vocSynthModeQwenBaseBtn`).
   - Show clear mode copy: Controllable = audio-only (no transcript required); Ultimate / Qwen3-TTS 1.7B-Base ICL = requires exact word-for-word transcript (`0.0s` to end).
2. **Default Clip Window = `None (No clip gate)` + All 8 Tiers + Non-Destructive Fit UI (§2.1 #2, EC-04):**
   - Set `<option value="" selected>None (No clip gate)</option>` on `#vocSynthClipTierSelect` (`L7764-L7769`) and add `<optgroup label="Standalone">` (`5s/124f`, `10s/243f`, `15s/362f`) + `<optgroup label="Chained Continuation (FS-042 51m)">` (`4.25s/102f`, `6.38s/153f`, `8.50s/204f`, `10.63s/255f`, `12.75s/306f`).
   - Update `VOC_CLIP_LIMITS` (`L20952`), `renderVocClipFitPreview` (`L21520`), `submitVocSynthJob` (`L22284`, sending `target_clip_duration_sec` / `target_num_frames` only when non-empty), and take badges in `renderVocJobsList` (`L21765-L21779`) to read `out.clip_fit || out.clip_duration_check` and show non-blocking `Overflow +X.XXs · Recommend <tier>` while keeping WAV audio fully playable.
3. **Clear Workflow Separation in `#vocPanelCleanLora` + Optional Lock Trim (§2.1 #3):**
   - Remove sequential `1.` / `2.` headings (`L7785`, `L7807`) and split `#vocPanelCleanLora` into two distinct visual cards/sections: **Quick Voice Clone (1 clip, 3–30s; 5–12s recommended — no LoRA needed)** and **Optional Own-Voice LoRA Fine-Tuning (multiple 3–30s clips >= 60s, recommended 5–10 min)** (preserve all existing DOM IDs: `vocCleanupUploadZone`, `vocCleanupRunBtn`, `vocCleanupResultWrap`, `vocCleanupRefTextInput`, `vocCleanupLockBtn`, `vocLoraT4GuardBanner`, `vocLoraClipUploadZone`, `vocLoraDurationMeter`, `vocLoraSubmitBtn`).
   - Add optional **Trim Excerpt** inputs (`trim_start_sec`, `trim_end_sec`, `3.0–30.0s`, highlighting `5–12s` optimal) in `#vocCleanupResultWrap` and/or `#vocLockModal` and send them in `submitVocLockVoice()` (`L22449`) alongside `clear_previous_owner`.
4. **Auto-ASR Pre-Population, Live Speaking-Rate Pill & 1-Click Auto-Transcribe (§2.2, EC-01..EC-03, EC-16):**
   - Add deterministic JS helper `evaluateTranscriptSanityJS(text, durationSec)` mirroring Part 1's `evaluate_transcript_duration_sanity` (`>= 6.0s`: Latin `0.75–5.5 wps`, CJK `1.2–11.0 cps`) and render a live status pill under `#vocSynthRefTextInput`, `#vocCleanupRefTextInput`, `#vocLockRefTextInput`, and `#vocEditRefTextInput`.
   - In `renderVocCleanLoraPanel` (`L21576`) & `pollActiveVoiceStudioJob` (`L21955`): when a `voice_cleanup` job completes, auto-populate `#vocCleanupRefTextInput` once per `job_id` from `out0.detected_transcript` (clearing stale text if empty!), display `Auto-transcribed (Whisper)` chip, and display explicit non-silent warning banner if `out0.asr_warning_code` (`ASR_EMPTY_TRANSCRIPT` / `ASR_UNAVAILABLE`) is present (EC-03).
   - Add `transcribing` state label in `formatVocSessionLabel` (`L21107`).
   - Add 1-click **"Auto-Transcribe"** button on every structured voice card in `renderVocVoicesList` (`L21825`) AND inside `#vocEditVoiceModal` (`L8142`), submitting `POST /api/voice-studio/jobs` with `{job_type: "voice_transcribe", voice_id, apply_to_voice_meta: true}`, polling completion, refreshing voices, and syncing `#vocEditRefTextInput`!
   - Render non-blocking EC-16 badge on `>15.0s` voices in `renderVocVoicesList` (`>15s · Voice Studio / Dialogue Lock OK; exceeds legacy 15s <Audio> cap`).
   - Render `voice_transcribe` job cards cleanly in `renderVocJobsList` (showing `detected_transcript`, `detected_language`, `detected_word_count`, or `asr_warning_code`).
5. **Audition Deck Take Actions (`renderVocJobsList` `L21782-L21796`, §3.2, §7.2 #1):**
   - For completed `voice_synthesize` jobs: primary button **`Send to Episode Clip`** (opens compact picker modal listing active Episode Studio draft clips & character slots + `Off-screen Narrator`, attaches take directly into that clip's `dialogue_track`, switches/scrolls to Episode Studio or offers to create/open Custom Clip Builder if no clips exist yet), secondary **`Download WAV`**, and secondary **`Save Take as New Voice Ref`** (opens `#vocLockModal`).
   - For `voice_design` & `voice_cleanup` jobs: preserve **`Lock Voice to Character`** + **`Download WAV`**.

### 4.3 Episode Studio `{Custom Clip Builder}` UI Edits (`platodoom/films.py` HTML `L6825-L7020`, JS `L10530-L17300`)
1. **Inline Character ↔ Voice Badge & Quick-Assign Picker (§3.1, §7.2 #2, EC-16):**
   - Add `resolveDefaultVoiceForCharacterJS(characterRef)` (deterministically matching most recently updated voice in `kcState.voices` where `default_character_ref === characterRef`).
   - On every attached `person` chip in `#ccSelectedSlotsStrip` (`renderCustomClipComposer`, `L11270-L11400`) and every clip card `.ref-pills` (`renderKcDraft`, `L15155-L15295`), render an interactive voice badge (`Voice: <DisplayName>` or `No voice linked`) that opens an inline dropdown of all structured `refs/voices/` voices + `Unlink`. Selecting a voice calls `PATCH /api/voice-studio/voices/<voice_id>` with `{default_character_ref: charRef, clear_previous_owner: true}` (or `null` when unlinking), updates `kcState.voices` & `vocState.voices`, and re-renders badges immediately.
   - In `renderCustomClipComposer()` Voices picker (`L11460-L11567`) and `renderKcVoices()` (`L12870-L12960`): for any voice with `duration_sec > 15.0`, show clear EC-16 tooltip/badge explaining it works for Voice Studio & Audio-Guided Dialogue Lock of any length while legacy `<Audio 1..3>` mode is capped at `<= 15.0s`, and avoid silently dropping it without explanation.
2. **Per-Clip Collapsible `Dialogue Track (Voice Studio)` Editor (`renderKcDraft`, `L14980-L15650` — §4.1–§4.3, §7.2 #2, EC-05..EC-09, EC-13):**
   - Add exact §4.1 timeline math constants in JS (`KC_DIALOGUE_TIMELINE_BY_FRAMES` for standalone `124/243/362` and chained `102/153/204/255/306`, `T_aud`, `clip_duration_sec = T_aud / 40.0`, `max_spoken_end_sec = clip_duration_sec - 0.15`) + `recommendFittingFrameTierJS(requiredEndSec, isChained)` mirroring `platodoom/channels.py::recommend_fitting_frame_tier`.
   - Render a collapsible `<details>` (or expandable section) `"Dialogue Track (Voice Studio)"` on every clip card in `renderKcDraft()`, containing:
     - **`Audio-Guided Dialogue Lock Active` badge** when `dialogue_track.mode === "voice_studio_locked"` (`lines.length > 0`).
     - **"+ Add Line"** bar: Speaker select (all attached `person` refs `<Subject N>` + `Off-screen Narrator`), auto-bound/overridable Voice select, **`Pick Existing Take`** button (opens searchable modal backed by `GET /api/voice-studio/dialogue-takes` with inline `<audio>` preview — works 100% offline, EC-13), and **`Generate Line Inline`** drawer/controls (dialogue text, language from official 11-language MiniMax-H3 enum, optional Controllable mood cue; checks `GET /api/voice-studio/status` first -> if offline shows non-crashing offline status + 1-click Boot/Open Voice Studio shortcut [EC-13]; if live submits `POST /api/voice-studio/jobs`, polls to completion, and auto-attaches take to `clip.dialogue_track.lines`).
     - **Ordered Line Rows:** Speaker badge (`<Subject N> (Sx)` / `Off-screen Narrator (Sx)`), removed-character warning badge (EC-08), voice name, editable verbatim `spoken_text`, MiniMax-H3 `language` select (`Arabic..Spanish`), editable `start_offset_sec` (auto-sequenced `0.25s`, then `prev.end + 0.30s`; allows overlap with explicit `OVERLAP` pill for EC-07), `duration_sec` / `end_offset_sec` display, `gain_db` (`-6..+6 dB`), inline `<audio>` source preview, move up/down, delete.
     - **Visual Timeline Fit Bar:** Color-coded speaker blocks scaled to `clip_duration_sec` with `0.15s` safety-margin line; when overflowing (`maxEnd > clip_duration_sec - 0.15`), displays overflow readout + **1-click `"Resize Clip to Fit (<tier>)"`** button updating `clip.num_frames` & `clip.continuation` (including all 5 `51m` chained tiers `102f/153f/204f/255f/306f`!) + reindexing!
     - **`Assemble & Preview Clip Dialogue` button:** Calls `POST /api/channels/<cid>/dialogue/assemble`, persists returned `dialogue_track` onto `clip`, displays status (`48 kHz master · 32 kHz guide · LUFS · headroom` or actionable HTTP 400 error + resize button), and wires `res.preview_url` to an inline `<audio controls>` clip dialogue player.
   - **Frontend Guard & Profile Synchronization (`platodoom/films.py` JS):**
     - `effectiveKcDialogueMode(clip)` (`L10796`): return `"dialogue_allowed"` when `dialogue_track.mode === "voice_studio_locked"`.
     - `kcExpectedSummaryTaskTags(clip)` (`L10564`): force `hasVoices = false` when `dialogue_track.mode === "voice_studio_locked"` (EC-09).
     - `syncDraftPromptsForProfile(pid)` (`L11074`): strip `r34l1sm` (never inject it!) on `voice_studio_locked` clips even when `realism_30step` is active!
     - `checkRef2vaTechnicalGuards(clip)` (`L14232`) & `updateClipGuardChips` (`L14511`): enforce locked-clip checks — zero `<Audio N>`, zero `r34l1sm`, `DIALOGUE_SPEAKER_NOT_IN_CLIP` (EC-08), `DIALOGUE_EXCEEDS_CLIP_WINDOW` (EC-05), and negative `"no subtitles"` check (ComfyUI `#18311`).
     - Clip header & `+ Attach Voice` mutual exclusion (EC-09): when `dialogue_track` is locked, clear `clip.voice_references = []`, disable legacy `+ Attach Voice`, lock `Dialogue ON (Audio-Guided)`, and forward `dialogue_track` in `rerollKcClip(clipIndex)` (`L16358`) and `compileAndAddCustomClip()` (`L11820`).

### 4.4 Critical Existing-Test Regression Invariants (Must Preserve!)
1. **Isolated Node Extractor Harness (`tests/test_fs042_part2_custom_clip_builder_ui.py::test_02`, `L345-L420`):**
   - Extracts `kcExpectedSummaryTaskTags`, `checkRef2vaTechnicalGuards`, `reindexKcDraftClips`, etc. **in isolation** via regex `function <name>(...) { ... \n  }` and executes them in Node WITHOUT other new helper functions!
   - **Mandatory Rule:** Any edits inside `kcExpectedSummaryTaskTags`, `checkRef2vaTechnicalGuards`, or `reindexKcDraftClips` MUST use **self-contained inline checks** (e.g., `const _dtLocked = Boolean(clip && clip.dialogue_track && typeof clip.dialogue_track === "object" && String(clip.dialogue_track.mode || "").trim().toLowerCase() === "voice_studio_locked");`) rather than calling an unextracted external top-level function — otherwise `test_fs042_part2_custom_clip_builder_ui.py::test_02` will throw a `ReferenceError`!
2. **FS-041 Part 3 Static DOM & Strict Endpoint Invariants (`tests/test_fs041_part3_voice_studio_api_and_ui.py`):**
   - Single `<script>` tag in `_render_studio_html` must pass `node --check`.
   - All 43 required Voice Studio DOM IDs (`L1301-L1343`) must remain present in HTML.
   - Zero occurrences of `"sft_12hz"` or `"train qwen"` in HTML.
   - `POST /api/voice-studio/check-clip-duration` (`test_03`, `L895-L916`) must continue returning `HTTP 400` `DIALOGUE_EXCEEDS_CLIP_DURATION` when `4.854s > 4.85s` for `5.0s`.
   - `GET /api/voice-studio/media` must remain strictly scoped to `voice_studio/` and `refs/voices/` (`HTTP 403 FORBIDDEN_MEDIA_PATH` for all other prefixes).
3. **FS-042 Part 2 Static Copy Invariants (`tests/test_fs042_part2_custom_clip_builder_ui.py::test_01`):**
   - Never introduce stale `"1–24"`, `"1-24"`, `"/24 Clips"`, `"Max 24 Clips Reached"`, or `"Chain limit 60s"` copy.

### 4.5 Proven Verification Harnesses to Reuse for FS-043 Part 3 Tests
- **Range-Capable Fake GCS + `FilmsLocalServer` API Harness:** Copy/import patterns from `tests/test_fs041_part3_voice_studio_api_and_ui.py` (`_start_range_capable_gcs_server`, `_http_req`, `_bootstrap_films_session`) + `tests/test_fs042_part2_custom_clip_builder_ui.py` (`_launch_playwright_chromium`, `_make_valid_ref2va_prompt`, `TestFS042Part2PlaywrightE2E`).
- **Required Live Verification Coverage (using `/opt/anaconda3/bin/python3` for Playwright + real `ffmpeg`/`ffprobe` + `node --check`):**
  1. HTTP API suite: `GET /api/voice-studio/dialogue-takes` (filters + empty/unconfigured), `POST /api/voice-studio/jobs` (`voice_transcribe`, `TRANSCRIPT_DURATION_MISMATCH` Latin EC-01 & CJK EC-02, non-destructive `clip_fit` overflow EC-04), `lock-voice` with `trim_start_sec`/`trim_end_sec`/`clear_previous_owner`, `POST /api/channels/<cid>/dialogue/assemble` (real 2-character 24kHz+48kHz FFmpeg mix EC-06, overlap EC-07, overflow 400 EC-05, removed character 400 EC-08, Range-playable `preview_url`), `POST /api/channels/<cid>/clips/compile` with `dialogue_track` (EC-09), and `episodes/publish` + `colab/launch` + `batch/enqueue` auto-assembly under `realism_30step` (verifying zero `r34l1sm` injection!).
  2. Static JS syntax (`node --check`) + regression runs of `tests/test_fs041_part3_voice_studio_api_and_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, `tests/test_fs043_part1_voice_studio_hardening_and_asr.py`, and `tests/test_fs043_part2_dialogue_timeline_and_compiler.py`.
  3. Live Headless Chromium Playwright E2E against real `FilmsLocalServer`: Voice Studio defaults (`VoxCPM2 Controllable`, `None` clip window, separated Quick Clone vs Optional LoRA, auto-ASR pre-fill + EC-03 empty warning, live speaking-rate pill, Auto-Transcribe button, Audition Deck `Send to Episode Clip` + `Save Take as New Voice Ref`) AND Episode Studio `{Custom Clip Builder}` (inline character↔voice quick-assign persisting to GCS `voice_meta.json`, EC-16 `>15s` badge clarity, collapsible `Dialogue Track` editor, offline `Generate Line Inline` prompt EC-13, `Pick Existing Take`, timeline fit bar + 1-click `Resize Clip to Fit` EC-05, `Assemble & Preview` audio playback, `Audio-Guided Dialogue Lock Active` badge, and Publish with zero console/page errors).
