# Codebase & Dataflow Map — FS-040 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Native ComfyUI Worker Cutover, `WEIGHT_PRECISION` Staging & Zero-Custom-VRAM-Math `image_studio.py` Schema Evolution)

**Run ID:** `20261226T212728-511-6c2c`  
**Authoritative Spec:** `functional_specification_040.md` (§1, §2, §4.1, §4.3, §5.1, ComfyUI/notebook/GCS rows of §6, §7.1 #1–#2/#4–#5, §7.2 backend contracts ONLY)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Primary-Source Research Reference:** `docs/qwen_image_2_1_prompt_syntax_research.md` (plus live empirical verification against `Comfy-Org/ComfyUI` `master`, `Comfy-Org/workflow_templates` `main`, and Hugging Face `Comfy-Org/Qwen-Image-2.1` tree API).

> **PART 1 SCOPE BOUNDARY (LOCKED BY BLACKBOARD `seq=#1`):**
> - **IN SCOPE (Part 1):**
>   1. `notebooks/Qwen_Image_2_1_Studio.ipynb` (replace `diffusers` `QwenImage21Pipeline` engine in Cells 2–4 with native headless ComfyUI `127.0.0.1:8188`, `Comfy-Org/Qwen-Image-2.1` weights, empirical `comfy-kitchen` CUDA >= 13 kernel gate, `TextEncodeQwenImage21`, `QwenImage21Cache`, `JoinImageWithAlpha`, WebSocket step progress, `/interrupt` cancel, `/free` OOM self-healing, and update Cell 1 hardware gates + `WEIGHT_PRECISION` `@param` + `active.json` fields while preserving Cell 1 GCS backbone/fencing/heartbeat/receipt/unassign).
>   2. `platodoom/films_colab.py` (wire optional `precision` / `WEIGHT_PRECISION` (`bf16` | `int8_convrot` | `auto`) validation and stamping into Image Studio staging & launch helpers without touching MiniMax states or `films_image_studio` isolation).
>   3. `platodoom/image_studio.py` (retire `MULTI_REF_COND_RES_THRESHOLD` / `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, add `condition_resolution=0` native size, add `kv_cache_device`/`kv_cache_dtype` + legacy `use_kv_cache` mapping, add §4.1 `job.json` schema fields, wire optional `precision` into `ImageStudioGCSStore.boot_session`, maintain 100% backward compatibility with historical FS-037 GCS records and untouched `platodoom/films.py` callers, preserve `<= 500 ms` cold import).
>   4. Automated verification tests (`tests/test_fs037_part1_image_studio_engine.py`, targeted update to `tests/test_fs037_part2_films_api_and_ui.py:710-718`, plus any new FS-040 Part 1 contract tests).
> - **STRICTLY DEFERRED TO PART 2 (`scan-plan-implement-fs040-part2.mts`):**
>   - `functional_specification_040.md` §3, §4.2 (`/api/image-studio/compile-prompt`, `/api/image-studio/lint-prompt`, `boot` precision route wiring), §4.4 (`platodoom/films.py` UI controls).
>   - Do **NOT** create `platodoom/image_prompt_compiler.py`.
>   - Do **NOT** edit `platodoom/films.py`, `platodoom/session.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/repl.py`, `platodoom/cli.py`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, or `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Relevant Repository Files & Roles
| File | Lines | Role in Image Studio Pipeline | Part 1 Status |
|---|---:|---|---|
| `notebooks/Qwen_Image_2_1_Studio.ipynb` | 1,921 (5 cells: 1 md + 4 code) | Tracked Colab GPU worker notebook (`A100` / High-RAM metadata). Currently runs `diffusers` `QwenImage21Pipeline` with whole-model CPU offload + GPU-only KV cache. | **MODIFY (Engine Cutover)** |
| `platodoom/image_studio.py` | 1,642 | Pure-stdlib domain validation (`validate_job_request`, dimension math, alpha detection) and `ImageStudioGCSStore` orchestrator for `gs://<bucket>/image_studio/`. Cold import `< 500 ms`. | **MODIFY (Schema & Zero-VRAM-Clamp Evolution)** |
| `platodoom/films_colab.py` | 5,272 (Image Studio block: L4128–L5272; shared helpers: L955–L1005) | In-memory `@param` notebook stamping, secret leak guard, `0o600` local + GCS + Drive launcher shell staging, and isolated `films_image_studio` Selenium Auto-Run monitor. | **MODIFY (Add `WEIGHT_PRECISION` Stamping)** |
| `platodoom/films.py` | 23,744 (Image Studio routes: L22775–L23035; UI JS: L18085–L18160, L19060–L19150) | Upstream caller of `ImageStudioGCSStore` and `films_colab` helpers for `platodoom films image` loopback API & UI. | **READ-ONLY IN PART 1** (callers MUST NOT break!) |
| `platodoom/gcs_storage.py` | 3,700+ (L60, L3688–L3699) | `{GCS Single Source of Truth}` client (`FilmsGCSStore`), `CANONICAL_GCS_PREFIXES` (includes `"image_studio/"`), and `wipe_all_generated_videos` (preserves `"image_studio/"` and `"refs/"`). | **READ-ONLY (Preserved)** |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | 2,514 (6 cells) | Proven headless ComfyUI Colab reference implementation: ComfyUI clone/reuse, `probe_minimax_quant_kernels`, `hf_hub_download` retry with `HF_HUB_DISABLE_XET=1`, `127.0.0.1:8188` startup + `/object_info/<node>` verification, `input/` staging, `/prompt` + `/history`. | **READ-ONLY REFERENCE** |
| `platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json` | 179-entry manifest | Already include `platodoom/image_studio.py` and `notebooks/Qwen_Image_2_1_Studio.ipynb`. No new runtime files are added in Part 1, so the 179-entry manifest stays intact. | **READ-ONLY (Preserved)** |
| `tests/test_fs037_part1_image_studio_engine.py` | 1,583 | Unit & loopback-GCS integration suite for `image_studio.py`, `films_colab.py`, and simulated execution of `Qwen_Image_2_1_Studio.ipynb` Cells 1–4. | **MODIFY (Update to FS-040 Contracts)** |
| `tests/test_fs037_part2_films_api_and_ui.py` | 953 | Loopback HTTP API & UI verification suite for `platodoom/films.py` `/api/image-studio/*`. Contains **1 broken assertion** at L710–L718 (`CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`). | **TARGETED TEST UPDATE (L710–L718)** |

### 1.2 Local Python Test Runtime Discovery
- `/opt/homebrew/bin/python3` (Python 3.14) runs `tests/test_fs037_part1_image_studio_engine.py` cleanly (pure stdlib) but lacks `pydantic` needed to import `platodoom.session` in `tests/test_fs037_part2_films_api_and_ui.py`.
- `/opt/homebrew/opt/python@3.13/bin/python3.13` (also backing `/opt/homebrew/bin/pytest`) has all dependencies installed: baseline run of BOTH `tests/test_fs037_part1_image_studio_engine.py` and `tests/test_fs037_part2_films_api_and_ui.py` passed **28/28 tests in 10.65s**.

---

## 2. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 2.1 GCS Namespace (`gs://<bucket>/image_studio/`)
All control-plane state flows strictly through GCS JSON objects with `Cache-Control: no-cache, max-age=0` and linearizable OCC CAS (`ifGenerationMatch`) — **zero tunnels (`ngrok`/`cloudflared`) and zero Google Drive media mounts**:
- `image_studio/session/active.json` — Live session state, hardware telemetry, 5s fenced heartbeat (`session_id` + `worker_token`), active job pointer, and shutdown receipt state.
- `image_studio/session/control.json` — Remote shutdown command (`{"session_id": "<sid>|*", "action": "shutdown", "requested_at": "<iso>"}`).
- `image_studio/uploads/<upload_id>/<filename>` — Lossless PNG/JPEG/WebP studio uploads (`<= 25 MiB`) with GCS custom metadata (`platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_format`).
- `image_studio/jobs/<job_id>/job.json` — Authoritative job manifest, parameters, live step progress, outputs metadata, timings, and errors. Written **FIRST** (`ifGenerationMatch=0`).
- `image_studio/jobs/<job_id>/outputs/out_<NN>.png` — Lossless output PNGs (RGB or 4-channel RGBA) with GCS custom metadata (`platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_seed_used`).
- `image_studio/inbox/<job_id>.json` — Lightweight FIFO queue pointer (`{"job_id", "job_object_path", "created_at"}`). Written **SECOND** after `job.json`, deleted **LAST** after job completion/cancellation/failure.
- `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` — Stamped notebook backup copy (`application/x-ipynb+json`).
- `refs/{people,scenes,assets/<sub_folder>,styles}/<file>.png` — Reference Library target for server-side GCS `rewriteTo` output promotion (zero local download; preserved by `delete_job` and `wipe_all_generated_videos`).

### 2.2 Current End-to-End Lifecycle Dataflow
1. **Session Boot (`POST /api/image-studio/session/boot` → `ImageStudioGCSStore.boot_session` → `films_colab.launch_image_studio_on_colab`):**
   - Validates `idle_timeout_min` (`5..180`, default `30`), `session_soft_limit_sec` (`60..86400`, default `28800`), and *(NEW in Part 1)* `precision` (`bf16` | `int8_convrot` | `auto`, default `bf16`).
   - Loads tracked `notebooks/Qwen_Image_2_1_Studio.ipynb` into memory without mutating disk, stamps `@param` lines via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, preserves `accelerator="GPU"`, `colab.gpuType="A100"`, `colab.machine_shape="hm"`.
   - Atomically writes `0o600` local copy under `<PLATODOOM_HOME>/staged_notebooks/image_studio/Qwen_Image_2_1_Studio.ipynb` and uploads backup to `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb`.
   - `mode="open_tab"`: syncs ONLY the lightweight `.ipynb` shell to Google Drive `PLATODOOM_COLAB_LAUNCHERS/` via `sync_notebook_shell_to_drive()` (failing fast with HTTP `401 DRIVE_AUTH_REQUIRED` + `download_url`, never `#create=true`).
   - `mode="autorun"`: launches isolated Selenium worker (`session_slug="films_image_studio"`, `_IMAGE_STUDIO_AUTORUN_LOCK`/`_IMAGE_STUDIO_AUTORUN_STATE` — completely isolated from MiniMax `_AUTORUN_STATE` and `_BATCH_AUTORUN_STATE`). Checks `codeCells >= 4` during hydration, triggers `Run All`, polls DOM with **Receipt-First Unassign Handling** (`PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{...}` checked BEFORE `dialogErrors`).
2. **Job Creation (`POST /api/image-studio/jobs` → `ImageStudioGCSStore.create_job`):**
   - Runs fast in-memory validation (`_validate_non_reference_fields`, `validate_explicit_dimensions`, `_normalize_single_reference_record`) before GCS RTTs.
   - Verifies `0..10` references exist in GCS (`head_object` + fallback byte inspection up to 25 MiB for legacy `refs/` lacking custom metadata) to populate `(width, height, has_alpha)`.
   - Resolves explicit multiple-of-32 `(width, height)` (`[512, 2752]`, area `<= 4,300,800`), formats `effective_prompt` via `format_rgba_effective_prompt(prompt, transparent_background)`.
   - Writes `image_studio/jobs/<job_id>/job.json` FIRST, then `image_studio/inbox/<job_id>.json` SECOND.
3. **Colab Worker Execution (`notebooks/Qwen_Image_2_1_Studio.ipynb` — Cells 1–4):**
   - **Cell 1 (Preserved Backbone + Updated Gates):** Connects `HeadlessGCSColabClient`, detects GPU/RAM/NVMe, runs fail-fast hardware gates (recording `state="error"` in `active.json` on failure), claims `active.json`, starts 5s fenced `SessionHeartbeatThread`.
   - **Cells 2–4 (CURRENTLY BROKEN `diffusers` BACKEND — TO BE REPLACED WITH NATIVE COMFYUI):**
     - Currently installs `diffusers` `QwenImage21Pipeline` (Cell 2), downloads 33.2 GB HF diffusers repo and calls `pipe.enable_model_cpu_offload()` + `pipe.vae.enable_tiling()` (Cell 3), and calls `pipe(**call_kwargs)` with GPU-pinned `use_kv_cache=True` and `callback_on_step_end` (Cell 4).
     - **Root-Cause Failure:** Deterministically OOMs on L4 22.03 GiB at Step 0 with 3 references (`13.25 GiB` pinned DiT + `1.26 GiB` stranded VAE + `6.06 GiB` GPU-only prefix KV cache + `1.92 GiB` allocator fragmentation = `21.76 / 22.03 GiB`).
   - **FS-040 Part 1 Target Flow (Cells 2–4):**
     - **Cell 2:** Clones/verifies `/content/ComfyUI` (`nodes_qwen.py` + `qwen_image21.py`), installs requirements (`huggingface_hub[hf_transfer]`, `websocket-client`, `Pillow`), runs empirical `comfy-kitchen` CUDA >= 13 kernel probe (`probe_qwen_quant_kernels`), resolves `WEIGHT_PRECISION` (`bf16` | `int8_convrot` | `auto`), fails fast with `QUANT_KERNEL_UNAVAILABLE` if explicit `int8_convrot` lacks CUDA kernels, and re-validates RAM/NVMe for resolved precision.
     - **Cell 3:** Downloads ONLY the 3 official `Comfy-Org/Qwen-Image-2.1` safetensors files into `/content/ComfyUI/models/` with warm NVMe cache skip, exports `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, launches headless `main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch` (adding `--highvram` ONLY when VRAM `>= 70.0 GiB`), verifies all 11 required nodes via `GET /object_info`, transitions `active.json` to `ready`.
     - **Cell 4:** Polls `control.json` and `inbox/` every 1.5s, claims oldest `queued` job via OCC CAS, downloads references to content-addressed cache (`gcs.download_cached`), stages into `/content/ComfyUI/input/`, wires `JoinImageWithAlpha` for RGBA refs into `TextEncodeQwenImage21` (`images.image_1..N`), connects `QwenImage21Cache(device, dtype)`, streams live WebSocket (`ws://127.0.0.1:8188/ws?clientId=...`) progress to `job.json`, honors mid-step `cancel_requested`/shutdown/supersede via `POST /interrupt` + `POST /queue`, recovers from job-level `execution_error` / OOM via `POST /free`, detects crashed ComfyUI via `proc.poll()`, uploads lossless PNGs + custom metadata to GCS, cleans per-job `input/`/`output/` files, and on exit terminates ComfyUI subprocess cleanly, updates `active.json` `offline`, emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:...`, and calls `google.colab.runtime.unassign()`.
4. **Status, Staleness, Cancel, Promote, Delete (Preserved in `ImageStudioGCSStore`):**
   - `get_session_status()` detects `> 45.0s` stale heartbeats, reconciles stuck `running` jobs claimed by the dead session to `failed` (`WORKER_LOST`), and deletes stale inbox pointers.
   - `cancel_job()` cancels `queued` immediately or sets `cancel_requested=True` on `running` (409 on terminal).
   - `promote_output_to_reference_library()` executes zero-download server-side `rewriteTo` into `refs/...`.
   - `delete_job()` removes inbox + objects strictly under `image_studio/jobs/<job_id>/`, never touching `refs/` or `uploads/`.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 `platodoom/image_studio.py`
| Symbol & Location | Current Signature / Value | Reuse / Extend Notes |
|---|---|---|
| `VALID_CONDITION_RESOLUTIONS` (L86) | `(1024, 1536, 2048)` | Extend to `(0, 1024, 1536, 2048)` (`0` = native size, no upscale). |
| `MULTI_REF_COND_RES_THRESHOLD` (L88) | `4` | **RETIRE** (remove clamp enforcement in `_validate_non_reference_fields` L629–L635). |
| `detect_image_has_alpha(data, fmt)` (L144) | Pure-stdlib PNG IHDR/tRNS + WebP VP8X/VP8L detector | Reuse intact; also mirrors lightweight PNG IHDR/tRNS inspection needed in notebook Cell 4. |
| `inspect_studio_image_payload(data, filename, *, max_bytes=MAX_UPLOAD_FILE_BYTES)` (L207) | Validates magic bytes, size `<= 25 MiB`, returns dims + `has_alpha` | Reuse intact. |
| `format_rgba_effective_prompt(prompt, transparent_background)` (L234) | Idempotent official Qwen RGBA wrapper | Reuse intact; update docstring (ComfyUI `TextEncodeQwenImage21` instead of `QwenImage21Pipeline`). |
| `compute_match_image_dimensions(src_width, src_height, resolution_tier="2k")` (L268) | Multiple-of-32 ratio math in `[512, 2752]`, `<= 4,300,800` | Reuse intact. |
| `validate_explicit_dimensions(width, height)` (L322) | Zero-clamping fail-fast dimension validator | Reuse intact. |
| `resolve_and_validate_dimensions(*, width, height, aspect_ratio_spec, resolution_tier, references)` (L363) | Resolves `(width, height, tier, spec)` | Reuse intact. |
| `_validate_non_reference_fields(payload, ref_count)` (L589) | Validates scalar job fields | **EXTEND:** remove `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`; allow `condition_resolution=0`; add `kv_cache_device` (`auto`/`gpu`/`cpu`/`off`, default `auto`) with legacy `use_kv_cache: false` -> `"off"` & `true` -> `"auto"`; add `kv_cache_dtype` (`default`/`int8`, default `default`); add `prompt_mode` (`compiled`/`raw`, default `raw`), `raw_prompt`, `compiled_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `sampler_name` (`euler`), `scheduler` (`simple`). |
| `validate_job_request(payload, *, resolved_references=None)` (L744) | Pure side-effect-free job validator | **EXTEND** return dict with all additive §4.1 fields while retaining all existing keys (including backward-compatible `prompt`, `effective_prompt`, `use_kv_cache`). |
| `ImageStudioGCSStore.boot_session(self, *, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None)` (L1016) | Calls `films_colab.launch_image_studio_on_colab(...)` | **EXTEND:** add optional `precision: str = DEFAULT_WEIGHT_PRECISION` (`"bf16"`) and forward to `launch_image_studio_on_colab(..., precision=precision)`. Default ensures untouched `platodoom/films.py:22805` keeps working! |
| `ImageStudioGCSStore.create_job(self, payload)` (L1239) | Validates, verifies refs, writes `job.json` then `inbox/<id>.json` | **EXTEND:** persist all new §4.1 fields into `job_doc`, keeping topological write order and all legacy keys intact. |
| `ImageStudioGCSStore.get_job` (L1354), `list_jobs` (L1363), `get_session_status` (L922), `request_shutdown` (L1044), `cancel_job` (L1408), `delete_job` (L1464), `promote_output_to_reference_library` (L1506), `read_media_bytes` (L1634) | Core GCS store operations | Preserve 100% intact; ensure historical FS-037 `job.json` records (missing new §4.1 keys) read cleanly without error. |

### 3.2 `platodoom/films_colab.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extend Notes |
|---|---|---|
| `_stamp_param_line(line, name, py_literal)` (L955) | Regex replaces `<NAME> = <old> #@param ...` preserving `#@param` suffix (works for both `{type:"..."}` AND `["bf16", "int8_convrot", "auto"]`!) | Reuse directly for `WEIGHT_PRECISION`. |
| `_assert_notebook_has_no_hardcoded_secrets(nb_obj, notebook_name)` (L969) | Blocks `hf_`, `AIzaSy`, `ya29.`, PEM private keys, `client_secret` | Reuse directly. |
| `validate_image_studio_session_params(*, idle_timeout_min=30, session_soft_limit_sec=28800)` (L4177) | Returns `(int, int)` | Keep return arity `(int, int)` intact so existing callers do not break; add sibling `validate_image_studio_weight_precision(precision="bf16") -> str` raising `FilmsValidationError("INVALID_PRECISION", ..., status_code=400)` (consistent with MiniMax precision validation at L1554 & L2897). |
| `build_configured_image_studio_notebook_dict(*, gcs_bucket, gcs_project_id, session_id, idle_timeout_min, session_soft_limit_sec, repo_dir, env)` (L4212) | Stamps 5 `@param` keys in memory, preserves `gpuType="A100"` & `machine_shape="hm"` | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` (`"bf16"`), stamp 6th `@param` key `"WEIGHT_PRECISION": json.dumps(eff_precision)` and add `"WEIGHT_PRECISION"` to `required_keys`. |
| `stage_image_studio_colab_notebook(gcs, *, session_id, idle_timeout_min, session_soft_limit_sec, sync_to_drive, drive_sync_fn, config, repo_dir, env)` (L4400) | Stages local `0o600` + GCS launcher + optional Drive shell | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION`, forward to `build_configured_image_studio_notebook_dict`, include `"precision": eff_precision` in return dict. |
| `launch_image_studio_on_colab(gcs, *, mode, session_id, idle_timeout_min, session_soft_limit_sec, headless, config, repo_dir, env, worker_fn, drive_sync_fn)` (L5113) | Launches `open_tab` or isolated `films_image_studio` `autorun` | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION`, validate & pass to `stage_image_studio_colab_notebook`, record `"precision": eff_precision` in `_IMAGE_STUDIO_AUTORUN_STATE`. |
| `_run_selenium_colab_image_studio_worker(...)` (L4587), `parse_image_studio_receipt_from_output` (L4526), `get_image_studio_colab_autorun_status` (L4544), `stop_image_studio_colab_autorun` (L4560), `resolve_staged_image_studio_notebook_path` (L4330) | Isolated Selenium Auto-Run monitor (`codeCells >= 4`, receipt-first unassign) | **PRESERVE 100% UNTOUCHED.** Note: notebook MUST retain exactly 4 code cells (Cells 1–4) so `code_cell_count >= 4` hydration check (L4724, L4734) continues to pass! |

### 3.3 `notebooks/Qwen_Image_2_1_Studio.ipynb` (Preserve vs. Replace)
- **Preserve in Cell 1:** `HeadlessGCSColabClient` (all auth tiers, CAS OCC, `download_cached`, `upload_file` with custom metadata), `SessionSupersededError`, `HardwareGateError`, `_CASAbort`, `_utc_iso_now`, `_parse_utc_epoch`, `detect_colab_hardware`, `SessionHeartbeatThread`, `check_shutdown_requested`, `emit_image_studio_receipt_and_unassign`, `PLATODOOM_NOTEBOOK_IMPORT_ONLY` import guard.
- **Extend in Cell 1:**
  - Add 6th `@param`: `WEIGHT_PRECISION = "bf16"  #@param ["bf16", "int8_convrot", "auto"]`
  - Update `evaluate_image_studio_hardware_gates(..., requested_precision="bf16")`:
    - VRAM `< 21.0 GiB` → `INSUFFICIENT_GPU_VRAM`
    - VRAM `>= 70.0 GiB` → `execution_mode = "comfyui_highvram"`
    - `21.0 <= VRAM < 70.0 GiB` → `execution_mode = "comfyui_dynamic_vram"`
    - Precision-aware coarse RAM & NVMe gates per §5.1:
      - `bf16`: Host RAM `>= 48.0 GiB`, NVMe free `>= 45.0 GiB`
      - `int8_convrot`: Host RAM `>= 28.0 GiB`, NVMe free `>= 26.0 GiB`
      - `auto`: Cell 1 enforces `int8_convrot` floor (`>= 28.0 GiB` RAM, `>= 26.0 GiB` NVMe) so `auto` isn't prematurely blocked on a VM where `int8_convrot` is valid, and Cell 2 re-enforces `bf16` floor (`>= 48.0 GiB` RAM, `>= 45.0 GiB` NVMe) if `auto` resolves to `bf16`!
  - Extend `claim_image_studio_session` & `record_hardware_gate_failure` payloads with §4.1 `active.json` fields: `"backend": "comfyui"`, `"precision"`, `"execution_mode"`, `"comfyui_version": ""`, `"comfy_kitchen_cuda_ready": False`.
- **Replace Cell 2 (`diffusers` install → Headless ComfyUI install + Empirical `comfy-kitchen` Kernel Gate):**
  - Modeled on `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` Cell 2, adapted for `Comfy-Org/ComfyUI` + `Qwen-Image-2.1` + `PLATODOOM_NOTEBOOK_IMPORT_ONLY` testability.
  - Verifies `/content/ComfyUI/comfy_extras/nodes_qwen.py` (contains `TextEncodeQwenImage21` & `QwenImage21Cache`) and `/content/ComfyUI/comfy/text_encoders/qwen_image21.py`.
  - Installs ComfyUI requirements + `huggingface_hub[hf_transfer]`, `hf_transfer`, `websocket-client`, `Pillow`.
  - **CRITICAL EMPIRICAL KERNEL PROBE GOTCHA (Verified from `Comfy-Org/ComfyUI/master/comfy/quant_ops.py:22-29`):**
    - `comfy/quant_ops.py` executes `ck.registry.disable("cuda")` on import whenever `torch.version.cuda is None` or `tuple(map(int, str(torch.version.cuda).split("."))) < (13,)`.
    - In the older `MiniMax_H3_Prompt_Lab_Turbo8.ipynb:76-97`, `probe_minimax_quant_kernels()` inspected `ck.list_backends()` *before* importing `comfy.quant_ops`, which risks a false-positive `cuda_avail=True` on CUDA 12.x Colab VMs!
    - **Required Fix in `Qwen_Image_2_1_Studio.ipynb` Cell 2 (`probe_qwen_quant_kernels`):**
      1. Explicitly check `torch.version.cuda` parsed tuple `>= (13, 0)` AND `sm_major >= 8`.
      2. Import `comfy.quant_ops` *first* (with `COMFY_DIR` on `sys.path`), then inspect `comfy_kitchen.list_backends()["cuda"]` confirming `available == True` and `not disabled`, plus verify `TensorWiseINT8Layout` / `int8_tensorwise` (or `quantize_per_tensor_int8` / `scaled_mm` / `apply_int8_linear`).
      3. Only set `comfy_kitchen_cuda_ready = True` when ALL checks pass.
  - **Precision Resolution (`resolve_qwen_weight_precision`):**
    - `bf16` → always `bf16`.
    - `int8_convrot` → if `not comfy_kitchen_cuda_ready`, record `state="error"` (`QUANT_KERNEL_UNAVAILABLE`) in `active.json` and fail fast before downloading!
    - `auto` → `bf16` if `gpu_vram_gb >= 70.0` or `not comfy_kitchen_cuda_ready`, else `int8_convrot`.
  - Re-verify RAM/NVMe gate for resolved precision (`48 / 45 GiB` for `bf16`, `28 / 26 GiB` for `int8_convrot`); record `state="error"` on failure.
- **Replace Cell 3 (`diffusers` download/load → Official `Comfy-Org/Qwen-Image-2.1` 3-File Download + ComfyUI `127.0.0.1:8188` Startup + 11-Node `/object_info` Probe):**
  - **Empirically Verified Exact Hugging Face Repo Paths (`Comfy-Org/Qwen-Image-2.1` tree API):**
    - `bf16` (`30.21 GiB`):
      - `diffusion_models/qwen_image_2.1_bf16.safetensors` (`13.25 GiB`)
      - `text_encoders/qwen3vl_8b_bf16.safetensors` (`16.33 GiB`)
      - `vae/qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`)
    - `int8_convrot` (`16.10 GiB`):
      - `diffusion_models/qwen_image_2.1_int8_convrot.safetensors` (`6.76 GiB`)
      - `text_encoders/qwen3vl_8b_int8_convrot.safetensors` (`8.71 GiB`)
      - `vae/qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`)
    - These relative paths mirror `/content/ComfyUI/models/` 1-to-1 (`hf_hub_download(repo_id="Comfy-Org/Qwen-Image-2.1", filename=rel_path, local_dir=comfy_models_root, token=hf_token)`).
  - Reuse `resolve_runtime_hf_token()`, `HF_HUB_DISABLE_XET="1"`, `HF_HUB_ENABLE_HF_TRANSFER="1"` with bounded resumable HTTP retry fallback and warm NVMe cache skip (checking existing files `>= min_size_bytes`).
  - Kill any stale process on port `8188`, export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in child env, launch `[sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"]` (+ `["--highvram"]` **ONLY** when `execution_mode == "comfyui_highvram"`).
  - Poll `GET http://127.0.0.1:8188/object_info` (or `/object_info/<node>`) while checking `proc.poll() is None` until **all 11 required nodes** are confirmed:
    `UNETLoader`, `CLIPLoader`, `VAELoader`, `QwenImage21Cache`, `TextEncodeQwenImage21`, `EmptyLatentImage`, `KSampler`, `VAEDecode`, `SaveImage`, `LoadImage`, `JoinImageWithAlpha`.
  - Fail fast with `COMFYUI_STARTUP_FAILED` or `MISSING_REQUIRED_COMFY_NODES` recorded to `active.json` (`state="error"`). On success, update `active.json` to `state="ready"`.
