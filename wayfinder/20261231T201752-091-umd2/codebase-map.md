# Codebase & Dataflow Map — FS-050 Part 6 of 7 (`platodoom/films.py` Studio UI & Loopback Routes)

**Run ID:** `20261231T201752-091-umd2`  
**Branch:** `agent/codebase-mapper-20261231T201752-091-umd2`  
**Scope:** FS-050 Part 6 of 7 (`functional_specification_050.md` §3.2.4, §3.3.3, §3.4, §3.5, §3.6.1–§3.6.3, §3.7.1–§3.7.2, B-03, B-04, B-06, B-08, EC-06, EC-13, EC-14, EC-18, EC-20 ONLY) — Local `platodoom films` Studio UI & Loopback HTTP API inside `platodoom/films.py` + Part 6 verification suite(s).  
**Authoritative Taxonomy:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261231T201752-091-umd2/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

> **Strict Part 6 File Boundary (Zero Worktree Merge Collisions):**
> - **Editable in Part 6 ONLY:** `platodoom/films.py` and Part 6 test files (new FS-050 Part 6 test suite + legacy studio test migration where explicitly targeted).
> - **Strictly READ-ONLY / DO NOT EDIT:** All other `platodoom/*.py` (merged in Parts 1–4), `notebooks/*.ipynb` (merged in Part 5), `web/`, `server/`, `curation/`, `scripts/`, `bin/`, `package.json`, and `LANGUAGE.md` (Parts 1–5 & 7 are 100% file-disjoint).

---

## 1. Current Project Shape, Runtime Environment & Entry Points

### 1.1 Workspace Layout (Part 6 Relevant Slice)
- **Primary Editable Target:** `platodoom/films.py` (`35,096` lines, pure Python stdlib loopback HTTP server + single embedded HTML/CSS/JS SPA).
  - `L1–L270`: Constants, `FILMS_MODES_REGISTRY` (`default`, `swap`, `image`, `voice`), exceptions (`FilmsError`, `FilmsValidationError`, `FilmsAuthError`, `FilmsDriveError`).
  - `L274–L1942`: Secret preview masking, `~/.platodoom/config.json` `0o600` atomic R/W, Gemini key & HF token helpers (`resolve_hf_token`, `save_hf_token`, `resolve_gemini_api_key`, `save_gemini_api_key`), image/video payload inspectors, `OrthoPreviewStagingStore`, `FilmsAuthManager` (OAuth 2.0 loopback PKCE), `ThumbnailLRUCache`.
  - `L1945–L4274`: Legacy `FilmsDriveClient` (unused at runtime except Drive `.ipynb` launcher sync), multipart/streaming temp-file upload helpers, headless browser helpers.
  - `L4280–L28623`: `_render_locked_html(port)` and `_render_studio_html(csrf_token, port)` (**Python f-string** using `{{` / `}}` escaped braces for all CSS & JS!):
    - `L4317–L6655`: `<style>...</style>`
    - `L6656–L9027`: Studio HTML markup (top bar + Gemini/HF drawers, 5 workspace tabs: `#wsTabRefs`, `#wsTabKnightcore`, `#wsTabImageStudio`, `#wsTabVoiceStudio`, `#wsTabBatchBacklog`, plus modals `#imgPromoteModal`, `#vocLockModal`, `#vocEditVoiceModal`, `#vocSendToClipModal`, `#kcPickTakeModal`).
    - `L9028–L28620`: **Single `<script>` block** (`len(re.findall(r"<script\b", html)) == 1`, verified by `node --check`).
  - `L28629–L29568`: `_QuietThreadingHTTPServer`, `WatermarkJobManager`, Image Studio & Voice Studio job/voice enrichers (`_build_image_studio_media_url`, `_enrich_image_studio_job`, `_normalize_voice_studio_gpu_status`, `_enrich_voice_studio_job`, `_enrich_voice_studio_voice`), and legacy Episode Studio pre-flight helpers (`_build_room_acoustics_ui_metadata`, `_inspect_episode_voice_and_staleness`, `_resolve_episode_route_render_profile`).
  - `L29571–L34443`: `FilmsLocalServer` (strict `127.0.0.1` binding, `Host` + `Origin` + `Sec-Fetch-Site` + `HttpOnly; SameSite=Strict` session cookie + `X-Platodoom-CSRF` header guards, zero eager cloud SDK imports at boot) and `_build_handler_class()` (all HTTP routes).
  - `L34454–L35096`: LLM lease helpers (`acquire_films_llm_lease`, `heartbeat_films_llm_lease`, `release_films_llm_lease`), singleton server lifecycle (`ensure_films_server`, `get_films_status`, `stop_films_server`), and CLI entrypoint `run_films_cli()`.
- **Merged Parts 1–4 Modules Consumed READ-ONLY by `platodoom/films.py`:**
  - `platodoom/llm_providers.py` (`6,511` lines) — Universal Lane 1/2 LLM registry, 3-tier capability prober, `CompileJobManager`, `CancellationToken`, secret redaction.
  - `platodoom/director_room.py` (`3,594` lines) & `platodoom/director_tools.py` (`1,916` lines) — Parallel Live Director Production Room (`00`–`05c`), `ChapterWorkspace`, live events, inline edit with scoped invalidation, cancel, Pre-Image Coherence Gate, Phase 1→2→3 orchestration, `channel_continuity.json`.
  - `platodoom/world_deltas.py` (`2,420` lines) — Base-Anchored World-Delta replay, Phase 2 manifest & `WORKER_LOST` GCS reconciliation, `reroll_phase2_asset_and_cascade()`, Phase 3 100% GCS pre-flight lock (`MISSING_PREREQUISITE_IMAGES`), `commit_chapter_continuity()`, `compile_chapter_episode()`.
  - `platodoom/image_studio.py` (`2,183` lines) — Expanded 3 gates (Gate 1 `validate_media_proxy_path`, Gate 2 `derive_reference_source_kind`, Gate 3 `promote_output_to_reference_library` with `state_variants` & dual stylized provenance).
  - `platodoom/channels.py` (`14,812` lines) — Pure native audio (`VALID_CLIP_VOICE_MODES = ("native",)`, `assert_pure_native_video_audio`, `RETIRED_VOICE_MODE`), per-clip `resolve_clip_realism_lora_active()`, 6-key `voice_profile` validators, immutable `RefRegistry`, fail-fast `validate_ref2va_prompt()`.
  - `platodoom/episode_compiler.py` (`6,837` lines), `platodoom/image_prompt_compiler.py` (`2,221` lines), `platodoom/character_swap.py` (`1,966` lines) — Universal LLM provider/thinking/cancel-enabled compilers.
  - `platodoom/leases.py` (`2,790` lines) & `platodoom/films_colab.py` (`8,637` lines) — Cross-process 4-Plane 1-GPU Exclusivity Lock (`ColabGPUBusyError` HTTP `409`, `probe_colab_gpu_planes`, `build_colab_gpu_lock_hooks`, all Colab launch entrypoints).
  - `platodoom/voice_studio.py` (`6,187` lines) — Standalone Voice Studio (100% preserved).

