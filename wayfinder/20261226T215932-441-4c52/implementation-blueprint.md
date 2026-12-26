# Implementation Blueprint (Auto-Bridged Stage 2 for FS-040 Part 2 Run `20261226T215932-441-4c52`)

## FS-040 PART 2 OF 2 Governance, Prompt Compiler, API & UI Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Fail fast — NEVER silently fall back to an uncompiled raw prompt when `prompt_mode == 'compiled'` fails compilation or post-compile validation.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1):**
  - **IN SCOPE (§3, §4.2, §4.4, §5.2, §6, §7.1 #1/#3/#5):**
    1. **New Pure-Stdlib Module `platodoom/image_prompt_compiler.py` (§3, §5.2, §6):**
       - Zero eager heavy imports (`PIL`, `numpy`, `torch`, `google.*` imported lazily only inside image downscaling or Gemini calls so server cold boot stays `<= 500 ms`).
       - **`lint_qwen_image_prompt(prompt, reference_count)` (`<= 5 ms`, pure stdlib, zero I/O):** Detects `SPACED_IMAGE_TAG` (`<image 1>`, `<Image1>`, `[image1]`, `Picture 1`, `<Picture 1>`) with deterministic 1-click `suggested_prompt` rewriting to `<image1>..<imageN>` when `N >= 2`, `OUT_OF_RANGE_IMAGE_TAG` (`<imageK>` where `K > N` or `N == 0`), `UNREFERENCED_MULTI_REF_SLOTS` (`N >= 2` omitting attached slots), `SINGLE_EDIT_EXPLICIT_TAG` (`N == 1` containing `<image1>`), and `RATIO_OR_RES_IN_PROMPT` (`16:9`, `2048x2048`, `2K`, `4K`, `8K`).
       - **Authoritative Qwen-Image-2.1 System Prompts (`system_prompt_t2i` for `N == 0`, `system_prompt_edit` for `N >= 1`):** Faithfully enforce every rule verified in `docs/qwen_image_2_1_prompt_syntax_research.md`: declarative present-tense third-person observer prose for T2I (no commands, no quality buzzwords, no ratio/res leaks); direct imperative edit instruction for Single-Edit (`N == 1`, NO `<image1>`, strict Attribute Disentanglement with abstract blanket preservation clause and zero verbal face/garment re-description, single `\n`-free paragraph); mandatory zero-space `<image1>..<imageN>` tags with explicit canvas + per-image roles and tag-pointer identity preservation for Multi-Ref (`N = 2..10`); quoted visible text `"..."` obeying dual-language rules.
       - **Multimodal Vision Reference Staging (`N >= 1`):** Download attached GCS reference objects (`<= 4` bounded concurrent threads) into an isolated `0o700` temp directory, downscale any image exceeding `1024 * 1024` pixels (preserving aspect ratio) strictly in temp scratch, supply explicit ordered slot mapping (`slot 1 = <image1> -> file_1`, ...), and purge the temp directory deterministically in `try/finally` (`0` leaked files on success, timeout, or error).
       - **Local Compiler Backends:** `agy-local` (default — plain headless `agy` with `--json-schema` + `--add-dir <0o700_temp_dir>`, zero MCP / zero `craft-lookup`, hard `60s` timeout) and optional `gemini` (direct multimodal Gemini API sending inline resized image bytes + structured JSON schema, reusing `GEMINI_API_KEY` / `films.gemini_api_key`). Expose lightweight backend availability probe (`get_image_compiler_backends_status`).
       - **Strict JSON Contract & Bounded 1-Retry Repair:** Enforce `{rewritten_prompt, wh_ratio, ratio_follow}` with mutual exclusivity (`wh_ratio` vs `ratio_follow`; `ratio_follow == ''` when `N == 0`; valid `<imageK>` with `K <= N` when set). Run post-compile structural validation (rejecting out-of-range tags, stray `<image1>` on `N == 1`, missing `<image1>..<imageN>` coverage on multi-ref, leaked ratios/resolutions, newlines in edit prompts). On hard violation, run at most **1** bounded repair retry within the `60s` budget; if still invalid, fail fast with HTTP `502` (`INVALID_COMPILED_PROMPT`). Apply `format_rgba_effective_prompt` strictly post-compile when `transparent_background == true` and resolve `recommended_dimensions` for `Auto` aspect ratio cleanly.
    2. **Loopback HTTP API Extensions in `platodoom/films.py` (§4.2):**
       - Inherit `127.0.0.1` loopback + session cookie + `X-Platodoom-CSRF` on all mutating routes.
       - Add `POST /api/image-studio/compile-prompt` and `POST /api/image-studio/lint-prompt`.
       - Update `POST /api/image-studio/session/boot` to pass optional `precision` (`bf16` | `int8_convrot` | `auto`).
       - Update `POST /api/image-studio/jobs` to pass `condition_resolution` (`0|1024|1536|2048`), `kv_cache_device`, `kv_cache_dtype`, `prompt_mode`, `raw_prompt`, `compiled_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, and `auto_compile` (compiling synchronously via `image_prompt_compiler` before GCS enqueue when `prompt_mode == 'compiled'` and `compiled_prompt` is not supplied; failing fast on compiler error).
       - Update `GET /api/image-studio/status` to include `compiler_backends` availability summary alongside active session `backend`/`precision`/`execution_mode`.
    3. **Utility-Only Image Studio Tab UI Refinements in `platodoom/films.py` (§4.4):**
       - Top Session Bar: display `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` status pill and compact `Weights` selector (`BF16` default / `INT8` / `Auto`) beside `Idle Timeout` when offline.
       - Prompt Composer: compact **`Compiled (Qwen 2.1)`** (default) | **`Raw / Verbatim`** mode switch, **`Compile Prompt`** button + compiler backend badge (`Local agy` / `Gemini`), editable **Compiled Prompt** preview textarea + recommended ratio chip when compiled, **`Auto (Compiler Recommended)`** option in Aspect Ratio selector when in Compiled mode (explicit operator ratio lock always wins), and real-time inline **Syntax Lint** bar highlighting `<image 1>` / `Picture 1` / out-of-range tags with 1-click **`Fix Tags`** button.
       - Advanced Drawer: add **`Native (0 — No Upscale)`** to `Condition Image Resolution` (remove the old `N >= 4` lock!), plus **`KV Cache Device`** (`Auto (VRAM + RAM Spill)` default / `GPU Only` / `System RAM` / `Off`) and **`KV Cache Precision`** (`Lossless (BF16)` default / `INT8`).
       - Output Gallery Cards: preserve all existing FS-037 controls and historical FS-037 job rendering; add a compact collapsible toggle on compiled jobs showing both **Raw Prompt** and **Compiled Prompt**.
    4. **Bundle Manifest Sync:** Register `platodoom/image_prompt_compiler.py` in `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py` (unless a tiny backward-compatible export is strictly required), `platodoom/gcs_storage.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/channels.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..039*.mts`, `.sandcastle/scan-plan-implement-fs040-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`; verify `RUNTIME_BUNDLE_MANIFEST` parity across `platodoom/bundle.py` & `bin/platodoom.mjs`; write and run comprehensive `pytest` suites (`tests/test_fs040_part2_prompt_compiler_api_and_ui.py` covering `< 5 ms` syntax linter all 5 warning codes + 1-click fix, T2I/Single-Edit/Multi-Ref compilation contracts + `wh_ratio`/`ratio_follow` exclusivity + bounded 1-retry repair + `502 INVALID_COMPILED_PROMPT` / `503 AGY_UNAVAILABLE` fail-fast + zero leaked `0o700` temp files + RGBA post-compile wrapper, `POST /api/image-studio/compile-prompt` & `/lint-prompt` CSRF enforcement, `POST /api/image-studio/jobs` with `condition_resolution=0`, `kv_cache_device`, `auto_compile`, and historical FS-037 `job.json` rendering), re-run `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs034_studio_declutter_and_previews.py`, and `tests/test_fs040_part1_comfyui_worker_and_store.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store + mocked compiler runner to live-verify via scoped `playwright` MCP (`0` JS console errors): `Compiled` vs `Raw` toggle, inline `Syntax Lint` `<image 1>` detection & 1-click `Fix Tags`, `Compile Prompt` editable preview + `Auto` ratio recommendation, `Native (0)` condition resolution with `>= 4` refs unlocked, `KV Cache` & `Weights` controls, `ComfyUI · BF16` session pill, Raw/Compiled gallery toggle, and untouched `Reference Library` & `Channels Studio` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_040.md`
- Primary-Source Research Notes: `docs/qwen_image_2_1_prompt_syntax_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T215932-441-4c52/refined-specification.md`, `wayfinder/20261226T215932-441-4c52/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T215932-441-4c52/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-040 Part 2 of 2

**Run ID:** `20261226T215932-441-4c52`  
**Branch:** `agent/architecture-planner-20261226T215932-441-4c52`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; unified handoff to sole Stage 3 implementer `architecture-implementer`)  
**Authoritative Specification:** [functional_specification_040.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T215932-441-4c52/functional_specification_040.md) (§3, §4.2, §4.4, §5.2, §6, §7.1 #1/#3/#5) & [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T215932-441-4c52/wayfinder/20261226T215932-441-4c52/refined-specification.md)  
**Codebase Discovery Map:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T215932-441-4c52/wayfinder/20261226T215932-441-4c52/codebase-map.md)  
**Primary-Source Prompt Research:** [qwen_image_2_1_prompt_syntax_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T215932-441-4c52/docs/qwen_image_2_1_prompt_syntax_research.md)  
**Domain Vocabulary:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T215932-441-4c52/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Architectural Scope, Preserved Boundaries & Core Invariants

### 1.1 Exact Part 2 File Ownership (Sole Stage 3 Implementer)
FS-040 Part 1 (merged in commit `49bd8b6`) already delivered the native headless ComfyUI Colab worker (`notebooks/Qwen_Image_2_1_Studio.ipynb`), 6-`@param` `WEIGHT_PRECISION` notebook staging (`platodoom/films_colab.py`), and zero-custom-VRAM-math domain schema extensions (`platodoom/image_studio.py`).