- **Replace Cell 4 (`diffusers` loop → Native ComfyUI Graph Builder, WebSocket Progress, `/interrupt` Cancel, `/free` Recovery & Clean Subprocess Teardown):**
  - **Empirically Verified Exact ComfyUI Node Inputs/Outputs (`Comfy-Org/ComfyUI` `master` + `image_qwen_image_2_1_image_edit.json`):**
    1. `UNETLoader`: `{"unet_name": "<basename>", "weight_dtype": "default"}` → `[0] MODEL`
    2. `QwenImage21Cache`: `{"model": [unet_id, 0], "device": "<auto|gpu|cpu|off>", "dtype": "<default|int8>"}` → `[0] MODEL`
    3. `CLIPLoader`: `{"clip_name": "<basename>", "type": "qwen_image", "device": "default"}` → `[0] CLIP`
    4. `VAELoader`: `{"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}` → `[0] VAE`
    5. `LoadImage` (per ref `k = 1..N`): `{"image": "<staged_name_in_comfy_input>"}` → `[0] IMAGE` (RGB), `[1] MASK` (inverted alpha `1 - a`)
    6. `JoinImageWithAlpha` (inserted for EVERY ref with `has_alpha == True` OR detected alpha channel on staged bytes): `{"image": [load_id, 0], "alpha": [load_id, 1]}` → `[0] IMAGE` (4-channel RGBA; `nodes_compositing.py:236` applies `1.0 - alpha` to restore native alpha polarity!)
    7. `TextEncodeQwenImage21`:
       - `"clip": [clip_id, 0]`
       - `"prompt": effective_prompt`
       - `"negative_prompt": negative_prompt if cfg > 1.0 else ""`
       - `"resolution": 1024 if job.get("condition_resolution") is None else int(job["condition_resolution"])` (**CRITICAL FALSY-ZERO TRAP:** DO NOT use `int(job.get("condition_resolution") or 1024)`, which would silently corrupt `0` into `1024`!)
       - `"vae": [vae_id, 0]` (connected ONLY when `N >= 1`)
       - `"images.image_1"` .. `"images.image_N"`: `[join_or_load_id, 0]` (verified exact ComfyUI v3 `io.Autogrow` flattened key format!)
       - Outputs: `[0] positive`, `[1] negative`, `[2] latent`
    8. `EmptyLatentImage`: `{"width": int(width), "height": int(height), "batch_size": 1}` → `[0] LATENT`
    9. `KSampler`: `{"model": [cache_id, 0], "positive": [enc_id, 0], "negative": [enc_id, 1], "latent_image": [latent_id, 0], "seed": seed_used, "steps": steps, "cfg": cfg, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}` → `[0] LATENT`
    10. `VAEDecode`: `{"samples": [ksampler_id, 0], "vae": [vae_id, 0]}` → `[0] IMAGE`
    11. `SaveImage`: `{"images": [vaedecode_id, 0], "filename_prefix": f"qwen21_{job_id}_{img_idx + 1:02d}"}`
  - **NEVER** use legacy `TextEncodeQwenImageEdit` or `TextEncodeQwenImageEditPlus`.
  - **WebSocket + HTTP Control Contract:**
    - Connect `ws://127.0.0.1:8188/ws?clientId=<client_id>` (with `<= 1.0–2.0s` socket recv timeout) **before** `POST /prompt` (`{"prompt": graph, "client_id": client_id}`).
    - Process `progress` (`value`, `max`), `executing` (`node is None` matching `prompt_id`), `executed`, `execution_interrupted`, `execution_error`.
    - Sync progress to `job.json` via OCC CAS at step 1, final step, every 4 steps, or `>= 2.0s` elapsed.
    - Poll `job.json.cancel_requested`, `check_shutdown_requested`, `heartbeat.superseded_event`, and `comfy_proc.poll()` every `<= 2.0s` (including while waiting in prefill/VAE encoding).
    - On cancel/shutdown/supersede: `POST /interrupt` + `POST /queue` (`{"delete": [prompt_id]}`), commit `cancelled`, delete `inbox/<job_id>.json`, keep ComfyUI warm on cancel.
    - On `execution_error`: extract node type + exception message; classify `"out of memory"` → `CUDA_OOM`, else `COMFYUI_EXECUTION_ERROR`; commit `failed`, delete `inbox/<job_id>.json`, call `POST /free` (`{"unload_models": is_oom, "free_memory": True}`), return to `ready`.
    - On `comfy_proc.poll() is not None`: mark `active.json` `state="error"` (`COMFYUI_PROCESS_CRASHED`), fail in-flight job, exit cleanly → receipt + `runtime.unassign()`.
    - Fetch output PNG path from `GET /history/<prompt_id>` (or `executed` WS event `output.images[0]`), inspect PNG width/height/alpha losslessly, upload to `image_studio/jobs/<job_id>/outputs/out_<NN>.png` with custom metadata, clean up per-job staged `input/` & `output/` files in `finally`.
    - On worker loop exit (`finally`): terminate `comfy_proc` (`terminate()` → wait → `kill()`), stop heartbeat, emit receipt + `runtime.unassign()`.

