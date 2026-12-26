# Implementation Blueprint (Auto-Bridged Stage 2 for FS-037 Part 2 Run `20261226T054912-244-vk1o`)

## FS-037 PART 2 OF 2 Governance, API/UI/CLI Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`). Reuse Part 1 (`platodoom/image_studio.py` and `platodoom/films_colab.py`) cleanly rather than duplicating domain validators or GCS logic inside `platodoom/films.py`.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1):**
  - **IN SCOPE (§3.2, §3.3, §4.2, §6, §7.1–§7.3):**
    1. **Loopback HTTP API Routes (`/api/image-studio/*`) in `platodoom/films.py` (§4.2):**
       - Inherit existing loopback `127.0.0.1` session cookie + `X-Platodoom-CSRF` protection on every mutating route (`POST`, `DELETE`).
       - Wire all 12 specified routes cleanly onto Part 1's `ImageStudioGCSStore` & `films_colab` functions: `GET /api/image-studio/status`, `POST /api/image-studio/session/boot`, `POST /api/image-studio/session/shutdown`, `POST /api/image-studio/uploads` (preserving native RGBA PNG/WebP bytes, `<= 25 MiB`, fail-fast via `inspect_image_payload`), `GET /api/image-studio/jobs`, `POST /api/image-studio/jobs`, `GET /api/image-studio/jobs/<job_id>`, `POST /api/image-studio/jobs/<job_id>/cancel`, `DELETE /api/image-studio/jobs/<job_id>`, `POST /api/image-studio/jobs/<job_id>/promote`, `GET /api/image-studio/media?path=<gcs_object_path>` (strictly scoped to `image_studio/` and `refs/`, rejecting `..` or outside prefixes with HTTP `400`/`403`), and `GET /api/image-studio/notebook/<filename>` (serving `0o600` staged `.ipynb`).
    2. **3rd Top-Level Workspace Tab (`Image Studio`) in `platodoom/films.py` HTML/CSS/JS (§3.2):**
       - Add **`Image Studio`** tab alongside `Reference Library` and `Channels Studio` (`?workspace=image` deep link supported); keep layout crisp and utility-only per FS-034.
       - **Top Session Control Bar:** Live session status pill (`Offline` / `Booting` / `Downloading Model (33.2 GB)` / `Loading Pipeline` / `Ready · <GPU> (<VRAM> GB)` / `Generating (Step k/40)` / `Shutting Down`), `Boot & Open in Colab ↗`, `Boot & Auto-Run ▶`, idle timeout selector (`5..180m`, default `30m`), 1-click `.ipynb` download link once staged, `Shut Down GPU` (and `Open Colab Tab ↗` / `Stop Auto-Run Browser` when live), plus non-blocking `Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License` badge/tooltip.
       - **Reference & Edit Image Tray (`0..10` Ordered Slots):** `<image1>..<image10>` numbered chips with thumbnails, dimensions, RGBA badge, move-left/move-right reorder controls updating tags immediately, click-to-insert `<imageN>` into prompt when `N >= 2`, inline Reference Library picker (`people`/`scenes`/`assets`/`styles`), drag-and-drop/file upload preserving RGBA, and contextual `N=0 / N=1 / N>=2` prompt guidance hint (never `<image1>` for single-image edits; mandatory `<image1>..<imageN>` for `N >= 2`).
       - **Prompt & Generation Controls:** Prompt textarea, `2K Native` (default) vs `1K Fast` toggle, official aspect ratios (`1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16` displaying exact pixel dims) + dynamic `Match <imageK>` option(s) when `N >= 1` (defaulting to `Match <image1>` on edit), `Transparent Background (RGBA)` toggle, Variations (`1..4`, default `1`), Seed (`Random` or explicit int), collapsible Advanced drawer (`Steps 10..60` default `40`, `true_cfg_scale` default `1.0` + `Negative Prompt` with `2x render time` note, `Condition Image Resolution` `1024`/`1536`/`2048` capped at `1024` when `N >= 4`), primary `Generate Image` / `Run Edit` button (supports queue-before-boot & FIFO queueing), and active job live progress banner (`Step k/N`) with `Cancel Job` button.
       - **Output Gallery & Iteration Loop:** Reverse-chronological job list with checkered backdrop behind transparent RGBA outputs, full-size lightbox preview, and per-output actions: **`Edit This Image`** (loads into Slot 1 + sets `Match <image1>` + focuses prompt), **`Add as Reference`** (appends up to 10 slots), **`Save to Reference Library`** (`people`/`scenes`/`assets`+subfolder/`styles`, filename + conflict policy, immediately refreshes Reference Library), **`Download PNG`**, and **`Delete Job`**.
       - **Tab-Scoped Polling Hygiene:** Poll `/api/image-studio/status` (`3s`) and active job progress (`2s`) ONLY while the `Image Studio` tab is active; pause cleanly when switching to `Reference Library` or `Channels Studio`.
    3. **CLI & REPL `/films image` Integration (`platodoom/films.py`, `platodoom/session.py`) (§3.3):**
       - Register `'image'` in `CANONICAL_MODE_ORDER` and `FILMS_MODES_REGISTRY` pointing to `notebooks/Qwen_Image_2_1_Studio.ipynb`.
       - Support `platodoom films image [--port <n>] [--no-open] [--json]` in `run_films_cli` and `/films image` in `platodoom/session.py`, launching directly to `?workspace=image` within `<= 500 ms` (`--no-open --json`), preserving all existing `/films` & `/films swap` behaviors.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT re-architect Part 1's notebook or GCS schemas (only tiny non-breaking import/export adjustments if genuinely required); zero edits to `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/repl.py`, `platodoom/cli.py`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..036*.mts`, `.sandcastle/scan-plan-implement-fs037-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`, run comprehensive `pytest` suites (`tests/test_fs037_part2_films_api_and_ui.py` covering all 12 `/api/image-studio/*` routes, CSRF enforcement, traversal rejection, RGBA upload & promotion roundtrips, CLI `platodoom films image --no-open --json`, `platodoom films modes --json`, REPL `/films image`, plus regression `tests/test_fs034_studio_declutter_and_previews.py` and `tests/test_fs037_part1_image_studio_engine.py`), AND boot a real local `FilmsLocalServer` with an isolated fake/local GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): 3rd `Image Studio` tab rendering & `?workspace=image` deep link, session status/boot/shutdown controls, `0..10` reference slot tray + Reference Library picker + RGBA upload + reorder + `<imageN>` tag insertion + contextual hints, 2K/1K & `Match <imageK>` dimension updates, RGBA toggle & checkered output gallery preview, `Edit This Image` / `Add as Reference` / `Save to Reference Library`, and untouched `Reference Library` + `Channels Studio` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_037.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T054912-244-vk1o/refined-specification.md`, `wayfinder/20261226T054912-244-vk1o/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T054912-244-vk1o/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-037 Part 2 of 2

**Run ID:** `20261226T054912-244-vk1o`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; unified handoff to single Stage 3 implementer `architecture-implementer`)  
**Target Scope:** FS-037 Part 2 of 2 — Loopback HTTP API (`/api/image-studio/*`), 3rd Top-Level `Image Studio` Workspace Tab UI (`_render_studio_html`), CLI/REPL `/films image` Mode Integration, and Live Local + Playwright Verification  
**Authoritative References:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T054912-244-vk1o/wayfinder/20261226T054912-244-vk1o/refined-specification.md) (FS-037 §2, §3.1–§3.3, §4.1–§4.2, §5.2, §6, §7.1–§7.3)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T054912-244-vk1o/wayfinder/20261226T054912-244-vk1o/codebase-map.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T054912-244-vk1o/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Architectural Invariants, Scope Boundaries & Zero-Duplication Mandate

