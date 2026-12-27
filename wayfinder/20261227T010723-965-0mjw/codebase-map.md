# Codebase & Dataflow Map — FS-041 Part 3 of 3 (Local `platodoom films` Voice Studio API, Backward-Compatible Voice Discovery, Utility-Only UI & Live Playwright Verification)

**Run ID:** `20261227T010723-965-0mjw`  
**Branch:** `agent/codebase-mapper-20261227T010723-965-0mjw`  
**Specification:** [functional_specification_041.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/functional_specification_041.md) (§1.1, §3.2–§3.4, §4.2–§4.3, §5.2–§5.3, §6–§8 local Studio/API/UI contracts ONLY)  
**Domain Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape, Merged Prerequisites & Entry Points

FS-041 Parts 1 and 2 are already merged on `main` (`a559a1a`). Part 3 wires the local `platodoom films` loopback HTTP control plane, backward-compatible structured/flat voice UX, 4th top-level `Voice Studio` tab UI (FS-034 utility-only density), CLI/REPL launch ergonomics, and live Playwright verification on top of those merged foundations **without re-architecting Part 1 or Part 2**.

### 1.1 Active In-Scope Modules & Entry Points

| File | Role | Current Status (Part 3 Baseline) |
|---|---|---|
| [platodoom/voice_studio.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/voice_studio.py) (4,356 lines) | Merged Part 1 pure-stdlib Voice Studio domain engine, VoxCPM2 & Qwen3-TTS validators, LoRA dataset/YAML builders, MiniMax-H3 clip-duration gate, canonical `voice_meta.json` validator, and `VoiceStudioGCSStore`. | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** Already registered in `platodoom/bundle.py:182` and `bin/platodoom.mjs:170`. |
| [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/films_colab.py) (L5316–6515) | Merged Part 1 strictly isolated `films_voice_studio` notebook stamping (`@param` injection), local `0o600` + GCS staging, Drive launcher shell sync (`open_tab`), Selenium Auto-Run, receipt-first unassign parsing, and isolated stop/status controls. | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** |
| [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/channels.py) (L74–121, L1547–1811, L2585–2710, L9840–10100, L11251–11391) | Merged Part 1 structured + flat `refs/voices/` discovery (`ChannelGCSStore.list_reference_files(..., include_voices=True)`), `list_channel_assets()`, `_normalize_ref_dict()`, `clean_voice_label()`, and voice/audio upload limits (`MAX_VOICE_UPLOAD_BYTES=25 MiB`, `MAX_AUDIO_UPLOAD_BYTES=50 MiB`). | **Complete (Part 1 — Reuse Only, Do Not Re-Architect).** |
| [notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb) | Merged Part 2 dual-engine Colab GPU worker notebook (`openbmb/VoxCPM2` + `Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base}` + pre-clone audio hygiene + `VoxCPM2` LoRA training). Already listed in `bundle.py:197`, `bin/platodoom.mjs:185`, `package.json:29`. | **Complete (Part 2 — Reuse Only, Do Not Re-Architect).** |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/films.py) (24,690 lines) | Loopback `127.0.0.1` `FilmsLocalServer`, `FilmsRequestHandler`, mode registry (`CANONICAL_MODE_ORDER`, `FILMS_MODES_REGISTRY`), CLI (`run_films_cli`), and single-file embedded Studio HTML/CSS/JS SPA (`_render_studio_html`). | **Primary Part 3 Edit Target.** Zero `/api/voice-studio/*` routes, zero `VoiceStudioGCSStore` wiring, zero `Voice Studio` UI tab, and legacy voice UI/deletion gaps on structured `refs/voices/<voice_id>/master_ref.wav`. |
| [platodoom/session.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/session.py) (L7676–7835, L7921) | Interactive REPL `/films` slash command dispatcher and `/help` text. | **Secondary Part 3 Edit Target** (if adding `/films voice` shortcut mirroring `/films image`). |
| [platodoom/cli.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/cli.py) (L765–768, L864–872) | Top-level CLI delegates `platodoom films <args...>` directly to `platodoom.films.run_films_cli`. | **No edit needed** (automatically forwards `platodoom films voice` to `run_films_cli`). |
| [platodoom/gcs_storage.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/platodoom/gcs_storage.py) (L54, L61, L3846) | `{GCS Single Source of Truth}` client (`FilmsGCSStore`) with `get_json`, `put_json`, `cas_update_json`, `put_bytes`, `get_bytes`, `open_range_stream`, `copy_or_move_object`, `list_objects`, `head_object`, `delete_object`. Already protects `refs/` and `voice_studio/`. | **No edit needed.** |

### 1.2 Runtime & Test Verification Environment (Empirically Verified)
- **Local Python (`python3`):** `/opt/homebrew/bin/python3` (does **not** have `playwright` installed; standard `unittest` + stdlib).
- **Playwright Python Environment:** `/opt/anaconda3/bin/python` (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) + `/opt/anaconda3/bin/playwright`.
- **Preinstalled Chromium Binaries:** `~/Library/Caches/ms-playwright/chromium_headless_shell-1260` and `chromium-1260` (and `1259`). See `_launch_playwright_chromium()` in [tests/test_fs039_part3_profile_ui_and_e2e.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs039_part3_profile_ui_and_e2e.py#L440-L454) for the proven cache-fallback launcher pattern.
- **Node V8 JS Verification:** `node --check` and `node -e` are available and used across `test_fs034`, `test_fs037_part2`, and `test_fs040_part2`.
- **Bundle Manifest Parity:** `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`) already include `platodoom/voice_studio.py` and `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` in lockstep. No new Python source module needs to be created for Part 3 (keep all Part 3 API/UI additions inside `platodoom/films.py` and optionally `platodoom/session.py` to preserve 182-entry manifest parity without churn).

