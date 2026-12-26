# Codebase & Runtime Dataflow Map — FS-040 Part 2 of 2

**Run ID:** `20261226T215932-441-4c52`  
**Branch:** `agent/codebase-mapper-20261226T215932-441-4c52`  
**Specification:** [functional_specification_040.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T215932-441-4c52/functional_specification_040.md) (§3, §4.2, §4.4, §5.2, prompt-compiler/linter/UI rows of §6, §7.1 #1/#3/#5)  
**Domain Vocabulary:** Aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T215932-441-4c52/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Discovery Scope & Strict Architectural Boundaries

### 1.1 Part 2 of 2 Active Scope
FS-040 Part 1 (merged in commit `49bd8b6`) already delivered the native headless ComfyUI Colab worker (`notebooks/Qwen_Image_2_1_Studio.ipynb`), 6-`@param` `WEIGHT_PRECISION` notebook staging (`platodoom/films_colab.py`), and zero-custom-VRAM-math domain schema extensions (`platodoom/image_studio.py`).

Part 2 of 2 builds strictly on top of those merged Part 1 interfaces to deliver:
1. **New module `platodoom/image_prompt_compiler.py`**: Authoritative `Qwen/Qwen-Image-2.1` multimodal prompt compiler (`agy-local` default + optional direct multimodal `gemini`), `< 5 ms` pure-stdlib deterministic syntax linter, bounded 1-retry structural validator/repair, isolated `0o700` reference downscale staging (`<= 1,048,576` px), and `Auto` canvas aspect-ratio resolver (§3.1–§3.5, §5.2).
2. **Loopback HTTP API & UI updates in `platodoom/films.py`**:
   - New routes: `POST /api/image-studio/compile-prompt` and `POST /api/image-studio/lint-prompt`.
   - Extended routes: `GET /api/image-studio/status` (`compiler_backends`), `POST /api/image-studio/session/boot` (`precision`), and `POST /api/image-studio/jobs` (`auto_compile` + `aspect_ratio_spec="auto"` resolution).
   - Updated `#imageStudioView` HTML/CSS/JS controls: ComfyUI/precision status pill, `Weights` boot selector, `Compiled (Qwen 2.1)` vs `Raw / Verbatim` mode toggle, `Compile Prompt` + editable Compiled Prompt preview + ratio chip, live inline Syntax Lint bar with 1-click `Fix Tags`, `Auto (Compiler Recommended)` aspect ratio option, `Native (0 — No Upscale)` condition resolution (removing retired `N >= 4` multi-ref UI clamp and fixing JS falsy-`0` coercion), `KV Cache Device` + `KV Cache Precision` controls, and gallery Raw/Compiled prompt toggle (§4.2, §4.4).
3. **Runtime bundle manifest parity**: Synchronize `"platodoom/image_prompt_compiler.py"` into `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
4. **Automated contract tests + live Playwright UI verification** (§7.1 #1/#3/#5).

### 1.2 Preserved Part 1 & Out-of-Scope Boundaries (DO NOT MODIFY)
- **Part 1 Merged Modules (Leave Intact):** `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py`.
- **Read-Only Reference Compilers (Reuse/Mirror Only — Do Not Modify):** `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/person_ortho.py`, `platodoom/rsi/agy_runner.py`.
- **Out-of-Scope Subsystems:** `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/batch_queue.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/afk/`, `platodoom/rsi/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.

---

## 2. Current Project Shape, Entry Points & Verified Runtime Environment

### 2.1 Active Entry Points & Runtime Packaging
| Component | Path | Role |
|---|---|---|
| Node CLI bootstrapper | `bin/platodoom.mjs` | Computes SHA-256 digest over `RUNTIME_BUNDLE_MANIFEST` (`L16-L185`), syncs `.platodoom/runtime/`, spawns `python3 -m platodoom.cli`. |
| Python runtime bundler | `platodoom/bundle.py` | Authoritative `RUNTIME_BUNDLE_MANIFEST` (`L28-L197`); parity with `bin/platodoom.mjs` is strictly enforced by 6+ existing test suites. |
| Local Studio HTTP server + UI | `platodoom/films.py` | `FilmsLocalServer` (`L19700`), single-file studio HTML/CSS/JS renderer (`_render_studio_html`), `/api/image-studio/*` routes (`L22806-L23045`), `FILMS_MODES_REGISTRY["image"]` (`L177-L198`). |
| Image Studio GCS Domain Engine | `platodoom/image_studio.py` | Part 1 merged pure-stdlib validation + `ImageStudioGCSStore` (`L1066-L1931`) owning `gs://<bucket>/image_studio/`. |
| Primary-Source Prompt Research | `docs/qwen_image_2_1_prompt_syntax_research.md` | Verified `system_prompt_t2i.txt`, `system_prompt_edit.txt`, `pe_core.py`, and ComfyUI `TextEncodeQwenImage21` contracts. |
| Existing API/UI & Part 1 Tests | `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part1_comfyui_worker_and_store.py`, `tests/test_fs034_studio_declutter_and_previews.py` | Local loopback `FilmsLocalServer` + fake GCS server harness, JS `node --check` gate, FS-034 banned-markup audit, and Part 1 cold-import/schema tests. |

### 2.2 Empirically Probed Local Environment Baseline
- **Headless `agy` CLI:** Installed and executable at `/Users/diesel/.local/bin/agy`.
- **Python & Pillow:** Python `3.14.7`, Pillow (`PIL`) `12.3.0` available locally.
- **Cold Import Hygiene Baseline:** `platodoom.image_studio` + `platodoom.films` import with **`heavy loaded: []`** (zero eager `PIL`, `numpy`, `torch`, `selenium`, `google`, `websocket`). `tests/test_fs040_part1_comfyui_worker_and_store.py:598-624` enforces `import platodoom.image_studio <= 500 ms` with zero heavy imports; `tests/test_fs037_part2_films_api_and_ui.py:163-173` enforces `platodoom films image --no-open --json <= 500 ms`.
  - **Architectural Implication:** `platodoom/image_prompt_compiler.py` MUST be pure stdlib at module top level (lazy-importing `PIL` only inside its reference-downscaling function and `google.genai` only inside its Gemini backend) AND MUST be imported lazily inside `/api/image-studio/*` route handlers in `platodoom/films.py` so server cold boot pays `0 ms` overhead.
- **Playwright Runtime:** `playwright` Python/Node packages are not pre-installed in the default system Python/Node; live browser verification against local `FilmsLocalServer` should use the available Playwright browser harness / MCP server.

---

## 3. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 3.1 Existing Authenticated Loopback Request Path (`platodoom/films.py`)
```text
Browser UI (#imageStudioView in _render_studio_html)
  └─ apiFetch(url, opts)  [attaches HttpOnly session cookie + X-Platodoom-CSRF header]
       └─ FilmsLocalServer._build_handler_class() (films.py:20485)
            ├─ _guard_api(require_csrf=(method not in ("GET","HEAD"))) (L20591-L20616, L20697-L20700)
            │    ├─ Host == 127.0.0.1 / localhost        (403 FORBIDDEN_HOST)
            │    ├─ Origin matches loopback              (403 FORBIDDEN_ORIGIN)
            │    ├─ Sec-Fetch-Site in {same-origin,none} (403 FORBIDDEN_CROSS_SITE)
            │    ├─ Valid platodoom_films_session cookie (403 SESSION_REQUIRED)
            │    └─ Valid X-Platodoom-CSRF on mutations  (403 CSRF_MISMATCH)
            └─ /api/image-studio/* route dispatch (L22806-L23045)
                 └─ ImageStudioGCSStore (image_studio.py:1066) -> FilmsGCSStore -> gs://<bucket>/
                      ├─ image_studio/session/active.json   (Colab ComfyUI worker heartbeat/state)
                      ├─ image_studio/session/control.json  (remote shutdown signal)
                      ├─ image_studio/uploads/<id>/<file>   (direct RGBA-preserving uploads)
                      ├─ image_studio/jobs/<job_id>/job.json + outputs/out_<NN>.png
                      ├─ image_studio/inbox/<job_id>.json   (FIFO pointer written AFTER job.json)
                      ├─ image_studio/launchers/<file>.ipynb
                      └─ refs/{people,scenes,assets,styles}/ (shared Reference Library, read & promote target)
```
Error handling (`films.py:23060-23077`): `FilmsError` / `FilmsValidationError` automatically serialize via `exc.status_code` + `exc.to_payload()`; any custom error with `.status_code` + `.to_payload()` also maps cleanly. All new compiler/linter errors MUST raise `FilmsError` / `FilmsValidationError` with exact FS-040 HTTP codes (`400`, `502`, `503`, `504`).

### 3.2 Target Part 2 Dataflows (Additions & Extensions)
1. **Live Syntax Lint (`POST /api/image-studio/lint-prompt`):**
   - Pure stdlib regex/scanner (`<= 5 ms`, zero GCS/LLM/disk I/O) → returns `{ok, valid, warnings: [{code, severity, message, ...}], suggested_prompt}`.
   - Runs continuously on client prompt/tray changes (with client-side mirror or debounced call to `/api/image-studio/lint-prompt`) and renders inline warnings + 1-click `Fix Tags`.
2. **Local Multimodal Prompt Compilation (`POST /api/image-studio/compile-prompt`):**
   - Validates `prompt`, `references` (`0..10` validated via `validate_media_proxy_path`), `transparent_background`, `resolution_tier` (`"2k"`/`"1k"`), and `backend` (`"agy-local"` default or `"gemini"`).
   - Verifies referenced GCS objects exist via `ImageStudioGCSStore` / `FilmsGCSStore` (zero GCS writes/mutations).
   - When `N >= 1`: downloads reference bytes with bounded concurrency (`<= 4` threads) into an isolated `0o700` temp directory, downscales any image with `width * height > 1_048_576` (`1024 × 1024` pixel area) preserving aspect ratio (lazy `PIL`), and builds explicit slot mapping (`<image1> -> file_1`, ..., `<imageN> -> file_N`).
   - Invokes selected local backend (`agy-local` via `Popen` in isolated process group with `--output-format json --json-schema <path> --add-dir <0o700_dir>`, OR `gemini` with inline downscaled image parts + structured JSON schema) inside hard `60s` timeout budget.
   - Normalizes and validates JSON output (`rewritten_prompt`, `wh_ratio`, `ratio_follow`), runs deterministic syntax/structural checks, performs at most **1 bounded repair retry** on hard rule violation, fails fast with `502 INVALID_COMPILED_PROMPT` if still broken, purges `0o700` temp dir unconditionally in `try/finally`.
   - Computes `effective_prompt` via `format_rgba_effective_prompt(compiled_prompt, transparent_background)` and `recommended_dimensions` via `OFFICIAL_{2K,1K}_ASPECT_RATIOS` / `compute_match_image_dimensions`.
3. **Auto-Compile & Auto-Ratio Job Enqueue (`POST /api/image-studio/jobs`):**
   - Raw callers omitting `prompt_mode` stay 100% backward-compatible (`prompt_mode="raw"`).
   - If `prompt_mode == "compiled"` and `compiled_prompt` is missing/empty (or `auto_compile=True` without pre-compiled prompt): compiles locally first via `compile_qwen_image_prompt(...)`; fails fast on any compiler error WITHOUT writing `job.json` or `inbox/<id>.json`.
   - If `aspect_ratio_spec == "auto"`: resolves deterministically from `compiler_ratio_suggestion` (`ratio_follow` `"<imageK>"` → `"match_image_K"`; `wh_ratio` → preset or multiple-of-32 dims; fallback `"1:1"` if `N == 0` else `"match_image_1"` when both empty) BEFORE calling untouched `ImageStudioGCSStore.create_job(...)`.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Cross-Module Contracts)

