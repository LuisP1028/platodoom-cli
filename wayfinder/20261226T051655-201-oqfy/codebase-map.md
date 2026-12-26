# Codebase & Dataflow Map — FS-037 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Image Studio Core Backend, GCS Store, Tracked Colab Worker Notebook & Isolated Auto-Run)

**Run ID:** `20261226T051655-201-oqfy`  
**Target Spec:** `functional_specification_037.md` — **Part 1 of 2 Scope Override** (§2, §3.1, §4.1, §4.3, §5, engine/notebook/GCS rows of §6, §7.1, §7.2, and local-verifiable §7.4 ONLY).  
**Deferred to Part 2 (`scan-plan-implement-fs037-part2.mts`):** §3.2 (Image Studio HTML/CSS/JS tab UI), §3.3 (`FILMS_MODES_REGISTRY["image"]` / `/films image` CLI & REPL wiring), §4.2 (`/api/image-studio/*` HTTP routes in `platodoom/films.py`). **Do NOT modify `platodoom/films.py` or `platodoom/session.py` in Part 1.**  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Current Project Shape & Entry Points (Part 1 Scope)

`platodoom-cli` is a dual Node/Python runtime package (`bin/platodoom.mjs` bootstraps a hermetic `<workspace>/.platodoom/runtime/` bundle verified by SHA-256 digest over `RUNTIME_BUNDLE_MANIFEST`, then spawns `python3 -m platodoom.cli`). Core studio subsystems relevant to Part 1 live under `platodoom/` and `notebooks/`:

```text
platodoom-cli/
├── LANGUAGE.md                                  # Authoritative domain & evaluation glossary
├── functional_specification_037.md              # Target specification (435 lines)
├── package.json                                 # npm "files" list (explicitly lists tracked notebooks/*.ipynb)
├── bin/
│   └── platodoom.mjs                            # Node launcher & JS copy of RUNTIME_BUNDLE_MANIFEST (177 entries)
├── platodoom/
│   ├── __init__.py                              # Lazy export map (__version__ = "1.6.1")
│   ├── bundle.py                                # Python authoritative RUNTIME_BUNDLE_MANIFEST (177 entries) + digest sync
│   ├── config.py                                # 5-level hierarchical config, DEFAULT_GCP_PROJECT_ID = "986841091516"
│   ├── gcs_storage.py                           # FilmsGCSStore (GCS JSON API v1, OCC CAS, rewriteTo, wipe_all_generated_videos)
│   ├── films.py                                 # [READ-ONLY IN PART 1] Local studio HTTP/CLI, FilmsError/FilmsValidationError,
│   │                                            # inspect_image_payload, sanitize_reference_filename, VALID_REF_CATEGORIES
│   ├── films_colab.py                           # Notebook @param stamping, secret guard, Drive launcher sync, Selenium Auto-Run
│   │                                            # (_AUTORUN_STATE for Direct Studio, _BATCH_AUTORUN_STATE for FIFO Batch)
│   └── image_studio.py                          # [NEW IN PART 1] Qwen/Qwen-Image-2.1 domain validation & ImageStudioGCSStore
├── notebooks/
│   ├── MiniMax_H3_Character_Swap.ipynb          # [READ-ONLY REFERENCE] Cell 1 HeadlessGCSColabClient, Cell 3 HF_TOKEN lookup
│   ├── MiniMax_H3_Episode_Batch.ipynb           # [READ-ONLY REFERENCE] Cell 1 thread-safe HeadlessGCSColabClient,
│   │                                            # BatchLeaseHeartbeat, emit_batch_receipt_and_unassign sentinel
│   ├── MiniMax_H3_Episode_Engine.ipynb          # [UNTOUCHED]
│   ├── MiniMax_H3_Character_Swap_Batch.ipynb    # [UNTOUCHED]
│   ├── MiniMax_H3_Prompt_Lab_Turbo8.ipynb       # [UNTOUCHED]
│   ├── serve_sandcastle_vllm.ipynb              # [UNTOUCHED]
│   └── Qwen_Image_2_1_Studio.ipynb              # [NEW IN PART 1] Live no-tunnel GCS warm BF16 QwenImage21Pipeline worker
└── scripts/
    └── provision_colab_serving.py               # [READ-ONLY REUSE] Selenium Chrome/Brave profile sync, upload, DOM inspect JS
```

**Runtime Configuration & Import Budget:**
- `platodoom/gcs_storage.py` enforces pure-stdlib fast cold import (`<= 500 ms`; zero eager imports of `google.*`, `PIL`, `numpy`, `selenium`, or `torch`).
- `platodoom/films.py` imports `platodoom/films_colab.py` lazily inside handlers/functions, whereas `platodoom/films_colab.py` imports `FilmsError, FilmsValidationError` from `platodoom.films` at top level. `platodoom/image_studio.py` should follow the exact same pure-stdlib import discipline so Part 2 can lazily import `platodoom.image_studio` inside `platodoom/films.py` handlers with zero circular imports.

---

## 2. End-to-End Dataflow & Storage (Current vs. Part 1 Target)

### 2.1 Existing `{GCS Single Source of Truth}` Dataflow (`platodoom/gcs_storage.py`)
1. **Prefix Enforcement (`CANONICAL_GCS_PREFIXES`, L52–L60):**
   Currently restricted to:
   ```python
   ("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/", "platodoomsocial/")
   ```
   Every method on `FilmsGCSStore` calls `validate_gcs_object_path()` (L225) or `_validate_gcs_prefix()` (L271), both of which default `allowed_prefixes=CANONICAL_GCS_PREFIXES` and fail fast with `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)` if a path falls outside those prefixes.
   - **Critical Gap:** `"image_studio/"` is NOT yet in `CANONICAL_GCS_PREFIXES`. Without adding it, every `FilmsGCSStore` operation on `image_studio/...` will fail fast with `INVALID_OBJECT_PATH`.