### 1.1 Production Files Modified vs. Strictly Untouched
Part 2 builds strictly atop merged Part 1 (`platodoom/image_studio.py`, `platodoom/films_colab.py` L4125–L5272, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/gcs_storage.py`, `platodoom/bundle.py`). Only **two** production Python files are modified, plus one new comprehensive Part 2 test suite:

| File | Action | Exact Responsibility |
|---|---|---|
| `platodoom/films.py` | **Modify** | 1) Mode registry (`"image"` in `CANONICAL_MODE_ORDER` & `FILMS_MODES_REGISTRY`), `?workspace=image` deep-linking across `build_launch_url`/`/launch`/`/auth/callback`/SPA boot, and `run_films_cli` `"image"` action.<br>2) `FilmsLocalServer` Image Studio store wiring + all 12 authenticated loopback `/api/image-studio/*` routes delegating 100% to `platodoom.image_studio.ImageStudioGCSStore` and `platodoom.films_colab`.<br>3) 3rd top-level `Image Studio` workspace tab UI (HTML/CSS/JS) inside `_render_studio_html`, with tab-scoped polling hygiene and zero FS-034 regressions. |
| `platodoom/session.py` | **Modify** | Parse `/films image` inside `if cmd == "/films":`, route `workspace="image"` to `ensure_films_server`, return `"workspace": target_workspace`, and update `/help` line. |
| `tests/test_fs037_part2_films_api_and_ui.py` | **Create** | Full Part 2 verification suite covering all 12 `/api/image-studio/*` routes, loopback CSRF/cookie/traversal security, §2 validation pass-through, RGBA upload/promotion roundtrips, CLI `platodoom films image` / `modes`, REPL `/films image`, and FS-034 + Part 1 compatibility. |

**Strictly Untouched (Zero Edits Permitted):**
- `platodoom/cli.py` (already forwards all `platodoom films ...` subcommands verbatim to `platodoom.films.run_films_cli`).
- `platodoom/image_studio.py`, `platodoom/films_colab.py`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/gcs_storage.py`, `platodoom/bundle.py` (Part 1 foundation is complete and already merged; Part 2 delegates to it without duplicating any validator, alpha detector, dimension calculator, or GCS CAS logic).
- `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/repl.py`.

### 1.2 Core Architectural Guardrails (`RULE[user_global]` & FS-034)
1. **Zero Eager Heavy Imports:** `platodoom/films.py` MUST lazy-import `platodoom.image_studio` and `platodoom.films_colab` inside `_get_image_studio_store()` and route handlers so cold server start and `platodoom films image --no-open --json` remain strictly `<= 500 ms`.
2. **Fail Fast, Never Mask Failures:** Never silently clamp invalid API dimensions, never silently coerce invalid non-integer JSON parameters into defaults, never swallow `DRIVE_AUTH_REQUIRED` into `#create=true`, never strip RGBA alpha channels, and never mask stale (`> 45s`) Colab sessions as `"Ready"`.
3. **Zero Tunnel, Pure `{GCS Single Source of Truth}`:** All communication between `FilmsLocalServer` (`127.0.0.1`) and the warm Colab A100 worker flows strictly through `gs://<bucket>/image_studio/` and `gs://<bucket>/refs/`.
4. **Loopback Security Boundary:** Every `/api/image-studio/*` route runs inside `if route.startswith("/api/"):` and MUST pass `_guard_api(require_csrf=(method not in ("GET", "HEAD")))` — enforcing `Host`, `Origin`, `Sec-Fetch-Site`, `HttpOnly; SameSite=Strict` session cookie (`platodoom_films_sid`), and `X-Platodoom-CSRF` on every `POST` and `DELETE`.
5. **No Remote GPU Kill on Local Server Stop:** `FilmsLocalServer.stop()` MUST NOT write `image_studio/session/control.json` so restarting `platodoom films` locally automatically re-discovers a warm Colab A100 session (`§3.1 #3`, `§6 #15`). It MAY call `stop_image_studio_colab_autorun(wait_sec=0.5)` strictly to avoid leaking local daemon browser threads on shutdown (which is a guaranteed no-op when `autorun.active` is `False`).
6. **FS-034 Declutter & Single-Script Invariant:**
   - `_render_studio_html` MUST contain **exactly 1 `<script>` tag**, valid under `node --check`.
   - Remember `_render_studio_html` is a Python f-string (`f"""..."""`): every literal `{` and `}` in added CSS and JS MUST be escaped as `{{` and `}}`.
   - Zero banned FS-034 strings from `tests/test_fs034_studio_declutter_and_previews.py` L368–L468 may appear anywhere in added markup or JS — specifically NEVER write `"PNG · JPEG · WebP"` (use `"PNG, JPEG, or WebP"`), `"Target GCS Path:"`, `"Studio Modes:"`, `"<footer"`, or `"< 10 ms"`.
   - Zero untrusted `innerHTML` usage: render all prompts, filenames, job IDs, and errors exclusively via `document.createElement` + `.textContent`.

---

## 2. System Architecture & End-to-End Dataflow

### 2.1 High-Level Component & State Dataflow
```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ Entry Points (CLI / REPL / Direct Browser)                                   │
│  • `platodoom films image [--port N] [--no-open] [--json]` -> run_films_cli  │
│  • `/films image [--port N] [--no-open]`                  -> session.py      │
│  • `platodoom films modes [--json]`                       -> list_films_modes│
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ ensure_films_server(workspace="image")
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ FilmsLocalServer (127.0.0.1:<port>) — platodoom/films.py                     │
│                                                                              │
│  [1] Deep-Link & OAuth Roundtrip                                             │
│      • build_launch_url(workspace="image")                                   │
│          => http://127.0.0.1:<port>/launch?workspace=image&token=<tok>       │
│      • GET /launch?workspace=image&token=<tok>                               │
│          => Set HttpOnly cookie + 302 Location: /?workspace=image            │
│      • POST /api/auth/start {return_ws: "image"} -> GET /auth/callback       │
│          => 302 Location: /?auth_notice=connected&workspace=image            │
│                                                                              │
│  [2] Studio SPA (GET /) — _render_studio_html(csrf_token, port)              │
│      • Top .workspace-bar: [Reference Library | Channels Studio | Image Studio]
│      • Image Studio SPA controller (`imgState`):                             │
│          - Session bar (status pill, boot open_tab / autorun, idle timeout,  │
│            .ipynb download, Shut Down GPU, Stop Auto-Run Browser)            │
│          - Reference tray (0..10 ordered <image1>..<image10>, library picker │
│            reading state.library, RGBA upload dropzone, reorder, tag insert) │
│          - Prompt & sizing panel (2K/1K, official presets + Match <imageK>,  │
│            RGBA toggle, variations 1..4, seed, Advanced drawer, active job)  │
│          - Gallery (checkered RGBA previews, Lightbox, Edit This Image,      │
│            Add as Reference, Save to Reference Library, Download, Delete)    │
│          - Tab-scoped polling: 3s status + 2s active job ONLY while active   │
│                                                                              │
│  [3] Authenticated Loopback API (/api/image-studio/* — 12 routes)            │
│      • Protected by _guard_api(require_csrf=(method not in ("GET","HEAD")))  │
│      • Lazy ImageStudioGCSStore = FilmsLocalServer._get_image_studio_store() │
│      • Media proxy strictly scoped to image_studio/ & refs/ (<= 25 MiB)      │
│      • Staged .ipynb download strictly scoped to staged_notebooks/image_studio
└──────────┬─────────────────────────────────────────────┬─────────────────────┘
           │ Delegates 100% of domain & GCS ops          │ Direct ref list /
           ▼                                             │ cache invalidation
┌───────────────────────────────────────────┐  ┌───────────────────────────────┐
│ Part 1 Foundation (Already Merged)        │  │ Existing ChannelGCSStore &    │
│  • platodoom/image_studio.py              │  │ ThumbnailLRUCache             │
│      ImageStudioGCSStore                  │  │  • GET /api/files ->          │
│      validate_job_request                 │  │    state.library.{people,     │
│      inspect_studio_image_payload         │  │    scenes,assets,styles}      │
│      validate_media_proxy_path            │  │  • promote invalidates        │
│  • platodoom/films_colab.py               │  │    thumbnail_cache + client   │
│      launch_image_studio_on_colab         │  │    calls loadLibrary()        │
│      resolve_staged_image_studio_notebook │  └───────────────────────────────┘
│      get/stop_image_studio_colab_autorun  │
└──────────────────────┬────────────────────┘
                       │ HTTPS JSON / Multipart / rewriteTo (Zero Tunnels)
                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ {GCS Single Source of Truth} (gs://<bucket>/)                                │
│  • image_studio/session/active.json    (worker heartbeat & fencing, 45s TTL) │
│  • image_studio/session/control.json   (remote shutdown command)             │
│  • image_studio/uploads/<id>/<file>    (direct RGBA-preserving uploads)      │
│  • image_studio/jobs/<job_id>/job.json (manifest, live progress, outputs)    │
│  • image_studio/inbox/<job_id>.json    (O(waiting) FIFO dispatch pointer)    │
│  • image_studio/jobs/<id>/outputs/out_<NN>.png (lossless PNG/RGBA outputs)   │
│  • image_studio/launchers/Qwen_Image_2_1_Studio.ipynb (staged backup)        │
│  • refs/{people,scenes,assets/{props,weapons,vehicles},styles}/<file>.png    │
└──────────────────────┬───────────────────────────────────────────────────────┘
                       │ Polls inbox (1.5s) & control.json, writes heartbeat (5s)
                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Warm Colab A100 Worker (notebooks/Qwen_Image_2_1_Studio.ipynb — Untouched)   │
│  • Full BF16 Qwen/Qwen-Image-2.1 (QwenImage21Pipeline, 40 steps default)     │
│  • Isolated Selenium Auto-Run profile: films_image_studio                    │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Critical Runtime Dataflows & Edge-Case Resolution

1. **Direct RGBA Upload Flow (`POST /api/image-studio/uploads`):**
   - Browser uploads `FormData` (field `"file"`) OR raw binary bytes + `X-Platodoom-Filename` header, with `X-Platodoom-CSRF` header.
   - `_stream_upload_to_temp_files` streams into a `0o600` temp file in `256 KiB` chunks (`max_body_bytes=MAX_UPLOAD_BODY_BYTES` = 27 MiB, `max_file_bytes=MAX_UPLOAD_FILE_BYTES` = 25 MiB).
   - Handler reads bytes (unlinking temp file in `finally:`), delegates to `ImageStudioGCSStore.upload_reference_image(raw_bytes, filename)`, which validates magic bytes + dimensions + lossless alpha without re-encoding, writes to `image_studio/uploads/<upload_id>/<clean_name>` with `platodoom_width`/`platodoom_height`/`platodoom_has_alpha` metadata, and returns metadata.
   - HTTP handler appends `preview_url: "/api/image-studio/media?path=<url_encoded_gcs_object_path>"` and returns `200`.

2. **Reference Library Zero-Duplicate Picker Flow:**
   - Image Studio picker reads directly from `state.library.{people,scenes,assets,styles}` (populated by existing `GET /api/files?include_videos=1&include_voices=1&include_asset_subfolders=1`).
   - Attaching a library item appends `{ gcs_object_path: item.object_path, source_kind: "library_ref", filename: item.name, width: item.width || null, height: item.height || null, has_alpha: Boolean(item.has_alpha), preview_url: item.thumbnail_url || buildImgMediaUrl(item.object_path) }` to `imgState.references` with **zero** duplicate upload!
   - **Subtlety Handled (`null` dimensions on legacy/promoted `refs/` items):** `ChannelGCSStore._item_from_gcs_ref_meta` only populates `width`/`height` if `custom_metadata` has `width`/`height` keys (whereas promoted PNGs or legacy files may omit them). Therefore:
     - In the UI, each reference slot thumbnail `<img onload>` checks `if (!slot.width || !slot.height)` and immediately backfills `slot.width = img.naturalWidth; slot.height = img.naturalHeight;` and re-renders the slot's dimension badge + live `Match <imageK>` pixel preview.
     - On `POST /api/image-studio/jobs`, when `aspect_ratio_spec` is a preset or `"match_image_K"`, the UI omits explicit `width`/`height` and sends `aspect_ratio_spec` + `resolution_tier` so `ImageStudioGCSStore.create_job()` authoritatively resolves missing dimensions/alpha from GCS metadata or raw bytes and computes exact multiple-of-32 `(width, height)`.

3. **Job Submit, Live Progress, Cancellation & Stale-Worker Recovery Flow:**
   - `POST /api/image-studio/jobs` → `store.create_job(body)` validates all §2 rules fail-fast before GCS I/O, verifies all `0..10` references exist in GCS, writes `job.json` FIRST and `inbox/<job_id>.json` SECOND, enriches `references[*].preview_url` and `outputs[*].{preview_url, download_url}`, returns `200`.
   - Active polling (`2000 ms` while `imgState.activeJobId` is `queued`/`running` AND `activeWorkspace === "image"`) calls `GET /api/image-studio/jobs/<id>` and updates the progress banner (`Queued` → `Running · Image i/m · Step k/total · Xs elapsed`).
   - When the polled job transitions to `completed`, `cancelled`, or `failed`, the UI immediately calls `loadImageStudioJobs()` so the gallery renders new outputs without manual refresh.
   - When `GET /api/image-studio/status` (`3000 ms` while `activeWorkspace === "image"`) detects `age_sec > 45.0s`, `store.get_session_status(reconcile_stale_jobs=True)` automatically transitions stuck `running` jobs claimed by the dead `session_id` to `failed` (`code="WORKER_LOST"`) via OCC CAS and returns `reconciled_job_ids`. When `reconciled_job_ids.length > 0`, the UI immediately refreshes `loadImageStudioJobs()`.

4. **Server-Side Reference Library Promotion Flow (`POST /api/image-studio/jobs/<job_id>/promote`):**
   - Calls `store.promote_output_to_reference_library(...)` which performs zero-download GCS `rewriteTo` copy into `refs/{people,scenes,assets/<subfolder>,styles}/<clean>.png` preserving lossless RGBA bytes.
   - HTTP handler invalidates `owner.thumbnail_cache` for both `destination_gcs_path` and `encode_object_id(destination_gcs_path)` so replaced filenames never serve stale thumbnails.
   - Browser immediately executes `await loadLibrary()` so `Reference Library`, `Image Studio`'s library picker, and `Channels Studio` pickers all reflect the newly promoted PNG immediately.

5. **Two-Mode Boot & Graceful Shutdown Semantics:**
   - **`open_tab`:** Browser synchronously pre-opens a tab (`window.open("", "_blank")`) before `fetch` to avoid popup blockers; `POST /api/image-studio/session/boot {mode: "open_tab", idle_timeout_min}` stages the `.ipynb` locally (`0o600`), backs it up to GCS, and syncs the launcher shell to Drive. On `401 DRIVE_AUTH_REQUIRED`, the browser closes the blank tab, exposes the returned `details.download_url` for 1-click `.ipynb` download, and surfaces a persistent toast with **`Connect Google Drive`** (which passes `return_ws: "image"` so OAuth returns straight to `/?workspace=image`!).
   - **`autorun`:** Calls `POST /api/image-studio/session/boot {mode: "autorun", idle_timeout_min}`. Uses Part 1's isolated `films_image_studio` state lock and browser profile (zero collision with MiniMax `_AUTORUN_STATE` / `_BATCH_AUTORUN_STATE`).
   - **`shutdown`:** `POST /api/image-studio/session/shutdown` supports 3 explicit contracts:
     - `{stop_autorun_only: true}`: stops ONLY the local `films_image_studio` Selenium browser (`stop_image_studio_colab_autorun(wait_sec=1.0)`) without writing `control.json` (backing the **`Stop Auto-Run Browser`** button).
     - `{session_id?, stop_autorun: true}`: writes `image_studio/session/control.json` (`action: "shutdown"`) AND immediately signals `stop_image_studio_colab_autorun(wait_sec=0.0)`.
     - `{session_id?, stop_autorun?: false}` (or empty `{}`): writes `image_studio/session/control.json` (`action: "shutdown"`). If `stop_autorun` was omitted and no live GCS session exists while local `autorun.active` is `True`, automatically sets `stop_autorun=True` so an unstarted Selenium browser is never stranded; otherwise leaves Selenium alive (`stop_autorun=False`) so it can capture Colab's `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` and finish cleanly with `state="offline", ok=True`.

---

## 3. Discrete Modules, Exact Interfaces & Function Responsibilities

### Module 1: Mode Registry, Deep-Link Routing & CLI (`platodoom/films.py`)

| Function / Constant | Location Anchor | Inputs / Signature | Exact Behavior & Output Data Structure |
|---|---|---|---|
| `CANONICAL_MODE_ORDER` | L112 | `Tuple[str, ...]` | Update to `("default", "swap", "image")`. |
| `FILMS_MODES_REGISTRY["image"]` | L176 | `Dict[str, Any]` | Add `"image"` entry: `mode="image"`, `command="/films image"`, `cli_command="platodoom films image"`, `backing_notebook="notebooks/Qwen_Image_2_1_Studio.ipynb"`, `notebook_name="Qwen_Image_2_1_Studio.ipynb"`, `workflow_engine="Live Qwen/Qwen-Image-2.1 Full BF16 Image Studio (No-Tunnel GCS Warm Worker)"`, `sampling_profile={label: "40-Step Full BF16 QwenImage21Pipeline (FlowMatchEulerDiscreteScheduler, CFG 1.0 OFF default, 2K Native / 1K Fast)", sampler: "FlowMatchEulerDiscreteScheduler", scheduler: "dynamic_shifting", cfg: 1.0, steps: 40}`, `active_adapter_stack=[]`, `required_inputs=[...]`, `sam_verification_required=False`, `primary_use_case=...`. |
| `format_films_modes_text(modes=None)` | L624 | Optional sequence of mode dicts | Preserve table layout; update footer hint (L644) to mention `/films`, `/films swap`, and `/films image` / `platodoom films image`. |
| `FilmsLocalServer.build_launch_url(workspace=None, channel_id=None)` | L18204 | `workspace: Optional[str]`, `channel_id: Optional[str]` | When `ws == "image"`: emit `[("workspace", "image"), ("token", self.bootstrap_token)]` so `launch_url` is `http://127.0.0.1:<port>/launch?workspace=image&token=<tok>` (contains literal `?workspace=image`). For `ws in ("channels", "knightcore", "library")`: preserve existing `token` + `ws` params unchanged. |
| `FilmsLocalServer.get_status_payload(...)` | L18219 | Existing kwargs | Add `"image_studio_notebook": "notebooks/Qwen_Image_2_1_Studio.ipynb"` alongside the 4 MiniMax notebook keys (L18280). Existing `"workspace": ws` propagation at L18288 already handles `"image"`. |
| `GET /launch` in `_dispatch` | L18469 | Query `token`, `workspace`/`ws`, `channel` | Parse `ws_q = str(query.get("workspace") or query.get("ws") or "").strip().lower()`. If `ws_q == "image"`, append `("workspace", "image")` so 302 Location is `/?workspace=image` (with `Set-Cookie`). Preserve `ws=` for `("channels", "knightcore", "library")`. |
| `GET /auth/callback` in `_dispatch` | L18497 | OAuth query params | Parse `ret_ws = str(res.get("return_ws") or "").strip().lower()`. If `ret_ws == "image"`, append `("workspace", "image")` to redirect params so Drive OAuth returns directly to `Image Studio`. Preserve `ws=` for `("channels", "knightcore", "library")`. |
| `format_films_status_text(status)` | L20886 | `Mapping[str, Any]` | When `status.get("workspace") == "image"`, append line `  Workspace   : image (Qwen/Qwen-Image-2.1 Image Studio)`. |
| `run_films_cli(argv=..., ...)` | L20925 | CLI tokens + flags | Add `elif low == "image": action = "image"` in token parser (L20962). Add `elif action == "image": target_workspace = "image"` right after the `if action == "swap":` block (L21223). Fast return path (`eff_json` or `eff_no_open and not isatty`) returns `0` in `<= 500 ms`. |

---

### Module 2: REPL `/films image` Dispatch (`platodoom/session.py`)

| Section | Location Anchor | Exact Behavior & Output Data Structure |
|---|---|---|
| `if cmd == "/films":` token loop | L7662–L7671 | Add `elif low_t == "image": films_action = "image"`. |
| `target_workspace` dispatch | L7740–L7775 | Add `elif films_action == "image": target_workspace = "image"` right after `if films_action == "swap": ...`. |
| Return dict | L7787–L7797 | Add `"workspace": target_workspace` alongside `"ok"`, `"handled"`, `"command"`, `"action"`, `"channel_id"`, `"films"`, `"output"`. |
| `/help` string | L7883 | Update `/films [open|swap|status|stop|modes]` → `/films [open|swap|image|status|stop|modes]` and mention Image Studio. |

---

### Module 3: `FilmsLocalServer` Wiring & 12 `/api/image-studio/*` Routes (`platodoom/films.py`)

#### 3.1 Server Constructor & Internal Helpers
| Method | Location Anchor | Signature | Exact Responsibility |
|---|---|---|---|
| `FilmsLocalServer.__init__` | L17572 | Add optional kwargs `image_studio_worker_fn: Optional[Callable[..., Any]] = None`, `image_studio_now_fn: Optional[Callable[[], float]] = None` | Store on `self._image_studio_worker_fn`, `self._image_studio_now_fn`, and initialize `self._image_studio_store: Any = None`. |
| `FilmsLocalServer.stop` | L17629 | `() -> None` | Keep existing teardown; optionally call `stop_image_studio_colab_autorun(wait_sec=0.5)` inside `try/except`. MUST NOT write `image_studio/session/control.json`. |
| `FilmsLocalServer._reset_gcs_clients` | L17673 | `() -> None` | Add `self._image_studio_store = None` alongside `self._gcs_store = None` and `self._channel_store = None`. |
| `FilmsLocalServer._get_image_studio_store` | Near L17680 | `() -> Any` | Lazy-import `ImageStudioGCSStore` from `platodoom.image_studio`; construct once with `(self._get_gcs_store(), config=self._config_override, env=self.env, now_fn=self._image_studio_now_fn)` and cache on `self._image_studio_store`. |
| `_build_image_studio_media_url` | Module helper | `(gcs_object_path: str, *, download: bool = False) -> str` | Returns `f"/api/image-studio/media?path={urllib.parse.quote(gcs_object_path, safe='')}"` + (`"&download=1"` if `download` else `""`). |
| `_enrich_image_studio_job` | Module helper | `(job_doc: Mapping[str, Any]) -> Dict[str, Any]` | Deep-clones `job_doc`; for each `ref` in `references` with `gcs_object_path`, sets `ref["preview_url"] = _build_image_studio_media_url(p)`; for each `out` in `outputs` with `gcs_object_path`, sets `out["preview_url"] = _build_image_studio_media_url(p)` and `out["download_url"] = _build_image_studio_media_url(p, download=True)`. |

#### 3.2 All 12 Loopback HTTP Routes (inside `if route.startswith("/api/"):` in `FilmsRequestHandler._dispatch`, placed cleanly before `/api/server/stop` at L20582)

| # | Method & Route | Request Contract | Delegation & Post-Processing | Success / Error Codes |
|---|---|---|---|---|
| 1 | `GET /api/image-studio/status` | No body | `store.get_session_status(reconcile_stale_jobs=True)` | `200` `{ok, configured, bucket, state, raw_state, effective_state, is_live, is_stale, age_sec, stale_after_sec, session, inbox_count, reconciled_job_ids, autorun, drive_auth}` |
| 2 | `POST /api/image-studio/session/boot` | Optional JSON `{mode?, idle_timeout_min?, session_soft_limit_sec?, headless?}` | `store.boot_session(mode=body.get("mode", "open_tab"), idle_timeout_min=body.get("idle_timeout_min", 30), session_soft_limit_sec=body.get("session_soft_limit_sec", 28800), headless=bool(body.get("headless", False)), worker_fn=owner._image_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)`. Do NOT silently coerce non-int `idle_timeout_min`/`session_soft_limit_sec`. | `200` boot receipt (`session_id`, `colab_url`, `download_url`, `autorun`, optional `run_id`); `401 DRIVE_AUTH_REQUIRED` (with `details.download_url`); `400` validation/GCS errors |
| 3 | `POST /api/image-studio/session/shutdown` | Optional JSON `{session_id?, stop_autorun?, stop_autorun_only?}` | If `body.get("stop_autorun_only") is True`: call `stop_image_studio_colab_autorun(wait_sec=1.0)`, return `{ok: True, action: "stop_autorun", autorun_stopped: True, autorun: ar}`. Else: compute `stop_ar`: if `"stop_autorun"` in body use `bool(body["stop_autorun"])`, else inspect `status = store.get_session_status(reconcile_stale_jobs=False)` and set `stop_ar = (not status.get("is_live")) and bool((status.get("autorun") or {}).get("active"))`; call `store.request_shutdown(session_id=body.get("session_id"), stop_autorun=stop_ar)`. | `200` `{ok, session_id, action, control_path, requested_at, autorun_stopped}`; `400 GCS_NOT_CONFIGURED` |
| 4 | `POST /api/image-studio/uploads` | `multipart/form-data` (part `"file"` or first file part) OR raw image bytes with `X-Platodoom-Filename` / `?filename=` (`<= 25 MiB`) | Validate `Content-Length` (`400 INVALID_CONTENT_LENGTH`, `400 MISSING_FILE` if `0`), stream via `_stream_upload_to_temp_files(..., max_body_bytes=MAX_UPLOAD_BODY_BYTES, max_file_bytes=MAX_UPLOAD_FILE_BYTES, fallback_filename=...)`, read bytes & unlink temp file in `finally:`, call `res = store.upload_reference_image(raw_bytes, filename)`, set `res["preview_url"] = _build_image_studio_media_url(res["gcs_object_path"])`. | `200` `{ok, upload_id, source_kind, gcs_object_path, gcs_uri, filename, format, mime_type, size_bytes, width, height, has_alpha, preview_url}`; `400` (`MISSING_FILE`, `UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`); `413` (`PAYLOAD_TOO_LARGE`, `FILE_TOO_LARGE`) |
| 5 | `GET /api/image-studio/jobs` | Optional `?limit=<1..200>` (default `50`) | If `query.get("limit")` present and non-empty, strictly parse `int` (fail fast `400 INVALID_LIMIT` on non-integer). If `not owner._get_gcs_store().configured`: return `200 {ok: True, configured: False, jobs: [], count: 0, limit: eff_limit}`. Else `res = store.list_jobs(limit=eff_limit)`, enrich every job in `res["jobs"]` via `_enrich_image_studio_job`. | `200` `{ok, jobs, count, limit}`; `400 INVALID_LIMIT` |
| 6 | `POST /api/image-studio/jobs` | JSON job request (`prompt`, `references?`, `resolution_tier?`, `aspect_ratio_spec?`, `width?`, `height?`, `transparent_background?`, `condition_resolution?`, `num_inference_steps?`, `true_cfg_scale?`, `negative_prompt?`, `num_images_per_prompt?`, `seed?`, `use_kv_cache?`) | `res = store.create_job(body)`; enrich `res["job"] = _enrich_image_studio_job(res["job"])`. | `200` `{ok, job, job_object_path, inbox_object_path}`; `400` (`EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES`, `INVALID_DIMENSIONS`, `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, `INVALID_STEPS`, `INVALID_CFG_CONFIGURATION`, `INVALID_NUM_IMAGES`, `INVALID_SEED`, `INVALID_KV_CACHE_SETTING`, `REFERENCE_NOT_FOUND`) |
| 7 | `GET /api/image-studio/jobs/<job_id>` | Path param `<job_id>` | Match `r"/api/image-studio/jobs/([^/]+)"`, `jid = urllib.parse.unquote(m.group(1)).strip()`, `res = store.get_job(jid)`, enrich `res["job"]`. | `200` `{ok, job}`; `400 INVALID_JOB_ID`; `404 JOB_NOT_FOUND` |
| 8 | `POST /api/image-studio/jobs/<job_id>/cancel` | Path param `<job_id>` (empty or `{}` body) | Match `r"/api/image-studio/jobs/([^/]+)/cancel"`, `res = store.cancel_job(jid)`, enrich `res["job"]`. | `200` `{ok, job, cancelled_immediately}`; `404 JOB_NOT_FOUND`; `409 JOB_ALREADY_TERMINAL` |
| 9 | `DELETE /api/image-studio/jobs/<job_id>` | Path param `<job_id>` | Match `r"/api/image-studio/jobs/([^/]+)"`, `res = store.delete_job(jid)`. | `200` `{ok, job_id, deleted_count, deleted_objects}`; `404 JOB_NOT_FOUND`; `400 INVALID_JOB_ID` |
| 10 | `POST /api/image-studio/jobs/<job_id>/promote` | JSON `{output_index?, category, asset_subfolder?, filename?, conflict_policy?}` | Match `r"/api/image-studio/jobs/([^/]+)/promote"`, call `store.promote_output_to_reference_library(jid, output_index=body.get("output_index", 0), category=str(body.get("category") or ""), asset_subfolder=body.get("asset_subfolder"), filename=body.get("filename"), conflict_policy=body.get("conflict_policy") or owner._get_default_conflict_policy())`. Invalidate `owner.thumbnail_cache` on `destination_gcs_path` AND `encode_object_id(destination_gcs_path)`. Add `preview_url` & `thumbnail_url`. | `200` `{ok, job_id, output_index, category, asset_subfolder, source_gcs_path, destination_gcs_path, filename, gcs_uri, conflict_mode, size_bytes, has_alpha, preview_url, thumbnail_url}`; `400`/`404`/`409` |
| 11 | `GET / HEAD /api/image-studio/media` | Query `?path=<gcs_object_path>` & optional `&download=1` | Call `raw_bytes, meta = store.read_media_bytes(query.get("path", ""))`. Determine `eff_mime = meta_ct if meta_ct.startswith("image/") else _infer_mime_from_bytes(raw_bytes, "image/png")`. `Cache-Control: private, max-age=300` for `image_studio/`, `private, max-age=60` for `refs/`. If `download in ("1", "true", "yes")`, add `Content-Disposition: attachment; filename="<safe_name>"`. Send via `_send_bytes(200, raw_bytes, ...)`. | `200` image bytes; `400 INVALID_MEDIA_PATH` (empty/traversal/backslash); `403 FORBIDDEN_MEDIA_PATH` (outside `image_studio/` & `refs/`); `404 GCS_NOT_FOUND` |
| 12 | `GET / HEAD /api/image-studio/notebook/<filename>` | Path param `<filename>` | Match `r"/api/image-studio/notebook/([^/]+)"`, validate via `local_p = resolve_staged_image_studio_notebook_path(fname, env=owner.env)`. If `local_p.is_file()` read local bytes; else if GCS configured try `raw_nb_bytes, _meta = owner._get_gcs_store().get_bytes(f"image_studio/launchers/{fname}")` (unpacking `(bytes, dict)` tuple!); else raise `404 NOTEBOOK_NOT_FOUND`. Send with `Content-Type: application/x-ipynb+json`, `Cache-Control: no-store`, `Content-Disposition: attachment; filename="<safe_name>"`. | `200` `.ipynb` bytes; `400 INVALID_FILENAME`; `404 NOTEBOOK_NOT_FOUND` |

> **Route Precedence Note:** Place the longer `/jobs/<id>/cancel` and `/jobs/<id>/promote` regex checks BEFORE `/jobs/<id>`, and verify `method` (`GET`/`HEAD`/`POST`/`DELETE`) explicitly on every branch so unhandled methods fall cleanly to `404`.

---

### Module 4: 3rd Top-Level `Image Studio` Workspace Tab UI (`platodoom/films.py:_render_studio_html`)

#### 4.1 Exact DOM Structure & Element IDs (Predictable for Playwright & Regression Tests)

1. **Workspace Nav Tab (L5614, right after `wsTabKnightcore`):**
   - `#wsTabImageStudio` (`role="tab"`, `aria-selected="false"`, `data-ws="image"`, text `"Image Studio"`).

2. **Top-Level Workspace Section (`#imageStudioView`, hidden by default before `</main>` at L6738):**
   - **Session Control Bar (`#imgSessionBar`):**
     - Status pill `#imgSessionStatusPill` containing `#imgSessionDot` and `#imgSessionStatusText`.
     - Telemetry readout `#imgSessionMeta` (GPU name, VRAM GB, execution mode, active job/idle remaining, or stale diagnostic text).
     - Governance badge `#imgLicensePill`: `"Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License"`.
     - Controls:
       - `#imgIdleTimeoutSelect` (`5`, `15`, `30` default, `60`, `120`, `180` min)
       - `#imgBootOpenColabBtn` (`Boot & Open in Colab ↗`, `.btn-colab`)
       - `#imgBootAutorunBtn` (`Boot & Auto-Run ▶`, `.btn-autorun`)
       - `#imgDownloadNotebookLink` (1-click `.ipynb` `<a download>`, visible once staged)
       - `#imgOpenColabTabLink` (`Open Colab Tab ↗`, visible when `colab_url` is known)
       - `#imgShutdownGpuBtn` (`Shut Down GPU`, `.btn-danger`, visible when session is live or `autorun.active`)
       - `#imgStopAutorunBtn` (`Stop Auto-Run Browser`, `.btn-ghost`, visible when `autorun.active`)
   - **2-Column Grid (`.img-studio-grid`):**
     - **Left Column — Composer:**
       - **Reference & Edit Image Tray Panel (`#imgRefTrayPanel`):**
         - Header count `#imgRefCountBadge` (`0/10`) + buttons `#imgToggleLibPickerBtn` (`Pick from Reference Library`) and `#imgClearRefsBtn` (`Clear`).
         - Ordered slot container `#imgRefSlotsList` rendering numbered `.img-ref-slot` cards (`<image1>`..`<image10>`) with `.img-checker` thumbnail (`onload` backfills `width`/`height` if missing), `W×H` chip, `RGBA` badge when `has_alpha`, filename, clickable tag button (`data-action="insert-tag"`, enabled when `N >= 2`), Move Left (`←`), Move Right (`→`), Remove (`×`).
         - Inline collapsible **Reference Library Picker (`#imgLibPickerDrawer`)**: category tabs (`people`, `scenes`, `assets`, `styles`), conditional asset subfolder filter (`all`, `props`, `weapons`, `vehicles`), thumbnail grid `#imgLibPickerGrid` reading `state.library` directly (zero re-upload!).
         - Direct Upload / Drag-and-Drop Zone (`#imgUploadDropzone` + hidden `<input id="imgUploadFileInput" type="file" accept="image/png,image/jpeg,image/webp" multiple>`): accepts drag-drop or click; hint text `"Drop PNG, JPEG, or WebP images (<= 25 MiB; native RGBA preserved)"` (strictly avoiding FS-034 banned `"PNG · JPEG · WebP"`).
         - Contextual Mode Hint (`#imgModeHint`): dynamically shows `N=0` T2I / `N=1` Single-Image Edit (no `<image1>`) / `N>=2` Multi-Reference (`<image1>, <image2>, ...`).
       - **Prompt & Generation Controls Panel (`#imgPromptPanel`):**
         - `#imgPromptInput` (`<textarea>`, required).
         - Resolution Tier segmented toggle: `#imgTier2kBtn` (`2K Native`, active default) & `#imgTier1kBtn` (`1K Fast`).
         - Aspect Ratio `<select id="imgAspectSelect">` displaying exact pixel dims for all 7 official presets + dynamic `<option value="match_image_K">Match &lt;imageK&gt; (W×H)</option>` for every attached reference, plus live computed size badge `#imgResolvedSizeBadge`.
         - `#imgTransparentCheck` (`Transparent Background (RGBA)`, default unchecked, with concise helper label noting Qwen official RGBA format + lossless PNG).
         - Variations `<select id="imgNumImagesSelect">` (`1`..`4`, default `1`) and Seed `<input id="imgSeedInput" type="text" placeholder="Random (or 0..2147483647)">`.
         - Collapsible **Advanced** `<details id="imgAdvancedDrawer">`:
           - `#imgStepsInput` (`number`, `10..60`, default `40`)
           - `#imgCfgScaleInput` (`number`, `step="0.5"`, `1.0..10.0`, default `1.0`) + `2× render time` note
           - `#imgNegativePromptInput` (`<textarea>`, disabled when `true_cfg_scale <= 1.0`)
           - `#imgConditionResSelect` (`1024`, `1536`, `2048` — `1536` & `2048` disabled and value forced to `1024` whenever `N >= 4`) + `#imgConditionResHint`
         - Submit row: `#imgSubmitBtn` (`Generate Image` when `N === 0` / `Run Edit` when `N >= 1`) + queue-before-boot note when offline.
         - Active Job Progress Banner (`#imgActiveJobBanner`, visible when `activeJobId` is `queued`/`running`): `#imgActiveJobText`, progress bar `#imgActiveJobBarFill`, and `#imgCancelActiveJobBtn` (`Cancel Job`).
     - **Right Column — Output Gallery Panel (`#imgGalleryPanel`):**
       - Header with `#imgGalleryCountBadge` and `#imgRefreshGalleryBtn` (`Refresh`).
       - Reverse-chronological job cards container `#imgJobsList`:
         - Per job: status badge (`queued`, `running`, `completed`, `cancelled`, `failed`), prompt snippet, `W×H`, steps, seed, elapsed duration, error text (if failed), `Cancel` (if active), and `Delete Job` button.
         - Per output image: clickable `.img-output-thumb.img-checker` opening Lightbox, `RGBA` pill if `has_alpha`, and 1-click action bar:
           - `Edit This Image` (`data-action="edit-output"`)
           - `Add as Reference` (`data-action="add-ref-output"`)
           - `Save to Reference Library` (`data-action="promote-output"`)
           - `Download PNG` (`<a href="${out.download_url}" download>`)

3. **Modals (outside `<main>`, right after `#newChannelModal`):**
   - `#imgLightboxModal` (`.modal-backdrop`) with `.img-lightbox-stage.img-checker`, `#imgLightboxImg`, `#imgLightboxMeta`, `#imgLightboxEditBtn`, `#imgLightboxDownloadLink`, `#imgLightboxCloseBtn`.
   - `#imgPromoteModal` (`.modal-backdrop`) with `#imgPromoteCategorySelect` (`people`, `scenes`, `assets`, `styles`), `#imgPromoteSubfolderWrap` + `#imgPromoteSubfolderSelect` (`props`, `weapons`, `vehicles`), `#imgPromoteFilenameInput`, `#imgPromoteConflictSelect` (`unique_suffix`, `replace`, `ask`), `#imgPromoteSubmitBtn`, `#imgPromoteCancelBtn`, `#imgPromoteCloseBtn`.

#### 4.2 Exact JS Controller Functions (Single Inline `<script>` Block)

| Function | Exact Responsibility |
|---|---|
| `setStudioWorkspace(mode)` *(modify L9498)* | Support `"refs"`, `"knightcore"` (alias `"channels"`), `"image"` (alias `"image_studio"`). Toggle all 3 views & 3 tab buttons. Call `enterImageStudioWorkspace()` when entering `"image"` and `pauseImageStudioPolling()` immediately when leaving `"image"`. Fix L9512 `state.status.connected` → `isGcsReady()`. |
| `beginGoogleSignIn(selectAccount)` *(modify L7999)* | Compute `return_ws` accurately from `kcState.activeWorkspace` (`"image"` → `"image"`, `"knightcore"` → `"channels"`, else `"library"`). |
| SPA Boot Query Dispatch *(modify L17185–L17210)* | Read `wsParam = (qs.get("workspace") || qs.get("ws") || "").trim().toLowerCase()` before `replaceState`; preserve `/?workspace=image` on `auth_notice` cleanup; if `wsParam === "image"`, call `setStudioWorkspace("image")` immediately without blocking on `loadChannelList()`. |
| `computeImgMatchDims(srcW, srcH, tier)` | Exact JS mirror of `platodoom.image_studio.compute_match_image_dimensions` (`R=2048`/`1024`, multiple of `32`, `[512, 2752]`, area `<= 4,300,800`). |
| `enterImageStudioWorkspace()` / `pauseImageStudioPolling()` / `scheduleImgStatusPoll()` / `scheduleImgJobPoll()` | Tab-scoped recursive `setTimeout` polling with in-flight guards (`statusPollInFlight`, `jobPollInFlight`): `3000 ms` status poll + `2000 ms` active job poll ONLY while `kcState.activeWorkspace === "image"`. Double-check `kcState.activeWorkspace === "image"` both before issuing fetch and before scheduling the next timer. |
| `loadImageStudioStatus()` | `GET /api/image-studio/status` → updates `imgState.status`, renders `#imgSessionBar`, and calls `loadImageStudioJobs()` whenever `reconciled_job_ids.length > 0`. |
| `loadImageStudioJobs()` | `GET /api/image-studio/jobs?limit=50` → updates `imgState.jobs`, detects latest `queued`/`running` job for `imgState.activeJobId`, renders gallery & active job banner, and starts/stops job polling accordingly. |
| `pollActiveImageStudioJob()` | `GET /api/image-studio/jobs/${activeJobId}` → updates job in place, refreshes `#imgActiveJobBanner` + gallery status; on transition to terminal (`completed`/`cancelled`/`failed`), clears `activeJobId` and triggers `loadImageStudioJobs()`. |
| `bootImageStudioSession(mode)` | Handles `open_tab` (sync pre-opened tab + `openColabTabWithFallback` + `401 DRIVE_AUTH_REQUIRED` download/Connect Drive toast) and `autorun` (`POST /api/image-studio/session/boot`). |
| `shutdownImageStudioSession(stopAutorunOnly)` | `POST /api/image-studio/session/shutdown` (either `{stop_autorun_only: true}` or `{session_id, stop_autorun: !isLive}`), immediately refreshes status. |
| `uploadImageStudioFiles(fileList)` | Validates `<= 10` total slot cap & `<= 25 MiB` client pre-check, posts each file via `FormData` to `POST /api/image-studio/uploads`, appends returned slot (with `width`, `height`, `has_alpha`, `preview_url`) to `imgState.references`, auto-selects `Match <image1>` when transitioning `0 -> 1`. |
| `attachLibraryItemToImageStudio(item)` | Appends `state.library` item with zero re-upload (`source_kind: "library_ref"`, `gcs_object_path: item.object_path`), auto-selects `Match <image1>` when transitioning `0 -> 1`. |
| `reorderImgRefSlot(idx, delta)` / `removeImgRefSlot(idx)` / `insertImgTagAtCursor(slotNum)` | Updates `imgState.references`, re-numbers `<image1>..<imageN>`, clamps `aspectRatioSpec` & `conditionResolution` (`1024` when `N >= 4`), inserts `<imageN>` at prompt cursor when `N >= 2`. |
| `renderImgRefTray()` / `renderImgLibPicker()` / `renderImgSizingControls()` / `renderImgAdvancedControls()` / `renderImgSessionBar()` / `renderImgGallery()` | Pure DOM-safe renderers (`document.createElement` + `.textContent`, zero `innerHTML`). |
| `submitImageStudioJob()` | Validates non-empty prompt, seed integer (if provided), steps `10..60`, CFG pairing (`true_cfg_scale > 1.0` iff non-empty `negative_prompt`), posts JSON to `POST /api/image-studio/jobs` (sending `aspect_ratio_spec` + `resolution_tier` without redundant `width`/`height`), prepends returned job, sets `imgState.activeJobId`, starts job polling. |
| `cancelImageStudioJob(jobId)` / `deleteImageStudioJob(jobId)` | Calls `POST /api/image-studio/jobs/${id}/cancel` or `DELETE /api/image-studio/jobs/${id}` and refreshes UI state. |
| `editImageStudioOutput(out)` / `addImageStudioOutputAsRef(out)` | `Edit This Image`: replaces `imgState.references = [outSlot]`, forces `aspectRatioSpec = "match_image_1"`, `aspectUserPickedFixed = false`, focuses `#imgPromptInput`. `Add as Reference`: appends `outSlot` up to 10 slots. |
| `openImgPromoteModal(job, out)` / `submitImgPromote()` | Opens `#imgPromoteModal`, posts to `POST /api/image-studio/jobs/${jobId}/promote`, closes modal, shows success toast, calls `await loadLibrary()` immediately, and refreshes `#imgLibPickerGrid`. |
| `openImgLightbox(job, out)` / `closeImgLightbox()` | Displays full-resolution PNG over `.img-checker` backdrop with Escape + backdrop-click close handlers. |

---

## 4. Operational, Latency & Security Budget Verification

| Budget Dimension | Target (FS-037 §5) | Architectural Proof |
|---|---|---|
| CLI `platodoom films image --no-open --json` | `<= 500 ms` | Zero eager imports of `image_studio`/`films_colab`/`PIL`/`torch`; fast JSON return path at `films.py` L21238 executes in `~60–180 ms`. |
| Local job validation + enqueue | `<= 150 ms` local + single GCS write | `create_job()` runs pure-stdlib `_validate_non_reference_fields` before any GCS RTT; writes `job.json` + `inbox/<id>.json` via 2 small JSON PUTs. |
| Direct upload memory footprint | `<= 25 MiB` file cap, streaming I/O | `_stream_upload_to_temp_files` streams `256 KiB` chunks into `0o600` temp file (`finally:` unlink); `inspect_studio_image_payload` parses headers in `O(1)` without decoding pixels. |
| Tab-scoped UI polling overhead | `3s` status / `2s` active job on tab; `0` off-tab | Recursive `setTimeout` guarded by `kcState.activeWorkspace === "image"` both pre-fetch and post-fetch; `pauseImageStudioPolling()` clears both timers synchronously on tab switch. |
| Media proxy security & caching | Strict `image_studio/` & `refs/` only | `validate_media_proxy_path` rejects traversal/malformed (`400`) and outside prefixes (`403`); `Cache-Control: private, max-age=300` prevents redundant GCS fetches across gallery re-renders. |
| CSRF & origin isolation | 100% of mutating `/api/image-studio/*` | Every route sits inside `if route.startswith("/api/"):` → `_guard_api(require_csrf=(method not in ("GET", "HEAD")))` before route dispatch. |

---

## 5. Dependency Graph & Execution DAG

Single Stage 3 implementer (`architecture-implementer`) executes strictly in topological order with explicit sequential vs. parallel boundaries:

```mermaid
flowchart TD
    P0["P0: Part 1 Foundation (Merged on main)\nplatodoom/image_studio.py\nplatodoom/films_colab.py\nnotebooks/Qwen_Image_2_1_Studio.ipynb"]

    P1A["P1A: Mode Registry, Deep-Link URLs & CLI\nplatodoom/films.py\n(CANONICAL_MODE_ORDER, FILMS_MODES_REGISTRY,\nbuild_launch_url, /launch, /auth/callback, run_films_cli)"]
    P1B["P1B: REPL /films image & /help\nplatodoom/session.py\n(cmd == '/films' image branch)"]

    P2["P2: FilmsLocalServer Wiring & 12 /api/image-studio/* Routes\nplatodoom/films.py\n(_get_image_studio_store, _enrich_image_studio_job,\nall 12 routes + thumbnail cache invalidation)"]

    P3["P3: 3rd Top-Level Image Studio UI Tab\nplatodoom/films.py (_render_studio_html)\n(.img-* CSS, #wsTabImageStudio, #imageStudioView,\n#imgLightboxModal, #imgPromoteModal, imgState JS,\nsetStudioWorkspace 3-tab + polling isolation)"]

    V1["V1: Static JS Syntax Check\nExtract <script> & run node --check"]
    V2["V2: Author & Run Part 2 Pytest Suite\ntests/test_fs037_part2_films_api_and_ui.py\n(12 routes, CSRF/traversal, RGBA, CLI/REPL)"]
    V3["V3: Regression Suites (Parallel)\ntest_fs034_studio_declutter_and_previews.py\ntest_fs037_part1_image_studio_engine.py\ntest_fs032_part1_manual_colab_launch.py\ntest_fs033_wipe_and_metadata.py"]

    V4["V4: Live Local Playwright MCP Verification\nBoot real FilmsLocalServer + loopback fake GCS;\nverify ?workspace=image, 0 console errors,\nsession bar, 0..10 tray, RGBA upload/checker,\n2K/1K/Match dims, gallery/lightbox/promote,\nReference Library + Channels Studio untouched,\nand 0 off-tab polling; clean teardown"]

    P0 --> P1A
    P0 --> P1B
    P0 --> P2
    P1A --> P3
    P2 --> P3
    P3 --> V1
    P1B --> V2
    P2 --> V2
    P3 --> V2
    V1 --> V3
    V2 --> V3
    V3 --> V4
```

### Sequential vs. Parallel Execution Breakdown

1. **Sequential Core Implementation Path (Single File `platodoom/films.py`):**
   - `P1A` → `P2` → `P3` edit distinct non-overlapping line regions of `platodoom/films.py`, while `P1B` (`platodoom/session.py`) is independent and can be batched alongside `P1A`.
   - `P3` MUST follow `P1A` and `P2` so the UI's `?workspace=image` boot flow, `beginGoogleSignIn` `return_ws: "image"`, and all 12 `/api/image-studio/*` payloads match the finalized backend handlers verbatim.
2. **Verification Phase (Gate A — Parallelizable Checks):**
   - `V1` (`node --check` on extracted `<script>`) runs immediately after `P3` to catch any f-string brace or JS syntax error in `< 1s`.
   - `V2` creates and executes `tests/test_fs037_part2_films_api_and_ui.py` (reusing the linearizable loopback fake GCS HTTP server + pure-stdlib RGBA/RGB/JPEG/WebP generators from `tests/test_fs037_part1_image_studio_engine.py`).
   - `V3` runs all regression suites (`test_fs034_studio_declutter_and_previews.py`, `test_fs037_part1_image_studio_engine.py`, `test_fs032_part1_manual_colab_launch.py`, `test_fs033_wipe_and_metadata.py`) together in a single `pytest` invocation.
3. **Verification Phase (Gate B — Live Runtime Playwright Proof):**
   - `V4` runs strictly AFTER `V1`–`V3` pass with zero `{errors}`.
   - Spins up a real local `FilmsLocalServer` on `127.0.0.1:0` wired to a loopback fake GCS HTTP server seeded with:
     - Reference images under `refs/people/`, `refs/scenes/`, `refs/assets/props/`, `refs/styles/`.
     - A completed RGBA PNG job under `image_studio/jobs/<jid>/` (with genuine alpha `< 255` pixels) + a live `image_studio/session/active.json` (`state: "ready"`, `gpu_name: "NVIDIA A100-SXM4-40GB"`, `gpu_vram_gb: 40.0`).
   - Uses scoped `playwright` MCP to verify every `{correct required outputs}` criterion end-to-end with **`0` browser console errors** and **`0` uncaught page errors**:
     - `?workspace=image` deep-link renders `#imageStudioView` directly (`wsTabImageStudio` `aria-selected="true"`).
     - Live Session Status Pill shows `Ready · NVIDIA A100-SXM4-40GB`, `Shut Down GPU` works and transitions cleanly, offline Boot controls + idle timeout + governance pill render cleanly.
     - Reference tray: pick from Reference Library (`people`/`scenes`/`assets`/`styles`), direct RGBA PNG upload (`POST /api/image-studio/uploads`), reorder slots updates `<image1>`/`<image2>`, clicking `<image2>` inserts `<image2>` into prompt, contextual hints match `N=0`/`N=1`/`N>=2`, and attaching 4 refs locks `condition_resolution` to `1024`.
     - Sizing & options: `2K Native` vs `1K Fast`, exact pixel dims, `Match <image1>` live computed dims, `Transparent Background (RGBA)` toggle, Advanced drawer (`Steps`, `CFG` + `Negative Prompt` enablement).
     - Submit job → observe queued/active banner + `Cancel Job`; inspect completed RGBA output on `.img-checker` backdrop + open/close full-size Lightbox; test `Edit This Image` (Slot 1 + `Match <image1>`), `Add as Reference`, and `Save to Reference Library` (verify promoted PNG immediately appears when switching to `Reference Library` tab).
     - Switch to `Reference Library` and `Channels Studio` tabs: verify untouched layout, `0` console errors, and `0` background `/api/image-studio/*` requests while off-tab.
   - Cleanly close Playwright browser, shut down temporary servers, and remove any `.playwright-mcp/` scratch files prior to final commit.

