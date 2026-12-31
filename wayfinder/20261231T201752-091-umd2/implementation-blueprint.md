# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 6 Run `20261231T201752-091-umd2`)

## FS-050 PART 6 OF 7 Governance, Local Films Studio UI, Live Director Room & Pure Native Audio Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{Custom Clip Builder}`, `{GCS Single Source of Truth}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; never leak API keys/tokens into DOM or HTTP payloads; preserve manual `start_frame`/`middle_frame`/`end_frame` uploads, `Seed Bank Montage`, `Character Swap`, `Qwen-Image-2.1` Image Studio, and standalone Voice Studio tab 100% intact.
- **STRICT PART 6 SCOPE ONLY (`platodoom/films.py` & Part 6 pytest + Playwright browser verification suites):**
  1. **Live Parallel Director Production Room UI & Phase 2 Warm Re-Roll (§3.2.4, §3.3.3, EC-13):**
     - Wire Studio routes and Live Production Room UI onto Part 3 `platodoom/director_room.py`: stream/poll live worker status (`00`..`05c`), committed artifacts, `films_message` threads, and Pre-Image Coherence Gate diagnostics; expose inline operator **inspect**, **edit** (version bump + scoped downstream invalidation), and **cancel** (clean process-group termination preserving checkpoints); display multi-chapter `channel_continuity.json` inheritance and Phase 1 -> Phase 2 -> Phase 3 progress.
     - Expose Phase 2 warm operator asset inspection & selective re-roll (re-rolling a `v0_base` anchor or equipped asset triggers automatic invalidation and selective re-render of dependent `refs/state_variants/...` PNGs while `Qwen_Image_2_1_Studio.ipynb` is warm) and wire expanded media proxy routes (`channels/<cid>/sets/` & `refs/state_variants/`).
  2. **Universal LLM Provider Settings, Dynamic 3-Tier Thinking Controls & Cancellable Async Compiles (§3.6.1-§3.6.3, B-06, B-08, EC-06, EC-18):**
     - Add Provider Settings routes & UI for Lane 1 HTTP APIs (HF Router default `Qwen/Qwen4-35B-A3B` at `"high"`, OpenAI-compat + presets, Anthropic, Gemini) and Lane 2 auto-discovered CLIs (`agy`, `claude`, `codex`, `gemini`) persisting keys strictly in `~/.platodoom/config.json` (`0o600`) with full secret redaction.
     - Hydrate thinking controls strictly from cached per-model capability descriptors (`ttl <= 300 s`, refreshable): hide on non-reasoning models, binary toggle on toggle-only models, disable OFF when `mandatory: true`, exact supported efforts only (never offering `"medium"` or `"off"` on `Qwen/Qwen4-35B-A3B`; default unprobed custom URLs to `"Model Default"` with opt-in wire override).
     - Convert local studio compile routes to cancellable async jobs returning `compile_job_id` + live status polling/streaming (`queued|compiling|repairing|completed|failed|cancelled`) + working Cancel button (`os.killpg` teardown `<= 5 s`, `0` orphans).
  3. **Pure Native MiniMax-H3 Audio Cleanup, Per-Clip Realism LoRA & GPU Busy Banners (§3.4, §3.5, §3.7.1, B-03, B-04, EC-14, EC-20):**
     - Remove all `voice_swap`, `precision_override` (`dialogue_assembler` route), `legacy_timbre` / `<Audio 1..3>` / `voice_refs`, and `default_character_ref` auto-stamping/promotion (`L12250-12316`, `L14021-14041`) from Episode Studio and `{Custom Clip Builder}`, returning HTTP 400 `RETIRED_VOICE_MODE` on legacy payloads while keeping standalone Voice Studio tab and manual keyframe uploads 100% intact.
     - Replace episode-wide `has_talking_clips` Realism LoRA downgrade (`L29368-29452`) with per-clip `realism_lora_active` visibility/wiring.
     - Render structured `COLAB_GPU_BUSY` (`HTTP 409` naming `blocking_plane`, `holder`, `remediation`) and `MISSING_PREREQUISITE_IMAGES` clearly in Studio UI.
  - **STRICTLY OUT OF SCOPE FOR PART 6 (DO NOT TOUCH):** Do NOT edit any other `platodoom/*.py`, `notebooks/*.ipynb`, `web/`, `server/`, `curation/`, `scripts/`, `bin/`, `package.json`, `.sandcastle/scan-plan-implement-fs050-part{1..5,7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 6 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py` spinning up a real `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus live inspection via `playwright` MCP screenshots/snapshots/console checks) verifying: (1) Live Director Production Room panel streams status/messages/coherence diagnostics with working inline inspect/edit/cancel & Phase 2 warm re-roll; (2) Provider & 3-Tier Thinking controls dynamically match probed capabilities (`Qwen/Qwen4-35B-A3B` exposes `xhigh`/`high`/`low`/`none` with zero `medium`/`off`, hides on non-reasoning, disables OFF on `mandatory: true`, redacts saved keys); (3) async `compile_job_id` status + Cancel button; (4) zero legacy `voice_swap`/`precision_override`/`<Audio 1..3>` controls in Episode Studio & `{Custom Clip Builder}`, HTTP 400 `RETIRED_VOICE_MODE` on legacy payload, manual keyframes + standalone Voice Studio tab intact, per-clip `realism_lora_active`, and `COLAB_GPU_BUSY` banner; (5) `0` browser console errors — and update superseded FS-043/FS-046/FS-047 Part 2 voice-swap UI tests so the suite stays 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T201752-091-umd2/refined-specification.md`, `wayfinder/20261231T201752-091-umd2/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T201752-091-umd2/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-050 Part 6 of 7 — System Architecture, Dataflow, Module Specification & Execution DAG

**Run ID:** `20261231T201752-091-umd2`  
**Owner (Stage 2 Sole Planner):** `architecture-planner`  
**Handoff Target (Stage 3 Sole Implementer):** `architecture-implementer`  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T201752-091-umd2/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Primary Inputs:** [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T201752-091-umd2/wayfinder/20261231T201752-091-umd2/refined-specification.md), [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T201752-091-umd2/wayfinder/20261231T201752-091-umd2/codebase-map.md)

---

## 0. Strict File Ownership Boundary & Non-Regression Contract

To guarantee zero worktree merge collisions with FS-050 Parts 1–5 & 7, Stage 3 (`architecture-implementer`) is strictly confined to:

- **Editable Files ONLY:**
  1. `platodoom/films.py` — Loopback HTTP server (`FilmsLocalServer`), route handlers, lifecycle/DI hooks, and embedded single-`<script>` Studio SPA (`_render_studio_html`).
  2. `tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py` — Net-new self-contained Part 6 end-to-end API + `node --check` + headless Playwright Chromium verification suite.
  3. Superseded legacy voice-swap / dialogue-bridge UI test migration ONLY where Part 6 removes retired video voice modes:
     - `tests/test_fs046_part2_studio_voice_swap_ui.py`
     - `tests/test_fs047_part2_studio_dialogue_clarity_ui.py`
     - `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (video-pipeline `dialogue/assemble` / `voice_studio_locked` / `#vocSendToClipModal` assertions; preserve standalone Voice Studio take/ASR tests intact!)
- **Strictly READ-ONLY / DO NOT EDIT:**
  - All other `platodoom/*.py` (`llm_providers.py`, `director_room.py`, `director_tools.py`, `world_deltas.py`, `image_studio.py`, `channels.py`, `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`, `films_colab.py`, `leases.py`, `voice_studio.py`, `batch_queue.py`, `config.py`, `visual_styles.py`, `bundle.py`, etc.), `notebooks/*.ipynb`, `web/`, `server/`, `curation/`, `scripts/`, `bin/`, `package.json`, `LANGUAGE.md`, and `.sandcastle/*`.
- **Zero-Regression Preserved Surfaces (Must Pass 100% Unchanged):**
  - `tests/test_fs042_part2_custom_clip_builder_ui.py` (`{Custom Clip Builder}`, manual `start_frame`/`middle_frame`/`end_frame` keyframes, isolated Node parity test of `checkRef2vaTechnicalGuards` + `kc*` helpers).
  - `tests/test_fs041_part3_voice_studio_api_and_ui.py` (standalone Voice Studio `#voiceStudioView`, `/api/voice-studio/*`, standalone `voice_meta.json` `default_character_ref` metadata).
  - `tests/test_fs040_part2_prompt_compiler_api_and_ui.py` & `tests/test_fs037_part2_films_api_and_ui.py` (`Qwen-Image-2.1` Image Studio `#imageStudioView`, live linter, synchronous `compile-prompt` & `jobs` auto-compile).
  - `Seed Bank Montage`, `Character Swap`, `Watermark`, `Batch Backlog`, `Reference Library`, and loopback CSRF/session cookie security.

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 Architectural Overview

`platodoom/films.py` acts as a thin, fail-fast, secret-scrubbing loopback control plane (`127.0.0.1:<port>`) and single-file Studio SPA that binds Parts 1–4's already-merged domain engines directly to the operator's browser **without duplicating any domain logic**:

```mermaid
flowchart LR
  subgraph Browser["Local Browser SPA (_render_studio_html, Single script tag)"]
    TopBar["Top Bar: GCS + Gemini + HF + LLM Providers Drawer"]
    ThinkUI["Shared 3-Tier Dynamic Thinking Control"]
    DirUI["Director Production Room Panel (Phase 1 -> 2 -> 3)"]
    EpUI["Episode Studio & Custom Clip Builder (Pure Native Audio + Per-Clip r34l1sm)"]
    ImgUI["Image Studio (Universal Compiler + Gate 3 Promote Modal)"]
    SwapUI["Character Swap (Universal Compiler + Async Cancel)"]
    VocUI["Standalone Voice Studio (100% Preserved)"]
    BusyUI["4-Plane COLAB_GPU_BUSY & MISSING_PREREQUISITE_IMAGES Banners"]
  end

  subgraph Server["FilmsLocalServer (platodoom/films.py, 127.0.0.1)"]
    Guard["_guard_api (Host, Origin, Sec-Fetch-Site, Cookie, CSRF)"]
    ErrSer["_serialize_api_exception (to_payload + to_dict + Secret Scrub + 409 Hoist)"]
    JobMgr["self.compile_jobs (Per-Server CompileJobManager + Structured Error Wrapper)"]
    DirReg["self._director_rooms (In-Memory + On-Disk Chapter Rehydration)"]
    Routes["Loopback Routes: /api/llm/*, /api/compile-jobs/*, /api/channels/<cid>/director/*, /api/colab/gpu-lock, cleaned /api/channels/*, /api/image-studio/*"]
  end

  subgraph ReadOnly["Merged Parts 1-4 Read-Only Engines"]
    LP["platodoom/llm_providers.py (Registry, Prober, CompileJobManager, Redaction)"]
    DR["platodoom/director_room.py & director_tools.py (00-05c, ChapterWorkspace, OCC)"]
    WD["platodoom/world_deltas.py (Phase 2 Manifest, WORKER_LOST, Warm Re-Roll, Phase 3 Pre-Flight)"]
    IS["platodoom/image_studio.py (Gates 1, 2, 3: channels/sets, state_variants, dual provenance)"]
    CH["platodoom/channels.py (assert_pure_native_video_audio, resolve_clip_realism_lora_active)"]
    COMP["episode_compiler.py / image_prompt_compiler.py / character_swap.py"]
    LE["platodoom/leases.py & films_colab.py (4-Plane 1-GPU Exclusivity Lock)"]
  end

  subgraph Storage["Persistence & Cloud Planes"]
    Cfg["~/.platodoom/config.json (0o600 Atomic Secrets & Provider Prefs)"]
    DirDisk["~/.platodoom/films/director/<cid>/<chapter_id>/ (0o700 Atomic OCC + channel_continuity.json)"]
    LockDisk["~/.platodoom/locks/colab_gpu_session.{json,lock} + leases/"]
    GCS["GCS Single Source of Truth (refs/, refs/state_variants/, channels/<cid>/sets/, image_studio/, voice_studio/, queue/)"]
  end

  Browser -->|"Same-Origin Fetch + CSRF"| Guard
  Guard --> Routes
  Routes --> ErrSer
  Routes --> JobMgr
  Routes --> DirReg
  Routes --> LP & DR & WD & IS & CH & COMP & LE
  JobMgr --> LP & DR & WD & COMP
  DirReg --> DR & WD
  LP --> Cfg
  DR --> DirDisk
  DR -.->|"Optional Async Mirror"| GCS
  WD --> DirDisk & GCS
  IS --> GCS
  LE --> LockDisk & GCS
```