2. **Generated-Video Wipe Safety (`wipe_all_generated_videos`, L3678–L3911):**
   - `_WIPE_DELETABLE_PATH_RE = re.compile(r"^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+$")` (L105).
   - `_is_safe_wipe_target(object_path)` (L3678) blocks `protected_prefixes = ("refs/", "studio_assets/", "feeds/", "queue/", "submissions/")` and requires full regex match.
   - `_audit_preserved_counts(gcs, channel_ids)` (L3693) counts `refs/`, `studio_assets/`, and per-channel `channel.json`, `sets/`, `music/`, `*.ipynb` before and after wipe to prove `preserved_before == preserved_after`.
   - **Required Hardening:** Add `"image_studio/"` to `protected_prefixes` in `_is_safe_wipe_target()` and audit `counts["image_studio/"]` inside `_audit_preserved_counts()` (verified compatible with `tests/test_fs033_wipe_and_metadata.py`, which asserts `preserved_counts_before == preserved_counts_after` without hardcoding dict keys).
3. **In-Memory Read Cap Nuance (`MAX_IN_MEMORY_READ_BYTES`):**
   - `FilmsGCSStore.get_bytes(object_path, *, max_bytes=None)` defaults `max_bytes` to `MAX_IN_MEMORY_READ_BYTES = 16 * 1024 * 1024` (16 MiB, L81).
   - FS-037 permits direct image uploads up to `25 MiB` (`MAX_UPLOAD_FILE_BYTES = 25 * 1024 * 1024` in `platodoom/films.py:56`). Any `image_studio.py` call that reads uploaded/output PNG bytes into memory MUST explicitly pass `max_bytes=MAX_UPLOAD_FILE_BYTES` (25 MiB) or stream via `open_range_stream` / `download_to_path`.

### 2.2 Existing Colab Staging, Drive Sync & Selenium Auto-Run Dataflow (`platodoom/films_colab.py`)
1. **In-Memory Parameter Stamping & Secret Guard:**
   - `_resolve_notebook_template_path()` locates `notebooks/<name>.ipynb` across `repo_dir`, `PLATODOOM_RUNTIME_ROOT`, package root, and `cwd`.
   - `_stamp_param_line(line, name, py_literal)` rewrites `<NAME> = <old>  #@param ...` in memory on a `copy.deepcopy()` of the parsed `.ipynb` JSON — tracked files on disk are NEVER mutated.
   - `_assert_notebook_has_no_hardcoded_secrets(nb_obj, notebook_name)` scans serialized JSON + concatenated cell sources for `hf_*`, `AIzaSy*`, `ya29.*`, `-----BEGIN ... PRIVATE KEY-----`, `"private_key":"-----BEGIN`, and `"client_secret":"..."`, raising `FilmsError("NOTEBOOK_SECRET_LEAK", status_code=500)`.
2. **Two Launch Modes:**
   - **`open_tab`:** Writes `0o600` local `.ipynb` + uploads GCS backup copy + calls `sync_notebook_shell_to_drive(nb_bytes, drive_filename=...)` to `My Drive/PLATODOOM_COLAB_LAUNCHERS/` (`application/vnd.google.colaboratory`), returning `https://colab.research.google.com/drive/<file_id>` + local `download_url`. Fails fast with `FilmsError("DRIVE_AUTH_REQUIRED", status_code=401)` (attaching `download_url` in `details`) if Drive write scope (`drive.file` or `drive`) is absent/expired — NEVER falls back to `#create=true`.
   - **`autorun`:** Zero Drive API calls. Runs `_preflight_autorun_environment()` synchronously (checks `selenium`, Chromium/Brave binary via `pcs._detect_chromium_browser_binary()`, saved Colab browser profile `~/.mcp-colab/chrome_profiles/colab_auth_mock` via `pcs._has_colab_auth_mock_profile()`). Spawns daemon thread using an isolated Chrome profile directory via `pcs._sync_headless_browser_profile(project_root, session_slug=...)`, uploads local `.ipynb` via `pcs._upload_local_notebook_in_colab_browser()`, waits for `COLAB_CELL_COUNT_JS`, runs `pcs.COLAB_RUN_ALL_JS`, auto-confirms trust dialogs (`COLAB_AUTO_CONFIRM_DIALOGS_JS`), sends `pcs.COLAB_KEEPALIVE_PING_JS` every `20s`, and inspects DOM (`pcs.COLAB_DOM_INSPECT_JS`).
