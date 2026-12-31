# Codebase & Dataflow Map — FS-050 Part 1 of 7 (`codebase-mapper`)

**Run ID:** `20261231T163307-813-2aie`  
**Branch:** `agent/codebase-mapper-20261231T163307-813-2aie`  
**Authoritative Spec:** `functional_specification_050.md` (**Part 1 of 7 Scope Override** per Blackboard `seq=#1`)  
**Domain Taxonomy:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

---

## 1. Part 1 Scope & Strict Partition Boundaries

### 1.1 In Scope for Part 1 of 7
Per Blackboard `seq=#1`, Part 1 delivers the foundational prompt, provider, async job, config, and packaging layer covering **`functional_specification_050.md` §3.1, §3.6.1, §3.6.2 (Registry/Probes/Wire-Mapping/Extraction/CLIs), §3.6.3 (Config/Async Jobs), B-01, B-02, B-06, B-07, B-08 (foundation), EC-01..EC-08, EC-18 ONLY**:

1. **Externalized 12-Prompt Markdown Architecture & Dynamic Loader (§3.1, B-02, EC-02):**
   - Extract the 5 inline LLM model-compiler prompts (read-only audit of `episode_compiler.py`, `image_prompt_compiler.py`, `character_swap.py`) into 5 new raw UTF-8 `.md` files in `platodoom/films_prompts/` satisfying all 4 universal prompt authoring invariants, completing the 12-prompt directory alongside the 7 existing Director `.md` prompts.
   - Implement a pure-stdlib dynamic prompt loader (`platodoom/films_prompts_loader.py`) resolving `PLATODOOM_RUNTIME_ROOT` / package root and failing fast with `PROMPT_FILE_MISSING` on missing, unreadable, or empty files (zero inline fallbacks).
2. **Universal Provider-Agnostic LLM Registry, 3-Tier Thinking Controls & Execution Engine (§3.6.1, §3.6.2, B-06, B-07, EC-01, EC-03..EC-08, EC-18):**
   - Implement `platodoom/llm_providers.py` providing Lane 1 HTTP APIs (Hugging Face Inference Router, Generic OpenAI-Compatible with quick-fill presets, Direct Anthropic, Direct Gemini), Lane 2 Local Headless CLIs (`agy`, `claude`, `codex`, `gemini`), runtime `"auto"` resolution, cached (`<= 300 s` TTL) 3-tier thinking capability probing, strict wire-mapping, 5-precedence reasoning extraction + opaque multi-turn signature passthrough, HTTP `200` in-body/SSE error & `COMPLETION_TRUNCATED_LENGTH` inspection, bounded `<= 10 s` TCP/TLS connect + unbounded read with active cancellation, `0o600` credential persistence, and full secret scrubbing.
   - Provide clean drop-in caller contracts ready for Parts 2, 3, 4, 6, and 7.
3. **Zero Arbitrary Compile Timeouts & Cancellable Async Job Engine (§3.6.3 [Config/Async Jobs], B-08 [foundation], EC-18):**
   - Implement `platodoom/compile_jobs.py` providing background cancellable local compilation jobs (`compile_job_id`, states `queued | compiling | repairing | completed | failed | cancelled`, streaming/polling event buffer, `CancellationToken` hooking immediate HTTP socket teardown + POSIX process-group cleanup `SIGTERM` → `<= 3 s` → `SIGKILL` → `<= 2 s` reap with `0` orphans and immediate `0o700` scratch cleanup).
4. **Fresh Workspace Config Defaults & 3-Manifest Packaging Sync (§3.1, B-01, EC-01, EC-02):**
   - Remove `"!platodoom/films_prompts/**"` from `package.json`, synchronize `RUNTIME_BUNDLE_MANIFEST` 1:1 across `platodoom/bundle.py` and `bin/platodoom.mjs` with all 12 `.md` prompts + new Part 1 modules, and unify fresh config defaults (`compiler_backend: "auto"` with zero `default_compiler_backend` drift on `character-swap`, `colab.max_concurrent_sessions: 1`, omit `batch.compile_timeout_sec`) across `platodoom/config.py`, `bin/platodoom.mjs`, and `src/index.mjs`.