### 1.2 Verified Local Runtime & Verification Toolchain
- **Playwright + Pytest Interpreter:** `/opt/anaconda3/bin/python3` has **both** `playwright` and `pytest` installed (`anaconda playwright+pytest OK`); `/opt/homebrew/bin/python3` (3.14) does **not** have `playwright` or `pytest`.
- **Important Self-Containment Rule (Verified in `test_fs043_part3_studio_dialogue_bridge_ui.py`):** Under `/opt/anaconda3/bin/python3`, site-packages contains an unrelated `tests` package; Part 6 test files MUST be self-contained (zero `from tests.*` imports) or insert `TESTS_DIR` explicitly onto `sys.path` before importing sibling helpers.
- **V8 JS Syntax Check:** `node` `v24.9.0` is installed on `PATH` for `node --check` validation of the extracted single `<script>` block from `_render_studio_html()`.

---

## 2. Current End-to-End Dataflow & Storage

### 2.1 Security & Bootstrap Handshake (`FilmsLocalServer`)
1. `platodoom films` launches `FilmsLocalServer` on `127.0.0.1:<port>` with 256-bit `bootstrap_token`, `session_cookie_token`, and `csrf_token`.
2. Browser hits `GET /launch?token=<bootstrap_token>[&workspace=<ws>&channel=<cid>]` → sets `HttpOnly; SameSite=Strict` cookie `platodoom_films_sid` → `302 /?...`.
3. `GET /` serves `_render_studio_html(owner.csrf_token, owner.port)` (strict CSP: `default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'`, `X-Frame-Options: DENY`).
4. All `/api/*` requests pass `_guard_api(require_csrf=(method not in ("GET", "HEAD")))` validating `Host`, `Origin`, `Sec-Fetch-Site`, session cookie, and `X-Platodoom-CSRF`.

### 2.2 Storage & State Flows
- **Local Config & Secrets (`~/.platodoom/config.json`, `0o600` atomic write):** Stores `storage` (GCS bucket/project/credentials), `auth.hf_token`, `films.gemini_api_key`, `llm_providers` (Lane 1 API keys/base URLs/models/presets/default_thinking via `llm_providers.save_provider_credential()`), per-channel preferences (`compiler_backend`, `sticky_render_profile`, `aspect_ratio`, `seed_bank`, etc.). Project `.platodoom.json` strips all `_FORBIDDEN_PROJECT_SECRET_KEYS`.
- **Local Atomic Director Chapter Workspace (`~/.platodoom/films/director/<channel_id>/<chapter_id>/`, `0o700`):** Managed by `ChapterWorkspace` (`director_tools.py`), storing monotonic versioned JSON records (`chapter.json`, `scenes/<sid>.json`, `entities.json`, `shots/<sid>.json`, `visual_briefs/<eid>.json`, `world_deltas.json`, `messages/<mid>.json`, `phase2_manifest.json`) and channel continuity at `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (optionally mirrored async to `{GCS Single Source of Truth}` under `channels/<cid>/director/...`).
- **Local Cross-Process 4-Plane Colab GPU Lock (`~/.platodoom/locks/colab_gpu_session.{json,lock}` + `~/.platodoom/leases/`):** Managed by `leases.py`, inspected alongside GCS Plane 1 (`{image_studio,voice_studio,direct_studio}/session/active.json`) and GCS Plane 2 (`queue/{episodes,swap}/`, `platodoomsocial/queue/`).
- **`{GCS Single Source of Truth}` (`gs://<bucket>/`):**
  - Shared reference libraries: `refs/{people,scenes,styles,videos,voices}/`, `refs/assets/{props,weapons,vehicles}/`, `refs/state_variants/<entity_id>/<state_hash>.png`.
  - Channel packs: `channels/<cid>/{channel.json,sets/,music/,episodes/<eid>/,jobs/<jid>/}`.
  - Live studios: `image_studio/{session/,inbox/,jobs/,uploads/}`, `voice_studio/{session/,inbox/,jobs/,uploads/}`, `direct_studio/session/active.json`.
  - Batch FIFO queues & public feed: `queue/{episodes,swap}/`, `feeds/catalog.json`.