Part 2 touches **strictly** the following 5 files:

| File | Action | Architectural Responsibility |
|---|---|---|
| `platodoom/image_prompt_compiler.py` | **CREATE** | Pure-stdlib-at-import authoritative `Qwen/Qwen-Image-2.1` multimodal prompt compiler (`agy-local` default + direct multimodal `gemini`), `< 5 ms` deterministic syntax linter, bounded 1-retry structural validator/repair loop, isolated `0o700` reference downscale staging (`<= 1,048,576` px), backend availability probe, and `Auto` canvas aspect-ratio resolver. |
| `platodoom/films.py` | **EDIT** | Update `FILMS_MODES_REGISTRY["image"]`; add `genai_client_fn` to `FilmsLocalServer.__init__`; add `POST /api/image-studio/compile-prompt` & `POST /api/image-studio/lint-prompt`; extend `GET /api/image-studio/status`, `POST /api/image-studio/session/boot`, and `POST /api/image-studio/jobs`; upgrade `#imageStudioView` HTML/CSS/JS (removing retired `N >= 4` multi-ref clamp and fixing JS falsy-`0` bug). |
| `platodoom/bundle.py` | **EDIT** | Insert `"platodoom/image_prompt_compiler.py",` into `RUNTIME_BUNDLE_MANIFEST` at `L133` immediately before `"platodoom/image_studio.py",`. |
| `bin/platodoom.mjs` | **EDIT** | Insert `"platodoom/image_prompt_compiler.py",` into `RUNTIME_BUNDLE_MANIFEST` at `L121` at the exact same index before `"platodoom/image_studio.py",`. |
| `tests/test_fs040_part2_prompt_compiler_api_and_ui.py` | **CREATE** | Comprehensive automated contract, latency, hygiene, API, CSRF, auto-compile, and HTML/JS verification suite covering FS-040 §7.1 #1/#3/#5. |