### 1.2 Critical Root-Cause Defects Resolved by This Architecture

Direct source inspection uncovered **six architectural root causes** that MUST be resolved directly rather than patched with symptoms:

1. **Unified Exception Serialization Collapse (`platodoom/films.py:L34406–L34424`):**
   - `_dispatch()` currently checks ONLY `hasattr(exc, "to_payload")`. All five Part 1–4 exception classes (`ColabGPUBusyError`, `LLMProviderError`, `DirectorRoomError`, `DirectorToolError`, `WorldDeltaError`) implement `.to_dict()` + `.status_code`, NOT `.to_payload()`. Without fixing `_dispatch()`, every HTTP `409 COLAB_GPU_BUSY`, `400/422/503 LLMProviderError`, `422 DirectorRoomError`, `400/403/404/409 DirectorToolError`, and `400/404/422 WorldDeltaError` degrades into an unredacted `HTTP 500 INTERNAL_ERROR`.
   - Moreover, `films_colab.py:L161–L168` translates `ColabGPUBusyError` into `FilmsError("COLAB_GPU_BUSY", exc.message, status_code=409, details=exc.details)`, placing `blocking_plane`, `holder`, and `remediation` inside `details` rather than at top-level. Our unified `_serialize_api_exception()` hoists `blocking_plane`, `holder`, and `remediation` to top-level whenever present in `details` or on the exception, aligns `code` / `error_code` / `error`, and scrubs ALL responses via `llm_providers.redact_llm_payload(..., extra_secrets=collect_configured_secrets(...))`.
2. **`CompileJobManager` Non-`LLMProviderError` Error Flattening (`platodoom/llm_providers.py:L6200`):**
   - Read-only `CompileJobManager._runner()` preserves structured `.to_dict()` ONLY for `LLMProviderError`; any other exception (`FilmsError`, `DirectorRoomError`, `DirectorToolError`, `WorldDeltaError`, `ColabGPUBusyError`) falls into generic `except Exception` and collapses to `COMPILE_WORKER_ERROR` (500).
   - **Root-Cause Solution inside `platodoom/films.py`:** Every async worker submitted to `owner.compile_jobs.submit(...)` is wrapped via `_wrap_compile_worker(fn, *, config, env)` which catches any structured subsystem exception (`FilmsError` or any `exc` implementing `to_dict()`/`to_payload()`), extracts its exact `code`, `status_code`, `message`, and full structured `details` (including `blocking_plane`, `holder`, `remediation`, `missing_images`, `gate_report`, `invalidated`, etc.), and re-raises `LLMProviderError(code=..., message=..., status_code=..., details=..., extra_secrets=...)`. Zero changes to `llm_providers.py` needed, 100% structured error fidelity preserved!
3. **Config Override Split-Brain (`llm_providers._effective_config` vs `FilmsLocalServer._config_override`):**
   - Read-only `llm_providers._effective_config(config=config, env=env)` returns `dict(config)` WITHOUT reading `~/.platodoom/config.json` whenever `config is not None`. Meanwhile `get_status_payload()` (`L30493`) and `GET /api/channels/<cid>` (`L31251`) currently omit `config=owner._config_override` when querying `get_compiler_capabilities(...)`.
   - **Root-Cause Solution:** Pass `config=owner._config_override, env=owner.env` uniformly to all `llm_providers` / compiler status / capability / compile calls, AND whenever `POST /api/llm/providers/config`, `POST /api/config/hf-token`, or `POST /api/config/gemini-key` persists atomically to `~/.platodoom/config.json` (`0o600`), mirror the exact updated key/config fields into `owner._config_override` (and `owner.auth_manager._config_override` for Gemini) in lockstep via one helper `owner._sync_config_override_provider(...)`.
4. **Episode-Wide `has_talking_clips` Realism LoRA Downgrade (`platodoom/films.py:L29363–L29451`):**
   - `_inspect_episode_voice_and_staleness()` and `_resolve_episode_route_render_profile()` currently compute `has_talking_clips` / `has_precision_override` and downgrade the **entire episode** out of `realism_30step`, stripping `r34l1sm` even from silent clips in mixed chapters.
   - **Root-Cause Solution:** Enforce `assert_pure_native_video_audio(...)` on every clip (`RETIRED_VOICE_MODE` fail-fast), preserve `evaluate_clip_recompile_status(c)` stale blocking (`CLIP_NEEDS_RECOMPILE`), pass `has_precision_override=False, has_talking_clips=False` into `resolve_effective_render_profile_for_style(...)` so mixed photorealistic chapters retain `realism_30step`, and stamp/check per-clip `realism_lora_active = resolve_clip_realism_lora_active(...)` in both Python routes and Studio JS (`syncDraftPromptsForProfile`, `checkRef2vaTechnicalGuards`, `renderKcDraft`).
5. **Retired Video Voice Modes & `default_character_ref` Auto-Promotion:**
   - Remove `voice_swap`, `precision_override` (`POST /api/channels/<cid>/dialogue/assemble`), `legacy_timbre` / `<Audio 1..3>` / `voice_refs`, `room_acoustics_presets`, automatic GCS `refs/voices/` hydration in `compile` & `reroll-clip`, and `default_character_ref` auto-stamping in Episode Studio / `{Custom Clip Builder}`. Fail fast with `HTTP 400 RETIRED_VOICE_MODE` on all legacy video payloads while preserving standalone Voice Studio (`#voiceStudioView`, `/api/voice-studio/*`, standalone `voice_meta.json` `default_character_ref` metadata) and manual `start_frame`/`middle_frame`/`end_frame` keyframes 100% intact.
6. **Isolated Node Sandbox Compatibility (`tests/test_fs042_part2_custom_clip_builder_ui.py:L380–L415`):**
   - `test_fs042` extracts a fixed whitelist of JS functions (including `checkRef2vaTechnicalGuards`) out of `_render_studio_html()` and executes them in a standalone Node VM without the rest of the `<script>` IIFE.
   - **Root-Cause Solution:** Keep all whitelisted `kc*` + `checkRef2vaTechnicalGuards` signatures intact, and inside `checkRef2vaTechnicalGuards` guard any call to new helpers like `resolveClipRealismLoraActiveJS` with `typeof resolveClipRealismLoraActiveJS === "function"` + an identical 6-line inline pure-JS fallback so `test_fs042`'s isolated Node sandbox executes cleanly with zero `ReferenceError`.

---

### 1.3 End-to-End Dataflows

#### Flow 1: Universal LLM Provider Configuration, 3-Tier Probing & Secret Redaction
```mermaid
sequenceDiagram
  participant UI as Studio SPA (#llmProvidersDrawer + Thinking Control)
  participant API as FilmsLocalServer (/api/llm/*)
  participant LP as platodoom/llm_providers.py
  participant Disk as ~/.platodoom/config.json (0o600)

  UI->>API: GET /api/llm/providers[?refresh=1]
  API->>LP: get_llm_providers_status(config, env, refresh)
  LP-->>API: Redacted {auto_resolution, lane1_api, lane2_cli, concurrency, ttl}
  API-->>UI: 200 JSON (zero raw secrets)

  UI->>API: POST /api/llm/providers/config {provider_id, preset_id, api_key, base_url, model_id, default_thinking, manual_wire_protocol}
  API->>LP: save_provider_credential(...)
  LP->>Disk: Atomic write 0o600 (auth.hf_token / films.gemini_api_key / llm_providers.providers.*)
  API->>API: _sync_config_override_provider(...)
  API->>LP: get_llm_providers_status(config, env)
  API-->>UI: 200 Redacted {ok, saved, status} (key_preview only)

  UI->>API: POST /api/llm/capabilities {provider_id, model_id, preset_id, base_url, refresh}
  API->>LP: probe_model_capabilities(..., transport_fn, subprocess_fn)
  LP-->>API: ModelCapabilityDescriptor.to_dict() (tier 1/2/3, control_kind, mandatory, supported_efforts, default_effort, supports_vision, supports_tools, max_completion_tokens)
  API-->>UI: 200 {ok: true, capabilities: ...} OR 4xx/5xx redacted LLMProviderError
  UI->>UI: Hydrate shared Thinking Widget strictly from descriptor
```

#### Flow 2: Cancellable Async Studio Compiles (`compile_job_id` + POSIX PGID Cancel)
```mermaid
sequenceDiagram
  participant UI as Studio SPA (Episode / Custom Clip / Swap / Image Studio)
  participant API as FilmsLocalServer (/compile* & /api/compile-jobs/*)
  participant JM as owner.compile_jobs (CompileJobManager)
  participant Comp as Compiler + llm_providers (CancellationToken)

  UI->>API: POST /api/.../compile* {..., async: true, backend, preset, base_url, model_id, thinking, manual_wire_protocol}
  API->>API: Pre-flight Pure Native check (assert_pure_native_video_audio) -> 400 RETIRED_VOICE_MODE if invalid
  API->>JM: submit(_wrap_compile_worker(fn), kind, provider_id, model_id, metadata)
  JM-->>API: Initial snapshot {compile_job_id, state: "queued"}
  API-->>UI: 202 Accepted {ok: true, compile_job_id, state: "queued", job: snapshot}
  JM->>Comp: Run compiler(cancel_token=ctx.cancel_token, transport_fn, subprocess_fn) with ZERO wall-clock kill timer

  loop Poll 400ms (or until terminal)
    UI->>API: GET /api/compile-jobs/<compile_job_id>?since_seq=<n>
    API->>JM: get_job(id, since_seq=n)
    API-->>UI: 200 {ok: true, job: {state, events, result, error}}
  end

  opt Operator Clicks Cancel Compile
    UI->>API: POST /api/compile-jobs/<compile_job_id>/cancel
    API->>JM: cancel_job(id, reason="operator_cancelled")
    JM->>Comp: cancel_token.cancel() -> abort sockets + os.killpg SIGTERM->SIGKILL (<= 5s) + scrub 0o700 scratch
    API-->>UI: 200 {ok: true, compile_job_id, state: "cancelled", cancel_summary}
  end
```