---

## 4. Required Code Edits, Callers & Downstream Consumers (Part 1 Matrix)

### 4.1 Files to Edit in Part 1
1. **`platodoom/image_studio.py`**:
   - Update module docstring and constants: `VALID_CONDITION_RESOLUTIONS = (0, 1024, 1536, 2048)`, retire `MULTI_REF_COND_RES_THRESHOLD`, add `VALID_KV_CACHE_DEVICES`, `DEFAULT_KV_CACHE_DEVICE`, `VALID_KV_CACHE_DTYPES`, `DEFAULT_KV_CACHE_DTYPE`, `VALID_WEIGHT_PRECISIONS`, `DEFAULT_WEIGHT_PRECISION`, `VALID_PROMPT_MODES`, `DEFAULT_PROMPT_MODE`, `DEFAULT_SAMPLER_NAME`, `DEFAULT_SCHEDULER`.
   - Update `_validate_non_reference_fields`, `validate_job_request`, `ImageStudioGCSStore.boot_session`, and `ImageStudioGCSStore.create_job` per §4.1 & §7.1 #2.
   - Ensure `get_job` / `list_jobs` / `get_session_status` remain 100% backward-compatible with historical FS-037 GCS objects.
2. **`platodoom/films_colab.py`**:
   - Add `VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS = ("bf16", "int8_convrot", "auto")`, `DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION = "bf16"`, and `validate_image_studio_weight_precision(...)`.
   - Extend `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, `launch_image_studio_on_colab`, and `_IMAGE_STUDIO_AUTORUN_STATE` to accept, validate, stamp, and report optional `precision` (`WEIGHT_PRECISION`).
3. **`notebooks/Qwen_Image_2_1_Studio.ipynb`**:
   - Update Cell 0 markdown, Cell 1 (`WEIGHT_PRECISION` `@param`, ComfyUI hardware gates, `active.json` §4.1 fields), and replace Cells 2–4 with the native ComfyUI worker engine while preserving `PLATODOOM_NOTEBOOK_IMPORT_ONLY`, 4 code cells, A100/High-RAM metadata, secret hygiene, and receipt/unassign invariants.
4. **`tests/test_fs037_part1_image_studio_engine.py`**:
   - Update superseded FS-037 assertions (`CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, `use_kv_cache=False` error, `Comfy-Org` forbidden string, `a100_80gb_resident`/`cpu_offload_vae_tiling`, `diffusers` Cell 3/4 harness) to verify the new FS-040 ComfyUI contracts, `WEIGHT_PRECISION` stamping, `condition_resolution=0`, `kv_cache_device`/`kv_cache_dtype`, empirical `comfy-kitchen` CUDA 13 gate, ComfyUI graph + `JoinImageWithAlpha` RGBA wiring, WebSocket progress, `/interrupt`, `/free` OOM recovery, `COMFYUI_PROCESS_CRASHED`, and backward compatibility with historical FS-037 `job.json` records.