3. **Comparison of Existing Auto-Run Isolation (`_AUTORUN_STATE` vs `_BATCH_AUTORUN_STATE`):**
   - **Direct Studio (`_AUTORUN_STATE`, L1866–L1927):** Single-slot lock `_AUTORUN_LOCK`, `_ACTIVE_CANCEL_EVENT`, `_ACTIVE_WORKER_THREAD`, profile slug `films_<channel_id>`. Does NOT check an unassign receipt sentinel (assumes direct notebooks run all cells and stop without `runtime.unassign()`).
   - **FIFO Batch (`_BATCH_AUTORUN_STATE`, L2621–L2849 & `run_selenium_colab_batch_worker`, L3256–L3778):** Completely separate `_BATCH_AUTORUN_LOCK`, `_BATCH_CANCEL_EVENTS`, `_BATCH_WORKER_THREADS`, per-queue profile slug `films_batch_<queue_kind>`. Critically implements **Receipt-First Unassign Handling**: parses `PLATODOOM_BATCH_RECEIPT_JSON:<json>` via `parse_batch_receipt_from_output(combined_out)` **BEFORE** evaluating `dialogErrors` or browser disconnect exceptions, so Colab's `"Runtime disconnected"` modal caused by `google.colab.runtime.unassign()` transitions deterministically to clean completion rather than false failure.
   - **Target Part 1 Image Studio Auto-Run:** Must follow the `_BATCH_AUTORUN_STATE` isolation and receipt-first pattern with its own dedicated globals (`_IMAGE_STUDIO_AUTORUN_LOCK`, `_IMAGE_STUDIO_CANCEL_EVENT`, `_IMAGE_STUDIO_WORKER_THREAD`, `_IMAGE_STUDIO_AUTORUN_STATE`), dedicated profile slug `films_image_studio`, and dedicated sentinel `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>`, ensuring **zero interference** with either `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`.

