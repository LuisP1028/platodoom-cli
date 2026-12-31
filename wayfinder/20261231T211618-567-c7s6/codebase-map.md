# FS-050 Part 7 Codebase & Runtime Dataflow Map (`codebase-mapper`)

**Run ID:** `20261231T211618-567-c7s6`  
**Branch:** `agent/codebase-mapper-20261231T211618-567-c7s6`  
**Scope:** FS-050 **Part 7 of 7** — `{Public TikTok-Style Website}` Single-Owner Async `HTTP 202` Compilation, Startup Orphan Reconciliation, `platodoom/gemini_compiler.py` Thinking Fixes & Unified Provider Wiring, Pure Native MiniMax-H3 Audio (`RETIRED_VOICE_MODE`) & Per-Clip Realism LoRA (`realism_lora_active`), Static Frontend `web/` Polling/Cleanup, and Live Playwright Browser Verification (`functional_specification_050.md` §3.4, §3.5, §3.6.1–§3.6.3, B-03, B-04, B-06, B-08, EC-06, EC-14, EC-17, EC-19).  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{Public TikTok-Style Website}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).  
**Baseline Prerequisite State:** Parts 1–6 are merged on `main` (`93e18f7`).

---

## 1. Strict Part 7 File Boundaries

### 1.1 Editable Part 7 Files (ONLY)
1. `platodoom/gemini_compiler.py`
2. `platodoom/web_api.py`
3. `web/js/api-client.js`
4. `web/js/create-deck.js`
5. `web/index.html`
6. `web/css/create.css`
7. Part 7 test files:
   - Existing legacy tests requiring clean update: `tests/test_web_api.py`, `tests/test_fs035_social_full_parity.py` (plus awareness of sibling legacy tests noted in §5.7)
   - New Part 7 E2E + Live Playwright test suite (e.g., `tests/test_fs050_part7_web_api_async_compiler_and_ui.py`)

### 1.2 Strictly Read-Only / Out-of-Scope Files (DO NOT EDIT)
- `platodoom/films.py`, `platodoom/batch_orchestrator.py`, `platodoom/channels.py`, `platodoom/llm_providers.py`, `platodoom/batch_queue.py`, `platodoom/episode_compiler.py`, `platodoom/character_swap.py`, `platodoom/image_prompt_compiler.py`, `platodoom/social_auth.py`, `platodoom/config.py`, `platodoom/gcs_storage.py`, `platodoom/person_ortho.py`, `platodoom/prompt_loader.py`
- `notebooks/*.ipynb`, `curation/`, `scripts/`, `bin/`, `package.json`, `server/`, `web/config.js`, `web/js/profile-view.js`, `web/js/app.js`

---

## 2. Current Project Shape & Entry Points

### 2.1 Backend Entry Points (`{Public TikTok-Style Website}`)
- **CLI Entry:** `platodoom/cli.py:784-787,888-896` (`platodoom web-api`) -> `platodoom.web_api.run_web_api_cli()` (`platodoom/web_api.py:3995-4094`)
- **Standalone Daemon Scripts (read-only):**
  - `scripts/web_api_server.py:1-20` -> `platodoom.web_api.run_web_api_cli()`
  - `server/app.py:1-74` -> re-exports `platodoom.web_api` + `platodoom.social_auth` symbols and invokes `run_web_api_cli()`
- **HTTP Server & Service Layer (`platodoom/web_api.py`):**
  - `WebApiHTTPServer(ThreadingHTTPServer)` (`L3174-3209`): loopback-only (`127.0.0.1`, `::1`, `localhost`), strict credentialed HTTPS CORS allowlist (`https://world.platodoom.com`, `https://*.github.io`, loopback dev).
  - `WebApiHTTPHandler(BaseHTTPRequestHandler)` (`L3211-3894`):
    - `GET`: `/api/web/health`, `/api/web/auth/me`, `/api/web/profile/jobs`, `/api/web/users/<handle>`, `/api/web/avatars/<id>`, `/api/web/channels`, `/api/web/library`, `/api/web/ortho/preview/<id>`, `/api/web/jobs/<batch_job_id>`
    - `POST`: `/api/web/auth/*`, `/api/web/profile/avatar`, `/api/web/ortho/{preview,approve,cancel}`, `/api/web/upload/video`, **`/api/web/submit/scene`**, **`/api/submissions/scene`** (alias), **`/api/web/submit/swap`**
    - `PATCH`: `/api/web/profile`
  - `WebApiService` (`L1294-3170`): coordinates `FilmsGCSStore`, `ChannelGCSStore`, `WebOrthoPreviewStore`, `SocialAuthStore`, prompt compilation (`gemini_compiler.py`), queue state (`batch_queue.py`), and on-demand orchestrator wake-up (`batch_orchestrator.trigger_ondemand_orchestrator`).

### 2.2 Static Frontend Entry Points (`web/`)
- `web/index.html` (`L1-201`): 4-tab vertical video deck (`FEED`, `+ CREATE`, `CHANNELS`, `PROFILE`); loads `./js/app.js` as ES module; zero `voice_refs` markup currently present.
- `web/config.js` (`L1-80`, read-only): resolves public GCS/API endpoints. Note: `L75-78` still declares legacy `maxVoiceRefs: 3`, `maxVoiceDurationSec: 15.0`, `voiceDurationToleranceSec: 0.25`, `maxCombinedRefs: 12`; `web/js/create-deck.js` MUST ignore those keys and enforce `maxVisualRefs = 9` / `0` video voice refs independently.
- `web/js/api-client.js` (`L1-500`): `createApiClient(config)` HTTP/CORS client with `credentials: 'include'` and `X-Platodoom-Request: 1`.
- `web/js/create-deck.js` (`L1-2376`): `CreateDeckController` managing Custom Scene, Character Swap, CRT Selfie Ortho preview, reference tray, submission, and live queue telemetry polling (`_enterJobTelemetry`, `_schedulePoll`, `_renderQueueCard`).
- `web/css/create.css` (`L1-1413`): styling for `+ Create` console, production controls, reference tray, and queue telemetry card.
- `web/js/profile-view.js` (read-only): already supports `PENDING_COMPILE` (`L22`, `L89-91` maps `PENDING_COMPILE` -> `{ label: 'COMPILING', tone: 'active' }`) and polls `/api/web/profile/jobs`.