5. **`tests/test_fs037_part2_films_api_and_ui.py`** *(Targeted 1-assertion update ONLY)*:
   - Line 710–718 currently asserts `POST /api/image-studio/jobs` with 4 refs + `condition_resolution=2048` returns `400 CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`. Update this assertion so the full FS-037 Part 2 suite stays 100% green after retiring the custom multi-ref VRAM clamp in Part 1!

### 4.2 Upstream Callers & Downstream Consumers Verified (Read-Only Compatibility Matrix)
| Caller / Consumer | Exact Call Site | Compatibility Invariant for Part 1 |
|---|---|---|
| `platodoom/films.py` (`POST /api/image-studio/session/boot`) | L22805–L22812 | Calls `boot_session(mode=..., idle_timeout_min=..., session_soft_limit_sec=..., headless=..., worker_fn=..., drive_sync_fn=...)` **without** `precision`. Adding optional `precision="bf16"` preserves 100% compatibility! |
| `platodoom/films.py` (`POST /api/image-studio/jobs` & UI JS) | L19096–L19102, L22934 | UI JS currently sends `use_kv_cache: true` without `kv_cache_device`, `kv_cache_dtype`, or `prompt_mode`. Defaulting `prompt_mode="raw"`, mapping `use_kv_cache=True` → `kv_cache_device="auto"`, and emitting `"use_kv_cache": True` in `job.json` preserves 100% compatibility with untouched `platodoom/films.py` and `tests/test_fs037_part2_films_api_and_ui.py:649`! |
| `platodoom/films.py` (`GET /api/image-studio/status` & UI session bar) | L18113, L22782 | Reads `sess.execution_mode`, `sess.jobs_completed`, `sess.idle_remaining_sec`, `sess.message`, `sess.error`. New values `"comfyui_dynamic_vram"` / `"comfyui_highvram"` render cleanly. |
| `platodoom/films.py` (`_enrich_image_studio_job`) | L19678–L19697 | Enriches `job["references"]` and `job["outputs"]` using `gcs_object_path`. Unchanged output schema keeps lightbox, download, and promote working identically. |
| `platodoom/gcs_storage.py` (`wipe_all_generated_videos`) | L3688–L3699 | Preserves `image_studio/` and `refs/` untouched. |
| `platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json` | 179-entry manifest | No new files added to runtime bundle in Part 1; parity test in `tests/test_fs037_part1_image_studio_engine.py:1547` remains green. |