### 2.3 Target Part 1 No-Tunnel GCS Live Worker Dataflow (`image_studio/`)
```text
Local platodoom/image_studio.py                 {GCS Single Source of Truth}               notebooks/Qwen_Image_2_1_Studio.ipynb
───────────────────────────────                 ────────────────────────────               ─────────────────────────────────────
1. boot_session(mode="open_tab"|"autorun")
   └─ stamps Qwen_Image_2_1_Studio.ipynb ──PUT──▶ image_studio/launchers/Qwen_Image_2_1_Studio.ipynb
   └─ open_tab: Drive sync; autorun: Selenium     (plus local 0o600 copy)
                                                                                           2. Cell 1: HeadlessGCSColabClient + GPU/RAM/NVMe gates
                                                image_studio/session/active.json ◀──CAS──    claims session_id + worker_token (state="booting")
                                                                                           3. Cell 2-3: install/verify diffusers QwenImage21Pipeline;
                                                image_studio/session/active.json ◀──CAS──    downloading_model -> loading_pipeline -> ready (5s HB)
4. upload_reference_image(bytes, name) ────PUT──▶ image_studio/uploads/<uid>/<file>
5. create_job(prompt, refs, dims, ...) ────PUT──▶ image_studio/jobs/<jid>/job.json
   (topological order: job.json FIRST)   ──PUT──▶ image_studio/inbox/<jid>.json
                                                                                           6. Cell 4: polls inbox/ & control.json every 1.5s
                                                image_studio/inbox/<jid>.json ───READ───▶    claims oldest job_id, downloads refs (RGBA intact),
                                                image_studio/jobs/<jid>/job.json ◀──CAS──    streams step_current/step_total via callback_on_step_end,
                                                                                             checks cancel_requested -> pipe._interrupt = True
                                                image_studio/jobs/<jid>/outputs/out_0N.png ◀─ writes lossless RGBA/RGB PNGs FIRST
                                                image_studio/jobs/<jid>/job.json ◀──CAS──    marks completed + outputs + timings
                                                image_studio/inbox/<jid>.json ◀──DELETE──    removes inbox pointer, returns to ready
7. cancel_job(jid):
   - queued -> DELETE inbox + CAS cancelled
   - running -> CAS cancel_requested=True
8. promote_output_to_reference_library() ─REWRITE─▶ refs/{people,scenes,assets/<sub>,styles}/<file> (server-side GCS copy)
9. request_shutdown() ────────────────────PUT──▶ image_studio/session/control.json
                                                                                           10. Cell 4 detects control.json (or idle/soft_limit/superseded):
                                                image_studio/session/active.json ◀──CAS──    state="offline", unassign_invoked=True, stop_reason
                                                                                             prints PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>
                                                                                             executes google.colab.runtime.unassign()
```

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 3.1 `platodoom/gcs_storage.py` (`FilmsGCSStore` & Helpers)
| Symbol & Location | Exact Signature | Behavior / Return Contract |
|---|---|---|
| `DEFAULT_GCP_PROJECT_ID` (`platodoom/config.py:21`, re-imported `gcs_storage.py:42`) | `"986841091516"` | Authoritative GCP project ID. |
| `GCSStorageError` (`gcs_storage.py:173`) | `GCSStorageError(code: str, message: str, *, status_code: int = 400, details: Optional[Dict[str, Any]] = None)` | `.to_payload()` returns `{ok, error, error_code, code, status_code, message, details?}`. |
| `validate_gcs_object_path` (`gcs_storage.py:225`) | `(object_path: str, *, allowed_prefixes: Sequence[str] = CANONICAL_GCS_PREFIXES) -> str` | Rejects empty, control chars, `\`, leading/trailing `/`, `.`/`..`, and disallowed prefixes (`INVALID_OBJECT_PATH`, HTTP 400). |
| `FilmsGCSStore.__init__` (`gcs_storage.py:880`) | `(*, bucket=None, project_id=None, credentials_path=None, env=None, http_opener=None, api_base=None, upload_api_base=None)` | Supports injectable `http_opener` and local mock `api_base`/`upload_api_base` for deterministic unit/live-loopback testing. |
| `FilmsGCSStore.configured` / `require_bucket` (`gcs_storage.py:915-928`) | `configured -> bool`; `require_bucket() -> str` | Raises `GCSStorageError("GCS_NOT_CONFIGURED", status_code=400)` if unconfigured. |
| `FilmsGCSStore.head_object` (`gcs_storage.py:1421`) | `(object_path: str) -> Optional[Dict[str, Any]]` | Returns formatted metadata dict (`object_path`, `name`, `bucket`, `gcs_uri`, `size`, `size_bytes`, `content_type`, `generation`, `etag`, `updated_at`, `metadata`, `public_url`, `console_url`) or `None` on 404. |
| `FilmsGCSStore.list_objects` (`gcs_storage.py:1432`) | `(prefix: str, *, delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]` | Returns `{"items": [meta_dict, ...], "prefixes": [str, ...]}` with pagination. |
| `FilmsGCSStore.get_bytes` (`gcs_storage.py:1481`) | `(object_path: str, *, max_bytes: Optional[int] = None) -> Tuple[bytes, Dict[str, Any]]` | Generation-pinned read (`head_object` -> `GET ?alt=media&generation=G`). Default `max_bytes=16 MiB`; **pass `max_bytes=25*1024*1024` for Image Studio uploads/outputs**. |
| `FilmsGCSStore.get_json` (`gcs_storage.py:1520`) | `(object_path: str, *, default: Any = _MISSING_SENTINEL) -> Tuple[Dict[str, Any], str]` | Single-RTT `GET ?alt=media` reading `x-goog-generation` (falls back to generation-pinned `get_bytes` if header absent). Returns `(dict, generation_str)`, or `(deepcopy(default), "0")` on 404 when `default` supplied. |
| `FilmsGCSStore.put_bytes` (`gcs_storage.py:2045`) | `(object_path: str, data: bytes, *, content_type: str = "", if_generation_match=None, custom_metadata=None, cache_control=None, conflict_policy: str = "replace") -> Dict[str, Any]` | Multipart upload supporting `conflict_policy` (`"replace"`, `"unique_suffix"`, `"ask"`, `"skip"`) and OCC `if_generation_match`. |
| `FilmsGCSStore.put_json` (`gcs_storage.py:2125`) | `(object_path: str, payload: Mapping[str, Any], *, if_generation_match=None, custom_metadata=None, cache_control: Optional[str] = "no-cache, max-age=0") -> Dict[str, Any]` | UTF-8 JSON upload with default edge-bypass `Cache-Control: no-cache, max-age=0`. |
| `FilmsGCSStore.cas_update_json` (`gcs_storage.py:2148`) | `(object_path: str, mutator_fn: Callable[[Optional[Dict]], Dict], *, max_retries: int = 5, custom_metadata=None, metadata_fn=None) -> Tuple[Dict[str, Any], str]` | Full OCC CAS loop (`get_json` -> `mutator_fn` -> `put_json(if_generation_match=gen)`) retrying HTTP `412` with exponential backoff + jitter; raises `CATALOG_CONCURRENCY_CONFLICT` (409) when exhausted. |
| `FilmsGCSStore.delete_object` (`gcs_storage.py:2213`) | `(object_path: str, *, ignore_missing: bool = True) -> bool` | Returns `True` if deleted, `False` if 404 and `ignore_missing=True`. |
| `FilmsGCSStore.copy_or_move_object` (`gcs_storage.py:2222`) | `(src_path: str, dst_path: str, *, delete_source: bool = False, conflict_policy: str = "unique_suffix") -> Dict[str, Any]` | Server-side GCS `rewriteTo` copy (zero download/re-upload) supporting `conflict_policy` (`"unique_suffix"`, `"replace"`, `"ask"`, `"skip"`). Direct match for FS-037 `promote` to `refs/`. |

### 3.2 `platodoom/films.py` — Read-Only Import Surfaces (**DO NOT EDIT IN PART 1**)
| Symbol & Location | Exact Signature / Value | Reuse Notes & Gap Handling |
|---|---|---|
| `VALID_REF_CATEGORIES` (`films.py:46`) | `("people", "scenes", "assets", "styles")` | Exact allowed promotion categories for `promote_output_to_reference_library`. |
| `MAX_UPLOAD_FILE_BYTES` (`films.py:56`) | `25 * 1024 * 1024` (25 MiB) | Exact direct upload ceiling required by FS-037 §3.2 #2 & §4.2. |
| `VALID_CONFLICT_POLICIES` / `DEFAULT_CONFLICT_POLICY` (`films.py:103-104`) | `("unique_suffix", "replace", "ask")` / `"unique_suffix"` | Exact promotion conflict policy contract. |
| `FilmsError` (`films.py:182`) | `FilmsError(code: str, message: str, *, status_code: int = 400, details: Optional[Dict[str, Any]] = None)` | Structured error base class with `.to_payload()`. |
| `FilmsValidationError` (`films.py:211`) | `class FilmsValidationError(FilmsError)` | Fail-fast HTTP 400 validation exception used across all `/films` domain modules. |
| `sanitize_reference_filename` (`films.py:650`) | `(raw_name: str, expected_ext: Optional[str] = None) -> str` | Strips directories/control chars, bounds to 180 chars, raises `FilmsValidationError("INVALID_FILENAME")` on empty/unsafe names. |
| `inspect_image_payload` (`films.py:800`) | `(data: bytes, filename: str = "upload.png", *, max_bytes: int = MAX_UPLOAD_FILE_BYTES) -> Dict[str, Any]` | Pure-stdlib fail-fast validator accepting verified PNG/JPEG/WebP `<= max_bytes`, rejecting HEIC/PDF/SVG/GIF/BMP/TIFF/corrupt/oversized payloads (`EMPTY_FILE`, `FILE_TOO_LARGE`, `UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`, `MAGIC_BYTE_MISMATCH`). Returns `{ok, filename, format, mime_type, size_bytes, width, height, short_edge, is_grayscale, short_edge_warning, advisories}`. **Note:** Does NOT return `has_alpha` — `platodoom/image_studio.py` must add a lossless pure-stdlib alpha detector alongside calling `inspect_image_payload` without modifying `films.py`. |

*(Also `VALID_ASSET_SUBFOLDERS = ("props", "weapons", "vehicles")` exists at `platodoom/channels.py:147` — can be mirrored or imported read-only without touching `channels.py`.)*

### 3.3 `platodoom/films_colab.py` — Reusable Colab Helpers
| Symbol & Location | Exact Signature | Reuse Purpose |
|---|---|---|
| `DEFAULT_GCS_PROJECT_ID` (`films_colab.py:73`) | `"986841091516"` | Default `GCS_PROJECT_ID` `@param`. |
| `DRIVE_COLAB_LAUNCHERS_FOLDER_NAME` (`films_colab.py:74`) | `"PLATODOOM_COLAB_LAUNCHERS"` | Target Drive folder for `open_tab` launcher shell sync. |
| `COLAB_CELL_COUNT_JS` / `COLAB_AUTO_CONFIRM_DIALOGS_JS` (`films_colab.py:96, 109`) | JS strings | Cell hydration probe & Shadow DOM `"Run anyway"` auto-confirm. |
| `_resolve_platodoom_home` (`films_colab.py:148`) | `(env: Optional[Mapping[str, str]] = None) -> Path` | Root for local `0o600` staged notebooks (`<PLATODOOM_HOME>/colab_staged/`). |
| `inspect_colab_drive_auth_status` (`films_colab.py:359`) | `(*, config=None, env=None) -> Dict[str, Any]` | Zero-network readiness check for Drive write token (`ready`, `source`, `account`, `scopes`, `oauth_client_configured`, `reason`). |
| `_build_drive_launcher_filename` (`films_colab.py:622`) | `(notebook_name: str, scope_key: str, target_id: str) -> str` | Generates non-colliding per-session Drive filename `Qwen_Image_2_1_Studio__image_studio__<session_id>.ipynb`. |
| `sync_notebook_shell_to_drive` (`films_colab.py:688`) | `(nb_bytes: bytes, *, drive_filename: str, folder_name=DRIVE_COLAB_LAUNCHERS_FOLDER_NAME, config=None, env=None, http_opener=None, ...) -> Dict[str, Any]` | Uploads lightweight `.ipynb` shell with `application/vnd.google.colaboratory` MIME type; returns `{file_id, colab_url, ...}` or raises `FilmsError("DRIVE_AUTH_REQUIRED", status_code=401)`. |
| `_resolve_notebook_template_path` (`films_colab.py:917`) | `(backing_notebook: str, *, repo_dir=None, env=None) -> Path` | Resolves `notebooks/Qwen_Image_2_1_Studio.ipynb` across repo/runtime/cwd. |
| `_stamp_param_line` (`films_colab.py:955`) | `(line: str, name: str, py_literal: str) -> Tuple[str, bool]` | Stamps `<NAME> = <lit>  #@param ...` in memory preserving `#@param` metadata. |
| `_assert_notebook_has_no_hardcoded_secrets` (`films_colab.py:969`) | `(nb_obj: Mapping[str, Any], notebook_name: str) -> None` | Fail-fast `NOTEBOOK_SECRET_LEAK` (HTTP 500) guard before local/GCS/Drive writes. |
| `resolve_staged_local_notebook_path` / `write_local_configured_episode_notebook` (`films_colab.py:1160, 1175`) | Local `0o600` staged `.ipynb` writer pattern | Reuse atomic `0o600` temp-file + `os.replace` pattern from `_write_local_configured_batch_notebook` (`films_colab.py:3013`). |
| `_import_provision_colab_helpers` / `_preflight_autorun_environment` (`films_colab.py:1928, 1942`) | `() -> Any` / `() -> Tuple[Any, str]` | Synchronous fail-fast check for `selenium`, Chromium/Brave binary, and `~/.mcp-colab/chrome_profiles/colab_auth_mock` (raises HTTP 503 on missing prereqs). |
| `scripts/provision_colab_serving.py` helpers (accessed via `_import_provision_colab_helpers()`) | `_sync_headless_browser_profile(project_root, session_slug=...)`, `_detect_chromium_browser_binary()`, `_resolve_chromedriver_executable()`, `_upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=...)`, `COLAB_RUN_ALL_JS`, `COLAB_DOM_INSPECT_JS`, `COLAB_KEEPALIVE_PING_JS` | Proven browser profile isolation (`session_slug="films_image_studio"`), direct local `.ipynb` upload, Run All trigger, 20s keepalive, and DOM polling. |