### 2.3 Playwright Verification Environment (Verified Live on Host)
- `/opt/homebrew/bin/python3` does **not** have `playwright` installed.
- **`/opt/anaconda3/bin/python`** has Python `playwright` (`from playwright.sync_api import sync_playwright`) verified importable (`anaconda playwright ok`) and CLI `/opt/anaconda3/bin/playwright` (`1.66.1`).
- Reference pattern for headless Chromium launch in this repo: `tests/test_fs050_part6_studio_ui_director_llm_and_native_audio.py:44,72-85`.

---

## 3. End-to-End Current vs. Target Dataflow & Storage

### 3.1 Storage Planes Touched by Part 7
1. **`{GCS Single Source of Truth}` (`gs://<bucket>/`):**
   - `platodoomsocial/queue/<batch_job_id>.json` (website/social FIFO queue jobs with inline `bj_*` custom metadata; states `PENDING_COMPILE -> QUEUED -> CLAIMED -> RENDERING -> POST_PROCESSING -> COMPLETED | FAILED | CANCELLED`).
   - `queue/{episodes,swap}/<batch_job_id>.json` (legacy/studio queues; also scanned for stranded `PENDING_COMPILE` jobs and `submissions/*/submission.json` bridges).
   - `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` (12-field social metadata; `status`: `compiling` / `pending_compile` -> `queued` -> `completed` / `failed`).
   - `platodoomsocial/<YYYY-MM-DD>/<episode_id>/{episode.json, swap_job.json}` (published compiled manifest written atomically before `PENDING_COMPILE -> QUEUED` CAS transition).
   - `refs/{people,assets,scenes,styles,videos}/` and `channels/<cid>/{sets,music}/` (library reads; `refs/voices/` MUST NOT be attached or listed for video submissions).
2. **Private SQLite 3 WAL Auth & Quota Store (`~/.platodoom/social_auth.db`, `0o600`, `platodoom/social_auth.py`):**
   - `rate_limits (bucket_key PRIMARY KEY, count, window_start_epoch, window_sec, updated_at)`:
     - Anonymous render bucket: `anon_render:<ip_key>`
     - Authenticated user render bucket: `user_render:<user_id>`
   - `user_jobs (batch_job_id PRIMARY KEY, episode_id, user_id, creator_handle, ip_key, job_kind, channel_id, title, status, gcs_output_prefix, created_at, updated_at)`:
     - Provisional row `res_<hex>` inserted atomically inside `reserve_render_quota()` (`BEGIN IMMEDIATE`), replaced with real `batch_job_id` (`status='PENDING_COMPILE'`) by `finalize_reserved_job()`, updated via `update_user_job_status(batch_job_id, status=...)`.
3. **Local POSIX Compile Lock Directory (`~/.platodoom/locks/`):**
   - Per-job non-blocking `fcntl.flock` lockfile `compile_<safe_batch_job_id>.lock` (`0o600`) preventing double compilation across background worker pool, startup orphan reconciliation, and watchdog ticks.

### 3.2 Current Broken Submission Dataflow (What Part 7 Fixes)
```
Browser (create-deck.js -> api-client.js timeoutMs=50000, sends voice_refs[])
  -> POST /api/web/submit/{scene,swap} (web_api.py)
       1. Allows legacy voice_refs[] & auto-locks dialogue_mode ON (VIOLATES §3.4 / B-03 / EC-14)
       2. Checks ONLY Gemini API key (not universal llm_providers) (VIOLATES §3.6.1 / B-06)
       3. Reserves SQLite quota + stages metadata.json + enqueues PENDING_COMPILE in GCS
       4. BLOCKS HTTP POST synchronously calling compile_website_*_submission(timeout_sec=45.0)
            -> Calls gemini_compiler.py (hardcoded HARD_COMPILE_TIMEOUT_SEC=45.0,
               hardcoded temperature=0.4, _extract_text_from_genai_response concatenates
               part.thought==True into JSON, compiler_backend="gemini" hardcoded)
            -> Hits 45s hard timeout / 60s socket / Cloudflare 100s HTTP 524 on deep reasoning (VIOLATES §3.6.3 / B-08 / EC-19)
       5. On transient error, leaves job in PENDING_COMPILE expecting batch_orchestrator.py to sweep it —
          EXCEPT Part 4 ALREADY DELETED sweep_pending_compile_jobs from batch_orchestrator.py!
          Stranded PENDING_COMPILE jobs are NEVER compiled until Part 7 adds single-owner async pool
          + startup orphan reconciliation in web_api.py!
```

### 3.3 Target Part 7 Single-Owner Async Dataflow
```
Browser (create-deck.js: 0 voice tabs/chips/state; api-client.js: 0 voice_refs, no 50s compile timeout)
  -> POST /api/web/submit/{scene,swap} or /api/submissions/scene (web_api.py)
       1. Fail-fast validation (0 SQLite/GCS writes):
          - assert_pure_native_video_audio(...) -> HTTP 400 RETIRED_VOICE_MODE on any legacy voice payload
          - Caps (1..9 visual, 0 voice), frame roles, visual style, 3-way render profile, metadata
          - Upfront compiler credential/provider availability gate -> HTTP 503 if unconfigured
       2. Atomic SQLite quota reservation (reserve_render_quota) + active-job reconciliation
       3. Stage metadata.json (status="pending_compile") + enqueue GCS PENDING_COMPILE job
          (refund quota automatically on any pre-enqueue GCS failure)
       4. finalize_reserved_job(..., status="PENDING_COMPILE")
       5. Dispatch job onto WebApiService background ThreadPoolExecutor (passing QuotaReservation + CancellationToken)
       6. Return HTTP 202 Accepted IMMEDIATELY (<= 2.0s p95) with state="PENDING_COMPILE", status_label="Preparing Prompt"
            |
            +--> Background Worker (web_api.py — SOLE compile owner):
            |      a. Acquire non-blocking fcntl.flock(compile_<batch_job_id>.lock)
            |      b. Compile via gemini_compiler -> unified llm_providers (0 arbitrary wall-clock timeout,
            |         part.thought excluded, temperature omitted during thinking, per-clip realism_lora_active)
            |      c. Success: CAS PENDING_COMPILE -> QUEUED (transition_compiled_job_to_queued),
            |         SQLite status="QUEUED", metadata.json status="queued", trigger_ondemand_orchestrator(qkind)
            |      d. Fatal server/provider error: redact ALL secrets, transition GCS job -> FAILED,
            |         metadata.json status="failed", SQLite status="FAILED", ATOMICALLY REFUND visitor quota!
            |      e. Validation/4xx compile error: redact secrets, GCS -> FAILED, metadata -> "failed", SQLite -> "FAILED"
            |
            +--> Startup Orphan Reconciliation + Internal Watchdog (web_api.py):
                   On WebApiService/server boot (+ lightweight periodic watchdog), scan GCS for stranded
                   PENDING_COMPILE jobs (crash/restart recovery), dispatch onto background pool with
                   per-job flock (zero double-compile; reconstructs QuotaReservation from SQLite/payload
                   if a recovered job hits fatal provider error).
  <- Browser polls GET /api/web/jobs/<batch_job_id>:
       PENDING_COMPILE ("Preparing Prompt") -> QUEUED ("Queued — #N in line") -> CLAIMED/RENDERING -> COMPLETED / FAILED
       (On FAILED, browser refreshes auth/quota so refunded quota reflects immediately.)
```