### 1.2 Strictly Deferred to Parts 2..7 (DO NOT EDIT in Part 1)
Per Blackboard `seq=#1`, Part 1 MUST NOT modify any of:
`LANGUAGE.md`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_prompt_compiler.py`, `platodoom/image_studio.py`, `platodoom/character_swap.py`, `platodoom/batch_queue.py`, `platodoom/dialogue_assembler.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`.

*(Note: `films context` / `films message` CLI fast-pathing at the top of `bin/platodoom.mjs` and `platodoom/cli.py` belongs to the Production Room part, as `platodoom/cli.py` is deferred.)*

---

## 2. Current Project Shape, Entry Points & Verified Runtime Grounding

### 2.1 Directory Structure & Active Entry Points
```text
platodoom-cli/
├── package.json                  # npm package manifest (v1.7.0, bin -> ./bin/platodoom.mjs, exports -> ./src/index.mjs)
├── requirements.txt              # Python deps (selenium, PyYAML, pydantic, httpx, google-genai, Pillow, numpy, scipy, GCS, PyJWT, cryptography)
├── bin/platodoom.mjs             # CLI launcher: RUNTIME_BUNDLE_MANIFEST (184), digest sync, workspace .platodoom/ bootstrap + fresh config.json, spawns python3 -m platodoom.cli
├── src/index.mjs                 # Node ESM SDK: resolvePlatoConfig(), savePlatoConfig(), runPlatoCli()
├── scripts/postinstall.mjs       # npm postinstall: creates ~/.platodoom/venv with requirements.txt
├── platodoom/
│   ├── __init__.py               # Package v1.7.0 + _LAZY_EXPORT_MAP (130+ lazy exports, pure stdlib)
│   ├── cli.py                    # Global CLI entrypoint (deferred)
│   ├── config.py                 # 5-level hierarchical config, DEFAULT_USER_CONFIG_SCHEMA, _FORBIDDEN_PROJECT_SECRET_KEYS, atomic_write_json (0o600)
│   ├── bundle.py                 # Hermetic runtime bundler: RUNTIME_BUNDLE_MANIFEST (184), compute_bundle_digest(), bootstrap_directory_platodoom_runtime()
│   ├── security.py               # Secret redaction (redact_secrets_strict, sanitize_record_for_display, canary patterns)
│   ├── onboarding.py             # First-run onboarding & auth.hf_token status/persistence
│   ├── films_prompts/            # Externalized system prompts (currently 7 Director .md + README.md; missing 5 compiler .md)
│   │   ├── README.md
│   │   ├── 00_scene_marker.md
│   │   ├── 01_screenwriter.md
│   │   ├── 02_entity_finder.md
│   │   ├── 04_shot_director.md
│   │   ├── 05a_subject_visual_brief.md
│   │   ├── 05b_setting_visual_brief.md
│   │   └── 05c_asset_visual_brief.md
│   ├── episode_compiler.py       # [READ-ONLY in Part 1] MINIMAX_H3_REF2VA_SYSTEM_PROMPT + agy/qwen/gemini compile paths
│   ├── image_prompt_compiler.py  # [READ-ONLY in Part 1] QWEN_IMAGE_2_1_{T2I,EDIT}_SYSTEM_PROMPT + agy/gemini multimodal paths
│   ├── character_swap.py         # [READ-ONLY in Part 1] CHARACTER_SWAP_{TRUE_REPLACE,REFINER}_SYSTEM_PROMPT + agy/qwen/gemini swap paths
│   ├── gemini_compiler.py        # [READ-ONLY in Part 1] Direct Gemini SDK/REST structured JSON compiler for website
│   ├── person_ortho.py           # [READ-ONLY] Separate non-LLM deterministic builder (build_person_ortho_prompts) + FatalGeminiAuthOrBillingError
│   ├── channels.py               # [READ-ONLY in Part 1] Channel preferences, Ref2VA validator, VALID_COMPILER_BACKENDS
│   ├── films.py                  # [READ-ONLY in Part 1] 35,096-line Studio server; resolve_hf_token/save_hf_token, resolve_gemini_api_key/save_gemini_api_key
│   ├── web_api.py                # [READ-ONLY in Part 1] Website HTTP backend
│   ├── batch_orchestrator.py     # [READ-ONLY in Part 1] GCS FIFO batch orchestrator
│   ├── afk/process_groups.py     # [READ-ONLY] Reference POSIX process-group termination pattern
│   └── rsi/agy_runner.py         # [READ-ONLY] Reference headless agy runner pattern
├── curation/
│   ├── api_client.py             # [READ-ONLY in Part 1] _open_http_request, VLLMMultiLoRAClient/ColabClient
│   └── colab_server.py           # [READ-ONLY in Part 1] Colab Supervisor /v1/models & _extract_caller_thinking_flag
├── docs/
│   ├── qwen_image_2_1_prompt_syntax_research.md
│   └── voice_cloning_and_minimax_h3_research.md
└── tests/                        # Unit & integration test suite (10 files assert len(RUNTIME_BUNDLE_MANIFEST) == 184; 1 asserts compile_timeout_sec == 45.0)
```

### 2.2 Verified Host & Python Runtime Measurements (First-Principles Grounding)
Direct empirical probes on this workstation established critical physical constraints:
1. **Python Dependency Reality (Pure-Stdlib Requirement):**
   - System `python3` and `~/.platodoom/venv/bin/python3` (`python3.14` symlink) have **none** of `httpx`, `urllib3`, `requests`, `google.genai`, `yaml`, or `pydantic` installed (only `/opt/anaconda3/bin/python` 3.12.7 has them).
   - Existing cold-import tests (`test_fs047_part1_compiler_acoustics_and_dialogue_guards.py:1296-1313`) enforce zero eager third-party imports (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, `google`) and `<= 500 ms` cold import budget.
   - **Design Consequence:** `platodoom/films_prompts_loader.py`, `platodoom/llm_providers.py`, and `platodoom/compile_jobs.py` MUST use **100% Python standard library** at import and runtime (`http.client`, `ssl`, `socket`, `urllib.parse`, `urllib.request`, `subprocess`, `signal`, `threading`, `tempfile`, `json`, `re`, `os`, `pathlib`, `time`, `base64`, `hashlib`, `secrets`).
   - **HTTP Transport & Unbounded-Read + Active-Cancel Mechanics:** Using stdlib `http.client.HTTPSConnection` / `HTTPConnection` (instead of `urllib.request.urlopen` which conflates connect and read timeouts) allows:
     1. Bounded TCP/TLS connect (`timeout=10.0` during `conn.connect()`),
     2. Truly unbounded read/stream (`conn.sock.settimeout(None)` immediately after connect for LLM generation; bounded `5.0–10.0 s` for capability probes),
     3. Immediate cancellation by calling `sock.shutdown(socket.SHUT_RDWR)` + `conn.close()` from `CancellationToken.cancel()`, and
     4. Line-by-line SSE streaming (`resp.readline()`) + full non-streaming body reading with HTTP `200` in-body/SSE error inspection — with an injectable transport hook for deterministic testing.
2. **Live Installed CLIs & Exact `agy` CLI Surface:**
   - Verified on `PATH`: `agy` (`/Users/diesel/.local/bin/agy`), `node` (`/opt/homebrew/bin/node`), `npm` (`/opt/homebrew/bin/npm`). Not installed on this host: `claude`, `codex`, `gemini` (all `None`).
   - Verified `agy models` live stdout format: leading status line `Fetching available models...` followed by tab-separated `<slug>\t<Display Name>` lines:
     - Effort-suffixed slugs: `gemini-4-neon-{low,medium,high,xhigh}`, `gemini-4-carbon-{low,medium,high}`, `gemini-helium-{low,medium,high,xhigh}`, `gemini-4-hydrogen-{low,medium,high,xhigh}`, `claude-opus-5-5-{low,medium,high}`, `claude-sonnet-5-5-{low,medium,high}`
     - Non-suffixed slugs: `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`
   - Verified `agy --help` flags: `--model`, `--effort (none|low|medium|high|xhigh|max)`, `--print-timeout 0s`, `--json-schema`, `--output-format (text|json|stream-json)`, `--disable-slash-commands`, `--add-dir`, `--print` / `-p`.
3. **Host RAM Ceiling (`8.0 GiB`):** Cold `agy --version` alone uses `138.9 MiB` RSS; live CLI agents allocate `250–450 MiB`. Lane 2 CLI concurrency defaults to `<= 2` (hard max `<= 3`), Lane 1 HTTP APIs to `<= 4`.

---

## 3. End-to-End Current Dataflow & Storage

### 3.1 Packaging & Runtime Bootstrap Dataflow (3-Manifest Parity & Drift)
Currently, runtime packaging flows through 3 files that are out of sync regarding `platodoom/films_prompts/`:
1. **`package.json` (L15-38):** `"files"` includes `"platodoom/"` (L18) but **explicitly excludes `"!platodoom/films_prompts/**"` (L37)**, preventing all 12 prompts from shipping via `npm pack`.
2. **`bin/platodoom.mjs` (L15-201):** Declares `const RUNTIME_BUNDLE_MANIFEST = [...]` with **184 entries** (`0` entries under `platodoom/films_prompts/`). On every CLI launch, `computeSourceDigest()` hashes all 184 files in exact order (`${rel}:${buf.length}\0` + bytes → SHA-256 hex `[:16]`), copies changed files into `<workspace>/.platodoom/runtime/`, writes `VERSION`, sets `PLATODOOM_RUNTIME_ROOT`, and creates `<workspace>/.platodoom/config.json` (`0o600`) if absent.
3. **`platodoom/bundle.py` (L29-215):** Declares `RUNTIME_BUNDLE_MANIFEST: Tuple[str, ...]` with the exact same **184 entries** (verified identical to `bin/platodoom.mjs`), computes the identical 16-char SHA-256 digest via `compute_bundle_digest()`, and writes `dict(DEFAULT_USER_CONFIG_SCHEMA)` (`0o600`) when creating fresh workspace configs in `bootstrap_directory_platodoom_runtime()` (L463).

### 3.2 5-Level Config, Fresh Defaults & Credential Storage Dataflow (`platodoom/config.py`)
`resolve_platodoom_config()` merges 5 priority levels:
1. CLI overrides → 2. Env vars → 3. `<workspace_root>/.platodoom.json` (project config) → 4. `~/.platodoom/config.json` (`0o600`) → 5. `DEFAULT_USER_CONFIG_SCHEMA`.

#### Verified Config Default Drifts & Latent Bugs (B-01, B-08)
| File & Line | Current Value | Required Part 1 Value |
|---|---|---|
| `platodoom/config.py:61` | `"colab": { "max_concurrent_sessions": 3 }` | `1` |
| `bin/platodoom.mjs:309` | `colab: { max_concurrent_sessions: 3 }` | `1` |
| `src/index.mjs:70` | `colab: { max_concurrent_sessions: 3 }` | `1` |
| `platodoom/config.py:118` | `films.channels.knightcore.compiler_backend: "agy-local"` | `"auto"` |
| `bin/platodoom.mjs:374` | `films.channels.knightcore.compiler_backend: "agy-local"` | `"auto"` |
| `platodoom/config.py:133` | `films.channels["character-swap"].compiler_backend: "agy-local"` | `"auto"` |
| `bin/platodoom.mjs:387` | `films.channels["character-swap"].default_compiler_backend: "agy-local"` *(KEY DRIFT!)* | `compiler_backend: "auto"` (drop `default_compiler_backend` from fresh config emit) |
| `platodoom/config.py:158` | `batch.compile_timeout_sec: 45.0` | Omit key completely |
| `platodoom/config.py:939` | `("PLATODOOM_BATCH_COMPILE_TIMEOUT_SEC", "compile_timeout_sec", float)` | Remove env timeout binding |
| `bin/platodoom.mjs:332` | `batch.compile_timeout_sec: 45.0` | Omit key completely |
| `platodoom/config.py:597-598` | In `get_user_config_value()`: `if canonical_key == "colab.launch_mode": coerced = normalize_colab_launch_mode(coerced)` *(latent `UnboundLocalError`!)* | Remove dead copy-paste lines (`coerced` is undefined in getter) |

#### Existing `0o600` Secret Storage & Security Gaps to Harden
- **Hugging Face Token (`auth.hf_token`):**
  - Stored in `~/.platodoom/config.json` at `auth.hf_token` (`0o600` via `save_user_config` / `atomic_write_json`).
  - Resolved in `config.py:969-978`, `films.py:463-490`, and `onboarding.py:175-184` in order: `PLATODOOM_HF_TOKEN` → `HF_TOKEN` → `HUGGING_FACE_HUB_TOKEN` → `config.auth.hf_token` (plus legacy `config.films.hf_token`).
  - **Reuse Rule:** `platodoom/llm_providers.py` MUST reuse this exact `auth.hf_token` slot for Hugging Face Inference Router (`https://router.huggingface.co/v1`), never inventing a duplicate HF token key.