### 4.1 `platodoom/image_studio.py` (Part 1 Merged — Reuse Public Interfaces, DO NOT MODIFY)
| Symbol | Location | Exact Signature / Value | Reuse Role & Critical Contract |
|---|---|---|---|
| `OFFICIAL_2K_ASPECT_RATIOS`, `OFFICIAL_1K_ASPECT_RATIOS` | `L62-L81` | 7 presets each (`"1:1"`, `"4:3"`, `"3:4"`, `"3:2"`, `"2:3"`, `"16:9"`, `"9:16"`) | Reuse for compiler `wh_ratio` preset lookup and `recommended_dimensions`. |
| `VALID_RESOLUTION_TIERS`, `MAX_REFERENCE_IMAGES`, `DIM_MULTIPLE`, `MIN_SIDE_PX`, `MAX_SIDE_PX`, `MAX_PIXEL_AREA` | `L57-L83` | `("2k","1k")`, `10`, `32`, `512`, `2752`, `4_300_800` | Reuse for exact dimension bounds and ref-count validation. |
| `VALID_CONDITION_RESOLUTIONS`, `VALID_KV_CACHE_DEVICES`, `VALID_KV_CACHE_DTYPES`, `VALID_WEIGHT_PRECISIONS`, `VALID_PROMPT_MODES`, `VALID_COMPILER_BACKENDS` | `L84-L97` | `(0,1024,1536,2048)`, `("auto","gpu","cpu","off")`, `("default","int8")`, `("bf16","int8_convrot","auto")`, `("compiled","raw")`, `("agy-local","gemini")` | Authoritative enums already enforced by `create_job()` and `boot_session()`. |
| `RGBA_PROMPT_PREFIX`, `RGBA_PROMPT_SUFFIX`, `format_rgba_effective_prompt` | `L111-L112`, `L249-L280` | `format_rgba_effective_prompt(prompt: str, transparent_background: bool) -> str` | Reuse directly in `compile-prompt` for idempotent `effective_prompt`. |
| `compute_match_image_dimensions` | `L283-L327` | `compute_match_image_dimensions(src_width: int, src_height: int, resolution_tier: str = "2k") -> Tuple[int, int]` | Reuse directly for `ratio_follow` (`<imageK>`) and custom `wh_ratio` dimension calculation. |
| `validate_media_proxy_path`, `derive_reference_source_kind`, `inspect_studio_image_payload` | `L222-L246`, `L435-L497` | Validate `refs/` + `image_studio/` paths (`400`/`403`) & inspect width/height/format/alpha | Reuse in `compile-prompt` reference verification without re-implementing traversal guards. |
| `validate_weight_precision` | `L659-L678` | `validate_weight_precision(precision: Any = "bf16") -> str` | Already called inside `ImageStudioGCSStore.boot_session(...)`. |
| `ImageStudioGCSStore.boot_session` | `L1254-L1281` | `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, precision="bf16", headless=False, ...)` | Already accepts `precision` and forwards to `launch_image_studio_on_colab`; `films.py` just needs to pass `precision` from POST body! |
| `ImageStudioGCSStore.create_job` | `L1515-L1640` | `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` | Already validates & persists all FS-040 fields (`raw_prompt`, `compiled_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `condition_resolution`, `kv_cache_device`, `kv_cache_dtype`, `sampler_name`, `scheduler`). |
| `ImageStudioGCSStore.get_session_status` | `L1162-L1252` | `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` | Returns `session` (including ComfyUI `backend`, `precision`, `execution_mode`), `inbox_count`, `autorun`, `drive_auth`. |
| `ImageStudioGCSStore.read_media_bytes` | `L1922-L1931` | `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` | Reuse to fetch reference bytes (`<= 25 MiB`) from GCS for multimodal compilation. |

> **CRITICAL INTEROP CONSTRAINTS IN UNTOUCHED `platodoom/image_studio.py`:**
> 1. **`compiled_prompt` Mandatory in `compiled` Mode (`L740-L762`):** `create_job()` raises `400 MISSING_COMPILED_PROMPT` if `prompt_mode == "compiled"` and `compiled_prompt` is omitted/empty. Therefore `POST /api/image-studio/jobs` in `films.py` MUST run `auto_compile` before calling `create_job()`.
> 2. **`aspect_ratio_spec == "auto"` Not Accepted by `create_job()` (`L398-L432`):** `resolve_and_validate_dimensions()` only accepts presets (`"1:1"`..`"9:16"`), `"custom"`, or `"match_image_1"`..`"match_image_10"`. Therefore `films.py` / `image_prompt_compiler.py` MUST resolve `"auto"` to a concrete `aspect_ratio_spec` (and optional explicit `(width, height)` for non-preset custom ratios) before calling `create_job()`.
> 3. **KV Cache Mutual Consistency Guard (`L927-L932`):** `create_job()` raises `400 INVALID_KV_CACHE_SETTING` if `use_kv_cache=True` is sent alongside `kv_cache_device="off"`. The UI MUST omit `use_kv_cache` or explicitly set `use_kv_cache: kvCacheDevice !== "off"`.
> 4. **Strict `syntax_warnings` Schema (`L796-L826`):** Each item in `job.json`'s `syntax_warnings` MUST be an object with non-empty string `code`, `severity`, and `message`.

### 4.2 `platodoom/episode_compiler.py` & `platodoom/rsi/agy_runner.py` (Read-Only Reference — DO NOT MODIFY)
| Symbol | Location | Exact Signature / Behavior | Reuse / Mirror Notes |
|---|---|---|---|
| `_resolve_agy_binary` | `episode_compiler.py:248-261` | `_resolve_agy_binary(env=None) -> Optional[str]` | Checks `PLATODOOM_AGY_BIN` → `shutil.which("agy")` → `~/.local/bin/agy`. Import and reuse directly. |
| `check_plain_agy_preflight` | `episode_compiler.py:267-290` | `check_plain_agy_preflight(*, env=None) -> Dict[str, Any]` | Zero MCP probing; raises `FilmsError("AGY_UNAVAILABLE", ..., status_code=503)`. Reuse directly (or wrap message for Image Studio Raw fallback). |
| `_extract_json_object_from_text` | `episode_compiler.py:389-450` | `_extract_json_object_from_text(raw_text: str) -> Dict[str, Any]` | Unwraps `agy --output-format json` (`structured_output` / `response`) and fenced JSON. Reuse directly (re-mapping `AGY_MALFORMED_OUTPUT` → `PROMPT_COMPILE_FAILED` where needed). |
| `DEFAULT_AGY_COMPILER_MODEL`, `DEFAULT_AGY_COMPILER_EFFORT` | `episode_compiler.py:122-123` | `"gemini-4-hydrogen-high"`, `"high"` | Reuse defaults + support `PLATODOOM_AGY_COMPILER_MODEL` / `PLATODOOM_AGY_COMPILER_EFFORT`. |
| `_invoke_headless_agy` CLI flags | `episode_compiler.py:495-520` | `[agy_bin, "--output-format", "json", "--json-schema", schema_path, "--disable-slash-commands", "--dangerously-skip-permissions", "--print-timeout", f"{N}s", "--add-dir", dir, "--print", prompt]` | Mirror exact flags in `image_prompt_compiler.py`. |
| `_terminate_process_gracefully` + `start_new_session` | `rsi/agy_runner.py:345-386, 458-470` | `subprocess.Popen(..., start_new_session=(os.name == "posix"))` + `os.killpg(pgid, SIGTERM)` → 3s wait → `os.killpg(pgid, SIGKILL)` | **CRITICAL IMPROVEMENT OVER `episode_compiler.py`:** `episode_compiler._invoke_headless_agy` uses `subprocess.run()` without process-group cleanup. Implement `Popen(..., start_new_session=(os.name == "posix"))` + `os.killpg` teardown in `image_prompt_compiler.py` on timeout (while honoring an injectable `subprocess_fn` for unit tests!). |

### 4.3 `platodoom/gemini_compiler.py` & `platodoom/person_ortho.py` (Read-Only Reference — DO NOT MODIFY)
| Symbol | Location | Exact Signature / Behavior | Reuse / Adaptation Notes |
|---|---|---|---|
| `resolve_compiler_gemini_api_key` | `gemini_compiler.py:80-108` | `resolve_compiler_gemini_api_key(*, api_key=None, config=None, env=None) -> Tuple[str, str]` | Reuse directly (`PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `config["films"]["gemini_api_key"]` → `~/.platodoom/config.json`). |
| `resolve_compiler_model_id` | `gemini_compiler.py:111-132` | `resolve_compiler_model_id(*, model_id=None, config=None, env=None) -> str` | Reuse directly (`PLATODOOM_GEMINI_COMPILER_MODEL` → `batch`/`films` config → `"gemini-2.5-flash"`). |
| `_sanitize_schema_for_legacy_genai`, `_extract_text_from_genai_response`, `GEMINI_REST_API_BASE` | `gemini_compiler.py:61, 135-171` | OpenAPI schema sanitizer, candidate text extractor, REST endpoint base | Reuse directly in `image_prompt_compiler.py`'s multimodal Gemini caller. |
| `FatalGeminiAuthOrBillingError`, `_classify_gemini_fatal_error` | `person_ortho.py:49-60`, `gemini_compiler.py:55` | Classifies 401/402/403 fatal auth/billing errors (`0` retries) | Reuse to fail fast; map missing key to `FilmsError("GEMINI_NOT_CONFIGURED", ..., status_code=503)` per FS-040 §3.1 & §6 #5. |
| **Multimodal Gap in `gemini_compiler.py`** | `gemini_compiler.py:174-350` | `invoke_gemini_structured_json` & `_call_gemini_rest_fallback` ONLY accept text `user_prompt` (zero image parts!) | **Do NOT call `invoke_gemini_structured_json` blindly for `N >= 1` edits!** Implement multimodal parts inside `image_prompt_compiler.py`: `google.genai.types.Part.from_bytes(data=img_bytes, mime_type=mime)` for SDK path and `{"inlineData": {"mimeType": mime, "data": b64_str}}` for stdlib HTTPS REST fallback, keeping `gemini_compiler.py` untouched. |