### 1.2 Preserved Boundaries (DO NOT MODIFY)
- **Merged Part 1 Modules:** `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py`. All Part 2 code MUST interoperate cleanly with `platodoom/image_studio.py`'s existing public contracts without editing it.
- **Read-Only Reference Modules (Reuse Public/Internal Helpers by Import Only):** `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/person_ortho.py`, `platodoom/rsi/agy_runner.py`.
- **Untouched Subsystems:** `platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/batch_queue.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/web_api.py`, `web/`, `platodoom/afk/`, `platodoom/rsi/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `.sandcastle/*`.

### 1.3 Non-Negotiable Architectural Invariants (`RULE[user_global]`)
1. **Zero Silent Degradation in Compiled Mode:** Whenever `prompt_mode == "compiled"` fails compilation, backend preflight, timeout, JSON parsing, or post-compile syntax validation (after at most 1 bounded repair retry), the endpoint MUST fail fast (`503` / `504` / `502`) with actionable diagnostics suggesting explicit switch to `Raw / Verbatim` — NEVER silently enqueueing the uncompiled raw prompt and NEVER writing `job.json` or `inbox/<id>.json` to GCS.
2. **Zero Eager Heavy Imports (`<= 500 ms` Cold Boot):** Top-level imports of `platodoom/image_prompt_compiler.py` MUST be pure Python stdlib only. `PIL` (`Image`, `ImageOps`) is imported lazily inside the reference downscaler ONLY when an image exceeds `1,048,576` pixels; `google.genai` is imported lazily ONLY inside the `gemini` backend call. `platodoom/films.py` MUST import `platodoom.image_prompt_compiler` lazily inside `/api/image-studio/*` route handlers (`0 ms` server cold-boot delta).
3. **Zero Leaked Scratch Files or Orphan Subprocesses:** Every compilation temp directory is created with mode `0o700` (files `0o600`) and unconditionally removed inside `try/finally` on success, validation failure, timeout, or exception. Production `agy-local` execution MUST run in an isolated POSIX process group (`start_new_session=(os.name == "posix")`) with deterministic `SIGTERM -> 3s wait -> SIGKILL` (`os.killpg`) teardown on timeout.
4. **Zero Custom VRAM Math:** Remove FS-037's retired `N >= 4` `condition_resolution <= 1024` UI lock completely; allow `condition_resolution` in `{0, 1024, 1536, 2048}` for `0..10` references with strict non-falsy integer parsing so `0` (`Native`) never coerces to `1024`.
5. **Zero Unintended GCS Mutations:** `POST /api/image-studio/lint-prompt` performs zero GCS, LLM, or disk I/O; `POST /api/image-studio/compile-prompt` performs strictly read-only GCS fetches (`N >= 1`) and zero GCS writes.

---

## 2. First-Principles Physical & Latency Budget Model

| Operation | Physical Bottleneck / Cost Model | Hard Budget | Architectural Mechanism |
|---|---|---:|---|
| Cold import (`platodoom.image_studio`, `platodoom.films`, `platodoom films image --no-open --json`) | Python module parse + import graph | `<= 500 ms` (`heavy loaded == []`) | Top-level pure stdlib in `image_prompt_compiler.py`; lazy imports inside route handlers in `films.py`; lazy `PIL` & `google.genai`. |
| Deterministic Syntax Linter (`POST /api/image-studio/lint-prompt`) | Single-pass precompiled regex scans over `<= 10 KB` UTF-8 prompt (`O(len(prompt))`) | `<= 5 ms` P99 (empirical `< 0.3 ms`) | Zero GCS, zero disk, zero subprocess, zero `PIL`. Precompiled module-level `re.Pattern` objects. |
| Reference Staging (`N = 1..10` refs in `compile-prompt`) | `<= 10` GCS object GETs (deduplicated by `gcs_object_path`) + LANCZOS downscale if `W*H > 1,048,576` | `< 1.0 s` typical (`<= 4` concurrent threads) | `ThreadPoolExecutor(max_workers=min(4, unique_refs))`; skip `PIL` decode/encode when `W*H <= 1_048_576`; downscaled opaque images saved as compact JPEG (`q=90`, `~150-300 KB`) and RGBA images as lossless PNG so 10-ref Gemini inline payload stays `<= 4-6 MB` (well below 20 MB API limit). |
| Local Multimodal Prompt Compilation (`compile-prompt` & `jobs` `auto_compile`) | Single LLM turn (typical `3-12s`) + at most `1` repair retry if structural invariant fails | `<= 60.0 s` hard wall-clock ceiling | Single monotonic `deadline = time.perf_counter() + min(60.0, timeout_sec)` shared across staging, attempt 1, and optional attempt 2 repair. Zero MCP probing (`check_plain_agy_preflight` pattern). |
| Pre-Compiled Job Enqueue (`POST /api/image-studio/jobs` with `compiled_prompt` & `aspect_ratio_spec="auto"`) | Zero extra GCS RTTs before `store.create_job()` | `<= 50 ms` local CPU overhead | Resolve `"auto"` directly from `compiler_ratio_suggestion`: `ratio_follow="<imageK>"` -> `"match_image_K"` (resolved by `create_job()`'s existing reference pass), preset `wh_ratio` -> preset string, custom `wh_ratio` -> pure math `compute_match_image_dimensions(rw, rh, tier)`. |
| UI Live Syntax Lint Typing Responsiveness | Keystroke debounce + client-side mirror | `0 ms` UI feedback + `180 ms` server sync | Exact pure-JS client mirror updates `#imgLintBar` instantaneously on `input`/ref-reorder; debounced `POST /api/image-studio/lint-prompt` with monotonic `lintSeq` guard reconciles server truth without race flicker. |

---

## 3. System Architecture & End-to-End Runtime Dataflows

### 3.1 Integrated Component Topology

```text
┌───────────────────────────────────────────────────────────────────────────────────────┐
│ Browser UI: #imageStudioView (single-file SPA in platodoom/films.py:_render_studio_html)│
│  ├─ #imgSessionBar: ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB) pill + #imgWeightPrecisionSelect
│  ├─ #imgRefTrayPanel: 0..10 ordered refs (<image1>..<image10>), reorder/remove triggers lint
│  ├─ #imgPromptPanel:                                                                  │
│  │   ├─ Segmented Mode Toggle: Compiled (Qwen 2.1) [default] | Raw / Verbatim         │
│  │   ├─ #imgPromptInput + Live #imgLintBar (instant JS mirror + 180ms server sync + Fix Tags)
│  │   ├─ #imgCompilerBar: Compile Prompt btn + Backend select (agy-local|gemini) + status badge
│  │   ├─ #imgCompiledPreviewWrap: editable #imgCompiledPromptInput + #imgCompiledRatioChip
│  │   ├─ #imgAspectSelect: Auto (Compiler Recommended) | Match <imageK> | 7 Official Ratios
│  │   └─ #imgAdvancedDrawer: Condition Res {0,1024,1536,2048} (UNCLAMPED), KV Device & Dtype
│  └─ #imgGalleryPanel: Job cards w/ collapsible Raw/Compiled toggle + legacy FS-037 compat
└─────────────────────────────────────────┬─────────────────────────────────────────────┘
                                          │ apiFetch() [HttpOnly cookie + X-Platodoom-CSRF]
                                          ▼
┌───────────────────────────────────────────────────────────────────────────────────────┐
│ FilmsLocalServer (127.0.0.1 loopback in platodoom/films.py)                           │
│  ├─ _guard_api(require_csrf=(method not in ("GET","HEAD")))                           │
│  ├─ GET  /api/image-studio/status         ─► ImageStudioGCSStore.get_session_status() │
│  │                                           + lazy get_image_compiler_backends_status()
│  ├─ POST /api/image-studio/session/boot   ─► ImageStudioGCSStore.boot_session(precision=...)
│  ├─ POST /api/image-studio/lint-prompt    ─► lazy lint_qwen_image_prompt() [<5ms, 0 I/O]
│  ├─ POST /api/image-studio/compile-prompt ─► lazy compile_qwen_image_prompt() [0 GCS writes]
│  └─ POST /api/image-studio/jobs           ─► auto_compile (if compiled & missing compiled_prompt)
│                                              + resolve aspect_ratio_spec="auto"       │
│                                              + raw advisory lint -> store.create_job()│
└───────────────────────────────┬───────────────────────────────┬───────────────────────┘
                                │ (lazy import)                 │ (UNTOUCHED Part 1)
                                ▼                               ▼
┌────────────────────────────────────────────────┐ ┌────────────────────────────────────┐
│ NEW: platodoom/image_prompt_compiler.py        │ │ platodoom/image_studio.py          │
│  ├─ lint_qwen_image_prompt() [pure stdlib]     │ │  ├─ ImageStudioGCSStore            │
│  ├─ get_image_compiler_backends_status()       │ │  ├─ format_rgba_effective_prompt() │
│  ├─ resolve_compiler_canvas_dimensions()       │ │  ├─ compute_match_image_dimensions()│
│  └─ compile_qwen_image_prompt()                │ │  ├─ validate_media_proxy_path()    │
│      ├─ GCS ref read (<=4 threads, read-only)  │ │  ├─ inspect_studio_image_payload() │
│      ├─ 0o700 temp staging + lazy PIL <=1MP    │ │  └─ normalize_job_record_for_read()│
│      ├─ agy-local (Popen+killpg, --add-dir)    │ └──────────────────┬─────────────────┘
│      ├─ gemini (multimodal SDK / REST inline)  │                    │
│      └─ validator + max 1 repair retry + clean │                    ▼
└────────────────────────────────────────────────┘ ┌────────────────────────────────────┐
                                                   │ {GCS Single Source of Truth}       │
                                                   │  gs://<bucket>/image_studio/       │
                                                   │  gs://<bucket>/refs/               │
                                                   └────────────────────────────────────┘
```

### 3.2 Critical Cross-Module Interop Contracts (Untouched `platodoom/image_studio.py`)
Because `platodoom/image_studio.py` MUST NOT be modified in Part 2, `platodoom/films.py` and `platodoom/image_prompt_compiler.py` MUST respect these four verified Part 1 contracts:
1. **`compiled_prompt` Required in `compiled` Mode (`image_studio.py:740-762`):** `store.create_job()` raises `400 MISSING_COMPILED_PROMPT` if `prompt_mode == "compiled"` and `compiled_prompt` is omitted or empty. Therefore `POST /api/image-studio/jobs` MUST run synchronous `compile_qwen_image_prompt()` BEFORE calling `store.create_job()` whenever `prompt_mode == "compiled"` and `compiled_prompt` is omitted/empty (unless `auto_compile=False` was explicitly passed to test strict missing-prompt rejection).
2. **`aspect_ratio_spec == "auto"` Not Accepted by `create_job()` (`image_studio.py:398-432`):** `resolve_and_validate_dimensions()` rejects `"auto"`. Therefore `POST /api/image-studio/jobs` MUST resolve `"auto"` into a concrete preset (`"1:1"`..`"9:16"`), `"match_image_K"`, or `"custom"` with explicit multiple-of-32 `(width, height)` BEFORE invoking `store.create_job()`.
3. **KV Cache Consistency Guard (`image_studio.py:927-932`):** `create_job()` raises `400 INVALID_KV_CACHE_SETTING` if `use_kv_cache=True` accompanies `kv_cache_device="off"`. The UI MUST always submit `use_kv_cache: kvCacheDevice !== "off"`.
4. **Strict `syntax_warnings` Schema (`image_studio.py:796-826`):** Every element of `syntax_warnings` passed to `create_job()` MUST be a dict containing non-empty strings `code`, `severity`, and `message`. `lint_qwen_image_prompt()` MUST emit warnings adhering strictly to this exact shape.

### 3.3 End-to-End Request Dataflows

#### Flow 1 — Live Syntax Linting (`POST /api/image-studio/lint-prompt`)
1. Browser user edits `#imgPromptInput` or attaches/reorders/removes a reference slot.
2. Client immediately executes `lintImgPromptClient(prompt, references.length)` (`0 ms`) and updates `#imgLintBar` + `#imgFixTagsBtn`.
3. Client schedules a `180 ms` debounced `POST /api/image-studio/lint-prompt` (`{prompt, reference_count}`) tagged with `seq = ++imgState.lintSeq`.
4. `FilmsLocalServer` enforces `_guard_api(require_csrf=True)`, validates `prompt` (`str`, empty allowed) and `reference_count` (`int` in `0..10`, non-bool), calls `lint_qwen_image_prompt(prompt, reference_count=reference_count)`, and returns HTTP `200` in `<= 5 ms`.
5. Client applies response iff `seq === imgState.lintSeq`. Clicking `#imgFixTagsBtn` writes `suggested_prompt` into `#imgPromptInput`, marks any prior compiled preview stale, and immediately re-lints.

#### Flow 2 — Local Multimodal Prompt Compilation (`POST /api/image-studio/compile-prompt`)
1. Operator clicks **`Compile Prompt`** in `#imgPromptPanel` (or API caller POSTs directly).
2. `FilmsLocalServer` enforces `_guard_api(require_csrf=True)`, parses JSON body, and delegates to `compile_qwen_image_prompt(...)` passing `store=owner._get_image_studio_store()`, `config=owner._config_override`, `env=owner.env`, `agy_runner_fn=owner._agy_runner_fn`, `genai_client_fn=owner._genai_client_fn`.
3. `compile_qwen_image_prompt()` validates inputs fail-fast before any GCS/disk/LLM work (`prompt`, `references` `0..10`, `transparent_background`, `resolution_tier`, `backend`).
4. Inside `try: ... finally: shutil.rmtree(tmp_root, ignore_errors=True)` on a `0o700` temp directory:
   - If `N == 0`: skips GCS entirely (works even if GCS is unconfigured); selects `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT`.
   - If `N >= 1`: downloads unique referenced GCS objects concurrently (`<= 4` threads) via `store.read_media_bytes()`, inspects exact `(width, height, format, mime_type, has_alpha)`, downscales any image exceeding `1,048,576` pixels via lazy `PIL` LANCZOS preserving aspect ratio, and writes per-slot files (`slot_01.<ext>` .. `slot_NN.<ext>`, `0o600`) inside `tmp_root`; selects `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT`.
   - Runs selected backend (`agy-local` with `--json-schema` + `--add-dir <tmp_root>` in isolated POSIX process group, OR `gemini` with inline downscaled multimodal parts + structured JSON schema) within the shared `60.0s` wall-clock deadline.
   - Strips optional `<think>...</think>` wrapper, parses JSON object `{rewritten_prompt, wh_ratio, ratio_follow}`, normalizes whitespace/newlines (in Edit mode), and runs strict post-compile structural validation.
   - If any hard rule fails and `> 2.0s` remain in budget: executes at most **1** bounded repair retry feeding the exact violation list back to the same backend, then re-validates. If still invalid, raises `502 INVALID_COMPILED_PROMPT`.
5. Computes `effective_prompt = format_rgba_effective_prompt(compiled_prompt, transparent_background)` and `recommended_dimensions = resolve_compiler_canvas_dimensions(...)`.
6. Temp directory is purged unconditionally; HTTP `200` returns `{ok, mode, raw_prompt, compiled_prompt, effective_prompt, wh_ratio, ratio_follow, compiler_ratio_suggestion, recommended_dimensions, syntax_warnings, compiler_backend, repaired, elapsed_ms}` with **zero GCS writes**.

#### Flow 3 — Auto-Compile & Auto-Ratio Job Enqueue (`POST /api/image-studio/jobs`)
1. `FilmsLocalServer` enforces `_guard_api(require_csrf=True)` and copies JSON body to `job_payload`.
2. Evaluates `prompt_mode` & `auto_compile`:
   - `auto_compile` popped from `job_payload` (must be `bool` if present, else `400 INVALID_AUTO_COMPILE`).
   - If `auto_compile is True` and `prompt_mode` was omitted -> sets `job_payload["prompt_mode"] = "compiled"`.
   - If `auto_compile is True` and `prompt_mode == "raw"` -> fails fast `400 INVALID_AUTO_COMPILE`.
   - If `eff_prompt_mode == "compiled"` and `compiled_prompt` is omitted/empty and `auto_compile is not False`:
     - Invokes `compile_qwen_image_prompt(...)` synchronously BEFORE any GCS write.
     - Any compiler error (`400`/`502`/`503`/`504`) immediately aborts the request with **zero GCS writes**.
     - On success, injects `raw_prompt`, `compiled_prompt`, `prompt = compiled_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings` into `job_payload`.
   - If `eff_prompt_mode == "raw"` and `syntax_warnings` omitted and `prompt` is a non-empty string with valid list `references`: attaches non-blocking advisory `lint_qwen_image_prompt(prompt, reference_count=len(refs))["warnings"]` (only when `len(refs) <= 10`).
3. Resolves `aspect_ratio_spec == "auto"` BEFORE `store.create_job(job_payload)`:
   - If explicit `width` and `height` are both provided: sets `aspect_ratio_spec = "custom"` (explicit dims always win).
   - Else uses freshly compiled `recommended_dimensions` OR caller's `compiler_ratio_suggestion`:
     - `ratio_follow == "<imageK>"` (`1 <= K <= N`) -> `aspect_ratio_spec = f"match_image_{K}"` (letting `store.create_job()` resolve verified GCS ref dims with zero extra RTT).
     - `wh_ratio` in official 7 presets -> `aspect_ratio_spec = wh_ratio`.
     - Custom `wh_ratio` (`W:H`) -> computes exact multiple-of-32 `(w, h)` via `resolve_compiler_canvas_dimensions()` and sets `aspect_ratio_spec = "custom"`, `width = w`, `height = h`.
     - Empty/missing suggestion -> `"1:1"` if `N == 0` else `"match_image_1"`.
4. Calls untouched `owner._get_image_studio_store().create_job(job_payload)`, enriches with `_enrich_image_studio_job()`, and returns HTTP `200`.

#### Flow 4 — Status Enrichment & Precision-Aware Session Boot
- `GET /api/image-studio/status`: Calls `store.get_session_status(reconcile_stale_jobs=True)`, merges `compiler_backends` from lazy `get_image_compiler_backends_status(config=owner._config_override, env=owner.env)`, and mirrors active session `backend`, `precision`, `execution_mode` cleanly (preserving every FS-037 key and `configured: False` 200 response).
- `POST /api/image-studio/session/boot`: Extracts `precision = body.get("precision")` when `"precision" in body` else `"bf16"` and forwards `precision=precision` into `store.boot_session(...)`, which validates via `validate_weight_precision()` (`400 INVALID_WEIGHT_PRECISION` on invalid value) and stamps `WEIGHT_PRECISION` into Cell 1.

---

## 4. Discrete Modules & Exact Function Responsibilities

### 4.1 New Module: `platodoom/image_prompt_compiler.py`

#### Module-Level Constants & Schemas (Pure Stdlib Only)
- `IMAGE_MAX_PIXELS: int = 1_048_576` (`1024 * 1024`, exact parity with `QwenLM/Qwen-Image-2.1` `pe_core.py`)
- `HARD_IMAGE_COMPILE_TIMEOUT_SEC: float = 60.0`
- `MAX_REF_DOWNLOAD_WORKERS: int = 4`
- `MAX_COMPILE_REPAIR_RETRIES: int = 1`
- `OFFICIAL_WH_RATIOS: Tuple[str, ...] = ("1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16")`
- `QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA: Dict[str, Any]`:
  ```python
  {
      "type": "object",
      "properties": {
          "rewritten_prompt": {"type": "string", "minLength": 1},
          "wh_ratio": {"type": "string"},
          "ratio_follow": {"type": "string"},
      },
      "required": ["rewritten_prompt", "wh_ratio", "ratio_follow"],
      "additionalProperties": False,
  }
  ```
- `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT: str`: Full authoritative prompt encoding EVERY rule from `docs/qwen_image_2_1_prompt_syntax_research.md` §2 Mode A & §3:
  - Present-tense, third-person declarative observer prose describing what is in the finished frame.
  - Single continuous English paragraph (~180–500 words; multi-paragraph ONLY when multi-panel/card layout is explicitly requested).
  - Structure: opening sentence (~20 words: medium noun + style + subject + background/palette) -> spatial walk (background/surface -> top -> body left/center/right -> bottom) with explicit positional phrases -> legible visible text strictly in straight double quotes `"..."` preserving target script with typography/color/size details -> explicit lighting sentence (`The lighting is ...`) -> single closing composition sentence (`The overall composition ...`).
  - Concrete detail rules: modified color names (`deep navy`, `warm terracotta`), explicit materials/textures, word counts (`three`, `five`), life-stage people descriptions (no exact age numbers), object classes (no unrequested brands).
  - Prohibitions: ZERO imperative commands (`create`, `generate`, `make sure`, `draw`, `you`), ZERO quality buzzwords (`masterpiece`, `8K`, `4K`, `2K`, `highly detailed`, `award-winning`, `no noise`), ZERO aspect-ratio/resolution text (`16:9`, `2048x2048`, `2K`, `4K`, `8K`), ZERO `<imageK>` tags.
  - Output strictly JSON `{rewritten_prompt, wh_ratio, ratio_follow}` with `ratio_follow == ""` and `wh_ratio` in `("", "1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16")`.
- `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT: str`: Full authoritative prompt encoding EVERY rule from `docs/qwen_image_2_1_prompt_syntax_research.md` §2 Modes B, C, E & §3:
  - Direct imperative editing instruction leading with an action verb (`Change...`, `Replace...`, `Remove...`, `Place...`, `Combine...`).
  - Visually anchor on the attached staged reference image(s), inventing nothing contradictory.
  - Single-Image Edit (`N == 1`): NEVER write `<image1>`; refer naturally to `"the image"`, `"the person"`, `"the background"`. Strict **Attribute Disentanglement**: specify ONLY edited attribute(s) concretely at unmistakable strength; protect untouched elements with a concise abstract blanket preservation clause by role/position (`"keep the person's facial identity, hair, pose, outfit, and background unchanged"`) — NEVER verbally re-describe preserved faces, garments, or backgrounds.
  - Multi-Image Edit (`N = 2..10`): MANDATORY zero-space tags **`<image1>`**, **`<image2>`**, ..., **`<imageN>`** matching exact 1-based slot order. NEVER use `<image 1>`, `<Image1>`, `[image1]`, `Picture 1`, `"the first image"`, `"image A"`, or out-of-range `<imageK>` (`K > N`). Explicitly declare every attached `<image1>`..`<imageN>`'s individual role (identifying the canvas image whose layout/background survives, or actively constructing a new scene for no-canvas multi-subject composition) while anchoring human/product identity strictly by `<imageK>` tag pointer without verbally re-describing preserved facial features.
  - Formatting invariants: single continuous paragraph with ZERO `\n` characters; affirmative preservation phrasing (`"keep X unchanged"`, not `"do not change X"`); exact visible text inside straight double quotes `"..."` honoring the dual-language rule; ZERO aspect-ratio or resolution strings (`16:9`, `2K`, `4K`, `2048x2048`) inside `rewritten_prompt`.
  - Output strictly JSON `{rewritten_prompt, wh_ratio, ratio_follow}` where `wh_ratio` and `ratio_follow` are mutually exclusive (at most one non-empty; `ratio_follow` is `""` or `"<imageK>"` with `1 <= K <= N`).

#### Function Specifications (`platodoom/image_prompt_compiler.py`)

| Function | Exact Signature | Responsibility, Logic & Input/Output Contract |
|---|---|---|
| `_strip_straight_quoted_spans` | `(text: str) -> str` | Replaces straight double-quoted literal text spans `"..."` with `" "` before scanning for unquoted ratio/resolution leaks or T2I quality buzzwords so legitimate painted sign text (e.g. `"4K CINEMA"`) never triggers false positives while unquoted leaks are 100% caught. |
| `lint_qwen_image_prompt` | `(prompt: str, reference_count: int = 0) -> Dict[str, Any]` | **Pure stdlib, `<= 5 ms`, zero I/O.** Validates `prompt` is `str` (`400 INVALID_PROMPT`) and `reference_count` is non-bool `int` in `0..10` (`400 INVALID_REFERENCE_COUNT`). Empty/whitespace `prompt` returns `{ok: True, valid: True, reference_count, mode, warnings: [], suggested_prompt: None}`. Runs all 5 FS-040 §3.4 checks in deterministic order:<br>1. **`SPACED_IMAGE_TAG`** (`severity="warning"`): Matches malformed slot tags when `N >= 1`: `<image 1>`, `<Image1>`, `<Image 2>`, `< image1 >`, `[image1]`, `[image 2]`, `<Picture 1>`, standalone `\bPicture\s+(\d+)\b` (case-insensitive, excluding exact canonical `<imageK>`). When `N >= 2`, builds deterministic 1-click `suggested_prompt` rewriting every malformed tag with `1 <= k <= N` to exact `<image{k}>` (preserving surrounding spacing cleanly). When `N == 1`, leaves `suggested_prompt = None` and advises natural phrasing without `<image1>`.<br>2. **`OUT_OF_RANGE_IMAGE_TAG`** (`severity="error"`): Matches any canonical `<imageK>` OR malformed tag whose parsed slot `K == 0` or `K > N` (or any tag when `N == 0`). Marks `valid = False`.<br>3. **`UNREFERENCED_MULTI_REF_SLOTS`** (`severity="warning"`): When `N >= 2`, computes canonical `<image1>`..`<imageN>` slots present; if any slot `1..N` is missing, emits warning listing the exact missing `<imageK>` tags.<br>4. **`SINGLE_EDIT_EXPLICIT_TAG`** (`severity="warning"`): When `N == 1` and canonical `<image1>` appears, emits advisory warning per `system_prompt_edit.txt`.<br>5. **`RATIO_OR_RES_IN_PROMPT`** (`severity="warning"`): Scans `_strip_straight_quoted_spans(prompt)` for aspect ratios (`16:9`, `9:16`, `4:3`, `3:4`, `3:2`, `2:3`, `1:1`, `21:9`, `4:5`, `5:4` not bordered by digits/colons/am/pm), pixel dims (`\d{3,4}\s*[xX×]\s*\d{3,4}`), or resolution tiers (`1K`/`2K`/`4K`/`8K`/`1080p`/`2160p`/`UHD`, excluding currency prefixes `$2k`).<br>Returns `{ok: True, valid: bool, reference_count: N, mode: "t2i"|"single_edit"|"multi_ref", warnings: [{code, severity, message}], suggested_prompt: Optional[str]}` (`suggested_prompt` is `None` if equal to original prompt). |
| `get_image_compiler_backends_status` *(alias: `get_image_prompt_compiler_backends`)* | `(*, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` | Fast (`< 50 ms`, zero subprocesses, zero network) availability check reusing `episode_compiler._resolve_agy_binary(env)` and `gemini_compiler.resolve_compiler_gemini_api_key(config=config, env=env)` + `resolve_compiler_model_id(config=config, env=env)`. Returns `{default_backend: "agy-local", backends: {"agy-local": {available: bool, agy_bin_found: bool, requires_colab_gpu: False, label: "Local agy"}, "gemini": {available: bool, key_source: str, model_id: str, requires_colab_gpu: False, label: "Gemini"}}}`. |
| `resolve_compiler_canvas_dimensions` | `(*, wh_ratio: str = "", ratio_follow: str = "", resolution_tier: str = "2k", references: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]` | Deterministic FS-040 §3.5 canvas resolver reusing `OFFICIAL_2K_ASPECT_RATIOS`, `OFFICIAL_1K_ASPECT_RATIOS`, and `compute_match_image_dimensions` from `platodoom.image_studio`.<br>- If `ratio_follow` matches `^<image([1-9]\|10)>$` and `1 <= k <= len(references)`: uses `references[k-1]` `(width, height)` with `compute_match_image_dimensions(w, h, tier)` (falling back to 2K/1K 1:1 only if dims missing) and returns `{aspect_ratio_spec: f"match_image_{k}", width, height, resolution_tier: tier, source: "ratio_follow"}`.<br>- Else if `wh_ratio` in preset table: returns `{aspect_ratio_spec: wh_ratio, width, height, resolution_tier: tier, source: "wh_ratio_preset"}`.<br>- Else if `wh_ratio` matches `^([1-9]\d*):([1-9]\d*)$`: computes `(w, h) = compute_match_image_dimensions(rw, rh, tier)` and returns `{aspect_ratio_spec: "custom", width: w, height: h, resolution_tier: tier, source: "wh_ratio_custom"}`.<br>- Else (both empty): returns `"1:1"` preset when `len(references) == 0` or `"match_image_1"` when `len(references) >= 1` (`source: "default"`). |
| `_downscale_image_bytes_if_needed` | `(raw_bytes: bytes, *, orig_width: int, orig_height: int, fmt: str, mime_type: str, has_alpha: bool) -> Tuple[bytes, int, int, str, str]` | If `orig_width * orig_height <= IMAGE_MAX_PIXELS`: returns `(raw_bytes, orig_width, orig_height, fmt, mime_type)` directly with **zero `PIL` import**. Otherwise lazily imports `PIL.Image` + `PIL.ImageOps` (raising `503 PIL_UNAVAILABLE` if Pillow missing), applies `ImageOps.exif_transpose`, computes `scale = math.sqrt(IMAGE_MAX_PIXELS / (w * h))`, ensures `new_w * new_h <= IMAGE_MAX_PIXELS`, resizes via `LANCZOS`, encodes PNG if `has_alpha` else JPEG (`quality=90`, `optimize=True`) in memory, and returns `(out_bytes, new_w, new_h, out_ext, out_mime)`. |
| `_stage_references_for_compilation` | `(store: Any, raw_references: Sequence[Mapping[str, Any]], tmp_dir: str) -> List[Dict[str, Any]]` | Validates all `0..10` reference paths via `validate_media_proxy_path` and `derive_reference_source_kind` before any GCS I/O. Deduplicates unique `gcs_object_path` values and fetches bytes concurrently via `ThreadPoolExecutor(max_workers=min(MAX_REF_DOWNLOAD_WORKERS, len(unique_paths)))` calling `store.read_media_bytes(path)` (mapping missing GCS 404 to `400 REFERENCE_NOT_FOUND`). Inspects each payload via `inspect_studio_image_payload`, runs `_downscale_image_bytes_if_needed`, writes per-slot file `slot_{slot:02d}.{ext}` inside `0o700` `tmp_dir` with `os.chmod(..., 0o600)`, and returns ordered slot records `{slot, tag, gcs_object_path, filename, source_kind, orig_width, orig_height, staged_width, staged_height, has_alpha, mime_type, staged_path, staged_bytes}`. Zero GCS writes. |
| `_build_compiler_user_prompt` | `(*, raw_prompt: str, staged_refs: Sequence[Mapping[str, Any]], transparent_background: bool, resolution_tier: str, include_file_paths: bool) -> str` | Constructs the deterministic user instruction block sent to either backend: declares mode (`t2i`, `single_edit`, `multi_ref`), `reference_count`, `resolution_tier`, `transparent_background` (noting runtime applies RGBA wrapper post-compile), ordered slot map (`Slot k (<imagek>): path=... | filename=... | orig_size=WxH | has_alpha=...` when `include_file_paths=True` for `agy-local`, instructing `agy` to read/inspect every staged file before writing `rewritten_prompt`), and the operator's raw prompt. |
| `_strip_think_blocks_and_parse_json` | `(raw_text: str) -> Dict[str, Any]` | Removes optional `<think>...</think>` blocks (matching `QwenLM/Qwen-Image-2.1` `pe_core.py`), calls `episode_compiler._extract_json_object_from_text`, and maps `AGY_MALFORMED_OUTPUT` to `FilmsError("PROMPT_COMPILE_FAILED", ..., status_code=502, details={"suggested_fallback": "raw"})`. |
| `_terminate_process_group_gracefully` | `(proc: subprocess.Popen[str]) -> None` | Mirrors `platodoom/rsi/agy_runner.py:345-386`: sends `os.killpg(pgid, SIGTERM)` -> waits up to `3.0s` -> escalates to `os.killpg(pgid, SIGKILL)` -> waits `<= 2.0s` so timed-out `agy` never leaks orphan child processes. |
| `_invoke_agy_local_compiler` | `(*, system_prompt: str, user_prompt: str, schema: Mapping[str, Any], tmp_dir: str, staged_refs: Sequence[Mapping[str, Any]], timeout_sec: float, env: Optional[Mapping[str, str]] = None, agy_runner_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]` | Resolves `agy` binary via `_resolve_agy_binary(env)` (failing fast `503 AGY_UNAVAILABLE` with `suggested_fallback="raw"` if absent and `agy_runner_fn is None`). Writes `qwen21_compile_schema.json` (`0o600`) inside `tmp_dir`. Builds CLI args mirroring `episode_compiler._invoke_headless_agy` (`--output-format json`, `--json-schema`, `--disable-slash-commands`, `--dangerously-skip-permissions`, `--print-timeout <N>s`, optional `--effort`/`--model`, `--add-dir <tmp_dir>` when `N >= 1`, `--print <combined_prompt>`). Uses `subprocess.Popen(..., start_new_session=(os.name == "posix"))` + `communicate(timeout=...)` + `_terminate_process_group_gracefully` in production, or calls injected `agy_runner_fn` in unit tests. Maps timeouts to `504 PROMPT_COMPILE_TIMEOUT`, non-zero exit with timeout stderr to `504 PROMPT_COMPILE_TIMEOUT`, other non-zero exit to `503 AGY_UNAVAILABLE`, and parses JSON via `_strip_think_blocks_and_parse_json`. |
| `_invoke_gemini_multimodal_compiler` | `(*, system_prompt: str, user_prompt: str, schema: Mapping[str, Any], staged_refs: Sequence[Mapping[str, Any]], timeout_sec: float, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]` | Reuses `resolve_compiler_gemini_api_key`, `resolve_compiler_model_id`, `_sanitize_schema_for_legacy_genai`, `_extract_text_from_genai_response`, `GEMINI_REST_API_BASE`, and `_classify_gemini_fatal_error`. Missing key (when `genai_client_fn is None`) or 401/402/403 fails fast (`0` retries) with `503 GEMINI_NOT_CONFIGURED` (`details={"suggested_fallback": "raw"}`). Builds multimodal parts interleaving `[Slot k (<imagek>): ...]` text + inline image bytes (`types.Part.from_bytes` for lazy `google.genai` SDK; `{"inlineData": {"mimeType", "data": b64}}` for stdlib HTTPS REST fallback; passes `image_parts` list to `genai_client_fn` for testability). Maps timeouts to `504 PROMPT_COMPILE_TIMEOUT` and malformed/5xx failures to `502 PROMPT_COMPILE_FAILED`. |
| `_normalize_and_validate_compiled_output` | `(parsed: Mapping[str, Any], *, reference_count: int) -> Tuple[Dict[str, str], List[Dict[str, str]]]` | Normalizes `rewritten_prompt` (strips edges; when `N >= 1` collapses `\r`/`\n` to single spaces), `wh_ratio`, `ratio_follow`. Enforces ALL 9 structural invariants:<br>1. Non-empty `rewritten_prompt` (`>= 3` chars).<br>2. Mutual exclusivity: NOT (`wh_ratio != ""` and `ratio_follow != ""`).<br>3. `ratio_follow` check: `== ""` when `N == 0`; when non-empty for `N >= 1`, strictly matches `^<image([1-9]\|10)>$` with `1 <= K <= N`.<br>4. `wh_ratio` check: `== ""` or `^([1-9]\d*):([1-9]\d*)$` with sane ratio `0.25 <= rw/rh <= 4.0`.<br>5. Zero unquoted ratio/resolution leaks (`RATIO_OR_RES_IN_PROMPT`).<br>6. Zero out-of-range `<imageK>` (`INVALID_IMAGE_TAG_RANGE`) and zero malformed tags (`SPACED_IMAGE_TAG`).<br>7. T2I (`N == 0`): zero imperative command openings (`create`/`generate`/`make`/`draw`/`render`/`please ...`, `make sure`, `you should`) and zero quality buzzwords (`masterpiece`, `best quality`, `award-winning`, `highly detailed`, `ultra-detailed`, `8k`, `4k`, `uhd`, `no noise`).<br>8. Single-Edit (`N == 1`): zero `<image1>` tag (`SINGLE_EDIT_EXPLICIT_TAG`), zero `\n`.<br>9. Multi-Ref (`N >= 2`): zero `\n`, every attached slot `<image1>`..`<imageN>` explicitly referenced (`UNREFERENCED_MULTI_REF_SLOTS`).<br>Returns `(normalized_dict, violations_list)`. |
| `compile_qwen_image_prompt` | `(*, prompt: str, references: Sequence[Mapping[str, Any]] = (), transparent_background: bool = False, resolution_tier: str = "2k", backend: Optional[str] = None, store: Optional[Any] = None, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, timeout_sec: float = HARD_IMAGE_COMPILE_TIMEOUT_SEC, agy_runner_fn: Optional[Callable[..., Any]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]` | Top-level public compiler orchestrator:<br>1. Fail-fast input validation (`EMPTY_PROMPT`, `INVALID_REFERENCES`, `TOO_MANY_REFERENCE_IMAGES`, `INVALID_TRANSPARENT_BACKGROUND`, `INVALID_RESOLUTION_TIER`, `INVALID_COMPILER_BACKEND`).<br>2. Creates `0o700` `tmp_dir` wrapped in unconditional `try: ... finally: shutil.rmtree(tmp_dir, ignore_errors=True)`.<br>3. Stages `references` when `N >= 1` (`_stage_references_for_compilation`; requires `store` when `N >= 1`).<br>4. Selects official T2I or Edit system prompt and invokes selected backend inside shared `deadline = t0 + min(60.0, timeout_sec)`.<br>5. Validates output via `_normalize_and_validate_compiled_output`. If violations non-empty: checks remaining budget (`<= 2.0s` -> `504 PROMPT_COMPILE_TIMEOUT`), runs at most **1** bounded repair retry feeding the exact violation list back to the same backend, and re-validates. If still invalid -> raises `502 INVALID_COMPILED_PROMPT` with `details={"violations": ..., "violation_codes": ..., "compiler_backend": eff_backend, "suggested_fallback": "raw"}`.<br>6. Computes `effective_prompt = format_rgba_effective_prompt(compiled_prompt, transparent_background)`, `recommended_dimensions = resolve_compiler_canvas_dimensions(...)`, and `syntax_warnings = lint_qwen_image_prompt(compiled_prompt, reference_count=N)["warnings"]`.<br>7. Returns exact contract dict `{ok: True, mode, raw_prompt, compiled_prompt, effective_prompt, wh_ratio, ratio_follow, compiler_ratio_suggestion, recommended_dimensions, syntax_warnings, compiler_backend, repaired, elapsed_ms}`. |

---

### 4.2 Edited Module: `platodoom/films.py`

#### 4.2.1 Mode Registry & Server Constructor
1. **`FILMS_MODES_REGISTRY["image"]` (`L177-L198`):**
   - Update `workflow_engine` to `"Live ComfyUI Qwen/Qwen-Image-2.1 Image Studio (No-Tunnel GCS Warm Worker · BF16 / INT8 ConvRot)"`.
   - Update `sampling_profile` to:
     ```python
     {
         "label": "40-Step ComfyUI Qwen/Qwen-Image-2.1 (euler / simple, CFG 1.0 OFF default, BF16 / INT8 ConvRot, 2K Native / 1K Fast)",
         "sampler": "euler",
         "scheduler": "simple",
         "cfg": 1.0,
         "steps": 40,
     }
     ```
   - Keep ALL keys asserted by `tests/test_fs037_part2_films_api_and_ui.py:130-149` intact (`mode`, `command`, `cli_command`, `backing_notebook`, `notebook_name`, `sampling_profile.steps == 40`, `sampling_profile.cfg == 1.0`, `active_adapter_stack == []`, `sam_verification_required == False`).
2. **`FilmsLocalServer.__init__` (`L19710-L19747`):**
   - Add optional keyword parameter `genai_client_fn: Optional[Callable[..., Any]] = None` and assign `self._genai_client_fn = genai_client_fn` alongside existing `self._agy_runner_fn`.

#### 4.2.2 Loopback HTTP Routes (`L22775-L23045`, All Under Existing `_guard_api`)
1. **`GET /api/image-studio/status` (`L22777-L22780`):**
   - Call `res = owner._get_image_studio_store().get_session_status(reconcile_stale_jobs=True)`.
   - Lazily call `from platodoom.image_prompt_compiler import get_image_compiler_backends_status`.
   - Attach `res["compiler_backends"] = get_image_compiler_backends_status(config=owner._config_override, env=owner.env)`.
   - Mirror active session metadata cleanly: if `isinstance(res.get("session"), Mapping)`: set `res["backend"] = res["session"].get("backend")`, `res["precision"] = res["session"].get("precision")`, `res["execution_mode"] = res["session"].get("execution_mode")`; else set them to `None`.
2. **`POST /api/image-studio/session/boot` (`L22782-L22813`):**
   - Extract `precision_arg = body.get("precision") if "precision" in body else "bf16"`.
   - Pass `precision=precision_arg` into `owner._get_image_studio_store().boot_session(...)`.
3. **NEW `POST /api/image-studio/lint-prompt`:**
   - Under `_guard_api(require_csrf=True)`.
   - Parse `body = self._read_json_body()`.
   - Extract `raw_prompt = body.get("prompt", "")` (if `raw_prompt is None`: `raw_prompt = ""`; if not `isinstance(raw_prompt, str)` -> `400 INVALID_PROMPT`).
   - Extract `ref_count = body.get("reference_count", 0)` (if `ref_count is None`: `ref_count = 0`).
   - Lazily import `lint_qwen_image_prompt` from `platodoom.image_prompt_compiler`, execute, return `200`.
4. **NEW `POST /api/image-studio/compile-prompt`:**
   - Under `_guard_api(require_csrf=True)`.
   - Parse `body = self._read_json_body()`.
   - Lazily import `compile_qwen_image_prompt` from `platodoom.image_prompt_compiler`.
   - Call with:
     - `prompt=body.get("prompt")`
     - `references=body.get("references") if body.get("references") is not None else ()`
     - `transparent_background=body.get("transparent_background", False)`
     - `resolution_tier=body.get("resolution_tier", "2k")`
     - `backend=body.get("backend")`
     - `store=owner._get_image_studio_store()`
     - `config=owner._config_override`
     - `env=owner.env`
     - `agy_runner_fn=owner._agy_runner_fn`
     - `genai_client_fn=owner._genai_client_fn`
   - Return `200`. Zero GCS mutations.
5. **UPDATED `POST /api/image-studio/jobs` (`L22932-L22938`):**
   - Execute exact Flow 3 logic (§3.3 above):
     - Validate & pop optional `auto_compile` (`bool`).
     - Run synchronous `compile_qwen_image_prompt(...)` BEFORE `store.create_job()` when `prompt_mode == "compiled"` and `compiled_prompt` is omitted/empty (unless `auto_compile is False`), failing fast with zero GCS writes on any compiler error.
     - Attach non-blocking advisory `syntax_warnings` in `raw` mode when omitted.
     - Resolve `aspect_ratio_spec == "auto"` cleanly into preset / `match_image_K` / custom `(width, height)` before calling `store.create_job(job_payload)`.
     - Enrich via `_enrich_image_studio_job()` and return `200`.

#### 4.2.3 UI HTML, CSS & JS Controller Contracts (`platodoom/films.py`)
> **Python f-string Safety Warning:** `_render_studio_html()` uses a Python `f"""..."""` literal. Every literal CSS/JS `{` and `}` MUST be doubled (`{{` / `}}`), and JS regex backslashes MUST be escaped (`\\d`, `\\s`, `\\n`). Verify the single `<script>` block with `node --check`.

**Preserved DOM IDs & FS-034 Audit:**
- Keep ALL 35 DOM IDs verified by `tests/test_fs037_part2_films_api_and_ui.py:893-931`.
- NEVER introduce any FS-034 banned markup string from `tests/test_fs034_studio_declutter_and_previews.py:362-425` (especially `< 10 ms`, `PNG · JPEG · WebP`, `<footer`).

**New DOM Elements & Exact IDs Added inside `#imageStudioView`:**

| Section | New Element ID | Purpose & Options |
|---|---|---|
| Top Session Bar (`#imgSessionBar`) | `imgWeightPrecisionSelect` | Compact `<select>` beside `#imgIdleTimeoutSelect`: `bf16` (`BF16 (Default)`), `int8_convrot` (`INT8 (Compact)`), `auto` (`Auto`). Disabled while session is live or Auto-Run is active; forwarded as `precision` in `POST /api/image-studio/session/boot`. |
| Prompt Composer (`#imgPromptPanel`) | `imgPromptModeGroup`, `imgPromptModeCompiledBtn`, `imgPromptModeRawBtn` | Compact segmented switch: **`Compiled (Qwen 2.1)`** (default active) vs **`Raw / Verbatim`**. |
| Prompt Composer (`#imgPromptPanel`) | `imgLintBar`, `imgLintMessages`, `imgFixTagsBtn` | Live inline Syntax Lint bar directly beneath `#imgPromptInput`; shows amber/red warning/error items and 1-click **`Fix Tags`** button whenever `suggested_prompt` differs from `#imgPromptInput.value`. |
| Prompt Composer (`#imgPromptPanel`) | `imgCompilerBar`, `imgCompilePromptBtn`, `imgCompilerBackendSelect`, `imgCompilerBackendBadge` | Visible in `compiled` mode: **`Compile Prompt`** action button, backend selector (`agy-local` = `Local agy` default, `gemini` = `Gemini`), and live readiness badge populated from `/api/image-studio/status`'s `compiler_backends`. |
| Prompt Composer (`#imgPromptPanel`) | `imgCompiledPreviewWrap`, `imgCompiledPromptInput`, `imgCompiledRatioChip`, `imgCompiledStaleBadge` | Visible in `compiled` mode once compiled: editable `<textarea id="imgCompiledPromptInput">`, ratio recommendation chip (`Recommended: 16:9` / `Match <image1>` + `Locked: ...` if user locked another ratio), and stale indicator when raw prompt edited post-compile. |
| Sizing (`#imgAspectSelect`) | `<option value="auto">` | Prepended as `Auto (Compiler Recommended)` when `promptMode === "compiled"`; removed when switching to `raw`. Operator's explicit choice of any non-`auto` ratio ALWAYS wins. |
| Advanced Drawer (`#imgAdvancedDrawer`) | `#imgConditionResSelect` option `value="0"` | Adds `Native (0 — No Upscale)` alongside `1024`, `1536`, `2048`. Removes all `N >= 4` disabled locks and clamping. |
| Advanced Drawer (`#imgAdvancedDrawer`) | `imgKvCacheDeviceSelect`, `imgKvCacheDtypeSelect` | `KV Cache Device` (`auto` = `Auto (VRAM + RAM Spill)` default, `gpu` = `GPU Only`, `cpu` = `System RAM`, `off` = `Off (Recompute)`) and `KV Cache Precision` (`default` = `Lossless (BF16)` default, `int8` = `INT8 (Half Size)`). |
| Gallery Cards (`#imgJobsList`) | `.img-job-prompts-disclosure` (`<details>`) | On compiled jobs (`job.prompt_mode === "compiled" && job.compiled_prompt`), renders compact collapsible toggle showing both **Raw Prompt** and **Compiled Prompt** (historical FS-037 jobs without `compiled_prompt` render identically to FS-037). |

**Critical JS Controller Bug Fixes & State Transitions (`L17910-L19290`):**
1. **`imgState` extensions:** Add `weightPrecision: "bf16"`, `promptMode: "compiled"`, `compilerBackend: "agy-local"`, `compilerBackends: null`, `compiling: false`, `compiledPrompt: ""`, `compilerRatioSuggestion: null`, `compiledRecommendedDims: null`, `compiledSourceFingerprint: ""`, `compiledStale: false`, `compiledManuallyEdited: false`, `lintResult: { valid: true, warnings: [], suggested_prompt: null }`, `lintDebounceTimer: null`, `lintSeq: 0`, `kvCacheDevice: "auto"`, `kvCacheDtype: "default"`, and set default `aspectRatioSpec: "auto"` (with `aspectUserLocked: false`).
2. **Fix `formatImgSessionLabel(st)`:**
   - Format `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` when `ready` (mapping `int8_convrot` -> `INT8`, `bf16` -> `BF16`, rounding VRAM cleanly).
   - Format `ComfyUI · <PRECISION> · Generating (Step X/Y)` when `generating`.
   - Replace stale `"Downloading Model (33.2 GB)"` with `"Downloading Weights (BF16 · 30.2 GiB)"` / `"Downloading Weights (INT8 · 16.1 GiB)"` based on `sess.precision`.
3. **Fix JS Falsy-`0` Bug & Remove `N >= 4` Multi-Ref Clamp:**
   - Implement `parseImgConditionResolution(rawVal)` using `Number.parseInt(String(rawVal ?? ""), 10)` checking `[0, 1024, 1536, 2048].includes(parsed) ? parsed : 1024`.
   - Remove `if (n >= 4 && imgState.conditionResolution > 1024)` from `syncImgAfterRefMutation`, remove `opt.disabled = multiCap && v > 1024` from `renderImgAdvancedControls`, remove `imgState.references.length >= 4 ? 1024 : ...` from `submitImageStudioJob`, and use `parseImgConditionResolution(...)` in both `change` handler and `submitImageStudioJob`.
4. **KV Cache Consistency in `submitImageStudioJob()`:**
   - Send `kv_cache_device: kvDevice`, `kv_cache_dtype: kvDtype`, `use_kv_cache: kvDevice !== "off"` (NEVER `use_kv_cache: true` when `kvDevice === "off"`).
5. **Compiled Mode Submit & Staleness Hygiene:**
   - Compute `currentImgCompileFingerprint()` from `{prompt, refPaths, transparentBackground}`.
   - If `promptMode === "compiled"`:
     - When `imgState.compiledPrompt.trim()` is non-empty AND (`!imgState.compiledStale || imgState.compiledManuallyEdited`): submit `prompt_mode: "compiled"`, `raw_prompt: promptVal`, `compiled_prompt: imgState.compiledPrompt.trim()`, `prompt: imgState.compiledPrompt.trim()`, `compiler_backend: imgState.compilerBackend`, `compiler_ratio_suggestion: imgState.compilerRatioSuggestion`, `syntax_warnings: ...`.
     - Otherwise (never compiled yet or raw input changed): submit `prompt_mode: "compiled"`, `raw_prompt: promptVal`, `prompt: promptVal`, `auto_compile: true`, `compiler_backend: imgState.compilerBackend` (omitting `compiled_prompt` so server compiles synchronously and fails fast on error without writing GCS).
   - If `promptMode === "raw"`: submit `prompt_mode: "raw"`, `raw_prompt: promptVal`, `prompt: promptVal`, `syntax_warnings: imgState.lintResult.warnings`.
   - Clear compiled cache (`compiledPrompt = ""`, `compilerRatioSuggestion = null`, `compiledRecommendedDims = null`, `compiledStale = false`, `compiledManuallyEdited = false`) inside `syncImgAfterRefMutation()` and `editImageStudioOutput()`.
6. **Clean Logout/Exit Polling Hygiene:** Clear `imgState.lintDebounceTimer` inside `pauseImageStudioPolling()`.

---

### 4.3 Runtime Bundle Manifests (`platodoom/bundle.py` & `bin/platodoom.mjs`)
- **`platodoom/bundle.py` (`L133`):** Add `"platodoom/image_prompt_compiler.py",` immediately before `"platodoom/image_studio.py",`.
- **`bin/platodoom.mjs` (`L121`):** Add `"platodoom/image_prompt_compiler.py",` at the exact same index immediately before `"platodoom/image_studio.py",`.
- Both arrays MUST remain byte-for-byte identical in element list and order (enforced by 4+ existing test suites).

---

## 5. Complete Error Code & HTTP Status Contract Matrix

| HTTP | Code | Emitting Surface | Trigger Condition | GCS Writes |
|---:|---|---|---|---|
| `400` | `EMPTY_PROMPT` | `compile-prompt`, `jobs` | Blank/whitespace/non-string prompt | **NONE** |
| `400` | `INVALID_PROMPT` | `lint-prompt` | Non-string `prompt` | **NONE** |
| `400` | `INVALID_REFERENCE_COUNT` | `lint-prompt` | Non-int/bool or `< 0` or `> 10` `reference_count` | **NONE** |
| `400` | `INVALID_REFERENCES` / `TOO_MANY_REFERENCE_IMAGES` | `compile-prompt`, `jobs` | Non-list or `> 10` references | **NONE** |
| `400` | `INVALID_MEDIA_PATH` / `INVALID_REFERENCE_PATH` / `REFERENCE_NOT_FOUND` | `compile-prompt`, `jobs` | Traversal path, invalid prefix, or missing GCS object | **NONE** |
| `400` | `INVALID_COMPILER_BACKEND` | `compile-prompt`, `jobs` | Backend not in `{"agy-local", "gemini"}` | **NONE** |
| `400` | `INVALID_RESOLUTION_TIER` | `compile-prompt`, `jobs` | `resolution_tier` not in `{"2k", "1k"}` | **NONE** |
| `400` | `INVALID_AUTO_COMPILE` | `jobs` | Non-boolean `auto_compile` or `auto_compile=True` with `prompt_mode="raw"` | **NONE** |
| `400` | `INVALID_WEIGHT_PRECISION` | `session/boot` | `precision` not in `{"bf16", "int8_convrot", "auto"}` | **NONE** |
| `400` | `INVALID_CONDITION_RESOLUTION` / `INVALID_KV_CACHE_DEVICE` / `INVALID_KV_CACHE_DTYPE` / `INVALID_KV_CACHE_SETTING` | `jobs` | Invalid enum or `use_kv_cache=True` with `kv_cache_device="off"` | **NONE** |
| `403` | `SESSION_REQUIRED` / `CSRF_MISMATCH` / `FORBIDDEN_ORIGIN` / `FORBIDDEN_CROSS_SITE` / `FORBIDDEN_MEDIA_PATH` | All `/api/image-studio/*` | Missing cookie/CSRF, cross-origin, or reference outside `refs/` & `image_studio/` | **NONE** |
| `502` | `PROMPT_COMPILE_FAILED` | `compile-prompt`, `jobs` (`auto_compile`) | Backend returned malformed/non-JSON output or non-auth upstream 5xx | **NONE** |
| `502` | `INVALID_COMPILED_PROMPT` | `compile-prompt`, `jobs` (`auto_compile`) | Output still violates Qwen-Image-2.1 rules after max 1 bounded repair retry (includes `violations`, `violation_codes`, `suggested_fallback="raw"`) | **NONE** |
| `503` | `AGY_UNAVAILABLE` | `compile-prompt`, `jobs` (`auto_compile`) | Local `agy` binary missing or exited non-zero (includes `suggested_fallback="raw"`) | **NONE** |
| `503` | `GEMINI_NOT_CONFIGURED` | `compile-prompt`, `jobs` (`auto_compile`) | Missing Gemini API key or HTTP 401/402/403 fatal auth/billing error (0 retries; `suggested_fallback="raw"`) | **NONE** |
| `503` | `PIL_UNAVAILABLE` | `compile-prompt` | Reference exceeds `1,048,576` px and Pillow is unavailable | **NONE** |
| `504` | `PROMPT_COMPILE_TIMEOUT` | `compile-prompt`, `jobs` (`auto_compile`) | Compilation exceeded `60.0s` wall-clock budget (POSIX process group killed cleanly; `0` temp files leaked) | **NONE** |

---

## 6. Module Dependency Graph & Stage 3 Execution DAG

### 6.1 Static Module Dependency Graph

```mermaid
graph TD
    B1["platodoom/bundle.py"] -->|registers| IPC["platodoom/image_prompt_compiler.py (NEW)"]
    B2["bin/platodoom.mjs"] -->|registers (parity)| IPC
    FILMS["platodoom/films.py (EDITED)"] -->|lazy import in routes| IPC
    FILMS -->|lazy import in store| IS["platodoom/image_studio.py (UNTOUCHED)"]
    IPC -->|lazy import helpers/constants| IS
    IPC -->|lazy import _resolve_agy_binary, _extract_json_object_from_text| EC["platodoom/episode_compiler.py (UNTOUCHED)"]
    IPC -->|lazy import key/model/schema helpers| GC["platodoom/gemini_compiler.py (UNTOUCHED)"]
    IPC -->|lazy import _classify_gemini_fatal_error| PO["platodoom/person_ortho.py (UNTOUCHED)"]
    IPC -->|lazy import ONLY when W*H > 1MP| PIL["PIL.Image / PIL.ImageOps"]
    IPC -->|lazy import ONLY on gemini SDK path| GENAI["google.genai"]
    TESTS["tests/test_fs040_part2_prompt_compiler_api_and_ui.py (NEW)"] --> IPC
    TESTS --> FILMS
    TESTS --> B1
    TESTS --> B2
```

### 6.2 Stage 3 Execution DAG (Sequential Critical Path vs. Parallel Workstreams)

```mermaid
flowchart TD
    P1["Phase 1 (SEQ): Create platodoom/image_prompt_compiler.py\n(Linter, Backends Probe, Auto-Ratio Resolver, Multimodal Compiler + 0o700 Staging + 1-Retry Repair)"]
    P2A["Phase 2A (PAR): Sync RUNTIME_BUNDLE_MANIFEST\nin platodoom/bundle.py & bin/platodoom.mjs"]
    P2B["Phase 2B (PAR): Update platodoom/films.py Backend\n(FILMS_MODES_REGISTRY, FilmsLocalServer.__init__,\n/status, /boot, /lint-prompt, /compile-prompt, /jobs)"]
    P3["Phase 3 (SEQ): Update platodoom/films.py UI\n(#imageStudioView CSS, HTML, JS Controller:\nComfyUI pill, Weights, Compiled/Raw, Lint+Fix Tags,\nAuto ratio, Native 0 + unclamped 4+ refs, KV Cache, Gallery)"]
    P4["Phase 4 (SEQ): Static & Syntax Gate\n(node --check embedded JS + cold-import <=500ms check\n+ bundle manifest parity check)"]
    P5A["Phase 5A (PAR): Create & Run Unit/API Suite\ntests/test_fs040_part2_prompt_compiler_api_and_ui.py"]
    P5B["Phase 5B (PAR): Re-Run Regression Suites\ntest_fs037_part2, test_fs034, test_fs040_part1,\ntest_fs037_part1"]
    P6["Phase 6 (SEQ): Live Playwright Verification\n(Real local FilmsLocalServer + Fake GCS + Mock Compiler,\n0 JS console errors, verify all UI flows & other tabs,\nclose browser, stop server, verify zero .playwright-mcp/ untracked)"]
    P7["Phase 7 (SEQ): Final Cleanliness Check & Handoff\n(git status, full pytest pass, commit on branch)"]

    P1 --> P2A
    P1 --> P2B
    P2B --> P3
    P2A --> P4
    P3 --> P4
    P4 --> P5A
    P4 --> P5B
    P5A --> P6
    P5B --> P6
    P6 --> P7
```

### 6.3 Phase-by-Phase Execution Checklist & Measurable Exit Gates (`{correct required outputs}`)

1. **Phase 1 (Sequential — Foundation):** Create `platodoom/image_prompt_compiler.py` implementing all constants, system prompts, JSON schema, linter, backend probe, canvas resolver, reference downscaler, `agy-local` (`Popen` + `killpg`) + `gemini` multimodal callers, 9-rule post-compile validator, and bounded 1-retry repair loop.
   - *Exit Gate:* Cold import in fresh Python subprocess completes in `< 100 ms` with zero `PIL`, `numpy`, `torch`, `google`, `selenium` in `sys.modules`; `lint_qwen_image_prompt` executes in `< 5 ms`.
2. **Phase 2 (Parallelizable Pair — Packaging & Server Routes):**
   - **2A:** Add `"platodoom/image_prompt_compiler.py",` to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs` at identical positions.
   - **2B:** Update `FILMS_MODES_REGISTRY["image"]`, `FilmsLocalServer.__init__`, `GET /api/image-studio/status`, `POST /api/image-studio/session/boot`, `POST /api/image-studio/lint-prompt`, `POST /api/image-studio/compile-prompt`, and `POST /api/image-studio/jobs` in `platodoom/films.py`.
3. **Phase 3 (Sequential — UI & JS Controller):** Update `#imageStudioView` CSS, HTML, and JS in `platodoom/films.py` preserving all 35 FS-037 DOM IDs and avoiding all FS-034 banned markup strings.
4. **Phase 4 (Sequential — Fast Structural Gate):**
   - Extract single `<script>` from `_render_studio_html("tok", 8765)` and pass `node --check`.
   - Confirm `platodoom films image --no-open --json` cold boot `<= 500 ms` and `heavy loaded == []`.
5. **Phase 5 (Parallelizable Verification Suites):**
   - **5A (`tests/test_fs040_part2_prompt_compiler_api_and_ui.py`):** Must verify every single item:
     - Cold import hygiene & `<= 5 ms` linter benchmark across all 5 warning codes (`SPACED_IMAGE_TAG` + 1-click `suggested_prompt`, `OUT_OF_RANGE_IMAGE_TAG`, `UNREFERENCED_MULTI_REF_SLOTS`, `SINGLE_EDIT_EXPLICIT_TAG`, `RATIO_OR_RES_IN_PROMPT` including quote-awareness).
     - T2I (`N == 0`), Single-Edit (`N == 1`, no `<image1>`, `\n` collapsed), Multi-Ref (`N = 2..10`, zero-space `<image1>..<imageN>`), `wh_ratio`/`ratio_follow` mutual exclusivity, custom `wh_ratio` resolution, bounded 1-retry repair (succeeding on retry 1, failing fast with `502 INVALID_COMPILED_PROMPT` when still broken), `503 AGY_UNAVAILABLE`, `503 GEMINI_NOT_CONFIGURED`, `504 PROMPT_COMPILE_TIMEOUT`, RGBA post-compile wrapper idempotency, reference downscaling `> 1,048,576` px preserving aspect ratio & alpha, and `0` leaked files in `0o700` temp dir on both success and failure.
     - Direct multimodal `gemini` path verifying inline image parts (`Part.from_bytes` / REST `inlineData`) are actually sent for `N >= 1` edits.
     - Loopback HTTP API tests: CSRF & cookie guards (`403`) on `/lint-prompt` & `/compile-prompt`; `/status` `compiler_backends` + ComfyUI session fields; `/session/boot` `precision` (`bf16`/`int8_convrot`/`auto` + `400` invalid); `/jobs` `auto_compile=True` (success + fail-fast zero-GCS-write on compiler failure), `aspect_ratio_spec="auto"` resolution (`ratio_follow`, preset `wh_ratio`, custom `wh_ratio`, explicit operator lock winning), `condition_resolution=0`, `4..10` refs at `condition_resolution=2048`, `kv_cache_device="off"` + `use_kv_cache=False`, and historical FS-037 `job.json` read/render compatibility.
     - Embedded JS behavioral checks via `node -e` verifying `parseImgConditionResolution("0") === 0`, `lintImgPromptClient` parity, and `formatImgSessionLabel` ComfyUI output.
   - **5B (Existing Regression Suites):** Re-run:
     - `pytest tests/test_fs040_part2_prompt_compiler_api_and_ui.py tests/test_fs037_part2_films_api_and_ui.py tests/test_fs034_studio_declutter_and_previews.py tests/test_fs040_part1_comfyui_worker_and_store.py tests/test_fs037_part1_image_studio_engine.py`
6. **Phase 6 (Sequential — Live Local Playwright Runtime Verification):**
   - Boot a real `FilmsLocalServer(port=0, gcs_store=fake_gcs, agy_runner_fn=mock_agy)` seeded with 4+ Reference Library images, a historical FS-037 job, and toggleable offline/live ComfyUI `active.json` (`backend="comfyui"`, `precision="bf16"`, `gpu_name="NVIDIA L4"`, `gpu_vram_gb=22.03`).
   - Using scoped `playwright` MCP tools, open `launch_url` (`/?workspace=image`), assert `0` JS console errors / uncaught page errors, and live-verify:
     1. Default **`Compiled (Qwen 2.1)`** mode active + toggling to **`Raw / Verbatim`** and back.
     2. Attaching 2 refs, typing `Place <image 1> beside <image 2> in 16:9`, observing live `#imgLintBar` warnings, clicking **`Fix Tags`** (`#imgFixTagsBtn`) -> `<image1>` & `<image2>` rewritten and `SPACED_IMAGE_TAG` cleared; typing `<image5>` -> `OUT_OF_RANGE_IMAGE_TAG` error banner rendered.
     3. Clicking **`Compile Prompt`** -> editable `#imgCompiledPromptInput` preview + `#imgCompiledRatioChip` + `Auto (Compiler Recommended)` resolving target dims -> editing compiled text -> clicking **`Run Edit`** -> job persisted to GCS with compiled metadata.
     4. Attaching 4 refs -> opening `#imgAdvancedDrawer` -> confirming `Native (0 — No Upscale)` and `2048 px` are NOT disabled -> selecting `0`, `KV Cache Device = cpu`, `KV Cache Precision = int8` -> submitting job -> verifying `condition_resolution === 0`, `kv_cache_device === "cpu"`, `kv_cache_dtype === "int8"` in GCS `job.json`.
     5. Verifying live `ComfyUI · BF16 · NVIDIA L4 (22 GiB)` status pill (online) and `Weights` boot selector (offline).
     6. Verifying Output Gallery collapsible Raw/Compiled prompt toggle on compiled job AND clean rendering of historical FS-037 job.
     7. Switching to **Reference Library** and **Channels Studio** tabs -> verifying zero console errors and zero layout regressions.
   - Close Playwright browser cleanly, stop temporary server, and ensure NO `.playwright-mcp/` directory or temp logs remain in the worktree (`git status` clean).
7. **Phase 7 (Sequential — Final Gate & Commit):** Run full targeted `pytest` suite one final time after cleanup, verify `git diff --stat` touches ONLY the 5 in-scope Part 2 files, and commit cleanly on the run branch.