### 3.4 Read-Only Reference Notebook Contracts (`notebooks/MiniMax_H3_*.ipynb`)
1. **`notebooks/MiniMax_H3_Character_Swap.ipynb`:**
   - **Metadata (`nbformat: 4`):** `accelerator: "GPU"`, `colab: {name, gpuType: "A100", provenance: []}` (for Image Studio, also add `"machine_shape": "hm"` per FS-037 §4.3).
   - **Cell 1 `HeadlessGCSColabClient` + `_resolve_effective_gcs_bucket` + `_mint_sa_bearer_token`:** Zero Drive OAuth popups; resolves credentials from `/tmp/.platodoom_colab_runtime.json` -> env vars (`PLATODOOM_GCS_ACCESS_TOKEN`, `PLATODOOM_GCS_SA_JSON`, `GCP_SA_JSON`, `PLATODOOM_GCS_CREDENTIALS`, `GOOGLE_APPLICATION_CREDENTIALS`) -> Colab Secrets (`PLATODOOM_GCS_SA_JSON`, `GCP_SA_JSON`, `PLATODOOM_GCS_ACCESS_TOKEN`) -> `google.auth.default()`. Note: uses `("private" + "_key")` string concatenation so static secret guards never false-positive.
   - **Cell 3 `resolve_runtime_hf_token()` + HF transfer settings:** Sets `os.environ["HF_HUB_DISABLE_XET"] = "1"` and `os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"` BEFORE importing `huggingface_hub`; resolves `HF_TOKEN` from `/tmp/.platodoom_colab_runtime.json` -> Colab Secrets (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`) -> env (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN`) -> anonymous fallback; retries download with `HF_HUB_ENABLE_HF_TRANSFER="0"` fallback on transient errors.