---

## 5. High-Risk Engineering Traps Identified During Discovery
1. **Python Falsy-Zero Bug on `condition_resolution = 0`:** In the prior notebook (`Qwen_Image_2_1_Studio.ipynb` Cell 4 L48), `int(job.get("condition_resolution") or 1024)` evaluated `0 or 1024 == 1024`. Both `platodoom/image_studio.py` and the new ComfyUI graph builder MUST check `is None` explicitly so `condition_resolution = 0` passes `0` cleanly to `TextEncodeQwenImage21.resolution`.
2. **`comfy/quant_ops.py` CUDA `< 13.0` Disabling Import Order:** Checking `comfy_kitchen.list_backends()` before importing `comfy.quant_ops` (or ignoring `torch.version.cuda < (13, 0)`) can falsely report INT8 kernel readiness on CUDA 12.x Colab VMs. Probe MUST enforce `torch.version.cuda >= (13, 0)` AND import `comfy.quant_ops` prior to checking `comfy_kitchen.list_backends()["cuda"]`.
3. **Alpha Polarity on `LoadImage` → `JoinImageWithAlpha`:** Confirmed directly from `Comfy-Org/ComfyUI` `comfy_extras/nodes_compositing.py:236` (`alpha = 1.0 - resize_mask(...)`): wiring `LoadImage[0]` (`IMAGE`) → `JoinImageWithAlpha.image` and `LoadImage[1]` (`MASK`) → `JoinImageWithAlpha.alpha` un-inverts the mask into genuine 4-channel RGBA without any extra `InvertMask` node.
4. **ComfyUI v3 `io.Autogrow` Input Keys:** Confirmed directly from `image_qwen_image_2_1_image_edit.json` and `nodes_qwen.py:132-139`: `TextEncodeQwenImage21` expects flattened keys `"images.image_1"` .. `"images.image_10"` in the `/prompt` API inputs dict (NOT `"image_1"` or nested `"images": {...}`).
5. **Selenium Auto-Run 4-Code-Cell Hydration Gate:** `platodoom/films_colab.py:4724` waits for `codeCells >= 4`. Keep `notebooks/Qwen_Image_2_1_Studio.ipynb` at exactly 1 markdown cell (Cell 0) + 4 code cells (Cells 1–4).
6. **Backward Compatibility of `use_kv_cache` + `kv_cache_device`:** Existing `films.py:19102` and `test_fs037_part2_films_api_and_ui.py:649` pass/assert `use_kv_cache: True`. Map omitted `kv_cache_device` + `use_kv_cache=False` → `"off"`, `use_kv_cache=True` → `"auto"`, reject contradictory combinations or non-boolean `use_kv_cache`, and always emit both `kv_cache_device` and boolean `use_kv_cache = (kv_cache_device != "off")` in `job.json`.