---

## 5. Required Code Additions, Edits, Callers & Regression Guardrails

### 5.1 New File: `platodoom/image_prompt_compiler.py`
- **Cold Import Rule:** Pure stdlib imports ONLY at top level (`base64`, `concurrent.futures`, `json`, `math`, `os`, `pathlib`, `re`, `signal`, `subprocess`, `tempfile`, `time`, `typing`, `urllib.*`). Lazy-import `PIL.Image` / `PIL.ImageOps` inside downscaler and `google.genai` inside Gemini path.
- **Public API Surface to Provide:**
  1. `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT`, `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT`, `QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA`, `IMAGE_MAX_PIXELS = 1_048_576`, `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0`.
  2. `lint_qwen_image_prompt(prompt: str, reference_count: int = 0) -> Dict[str, Any]` (`<= 5 ms`, zero I/O):
     - Enforces all 5 FS-040 §3.4 lint rules: `SPACED_IMAGE_TAG` (matches `<image 1>`, `<Image 2>`, `[image1]`, `Picture 1`, `<Picture 1>` with 1-click `suggested_prompt` rewriting to `<image1>`..`<imageN>` for `N >= 2`), `OUT_OF_RANGE_IMAGE_TAG` (`<imageK>` where `K > N` or `N == 0`, severity `"error"`), `UNREFERENCED_MULTI_REF_SLOTS` (`N >= 2` with unmentioned slots), `SINGLE_EDIT_EXPLICIT_TAG` (`N == 1` containing `<image1>`), `RATIO_OR_RES_IN_PROMPT` (`16:9`, `2048x2048`, `2K`, `4K`, `8K`, etc.).
     - Returns `{ok: True, valid: bool, warnings: [...], suggested_prompt: Optional[str]}`.
  3. `get_image_prompt_compiler_backends(*, config=None, env=None) -> Dict[str, Any]`:
     - Fast (`< 50 ms`) availability check for `agy-local` (`_resolve_agy_binary`) and `gemini` (`resolve_compiler_gemini_api_key`), returning `{default_backend: "agy-local", backends: {"agy-local": {...}, "gemini": {...}}}`.
  4. `resolve_compiler_canvas_dimensions(*, wh_ratio: str, ratio_follow: str, resolution_tier: str, references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]`:
     - Deterministic resolver for FS-040 §3.5: maps `ratio_follow` (`<imageK>`) → `aspect_ratio_spec = f"match_image_{k}"` + `compute_match_image_dimensions(...)`, or `wh_ratio` (`"16:9"`, etc., or arbitrary `"W:H"`) → preset / multiple-of-32 dimensions within `[512, 2752]` & `<= 4,300,800` px.
  5. `compile_qwen_image_prompt(...) -> Dict[str, Any]`:
     - Validates `prompt`, `references` (`0..10`), `transparent_background`, `resolution_tier`, `backend` (`"agy-local"` or `"gemini"`).
     - Resolves/downloads GCS references via `store` (`ImageStudioGCSStore` / `FilmsGCSStore`) with `<= 4` threads, stages downscaled copies (`<= 1,048,576` px) into `0o700` temp dir, purges temp dir unconditionally in `try/finally`.
     - Executes `agy-local` (with POSIX process-group timeout cleanup, `--json-schema`, `--add-dir <0o700_dir>`, zero MCP) OR `gemini` (multimodal inline image bytes + structured JSON schema), bounded to `<= 60.0s`.
     - Runs post-compile normalization & strict rule verification (T2I declarative / zero commands / zero buzzwords / zero ratio strings / `ratio_follow == ""`; Edit single-paragraph `\n`-free / no `<image1>` when `N == 1` / zero-space `<image1>..<imageN>` & no out-of-range tags when `N >= 2` / mutual exclusivity of `wh_ratio` & `ratio_follow`), runs at most **1 bounded repair retry** feeding exact violation back inside remaining timeout budget, fails fast with `FilmsError("INVALID_COMPILED_PROMPT", ..., status_code=502)` if still broken.
     - Returns `{ok, mode, raw_prompt, compiled_prompt, effective_prompt, wh_ratio, ratio_follow, recommended_dimensions, syntax_warnings, compiler_backend, elapsed_ms}`.