---

## 4. Existing Modules & Functions to Reuse (Merged Parts 1–4 Contracts — READ-ONLY)

Downstream implementers MUST reuse these verified functions directly rather than duplicating shadow logic:

### 4.1 `platodoom/llm_providers.py` (Part 1 — Universal LLM Registry & 3-Tier Thinking)
- `resolve_provider(backend="auto", *, preset=None, base_url=None, model_id=None, config=None, env=None, probe_warm_colab=False) -> ResolvedProvider` (`L1109`)
  - Normalizes aliases (`"gemini"`, `"hf_router"`, `"anthropic"`, `"openai_compat"`, `"auto"`, etc.) and returns `ResolvedProvider(provider_id, lane, preset_id, base_url, model_id, default_thinking, executable_path, ...)`.
- `resolve_provider_credential(provider_id, *, preset_id=None, explicit_api_key=None, config=None, env=None) -> Tuple[str, str]` (`L640`)
- `collect_configured_secrets(*, config=None, env=None, extra_secrets=()) -> Tuple[str, ...]` (`L329`)
- `scrub_secrets_text(text: str, *, extra_secrets=()) -> str` (`L369`) — scrubs `hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, and exact secrets.
- `redact_llm_payload(obj: Any, *, extra_secrets=()) -> Any` (`L402`)
- `probe_gemini_capabilities(model_id, *, api_key=None, base_url=GEMINI_API_BASE_URL, transport_fn=None, cancel_token=None, ttl_sec=300, extra_secrets=()) -> ModelCapabilityDescriptor` (`L3386`):
  - Gemini 2.5 -> `wire_control="gemini_thinking_budget"`; Gemini 3+ -> `wire_control="gemini_thinking_level"`; unknown pasted Gemini ID -> `wire_control="omit"`.
- `build_gemini_request(descriptor, *, system_prompt, user_prompt, thinking="default", api_key=None, base_url=GEMINI_API_BASE_URL, response_schema=None, ..., temperature=None, stream=False)` (`L4669`):
  - Sends `x-goog-api-key` header; omits `temperature` whenever thinking is active!
- `extract_reasoning_and_content(payload, *, provider_kind, provider_id=None, model_id=None, thinking_sent=False, extra_secrets=()) -> ExtractedResponse` (`L5171`):
  - Strict 5-channel reasoning extractor: excludes Gemini `part.get("thought") is True`, preserves `thoughtSignature`, strips fallback `<think>...</think>`, detects HTTP 200 in-body/SSE errors, and fails fast with `COMPLETION_TRUNCATED_LENGTH` on `finishReason in ("MAX_TOKENS", "LENGTH")` with empty visible content.
- `invoke_llm_structured_json(*, system_prompt, user_prompt, response_schema=None, backend="auto", preset=None, base_url=None, model_id=None, api_key=None, thinking=None, ..., temperature=None, cancel_token=None, config=None, env=None, transport_fn=None, subprocess_fn=None) -> LLMInvocationResult` (`L5684`):
  - Bounded `CONNECT_TIMEOUT_SEC = 10.0`, **unbounded `read_timeout_sec=None`** (zero arbitrary compile wall-clock timeout!), full `CancellationToken` abort support, raises `LLMProviderError(code, message, status_code, provider_id, model_id, retryable, details)`.
- `CancellationToken` (`L1493`): cooperative cancellation handle for background compile workers on server shutdown.

### 4.2 `platodoom/channels.py` (Part 2 — Pure Native Audio & Per-Clip Realism LoRA)
- `assert_pure_native_video_audio(*, voice_mode=None, voice_swap=None, voice_references=None, voice_refs=None, voices=None, dialogue_track=None, prompt_texts=(), clip_index=None) -> str` (`L3439`):
  - Raises `FilmsValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` on any retired `voice_mode` (`voice_swap`, `precision_override`, `legacy_timbre`), non-empty `voice_swap`/`voice_references`/`voice_refs`/`voices`, locked/non-empty `dialogue_track`, or `<Audio N>` tokens.
  - Safely ignores `voice_id` / `default_character_ref` metadata on visual character refs (EC-14).
- `validate_clip_reference_caps(visual_refs, voice_refs=()) -> Dict[str, Any]` (`L2183`):
  - Already enforces `len(voice_refs) == 0` (`RETIRED_VOICE_MODE`) and `1 <= len(visual_refs) <= 9` (`MISSING_VISUAL_REFS` / `REF_CONTEXT_OVERFLOW`).
- `resolve_clip_realism_lora_active(render_profile, *, visual_style=None, dialogue_mode="non_verbal_only", has_spoken_dialogue=False, prompt_text="", detailed_description="") -> bool` (`L4125`):
  - `True` ONLY for photorealistic `realism_30step` silent clips (`non_verbal_only`, zero `<d>` tags).
  - `False` for talking clips (`dialogue_allowed` or `<d>` tag), stylized clips, `base_*`, `turbo_8step`.
- `validate_compiler_backend_name(backend, *, allow_none=False, default="auto")` (`L4216`): delegates to `llm_providers.normalize_provider_spec()`.

### 4.3 `platodoom/episode_compiler.py` & `platodoom/character_swap.py` (Parts 1–2)
- `episode_compiler.compile_single_custom_clip(...)` (`L5561`):
  - Already calls `assert_pure_native_video_audio(...)` and `resolve_clip_realism_lora_active(...)` and sets `clip["realism_lora_active"]` while keeping episode-level `render_profile` = `realism_30step`!
  - Accepts `compiler_backend`, `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`, `genai_client_fn`.
  - Ignores `timeout_sec` (`_ = (..., timeout_sec)`).
  - NOTE (`L288-299`): When `genai_client_fn is not None and norm_provider == "gemini"`, it calls `platodoom.gemini_compiler.invoke_gemini_structured_json(..., timeout_sec=None, genai_client_fn=genai_client_fn)`.
- `character_swap.compile_character_swap_prompt(...)` (`L1185`):
  - Loads externalized `character_swap_refiner.md` / `character_swap_true_replace.md` dynamically via `prompt_loader.load_prompt()`.
  - Accepts `backend`, `preset`, `base_url`, `model_id`, `api_key`, `thinking`, `manual_wire_protocol`, `cancel_token`, `transport_fn`, `subprocess_fn`, `genai_client_fn`.
  - Ignores `timeout_sec`.
  - NOTE (`L1373-1384`): When `genai_client_fn is not None and norm_provider == "gemini"`, it calls `platodoom.gemini_compiler.invoke_gemini_structured_json(..., timeout_sec=None, genai_client_fn=genai_client_fn)`.

### 4.4 `platodoom/batch_queue.py` & `platodoom/batch_orchestrator.py` (Parts 2 & 4)
- `batch_queue._assert_no_retired_voice_payload(payload, *, context)` (`L337`): ALREADY wired inside `enqueue_website_submission_job()` (`L1826`) and `transition_compiled_job_to_queued()` (`L1970`)!
- `batch_queue.enqueue_website_submission_job(...)` (`L1805`): idempotently creates `PENDING_COMPILE` job in `platodoomsocial/queue/<jid>.json` (or `queue/<kind>/<jid>.json`).
- `batch_queue.transition_compiled_job_to_queued(store, batch_job_id, *, queue_kind, compiled_manifest, job_object_path_override=None)` (`L1955`): publishes validated manifest, re-attaches `creator_user_id`/`creator_handle`, and CAS-transitions `PENDING_COMPILE -> QUEUED`.
- `batch_queue.fail_or_requeue_batch_job(gcs, job_path, *, lease_token=None, error_code, message, stage, retryable)` (`L2595`): note `L2645` (`can_requeue = bool(retryable) and ... and (norm["state"] != "PENDING_COMPILE")`), so calling with `retryable=False` transitions `PENDING_COMPILE` directly to terminal `FAILED` with redacted error metadata.
- `batch_queue._list_and_partition_summaries(gcs, queue_scope="all")` (`L1354`): O(active hot set) GCS listing across `platodoomsocial/queue/` and `queue/{episodes,swap}/` without `get_json` reads.
- `batch_orchestrator.py`: **Confirmed `sweep_pending_compile_jobs` and `compile_timeout_sec` are 100% removed** (verified by grep and `tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py:1241`). `trigger_ondemand_orchestrator(queue_kind=..., env=...)` (`L436`) remains the non-blocking GPU wake-up hook called by `web_api.py` AFTER `PENDING_COMPILE -> QUEUED` succeeds.

### 4.5 `platodoom/social_auth.py` (Read-Only Quota & Job Store)
- `QuotaReservation(scope, bucket_key, window_start_epoch, count, limit, remaining, window_sec, provisional_job_id=None)` (`L213`)
- `SocialAuthStore.reserve_render_quota(user_id=..., ip_key=..., job_kind=..., channel_id=..., title=..., creator_handle=...) -> QuotaReservation` (`L2193`)
- `SocialAuthStore.refund_render_quota(reservation: QuotaReservation) -> bool` (alias of `refund_rate_limit`, `L2282-2301`): atomically decrements `rate_limits.count` WHERE `bucket_key` and `window_start_epoch` match and `count > 0`, and deletes provisional `res_*` row if present.
- `SocialAuthStore.finalize_reserved_job(reservation, *, batch_job_id, episode_id, gcs_output_prefix, status="PENDING_COMPILE", ...)` (`L2303`)
- `SocialAuthStore.update_user_job_status(batch_job_id, *, status)` (`L2367`)
- `SocialAuthStore.list_user_jobs(user_id, *, limit=20, active_only=False)` (`L2376`)
- **Crash-Recovery Quota Refund Insight (Zero Edits to `social_auth.py`):** If `web_api.py` crashes and restarts mid-compile, the in-memory `QuotaReservation` object is lost, but `web_api.py` can persist non-secret refund coordinates (e.g., `_quota_reservation: {scope, bucket_key, window_start_epoch, limit, window_sec}` stripped before manifest compilation, OR lookup `user_jobs` + `rate_limits` via `auth_store._read_conn()`) and reconstruct `QuotaReservation(..., count=1, remaining=0, provisional_job_id=None)` to call `auth_store.refund_render_quota(...)` cleanly with an idempotency guard so quota is refunded at most once per `batch_job_id`!

---

## 5. Exact Required Code Edits, Gaps & Upstream/Downstream Callers

### 5.1 `platodoom/gemini_compiler.py` (1,475 lines)

| Line(s) | Current Defect / Gap | Required Part 7 Change |
|---|---|---|
| `L1-19` | Module docstring cites `<= 45.0 s` timeout and `0–3 voice refs (<= 15.0s)` | Update docstring to reflect zero arbitrary compile timeouts, unified provider wiring, pure native MiniMax-H3 audio (`0` video voice refs), and per-clip `realism_lora_active`. |
| `L59` | `HARD_COMPILE_TIMEOUT_SEC: float = 45.0` (B-08 violation) | **Remove `HARD_COMPILE_TIMEOUT_SEC` constant and all `45.0s` timeout clamps/deadlines.** Accept `timeout_sec: Optional[float] = None` strictly as a deprecated ignored parameter for caller compatibility (`episode_compiler.py:295`, `character_swap.py:1380`). |
| `L146-184` | `_extract_text_from_genai_response(resp)` (B-06 bug #2): concatenates `part.thought == True` blocks into visible JSON in BOTH Mapping and SDK object paths; reads `resp.text` BEFORE checking `candidates[].content.parts`! **Upstream caller:** `platodoom/image_prompt_compiler.py:1278,1361` imports this directly! | Preserve function name & signature! Inspect `candidates[].content.parts` **before** falling back to `resp.text`; strictly skip any part where `part.get("thought") is True` (Mapping) or `getattr(part, "thought", False) is True` (SDK object); strip fallback `<think>...</think>` when no structured thought parts existed; check `finishReason` in `("MAX_TOKENS", "LENGTH")` with empty visible text -> raise `COMPLETION_TRUNCATED_LENGTH` (or delegate Mapping payloads to `llm_providers.extract_reasoning_and_content(..., provider_kind="gemini")`). Keep `GEMINI_REST_API_BASE`, `_sanitize_schema_for_legacy_genai`, `resolve_compiler_gemini_api_key`, `resolve_compiler_model_id` exported (all imported by `image_prompt_compiler.py`). |
| `L187-221` | `_call_gemini_rest_fallback()` hardcodes `"temperature": 0.4` and finite `timeout=max(2.0, float(timeout_sec))` (B-06 & B-08) | Remove hardcoded `"temperature": 0.4` (never send low `temperature` when thinking is active; only emit `temperature` if explicitly passed AND thinking is disabled per `build_gemini_request()`). Remove arbitrary read timeout (use bounded TCP connect `<= 10 s`, unbounded read timeout). Prefer routing through `llm_providers.invoke_llm_structured_json(backend="gemini", ...)` in production. |
| `L224-377` | `invoke_gemini_structured_json()` clamps `eff_timeout = min(45.0, ...)`, hardcodes `"temperature": 0.4` at `L275` & `L317`, raises `GEMINI_COMPILE_TIMEOUT`, bypasses `llm_providers.py` Tier 2 thinking/extraction/cancellation | Remove `eff_timeout`/`deadline`/`GEMINI_COMPILE_TIMEOUT` wall-clock cap; accept optional `thinking=None`, `temperature=None`, `cancel_token=None`, `transport_fn=None`. When `genai_client_fn is None` (production), delegate to `llm_providers.invoke_llm_structured_json(backend="gemini", model_id=resolved_model, api_key=resolved_key, thinking=thinking, temperature=temperature, cancel_token=cancel_token, config=config, env=env, transport_fn=transport_fn)` (mapping auth `401`/`402`/`403` `LLMProviderError` -> `FatalGeminiAuthOrBillingError` so callers/tests relying on `FatalGeminiAuthOrBillingError` keep working, while preserving `UNSUPPORTED_THINKING_EFFORT` / `THINKING_PARAM_REJECTED_BY_PROVIDER` / `COMPLETION_TRUNCATED_LENGTH` fail-fast error codes!). When `genai_client_fn` IS injected (test hook), omit hardcoded `temperature: 0.4`, pass `timeout_sec=None`, and filter `part.thought == True` via fixed `_extract_text_from_genai_response()`. |
| `L573-930` | `compile_website_custom_scene_submission()`: accepts `voice_references`/`voices` (`L628-629`), auto-locks `dialogue_mode` from `voice_refs` (`L790-797`), hardcodes `compiler_backend="gemini"` (`L824`) and `timeout_sec=min(HARD_COMPILE_TIMEOUT_SEC, ...)` (`L825`), writes `voices: bound_voices` (`L895`) | 1) Immediately call `assert_pure_native_video_audio(...)` on `submission` (`voice_mode`, `voice_swap`, `voice_references`, `voice_refs`, `voices`, `dialogue_track`, scenario texts) -> fail fast `HTTP 400 RETIRED_VOICE_MODE`.<br>2) Remove all `voice_refs` extraction/auto-lock; pass `voice_references=()` and `voice_mode="native"` to `compile_single_custom_clip()`.<br>3) Resolve `compiler_backend` cleanly (supporting `compiler_backend` param / `PLATODOOM_WEB_COMPILER_BACKEND` / config / `"gemini"` fallback when `genai_client_fn` is passed, or unified `llm_providers` provider + `thinking` + `cancel_token` + `transport_fn` + `subprocess_fn`) with `timeout_sec=None`.<br>4) Preserve per-clip `clip_obj["realism_lora_active"]` (`resolve_clip_realism_lora_active`: `True` on photorealistic `realism_30step` silent clip, `False` on talking `dialogue_allowed`/`<d>` clip while keeping episode `render_profile == "realism_30step"` intact and zero `r34l1sm` on talking clips!) and record real provider telemetry (`provider_id`, `model_id`, `thinking_applied`, `realism_lora_active`) in `compiler_telemetry`. |
| `L932-1142` | `compile_website_swap_submission()`: hardcodes `"backend": "gemini"` (`L1076`), clamps `timeout_sec=min(HARD_COMPILE_TIMEOUT_SEC, ...)` (`L1082`), lacks `assert_pure_native_video_audio` check | Call `assert_pure_native_video_audio(...)` on submission; wire unified `compiler_backend` / `thinking` / `cancel_token` / `transport_fn` / `subprocess_fn` with `timeout_sec=None`; preserve `genai_client_fn` compatibility and real backend telemetry. |
| `L1149-1475` | `_acquire_nonblocking_compile_lock`, `_release_compile_lock`, `_bridge_raw_submissions_to_pending_queue`, `sweep_pending_compile_jobs` (clamps `timeout_per_job_sec` to `HARD_COMPILE_TIMEOUT_SEC` at `L1268,1366,1376`) | Remove `HARD_COMPILE_TIMEOUT_SEC` clamping (`timeout_per_job_sec: Optional[float] = None`). Keep `_acquire_nonblocking_compile_lock` / `_release_compile_lock` / `_bridge_raw_submissions_to_pending_queue` reusable by `web_api.py`'s single-owner background compile pool & startup orphan reconciliation! Scrub all secrets via `llm_providers.scrub_secrets_text` before persisting any GCS diagnostic. Keep `sweep_pending_compile_jobs` callable ONLY as an internal/compatibility helper (never invoked by `batch_orchestrator.py`), or have `web_api.py` invoke a clean single-job compile runner + orphan scan using these exact flock primitives. |

### 5.2 `platodoom/web_api.py` (4,098 lines)

| Line(s) | Current Defect / Gap | Required Part 7 Change |
|---|---|---|
| `L23-26`, `L81-87`, `L525` | Imports `HARD_COMPILE_TIMEOUT_SEC` (`L82`) and sets `"compile_timeout_sec": HARD_COMPILE_TIMEOUT_SEC` (`L525`); docstring mentions `0..3 voice <= 15.0s, <= 12 combined` | Remove `HARD_COMPILE_TIMEOUT_SEC` import and `"compile_timeout_sec"` config key completely (B-08). Update docstring to pure native audio + async `HTTP 202` compilation. |
| `L142-160`, `L1379-1394` | `_redact_secrets` only scrubs `AIza*` and `ya29.*`; `_known_secrets()` only checks Gemini keys! | Upgrade `_redact_secrets()` and `_known_secrets()` to compose `platodoom.llm_providers.scrub_secrets_text()` and `collect_configured_secrets(env=self._env)` so ALL provider keys (`hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `) are scrubbed from every error, log, and GCS record (§3.6.1, EC-08). |
| `L1294-1378` (`WebApiService.__init__`) + `L3200-3209` (`server_close`) | No background compile `ThreadPoolExecutor`, no active compile `CancellationToken` registry, no startup orphan reconciliation or watchdog, no `WebApiService.close()` | Add bounded background compile `ThreadPoolExecutor` (`max_workers=4`, configurable), per-job `CancellationToken` map, lock dir (`resolve_platodoom_home(env) / "locks"`), `reconcile_pending_compile_jobs()` method (scans GCS `PENDING_COMPILE` + bridges raw `submissions/` -> dispatches unlocked jobs onto background pool), optional background watchdog thread (stoppable via `threading.Event`), startup orphan reconciliation trigger on `WebApiHTTPServer` / `WebApiService` startup (safe default: run in non-blocking background thread when `gcs` is configured and `reconcile_on_startup=True`, plus synchronous `wait_for_pending_compiles(timeout=...)` / `reconcile_pending_compile_jobs()` helpers for deterministic testing), and clean `service.close()` called from `WebApiHTTPServer.server_close()` to cancel/join workers cleanly! |
| `L1441-1474` (`get_health`) | Reports only `gemini_configured` | Keep `gemini_configured` (backward compatibility) AND add `compiler_configured` / `compiler_backend` reflecting unified `llm_providers` resolution (`_resolve_web_compiler_backend_and_ready()`). |
| `L1805-1895` (`get_library`) | Fetches `include_voices=True` (`L1819`) and populates `voices` list (`L1855-1858`, `L1890`) | Set `include_voices=False` and return `"voices": []` (zero video voice refs offered to website clients; saves an unnecessary GCS `refs/voices/` list call). Keep `styles`, `visual_style_presets`, `render_profiles`, `frame_options`, `frame_roles`, `retention_modes` intact. |
| `L2195-2433` (`_normalize_scene_submission_payload`) | Parses `voice_refs`/`voice_references`/`voices` (`L2249-2270`), validates `INVALID_RETENTION_MODE` on voice refs, auto-locks `dialogue_mode` from `voice_refs` (`L2385-2391`), populates `"voice_references": voice_refs` (`L2418`) | 1) Immediately call `assert_pure_native_video_audio(voice_mode=payload.get("voice_mode"), voice_swap=payload.get("voice_swap"), voice_references=payload.get("voice_references"), voice_refs=payload.get("voice_refs"), voices=payload.get("voices"), dialogue_track=payload.get("dialogue_track"), prompt_texts=(scenario_raw,))` -> raise `WebApiValidationError("RETIRED_VOICE_MODE", ..., status_code=400)`.<br>2) Call `validate_clip_reference_caps(visual_refs, ())`.<br>3) Resolve `dialogue_mode` strictly from `payload.get("dialogue_mode")` (default `"non_verbal_only"`), zero voice-ref auto-lock.<br>4) Set `"voice_mode": "native"`, `"voice_references": []`, and compute/record preview `realism_lora_active` via `resolve_clip_realism_lora_active(...)` while keeping episode `render_profile` = `realism_30step` for photorealistic talking clips (EC-17). |
| `L2654-2777` (`_normalize_swap_submission_payload`) | Does not reject legacy voice fields on swap payloads | Add `assert_pure_native_video_audio(...)` guard so any retired voice fields fail fast with `HTTP 400 RETIRED_VOICE_MODE`. |
| `L2435-2652` (`submit_custom_scene`) & `L2778-2984` (`submit_character_swap`) | Synchronous inline compilation (`L2564`, `L2904`) with `timeout_sec=45.0`; returns `HTTP 200` only after LLM finishes! Only checks `resolve_compiler_gemini_api_key` upfront (`L2447`, `L2790`). | **Convert BOTH to immediate Single-Owner Async `HTTP 202 Accepted` (`<= 2.0 s` p95):**<br>1) Keep fail-fast pre-flight validation + upfront compiler credential check (`503 GEMINI_API_KEY_MISSING` when backend resolves to `gemini` with no key, or `503 NO_LLM_COMPILER_CONFIGURED` when unified provider has no configured backend/key — zero SQLite/GCS writes!).<br>2) Reserve SQLite quota, stage `metadata.json` (`status: "pending_compile"`), enqueue GCS `PENDING_COMPILE` job (refunding quota on pre-enqueue GCS failure), call `finalize_reserved_job(..., status="PENDING_COMPILE")`.<br>3) Persist non-secret quota refund coordinates in internal tracking + submission recovery metadata (stripped before manifest publish) so even post-crash startup reconciliation can refund quota on fatal provider error.<br>4) Submit `_compile_pending_job_worker(...)` onto `self._compile_executor` and immediately return `http_status = 202`, `state = "PENDING_COMPILE"`, `status_label = "Preparing Prompt"`, `batch_job_id`, `episode_id`, `date`, `gcs_prefix`, `metadata_path`, `creator_handle`, `creator_user_id`, `quota_remaining`, `job`.<br>5) Inside `_compile_pending_job_worker`: acquire per-job non-blocking `fcntl.flock`, compile with `timeout_sec=None`, on success CAS `PENDING_COMPILE -> QUEUED` + update SQLite & `metadata.json` + call `_dispatch_ondemand_orchestrator(qkind)`. On fatal server/provider error (`FatalGeminiAuthOrBillingError`, `LLMProviderError`, `FilmsError` >= 500 or provider failure, unexpected server exception): mark GCS `FAILED` (redacted via `scrub_secrets_text`), update `metadata.json` (`"failed"`) and SQLite (`"FAILED"`), and **atomically refund visitor SQLite quota (at-most-once)**! On 4xx `FilmsValidationError`: mark GCS/metadata/SQLite `FAILED` (redacted). |
| `L3214` (`WebApiHTTPHandler.setup`) | `self.connection.settimeout(60.0)` | Non-LLM HTTP socket timeout (for up to 250 MiB video uploads) — NOT an LLM compile timeout; leave intact and document clearly. |
| `L3874-3890` (`do_POST` submit routes) | Reads `http_status = int(res.pop("http_status", 200))` | Already passes through `http_status = 202` cleanly for `/api/web/submit/scene`, `/api/submissions/scene`, and `/api/web/submit/swap`! |

### 5.3 `web/js/api-client.js` (500 lines)

| Line(s) | Current Defect / Gap | Required Part 7 Change |
|---|---|---|
| `L13` | JSDoc lists `voice_refs` in `/api/web/submit/scene` | Remove `voice_refs` from JSDoc; note `HTTP 202` async response. |
| `L220-300` (`submitCustomScene`) | Accepts `voice_refs`, builds `cleanVoices`, sends `voice_refs: cleanVoices` in POST body, uses `timeoutMs: 50000` (legacy 50s compile timeout, B-08) | Remove `voice_refs` parameter, `cleanVoices`, and `payload.voice_refs` completely! Replace `timeoutMs: 50000` with short non-LLM HTTP submit timeout (e.g. `15000` ms) since server returns `HTTP 202` immediately in `<= 2.0 s`. |
| `L303-328` (`submitCharacterSwap`) | Uses `timeoutMs: 50000` (legacy 50s compile timeout, B-08) | Replace `timeoutMs: 50000` with `15000` ms (non-LLM immediate `HTTP 202` submit). |
| `L330-334` (`pollJobStatus`) | Polls `GET /api/web/jobs/<batchJobId>` with `timeoutMs: 10000` | Retain; already compatible with `HTTP 200` status responses across `PENDING_COMPILE -> QUEUED -> CLAIMED -> RENDERING -> COMPLETED | FAILED`. |

### 5.4 `web/js/create-deck.js` (2,376 lines)

| Line(s) | Current Defect / Gap | Required Part 7 Change |
|---|---|---|
| `L6`, `L181`, `L190`, `L195`, `L516` | Docstring, `library.voices`, `sceneTab` `'voices'`, `sceneDraft.voiceRefs`, `_applyLibraryResponse` `voices` | Remove all `voices` / `voiceRefs` state and references (pure native MiniMax-H3 audio only). |
| `L555-571`, `L599`, `L620-653`, `L915`, `L991` | `_isDialogueLockedByVoice()`, `_voiceTotalSec()`, `maxCombinedRefs`, `_toggleVoiceRef()`, `voice_refs` in `_canSubmit()` and `submitCustomScene(...)` | Delete `_isDialogueLockedByVoice()`, `_voiceTotalSec()`, `_toggleVoiceRef()`. Enforce `1..9` visual refs only (`maxVisualRefs = 9`). Simplify `_effectiveDialogueMode()` to `this.sceneDraft.dialogueEnabled ? 'dialogue_allowed' : 'non_verbal_only'`. Omit `voice_refs` from `submitCustomScene(...)`. |
| `L1057-1116` (`_enterJobTelemetry`, `_schedulePoll`) | Defaults `state` to `'QUEUED'`, starts polling at `4000 ms`, shows `'JOB SUBMITTED TO FIFO QUEUE'` even when still `PENDING_COMPILE`, does not refresh quota on terminal `FAILED` | Default `state: res.state || 'PENDING_COMPILE'`, `status_label: res.status_label || 'Preparing Prompt'`. Toast `'PREPARING PROMPT...'` when `state === 'PENDING_COMPILE'` (or `'JOB SUBMITTED TO FIFO QUEUE'` when `QUEUED`). Use snappy poll cadence while `PENDING_COMPILE` (e.g. `1500 ms` initial, backing off up to `4000 ms` while `PENDING_COMPILE` and up to `12000 ms` once `QUEUED`/`RENDERING`). On terminal `COMPLETED` or `FAILED`, invoke `this.onAuthRefresh()` so refunded/updated quota immediately updates in the banner and profile! |
| `L1128-1155` (`_renderQueueCard`) | Stage 0 hardcodes `'PREPARING PROMPT (GEMINI API)'` | Update stage 0 label to provider-agnostic `'PREPARING PROMPT'` (truthful 4-stage lifecycle: `PENDING_COMPILE` -> `QUEUED` -> `BOOTING / RENDERING` -> `LIVE IN FEED!`). Render `job.error.message` cleanly on `FAILED`. |
| `L1234-1241`, `L2110-2114` | LCD cap strip shows `VOICES [0/3]` | Replace with `VISUAL [00/09]`, `NATIVE AUDIO` (or `AUDIO: DIALOGUE` / `AUDIO: SFX ONLY`), and `${sceneProfileShort} · ${numFrames}F` (both in `render()` and live input handler at `L2110`). |
| `L1499-1589` (`_renderSceneProductionControlsHtml`) | Dialogue toggle checks `voiceLocked`, adds `.is-voice-locked`, disables button with `DIALOGUE: ON (VOICE LOCKED)` | Clean interactive `DIALOGUE: ON` / `DIALOGUE: OFF` switch with zero voice-lock disabling. When `renderProfile === 'realism_30step'` and `dialogueEnabled === true` (not stylized), update `#create-realism-lock-hint` cleanly (e.g. `'TALKING CLIP: REALISM LORA AUTO-BYPASSED'`) so users see truthful per-clip EC-17 behavior without locking out `realism_30step`! |
| `L1653`, `L1722-1746`, `L1785` | Selected voice chips (`MIC:...`), `{ id: 'voices', label: 'VOICES' }` picker tab | Remove `voiceChipsHtml` and the `VOICES` tab completely (leaving 5 tabs: `PEOPLE`, `ITEMS`, `SETS`, `STYLES`, `MUSIC`). |
| `L1901-1903`, `L1966-2015`, `L2263-2264`, `L2284-2306` | `visualAtCap` includes `voiceRefs.length`; audio tray renders `voices` & `pick-voice`; `remove-chip` handles `voice`; `audition-audio` scans `library.voices` | Simplify `visualAtCap` to `visualRefs.length >= 9`; simplify audio tray to `music` only; remove `pick-voice`, `voice` chip removal, and `library.voices` audition lookup. |