#### Flow 3: Parallel Live Director Production Room (Phase 1 → Phase 2 Warm Re-Roll → Phase 3 Lock)
1. **Launch Phase 1 (`POST /api/channels/<cid>/director/rooms`):**
   - Resolves `channel_identity`, `channel_aesthetic`, `channel_roster` (from GCS channel assets if ready + `channel_continuity.json`), `user_home = resolve_director_user_home(owner.env)`, and `llm_kwargs` (forwarding `backend`, `preset`, `base_url`, `model_id`, `thinking`, `manual_wire_protocol`, `config`, `env`, `transport_fn`, `subprocess_fn`).
   - Instantiates `DirectorProductionRoom(..., cancel_token=ctx.cancel_token, event_callback=...)` where `event_callback` forwards every redacted room event into `ctx.emit_event(ev["type"], ev)`.
   - Stores live room in `owner._director_rooms[(cid, chapter_id)] = {"room": room, "compile_job_id": jid, "created_at": ...}` and returns `HTTP 202 Accepted` `{ok: True, channel_id, chapter_id, compile_job_id, status: "running", direct_context_mode}`.
2. **Live Poll & Inspect (`GET /api/channels/<cid>/director/rooms/<chapter_id>?kind=...&record_id=...&since_seq=...`):**
   - Retrieves active room or rehydrates from on-disk `~/.platodoom/films/director/<cid>/<chapter_id>/` via `_get_or_open_director_room(cid, chapter_id)`.
   - Returns combined redacted payload: `inspect_workspace(kind=..., record_id=...)` + `messages` (`director_tools.list_messages(room.workspace)`) + `compile_job` snapshot (events delta since `since_seq`) + `continuity` summary + `phase2_manifest` (if persisted in `world_deltas.json`).
3. **Inline Operator Edit (`POST /api/channels/<cid>/director/rooms/<chapter_id>/edit`):**
   - Calls `room.operator_edit_artifact(kind, record_id, updated_payload, expected_version=expected_version)`.
   - Surfaces `409 WORKSPACE_VERSION_CONFLICT` cleanly via `_serialize_api_exception()` if stale; on `200`, returns `{ok: True, kind, record_id, version, record, invalidated}`.
4. **Cancel Room (`POST /api/channels/<cid>/director/rooms/<chapter_id>/cancel`):**
   - Calls `room.cancel(reason=...)` AND `owner.compile_jobs.cancel_job(compile_job_id, reason=...)` (if active), terminating active HTTP/CLI workers within `<= 5 s` while preserving all committed checkpoints on disk.
5. **Phase 2 Manifest, `WORKER_LOST` Resume & Warm Re-Roll Cascade:**
   - `POST .../phase2/manifest`: builds/persists Sub-Batch 1 (`v0_base` / `v1_act_base`) and Sub-Batch 2 (`refs/state_variants/<eid>/<state_hash>.png`) via `world_deltas.build_phase2_manifest(...)`, enriching each target with `/api/image-studio/media?path=<url_encoded_object_path>` preview URLs.
   - `POST .../phase2/reconcile`: calls `world_deltas.reconcile_phase2_manifest_against_gcs(...)` against live GCS object existence (`0` duplicate GPU renders, finishes unpromoted `out_01.png` via `rewriteTo`), returning `already_promoted`, `promoted_from_orphaned_output`, `pending_subbatch_1`, `pending_subbatch_2`, and `variant_ref_remap`.
   - `POST .../phase2/reroll`: calls `world_deltas.reroll_phase2_asset_and_cascade(workspace, target_ref_id=..., gcs_store=..., image_studio_store=..., wait_for_job_fn=..., override_visual_brief=..., compiler_kwargs=..., cancel_token=...)` (sync or `async: true` -> `HTTP 202` `compile_job_id`), returning `{ok: True, rerolled_target, invalidated_variant_ids, rerendered_variants, unaffected_variant_ids, variant_ref_remap}` and refreshing preview URLs (with cache-busting `?v=<generation>`).
6. **Phase 3 Pre-Flight Asset Lock & Stateless Episode Compile (`POST .../phase3/compile`):**
   - Calls `world_deltas.compile_chapter_episode(workspace, gcs_store=..., episode_id=..., director_repair_factory=..., gpu_lock_hooks=build_colab_gpu_lock_hooks(...), compiler_kwargs=..., cancel_token=..., enqueue_fn=..., commit_continuity=...)` (sync or `async: true`).
   - Fails fast with `MISSING_PREREQUISITE_IMAGES` (`422` / structured `missing_images` list) BEFORE booting any GPU, or `HTTP 409 COLAB_GPU_BUSY` if any of the 4 lock planes is occupied when enqueuing/launching.
   - On success, persists updated `channel_continuity.json` for Chapter `K+1` inheritance.

---

## 2. Discrete Modules & Function Responsibilities

All production code lives inside `platodoom/films.py`, organized into **7 cohesive logical modules (A–G)** plus **1 verification module (H)** in `tests/`.

### Module A: Core Exception Serialization, Secret Redaction & `FilmsLocalServer` Lifecycle (`platodoom/films.py`)

| Symbol / Anchor | Exact Responsibility | Input / Output Data Structures |
|---|---|---|
| `_serialize_api_exception(exc, *, config=None, env=None, fallback_route="")` *(new helper near `L29560`)* | Single SSOT error serializer for `_dispatch()` and `_wrap_compile_worker()`. Handles `FilmsError` (`to_payload()`), Part 1–4 exceptions (`to_dict()` + `status_code`: `ColabGPUBusyError`, `LLMProviderError`, `DirectorRoomError`, `DirectorToolError`, `WorldDeltaError`), and unexpected exceptions (`500 INTERNAL_ERROR`). Aligns `code`, `error_code`, and `error`; hoists `blocking_plane`, `holder`, `remediation` onto top-level JSON whenever `code == "COLAB_GPU_BUSY"` or present on `exc`/`exc.__cause__`/`details`; scrubs ALL string fields via `llm_providers.redact_llm_payload(..., extra_secrets=collect_configured_secrets(config=config, env=env))`. | **In:** `Exception`, optional `config: Mapping`, `env: Mapping[str, str]`.<br>**Out:** `Tuple[int, Dict[str, Any]]` (`status_code`, redacted JSON body with guaranteed `ok: False`, `code`, `error_code`, `message`). |
| `_wrap_compile_worker(worker_fn, *, config=None, env=None)` *(new helper near `L29565`)* | Wraps any `CompileJobManager.submit` worker callable so non-`LLMProviderError` structured exceptions (`FilmsError`, `DirectorRoomError`, `DirectorToolError`, `WorldDeltaError`, `ColabGPUBusyError`) convert cleanly into `LLMProviderError(code=..., message=..., status_code=..., details=...)` with redacted fields instead of collapsing to `COMPILE_WORKER_ERROR` (500). | **In:** `Callable[[CompileJobContext], Any]`, `config`, `env`.<br>**Out:** Wrapped `Callable[[CompileJobContext], Any]`. |
| `FilmsLocalServer.__init__(...)` *(update `L29581`)* | Preserve ALL existing kwargs verbatim; add optional DI kwargs: `transport_fn=None`, `subprocess_fn=None`, `director_wait_for_job_fn=None`, `director_shutdown_receipt_fn=None`, `colab_health_probe_fn=None`. Initialize `self.compile_jobs = CompileJobManager()` (per-server instance for test isolation!), `self._director_rooms: Dict[Tuple[str, str], Dict[str, Any]] = {}`, and `self._director_rooms_lock = threading.RLock()`. | **In:** Existing + 5 optional DI callables.<br>**Out:** Configured `FilmsLocalServer` with isolated `CompileJobManager` and Director registry. |
| `FilmsLocalServer.stop()` *(update `L29665`)* | Cancel all active `_director_rooms` (`room.cancel(reason="server_shutdown")`) and call `self.compile_jobs.shutdown_all(reason="server_shutdown")` BEFORE stopping HTTP threads so zero orphan child processes or scratch dirs remain on exit (`<= 1.0 s` teardown). | **In:** `self`.<br>**Out:** `None` (clean teardown). |
| `FilmsLocalServer._sync_config_override_provider(...)` *(new method)* | When `isinstance(self._config_override, dict)`, mirrors writes from `save_provider_credential()`, `save_hf_token()`, or `save_gemini_api_key()` directly into `self._config_override` (and `self.auth_manager._config_override` for Gemini) so in-memory config overrides never go stale vs. `~/.platodoom/config.json`. | **In:** `provider_id`, `preset_id`, `api_key`, `base_url`, `model_id`, `default_thinking`, `manual_wire_protocol`.<br>**Out:** `None`. |
| `FilmsLocalServer.get_status_payload(...)` *(update `L30468`)* | Pass `config=self._config_override, env=self.env` to `get_compiler_capabilities(...)` (fallback `default_backend: "auto"`, NEVER `"agy-local"`), include redacted `llm_providers: get_llm_providers_status(config=self._config_override, env=self.env)`, and scrub final status payload before returning. | **In:** Existing kwargs.<br>**Out:** Redacted status `Dict[str, Any]` including `compiler_capabilities` + `llm_providers`. |
| `FilmsRequestHandler._dispatch()` *(update `L34406–L34424`)* | Route ALL exceptions (`except Exception as exc:`) through `_serialize_api_exception(exc, config=owner._config_override, env=owner.env)` so every structured error (`400`, `403`, `404`, `409`, `422`, `502`, `503`) preserves exact HTTP status, error code, top-level `COLAB_GPU_BUSY` fields, and 100% secret redaction. | **In:** Any raised `Exception`.<br>**Out:** Redacted HTTP JSON response with exact status code. |

---

### Module B: Universal LLM Providers, 3-Tier Thinking Prober & Cancellable Async Compile Jobs (`platodoom/films.py` HTTP Routes)