### 5.2 Edited File: `platodoom/films.py`
| Section & Exact Lines | Current State | Required Part 2 Edit |
|---|---|---|
| `FILMS_MODES_REGISTRY["image"]` (`L177-L198`) | Still describes `diffusers` `QwenImage21Pipeline` / `FlowMatchEulerDiscreteScheduler` / `Full BF16`. | Update `workflow_engine` / `sampling_profile` text to ComfyUI (`euler`, `simple`, `40` steps, `cfg: 1.0`, `bf16` / `int8_convrot`), while preserving every key asserted by `tests/test_fs037_part2_films_api_and_ui.py:130-149`. |
| `FilmsLocalServer.__init__` (`L19710-L19747`) | Accepts `agy_runner_fn`, `image_studio_worker_fn`, `image_studio_now_fn`, `config`, `env`, `gcs_store`. | Add optional `genai_client_fn: Optional[Callable[..., Any]] = None` attribute (`self._genai_client_fn`) so `POST /api/image-studio/compile-prompt` & `jobs` `auto_compile` are cleanly testable for both `agy-local` and `gemini` backends. |
| `GET /api/image-studio/status` (`L22806-L22810`) | Returns `store.get_session_status(reconcile_stale_jobs=True)` only. | Merge `compiler_backends` from lazy `get_image_prompt_compiler_backends(config=owner._config_override, env=owner.env)` and expose active session `backend`, `precision`, `execution_mode` cleanly (while keeping all existing FS-037 keys intact). |
| `POST /api/image-studio/session/boot` (`L22812-L22841`) | Passes `mode`, `idle_timeout_min`, `session_soft_limit_sec`, `headless`; **omits `precision`**. | Extract `precision = body.get("precision")` (when `"precision" in body` else default `"bf16"`) and pass `precision=precision` into `store.boot_session(...)`. |
| **NEW** `POST /api/image-studio/lint-prompt` (insert near `L22806`) | Missing. | Under existing `/api/` cookie + CSRF guard (`L20697`), parse JSON body (`prompt`, `reference_count`), validate types fail-fast (`400`), invoke `lint_qwen_image_prompt(...)` in `< 5 ms`, return `200`. |
| **NEW** `POST /api/image-studio/compile-prompt` (insert near `L22806`) | Missing. | Under existing `/api/` cookie + CSRF guard, parse JSON body (`prompt`, `references`, `transparent_background`, `resolution_tier`, `backend`), invoke `compile_qwen_image_prompt(...)` passing `owner._get_image_studio_store()`, `config=owner._config_override`, `env=owner.env`, `agy_runner_fn=owner._agy_runner_fn`, `genai_client_fn=owner._genai_client_fn`. Zero GCS mutations. |
| `POST /api/image-studio/jobs` (`L22932-L22938`) | Passes `body` raw to `store.create_job(body)`. | Support `auto_compile` (if `prompt_mode == "compiled"` and `compiled_prompt` omitted/empty, compile locally first via `compile_qwen_image_prompt` and populate `compiled_prompt`, `raw_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`); resolve `aspect_ratio_spec == "auto"` from `compiler_ratio_suggestion` into concrete preset / `match_image_K` / explicit `(width, height)` before calling `store.create_job(job_payload)`. Keep raw callers without `prompt_mode` 100% backward-compatible. |
| Image Studio CSS (`L5591-L5855`) | Styles session bar, ref tray, prompt panel, advanced drawer, gallery cards. | Add clean utility-only styles for prompt mode segmented switch, compiled prompt preview box, ratio recommendation chip, inline syntax lint bar (warn/error + `Fix Tags` button), and collapsible raw/compiled prompt disclosure on gallery cards. |
| Image Studio HTML (`L7032-L7230`) | Static `Full BF16` pill; no `Weights` selector; single prompt textarea; no prompt mode toggle / compile button / compiled preview / lint bar; `#imgConditionResSelect` lacks `0` and has `1-3 refs only` hint; lacks KV Cache Device & Precision controls. | Add `imgWeightPrecisionSelect` (`bf16`/`int8_convrot`/`auto`), Prompt Mode toggle (`Compiled (Qwen 2.1)` default / `Raw / Verbatim`), `Compile Prompt` button + compiler backend selector/badge, editable Compiled Prompt preview textarea + ratio chip, live Syntax Lint banner + `Fix Tags`, `Native (0 — No Upscale)` in `#imgConditionResSelect`, `KV Cache Device` (`auto`/`gpu`/`cpu`/`off`) & `KV Cache Precision` (`default`/`int8`) in `#imgAdvancedDrawer`. **Preserve all 35 DOM IDs tested in `test_fs037_part2_films_api_and_ui.py:893-931` and avoid ALL FS-034 banned markup strings (`test_fs034_studio_declutter_and_previews.py:362-425`, notably `< 10 ms`, `PNG · JPEG · WebP`, `<footer`).** |
| Image Studio JS Controller (`L17910-L19290`) | **4 existing defects to remediate for FS-040:**<br>1. `formatImgSessionLabel()` (`L18061-L18100`) hardcodes `"Downloading Model (33.2 GB)"` and doesn't display `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)`.<br>2. `bootImageStudioSession()` (`L18181-L18200`) does not send `precision`.<br>3. **Retired VRAM clamp + JS falsy-`0` bug:** `syncImgAfterRefMutation` (`L18310`), `renderImgAdvancedControls` (`L18631-L18649`), `submitImageStudioJob` (`L19081`: `Number(...) || 1024`), and `change` handler (`L19248`: `Number(val || 1024)`) both lock `N >= 4` to `1024` AND silently turn `condition_resolution = 0` (`Native`) into `1024`!<br>4. `submitImageStudioJob()` (`L19105`) hardcodes `use_kv_cache: true` without `kv_cache_device`/`kv_cache_dtype`/prompt-compiler fields. | 1. Render `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` in session pill & wire `precision` in boot.<br>2. Default `imgState.promptMode = "compiled"`, wire `Compile Prompt` → `/api/image-studio/compile-prompt`, editable Compiled Prompt preview, `Auto (Compiler Recommended)` in `#imgAspectSelect` (operator explicit selection always wins), and live syntax lint + 1-click `Fix Tags`.<br>3. Remove `N >= 4` multi-ref clamp completely; parse `conditionResolution` strictly (`parseInt(val, 10)` checking `Number.isInteger(n)`) so `0` stays `0`.<br>4. Wire `kv_cache_device`, `kv_cache_dtype`, and set `use_kv_cache: kvCacheDevice !== "off"` (avoiding `400 INVALID_KV_CACHE_SETTING`).<br>5. Add collapsible Raw/Compiled prompt toggle in `renderImgGallery()` (`L18898-L18901`), gracefully rendering historical FS-037 jobs without `compiled_prompt`; reset stale compiled preview in `editImageStudioOutput()`.<br>6. Keep single `<script>` block 100% valid under `node --check`. |