---

## 2. End-to-End Runtime Dataflow & Storage Architecture

### 2.1 Loopback Server Security & Session Flow (`platodoom/films.py`)
1. **Launch & Deep-Link Handshake (`GET /launch`, L21398–21431):**
   - Server binds strictly to `127.0.0.1:<port>` (`FilmsLocalServer`, L20467).
   - `build_launch_url(workspace=..., channel_id=...)` (L21143) generates `http://127.0.0.1:<port>/launch?token=<256-bit>` (with `?workspace=image&token=...` for Image Studio).
   - `GET /launch` validates `Host` (`127.0.0.1:<port>` or `localhost:<port>`) and constant-time `bootstrap_token`, sets `Set-Cookie: platodoom_films_sid=<token>; HttpOnly; SameSite=Strict; Path=/`, and redirects `302` to `/` (or `/?workspace=image`).
   - `GET /auth/callback` (L21434–21463) preserves `return_ws` across Google OAuth Drive launcher sign-in.
2. **Studio Root & CSP (`GET /`, L21466–21473):**
   - Renders `_render_studio_html(owner.csrf_token, owner.port)` with embedded `CSRF_TOKEN` and CSP `default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; frame-ancestors 'none'`. (`media-src 'self' blob: data:` already supports `<audio>` playback from `/api/voice-studio/media` and `/api/files/<id>/media`!)
3. **API Security Guard (`_guard_api`, L21361–21390):**
   - Applies uniformly to ALL `/api/*` routes (L21479–21482):
     - `Host` must match `127.0.0.1:<port>` or `localhost:<port>` (`403 FORBIDDEN_HOST`).
     - `Origin` (if present) must match `http://127.0.0.1:<port>` or `http://localhost:<port>` (`403 FORBIDDEN_ORIGIN`).
     - `Sec-Fetch-Site` (if present) must be `same-origin` or `none` (`403 FORBIDDEN_CROSS_SITE`).
     - `Cookie` must contain valid `platodoom_films_sid` (`403 SESSION_REQUIRED`).
     - All mutating methods (`method not in ("GET", "HEAD")` — i.e., `POST`, `PUT`, `PATCH`, `DELETE`) MUST supply matching `X-Platodoom-CSRF` (`403 CSRF_MISMATCH`).
   - Note: `FilmsRequestHandler` ALREADY dispatches `do_GET`, `do_HEAD`, `do_POST`, `do_PUT`, `do_PATCH`, and `do_DELETE` (L24029–24045).

### 2.2 GCS Control Plane (`voice_studio/`) & Colab Worker Protocol
All Voice Studio state flows through `{GCS Single Source of Truth}` (`gs://<bucket>/`) with zero local tunnels:

```text
gs://<bucket>/
├── voice_studio/
│   ├── session/active.json             # Worker heartbeat (OCC CAS fenced; stale > 45s)
│   ├── session/control.json            # Operator remote shutdown signal (`action: "shutdown"`)
│   ├── launchers/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb
│   ├── uploads/<upload_id>/<file>      # Raw uploaded voice recordings (`clone_ref`/`lora_clip`/`long_raw_for_slicing`)
│   ├── inbox/<job_id>.json             # Ascending UTC-sortable FIFO pointer (written AFTER job.json)
│   └── jobs/<job_id>/
│       ├── job.json                    # Authoritative job state, validated params, progress, outputs[], timings, error
│       └── outputs/
│           ├── take_00.wav ...         # VoxCPM2 (48kHz) / Qwen3-TTS (24kHz) takes
│           ├── qwen_prompt_{1b7,0b6}.pt# Optional cached Qwen3-TTS Base List[VoiceClonePromptItem]
│           ├── cleaned.wav             # Audio hygiene output (+ audio_metrics)
│           └── lora/                   # VoxCPM2 LoRA adapter + lora_preview.wav
│               ├── lora_weights.safetensors
│               └── lora_config.json
└── refs/voices/
    ├── <legacy_flat>.{wav,mp3,m4a,flac,ogg}  # 100% preserved legacy flat voice refs
    └── <voice_id>/                           # Canonical FS-041 structured voice folder
        ├── master_ref.wav                    # Written FIRST (48kHz or 24kHz mono PCM WAV)
        ├── voice_meta.json                   # Written LAST (15 canonical fields)
        ├── raw_upload.<ext>                  # Optional untouched original recording
        ├── qwen_prompt_{1b7,0b6}.pt          # Optional cached Qwen3-TTS prompt
        └── lora/
            ├── lora_weights.safetensors
            └── lora_config.json
```