### 2.3 Current HTTP Route Map in `FilmsLocalServer._build_handler_class` (`L30578–L34443`)
| Route Prefix | Current Status & Part 6 Impact |
|---|---|
| `GET /api/status`, `POST /api/config/{gcs,gemini-key,hf-token}`, `POST /api/gcs/init`, `GET /api/feeds/catalog`, `GET /api/modes` | **Extend:** `get_status_payload()` (`L30468`) currently falls back to `default_backend: "agy-local"`; update to `"auto"` + embed redacted universal LLM provider summary (or add dedicated `/api/llm/*` routes) and scrub secrets. |
| `GET/POST /api/files*`, `/api/ortho/*`, `/api/oauth/*`, `/api/auth/*` | **Preserve intact** (Reference Library, Gemini ortho staging, Drive OAuth for Colab launcher shells). |
| `GET/POST /api/channels`, `GET /api/channels/<cid>` (`L31247`) | **Update:** Remove `room_acoustics_presets` (`L31259, L31316`) & keep `valid_voice_modes` strictly `["native"]`; pass universal `compiler_capabilities` (with `providers` + `auto_resolution`). |
| `POST /api/channels/<cid>/settings` (`L31513`) | **Fix drift:** Remove `ch_manifest["default_compiler_backend"]` write (`L31534`, default `"agy-local"` → `"auto"`), accept/persist universal provider settings (`compiler_backend`, `compiler_preset`, `compiler_model_id`, `compiler_thinking`, etc. via `channels.save_channel_preferences` / `llm_providers.save_provider_credential`). |
| `POST /api/channels/<cid>/dialogue/assemble` (`L31591–L31713`) | **RETIRE (Fail-Fast `400 RETIRED_VOICE_MODE`):** Currently imports `platodoom.dialogue_assembler.assemble_clip_dialogue_track`. Must remove import and reject immediately with HTTP `400` `RETIRED_VOICE_MODE` (B-03 / §3.4 / EC-14). |
| `POST /api/channels/<cid>/clips/compile` (`L31714–L31811`) | **Clean + Async + Universal LLM:** Call `assert_pure_native_video_audio(...)` immediately; remove `req_is_studio_voice`, `dialogue_track`, `voice_swap`, `voice_references`, `room_acoustics_preset`, and `timeout_sec` (`L31800`); default backend `"auto"`; forward `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`; support cancellable async mode returning `HTTP 202` + `compile_job_id`! |
| `POST /api/channels/<cid>/compile` (`L32077–L32169`) | **Clean + Async + Universal LLM:** Stop auto-hydrating `body["voices"]` from GCS `refs/voices/` (`L32116–L32132`); fail fast with `RETIRED_VOICE_MODE` on retired voice fields; forward universal LLM kwargs & support async `compile_job_id` mode. |
| `POST /api/channels/<cid>/reroll-clip` (`L32170–L32308`) | **Clean + Async + Universal LLM:** Remove `target_is_dialogue_locked`, `target_is_studio_voice`, `voice_swap`, `dialogue_track`, `room_acoustics_preset`, and GCS `voices` hydration (`L32200–L32297`); fail fast `RETIRED_VOICE_MODE`; forward universal LLM kwargs & support async `compile_job_id`. |
| `POST /api/channels/<cid>/episodes/publish` (`L32309`), `POST /api/channels/<cid>/colab/launch` (`L32543`), `POST /api/channels/<cid>/batch/enqueue` (`L32653`), `POST /api/batch/enqueue` (`L33125`) | **Fix Per-Clip Realism LoRA + Pure Native Gate + `COLAB_GPU_BUSY` 409:** Fix `_inspect_episode_voice_and_staleness` & `_resolve_episode_route_render_profile` (`L29363–L29451`) to remove episode-wide `has_talking_clips`/`has_precision_override` downgrade, enforce `assert_pure_native_video_audio`, preserve `realism_30step` for mixed chapters while verifying per-clip `realism_lora_active`, and let `ColabGPUBusyError` surface as HTTP `409 COLAB_GPU_BUSY`. |
| `POST /api/channels/<cid>/swap/compile` (`L32337`) | **Extend + Async + Universal LLM:** Forward `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`; support async `compile_job_id`. |
| `POST /api/image-studio/compile-prompt` (`L33383`), `POST /api/image-studio/jobs` (`L33550`) | **Extend + Async + Universal LLM:** Forward universal LLM kwargs (`preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`); support async `compile_job_id` on `/compile-prompt`. |
| `POST /api/image-studio/jobs/<jid>/promote` (`L33686–L33716`) | **Expand Gate 3 Forwarding:** Forward `entity_id`, `state_hash`, `provenance`, `style_label`, `visual_style` from request JSON to `ImageStudioGCSStore.promote_output_to_reference_library(...)`! |
| `GET/HEAD /api/image-studio/media` (`L33733–L33750`) | **Verify Gate 1 Passthrough:** Delegates to `owner._get_image_studio_store().read_media_bytes(raw_path)` → `image_studio.validate_media_proxy_path()` (already permits `image_studio/`, `refs/`, `refs/state_variants/`, and 4-segment `channels/<cid>/sets/<file>`, returning `403 FORBIDDEN_MEDIA_PATH` / `400 INVALID_MEDIA_PATH`). |
| `/api/voice-studio/*` (`L33789–L34396`) | **Preserve 100% Intact** for standalone Voice Studio (`platodoom/voice_studio.py`). |
| `/api/watermark/*`, `/api/batch/*` | **Preserve Intact** (except `/api/batch/enqueue` per-clip LoRA / native gate fix & `409 COLAB_GPU_BUSY` propagation on `/api/batch/launch`). |
| **MISSING (Add in Part 6):** `/api/llm/*`, `/api/compile-jobs*`, `/api/channels/<cid>/director/*`, `/api/colab/gpu-lock` | **Net-new loopback routes** wiring Parts 1–4 modules directly to Studio UI (detailed in §4 below). |

---

## 3. Existing Merged Modules & Functions to Reuse (READ-ONLY)

Do **not** re-implement any provider probing, thinking normalization, job cancellation, workspace OCC, World-Delta replay, Phase 2 reconciliation/cascade, pure-native validation, per-clip Realism LoRA resolution, or 4-plane GPU lock probing in `platodoom/films.py`. Reuse these exact tested public interfaces directly:

### 3.1 `platodoom/llm_providers.py` (Part 1)
- `get_llm_providers_status(*, config=None, env=None, refresh=False) -> Dict[str, Any]` (`L1251`) — Returns redacted `{ok, auto_resolution, lane1_api: {hf_router, anthropic, gemini, openai_compat: {presets}}, lane2_cli: {agy, claude, codex, gemini}, concurrency, capability_cache_ttl_sec}`.
- `save_provider_credential(provider_id, *, api_key=None, base_url=None, model_id=None, default_thinking=None, preset_id=None, manual_wire_protocol=None, env=None, config_path=None) -> Dict[str, Any]` (`L731`) — Atomic `0o600` credential/config write into `~/.platodoom/config.json`.
- `resolve_provider(backend='auto', *, preset=None, base_url=None, model_id=None, config=None, env=None, probe_warm_colab=False) -> ResolvedProvider` (`L1109`) & `resolve_auto_provider(...)` (`L933`).
- `probe_model_capabilities(provider_id, model_id=None, *, preset_id=None, base_url=None, hub_api_base_url=..., api_key=None, executable_path=None, config=None, env=None, ttl_sec=None, refresh=False, transport_fn=None, subprocess_fn=None, cancel_token=None) -> ModelCapabilityDescriptor` (`L3778`).
  - `ModelCapabilityDescriptor.to_dict()` (`L539`) fields: `provider_id`, `preset_id`, `model_id`, `base_model_id`, `pinned_provider`, `routing_policy`, `tier` (`1|2|3`), `supports_thinking` (`bool`), `control_kind` (`"none"|"toggle"|"effort"|"budget"|"manual"`), `mandatory` (`bool`), `supported_efforts` (`list[str]`), `default_effort`, `wire_control`, `supported_parameters`, `supports_vision`, `supports_tools`, `max_completion_tokens`, `gated`, `pipeline_tag`, `live_providers`, `agy_effort_slug_map`, `probed_at`, `ttl_sec`, `raw_probe_source`.
- `CompileJobManager` (`L6120`) + `CompileJobContext` (`L6099`) + `CancellationToken` (`L1493`):
  - `submit(worker_fn, *, kind='compile', provider_id=None, model_id=None, metadata=None) -> Dict[str, Any]` (returns snapshot with `compile_job_id`, `kind`, `state` in `queued|compiling|repairing|completed|failed|cancelled`, `result`, `error`, `event_count`, `events`).
  - `get_job(compile_job_id, *, since_seq=0) -> Optional[Dict[str, Any]]`
  - `list_jobs(*, limit=50, state=None) -> List[Dict[str, Any]]`
  - `cancel_job(compile_job_id, *, reason='operator_cancelled') -> Dict[str, Any]` (aborts HTTP sockets + terminates POSIX PGIDs `SIGTERM` → `<=3s` → `SIGKILL` → `<=2s` reap + cleans `0o700` scratch dirs).
  - `shutdown_all(reason='manager_shutdown') -> None` (call inside `FilmsLocalServer.stop()`!).
  - **NOTE:** Instantiate `self.compile_jobs = CompileJobManager()` **per `FilmsLocalServer` instance** (instead of sharing the module global singleton) so multiple servers / parallel tests stay completely isolated and clean up deterministically on `server.stop()`.
- `scrub_secrets_text(text, *, extra_secrets=())` (`L369`), `redact_llm_payload(obj, *, extra_secrets=())` (`L402`), `collect_configured_secrets(...)` (`L329`).
- `LLMProviderError` (`L446`): has `.code`, `.status_code`, `.message`, `.details`, `.to_dict()` (NO `.to_payload()`!).