### 5.3 Edited Files: Runtime Bundle Manifests (Exact Parity Required)
- `platodoom/bundle.py` (`L133`): Add `"platodoom/image_prompt_compiler.py",` immediately before `"platodoom/image_studio.py",`.
- `bin/platodoom.mjs` (`L121`): Add `"platodoom/image_prompt_compiler.py",` at the exact same index before `"platodoom/image_studio.py",`.
- **Upstream Callers / Tests Checked:** `tests/test_batch_architecture_and_ui.py:1383`, `tests/test_fs029_native_engine_lifecycle_no_timers.py:225`, `tests/test_fs030_visual_retention_controls.py:150`, `tests/test_fs037_part1_image_studio_engine.py:1561` all assert exact list equality between `platodoom/bundle.py` and `bin/platodoom.mjs`.

### 5.4 Upstream Callers & Downstream Consumers Verified Unaffected
- `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`: Dispatch `platodoom films image` and `/films image` to `FilmsLocalServer` via `/?workspace=image` — requires zero edits.
- `platodoom/image_studio.py`: Already implements Part 1 job schema, `precision` forwarding, `condition_resolution = 0`, `kv_cache_device`/`kv_cache_dtype`, and `normalize_job_record_for_read` — requires zero edits.
- `notebooks/Qwen_Image_2_1_Studio.ipynb` & `platodoom/films_colab.py`: Already consume `effective_prompt`, `condition_resolution`, `kv_cache_device`, `kv_cache_dtype`, and `WEIGHT_PRECISION` — requires zero edits.
- Existing tests requiring zero regressions: `tests/test_fs037_part1_image_studio_engine.py`, `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part1_comfyui_worker_and_store.py`, `tests/test_fs034_studio_declutter_and_previews.py`.