### 5.5 `web/css/create.css` (1,413 lines) & `web/index.html` (201 lines)
- **`web/css/create.css`:** Remove dead `.prod-toggle-btn.is-voice-locked` (`L830-835`) and `.prod-toggle-btn.is-voice-locked .prod-toggle-led` (`L850-853`). Verify 5-tab `.picker-tabs` layout fits cleanly with zero overflow.
- **`web/index.html`:** Verified clean of any `voice_refs` / `voices` markup; audit meta/comments only if needed (likely zero edits required).

### 5.6 Upstream Callers Outside Part 7 That Depend on `gemini_compiler.py` (Contract Preservation Checklist)
1. `platodoom/episode_compiler.py:288-299`: calls `invoke_gemini_structured_json(system_prompt=..., user_prompt=..., response_schema=..., timeout_sec=None, config=..., env=..., genai_client_fn=...)` -> MUST remain signature-compatible and return `(dict, float_elapsed_ms)`.
2. `platodoom/character_swap.py:1373-1384`: calls `invoke_gemini_structured_json(system_prompt=..., user_prompt=..., response_schema=..., timeout_sec=None, config=..., env=..., genai_client_fn=...)` -> MUST remain signature-compatible.
3. `platodoom/image_prompt_compiler.py:475-484,1276-1279,1359-1365`: imports `GEMINI_REST_API_BASE`, `_extract_text_from_genai_response`, `_sanitize_schema_for_legacy_genai`, `resolve_compiler_gemini_api_key`, `resolve_compiler_model_id` -> ALL 5 MUST remain exported with compatible signatures!
4. `server/app.py:23-69`: re-exports `WebApiService`, `WebApiHTTPServer`, `WebApiHTTPHandler`, `WebOrthoPreviewStore`, `create_web_api_server`, `resolve_web_api_config`, `run_web_api_cli`, etc. -> ALL MUST remain exported!