**Notebook Worker `outputs[]` Contract (Verified in `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` Cell 5):**
Each entry in `job.json["outputs"]` contains:
- Common fields: `index`, `filename`, `gcs_object_path`, `gcs_uri`, `mime_type` (`"audio/wav"`), `size_bytes`, `sample_rate` (`48000` or `24000`), `channels` (`1`), `duration_sec`, `ref_text`, `language`.
- Mode-specific optional fields: `seed` (VoxCPM2), `qwen_prompt_gcs_path` + `qwen_prompt_model_size` (Qwen3-TTS Base), `cleanup_applied` + `audio_metrics` (`measured_lufs`, `measured_true_peak_dbfs`, `measured_lead_in_ms`, `measured_trailing_silence_sec`, `highpass_hz`) (`voice_cleanup`), `lora_weights_gcs_path` + `lora_config_gcs_path` + `hot_swap_verified` + `best_val_loss` + `steps_completed` (`voice_lora_train`).
- Session states emitted by worker (`LIVE_VOICE_SESSION_STATES`): `"booting"`, `"installing_deps"`, `"downloading_models"`, `"loading_model"`, `"ready"`, `"synthesizing"`, `"cleaning_audio"`, `"training_lora"`, `"shutting_down"`; terminal: `"offline"`, `"error"`.
- Heartbeat fields: `session_id`, `state`, `gpu_name`, `gpu_vram_gib`, `gpu_tier`, `active_engine` (`"voxcpm2"`, `"qwen3_tts_voice_design"`, `"qwen3_tts_base"`, etc.), `active_job_id`, `details`, `started_at`, `updated_at`.

### 2.3 Backward-Compatible Voice Library Discovery Flow
1. `GET /api/files?include_voices=1` (`platodoom/films.py:21739`) -> `ChannelGCSStore.list_reference_files(..., include_voices=True)` (`platodoom/channels.py:9921`).
2. `GET /api/channels/<cid>` (`platodoom/films.py:21922`) -> `ChannelGCSStore.list_channel_assets(cid)` (`platodoom/channels.py:11310`) -> calls `list_reference_files(..., include_voices=True)` and returns `voices: [...]`.
3. `VoiceStudioGCSStore.list_voices()` (`platodoom/voice_studio.py:4187`) -> delegates to the exact same `ChannelGCSStore.list_reference_files(category="voices", include_voices=True, include_asset_subfolders=False)`.
4. **Returned Voice Item Schema (Already Produced by `channels.py:9861–9913`):**
   - **Flat legacy voice (`refs/voices/narrator.wav`):** `{id, object_path, gcs_uri, generation, name: "narrator.wav", category: "voices", kind: "voice", media_kind: "audio", format: "WAV", structured: false, voice_label: "narrator", duration_sec, sample_rate, size_bytes, mime_type, media_url: "/api/files/<id>/media?v=...", web_view_link, modified_time}`.
   - **Structured FS-041 voice (`refs/voices/gravelly_knight/master_ref.wav`):** All fields above (`name: "master_ref.wav"`, `object_path: "refs/voices/gravelly_knight/master_ref.wav"`, `media_url: "/api/files/<id>/media?v=..."`) **PLUS**: `structured: true`, `voice_id: "gravelly_knight"`, `display_name: "Gravelly Knight"`, `voice_label: "Gravelly Knight"`, `origin`, `language`, `ref_text`, `design_instruct`, `has_lora`, `lora_gcs_prefix`, `qwen_prompt_model_size`, `default_character_ref`, `cleanup_applied`, `meta_object_path`, `raw_upload_object_path`, `qwen_prompt_object_path`, `created_at`, `updated_at`. Sidecars (`voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`) are automatically excluded from the voice list with **zero `head_object()` calls**.

---

## 3. Existing Modules & Functions to Reuse (Strict Boundary Preservation)

Downstream planners and implementers MUST directly call these existing exports rather than writing shadow validators, duplicate GCS calls, or parallel Colab launch state:

### 3.1 `platodoom/voice_studio.py`
- **Store Class:** `VoiceStudioGCSStore(gcs=None, *, config=None, env=None, now_fn=None)` (L3060)
  - `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` (L3170) — handles unconfigured GCS cleanly (`configured=False, state="offline"`), computes `45s` staleness, reconciles `WORKER_LOST` jobs, merges isolated `films_voice_studio` Auto-Run + Drive auth status.
  - `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, enable_lora_training=False, voxcpm_optimize=True, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]` (L3348).
  - `request_shutdown(*, session_id=None, stop_autorun=False) -> Dict[str, Any]` (L3379).
  - `upload_raw_voice_audio(data: bytes, filename: str, *, purpose: str = "clone_ref") -> Dict[str, Any]` (L3430) — `purpose` in `("clone_ref", "lora_clip", "long_raw_for_slicing")`.
  - `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` (L3520) — auto-hydrates `ref_text`/`prompt_text` from `voice_meta.json` when `voice_id` is passed, validates all contracts fail-fast, checks GCS refs via `head_object()`, writes `job.json` then `inbox/<job_id>.json`.
  - `get_job(job_id: str) -> Dict[str, Any]` (L3749), `list_jobs(*, limit: int = 50) -> Dict[str, Any]` (L3758), `cancel_job(job_id: str) -> Dict[str, Any]` (L3795), `delete_job(job_id: str) -> Dict[str, Any]` (L3850).
  - `lock_voice_from_job(job_id: str, *, voice_id: str, display_name: str, output_index: int = 0, ref_text: Optional[str] = None, language: Optional[str] = None, default_character_ref: Optional[str] = None, raw_upload_gcs_path: Optional[str] = None, overwrite: bool = False) -> Dict[str, Any]` (L3893).
  - `save_structured_voice(...) -> Dict[str, Any]` (L4080).
  - `list_voices() -> Dict[str, Any]` (L4187), `get_voice(voice_id_or_path: str) -> Dict[str, Any]` (L4208), `update_voice_meta(voice_id: str, updates: Mapping[str, Any]) -> Dict[str, Any]` (L4225), `delete_voice(voice_id_or_path: str) -> Dict[str, Any]` (L4269).
  - `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` (L4348).