### 3.2 `platodoom/director_room.py` & `platodoom/director_tools.py` (Parts 3 & 4)
- `DirectorProductionRoom(...)` (`director_room.py:L1302`):
  - `__init__(channel_id, chapter_id, source_text, channel_identity, channel_aesthetic, channel_roster=(), episode_guests=(), auto_create_assets=None, aspect_ratio='9:16', visual_style=None, render_profile='realism_30step', direct_context_mode=False, max_revisions=3, max_workers=None, event_callback=None, cancel_token=None, user_home=None, gcs_store=None, llm_kwargs=None)`
  - `run() -> Dict[str, Any]` — Executes Phase 1 (`00`–`05c`) to quiescence + Pre-Image Coherence Gate.
  - `inspect_workspace(kind=None, record_id=None) -> Dict[str, Any]` (`L2785`) — Returns redacted `{ok, channel_id, chapter_id, status, active_workers, active_worker_count, max_observed_concurrency, worker_cap, open_needs_reply_messages, coherence_gate, inventory, recent_events, [record]}`.
  - `operator_edit_artifact(kind, record_id, updated_payload, *, expected_version=None) -> Dict[str, Any]` (`L2822`) — Optimistic version-checked commit + scoped downstream invalidation (`scenes/<sid>` → invalidates `shots/<sid..>` & `world_deltas`; `entities` → invalidates affected shots & `world_deltas`; `shots/<sid>` → invalidates downstream shots & `world_deltas`; `visual_briefs/<eid>` → in-place version bump only).
  - `cancel(reason='operator_cancelled') -> Dict[str, Any]` (`L2936`) — Cancels active workers via `CancellationToken` while preserving committed workspace checkpoints.
  - `handoff_phase1_to_phase2(...)` (`L2995`), `run_phase2_with_gpu_lock(...)` (`L3071`), `run_phase3_with_gpu_lock(...)` (`L3126`), `build_director_gpu_lock_hooks(...)` (`L2976` / `L3407`).
  - `build_tier2_shot_director_repair_fn(room, *, scene_id, shot_id)` (`L3437`).
- `ChapterWorkspace(channel_id, chapter_id, *, user_home=None, gcs_mirror=None)` (`director_tools.py:L621`):
  - `list_inventory(kind=None)`, `read_record(kind, record_id=None)`, `write_record(...)`, `load_channel_continuity()`, `list_prior_chapters()`, `read_prior_chapter(record_id=None)`.
  - `list_messages(workspace, *, to_role=None, from_role=None, status=None, needs_reply=None)` (`director_tools.py:L1681`).
  - `resolve_director_user_home(env=None)` (`director_tools.py:L216`).
- `DirectorRoomError` (`director_room.py:L330`) & `DirectorToolError` (`director_tools.py:L184`): both have `.code`, `.status_code`, `.message`, `.details`, `.to_dict()` (NO `.to_payload()`!).

### 3.3 `platodoom/world_deltas.py` (Part 3)
- `build_phase2_manifest(workspace, *, visual_style=None, aspect_ratio=None, resolution_tier='2k', act_promotions=(), persist=True) -> Dict[str, Any]` (`L938`)
- `reconcile_phase2_manifest_against_gcs(manifest, *, gcs_store, image_studio_store, reconcile_subbatch_2=True) -> Dict[str, Any]` (`L1149`) — `WORKER_LOST` resume reconciliation against live GCS object existence (`0` duplicate GPU renders, finishes unpromoted `out_01.png` via zero-download `rewriteTo`).
- `execute_phase2_subbatches(workspace, *, gcs_store, image_studio_store, wait_for_job_fn, gpu_lock_hooks=None, shutdown_receipt_fn=None, compiler_kwargs=None, cancel_token=None, manifest=None, session_id=None) -> Dict[str, Any]` (`L1539`)
- `reroll_phase2_asset_and_cascade(workspace, *, target_ref_id, gcs_store, image_studio_store, wait_for_job_fn, override_visual_brief=None, compiler_kwargs=None, cancel_token=None) -> Dict[str, Any]` (`L1696`) — Warm operator re-roll returning `{ok, rerolled_target, invalidated_variant_ids, rerendered_variants, unaffected_variant_ids, [variant_ref_remap]}`.
- `verify_phase3_episode_assets_locked(gcs_store, episode_manifest, *, channel_id=None, max_workers=4) -> Dict[str, Any]` (`L1885`) — Raises `WorldDeltaError("MISSING_PREREQUISITE_IMAGES", ...)` on any missing/zero-byte GCS PNG (`0` GPUs booted).
- `commit_chapter_continuity(workspace, *, replay_result=None, gcs_store=None) -> Dict[str, Any]` (`L2041`)
- `compile_chapter_episode(workspace, *, gcs_store, episode_id=None, director_repair_fn=None, director_repair_factory=None, gpu_lock_hooks=None, compiler_kwargs=None, cancel_token=None, enqueue_fn=None, commit_continuity=True) -> Dict[str, Any]` (`L2157`)
- `WorldDeltaError` (`L69`): has `.code`, `.status_code`, `.message`, `.details`, `.to_dict()` (NO `.to_payload()`!).

### 3.4 `platodoom/image_studio.py`, `platodoom/channels.py`, Compilers & `platodoom/leases.py` (Parts 2 & 4)
- `image_studio.py`:
  - `validate_media_proxy_path(object_path)` (`L494`), `derive_reference_source_kind(gcs_object_path, explicit_kind=None)` (`L540`), `ImageStudioGCSStore.promote_output_to_reference_library(..., entity_id=None, state_hash=None, provenance=None, style_label=None, visual_style=None)` (`L1953`).
- `channels.py`:
  - `VALID_CLIP_VOICE_MODES = ("native",)` (`L219`)
  - `assert_pure_native_video_audio(*, voice_mode=None, voice_swap=None, voice_references=None, voice_refs=None, voices=None, dialogue_track=None, prompt_texts=(), clip_index=None) -> str` (`L3439`) — Fails fast with `RETIRED_VOICE_MODE`.
  - `resolve_clip_realism_lora_active(render_profile, *, visual_style=None, dialogue_mode='non_verbal_only', has_spoken_dialogue=False, prompt_text='', detailed_description='') -> bool` (`L4125`).
  - `resolve_effective_render_profile_for_style(...)` (`L7980`) — Keeps `realism_30step` at episode level for photorealistic chapters regardless of talking clips; per-clip LoRA bypass handled via `realism_lora_active`.
- `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`:
  - `get_compiler_capabilities(config=..., env=...)` (`episode_compiler.py:L550`) & `get_image_compiler_backends_status(config=..., env=...)` (`image_prompt_compiler.py:L463`) already return `default_backend`, `auto_resolution`, and `providers`.
  - `compile_episode_prompts()`, `reroll_single_clip()`, `compile_single_custom_clip()`, `compile_director_clip()`, `compile_qwen_image_prompt()`, `compile_character_swap_prompt()` all accept `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`, `config`.