2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb`:**
   - **Cell 1 thread-safe `HeadlessGCSColabClient` (L226–L540):** Adds `self._tok_lock = threading.Lock()` (essential because Image Studio runs a background heartbeat daemon alongside the main worker loop!), `list_objects(prefix, delimiter=None)`, `get_json()`, `put_json()`, `cas_update_json()`, `download_to_path()`, `download_cached()`, `download_many_parallel()`, `upload_file()`.
   - **Additions required in `Qwen_Image_2_1_Studio.ipynb`'s `HeadlessGCSColabClient`:**
     - Add `delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool` (not present in Batch notebook, required for deleting `image_studio/inbox/<job_id>.json`).
     - Add `"cacheControl": "no-cache, max-age=0"` in `put_json` metadata and `headers={"Cache-Control": "no-cache, no-store"}` + `&generation={gen}` in `get_json` to guarantee strict linearizability and zero edge-cache staleness on `active.json`, `control.json`, and `job.json`.
   - **Cell 1 `BatchLeaseHeartbeat` (L767–L824):** Proven background daemon thread (`threading.Event` stop flag + `daemon=True` thread) pattern to adapt for Image Studio's `5s` `active.json` heartbeat & superseded-session detection.
   - **Cell 1 `emit_batch_receipt_and_unassign` (L979–L1018):** Prints single-line JSON receipt sentinel (`flush=True` + `sys.stdout.flush()` + `time.sleep(0.5)`) **BEFORE** calling `google.colab.runtime.unassign()` so Selenium Auto-Run reliably captures `unassign_invoked: True` before Colab tears down the kernel/modal.

---

## 4. Required Code Edits, Additions & Callers (Part 1 of 2 ONLY)

### 4.1 Existing Files Requiring Modification
| File | Exact Required Edits | Upstream Callers / Downstream Impact |
|---|---|---|
| `platodoom/gcs_storage.py` | 1. Add `"image_studio/"` to `CANONICAL_GCS_PREFIXES` (L52–L60).<br>2. Add `"image_studio/"` to `protected_prefixes` in `_is_safe_wipe_target()` (L3687).<br>3. Add `counts["image_studio/"] = len((gcs.list_objects("image_studio/", max_results=100000).get("items") or []))` in `_audit_preserved_counts()` (L3693–L3718). | Enables all `FilmsGCSStore` methods on `image_studio/...`; guarantees `platodoom films wipe-videos --confirm-wipe` preserves `image_studio/` and proves it in `preserved_counts_before/after`. Existing callers: `platodoom/films.py:21129`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`. |
| `platodoom/films_colab.py` | Add strictly isolated Image Studio notebook staging, Drive sync, and Selenium Auto-Run helpers (ZERO edits to `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`):<br>- Constants: `IMAGE_STUDIO_NOTEBOOK_NAME = "Qwen_Image_2_1_Studio.ipynb"`, `IMAGE_STUDIO_BACKING_NOTEBOOK = "notebooks/Qwen_Image_2_1_Studio.ipynb"`, `IMAGE_STUDIO_BROWSER_PROFILE_SLUG = "films_image_studio"`, `IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`.<br>- Isolated state: `_IMAGE_STUDIO_AUTORUN_LOCK`, `_IMAGE_STUDIO_CANCEL_EVENT`, `_IMAGE_STUDIO_WORKER_THREAD`, `_IMAGE_STUDIO_AUTORUN_STATE`.<br>- Functions: `build_configured_image_studio_notebook_dict`, `resolve_staged_image_studio_notebook_path`, `write_local_configured_image_studio_notebook`, `stage_image_studio_colab_notebook`, `parse_image_studio_receipt_from_output`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `_run_selenium_colab_image_studio_worker` (with `session_slug="films_image_studio"`, `max_runtime_sec >= session_soft_limit_sec + 1800`, 20s keepalive, receipt-first unassign detection before `dialogErrors`), `launch_image_studio_on_colab`. | Called by `platodoom/image_studio.py` (`boot_session`, `get_session_status`, `request_shutdown`) and later by Part 2 HTTP handlers in `platodoom/films.py`. Zero regression to `launch_episode_on_colab`, `launch_swap_on_colab`, `launch_conditional_batch_on_colab`. |
| `platodoom/bundle.py` | Add `"platodoom/image_studio.py"` (alphabetical after `"platodoom/gemini_compiler.py"`) and `"notebooks/Qwen_Image_2_1_Studio.ipynb"` (alphabetical after `"notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"`) to `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179` entries). | Consumed by `compute_bundle_digest`, `bootstrap_directory_platodoom_runtime`, `sync_global_platodoom_template`, and manifest parity tests. |
| `bin/platodoom.mjs` | Add the exact same two entries (`"platodoom/image_studio.py"`, `"notebooks/Qwen_Image_2_1_Studio.ipynb"`) in the **exact same order** to `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179` entries). | Enforced by exact-order tuple equality assertions in `tests/test_batch_architecture_and_ui.py`, `tests/test_fs029_*`, `tests/test_fs030_*`, `tests/test_fs031_*`, `tests/test_omp_harness_rpc_cutover.py`, etc. |
| `package.json` | Add `"notebooks/Qwen_Image_2_1_Studio.ipynb"` to `"files"` array (L20–L26) alongside the other tracked notebooks. | Ensures npm distribution includes the tracked Image Studio notebook. |
| Existing manifest-count tests (5 files) | Update hardcoded `177` length assertions to `179` in:<br>1. `tests/test_fs015_local_control_plane.py:130`<br>2. `tests/test_fs026_part1_afk_foundation.py:1432`<br>3. `tests/test_fs026_part2_afk_factory_e2e.py:704`<br>4. `tests/test_fs032_part1_manual_colab_launch.py:440`<br>5. `tests/test_fs032_part2_engine_native_sizing.py:310` | Prevents regression failures in existing test suite when `RUNTIME_BUNDLE_MANIFEST` grows from 177 to 179 entries. |