- **Pure Validators & Helpers:**
  - `validate_voice_studio_job_request(payload)` (L2404) — unified validator accepting canonical `(job_type, engine, synthesis_mode)` and compound aliases, unconditionally blocking Qwen SFT (`QWEN_SFT_PROHIBITED`).
  - `validate_voxcpm2_request(payload)` (L933), `sanitize_voxcpm_control(control)` (L702), `format_voxcpm_wire_text(mode, target_text, control)` (L720), `lint_voxcpm_inline_tags(text)` (L776), `chunk_dialogue_sentences(text, *, max_sentences=3)` (L890).
  - `validate_qwen3_voice_design_request(payload)` (L1930), `validate_qwen3_base_clone_request(payload)` (L2061), `normalize_qwen_language(language)` (L1812).
  - `validate_voice_cleanup_request(payload)` (L2254), `validate_voxcpm2_lora_dataset(...)` (L1440), `build_voxcpm2_lora_config(payload)` (L1613).
  - `validate_voice_meta(meta, *, require_timestamps=False)` (L2615), `measure_wav_duration_exact(...)` (L2855), `validate_dialogue_clip_duration(audio_duration_sec, *, target_clip_duration_sec=None, target_num_frames=None)` (L2968).
  - `validate_voice_id(voice_id)` (L356), `validate_voice_job_id(job_id)` (L336), `validate_voice_media_proxy_path(object_path)` (L391).
  - Constants: `VOXCPM2_INLINE_TAGS`, `QWEN3_TTS_LANGUAGES`, `MINIMAX_H3_CLIP_TIERS`, `VALID_UPLOAD_PURPOSES`, `VOICE_LAUNCHERS_PREFIX`, `VOICE_LIBRARY_PREFIX`.

### 3.2 `platodoom/films_colab.py`
- `VOICE_STUDIO_NOTEBOOK_NAME`, `VOICE_STUDIO_BACKING_NOTEBOOK`, `VOICE_STUDIO_GCS_LAUNCHER_PATH` (L5319–5322).
- `resolve_staged_voice_studio_notebook_path(filename=VOICE_STUDIO_NOTEBOOK_NAME, *, env=None) -> Path` (L5518) — validates filename safely and resolves `<PLATODOOM_HOME>/staged_notebooks/voice_studio/<filename>`.
- `stop_voice_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]` (L5768) — isolated teardown for `FilmsLocalServer.stop()` and `POST /api/voice-studio/session/shutdown` (`stop_autorun_only=True`).
- `get_voice_studio_colab_autorun_status() -> Dict[str, Any]` (L5753).
- `launch_voice_studio_on_colab(...)` (L6293) and `stage_voice_studio_colab_notebook(...)` (L5583) — already invoked internally by `VoiceStudioGCSStore.boot_session()`.

### 3.3 `platodoom/films.py` Existing Helpers to Mirror & Reuse
- `_stream_upload_to_temp_files(...)` (bounded streaming multipart/raw upload to `0o600` temp files).
- `_infer_mime_from_bytes(data, fallback)` (L1898–1915) — **already detects WAV, FLAC, OGG, M4A (`ftyp`), MP3 (`ID3`/frame sync)**!
- `FilmsLocalServer._stream_gcs_media_to_handler(...)` (L21029) — reference for HTTP `206 Partial Content` / `Range` streaming headers (`Accept-Ranges: bytes`, `Content-Range`, `X-Content-Type-Options: nosniff`).
- `_build_image_studio_media_url` & `_enrich_image_studio_job` (L20441–20464) — exact pattern to mirror for `_build_voice_studio_media_url` & `_enrich_voice_studio_job` & `_enrich_voice_studio_voice`.
- `MAX_AUDIO_UPLOAD_BYTES` (`50 MiB`) & `MAX_AUDIO_UPLOAD_BODY_BYTES` (`52 MiB`) in `platodoom/channels.py:74–75` (and `MAX_VOICE_UPLOAD_BYTES=25 MiB`, `MAX_VOICE_UPLOAD_BODY_BYTES=27 MiB` in `platodoom/channels.py:76–77` / `films.py:60,72`).
- Existing JS helpers in `_render_studio_html`: `apiFetch` (auto-injects `X-Platodoom-CSRF`), `showAlert` / `clearAlert`, `openColabTabWithFallback`, `beginGoogleSignIn`, `isGcsReady`, `loadLibrary`, `fmtBytes`, `fmtDate`, `setStudioWorkspace`.

---

## 4. Required Code Edits, Additions & Callers (Part 3 Gap Analysis)

### 4.1 `platodoom/films.py` — Backend Server, Mode Registry, CLI & `/api/voice-studio/*` Routes