- **Gemini API Key (`films.gemini_api_key`):**
  - Stored in `~/.platodoom/config.json` at `films.gemini_api_key` (`0o600`).
  - Resolved in `films.py:390-419` and `gemini_compiler.py:85-110`: `PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `config.films.gemini_api_key`.
  - **Reuse Rule:** `platodoom/llm_providers.py` MUST reuse `films.gemini_api_key` for Direct Google Gemini.
- **New Provider Credentials & Project-Config Secret Stripping Gap:**
  - Additional Lane 1 API keys (Anthropic, OpenAI, OpenRouter, xAI, Custom OpenAI-compat endpoint keys) belong strictly in `~/.platodoom/config.json` (`0o600`, e.g., under `auth` / `llm_providers.providers.<id>.api_key`).
  - **Critical Security Finding in `platodoom/config.py:694-735`:** `load_project_config()` and `init_project_config()` currently strip `_FORBIDDEN_PROJECT_SECRET_KEYS` only at top level and 1 level of nested dicts! Deeply nested secrets (e.g. `{"llm_providers": {"providers": {"openai": {"api_key": "sk-..."}}}}` at depth 3) would bypass stripping unless `_strip_forbidden_secret_keys_recursive()` is used AND `_FORBIDDEN_PROJECT_SECRET_KEYS` adds new provider secret keys (`anthropic_api_key`, `openai_api_key`, `openrouter_api_key`, `xai_api_key`, `custom_api_key`, `llm_api_key`, `provider_api_key`).
  - **Critical Secret Scrubber Gap in `platodoom/security.py:206-219, 431-445, 572-596`:** `_INLINE_TOKEN_PATTERNS` and `_UNREDACTED_SECRET_CANARY_PATTERNS` already cover `hf_`, `sk-`, `sk-ant-`, `AIza`, `ya29.`, `Bearer `, etc., but **lack `xai-`** (`\bxai-[A-Za-z0-9_-]{16,}`) and explicit `sk-or-` group prefix, and `DISPLAY_SECRET_FIELD_NAMES` lacks `openrouter_api_key`, `xai_api_key`, `custom_api_key`.

### 3.3 Audit of the 12 Externalized Prompts (7 Existing + 5 to Extract)
All 7 Director prompts already reside in `platodoom/films_prompts/` (`00_scene_marker.md` through `05c_asset_visual_brief.md`) as raw UTF-8 Markdown (zero YAML frontmatter, zero commentary) obeying all 4 universal prompt authoring invariants (`README.md:5-12`). Verified `0` inline LLM system prompts exist in `notebooks/*.ipynb`, and `platodoom/person_ortho.py:build_person_ortho_prompts()` (L229) is confirmed as a separate deterministic non-LLM builder.

The 5 inline LLM system prompts audited READ-ONLY for extraction into `platodoom/films_prompts/`:

| Target `.md` File | Read-Only Source Location & Constant | Required Output JSON Contract | Audit Findings for 4 Universal Authoring Invariants & Spec 050 Alignment |
|---|---|---|---|
| `platodoom/films_prompts/minimax_h3_ref2va.md` | `platodoom/episode_compiler.py:151-199` (`MINIMAX_H3_REF2VA_SYSTEM_PROMPT`; alias `REF2VA_PROMPT_REFINER_SYSTEM_PROMPT` at L201) | 7 keys matching `_CLIP_ITEM_SCHEMA` (`L203-233`): `subject_definitions` (`string[]`), `summary` (`string`), `retention_analysis` (`string[]`), `style_opening` (`string`), `detailed_description` (`string`), `overall_soundscape` (`string`), `non_diegetic_music` (`string`) | Already pure native audio (zero `<Audio N>`), includes two-bucket World-Delta fidelity (`ALREADY VISIBLE ON ATTACHED REFERENCE` vs `OCCURS IN THIS SHOT`), `<Picture 1..K>` / `<Subject 1..S>` bijection, pinned keyframes (`start_frame`/`middle_frame`/`end_frame`), locked retention markers, 6-key `SPEAKER VOICE PROFILES` + momentary `delivery`, and exact §3.4.2 off-screen syntax (`says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.`). **Polish on extract:** remove `"such as (S1,S2)"` example phrasing (state compound comma-separated speaker ID syntax affirmatively without `"such as"`), replace `"anatomy, attire"` with species-neutral `"form, markings, coverings"` so non-humanoid subjects stay 100% neutral. |
| `platodoom/films_prompts/qwen_image_2_1_t2i.md` | `platodoom/image_prompt_compiler.py:73-88` (`QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT`) | 3 keys matching `QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA` (`L62-71`): `rewritten_prompt` (`string`), `wh_ratio` (`"1:1"\|"4:3"\|"3:4"\|"3:2"\|"2:3"\|"16:9"\|"9:16"\|"W:H"\|""`), `ratio_follow` (`""`) | Matches `docs/qwen_image_2_1_prompt_syntax_research.md` Mode A & §3.3.1: declarative 3rd-person present-tense English observer voice, single continuous paragraph (multi-paragraph strictly for multi-panel layouts), medium/style/subject/backdrop opening, spatial organization, concrete craft (modified colors, materials, small counts as words, life-stage cues, generic object classes), straight double quotes `"..."` for literal text, explicit lighting + closing composition sentence, canvas sizing strictly in `wh_ratio` (`ratio_follow: ""`, zero `<imageK>` tags or ratio/res text in prose). Already affirmative & example-free. |
| `platodoom/films_prompts/qwen_image_2_1_edit.md` | `platodoom/image_prompt_compiler.py:90-108` (`QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT`) | 3 keys matching `QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA` (`L62-71`): `rewritten_prompt` (`string`, single-line), `wh_ratio` (`string`), `ratio_follow` (`"<image1>".."<imageN>"` or `""`; mutually exclusive with `wh_ratio`) | Matches `docs/qwen_image_2_1_prompt_syntax_research.md` Modes B/C & §3.3.2 (Base-Anchored World-Delta editing directly from immutable `v0_base`): imperative action-verb single-line paragraph; Single-Image Edit (`N=1`) uses plain role nouns with zero `<image1>` in prose, concrete description of ONLY active deltas + concise abstract preservation clause, `ratio_follow: "<image1>"`; Multi-Image Edit (`N=2..10`) uses exact zero-space lowercase tags `<image1>..<imageN>` citing every slot with explicit per-slot roles (`<image1>` base anchor + `<image2>..<imageN>` equipped assets or fresh unified scene). **Polish on extract:** remove `"such as the image, the subject, the object, or the background"` (state plain role nouns without `"such as"` example list) and replace `"with no base canvas"` with affirmative phrasing (`"placing referenced subjects into a newly constructed scene"`). |
| `platodoom/films_prompts/character_swap_true_replace.md` | `platodoom/character_swap.py:868-872` (`CHARACTER_SWAP_TRUE_REPLACE_SYSTEM_PROMPT`) | 1 key matching `CHARACTER_SWAP_TRUE_REPLACE_JSON_SCHEMA` (`L874-881`): `prompt` (`string`) | Short 1–2 affirmative sentences replacing the targeted subject in `<Video 1>` with the reference subject from `<Picture 1>`, letting `<Picture 1>` define visual appearance. Already obeys all 4 invariants (zero examples, zero negatives, zero stopwatch, channel/species-neutral). |
| `platodoom/films_prompts/character_swap_refiner.md` | `platodoom/character_swap.py:883-891` (`CHARACTER_SWAP_REFINER_SYSTEM_PROMPT`) | 8 keys matching `CHARACTER_SWAP_COMPILE_JSON_SCHEMA` (`L893-916`): `lead_line`, `subject_1_def`, `subject_2_def`, `video_1_def`, `summary`, `detailed_description`, `overall_soundscape`, `non_diegetic_music` | 6-section `[video editing + reference generation]` prompt binding `<Video 1>` and `<Picture 1>`, `<Subject 1>` retention marker alignment (`fully_preserved`, etc.), `<Subject 2>` surrounding environment preservation, `<Video 1>` audio preservation (or silence when silent), affirmative concrete prose, zero `r34l1sm`. Already obeys all 4 invariants. |

### 3.4 Audit of Existing LLM Invocation Patterns Across Downstream Callers (Read-Only)
All 5 downstream callers currently duplicate subprocess/HTTP logic, hardcode timeouts/efforts, and exhibit the exact bugs cataloged in B-06, B-07, and B-08:

1. **`platodoom/episode_compiler.py` (Parts 2/4/6 consumer):**
   - **Call sites:** `compile_episode_prompts` (L4595-4650), `reroll_episode_clip` (L5260-5325), `compile_single_clip` (L6320-6365).
   - **Current backends:** `COMPILER_BACKENDS = ("agy-local", "qwen3.8-27b", "gemini")`.
   - **Inputs/Outputs:** Takes `(system_prompt, user_prompt, json_schema, env, config, optional runner/client hooks)` → returns `(parsed_dict, elapsed_ms)`.
   - **Verified Defects to Supersede in `llm_providers.py`:**
     - `DEFAULT_AGY_COMPILER_MODEL = "gemini-4-neon-medium"` + `DEFAULT_AGY_COMPILER_EFFORT = "medium"` (L146-147); `_invoke_headless_agy` (L554-568) emits BOTH effort-suffixed `--model` AND `--effort` when `PLATODOOM_AGY_COMPILER_EFFORT` is set → **live Exit `1` crash**.
     - `_compile_via_warm_qwen` (L4248-4260) hardcodes `ColabClient(..., timeout=40)` and `enable_thinking=False`.
     - Gemini branch clamps `timeout_sec=min(45.0, ...)`.
2. **`platodoom/image_prompt_compiler.py` (Parts 2/3/6 consumer):**
   - **Call sites:** `compile_qwen_image_prompt` (L1835-1905) calling `_invoke_agy_local_compiler` (L1090-1240) or `_invoke_gemini_multimodal_compiler` (L1300-1495).
   - **Multimodal Staging Contract:** Stages `1..10` references in an isolated `0o700` temp dir downscaled to `<= 1,048,576 px` (`IMAGE_MAX_PIXELS`). Passes `--add-dir <tmp_dir>` + staged file paths to local CLI (`agy-local`) OR inline `mime_type` + raw bytes (base64 `inlineData` / `image_url` data URIs / Anthropic `image` source blocks) to Lane 1 APIs.
   - **Verified Defects to Supersede in `llm_providers.py`:**
     - `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0` (L41), `--print-timeout <int>s` (L1142), `agy` suffix+effort collision (L1131-1146), hardcoded Gemini `temperature: 0.3` (L1281, L1381, L1412), and no vision-capability pre-flight check (`VISION_NOT_SUPPORTED` per EC-04).
3. **`platodoom/character_swap.py` (Parts 2/6 consumer):**
   - **Call sites:** `compile_character_swap_prompt` (L1315-1435) invoking `_invoke_headless_agy`, `invoke_gemini_structured_json`, or `ColabClient`.
   - **Verified Defects to Supersede in `llm_providers.py`:**
     - Hardcodes `PLATODOOM_SWAP_AGY_MODEL` fallback `"gemini-4-hydrogen-low"` (L1336), `PLATODOOM_SWAP_AGY_TIMEOUT_SEC = 75.0` (L1339), Gemini `min(45.0, ...)` (L1354), and `ColabClient(..., timeout=20, enable_thinking=False)` (L1408-1419).
4. **`platodoom/gemini_compiler.py` (Parts 6/7 consumer):**
   - **Call sites:** `invoke_gemini_structured_json` (L190-335), `_call_gemini_rest_fallback` (L152-187), `_extract_text_from_genai_response` (L128-149).
   - **Verified Defects to Supersede in `llm_providers.py`:**
     - `HARD_COMPILE_TIMEOUT_SEC = 45.0` (L59).
     - `_extract_text_from_genai_response` (L135-148) concatenates ALL `parts` with `text` **including `part.thought == True`**, corrupting JSON extraction on thinking Gemini models!
     - Hardcodes `"temperature": 0.4` (L164, L256, L283) even when thinking is active.
5. **`curation/api_client.py` & `curation/colab_server.py` (Warm Colab Supervisor wire contract, Parts 6/7):**
   - `curation/colab_server.py:7921-7974` (`GET /v1/models`) returns `{"object": "list", "data": [{ "id", "max_model_len", "max_output_tokens", "reasoning": bool, "vision": bool, "input_modalities": [...], ... }]}` (currently omits `"supports_enable_thinking"` — fixed in Part 6, so Tier 1 Colab Supervisor probe in `llm_providers.py` MUST inspect BOTH `"supports_enable_thinking"` and `"reasoning"`!).
   - `curation/colab_server.py:4924-4950` (`_extract_caller_thinking_flag`) reads `enable_thinking`, `chat_template_kwargs.enable_thinking`, `thinking`, and `reasoning_effort` (and will be expanded in Part 6 to cover `minimal`/`xhigh`/`max` and nested `reasoning` objects).
   - `curation/api_client.py:2967, 3032, 3079` hardcodes `timeout: int = 120` and `enable_thinking: bool = False`.
   - `platodoom/episode_compiler.py:320-355` (`probe_warm_qwen_endpoint`) wraps `scripts.provision_colab_serving.discover_warm_colab_endpoints` with `probe_timeout_sec <= 0.8 s` and `allow_leased_switch=False` — `llm_providers.py` can lazily call `discover_warm_colab_endpoints` when probing the Warm Colab Supervisor preset.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures)

| Module | Function / Symbol | Exact Signature & Contract | Reuse in Part 1 |
|---|---|---|---|
| `platodoom/config.py` | `DEFAULT_USER_CONFIG_SCHEMA` | `Dict[str, Any]` (L51-173) | Update fresh defaults in place; keep existing keys untouched for downstream compatibility |
| `platodoom/config.py` | `atomic_write_json` | `(target_path: Path \| str, data: Any, mode: Optional[int] = None) -> Path` (L214) | Atomic temp + `fchmod(0o600)` + `fsync` + `os.replace` for config & provider credential saves |
| `platodoom/config.py` | `load_user_config` / `save_user_config` | `load_user_config(config_path=None, env=None) -> Dict[str, Any]`; `save_user_config(config_data, config_path=None, env=None) -> Path` (L524, L551) | Persistence backend for `llm_providers.py` credentials (`auth.hf_token`, `films.gemini_api_key`, new provider API keys) |
| `platodoom/config.py` | `resolve_platodoom_home` / `resolve_user_config_path` | `(env: Optional[Mapping[str, str]] = None) -> Path` (L322, L378) | Canonical `~/.platodoom` / `PLATODOOM_CONFIG_DIR` / `PLATODOOM_HOME` resolution |
| `platodoom/config.py` | `load_project_config` / `init_project_config` | `(cwd=None) -> Dict[str, Any]` / `(workspace_dir, overrides=None) -> Path` (L687, L714) | Upgrade to recursive `_FORBIDDEN_PROJECT_SECRET_KEYS` stripping |
| `platodoom/bundle.py` | `RUNTIME_BUNDLE_MANIFEST` / `compute_bundle_digest` / `resolve_runtime_source_root` | `Tuple[str, ...]` / `(source_root=None) -> str` / `(explicit_source_root=None) -> Path` (L29, L256, L283) | 3-manifest parity & runtime root resolution convention |
| `platodoom/security.py` | `redact_secrets_strict` / `sanitize_record_for_display` / `assert_no_unredacted_secrets` | `redact_secrets_strict(text, *, extra_literals=None, ...) -> Tuple[str, int]`; `sanitize_record_for_display(record) -> Dict[str, Any]` (L612, L791, L1006) | Extend with `xai-`, `sk-or-`, and provider key field names; reuse directly inside `llm_providers.py` and `compile_jobs.py` |
| `platodoom/afk/process_groups.py` | `is_process_group_alive`, `send_signal_to_group`, `teardown_process_group` | Reference POSIX PGID teardown handling macOS `EPERM` on zombie session leaders (L44-293) | Replicate pure-stdlib PGID cleanup logic (`SIGTERM` → `<= 3 s` → `SIGKILL` → `<= 2 s` reap) in `compile_jobs.py`/`llm_providers.py` WITHOUT importing `platodoom.afk.state` |
| `platodoom/person_ortho.py` | `FatalGeminiAuthOrBillingError`, `_classify_gemini_fatal_error` | Fatal 401/402/403 classification semantics (L46, L380) | Match fail-fast (`0` retries) auth/billing error semantics across all providers |

---

## 5. Required Part 1 Additions, Code Edits & Caller Integration Map

### 5.1 New Files to Create in Part 1
1. **5 Extracted Externalized Markdown Prompts (`platodoom/films_prompts/`):**
   - `platodoom/films_prompts/minimax_h3_ref2va.md`
   - `platodoom/films_prompts/qwen_image_2_1_t2i.md`
   - `platodoom/films_prompts/qwen_image_2_1_edit.md`
   - `platodoom/films_prompts/character_swap_true_replace.md`
   - `platodoom/films_prompts/character_swap_refiner.md`
   - All 5 MUST be raw UTF-8 Markdown (zero YAML frontmatter, zero commentary) obeying all 4 universal prompt authoring invariants (zero examples, strictly affirmative phrasing, zero stopwatch guessing, channel-agnostic & species-/appearance-neutral).

2. **`platodoom/films_prompts_loader.py` (New Pure-Stdlib Module):**
   - Exports `CANONICAL_DIRECTOR_PROMPTS` (7 filenames), `CANONICAL_COMPILER_PROMPTS` (5 filenames), `CANONICAL_FILMS_PROMPTS` (all 12 filenames), `PromptFileMissingError` (error code `PROMPT_FILE_MISSING`, HTTP `500`/`503`, attributes `code`, `filename`, `resolved_path`), `resolve_films_prompts_dir(runtime_root=None, env=None) -> Path`, `load_films_prompt(filename, *, runtime_root=None, env=None) -> str`, and `verify_all_films_prompts_present(runtime_root=None, env=None) -> Dict[str, Any]`.
   - Resolves `PLATODOOM_RUNTIME_ROOT` → package root (`Path(__file__).resolve().parent.parent / "platodoom" / "films_prompts"`). Rejects path traversal (`..`, `/`, `\`), reads UTF-8 from disk on demand (never caching stale deleted files or falling back to inline strings), and raises `PromptFileMissingError("PROMPT_FILE_MISSING", ...)` naming both `filename` and `resolved_path` if missing, unreadable, or empty/whitespace-only.

3. **`platodoom/llm_providers.py` (New Pure-Stdlib Module — Core Universal LLM Registry & 3-Tier Thinking Engine):**
   - **Errors (`LLMProviderError` base with `.code`, `.status_code`, `.details`, redacted messages):**
     - `NO_LLM_COMPILER_CONFIGURED` (`503`)
     - `HF_ROUTER_MODEL_UNROUTABLE` (`422` / `502`)
     - `HF_ROUTER_PROVIDER_UNAVAILABLE` (`422` / `503`)
     - `VISION_NOT_SUPPORTED` (`400` / `422`)
     - `TOOL_CALLING_UNSUPPORTED_BY_MODEL` (`400` / `422`)
     - `UNSUPPORTED_THINKING_EFFORT` (`400`)
     - `THINKING_PARAM_REJECTED_BY_PROVIDER` (`400` / `422`)
     - `COMPLETION_TRUNCATED_LENGTH` (`502`)
     - `PROVIDER_AUTH_ERROR` (`401`/`402`/`403`, `0` retries)
     - `LLM_REQUEST_CANCELLED` (`499`)
     - `PROVIDER_UPSTREAM_ERROR` (`502`/`503`)
   - **Provider Registry & Lane 1 Presets:**
     - Lane 1 HTTP APIs: `hf-router` (`https://router.huggingface.co/v1`, default model `Qwen/Qwen4-35B-A3B` at `"high"` effort, reuses `auth.hf_token`), `openai-compat` (arbitrary `base_url`, optional `api_key`, arbitrary `model_id`, quick-fill presets: `openrouter` `https://openrouter.ai/api/v1`, `openai` `https://api.openai.com/v1`, `xai` `https://api.x.ai/v1`, `ollama` `http://127.0.0.1:11434/v1`, `lmstudio` `http://127.0.0.1:1234/v1`, `llamacpp` `http://127.0.0.1:8080/v1`, `mlx` `http://127.0.0.1:8080/v1`, `colab-supervisor` warm discovery, `custom`), `anthropic` (`https://api.anthropic.com/v1/messages`), `gemini` (`https://generativelanguage.googleapis.com/v1beta/models`, reuses `films.gemini_api_key`).
     - Lane 2 Local Headless CLIs: `agy-local` (`agy`), `claude-cli` (`claude`), `codex-cli` (`codex`), `gemini-cli` (`gemini`), auto-discovered on `PATH` without failing when any subset is absent.
   - **Runtime `"auto"` Resolution (`resolve_auto_provider`):**
     1. Local `agy` executable on `PATH` → `agy-local`;
     2. Else if `HF_TOKEN` (`PLATODOOM_HF_TOKEN` / `HF_TOKEN` / `HUGGING_FACE_HUB_TOKEN` / `auth.hf_token`) is configured → `hf-router` with `Qwen/Qwen4-35B-A3B` at `"high"` effort;
     3. Else highest-priority configured Lane 1 API (`anthropic`, `gemini`, `openai-compat` with credentials/preset) or installed Lane 2 CLI (`claude-cli`, `codex-cli`, `gemini-cli`);
     4. Else fail fast with `NO_LLM_COMPILER_CONFIGURED` (`HTTP 503`).
   - **Canonical 3-Tier Thinking Capability Descriptor & Cache (`ttl <= 300 s`, refreshable):**
     - Normalized operator intent: `"default"` (`"Model Default"`), `"off"`, or effort tier in `("minimal", "low", "medium", "high", "xhigh", "max")`.
     - Descriptor fields: `provider_id`, `model_id`, `tier` (`1|2|3`), `supports_thinking` (`bool`), `control_kind` (`"none" | "toggle" | "effort" | "budget" | "manual"`), `mandatory` (`bool`), `supported_efforts` (`List[str]`), `default_effort` (`Optional[str]`), `supports_vision` (`Optional[bool]`), `supports_tools` (`Optional[bool]`), `max_completion_tokens` (`Optional[int]`), `wire_protocol` (`str`), `live_providers` (`List[Dict]` for HF Router), `probed_at` (`float`), `ttl_sec` (`<= 300.0`).
     - **Tier 1 Live Probes (`timeout <= 5–10 s`):**
       - **HF Router:** Cached `GET /v1/models`; strip `:provider` suffix normalizing `:featherless`→`featherless-ai` and `:fireworks`→`fireworks-ai`; `GET /v1/models/{base_id}` + Hub `GET https://huggingface.co/api/models/{base_id}` whenever `architecture.input_modalities` is absent to resolve vision `pipeline_tag` and `gated`; fail fast on HTTP `200` with `providers: []` / zero `status == "live"` providers (`HF_ROUTER_MODEL_UNROUTABLE`) or missing live pinned provider (`HF_ROUTER_PROVIDER_UNAVAILABLE`); extract `supported_parameters` (zero `chat_template_kwargs`), `supported_efforts`, and heterogeneous `max_completion_tokens` (pinned provider ceiling or min across live eligible providers when unpinned).
       - **OpenRouter:** `GET /api/v1/models` → `reasoning` + `supported_parameters`.
       - **Direct Anthropic:** `GET /v1/models/{id}` → `capabilities.thinking` + `capabilities.effort`.
       - **xAI:** `GET /v1/models/{id}` → `capabilities.reasoning_effort`.
       - **Ollama:** `POST /api/show` → `capabilities` + `thinking`.
       - **LM Studio:** `GET /api/v1/models` → `reasoning.allowed_options`.
       - **`llama.cpp`:** `GET /props` → `chat_template_caps`, `reasoning_effort_levels`, `reasoning_effort_rejected`, `modalities`.
       - **Colab Supervisor:** `GET /v1/models` → inspect both `supports_enable_thinking` and `reasoning`, `vision`/`input_modalities`, `max_output_tokens`.
       - **Local `agy` CLI:** Cache `agy models` parsing `<slug>\t<Display Name>` grouped into base slugs + effort suffixes (`low`, `medium`, `high`, `xhigh`, `max`).
     - **Tier 2 Partial Probe + Versioned Family Rules:**
       - **Direct Gemini:** `GET /v1beta/models/{id}` boolean `thinking`; Gemini 2.5 → `thinkingConfig.thinkingBudget`, Gemini 3+ → `thinkingConfig.thinkingLevel` (never both); unknown pasted model IDs default strictly to `"default"` (omit thinking params).
       - **Direct OpenAI:** Versioned `o`-series / `gpt-5*` rules (`max_completion_tokens`, omit `temperature`/`top_p`/`logprobs`, route reasoning + tools through `/v1/responses`); unknown pasted model IDs default strictly to `"default"`.
     - **Tier 3 Unprobed Custom URLs, MLX & Remaining CLIs:**
       - Custom OpenAI-compat URLs & MLX default strictly to `"default"` (omit thinking params) with explicit opt-in manual wire-protocol override (`omit`, `reasoning_effort`, `reasoning_object`, `chat_template_kwargs_enable_thinking`).
       - `claude` CLI: `--effort <level>`, strip host `CLAUDE_CODE_EFFORT_LEVEL` from child env, pair `--verbose` with `--output-format stream-json`.
       - `codex` CLI: `-c 'model_reasoning_effort="<lvl>"'`, `--skip-git-repo-check`, `--ephemeral`, strict `--output-schema <path>`.
       - `gemini` CLI: inject ephemeral `modelConfigs` `thinkingConfig` via `GEMINI_CLI_SYSTEM_SETTINGS_PATH` pointing into the `0o700` scratch dir + enforce Python JSON schema validation.
   - **Strict Wire Mapping, Extraction & Fail-Fast Rules:**
     - **HF Router wire:** Strictly ONE control (`reasoning_effort` OR nested `reasoning` object per `supported_parameters`, NEVER both, ZERO `chat_template_kwargs`), `"off"` → `"none"` (fail fast `UNSUPPORTED_THINKING_EFFORT` if `mandatory: true` or effort not in `supported_efforts`), cap explicit `max_tokens` to `<=` active/min provider `max_completion_tokens` (or omit when unbounded).
     - **Anthropic wire:** Adaptive `thinking: {"type": "adaptive"}` + `output_config: {"effort": ...}` vs legacy `thinking: {"type": "enabled", "budget_tokens": N}` (`max_tokens > budget_tokens`); omit `temperature`, `top_p`, `top_k` whenever thinking enabled.
     - **Ollama wire:** Emit `reasoning_effort` (`"none"` to disable) on `/v1/chat/completions` (never silently ignored `think: false`).
     - **Gemini wire:** Omit `temperature` whenever thinking enabled; filter `part.thought == True` out of visible JSON text.
     - **`agy` CLI wire:** Enforce strict mutual exclusion — emit EITHER effort-suffixed `--model <slug>-<effort>` OR base `--model <base>` + `--effort <effort>`, NEVER both; always pass `--print-timeout 0s`; zero hardcoded `"medium"` or `"gemini-4-hydrogen-low"` defaults.
     - **Pre-flight Guards:** Vision required (`images` attached) on text-only model → `VISION_NOT_SUPPORTED`; tool calling required on tool-less model → `TOOL_CALLING_UNSUPPORTED_BY_MODEL`; unsupported effort / disabling mandatory thinking → `UNSUPPORTED_THINKING_EFFORT`; provider HTTP `400`/`422` thinking rejection → `THINKING_PARAM_REJECTED_BY_PROVIDER` (never silently strip thinking and retry).
     - **Exclusive 5-Precedence Reasoning Extraction:** First populated channel only, stripped prior to JSON parsing: (1) `message.reasoning`, (2) `message.reasoning_content`, (3) `message.reasoning_details`, (4) Anthropic `type == "thinking"` / Gemini `part.thought == True`, (5) `<think>...</think>` fallback.
     - **Opaque Signature Passthrough:** Preserve `signature`, `redacted_thinking`, `thoughtSignature`, and OpenAI `/v1/responses` reasoning items verbatim across multi-turn tool calls.
     - **HTTP `200` Error & Reasoning Starvation Inspection:** Inspect every non-streaming JSON body and SSE chunk for `error`, `response.error`, `finish_reason == "error"`; raise `COMPLETION_TRUNCATED_LENGTH` when `finish_reason == "length"` yields empty visible `content` after reasoning tokens.
   - **Drop-In Caller Contracts for Parts 2, 3, 4, 6, 7:**
     - `invoke_llm_structured_json(*, system_prompt, user_prompt, response_schema=None, backend="auto", model_id=None, thinking="default", images=(), tools=(), messages=None, max_tokens=None, temperature=None, manual_wire_protocol=None, cancel_token=None, config=None, env=None, transport_fn=None, subprocess_fn=None) -> LLMInvocationResult`
     - `get_llm_providers_status(*, config=None, env=None, refresh=False) -> Dict[str, Any]` (redacted credential status, `"auto"` resolution result, discovered Lane 2 CLIs, Lane 1 presets)
     - `probe_model_capabilities(provider_id, model_id, *, config=None, env=None, refresh=False, transport_fn=None, subprocess_fn=None) -> ModelCapabilityDescriptor`
     - `save_provider_credentials(...)` / `redact_llm_payload(...)` / `scrub_secrets_text(...)`

4. **`platodoom/compile_jobs.py` (New Pure-Stdlib Module — Cancellable Async Local Compile Job Engine):**
   - `CancellationToken`: thread-safe event + registered abort callbacks (for closing active `http.client` sockets immediately) + registered POSIX subprocess PGIDs + registered `0o700` scratch dirs. Calling `cancel()` sets event, closes sockets, runs `terminate_process_group_cleanly(proc, grace_sec=3.0, reap_sec=2.0)` (`os.killpg(pgid, SIGTERM)` → `<= 3 s` → `SIGKILL` → `<= 2 s` reap, handling macOS `EPERM` on zombies), and cleans up `0o700` scratch dirs immediately.
   - `CompileJobManager`: thread-safe registry of async compilation jobs returning unique `compile_job_id`, running worker function in background thread with live state transitions (`queued` → `compiling` → `repairing` → `completed` | `failed` | `cancelled`), bounded telemetry event log (polling + listener subscription for SSE streaming), redacted error/status snapshots via `platodoom/security.py`, `submit(...) -> str`, `get_status(job_id) -> Dict[str, Any]`, `list_jobs(...) -> List[Dict[str, Any]]`, `cancel(job_id) -> Dict[str, Any]`, `wait(job_id, timeout=None) -> Dict[str, Any]`, and `shutdown_all()`.
   - Zero arbitrary LLM compile timeouts on any job.

### 5.2 Existing Files to Edit in Part 1
1. **`package.json`:**
   - Remove `"!platodoom/films_prompts/**"` (L37) so `"platodoom/"` ships all 12 prompts and all new Part 1 modules via `npm pack`.
2. **`platodoom/config.py`:**
   - Update `DEFAULT_USER_CONFIG_SCHEMA`:
     - `colab.max_concurrent_sessions`: `3` → `1` (L61)
     - `films.channels.knightcore.compiler_backend`: `"agy-local"` → `"auto"` (L118)
     - `films.channels["character-swap"].compiler_backend`: `"agy-local"` → `"auto"` (L133)
     - Remove `batch.compile_timeout_sec: 45.0` (L158) and remove `PLATODOOM_BATCH_COMPILE_TIMEOUT_SEC` env mapping (L939).
     - Add default `llm_providers` config schema block (storing active selection/presets cleanly, with secret keys stored strictly in `~/.platodoom/config.json` at `0o600`, reusing `auth.hf_token` and `films.gemini_api_key`).
   - Expand `_FORBIDDEN_PROJECT_SECRET_KEYS` (L186-211) with provider key names (`anthropic_api_key`, `openai_api_key`, `openrouter_api_key`, `xai_api_key`, `custom_api_key`, `llm_api_key`, `provider_api_key`) and make `load_project_config()` (L687) and `init_project_config()` (L714) strip forbidden keys **recursively across arbitrary nesting depth**.
   - Expand `atomic_write_json()` (L256-271) dict key check to enforce `0o600` whenever any provider secret key is present.
   - Fix latent `UnboundLocalError` in `get_user_config_value()` (L597-598).
3. **`bin/platodoom.mjs`:**
   - Add all 12 `.md` prompts under `platodoom/films_prompts/` AND all new Part 1 Python modules (`platodoom/films_prompts_loader.py`, `platodoom/llm_providers.py`, `platodoom/compile_jobs.py`) to `RUNTIME_BUNDLE_MANIFEST` (L15-201) in exact 1:1 order with `platodoom/bundle.py`.
   - Update `defaultCfg` in `bootstrapLocalPlatodoomRuntime()` (L301-405):
     - `colab.max_concurrent_sessions: 1` (L309)
     - Remove `batch.compile_timeout_sec: 45.0` (L332)
     - `films.channels.knightcore.compiler_backend: "auto"` (L374)
     - Replace `films.channels["character-swap"].default_compiler_backend: "agy-local"` (L387) with `compiler_backend: "auto"`.
4. **`platodoom/bundle.py`:**
   - Add the exact same 12 `.md` prompts and new Part 1 Python modules to `RUNTIME_BUNDLE_MANIFEST` (L29-215) in identical 1:1 order with `bin/platodoom.mjs`.
   - Update docstring comment at L427 reflecting current manifest count.
5. **`src/index.mjs`:**
   - Update `colab.max_concurrent_sessions: 3` → `1` (L70) so Node SDK fresh defaults match `bin/platodoom.mjs` and `platodoom/config.py`.
6. **`platodoom/security.py`:**
   - Add `\bxai-[A-Za-z0-9_-]{16,}` and explicit `or-` in `sk-(?:proj-|ant-|or-|live-|test-)?` to `_INLINE_TOKEN_PATTERNS` (L206-219) and `_UNREDACTED_SECRET_CANARY_PATTERNS` (L431-445).
   - Add `openrouter_api_key`, `xai_api_key`, `custom_api_key`, `llm_api_key`, `provider_api_key` to `SECRET_ENDPOINT_KEYS` (L48-63) and `DISPLAY_SECRET_FIELD_NAMES` (L572-596).

### 5.3 Impacted Existing Tests & Verified Cross-Part Compatibility
- **10 Existing Tests Hardcoding `len(RUNTIME_BUNDLE_MANIFEST) == 184`** (must be updated to the new exact manifest count `184 + 12 + 3 = 199`, or matching exact count of new entries added):
  - `tests/test_fs015_local_control_plane.py:130`
  - `tests/test_fs026_part1_afk_foundation.py:1432`
  - `tests/test_fs026_part2_afk_factory_e2e.py:704`
  - `tests/test_fs032_part1_manual_colab_launch.py:440`
  - `tests/test_fs032_part2_engine_native_sizing.py:310`
  - `tests/test_fs037_part1_image_studio_engine.py:1562`
  - `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1595`
  - `tests/test_fs041_part2_colab_voice_notebook.py:2117`
  - `tests/test_fs043_part2_dialogue_timeline_and_compiler.py:1721`
  - `tests/test_fs047_part1_compiler_acoustics_and_dialogue_guards.py:1293`
- **1 Existing Test Hardcoding `batch.compile_timeout_sec == 45.0`:**
  - `tests/test_batch_storage_and_compiler.py:775` (update to verify `compile_timeout_sec` is omitted from fresh config defaults).
- **Verified Zero Breakage to Deferred Parts 2..7 Modules:**
  - `platodoom/channels.py:8121-8123` gracefully falls back `"auto"` → `DEFAULT_COMPILER_BACKEND` (`"agy-local"`) until Part 2 expands `VALID_COMPILER_BACKENDS`.
  - `platodoom/batch_queue.py:75-78` and `platodoom/gemini_compiler.py:57` do not access `DEFAULT_USER_CONFIG_SCHEMA["batch"]["compile_timeout_sec"]`.
  - `platodoom/batch_orchestrator.py:169` and `platodoom/web_api.py:2568,2908` use `.get("compile_timeout_sec", 45.0)` until Part 7 deletes them.
  - `platodoom/films_colab.py:3092` and `platodoom/swarm.py:340` handle `max_concurrent_sessions == 1` cleanly.
  - Inline prompt constants remain intact in `episode_compiler.py`, `image_prompt_compiler.py`, and `character_swap.py` until Part 2 switches them to `platodoom/films_prompts_loader.py`.