### 4.2 New Files to Create in Part 1
1. **`platodoom/image_studio.py`** — Pure-stdlib core domain engine & `{GCS Single Source of Truth}` `image_studio/` store:
   - **Domain Constants & Contracts (§2):**
     - `QWEN_IMAGE_MODEL_ID = "Qwen/Qwen-Image-2.1"`, `OFFICIAL_2K_ASPECT_RATIOS` (`1:1 -> 2048x2048`, `4:3 -> 2400x1792`, `3:4 -> 1792x2400`, `3:2 -> 2528x1696`, `2:3 -> 1696x2528`, `16:9 -> 2752x1536`, `9:16 -> 1536x2752`), `OFFICIAL_1K_ASPECT_RATIOS` (`1:1 -> 1024x1024`, `4:3 -> 1184x896`, `3:4 -> 896x1184`, `3:2 -> 1248x832`, `2:3 -> 832x1248`, `16:9 -> 1376x768`, `9:16 -> 768x1376`), `DIM_MULTIPLE = 32`, `MIN_SIDE_PX = 512`, `MAX_SIDE_PX = 2752`, `MAX_PIXEL_AREA = 4_300_800`, `MAX_REFERENCE_IMAGES = 10`, `VALID_CONDITION_RESOLUTIONS = (1024, 1536, 2048)`, `SESSION_STALE_AFTER_SEC = 45.0`.
   - **Fail-Fast Validation Helpers (§2 & §6):**
     - `detect_image_has_alpha(data: bytes, fmt: str) -> bool` (lossless pure-stdlib PNG IHDR `color_type in (4, 6)` + `tRNS` chunk; WebP `VP8X` bit `0x10` / `VP8L` alpha bit; JPEG `False`).
     - `inspect_studio_image_payload(data: bytes, filename: str)` — delegates to `platodoom.films.inspect_image_payload(...)` and enriches with `has_alpha` without mutating bytes.
     - `format_rgba_effective_prompt(prompt: str, transparent_background: bool) -> str` — applies exact official Qwen RGBA wrapper without double-wrapping.
     - `compute_match_image_dimensions(src_w: int, src_h: int, resolution_tier: str = "2k") -> Tuple[int, int]` — exact §2.2 area formula rounded to multiples of 32 and clamped within `[512, 2752]` & area `<= 4,300,800`.
     - `resolve_and_validate_dimensions(...)` — strict fail-fast `INVALID_DIMENSIONS` for raw non-multiple-of-32 or out-of-envelope dimensions.
     - `validate_job_request(...)` — enforces `EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES` (`> 10`), `INVALID_DIMENSIONS`, `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` (`condition_resolution > 1024` when `N >= 4`), `INVALID_STEPS` (`not 10..60`), `INVALID_CFG_CONFIGURATION` (half-configured `true_cfg_scale > 1.0` vs empty `negative_prompt` or vice versa, or `> 10.0`), `INVALID_NUM_IMAGES` (`not 1..4`), `INVALID_SEED`, derives `mode` (`t2i`/`single_edit`/`multi_ref`), pins `use_kv_cache=True`.
     - `validate_media_proxy_path(object_path: str) -> str` — strictly restricts reads to `image_studio/` and `refs/` prefixes (HTTP `400`/`403` on traversal or foreign prefixes per §6 #16).
   - **GCS Store & Lifecycle Orchestrator (`ImageStudioGCSStore` — §3.1, §4.1):**
     - `get_session_status(...)`: reads `image_studio/session/active.json`, detects `> 45s` staleness -> `stale`/`offline`, reconciles stuck `running` jobs for dead `session_id` to `failed` (`WORKER_LOST`), merges `get_image_studio_colab_autorun_status()` + `inspect_colab_drive_auth_status()`.
     - `boot_session(...)`: creates `session_id = img_sess_<YYYYMMDD_HHMMSS>_<hex6>`, calls `launch_image_studio_on_colab(...)`, returns `colab_url`, `download_url`, `session_id`, `autorun`.
     - `request_shutdown(...)`: writes `image_studio/session/control.json` (`action: "shutdown"`) and optionally stops local `films_image_studio` Auto-Run.
     - `upload_reference_image(data, filename)`: validates via `inspect_studio_image_payload`, uploads raw RGBA-preserved bytes to `image_studio/uploads/<upload_id>/<sanitized_filename>`.
     - `create_job(...)`: validates referenced GCS objects exist, writes `image_studio/jobs/<job_id>/job.json` FIRST and `image_studio/inbox/<job_id>.json` SECOND (topological ordering).
     - `list_jobs(limit=50)` / `get_job(job_id)` / `cancel_job(job_id)` / `delete_job(job_id)`.
     - `promote_output_to_reference_library(...)`: server-side `gcs.copy_or_move_object(..., delete_source=False)` directly from `image_studio/jobs/<job_id>/outputs/<file>` to `refs/{people,scenes,assets/<sub_folder>,styles}/<sanitized_png>`.
     - `read_media_bytes(object_path)`: validates proxy path scope (`image_studio/` or `refs/`) and reads with `max_bytes=MAX_UPLOAD_FILE_BYTES`.
2. **`notebooks/Qwen_Image_2_1_Studio.ipynb`** — Dedicated tracked Colab live worker notebook (§4.3, §5):
   - Valid `nbformat: 4`, metadata `accelerator: "GPU"`, `colab.gpuType: "A100"`, `colab.machine_shape: "hm"`.
   - Cell 0 (Markdown overview) + 4 clean Code Cells:
     - **Cell 1:** Exact 5 `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`); thread-safe `HeadlessGCSColabClient` (with `delete_object`, `cas_update_json`, `no-cache` headers); fail-fast GPU/RAM/NVMe hardware gate (`>= 21.0 GiB` VRAM, `a100_80gb_resident` for `>= 70.0 GiB` else `cpu_offload_vae_tiling` requiring `>= 48.0 GiB` host RAM, and `>= 45.0 GiB` free NVMe — recording `state: "error"` to `active.json` before raising!); OCC CAS claim of `image_studio/session/active.json` (`state: "booting"` + `worker_token`); `5s` background heartbeat daemon + `emit_image_studio_receipt_and_unassign()`.
     - **Cell 2:** Idempotent install/verify of `torch>=2.4.0`, `transformers>=5.17`, `diffusers>=0.43.0` (`QwenImage21Pipeline` import check with `git+https://github.com/huggingface/diffusers` fallback only if absent), `accelerate`, `pillow`, `huggingface_hub[hf_transfer]`.
     - **Cell 3:** `active.json` -> `downloading_model`; `resolve_runtime_hf_token()` (Colab Secrets `HF_TOKEN` / `PLATODOOM_HF_TOKEN` / ephemeral runtime / env — zero hardcoded tokens); downloads full unquantized BF16 `Qwen/Qwen-Image-2.1` to local NVMe `/content/hf_cache` (skipped if cached); `active.json` -> `loading_pipeline`; loads `QwenImage21Pipeline` in `torch.bfloat16`; applies `.to("cuda")` (`a100_80gb_resident`) OR `enable_model_cpu_offload()` + `vae.enable_tiling()` (`cpu_offload_vae_tiling`); transitions `active.json` -> `ready`.
     - **Cell 4:** Live no-tunnel GCS worker loop polling `control.json` and `image_studio/inbox/` every `1.5s`; fencing check (`session_id`/`worker_token`); claims oldest sorted `job_id`; downloads references preserving RGBA; executes `QwenImage21Pipeline` sequentially (`batch_size=1`, deterministic `seed + idx`) with `callback_on_step_end` updating `job.json` progress and setting `pipe._interrupt = True` on `cancel_requested` or `control.json` shutdown; saves lossless PNGs preserving alpha -> uploads outputs -> commits `job.json` -> deletes `inbox/<job_id>.json` -> clears VRAM cache -> returns to `ready`; catches job-scoped errors cleanly; emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` + marks `active.json` `offline` (`unassign_invoked: True`) before `google.colab.runtime.unassign()` on `user_shutdown`, `idle_timeout`, `soft_limit`, or `superseded`.
3. **New Part 1 Test Suite (e.g., `tests/test_fs037_part1_image_studio_backend.py`)** covering §7.1, §7.2, and local-verifiable §7.4 (notebook JSON/AST/stamping/secret-guard, Drive `open_tab` vs `DRIVE_AUTH_REQUIRED`, isolated `films_image_studio` Auto-Run state & receipt-first unassign without touching `_AUTORUN_STATE`/`_BATCH_AUTORUN_STATE`, all §2 input contracts & error codes, RGBA alpha preservation end-to-end, topological inbox/job enqueue + cancel + delete + server-side `promote` to `refs/`, stale worker recovery, `wipe_all_generated_videos` preserving `image_studio/`, and `RUNTIME_BUNDLE_MANIFEST` 179-entry parity across `bundle.py`, `bin/platodoom.mjs`, and `package.json`).

### 4.3 Explicitly Deferred / Out-of-Scope Files (DO NOT TOUCH in Part 1)
- **Deferred to FS-037 Part 2:** `platodoom/films.py` (routes `/api/image-studio/*`, 3rd UI tab, `FILMS_MODES_REGISTRY["image"]`, CLI subcommand), `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`.
- **Permanently Out of Scope:** `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/afk/`, `platodoom/rsi/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.