### 5.7 Test Suite Audit (Legacy Assertions Impacted by Part 7)
1. **`tests/test_web_api.py`** (Part 7 update target):
   - `L755, L766`: `voice_refs` rejection tests -> assert `400` with `error == "RETIRED_VOICE_MODE"` (also test single `voice_refs: [v_ref]` fails `RETIRED_VOICE_MODE`!).
   - `L797-799`: `POST /api/web/submit/scene` -> update from `200 QUEUED` to `202 PENDING_COMPILE` + poll `/api/web/jobs/<jid>` until `QUEUED`!
   - `L909-911`: `POST /api/web/submit/swap` -> update from `200 QUEUED` to `202 PENDING_COMPILE` + poll `/api/web/jobs/<jid>` until `QUEUED`!
   - `L915-932`: update transient/fatal background compile verification to poll job state cleanly.
2. **`tests/test_fs035_social_full_parity.py`** (Part 7 update target):
   - `L464`: `voice_refs` with `retention_mode` -> now fails fast `400 RETIRED_VOICE_MODE` (not `INVALID_RETENTION_MODE`).
   - `L532-565`: remove `voice_refs: [voice_ref]`, pass `dialogue_mode: "dialogue_allowed"` directly for pure native audio; expect `202 PENDING_COMPILE` -> poll to `QUEUED`.
   - `L577-591`: `POST /api/web/submit/swap` -> expect `202 PENDING_COMPILE` -> poll to `QUEUED`.
   - `L595-607`: upfront missing key check -> keep `503 GEMINI_API_KEY_MISSING` (0 GCS writes). **Note:** Because `env = {**os.environ, ...}` in `L129` only pops Gemini keys, be careful that host `agy` on `PATH` or host `HF_TOKEN` doesn't accidentally prevent `GEMINI_API_KEY_MISSING` when website backend defaults to `"gemini"`!
   - `L611-637`: upstream `FatalGeminiAuthOrBillingError` now runs asynchronously in `web_api.py`'s background compile pool -> submit returns `202`, background compile transitions job to `FAILED` with `[REDACTED]` diagnostic (zero raw secret leakage) and refunds visitor quota!
   - `L639-665`: verify startup orphan reconciliation (`web_api.py` single-owner recovery) instead of external cron sweep.