- `leases.py`:
  - `ColabGPUBusyError` (`L1313`): `code = "COLAB_GPU_BUSY"`, `status_code = 409`, `.to_dict()` returns `{ok: False, error_code: "COLAB_GPU_BUSY", status_code: 409, blocking_plane, holder, remediation, message, details}` (NO `.to_payload()`!).
  - `probe_colab_gpu_planes(gcs=..., env=..., config=...)` (`L2244`), `inspect_colab_gpu_lock(env=...)` (`L2227`), `build_colab_gpu_lock_hooks(...)` (`L2691`).

---

## 4. Required Code Edits, Additions & Callers in `platodoom/films.py`

### 4.1 CRITICAL Root-Cause Fix: Unified Exception Serialization & Secret Redaction (`L34406–L34424`)
- **Current Defect:** `_dispatch()` catches `FilmsError` (`to_payload()`), then checks ONLY `if hasattr(exc, "to_payload") and hasattr(exc, "status_code"):`. **ALL FIVE** new Part 1–4 exception classes (`ColabGPUBusyError`, `LLMProviderError`, `DirectorRoomError`, `DirectorToolError`, `WorldDeltaError`) implement `.to_dict()` + `.status_code`, NOT `.to_payload()`. Consequently, every HTTP `409 COLAB_GPU_BUSY`, `400/422/503 LLMProviderError`, `422 DirectorRoomError`, `400/403/404 DirectorToolError`, and `400/404/422 WorldDeltaError` currently collapses into an unredacted `HTTP 500 INTERNAL_ERROR`!
- **Required Fix:**
  1. Handle both `to_payload()` and `to_dict()` (normalizing `err_body.setdefault("code", err_body.get("error_code") or getattr(exc, "code", "ERROR"))` AND `err_body.setdefault("error_code", err_body["code"])` so both client contracts succeed).
  2. Scrub every error response body and fallback `500` message through `llm_providers.redact_llm_payload()` / `scrub_secrets_text()` so zero tokens (`hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, configured keys) can ever leak (EC-08 / §3.6.1).
  3. Also allow `FilmsLocalServer.__init__` (`L29581`) to accept optional test/DI hooks `transport_fn`, `subprocess_fn`, `director_wait_for_job_fn`, `director_shutdown_receipt_fn`, `colab_health_probe_fn` (preserving all existing kwargs!) and initialize `self.compile_jobs = CompileJobManager()` + `self._director_rooms: Dict[str, Any] = {}`, shutting down/cancelling both cleanly in `FilmsLocalServer.stop()` (`L29665`).

### 4.2 Pure Native MiniMax-H3 Audio Cleanup & `default_character_ref` Removal (§3.4, B-03, EC-14)
- **Server-Side Edits (`platodoom/films.py`):**
  1. `FILMS_MODES_REGISTRY["default"]["required_inputs"]` (`L137–L138`): Replace `"<Audio 1..3> (optional GCS refs/voices/)"` with pure native audio description (`"Pure native MiniMax-H3 audio (0 video voice refs)"`).
  2. Delete `_build_room_acoustics_ui_metadata()` (`L29331–L29360`) and remove `room_acoustics_presets` from `GET /api/channels/<cid>` (`L31259, L31316`). Keep `valid_voice_modes: ["native"]`.
  3. Retire `POST /api/channels/<cid>/dialogue/assemble` (`L31591–L31713`): Remove `from platodoom.dialogue_assembler import assemble_clip_dialogue_track` and fail fast immediately with `HTTP 400` `RETIRED_VOICE_MODE` explaining that precision audio locking / `dialogue_assembler.py` video coupling has been removed in favor of 100% pure native MiniMax-H3 audio.
  4. `POST /api/channels/<cid>/clips/compile` (`L31714–L31811`):
     - Call `assert_pure_native_video_audio(voice_mode=..., voice_swap=..., voice_references=..., voice_refs=..., voices=..., dialogue_track=..., prompt_texts=..., clip_index=...)` before compilation.
     - Remove `req_dt_locked`, `req_is_studio_voice`, `dialogue_track`, `voice_swap`, `voice_references`, `room_acoustics_preset`, and `timeout_sec` (`L31800–L31802`).
  5. `POST /api/channels/<cid>/compile` (`L32077–L32169`):
     - Remove automatic GCS `refs/voices/` hydration (`L32116–L32132`); run `assert_pure_native_video_audio(...)` on request payload so any legacy `voices`/`voice_refs`/`voice_mode`/`voice_swap`/`dialogue_track` fails fast with `HTTP 400 RETIRED_VOICE_MODE`.
  6. `POST /api/channels/<cid>/reroll-clip` (`L32170–L32308`):
     - Remove `target_is_dialogue_locked`, `target_is_studio_voice`, `voice_mode` override relaxation, `dialogue_track`, `voice_swap`, `room_acoustics_preset`, and GCS `voices` hydration (`L32200–L32297`). Fail fast `RETIRED_VOICE_MODE` on retired fields.
  7. **PRESERVE Standalone Voice Studio Routes (`L33789–L34396`) & `_lock_voice_from_job_enriched` (`L30356–L30447`):** Keep all `/api/voice-studio/*` endpoints, `POST /api/channels/<cid>/voices/upload` (if used by Reference Library `voices` tab — verify `/api/files/upload` handles Reference Library uploads while channel rail `4. Voice References` is removed), and standalone `voice_meta.json` `default_character_ref` metadata intact!
- **Frontend HTML/JS Edits (`_render_studio_html`, `L4308–L28623`):**
  1. **Remove `default_character_ref` auto-stamping & Voice Swap promotion in Episode Studio / `{Custom Clip Builder}`:**
     - Remove `resolveDefaultVoiceForCharacterJS`, `assignVoiceToCharacterInlineJS`, `createInlineCharVoiceBadgeJS` (`L12250–L12395`).
     - Remove `default_character_ref` auto-resolution & `voice_id`/`speaking` stamping when attaching a person chip in `{Custom Clip Builder}` (`L13987`, `L14021–L14041`): characters whose standalone Voice Studio `voice_meta.json` lists `default_character_ref` MUST attach cleanly as pure visual references (`voice_id` omitted, zero promotion, zero `{errors}`).
     - Remove `default_character_ref` forwarding in `buildKcSelectedAssets` (`L20357`, `L20385`), `buildVoiceSwapPayloadFromBindingJS` (`L11661`), and `renderClipDialogueTrackEditorJS` (`L17807–L17808`).
     - **PRESERVE** standalone Voice Studio `default_character_ref` metadata display/edit inside `#voiceStudioView` (`L25878`, `L26459`, `L27090`, `L27119`, `L27144`) and Reference Library `voices` tab (`L9534`).
  2. **Remove ALL video-pipeline `voice_swap`, `precision_override`, `legacy_timbre`, `<Audio 1..3>`, `room_acoustics`, and `dialogue_track` UI:**
     - Channel Rail `4. Voice References` panel (`L7292–L7311`) and `renderKcVoices()` (`L15409–L15618`) & `kcVoiceFileInput` upload hook (`L21590–L21620`).
     - Custom Clip Builder legacy voice controls (`L7370–L7460`: `#ccVoiceCapPill`, `#ccMultiSpeakerVoiceSwapWarn`, `#ccVoiceModeBar`, `#ccRoomAcousticsWrap`, `#ccPrecisionOverrideWrap`, `#ccVoiceModeExplain`, `#ccVoiceRefAdvisoryStrip`, `#ccPrecisionOverridePanel`, `#ccLegacyTimbreDisclosure`, `data-cctab="voices"`, `#ccEmptyDialogueVoiceSwapWarn`). Update Custom Clip Builder header & cap pills strictly to `1..9` visual references + pure native MiniMax-H3 audio (`0` video voice refs).
     - Precision Override Turbo Advisory banner (`L7169–L7172`), `#kcPickTakeModal` (`L8999–L9024`), and Voice Studio → Episode Clip bridge `#vocSendToClipModal` (`L8963–L8996`, `L26292–L26294`, `L27159–L27283`, `L27451–L27466`).
     - Legacy JS voice helpers (`L11199–L11835`, `L12204–L12560`, `L13303–L13540`, `L13775–L14490`, `L17080–L17450`, `L17744–L18468`, `L19055–L19575`, `L19660–L19810`, `L20340–L20575`).
     - **PRESERVE** per-clip pure native `Dialogue ON / OFF` toggle (`dialogue_mode`: `"non_verbal_only"` vs `"dialogue_allowed"`), `{Custom Clip Builder}` manual keyframe uploads & selectors (`start_frame`, `middle_frame`, `end_frame` — `L10906–L11970`, `L13591–L13670`, `L18935–L19005`), visual retention mode controls, visual style presets & dual provenance toggles, and `Needs Re-Compile` state machine for pure-native clip edits!

### 4.3 Per-Clip Realism LoRA (`r34l1sm`) Enforcement (§3.5 #4, B-04, EC-17)
- **Server-Side (`L29363–L29451`):**
  - Refactor `_inspect_episode_voice_and_staleness()` and `_resolve_episode_route_render_profile()`:
    - Enforce `assert_pure_native_video_audio(...)` on every clip (`RETIRED_VOICE_MODE` fail-fast).
    - Keep `evaluate_clip_recompile_status(c)` stale-clip check (`CLIP_NEEDS_RECOMPILE`).
    - **STOP** episode-wide `has_talking_clips` / `has_precision_override` downgrade: resolve episode profile cleanly via `resolve_effective_render_profile_for_style(..., has_precision_override=False, has_talking_clips=False)` so mixed photorealistic chapters retain `realism_30step` at the episode level.
    - Compute per-clip `realism_lora_active` via `channels.resolve_clip_realism_lora_active(...)` on every clip (`False` on talking clips, stylized clips, `base_*`, `turbo_8step`; `True` ONLY on silent photorealistic `realism_30step` clips).
- **Frontend JS (`L13161–L13205`, `L17160–L17315`, `L19620–L19635`):**
  - Compute per-clip `resolveClipRealismLoraActiveJS(clip, profile, effStyle)` mirroring `channels.resolve_clip_realism_lora_active()`.
  - `syncDraftPromptsForProfile(pid)`: strip `r34l1sm` ONLY on talking clips / non-LoRA profiles, while keeping `r34l1sm` on silent clips in the same `realism_30step` photorealistic draft.
  - `checkRef2vaTechnicalGuards(clip)` & `renderKcDraft()`: enforce `FORBIDDEN_PROFILE_COMBO` guard if `r34l1sm` appears on a talking clip, and display per-clip `r34l1sm ON` (silent) vs `r34l1sm OFF (Talking Clip)` badge on each clip card!

### 4.4 Universal LLM Provider Registry, Dynamic 3-Tier Thinking Controls & Cancellable Async Compiles (§3.6.1–§3.6.3, B-06, B-08, EC-06, EC-18)
- **New Loopback API Routes in `FilmsLocalServer._build_handler_class`:**
  1. `GET /api/llm/providers[?refresh=1]` → `llm_providers.get_llm_providers_status(config=owner._config_override, env=owner.env, refresh=...)`.
  2. `POST /api/llm/providers/config` → validates + saves Lane 1 provider settings (`provider_id`, `preset_id`, `api_key`, `base_url`, `model_id`, `default_thinking`, `manual_wire_protocol`) via `llm_providers.save_provider_credential(...)`, syncs `owner._config_override` if set, returns redacted status (NEVER echoes raw secrets!).
  3. `POST /api/llm/capabilities` → calls `llm_providers.probe_model_capabilities(provider_id, model_id, preset_id=..., base_url=..., api_key=..., config=..., env=..., refresh=..., transport_fn=owner._transport_fn, subprocess_fn=owner._subprocess_fn)` returning `{ok: True, capabilities: descriptor.to_dict()}` (surfaces exact `LLMProviderError` codes like `HF_ROUTER_MODEL_UNROUTABLE`, `HF_ROUTER_PROVIDER_UNAVAILABLE`, `UNSUPPORTED_THINKING_EFFORT` cleanly with redacted payload!).
  4. `GET /api/compile-jobs[?limit=50&state=...]` → `owner.compile_jobs.list_jobs(...)`.
  5. `GET /api/compile-jobs/<compile_job_id>[?since_seq=0]` → `owner.compile_jobs.get_job(jid, since_seq=...)` (`404 COMPILE_JOB_NOT_FOUND` if missing).
  6. `POST /api/compile-jobs/<compile_job_id>/cancel` → `owner.compile_jobs.cancel_job(jid, reason=...)` (immediately aborts active HTTP socket / kills POSIX PGID via `CancellationToken`, returns `{ok: True, compile_job_id, state: "cancelled", cancel_summary}`).
  7. **Async Cancellable Mode on ALL Local Studio Compile Endpoints:**
     - `POST /api/channels/<cid>/clips/compile`
     - `POST /api/channels/<cid>/compile`
     - `POST /api/channels/<cid>/reroll-clip`
     - `POST /api/channels/<cid>/swap/compile`
     - `POST /api/image-studio/compile-prompt`
     - Support **both**:
       - `async: true` (used by Studio UI by default): submits worker to `owner.compile_jobs.submit(...)` passing `ctx.cancel_token` down to the compiler (`cancel_token=ctx.cancel_token`), returning **`HTTP 202 Accepted`** `{ok: True, compile_job_id, state: "queued", ...}` immediately with zero wall-clock kill timer!
       - Synchronous default (`async` omitted/false): keeps backward compatibility for existing synchronous callers & tests while still accepting universal provider/thinking kwargs (`backend`/`compiler_backend`, `preset`, `base_url`, `model_id`, `thinking`, `manual_wire_protocol`) and passing **zero** arbitrary timeout!
- **Frontend UI (`_render_studio_html`):**
  1. Top-bar **LLM Providers** drawer button (`#llmProvidersDrawerBtn` + `#llmProvidersDrawer`) alongside `#geminiKeyDrawerBtn` and `#hfKeyDrawerBtn`:
     - Displays active `"auto"` resolution badge (e.g. `agy-local` when `agy` on `PATH`, or `hf_router · Qwen/Qwen4-35B-A3B · high` when `HF_TOKEN` configured, or `NO_LLM_COMPILER_CONFIGURED`).
     - Lane 1 APIs configuration (HF Router reusing `HF_TOKEN`, OpenAI-Compat with quick-fill presets: OpenRouter, OpenAI, xAI/Grok, Ollama, LM Studio, `llama.cpp`, MLX, Warm Colab Supervisor, Custom URL; Direct Anthropic; Direct Gemini) + Lane 2 auto-discovered CLIs (`agy`, `claude`, `codex`, `gemini`) availability badges.
     - Model ID input + **Probe / Refresh Capabilities** button (`POST /api/llm/capabilities` with `refresh: true`) rendering `tier`, `supports_vision`, `supports_tools`, `max_completion_tokens`, and dynamic thinking widget.
  2. **Dynamic 3-Tier Thinking Control Component (shared across Episode Studio, Director Room, Image Studio, Character Swap):**
     - Driven strictly by `ModelCapabilityDescriptor` from `/api/llm/capabilities`:
       - `supports_thinking === false` or `control_kind === "none"` → hide thinking control cleanly.
       - `control_kind === "toggle"` → render binary On/Off toggle (or disabled OFF if `mandatory === true`).
       - `control_kind === "effort"` / `"budget"` → populate `<select>` strictly with `Model Default` (`"default"`) + exact `descriptor.supported_efforts` (omitting `"off"`/`"none"` when `mandatory === true`; e.g., `Qwen/Qwen4-35B-A3B` offers ONLY `Model Default`, `xhigh`, `high`, `low`, `none` — NEVER unsupported `"medium"` or `"off"`).
       - `tier === 3` / `control_kind === "manual"` → default strictly to `Model Default` with opt-in `manual_wire_protocol` select (`omit`, `reasoning_effort`, `reasoning_object`, `chat_template_kwargs_enable_thinking`).
  3. **Update All 3 Existing Compiler Bars + Replace Hardcoded `"agy-local"` Defaults (`L7576, L7727, L8004, L12749, L12821, L14365, L19729, L19892, L19975, L22275, L23227, L25042, L30496, L31534, L31799`):**
     - Default backend everywhere to `"auto"`, populate options dynamically from universal provider status (preserving legacy `agy-local`, `gemini`, `qwen3.8-27b` values for backward compat!), pair with the dynamic Thinking selector, and render a live **Cancel Compile** button + job telemetry bar (`queued` → `compiling` → `repairing` → `completed`/`failed`/`cancelled`) wired to `POST /api/compile-jobs/<id>/cancel`!

### 4.5 Parallel Live Director Production Room UI, Phase 2 Warm Re-Roll Cascade & Channel Continuity (§3.2.4, §3.3.3, §3.7.2, EC-13)
- **New Loopback API Routes under `/api/channels/<cid>/director/*`:**
  1. `GET /api/channels/<cid>/director/continuity` — Loads `~/.platodoom/films/director/<cid>/channel_continuity.json` + `list_prior_chapters()` via `ChapterWorkspace` (read-only, returns empty scaffold if Chapter 1 hasn't completed yet).
  2. `GET /api/channels/<cid>/director/chapters` — Lists existing chapter workspaces under `~/.platodoom/films/director/<cid>/` plus active in-memory rooms.
  3. `POST /api/channels/<cid>/director/rooms` — Instantiates `DirectorProductionRoom` with `event_callback` bridged into `CompileJobManager` (`ctx.emit_event(...)`), stores room in `owner._director_rooms[(cid, chapter_id)]`, launches `room.run()` asynchronously via `owner.compile_jobs.submit(kind="director_room", ...)`, and returns **`HTTP 202 Accepted`** `{ok: True, channel_id, chapter_id, compile_job_id, status: "running", direct_context_mode}`. Accepts `source_text`, `chapter_id` (auto-generated if omitted), `direct_context_mode`, `aspect_ratio`, `visual_style`, `render_profile`, `auto_create_assets`, `max_revisions`, `max_workers`, and universal `llm_kwargs`.
  4. `GET /api/channels/<cid>/director/rooms/<chapter_id>[?kind=...&record_id=...&since_seq=...]` — Calls `room.inspect_workspace(kind=..., record_id=...)` (or opens persisted `ChapterWorkspace` from disk if room is historical/completed) + attaches `compile_job` snapshot (events since `since_seq`) and `messages` list via `director_tools.list_messages()`.
  5. `POST /api/channels/<cid>/director/rooms/<chapter_id>/edit` — Calls `room.operator_edit_artifact(kind, record_id, updated_payload, expected_version=...)` (rehydrating `DirectorProductionRoom` on disk if needed) returning `{ok: True, record, version, invalidated}` (surfaces `409 WORKSPACE_VERSION_CONFLICT` cleanly via `DirectorToolError.to_dict()`!).
  6. `POST /api/channels/<cid>/director/rooms/<chapter_id>/cancel` — Cancels both `room.cancel(reason=...)` and its associated `compile_job_id` cleanly, preserving committed checkpoints.
  7. `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/manifest` — Calls `world_deltas.build_phase2_manifest(workspace, ...)` returning Sub-Batch 1 (`v0_base`) & Sub-Batch 2 (`refs/state_variants/<eid>/<hash>.png`) targets.
  8. `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/reconcile` — Calls `world_deltas.reconcile_phase2_manifest_against_gcs(manifest, gcs_store=..., image_studio_store=...)` to inspect/resume after `WORKER_LOST` with `0` duplicate GPU renders.
  9. `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/reroll` — Calls `world_deltas.reroll_phase2_asset_and_cascade(workspace, target_ref_id=..., gcs_store=..., image_studio_store=..., wait_for_job_fn=..., override_visual_brief=..., compiler_kwargs=..., cancel_token=...)` (supporting sync or async `compile_job_id`), returning `{ok: True, rerolled_target, invalidated_variant_ids, rerendered_variants, unaffected_variant_ids, variant_ref_remap}`.
  10. `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase3/compile` — Calls `world_deltas.compile_chapter_episode(workspace, gcs_store=..., episode_id=..., gpu_lock_hooks=build_colab_gpu_lock_hooks(...), compiler_kwargs=..., commit_continuity=...)` (fails fast with `MISSING_PREREQUISITE_IMAGES` before booting any GPU!).
- **Expand Image Studio Promote Route (`L33686–L33716`) & Promote Modal (`L8790–L8832`, `L24552–L24603`):**
  - Forward `entity_id`, `state_hash`, `provenance`, `style_label`, `visual_style` from request body to `ImageStudioGCSStore.promote_output_to_reference_library(...)` so both `refs/state_variants/<entity_id>/<state_hash>.png` and dual stylized provenance (`MISSING_STYLE_LABEL` fail-fast) work over HTTP!
- **Frontend UI (Director Production Room Mode in Channels Studio):**
  - Add a third builder mode button `#kcBuilderModeDirectorBtn` (`Director Production Room`) alongside `#kcBuilderModeCustomBtn` (`Custom Clip Builder`) and `#kcBuilderModeMontageBtn` (`Seed Bank Montage`) inside `#kcBuilderModeGroup` (`L7345`), keeping Custom Clip Builder & Seed Bank Montage 100% preserved!
  - Render `#kcDirectorRoomPanel` containing:
    - Narrative source textarea + chapter ID + `Direct-Context Mode` opt-in checkbox + `Start Production Room` / `Cancel Run` buttons.
    - Live Worker Status pills (`00`–`05c`), active worker count / cap badge, live redacted `films_message` thread stream (showing `needs_reply` open/replied state), and Pre-Image Coherence Gate diagnostics banner.
    - Workspace Artifact Inspector tabs (`chapter`, `scenes`, `entities` with 6-key `voice_profile` display, `shots`, `visual_briefs`, `world_deltas`, `sequences`) with inline JSON/field editor submitting `expected_version` to `/director/rooms/<cid>/edit` and rendering `invalidated[]` list.
    - Phase 2 Base & World-Delta Manifest viewer: Sub-Batch 1 (`v0_base` anchors) & Sub-Batch 2 (`refs/state_variants/...` variants) cards with preview URLs via `/api/image-studio/media?path=...`, **Reconcile GCS (WORKER_LOST Resume)** button, and per-asset **Warm Re-Roll** button displaying cascaded `invalidated_variant_ids` & `rerendered_variants`.
    - Multi-Chapter Continuity drawer displaying `channel_continuity.json` (canonical `entity_id`s, locked 6-key `voice_profile`s, promoted `v0_base` refs, surviving `world_deltas`, prior chapters) + **Phase 3 Compile Episode** trigger (surfacing `MISSING_PREREQUISITE_IMAGES` or `COLAB_GPU_BUSY` cleanly).

### 4.6 4-Plane 1-GPU Exclusivity (`COLAB_GPU_BUSY` HTTP 409) Surface (§3.7.1, EC-20)
- Add `GET /api/colab/gpu-lock` route calling `leases.probe_colab_gpu_planes(gcs=..., env=owner.env, config=owner._config_override, health_probe_fn=owner._colab_health_probe_fn)` returning `{ok: True, busy: bool, blocking_plane, holder, planes}`.
- Ensure all Colab launch routes (`/api/channels/<cid>/colab/launch`, `/api/batch/launch`, `/api/image-studio/session/boot`, `/api/voice-studio/session/boot`, `/api/channels/<cid>/swap/jobs/<jid>/{rerun-sam,proceed-full-swap}`) surface `ColabGPUBusyError` as **`HTTP 409`** with `{ok: False, code: "COLAB_GPU_BUSY", error_code: "COLAB_GPU_BUSY", blocking_plane, holder, remediation, message, details}`.
- Update Studio JS Colab launch error handlers (`launchKcColab`, `bootImageStudioSession`, `bootVoiceStudioSession`, `startBatchBacklogAutorun`, `openBatchBacklogInColab`, swap Colab launchers) to render an actionable `COLAB_GPU_BUSY` alert showing the exact `blocking_plane`, `holder`, and `remediation` (zero silent fallback).

---

## 5. Preserved Surfaces & Test Suite Inventory

### 5.1 Must Remain 100% Green (Zero Regression)
- **`{Custom Clip Builder}` Manual Keyframes & Chaining (`test_fs042_part2_custom_clip_builder_ui.py`):** Preserve `#kcBuilderModeCustomBtn`, `#kcBuilderModeMontageBtn`, `#kcCustomClipComposer`, `#ccSelectedSlotsStrip`, `#ccRefPickerGrid`, `#ccSituationInput`, `#ccFramesSelect`, `#ccChainCheck`, `#ccVerbatimCheck`, `#ccCompileAddBtn`, `#kcClipList`, `#kcPublishBtn`, `#kcResetDraftBtn`, and all `start_frame` / `middle_frame` / `end_frame` (`KC_FRAME_ROLES`) UI & route wiring.
- **Image Studio (`test_fs037_part2_films_api_and_ui.py`, `test_fs040_part2_prompt_compiler_api_and_ui.py`):** Preserve all `#img*` DOM IDs, `/api/image-studio/*` routes, live linter (`lint_qwen_image_prompt`), RGBA preservation, and synchronous `/api/image-studio/compile-prompt` + `/api/image-studio/jobs` auto-compile behavior (while extending with universal LLM provider/thinking/async cancel & Gate 3 promotion fields).
- **Standalone Voice Studio (`test_fs041_part3_voice_studio_api_and_ui.py`):** Preserve 100% of `#voiceStudioView`, `#voc*` DOM IDs (including `#vocLockModal` / `#vocEditVoiceModal` `default_character_ref` metadata), and `/api/voice-studio/*` endpoints.
- **Character Swap, Watermark, Batch Backlog, Reference Library, Single `<script>` Block:** Preserve all `#swap*`, `#wm*`, `#batch*`, `#referenceLibraryView` controls, loopback CSRF/cookie security, and single `<script>` tag invariant (`node --check`).

### 5.2 Legacy Studio Test Suites Requiring Migration / Reference
- **`tests/test_fs046_part2_studio_voice_swap_ui.py` (`1,244` lines) & `tests/test_fs047_part2_studio_dialogue_clarity_ui.py` (`1,049` lines):**
  - Contain the proven `_FakeGCSState` + `_start_fake_gcs_server` + `_StudioClient` + `node --check` + `_launch_playwright_chromium` headless Playwright harness against real `FilmsLocalServer`.
  - Currently assert retired FS-046/FS-047 contracts (`find_fabricated_anatomy_terms` [deleted in Part 2], `voice_swap`, `precision_override`, `legacy_timbre`, `room_acoustics_presets`, `dialogue/assemble`, `default_character_ref` auto-promotion, episode-wide `has_talking_clips` downgrade).
  - **Action for Part 6:** Create a dedicated, self-contained **`tests/test_fs050_part6_studio_director_llm_and_ui.py`** using the same proven fake-GCS + `FilmsLocalServer` + `node --check` + live headless Playwright Chromium harness (run under `/opt/anaconda3/bin/python3`) verifying every Part 6 requirement end-to-end with 0 browser console/page errors, AND migrate/update `test_fs046_part2_studio_voice_swap_ui.py` & `test_fs047_part2_studio_dialogue_clarity_ui.py` (or their retired assertions) so legacy voice-swap assertions reflect FS-050 pure native audio (`RETIRED_VOICE_MODE` fail-fast) cleanly.
  - Also note `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` and `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` test legacy `dialogue/assemble` / `voice_studio_locked` video coupling (outside Part 6's targeted test list, flagged for awareness so we don't confuse retired FS-043/044 dialogue-lock assertions with Part 6 regressions).