1. **Mode Registry, Launch Deep-Linking & CLI (`platodoom/films.py`):**
   - `CANONICAL_MODE_ORDER` (L114) & `FILMS_MODES_REGISTRY` (L116–198): Add `"voice"` entry (`command: "/films voice"`, `cli_command: "platodoom films voice"`, `backing_notebook: "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `notebook_name: "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`, `workflow_engine`, `sampling_profile`, `active_adapter_stack: []`, `required_inputs`, `sam_verification_required: False`).
   - `format_films_modes_text()` (L665–668): Mention `/films voice` / `platodoom films voice`.
   - `FilmsLocalServer.build_launch_url()` (L21143–21156): Support `ws == "voice"` -> `?workspace=voice&token=...` (parallel to `ws == "image"`).
   - `FilmsLocalServer.get_status_payload()` (L21217): Add `"voice_studio_notebook": "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"`.
   - `GET /launch` (L21409–21426) & `GET /auth/callback` (L21442–21457): Preserve `workspace=voice` (and `return_ws == "voice"`) on redirect.
   - `format_films_status_text()` (L24321) & `run_films_cli()` (L24365–24625): Handle `action == "voice"` -> `target_workspace = "voice"`.

2. **`FilmsLocalServer` Store & Lifecycle Wiring (`platodoom/films.py`):**
   - `__init__()` (L20477–20525): Add optional dependency injection kwargs `voice_studio_worker_fn: Optional[Callable[..., Any]] = None` and `voice_studio_now_fn: Optional[Callable[[], float]] = None`, plus `self._voice_studio_store: Any = None`.
   - `_reset_gcs_clients()` (L20602–20606): Also reset `self._voice_studio_store = None`.
   - `_get_voice_studio_store()` (mirroring `_get_image_studio_store()`, L20608–20618): Lazy-import `VoiceStudioGCSStore` from `platodoom.voice_studio` (preserves `<= 500 ms` cold boot and `<= 200 MiB` RAM ceiling).
   - `stop()` (L20554–20560): Also invoke `stop_voice_studio_colab_autorun(wait_sec=0.5)` from `platodoom.films_colab`.
   - Helper functions (mirroring L20441–20464):
     - `_build_voice_studio_media_url(gcs_object_path: str, *, download: bool = False) -> str` -> `/api/voice-studio/media?path=<quoted>[&download=1]`.
     - `_enrich_voice_studio_job(job_doc: Mapping[str, Any]) -> Dict[str, Any]` -> attaches `preview_url` / `download_url` to each `outputs[]` entry (and `params.reference_wav_path` / `params.source_gcs_path` if present) without mutating source.
     - `_enrich_voice_studio_voice(voice_doc: Mapping[str, Any]) -> Dict[str, Any]` -> ensures `preview_url` / `download_url` (and existing `media_url`) on listed voices.

3. **Loopback `/api/voice-studio/*` Routes inside `FilmsRequestHandler._dispatch` (mirroring `/api/image-studio/*` at L23552–23996):**
   All routes automatically inherit `_guard_api(require_csrf=method not in ("GET", "HEAD"))`:
   - `GET /api/voice-studio/status`: Calls `owner._get_voice_studio_store().get_session_status(reconcile_stale_jobs=True)`. Returns clean `200` (`configured: false, state: "offline"`) when GCS is unconfigured. Surfaces top-level `active_engine`, `gpu_tier`, `gpu_name`, `gpu_vram_gib` from `session` if present, plus static contract metadata (`voxcpm2_inline_tags`, `qwen3_languages`, `minimax_clip_tiers`) if useful for UI hydration.
   - `POST /api/voice-studio/validate` (and/or `/lint`): Pure local side-effect-free validation (zero GCS writes/RTTs):
     - Validates job requests via `validate_voice_studio_job_request()` (enforcing `INVALID_VOXCPM_MODE_CONFLICT`, `QWEN_BASE_INSTRUCT_UNSUPPORTED`, `QWEN_SFT_PROHIBITED`, `INVALID_QWEN_LANGUAGE`, `INVALID_VOICE_DESIGN_INSTRUCT`, `INVALID_VOXCPM_INLINE_TAG`, `VOXCPM_NORMALIZE_UNSAFE`, etc.), and if `audio_duration_sec` + `target_clip_duration_sec`/`target_num_frames` are passed, runs `validate_dialogue_clip_duration()` (`DIALOGUE_EXCEEDS_CLIP_DURATION`).
   - `POST /api/voice-studio/session/boot`: Validates `mode` (`"open_tab"` / `"autorun"`), `idle_timeout_min` (`5..180`), `session_soft_limit_sec` (`60..86400`), `enable_lora_training` (`bool`), `voxcpm_optimize` (`bool`), `headless` (`bool`), delegates to `owner._get_voice_studio_store().boot_session(..., worker_fn=owner._voice_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)`.
   - `POST /api/voice-studio/session/shutdown`: Mirrors `/api/image-studio/session/shutdown` — supports `stop_autorun_only=True` (calls `stop_voice_studio_colab_autorun(wait_sec=1.0)`), or calls `store.request_shutdown(session_id=..., stop_autorun=...)`.
   - `POST /api/voice-studio/uploads`: Streams multipart or raw audio via `_stream_upload_to_temp_files(...)`. **Critical size-limit nuance:** Read `purpose` (multipart field, `X-Platodoom-Purpose` header, or `query.get("purpose")`, default `"clone_ref"`). When `purpose == "long_raw_for_slicing"`, allow up to `MAX_AUDIO_UPLOAD_BYTES` (`50 MiB`) / `MAX_AUDIO_UPLOAD_BODY_BYTES` (`52 MiB`); for `"clone_ref"` / `"lora_clip"`, cap at `MAX_VOICE_UPLOAD_BYTES` (`25 MiB`) / `MAX_VOICE_UPLOAD_BODY_BYTES` (`27 MiB`). Delegates to `store.upload_raw_voice_audio(raw_bytes, filename, purpose=purpose)` and attaches `preview_url` + `download_url`.
   - `GET /api/voice-studio/jobs`: Parses/validates `limit` (`1..200`, default `50`). When GCS is unconfigured, returns clean `200 {ok: True, configured: False, jobs: [], count: 0, limit: eff_limit}`. Otherwise delegates to `store.list_jobs(limit=eff_limit)` and enriches jobs.
   - `POST /api/voice-studio/jobs`: Delegates to `store.create_job(body)` (which hydrates `ref_text` from `voice_meta.json` when `voice_id` is passed, runs all Part 1 validators fail-fast with zero GCS writes on failure, verifies GCS refs, and commits `job.json` -> `inbox/<job_id>.json`), enriches returned `job`.
   - `GET /api/voice-studio/jobs/<job_id>` & `DELETE /api/voice-studio/jobs/<job_id>`: Calls `store.get_job(jid)` / `store.delete_job(jid)` (ensuring HTTP/1.1 body drain on optional `DELETE` body, matching L23937).
   - `POST /api/voice-studio/jobs/<job_id>/cancel`: Calls `self._read_json_body()` (preserves keep-alive socket!) and `store.cancel_job(jid)`.
   - `POST /api/voice-studio/jobs/<job_id>/lock-voice` (consider accepting `/promote` alias or locking exact route name in spec/plan): Delegates to `store.lock_voice_from_job(jid, voice_id=..., display_name=..., output_index=..., ref_text=..., language=..., default_character_ref=..., raw_upload_gcs_path=..., overwrite=...)`, attaches `preview_url`, `media_url` (using `encode_object_id(master_ref_object_path)`), and `download_url`.
   - `GET /api/voice-studio/voices`: Returns clean `200 {ok: True, configured: False, voices: [], count: 0, structured_count: 0, flat_count: 0}` if unconfigured; otherwise delegates to `store.list_voices()` and enriches each voice with `preview_url` / `download_url`.
   - `GET /api/voice-studio/voices/<voice_id>`, `PATCH /api/voice-studio/voices/<voice_id>`, `DELETE /api/voice-studio/voices/<voice_id>`: Delegates to `store.get_voice()`, `store.update_voice_meta()`, `store.delete_voice()` (note: handle `voice_id` slug and URL-encoded `refs/voices/...` paths cleanly; `PATCH` updates `display_name`, `ref_text`, `language`, `design_instruct`, `default_character_ref`, etc. via OCC CAS!).
   - `GET|HEAD /api/voice-studio/media?path=...`: Strictly validates via `validate_voice_media_proxy_path(raw_path)` (400 `INVALID_MEDIA_PATH` on traversal, 403 `FORBIDDEN_MEDIA_PATH` outside `voice_studio/` and `refs/voices/`). Supports **HTTP `206 Partial Content` Range seeking** (important for HTML5 `<audio controls>` scrubbing!) either by streaming via `gcs.open_range_stream` after `validate_voice_media_proxy_path` OR slicing bytes from `store.read_media_bytes()` with `Accept-Ranges: bytes`, `Content-Range`, `206`/`416` handling, audio MIME detection via `_infer_mime_from_bytes(raw_bytes, "audio/wav")`, `Cache-Control`, and optional `download=1` `Content-Disposition: attachment`.
   - `GET|HEAD /api/voice-studio/notebook/<filename>`: Mirrors `/api/image-studio/notebook/<filename>` (L23962–23996) using `resolve_staged_voice_studio_notebook_path(fname, env=owner.env)` with GCS fallback `voice_studio/launchers/<fname>`.

4. **Critical Existing-Endpoint Bug / Gap for Structured Voices (`platodoom/films.py`):**
   - `FilmsLocalServer._delete_gcs_reference(encoded_id)` (L21134–21141): Currently executes `self._get_gcs_store().delete_object(obj_path, ignore_missing=True)` on a single object only! When a user clicks **Delete** on a structured voice (`refs/voices/<voice_id>/master_ref.wav`) from **Reference Library -> Voices** or the **Channel Voice Rail**, deleting only `master_ref.wav` orphans `voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, and `lora/*` in GCS.
   - **Required Fix:** Detect structured voice master paths (`^refs/voices/([a-z0-9][a-z0-9_-]{1,63})/master_ref\.wav$`) inside `_delete_gcs_reference()` and delegate to `self._get_voice_studio_store().delete_voice(obj_path)` so all folder artifacts are deleted in reverse-topological order (`voice_meta.json` -> sidecars -> `master_ref.wav`) while preserving existing single-object deletion for legacy flat `refs/voices/*.<ext>` and all other categories.

### 4.2 `platodoom/films.py` — Frontend Studio UI (`_render_studio_html`)

1. **Top-Level Workspace Tab Bar (`L5985–5994`) & Workspace Switcher (`setStudioWorkspace`, `L10216–10250`):**
   - Add 4th tab button `id="wsTabVoiceStudio"` (`data-ws="voice"`, `role="tab"`, text `"Voice Studio"`) beside `Reference Library`, `Channels Studio`, and `Image Studio`.
   - Add `<section id="voiceStudioView" ... style="display:none;flex-direction:column;gap:14px;">` immediately after `#imageStudioView` (around L7336).
   - Update `setStudioWorkspace(mode)` to handle `"voice"` / `"voice_studio"`, toggle `#voiceStudioView` + `#wsTabVoiceStudio`, call `enterVoiceStudioWorkspace()` when active, and call `pauseVoiceStudioPolling()` when leaving (mirroring Image Studio polling lifecycle).
   - Update boot URL deep-link logic (L20058–20077) to recognize `?workspace=voice` (and preserve `/?workspace=voice` in `cleanUrlAfterNotice`).

2. **Utility-Only `Voice Studio` Tab UI (FS-034 Utility-Only Density — Zero Decorative Bloat):**
   - **Session Bar (`#vocSessionBar`):** Live status pill (`Offline` / `Booting` / `Installing Deps` / `Downloading Models` / `Loading Model` / `Ready` / `Synthesizing` / `Cleaning Audio` / `Training LoRA` / `Stale`), GPU tier/VRAM/engine summary, `Idle Auto-Off` (`5m..180m`), `LoRA Training` checkbox (`enable_lora_training`), `VoxCPM Optimize` checkbox (`voxcpm_optimize`), `Boot & Open in Colab`, `Boot & Auto-Run`, `Download .ipynb`, `Open Colab Tab`, `Stop Auto-Run Browser`, `Shut Down GPU`.
   - **Workflow Switcher (compact segmented tabs matching FS-034 density):**
     - **Design Voice (Audition -> Lock):** Engine selector (`VoxCPM2 · 48 kHz` vs `Qwen3-TTS 1.7B-VoiceDesign · 24 kHz`), voice description textarea (`control` / `instruct` with live char count `<= 500` for Qwen3, live lint warnings for vague terms / missing `"without laughing"` / celebrity names / VoxCPM2 `()` stripping), audition script textarea, 11-language selector (Qwen3), audition takes (`1..4`), seed, VoxCPM2 inline non-verbal tag insert chips (exact 11 tags), advanced VoxCPM2 params (`cfg_value`, `inference_timesteps`), optional MiniMax-H3 clip duration gate (`None` / `5s (124f)` / `10s (243f)` / `15s (362f)`), Submit button.
     - **Clone & Speak (Dialogue Synthesis):** Locked Voice selector (populated from structured + flat `refs/voices/`, showing `display_name`, origin badge, sample rate, LoRA badge, and pre-filling `ref_text` & `language`), mode selector (`VoxCPM2 Ultimate Clone` [default], `VoxCPM2 Controllable Clone`, `Qwen3-TTS 1.7B-Base ICL`), delivery/mood cue input **strictly enabled ONLY in `VoxCPM2 Controllable Clone`** (disabled with clear inline explanation in Ultimate Clone and Qwen Base to prevent `INVALID_VOXCPM_MODE_CONFLICT` / `QWEN_BASE_INSTRUCT_UNSUPPORTED`), LoRA enable toggle when selected voice has `has_lora`, optional `x_vector_only_mode` opt-in warning for Qwen Base, MiniMax-H3 clip duration gate selector, Submit button.
     - **Audio Cleanup & Own-Voice LoRA:** Raw audio upload zone (`POST /api/voice-studio/uploads`, supports `clone_ref` / `lora_clip` / `long_raw_for_slicing`), **Clean Audio** job trigger (`voice_cleanup` — dereverb + DeepFilterNet + FFmpeg mastering `-18..-16 LUFS`, `<0.5s` trailing silence) with preview + Lock-to-Library, and **VoxCPM2 LoRA Fine-Tune** form (multi-clip upload/manifest rows with sentence-cased transcript inputs, total duration counter enforcing `>= 60s`, target `voice_id`, epochs/steps/rank `r`, strictly `VoxCPM2` with `sample_rate: 16000` — zero Qwen SFT option).
   - **Right Column — Active Job Progress, Output Takes & Voice Library:**
     - Live job queue/history list with `<audio controls>` players, measured duration + sample rate + seed/metrics pills, `Cancel` / `Delete` actions, `Download WAV`, and **`Lock Voice to Library`** modal (`voice_id` slug, `display_name`, verbatim `ref_text`, `language`, optional `default_character_ref` picker populated from `refs/people/`, `overwrite` toggle -> `POST /api/voice-studio/jobs/<id>/lock-voice`).
     - Compact Voice Library list (showing both structured and legacy flat voices, inline `<audio controls>`, edit `display_name`/`ref_text`/`default_character_ref` via `PATCH /api/voice-studio/voices/<id>`, delete via `DELETE /api/voice-studio/voices/<id>`).

3. **Backward-Compatible Structured/Flat Voice UI Updates in Existing Tabs (`platodoom/films.py`):**
   - **Reference Library -> `Voices` Tab (`renderLibrary()`, L7966–8095):**
     - Currently displays `item.name` (`"master_ref.wav"` for structured voices!) and `@master_ref`.
     - Update to display `const voiceTitle = item.display_name || item.voice_label || item.name;` and `const mentionSlug = item.voice_id || String(item.name || "").replace(/\.[^.]+$/, "");`, plus compact metadata chips for structured voices (`item.origin`, `item.sample_rate` e.g. `48 kHz`/`24 kHz`, `item.language`, `LoRA` badge if `item.has_lora`, linked character filename if `item.default_character_ref`, truncated `ref_text` tooltip/preview). Legacy flat voices render cleanly with zero breakage.
   - **`{Custom Clip Builder}` `<Voice>` Picker (`renderCustomClipComposer()`, L10659–10825):**
     - Line 10664 (`<Voice N>` selected pill): Prefer `ar.display_name || ar.voice_label || ar.name` instead of `ar.name || ar.voice_label` so structured voices do not render as `master_ref.wav`.
     - Line 10772 (picker chip label): Prefer `it.display_name || it.voice_label || it.name` (plus optional `LoRA` indicator).
     - Line 10778–10795 (voice chip click payload): Propagate `voice_id: it.voice_id || null`, `display_name: it.display_name || null`, `structured: Boolean(it.structured)`, `language: it.language || "English"`, `ref_text: it.ref_text || ""`, `has_lora: Boolean(it.has_lora)`, `default_character_ref: it.default_character_ref || null`.
     - Line 10796–10822 (person chip click): **FS-041 §5.2 `default_character_ref` Auto-Selection:** When adding a `person` ref (`it._ccKind === "person"` and `it.object_path`), check `(kcState.voices || [])` for a voice whose `default_character_ref === it.object_path`. If found, not already attached, and adding it fits within `<= 3` voices, `<= 15.25s` combined voice duration, and `<= 12` total refs, automatically attach it to `cc.voiceRefs` bound to that person (while still letting the operator click `×` to remove or override per clip!).
   - **Channels Studio Voice Rail (`renderKcVoices()`, L12047–12200), Draft Clip Attach (`renderKcDraft()`, L14551–14748), & `collectKcDraftAssets()` (L15324–15375):**
     - Replace raw `voice.name` / `vr.drive_name` / `v.name` display labels with `display_name || voice_label || name` and mention `@voice_id` for structured voices.
     - Default `language` to `v.language || "English"` instead of hardcoding `"English"`, and preserve `voice_id` / `object_path` / `gcs_uri` when attaching voices to draft clips (note L14738 currently omits `object_path` and `gcs_uri` on attached clip voice objects — include them!).

### 4.3 `platodoom/session.py` — REPL `/films voice` & `/help`
- Line 7703 (`handle_slash_command` for `cmd == "/films"`): Add `elif low_t == "voice": films_action = "voice"` and at L7807 `elif films_action == "voice": target_workspace = "voice"`.
- Line 7921 (`/help` text): Update `/films [open|swap|image|status|stop|modes]` -> `/films [open|swap|image|voice|status|stop|modes]`.

### 4.4 Regression Pins & Existing Test Consumers to Account For
These existing test assertions touch shared registries/UI touched by Part 3 and MUST be checked/updated cleanly:

| Test File | Exact Pin / Line | Impact in Part 3 |
|---|---|---|
| [tests/test_fs037_part2_films_api_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs037_part2_films_api_and_ui.py#L117-L185) | `L117`: `assertEqual(CANONICAL_MODE_ORDER, ("default", "swap", "image"))`<br>`L122`: `assertEqual(mode_names, ["default", "swap", "image"])`<br>`L182`: `assertIn("/films [open|swap|image|status|stop|modes]", help_res["output"])` | If `"voice"` is added to `CANONICAL_MODE_ORDER` and `/help`, update these three assertions cleanly in the same commit (or keep all existing `image` checks intact). |
| [tests/test_fs034_studio_declutter_and_previews.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs034_studio_declutter_and_previews.py#L346-L420) | Asserts single `<script>`, `node --check`, and 0 occurrences of 60+ banned clutter strings (e.g. `"PNG · JPEG · WebP"`, `"<footer"`, `"Target GCS Path:"`, `"Loopback Isolated"`). | New `Voice Studio` HTML/JS MUST pass `test_fs034` with zero banned strings and a single syntactically valid `<script>`. |
| [tests/test_fs040_part2_prompt_compiler_api_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs040_part2_prompt_compiler_api_and_ui.py#L1052-L1060) | Asserts `platodoom/bundle.py` == `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` parity. | Preserved automatically if no new untracked Python modules are added outside `platodoom/films.py` & `platodoom/session.py`. |
| [tests/test_fs041_part1_voice_studio_contracts_and_store.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs041_part1_voice_studio_contracts_and_store.py) & [tests/test_fs041_part2_colab_voice_notebook.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261227T010723-965-0mjw/tests/test_fs041_part2_colab_voice_notebook.py) | Full Part 1 & Part 2 verification suites + reusable `_make_wav_bytes()` & linearizable loopback Fake GCS HTTP server fixture. | Reuse `_make_wav_bytes` / fake GCS harness patterns in the new Part 3 test + Playwright E2E suite; zero regression on Parts 1 & 2. |

---

## 5. Out-of-Scope Boundaries Verified & Skipped
Per Discovery Scope Override (`blackboard seq=#1`), the following subsystems are explicitly out of scope for Part 3 and were **not** modified or targeted:
- `platodoom/voice_studio.py`, `platodoom/films_colab.py`, `platodoom/channels.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` (frozen Part 1 & Part 2 implementations — reuse only).
- `platodoom/image_studio.py`, `platodoom/image_prompt_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`.