3. **Other Legacy Tests Touching `/api/web/submit/{scene,swap}` (Documented for Downstream Awareness):**
   - `tests/test_fs039_part2_auth_quotas_and_attribution.py` (`L584, 644, 654, 672, 857, 875, 889, 1451, 1481, 1502`): expects synchronous `200` on `/api/web/submit/{scene,swap}` and checks `j["status"] == "QUEUED"` immediately after submit.
   - `tests/test_fs036_long_clips_keyframes_chaining.py` (`L980-981`): expects synchronous `200` + `QUEUED` on `/api/web/submit/scene` and `/api/submissions/scene`.
   - `tests/test_batch_storage_and_compiler.py` (`L57, 706, 752`): imports `sweep_pending_compile_jobs` directly (so keeping `sweep_pending_compile_jobs` exported in `gemini_compiler.py` without `HARD_COMPILE_TIMEOUT_SEC` preserves backward compatibility while `batch_orchestrator.py` no longer calls it).
   - `tests/test_fs033_wipe_and_metadata.py` (`L1044-1135`): calls `_normalize_scene_submission_payload`, `_normalize_swap_submission_payload`, `compile_website_custom_scene_submission`, `compile_website_swap_submission` directly (compatible as long as metadata propagation and `genai_client_fn` hook signatures are preserved).