| Route / Helper | Exact Responsibility | Request / Response Contract |
|---|---|---|
| `_extract_universal_llm_kwargs(body, *, prefs=None, owner=None, default_backend="auto")` *(new helper)* | Extracts & normalizes universal LLM kwargs from any compile/director request body: `compiler_backend` / `backend` (default `"auto"`), `preset` / `preset_id`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `config=owner._config_override`, `env=owner.env`, `transport_fn=owner._transport_fn`, `subprocess_fn=owner._subprocess_fn`. Strictly NEVER reads or forwards `timeout_sec`! | **In:** Request JSON `body`, channel `prefs`, `owner`.<br>**Out:** `Dict[str, Any]` of clean universal LLM kwargs. |
| `GET /api/llm/providers` | Returns `llm_providers.get_llm_providers_status(config=owner._config_override, env=owner.env, refresh=bool(query.get("refresh") in ("1","true","yes")))`. | **Resp 200:** `{ok, auto_resolution, lane1_api, lane2_cli, concurrency, capability_cache_ttl_sec}` (100% redacted). |
| `POST /api/llm/providers/config` | Validates `provider_id` (`hf_router`, `anthropic`, `gemini`, `openai_compat`, or CLI provider), persists via `llm_providers.save_provider_credential(...)` (`0o600` atomic write), syncs `owner._config_override` via `_sync_config_override_provider(...)`, and returns redacted `{ok: True, saved, status}` (NEVER echoes `api_key`!). | **Req:** `{provider_id, preset_id?, api_key?, base_url?, model_id?, default_thinking?, manual_wire_protocol?}`.<br>**Resp 200:** `{ok: True, saved: <redacted>, status: <get_llm_providers_status>}`. |
| `POST /api/llm/capabilities` | Calls `llm_providers.probe_model_capabilities(provider_id, model_id, preset_id=..., base_url=..., api_key=..., config=owner._config_override, env=owner.env, refresh=bool(body.get("refresh")), transport_fn=owner._transport_fn, subprocess_fn=owner._subprocess_fn)`. Surfaces exact `LLMProviderError` codes (`HF_ROUTER_MODEL_UNROUTABLE`, `HF_ROUTER_PROVIDER_UNAVAILABLE`, `UNSUPPORTED_THINKING_EFFORT`, `NO_LLM_COMPILER_CONFIGURED`, etc.). | **Req:** `{provider_id, model_id?, preset_id?, base_url?, api_key?, refresh?}`.<br>**Resp 200:** `{ok: True, capabilities: descriptor.to_dict()}`. |
| `GET /api/compile-jobs` | Lists active & recent compile jobs via `owner.compile_jobs.list_jobs(limit=..., state=...)`, scrubbed for secrets. | **Resp 200:** `{ok: True, jobs: [...], count: int}`. |
| `GET /api/compile-jobs/<compile_job_id>` | Reads single compile job snapshot via `owner.compile_jobs.get_job(jid, since_seq=...)`. Returns `404 COMPILE_JOB_NOT_FOUND` if missing. Promotes `error.details.blocking_plane` etc. when present and scrubs secrets. | **Resp 200:** `{ok: True, job: {compile_job_id, kind, state, provider_id, model_id, result, error, last_seq, events, ...}}`. |
| `POST /api/compile-jobs/<compile_job_id>/cancel` | Calls `owner.compile_jobs.cancel_job(jid, reason=body.get("reason") or "operator_cancelled")`. Returns `404 COMPILE_JOB_NOT_FOUND` if `not res.get("ok")`. Triggers immediate socket abort + POSIX `os.killpg` teardown (`<= 5 s`, `0` orphans) + `0o700` scratch cleanup. | **Resp 200:** `{ok: True, compile_job_id, state: "cancelled", cancel_summary}`. |
| **Async + Universal Upgrade on 5 Existing Compile Routes:**<br>1. `POST /api/channels/<cid>/clips/compile`<br>2. `POST /api/channels/<cid>/compile`<br>3. `POST /api/channels/<cid>/reroll-clip`<br>4. `POST /api/channels/<cid>/swap/compile`<br>5. `POST /api/image-studio/compile-prompt` | All 5 routes:<br>• Extract universal LLM kwargs (default `"auto"`, zero `timeout_sec`).<br>• Run fast synchronous input validation (including `assert_pure_native_video_audio` -> immediate `400 RETIRED_VOICE_MODE` BEFORE spawning any job!).<br>• When `bool(body.get("async", False))` is `True`: submit wrapped worker to `owner.compile_jobs.submit(...)` passing `cancel_token=ctx.cancel_token`, returning **`HTTP 202 Accepted`** `{ok: True, async: True, compile_job_id, state: snap["state"], job: snap}`.<br>• When `async` is omitted/`False`: execute synchronously (preserving 100% compatibility with existing tests & scripts) with universal LLM kwargs + zero arbitrary timeout! | **Sync Resp:** `200` existing payload.<br>**Async Resp:** `202` `{ok: True, async: True, compile_job_id, state, job}` whose completed `job.result` has the exact same payload shape as sync `200`! |
| `POST /api/image-studio/jobs` *(update `L33550`)* | Forward universal LLM kwargs (`preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `transport_fn`, `subprocess_fn`) to `compile_qwen_image_prompt(...)` when auto-compiling. | Preserves existing sync contract (`test_fs040` green). |
| `POST /api/channels/<cid>/settings` *(update `L31513`)* | Eliminate `ch_manifest["default_compiler_backend"]` drift (`L31534`) — write `ch_manifest["compiler_backend"] = prefs.get("compiler_backend", "auto")` cleanly (reading legacy key on load only); persist `compiler_backend`, `compiler_preset`, `compiler_model_id`, `compiler_thinking` via `save_channel_preferences(...)`. | **Resp 200:** Existing shape with clean `compiler_backend: "auto"` default. |

---

### Module C: Parallel Live Director Production Room, Phase 2 Warm Re-Roll, Gate 3 Promote & Phase 3 Pre-Flight (`platodoom/films.py` HTTP Routes)

| Route / Helper | Exact Responsibility | Request / Response Contract |
|---|---|---|
| `FilmsLocalServer._get_or_open_director_room(cid, chapter_id)` *(new method)* | Looks up `(cid, chapter_id)` in `self._director_rooms`. If not active in memory, checks whether `~/.platodoom/films/director/<cid>/<chapter_id>/chapter.json` exists via `resolve_director_user_home(self.env)`: if present, instantiates a rehydrated `DirectorProductionRoom` bound to that `chapter_id` (read-only/edit/phase2/phase3 capable without running Phase 1); otherwise raises `FilmsError("DIRECTOR_CHAPTER_NOT_FOUND", ..., status_code=404)`. | **In:** `cid: str`, `chapter_id: str`.<br>**Out:** `Tuple[DirectorProductionRoom, Optional[str]]` (`room`, `compile_job_id`). |
| `FilmsLocalServer._default_director_wait_for_job(job_id, *, cancel_token=None)` *(new method)* | Default `wait_for_job_fn` used when `self._director_wait_for_job_fn` is `None`. Polls `self._get_image_studio_store().get_job(job_id)` at `1.0 s` intervals with ZERO arbitrary wall-clock kill timer, checking `cancel_token.raise_if_cancelled()` each tick and returning the completed job dict or raising `WorldDeltaError` on `failed`/`cancelled`/`WORKER_LOST`. | **In:** `job_id: str`, optional `cancel_token`.<br>**Out:** Completed Image Studio job dict. |
| `_enrich_phase2_manifest_for_ui(manifest)` *(new helper)* | Pure zero-network enricher attaching `preview_url = _build_image_studio_media_url(target["object_path"])` (with `?v=<generation>` cache-buster when `generation` is present) to every `subbatch_1` and `subbatch_2` target so Studio UI renders thumbnails directly through Gate 1 `/api/image-studio/media`. | **In:** Phase 2 manifest `Mapping`.<br>**Out:** Enriched deep copy `Dict[str, Any]`. |
| `GET /api/channels/<cid>/director/continuity` | Opens read-only `ChapterWorkspace(cid, "_continuity_probe", user_home=..., create_dirs=False)` (or loads `~/.platodoom/films/director/<cid>/channel_continuity.json` safely without creating dummy chapter dirs!), returning `{ok: True, channel_id, continuity, prior_chapters}`. | **Resp 200:** `{ok, channel_id, continuity: {canonical_entities, locked_voice_profiles, v0_base_refs, surviving_world_deltas, chapters, ...}, prior_chapters: [...]}`. |
| `GET /api/channels/<cid>/director/chapters` | Scans `~/.platodoom/films/director/<cid>/` for chapter subdirectories containing `chapter.json`, merges live in-memory `owner._director_rooms` statuses/job IDs, sorted newest-first. | **Resp 200:** `{ok: True, channel_id, chapters: [{chapter_id, status, compile_job_id, active_worker_count, updated_at, episode_id?}]}`. |
| `POST /api/channels/<cid>/director/rooms` | Launches Phase 1 `DirectorProductionRoom.run()` asynchronously via `owner.compile_jobs.submit(kind="director_room", ...)`. Bridges `event_callback` into `ctx.emit_event(...)`. Auto-populates `channel_identity`, `channel_aesthetic`, and `channel_roster` from GCS channel assets (if ready) when not supplied in `body`, while allowing explicit overrides. Supports `direct_context_mode`, `aspect_ratio`, `visual_style`, `render_profile`, `auto_create_assets`, `max_revisions`, `max_workers`, and universal `llm_kwargs`. Rejects empty `source_text` with `400 INVALID_SOURCE_TEXT`. | **Req:** `{source_text, chapter_id?, channel_identity?, channel_aesthetic?, channel_roster?, episode_guests?, auto_create_assets?, aspect_ratio?, visual_style?, render_profile?, direct_context_mode?, max_revisions?, max_workers?, backend?, preset?, base_url?, model_id?, thinking?, manual_wire_protocol?}`.<br>**Resp 202:** `{ok: True, channel_id, chapter_id, compile_job_id, status: "running", direct_context_mode}`. |
| `GET /api/channels/<cid>/director/rooms/<chapter_id>` | Calls `room.inspect_workspace(kind=query.get("kind") or None, record_id=query.get("record_id") or None)`, `director_tools.list_messages(room.workspace)`, attaches `compile_job` snapshot (`since_seq`), `phase2_manifest` (enriched with `/api/image-studio/media` URLs if present in `world_deltas.json`), and `continuity` summary. Redacts full response. | **Resp 200:** `{ok: True, workspace: <inspect_workspace>, messages: [...], compile_job: <snap|null>, phase2_manifest: <enriched|null>, continuity: {...}}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/edit` | Calls `room.operator_edit_artifact(kind, record_id, updated_payload, expected_version=...)`. Surfaces `409 WORKSPACE_VERSION_CONFLICT` cleanly via `_serialize_api_exception`. | **Req:** `{kind, record_id?, payload (or updated_payload), expected_version?}`.<br>**Resp 200:** `{ok: True, kind, record_id, version, record, invalidated: [...]}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/cancel` | Calls `room.cancel(reason=...)` and cancels associated `compile_job_id` in `owner.compile_jobs`. | **Resp 200:** `{ok: True, status: "cancelled", chapter_id, compile_job_id?, committed_inventory}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/manifest` | Calls `world_deltas.build_phase2_manifest(room.workspace, visual_style=..., aspect_ratio=..., resolution_tier=..., act_promotions=..., persist=True)` and enriches with media preview URLs. | **Resp 200:** `{ok: True, channel_id, chapter_id, phase2_manifest}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/reconcile` | Loads persisted `phase2_manifest` (building if missing) and runs `world_deltas.reconcile_phase2_manifest_against_gcs(manifest, gcs_store=owner._get_gcs_store(), image_studio_store=owner._get_image_studio_store(), reconcile_subbatch_2=bool(body.get("reconcile_subbatch_2", True)))`. | **Resp 200:** `{ok: True, already_promoted, promoted_from_orphaned_output, pending_subbatch_1, pending_subbatch_2, live_generations, variant_ref_remap, phase2_manifest}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase2/reroll` | Runs `world_deltas.reroll_phase2_asset_and_cascade(room.workspace, target_ref_id=..., gcs_store=owner._get_gcs_store(), image_studio_store=owner._get_image_studio_store(), wait_for_job_fn=..., override_visual_brief=..., compiler_kwargs=..., cancel_token=...)`. Supports both sync (`200`) and `async: true` (`202` + `compile_job_id`). Invalidates `owner.thumbnail_cache` for all updated object paths! | **Req:** `{target_ref_id, override_visual_brief?, async?, backend?, preset?, base_url?, model_id?, thinking?, manual_wire_protocol?}`.<br>**Resp 200/202:** `{ok: True, rerolled_target, invalidated_variant_ids, rerendered_variants, unaffected_variant_ids, variant_ref_remap?, phase2_manifest}`. |
| `POST /api/channels/<cid>/director/rooms/<chapter_id>/phase3/compile` | Runs `world_deltas.compile_chapter_episode(room.workspace, gcs_store=owner._get_gcs_store(), episode_id=..., director_repair_factory=..., gpu_lock_hooks=build_colab_gpu_lock_hooks(...), compiler_kwargs=..., cancel_token=..., enqueue_fn=(optional if enqueue=True), commit_continuity=bool(body.get("commit_continuity", True)))`. Supports sync (`200`) and `async: true` (`202` + `compile_job_id`). Fails fast on `MISSING_PREREQUISITE_IMAGES` (`422`) or `COLAB_GPU_BUSY` (`409`). | **Req:** `{episode_id?, enqueue?, commit_continuity?, async?, backend?, preset?, base_url?, model_id?, thinking?, manual_wire_protocol?}`.<br>**Resp 200/202:** `{ok: True, episode_id, episode_manifest, clip_reports, asset_lock_report, enqueue_result, continuity}`. |
| `POST /api/image-studio/jobs/<jid>/promote` *(expand `L33686–L33716`)* | Forward optional `entity_id`, `state_hash`, `provenance`, `style_label`, `visual_style` from request body to `ImageStudioGCSStore.promote_output_to_reference_library(...)`! Enables `category="state_variants"` (`refs/state_variants/<entity_id>/<state_hash>.png`) and dual stylized provenance (`MISSING_STYLE_LABEL` fail-fast). | **Req:** `{output_index?, category, asset_subfolder?, filename?, conflict_policy?, entity_id?, state_hash?, provenance?, style_label?, visual_style?}`.<br>**Resp 200:** Enriched promotion payload with `destination_gcs_path`, `preview_url`, `thumbnail_url`. |
| `GET/HEAD /api/image-studio/media` *(verify `L33733–L33750`)* | Delegates cleanly to `ImageStudioGCSStore.read_media_bytes(raw_path)` -> `image_studio.validate_media_proxy_path()`, permitting `image_studio/...`, `refs/...`, `refs/state_variants/<eid>/<hash>.png`, and 4-segment `channels/<cid>/sets/<file>`, while rejecting non-set `channels/<cid>/*` (`403 FORBIDDEN_MEDIA_PATH`) and traversal (`400 INVALID_MEDIA_PATH`). | **Resp 200** bytes OR **403/400** structured JSON error. |

---

### Module D: Pure Native MiniMax-H3 Audio Cleanup, Per-Clip Realism LoRA & 4-Plane `COLAB_GPU_BUSY` Surface (`platodoom/films.py`)

| Target / Route | Exact Modification | Verification Invariant |
|---|---|---|
| `FILMS_MODES_REGISTRY["default"]["required_inputs"]` (`L137–L138`) | Replace `"<Audio 1..3> (optional GCS refs/voices/)"` with `"Pure native MiniMax-H3 audio (0 video voice refs)"`. | Zero `<Audio 1..3>` reference in mode registry. |
| Delete `_build_room_acoustics_ui_metadata()` (`L29331–L29360`) & remove `room_acoustics_presets` from `GET /api/channels/<cid>` (`L31259, L31316`) | Remove all `room_acoustics_presets` responses; keep `valid_voice_modes: ["native"]` and pass `config=owner._config_override` to `get_compiler_capabilities(...)`. | `GET /api/channels/<cid>` returns `valid_voice_modes == ["native"]`, no `room_acoustics_presets`. |
| Retire `POST /api/channels/<cid>/dialogue/assemble` (`L31591–L31713`) | Remove `from platodoom.dialogue_assembler import assemble_clip_dialogue_track`. Always fail fast immediately with `FilmsValidationError("RETIRED_VOICE_MODE", "Precision Override / dialogue_assembler.py video coupling has been retired in FS-050. All video clips use 100% pure native MiniMax-H3 audio.", status_code=400, details={"retired_route": "/dialogue/assemble", "valid_voice_modes": ["native"]})`. | `HTTP 400`, `code == "RETIRED_VOICE_MODE"`, zero `dialogue_assembler` imports in `films.py`. |
| Clean `POST /api/channels/<cid>/clips/compile` (`L31714–L31811`) | Call `assert_pure_native_video_audio(voice_mode=body.get("voice_mode"), voice_swap=body.get("voice_swap"), voice_references=body.get("voice_references"), voice_refs=body.get("voice_refs"), voices=body.get("voices"), dialogue_track=body.get("dialogue_track"), prompt_texts=(body.get("raw_prompt") or body.get("prompt") or "", body.get("situation") or ""), clip_index=req_clip_index)` BEFORE compiling. Remove `req_dt_locked`, `req_is_studio_voice`, `dialogue_track`, `voice_swap`, `voice_references`, `room_acoustics_preset`, and `timeout_sec`. Default backend `"auto"`; support `async: true` (`202` + `compile_job_id`). | Legacy voice payloads fail fast `400 RETIRED_VOICE_MODE`; pure native clips compile cleanly with `realism_lora_active` set per clip. |
| Clean `POST /api/channels/<cid>/compile` (`L32077–L32169`) | Stop auto-hydrating `body["voices"]` from GCS `refs/voices/` (`L32116–L32132`)! Call `assert_pure_native_video_audio(...)` on top-level `body` (`voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `voices`, `dialogue_track`, plus `assets.voices` if non-empty!). Default backend `"auto"`; forward universal LLM kwargs; support `async: true`. | Legacy payloads fail fast `400 RETIRED_VOICE_MODE`; zero GCS `refs/voices/` reads during video compilation! |
| Clean `POST /api/channels/<cid>/reroll-clip` (`L32170–L32308`) | Remove `target_is_dialogue_locked`, `target_is_studio_voice`, `voice_mode` override relaxation, `dialogue_track`, `voice_swap`, `room_acoustics_preset`, and GCS `voices` hydration (`L32200–L32297`). Call `assert_pure_native_video_audio(...)` on both `body` AND `target_clip_obj`. Default backend `"auto"`; forward universal LLM kwargs; support `async: true`. | Legacy payloads fail fast `400 RETIRED_VOICE_MODE`; clean native reroll preserves per-clip `realism_lora_active`. |
| Refactor `_inspect_episode_voice_and_staleness()` & `_resolve_episode_route_render_profile()` (`L29363–L29451`) | For each clip in `manifest["clips"]`:<br>1. Call `assert_pure_native_video_audio(...)` (plus check `prompt` for `<Audio N>` tags) -> fails fast `400 RETIRED_VOICE_MODE`.<br>2. Keep `evaluate_clip_recompile_status(c)` stale-clip check (`400 CLIP_NEEDS_RECOMPILE`).<br>3. In `_resolve_episode_route_render_profile()`, pass `has_precision_override=False, has_talking_clips=False` into `resolve_effective_render_profile_for_style(...)` so mixed photorealistic chapters keep `realism_30step` at episode level.<br>4. Stamp/return per-clip `realism_lora_active` summary computed via `channels.resolve_clip_realism_lora_active(...)` (`True` ONLY on silent photorealistic `realism_30step` clips; `False` on talking/stylized/base/turbo clips).<br>5. Also invoke `_inspect_episode_voice_and_staleness(manifest_obj, reject_stale=True)` on `POST /api/channels/<cid>/episodes/publish` (`L32309`) BEFORE calling `publish_episode_manifest()`. | Mixed talking + silent photorealistic episode retains `realism_30step` at episode level with `clip1.realism_lora_active == True` (silent) and `clip2.realism_lora_active == False` (talking). |
| Add `GET /api/colab/gpu-lock` *(new route)* | Calls `leases.probe_colab_gpu_planes(gcs=owner._get_gcs_store() if gcs_ready else None, env=owner.env, config=owner._config_override, health_probe_fn=owner._colab_health_probe_fn)` and returns `{ok: True, clear: res["clear"], busy: not res["clear"], blocking_plane: res["blocking_plane"], holder: res["holder"], remediation: res["remediation"], message: res["message"], planes: res["planes"], elapsed_ms: res["elapsed_ms"]}`. | Live 4-Plane GPU lock inspector callable by Studio UI & tests (`<= 4.0 s`). |

---

### Module E: Studio SPA — Top-Bar Universal LLM Providers Drawer, Shared Dynamic 3-Tier Thinking Control & Async Cancel Bars (`_render_studio_html`)

> **Python f-string Discipline:** `_render_studio_html()` is a Python f-string; EVERY literal CSS/JS brace MUST be escaped as `{{` / `}}`, and the HTML MUST contain strictly ONE `<script>` tag validated by `node --check`.

1. **Top-Bar LLM Providers Drawer (`#llmProvidersDrawerBtn` + `#llmProvidersDrawer`):**
   - Placed directly alongside `#geminiKeyDrawerBtn` (`L6673`) and `#hfKeyDrawerBtn` (`L6678`) in `.topbar-controls`.
   - Button displays live dot `#llmDot` + `#llmBtnLabel` showing active `"auto"` resolution summary (e.g. `LLM: agy-local`, `LLM: hf_router · Qwen4`, or `LLM: Setup Needed`).
   - Drawer `#llmProvidersDrawer` contains:
     - Active Auto-Resolution Banner `#llmAutoResolutionBadge` (displaying `provider_id`, `model_id`, `default_thinking`, `resolution_reason`, or `NO_LLM_COMPILER_CONFIGURED`).
     - Lane 1 API Provider Configurator:
       - `#llmProviderSelect` (`hf_router`, `openai_compat`, `anthropic`, `gemini`).
       - `#llmPresetSelect` (visible when `openai_compat`: `openrouter`, `openai`, `xai`, `ollama`, `lmstudio`, `llamacpp`, `mlx`, `colab_supervisor`, `custom`) auto-filling default `base_url` while keeping it editable.
       - `#llmBaseUrlInput`, `#llmModelIdInput` (placeholder `Qwen/Qwen4-35B-A3B` on `hf_router`), `#llmApiKeyInput` (`type="password"`, cleared immediately after save; masked preview `#llmKeyPreviewText` showing `key_preview` ONLY — NEVER raw secrets in DOM or `value`!).
       - `#llmSaveProviderBtn` (`POST /api/llm/providers/config`), `#llmClearProviderKeyBtn`, `#llmProbeCapabilitiesBtn` (`POST /api/llm/capabilities` with `refresh: true`), `#closeLlmProvidersDrawerBtn`.
     - Probed Capabilities Readout (`#llmCapabilitiesSummary`): renders `tier`, `supports_vision`, `supports_tools`, `max_completion_tokens`, `wire_control`, `default_effort`, `mandatory`, plus live thinking preview widget!
     - Lane 2 Auto-Discovered Local CLIs Strip (`#llmLane2CliList`): read-only availability badges for `agy`, `claude`, `codex`, `gemini` hydrated from `lane2_cli` + workstation concurrency cap (`lane2_cli_max` / `8.0 GiB` budget note).

2. **Shared Dynamic 3-Tier Thinking Control Component (`renderThinkingControlJS(surface, descriptor)`):**
   - Instantiated cleanly on ALL 4 LLM surfaces with consistent IDs:
     - Episode Studio (`#kcThinkingWrap`, `#kcThinkingSelect`, `#kcThinkingToggle`, `#kcManualWireWrap`, `#kcManualWireSelect`)
     - Director Production Room (`#dirThinkingWrap`, `#dirThinkingSelect`, `#dirThinkingToggle`, `#dirManualWireWrap`, `#dirManualWireSelect`)
     - Image Studio (`#imgThinkingWrap`, `#imgThinkingSelect`, `#imgThinkingToggle`, `#imgManualWireWrap`, `#imgManualWireSelect`)
     - Character Swap (`#swapThinkingWrap`, `#swapThinkingSelect`, `#swapThinkingToggle`, `#swapManualWireWrap`, `#swapManualWireSelect`)
   - **Strict Descriptor-Driven Rendering Rules (§3.6.2, EC-06):**
     - `descriptor.supports_thinking === false` OR `descriptor.control_kind === "none"` -> **HIDE** `#<prefix>ThinkingWrap` (`display: none`) and send `thinking: undefined`!
     - `descriptor.control_kind === "toggle"` -> render binary On/Off toggle (`default` / `high` / `off`); if `descriptor.mandatory === true`, **DISABLE** the OFF option (`disabled = true`) and display `"Thinking required by model"`.
     - `descriptor.control_kind === "effort"` OR `"budget"` -> show `<select>` populated STRICTLY with:
       1. `<option value="default">Model Default</option>` (annotated with `(${descriptor.default_effort})` if set)
       2. Exact entries of `descriptor.supported_efforts` ONLY — filtering out `"off"` / `"none"` if `descriptor.mandatory === true`!
       - **Verified HF `Qwen/Qwen4-35B-A3B` Case:** `supported_efforts = ["xhigh", "high", "low", "none"]`, `default_effort = "high"`, `mandatory = false` -> `<select>` renders ONLY `Model Default (high)`, `xhigh`, `high`, `low`, `none` — **NEVER `"medium"` and NEVER `"off"`**!
     - `descriptor.tier === 3` OR `descriptor.control_kind === "manual"` -> default strictly to `"default"` (`Model Default`) and expose opt-in `#<prefix>ManualWireWrap` (`omit`, `reasoning_effort`, `reasoning_object`, `chat_template_kwargs_enable_thinking`).
   - Selecting a backend/model triggers cached `POST /api/llm/capabilities` (with in-memory JS cache keyed by `(provider_id, preset_id, base_url, model_id)` matching `ttl <= 300 s`, plus explicit `Refresh` button calling `refresh: true`).

3. **Universal Compiler Backend Selectors & Cancellable Async Job Polling (`runAsyncCompileJobJS`):**
   - Update `#kcBackendSelect`, `#swapBackendSelect`, `#imgCompilerBackendSelect`, and new `#dirBackendSelect`:
     - Default `<option value="auto" selected>Auto (Universal LLM)</option>` first, dynamically populated with available Lane 1 (`hf_router`, `anthropic`, `gemini`, `openai_compat:<preset>`) and Lane 2 (`agy-local`, `claude-cli`, `codex-cli`, `gemini-cli`) options plus `qwen3.8-27b` where supported — removing ALL hardcoded `"agy-local"` JS defaults (`L12749, L12821, L14365, L19729, L19892, L19975, L22275, L23227, L25042`).
   - Shared helper `runAsyncCompileJobJS(endpoint, payload, { telemetryEl, cancelBtnEl, onStateChange })`:
     - Submits `POST endpoint` with `{ ...payload, async: true }`.
     - If server responds `202` with `compile_job_id`: shows `#<prefix>CancelCompileBtn` + live state pill (`queued` -> `compiling` -> `repairing` -> `completed` | `failed` | `cancelled`), polls `GET /api/compile-jobs/<id>?since_seq=<n>` every `350 ms` (ZERO client-side timeout!).
     - Clicking Cancel fires `POST /api/compile-jobs/<id>/cancel`, disables cancel button (`Cancelling...`), and resolves cleanly when state transitions to `cancelled` (displaying `"Compile cancelled"` without unhandled console errors).
     - Also degrades cleanly if a synchronous `200` response is returned directly (e.g. `verbatim: true` fast path).

---

### Module F: Studio SPA — Live Parallel Director Production Room UI (`_render_studio_html`)

- **Builder Mode Integration (`#kcBuilderModeGroup`, `L7350`):**
  - Add `<button id="kcBuilderModeDirectorBtn" type="button" class="ws-mode-btn" role="tab" aria-selected="false" data-bmode="director">Director Production Room</button>` alongside `#kcBuilderModeCustomBtn` and `#kcBuilderModeMontageBtn`.
  - Update `setKcBuilderMode(mode, opts)` to support `"custom" | "montage" | "director"`, toggling `#kcCustomClipComposer`, `#kcMontageComposerWrap`, and `#kcDirectorRoomPanel` cleanly.

- **Director Production Room Panel (`#kcDirectorRoomPanel`) Structure:**
  1. **Phase Progress Bar (`#dirPhaseBar`):** Visual 3-phase stepper (`Phase 1: Production Room (0 GPU)` -> `Phase 2: Base & World-Delta Images (1 GPU)` -> `Phase 3: Pre-Flight Lock & FIFO Render (1 GPU)`).
  2. **Chapter Launch & Controls (`#dirLaunchBar`):**
     - Narrative source `<textarea id="dirSourceTextInput">` + `<input id="dirChapterIdInput">` (optional slug) + existing chapter selector `<select id="dirChapterSelect">` + `Direct-Context Mode` opt-in `<input id="dirDirectContextCheck" type="checkbox">`.
     - Compiler backend `<select id="dirBackendSelect">` + dynamic Thinking Control (`#dirThinkingWrap`) + `<button id="dirStartRoomBtn">Start Production Room</button>` + `<button id="dirCancelRoomBtn" style="display:none;">Cancel Run</button>` + `<button id="dirRefreshRoomBtn">Refresh</button>`.
  3. **Live Worker Pool & Pre-Image Coherence Gate (`#dirWorkersStrip`, `#dirCoherenceGateBanner`):**
     - Live status pills for `00_scene_marker`, `01_screenwriter`, `02_entity_finder`, `04_shot_director`, `05a_subject`, `05b_setting`, `05c_asset`, plus active concurrency readout (`active_worker_count / worker_cap`).
     - `#dirCoherenceGateBanner`: displays `PASSED` or `COHERENCE_GATE_FAILED` with structured violation list (code, role, scene/entity ID, message) and repair round counter.
  4. **Live `films_message` Thread Stream (`#dirMessagesList`):**
     - Chronological redacted messages (`from_role -> to_role`, `needs_reply` pill: `open` vs `replied` vs `advisory`, `artifact_refs`, `body`), updated incrementally via polling.
  5. **Workspace Artifact Inspector & Inline OCC Editor (`#dirInspectorPanel`):**
     - Tabs (`#dirInspectorTabs`): `chapter`, `scenes`, `entities` (highlighting 6-key `voice_profile` JSON & `appears_visually`), `shots`, `visual_briefs`, `world_deltas`, `sequences`.
     - Record selector `<select id="dirArtifactRecordSelect">`, version chip `<span id="dirArtifactVersionChip">v0</span>`, editable `<textarea id="dirArtifactEditorInput">`, `<button id="dirSaveArtifactEditBtn">Save Edit (OCC)</button>`, and `<div id="dirInvalidatedBanner">` showing exact `invalidated[]` keys after a scoped downstream invalidation (or `409 WORKSPACE_VERSION_CONFLICT` prompt to refresh).
  6. **Phase 2 Base References & World-Delta Manifest + Warm Re-Roll (`#dirPhase2Panel`):**
     - Action buttons: `<button id="dirBuildPhase2Btn">Build Phase 2 Manifest</button>`, `<button id="dirReconcilePhase2Btn">Reconcile GCS (WORKER_LOST Resume)</button>`.
     - Sub-Batch 1 (`#dirPhase2Subbatch1Grid`: `v0_base` / `v1_act_base` cards) and Sub-Batch 2 (`#dirPhase2Subbatch2Grid`: `refs/state_variants/<entity_id>/<state_hash>.png` cards) showing thumbnail via `/api/image-studio/media?path=...`, `ref_id`, `generation`, `provenance` + `style_label`, active deltas, status pill, and per-card **`Warm Re-Roll`** button (`data-action="dir-reroll-asset"`, `data-ref-id="..."`).
     - Re-roll cascade readout (`#dirRerollCascadeSummary`): explicitly lists `rerolled_target`, `invalidated_variant_ids`, `rerendered_variants`, and `unaffected_variant_ids`!
  7. **Multi-Chapter Continuity Drawer (`#dirContinuityDrawer`) & Phase 3 Trigger (`#dirPhase3Panel`):**
     - Displays `channel_continuity.json` inherited canonical `entity_id`s, locked 6-key `voice_profile`s, promoted `v0_base` refs, surviving `world_deltas`, and `prior_chapters`.
     - `<button id="dirPhase3CompileBtn">Phase 3: Verify Assets & Compile Episode</button>` + inline diagnostic panel (`#dirPhase3DiagnosticBanner`) rendering `MISSING_PREREQUISITE_IMAGES` (exact clip/slot/`gs://` list) or `COLAB_GPU_BUSY` (`blocking_plane`, `holder`, `remediation`) cleanly.

---

### Module G: Studio SPA — Pure Native Audio Cleanup, Per-Clip `realism_lora_active`, Gate 3 Promote Modal & `COLAB_GPU_BUSY` Banners (`_render_studio_html`)

1. **Complete Removal of Legacy Video Voice UI & JS:**
   - **HTML Removals:**
     - Channel Rail `4. Voice References` `<section>` (`L7292–L7311`) — renumber `5. Music Bed` cleanly to `4. Music Bed`.
     - Precision Override Turbo Advisory banner (`#kcPrecisionOverrideTurboAdvisory`, `L7169–L7172`).
     - Inside `#kcCustomClipComposer` (`L7378–L7460`): remove `#ccVoiceCapPill`, `#ccMultiSpeakerVoiceSwapWarn`, `#ccVoiceModeBar`, `#ccRoomAcousticsWrap`, `#ccRoomAcousticsSelect`, `#ccPrecisionOverrideWrap`, `#ccPrecisionOverrideCheck`, `#ccVoiceModeExplain`, `#ccVoiceRefAdvisoryStrip`, `#ccPrecisionOverridePanel`, `#ccLegacyTimbreDisclosure`, `button[data-cctab="voices"]`, and `#ccEmptyDialogueVoiceSwapWarn`. Update composer subtitle to `Author Independent Clip (1–9 Visuals · Pure Native MiniMax-H3 Audio)` and cap pills strictly to `#ccVisualCapPill` (`Visual: 0 / 9`) — remove `Total: 0 / 12` mixed voice cap!
     - Modals `#vocSendToClipModal` (`L8963–L8996`) and `#kcPickTakeModal` (`L8999–L9024`), plus the `Send to Clip` button inside Voice Studio jobs (`L26292–L26294`, `L27159–L27283`, `L27451–L27466`).
   - **JS Removals & Decoupling:**
     - Remove `resolveDefaultVoiceForCharacterJS`, `assignVoiceToCharacterInlineJS`, `createInlineCharVoiceBadgeJS` (`L12250–L12395`), `renderKcVoices` (`L15409–L15618`), `kcVoiceFileInput` upload handler (`L21590–L21620`), `renderComposerPrecisionOverridePanelJS`, `renderClipDialogueTrackEditorJS`, `openKcPickTakeModal`, `buildVoiceSwapPayloadFromBindingJS`, `analyzeClipVoiceSwapJS`, `populateRoomAcousticsSelectOptionsJS`, `hasAnyPrecisionOverrideActiveJS`, `updatePrecisionOverrideTurboAdvisoryJS`, and all `default_character_ref` auto-stamping in `{Custom Clip Builder}` (`L13987`, `L14021–L14041`) & `buildKcSelectedAssets` (`L20357`, `L20385`).
     - When attaching a person reference in `{Custom Clip Builder}`, attach strictly as a pure visual reference (`voice_id: null`, `speaking` omitted — zero Voice Studio lookup, zero mode promotion!).
     - Remove `voice_references`, `voice_mode`, `voice_swap`, `dialogue_track`, `room_acoustics_preset`, and `voices` from outbound payloads of `compileCustomClipAndAdd`, `compileKcEpisode`, and `rerollKcClip` (only sending pure native `dialogue_mode`: `"non_verbal_only"` or `"dialogue_allowed"`).
   - **Strictly Preserved:**
     - Manual keyframe controls (`KC_FRAME_ROLES`: `reference`, `start_frame`, `middle_frame`, `end_frame`, `keyframe_time_sec`) in `{Custom Clip Builder}` and clip cards.
     - Per-clip pure native `#ccDialogueCheck` (`Dialogue OFF` / `Dialogue ON`) toggle and clip-level Dialogue toggle.
     - Standalone Voice Studio tab (`#voiceStudioView`, `#voc*`, `#vocLockModal`, `#vocEditVoiceModal` `default_character_ref` metadata, `/api/voice-studio/*`) and Reference Library `voices` tab.

2. **Per-Clip Realism LoRA (`r34l1sm`) JS Parity:**
   - Add `resolveClipRealismLoraActiveJS(clip, profile, effStyle)` mirroring `channels.resolve_clip_realism_lora_active()` verbatim:
     - Returns `false` if `(effStyle && effStyle.is_stylized)` OR `!profile || !profile.loraOn` OR `effectiveKcDialogueMode(clip) === "dialogue_allowed"` OR `DIALOGUE_TAG_RE.test(String((clip && clip.prompt) || ""))` OR `Boolean(clip && clip.has_spoken_dialogue)`; returns `true` ONLY for silent photorealistic `realism_30step` clips.
   - Update `syncDraftPromptsForProfile(pid)` (`L13157`): stamp `clip.realism_lora_active = resolveClipRealismLoraActiveJS(clip, p, getActiveEpisodeVisualStyleJS())`, stripping `r34l1sm` ONLY when `!clip.realism_lora_active` while preserving `r34l1sm` on silent clips in the same `realism_30step` draft!
   - Update `checkRef2vaTechnicalGuards(clip)` (`L16945–L17200`, keeping Node-extractable safety via `typeof resolveClipRealismLoraActiveJS === "function"` guard!):
     - Flag `retiredVoiceModeError` if `voice_references.length > 0`, `<Audio N>` present, `voice_swap` present, `dialogue_track` locked, or retired `voice_mode` set.
     - Compute `realismLoraActive` per clip; set `turboViolation = !realismLoraActive && REALISM_TOKEN_RE.test(promptText)` (`FORBIDDEN_PROFILE_COMBO`).
   - Update `updateClipGuardChips` / `renderKcDraft`: render an explicit per-clip badge `<span class="guard-mode" data-realism-lora-badge="1">r34l1sm ON</span>` (silent photorealistic `realism_30step`) vs `r34l1sm OFF (Talking Clip)` (talking clip in `realism_30step`), proving mixed-chapter per-clip LoRA behavior visually in DOM!

3. **Gate 3 Promote Modal Upgrade (`#imgPromoteModal`, `L8790–L8832`, `L24552–L24603`):**
   - Add `<option value="state_variants">World-Delta State Variant (refs/state_variants/)</option>` to `#imgPromoteCategorySelect` with conditional `#imgPromoteStateVariantWrap` (`#imgPromoteEntityIdInput`, `#imgPromoteStateHashInput`).
   - Add optional `#imgPromoteProvenanceSelect` (`raw_photo` / `stylized`) + `#imgPromoteStyleLabelInput` (required when `stylized`, forwarding `entity_id`, `state_hash`, `provenance`, `style_label` in `submitImgPromote()`).

4. **Unified `COLAB_GPU_BUSY` (HTTP 409) & `MISSING_PREREQUISITE_IMAGES` Renderer (`formatStructuredErrorBannerJS`):**
   - Shared JS helper invoked by `launchKcColabRun`, `launchSwapColab`, `bootImageStudioSession`, `bootVoiceStudioSession`, `startBatchBacklogAutorun`, `openBatchBacklogInColab`, `rerunSwapSam`, `proceedFullSwap`, and Director Phase 3 compile:
     - When `err.status === 409 || err.code === "COLAB_GPU_BUSY"`: extract `blocking_plane`, `holder` (notebook/owner/session), and `remediation` from `err.payload` (or `err.payload.details`), render a persistent error banner (`data-error-code="COLAB_GPU_BUSY"`) displaying all three fields clearly, and attach a `Check 4-Plane Lock` action calling `GET /api/colab/gpu-lock`!
     - When `err.code === "MISSING_PREREQUISITE_IMAGES"`: render a persistent error banner (`data-error-code="MISSING_PREREQUISITE_IMAGES"`) listing missing `clip_index` / `slot` / `gs://` URIs cleanly.

---

### Module H: Verification & Test Migration Architecture

1. **Net-New Self-Contained Suite (`tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py`):**
   - Executed under `/opt/anaconda3/bin/python3 -m pytest` (verified interpreter with both `pytest` and `playwright`).
   - Strictly self-contained (zero `from tests.*` imports to avoid Anaconda site-packages `tests` namespace collision!).
   - Uses proven real `FilmsLocalServer` + real loopback `_FakeGCSState` HTTP server + `node --check` single-`<script>` V8 gate + real headless Playwright Chromium (`page.on("console", ...)` & `page.on("pageerror", ...)` asserting **0 browser console/page errors**!).
   - **Mandatory End-to-End Test Matrix:**
     1. **Static & JS Gate:** Single `<script>` tag invariant, `node --check` passes exit `0`, zero `dialogue_assembler` imports in `platodoom/films.py`, zero hardcoded `"agy-local"` defaults in Studio backend selectors, `FILMS_MODES_REGISTRY` pure native description.
     2. **Universal LLM Providers & 3-Tier Thinking (API + Playwright UI):**
        - `GET /api/llm/providers`, `POST /api/llm/providers/config` (`0o600` persistence + `_config_override` sync + zero secret leakage in responses/DOM/errors including `sk-`, `hf_`, `sk-ant-`, `AIza`).
        - `POST /api/llm/capabilities` with injected `transport_fn` mocking:
          - HF Router `Qwen/Qwen4-35B-A3B` (`supported_efforts: ["xhigh","high","low","none"]`, `default_effort: "high"`, `mandatory: false`) -> Playwright verifies dropdown exposes strictly `Model Default (high)`, `xhigh`, `high`, `low`, `none` (ZERO `medium`, ZERO `off`!).
          - Non-reasoning model (`supports_thinking: false`, `control_kind: "none"`) -> Playwright verifies thinking control is hidden (`is_hidden()`).
          - Toggle-only model (`control_kind: "toggle"`, `mandatory: false`) -> binary toggle shown.
          - Mandatory thinking model (`mandatory: true`) -> OFF option disabled/omitted.
          - Tier 3 custom unprobed OpenAI-compat URL -> defaults to `Model Default` with opt-in `manual_wire_protocol` select.
     3. **Cancellable Async Compiles (`compile_job_id` + Cancel):**
        - `POST /api/channels/knightcore/clips/compile` (`async: true`) -> `HTTP 202` + `compile_job_id` -> live UI polling -> clicking Cancel triggers `POST /api/compile-jobs/<id>/cancel` -> `CancellationToken` trips immediately (`<= 5 s`, `0` orphans, state `cancelled`), plus completed async path on `clips/compile`, `compile`, `swap/compile`, and `image-studio/compile-prompt`.
     4. **Live Parallel Director Production Room, OCC Edit, Cancel, Continuity & Phase 2 Warm Re-Roll (API + Playwright UI):**
        - Seed/run `POST /api/channels/knightcore/director/rooms` -> `HTTP 202` -> Playwright switches to `#kcBuilderModeDirectorBtn`, inspects live worker statuses (`00`..`05c`), `films_message` threads, Pre-Image Coherence Gate diagnostics, and `channel_continuity.json`.
        - Inline operator **edit** (`POST .../edit` with `expected_version`) bumps version and returns `invalidated[]`; stale `expected_version` returns `409 WORKSPACE_VERSION_CONFLICT`.
        - Operator **cancel** (`POST .../cancel`) terminates cleanly preserving committed checkpoints.
        - Phase 2 manifest (`POST .../phase2/manifest`), `WORKER_LOST` GCS reconciliation (`POST .../phase2/reconcile` -> `0` duplicate renders), Gate 1 `/api/image-studio/media` (`channels/<cid>/sets/` & `refs/state_variants/` `200`, non-set `channels/` `403`, traversal `400`), Gate 3 `POST /api/image-studio/jobs/<jid>/promote` with `state_variants` & dual stylized provenance (`MISSING_STYLE_LABEL` fail-fast), and warm operator **re-roll** (`POST .../phase2/reroll`) demonstrating automatic invalidation & selective re-render of dependent `refs/state_variants/...` PNGs while keeping unaffected variants intact!
        - Phase 3 pre-flight (`POST .../phase3/compile`) fails fast with `MISSING_PREREQUISITE_IMAGES` when a referenced GCS PNG is missing and renders the banner cleanly in Playwright UI.
     5. **Pure Native Audio, `default_character_ref` Decoupling, Per-Clip `realism_lora_active` & `COLAB_GPU_BUSY` (API + Playwright UI):**
        - Zero `voice_swap`, `precision_override`, `legacy_timbre`, `<Audio 1..3>`, `room_acoustics`, `#vocSendToClipModal`, `#kcPickTakeModal`, or `4. Voice References` rail in Episode Studio & `{Custom Clip Builder}`.
        - Legacy payloads (`voice_mode="voice_swap"`, `voice_swap={...}`, `dialogue_track` locked, `voice_references=[...]`, `POST /api/channels/knightcore/dialogue/assemble`) ALL return `HTTP 400 RETIRED_VOICE_MODE`.
        - Character whose standalone Voice Studio `voice_meta.json` lists `default_character_ref` attaches in `{Custom Clip Builder}` as a pure visual reference (`voice_id: null`, zero promotion, zero `{errors}`).
        - Manual `start_frame`/`middle_frame`/`end_frame` keyframes and standalone Voice Studio tab (`#voiceStudioView`) remain 100% functional.
        - Mixed silent + talking photorealistic `realism_30step` episode keeps `realism_30step` at episode level, stamps `realism_lora_active: true` (`r34l1sm ON`) on silent clip and `realism_lora_active: false` (`r34l1sm OFF (Talking Clip)`) on talking clip across compile, publish, Colab launch, and batch enqueue.
        - `GET /api/colab/gpu-lock` & `POST .../colab/launch` / `/api/image-studio/session/boot` / `/api/batch/launch` under an active Plane 1/4 lock return `HTTP 409 COLAB_GPU_BUSY` with top-level `blocking_plane`, `holder`, and `remediation`, rendered clearly in Studio UI banner (`data-error-code="COLAB_GPU_BUSY"`).
2. **Live Playwright MCP Browser Verification:**
   - Stage 3 (`architecture-implementer`) ALSO launches a live `FilmsLocalServer` backed by fake GCS and drives it interactively using `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_console_messages`, `browser_take_screenshot`) verifying zero console errors and visual integrity across the LLM Providers drawer, 3-tier Thinking controls, Director Production Room panel, Pure Native Custom Clip Builder, standalone Voice Studio tab, and `COLAB_GPU_BUSY` banner.
3. **Legacy Test Migrations + Preserved Regression Gate:**
   - Update superseded FS-046 (`test_fs046_part2_studio_voice_swap_ui.py`), FS-047 (`test_fs047_part2_studio_dialogue_clarity_ui.py`), and FS-043 (`test_fs043_part3_studio_dialogue_bridge_ui.py`) assertions that previously tested retired `voice_swap`/`precision_override`/`dialogue/assemble`/`default_character_ref` video auto-promotion so they assert FS-050 pure native audio (`RETIRED_VOICE_MODE` fail-fast, per-clip `realism_lora_active`, standalone Voice Studio preservation).
   - Run full regression verification on `test_fs042_part2_custom_clip_builder_ui.py`, `test_fs041_part3_voice_studio_api_and_ui.py`, `test_fs040_part2_prompt_compiler_api_and_ui.py`, and `test_fs037_part2_films_api_and_ui.py`.

---

## 3. Dependency Graph & Execution DAG

Because `architecture-implementer` is the single Stage 3 owner editing `platodoom/films.py` and Part 6 tests, the DAG explicitly separates **strictly sequential edits on `platodoom/films.py`** (to prevent f-string/line-drift conflicts and ensure every backend route exists before wiring UI callers) from **parallelizable read/verification/test-authoring steps**:

```mermaid
flowchart TD
  S0["S0: Baseline Smoke Check (node --check + preserved pytest baseline)"] --> S1
  S1["S1: Module A — _serialize_api_exception, _wrap_compile_worker, FilmsLocalServer DI/stop/config-sync, get_status_payload"] --> S2
  S2["S2: Module D (Backend) — Retire dialogue/assemble (400 RETIRED_VOICE_MODE), clean clips/compile & compile & reroll-clip, per-clip realism_lora_active, GET /api/colab/gpu-lock"] --> S3
  S3["S3: Module B (Backend) — /api/llm/*, /api/compile-jobs/*, async 202 + universal LLM kwargs on all 5 compile routes, settings key-drift fix"] --> S4
  S4["S4: Module C (Backend) — /api/channels/<cid>/director/* (continuity, chapters, rooms, inspect, edit, cancel, phase2 manifest/reconcile/reroll, phase3 compile), Gate 3 promote expansion"] --> S5
  S5["S5: Module G (Frontend) — Remove retired voice UI/JS & default_character_ref auto-stamping, per-clip realism_lora_active JS (with test_fs042 Node sandbox guard), Gate 3 promote modal, COLAB_GPU_BUSY banner"] --> S6
  S6["S6: Module E (Frontend) — Top-bar LLM Providers drawer, shared 3-Tier Dynamic Thinking Control, universal compiler selectors (auto default) + async Cancel bars"] --> S7
  S7["S7: Module F (Frontend) — #kcBuilderModeDirectorBtn & #kcDirectorRoomPanel (workers, messages, coherence gate, OCC editor, Phase 2 warm re-roll, continuity, Phase 3 lock)"] --> S8
  S8["S8: Immediate V8 Gate (extract single <script> -> node --check + Python py_compile)"]

  S8 --> P1["P1 (Parallel Track): Write tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py"]
  S8 --> P2["P2 (Parallel Track): Migrate superseded assertions in test_fs043, test_fs046, test_fs047"]

  P1 --> V1
  P2 --> V1
  V1["V1: Full Automated Pytest Gate (/opt/anaconda3/bin/python3 -m pytest Part 6 + migrated FS-043/046/047 + preserved FS-037/040/041/042)"] --> V2
  V2["V2: Live Playwright MCP Interactive Inspection (screenshots, DOM snapshots, 0 console errors across all Part 6 panels)"] --> V3
  V3["V3: Final Clean Git Diff Check (strictly platodoom/films.py + Part 6 tests only) & Commit"]
```

### Explicit Sequential vs. Parallel Boundary Table

| Stage | Mode | Depends On | Owned Artifacts | Exit Gate (`{correct required outputs}`) |
|---|---|---|---|---|
| **S0** | Sequential | — | Read-only baseline | Confirm `node --check` passes on baseline and `/opt/anaconda3/bin/python3 -m pytest` locates `playwright` + `pytest`. |
| **S1** | Sequential | S0 | `platodoom/films.py` (Python Core) | `_serialize_api_exception` handles `.to_payload()` + `.to_dict()`, hoists `409 COLAB_GPU_BUSY` fields, scrubs all secrets; `FilmsLocalServer` owns isolated `CompileJobManager` + `_director_rooms` cleaned up in `stop()`. |
| **S2** | Sequential | S1 | `platodoom/films.py` (Audio/LoRA/GPU routes) | `dialogue/assemble` returns `400 RETIRED_VOICE_MODE`; zero `dialogue_assembler` imports; `has_talking_clips` episode downgrade removed; `GET /api/colab/gpu-lock` live. |
| **S3** | Sequential | S2 | `platodoom/films.py` (LLM & Compile Job routes) | `/api/llm/{providers,providers/config,capabilities}` & `/api/compile-jobs*` live; all 5 compile routes accept universal kwargs + `async: true` (`202` + cancel) with `0` `timeout_sec`. |
| **S4** | Sequential | S3 | `platodoom/films.py` (Director & Gate 3 routes) | All 10 `/api/channels/<cid>/director/*` routes live; `promote` forwards `entity_id`, `state_hash`, `provenance`, `style_label`, `visual_style`. |
| **S5** | Sequential | S4 | `platodoom/films.py` (`_render_studio_html` Cleanup/LoRA/Busy) | Zero retired video voice controls in Episode Studio/`{Custom Clip Builder}`; `checkRef2vaTechnicalGuards` Node-sandbox safe; `COLAB_GPU_BUSY` & `MISSING_PREREQUISITE_IMAGES` banners live. |
| **S6** | Sequential | S5 | `platodoom/films.py` (`_render_studio_html` LLM/Thinking/Cancel) | `#llmProvidersDrawer`, shared 3-tier dynamic Thinking widgets across all 4 surfaces, `"auto"` defaults, and async Cancel buttons wired. |
| **S7** | Sequential | S6 | `platodoom/films.py` (`_render_studio_html` Director UI) | `#kcBuilderModeDirectorBtn` + `#kcDirectorRoomPanel` wired to all Director routes (live workers, `films_message`, coherence gate, OCC edit, cancel, Phase 2 warm re-roll, continuity, Phase 3 compile). |
| **S8** | Sequential | S7 | `platodoom/films.py` | `python3 -m py_compile platodoom/films.py` passes `0`, `len(re.findall(r"<script\b", html)) == 1`, and `node --check` passes `0` syntax `{errors}`. |
| **P1 & P2** | **Parallel** | S8 | `tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py` & `tests/test_fs04{3,6,7}_*.py` | Complete self-contained Part 6 suite written AND legacy FS-043/046/047 voice-swap assertions migrated in parallel. |
| **V1** | Sequential | P1, P2 | All Part 6 + preserved suites | 100% pass under `/opt/anaconda3/bin/python3 -m pytest` across Part 6, migrated FS-043/046/047, and preserved FS-037/040/041/042 (`0` failures, `0` skips on Part 6). |
| **V2** | Sequential | V1 | Live `FilmsLocalServer` + `playwright` MCP | Live browser walkthrough screenshots/snapshots confirm all Part 6 panels render & function with `0` console/page errors. |
| **V3** | Sequential | V2 | Git working tree | `git diff --name-only` contains ONLY `platodoom/films.py` and Part 6 test files (zero edits to Parts 1–5/7 files, zero untracked artifacts). |

---

## 4. First-Principles Operational & Physical Constraints

1. **Zero Arbitrary LLM Compile Timeouts (`RULE[user_global]` & §3.6.3):**
   - Zero wall-clock kill timers on any Studio compile or Director turn (both Python handlers and browser `fetch` calls). Async polling runs indefinitely until terminal state (`completed` | `failed` | `cancelled`) or operator Cancel (`POST /api/compile-jobs/<id>/cancel` -> `<= 5.0 s` POSIX PGID teardown, `0` orphans).
2. **Polling Network & UI Budget:**
   - Async compile polling: `350 ms` interval using delta `since_seq` (`O(new_events)` payload, typically `< 2 KiB`), auto-stopped immediately on terminal state or tab navigation (`pause*Polling()`).
   - Director Production Room live polling: `800 ms` while `status in ("running", "initialized")` using `since_seq` delta + bounded `recent_events[-50:]`, pausing cleanly when terminal or when switching away from `#kcBuilderModeDirectorBtn` / Channels Studio (`0` background polling leaks).
   - `GET /api/colab/gpu-lock`: bounded `<= 4.0 s` (delegates directly to `leases.probe_colab_gpu_planes`).
3. **Secret Hygiene Across Every Boundary (EC-08):**
   - `~/.platodoom/config.json` written atomically with `0o600`.
   - Password inputs (`#llmApiKeyInput`, `#hfKeyInput`, `#geminiKeyInput`) cleared immediately after `POST` submission; DOM displays ONLY `key_preview` / `masked_preview`.
   - Every HTTP error payload (`_serialize_api_exception`), status payload (`get_status_payload`), LLM status response, compile job snapshot, and Director workspace/message inspection response passes through `llm_providers.redact_llm_payload(..., extra_secrets=collect_configured_secrets(...))`.
4. **HTML/JS Single-Script Integrity:**
   - `_render_studio_html()` remains a single self-contained HTML page with strictly `1` `<script>` block (`CSP: default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'`), zero external CDN loads, zero `innerHTML` injection of untrusted/LLM text (always `textContent` / DOM `createElement` to prevent XSS and preserve clean secret-safe rendering).
5. **Cold Server Boot & Teardown Budget:**
   - Zero eager cloud/LLM/Director imports at `platodoom/films.py` module top-level (all Part 1–4 imports remain lazy inside methods/handlers so `platodoom films` cold boot stays `<= 500 ms` and `FilmsLocalServer.stop()` completes in `<= 1.0 s`).

