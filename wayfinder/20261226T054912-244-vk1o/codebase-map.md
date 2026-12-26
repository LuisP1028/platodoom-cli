# Codebase & Runtime Dataflow Map — FS-037 Part 2 of 2 (`platodoom films` Image Studio API, 3rd Top-Level UI Tab, CLI/REPL `/films image` & Live Playwright UI Verification)

**Run ID:** `20261226T054912-244-vk1o`  
**Branch:** `agent/codebase-mapper-20261226T054912-244-vk1o`  
**Specification:** [functional_specification_037.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T054912-244-vk1o/functional_specification_037.md) (§3.2, §3.3, §4.2, UI/API/CLI rows of §6, and §7.1–§7.3)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T054912-244-vk1o/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`)

---

## 1. Current Project Shape & Entry Points

### 1.1 Merged Part 1 Foundation (Already on `main` via `df57c80` / `3c06bb2`)
Part 1 delivered the complete domain engine, `{GCS Single Source of Truth}` orchestrator, tracked Colab worker notebook, isolated Selenium Auto-Run worker, wipe protection, and bundle manifest updates:

| File | Role & Merged Status |
|---|---|
| `platodoom/image_studio.py` (1,642 lines) | Complete pure-stdlib `Qwen/Qwen-Image-2.1` validation engine (`validate_job_request`, `compute_match_image_dimensions`, `validate_explicit_dimensions`, `resolve_and_validate_dimensions`, `detect_image_has_alpha`, `inspect_studio_image_payload`, `format_rgba_effective_prompt`, `validate_media_proxy_path`, `validate_job_id`, `generate_job_id`) + `ImageStudioGCSStore` orchestrator covering every GCS operation under `image_studio/`. |
| `platodoom/films_colab.py` (L4125–L5272) | Dedicated isolated Image Studio notebook stager (`build_configured_image_studio_notebook_dict`, `resolve_staged_image_studio_notebook_path`, `write_local_configured_image_studio_notebook`, `stage_image_studio_colab_notebook`) and isolated Auto-Run worker (`launch_image_studio_on_colab`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `parse_image_studio_receipt_from_output`) pinned to browser profile slug `films_image_studio` with its own `_IMAGE_STUDIO_AUTORUN_STATE` / `_IMAGE_STUDIO_AUTORUN_LOCK` (zero collision with MiniMax `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`). |
| `notebooks/Qwen_Image_2_1_Studio.ipynb` (1,921 lines) | Tracked 4-cell A100 High-RAM (`gpuType: "A100"`, `machine_shape: "hm"`) live no-tunnel GCS worker notebook with stamped `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`). |
| `platodoom/gcs_storage.py` | Already includes `"image_studio/"` in `CANONICAL_GCS_PREFIXES` (L60), `_is_safe_wipe_target` `protected_prefixes` (L3688), and `_audit_preserved_counts` (L3699), guaranteeing `platodoom films wipe-videos --confirm-wipe` preserves `image_studio/` and `refs/` untouched. |
| `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json` | Already register `platodoom/image_studio.py` and `notebooks/Qwen_Image_2_1_Studio.ipynb` in the runtime bundle manifest. |
| `tests/test_fs037_part1_image_studio_engine.py` (1,583 lines) | Comprehensive Part 1 verification suite with pure-stdlib RGBA/RGB/JPEG/WebP generators and a linearizable loopback fake GCS HTTP server (`_LoopbackGCSState`, supporting `GET`/`HEAD`/`LIST(delimiter)`/`PUT(multipart + ifGenerationMatch 412)`/`POST(rewriteTo)`/`DELETE`). |

### 1.2 Active Part 2 Entry Points & Files to Modify
Only **two** production Python files require edits for Part 2 (plus new Part 2 tests):

1. **`platodoom/films.py` (21,274 lines)** — Hosts:
   - Mode registry (`CANONICAL_MODE_ORDER` L112, `FILMS_MODES_REGISTRY` L114–L177, `list_films_modes` L505, `resolve_films_mode` L585, `format_films_modes_text` L624).
   - Embedded Studio SPA HTML/CSS/JS (`_render_studio_html(csrf_token, port)` L4256–L17238).
   - Loopback HTTP server (`FilmsLocalServer` L17562–L20636) with host/origin/session-cookie/CSRF enforcement (`_guard_api` L18431–L18460), `/launch` handshake (L18469–L18494), `/auth/callback` (L18497–L18521), `/api/*` router (L18536–L20594), and `build_launch_url` (L18204–L18217).
   - Server lifecycle & CLI dispatcher (`ensure_films_server` L20732, `get_films_status` L20775, `stop_films_server` L20850, `format_films_status_text` L20886, `run_films_cli` L20925–L21274).
   - Note: `platodoom/cli.py` (L765–L768 & L864–L872) already forwards all `platodoom films ...` subcommands verbatim to `platodoom.films.run_films_cli(...)`, so **zero edits to `platodoom/cli.py`** are required.
2. **`platodoom/session.py` (9,483 lines)** — Hosts the interactive REPL `/films` slash-command parser & dispatcher (`if cmd == "/films":` L7643–L7798) and `/help` text (L7883).

### 1.3 Runtime & Verification Environment
- **Loopback security boundary:** `127.0.0.1` only; `Host` must be `127.0.0.1:<port>` or `localhost:<port>`; `Origin` must match loopback or be absent; `Sec-Fetch-Site` must be `same-origin` or `none`; all `/api/*` routes require `HttpOnly; SameSite=Strict` session cookie (`_SESSION_COOKIE_NAME`); all non-`GET`/`HEAD` `/api/*` routes require `X-Platodoom-CSRF` (`_CSRF_HEADER_NAME`, L91).
- **CSP header (`_send_html` L18373–L18381):**
  `default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; frame-ancestors 'none'`
  — Supports inline CSS/JS, `blob:` object URLs for drag-drop previews, and same-origin `/api/image-studio/media?path=...` image tags cleanly without CSP changes.
- **Playwright runtime availability:** `/opt/anaconda3/bin/python3` has Playwright installed (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and `/opt/anaconda3/bin/playwright` is present on PATH; Node `node --check` is also available (required by `tests/test_fs034_studio_declutter_and_previews.py` L361).

---

## 2. End-to-End Dataflow & Storage

### 2.1 Existing `platodoom films` Server & UI Dataflow
```text
CLI (`platodoom films [open|swap|image|modes|status|stop]`)
  └─▶ platodoom/cli.py (passthrough) ─▶ platodoom/films.py:run_films_cli()
REPL (`/films [open|swap|image|modes|status|stop]`)
  └─▶ platodoom/session.py (L7643) ──▶ ensure_films_server(workspace=..., channel_id=...)
                                          │
                                          ▼
                         FilmsLocalServer (`127.0.0.1:<port>`)
                           ├─ GET /launch?token=<tok>&... ──▶ Sets HttpOnly session cookie, 302 to /?<workspace|ws>=...
                           ├─ GET /auth/callback ───────────▶ Completes Drive OAuth PKCE, 302 to /?auth_notice=...&<workspace|ws>=...
                           ├─ GET / ────────────────────────▶ Renders _render_studio_html(csrf_token, port) (single inline <script>)
                           ├─ GET /api/status ──────────────▶ GCS readiness, colab_drive_auth, gemini/hf status, list_films_modes()
                           ├─ GET /api/files?include_videos=1&include_voices=1&include_asset_subfolders=1
                           │     └─▶ ChannelGCSStore.list_reference_files() ──▶ state.library.{people,scenes,assets,styles,...}
                           └─ /api/image-studio/* (NEW IN PART 2)
                                 └─▶ FilmsLocalServer._get_image_studio_store()
                                       └─▶ platodoom.image_studio.ImageStudioGCSStore(self._get_gcs_store(), config=..., env=...)
                                             └─▶ FilmsGCSStore ──▶ gs://<bucket>/image_studio/... & refs/...
```

### 2.2 `{GCS Single Source of Truth}` Storage Layout (`gs://<bucket>/image_studio/`)
Managed entirely by Part 1's `ImageStudioGCSStore` and `notebooks/Qwen_Image_2_1_Studio.ipynb`:
- `image_studio/session/active.json` — Live worker heartbeat & fencing doc (`state`, `session_id`, `worker_token`, `gpu_name`, `gpu_vram_gb`, `host_ram_gb`, `execution_mode`, `active_job_id`, `jobs_completed`, `idle_timeout_sec`, `idle_remaining_sec`, `updated_at`, `message`, `error`). Staleness threshold: `> 45.0s` (`SESSION_STALE_AFTER_SEC`).
- `image_studio/session/control.json` — Remote shutdown command (`{session_id, action: "shutdown", requested_at}`).
- `image_studio/uploads/<upload_id>/<sanitized_filename>` — Direct user-uploaded reference/edit images (PNG/JPEG/WebP `<= 25 MiB`, lossless alpha preserved; GCS custom metadata stores `platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_format`).
- `image_studio/jobs/<job_id>/job.json` — Authoritative job manifest, live step progress (`progress: {step_current, step_total, image_index, image_total, elapsed_sec, message}`), `cancel_requested`, `outputs`, `timings`, `error`.
- `image_studio/inbox/<job_id>.json` — Lightweight FIFO dispatch pointer (`O(waiting_jobs)` listing; written strictly AFTER `job.json`, deleted upon claim/cancel/reconcile).
- `image_studio/jobs/<job_id>/outputs/out_<NN>.png` — Lossless PNG/RGBA output assets written by the Colab worker.
- `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` — Latest GCS backup copy of the parameter-stamped launcher notebook; local copy staged at `<PLATODOOM_HOME>/staged_notebooks/image_studio/Qwen_Image_2_1_Studio.ipynb` (`0o600`).
- `refs/{people,scenes,assets/{props,weapons,vehicles},styles}/<filename>.png` — Target destination for zero-download server-side GCS `rewriteTo` promotion (`promote_output_to_reference_library`).

---

## 3. Existing Modules & Functions to Reuse (Zero Duplication)

### 3.1 Part 1 Public Contracts in `platodoom/image_studio.py` (Delegate, Do Not Duplicate)
- **Constants:**
  - `OFFICIAL_2K_ASPECT_RATIOS`, `OFFICIAL_1K_ASPECT_RATIOS`, `MAX_REFERENCE_IMAGES` (`10`), `DIM_MULTIPLE` (`32`), `MIN_SIDE_PX` (`512`), `MAX_SIDE_PX` (`2752`), `MAX_PIXEL_AREA` (`4_300_800`), `VALID_CONDITION_RESOLUTIONS` (`(1024, 1536, 2048)`), `MULTI_REF_COND_RES_THRESHOLD` (`4`), `MIN_INFERENCE_STEPS` (`10`), `MAX_INFERENCE_STEPS` (`60`), `DEFAULT_INFERENCE_STEPS` (`40`), `MIN_TRUE_CFG_SCALE` (`1.0`), `MAX_TRUE_CFG_SCALE` (`10.0`), `MIN_NUM_IMAGES` (`1`), `MAX_NUM_IMAGES` (`4`), `SESSION_STALE_AFTER_SEC` (`45.0`), `QWEN_IMAGE_MODEL_ID` (`"Qwen/Qwen-Image-2.1"`).
- **`ImageStudioGCSStore(gcs=None, *, config=None, env=None, now_fn=None)`** (L819–L1642):
  - `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` (L911)
    - Returns `{ok, configured, bucket, state, raw_state, effective_state, is_live, is_stale, age_sec, stale_after_sec, session, inbox_count, reconciled_job_ids, autorun, drive_auth}`.
    - Automatically handles `> 45s` staleness detection and OCC CAS `WORKER_LOST` job reconciliation.
  - `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]` (L996)
    - Delegates to `films_colab.launch_image_studio_on_colab(...)`.
    - Raises `FilmsError("DRIVE_AUTH_REQUIRED", ..., status_code=401, details={"session_id", "notebook_name", "download_url", "local_notebook_path", "gcs_notebook_uri"})` if Drive write auth is missing on `open_tab`.
    - Raises `FilmsValidationError` (`400`) on invalid `mode`, `idle_timeout_min`, `session_soft_limit_sec`, or unconfigured GCS.
    - Returns `{ok, mode, session_id, notebook_name, colab_url, download_url, drive_file_id, ..., autorun}` (plus `run_id` when `mode == "autorun"`).
  - `request_shutdown(*, session_id=None, stop_autorun=False) -> Dict[str, Any]` (L1020)
    - Writes `image_studio/session/control.json` (`action: "shutdown"`). Optionally stops local `films_image_studio` Auto-Run thread when `stop_autorun=True`.
    - Returns `{ok, session_id, action, control_path, requested_at, autorun_stopped}`.
  - `upload_reference_image(data: bytes, filename: str) -> Dict[str, Any]` (L1066)
    - Enforces magic bytes, `<= 25 MiB`, corrupt/unsupported format rejection (`UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`, `FILE_TOO_LARGE`) and lossless alpha detection (`has_alpha`).
    - Returns `{ok, upload_id, source_kind: "studio_upload", gcs_object_path, gcs_uri, filename, format, mime_type, size_bytes, width, height, has_alpha}`.
    - **HTTP glue note:** Does NOT attach `preview_url` — the HTTP handler MUST add `preview_url: f"/api/image-studio/media?path={urllib.parse.quote(res['gcs_object_path'], safe='')}"`.
  - `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` (L1200)
    - Enforces ALL §2 contracts fail-fast before GCS I/O (`EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES`, `INVALID_DIMENSIONS`, `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, `INVALID_STEPS`, `INVALID_CFG_CONFIGURATION`, `INVALID_NUM_IMAGES`, `INVALID_SEED`, `INVALID_KV_CACHE_SETTING`, `REFERENCE_NOT_FOUND`), resolves missing ref dims/alpha from GCS metadata or raw bytes, writes `job.json` FIRST and `inbox/<job_id>.json` SECOND.
    - Returns `{ok, job, job_object_path, inbox_object_path}`.
  - `list_jobs(*, limit: int = 50) -> Dict[str, Any]` (L1318)
    - Returns `{ok, jobs, count, limit}` sorted newest-first using a single `delimiter="/"` listing + bounded parallel reads.
  - `get_job(job_id: str) -> Dict[str, Any]` (L1309)
    - Returns `{ok, job}` or raises `404 JOB_NOT_FOUND` / `400 INVALID_JOB_ID`.
  - `cancel_job(job_id: str) -> Dict[str, Any]` (L1361)
    - OCC CAS cancel: immediate `cancelled` + inbox delete if `queued`; sets `cancel_requested=True` if `running`; idempotent if already `cancelled`; `409 JOB_ALREADY_TERMINAL` if `completed`/`failed`.
    - Returns `{ok, job, cancelled_immediately}`.
  - `delete_job(job_id: str) -> Dict[str, Any]` (L1416)
    - Deletes `inbox/<job_id>.json` and objects strictly under `image_studio/jobs/<job_id>/` (never touches `refs/` or `uploads/`).
    - Returns `{ok, job_id, deleted_count, deleted_objects}`.
  - `promote_output_to_reference_library(job_id, *, output_index=0, category, asset_subfolder=None, filename=None, conflict_policy=DEFAULT_CONFLICT_POLICY) -> Dict[str, Any]` (L1463)
    - Performs server-side GCS `rewriteTo` copy into `refs/{people,scenes,assets/<sub_folder>,styles}/<clean>.png`.
    - Returns `{ok, job_id, output_index, category, asset_subfolder, source_gcs_path, destination_gcs_path, filename, gcs_uri, conflict_mode, size_bytes, has_alpha}`.
  - `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` (L1634)
    - Enforces `validate_media_proxy_path` (`400 INVALID_MEDIA_PATH` on empty/traversal/bad chars, `403 FORBIDDEN_MEDIA_PATH` outside `image_studio/` and `refs/`), reads up to `25 MiB` via `gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)`, returns `(raw_bytes, meta)` where `meta` includes `content_type`, `generation`, `size`, `object_path`.

### 3.2 Part 1 Public Contracts in `platodoom/films_colab.py` (Reuse Directly)
- `IMAGE_STUDIO_NOTEBOOK_NAME = "Qwen_Image_2_1_Studio.ipynb"` (L4130)
- `IMAGE_STUDIO_BACKING_NOTEBOOK = "notebooks/Qwen_Image_2_1_Studio.ipynb"` (L4131)
- `IMAGE_STUDIO_GCS_LAUNCHER_PATH = "image_studio/launchers/Qwen_Image_2_1_Studio.ipynb"` (L4133)
- `resolve_staged_image_studio_notebook_path(filename=IMAGE_STUDIO_NOTEBOOK_NAME, *, env=None) -> Path` (L4341) — Validates filename (rejects `/`, `\`, `..`, control chars, non-`.ipynb` with `400 INVALID_FILENAME`) and returns `(<PLATODOOM_HOME> / "staged_notebooks" / "image_studio" / filename).resolve()`.
- `get_image_studio_colab_autorun_status() -> Dict[str, Any]` (L4544)
- `stop_image_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]` (L4560)

### 3.3 Existing Helpers in `platodoom/films.py` to Reuse
- **Upload streaming:** `_stream_upload_to_temp_files(rfile, content_type, content_length, *, max_body_bytes, max_file_bytes, fallback_filename)` (L3956–L4194) — Supports BOTH `multipart/form-data` and raw binary uploads in `<= 256 KiB` chunks into `0o600` temp files with strict size limits (`MAX_UPLOAD_BODY_BYTES`, `MAX_UPLOAD_FILE_BYTES`). Caller MUST unlink temp files in `finally:`.
- **MIME fallback:** `_infer_mime_from_bytes(data, fallback="image/png")` (L1873).
- **HTTP security & responses (inside `FilmsRequestHandler`):**
  - `_guard_api(require_csrf=(method not in ("GET", "HEAD")))` (L18431 & L18537) — Automatically wraps EVERY route under `if route.startswith("/api/"):`, enforcing Host, Origin, `Sec-Fetch-Site`, session cookie, and `X-Platodoom-CSRF` on `POST`/`DELETE`.
  - `_read_json_body()` (L18407), `_send_json(status, payload)` (L18361), `_send_bytes(status, body, content_type=..., extra_headers=...)` (L18344).
  - Automatic structured error translation at L20595–L20612 (`except FilmsError as exc` and duck-typed `to_payload()`/`status_code` for `GCSStorageError`).
- **Studio JS utilities (inside `_render_studio_html` L6870–L17238):**
  - `apiFetch(path, opts)` (L6988) — Automatically injects `X-Platodoom-CSRF` for non-GET/HEAD requests and throws structured `err` with `err.status`, `err.code`, `err.payload`.
  - `showAlert(msg, kind, opts)` (L6917) — Supports `opts.linkUrl`, `opts.linkLabel`, `opts.actionLabel`, `opts.onAction`, `opts.persistent`, `opts.autoHideMs`.
  - `openColabTabWithFallback(colabUrl, preopenedTab)` (L6972) — Handles synchronous tab pre-open + popup-blocker fallback toast.
  - `beginGoogleSignIn(selectAccount)` (L7999) — Initiates Drive OAuth flow (`/api/auth/start`).
  - `isGcsReady()` (L7014), `loadLibrary()` (L7180), `state.library` (`people`, `scenes`, `assets`, `styles`), `state.assetSubfolders` (`props`, `weapons`, `vehicles`), `fmtBytes(n)`, `fmtDate(iso)`.
- **FS-034 Utility-Only CSS Tokens & Classes (L4267–L5564):**
  - Variables: `--bg`, `--bg-elev`, `--bg-card`, `--bg-hover`, `--bg-inset`, `--border`, `--border-strong`, `--text`, `--text-dim`, `--text-muted`, `--crimson`, `--crimson-bright`, `--crimson-soft`, `--green`, `--green-soft`, `--amber`, `--amber-soft`, `--blue`, `--blue-soft`, `--violet`, `--violet-soft`, `--orange`, `--orange-soft`, `--xenon`, `--radius`, `--mono`, `--sans`.
  - Reusable classes: `.workspace-bar`, `.ws-tabs`, `.ws-tab`, `.panel`, `.panel-header`, `.panel-title`, `.panel-body`, `.studio-grid`, `.field`, `.btn`, `.btn-primary`, `.btn-ghost`, `.btn-danger`, `.btn-success`, `.btn-amber`, `.btn-blue`, `.btn-violet`, `.btn-colab`, `.btn-autorun`, `.btn-sm`, `.btn-xs`, `.status-pill`, `.dot`, `.dot.online`, `.dot.warn`, `.dot.tally`, `.badge`, `.meta-chip`, `.dropzone`, `.modal-backdrop`, `.modal-card`, `.modal-header`, `.modal-body`, `.modal-footer`, `.accordion-panel`, `.accordion-trigger`, `.empty-state`.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/films.py` — Mode Registry, Deep-Link URL & CLI Integration (§3.3, §7.1)
1. **Mode Registry (L112–L177, L505–L645):**
   - Update `CANONICAL_MODE_ORDER = ("default", "swap", "image")`.
   - Add `"image"` entry to `FILMS_MODES_REGISTRY` pointing to `backing_notebook: "notebooks/Qwen_Image_2_1_Studio.ipynb"`, `notebook_name: "Qwen_Image_2_1_Studio.ipynb"`, `command: "/films image"`, `cli_command: "platodoom films image"`, 40-step Full BF16 `Qwen/Qwen-Image-2.1` sampling profile, `active_adapter_stack: []`, `sam_verification_required: False`.
   - Update `format_films_modes_text()` (L644) footer hint to mention `/films image` / `platodoom films image`.
   - Update `get_status_payload()` (L18280) to include `"image_studio_notebook": "notebooks/Qwen_Image_2_1_Studio.ipynb"` alongside the 4 MiniMax notebooks.
   - Update `format_films_status_text()` (L20906) to display workspace line when `status.get("workspace") == "image"`.
2. **Deep-Linking (`?workspace=image`) — Critical Subtlety Across 4 Places:**
   - `FilmsLocalServer.build_launch_url(workspace=..., channel_id=...)` (L18204–L18217): Currently only allows `("channels", "knightcore", "library")` and encodes `ws=`. Extend for `"image"`: when `ws == "image"`, emit `workspace=image` FIRST in query params (`http://127.0.0.1:<port>/launch?workspace=image&token=<tok>`) so `launch_url` literally contains `?workspace=image` (satisfying both substring and query-param checks in §7.1!) while keeping existing `ws=` behavior intact for `channels`/`knightcore`/`library`.
   - `GET /launch` handler (L18469–L18494): Read `ws_q = str(query.get("workspace") or query.get("ws") or "").strip().lower()`. If `ws_q == "image"`, redirect to `/?workspace=image` (setting session cookie). Keep `ws=` redirect for `("channels", "knightcore", "library")`.
   - `GET /auth/callback` handler (L18497–L18521): Accept `ret_ws == "image"` and append `("workspace", "image")` so completing `"Connect Google Drive"` from `Image Studio` lands back on the `Image Studio` tab!
   - Client JS startup (L17187–L17210) & `beginGoogleSignIn()` (L7999–L8015):
     - Read `const wsParam = (qs.get("workspace") || qs.get("ws") || "").trim().toLowerCase();` — if `wsParam === "image"`, call `setStudioWorkspace("image")` and return early!
     - Fix `beginGoogleSignIn()` (currently checks unset `state.workspace` and always sends `return_ws: "channels"`) to send `kcState.activeWorkspace === "image" ? "image" : (kcState.activeWorkspace === "knightcore" ? "channels" : "library")`.
3. **CLI Dispatch (`run_films_cli`, L20925–L21225):**
   - Recognize `"image"` token (`elif low == "image": action = "image"`).
   - When `action == "image"`, set `target_workspace = "image"` and pass to `ensure_films_server(..., workspace=target_workspace, channel_id=target_channel)`.
   - Existing `open`, `swap`, `modes`, `status`, `stop`, `init-gcs`, `migrate-gcs`, `wipe-videos` remain 100% unchanged; scripted `platodoom films image --no-open --json` already hits the fast return path at L21238 (`<= 500 ms`).

### 4.2 `platodoom/session.py` — REPL `/films image` Integration (§3.3)
- In `if cmd == "/films":` (L7643–L7798):
  - Parse `elif low_t == "image": films_action = "image"` inside the token loop (L7666).
  - Map `elif films_action == "image": target_workspace = "image"` alongside the `if films_action == "swap":` block (L7740–L7774).
  - Include `"workspace": target_workspace` in the return payload (L7791) alongside `"action": films_action`, `"channel_id": target_channel`, `"films": st`.
  - Update `/help` text (L7883) from `/films [open|swap|status|stop|modes]` to `/films [open|swap|image|status|stop|modes]`.

### 4.3 `platodoom/films.py` — `FilmsLocalServer` Wiring & All 12 `/api/image-studio/*` Routes (§4.2)
1. **`FilmsLocalServer` store/testability wiring (L17572–L17680):**
   - Accept optional `image_studio_worker_fn: Optional[Callable[..., Any]] = None` and `image_studio_now_fn: Optional[Callable[[], float]] = None` kwargs on `FilmsLocalServer.__init__` (mirroring `colab_worker_fn`, `batch_worker_fn`, `drive_sync_fn`).
   - Add lazy `_image_studio_store: Any = None` and `_get_image_studio_store() -> ImageStudioGCSStore` (lazy-importing `platodoom.image_studio.ImageStudioGCSStore`, passing `self._get_gcs_store()`, `config=self._config_override`, `env=self.env`, `now_fn=self._image_studio_now_fn`).
   - Clear `self._image_studio_store = None` inside `_reset_gcs_clients()` (L17673) so GCS bucket reconfiguration takes effect immediately.
   - Add a helper `_enrich_image_studio_job(job_doc: Mapping[str, Any]) -> Dict[str, Any]` that clones the job dict and injects proxied loopback URLs on every `references[i]` (`preview_url: /api/image-studio/media?path=<encoded>`) and every `outputs[i]` (`preview_url: /api/image-studio/media?path=<encoded>`, `download_url: /api/image-studio/media?path=<encoded>&download=1`).
   - **Important lifecycle note (`FilmsLocalServer.stop()`, L17629):** Do **NOT** force-shutdown the remote GCS Colab session on local server stop (preserves §3.1 #3 / §6 #15 automatic warm re-discovery across local Studio restarts). Only local `stop_episode_colab_autorun` is currently stopped; verify whether stopping local `films_image_studio` Auto-Run thread on server stop should happen or be left to explicit shutdown — note `worker_thread` is a daemon thread so server teardown stays `<= 1.0 s` either way.
2. **All 12 Authenticated `/api/image-studio/*` Routes (inside `if route.startswith("/api/"):` in `_dispatch`, L18536–L20594):**
   Every route automatically inherits `_guard_api(require_csrf=(method not in ("GET", "HEAD")))`:
   - **`GET /api/image-studio/status`** — Calls `owner._get_image_studio_store().get_session_status(reconcile_stale_jobs=True)` and returns `200`.
   - **`POST /api/image-studio/session/boot`** — Reads JSON body `{mode?, idle_timeout_min?, session_soft_limit_sec?, headless?}` and calls `store.boot_session(..., worker_fn=owner._image_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)`. Returns `200` (or structured `401 DRIVE_AUTH_REQUIRED` with `details.download_url`, or `400` validation error via `FilmsError`).
   - **`POST /api/image-studio/session/shutdown`** — Reads optional JSON body `{session_id?, stop_autorun?, stop_autorun_only?}`. If `stop_autorun_only` is True, calls `stop_image_studio_colab_autorun(wait_sec=1.0)` directly without writing `control.json`; otherwise calls `store.request_shutdown(session_id=..., stop_autorun=bool(body.get("stop_autorun", False)))` (and if `stop_autorun` is omitted while `autorun.active` is True, note §4.2 says "Writes `image_studio/session/control.json` (`action: 'shutdown'`) for the active `session_id` (and signals local Auto-Run stop if active)" — wait: leaving `stop_autorun` controllable via boolean with clean default ensures both clean `runtime.unassign()` receipt capture and immediate browser stop work cleanly!).
   - **`POST /api/image-studio/uploads`** — Streams multipart OR raw binary body via `_stream_upload_to_temp_files(..., max_body_bytes=MAX_UPLOAD_BODY_BYTES, max_file_bytes=MAX_UPLOAD_FILE_BYTES, fallback_filename=...)` (extracting filename from multipart part or `X-Platodoom-Filename` / `?filename=`), reads temp file bytes (unlinking in `finally:`), delegates to `store.upload_reference_image(raw_bytes, filename)`, attaches `preview_url: f"/api/image-studio/media?path={urllib.parse.quote(res['gcs_object_path'], safe='')}"`, returns `200`.
   - **`GET /api/image-studio/jobs`** — Parses optional `?limit=` int (default `50`), calls `store.list_jobs(limit=limit)`, enriches every job via `_enrich_image_studio_job`, returns `200`.
   - **`POST /api/image-studio/jobs`** — Reads JSON body, calls `store.create_job(body)`, enriches `res["job"]`, returns `200` (or `201` — note all other POST creation routes in `films.py` return `200` with `{"ok": True, ...}`, check client `resp.ok` which accepts both `200` and `201`).
   - **`GET /api/image-studio/jobs/<job_id>`** — Matches `r"/api/image-studio/jobs/([^/]+)"`, calls `store.get_job(jid)`, enriches `res["job"]`, returns `200`.
   - **`POST /api/image-studio/jobs/<job_id>/cancel`** — Matches `r"/api/image-studio/jobs/([^/]+)/cancel"`, calls `store.cancel_job(jid)`, enriches `res["job"]`, returns `200`.
   - **`DELETE /api/image-studio/jobs/<job_id>`** — Matches `r"/api/image-studio/jobs/([^/]+)"`, calls `store.delete_job(jid)`, returns `200`.
   - **`POST /api/image-studio/jobs/<job_id>/promote`** — Matches `r"/api/image-studio/jobs/([^/]+)/promote"`, reads JSON body `{output_index?, category, asset_subfolder?, filename?, conflict_policy?}`, calls `store.promote_output_to_reference_library(...)` (defaulting `conflict_policy` to `owner._get_default_conflict_policy()`), invalidates `owner.thumbnail_cache` for both `destination_gcs_path` and `encode_object_id(destination_gcs_path)`, attaches `thumbnail_url` / `preview_url`, returns `200`.
   - **`GET / HEAD /api/image-studio/media?path=<gcs_object_path>`** — Reads `query.get("path", "")`, calls `store.read_media_bytes(raw_path)` (enforcing `400 INVALID_MEDIA_PATH` / `403 FORBIDDEN_MEDIA_PATH`), determines `Content-Type` from `meta.get("content_type")` or `_infer_mime_from_bytes(raw_bytes, "image/png")`, sets `Cache-Control: private, max-age=300` (or `private, max-age=60` for `refs/`), and when `query.get("download") in ("1", "true", "yes")` sets `Content-Disposition: attachment; filename="<safe_name>"`.
   - **`GET /api/image-studio/notebook/<filename>`** — Matches `r"/api/image-studio/notebook/([^/]+)"`, validates via `resolve_staged_image_studio_notebook_path(fname, env=owner.env)`, reads local `0o600` file (with fallback to GCS `image_studio/launchers/<fname>` if absent locally, else `404 NOTEBOOK_NOT_FOUND`), sends bytes with `Content-Type: application/x-ipynb+json`, `Cache-Control: no-store`, `Content-Disposition: attachment; filename="<safe_name>"`.

### 4.4 `platodoom/films.py` — 3rd Top-Level `Image Studio` Workspace Tab UI (`_render_studio_html`, L4256–L17238)
1. **Top-Level `.workspace-bar` (L5611–L5619):**
   - Add 3rd tab button right beside `wsTabRefs` and `wsTabKnightcore`:
     ```html
     <button id="wsTabImageStudio" type="button" class="ws-tab" role="tab" aria-selected="false" data-ws="image">Image Studio</button>
     ```
2. **New Top-Level View Container `<section id="imageStudioView" ...>` (insert between `</section>` of `knightcoreChannelView` at L6737 and `</main>` at L6738, hidden by default `style="display:none;flex-direction:column;gap:16px;"`):**
   - **Top Session Control Bar:**
     - Live Session Status Pill (`Offline` / `Offline (Session Lost)` / `Booting` / `Downloading Model (33.2 GB)` / `Loading Pipeline` / `Ready · <GPU> (<VRAM> GB)` / `Generating (Step k/40)` / `Shutting Down`).
     - Idle timeout selector (`5..180` min, default `30m`), **`Boot & Open in Colab ↗`** (`btn-colab`), **`Boot & Auto-Run ▶`** (`btn-autorun`), 1-click `.ipynb` download link once staged, **`Shut Down GPU`** (`btn-danger`, visible when live), **`Open Colab Tab ↗`** (when opened via Drive), **`Stop Auto-Run Browser`** (when `autorun.active`).
     - Compact governance pill: `Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License`.
   - **Reference & Edit Image Tray (`0..10` Ordered Slots):**
     - Displays numbered slots `<image1>`..`<image10>` with thumbnail (checkered backdrop for RGBA), pixel dimensions (`W×H`), `RGBA` badge when `has_alpha`, filename, Move Left / Move Right reorder buttons, Remove button, and clickable `<imageN>` tag chip that inserts `<imageN>` at the prompt textarea cursor whenever `N >= 2`.
     - **Pick from Reference Library** inline picker with category filter tabs (`People`, `Scenes`, `Assets`, `Styles`) reading directly from `state.library` (`GET /api/files` — zero duplicate upload!).
     - **Direct Upload / Drag-and-Drop** dropzone + file input posting to `POST /api/image-studio/uploads` (preserving RGBA alpha, displaying preview immediately).
     - Dynamic 1-line mode hint adapting to `N = 0` (T2I), `N = 1` (Single-Image Edit, no `<image1>` tag needed), `N >= 2` (Multi-Reference `N/10`, use `<image1>`, `<image2>`, ...).
   - **Prompt & Generation Controls Panel:**
     - Prompt textarea (required).
     - Resolution Tier toggle: **`2K Native`** (default) vs **`1K Fast`**.
     - Aspect Ratio selector: `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16` displaying exact pixel dimensions (from `OFFICIAL_2K_ASPECT_RATIOS` / `OFFICIAL_1K_ASPECT_RATIOS`), PLUS dynamic **`Match <imageK>`** options whenever `N >= 1` (auto-selected to `Match <image1>` when entering edit mode or clicking `Edit This Image`, with live JS dimension preview matching `compute_match_image_dimensions` formula!).
     - **`Transparent Background (RGBA)`** checkbox (default OFF, clearly indicating Qwen official RGBA format + transparent PNG).
     - Variations count (`1..4`, default `1`) and Seed input (`Random` default or explicit integer).
     - Collapsible **Advanced** drawer: `Steps` (`10..60`, default `40`), `true_cfg_scale` (`1.0` default = OFF; `> 1.0` enables `Negative Prompt` textarea with `2× render time` note), `Condition Image Resolution` (`1024` default; `1536`/`2048` enabled ONLY when `1 <= N <= 3`, auto-capped/disabled at `1024` when `N >= 4`).
     - Primary Submit button (`Generate Image` when `N === 0` / `Run Edit` when `N >= 1`) + Active Job Progress Banner (`Queued` / `Running · Image i/m · Step k/total · Xs elapsed` + **`Cancel Job`** button).
   - **Output Gallery & Iterative Editing / Library Promotion:**
     - Reverse-chronological list of recent jobs from `GET /api/image-studio/jobs`, showing output PNG thumbnails over a subtle **checkered transparency backdrop**, prompt, exact `W×H`, seed, steps, elapsed duration, and status badge (`queued`, `running`, `completed`, `cancelled`, `failed`).
     - Clicking any output opens a crisp full-size **in-app Lightbox Modal** (checkered backdrop for RGBA, Escape/backdrop click to close).
     - Per-output one-click actions:
       - **`Edit This Image`** — Loads output into Slot 1 (`<image1>`), clears prior slots, selects `Match <image1>`, focuses prompt box.
       - **`Add as Reference`** — Appends output to next available slot (`<= 10`) without clearing existing slots.
       - **`Save to Reference Library`** — Opens compact inline popover/modal to pick category (`people`, `scenes`, `assets` + `props`/`weapons`/`vehicles`, `styles`), optional filename, and conflict policy, calls `POST /api/image-studio/jobs/<job_id>/promote`, and immediately triggers `loadLibrary()` so `Reference Library` and `Channels Studio` reflect the new asset immediately!
       - **`Download PNG`** — Direct download link via `output.download_url` (`/api/image-studio/media?path=...&download=1`).
       - **`Delete Job`** — Calls `DELETE /api/image-studio/jobs/<job_id>` and refreshes gallery.
3. **Workspace Switching & Polling Lifecycle (`setStudioWorkspace(mode)` at L9498–L9515):**
   - Support 3 workspaces: `"refs"`, `"knightcore"` (alias `"channels"`), and `"image"`.
   - Toggle visibility of `referenceLibraryView`, `knightcoreChannelView`, and `imageStudioView` plus `.active` / `aria-selected` on `wsTabRefs`, `wsTabKnightcore`, and `wsTabImageStudio`.
   - Also fix L9512 (`state.status.connected` → `isGcsReady()`) so switching back to `Reference Library` always refreshes newly promoted images!
   - **Strict Polling Isolation (§5.2):**
     - Start Image Studio polling ONLY when `activeWorkspace === "image"`: poll `/api/image-studio/status` every `3000 ms` AND poll active `queued`/`running` job (`/api/image-studio/jobs/<id>`) every `2000 ms` (refreshing full job list when a job completes/cancels/fails).
     - Immediately `clearTimeout` / pause ALL Image Studio polling timers when switching away to `"refs"` or `"knightcore"`!
4. **FS-034 Regression Guardrails (MUST NOT BREAK `tests/test_fs034_studio_declutter_and_previews.py`!):**
   - Keep **exactly 1 `<script>` block** in `_render_studio_html`, valid under `node --check`.
   - NEVER include any literal banned string from `test_fs034_studio_declutter_and_previews.py` L368–L468 in the new Image Studio HTML or JS — in particular avoid `"PNG · JPEG · WebP"` (use e.g. `"PNG, JPEG, or WebP"`), `"Target GCS Path:"`, `"Studio Modes:"`, `"<footer"`, `"< 10 ms"`, etc.
   - Keep all 32 existing FS-034 required markers and existing `Reference Library` & `Channels Studio` controls 100% untouched.

### 4.5 Upstream Callers & Downstream Consumers
- **Upstream callers:**
  - `platodoom/cli.py` (`platodoom films image|modes|status|stop|open|swap`) → `platodoom.films.run_films_cli` (no edit needed).
  - `platodoom/session.py` (`/films image|modes|status|stop|open|swap`) → `platodoom.films.ensure_films_server`, `list_films_modes`, `format_films_modes_text` (edit required for `image`).
- **Downstream consumers:**
  - `platodoom/image_studio.py` (`ImageStudioGCSStore`) — consumed by `FilmsLocalServer` `/api/image-studio/*` routes.
  - `platodoom/films_colab.py` (`resolve_staged_image_studio_notebook_path`, `stop_image_studio_colab_autorun`, `launch_image_studio_on_colab`) — consumed by `ImageStudioGCSStore` and `/api/image-studio/notebook/<filename>`.
  - `platodoom/channels.py` (`ChannelGCSStore.list_reference_files`) — consumed unchanged by `GET /api/files` (Image Studio Reference Library picker reads `state.library`) and automatically picks up PNGs promoted to `refs/{people,scenes,assets,styles}/`.
  - `notebooks/Qwen_Image_2_1_Studio.ipynb` — consumes GCS `image_studio/inbox/<job_id>.json`, `image_studio/jobs/<job_id>/job.json`, and `image_studio/session/control.json`, and produces `image_studio/session/active.json` and `image_studio/jobs/<job_id>/outputs/out_<NN>.png`.
