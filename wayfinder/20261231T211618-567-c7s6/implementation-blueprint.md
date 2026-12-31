# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 7 Run `20261231T211618-567-c7s6`)

## FS-050 PART 7 OF 7 Governance, Public Website Single-Owner Async 202 Compilation, Gemini Thinking Fixes & Pure Native Audio Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{Public TikTok-Style Website}`, `{GCS Single Source of Truth}`). Zero secrets in static `web/` frontend; zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; preserve `9:16` default + blurred-background uncropped `16:9` playback, immediate Gemini ortho preview/retry, and hard `15.0 s` Character Swap upload cap.
- **STRICT PART 7 SCOPE ONLY (`platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/js/api-client.js`, `web/js/create-deck.js`, `web/index.html`, `web/css/create.css` & Part 7 pytest + Playwright verification suites):**
  1. **`platodoom/gemini_compiler.py` Thinking Fixes, Unified Provider Wiring & Pure Native Audio (§3.4, §3.5, §3.6.2-§3.6.3, B-04, B-06, B-08):**
     - Fix `_extract_text_from_genai_response()` (`L146-184`) so `part.thought == True` blocks are strictly excluded from visible JSON text, and omit hardcoded low `temperature: 0.4` whenever thinking is enabled.
     - Route compilation cleanly through Part 1 `platodoom/llm_providers.py`, deleting all legacy `20s`–`75s` compile timeouts.
     - Remove all `voice_references`/`voice_refs`/`voices`/`<Audio N>`/`voice_swap`/`precision_override` support (fail fast `RETIRED_VOICE_MODE`), and enforce per-clip Realism LoRA (`r34l1sm`) OFF on talking clips.
  2. **Single-Owner Async `HTTP 202 Accepted` Compilation & Orphan Recovery in `platodoom/web_api.py` (§3.4, §3.5, §3.6.3, B-03, B-08, EC-14, EC-17, EC-19):**
     - Convert `POST /api/web/submit/scene`, `POST /api/submissions/scene`, and `POST /api/web/submit/swap` to validate -> reserve SQLite quota -> stage GCS `metadata.json` + durable `PENDING_COMPILE` job -> dispatch onto `web_api.py`'s background compile pool -> return **`HTTP 202 Accepted` immediately (`<= 2.0 s` p95)** for polling via `GET /api/web/jobs/<batch_job_id>`.
     - Delete all legacy compile timeouts (`HARD_COMPILE_TIMEOUT_SEC`, `compile_timeout_sec`, `60 s` socket waits).
     - On background compile success: atomically transition `PENDING_COMPILE -> QUEUED` (CAS), update SQLite/`metadata.json`, and invoke `trigger_ondemand_orchestrator`. On fatal provider/server `{errors}`: mark job `FAILED` with redacted diagnostics and atomically refund the visitor's SQLite render quota.
     - Implement startup orphan reconciliation (and lightweight internal watchdog) scanning GCS for stranded `PENDING_COMPILE` jobs after an unexpected crash/restart, acquiring per-job non-blocking `fcntl.flock` locks so compilation resumes cleanly with zero double-compiling.
     - Reject legacy `voice_mode` (`voice_swap`/`precision_override`/`legacy_timbre`), non-empty `voice_refs`/`voice_references`/`voices`, locked `dialogue_track`, or `<Audio N>` with `HTTP 400 RETIRED_VOICE_MODE`, and enforce per-clip `realism_lora_active` (OFF on talking clips).
  3. **Static Frontend `web/` `HTTP 202` Polling & Pure Native Audio Cleanup (§3.4, §3.6.3, B-03, B-08):**
     - Remove legacy compile timeout aborts in `web/js/api-client.js`; handle `HTTP 202 Accepted` and `PENDING_COMPILE` polling states smoothly via `GET /api/web/jobs/<batch_job_id>` in `web/js/create-deck.js`.
     - Remove all legacy `voice_refs` / `<Audio 1..3>` / `voice_swap` / `precision_override` UI pickers and request fields across `web/js/create-deck.js`, `web/js/api-client.js`, `web/index.html`, and `web/css/create.css` while preserving `1..9` visual refs and `15.0 s` Character Swap upload cap.
  - **STRICTLY OUT OF SCOPE FOR PART 7 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/batch_orchestrator.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/voice_studio.py`, `notebooks/*.ipynb`, `curation/`, `scripts/`, `bin/`, `package.json`, `.sandcastle/scan-plan-implement-fs050-part{1..6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `web/`, and Part 7 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Verify `node --check` on `web/js/api-client.js` and `web/js/create-deck.js` passes with `0` syntax errors; write and execute `tests/test_fs050_part7_web_async_compile_gemini_and_native_audio.py` verifying: (1) `gemini_compiler.py` excludes `part.thought == True` from visible JSON and omits `temperature: 0.4` on thinking; (2) `POST /api/web/submit/scene`, `/api/submissions/scene`, and `/api/web/submit/swap` return `HTTP 202 Accepted` in `<= 2.0 s` (`PENDING_COMPILE`) and transition asynchronously via `web_api.py` to `QUEUED` (even when compile takes longer than legacy 60s via fake-slow provider); (3) fatal provider error marks job `FAILED` with redacted diagnostics and atomically refunds SQLite visitor quota; (4) simulated `web_api.py` restart triggers startup orphan reconciliation with per-job non-blocking `fcntl.flock` (`0` duplicate compiles); (5) legacy `voice_refs`/`voice_swap`/`precision_override`/`<Audio 1>` payloads fail fast with `HTTP 400 RETIRED_VOICE_MODE`; (6) talking website clips enforce `realism_lora_active: false` (`0` `r34l1sm`); (7) real headless Playwright + `playwright` MCP inspection of `web/` confirms zero legacy voice-ref pickers, working `HTTP 202` + `PENDING_COMPILE` polling UI, and `0` console errors — and keep `tests/test_web_api.py` & `tests/test_fs035_social_full_parity.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T211618-567-c7s6/refined-specification.md`, `wayfinder/20261231T211618-567-c7s6/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T211618-567-c7s6/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-050 Part 7 System Architecture, Dataflow & Execution DAG (`architecture-planner`)

**Run ID:** `20261231T211618-567-c7s6`  
**Branch:** `agent/architecture-planner-20261231T211618-567-c7s6`  
**Scope:** FS-050 **Part 7 of 7** — `{Public TikTok-Style Website}` Single-Owner Async `HTTP 202` Compilation, Startup Orphan Reconciliation & Crash-Safe Quota Refunds, `platodoom/gemini_compiler.py` Thinking Fixes & Universal LLM Provider Wiring, 100% Pure Native MiniMax-H3 Audio (`RETIRED_VOICE_MODE`) & Per-Clip Realism LoRA (`realism_lora_active`), Static Frontend `web/` Polling & Cleanup, and Live Playwright Browser Verification.  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`.  
**Baseline State:** FS-050 Parts 1–6 are merged on `main` (`93e18f7`). `platodoom/batch_orchestrator.py` has **already removed** `sweep_pending_compile_jobs` and `compile_timeout_sec` (Part 4), so `platodoom/web_api.py` MUST become the sole owner of website compilation and `PENDING_COMPILE` orphan recovery.

---

## 1. Strict Part 7 File & Ownership Boundaries

Stage 3 executes with a single owner (`architecture-implementer`) in one worktree. Zero files outside the editable boundary below may be modified.

| Category | Exact Paths | Ownership / Contract |
|---|---|---|
| **Editable Runtime Modules (6 files)** | `platodoom/gemini_compiler.py`<br>`platodoom/web_api.py`<br>`web/js/api-client.js`<br>`web/js/create-deck.js`<br>`web/css/create.css`<br>`web/index.html` _(audit-only; already clean of legacy voice UI)_ | Sole Part 7 production scope. Zero secrets in `web/`; `node --check` 0 syntax errors; `py_compile` 0 syntax errors. |
| **Editable Part 7 Test Suites (3 files)** | `tests/test_web_api.py` _(update legacy sync `200` + `voice_refs` assertions)_<br>`tests/test_fs035_social_full_parity.py` _(update legacy sync `200`, `voice_refs`, fatal auth async & single-owner recovery assertions)_<br>`tests/test_fs050_part7_web_async_compile_gemini_and_native_audio.py` _(new comprehensive Part 7 E2E + live Playwright suite)_ | Verified via `pytest` + `/opt/anaconda3/bin/python` Playwright + Stage 3 `playwright` MCP live browser check. |
| **Strictly Read-Only / Out-of-Scope** | `platodoom/llm_providers.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/character_swap.py`, `platodoom/image_prompt_compiler.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/social_auth.py`, `platodoom/films.py`, `platodoom/config.py`, `platodoom/gcs_storage.py`, `platodoom/person_ortho.py`, `platodoom/prompt_loader.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/voice_studio.py`, `notebooks/*.ipynb`, `curation/`, `scripts/`, `bin/`, `package.json`, `server/app.py`, `web/config.js`, `web/js/app.js`, `web/js/profile-view.js` | **DO NOT EDIT.** Part 7 integrates directly with their exported functions and preserves every upstream/downstream import contract (see §5.1). |

---

## 2. System Architecture, Dataflow & First-Principles Engineering

### 2.1 End-to-End Target Dataflow (Single-Owner Async `HTTP 202`)

```mermaid
flowchart TD
    B["Browser: web/js/create-deck.js + api-client.js\n(0 voice tabs/state, 1..9 visual refs,\nno 50s compile timeout, 15s swap cap)"]
    POST["POST /api/web/submit/scene | /api/submissions/scene | /api/web/submit/swap\n(platodoom/web_api.py)"]
    VAL["1. Fail-Fast Pre-Flight Validation (0 SQLite/GCS writes)\n- assert_pure_native_video_audio() -> 400 RETIRED_VOICE_MODE\n- validate_clip_reference_caps(visual, ()) -> 1..9 visual, 0 voice\n- frame roles, visual_style, 3-way profile, metadata\n- resolve_website_compiler_spec() -> 503 if unconfigured"]
    QUOTA["2. Private SQLite WAL (0o600 social_auth.db)\n- _reconcile_user_active_jobs(uid)\n- reserve_render_quota() [BEGIN IMMEDIATE]"]
    STAGE["3. GCS Staging ({GCS Single Source of Truth})\n- write_social_metadata_json(status='pending_compile')\n- enqueue_website_submission_job(state='PENDING_COMPILE')\n(auto-refund quota on pre-enqueue GCS error)"]
    FIN["4. SQLite finalize_reserved_job(status='PENDING_COMPILE')\n+ Record in-memory QuotaReservation"]
    DISP["5. Dispatch onto WebApiService._compile_executor\n+ Return HTTP 202 Accepted IMMEDIATELY (<= 2.0s p95)\n  from enq['job'] snapshot (0 redundant GCS reads!)"]
    POLL["Browser Polls GET /api/web/jobs/<batch_job_id>\n(1.5s->3s cadence in PENDING_COMPILE; 4s->12s after)\nRefreshes auth/quota on terminal COMPLETED | FAILED"]

    BOOT["WebApiHTTPServer Startup + Periodic Watchdog (30s)\nreconcile_pending_compile_jobs()\n- _bridge_raw_submissions_to_pending_queue()\n- _list_and_partition_summaries(queue_scope='all')\n- Dispatch stranded PENDING_COMPILE jobs"]

    LOCK["Background Compile Worker (web_api.py SOLE owner)\n1. In-process dedup (_active_compile_futures)\n2. Per-job non-blocking fcntl.flock(compile_<jid>.lock)\n3. Live GCS get_json() re-check (state == PENDING_COMPILE)"]
    COMP["Compile via gemini_compiler.py -> llm_providers.py\n- 0 arbitrary wall-clock timeout (connect<=10s, read=None)\n- CancellationToken wired for clean server shutdown\n- part.thought==True excluded; temperature omitted on thinking\n- Per-clip realism_lora_active (OFF on talking clips)"]
    OK["Success Path:\n1. CAS PENDING_COMPILE -> QUEUED (transition_compiled_job_to_queued)\n2. SQLite update_user_job_status(QUEUED)\n3. metadata.json status='queued'\n4. trigger_ondemand_orchestrator(qkind) (<=2s non-blocking)"]
    SHUT["Server Shutdown Cancel:\nLeave GCS PENDING_COMPILE + release flock\n(0 quota refund -> recovered on next boot)"]
    ERR["Fatal Provider / Server Error:\n1. scrub_secrets_text() across ALL provider keys\n2. fail_or_requeue_batch_job(retryable=False -> FAILED)\n3. metadata.json status='failed'\n4. At-most-once atomic SQLite quota refund\n   (in-memory reservation OR crash-recovered from private social_auth.db)\n5. SQLite update_user_job_status(FAILED)"]
    VALERR["4xx Structural Validation Error:\n1. scrub_secrets_text()\n2. GCS FAILED + metadata.json 'failed' + SQLite FAILED\n(no bad-input quota refund)"]

    B --> POST --> VAL --> QUOTA --> STAGE --> FIN --> DISP
    DISP -->|HTTP 202 PENDING_COMPILE| B
    B <--> POLL
    DISP -->|async ThreadPoolExecutor| LOCK
    BOOT -->|orphan recovery| LOCK
    LOCK --> COMP
    COMP -->|valid manifest| OK
    COMP -->|shutdown cancel| SHUT
    COMP -->|FatalAuth / LLMProviderError / 5xx / Exc| ERR
    COMP -->|FilmsValidationError 4xx| VALERR
```

### 2.2 First-Principles Modeling & Critical Root-Cause Traps Eliminated

Every architectural constraint below is grounded in live codebase physics and prevents subtle production bugs:

1. **Hot-Path Latency Budget (`POST /api/web/submit/{scene,swap}` `<= 2.0 s` p95) & Race-Free `HTTP 202` Snapshot:**
   - **Trap eliminated:** Legacy `web_api.py:2640,2991` called `self.get_job_status(batch_job_id)` right before returning. That performed 3–4 extra GCS HTTP roundtrips (`resolve_batch_job_location` + `list_batch_queue_jobs` across multiple prefixes) AND introduced a race condition where a fast background compile worker could transition `PENDING_COMPILE -> QUEUED` *before* `POST` serialized its response!
   - **Solution:** Construct the `HTTP 202` JSON payload deterministically from the freshly written `enq["job"]` record (`_build_pending_compile_response(...)`) **before** dispatching the future to `_compile_executor` (or from an immutable copy of `enq["job"]`). Total hot-path GCS I/O is strictly `2` sequential puts (`metadata.json` + queue job) plus `2` local SQLite WAL commits (`< 5 ms` local; `~150–400 ms` WAN p95, `5x–10x` faster than the `2.0 s` budget), and `POST` ALWAYS returns deterministic `HTTP 202`, `state: "PENDING_COMPILE"`, `status_label: "Preparing Prompt"`.

2. **Public GCS Bucket Privacy Invariant & Crash-Safe Quota Refunds (Zero Edits to `social_auth.py`):**
   - **Trap eliminated:** `platodoomsocial/queue/<batch_job_id>.json` resides in a **public-read GCS bucket** (`allUsers: objectViewer`). Storing visitor IP addresses or `anon_render:<ip_key>` inside GCS `submission_payload` to aid crash recovery would leak visitor IPs publicly!
   - **Solution:** Never write visitor IPs or `bucket_key` into GCS. `platodoom/social_auth.py:2324-2355` (`finalize_reserved_job`) ALREADY persists `(batch_job_id, user_id, ip_key, status)` in private `0o600` `~/.platodoom/social_auth.db` (`user_jobs` table), alongside `rate_limits (bucket_key, count, window_start_epoch, window_sec)`.
   - During normal operation, `WebApiService` keeps `self._pending_quota_reservations[batch_job_id]` in memory (with `provisional_job_id=None` post-finalization). After a process crash/restart, when startup orphan reconciliation runs a recovered job and hits a fatal provider error, `_refund_quota_for_failed_job_once(batch_job_id)` queries private `self.auth_store._read_conn()` (`user_jobs` + `rate_limits`) to reconstruct the exact `QuotaReservation` and calls `self.auth_store.refund_render_quota(reservation)`.
   - **At-Most-Once Idempotency:** Under `self._compile_state_lock`, verify `batch_job_id not in self._refunded_job_ids`, verify SQLite `user_jobs.status` is NOT already terminal (`FAILED` / `CANCELLED`), atomically update `user_jobs.status = "FAILED"` and call `refund_render_quota(reservation)`, then record `batch_job_id` in `_refunded_job_ids`. Even across repeated restarts, quota can NEVER be double-refunded.

3. **Zero Double-Compiling via Two-Tier Locking (In-Process Dedup + POSIX `fcntl.flock`):**
   - On macOS/Linux, `fcntl.flock(LOCK_EX | LOCK_NB)` is bound to the **open file description**, so two `os.open()` calls contend even within the same process (unlike `fcntl.lockf`).
   - Combining an in-process `_active_compile_futures` registry (preventing redundant thread-pool dispatch on watchdog ticks) with per-job non-blocking `_acquire_nonblocking_compile_lock(lock_dir, batch_job_id)` (`~/.platodoom/locks/compile_<safe_jid>.lock`, `0o600`) AND a post-lock live GCS `self.gcs.get_json(job_path, default=None)` check (bypassing any stale in-memory job cache) guarantees **strictly <= 1 compile execution** across submit, startup reconciliation, watchdog ticks, and overlapping restarts.

4. **Server Shutdown vs. Operator Cancellation vs. Fatal Provider Failure:**
   - **Server shutdown (`service.close()`):** Sets `self._shutdown_event`, invokes `token.cancel("web_api_shutdown")` on all active `CancellationToken`s (immediately aborting open LLM HTTP sockets with zero hanging threads), joins the watchdog thread, and calls `_compile_executor.shutdown(wait=True, cancel_futures=True)`. Workers observing `self._shutdown_event.is_set()` exit cleanly **leaving the GCS job in `PENDING_COMPILE`** with zero `FAILED` write and zero quota refund so the restarted `web_api.py` automatically recovers and compiles it via startup orphan reconciliation.
   - **Operator cancellation (`JobCancelledError`):** Updates SQLite `user_jobs.status = "CANCELLED"` and exits cleanly.
   - **Fatal provider / server error (`FatalGeminiAuthOrBillingError`, `LLMProviderError`, non-4xx `FilmsError`, unexpected `Exception`):** Zero retry loops on fatal auth/thinking/truncation errors; scrubs ALL configured provider secrets via `llm_providers.scrub_secrets_text()`; marks GCS job `FAILED` (`fail_or_requeue_batch_job(..., retryable=False)`), updates `metadata.json` (`status: "failed"`), updates SQLite `user_jobs` (`status: "FAILED"`), and **atomically refunds visitor SQLite quota** (`_refund_quota_for_failed_job_once`).
   - **Client 4xx structural validation error (`FilmsValidationError` or 4xx `FilmsError`):** Scrubs secrets, marks GCS job `FAILED`, `metadata.json` `status: "failed"`, SQLite `user_jobs` `status: "FAILED"` (does not refund quota for client-invalid payloads).

5. **Zero Arbitrary Compile Timeouts & Bounded Host Concurrency (`8.0 GiB` Mac):**
   - Delete `HARD_COMPILE_TIMEOUT_SEC` (`45.0`) from `platodoom/gemini_compiler.py`, delete `"compile_timeout_sec"` from `platodoom/web_api.py`, and remove `timeoutMs: 50000` from `web/js/api-client.js` (replacing with `15000 ms` non-LLM HTTP 202 ack timeout).
   - Inside `llm_providers.invoke_llm_structured_json()`, TCP/TLS connect stays bounded (`10.0 s`) while LLM generation read timeout is `None` (unbounded) paired with active `CancellationToken` abort — supporting `> 60 s` / `> 100 s` deep `"high"` / `"xhigh"` reasoning compiles with zero Cloudflare `524` or socket-cutoff failures.
   - `WebApiService._compile_executor` defaults to `max_workers=4` (clamped `1..8` via `PLATODOOM_WEB_COMPILE_WORKERS`), aligned with `llm_providers.DEFAULT_LANE1_API_CONCURRENCY = 4` so the `8.0 GiB` SSH Server Mac never thrashes RAM.
   - Retain short non-LLM operational timeouts: `WebApiHTTPHandler.setup()` socket timeout `60.0 s` (for up to `250 MiB` swap video uploads), `api-client.js` `uploadOrthoPreview` (`48000 ms`), `uploadSwapVideo` (`90000 ms`), `pollJobStatus` (`10000 ms`), and `checkHealth` (`3500 ms`).

6. **Universal Website LLM Backend Resolution Without Breaking Headless Server Semantics or Existing Tests:**
   - Dedicated helper `resolve_website_compiler_spec(...)` in `platodoom/gemini_compiler.py` (shared by `web_api.py` and `gemini_compiler.py`):
     1. **Explicit override** (`compiler_backend` arg -> `PLATODOOM_WEB_COMPILER_BACKEND` env -> `config["web_api"]["compiler_backend"]` -> `config["compiler_backend"]`): resolves via `llm_providers.resolve_provider(...)` supporting ANY Lane 1 API (`hf_router`, `anthropic`, `gemini`, `openai`, `openrouter`, `xai`, `openai_compat`, custom URL), `"auto"`, or explicit Lane 2 CLI. Optional overrides: `PLATODOOM_WEB_COMPILER_PRESET`, `PLATODOOM_WEB_COMPILER_BASE_URL`, `PLATODOOM_WEB_COMPILER_MODEL`, `PLATODOOM_WEB_COMPILER_THINKING`.
     2. **Injected test hook (`genai_client_fn is not None`)** with no explicit non-Gemini override: resolves to `"gemini"` (`configured=True`).
     3. **Default server auto-selection (no explicit website backend override):**
        - First checks Gemini key (`resolve_compiler_gemini_api_key`) -> `"gemini"`.
        - Else checks configured Lane 1 API providers in `llm_providers` priority order (`hf_router` via `HF_TOKEN`/`PLATODOOM_HF_TOKEN`, `anthropic`, `openrouter`, `openai`, `xai`, configured custom `openai_compat` `base_url`) -> resolves that Lane 1 API provider! (Does NOT silently invoke local interactive Lane 2 CLIs like `agy` on a public server unless explicitly configured via `PLATODOOM_WEB_COMPILER_BACKEND`.)
        - Else fails fast (`configured=False`, HTTP `503`, code `"GEMINI_API_KEY_MISSING"`, actionable message naming Gemini key or `HF_TOKEN` / `PLATODOOM_WEB_COMPILER_BACKEND`; `0` SQLite/GCS writes). If `PLATODOOM_WEB_COMPILER_BACKEND="auto"` is explicitly set with zero providers anywhere, propagates HTTP `503 NO_LLM_COMPILER_CONFIGURED`.

7. **Gemini Thinking Bug Fixes (`part.thought == True` & `temperature` Omission):**
   - In `_extract_text_from_genai_response(resp)`:
     - Inspect `candidates[].content.parts` **BEFORE** `resp.text` (fixing SDK responses where `.text` contaminates visible output with thought parts).
     - Strictly skip every part where `part.get("thought") is True` (Mapping) or `getattr(part, "thought", False) is True` (SDK object).
     - Route both `Mapping` payloads with `"candidates"` AND normalized SDK `candidates` payloads through `platodoom.llm_providers.extract_reasoning_and_content(..., provider_kind="gemini")` so `<think>...</think>` fallback stripping, HTTP 200 in-body error detection, and empty-content `finishReason in ("MAX_TOKENS", "LENGTH")` -> `COMPLETION_TRUNCATED_LENGTH` work identically everywhere.
   - Zero hardcoded `"temperature": 0.4` anywhere in `gemini_compiler.py`. Default `temperature: Optional[float] = None`. Even if a caller passes an explicit `temperature`, omit it (`None`) unless thinking is explicitly disabled (`thinking in ("off", "none")`) OR the target model is a known non-thinking model (`gemini-1.0`/`1.5`/`2.0`), ensuring Gemini 2.5 Flash and Gemini 3+ default thinking runs never receive low-temperature overrides.

8. **Pure Native MiniMax-H3 Audio & Per-Clip Realism LoRA (`realism_lora_active`):**
   - `assert_pure_native_video_audio(...)` (reused from `platodoom/channels.py:3439`) runs as the **first** gate in `_normalize_scene_submission_payload`, `_normalize_swap_submission_payload`, `compile_website_custom_scene_submission`, and `compile_website_swap_submission` — failing fast with `HTTP 400 RETIRED_VOICE_MODE` on any retired `voice_mode`, non-empty `voice_swap` / `voice_references` / `voice_refs` / `voices`, locked `dialogue_track`, or `<Audio N>` token, while safely allowing visual character refs that still carry `voice_id` / `default_character_ref` metadata (EC-14).
   - `get_library()` sets `include_voices=False` and returns `"voices": []` (eliminating an unnecessary GCS `refs/voices/` list RPC).
   - For photorealistic `realism_30step` submissions:
     - Silent clip (`dialogue_mode == "non_verbal_only"`, `0` `<d>` tags) -> `realism_lora_active: true`, `r34l1sm` injected once in `summary:`.
     - Talking clip (`dialogue_mode == "dialogue_allowed"` or `<d>` tag) -> episode keeps `render_profile.profile_id == "realism_30step"`, clip sets `realism_lora_active: false`, and **`r34l1sm` is 100% absent** (EC-17).

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 `platodoom/gemini_compiler.py`

| Symbol / Function | Exact Responsibility | Inputs & Outputs / Failure Contracts |
|---|---|---|
| **Module Constants** | **Delete `HARD_COMPILE_TIMEOUT_SEC`.** Keep `DEFAULT_GEMINI_COMPILER_MODEL`, `WEBSITE_SWAP_MAX_DURATION_SEC = 15.0`, `GEMINI_REST_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"`. | Preserves `GEMINI_REST_API_BASE` export for `image_prompt_compiler.py` and `test_batch_storage_and_compiler.py` wire monkeypatching. |
| `WebsiteCompilerSpec` *(new dataclass)* & `resolve_website_compiler_spec(...)` | Single source of truth resolving the website's LLM provider, preset, base URL, model, thinking intent, credential readiness, and missing-key diagnostics for both `gemini_compiler.py` and `web_api.py`. | **In:** `compiler_backend`, `preset`, `base_url`, `model_id`, `thinking`, `config`, `env`, `genai_client_fn`.<br>**Out:** `WebsiteCompilerSpec(backend, provider_id, preset_id, base_url, model_id, thinking, lane, configured, missing_code, missing_message)`. |
| `resolve_compiler_gemini_api_key(...)`<br>`resolve_compiler_model_id(...)`<br>`_sanitize_schema_for_legacy_genai(...)` | Unchanged exported helper contracts (all 3 imported by read-only `platodoom/image_prompt_compiler.py`). | Preserve exact signatures and return types. |
| `_extract_text_from_genai_response(resp: Any) -> str` | Extracts strictly visible text from Gemini REST dicts or `google-genai` SDK objects while **excluding `part.thought == True`**, checking `candidates[].content.parts` **before** `resp.text`, stripping `<think>...</think>` fallback, and failing fast on `MAX_TOKENS`/`LENGTH` empty visible output (`COMPLETION_TRUNCATED_LENGTH`). | **In:** `str \| Mapping \| SDK GenerateContentResponse`.<br>**Out:** Visible text `str` (0 thought prose).<br>**Raises:** `LLMProviderError("COMPLETION_TRUNCATED_LENGTH", ...)` or in-body error from `llm_providers.extract_reasoning_and_content()`.<br>**Caller preserved:** `image_prompt_compiler.py:1278,1361`. |
| `_call_gemini_rest_fallback(...)` | Retained as clean stdlib REST helper **without** hardcoded `"temperature": 0.4` and **without** arbitrary read timeout (uses bounded `10.0 s` connect / unbounded read via `llm_providers._stdlib_http_request` or `urlopen` without read cutoff, only emitting `temperature` if explicitly passed and non-thinking). | **In:** `api_key`, `model_id`, `system_prompt`, `user_prompt`, `response_schema`, `timeout_sec=None`, `temperature=None`.<br>**Out:** Visible text `str` extracted via `_extract_text_from_genai_response()`. |
| `invoke_gemini_structured_json(...)` | Unified structured JSON Gemini invocation with zero wall-clock compile timeout (`timeout_sec: Optional[float] = None` ignored), zero hardcoded `temperature: 0.4`, full `CancellationToken` support, and `llm_providers.invoke_llm_structured_json(backend="gemini", base_url=GEMINI_REST_API_BASE, ...)` routing in production (`genai_client_fn is None`). | **In:** `system_prompt`, `user_prompt`, `response_schema`, `api_key=None`, `model_id=None`, `timeout_sec=None`, `thinking=None`, `temperature=None`, `cancel_token=None`, `config=None`, `env=None`, `transport_fn=None`, `genai_client_fn=None`.<br>**Out:** `(parsed_dict, elapsed_ms)`.<br>**Error mapping:** Auth `401`/`402`/`403` -> `FatalGeminiAuthOrBillingError` (`0` retries, secrets scrubbed); `UNSUPPORTED_THINKING_EFFORT` / `THINKING_PARAM_REJECTED_BY_PROVIDER` / `COMPLETION_TRUNCATED_LENGTH` / `LLM_CANCELLED` -> `FilmsError` preserving exact `.code` & `.status_code`.<br>**Callers preserved:** `episode_compiler.py:291`, `character_swap.py:1376`, `test_batch_storage_and_compiler.py:926`. |
| `compile_website_custom_scene_submission(...)` | Validates pure native audio (`assert_pure_native_video_audio` -> `400 RETIRED_VOICE_MODE`), removes `voice_refs` extraction & voice-lock, enforces `1..9` visual refs (`0` voice refs), resolves unified website compiler spec, calls `episode_compiler.compile_single_custom_clip(..., voice_references=(), voice_mode="native", timeout_sec=None, ...)`, enforces per-clip `realism_lora_active` (`False` on talking clips, `True` on silent photorealistic `realism_30step`), strips internal `_quota_recovery` keys if present, sets `assets["voices"] = []`, records truthful provider + `realism_lora_active` in `compiler_telemetry`, validates manifest & GCS assets. | **In:** `store`, `submission`, `channel_id=None`, `timeout_sec=None`, `compiler_backend=None`, `preset=None`, `base_url=None`, `model_id=None`, `thinking=None`, `cancel_token=None`, `config=None`, `env=None`, `transport_fn=None`, `subprocess_fn=None`, `genai_client_fn=None`.<br>**Out:** Validated 1-clip `episode.json` dict.<br>**Raises:** `FilmsValidationError("RETIRED_VOICE_MODE", 400)`, `FatalGeminiAuthOrBillingError`, `FilmsError`. |
| `compile_website_swap_submission(...)` | Validates pure native audio (`assert_pure_native_video_audio` -> `400 RETIRED_VOICE_MODE`), preserves single-character `<Picture 1>` + `<= 15.0s` `<Video 1>` + required `target_description` + zero `r34l1sm`, routes via resolved website compiler spec to `character_swap.compile_character_swap_prompt(..., timeout_sec=None, ...)`, records real `compiler_backend` & `llm_telemetry`. | **In:** `store`, `submission`, `channel_id="character-swap"`, `timeout_sec=None`, `compiler_backend=None`, `preset=None`, `base_url=None`, `model_id=None`, `thinking=None`, `cancel_token=None`, `config=None`, `env=None`, `transport_fn=None`, `subprocess_fn=None`, `genai_client_fn=None`.<br>**Out:** Validated `swap_job.json` dict. |
| `_acquire_nonblocking_compile_lock(lock_dir, batch_job_id)`<br>`_release_compile_lock(fd)`<br>`_bridge_raw_submissions_to_pending_queue(gcs)`<br>`_record_pending_compile_diagnostic(...)`<br>`sweep_pending_compile_jobs(...)` | Reused directly by `web_api.py` for single-owner background compile locking and raw submission bridging. Remove `HARD_COMPILE_TIMEOUT_SEC` clamping (`timeout_per_job_sec: Optional[float] = None`). Scrub all diagnostic messages with `llm_providers.scrub_secrets_text()`. Keep `sweep_pending_compile_jobs` exported solely for legacy test compatibility (`tests/test_batch_storage_and_compiler.py`); never called by `batch_orchestrator.py`. | **Lock file:** `<lock_dir>/compile_<safe_batch_job_id>.lock` (`0o600`, `fcntl.LOCK_EX \| fcntl.LOCK_NB`). Returns `Optional[int]` FD (`None` if already locked). |

---

### 3.2 `platodoom/web_api.py`

| Symbol / Method | Exact Responsibility | Inputs & Outputs / Failure Contracts |
|---|---|---|
| `resolve_web_api_config(...)` | **Delete `"compile_timeout_sec"` key.** Add optional `"compile_max_workers"` (default `4`, env `PLATODOOM_WEB_COMPILE_WORKERS`, clamped `1..8`), `"compile_watchdog_sec"` (default `30.0`, env `PLATODOOM_WEB_COMPILE_WATCHDOG_SEC`), `"compiler_backend"` (env `PLATODOOM_WEB_COMPILER_BACKEND`), `"compiler_model"` (`PLATODOOM_WEB_COMPILER_MODEL`), `"compiler_thinking"` (`PLATODOOM_WEB_COMPILER_THINKING`). | Returns normalized runtime config dict with zero legacy compile timeout fields. |
| `_redact_secrets(text, extra_secrets=())` | Delegates to `platodoom.llm_providers.scrub_secrets_text(text, extra_secrets=extra_secrets)` so ALL provider keys (`hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, `x-api-key`, `x-goog-api-key`, exact configured keys) are scrubbed everywhere. | **In:** `str`, `Sequence[str]`. **Out:** Scrubbed `str`. |
| `WebApiService.__init__(...)` | Initializes bounded `_compile_executor = ThreadPoolExecutor(max_workers=..., thread_name_prefix="web-compile")`, `_compile_lock_dir = resolve_platodoom_home(env) / "locks"` (or override `lock_dir`), `_compile_state_lock`, `_active_compile_futures`, `_active_cancel_tokens`, `_pending_quota_reservations`, `_refunded_job_ids`, `_shutdown_event`, `_watchdog_thread`, `_transport_fn`, `_subprocess_fn`. If `reconcile_on_startup=True`, immediately calls `start_background_compile_workers()`. | Preserves all existing constructor parameters; adds optional `compile_max_workers`, `lock_dir`, `transport_fn`, `subprocess_fn`, `reconcile_on_startup`, `watchdog_interval_sec`. |
| `WebApiService._known_secrets()` | Composes `llm_providers.collect_configured_secrets(config=self._runtime_cfg, env=self._env)` + `resolve_compiler_gemini_api_key(env=self._env)`. | Returns `Tuple[str, ...]` of all active secrets for redaction. |
| `WebApiService._assert_compiler_ready()` | Calls `resolve_website_compiler_spec(config=self._runtime_cfg, env=self._env, genai_client_fn=self._genai_client_fn)`. If `not spec.configured`, raises `WebApiError(spec.missing_code, spec.missing_message, status_code=503)` **before** any SQLite or GCS write! | **Out:** `WebsiteCompilerSpec`.<br>**Raises:** `WebApiError` (`503 GEMINI_API_KEY_MISSING` or `503 NO_LLM_COMPILER_CONFIGURED`). |
| `WebApiService.get_health()` | Calls `resolve_website_compiler_spec(...)` alongside existing Gemini key check. Adds `"compiler_configured"`, `"compiler_backend"`, `"compiler_model"`, `"pending_compile_active"` while keeping `"gemini_configured"` for backward compatibility. `ready = bool(gcs_configured and gcs_reachable and (compiler_configured or gemini_configured))`. | **Out:** Health JSON dict (`200 OK`). |
| `WebApiService.get_library(channel_id=None)` | Calls `ch_store.list_reference_files(..., include_voices=False, ...)` and returns `"voices": []`. Keeps `people`, `assets`, `all_assets`, `sets`, `styles`, `music`, `videos`, `visual_style_presets`, `render_profiles`, `frame_options`, `frame_roles`, `retention_modes` intact. | **Out:** Library JSON dict (`voices == []`, zero GCS `refs/voices/` call). |
| `WebApiService._normalize_scene_submission_payload(payload)` | 1. Calls `assert_pure_native_video_audio(...)` -> raises `WebApiValidationError("RETIRED_VOICE_MODE", ..., status_code=400)` on any legacy voice field or `<Audio N>`.<br>2. Validates `1..9` visual refs (`validate_clip_reference_caps(visual_refs, ())`), frame roles, visual style, 3-way render profile (rejecting stylized + `realism_30step`), metadata.<br>3. Resolves `dialogue_mode` strictly from `payload.get("dialogue_mode")` (default `"non_verbal_only"`, zero voice-ref auto-lock).<br>4. Computes `realism_lora_active = resolve_clip_realism_lora_active(resolved_rp, visual_style=eff_visual_style, dialogue_mode=eff_dialogue_mode)` while keeping `render_profile = "realism_30step"` on photorealistic talking clips.<br>5. Emits `"voice_mode": "native"`, `"voice_references": []`, `"realism_lora_active": realism_lora_active`. | **In:** Raw request JSON dict.<br>**Out:** `(channel_id, normalized_sub_dict)`.<br>**Raises:** `WebApiValidationError` (`400 RETIRED_VOICE_MODE`, `400 MISSING_VISUAL_REFS`, `400 REF_CONTEXT_OVERFLOW`, `400 STYLIZED_REALISM_CONFLICT`, etc.). |
| `WebApiService._normalize_swap_submission_payload(payload)` | Adds `assert_pure_native_video_audio(...)` check at entry -> `HTTP 400 RETIRED_VOICE_MODE` on any retired voice field or `<Audio N>`. Preserves single-character, `<= 15.0s` video cap, required `target_description`, and 2-way swap profile. | **In:** Raw swap JSON dict.<br>**Out:** `normalized_swap_dict`. |
| `WebApiService._build_pending_compile_response(...)` | Pure, zero-GCS-I/O builder constructing the immediate `HTTP 202 Accepted` response payload directly from the staged `enq["job"]` snapshot so `POST` returns in `<= 2.0 s` p95 with zero background-worker race. | **Out:** `{ ok: True, http_status: 202, batch_job_id, queue_kind, state: "PENDING_COMPILE", status_label: "Preparing Prompt", queue_position: None, queued_ahead: 0, episode_id, date, gcs_prefix, metadata_path, creator_handle, creator_user_id, quota_remaining, progress, outputs: None, error: None, job }`. |
| `WebApiService.submit_custom_scene(...)`<br>`WebApiService.submit_character_swap(...)` | **Single-owner async `HTTP 202` flow:**<br>1. Normalize & validate payload (`0` writes).<br>2. `_assert_compiler_ready()` (`0` writes -> `503` if unconfigured).<br>3. Reconcile active user jobs if at cap; `reservation = auth_store.reserve_render_quota(...)`.<br>4. Stage `metadata.json` (`status: "pending_compile"`) + `enqueue_website_submission_job(...)` (`state: "PENDING_COMPILE"`), refunding quota on any pre-enqueue failure.<br>5. `auth_store.finalize_reserved_job(..., status="PENDING_COMPILE")`.<br>6. Store post-finalization `QuotaReservation(provisional_job_id=None)` in `self._pending_quota_reservations[batch_job_id]`.<br>7. Build immutable `HTTP 202` response via `_build_pending_compile_response(...)`.<br>8. Dispatch `_dispatch_background_compile(...)` onto `self._compile_executor` and return `HTTP 202` immediately! | **Routes:** `POST /api/web/submit/scene`, `POST /api/submissions/scene`, `POST /api/web/submit/swap`.<br>**Latency:** `<= 2.0 s` p95 (zero LLM latency in HTTP request lifecycle). |
| `WebApiService._dispatch_background_compile(...)` | Under `self._compile_state_lock`, deduplicates active `batch_job_id`s, creates a `CancellationToken`, registers future + token, attaches done-callback cleanup, and submits `_compile_pending_job_worker(...)` to `self._compile_executor`. | Returns `Optional[Future]` (`None` if already in-flight or shutting down). |
| `WebApiService._reconstruct_quota_reservation_from_db(batch_job_id)` & `_refund_quota_for_failed_job_once(batch_job_id)` | At-most-once atomic SQLite quota refund for failed background compiles (including post-crash recovered jobs): checks `_refunded_job_ids` & SQLite `user_jobs.status` (skip if already `FAILED`/`CANCELLED`), updates `user_jobs.status = "FAILED"`, resolves `QuotaReservation` from `_pending_quota_reservations` OR private `social_auth.db` (`user_jobs` + `rate_limits`), calls `auth_store.refund_render_quota(reservation)`. Zero IP data ever stored in GCS. | **In:** `batch_job_id`. **Out:** `bool` (`True` iff refunded). |
| `WebApiService._compile_pending_job_worker(...)` | **Sole owner of website compilation:**<br>1. Acquires `_acquire_nonblocking_compile_lock(self._compile_lock_dir, batch_job_id)` (returns immediately if locked by another worker/reconciler).<br>2. Reads live GCS job doc (`self.gcs.get_json(job_path, default=None)`). Exits cleanly if `doc is None`, `state != "PENDING_COMPILE"`, or `cancel_requested`.<br>3. Compiles via `compile_website_custom_scene_submission` / `compile_website_swap_submission` with `timeout_sec=None`, `cancel_token=token`, `transport_fn=self._transport_fn`, `subprocess_fn=self._subprocess_fn`, `genai_client_fn=self._genai_client_fn`.<br>4. **Success:** `transition_compiled_job_to_queued(...)` (CAS `PENDING_COMPILE -> QUEUED`), `auth_store.update_user_job_status(jid, status="QUEUED")`, `write_social_metadata_json(..., status="queued")`, `self._dispatch_ondemand_orchestrator(qkind)`.<br>5. **Server shutdown cancel:** Leave GCS job in `PENDING_COMPILE` (zero failure/refund) so next startup recovers it.<br>6. **Operator `JobCancelledError`:** Update SQLite `status="CANCELLED"`.<br>7. **Fatal server/provider error (`FatalGeminiAuthOrBillingError`, `LLMProviderError`, non-4xx `FilmsError`, `Exception`):** Redact message via `_redact_secrets(..., known_secrets)`, `fail_or_requeue_batch_job(..., retryable=False)`, `write_social_metadata_json(..., status="failed")`, call `_refund_quota_for_failed_job_once(jid)` (sets SQLite `FAILED` + refunds quota).<br>8. **4xx `FilmsValidationError` / 4xx `FilmsError`:** Redact message, `fail_or_requeue_batch_job(..., retryable=False)`, `write_social_metadata_json(..., status="failed")`, `auth_store.update_user_job_status(jid, status="FAILED")`.<br>9. Always releases `flock` in `finally`. | Runs strictly on `_compile_executor` worker thread; never raises unhandled exceptions. |
| `WebApiService.reconcile_pending_compile_jobs(*, wait=False, timeout_sec=None)` | Startup & watchdog orphan reconciler: calls `_bridge_raw_submissions_to_pending_queue(self.gcs)` + `batch_queue._list_and_partition_summaries(self.gcs, queue_scope="all")`, sorts `PENDING_COMPILE` candidates FIFO by `(created_at, batch_job_id)`, dispatches each unlocked job onto `_compile_executor`. Optionally waits for dispatched futures (`wait=True`) for deterministic verification. | **Out:** `{ ok, bridged_count, discovered_pending_count, dispatched_job_ids, skipped_active_count }`. |
| `WebApiService.start_background_compile_workers()`<br>`WebApiService.wait_for_pending_compiles(timeout_sec=30.0)`<br>`WebApiService.close(timeout_sec=5.0)` | `start_background_compile_workers()` idempotently triggers initial non-blocking startup orphan reconciliation and starts the lightweight daemon watchdog thread (wakes every `watchdog_interval_sec`, default `30.0 s`, exits immediately on `_shutdown_event`). `close()` cancels active `CancellationToken`s, joins watchdog, shuts down `_compile_executor`, and closes `ortho_store` + `auth_store`. | Wired automatically into `WebApiHTTPServer.__init__` (when `bucket` configured & not disabled) and `WebApiHTTPServer.server_close()`. |
| `WebApiHTTPServer` | Calls `self.service.start_background_compile_workers()` on boot (opt-out `auto_reconcile=False` or `PLATODOOM_DISABLE_COMPILE_RECONCILIATION=1`); calls `self.service.close()` in `server_close()`. `WebApiHTTPHandler.do_POST` already passes through `http_status = int(res.pop("http_status", 200))` (`202`) cleanly! | Preserves all exports required by `server/app.py`. |

---

### 3.3 `web/js/api-client.js`

| Symbol / Function | Exact Responsibility | Inputs & Outputs / Contract |
|---|---|---|
| `submitCustomScene({...})` | Remove `voice_refs` parameter, `cleanVoices`, and `payload.voice_refs` completely. Keep `visual_refs`, `music_ref`, `scenario`, `aspect_ratio`, `visual_style`, `render_profile`, `dialogue_mode`, `num_frames`, `creator`, `title`, `description`. Replace legacy `timeoutMs: 50000` with `timeoutMs: 15000` (fast non-LLM HTTP `202` ack). | Sends `POST /api/web/submit/scene` with **zero `voice_refs` key**. Accepts `HTTP 202 Accepted` (`res.ok === true` for `200..299` in Fetch API). |
| `submitCharacterSwap({...})` | Replace legacy `timeoutMs: 50000` with `timeoutMs: 15000`. | Sends `POST /api/web/submit/swap`; accepts `HTTP 202 Accepted`. |
| `pollJobStatus(batchJobId)` | Unchanged `GET /api/web/jobs/<batchJobId>` (`timeoutMs: 10000`). | Polls across `PENDING_COMPILE -> QUEUED -> CLAIMED -> RENDERING -> POST_PROCESSING -> COMPLETED | FAILED | CANCELLED`. |

---

### 3.4 `web/js/create-deck.js`

| Symbol / Method | Exact Responsibility | Exact Behavior & UI Invariants |
|---|---|---|
| `constructor` / `_applyLibraryResponse` | Delete `library.voices`, `sceneDraft.voiceRefs`, `'voices'` from `sceneTab` enum. Ignore legacy `config.maxVoiceRefs` / `config.maxCombinedRefs` (read-only `web/config.js`). Enforce `maxVisualRefs = 9` strictly. | Zero video voice state anywhere in `CreateDeckController`. |
| **Deleted Methods** | Delete `_isDialogueLockedByVoice()`, `_voiceTotalSec()`, `_toggleVoiceRef()`. | Zero dead voice code left behind. |
| `_effectiveDialogueMode()` | Returns `this.sceneDraft.dialogueEnabled ? 'dialogue_allowed' : 'non_verbal_only'`. | Pure native MiniMax-H3 audio toggle. |
| `_toggleVisualRef(item, kind)` & `_canSubmit()` | Cap visual refs strictly at `1..9` (`maxVis = Math.min(9, Number(this.config.maxVisualRefs) || 9)`). Zero `voiceRefs` references. | Preserves `start_frame` / `middle_frame` / `end_frame` & `retention_mode` controls intact. |
| `_handleSubmit()` | Omit `voice_refs` from `apiClient.submitCustomScene(...)` payload. Pass `res` (HTTP `202` `PENDING_COMPILE`) into `_enterJobTelemetry(res)`. | Preserves `15.0 s` client swap duration pre-check and immediate Gemini ortho workflow. |
| `_enterJobTelemetry(res)` & `_schedulePoll()` | Default `state` to `String(res.state || 'PENDING_COMPILE').toUpperCase()` and `status_label` to `res.status_label || 'Preparing Prompt'`. Toast `'PREPARING PROMPT...'` when `PENDING_COMPILE`. Use fast poll cadence in `PENDING_COMPILE` (`1500 ms` initial, capped at `3000 ms`), switching to `4000 ms` -> `12000 ms` once `QUEUED`/`RENDERING`. On terminal `COMPLETED` or `FAILED`/`CANCELLED`, call `Promise.resolve(this.onAuthRefresh()).catch(() => {})` so refunded/updated quota updates immediately! | Smooth real-time `PREPARING PROMPT -> QUEUED -> RENDERING -> LIVE IN FEED!` or `FAILED` (with redacted diagnostic + refunded quota). |
| `_renderQueueCard()` | Update Stage 0 label from `'PREPARING PROMPT (GEMINI API)'` to provider-agnostic `'PREPARING PROMPT'`. On `FAILED`, infer failed stage cleanly (`'compiling'`/`'pending_compile'` -> stage `0`, else stage `2`) and render `job.error.message`. | Truthful provider-agnostic 4-stage progress display. |
| `render()` & `#create-custom-style-input` handler | Replace `VOICES [0/3]` in LCD cap bar with `<span>${this.sceneDraft.dialogueEnabled ? 'AUDIO: DIALOGUE' : 'AUDIO: NATIVE SFX'}</span>`. | Consistent across initial render and live custom-style typing updates. |
| `_renderSceneProductionControlsHtml(online)` | Interactive `#create-dialogue-toggle` (`DIALOGUE: ON` / `DIALOGUE: OFF`), zero `.is-voice-locked` class or voice-lock disabling. Update `#create-realism-lock-hint`: `'STYLIZED: REALISM LORA OFF'` when stylized; `'TALKING CLIP: REALISM LORA OFF'` when `realism_30step` + `dialogueEnabled`; else `'ALL 3 PROFILES READY'`. | Communicates EC-17 per-clip Realism LoRA bypass without locking out `realism_30step`. |
| `_renderSelectedChipsHtml()`, `_renderPickerTabsHtml()`, `_renderRefTrayHtml()`, `_bindEvents()` | Remove `voiceChipsHtml`, remove `{ id: 'voices', label: 'VOICES' }` tab (leaving 5 tabs: `PEOPLE`, `ITEMS`, `SETS`, `STYLES`, `MUSIC`), simplify audio tray to `music` only (`pick-music`), remove `pick-voice` / `type === 'voice'` / `library.voices` handlers. | Zero legacy voice-ref pickers or chips in DOM. |

---

### 3.5 `web/css/create.css` & `web/index.html`

- **`web/css/create.css`:** Remove dead `.prod-toggle-btn.is-voice-locked` (`L830-835`) and `.prod-toggle-btn.is-voice-locked .prod-toggle-led` (`L850-853`). Confirm 5-tab `.picker-tabs` flex layout renders with zero horizontal overflow at mobile (`390×844`) and desktop viewports.
- **`web/index.html`:** Verified 0 legacy voice-ref markup; no edits needed unless Playwright audit uncovers a DOM issue.

---

## 4. Test & Live Runtime Verification Architecture

Verification is **`{sufficient}`** ONLY when all automated tests AND live browser/HTTP checks pass (zero mock-only shortcuts):

1. **`tests/test_web_api.py` (Updated):**
   - Add `_wait_for_job_state(api_base, batch_job_id, target_states, timeout_sec=10.0)` polling `GET /api/web/jobs/<jid>`.
   - `test_06`: Assert `voice_refs` (1 ref, 4 refs, >15s refs) ALL fail fast with `HTTP 400` + `error == "RETIRED_VOICE_MODE"`; assert valid `POST /api/web/submit/scene` returns `HTTP 202` (`state == "PENDING_COMPILE"`, `status_label == "Preparing Prompt"`, latency `<= 2.0 s`), then poll to `QUEUED` and run full Colab claim/render/complete lifecycle.
   - `test_07`: Assert valid `POST /api/web/submit/swap` returns `HTTP 202` (`PENDING_COMPILE`) -> poll to `QUEUED` (`swap_hero_30step`); assert induced compile failure returns `HTTP 202` -> polls to `FAILED` with redacted diagnostic & refunded visitor quota.

2. **`tests/test_fs035_social_full_parity.py` (Updated):**
   - Strip all Lane 1 API provider env vars (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `XAI_API_KEY`, `PLATODOOM_WEB_COMPILER_BACKEND`, Gemini keys) in `_make_isolated_env()` so host shell env never leaks into isolated tests.
   - `test_02`:
     - Legacy `voice_refs` fails fast `HTTP 400 RETIRED_VOICE_MODE`.
     - Pure native talking clip (`dialogue_mode: "dialogue_allowed"`, zero `voice_refs`) returns `HTTP 202 PENDING_COMPILE` -> polls to `QUEUED` -> `episode.json` has `assets["voices"] == []`, `dialogue_mode == "dialogue_allowed"`, `<d>` + `(S1)`, `realism_lora_active == False`, `0` `r34l1sm`.
     - Character swap returns `HTTP 202 PENDING_COMPILE` -> polls to `QUEUED` (`swap_turbo_8step`).
     - Upfront missing API credentials fail fast `503 GEMINI_API_KEY_MISSING` (`0` GCS writes); async `FatalGeminiAuthOrBillingError` returns `202` -> polls to `FAILED` with `[REDACTED]` (zero raw `AIza...` / custom tokens) and refunds SQLite visitor quota.
     - Simulated crash-stranded `PENDING_COMPILE` job in GCS is recovered cleanly by fresh `WebApiService.reconcile_pending_compile_jobs(wait=True)` to `QUEUED` (single-owner recovery inside `web_api.py`).

3. **`tests/test_fs050_part7_web_async_compile_gemini_and_native_audio.py` (New Dedicated Part 7 Suite):**
   Executes against live loopback HTTP servers (`WebApiHTTPServer` + linearizable GCS HTTP server + static `web/` HTTP server), real `0o600` SQLite WAL (`social_auth.db`), real `fcntl.flock`, `node --check`, and real headless Chromium via `/opt/anaconda3/bin/python` Playwright:
   - **T1 (`gemini_compiler.py` Thinking Fixes & Universal Providers):**
     - `_extract_text_from_genai_response` excludes `part.thought == True` on BOTH REST dicts and SDK objects (even when `resp.text` contains thought text), strips `<think>` fallback, and fails fast `COMPLETION_TRUNCATED_LENGTH` on `MAX_TOKENS` empty visible output.
     - Production Gemini path routes via `llm_providers`, omits `temperature: 0.4` on thinking, sends `thinkingBudget` (Gemini 2.5) vs `thinkingLevel` (Gemini 3+), propagates `UNSUPPORTED_THINKING_EFFORT` & `THINKING_PARAM_REJECTED_BY_PROVIDER`.
     - `PLATODOOM_WEB_COMPILER_BACKEND=hf_router` (and default `HF_TOKEN`-only config) compiles website submissions cleanly via `llm_providers` (`Qwen/Qwen4-35B-A3B`) with zero Gemini key.
     - Assert `HARD_COMPILE_TIMEOUT_SEC` absent from `gemini_compiler.py` and `compile_timeout_sec` absent from `web_api.py`.
   - **T2 (Single-Owner Async `HTTP 202` + Fake-Slow Provider Survival):**
     - `POST /api/web/submit/scene`, `POST /api/submissions/scene`, and `POST /api/web/submit/swap` return `HTTP 202 Accepted` in `<= 2.0 s` (`PENDING_COMPILE`) even when the injected provider sleeps longer than the `2.0 s` HTTP budget (and verify `read_timeout_sec=None` is passed on the real HTTP transport so compiles `> 60 s` / `> 100 s` never abort).
     - Background worker transitions `PENDING_COMPILE -> QUEUED`, updates SQLite & `metadata.json`, and calls `trigger_ondemand_orchestrator`.
   - **T3 (Fatal Provider Errors -> `FAILED`, Secret Redaction & Atomic Quota Refund):**
     - Both anonymous (`anon_render:<ip>`) and signed-in (`user_render:<uid>`) jobs encountering fatal `401`/`402`/`403` or provider error with embedded `AIza...`, `hf_...`, `sk-ant-...` secrets transition to `FAILED`, redact ALL secrets to `[REDACTED]`, set `metadata.json` `status="failed"`, and atomically refund SQLite quota so the visitor can immediately submit again (plus idempotency check confirming refund happens strictly once).
   - **T4 (Simulated Restart -> Startup Orphan Reconciliation & `fcntl.flock` Zero Double-Compile):**
     - Seed stranded `PENDING_COMPILE` jobs in GCS (plus SQLite rows) -> boot a fresh `WebApiHTTPServer` (simulating restart after crash) while firing concurrent `reconcile_pending_compile_jobs()` calls -> assert per-job `fcntl.flock` ensures **strictly 1 compile call per job**, successful jobs reach `QUEUED`, fatal-error recovered job refunds SQLite quota from private `social_auth.db` (zero IP in GCS!), and `batch_orchestrator.py` has zero `sweep_pending_compile_jobs`.
   - **T5 (Pure Native Audio Fail-Fast `RETIRED_VOICE_MODE` & Per-Clip Realism LoRA EC-17):**
     - All retired payloads (`voice_refs`, `voice_references`, `voices`, `voice_mode: "voice_swap"|"precision_override"|"legacy_timbre"`, `voice_swap`, locked `dialogue_track`, `<Audio 1>`) fail fast `HTTP 400 RETIRED_VOICE_MODE` across `/api/web/submit/scene`, `/api/submissions/scene`, and `/api/web/submit/swap` (`0` SQLite/GCS writes).
     - `GET /api/web/library` returns `"voices": []` and performs zero `refs/voices/` list RPCs.
     - Visual character ref with legacy `voice_id`/`default_character_ref` metadata attaches cleanly (EC-14).
     - Photorealistic `realism_30step` silent clip compiles with `realism_lora_active: True` (`r34l1sm` present); photorealistic `realism_30step` talking clip (`dialogue_mode: "dialogue_allowed"`) compiles with episode `render_profile == "realism_30step"`, clip `realism_lora_active: False`, and **0 `r34l1sm`**!
   - **T6 (`node --check` + Real Headless Playwright Browser E2E):**
     - `node --check web/js/api-client.js` and `node --check web/js/create-deck.js` exit `0`.
     - Headless Playwright Chromium (`/opt/anaconda3/bin/python`) opens `web/index.html?api=<loopback>&bucket=<bucket>`:
       - Confirms `0` `console.error` / `pageerror` events.
       - Confirms `5` scene tabs (`PEOPLE`, `ITEMS`, `SETS`, `STYLES`, `MUSIC`), `0` `VOICES` tab, `0` `.is-voice-locked`, clean `DIALOGUE: ON`/`OFF` switch, `AUDIO: NATIVE SFX` / `AUDIO: DIALOGUE` LCD bar, truthful `TALKING CLIP: REALISM LORA OFF` hint when `realism_30step` + dialogue ON, and preserved `15.0 s` Character Swap controls.
       - Submits Custom Scene via UI click -> intercepts real outbound POST JSON confirming **zero `voice_refs` key** -> receives `HTTP 202` -> observes live Queue Telemetry card transition `PREPARING PROMPT` (`PENDING_COMPILE`) -> `QUEUED` (`Queued — #1 in line`) -> `Live in Feed!` (`WATCH VIDEO` enabled) with `0` browser console errors!
     - In Stage 3, `architecture-implementer` ALSO performs a live `playwright` MCP visual/DOM/console inspection against the running loopback `WebApiHTTPServer` + static `web/` server.

4. **Regression Guard on Unmodified Read-Only Callers:**
   - Also run `pytest tests/test_batch_storage_and_compiler.py tests/test_fs033_wipe_and_metadata.py tests/test_fs050_part1_llm_providers_prompts_and_packaging.py tests/test_fs050_part2_native_audio_stateless_ref2va_and_prompt_audit.py tests/test_fs050_part4_colab_4plane_lock_orchestrator_and_vllm.py` to prove zero contract regressions across merged Parts 1–4 and `gemini_compiler.py` callers! _(Note: untouched legacy tests `tests/test_fs039_part2_auth_quotas_and_attribution.py` and `tests/test_fs036_long_clips_keyframes_chaining.py` still expect legacy sync HTTP `200` on `/api/web/submit/*` — they are outside Part 7's primary test targets and documented clearly for follow-up if needed.)_

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module Dependency Graph & Upstream Caller Contracts

```mermaid
graph LR
    subgraph RO["Read-Only Merged Parts 1-4 & Entrypoints (DO NOT EDIT)"]
        LLM["platodoom/llm_providers.py\n(resolve_provider, invoke_llm_structured_json,\nextract_reasoning_and_content, CancellationToken,\nscrub_secrets_text, collect_configured_secrets)"]
        CH["platodoom/channels.py\n(assert_pure_native_video_audio,\nvalidate_clip_reference_caps,\nresolve_clip_realism_lora_active)"]
        EC["platodoom/episode_compiler.py\n(compile_single_custom_clip;\ncalls invoke_gemini_structured_json)"]
        CS["platodoom/character_swap.py\n(compile_character_swap_prompt;\ncalls invoke_gemini_structured_json)"]
        IPC["platodoom/image_prompt_compiler.py\n(imports _extract_text_from_genai_response,\nGEMINI_REST_API_BASE, resolve_compiler_*)"]
        BQ["platodoom/batch_queue.py\n(enqueue_website_submission_job,\ntransition_compiled_job_to_queued,\nfail_or_requeue_batch_job,\n_list_and_partition_summaries)"]
        BO["platodoom/batch_orchestrator.py\n(trigger_ondemand_orchestrator;\n0 sweep_pending_compile_jobs)"]
        SA["platodoom/social_auth.py\n(SocialAuthStore, QuotaReservation,\nreserve/refund/finalize/update_user_job_status)"]
        APP["server/app.py\n(re-exports WebApiService, WebApiHTTPServer,\nWebApiHTTPHandler, create_web_api_server)"]
        PV["web/js/profile-view.js\n(polls /api/web/profile/jobs;\nalready maps PENDING_COMPILE -> COMPILING)"]
    end

    subgraph P7["Editable Part 7 Modules (Single Owner: architecture-implementer)"]
        GC["platodoom/gemini_compiler.py"]
        WA["platodoom/web_api.py"]
        AC["web/js/api-client.js"]
        CD["web/js/create-deck.js"]
        CSS["web/css/create.css"]
        HTML["web/index.html (audit)"]
    end

    GC --> LLM
    GC --> CH
    GC --> EC
    GC --> CS
    GC --> BQ
    EC -.->|legacy genai_client_fn hook| GC
    CS -.->|legacy genai_client_fn hook| GC
    IPC -.->|helper imports| GC

    WA --> GC
    WA --> LLM
    WA --> CH
    WA --> BQ
    WA --> BO
    WA --> SA
    APP -.->|re-exports| WA

    AC -->|HTTP 202 + GET /api/web/jobs| WA
    CD --> AC
    CD --> CSS
    CD --> HTML
    PV -->|GET /api/web/profile/jobs| WA
```

### 5.2 Stage 3 Execution DAG (Sequential Critical Path vs. Parallel Tracks)

```mermaid
flowchart LR
    W1["Wave 1 (Sequential Foundation)\nplatodoom/gemini_compiler.py\n- Fix _extract_text_from_genai_response\n- Remove HARD_COMPILE_TIMEOUT_SEC & temp=0.4\n- Add resolve_website_compiler_spec()\n- Route invoke_gemini_structured_json via llm_providers\n- Pure native audio & per-clip realism_lora_active"]

    W2A["Wave 2A (Parallel Track A — Backend)\nplatodoom/web_api.py\n- Remove compile_timeout_sec\n- Upgrade _redact_secrets / _known_secrets\n- Async HTTP 202 submit + background ThreadPoolExecutor\n- Per-job flock + startup orphan reconciliation + watchdog\n- Crash-safe at-most-once SQLite quota refund\n- Pure native audio (400 RETIRED_VOICE_MODE) & voices=[]"]

    W2B["Wave 2B (Parallel Track B — Static Frontend)\nweb/js/api-client.js\nweb/js/create-deck.js\nweb/css/create.css\n(audit web/index.html)\n- Remove 50s compile timeout & voice_refs\n- Remove VOICES tab, voice chips, voice-lock\n- Smooth HTTP 202 PENDING_COMPILE polling + quota refresh\n- Provider-agnostic Stage 0 & EC-17 hint"]

    W3["Wave 3 (Static & Syntax Gate — Parallel)\n- python3 -m py_compile platodoom/gemini_compiler.py platodoom/web_api.py\n- node --check web/js/api-client.js web/js/create-deck.js"]

    W4["Wave 4 (Test Implementation — Parallel Edits)\n- Update tests/test_web_api.py\n- Update tests/test_fs035_social_full_parity.py\n- Create tests/test_fs050_part7_web_async_compile_gemini_and_native_audio.py"]

    W5["Wave 5 (Live Runtime & Playwright Verification — Sequential Gate)\n1. pytest Part 7 suite + test_web_api.py + test_fs035_social_full_parity.py\n   (using /opt/anaconda3/bin/python for real headless Playwright Chromium)\n2. Regression pytest on test_batch_storage_and_compiler.py,\n   test_fs033_wipe_and_metadata.py, test_fs050_part{1,2,4}_*.py\n3. Live Playwright MCP inspection against loopback WebApiHTTPServer + web/\n   (0 console errors, 0 voice pickers, working HTTP 202 polling UI)"]

    W1 --> W2A
    W1 --> W2B
    W2A --> W3
    W2B --> W3
    W3 --> W4
    W4 --> W5
```

### 5.3 Execution Step Summary & `{correct required outputs}` Checklist

| Wave | Execution Mode | Primary Targets | Mandatory `{correct required outputs}` Gate |
|---|---|---|---|
| **Wave 1** | Sequential | `platodoom/gemini_compiler.py` | Zero `HARD_COMPILE_TIMEOUT_SEC`, zero `"temperature": 0.4`, `_extract_text_from_genai_response` drops `part.thought == True` in dict & SDK responses, unified `llm_providers` routing, `assert_pure_native_video_audio` (`RETIRED_VOICE_MODE`), per-clip `realism_lora_active`, all 5 `image_prompt_compiler.py` exports preserved. |
| **Wave 2A** | Parallel w/ 2B | `platodoom/web_api.py` | Zero `compile_timeout_sec`, `POST /api/web/submit/{scene,swap}` + `/api/submissions/scene` return `HTTP 202` in `<= 2.0 s` (`PENDING_COMPILE`), background pool compiles to `QUEUED` + wakes `trigger_ondemand_orchestrator`, fatal errors mark `FAILED` (all provider secrets scrubbed) + atomically refund SQLite quota (crash-safe, zero IP in GCS), startup orphan reconciliation + watchdog with per-job `fcntl.flock`, `voices == []` in `get_library`, `HTTP 400 RETIRED_VOICE_MODE` on legacy voice payloads. |
| **Wave 2B** | Parallel w/ 2A | `web/js/api-client.js`, `web/js/create-deck.js`, `web/css/create.css`, `web/index.html` | Zero `timeoutMs: 50000`, zero `voice_refs` in outbound POST JSON, zero `VOICES` tab / voice chips / `.is-voice-locked`, smooth `HTTP 202` `PENDING_COMPILE` polling with `onAuthRefresh()` on terminal states, provider-agnostic `'PREPARING PROMPT'` label, preserved `1..9` visual refs, `9:16`/`16:9`, immediate Gemini ortho, and `15.0 s` Character Swap cap. |
| **Wave 3** | Parallel | Python & JS syntax checks | `python3 -m py_compile` exits `0`; `node --check web/js/api-client.js web/js/create-deck.js` exits `0`. |
| **Wave 4** | Parallel | `tests/test_web_api.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs050_part7_web_async_compile_gemini_and_native_audio.py` | All 7 mandatory Part 7 verification contracts implemented cleanly against real loopback HTTP servers, real SQLite WAL, real `fcntl.flock`, and real headless Playwright Chromium. |
| **Wave 5** | Sequential | Live `pytest` + `/opt/anaconda3/bin/python` Playwright + `playwright` MCP | `100%` green on Part 7 suite, `test_web_api.py`, `test_fs035_social_full_parity.py`, and read-only caller regressions; live `playwright` MCP confirms `0` browser console/page errors, `0` legacy voice UI elements, and working `HTTP 202` polling transition. |