4. **New Part 7 Dedicated Verification Suite (`tests/test_fs050_part7_web_api_async_compiler_and_ui.py`):**
   Must verify end-to-end against live loopback HTTP servers (`WebApiHTTPServer` + local GCS HTTP server + static HTTP server for `web/`) and live headless Playwright Chromium (`/opt/anaconda3/bin/python`):
   - `gemini_compiler.py`: `_extract_text_from_genai_response` excludes `part.thought == True` (both REST dict and SDK object), omits hardcoded `temperature: 0.4` when thinking is active, removes `HARD_COMPILE_TIMEOUT_SEC`, routes production calls via `llm_providers.invoke_llm_structured_json` (verifying Gemini 2.5 `thinkingBudget`, Gemini 3+ `thinkingLevel`, HF Router/unified provider wiring, `UNSUPPORTED_THINKING_EFFORT`, `THINKING_PARAM_REJECTED_BY_PROVIDER`, `COMPLETION_TRUNCATED_LENGTH`).
   - Pure Native Audio & Per-Clip `realism_lora_active`: rejects `voice_refs`/`voice_references`/`voices`/`voice_mode`/`voice_swap`/`dialogue_track`/`<Audio 1>` with `HTTP 400 RETIRED_VOICE_MODE`; photorealistic `realism_30step` silent clip compiles with `realism_lora_active: True` (`r34l1sm` present), talking clip (`dialogue_mode: "dialogue_allowed"`) compiles with `realism_lora_active: False` (zero `r34l1sm`, episode `render_profile` stays `realism_30step`).
   - Single-Owner Async `HTTP 202` Web Compilation: `POST /api/web/submit/scene`, `/api/submissions/scene`, and `/api/web/submit/swap` return `HTTP 202 Accepted` in `<= 2.0 s` (`PENDING_COMPILE`), background pool compiles to `QUEUED` and triggers `trigger_ondemand_orchestrator`; fatal provider auth/billing errors mark `FAILED` with redacted diagnostics and atomically refund SQLite quota; simulated crash/restart triggers `web_api.py` startup orphan reconciliation with per-job `fcntl.flock` (zero double-compile, zero `sweep_pending_compile_jobs` in `batch_orchestrator.py`).
   - Live Playwright Browser Verification (`web/index.html` + `web/js/`): zero `VOICES` tab, zero `voice_refs` in outbound POST body, `NATIVE AUDIO` / clean `DIALOGUE: ON/OFF` toggle, `HTTP 202` submit transitions live Queue Telemetry card `PREPARING PROMPT -> QUEUED -> COMPLETED` via real polling with zero console/page errors!
